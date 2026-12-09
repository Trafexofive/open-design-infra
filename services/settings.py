"""User settings: non-secret preferences persisted to data/settings.json.

Secrets (API keys) never live here — they are env-only. Provider status is
reported read-only (has_key + model + base). Settings affect UI defaults and
appearance; spend caps and model credentials stay env-controlled.
"""

import json
import threading

from .config import CFG

_PATH = None
_LOCK = threading.Lock()

DEFAULTS = {
    "generation": {"model": "", "size": "1024x1024", "n": 1},
    "appearance": {"accent": "#b08968", "theme": "dark"},
    "workspace": {"show_hint": True, "home_on_start": True},
}


def _path():
    global _PATH
    if _PATH is None:
        _PATH = CFG.data / "settings.json"
    return _PATH


def _load():
    p = _path()
    if p.is_file():
        try:
            data = json.loads(p.read_text())
            if isinstance(data, dict):
                return data
        except (ValueError, OSError):
            pass
    return {}


def _merge(base, override):
    out = dict(base)
    if isinstance(override, dict):
        for k, v in override.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                out[k] = _merge(base[k], v)
            else:
                out[k] = v
    return out


def get():
    with _LOCK:
        return _merge(DEFAULTS, _load())


def update(patch):
    with _LOCK:
        merged = _merge(_load(), patch or {})
        # guard against arbitrary top-level keys
        allowed = set(DEFAULTS)
        merged = {k: v for k, v in merged.items() if k in allowed}
        _path().write_text(json.dumps(merged, indent=2))
        return _merge(DEFAULTS, merged)


def provider_status():
    return {
        "agent": {"base": CFG.agent.base, "model": CFG.agent.model, "key": bool(CFG.agent.key)},
        "vision": {"base": CFG.vision.base, "model": CFG.vision.model, "key": bool(CFG.vision.key)},
        "imagegen": {"base": CFG.imagegen.base, "model": CFG.imagegen.model, "key": bool(CFG.imagegen.key),
                     "mode": CFG.imagegen_mode, "size": CFG.imagegen_size},
        "spend": {
            "max_per_run": CFG.max_per_run,
            "max_calls_per_day": CFG.max_calls_per_day,
            "max_spend_per_day": CFG.max_spend_per_day,
        },
    }


def public():
    return {"settings": get(), "provider": provider_status()}
