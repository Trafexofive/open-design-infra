"""Board registry CRUD tests (temp data dir, no live server)."""

import tempfile
import unittest

from services.boards import Boards


class BoardsTests(unittest.TestCase):
    def setUp(self):
        import os
        self.tmp = tempfile.mkdtemp()
        os.environ["ATELIER_DATA"] = self.tmp
        # config paths are module-level; point Boards at the temp tree
        import services.config as cfg
        import services.boards as bmod
        cfg.DATA = type(cfg.DATA)(self.tmp)
        bmod.CFG = cfg.CFG
        self.boards = Boards(engine=None)

    def test_create_rename_delete(self):
        bid = self.boards.create("Spring Drop")
        self.assertEqual(bid, "spring-drop")
        self.boards.rename(bid, "Spring Drop 2")
        names = {b["id"]: b["name"] for b in self.boards.list()}
        self.assertEqual(names[bid], "Spring Drop 2")
        self.boards.delete(bid)
        self.assertNotIn(bid, [b["id"] for b in self.boards.list()])

    def test_main_cannot_be_deleted(self):
        with self.assertRaises(ValueError):
            self.boards.delete("main")

    def test_duplicate_and_export_import(self):
        src = self.boards.create("acollection")
        store = self.boards.get(src)
        store.apply("card.create", {"card": {"type": "note", "title": "n1"}}, "human")
        dup = self.boards.duplicate(src)
        self.assertNotEqual(dup, src)
        self.assertEqual(len(self.boards.get(dup).state["items"]), len(store.state["items"]))
        blob = self.boards.export_json(src)
        res = self.boards.import_json(blob, "restored")
        self.assertEqual(res["items"], len(store.state["items"]))
        self.assertEqual(len(self.boards.get(res["board"]).state["items"]), len(store.state["items"]))


if __name__ == "__main__":
    unittest.main()
