"""Smoke tests for online memory."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

import numpy as np

from instant_rua.library import FOCAL
from instant_rua.memory import Memory, field, snapshot, transfer


class Robot:
    def to_pixel(self, xyz, camera):
        x, y, z = xyz
        return (255.5 + FOCAL * (x - 0.5) / (1 - z), 255.5 - FOCAL * y / (1 - z))

    def to_world(self, camera, pixel, z=None):
        x, y = pixel
        return SimpleNamespace(
            xyz=(0.5 + (x - 255.5) * (1 - z) / FOCAL, (255.5 - y) * (1 - z) / FOCAL, z)
        )


def frame(shift=0):
    rgb = np.random.default_rng(18).integers(0, 256, (512, 512, 3), dtype=np.uint8)
    rgb = np.roll(rgb, shift, axis=1)
    pose = np.eye(4)
    pose[:3, 3] = [0.5, 0.0, 1.0]
    v = SimpleNamespace(
        image=rgb,
        depth=np.full(rgb.shape[:2], 0.95),
        camera=SimpleNamespace(pose=pose, fx=FOCAL),
        robot=np.zeros(rgb.shape[:2], bool),
    )
    first = {"agentview": rgb}
    return SimpleNamespace(
        step=0, first=first, host=SimpleNamespace(views=lambda: {"agentview": v})
    )


def events():
    goto = {
        "kind": "goto",
        "result": {"steps": 20},
        "target": [0.5, 0, 0.05],
        "angles": [90.0, 0.0, 0.0],
        "grip": None,
        "speed": 1.0,
    }
    grip = {"kind": "gripper", "result": {"steps": 4}, "opening": 0.0}
    return [goto, grip, dict(goto, target=[0.61, 0, 0.05]), dict(grip, opening=1.0)]


class TestMemory(TestCase):
    def test_online(self):
        with (
            TemporaryDirectory() as d,
            patch.object(field, "load", side_effect=AssertionError),
            patch.object(transfer, "load", side_effect=AssertionError),
        ):
            obs = snapshot(frame(), Robot())
            nxt = snapshot(frame(4), Robot())
            bank = Memory(d)
            result, meta = bank.choose("move", obs)
            self.assertIsNone(result)
            self.assertIsNone(meta["parent"])
            self.assertFalse(bank.add("move", 0, events(), 999, obs))
            self.assertEqual(len(bank), 0)
            self.assertEqual(list(Path(d).iterdir()), [])
            self.assertTrue(bank.add("Move.", 1, events(), 48, obs))
            self.assertEqual(bank.last_add["views"], ["R", "F"])
            self.assertIsNone(bank.choose("different", obs)[0])
            res, meta = bank.choose("move", nxt)
            self.assertEqual(meta["parent"], 1)
            self.assertEqual(meta["matches"], 2)
            _, points = res
            self.assertGreater(points[0][0], 0.502)
            self.assertLess(points[0][0], 0.512)
            self.assertTrue(json.dumps(meta))
            self.assertRaises(FileExistsError, Memory, d)
            self.assertRaises(ValueError, bank.add, "move", 1, events(), 48, obs)
            restored = Memory.resume(d)
            self.assertEqual(bank.digests, restored.digests)
            self.assertEqual((res, meta), restored.choose("move", nxt))
            self.assertTrue(restored.add("move", "upd", events(), 48, nxt))
            self.assertEqual(restored.choose("move", nxt)[1]["parent"], "upd")
            self.assertEqual(Memory.resume(d).ids, [1, "upd"])
            independent = Memory()
            self.assertTrue(independent.add("Move.", 1, events(), 48, obs))
            self.assertEqual(independent.digests, bank.digests)
            (Path(d) / "other-file").touch()
            self.assertRaises(ValueError, Memory.resume, d)

    def test_metric_and_guards(self):
        rec = events()
        rec[0]["result"]["blocked"] = True
        m = Memory()
        obs = snapshot(frame(), Robot())
        self.assertTrue(m.add("task", 0, rec, 48, obs))
        self.assertTrue(rec[0]["result"]["blocked"])
        self.assertEqual(m.choose("task", obs)[1]["route"], "F")
        later = frame()
        later.step = 1
        self.assertRaises(ValueError, snapshot, later, Robot())


if __name__ == "__main__":
    main()
