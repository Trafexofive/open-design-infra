"""Settings persistence tests (temp data dir)."""

import tempfile
import unittest

import services.settings as settings
import services.config as cfg


class SettingsTests(unittest.TestCase):
    def setUp(self):
        import os
        self.tmp = tempfile.mkdtemp()
        os.environ["ATELIER_DATA"] = self.tmp
        cfg.CFG.data = type(cfg.CFG.data)(self.tmp)
        settings._PATH = None

    def test_defaults_and_update(self):
        pub = settings.public()
        self.assertIn("settings", pub)
        self.assertIn("provider", pub)
        self.assertEqual(pub["settings"]["appearance"]["theme"], "dark")
        out = settings.update({"appearance": {"accent": "#ff8800"}})
        self.assertEqual(out["appearance"]["accent"], "#ff8800")
        self.assertEqual(out["appearance"]["theme"], "dark")  # merge, not replace

    def test_ignores_unknown_keys(self):
        out = settings.update({"bogus": {"x": 1}, "appearance": {"accent": "#111"}})
        self.assertNotIn("bogus", out)
        self.assertEqual(out["appearance"]["accent"], "#111")

    def test_provider_status_shapes(self):
        p = settings.public()["provider"]
        for k in ("agent", "vision", "imagegen"):
            self.assertIn("key", p[k])
            self.assertIn("model", p[k])


if __name__ == "__main__":
    unittest.main()
