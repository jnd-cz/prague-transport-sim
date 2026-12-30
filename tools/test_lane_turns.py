# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run the lane comparison's scheduling and reporting tests with python -P -E tools/test_lane_turns.py."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lane_turns as lt  # noqa: E402


class LaneTurns(unittest.TestCase):
    def test_limit_two_routes_by_available_memory_and_cores(self):
        for gb, cores, limit, want in [(None, 8, 2, 1), (19, 8, 2, 1), (20, 2, 2, 1), (24, 8, 1, 1), (20, 8, 2, 2)]:
            with self.subTest(gb=gb, cores=cores, limit=limit), patch.object(lt.sysinfo, "available_gb", return_value=gb), \
                    patch.object(lt.os, "cpu_count", return_value=cores):
                self.assertEqual(lt.route_workers(limit), want)

    def test_queue_counts_and_lengths(self):
        q = {"lengths": [10, 5, 15], "blocked": 1, "blockedSeconds": 6, "fullSeconds": 3,
             "byType": {"van": {"n": 2, "metres": 16}}}
        r = {"drive": {"u3": {"inPath": 2, "overlaps": 0}}, "queues": q, "red": [], "changes": 1,
             "perStep": 1, "stood": 0, "errors": [], "across": [{"seconds": 1.3}]}
        n = lt.numbers(r)
        self.assertEqual((n["junction mean m"], n["junction p95 m"], n["van per 100 m"]), (10, 15, 12.5))
        self.assertEqual((n["blocked junction s"], n["across tram path"], n["s across lanes"]), (6, 2, 1.3))
        q["lengths"] = []
        self.assertIsNone(lt.numbers(r)["junction mean m"])


if __name__ == "__main__":
    unittest.main()
