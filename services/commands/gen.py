"""Spend command: gen.run delegates to the generation engine via ctx.gen."""

from ._base import CommandError, command


@command(
    "gen.run",
    "Generate images from a prompt. Spends money; subject to caps and cache.",
    {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "prompt": {"type": "string"},
            "refs": {"type": "array", "items": {"type": "string"}, "description": "asset filenames"},
            "n": {"type": "integer", "minimum": 1},
            "model": {"type": "string"},
            "parent": {"type": "string", "description": "gen card id that owns this run"},
            "place": {
                "type": "object",
                "properties": {"x": {"type": "number"}, "y": {"type": "number"}},
                "description": "world position for the first result; results tile right",
            },
            "actor": {"type": "string"},
        },
    },
    undoable=False,
    kind="spend",
)
def gen_run(ctx, payload):
    prompt = str(payload.get("prompt") or "").strip()
    if not prompt:
        raise CommandError("prompt required")
    try:
        n = int(payload.get("n") or 1)
    except (TypeError, ValueError):
        raise CommandError("n must be an integer")
    n = max(1, min(n, 4))
    refs = [str(r) for r in (payload.get("refs") or [])][:4]
    model = str(payload.get("model") or "").strip()
    parent = str(payload.get("parent") or "").strip() or None
    if ctx.replay:
        return {"skipped": "replay"}
    if ctx.gen is None:
        raise CommandError("generation is not wired up on this server", 503)
    run = ctx.gen.submit(
        prompt=prompt,
        refs=refs,
        n=n,
        model=model or None,
        parent=parent,
        actor=payload.get("actor") or ctx.actor,
        place=payload.get("place") or {},
    )
    return {"run": run}

@command(
    "gen.batch",
    "Generate a batch of images (one per prompt) landing in a collapsed frame.",
    {
        "type": "object",
        "required": ["prompts"],
        "properties": {
            "prompts": {"type": "array", "items": {"type": "string"}, "description": "up to 20 prompts"},
            "model": {"type": "string"},
            "place": {"type": "object", "properties": {"x": {"type": "number"}, "y": {"type": "number"}}},
            "actor": {"type": "string"},
        },
    },
    undoable=False,
    kind="spend",
)
def gen_batch(ctx, payload):
    prompts = payload.get("prompts")
    if not isinstance(prompts, list) or not prompts:
        raise CommandError("prompts must be a non-empty list")
    model = str(payload.get("model") or "").strip()
    if ctx.replay:
        return {"skipped": "replay"}
    if ctx.gen is None:
        raise CommandError("generation is not wired up on this server", 503)
    run = ctx.gen.submit_batch(
        prompts=prompts,
        model=model or None,
        actor=payload.get("actor") or ctx.actor,
        place=payload.get("place") or {},
    )
    return {"run": run}
