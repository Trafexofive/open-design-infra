"""Agent tool-calling loop against the AGENT_* endpoint.

Cheap board ops apply immediately (undoable, actor=agent). Spend ops (gen.run)
are intercepted as proposals and never auto-execute. board.read returns a
compact scene graph; image.describe/critique route to VISION_*. Runs are
persisted (goal, tool calls, results, tokens/cost) for inspection and replay.
"""

import json
import uuid

from ..commands import CommandError, catalog
from ..config import CFG

SYSTEM = (
    "You are the atelier agent operating on a shared infinite design canvas. "
    "Rules: call board.read first. Cheap board ops (card.create/update/move/"
    "resize/delete, board.clear) apply immediately and are undoable. gen.run "
    "costs money: never call it unless the user explicitly asks for images; if "
    "asked, call it once and state the cost. Read taste signals from the board "
    "(pinned/killed cards, notes, palettes) and respect them. Never finalize a "
    "spec without a human pin; you propose, the human decides. Be terse: when "
    "finished, summarize what you changed in one or two sentences."
)


def tool_schemas():
    tools = []
    for c in catalog():
        tools.append({"type": "function", "function": {
            "name": c["name"], "description": c["description"], "parameters": c["schema"]}})
    tools.append({"type": "function", "function": {
        "name": "board.read",
        "description": "Read a compact scene graph of the board (cards, types, positions, text, no image bytes).",
        "parameters": {"type": "object", "properties": {}}}})
    tools.append({"type": "function", "function": {
        "name": "board.search",
        "description": "Search the board for cards whose title or text matches a query.",
        "parameters": {"type": "object", "required": ["q"], "properties": {"q": {"type": "string"}}}}})
    tools.append({"type": "function", "function": {
        "name": "image.describe",
        "description": "Describe an image on the board via the vision model.",
        "parameters": {"type": "object", "required": ["assets"], "properties": {
            "assets": {"type": "array", "items": {"type": "string"}},
            "prompt": {"type": "string"}}}}})
    tools.append({"type": "function", "function": {
        "name": "image.critique",
        "description": "Critique an image against a brief via the vision model.",
        "parameters": {"type": "object", "required": ["assets", "brief"], "properties": {
            "assets": {"type": "array", "items": {"type": "string"}},
            "brief": {"type": "string"}}}}})
    tools.append({"type": "function", "function": {
        "name": "layout.arrange",
        "description": "Arrange cards into a grid.",
        "parameters": {"type": "object", "properties": {
            "ids": {"type": "array", "items": {"type": "string"}},
            "cols": {"type": "integer"}, "gap": {"type": "integer"}}}}})
    return tools


def _board_search(store, q):
    q = (q or "").lower()
    out = []
    for c in store.scene_graph()["cards"]:
        hay = (c["title"] + " " + c["text"]).lower()
        if q in hay:
            out.append(c)
    return {"cards": out, "count": len(out)}


