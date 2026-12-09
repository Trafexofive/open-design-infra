"""Reusable template & fabric library, persisted to data/library.json.

A template is a saved card (type + title + data) with a display name, a kind
('card' | 'fabric'), and tags. Inserting is a client action (POST /api/cmd
card.create with the saved card), so the library stays decoupled from the board.
"""

import json
import threading
import time
import uuid

from .config import CFG

_PATH = None
_LOCK = threading.Lock()


def _path():
    global _PATH
    if _PATH is None:
        _PATH = CFG.data / "library.json"
    return _PATH


def _load():
    p = _path()
    if p.is_file():
        try:
            data = json.loads(p.read_text())
            if isinstance(data, dict) and isinstance(data.get("templates"), list):
                return data
        except (ValueError, OSError):
            pass
    return {"templates": []}


def _save(data):
    _path().write_text(json.dumps(data, indent=2))


def list_templates(kind=None):
    with _LOCK:
        data = _load()
        out = data["templates"]
        if kind:
            out = [t for t in out if t.get("kind") == kind]
        return sorted(out, key=lambda t: t.get("name", "").lower())


def add(name, card, kind="card", tags=None):
    with _LOCK:
        data = _load()
        t = {
            "id": "t" + uuid.uuid4().hex[:10],
            "name": str(name or "untitled")[:80],
            "kind": kind if kind in ("card", "fabric") else "card",
            "tags": list(tags or []),
            "card": card if isinstance(card, dict) else {},
            "created": time.time(),
        }
        data["templates"].append(t)
        _save(data)
        return t


def remove(template_id):
    with _LOCK:
        data = _load()
        before = len(data["templates"])
        data["templates"] = [t for t in data["templates"] if t.get("id") != template_id]
        _save(data)
        return len(data["templates"]) < before


def get(template_id):
    for t in list_templates():
        if t.get("id") == template_id:
            return t
    return None
