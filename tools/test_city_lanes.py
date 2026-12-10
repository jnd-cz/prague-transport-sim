# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's lane bench (tools/bench/city_lanes.py, #1140): the lanes of an edge, a junction's connectors, a line
moved sideways and the cut to tiles. python -P -E tools/test_city_lanes.py. No data needed."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import city_lanes as cl  # noqa: E402


class Lanes(unittest.TestCase):
    def test_a_two_way_street_has_a_lane_each_way_right_of_its_line(self):
        got = cl.lanes_of("residential", 0, [0, 0])
        self.assertEqual([(d, i) for d, i, _, _ in got], [(1, 0), (-1, 0)])
        # (the offset is to the right of the edge's own direction: the lane back lies on the other side)
        self.assertAlmostEqual(got[0][2], cl.LANE_DEFAULT / 2)
        self.assertAlmostEqual(got[1][2], -cl.LANE_DEFAULT / 2)

    def test_osm_lanes_count_each_way(self):
        got = cl.lanes_of("primary", 0, [2, 1])
        self.assertEqual([(d, i) for d, i, _, _ in got], [(1, 0), (1, 1), (-1, 0)])
        self.assertAlmostEqual(got[1][2], 1.5 * 3.25)

    def test_a_one_way_street_s_lanes_lie_about_its_line(self):
        got = cl.lanes_of("secondary_link", 1, [2, 0])
        self.assertEqual([round(o, 3) for _, _, o, _ in got], [-1.625, 1.625])
        back = cl.lanes_of("secondary", -1, [0, 0])
        self.assertEqual([(d, i, o) for d, i, o, _ in back], [(-1, 0, 0.0)])

    def test_a_street_closed_to_cars_and_buses_has_none(self):
        self.assertEqual(cl.lanes_of("residential", 0, [0, 0], car=0, psv=0), [])
        self.assertEqual(len(cl.lanes_of("busway", 0, [0, 0], car=0, psv=1)), 2)

    def test_a_line_moved_right(self):
        p = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]])
        q = cl.offset_line(p, 2.0)
        np.testing.assert_allclose(q[0], [0, -2])
        np.testing.assert_allclose(q[2], [12, 10])
        np.testing.assert_allclose(q[1], [10 + math.sqrt(2), -math.sqrt(2)])


class Junctions(unittest.TestCase):
    def test_turns(self):
        self.assertAlmostEqual(cl.turn((1, 0), (0, 1)), math.pi / 2)    # left
        self.assertAlmostEqual(cl.turn((1, 0), (0, -1)), -math.pi / 2)  # right

    def test_straight_on_lane_to_lane_and_a_turn_from_its_side(self):
        self.assertEqual(cl.connectors(2, 2, 0.0), [(0, 0), (1, 1)])
        self.assertEqual(cl.connectors(3, 1, 0.1), [(0, 0), (1, 0), (2, 0)])    # (the lanes over share the last)
        self.assertEqual(cl.connectors(1, 2, -0.1), [(0, 0), (0, 1)])
        self.assertEqual(cl.connectors(3, 2, math.pi / 2), [(0, 0)])            # left, from the left lane
        self.assertEqual(cl.connectors(3, 2, -math.pi / 2), [(2, 1)])           # right, from the right lane

    def test_no_way_back_in_a_junction_of_several_nodes(self):
        self.assertEqual(cl.connectors(1, 1, math.pi * 0.95, several=True), [])
        self.assertEqual(cl.connectors(1, 1, math.pi * 0.95), [(0, 0)])

    def test_a_cross_of_two_way_streets(self):
        # four edges meeting at node 0: every approach has three ways out, a connector each
        R = {"classes": ["residential"], "junctions": [[0]],
             "edges": {"a": [1, 2, 3, 4], "b": [0, 0, 0, 0], "cls": [0] * 4, "oneway": [0] * 4, "lanes": [[0, 0]] * 4,
                       "car": [1] * 4, "psv": [1] * 4},
             "approaches": [{"edge": e, "dir": 1, "junction": 0, "kind": "none"} for e in range(4)]}
        P = {0: np.array([[-50.0, 0], [0, 0]]), 1: np.array([[50.0, 0], [0, 0]]), 2: np.array([[0, -50.0], [0, 0]]),
             3: np.array([[0, 50.0], [0, 0]])}
        L, by = cl.road_lanes(R)
        self.assertEqual(len(L["edge"]), 8)
        pairs, st, _ = cl.junction_paths(R, {"heads": []}, by, P)
        self.assertEqual(st["movements"], 12)
        self.assertEqual(len(pairs), 12)
        self.assertEqual(st["dead ends"], 4)

    def test_a_signalled_approach_leads_only_where_its_head_does(self):
        R = {"classes": ["residential"], "junctions": [[0]],
             "edges": {"a": [1, 2, 3], "b": [0, 0, 0], "cls": [0] * 3, "oneway": [0] * 3, "lanes": [[0, 0]] * 3,
                       "car": [1] * 3, "psv": [1] * 3},
             "approaches": [{"edge": 0, "dir": 1, "junction": 0, "kind": "signals"}]}
        P = {0: np.array([[-50.0, 0], [0, 0]]), 1: np.array([[50.0, 0], [0, 0]]), 2: np.array([[0, -50.0], [0, 0]])}
        L, by = cl.road_lanes(R)
        H = {"heads": [{"kind": "car", "stop": [0, 45000, 1], "exits": [[1, -1]], "group": "g"}]}
        pairs, st, head = cl.junction_paths(R, H, by, P)
        self.assertEqual(pairs, [(by[(0, 1)][0], by[(1, -1)][0])])
        got, lane_group, _ = cl.lights(R, H, {"junctions": [{"ctl": "j1", "groups": [{"id": "g", "kind": "car"}]}]}, by, head)
        self.assertEqual(got["with a head and its group"], 1)
        self.assertEqual(lane_group, {by[(0, 1)][0]: "g"})


class Cuts(unittest.TestCase):
    def test_a_line_over_a_tile_s_edge_is_two_runs_sharing_a_point_each_way(self):
        T = {"tile": 500.0, "origin": [0.0, 0.0], "tiles": [{"e": 0, "n": 0}]}
        line = np.array([[480.0, 10.0], [495.0, 10.0], [505.0, 10.0], [520.0, 10.0]])
        got = cl.per_tile(T, [line], 1)
        self.assertEqual(got["tiles with a line"], 2)
        self.assertEqual(got["of them not in data/tiles.json"], 1)
        self.assertEqual(got["runs (a line cut by a tile's edge makes more)"], 2)

    def test_components_by_length(self):
        comp, find = cl.components(5, [(0, 1), (1, 2), (3, 4)], [1.0, 2.0, 5.0])
        self.assertEqual(sorted(comp.values()), [3.0, 5.0])
        self.assertEqual(find(0), find(2))
        self.assertNotEqual(find(0), find(3))


if __name__ == "__main__":
    unittest.main()
