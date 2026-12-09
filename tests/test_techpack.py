"""Tech pack export tests — no network, no cloud."""

import tempfile
import unittest

from services import techpack
from services.store import Store


class TechPackTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(data_dir=tempfile.mkdtemp())
        self.store.apply("card.create", {"card": {
            "type": "spec", "title": "boxy jacket",
            "data": {
                "measurements": "measure | S | M | L\nchest | 56 | 60 | 64\nlength | 70 | 72 | 74",
                "fabrics": "cotton twill | 150 | 2.2 | main",
                "trims": "buttons | 5 | matte black",
                "notes": "French seams throughout.",
                "panels": "1 | front left panel" + chr(10) + "2 | back yoke",
            }}}, "human")
        self.store.apply("card.create", {"card": {"type": "swatch", "data": {"c": ["#111", "#d9b26f"]}}}, "human")
        self.store.apply("card.create", {"card": {"type": "note", "title": "fit", "data": {"t": "slightly cropped"}}}, "human")

    def test_render_contains_sections(self):
        html = techpack.render(self.store)
        self.assertIn("boxy jacket", html)
        self.assertIn("<table>", html)          # measurement table
        self.assertIn("chest", html)
        self.assertIn("cotton twill", html)
        self.assertIn("buttons", html)
        self.assertIn("French seams", html)
        self.assertIn("#d9b26f", html)          # palette chip
        self.assertIn("slightly cropped", html)  # note

    def test_no_spec_is_untitled(self):
        empty = Store(data_dir=tempfile.mkdtemp())
        self.assertIn("untitled", techpack.render(empty))


if __name__ == "__main__":
    unittest.main()
