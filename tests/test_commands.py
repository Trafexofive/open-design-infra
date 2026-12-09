"""Unit tests for the command registry (services.commands)."""

import unittest

from services.commands import CommandError, Ctx, apply_cmd, catalog


def new_ctx():
    return Ctx({"items": {}, "view": {"x": 0.0, "y": 0.0, "z": 1.0}}, "human")


class CatalogTests(unittest.TestCase):
    def test_registry_has_all_commands(self):
        names = [c["name"] for c in catalog()]
        for expected in ("card.create", "card.update", "card.move", "card.resize",
                         "card.delete", "board.clear", "view.set", "gen.run"):
            self.assertIn(expected, names)

    def test_every_command_has_a_schema(self):
        for c in catalog():
            self.assertEqual(c["schema"]["type"], "object")
            self.assertIn("kind", c)

    def test_unknown_command(self):
        with self.assertRaises(CommandError) as cm:
            apply_cmd(new_ctx(), "nope", {})
        self.assertEqual(cm.exception.code, 404)


class CardCreateTests(unittest.TestCase):
    def test_assigns_id_and_defaults_size(self):
        ctx = new_ctx()
        result = apply_cmd(ctx, "card.create", {"card": {"type": "note"}})
        cid = result["id"]
        self.assertTrue(cid.startswith("c"))
        card = ctx.state["items"][cid]
        self.assertEqual(card["type"], "note")
        self.assertEqual(card["w"], 240)
        self.assertEqual(card["h"], 180)
        self.assertEqual(card["meta"]["created_by"], "human")

    def test_unknown_type_rejected(self):
        with self.assertRaises(CommandError):
            apply_cmd(new_ctx(), "card.create", {"card": {"type": "spaceship"}})

    def test_duplicate_id_rejected(self):
        ctx = new_ctx()
        cid = apply_cmd(ctx, "card.create", {"card": {"type": "note"}})["id"]
        with self.assertRaises(CommandError) as cm:
            apply_cmd(ctx, "card.create", {"card": {"type": "note", "id": cid}})
        self.assertEqual(cm.exception.code, 409)


class CardUpdateTests(unittest.TestCase):
    def test_title_and_data_merge(self):
        ctx = new_ctx()
        cid = apply_cmd(ctx, "card.create", {"card": {"type": "note", "data": {"t": "a"}}})["id"]
        apply_cmd(ctx, "card.update", {"id": cid, "title": "renamed", "data": {"t": "b", "extra": 1}})
        card = ctx.state["items"][cid]
        self.assertEqual(card["title"], "renamed")
        self.assertEqual(card["data"]["t"], "b")
        self.assertEqual(card["data"]["extra"], 1)

    def test_remove_key(self):
        ctx = new_ctx()
        cid = apply_cmd(ctx, "card.create", {"card": {"type": "note", "data": {"t": "x", "junk": 1}}})["id"]
        apply_cmd(ctx, "card.update", {"id": cid, "remove": ["junk"]})
        self.assertNotIn("junk", ctx.state["items"][cid]["data"])

    def test_missing_card(self):
        with self.assertRaises(CommandError) as cm:
            apply_cmd(new_ctx(), "card.update", {"id": "nope", "title": "x"})
        self.assertEqual(cm.exception.code, 404)


class CardMoveResizeTests(unittest.TestCase):
    def test_relative_move(self):
        ctx = new_ctx()
        cid = apply_cmd(ctx, "card.create", {"card": {"type": "note", "x": 10, "y": 20}})["id"]
        apply_cmd(ctx, "card.move", {"ids": [cid], "dx": 5, "dy": -3})
        card = ctx.state["items"][cid]
        self.assertEqual((card["x"], card["y"]), (15.0, 17.0))

    def test_absolute_move(self):
        ctx = new_ctx()
        cid = apply_cmd(ctx, "card.create", {"card": {"type": "note"}})["id"]
        apply_cmd(ctx, "card.move", {"id": cid, "x": 100, "y": 200})
        self.assertEqual((ctx.state["items"][cid]["x"], ctx.state["items"][cid]["y"]), (100.0, 200.0))

    def test_resize_clamps_minimum(self):
        ctx = new_ctx()
        cid = apply_cmd(ctx, "card.create", {"card": {"type": "note"}})["id"]
        apply_cmd(ctx, "card.resize", {"ids": [cid], "w": 10, "h": 5})
        card = ctx.state["items"][cid]
        self.assertGreaterEqual(card["w"], 120)
        self.assertGreaterEqual(card["h"], 80)


class DeleteClearTests(unittest.TestCase):
    def test_delete(self):
        ctx = new_ctx()
        cid = apply_cmd(ctx, "card.create", {"card": {"type": "note"}})["id"]
        apply_cmd(ctx, "card.delete", {"ids": [cid]})
        self.assertEqual(ctx.state["items"], {})

    def test_clear(self):
        ctx = new_ctx()
        for _ in range(3):
            apply_cmd(ctx, "card.create", {"card": {"type": "note"}})
        result = apply_cmd(ctx, "board.clear", {})
        self.assertEqual(result["deleted"], 3)
        self.assertEqual(ctx.state["items"], {})


class ViewTests(unittest.TestCase):
    def test_view_zoom_clamped(self):
        ctx = new_ctx()
        apply_cmd(ctx, "view.set", {"x": 5, "y": 6, "z": 99})
        self.assertEqual(ctx.state["view"]["z"], 3.0)


class GenRunTests(unittest.TestCase):
    def test_prompt_required(self):
        with self.assertRaises(CommandError):
            apply_cmd(new_ctx(), "gen.run", {"n": 1})

    def test_n_clamped(self):
        class FakeGen:
            def submit(self, **kw):
                return {"id": "r1", "n": kw["n"]}
        ctx = Ctx({"items": {}, "view": {"x": 0, "y": 0, "z": 1}}, "human", gen=FakeGen())
        result = apply_cmd(ctx, "gen.run", {"prompt": "a", "n": 99})
        self.assertEqual(result["run"]["n"], 4)


if __name__ == "__main__":
    unittest.main()
