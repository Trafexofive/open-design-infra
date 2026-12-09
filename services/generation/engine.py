"""Image generation engine: chat-modalities and /images/generations modes."""

import hashlib
import json
import time

from ._http import (ProviderError, _decode_b64, _extract_images, _image_to_bytes,
                    _post, _refs_payload, _save, _usage_cost)


class GenerationEngine:
    def __init__(self, cfg):
        self.cfg = cfg
        self.assets = cfg.data / "assets"
        self.cache_dir = cfg.data / "gen_cache"
        self.assets.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def cache_key(self, prompt, refs, model, n):
        canon = json.dumps(
            {"prompt": prompt, "refs": sorted(refs), "model": model, "n": n,
             "size": self.cfg.imagegen_size, "mode": self.cfg.imagegen_mode},
            sort_keys=True,
        )
        return hashlib.sha256(canon.encode()).hexdigest()[:32]

    def cache_lookup(self, key):
        if not self.cfg.cache:
            return None
        entry = self.cache_dir / (key + ".json")
        if not entry.is_file():
            return None
        try:
            data = json.loads(entry.read_text())
            names = [n for n in data.get("assets", []) if (self.assets / n).is_file()]
            return names or None
        except (ValueError, OSError):
            return None

    def cache_store(self, key, names, extra):
        (self.cache_dir / (key + ".json")).write_text(json.dumps({"assets": names, **extra}))

    def generate(self, prompt, refs, n, model, parent=None, actor="human"):
        """Run one generation. Returns a dict, never raises (errors collected).

        {assets:[filenames], errors:[str], cache_hit:bool, cost:float, usage:{},
         model, run_ts}
        """
        base, key, model = self.cfg.imagegen.with_model(model)
        if not key:
            return {"assets": [], "errors": ["no imagegen key configured"], "cache_hit": False,
                    "cost": 0.0, "usage": {}, "model": model, "run_ts": time.time()}
        k = self.cache_key(prompt, refs, model, n)
        cached = self.cache_lookup(k)
        if cached is not None:
            return {"assets": cached, "errors": [], "cache_hit": True, "cost": 0.0,
                    "usage": {}, "model": model, "run_ts": time.time(), "cache_key": k}

        start = time.time()
        try:
            if self.cfg.imagegen_mode == "images":
                names, usage = self._gen_images(base, key, model, prompt, refs, n)
            else:
                names, usage = self._gen_chat(base, key, model, prompt, refs, n)
        except ProviderError as e:
            return {"assets": [], "errors": [str(e)], "cache_hit": False, "cost": 0.0,
                    "usage": {}, "model": model, "run_ts": time.time(), "cache_key": k}

        errors = []
        assets = []
        for raw in names:
            try:
                assets.append(_save(raw, self.assets))
            except Exception as e:
                errors.append("save failed: %s" % e)

        cost = _usage_cost(usage)
        if assets:
            self.cache_store(k, assets, {"prompt": prompt, "model": model, "ts": start, "parent": parent})
            self._write_sidecars(assets, prompt, refs, model, parent, k, actor, usage)
        return {"assets": assets, "errors": errors, "cache_hit": False, "cost": cost,
                "usage": usage, "model": model, "run_ts": start, "cache_key": k}

    def _gen_chat(self, base, key, model, prompt, refs, n):
        content = [{"type": "text", "text": prompt}]
        content += _refs_payload(refs, self.assets)
        # n>1: parallel requests in a thread pool; for simplicity and determinism
        # we make one request per image but reuse the same content.
        out, usage = [], {}
        for _ in range(n):
            body = {"model": model, "messages": [{"role": "user", "content": content}],
                    "modalities": ["image", "text"]}
            status, j = _post(base, "/chat/completions", body, key, self.cfg.imagegen.timeout, self.cfg.imagegen.extra_headers)
            if "choices" not in j:
                raise ProviderError("no choices in response: %s" % str(j)[:300])
            msg = j["choices"][0].get("message", {})
            urls = _extract_images(msg)
            if not urls:
                raise ProviderError("no image returned: %s" % str(msg.get("content"))[:200])
            for u in urls:
                out.append(_image_to_bytes(u))
            if j.get("usage"):
                usage = j["usage"]
        return out, usage

    def _gen_images(self, base, key, model, prompt, refs, n):
        if refs:
            raise ProviderError("images-endpoint mode does not accept reference images")
        body = {"model": model, "prompt": prompt, "n": n, "size": self.cfg.imagegen_size,
                "response_format": "b64_json"}
        status, j = _post(base, "/images/generations", body, key, self.cfg.imagegen.timeout, self.cfg.imagegen.extra_headers)
        data = j.get("data") or []
        out = []
        for item in data:
            if item.get("b64_json"):
                raw, _ = _decode_b64("image/png", item["b64_json"])
                out.append(raw)
            elif item.get("url"):
                out.append(_image_to_bytes(item["url"]))
        if not out:
            raise ProviderError("images endpoint returned no data: %s" % str(j)[:300])
        return out, j.get("usage") or {}

    def _write_sidecars(self, names, prompt, refs, model, parent, key, actor, usage):
        ts = time.time()
        for name in names:
            rec = {
                "asset": name,
                "prompt": prompt,
                "model": model,
                "refs": list(refs),
                "parent": parent,
                "actor": actor,
                "ts": ts,
                "cache_key": key,
                "params": {"n": 1, "size": self.cfg.imagegen_size, "mode": self.cfg.imagegen_mode},
                "usage": usage,
            }
            sidecar = self.assets / (name.rsplit(".", 1)[0] + ".json")
            sidecar.write_text(json.dumps(rec, indent=2))
