# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stepping bench (tools/bench/city_traffic.py, #1140): today's rules drive its grid's cars, and every model's
kernel runs. python -P -E tools/test_city_traffic.py (starts a browser through the bench's sync_playwright)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import city_traffic  # noqa: E402  (its measure() launches Chromium: sync_playwright)


class Stepping(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = city_traffic.measure([40], [60], 4.0, runs=1)    # (its own 900 s limit)

    def test_today_s_rules_drive_the_grid(self):
        for r in self.out["core"]:
            self.assertEqual(r["cars"], 40)
            self.assertEqual(r["driving"], 40, "a car left the grid or was given up")
            self.assertGreater(r["moving"], 30)
            self.assertGreater(r["mean"], 0)
        self.assertEqual([r["walkers"] for r in self.out["core"]], [0, 90])
        self.assertGreater(self.out["core"][1]["walking"], 80)

    def test_every_model_runs(self):
        k = self.out["kernels"][0]
        for model in ("rail", "strip", "free", "graph", "area"):
            self.assertGreater(k[model]["us"], 0, model)
        for model in ("rail", "strip", "free"):
            self.assertGreater(k[model]["moving"], 50, model)


if __name__ == "__main__":
    unittest.main()
