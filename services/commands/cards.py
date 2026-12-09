"""Card CRUD commands and board.clear."""

from ._base import (CARD_MIN, CARD_SHAPE, CARD_TYPES, DEFAULT_SIZE, CommandError, command,
                    inv, new_id, _num, _ids)


@command(
    "card.create",
    "Create a card. Server assigns the id unless one is given.",
    {"type": "object", "required": ["card"], "properties": {"card": CARD_SHAPE}},
)
def card_create(ctx, payload):
    spec = payload.get("card")
    if not isinstance(spec, dict):
        raise CommandError("card object required")
    ctype = spec.get("type")
    if ctype not in CARD_TYPES:
        raise CommandError("unknown card type: %r" % (ctype,))
    cid = str(spec.get("id") or new_id())
    if cid in ctx.state["items"]:
        raise CommandError("card already exists: %s" % cid, 409)
    dw, dh = DEFAULT_SIZE[ctype]
    w = max(CARD_MIN[0], _num(spec.get("w"), "w", dw))
    h = max(CARD_MIN[1], _num(spec.get("h"), "h", dh))
    meta = dict(spec.get("meta") or {})
    meta.setdefault("created_by", ctx.actor)
    card = {
        "id": cid,
        "type": ctype,
        "x": _num(spec.get("x"), "x", 0.0),
        "y": _num(spec.get("y"), "y", 0.0),
        "w": w,
        "h": h,
        "title": str(spec.get("title") or ctype),
        "data": dict(spec.get("data") or {}),
        "meta": meta,
    }
    ctx.state["items"][cid] = card
    ctx.emit("card.create", {"card": card}, [inv("card.delete", {"ids": [cid]})])
    return {"id": cid}


@command(
    "card.update",
    "Patch card fields. data and meta are shallow-merged; pass \"remove\" to drop data keys.",
    {
        "type": "object",
        "required": ["id"],
        "properties": {
            "id": {"type": "string"},
            "title": {"type": "string"},
            "x": {"type": "number"},
            "y": {"type": "number"},
            "w": {"type": "number"},
            "h": {"type": "number"},
            "data": {"type": "object"},
            "meta": {"type": "object"},
            "remove": {"type": "array", "items": {"type": "string"}},
        },
    },
)
def card_update(ctx, payload):
    card = ctx.card(payload.get("id"))
    restore = {"id": card["id"]}
    changed = False
    for field in ("title", "x", "y", "w", "h"):
        if field in payload:
            value = payload[field]
            if field in ("x", "y", "w", "h"):
                value = _num(value, field)
                if field == "w":
                    value = max(CARD_MIN[0], value)
                if field == "h":
                    value = max(CARD_MIN[1], value)
            else:
                value = str(value)
            if card.get(field) != value:
                restore[field] = card.get(field)
                card[field] = value
                changed = True
    for field in ("data", "meta"):
        patch = payload.get(field)
        if not isinstance(patch, dict) or not patch:
            continue
        target = card.setdefault(field, {})
        old = {k: target.get(k) for k in patch if k in target}
        absent = [k for k in patch if k not in target]
        if field == "data":
            for key, value in patch.items():
                if target.get(key) != value:
                    target[key] = value
                    changed = True
            if absent and "remove" not in restore:
                restore["remove"] = absent
        else:
            for key, value in patch.items():
                if target.get(key) != value:
                    target[key] = value
                    changed = True
        restore[field] = old
    for key in payload.get("remove") or []:
        if key in card.get("data", {}):
            restore.setdefault("data", {})[key] = card["data"].pop(key)
            changed = True
    if not changed:
        return {"id": card["id"], "changed": False}
    ctx.emit("card.update", {"id": card["id"], **{k: v for k, v in payload.items() if k != "id"}},
             [inv("card.update", restore)])
    return {"id": card["id"], "changed": True}


@command(
    "card.move",
    "Move one or more cards. Absolute x/y or relative dx/dy.",
    {
        "type": "object",
        "properties": {
            "ids": {"type": "array", "items": {"type": "string"}},
            "id": {"type": "string"},
            "x": {"type": "number"},
            "y": {"type": "number"},
            "dx": {"type": "number"},
            "dy": {"type": "number"},
        },
    },
)
def card_move(ctx, payload):
    ids = _ids(payload)
    dx = _num(payload.get("dx"), "dx", 0.0)
    dy = _num(payload.get("dy"), "dy", 0.0)
    ax = _num(payload.get("x"), "x")
    ay = _num(payload.get("y"), "y")
    moves = []
    for cid in ids:
        card = ctx.card(cid)
        ox, oy = card["x"], card["y"]
        x = round(ax if ax is not None else ox + dx, 1)
        y = round(ay if ay is not None else oy + dy, 1)
        card["x"], card["y"] = x, y
        moves.append({"id": cid, "x": x, "y": y})
        ctx.emit("card.move", {"id": cid, "x": x, "y": y},
                 [inv("card.move", {"id": cid, "x": ox, "y": oy})])
    return {"moves": moves}


@command(
    "card.resize",
    "Resize one or more cards. Absolute w/h or relative dw/dh.",
    {
        "type": "object",
        "properties": {
            "ids": {"type": "array", "items": {"type": "string"}},
            "id": {"type": "string"},
            "w": {"type": "number"},
            "h": {"type": "number"},
            "dw": {"type": "number"},
            "dh": {"type": "number"},
        },
    },
)
def card_resize(ctx, payload):
    ids = _ids(payload)
    dwv = _num(payload.get("dw"), "dw", 0.0)
    dhv = _num(payload.get("dh"), "dh", 0.0)
    aw = _num(payload.get("w"), "w")
    ah = _num(payload.get("h"), "h")
    sizes = []
    for cid in ids:
        card = ctx.card(cid)
        ow, oh = card["w"], card["h"]
        w = round(max(CARD_MIN[0], aw if aw is not None else ow + dwv), 1)
        h = round(max(CARD_MIN[1], ah if ah is not None else oh + dhv), 1)
        card["w"], card["h"] = w, h
        sizes.append({"id": cid, "w": w, "h": h})
        ctx.emit("card.resize", {"id": cid, "w": w, "h": h},
                 [inv("card.resize", {"id": cid, "w": ow, "h": oh})])
    return {"sizes": sizes}


@command(
    "card.delete",
    "Delete one or more cards.",
    {
        "type": "object",
        "properties": {
            "ids": {"type": "array", "items": {"type": "string"}},
            "id": {"type": "string"},
        },
    },
)
def card_delete(ctx, payload):
    ids = _ids(payload)
    cards = [ctx.card(cid) for cid in ids]
    inverse = [inv("card.create", {"card": dict(c)}) for c in cards]
    for card in cards:
        ctx.state["items"].pop(card["id"], None)
    ctx.emit("card.delete", {"ids": [c["id"] for c in cards]}, inverse)
    return {"ids": [c["id"] for c in cards]}


@command(
    "board.clear",
    "Delete every card on the board.",
    {"type": "object", "properties": {}},
    undoable=True,
)
def board_clear(ctx, payload):
    cards = [dict(c) for c in ctx.state["items"].values()]
    ctx.state["items"] = {}
    inverse = [inv("card.create", {"card": c}) for c in cards]
    ctx.emit("board.clear", {}, inverse)
    return {"deleted": len(cards)}
