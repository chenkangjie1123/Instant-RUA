"""Regression checks for the prepared LIBERO policy, without a simulator."""

import unittest

from instant_rua import prepared
from instant_rua.prepared import selector


class PreparedTests(unittest.TestCase):
    def test_skill_routing(self):
        pairs = {
            "open the top drawer": "drawer",
            "put the white mug on the plate": "mug",
            "put both cream cheese and butter in the basket": "pack",
            "pick up the black bowl on the stove and place it on the plate": "rim",
            "put both moka pots on the stove": "decline",
        }
        for words, route in pairs.items():
            with self.subTest(words=words):
                self.assertEqual(prepared._skill(words)[0], route)

    def test_threshold_precision(self):
        # Rounding the threshold to float32 changes which child is visited.
        tree = [[0, 0.99999999, 1, 2], [-1, 0.0], [-1, 1.0]]
        self.assertEqual(selector.expected([1.0], [tree]), 1.0)

    def test_tied_candidates(self):
        row = (None, None, [0.0] * 29)
        label, scores = selector.choice({"R0": row, "F0": row}, prepared.DATA / "value.json")
        self.assertEqual(scores["R0"], scores["F0"])
        self.assertEqual(label, "R0")
