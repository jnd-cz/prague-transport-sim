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


class Repair(unittest.TestCase):
    """A break mended by the graph's shortest way between points outside the junction (the maintainer's rule, #715)."""

    def test_the_turning_track_beside_the_straight_one(self):
        from shapely.geometry import LineString
        # edge 0 runs east to a fork at x = 0; there edge 1 goes straight on and edge 2 turns off beside it, 5 m south,
        # for 200 m, and on south into edge 3. The shape is drawn along the straight track and then south: the matcher
        # stayed on edge 1 and hopped onto edge 2 near its end.
        lines = [LineString([(-300, 0), (0, 0)]), LineString([(0, 0), (300, 0)]),
                 LineString([(0, 0), (10, -5), (200, -5)]), LineString([(200, -5), (200, -305)])]
        lengths = [x.length for x in lines]
        passes = R.passes_of({"passes": [0, 1, 1, 0, 0, 1, 2, 0, 2, 1, 3, 0]})
        L2 = lengths[2]
        edges = [[0, 1, 0.0, 300.0], [1, 1, 0.0, 195.0], [2, 1, L2 - 8.0, L2], [3, 1, 0.0, 300.0]]
        shape = LineString([(-300, 0), (198, 0), (200, -5), (200, -305)])
        self.assertTrue(R.breaks(lengths, passes, edges))
        mended, n = R.repair(edges, shape, lines, lengths, passes, [0, 0, 0, 0])
        self.assertEqual(n, 1)
        self.assertEqual(R.breaks(lengths, passes, mended), [])
        self.assertEqual([p[0] for p in mended], [0, 2, 3])

    def test_no_way_as_long_as_the_shape_no_mending(self):
        from shapely.geometry import LineString
        lines = [LineString([(-300, 0), (0, 0)]), LineString([(0, 0), (300, 0)]), LineString([(300, 20), (600, 20)])]
        lengths = [x.length for x in lines]
        passes = R.passes_of({"passes": [0, 1, 1, 0]})  # (edge 2 joined to nothing)
        edges = [[0, 1, 0.0, 300.0], [1, 1, 0.0, 300.0], [2, 1, 0.0, 300.0]]
        shape = LineString([(-300, 0), (300, 0), (300, 20), (600, 20)])
        mended, n = R.repair(edges, shape, lines, lengths, passes, [0, 0, 0])
        self.assertEqual((n, mended), (0, edges))


if __name__ == "__main__":
    unittest.main()