def _layout(store, args, actor):
    ids = args.get("ids") or list(store.state["items"].keys())
    cols = max(1, int(args.get("cols") or 4))
    gap = int(args.get("gap") or 24)
    moves = []
    for i, cid in enumerate(ids):
        if str(cid) not in store.state["items"]:
            continue
        x = (i % cols) * (320 + gap)
        y = (i // cols) * (240 + gap)
        moves.append({"id": cid, "x": x, "y": y})
        store.apply("card.move", {"id": cid, "x": x, "y": y}, actor=actor)
    return {"moves": moves, "arranged": len(moves)}


_CATALOG = None


def catalog_names():
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = set(c["name"] for c in catalog())
    return _CATALOG


class AgentLoop:
    def __init__(self, store, chat, vision):
        self.store = store
        self.chat = chat
        self.vision = vision

    def run(self, goal, actor="agent", run_id=None):
        run_id = run_id or uuid.uuid4().hex[:12]
        self.store.agent_run_start(run_id, goal, actor)
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": goal}]
        log = []
        tokens = 0
        cost = 0.0
        summary = ""
        try:
            for step in range(CFG.agent_max_steps):
                if self.store.agent_run_cancelled(run_id):
                    self.store.agent_run_finish(run_id, log, "cancelled", tokens, cost, "cancelled")
                    return {"run": run_id, "status": "cancelled", "summary": "cancelled", "steps": len(log)}
                resp = self.chat.complete(messages, tool_schemas())
                usage = resp.get("usage") or {}
                tokens += int(usage.get("total_tokens") or 0)
                cost += float(usage.get("cost") or 0)
                msg = resp["message"]
                messages.append(msg)
                log.append({"step": step, "assistant": msg, "finish": resp.get("finish_reason")})
                tool_calls = msg.get("tool_calls") or []
                if not tool_calls:
                    summary = msg.get("content") or ""
                    break
                for tc in tool_calls:
                    name = tc["function"]["name"]
                    try:
                        args = json.loads(tc["function"].get("arguments") or "{}")
                    except ValueError:
                        args = {}
                    result = self._execute(name, args, actor, run_id)
                    messages.append({"role": "tool", "tool_call_id": tc["id"],
                                     "content": json.dumps(result)})
                    log.append({"tool": name, "args": args, "result": result})
            else:
                summary = messages[-1].get("content") or ""
        except Exception as e:
            self.store.agent_run_finish(run_id, log, str(e), tokens, cost, "failed")
            return {"run": run_id, "status": "failed", "error": str(e), "summary": str(e)}
        self._make_frame(run_id, summary, actor)
        self.store.agent_run_finish(run_id, log, summary, tokens, cost)
        return {"run": run_id, "status": "done", "summary": summary,
                "steps": len(log), "tokens": tokens, "cost": cost}

    def _make_frame(self, run_id, summary, actor):
        children = [cid for cid, c in self.store.state["items"].items()
                    if (c.get("meta") or {}).get("agent_run") == run_id]
        if not children:
            return
        items = self.store.state["items"]
        xs = [items[cid]["x"] for cid in children]
        ys = [items[cid]["y"] for cid in children]
        x = min(xs) - 380 if min(xs) > 380 else min(xs)
        frame = {"type": "frame", "x": x, "y": min(ys), "w": 360, "h": 120,
                 "title": "agent run " + run_id[:6],
                 "data": {"children": children, "collapsed": True, "summary": summary or ""}}
        self.store.apply("card.create", {"card": frame}, actor=actor)

    def _proposal_place(self):
        items = list(self.store.state["items"].values())
        if not items:
            return {"x": 0, "y": 0}
        maxx = max(c["x"] + c.get("w", 0) for c in items)
        miny = min(c["y"] for c in items)
        return {"x": maxx + 40, "y": miny}

    def _est_cost(self, args):
        try:
            n = int(args.get("n") or 1)
        except (TypeError, ValueError):
            n = 1
        model = args.get("model") or CFG.imagegen.model
        unit = self.store.last_cost(model) if hasattr(self.store, "last_cost") else 0.0
        return round(unit * max(1, n), 4) if unit else 0.0
    def _propose_gen(self, args, actor, run_id):
        p = self._proposal_place()
        card = {
            "type": "gen", "x": p["x"], "y": p["y"], "w": 340, "h": 230,
            "title": "agent proposal",
            "data": {"p": args.get("prompt", ""), "n": int(args.get("n") or 1), "m": args.get("model", "")},
            "meta": {"proposed_by": actor, "agent_run": run_id, "est_cost": self._est_cost(args)},
        }
        r = self.store.apply("card.create", {"card": card}, actor=actor)
        return {"proposed": True, "card": r["result"]["id"],
                "note": "created a generation card on the canvas; a human must click Generate to spend. Do not call gen.run again."}

    def _execute(self, name, args, actor, run_id):
        if name == "board.read":
            return self.store.scene_graph()
        if name == "board.search":
            return _board_search(self.store, args.get("q"))
        if name in ("image.describe", "image.critique"):
            assets = [str(a) for a in (args.get("assets") or [])][:4]
            if not assets:
                return {"error": "assets required"}
            prompt = args.get("brief") or args.get("prompt") or "Describe this image."
            text, usage = self.vision.ask(assets, prompt)
            return {"text": text, "usage": usage}
        if name == "layout.arrange":
            return _layout(self.store, args, actor)
        if name == "gen.run":
            return self._propose_gen(args, actor, run_id)
        if name == "gen.batch":
            return {"proposed": True,
                    "note": "image batch costs money; describe the prompts and let the human run gen.batch. Do not call gen.batch again."}
        if name in catalog_names():
            if name == "card.create" and isinstance(args.get("card"), dict):
                meta = dict(args["card"].get("meta") or {})
                meta["agent_run"] = run_id
                args["card"]["meta"] = meta
            try:
                return self.store.apply(name, args, actor=actor)
            except CommandError as e:
                return {"error": str(e), "code": e.code}
        return {"error": "unknown tool: %s" % name}
