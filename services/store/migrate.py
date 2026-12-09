"""v0 board.json migration: items list -> dict, v -> view."""

import json


def migrate_v0(raw):
    state = json.loads(raw)
    items = state.get("items")
    if isinstance(items, list):
        by_id = {}
        for it in items:
            by_id[str(it.get("id"))] = it
        items = by_id
    elif not isinstance(items, dict):
        items = {}
    view = state.get("view") or state.get("v") or {"x": 0.0, "y": 0.0, "z": 1.0}
    return {
        "items": items,
        "view": {"x": float(view.get("x", 0)), "y": float(view.get("y", 0)), "z": float(view.get("z", 1))},
        "n": int(state.get("n") or (max([int(i) for i in items] or [0]) + 1)),
        "seeded": bool(state.get("seeded")),
    }
