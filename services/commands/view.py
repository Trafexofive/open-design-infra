"""Viewport command."""

from ._base import command, _num


@command(
    "view.set",
    "Persist the viewport (pan/zoom). Not undoable.",
    {
        "type": "object",
        "properties": {"x": {"type": "number"}, "y": {"type": "number"}, "z": {"type": "number"}},
    },
    undoable=False,
    kind="view",
)
def view_set(ctx, payload):
    view = ctx.state.setdefault("view", {"x": 0.0, "y": 0.0, "z": 1.0})
    z = _num(payload.get("z"), "z", view.get("z", 1.0))
    view["x"] = _num(payload.get("x"), "x", view.get("x", 0.0))
    view["y"] = _num(payload.get("y"), "y", view.get("y", 0.0))
    view["z"] = min(3.0, max(0.1, z))
    ctx.emit("view.set", {"x": view["x"], "y": view["y"], "z": view["z"]}, None)
    return {"view": dict(view)}
