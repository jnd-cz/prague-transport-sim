# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/bench/sim_messages.py: a run's numbers from what the page and the worker recorded, its table, and a second of
the worker itself in Chromium: every step's snapshot arrives once, in order, and the moved buffers come back (#37).

    python -P -E tools/test_sim_messages.py
A browser test (a few seconds). The timed runs need a turn: python -I tools/heavy.py --expect 5m "sim messages" --
python -P -E tools/bench/sim_messages.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import sim_messages as sm  # noqa: E402

RAW = {"ticks": [1, 2, 3], "got": 120, "late": [0.1, 0.3, 0.2, 40.0], "handle": [0.01, 0.03], "perFrame": [1, 1, 3], "age": [4.0, 8.0, 20.0],
       "frames": [16.0, 17.0], "clock": 0.1, "sum": 1.0,
       "worker": {"ticks": 120, "made": 3, "dropped": 2, "wakes": [4.0, 5.0, 21.0], "perWake": [1, 2, 1], "fills": [0.005, 0.007]}}


class Summary(unittest.TestCase):
    def test_a_runs_numbers(self):
        s = sm.summarize(RAW, 2)
        self.assertEqual((s["rate"], s["missing"], s["inOrder"]), (60.0, 0, True))
        self.assertFalse(sm.summarize({**RAW, "ticks": [1, 3]}, 2)["inOrder"])
        self.assertEqual(sm.summarize({**RAW, "got": 118}, 2)["missing"], 2)
        self.assertEqual(s["late"], {"mean": 10.15, "p99": 40.0, "max": 40.0})
        self.assertEqual(s["handle"], {"us": 20.0, "msPerS": 0.02})
        self.assertEqual(s["perFrame"], {"mean": 1.67, "max": 3})
        self.assertEqual(s["age"], {"mean": 10.67, "p99": 20.0})
        self.assertEqual(s["wake"], {"p99": 21.0, "max": 21.0, "steps": 2, "dropped": 2})
        self.assertEqual((s["fillUs"], s["made"], s["clock"], s["frame"]), (6.0, 3, 0.1, 16.5))

    def test_nothing_recorded(self):
        s = sm.summarize({"got": 0, "late": [], "handle": [], "perFrame": [], "age": [], "frames": [], "clock": 1,
                          "worker": {"made": 0, "dropped": 0, "wakes": [], "perWake": [], "fills": []}}, 1)
        self.assertEqual((s["rate"], s["late"]["max"], s["wake"]["steps"]), (0.0, 0, 0))

    def test_the_table_has_a_row_a_run(self):
        res = {"runs": [{"browser": "chromium", "kb": 10, "transfer": True, "busy": 40, "summary": sm.summarize(RAW, 2)},
                        {"browser": "firefox", "kb": 40, "transfer": False, "busy": 0, "summary": sm.summarize(RAW, 2)}]}
        rows = sm.table(res)
        self.assertEqual(len(rows), 3)
        self.assertIn("moved", rows[1])
        self.assertIn("copied", rows[2])


class Worker(unittest.TestCase):
    def test_a_second_of_snapshots_in_chromium(self):
        from playwright.sync_api import sync_playwright  # noqa: F401  (sim_messages.measure starts it)
        res = sm.measure(["chromium"], 1, [2], [0, 30], 60, 1, say=lambda row: None)
        self.assertEqual([(x["transfer"], x["busy"]) for x in res["runs"]], [(True, 0), (True, 30), (False, 0), (False, 30)])
        for x in res["runs"]:
            s = x["summary"]
            self.assertEqual((s["missing"], s["inOrder"], s["wake"]["dropped"]), (0, True, 0), x)
            self.assertGreater(s["rate"], 30, x)
            # (moved: the buffers in flight and one being filled; copied: the worker's one)
            self.assertLessEqual(s["made"], 6 if x["transfer"] else 1, x)


if __name__ == "__main__":
    unittest.main()
