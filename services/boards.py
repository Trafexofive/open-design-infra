"""Board registry: one Store per board id, lazily created. Main board lives at
data/ (shares assets/gen_cache); extra boards live under data/boards/<id>/."""

import base64
import copy
import json
import re
import shutil

from .config import CFG, ASSETS
from .store import Store


class Boards:
    def __init__(self, engine):
        self.engine = engine
        self.root = CFG.data / "boards"
        self.root.mkdir(parents=True, exist_ok=True)
        self._stores = {}

    @staticmethod
    def sanitize(board_id):
        return re.sub(r"[^\w-]", "", str(board_id or ""))[:64] or "main"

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
        return store

    def list(self):
        names = {"main"}
        for d in self.root.iterdir():
            if d.is_dir():
                names.add(d.name)
        return sorted(names)

    def duplicate(self, board_id):
        src = self.get(self.sanitize(board_id))
        base = self.sanitize(board_id) + "-copy"
        new_id = base
        i = 2
        while new_id in self.list():
            new_id = base + str(i)
            i += 1
        data_dir = self.root / new_id
        data_dir.mkdir(parents=True, exist_ok=True)
        dst = Store(data_dir=data_dir, engine=self.engine, seed=False)
        dst.state["items"] = copy.deepcopy(src.state["items"])
        dst.state["view"] = dict(src.state["view"])
        dst.state["seeded"] = True
        dst._write_snapshot()
        self._stores[new_id] = dst
        return new_id

    def archive(self, board_id):
        bid = self.sanitize(board_id)
        if bid == "main":
            raise ValueError("cannot archive the main board")
        src = self.root / bid
        if not src.is_dir():
            return False
        shutil.move(str(src), str(self.root / ("." + bid + "-archived")))
        self._stores.pop(bid, None)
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
            "view": store.state["view"],
            "items": store.state["items"],
            "assets": assets,
        }, indent=2)

    def import_json(self, data, target="main"):
        try:
            payload = json.loads(data) if isinstance(data, str) else data
            if payload.get("atelier") != 1:
                raise ValueError("not an atelier archive")
            items = payload.get("items") or {}
            if isinstance(items, list):
                items = {str(c.get("id")): c for c in items}
        except (ValueError, TypeError, AttributeError) as e:
            raise ValueError("bad archive: %s" % e)
        # write assets first
        for name, b64 in (payload.get("assets") or {}).items():
            if re.match(r"^[\w.-]+$", name):
                try:
                    (ASSETS / name).write_bytes(base64.b64decode(b64))
                except Exception:
                    pass
        store = self.get(target)
        store.state["items"] = copy.deepcopy(items)
        store.state["view"] = dict(payload.get("view") or {"x": 0.0, "y": 0.0, "z": 1.0})
        store.state["seeded"] = True
        store._write_snapshot()
        return {"board": self.sanitize(target), "items": len(items)}
