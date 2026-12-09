"""Board registry: one Store per board id, lazily created.

Main board lives at data/ (shares assets/gen_cache); extra boards live under
data/boards/<id>/. Display names persist in data/boards.json. Full CRUD:
create/rename/duplicate/export/import/delete (delete removes a non-main board
directory entirely; use export first for a backup).
"""

import base64
import copy
import json
import re
import shutil
import time

from .config import CFG, ASSETS
from .store import Store


class Boards:
    def __init__(self, engine):
        self.engine = engine
        self.root = CFG.data / "boards"
        self.root.mkdir(parents=True, exist_ok=True)
        self.meta_path = CFG.data / "boards.json"
        self._stores = {}
        self._meta = self._load_meta()

    def _load_meta(self):
        if self.meta_path.is_file():
            try:
                data = json.loads(self.meta_path.read_text())
                if isinstance(data, dict):
                    return data
            except (ValueError, OSError):
                pass
        return {"main": {"name": "Main", "created": time.time()}}

    def _save_meta(self):
        self.meta_path.write_text(json.dumps(self._meta, indent=2))

    @staticmethod
    def sanitize(board_id):
        bid = re.sub(r"[^\w-]", "-", str(board_id or "").strip().lower()).strip("-")
        return bid[:64] or "main"

    @staticmethod
    def slugify(name):
        slug = re.sub(r"[^a-z0-9]+", "-", str(name or "").strip().lower()).strip("-")
        return slug[:64] or "board"

    def get(self, board_id):
        bid = self.sanitize(board_id)
        if bid in self._stores:
            return self._stores[bid]
        if bid == "main":
            store = Store(data_dir=CFG.data, engine=self.engine, seed=True)
        else:
            data_dir = self.root / bid
            data_dir.mkdir(parents=True, exist_ok=True)
            store = Store(data_dir=data_dir, engine=self.engine, seed=True)
        self._stores[bid] = store
        if bid not in self._meta:
            self._meta[bid] = {"name": bid, "created": time.time()}
            self._save_meta()
        return store

    def ids(self):
        names = {"main"}
        for d in self.root.iterdir():
            if d.is_dir() and not d.name.startswith("."):
                names.add(d.name)
        names.update(self._meta.keys())
        return sorted(names)

    def list(self):
        out = []
        for bid in self.ids():
            meta = self._meta.get(bid) or {}
            store = self._stores.get(bid)
            try:
                count = len(store.state["items"]) if store else len(self.get(bid).state["items"])
            except Exception:
                count = 0
            out.append({"id": bid, "name": meta.get("name") or bid,
                        "created": meta.get("created"), "cards": count,
                        "main": bid == "main"})
        return out

    def create(self, name):
        base = self.slugify(name)
        bid = base
        i = 2
        while bid in self.ids():
            bid = base + "-" + str(i)
            i += 1
        self._meta[bid] = {"name": str(name).strip()[:80] or bid, "created": time.time()}
        self._save_meta()
        self.get(bid)
        return bid

    def rename(self, board_id, name):
        bid = self.sanitize(board_id)
        if bid not in self.ids():
            raise ValueError("no such board")
        name = str(name or "").strip()[:80]
        if not name:
            raise ValueError("name required")
        self._meta.setdefault(bid, {"created": time.time()})
        self._meta[bid]["name"] = name
        self._save_meta()
        return bid

    def duplicate(self, board_id, name=None):
        src_id = self.sanitize(board_id)
        src = self.get(src_id)
        new_id = self.create(name or (self._meta.get(src_id, {}).get("name") or src_id) + " copy")
        dst = self.get(new_id)
        dst.state["items"] = copy.deepcopy(src.state["items"])
        dst.state["view"] = dict(src.state["view"])
        dst.state["seeded"] = True
        dst._write_snapshot()
        return new_id

    def delete(self, board_id):
        bid = self.sanitize(board_id)
        if bid == "main":
            raise ValueError("the main board cannot be deleted")
        store = self._stores.pop(bid, None)
        if store is not None:
            try:
                store.db.close()
            except Exception:
                pass
        self._meta.pop(bid, None)
        self._save_meta()
        data_dir = self.root / bid
        if data_dir.is_dir():
            shutil.rmtree(data_dir)
        for suffix in ("-wal", "-shm"):
            try:
                (self.root / (bid + suffix)).unlink()
            except OSError:
                pass
        return True

    def export_json(self, board_id):
        store = self.get(self.sanitize(board_id))
        assets = {}
        for c in store.state["items"].values():
            if c["type"] == "image":
                src = (c.get("data") or {}).get("src", "")
                name = src.split("/")[-1]
                p = ASSETS / name
                if p.is_file() and name not in assets:
                    assets[name] = base64.b64encode(p.read_bytes()).decode()
        return json.dumps({
            "atelier": 1,
            "board": self.sanitize(board_id),
            "name": (self._meta.get(self.sanitize(board_id)) or {}).get("name"),
            "exported": time.time(),
            "view": store.state["view"],
            "items": store.state["items"],
            "assets": assets,
        }, indent=2)

    def import_json(self, data, target_name=None):
        try:
            payload = json.loads(data) if isinstance(data, str) else data
            if not isinstance(payload, dict) or payload.get("atelier") != 1:
                raise ValueError("not an atelier archive")
            items = payload.get("items") or {}
            if isinstance(items, list):
                items = {str(c.get("id")): c for c in items}
            if not isinstance(items, dict):
                raise ValueError("bad items")
        except (ValueError, TypeError, AttributeError) as e:
            raise ValueError("bad archive: %s" % e)
        for name, b64 in (payload.get("assets") or {}).items():
            if re.match(r"^[\w.-]+$", name):
                try:
                    (ASSETS / name).write_bytes(base64.b64decode(b64))
                except Exception:
                    pass
        bid = self.create(target_name or payload.get("name") or payload.get("board") or "imported board")
        store = self.get(bid)
        store.state["items"] = copy.deepcopy(items)
        store.state["view"] = dict(payload.get("view") or {"x": 0.0, "y": 0.0, "z": 1.0})
        store.state["seeded"] = True
        store._write_snapshot()
        return {"board": bid, "items": len(items)}
