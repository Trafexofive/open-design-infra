"""Vision engine: image -> text critique/description."""

from ._http import ProviderError, _post, _refs_payload


class VisionEngine:
    """Text-out vision calls for describe/critique."""

    def __init__(self, cfg):
        self.cfg = cfg

    def ask(self, asset_names, prompt):
        base, key, model = self.cfg.vision.with_model(None)
        if not key:
            raise ProviderError("no vision key configured", 400)
        content = [{"type": "text", "text": prompt}]
        content += _refs_payload(asset_names, self.cfg.data / "assets")
        body = {"model": model, "messages": [{"role": "user", "content": content}]}
        status, j = _post(base, "/chat/completions", body, key, self.cfg.vision.timeout, self.cfg.vision.extra_headers)
        try:
            msg = j["choices"][0]["message"]
        except (KeyError, IndexError):
            raise ProviderError("no choices in vision response: %s" % str(j)[:300])
        content = msg.get("content")
        if isinstance(content, list):
            text = " ".join(p.get("text", "") for p in content if isinstance(p, dict))
        else:
            text = content or ""
        return text, j.get("usage") or {}


