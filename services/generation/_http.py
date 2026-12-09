"""Shared HTTP helpers for OpenAI-compatible provider calls."""

import base64
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

DATA_RE = re.compile(r"^data:image/([\w+.-]+);base64,(.*)$", re.S)
IMAGE_RE = re.compile(r"^image/", re.I)
MIME_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}


class ProviderError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


def _decode_b64(mime, data):
    ext = MIME_EXT.get(mime) or ("jpg" if "jpeg" in mime else "png")
    try:
        raw = base64.b64decode(data, validate=True)
    except Exception as e:
        # some providers omit padding
        try:
            raw = base64.b64decode(data + "=" * (-len(data) % 4))
        except Exception:
            raise ProviderError("bad base64 image data: %s" % e)
    return raw, ext


def _save(raw, assets):
    name = uuid.uuid4().hex[:12] + "." + (raw[:3] == b"\x89PNG" and "png" or "jpg")
    (assets / name).write_bytes(raw)
    return name


def _detect_ext(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if raw[:3] == b"GIF8":
        return "gif"
    if raw[:2] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return "jpg"


def _image_to_bytes(url):
    """Turn a data URI or http(s) URL into raw bytes."""
    if url.startswith("data:"):
        m = DATA_RE.match(url)
        if not m:
            raise ProviderError("unparseable image data URI")
        raw, _ = _decode_b64(m.group(1), m.group(2))
        return raw
    if url.startswith(("http://", "https://")):
        rq = urllib.request.Request(url, headers={"User-Agent": "atelier/0"})
        with urllib.request.urlopen(rq, timeout=120) as r:
            return r.read()
    raise ProviderError("image url is neither data URI nor http url")


def _post(base, path, payload, key, timeout, extra=None):
    body = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
    if extra:
        headers.update(extra)
    rq = urllib.request.Request(base.rstrip("/") + path, body, headers)
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf8", "replace")
            j = json.loads(detail)
            err = j.get("error")
            if isinstance(err, dict):
                detail = err.get("message") or json.dumps(err)
            elif isinstance(err, str):
                detail = err
        except Exception:
            pass
        raise ProviderError("%s %s: %s" % (e.code, e.reason, detail[:400]), 502)
    except urllib.error.URLError as e:
        raise ProviderError("network error: %s" % e.reason, 502)
    except Exception as e:
        raise ProviderError(str(e), 502)


def _refs_payload(refs, assets):
    """Asset filenames -> image_url content parts (chat mode)."""
    parts = []
    for r in refs:
        p = assets / r
        if not re.match(r"^[\w.-]+$", r) or not p.is_file():
            continue
        raw = p.read_bytes()
        mime = "image/jpeg"
        for ext, m in (("png", "image/png"), ("jpg", "image/jpeg"), ("webp", "image/webp"), ("gif", "image/gif")):
            if p.suffix == "." + ext:
                mime = m
                break
        b64 = base64.b64encode(raw).decode()
        parts.append({"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (mime, b64)}})
    return parts


def _extract_images(msg):
    """Pull image data-URIs/URLs out of a chat completion message.

    Handles OpenRouter's message.images[] and providers that put images in
    message.content as a parts array instead.
    """
    urls = []
    for im in msg.get("images") or []:
        if isinstance(im, dict):
            u = im.get("image_url", {}).get("url") if isinstance(im.get("image_url"), dict) else im.get("image_url")
            if u:
                urls.append(u)
    content = msg.get("content")
    if isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                continue
            iu = part.get("image_url") or part.get("image")
            u = iu.get("url") if isinstance(iu, dict) else iu
            if u:
                urls.append(u)
    return urls


def _usage_cost(usage):
    """Best-effort dollar cost. Returns 0 when the provider doesn't report cost.

    OpenRouter returns usage with token counts; we don't maintain a price table,
    so spend caps are only enforced when a provider reports a cost field.
    """
    if not isinstance(usage, dict):
        return 0.0
    cost = usage.get("cost") or usage.get("total_cost")
    if isinstance(cost, (int, float)):
        return float(cost)
    return 0.0


