"""Library persistence tests (temp data dir)."""

import tempfile
import unittest

import services.library as library
import services.config as cfg


class LibraryTests(unittest.TestCase):
    def setUp(self):
        import os
        self.tmp = tempfile.mkdtemp()
        os.environ["ATELIER_DATA"] = self.tmp
        cfg.CFG.data = type(cfg.CFG.data)(self.tmp)
        library._PATH = None

    def test_add_list_remove(self):
        t = library.add("linen", {"type": "swatch", "title": "linen", "data": {"c": ["#eee"]}}, "fabric", ["natural"])
        self.assertEqual(t["kind"], "fabric")
        self.assertEqual(len(library.list_templates()), 1)
        self.assertEqual(len(library.list_templates("fabric")), 1)
        self.assertEqual(len(library.list_templates("card")), 0)
        self.assertTrue(library.remove(t["id"]))
        self.assertEqual(len(library.list_templates()), 0)

    def test_get(self):
        t = library.add("tee", {"type": "garment"}, "card")
        self.assertEqual(library.get(t["id"])["name"], "tee")
        self.assertIsNone(library.get("nope"))

    def test_kind_coerced(self):
        t = library.add("x", {"type": "note"}, "bogus")
        self.assertEqual(t["kind"], "card")


if __name__ == "__main__":
    unittest.main()
