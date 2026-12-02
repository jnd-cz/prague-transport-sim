# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/edge_cant.py: the cant on every edge of the city's graph (#715 step 4, stage C): the routes' ends kept
level, a line's cant read against the edges', the dedicated test the line's own.

    python -P -E tools/test_edge_cant.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edge_cant as EC  # noqa: E402
import osm_speeds  # noqa: E402


class Ends(unittest.TestCase):
    LENGTH = [100.0, 300.0, 80.0]

    def test_the_track_within_reach_of_a_routes_two_ends_along_it(self):
        # edge 0 (100 m) then edge 1 (300 m): 150 m from the start take all of edge 0 and 50 m of edge 1; from the end
        # the last 150 m of edge 1
        ends = EC.route_ends([{"edges": [[0, 1, 0.0, 100.0], [1, 1, 0.0, 300.0]]}], self.LENGTH, 150.0)
        self.assertEqual(ends, {0: [[0.0, 100.0]], 1: [[0.0, 50.0], [150.0, 300.0]]})

    def test_an_edge_run_against_the_way_it_is_drawn_and_a_route_starting_inside_one(self):
        # the route starts 30 m into edge 2, runs it to its end, then edge 1 from its b to its a
        ends = EC.route_ends([{"edges": [[2, 1, 30.0, 80.0], [1, -1, 300.0, 0.0]]}], self.LENGTH, 150.0)
        self.assertEqual(ends[2], [[30.0, 80.0]])
        self.assertEqual(ends[1], [[0.0, 150.0], [200.0, 300.0]])   # (the route's end at edge 1's a; 100 m on from edge 2)

    def test_routes_ending_at_one_place_merge(self):
        ends = EC.route_ends([{"edges": [[1, 1, 0.0, 300.0]]}, {"edges": [[1, 1, 20.0, 300.0]]}, {"edges": []}], self.LENGTH, 100.0)
        self.assertEqual(ends, {1: [[0.0, 120.0], [200.0, 300.0]]})


class Check(unittest.TestCase):
    def test_a_lines_cant_against_the_edges_along_its_route(self):
        # the route runs edge 0 (20 m) as drawn, then edge 1 (20 m) against it: there the edge's sign reads the other way
        line = {"route": {"path": [[0, 1, 0.0, 20.0, 0.0, 20.0], [1, -1, 20.0, 0.0, 20.0, 40.0]]},
                "cant": {"step": 2, "unit": 1e-5, "c": [0] * 5 + [3000] * 16}}
        cants = [[0] * 5 + [3000] * 6, [-3000] * 6 + [-8000] * 5]
        r = EC.check(cants, line, [20.0, 20.0])
        self.assertEqual((r["samples"], r["canted"]), (21, 16))
        self.assertGreaterEqual(r["canted_same"], 10)          # (edge 0's 30 mm and edge 1's far half as the line's)
        self.assertAlmostEqual(r["worst"][0], 0.05)            # (edge 1's 80 mm where the line has 30)
        self.assertEqual(r["runs"][0][:2], [20, 28])           # (the route enters edge 1 at its b: its 80 mm come first)


class Dedicated(unittest.TestCase):
    def test_a_track_is_dedicated_where_no_road_runs_along_it_for_60_m_and_more(self):
        path = [[0.0, 0.0], [400.0, 0.0]]
        roads = [{"p": [[100.0, 2.0], [200.0, 2.0]], "w": 6}, {"p": [[240.0, -1.0], [400.0, -1.0]], "w": 6}]
        d = osm_speeds.dedicated(path, roads)
        self.assertEqual(len(d), 81)
        self.assertEqual(d[:19], [1] * 19)          # (0-90 m: its own corridor)
        self.assertEqual(d[21:40], [0] * 19)        # (in the first road)
        self.assertEqual(d[41:48], [0] * 7)         # (40 m between two roads: a junction's gap, not a corridor)
        self.assertEqual(d[50:], [0] * 31)


if __name__ == "__main__":
    unittest.main()
