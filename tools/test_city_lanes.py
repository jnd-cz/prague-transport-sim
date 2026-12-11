# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's lanes (tools/city_lanes.py, #1188): a division's strips as lanes, a junction's connectors from them, the
groups, stop lines and reasons, a lane on the rails, the lanes a crossing crosses; and the bench that measured them
before (tools/bench/city_lanes.py, #1140): the lanes of an edge by OSM, a line moved sideways, the cut to tiles.
python -P -E tools/test_city_lanes.py. No data needed."""
import importlib.util
import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import city_lanes as T  # noqa: E402  (the tool)

_spec = importlib.util.spec_from_file_location("bench_city_lanes", os.path.join(HERE, "bench", "city_lanes.py"))
cl = importlib.util.module_from_spec(_spec)   # (the bench: its own name is the tool's)
_spec.loader.exec_module(cl)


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


def division(edges):
    """A division's file of edges {e: [strip, ...]}, a strip (kind, direction, number, [from cm], [to cm], extra)."""
    kinds = ["drive", "bus", "cycle", "parking", "shoulder", "tram", "median"]
    return {"roads": "r1", "station": 10.0, "kinds": kinds,
            "edges": [{"e": e, "n": len(strips[0][3]), "strips": [[kinds.index(s[0])] + list(s[1:]) for s in strips]}
                      for e, strips in edges.items()]}


class Tool(unittest.TestCase):
    def test_the_division_s_strips_that_are_lanes(self):
        C = division({7: [("drive", 1, 0, [0, 0, 20], [300, 300, 320], "---"),
                          ("drive", -1, 0, [-300, -300, -300], [0, 0, 20], "-1-"),
                          ("parking", 0, 1, [300, None, None], [500, None, None], "1--", "p--"),
                          ("shoulder", 0, -1, [-400] * 3, [-300] * 3),
                          ("tram", 0, 0, [-200] * 3, [150] * 3)]})
        L, into, out_of = T.lanes_from(C)
        self.assertEqual([T.KINDS[k] for k in L["kind"]], ["drive", "drive", "parking"])   # (no shoulder, no tram space)
        self.assertEqual(L["off"], [[150, 150, 170], [-150, -150, -140], [400, None, None]])
        self.assertEqual(L["w"], [300, [300, 300, 320], [200, None, None]])   # (one figure where every station has it)
        self.assertEqual(L["on"], [None, "-1-", None])
        self.assertEqual((into[(7, 1)], out_of[(7, 1)], into[(7, -1)]), ([0], [0], [1]))
        self.assertNotIn((7, 0), into)

    def test_the_lanes_at_an_end_from_the_driver_s_left_and_one_lane_both_ways(self):
        C = division({1: [("drive", 1, 0, [0, 0], [300, 300], "--"), ("drive", 1, 1, [300, 300], [600, 600], "--"),
                          ("drive", 1, 2, [None, 600], [None, 900], "--")],          # a third lane at the far end
                      2: [("drive", -1, 0, [0, 0], [300, 300], "--"), ("drive", -1, 1, [-300, -300], [0, 0], "--")],
                      3: [("drive", 0, 0, [-200, -200], [200, 200], "--")]})
        L, into, out_of = T.lanes_from(C)
        self.assertEqual((into[(1, 1)], out_of[(1, 1)]), ([0, 1, 2], [0, 1]))
        self.assertEqual(into[(2, -1)], [3, 4])   # (driving back, the left is the greater offset)
        self.assertEqual((into[(3, 1)], into[(3, -1)], out_of[(3, 1)]), ([5], [5], [5]))

    def cross(self):
        R = {"classes": ["residential"], "junctions": [[0]], "build": "r1",
             "edges": {"a": [1, 2, 3, 4], "b": [0, 0, 0, 0], "cls": [0] * 4, "length": [50000] * 4},
             "approaches": [{"edge": e, "dir": 1, "junction": 0, "kind": "none", "stop": 45000} for e in range(4)],
             "crossings": []}
        P = {0: np.array([[-50.0, 0], [0, 0]]), 1: np.array([[50.0, 0], [0, 0]]), 2: np.array([[0, -50.0], [0, 0]]),
             3: np.array([[0, 50.0], [0, 0]])}
        two = [("drive", 1, 0, [0] * 5, [300] * 5, "-----"), ("drive", -1, 0, [-300] * 5, [0] * 5, "-----")]
        return R, P, division({e: two for e in range(4)})

    def test_a_cross_of_two_way_streets(self):
        R, P, C = self.cross()
        L, into, out_of = T.lanes_from(C)
        pairs, joins, st, _ = T.junction_paths(R, {"heads": []}, into, out_of, P)
        self.assertEqual((st["movements"], len(pairs), st["dead ends"], joins), (12, 12, 4, []))
        self.assertTrue(all(L["dir"][a] == 1 and L["dir"][b] == -1 for a, b in pairs))   # (in by a to b, out against it)

    def test_a_head_s_group_its_exits_the_stop_line_and_a_reason_where_none(self):
        R, P, C = self.cross()
        R["approaches"][0]["kind"] = R["approaches"][1]["kind"] = "signals"
        L, into, out_of = T.lanes_from(C)
        H = {"heads": [{"kind": "car", "stop": [0, 45000, 1], "exits": [[1, -1]], "group": "g"}]}
        pairs, _, _, head = T.junction_paths(R, H, into, out_of, P)
        self.assertEqual([p for p in pairs if p[0] == into[(0, 1)][0]], [(into[(0, 1)][0], out_of[(1, -1)][0])])
        st, lane_group, _, stops, unlit = T.lights(R, H, {"junctions": [{"ctl": "j", "groups": [{"id": "g", "kind": "car"}]}]}, into, head)
        self.assertEqual(lane_group, {into[(0, 1)][0]: "g"})
        self.assertEqual(unlit, {into[(1, 1)][0]: "side"})   # (signalled by OSM, no head: it gives way)
        self.assertEqual(stops[into[(0, 1)][0]], 45000)
        self.assertEqual(st["lanes at a signalled approach with neither a group nor a reason"], 0)

    def test_turn_lanes_say_which_lane_a_movement_leaves_by(self):
        marks = T.turn_marks("left|through|through;right")
        self.assertEqual(marks, [{"left"}, {"through"}, {"through", "right"}])
        self.assertEqual(T.turn_marks("slight_left;through|none|merge_to_left"), [{"left", "through"}, set(), {"through"}])
        left, right = math.pi / 2, -math.pi / 2
        self.assertEqual(T.connectors(3, 2, 0.0, marked=marks), [(1, 0), (2, 1)])        # (the left lane turns only)
        self.assertEqual(T.connectors(3, 2, left, marked=marks), [(0, 0)])
        self.assertEqual(T.connectors(3, 2, right, marked=marks), [(2, 1)])
        two_left = T.turn_marks("left|left|through")
        self.assertEqual(T.connectors(3, 2, left, marked=two_left), [(0, 0), (1, 1)])
        self.assertEqual(T.connectors(3, 3, right, marked=T.turn_marks("through|right|right")), [(1, 1), (2, 2)])
        # no lane marked for the movement, or a tag of another count of lanes: the rule
        self.assertEqual(T.connectors(3, 2, right, marked=two_left), [(2, 1)])
        self.assertEqual(T.connectors(2, 2, 0.0, marked=marks), [(0, 0), (1, 1)])
        self.assertEqual(T.connectors(2, 2, 0.0, marked=T.turn_marks("none|none")), [(0, 0), (1, 1)])

    def test_a_lane_s_line_follows_its_stations(self):
        p = np.array([[0.0, 0.0], [40.0, 0.0]])
        x, y, nx, ny, s = T.station_frame(p, 4)
        np.testing.assert_allclose(x, [5, 15, 25, 35])
        np.testing.assert_allclose((nx[0], ny[0]), (0, -1))   # (the right of a to b, heading east, is south)
        L = {"edge": [0, 0], "off": [[100, 100, None, 300], 200]}
        q, along = T.lane_line(L, 0, {0: p}, lambda e, n: T.station_frame(p, n))
        np.testing.assert_allclose(q, [[5, -1], [15, -1], [35, -3]])
        np.testing.assert_allclose(along, [5, 15, 35])
        q, along = T.lane_line(L, 1, {0: p}, None)
        np.testing.assert_allclose(q, [[0, -2], [40, -2]])

    def test_a_lane_on_the_rails_and_one_beside_them(self):
        p = np.array([[0.0, 0.0], [100.0, 0.0]])
        G = {"edges": {"xy": [[0, 500, 100000, 0]]}}   # a track 0.5 m north of the road's line
        L = {"edge": [0, 0], "dir": [1, 1], "kind": [0, 0], "off": [-50, 350]}
        iv, st, _ = T.on_rails(G, L, {0: p}, None)
        self.assertEqual([r[0] for r in iv], [0])                       # (the lane 3.5 m off its axis is beside them)
        self.assertEqual((iv[0][1], iv[0][2], iv[0][3]), (0, 10000, 0))
        self.assertEqual(st["lane km on the rails"], 0.1)

    def test_the_lanes_a_crossing_crosses(self):
        p = np.array([[0.0, 0.0], [40.0, 0.0]])
        R = {"edges": {"length": [40000]}, "crossings": [{"xy": [12000, 0], "road": [0, 12000], "foot": 3},
                                                         {"xy": [35000, 500], "road": 0, "track": [1, 5]}, {"xy": [0, 0], "foot": 1}]}
        L = {"edge": [0, 0], "off": [150, [400, None, None, None]]}   # the parking strip is there at the first station only
        got, st = T.crossed(R, L, {0: p}, None)
        self.assertEqual(got, [[0, 0, 1200], [1, 0, 3500]])
        L["off"][1] = [None, 400, None, None]
        self.assertEqual(T.crossed(R, L, {0: p}, None)[0], [[0, 0, 1200], [0, 1, 1200], [1, 0, 3500]])

    def test_the_lanes_measured_against_each_other_and_the_platforms(self):
        p0, p1 = np.array([[0.0, 0.0], [40.0, 0.0]]), np.array([[0.0, -1.0], [40.0, -1.0]])
        R = {"edges": {"length": [40000, 40000]}, "station": 10.0}
        L = {"edge": [0, 0, 1, 0], "dir": [1, -1, 1, 0], "kind": [0, 0, 0, 3],
             "off": [[150, 150, 300, 300], -150, 50, 400], "w": [[300, 300, 200, 300], 300, 300, 200]}
        P = {0: p0, 1: p1}
        plats = {"platforms": [{"p": [[0, -3], [9, -3], [9, 0], [0, 0]]}]}
        got = T.realistic(R, L, P, lambda e, n: T.station_frame(P[e], n), None, plats)
        self.assertEqual((got["stations"], got["narrow"], got["steps"], got["kink"]), (12, 1, 9, 1))   # (the parking strip is none)
        self.assertEqual(got["stop"], 2)      # (the first station of lane 0 and of edge 1's lane lie in the platform)
        self.assertEqual(got["doubled"], 8)   # (edge 1's lane lies on lane 0's first two stations and 1.5 m from the others)

    def test_a_lane_ends_at_its_junction_s_mouth(self):
        # a cross: edge 0 comes from the west into node 1, edges 1 and 2 leave north and south, edge 3 goes on east
        xy = [[-50000, 0, 50000, 0], [0, 0, 0, 40000], [0, 0, 0, -40000], [0, 0, 60000, 0]]
        R = {"edges": {"a": [0, 1, 1, 1], "b": [1, 2, 3, 4], "xy": xy, "length": [50000, 40000, 40000, 60000]},
             "junctions": [[1]]}
        C = {"edges": [{"e": 0, "kerb": [[-400] * 5, [400] * 5]}, {"e": 1, "kerb": [[-600] * 4, [500] * 4]}]}
        P = {e: T.points(xy[e]) for e in range(4)}
        M = T.mouths(C, R, P)
        self.assertEqual(M[(0, 1)], 6.0)     # (back to the wider crossing street's kerb, 6 m from its middle)
        self.assertEqual(M[(1, 0)], 4.0)     # (the crossing street back to this one's, 4 m)
        self.assertEqual(M[(3, 0)], 6.0)
        self.assertNotIn((0, 0), M)          # (the street's far end: no street meets it there)
        self.assertEqual(T.junction_inner({"edges": {"a": [0, 1], "b": [1, 2]}, "junctions": [[1, 2]]}), {1})

    def test_the_file_s_content(self):
        R, P, C = self.cross()
        R["edges"]["xy"] = [[int(v * 1000) for v in (P[e][0][0], P[e][0][1], P[e][1][0] - P[e][0][0], P[e][1][1] - P[e][0][1])] for e in range(4)]
        doc, numbers = T.build(C, R, {"heads": []}, {"junctions": []}, {"edges": {"xy": [[-50000, -500, 100000, 0]]}}, log=lambda *_: None)
        self.assertEqual((len(doc["lanes"]["edge"]), len(doc["connectors"]["a"]), doc["kinds"]), (8, 12, list(T.KINDS)))
        self.assertEqual(numbers["lanes"]["edge directions by driving lanes at their far end"], {1: 8})
        self.assertTrue(doc["over"])   # (the track along the west-east street is crossed by the turns over it)
        # (the track lies 0.5 m south of the street's line: the lanes on that side, one of each edge, are on it)
        self.assertEqual(sorted({r[0] for r in doc["rails"]}), [0, 3])


if __name__ == "__main__":
    unittest.main()
