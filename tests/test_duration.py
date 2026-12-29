"""Shared success timing must exclude one-sided successes and early failures."""

import unittest

from instant_rua.evaluate import summarize


def record(seconds, success=True):
    return {"seconds": seconds, "success": success, "calls": 2, "steps": 10}


class ComparisonTests(unittest.TestCase):
    def test_ratio_of_sums(self):
        result = summarize(
            [
                {"baseline": record(7), "instant": record(2)},
                {"baseline": record(5), "instant": record(1)},
                {"baseline": record(900), "instant": record(1, False)},
                {"baseline": record(3, False), "instant": record(6)},
            ]
        )
        self.assertEqual(result["speedup"], 4)
        self.assertEqual(result["shared_successes"], 2)
        self.assertEqual(result["instant"]["successes"], 3)
        self.assertEqual(result["baseline"]["failure_seconds"], 3)

    def test_no_common_success(self):
        result = summarize([{"baseline": record(1, False), "instant": record(5)}])
        self.assertNotIn("speedup", result)
        self.assertIsNone(result["instant"]["shared_mean"])
