"""Fast-RUA contract test. Stub the simulator, kernel and remote services."""

import json
import tempfile
import unittest
from importlib.util import find_spec
from unittest.mock import Mock, patch

import numpy as np

if not find_spec("rua_harness"):
    raise unittest.SkipTest("Add Fast-RUA/harness/src to PYTHONPATH for integration tests")

from rua_harness.benches.libero.session import LiberoSession
from rua_harness.kernel.host import Kernel
from rua_harness.runtime.episode import Episode
from rua_harness.runtime.llm import Gateway
from rua_harness.vision.sam3_client import Sam3Client

from instant_rua.controller import Online
from instant_rua.library import _program
from instant_rua.libero import check_pair, run


def simulator(session, op, **kwargs):
    if op == "open":
        session.status.update(step=0, horizon=280, success=False)
        return {
            "facts": {"instruction": "Pick up the object.", "init_state": session.seed},
            "start": {"tcp": np.eye(4), "width": 0.08},
        }
    if op != "observe":
        raise AssertionError(op)
    camera = {"width": 512, "height": 512, "pose": np.eye(4), "focal": 618}
    return {
        "obs": {
            "images": {c: np.zeros((512, 512, 3), np.uint8) for c in session.cams},
            "depth": {c: np.ones((512, 512)) for c in session.cams},
            "cameras": {c: camera for c in session.cams},
            "robot": {},
            "step": 0,
        }
    }


class SuccessfulEpisode(Episode):
    def _loop(self):
        self.obs = self.session.first
        self.session.status.update(step=20, success=True, over=True)
        self.end = "episode_over"


class LiberoTest(unittest.TestCase):
    @patch.object(LiberoSession, "start_server", lambda *a: None)
    @patch.object(Kernel, "start", lambda *a: None)
    @patch.object(Sam3Client, "health", lambda self: {"ok": True})
    def test_replayed_waits_survive_compilation(self):
        def simulate(session, op, **kwargs):
            if op != "wait":
                return simulator(session, op, **kwargs)
            steps = min(kwargs["n"], 5 - session.step)
            done = session.step + steps == 5
            session.status.update(step=session.step + steps, success=done, over=done)
            return {"result": {"steps": steps}}

        memory = Mock()
        plan = {"motion": [["wait", 3], ["wait", 5]]}
        memory.choose.return_value = ((plan, {}), {"route": "R", "parent": 0})
        memory.add.return_value = True
        with tempfile.TemporaryDirectory() as output, patch.object(LiberoSession, "call", simulate):
            result = run(
                "libero_object_t1", 4, output, controller=Online, memory=memory, episode_id=1
            )
        self.assertEqual((result["success"], result["steps"], result["calls"]), (True, 5, 0))
        events = memory.add.call_args.args[2]
        self.assertEqual(_program(events, 5), [["wait", 3], ["wait", 2]])
        self.assertIsNone(_program(events, 8))

    @patch.object(LiberoSession, "start_server", lambda *a: None)
    @patch.object(LiberoSession, "call", simulator)
    @patch.object(Kernel, "start", lambda *a: None)
    @patch.object(Sam3Client, "health", lambda self: {"ok": True})
    @patch.object(Gateway, "_post")
    def test_pair(self, post):
        call = {"function": {"name": "finish", "arguments": {"status": "stuck"}}}
        post.return_value = (200, {"choices": [{"message": {"tool_calls": [call]}}]}, None)
        mem = Mock()
        mem.choose.return_value = (None, {"route": "cold", "parent": None})
        mem.add.return_value = True
        with tempfile.TemporaryDirectory() as output:
            args = ("libero_object_swap_t8", 43, output)
            base = run(*args)
            failed = run(*args, controller=Online, memory=mem)
            self.assertEqual(failed["route"], "cold")
            mem.add.assert_not_called()
            solved = run(*args, controller=SuccessfulEpisode, memory=mem, episode_id=2)
        self.assertEqual((base["success"], base["calls"], failed["stored"]), (False, 1, False))
        self.assertEqual((solved["success"], solved["steps"], solved["calls"]), (True, 20, 0))
        self.assertEqual(mem.add.call_args.args[1], 2)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(json.loads(post.call_args.args[0])["model"], "Fast-RUA-27B-RL")
        check_pair(base, solved)
        with self.assertRaisesRegex(ValueError, "initial_views"):
            check_pair(base, {**solved, "initial_views": {}})

    def test_no_repeated_placement(self):
        with self.assertRaisesRegex(ValueError, "placement"):
            run("libero_object_t1", 50, "unused")

    @patch.object(LiberoSession, "start_server", lambda *a: None)
    @patch.object(LiberoSession, "call", simulator)
    @patch.object(Sam3Client, "health", lambda self: {"ok": False})
    @patch.object(Gateway, "_post")
    def test_missing_perception_aborts_before_inference(self, post):
        with tempfile.TemporaryDirectory() as output, self.assertRaisesRegex(RuntimeError, "SAM3"):
            run("libero_object_t1", 4, output)
        post.assert_not_called()
