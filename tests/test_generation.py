"""Generation engine tests — no network (mocked _post), no spend."""

import base64
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from services import generation
from services.generation import engine as eng_mod
from services.generation.engine import GenerationEngine

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
PNG_B64 = base64.b64encode(PNG).decode()


class FakeEndpoint:
    def __init__(self, key="test-key", model="test-model", mode="chat"):
        self.base = "http://fake"
        self.key = key
        self.model = model
        self.mode = mode
        self.size = "1024x1024"
        self.timeout = 5
        self.extra_headers = {}

    def with_model(self, m=None):
        return self.base, self.key, (m or self.model)


def fake_cfg(tmp, mode="chat", key="test-key"):
    return SimpleNamespace(
        data=Path(tmp),
        cache=True,
        imagegen_size="1024x1024",
        imagegen_mode=mode,
        imagegen=FakeEndpoint(key=key, mode=mode),
    )


class GenerationEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.calls = []

    def engine(self, mode="chat", key="test-key"):
        return GenerationEngine(fake_cfg(self.tmp, mode=mode, key=key))

    def patch_post(self, response):
        real = eng_mod._post

        def fake(base, path, payload, key, timeout, extra=None):
            self.calls.append({"path": path, "payload": payload})
            return 200, response
        eng_mod._post = fake
        self.addCleanup(lambda: setattr(eng_mod, "_post", real))

    def test_chat_mode_parses_and_saves(self):
        self.patch_post({"choices": [{"message": {"images": [
            {"image_url": {"url": "data:image/png;base64," + PNG_B64}}]}}]})
        eng = self.engine("chat")
        r = eng.generate("a jacket", [], 1, None)
        self.assertEqual(len(r["assets"]), 1)
        self.assertEqual(r["errors"], [])
        asset = Path(self.tmp) / "assets" / r["assets"][0]
        self.assertTrue(asset.is_file())
        sidecar = Path(self.tmp) / "assets" / (r["assets"][0].rsplit(".", 1)[0] + ".json")
        self.assertTrue(sidecar.is_file())
        rec = json.loads(sidecar.read_text())
        self.assertEqual(rec["prompt"], "a jacket")
        self.assertEqual(self.calls[0]["path"], "/chat/completions")

    def test_cache_hit_costs_nothing(self):
        self.patch_post({"choices": [{"message": {"images": [
            {"image_url": {"url": "data:image/png;base64," + PNG_B64}}]}}]})
        eng = self.engine("chat")
        first = eng.generate("a jacket", [], 1, None)
        second = eng.generate("a jacket", [], 1, None)
        self.assertTrue(second["cache_hit"])
        self.assertEqual(second["assets"], first["assets"])
        self.assertEqual(len(self.calls), 1)  # provider called once

    def test_images_mode_parses_b64_json(self):
        self.patch_post({"data": [{"b64_json": PNG_B64}]})
        eng = self.engine("images")
        r = eng.generate("a jacket", [], 1, None)
        self.assertEqual(len(r["assets"]), 1)
        self.assertEqual(self.calls[0]["path"], "/images/generations")

    def test_no_key_returns_error(self):
        eng = self.engine("chat", key="")
        r = eng.generate("a jacket", [], 1, None)
        self.assertEqual(r["assets"], [])
        self.assertIn("no imagegen key", r["errors"][0])

    def test_no_image_in_response_is_error(self):
        self.patch_post({"choices": [{"message": {"content": "no image here"}}]})
        eng = self.engine("chat")
        r = eng.generate("a jacket", [], 1, None)
        self.assertEqual(r["assets"], [])
        self.assertTrue(r["errors"])


if __name__ == "__main__":
    unittest.main()
