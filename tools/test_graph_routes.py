# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of the timetable's routes over the city's track graph (tools/graph_routes.py, #715):
python -P -E tools/test_graph_routes.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import graph_routes as R  # noqa: E402

# edges 0 (100 m), 1 (50 m), 2 (80 m); passes: 0's end 1 into 1's end 0 (straight on), 1's end 1 into 2's end 1
G = {"passes": [0, 1, 1, 0, 1, 1, 2, 1]}
LENGTHS = [100.0, 50.0, 80.0]


class Breaks(unittest.TestCase):
    def setUp(self):
        self.passes = R.passes_of(G)

    def test_passes_hold_both_ways(self):
        self.assertEqual(self.passes[(0, 1)], {(1, 0)})
        self.assertEqual(self.passes[(1, 0)], {(0, 1)})
        self.assertEqual(self.passes[(2, 1)], {(1, 1)})

    def test_a_route_through_the_passes_continues(self):
        # (along 0 to its end, along 1 from its start to its end, back along 2 from its end)
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 20.0, 100.0], [1, 1, 0.0, 50.0], [2, -1, 80.0, 0.0]]), [])

    def test_on_the_same_edge_it_continues(self):
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 40.0], [0, 1, 40.3, 100.0]]), [])

    def test_leaving_an_edge_partway_or_by_no_pass_breaks(self):
        # (off edge 0 at 60 m onto edge 2 halfway: a hop across the street, not a switch)
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 60.0], [2, 1, 40.0, 80.0]]), [(0, 0, 2)])
        # (from 0's end straight into 2's start: the nodes may meet, but no pass joins them)
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 100.0], [2, 1, 0.0, 80.0]]), [(0, 0, 2)])

    def test_within_5_cm_of_an_end_is_at_the_node(self):
        self.assertEqual(R.breaks(LENGTHS, self.passes, [[0, 1, 0.0, 99.97], [1, 1, 0.03, 50.0]]), [])


if __name__ == "__main__":
    unittest.main()
