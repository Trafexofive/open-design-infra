"""Server-authoritative board state: SQLite event log + command application.

The event log is the source of truth. Every mutation is a typed command applied
here, recorded as an event with a monotonic revision, and broadcast to SSE
subscribers. board.json is a materialized snapshot written on every commit for
fast /api/board loads and crash recovery; state is rebuilt by replaying events.

Undo/redo are navigation pointers (rev lists persisted in meta) over the log.
Undoing an event applies its stored inverse commands through the same command
registry and records the application, so the log stays complete.
"""

import json
import queue
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from .. import commands
from ..commands import Ctx, CommandError, apply_cmd, get as get_cmd
from pathlib import Path
from ..config import CFG
from .migrate import migrate_v0



class Store:
    def __init__(self, data_dir=None, db_path=None, engine=None, seed=False):
        self.data_dir = Path(data_dir) if data_dir else CFG.data
        self.board = self.data_dir / "board.json"
        self.db = sqlite3.connect(str(db_path or (self.data_dir / "atelier.db")), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.engine = engine
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.listeners = []
        self._schema()
        self.state = self._load()
        self.undo_stack = self._stack_load("undo_stack")
        self.redo_stack = self._stack_load("redo_stack")
        if seed:
            self._seed()

    def _schema(self):
        self.db.executescript(
            """
            PRAGMA journal_mode=WAL;
            PRAGMA busy_timeout=10000;
            PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS events(
                rev INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                actor TEXT NOT NULL,
                name TEXT NOT NULL,
                payload TEXT NOT NULL,
                applied TEXT NOT NULL,
                inverse TEXT,
                kind TEXT NOT NULL,
                undoable INTEGER NOT NULL DEFAULT 0,
                undo_of INTEGER
            );
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS runs(
                id TEXT PRIMARY KEY, actor TEXT, prompt TEXT, model TEXT, n INTEGER,
                status TEXT, created REAL, updated REAL, result TEXT, error TEXT,
                cost REAL DEFAULT 0, cache_hit INTEGER DEFAULT 0, parent TEXT
            );
            CREATE TABLE IF NOT EXISTS counters(key TEXT PRIMARY KEY, value INTEGER);
            CREATE TABLE IF NOT EXISTS agent_runs(
                id TEXT PRIMARY KEY, goal TEXT, actor TEXT, status TEXT,
                created REAL, updated REAL, log TEXT, summary TEXT,
                tokens INTEGER DEFAULT 0, cost REAL DEFAULT 0, cancelled INTEGER DEFAULT 0
            );
            """
        )
        try:
            self.db.execute("ALTER TABLE agent_runs ADD COLUMN cancelled INTEGER DEFAULT 0")
            self.db.commit()
        except sqlite3.OperationalError:
            pass

    def _load(self):
        count = self.db.execute("SELECT COUNT(*) c FROM events").fetchone()["c"]
        if count == 0 and self.board.is_file():
            try:
                state = migrate_v0(self.board.read_text())
            except (ValueError, OSError):
                state = {"items": {}, "view": {"x": 0.0, "y": 0.0, "z": 1.0}, "n": 1, "seeded": False}
        else:
            state = {"items": {}, "view": {"x": 0.0, "y": 0.0, "z": 1.0}, "n": 1, "seeded": False}
        if count:
            self._replay(state)
            state["seeded"] = True
        return state

    def _replay(self, state):
        rows = self.db.execute("SELECT actor, applied FROM events ORDER BY rev").fetchall()
        for row in rows:
            for cmd in json.loads(row["applied"]):
                ctx = Ctx(state, row["actor"], replay=True)
                try:
                    apply_cmd(ctx, cmd["type"], cmd["payload"])
                except CommandError:
                    pass

    def _stack_load(self, key):
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        if not row:
            return []
        try:
            return [int(r) for r in json.loads(row["value"])]
        except (ValueError, TypeError):
            return []

    def _stack_save(self, key, stack):
        self.db.execute(
            "INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(stack)),
        )

    def _counter(self, key):
        row = self.db.execute("SELECT value FROM counters WHERE key=?", (key,)).fetchone()
        return row["value"] if row else 0

    def _incr(self, key, delta=1):
        self.db.execute(
            "INSERT INTO counters(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=value+excluded.value",
            (key, delta),
        )

    def _check_caps(self):
        today = date.today().isoformat()
        calls = self._counter("gen:calls:" + today)
        if calls >= CFG.max_calls_per_day:
            raise CommandError("daily generation call cap reached (%d). Raise GEN_MAX_CALLS_PER_DAY." % CFG.max_calls_per_day, 429)
        if CFG.max_spend_per_day > 0:
            row = self.db.execute(
                "SELECT COALESCE(SUM(cost),0) s FROM runs WHERE date(created,'unixepoch')=?", (today,)
            ).fetchone()
            if row["s"] >= CFG.max_spend_per_day:
                raise CommandError("daily generation spend cap reached (%.2f). Raise GEN_MAX_SPEND_PER_DAY." % CFG.max_spend_per_day, 429)

    def snapshot(self):
        return dict(self.state)

    def _write_snapshot(self):
        tmp = self.board.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.state))
        tmp.replace(self.board)

    def _max_rev(self):
        with self.lock:
            row = self.db.execute("SELECT COALESCE(MAX(rev),0) m FROM events").fetchone()
            return row["m"]

    def _insert(self, actor, name, payload, applied, inverse, kind, undoable, undo_of=None):
        cur = self.db.execute(
            "INSERT INTO events(ts,actor,name,payload,applied,inverse,kind,undoable,undo_of) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (time.time(), actor, name, json.dumps(payload), json.dumps(applied),
             json.dumps(inverse) if inverse is not None else None, kind, int(undoable), undo_of),
        )
        rev = cur.lastrowid
        self.db.commit()
        return rev

    def _publish(self, rev, actor, name, payload, kind):
        ev = {"rev": rev, "ts": time.time(), "actor": actor, "name": name, "payload": payload, "kind": kind}
        for q in list(self.listeners):
            try:
                q.put_nowait(ev)
            except queue.Full:
                pass
        return ev

    def subscribe(self, maxsize=512):
        q = queue.Queue(maxsize=maxsize)
        self.listeners.append(q)
        return q

    def unsubscribe(self, q):
        try:
            self.listeners.remove(q)
        except ValueError:
            pass

    def apply(self, name, payload, actor="human"):
        with self.lock:
            return self._apply_locked(name, payload, actor)

    def _apply_locked(self, name, payload, actor="human"):
        spec = get_cmd(name)
        ctx = Ctx(self.state, actor, gen=self)
        result = apply_cmd(ctx, name, payload)
        rev = None
        for (etype, epayload, einverse) in ctx.events:
            undoable = spec["undoable"] and bool(einverse)
            applied = [{"type": etype, "payload": epayload}]
            rev = self._insert(actor, etype, epayload, applied, einverse, spec["kind"], undoable)
            if undoable:
                self.undo_stack.append(rev)
                self.redo_stack = []
            self._publish(rev, actor, etype, epayload, spec["kind"])
        self._stack_save("undo_stack", self.undo_stack)
        self._stack_save("redo_stack", self.redo_stack)
        self._write_snapshot()
        return {"rev": rev or self._max_rev(), "result": result}

    def undo(self, actor="human"):
        with self.lock:
            return self._undo_locked(actor)

    def _undo_locked(self, actor):
        if not self.undo_stack:
            return {"ok": False, "reason": "nothing to undo"}
        rev = self.undo_stack.pop()
        row = self.db.execute("SELECT * FROM events WHERE rev=?", (rev,)).fetchone()
        if row is None:
            return {"ok": False, "reason": "missing event %d" % rev}
        applied = json.loads(row["inverse"] or "[]")
        forward = json.loads(row["applied"] or "[]")
        for cmd in applied:
            ctx = Ctx(self.state, actor)
            apply_cmd(ctx, cmd["type"], cmd["payload"])
        new_rev = self._insert(actor, "undo", {"of": rev, "target": row["name"]}, applied, forward, "undo", 0, rev)
        self.redo_stack.append(new_rev)
        self._stack_save("undo_stack", self.undo_stack)
        self._stack_save("redo_stack", self.redo_stack)
        self._write_snapshot()
        self._publish(new_rev, actor, "undo", {"of": rev, "target": row["name"], "count": len(applied)}, "undo")
        return {"ok": True, "rev": new_rev, "undid": rev, "target": row["name"]}

    def redo(self, actor="human"):
        with self.lock:
            return self._redo_locked(actor)

    def _redo_locked(self, actor):
        if not self.redo_stack:
            return {"ok": False, "reason": "nothing to redo"}
        rev = self.redo_stack.pop()
        row = self.db.execute("SELECT * FROM events WHERE rev=?", (rev,)).fetchone()
        if row is None:
            return {"ok": False, "reason": "missing event %d" % rev}
        original = self.db.execute("SELECT applied FROM events WHERE rev=?", (row["undo_of"],)).fetchone()
        applied = json.loads(original["applied"]) if original else []
        inverse = json.loads(row["applied"] or "[]")
        for cmd in applied:
            ctx = Ctx(self.state, actor)
            apply_cmd(ctx, cmd["type"], cmd["payload"])
        new_rev = self._insert(actor, "redo", {"of": row["undo_of"]}, applied, inverse, "redo", 0, rev)
        self.undo_stack.append(new_rev)
        self._stack_save("undo_stack", self.undo_stack)
        self._stack_save("redo_stack", self.redo_stack)
        self._write_snapshot()
        self._publish(new_rev, actor, "redo", {"of": row["undo_of"]}, "redo")
        return {"ok": True, "rev": new_rev, "redid": row["undo_of"]}

    def history(self, limit=120):
        rows = self.db.execute(
            "SELECT rev,ts,actor,name,payload FROM events ORDER BY rev DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                pl = json.loads(d.get("payload") or "{}")
                card = pl.get("card") or {}
                t = card.get("type") or ""
                title = card.get("title") or ""
                ids = pl.get("ids") or ([pl.get("id")] if pl.get("id") else [])
                d["summary"] = (t + (": " + title if title else "")) or d.get("name")
                d["ids"] = ids
            except Exception:
                d["summary"] = d.get("name")
            d.pop("payload", None)
            out.append(d)
        return out
    def events_after(self, rev):
        with self.lock:
            rows = self.db.execute("SELECT rev,ts,actor,name,payload FROM events WHERE rev>? ORDER BY rev", (rev,)).fetchall()
            return [dict(r) for r in rows]

    def scene_graph(self):
        """Compact board summary for the agent: no image bytes."""
        cards = []
        for cid, it in self.state["items"].items():
            d = it.get("data") or {}
            text = ""
            if it["type"] == "note":
                text = d.get("t", "")
            elif it["type"] == "gen":
                text = d.get("p", "")
            elif it["type"] == "swatch":
                text = ",".join(d.get("c", []))
            elif it["type"] == "garment":
                text = d.get("kind", "")
            cards.append({
                "id": cid, "type": it["type"], "x": it["x"], "y": it["y"],
                "w": it["w"], "h": it["h"], "title": it["title"], "text": text[:500],
                "pinned": bool(it.get("meta", {}).get("pinned")),
                "killed": bool(it.get("meta", {}).get("killed")),
                "gen": it.get("meta", {}).get("gen"),
            })
        return {"cards": cards, "view": self.state["view"], "count": len(cards)}

    def submit(self, prompt, refs, n, model, parent=None, actor="human", place=None, skip_caps=False, batch=None):
        if self.engine is None:
            raise CommandError("image generation is not configured on this server", 503)
        n = max(1, min(int(n or 1), CFG.max_per_run))
        with self.lock:
            if not skip_caps:
                self._check_caps()
            run_id = uuid.uuid4().hex[:12]
            self.db.execute(
                "INSERT INTO runs(id,actor,prompt,model,n,status,created,updated,parent) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (run_id, actor, prompt, model or CFG.imagegen.model, n, "queued", time.time(), time.time(), parent),
            )
            self.db.commit()
        self.pool.submit(self._run_generation, run_id, prompt, refs, n, model, parent, actor, place, batch)
        return {"id": run_id, "status": "queued", "n": n, "model": model or CFG.imagegen.model}

    def _finalize_run(self, run_id, result):
        assets, errors = result["assets"], result["errors"]
        self.db.execute(
            "UPDATE runs SET status=?, updated=?, result=?, error=?, cost=?, cache_hit=? WHERE id=?",
            ("done" if assets else "failed", time.time(),
             json.dumps({"assets": assets, "errors": errors}), "; ".join(errors),
             result.get("cost", 0.0), int(result.get("cache_hit", False)), run_id),
        )
        if not result.get("cache_hit"):
            today = date.today().isoformat()
            self._incr("gen:calls:" + today)
            self._incr("gen:images:" + today, len(assets))

    def _run_generation(self, run_id, prompt, refs, n, model, parent, actor, place, batch=None):
        result = self.engine.generate(prompt, refs, n, model, parent=parent, actor=actor)
        assets = result["assets"]
        errors = result["errors"]
        with self.lock:
            self._finalize_run(run_id, result)
            px, py = (place or {}).get("x", 0), (place or {}).get("y", 0)
            created = []
            for i, name in enumerate(assets):
                card = {
                    "type": "image",
                    "x": px + i * 304,
                    "y": py,
                    "w": 280,
                    "h": 220,
                    "title": "gen",
                    "data": {"src": "/assets/" + name},
                    "meta": {"created_by": actor, "gen": {
                        "prompt": prompt, "model": result["model"], "refs": refs,
                        "run": run_id, "parent": parent, "ts": result["run_ts"],
                        "cache_key": result.get("cache_key"), "cache_hit": result.get("cache_hit", False),
                    }},
                }
                r = self._apply_locked("card.create", {"card": card}, actor)
                created.append(r["result"]["id"])
            self._insert(actor, "gen.complete", {"run": run_id, "assets": assets, "errors": errors,
                                                 "cache_hit": result.get("cache_hit", False)},
                         [{"type": "gen.complete", "payload": {"run": run_id}}], None, "spend", 0)
            self._write_snapshot()
            self._publish(self._max_rev(), actor, "gen.complete",
                          {"run": run_id, "assets": assets, "errors": errors}, "spend")
            if batch is not None:
                batch["cards"].extend(created)
                batch["done"] += 1
                if batch["done"] >= batch["total"]:
                    self._make_batch_frame(batch, actor)

    def submit_batch(self, prompts, model, actor="human", place=None):
        prompts = [str(p).strip() for p in (prompts or []) if str(p).strip()][:20]
        if not prompts:
            raise CommandError("prompts required")
        with self.lock:
            calls = self._counter("gen:calls:" + date.today().isoformat())
            if calls + len(prompts) > CFG.max_calls_per_day:
                raise CommandError("daily generation call cap reached (%d). Raise GEN_MAX_CALLS_PER_DAY." % CFG.max_calls_per_day, 429)
        batch = {"id": uuid.uuid4().hex[:12], "done": 0, "total": len(prompts), "cards": []}
        for p in prompts:
            self.submit(p, [], 1, model, actor=actor, place=place, skip_caps=True, batch=batch)
        return {"batch": batch["id"], "total": batch["total"]}

    def _make_batch_frame(self, batch, actor):
        cards = [c for c in batch["cards"] if c in self.state["items"]]
        if not cards:
            return
        xs = [self.state["items"][c]["x"] for c in cards]
        ys = [self.state["items"][c]["y"] for c in cards]
        frame = {"type": "frame", "x": min(xs) - 380 if min(xs) > 380 else 0,
                 "y": min(ys), "w": 360, "h": 120,
                 "title": "batch " + batch["id"][:6],
                 "data": {"children": cards, "collapsed": True, "summary": str(len(cards)) + " generated"}}
        self._apply_locked("card.create", {"card": frame}, actor)

    def last_cost(self, model):
        row = self.db.execute(
            "SELECT cost FROM runs WHERE model=? AND cost>0 ORDER BY created DESC LIMIT 1", (model,)).fetchone()
        return float(row[0]) if row else 0.0
    def generate_sync(self, prompt, refs, n, model, actor="human"):
        """Blocking generation for /api/gen. Applies caps, records the run, no cards."""
        if self.engine is None:
            raise CommandError("image generation is not configured on this server", 503)
        n = max(1, min(int(n or 1), CFG.max_per_run))
        with self.lock:
            self._check_caps()
            run_id = uuid.uuid4().hex[:12]
            self.db.execute(
                "INSERT INTO runs(id,actor,prompt,model,n,status,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                (run_id, actor, prompt, model or CFG.imagegen.model, n, "running", time.time(), time.time()),
            )
            self.db.commit()
        result = self.engine.generate(prompt, refs, n, model, actor=actor)
        with self.lock:
            self._finalize_run(run_id, result)
        return {"assets": result["assets"], "errors": result["errors"],
                "cache_hit": result.get("cache_hit", False), "run": run_id,
                "model": result["model"], "cost": result.get("cost", 0.0)}

    def run_status(self, run_id):
        row = self.db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        return dict(row) if row else None

    def agent_run_start(self, run_id, goal, actor):
        self.db.execute(
            "INSERT INTO agent_runs(id,goal,actor,status,created,updated,log,summary) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (run_id, goal, actor, "running", time.time(), time.time(), "[]", ""),
        )
        self.db.commit()

    def agent_run_finish(self, run_id, log, summary, tokens=0, cost=0.0, status="done"):
        self.db.execute(
            "UPDATE agent_runs SET status=?, updated=?, log=?, summary=?, tokens=?, cost=? WHERE id=?",
            (status, time.time(), json.dumps(log), summary, int(tokens), float(cost), run_id),
        )
        self.db.commit()

    def agent_run_status(self, run_id):
        row = self.db.execute("SELECT * FROM agent_runs WHERE id=?", (run_id,)).fetchone()
        return dict(row) if row else None

    def agent_run_cancel(self, run_id):
        self.db.execute("UPDATE agent_runs SET cancelled=1, updated=? WHERE id=?", (time.time(), run_id))
        self.db.commit()

    def agent_run_cancelled(self, run_id):
        row = self.db.execute("SELECT cancelled FROM agent_runs WHERE id=?", (run_id,)).fetchone()
        return bool(row and row[0])

    def agent_runs(self, limit=50):
        rows = self.db.execute("SELECT * FROM agent_runs ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def runs(self, limit=50):
        rows = self.db.execute("SELECT * FROM runs ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def _seed(self):
        if self.state["items"] or self._max_rev() > 0 or self.state.get("seeded"):
            return
        note = {
            "type": "note", "x": 80, "y": 120, "w": 300, "h": 180, "title": "start",
            "data": {"t": "Starter note - delete me. G generate / N note / F flat / S sketch / P palette / I image / Ctrl+K commands / Ctrl+Z undo. Mark image cards ref to send them to a Generate card."},
        }
        self._apply_locked("card.create", {"card": note}, "system")
        self.state["seeded"] = True
        self._write_snapshot()

