"""Environment configuration. Secrets come from env only and are never persisted.

Three independent OpenAI-compatible endpoint groups:

    AGENT_*      the agent loop's chat model (may be text-only)
    VISION_*     image description / critique
    IMAGEGEN_*   image generation

Each group falls back to ATELIER_* and then to OPENROUTER_API_KEY so a single-key
box still works, but any group can point at a different base URL and model.
"""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("ATELIER_DATA") or (ROOT / "data"))
ASSETS = DATA / "assets"
DB = DATA / "atelier.db"


def _env(*names, default=""):
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return default


def _num(name, default, cast=float):
    try:
        return cast(os.environ.get(name) or default)
    except (TypeError, ValueError):
        return cast(default)


class Endpoint:
    """One OpenAI-compatible endpoint group."""

    def __init__(self, prefix, default_model, default_base=None, default_key_env=None):
        self.prefix = prefix
        self.base = _env(prefix + "_BASE_URL", "ATELIER_BASE_URL",
                         default=default_base or "https://openrouter.ai/api/v1").rstrip("/")
        self.key = _env(prefix + "_API_KEY", prefix + "_KEY", "ATELIER_API_KEY",
                        default_key_env or "OPENROUTER_API_KEY")
        self.model = _env(prefix + "_MODEL", "ATELIER_MODEL", default=default_model)
        self.timeout = _num(prefix + "_TIMEOUT", 240)
        self.extra_headers = self._headers(prefix)

    def _headers(self, prefix):
        headers = {}
        raw = _env(prefix + "_EXTRA_HEADERS")
        if raw:
            try:
                headers.update(json.loads(raw))
            except ValueError:
                pass
        if "opencode.ai" in self.base:
            headers.setdefault("x-opencode-session", "atelier")
            headers.setdefault("User-Agent", "atelier/0")
        return headers

    def with_model(self, model=None):
        """Return (base, key, model) for a call, overriding the model per request."""
        return self.base, self.key, (model or self.model)

    def public(self):
        return {"base": self.base, "model": self.model, "key": bool(self.key)}


class Config:
    def __init__(self):
        DATA.mkdir(parents=True, exist_ok=True)
        ASSETS.mkdir(parents=True, exist_ok=True)
        self.db = DB
        self.board = DATA / "board.json"
        self.host = _env("ATELIER_HOST", default="127.0.0.1")
        self.port = _num("ATELIER_PORT", 8787, int)
        self.token = _env("ATELIER_TOKEN")
        self.data = DATA

        self.agent = Endpoint("AGENT", "deepseek-v4.1-flash",
                               default_base="https://opencode.ai/inference/go/openai/v1",
                               default_key_env="OPENCODE_GO_API_KEY")
        self.vision = Endpoint("VISION", "gemini-4-argon",
                               default_base="https://opencode.ai/inference/go/openai/v1",
                               default_key_env="OPENCODE_GO_API_KEY")
        self.imagegen = Endpoint("IMAGEGEN", "google/gemini-3.1-flash-lite-image",
                                 default_base="https://openrouter.ai/api/v1",
                                 default_key_env="OPENROUTER_API_KEY")

        # "chat" = POST {base}/chat/completions with modalities:["image","text"]
        # "images" = POST {base}/images/generations
        self.imagegen_mode = _env("IMAGEGEN_MODE", default="chat").lower()
        if self.imagegen_mode not in ("chat", "images"):
            self.imagegen_mode = "chat"
        self.imagegen_size = _env("IMAGEGEN_SIZE", default="1024x1024")

        self.max_per_run = _num("GEN_MAX_PER_RUN", 4, int)
        self.max_calls_per_day = _num("GEN_MAX_CALLS_PER_DAY", 120, int)
        self.max_spend_per_day = _num("GEN_MAX_SPEND_PER_DAY", 0.0)  # 0 = unlimited
        self.cache = _env("GEN_CACHE", default="1") != "0"

        self.agent_max_steps = _num("AGENT_MAX_STEPS", 24, int)
        self.agent_auto_apply = _env("AGENT_AUTO_APPLY", default="1") != "0"

    def public(self):
        return {
            "agent": self.agent.public(),
            "vision": self.vision.public(),
            "imagegen": dict(self.imagegen.public(), mode=self.imagegen_mode, size=self.imagegen_size),
            "limits": {
                "max_per_run": self.max_per_run,
                "max_calls_per_day": self.max_calls_per_day,
                "max_spend_per_day": self.max_spend_per_day,
                "cache": self.cache,
            },
        }


CFG = Config()
