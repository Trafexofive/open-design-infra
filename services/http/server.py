#!/usr/bin/env python3
"""atelier — HTTP/JSON server. Command-bus authoritative, SSE for live sync.

Env (see services/config.py): ATELIER_HOST, ATELIER_PORT, ATELIER_DATA,
ATELIER_TOKEN, and AGENT_*/VISION_*/IMAGEGEN_* endpoint groups.
"""

import json
import queue
import re
import socket
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .. import commands, techpack, settings, library
from ..commands import CommandError
from ..config import CFG, ASSETS
from ..generation import GenerationEngine, VisionEngine, AgentChat
from ..agent import AgentLoop, tool_schemas as agent_tool_schemas
from ..boards import Boards

ROOT = Path(__file__).resolve().parent.parent.parent
NAME = re.compile(r"^[\w.-]+$")
MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}


def save_asset(raw, ext):
    name = uuid.uuid4().hex[:12] + "." + ext
    (ASSETS / name).write_bytes(raw)
    return name




class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    boards = None
    vision = None
    agent = None
    engine = None

    def log_message(self, *a):
        pass

    # ---- helpers ----------------------------------------------------------
    def _out(self, code, body, ctype="application/json", extra=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Atelier-Actor, X-Atelier-Board")
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._out(code, obj)

    def _read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(min(n, 40 << 20)) if n else b""

    def _actor(self):
        actor = (self.headers.get("X-Atelier-Actor") or "human").strip()
        return re.sub(r"[^\w-]", "", actor)[:32] or "human"

    def _board(self):
        if "?" in self.path:
            for kv in self.path.split("?", 1)[1].split("&"):
                if kv.startswith("board="):
                    return kv[6:]
        return self.headers.get("X-Atelier-Board") or "main"

    def _store(self):
        return self.boards.get(self._board())

    def _authorized(self, path):
        if not CFG.token:
            return True
        if not path.startswith("/api/"):
            return True
        auth = self.headers.get("Authorization") or ""
        return auth == "Bearer " + CFG.token

    def do_GET(self):
        self._route()

    def do_POST(self):
        self._route()

    def do_PATCH(self):
        self._route()

    def do_DELETE(self):
        self._route()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Atelier-Actor, X-Atelier-Board")
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def do_PUT(self):
        self._route()

    def _route(self):
        path = self.path.split("?")[0]
        if not self._authorized(path):
            return self._json(401, {"error": "unauthorized"})
        if self.command == "GET":
            return self._get(path)
        if self.command == "PATCH":
            return self._patch(path)
        if self.command == "DELETE":
            return self._delete_board(path)
        if self.command == "POST":
            return self._post(path)
        if self.command == "PUT" and path == "/api/board":
            return self._json(410, {"error": "whole-board PUT is gone. POST /api/cmd with typed commands instead."})
        self._json(404, {"error": "not found"})

    def _get(self, path):
        if path == "/":
            return self._out(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/api/config":
            return self._json(200, CFG.public())
        if path == "/api/settings":
            return self._json(200, settings.public())
        if path == "/api/library":
            return self._json(200, {"templates": library.list_templates()})
        if path == "/api/board":
            snap = self._store().snapshot()
            snap["rev"] = self._store()._max_rev()
            return self._json(200, snap)
        if path == "/api/boards":
            return self._json(200, {"boards": self.boards.list()})
        if path.startswith("/api/boards/") and path.endswith("/export"):
            bid = path[len("/api/boards/"):-len("/export")]
            data = self.boards.export_json(bid)
            return self._out(200, data.encode(), "application/json", {"Content-Disposition": "attachment; filename=board.json"})
        if path == "/api/history":
            return self._json(200, {"events": self._store().history()})
        if path == "/api/scene":
            return self._json(200, self._store().scene_graph())
        if path == "/api/commands":
            return self._json(200, {"commands": commands.catalog()})
        if path == "/api/techpack":
            return self._out(200, techpack.render(self._store()), "text/html; charset=utf-8")
        if path == "/api/tools":
            return self._json(200, {"tools": agent_tool_schemas()})
        if path == "/api/agent/runs":
            return self._json(200, {"runs": self._store().agent_runs()})
        if path.startswith("/api/agent/runs/"):
            run = self._store().agent_run_status(path[len("/api/agent/runs/"):])
            return self._json(200 if run else 404, run or {"error": "no such run"})
        if path == "/api/runs":
            return self._json(200, {"runs": self._store().runs()})
        if path.startswith("/api/runs/"):
            run = self._store().run_status(path[len("/api/runs/"):])
            return self._json(200 if run else 404, run or {"error": "no such run"})
        if path == "/api/events":
            return self._events()
        if path.startswith("/assets/") and NAME.match(path[8:]) and (ASSETS / path[8:]).is_file():
            f = ASSETS / path[8:]
            return self._out(200, f.read_bytes(), MIME.get(f.suffix[1:], "application/octet-stream"))
        self._json(404, {"error": "not found"})

    def _post(self, path):
        if path == "/api/boards":
            try:
                q = json.loads(self._read_body() or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad json"})
            bid = self.boards.create(q.get("name") or "new-board")
            return self._json(200, {"board": bid})
        if path.startswith("/api/boards/") and path.endswith("/duplicate"):
            bid = path[len("/api/boards/"):-len("/duplicate")]
            return self._json(200, {"board": self.boards.duplicate(bid)})
        if path.startswith("/api/boards/") and path.endswith("/archive"):
            bid = path[len("/api/boards/"):-len("/archive")]
            try:
                return self._json(200, {"ok": self.boards.archive(bid)})
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        if path == "/api/boards/import":
            try:
                q = json.loads(self._read_body() or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad json"})
            try:
                res = self.boards.import_json(q.get("archive") or q, q.get("name") or q.get("target"))
                return self._json(200, res)
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        if path == "/api/upload":
            ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}.get(
                self.headers.get("Content-Type"))
            if not ext:
                return self._json(415, {"error": "png/jpeg/webp/gif only"})
            return self._json(200, {"url": "/assets/" + save_asset(self._read_body(), ext)})
        if path == "/api/settings":
            try:
                q = json.loads(self._read_body() or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad json"})
            settings.update(q.get("settings") or q)
            return self._json(200, settings.public())
        if path == "/api/library":
            try:
                q = json.loads(self._read_body() or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad json"})
            t = library.add(q.get("name"), q.get("card"), q.get("kind") or "card", q.get("tags"))
            return self._json(200, t)
        if path == "/api/cmd":
            return self._cmd()
        if path == "/api/undo":
            return self._json(200, self._store().undo(self._actor()))
        if path == "/api/redo":
            return self._json(200, self._store().redo(self._actor()))
        if path == "/api/gen":
            return self._gen_sync()
        if path == "/api/vision":
            return self._vision()
        if path.startswith("/api/agent/runs/") and path.endswith("/cancel"):
            self._store().agent_run_cancel(path[len("/api/agent/runs/"):-len("/cancel")])
            return self._json(200, {"ok": True})
        if path == "/api/agent/run":
            return self._agent_run()
        self._json(404, {"error": "not found"})

    def _patch(self, path):
        if path.startswith("/api/boards/"):
            bid = path[len("/api/boards/"):]
            try:
                q = json.loads(self._read_body() or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad json"})
            try:
                return self._json(200, {"ok": True, "board": self.boards.rename(bid, q.get("name"))})
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        self._json(404, {"error": "not found"})

    def _delete_board(self, path):
        if path.startswith("/api/library/"):
            return self._json(200, {"ok": library.remove(path[len("/api/library/"):])})
        if path.startswith("/api/boards/"):
            bid = path[len("/api/boards/"):]
            try:
                return self._json(200, {"ok": self.boards.delete(bid)})
            except ValueError as e:
                return self._json(400, {"error": str(e)})
        self._json(404, {"error": "not found"})
    def _cmd(self):
        try:
            req = json.loads(self._read_body() or b"{}")
            name = req.get("type") or req.get("command")
            payload = req.get("payload") or req.get("args") or {}
            if not name:
                return self._json(400, {"error": "type required"})
            result = self._store().apply(name, payload, self._actor())
            return self._json(200, result)
        except CommandError as e:
            return self._json(e.code, {"error": str(e)})
        except ValueError as e:
            return self._json(400, {"error": "bad json: %s" % e})

    def _gen_sync(self):
        try:
            q = json.loads(self._read_body() or b"{}")
            prompt = q.get("prompt")
            if not prompt:
                return self._json(400, {"error": "prompt required"})
            refs = [str(r) for r in (q.get("refs") or [])][:4]
            n = int(q.get("n") or 1)
            model = q.get("model")
            res = self._store().generate_sync(prompt, refs, n, model, self._actor())
            return self._json(200, res)
        except CommandError as e:
            return self._json(e.code, {"error": str(e)})
        except (ValueError, KeyError):
            return self._json(400, {"error": "bad request"})

    def _vision(self):
        try:
            q = json.loads(self._read_body() or b"{}")
            assets = q.get("assets") or q.get("refs") or []
            prompt = q.get("prompt") or "Describe this image."
            text, usage = self.vision.ask([str(a) for a in assets][:4], prompt)
            return self._json(200, {"text": text, "usage": usage})
        except Exception as e:
            return self._json(502, {"error": str(e)[:400]})

    def _agent_run(self):
        try:
            q = json.loads(self._read_body() or b"{}")
        except ValueError:
            return self._json(400, {"error": "bad json"})
        goal = (q.get("goal") or q.get("prompt") or "").strip()
        if not goal:
            return self._json(400, {"error": "goal required"})
        actor = (q.get("actor") or "agent").strip()[:32] or "agent"
        store = self._store()
        loop = AgentLoop(store, self.agent, self.vision)
        run_id = uuid.uuid4().hex[:12]
        store.pool.submit(loop.run, goal, actor, run_id)
        return self._json(200, {"run": run_id, "status": "queued", "board": self._board()})

    # ---- SSE --------------------------------------------------------------
    def _events(self):
        qs = {}
        for kv in (self.path.split("?", 1)[1] if "?" in self.path else "").split("&"):
            if "=" in kv:
                k, v = kv.split("=", 1)
                qs[k] = v
        try:
            after = int(qs.get("rev", 0))
        except ValueError:
            after = 0
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        sub = self._store().subscribe()
        self.connection.settimeout(15)
        try:
            for ev in self._store().events_after(after):
                self._sse(ev)
            while True:
                try:
                    ev = sub.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                self._sse(ev)
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            pass
        finally:
            self._store().unsubscribe(sub)

    def _sse(self, ev):
        payload = json.dumps(ev).encode()
        self.wfile.write(b"data: " + payload + b"\n\n")
        self.wfile.flush()


def main():
    engine = GenerationEngine(CFG)
    H.boards = Boards(engine)
    H.engine = engine
    H.vision = VisionEngine(CFG)
    H.agent = AgentChat(CFG)
    host, port = CFG.host, CFG.port
    print("atelier on http://%s:%d  imagegen=%s(%s) key=%s  agent=%s key=%s  vision=%s key=%s" % (
        host, port, CFG.imagegen.model, CFG.imagegen_mode, "set" if CFG.imagegen.key else "MISSING",
        CFG.agent.model, "set" if CFG.agent.key else "MISSING",
        CFG.vision.model, "set" if CFG.vision.key else "MISSING"))
    ThreadingHTTPServer((host, port), H).serve_forever()


if __name__ == "__main__":
    main()
