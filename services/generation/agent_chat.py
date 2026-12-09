"""Agent chat engine: OpenAI tool-calling completions."""

from ._http import ProviderError, _post


class AgentChat:
    """OpenAI tool-calling chat for the agent loop."""

    def __init__(self, cfg):
        self.cfg = cfg

    def complete(self, messages, tools=None):
        base, key, model = self.cfg.agent.with_model(None)
        if not key:
            raise ProviderError("no agent key configured", 400)
        body = {"model": model, "messages": messages}
        if tools:
            body["tools"] = tools
        status, j = _post(base, "/chat/completions", body, key, self.cfg.agent.timeout, self.cfg.agent.extra_headers)
        try:
            choice = j["choices"][0]
        except (KeyError, IndexError):
            raise ProviderError("no choices in agent response: %s" % str(j)[:300])
        return {
            "message": choice.get("message", {}),
            "finish_reason": choice.get("finish_reason"),
            "usage": j.get("usage") or {},
        }
