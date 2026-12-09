"""Tests for the agent tool-calling loop (no network: fake chat engine)."""

import json
import tempfile
import unittest

from services.agent import AgentLoop
from services.store import Store


class FakeChat:
    def __init__(self, responses):
        self.responses = list(responses)

    def complete(self, messages, tools=None):
        return self.responses.pop(0)


def tool_response(name, args):
    return {"message": {"role": "assistant", "content": None,
                        "tool_calls": [{"id": "t1", "function": {"name": name, "arguments": json.dumps(args)}}]},
            "finish_reason": "tool_calls", "usage": {}}


def stop_response(text):
    return {"message": {"role": "assistant", "content": text}, "finish_reason": "stop", "usage": {}}


class AgentLoopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Store(data_dir=self.tmp)

    def loop(self, chat):
        return AgentLoop(self.store, chat, vision=None)

    def test_creates_card_and_frame_as_agent(self):
        chat = FakeChat([
            tool_response("board.read", {}),
            tool_response("card.create", {"card": {"type": "note", "title": "agent note", "data": {"t": "hello"}}}),
            stop_response("added a note"),
        ])
        result = self.loop(chat).run("add a note", actor="agent")
        self.assertEqual(result["status"], "done")
        cards = list(self.store.state["items"].values())
        self.assertEqual(len(cards), 2)  # note + frame
        note = [c for c in cards if c["type"] == "note"][0]
        frame = [c for c in cards if c["type"] == "frame"][0]
        self.assertEqual(note["meta"]["created_by"], "agent")
        self.assertEqual(note["meta"]["agent_run"], result["run"])
        self.assertEqual(frame["data"]["children"], [note["id"]])
        self.assertTrue(frame["data"]["collapsed"])

    def test_gen_run_is_gated(self):
        chat = FakeChat([
            tool_response("gen.run", {"prompt": "a jacket", "n": 1}),
            stop_response("generation proposed, awaiting approval"),
        ])
        result = self.loop(chat).run("generate a jacket", actor="agent")
        self.assertEqual(result["status"], "done")
        self.assertEqual(self.store.runs(), [])  # no spend
        gen_cards = [c for c in self.store.state["items"].values() if c["type"] == "gen"]
        self.assertEqual(len(gen_cards), 1)
        self.assertEqual(gen_cards[0]["meta"]["proposed_by"], "agent")
        self.assertEqual(gen_cards[0]["data"]["p"], "a jacket")
        run = self.store.agent_run_status(result["run"])
        log = json.loads(run["log"])
        tool = [e for e in log if e.get("tool") == "gen.run"][0]
        self.assertTrue(tool["result"]["proposed"])

    def test_board_read_and_search(self):
        self.store.apply("card.create", {"card": {"type": "note", "title": "fabric", "data": {"t": "linen"}}}, "human")
        chat = FakeChat([
            tool_response("board.read", {}),
            tool_response("board.search", {"q": "linen"}),
            stop_response("found linen"),
        ])
        result = self.loop(chat).run("find linen", actor="agent")
        self.assertEqual(result["status"], "done")
        run = self.store.agent_run_status(result["run"])
        log = json.loads(run["log"])
        search = [e for e in log if e.get("tool") == "board.search"][0]
        self.assertEqual(search["result"]["count"], 1)

    def test_layout_arrange(self):
        a = self.store.apply("card.create", {"card": {"type": "note", "x": 500, "y": 500}}, "human")["result"]["id"]
        b = self.store.apply("card.create", {"card": {"type": "note", "x": 900, "y": 900}}, "human")["result"]["id"]
        chat = FakeChat([
            tool_response("layout.arrange", {"ids": [a, b], "cols": 2, "gap": 24}),
            stop_response("arranged"),
        ])
        self.loop(chat).run("arrange the board", actor="agent")
        self.assertEqual(self.store.state["items"][a]["x"], 0.0)
        self.assertEqual(self.store.state["items"][b]["x"], 344.0)

    def test_failed_run_records_error(self):
        class Boom:
            def complete(self, messages, tools=None):
                raise RuntimeError("provider down")
        result = self.loop(Boom()).run("do something", actor="agent")
        self.assertEqual(result["status"], "failed")
        self.assertIn("provider down", result["error"])

    def test_cancel_mid_run(self):
        class CancelChat:
            def __init__(self, store, run_id):
                self.store = store
                self.run_id = run_id
                self.calls = 0
            def complete(self, messages, tools=None):
                self.calls += 1
                if self.calls == 1:
                    self.store.agent_run_cancel(self.run_id)
                    return tool_response("board.read", {})
                return stop_response("should not be reached")

        run_id = "canceltest123"
        chat = CancelChat(self.store, run_id)
        result = self.loop(chat).run("do work", actor="agent", run_id=run_id)
        self.assertEqual(result["status"], "cancelled")
        run = self.store.agent_run_status(run_id)
        self.assertEqual(run["status"], "cancelled")
        self.assertTrue(self.store.agent_run_cancelled(run_id))


if __name__ == "__main__":
    unittest.main()
