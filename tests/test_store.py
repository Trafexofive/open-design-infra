"""Tests for the event-log store: apply, undo/redo, replay, caps, scene graph."""

import os
import tempfile
import unittest

from services import config as config_mod
from services.commands import CommandError
from services.store import Store


class FakeGen:
    """Deterministic engine stand-in; no network."""

    def __init__(self, assets=("deadbeef0001.png",)):
        self.assets = list(assets)

    def generate(self, prompt, refs, n, model, parent=None, actor="human", place=None):
        return {"assets": list(self.assets[:n]), "errors": [], "cache_hit": False,
                "cost": 0.0, "usage": {}, "model": model or "fake", "run_ts": 0,
                "cache_key": None}


class StoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Store(data_dir=self.tmp, engine=FakeGen())

    def apply(self, name, payload, actor="human"):
        return self.store.apply(name, payload, actor)


class ApplyTests(StoreTestCase):
    def test_revisions_are_monotonic(self):
        r1 = self.apply("card.create", {"card": {"type": "note"}})
        r2 = self.apply("card.create", {"card": {"type": "note"}})
        self.assertEqual(r2["rev"], r1["rev"] + 1)

    def test_event_logged(self):
        r = self.apply("card.create", {"card": {"type": "note", "title": "x"}})
        events = self.store.events_after(0)
        self.assertEqual(events[-1]["rev"], r["rev"])
        self.assertEqual(events[-1]["name"], "card.create")

    def test_snapshot_written(self):
        self.apply("card.create", {"card": {"type": "note"}})
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "board.json")))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "atelier.db")))


class UndoRedoTests(StoreTestCase):
    def test_undo_redo_roundtrip(self):
        r = self.apply("card.create", {"card": {"type": "note", "title": "a", "x": 5}})
        cid = r["result"]["id"]
        self.apply("card.update", {"id": cid, "title": "b"})
        self.assertEqual(self.store.state["items"][cid]["title"], "b")

        u = self.store.undo("human")
        self.assertTrue(u["ok"])
        self.assertEqual(self.store.state["items"][cid]["title"], "a")

        rd = self.store.redo("human")
        self.assertTrue(rd["ok"])
        self.assertEqual(self.store.state["items"][cid]["title"], "b")

    def test_delete_undo_preserves_id(self):
        cid = self.apply("card.create", {"card": {"type": "note"}})["result"]["id"]
        self.apply("card.delete", {"ids": [cid]})
        self.assertNotIn(cid, self.store.state["items"])
        self.store.undo("human")
        self.assertIn(cid, self.store.state["items"])

    def test_agent_action_is_human_undoable(self):
        cid = self.apply("card.create", {"card": {"type": "note"}}, actor="agent")["result"]["id"]
        self.store.undo("human")
        self.assertNotIn(cid, self.store.state["items"])

    def test_nothing_to_undo(self):
        self.assertFalse(self.store.undo("human")["ok"])
        self.assertFalse(self.store.redo("human")["ok"])


class ReplayTests(StoreTestCase):
    def test_replay_rebuilds_state(self):
        cid = self.apply("card.create", {"card": {"type": "note", "title": "hello", "x": 42}})["result"]["id"]
        self.apply("card.update", {"id": cid, "data": {"t": "world"}})
        self.apply("card.move", {"ids": [cid], "dx": 10})

        reopened = Store(data_dir=self.tmp, engine=FakeGen())
        card = reopened.state["items"][cid]
        self.assertEqual(card["title"], "hello")
        self.assertEqual(card["data"]["t"], "world")
        self.assertEqual(card["x"], 52.0)

    def test_replay_includes_undo_redo(self):
        cid = self.apply("card.create", {"card": {"type": "note", "title": "a"}})["result"]["id"]
        self.apply("card.update", {"id": cid, "title": "b"})
        self.store.undo("human")
        self.store.redo("human")
        self.store.undo("human")
        reopened = Store(data_dir=self.tmp, engine=FakeGen())
        self.assertEqual(reopened.state["items"][cid]["title"], "a")


class MetaUpdateTests(StoreTestCase):
    def test_pin_kill_undo(self):
        cid = self.apply("card.create", {"card": {"type": "note"}})["result"]["id"]
        self.apply("card.update", {"id": cid, "meta": {"pinned": True}}, "human")
        self.apply("card.update", {"id": cid, "meta": {"killed": True}}, "human")
        self.assertTrue(self.store.state["items"][cid]["meta"]["pinned"])
        self.store.undo("human")
        self.store.undo("human")
        self.assertFalse(self.store.state["items"][cid]["meta"].get("pinned"))
        self.assertFalse(self.store.state["items"][cid]["meta"].get("killed"))

class SceneGraphTests(StoreTestCase):
    def test_scene_graph_is_compact(self):
        self.apply("card.create", {"card": {"type": "note", "data": {"t": "cut here"}}})
        self.apply("card.create", {"card": {"type": "swatch", "data": {"c": ["#111", "#222"]}}})
        g = self.store.scene_graph()
        self.assertEqual(g["count"], 2)
        texts = [c["text"] for c in g["cards"]]
        self.assertIn("cut here", texts)
        self.assertIn("#111,#222", texts)
        # no raw image bytes in the graph
        for card in g["cards"]:
            self.assertNotIn("base64", str(card))


class BatchTests(StoreTestCase):
    def test_batch_creates_frame(self):
        import time
        self.store.submit_batch(["a", "b", "c"], None, actor="human", place={"x": 0, "y": 0})
        deadline = time.time() + 3
        frames = []
        while time.time() < deadline:
            frames = [c for c in self.store.state["items"].values() if c["type"] == "frame"]
            if frames:
                break
            time.sleep(0.05)
        self.assertEqual(len(frames), 1)
        self.assertEqual(len(frames[0]["data"]["children"]), 3)
        self.assertTrue(frames[0]["data"]["collapsed"])

class LastCostTests(StoreTestCase):
    def test_last_cost(self):
        self.assertEqual(self.store.last_cost("nope"), 0.0)
        run = self.store.generate_sync("x", [], 1, "fake-model")
        self.assertEqual(self.store.last_cost("fake-model"), 0.0)  # fake engine reports 0 cost

class CapTests(StoreTestCase):
    def test_daily_call_cap(self):
        old = config_mod.CFG.max_calls_per_day
        config_mod.CFG.max_calls_per_day = 0
        try:
            with self.assertRaises(CommandError) as cm:
                self.store.generate_sync("x", [], 1, None)
            self.assertEqual(cm.exception.code, 429)
        finally:
            config_mod.CFG.max_calls_per_day = old


if __name__ == "__main__":
    unittest.main()
