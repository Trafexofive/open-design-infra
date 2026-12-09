"""Shared command infrastructure: registry, decorator, context, helpers."""

import uuid

CARD_TYPES = ("note", "image", "swatch", "garment", "sketch", "gen", "spec", "frame", "schematic")
CARD_MIN = (120, 80)
DEFAULT_SIZE = {
    "note": (240, 180),
    "image": (280, 220),
    "swatch": (300, 110),
    "garment": (260, 300),
    "sketch": (320, 260),
    "gen": (340, 230),
    "spec": (460, 340),
    "frame": (360, 120),
    "schematic": (360, 260),
}

REGISTRY = {}


class CommandError(Exception):
    """Rejected command. code is the HTTP status the caller should see."""

    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


def command(name, description, schema, undoable=True, kind="board"):
    def register(fn):
        REGISTRY[name] = {
            "name": name,
            "description": description,
            "schema": schema,
            "undoable": undoable,
            "kind": kind,
            "apply": fn,
        }
        return fn
    return register


def new_id(prefix="c"):
    return prefix + uuid.uuid4().hex[:10]


def inv(type_, payload):
    return {"type": type_, "payload": payload}


class Ctx:
    """Mutable context handed to a command."""

    def __init__(self, state, actor, replay=False, gen=None):
        self.state = state
        self.actor = actor
        self.replay = replay
        self.gen = gen
        self.events = []

    def emit(self, type_, payload, inverse=None):
        self.events.append((type_, payload, list(inverse) if inverse else None))

    def card(self, cid):
        card = self.state["items"].get(str(cid))
        if card is None:
            raise CommandError("no such card: %s" % cid, 404)
        return card


def _num(value, field, default=None):
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        raise CommandError("%s must be a number" % field)


def _ids(payload):
    ids = payload.get("ids")
    if ids is None:
        single = payload.get("id")
        if single is None:
            raise CommandError("ids required")
        ids = [single]
    if isinstance(ids, (str, int)):
        ids = [ids]
    if not isinstance(ids, list) or not ids:
        raise CommandError("ids must be a non-empty list")
    return [str(i) for i in ids]


CARD_SHAPE = {
    "type": "object",
    "required": ["type"],
    "properties": {
        "id": {"type": "string", "description": "server assigns one when absent"},
        "type": {"enum": list(CARD_TYPES)},
        "x": {"type": "number"},
        "y": {"type": "number"},
        "w": {"type": "number"},
        "h": {"type": "number"},
        "title": {"type": "string"},
        "data": {"type": "object", "description": "type-specific payload (text, src, strokes, prompt...)"},
        "meta": {"type": "object", "description": "created_by, run, pinned, killed, gen provenance"},
    },
}


def get(name):
    spec = REGISTRY.get(name)
    if spec is None:
        raise CommandError("unknown command: %s" % name, 404)
    return spec


def catalog():
    return [
        {
            "name": spec["name"],
            "description": spec["description"],
            "schema": spec["schema"],
            "undoable": spec["undoable"],
            "kind": spec["kind"],
        }
        for spec in REGISTRY.values()
    ]


def apply_cmd(ctx, name, payload):
    if not isinstance(payload, dict):
        raise CommandError("payload must be an object")
    return get(name)["apply"](ctx, payload)
