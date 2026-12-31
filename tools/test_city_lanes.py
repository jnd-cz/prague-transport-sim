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
from unittest import mock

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
        pairs, joins, st, _, ends = T.junction_paths(R, {"heads": []}, into, out_of, P)
        self.assertEqual((st["movements"], len(pairs), st["dead ends"], joins), (12, 12, 4, []))
        self.assertTrue(all(L["dir"][a] == 1 and L["dir"][b] == -1 for a, b in pairs))   # (in by a to b, out against it)
        self.assertEqual(set(ends), {(1, 1)})   # (each path from its lane's end at b to the next lane's end at b)

    def test_a_turn_restriction_closes_a_way_and_an_only_one_all_but_its_own(self):
        R, P, C = self.cross()
        R["edges"]["way"], R["nodes"] = [10, 11, 12, 13], {"id": [900, 901, 902, 903, 904]}
        L, into, out_of = T.lanes_from(C)
        from_west = lambda pairs: sorted(L["edge"][b] for a, b in pairs if L["edge"][a] == 0)   # noqa: E731
        no = ({(10, 900): {12}}, {}, set())            # from the west no turn into the south street (way 12)
        pairs, _, st, _, _ = T.junction_paths(R, {"heads": []}, into, out_of, P, bans=no)
        self.assertEqual((from_west(pairs), st["ways a turn restriction closes"], len(pairs)), ([1, 3], 1, 11))
        only = ({}, {(10, 900): {11}}, set())          # from the west only straight on (way 11)
        pairs, _, st, _, _ = T.junction_paths(R, {"heads": []}, into, out_of, P, bans=only)
        self.assertEqual((from_west(pairs), len(pairs)), ([1], 10))
        far = ({}, {}, {(10, 13)})                     # by a way: across the whole junction
        self.assertEqual(from_west(T.junction_paths(R, {"heads": []}, into, out_of, P, bans=far)[0]), [1, 2])
        none = ({(10, 900): {11, 12, 13}}, {}, set())   # from the west nowhere: listed where its lanes end
        st = T.junction_paths(R, {"heads": []}, into, out_of, P, bans=none)[2]
        x, y = P[0][-1]
        self.assertEqual((st["approaches with no way out"], st["approaches with no way out, listed"]), (1, [[0, 1, x, y]]))

    def test_a_turn_left_to_the_junction_s_slip_road(self):
        R, P, C = self.cross()
        L, into, out_of = T.lanes_from(C)
        pairs, _, st, _, _ = T.junction_paths(R, {"heads": []}, into, out_of, P, closed={(0, 2)})
        self.assertEqual((sorted(L["edge"][b] for a, b in pairs if L["edge"][a] == 0), st["turns left to the junction's slip road"]), ([1, 3], 1))

    def test_lanes_part_and_merge_by_their_side(self):
        self.assertEqual(T.fork_lanes(3, [2, 1]), [[(0, 0), (1, 1)], [(2, 0)]])
        self.assertEqual(T.fork_lanes(2, [2, 1]), [[(0, 0), (1, 1)], [(1, 0)]])       # (the right lane leads both ways)
        self.assertEqual(T.fork_lanes(1, [1, 1]), [[(0, 0)], [(0, 0)]])
        self.assertEqual(T.fork_lanes(4, [2, 1]), [[(0, 0), (1, 1), (2, 1)], [(3, 0)]])   # (a lane none takes: the wider's)
        self.assertEqual(T.fork_lanes(2, [1, 2]), [[(0, 0)], [(0, 0), (1, 1)]])
        # three lanes from the west part at node 0: two straight on, one into a road leaving 17 degrees to the right
        R = {"junctions": [[0]], "approaches": [], "edges": {"a": [1, 0, 0], "b": [0, 2, 3], "length": [50000] * 3}}
        P = {0: np.array([[-50.0, 0], [0, 0]]), 1: np.array([[0.0, 0], [50, 0]]), 2: np.array([[0.0, 0], [50, -15]])}
        lane = lambda i, a, b: ("drive", 1, i, [a] * 5, [b] * 5, "-----")   # noqa: E731
        C = division({0: [lane(0, -450, -150), lane(1, -150, 150), lane(2, 150, 450)], 1: [lane(0, -300, 0), lane(1, 0, 300)],
                      2: [lane(0, -150, 150)]})
        L, into, out_of = T.lanes_from(C)
        pairs, _, st, _, _ = T.junction_paths(R, {"heads": []}, into, out_of, P)
        a, b, c = into[(0, 1)]
        self.assertEqual(sorted(pairs), sorted([(a, out_of[(1, 1)][0]), (b, out_of[(1, 1)][1]), (c, out_of[(2, 1)][0])]))
        self.assertEqual(st["approaches whose lanes part by their side"], 1)
        # and the same roads driven the other way: two lanes and one from the right merge into three
        R = {"junctions": [[0]], "approaches": [], "edges": {"a": [0, 2, 3], "b": [1, 0, 0], "length": [50000] * 3}}
        P = {0: np.array([[0.0, 0], [50, 0]]), 1: np.array([[-50.0, 0], [0, 0]]), 2: np.array([[-50.0, -15], [0, 0]])}
        L, into, out_of = T.lanes_from(C)
        pairs, _, st, _, _ = T.junction_paths(R, {"heads": []}, into, out_of, P)
        x, y, z = out_of[(0, 1)]
        self.assertEqual(sorted(pairs), sorted([(into[(1, 1)][0], x), (into[(1, 1)][1], y), (into[(2, 1)][0], z)]))
        self.assertEqual(st["edges two approaches merge into"], 1)

    def test_a_head_s_group_its_exits_the_stop_line_and_a_reason_where_none(self):
        R, P, C = self.cross()
        R["approaches"][0]["kind"] = R["approaches"][1]["kind"] = "signals"
        L, into, out_of = T.lanes_from(C)
        H = {"heads": [{"kind": "car", "stop": [0, 45000, 1], "exits": [[1, -1]], "group": "g"}]}
        pairs, _, _, head, _ = T.junction_paths(R, H, into, out_of, P)
        self.assertEqual([p for p in pairs if p[0] == into[(0, 1)][0]], [(into[(0, 1)][0], out_of[(1, -1)][0])])
        st, lane_group, _, stops, unlit = T.lights(R, H, {"junctions": [{"ctl": "j", "groups": [{"id": "g", "kind": "car"}]}]}, into, head)
        self.assertEqual(lane_group, {into[(0, 1)][0]: "g"})
        self.assertEqual(unlit, {into[(1, 1)][0]: "side"})   # (signalled by OSM, no head: it gives way)
        self.assertEqual(stops[into[(0, 1)][0]], 45000)
        # (its head's line moved to the survey's signal or by the maintainer: the lane's too; a rule's is the approach's)
        for src, mm in (("survey", 38000), ("fact", 38000), ("edge", 45000)):
            H["heads"][0].update(stop=[0, 38000, 1], stopSrc=src)
            got = T.lights(R, H, {"junctions": [{"ctl": "j", "groups": [{"id": "g", "kind": "car"}]}]}, into, head)[3]
            self.assertEqual(got[into[(0, 1)][0]], mm)

    def test_a_head_whose_line_lies_on_the_edge_before_is_still_its_approachs(self):
        R = {"junctions": [[1]], "classes": ["residential"], "edges": {"cls": [0, 0], "a": [0, 2], "b": [2, 1], "length": [40000, 11000],
                                                                                  "oneway": [0, 0], "car": [1, 1], "psv": [1, 1]},
             "approaches": [{"edge": 1, "dir": 1, "junction": 0, "kind": "signals", "stop": 9000}]}
        h = {"kind": "car", "stop": [0, 38000, 1], "stopSrc": "survey", "app": [1, 1], "group": "g", "exits": []}
        J = {"junctions": [{"ctl": "j", "groups": [{"id": "g", "kind": "car"}]}]}
        into = {(0, 1): [4], (1, 1): [7]}
        head = T.heads_by_approach({"heads": [h]})
        st, lane_group, _, stops, unlit = T.lights(R, {"heads": [h]}, J, into, head)
        # (one line, 2 m before the approach's own edge: its lane there keeps the light and has no second line at 9 m)
        self.assertEqual((lane_group, stops, unlit), ({4: "g", 7: "g"}, {4: 38000, 7: -2000}, {}))
        # (run the other way, the line lies past the edge's end)
        turned = {**R, "edges": {**R["edges"], "a": [2, 1], "b": [0, 2]}, "approaches": [{**R["approaches"][0], "dir": -1, "stop": 2000}]}
        k = {**h, "stop": [0, 2000, -1], "app": [1, -1]}
        got = T.lights(turned, {"heads": [k]}, J, {(0, -1): [4], (1, -1): [7]}, T.heads_by_approach({"heads": [k]}))
        self.assertEqual(got[3], {4: 2000, 7: 13000})
        # (two streets come together between the line and the approach: no such distance, its place stays, and is counted)
        both = {**R, "edges": {k: [*v, v[0]] for k, v in R["edges"].items()}}
        both["edges"]["a"][2], both["edges"]["b"][2] = 5, 2
        self.assertEqual(T.line_before(both, {2: [0, 1, 2]}, 1, 1, [0, 38000, 1]), 2.0)
        self.assertIsNone(T.line_before(both, {2: [0, 1, 2]}, 1, 1, [9, 38000, 1]))
        # (the approach's own edge has no lane, in the junction's mouth: the light is where the line is)
        st, lane_group, _, stops, _ = T.lights(R, {"heads": [h]}, J, {(0, 1): [4]}, head)
        self.assertEqual((lane_group, stops), ({4: "g"}, {4: 38000}))
        # (no lane on that edge: the approach's own place)
        st, lane_group, _, stops, _ = T.lights(R, {"heads": [h]}, J, {(1, 1): [7]}, head)
        self.assertEqual((lane_group, stops, st["placed stop lines on an edge with no lane"]), ({7: "g"}, {7: 9000}, 1))
        self.assertEqual(st["lanes at a signalled approach with neither a group nor a reason"], 0)

    def test_an_approach_inside_its_junction_gives_its_light_to_the_lanes_before_it(self):
        # (#1160: the edge between a stop line and its junction is the junction's inside, `before_stop`, and has no lanes:
        # 504 of the city's 1,921 car heads were on no lane. Nodes 5 > 4 > 1 > 0: the approach's own edge 2 from 1, the
        # stop line on edge 0 or on edge 1 past it)
        K = {"cls": [0] * 5, "length": [40000, 12000, 9000, 50000, 20000], "oneway": [1, 1, 1, 0, 1], "car": [1] * 5, "psv": [1] * 5}
        R = {"classes": ["residential"], "junctions": [[0]], "edges": {"a": [5, 4, 1, 0, 6], "b": [4, 1, 0, 2, 7], **K},
             "approaches": [{"edge": 2, "dir": 1, "junction": 0, "kind": "signals", "stop": 38000, "stopEdge": [0, 1]}]}
        J = {"junctions": [{"ctl": "j", "groups": [{"id": "g", "kind": "car"}]}]}
        into = {(0, 1): [7, 8], (3, 1): [9], (4, 1): [10]}

        def run(stop, **more):
            R["approaches"][0].update(stopEdge=list(stop[:2]), stop=stop[2])
            h = {"kind": "car", "stop": [stop[0], stop[2], stop[1]], "group": "g"}
            return T.lights({**R, "edges": {**R["edges"], **more}}, {"heads": [h]}, J, into, {tuple(stop[:2]): h})
        st, group, _, stops, _ = run((0, 1, 38000))     # the lanes end at the stop line
        self.assertEqual((group, stops, st.get("car heads on no lane", 0)), ({7: "g", 8: "g"}, {7: 38000, 8: 38000}, 0))
        st, group, _, stops, _ = run((1, 1, 3000))      # the stop line lies inside too: the lanes before it, to their end
        self.assertEqual((group, stops), ({7: "g", 8: "g"}, {}))
        # a second street comes in before the stop line, or the lanes end too far back: no light, and counted
        self.assertEqual(run((1, 1, 3000), b=[4, 1, 0, 2, 4])[0]["car heads on no lane"], 1)
        self.assertEqual(run((1, 1, 3000), length=[40000, 70000, 9000, 50000, 20000])[1], {})
        # an approach inside with no head, its line on an edge whose lanes have their own: they keep it; with a head, the
        # light's line is theirs
        R["approaches"] = [{"edge": 0, "dir": 1, "junction": 0, "kind": "none", "stop": 39000},
                           {"edge": 2, "dir": 1, "junction": 0, "kind": "none", "stop": 5000, "stopEdge": [0, 1]}]
        self.assertEqual(T.lights(R, {"heads": []}, J, into, {})[3], {7: 39000, 8: 39000})
        h = {"kind": "car", "stop": [2, 5000, 1], "group": "g"}
        self.assertEqual(T.lights(R, {"heads": [h]}, J, into, {(2, 1): h})[1::2], ({7: "g", 8: "g"}, {7: 5000, 8: 5000}))

    def test_lanes_lit_from_further_back_stop_at_their_end_not_where_another_approach_would(self):
        # (#1035: car@1250921951+>21598269's line lies on an edge with no lane; its cars stopped 16 m before the end of the
        # lanes before it, where the rule had put the line of those lanes' own approach, one with no head)
        K = {"cls": [0] * 3, "length": [40000, 27000, 8000], "oneway": [1] * 3, "car": [1] * 3, "psv": [1] * 3}
        R = {"classes": ["residential"], "junctions": [[1], [3]], "edges": {"a": [0, 1, 2], "b": [1, 2, 3], **K},
             "approaches": [{"edge": 0, "dir": 1, "junction": 0, "kind": "none", "stop": 24000},
                            {"edge": 2, "dir": 1, "junction": 1, "kind": "signals", "stop": 24100, "stopEdge": [1, 1]}]}
        J = {"junctions": [{"ctl": "j", "groups": [{"id": "g", "kind": "car"}]}]}
        for src in ("fact", "osm"):
            h = {"kind": "car", "stop": [1, 24000, 1], "stopSrc": src, "app": [2, 1], "group": "g"}
            _, group, _, stops, _ = T.lights(R, {"heads": [h]}, J, {(0, 1): [5]}, T.heads_by_approach({"heads": [h]}))
            self.assertEqual((group, stops), ({5: "g"}, {}))
        # (no head there: the lanes keep their own approach's place)
        self.assertEqual(T.lights(R, {"heads": []}, J, {(0, 1): [5]}, {})[3], {5: 24000})

    def test_a_lane_that_turns_off_before_a_stop_line_does_not_get_its_light(self):
        # (the review of #1617. Lane 7 and 8 end at node 1; the edges past it have no lanes. Straight on 1 > 2 > 3 with the
        # stop line on edge 1, the way out edge 3; a slip road, edge 4, leaves at node 1 before the line)
        K = {"cls": [0] * 5, "length": [40000, 12000, 9000, 50000, 20000], "oneway": [1] * 5, "car": [1] * 5, "psv": [1] * 5}
        E = {"a": [0, 1, 2, 3, 1], "b": [1, 2, 3, 4, 5], **K}
        J = {"junctions": [{"ctl": "j", "groups": [{"id": "g", "kind": "car"}, {"id": "f", "kind": "car"}]}]}
        into = {(0, 1): [7, 8], (3, 1): [9], (4, 1): [10]}

        def near(edge, line, g):
            return ({"edge": edge, "dir": 1, "junction": 0, "kind": "signals", "stop": 3000, "stopEdge": [line, 1]},
                    {"kind": "car", "stop": [line, 3000, 1], "group": g})

        def lit(leads, *found):
            R = {"classes": ["residential"], "junctions": [[3]], "edges": E, "approaches": [a for a, _ in found]}
            H = {"heads": [h for _, h in found]}
            st, group, *_ = T.lights(R, H, J, into, {(h["stop"][0], 1): h for h in H["heads"]}, leads)
            return group, st.get("car heads on no lane", 0)
        on, off = {(3, 1)}, {(4, 1)}
        one = near(1, 1, "g")
        self.assertEqual(lit({7: on, 8: on}, one), ({7: "g", 8: "g"}, 0))
        self.assertEqual(lit({7: on, 8: off}, one), ({7: "g"}, 0))
        self.assertEqual(lit({7: off, 8: off}, one), ({}, 1))
        self.assertEqual(lit({7: on | off, 8: off}, one), ({7: "g"}, 0))     # (one that may do either has it)
        # two stop lines on the way, whichever the file has first: the light of the nearer one
        far = near(2, 2, "f")
        for found in ((one, far), (far, one)):
            self.assertEqual(lit({7: on, 8: on}, *found)[0], {7: "g", 8: "g"})

    def test_a_way_s_turn_lanes_by_the_maintainer_s_word_over_osm_s_tags(self):
        import unittest.mock
        import osm_local
        ways = [{"id": 10, "tags": {"highway": "secondary", "turn:lanes:forward": "left|through"}},
                {"id": 11, "tags": {"highway": "secondary"}}]
        E = {"way": [10, 11, 11], "oneway": [0, 0, 0]}
        with unittest.mock.patch.object(osm_local, "ways", lambda want, **k: [w for w in ways if want(w["tags"])]):
            self.assertEqual(T.turn_tags(E, {}), {(0, 1): [{"left"}, {"through"}]})
            # (a fact over the way's own tag, and one for a way OSM gives no turn lanes: each of its edges)
            got = T.turn_tags(E, {10: {"turn:lanes:forward": "left|through|right"}, 11: {"turn:lanes:backward": "left|right"}})
            self.assertEqual(got, {(0, 1): [{"left"}, {"through"}, {"right"}], (1, -1): [{"left"}, {"right"}],
                                   (2, -1): [{"left"}, {"right"}]})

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
        # (a footway's crossing names its road edge and mm; a track's level crossing the road node, here node 1: edge
        # 0's end b, 40 m along it)
        R = {"edges": {"a": [0], "b": [1], "length": [40000]}, "crossings": [{"xy": [12000, 0], "road": [0, 12000], "foot": 3},
                                                                           {"xy": [40000, 0], "road": 1, "track": [1, 5]}, {"xy": [0, 0], "foot": 1}]}
        L = {"edge": [0, 0], "off": [150, [400, None, None, None]]}   # the parking strip is there at the first station only
        got, st = T.crossed(R, L, {0: p}, None)
        self.assertEqual(got, [[0, 0, 1200], [1, 0, 4000]])
        self.assertEqual(st["of them a track's level crossing at a road node"], 1)
        L["off"][1] = [None, 400, None, None]
        self.assertEqual(T.crossed(R, L, {0: p}, None)[0], [[0, 0, 1200], [0, 1, 1200], [1, 0, 4000]])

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
        # (within the lanes' spans only: edge 1's lane from 20 m on leaves its two last stations; edges of two nodes
        # each are apart, two that share a node are not; a road on another level is not beside the other)
        L["from"], L["to"] = [0, 0, 2000, 0], [4000, 4000, 4000, 4000]
        R["edges"].update({"a": [0, 2], "b": [1, 3]})
        got = T.realistic(R, L, P, lambda e, n: T.station_frame(P[e], n), None, plats)
        self.assertEqual((got["doubled"], got["doubled, their edges apart"]), (4, 4))
        R["edges"]["a"] = [0, 0]
        got = T.realistic(R, L, P, lambda e, n: T.station_frame(P[e], n), None, plats)
        self.assertEqual((got["doubled"], got["doubled, their edges apart"]), (4, 0))
        R["edges"]["level"] = [0, 1]
        self.assertEqual(T.realistic(R, L, P, lambda e, n: T.station_frame(P[e], n), None, plats)["doubled"], 0)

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

    def test_a_stub_in_a_junction_takes_its_street_s_width(self):
        # a stub of 2 m whose one station reads the wide street it lies in, then its own street; a third edge whose
        # last stations flare out
        xy = [[0, 0, 2000, 0], [2000, 0, 60000, 0], [62000, 0, 80000, 0]]
        R = {"edges": {"a": [0, 1, 2], "b": [1, 2, 3], "xy": xy, "length": [2000, 60000, 80000]}}
        C = {"edges": [{"e": 0, "kerb": [[-2000], [2000]]}, {"e": 1, "kerb": [[-500] * 6, [500] * 6]},
                       {"e": 2, "kerb": [[-400] * 5 + [-1000] * 3, [400] * 8]}]}
        P = {e: T.points(xy[e]) for e in range(3)}
        self.assertEqual(T.half_widths(C)[(0, 0)], 20.0)
        half = T.half_widths(C, R, P)
        self.assertEqual((half[(0, 0)], half[(0, 1)], half[(1, 0)]), (5.0, 5.0, 5.0))
        self.assertEqual((half[(2, 0)], half[(2, 1)]), (4.0, 6.0))   # (no more than one and a half of the whole edge's)

    def test_a_turn_is_an_arc_inside_its_headings_and_a_shift_an_s(self):
        o, east, north = np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0])
        south = -north
        k0, k1, kind = T.curve(o, east, np.array([8.0, -8.0]), south)
        self.assertEqual(kind, "arc")
        q = T.bezier(o, east, np.array([8.0, -8.0]), south, k0, k1, 33)
        self.assertLess(np.abs(np.hypot(q[:, 0], q[:, 1] + 8) - 8).max(), 0.01)   # (equal legs: the circle about (0, -8))
        # a left turn goes on into the junction first and passes wide of the corner: outside that circle, more so early
        k0, k1, kind = T.curve(o, east, np.array([8.0, 8.0]), north)
        q = T.bezier(o, east, np.array([8.0, 8.0]), north, k0, k1, 33)
        r = np.hypot(q[:, 0], q[:, 1] - 8)
        self.assertEqual((kind, k0 > k1 > 8 * 0.5523), ("arc", True))
        self.assertTrue((r >= 8 - 1e-9).all() and 8.4 < r.max() < 9.5 and r[:17].max() > r[17:].max())
        d = np.diff(q, axis=0)
        self.assertTrue((d[:-1, 0] * d[1:, 1] - d[:-1, 1] * d[1:, 0] > -1e-9).all())   # (and still turns one way only)
        k0, k1, kind = T.curve(o, east, np.array([20.0, 5.0]), north)             # unequal legs: it turns one way only
        d = np.diff(T.bezier(o, east, np.array([20.0, 5.0]), north, k0, k1, 33), axis=0)
        self.assertEqual(kind, "arc")
        self.assertTrue((d[:-1, 0] * d[1:, 1] - d[:-1, 1] * d[1:, 0] > -1e-9).all())
        self.assertTrue((d[:, 0] >= -1e-9).all() and (d[:, 1] >= -1e-9).all())    # (never back, never past its end)
        self.assertEqual(T.curve(o, east, np.array([12.0, 2.0]), east), (4.0, 4.0, "shift"))
        self.assertEqual(T.curve(o, east, np.array([-2.0, 5.0]), north)[2], "cramped")   # (the next lane starts behind)
        self.assertEqual(T.curve(o, east, np.array([0.0, 6.0]), -east)[2], "back")
        self.assertEqual(T.curve(o, east, o, north)[2], "none")
        # (two lanes in line a few cm apart, the next starting a little behind: they meet as they are, as `room` has it)
        self.assertEqual(T.curve(o, east, np.array([-0.06, -0.1]), east)[2], "none")
        self.assertEqual(T.curve(o, east, np.array([-0.06, -0.4]), east)[2], "cramped")

    def test_a_path_s_room(self):
        o, east, north = np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0])
        np.testing.assert_allclose(T.room(o, east, np.array([2.0, 2.0]), north), (4.0, 4.0))   # (legs of R_TURN at 90 degrees)
        np.testing.assert_allclose(T.room(o, east, np.array([9.0, 9.0]), north), (0.0, 0.0))
        np.testing.assert_allclose(T.room(o, east, np.array([6.0, 2.0]), east), (3.0, 3.0))    # (2 m across wants 12 along)
        np.testing.assert_allclose(T.room(o, east, np.array([0.0, 0.2]), east), (0.0, 0.0))
        np.testing.assert_allclose(T.room(o, east, np.array([2.0, 2.0]), north, T.R_BEND), (10.0, 10.0))   # (a street's bend)

    def test_a_lane_going_on_through_a_join_keeps_join_span_not_span(self):
        # lane 0 on an edge of 8.9 m (edge 1) turns right at its b into lane 1; no stop line holds it (`free`, a
        # driveway's node). Its edge begins at a join (node 1, two edges meeting): the lane goes on before it, so it
        # gives the turn all but JOIN_SPAN; where a third edge meets there, all but SPAN
        o, west, north = np.zeros(2), np.array([-1.0, 0.0]), np.array([0.0, 1.0])
        L, sh = {"edge": [1, 2]}, [(o, west, np.array([-0.3, 0.3]), north)]
        ra, _ = T.room(*sh[0])

        def moved(extra):
            # (node 2 the junction: the street goes on west, edge 3)
            E = {"length": [5000, 8900, 50000, 50000] + [50000] * extra, "a": [0, 1, 2, 2] + [1] * extra, "b": [1, 2, 3, 5] + [4] * extra}
            o_in, _, _ = T.give_room([(0, 1)], [(1, 0)], sh, L, {}, {}, {"edges": E}, free={(1, 1)})
            return o_in.get((1, 1), 0.0)
        self.assertGreater(ra, 8.9 - T.SPAN)
        self.assertAlmostEqual(moved(0), min(ra, 8.9 - T.JOIN_SPAN), places=2)
        self.assertAlmostEqual(moved(1), min(ra, 8.9 - T.SPAN), places=2)

    def test_a_join_s_room(self):
        # lane 0 ends at its edge's b (node 1), lane 1 starts at its edge's a there, 2 m to the left: a shift wanting
        # 12 m along, 6 of each lane
        o, east = np.zeros(2), np.array([1.0, 0.0])
        L, sh = {"edge": [0, 1]}, [(o, east, np.array([0.0, 2.0]), east)]

        def moved(length_1, joins_from):
            R = {"edges": {"length": [50000, length_1]}}
            o_in, o_out, n = T.give_room([(0, 1)], [(1, 0)], sh, L, {}, {}, R, joins_from=joins_from)
            return o_in.get((0, 1), 0.0), o_out.get((1, 0), 0.0)
        self.assertEqual(moved(50000, 0), (6.0, 6.0))      # (a join: no junction, both lanes give their share)
        self.assertEqual(moved(50000, 1), (6.0, 6.0))      # (before a junction with no stop line: as much)
        self.assertEqual(moved(8000, 0), (10.0, 2.0))      # (a short edge after: what it cannot give, the lane before)
        # (a street's bend at a join: a circle of R_BEND, not a turn's R_TURN)
        north = np.array([0.0, 1.0])
        R = {"edges": {"length": [50000, 50000]}}
        o_in, o_out, _ = T.give_room([(0, 1)], [(1, 0)], [(o, east, np.array([2.0, 2.0]), north)], L, {}, {}, R, joins_from=0)
        self.assertEqual((o_in[(0, 1)], o_out[(1, 0)]), (10.0, 10.0))

    def test_a_lane_on_the_rails_lies_on_the_track_s_line(self):
        # an edge east along y = 0, 100 m; a track along y = -1.0 + x / 400 (slightly askew); a lane 0.8 m right of the
        # edge (y -0.8) is on the rails and takes the track's place, a lane 3.5 m left (y 3.5) does not move
        import shapely
        P = {0: T.points([0, 0, 100000, 0])}
        L = {"edge": [0, 0], "kind": [T.KINDS.index("drive")] * 2, "off": [80, -350], "w": [300, 300]}
        held = {}

        def frames(e, n):
            if e not in held:
                held[e] = T.station_frame(P[e], n)
            return held[e]
        tl = np.array([shapely.LineString([(-10, -1.025), (110, -0.725)])], dtype=object)
        moved = T.onto_rails(L, P, frames, (tl, shapely.STRtree(tl)))
        self.assertEqual(moved, 10)
        s = (np.arange(10) + 0.5) * 10
        self.assertTrue(np.allclose(np.array(L["off"][0]) / 100, 1.0 - s / 400, atol=0.011), L["off"][0])
        self.assertEqual(L["off"][1], -350)
        # (a bus lane whose middle the division put 1.4 m off the track still holds its axis: wholly on it)
        L = {"edge": [0], "kind": [T.KINDS.index("bus")], "off": [-40], "w": [300]}
        T.onto_rails(L, P, frames, (tl, shapely.STRtree(tl)))
        self.assertTrue(np.allclose(np.array(L["off"][0]) / 100, 1.0 - s / 400, atol=0.011), L["off"][0])

    def test_a_lane_takes_the_line_of_the_track_whose_trams_run_its_way(self):
        # a street east along y = 0 with two tracks in it: track 0 along y = 0.4, its trams running west (its a to b
        # is east, the routes run it -1), track 1 along y = -2.6, running east. A lane driven east 0.3 m left of the
        # edge's line (y 0.3) holds track 0's axis, the nearer, all along: the wrong track of the two, and it takes
        # the line of track 1 beside it; the lane driven west there takes track 0's line
        import shapely
        P = {0: T.points([0, 0, 100000, 0])}
        held = {}

        def frames(e, n):
            if e not in held:
                held[e] = T.station_frame(P[e], n)
            return held[e]
        tl = np.array([shapely.LineString([(-10, 0.4), (110, 0.4)]), shapely.LineString([(-10, -2.6), (110, -2.6)])], dtype=object)
        track = (tl, shapely.STRtree(tl))
        ways = T.track_ways({"routes": [{"edges": [[0, -1, 0.0, 120.0]]}, {"edges": [[1, 1, 0.0, 120.0]]}]})
        self.assertEqual(ways, {0: {-1}, 1: {1}})
        drive = T.KINDS.index("drive")
        L = {"edge": [0, 0], "dir": [1, -1], "kind": [drive, drive], "off": [-30, -30], "w": [300, 300]}
        counts = {}
        moved = T.onto_rails(L, P, frames, track, ways=ways, counts=counts)
        self.assertEqual(set(L["off"][0]), {260})                # (driven east: on the eastbound track, 2.6 m right)
        self.assertEqual(moved, 20)
        self.assertEqual(set(L["off"][1]), {-40})                # (driven west: on that track's line, 0.4 m left)
        self.assertEqual(counts["lane stations along a track against them, put on the track beside running their way"], 10)
        # and so with a lane wide enough to hold the eastbound track at its strip's edge: all of it over, not a share
        L = {"edge": [0], "dir": [1], "kind": [drive], "off": [-30], "w": [400]}
        T.onto_rails(L, P, frames, track, ways=ways)
        self.assertEqual(set(L["off"][0]), {260})
        # nor onto a track beside on a bed of its own (the survey's tram area there): it stays where the division put it
        L = {"edge": [0], "dir": [1], "kind": [drive], "off": [-30], "w": [300]}
        counts = {}
        self.assertEqual(T.onto_rails(L, P, frames, track, ways=ways, counts=counts, beds=lambda p: p[1] < -1.5), 0)
        self.assertEqual(L["off"][0], -30)
        self.assertEqual(counts["lane stations against a track whose track beside lies on a bed of its own, left on their line"], 10)
        # with no track beside running its way (the other one's trams run west too) it stays where the division put it
        west = T.track_ways({"routes": [{"edges": [[0, -1, 0.0, 120.0], [1, -1, 0.0, 120.0]]}]})
        L = {"edge": [0], "dir": [1], "kind": [drive], "off": [-30], "w": [300]}
        self.assertEqual(T.onto_rails(L, P, frames, track, ways=west), 0)
        self.assertEqual(L["off"][0], -30)
        # a lane that crosses both tracks (5 m left of the westbound one at one end, 2 m right of the eastbound one at
        # the other: a carriageway the tracks swing across) keeps its line on both: a car gives way there
        L = {"edge": [0], "dir": [1], "kind": [drive], "off": [[-540 + 110 * k for k in range(10)]], "w": [[300] * 10]}
        before = list(L["off"][0])
        counts = {}
        self.assertEqual(T.onto_rails(L, P, frames, track, ways=ways, counts=counts), 0)
        self.assertEqual(L["off"][0], before)
        self.assertEqual(counts["lane stations along a track against them, put on the track beside running their way"], 0)
        self.assertEqual(counts["lane stations a track crosses, left on their line"], 4)   # (those by the eastbound track)
        # one that comes onto the eastbound track from its right and stays on it is drawn onto it
        L = {"edge": [0], "dir": [1], "kind": [drive], "off": [[560, 480, 400, 330, 290, 270, 265, 262, 258, 262]], "w": [[300] * 10]}
        T.onto_rails(L, P, frames, track, ways=ways)
        self.assertEqual(L["off"][0][:2], [560, 480])
        self.assertEqual(L["off"][0][3:], [260] * 7)
        # a lane driven east 2 m right of the line (y -2) holds the eastbound track's axis, further than nothing else
        L = {"edge": [0], "dir": [1], "kind": [drive], "off": [200], "w": [300]}
        T.onto_rails(L, P, frames, track, ways=ways)
        self.assertEqual(set(L["off"][0]), {260})
        # without the trams' ways (a track no route runs) the nearer track draws it, as before
        L = {"edge": [0], "dir": [1], "kind": [drive], "off": [-30], "w": [300]}
        T.onto_rails(L, P, frames, track, ways={})
        self.assertEqual(set(L["off"][0]), {-40})
        # a lane used both ways lies on either
        L = {"edge": [0], "dir": [0], "kind": [drive], "off": [-30], "w": [300]}
        T.onto_rails(L, P, frames, track, ways=ways)
        self.assertEqual(set(L["off"][0]), {-40})

    def test_a_lane_coming_onto_a_track_ends_clear_of_a_tram_s_body(self):
        # a street east along y = 0, 40 m; a track comes to it at 15 degrees from the right, 1.24 m from the lane's
        # end. The lane driven east ends 4.5 m earlier, where its middle is 2.3 m off the axis (by half metres); the
        # one driven west begins there and stays; so does a lane a track crosses at 45 degrees, and one on the rails
        import shapely
        P = {0: T.points([0, 0, 40000, 0]), 1: T.points([0, 100000, 40000, 0])}
        held = {}

        def frames(e, n):
            if e not in held:
                held[e] = T.station_frame(P[e], n)
            return held[e]
        t15 = math.tan(math.radians(15))
        tl = np.array([shapely.LineString([(0, -12), (60, -12 + 60 * t15)]), shapely.LineString([(0, 59), (60, 119)]),
                       shapely.LineString([(0, 100.3), (60, 100.3)])], dtype=object)
        track = (tl[:1], shapely.STRtree(tl[:1]))
        drive = T.KINDS.index("drive")
        L = {"edge": [0, 0], "dir": [1, -1], "kind": [drive, drive], "off": [0, -300], "w": [300, 300]}
        span = {0: (0.0, 40.0), 1: (0.0, 40.0)}
        ends, moved = T.clear_of_track(L, P, frames, span, {}, track)
        self.assertEqual((ends, moved), ({(0, 1): 4.5}, [0]))
        # (on what its end was already moved back, and with the direction's other lane)
        ends, _ = T.clear_of_track(L, P, frames, {0: (0.0, 39.0), 1: (0.0, 40.0)}, {(0, 1): 1.0, (0, 0): 2.0}, track)
        self.assertEqual(ends, {(0, 1): 4.5, (0, 0): 2.0})
        # (a short lane that cannot be clear keeps its end; a tunnel's road is not at the track)
        self.assertEqual(T.clear_of_track(L, P, frames, {0: (37.0, 40.0), 1: (0.0, 40.0)}, {}, track)[0], {})
        self.assertEqual(T.clear_of_track(L, P, frames, span, {}, track, ([-1], {"bridges": [[]], "tunnels": [[]]}))[0], {})
        # (a track across at 45 degrees, 0.7 m before the lane's end, and one the lane is on)
        for k in (1, 2):
            L = {"edge": [1], "dir": [1], "kind": [drive], "off": [0], "w": [300]}
            self.assertEqual(T.clear_of_track(L, P, frames, {0: (0.0, 40.0)}, {}, (tl[k:k + 1], shapely.STRtree(tl[k:k + 1])))[0], {})

    def test_a_road_on_another_level_than_the_track_is_not_on_its_rails(self):
        # a road's tunnel right under a track on the ground: its lane is neither on the rails nor drawn onto the line;
        # on the ground it is both. A track in a tunnel from 20 to 60 m: the tunnel's road is on it there (and 2 m
        # past its ends, OSM's), the ground's road only outside
        import shapely
        p = np.array([[0.0, 0.0], [100.0, 0.0]])
        G = {"edges": {"xy": [[0, 500, 100000, 500]]}}   # a track 0.5 m north of the road's line
        L = {"edge": [0], "dir": [1], "kind": [0], "off": [-30], "w": [300]}
        S = {"bridges": [[]], "tunnels": [[]]}
        self.assertEqual(T.on_rails(G, L, {0: p}, None, levels=([-1], S))[0], [])
        self.assertEqual(len(T.on_rails(G, L, {0: p}, None, levels=([0], S))[0]), 1)
        S = {"bridges": [[]], "tunnels": [[[20.0, 60.0]]]}
        self.assertEqual([T.track_level(S, 0, m) for m in (10, 18, 40, 62, 63)], [0, -1, -1, -1, 0])
        under = T.on_rails(G, L, {0: p}, None, levels=([-1], S))[0]
        self.assertEqual(len(under), 1)
        self.assertTrue(1700 <= under[0][1] <= 2100 and 5900 <= under[0][2] <= 6300, under)
        over = T.on_rails(G, L, {0: p}, None, levels=([0], S))[0]
        self.assertEqual(len(over), 2)
        P = {0: T.points([0, 0, 100000, 0])}
        held = {}

        def frames(e, n):
            if e not in held:
                held[e] = T.station_frame(P[e], n)
            return held[e]
        tl = np.array([shapely.LineString([(0, 0.5), (100, 0.5)])], dtype=object)
        L = {"edge": [0], "dir": [1], "kind": [0], "off": [-30], "w": [300]}
        self.assertEqual(T.onto_rails(L, P, frames, (tl, shapely.STRtree(tl)), levels=([-1], {"bridges": [[]], "tunnels": [[]]})), 0)
        self.assertEqual(L["off"][0], -30)

    def test_a_path_is_judged_as_the_file_holds_it(self):
        """A quarter turn of 6 m radius has no kink on the page's points, whatever it was fitted on (#1505)."""
        import junction_paths as jp
        k = 6 * 0.5523
        q = T.as_written(np.array([0.0, 0]), np.array([6.0, 6]), [round(k * 10), 0, 0, round(-k * 10), 1])
        self.assertEqual(jp.shape_faults(*jp.evenly(q)), set())
        self.assertTrue(np.allclose(q[-1], [6, 6]))
        self.assertTrue(np.allclose(np.hypot(q[:, 0], q[:, 1] - 6), 6, atol=0.05))
        kn = [(np.array([0.0, 0]), None, np.array([2.0, 0])), (np.array([6.0, 1]), np.array([2.0, 0]), np.array([2.0, 0])),
              (np.array([12.0, 0]), np.array([2.0, 0]), None)]
        q = T.as_written(np.array([0.0, 0]), np.array([12.0, 0]), [20, 0, -20, 0, 1], kn)
        self.assertAlmostEqual(float(q[:, 1].max()), 1.0, places=2)

    def test_a_way_back_runs_round_the_island_s_end(self):
        # a lane ending heading south at the origin, the next lane 8.75 m east heading north, 1 m further back: the way
        # back run on 19 m past the further end turns on a half circle of half the gap, its tip no tighter
        p0, t0 = np.array([0.0, 0.0]), np.array([0.0, -1.0])
        p1, t1 = np.array([8.75, 1.0]), np.array([0.0, 1.0])
        kn = T.u_turn(p0, t0, p1, t1, 19.0)
        self.assertEqual(len(kn), 5)
        q = T.knotted(kn, 200)
        self.assertTrue(np.allclose(q[0], p0) and np.allclose(q[-1], p1))
        self.assertAlmostEqual(-float(q[:, 1].min()), 19.0 + 8.75 / 2, delta=0.05)
        cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        at = np.arange(0, cum[-1], 0.05)   # (the radius read on points evenly apart)
        even = np.stack([np.interp(at, cum, q[:, 0]), np.interp(at, cum, q[:, 1])], axis=1)
        self.assertGreater(1 / float(np.abs(T.curvature(even)).max()), 8.75 / 2 * 0.95)

    def test_a_cycle_lane_goes_on_straight_through_a_junction(self):
        # a street east through a junction at x 50 (edges 0 and 1) and one turning north there (edge 2): each eastbound
        # edge has a driving lane and a cycle lane; the driving lane's paths go on and turn, the cycle lane only goes on
        P = {0: T.points([0, 0, 50000, 0]), 1: T.points([50000, 0, 50000, 0]), 2: T.points([50000, 0, 0, 50000])}
        D, C_ = T.KINDS.index("drive"), T.KINDS.index("cycle")
        L = {"edge": [0, 0, 1, 1, 2, 2], "dir": [1, 1, 1, 1, 1, 1], "i": [0, 1, 0, 1, 0, 1], "kind": [D, C_, D, C_, D, C_]}
        pairs, ends = [(0, 2), (0, 4)], [(1, 0), (1, 0)]
        got = T.cycle_paths(pairs, ends, L, P)
        self.assertEqual(got, ([(1, 3)], [(1, 0)]))

    def test_a_car_drives_a_lane_s_corner_as_a_curve(self):
        p = np.array([[0.0, 0.0], [30.0, 0.0], [30.0, 30.0]])
        L = {"edge": [0], "off": [0]}
        raw, q = T.lane_span(L, 0, {0: p}, None, 0, 60), T.drive_line(L, 0, {0: p}, None, 0, 60)
        self.assertEqual(len(raw), 3)
        np.testing.assert_allclose((q[0], q[-1]), (p[0], p[-1]), atol=1e-9)   # (its ends stay)
        self.assertGreater(np.hypot(*(q - p[1]).T).min(), 1.0)                # (the corner cut)
        hd = np.degrees(np.unwrap(np.arctan2(*np.diff(q, axis=0).T[::-1])))
        self.assertLess(np.abs(np.diff(hd)).max(), 45)                         # (turning a little each 3 m)

    def staggered(self, one_way=False):
        # a street west to east (edges 0, 1, 2) with a side street from the south at node 1 and one to the north at
        # node 2, 8 m on: edge 1 between them is the junction's inside
        xy = [[-50000, 0, 50000, 0], [0, 0, 8000, 0], [8000, 0, 50000, 0], [0, -40000, 0, 40000], [8000, 0, 0, 40000]]
        R = {"classes": ["residential"], "junctions": [[1], [2]], "build": "r1", "approaches": [], "crossings": [],
             "edges": {"a": [0, 1, 2, 4, 2], "b": [1, 2, 3, 1, 5], "cls": [0] * 5, "xy": xy,
                       "length": [50000, 8000, 50000, 40000, 40000]}}
        two = lambda n: [("drive", 1, 0, [0] * n, [300] * n, "-" * n)] + ([] if one_way and n == 1 else [("drive", -1, 0, [-300] * n, [0] * n, "-" * n)])  # noqa: E731
        return R, division({0: two(5), 1: two(1), 2: two(5), 3: two(4), 4: two(4)})

    def test_an_edge_its_mouths_leave_nothing_of_is_its_junction_s_inside(self):
        R, C = self.staggered()
        P = {e: T.points(R["edges"]["xy"][e]) for e in range(5)}
        M = T.mouths(C, R, P)
        self.assertEqual((M[(1, 0)], M[(1, 1)], M[(0, 1)]), (3.0, 3.0, 3.0))
        short, node_g = T.groups(R, M, set(P))
        self.assertEqual((short, node_g[1] == node_g[2], len(node_g)), ({1}, True, 2))
        self.assertEqual(T.groups(R, M, set(P), ring={1})[0], set())   # (a roundabout's ring keeps its lanes)
        doc, numbers = T.build(C, R, {"heads": []}, {"junctions": []}, {"edges": {"xy": [[0, 900000, 1000, 0]]}}, log=lambda *_: None)
        J = numbers["junctions"]
        self.assertEqual((numbers["lanes"]["lanes"], J["junctions"], J["junctions of several nodes"], J["movements"]), (8, 1, 1, 12))
        self.assertNotIn(1, doc["lanes"]["edge"])
        self.assertEqual(J["paths by their curve"].get("cramped", 0), 0)
        # (a turn's room: the lanes end at least R_TURN from where their two headings meet)
        self.assertGreaterEqual(min(doc["lanes"]["from"][ln] for ln, e in enumerate(doc["lanes"]["edge"]) if e == 2), 300)
        self.assertEqual(len(doc["connectors"]["c"]), 5 * 12)

    def test_a_lane_ends_at_its_stop_line_and_the_edges_past_it_are_the_junction_s(self):
        # a street west to east: edge 0 with the stop line 4 m before its end, edges 1 and 2 (3 m each) up to node 3,
        # where a street crosses; the approach is edge 2's, its stop on edge 0
        R = {"edges": {"a": [0, 1, 2, 3, 3], "b": [1, 2, 3, 4, 5], "length": [50000, 3000, 3000, 40000, 40000]},
             "approaches": [{"edge": 2, "dir": 1, "src": "osm", "stop": 46000, "stopEdge": [0, 1]},
                            {"edge": 3, "dir": -1, "src": "edge", "stop": 13000}, {"edge": 4, "dir": -1, "src": "zebra", "stop": 9000}]}
        self.assertEqual(T.before_stop(R), {1, 2})
        P = {e: None for e in range(5)}
        self.assertEqual(T.stop_lines(R, {}, P, short={1, 2}), {(0, 1): 4.0, (4, 0): 9.0})   # (a rule's 13 m is no evidence)
        short, node_g = T.groups(R, {}, set(P), inside={1, 2})
        self.assertEqual((short, len({node_g[n] for n in (1, 2, 3)})), ({1, 2}, 1))

    def test_a_path_leads_only_where_the_inside_s_directions_do(self):
        R, C = self.staggered(one_way=True)   # the inside edge is driven west to east only
        doc, numbers = T.build(C, R, {"heads": []}, {"junctions": []}, {"edges": {"xy": [[0, 900000, 1000, 0]]}}, log=lambda *_: None)
        self.assertEqual(numbers["junctions"]["movements"], 8)   # (from node 2 nothing reaches node 1's streets)

    def test_no_way_back_where_another_leads_on(self):
        # into node 0 from the west; one street leaves straight on, another back beside the way in (170 degrees)
        R = {"junctions": [[0]], "approaches": [],
             "edges": {"a": [1, 0, 0], "b": [0, 2, 3], "length": [50000] * 3}}
        back = np.array([[0.0, 0.0], [-50 * math.cos(math.radians(10)), 50 * math.sin(math.radians(10))]])
        P = {0: np.array([[-50.0, 0], [0, 0]]), 1: back, 2: np.array([[0.0, 0], [50, 0]])}
        one = [("drive", 1, 0, [-150] * 5, [150] * 5, "-----")]
        L, into, out_of = T.lanes_from(division({e: one for e in range(3)}))
        pairs, _, st, _, _ = T.junction_paths(R, {"heads": []}, into, out_of, P)
        self.assertEqual((pairs, st["ways back left out"]), ([(into[(0, 1)][0], out_of[(2, 1)][0])], 1))

    def test_a_lane_s_span_between_its_ends(self):
        p = np.array([[0.0, 0.0], [40.0, 0.0]])
        L = {"edge": [0, 0, 0], "off": [[100, 100, None, 300], 200, [None, 100, 100, None]]}
        fr = lambda e, n: T.station_frame(p, n)   # noqa: E731
        np.testing.assert_allclose(T.lane_span(L, 0, {0: p}, fr, 2, 38), [[2, -1], [5, -1], [15, -1], [35, -3], [38, -3]])
        np.testing.assert_allclose(T.lane_span(L, 1, {0: p}, fr, 2, 38), [[2, -2], [38, -2]])
        np.testing.assert_allclose(T.lane_span(L, 2, {0: p}, fr, 0, 40), [[10, -1], [15, -1], [25, -1], [30, -1]])   # (half a station either side)

    def test_the_file_s_content(self):
        R, P, C = self.cross()
        R["edges"]["xy"] = [[int(v * 1000) for v in (P[e][0][0], P[e][0][1], P[e][1][0] - P[e][0][0], P[e][1][1] - P[e][0][1])] for e in range(4)]
        doc, numbers = T.build(C, R, {"heads": []}, {"junctions": []}, {"edges": {"xy": [[-50000, -500, 100000, 0]]}}, log=lambda *_: None)
        self.assertEqual((len(doc["lanes"]["edge"]), len(doc["connectors"]["a"]), doc["kinds"]), (8, 12, list(T.KINDS)))
        self.assertRegex(doc["build"], "^[0-9a-f]{8}$")   # (its identity, which a tile names)
        self.assertEqual(numbers["lanes"]["edge directions by driving lanes at their far end"], {1: 8})
        self.assertTrue(doc["over"])   # (the track along the west-east street is crossed by the turns over it)
        # (the track lies 0.5 m south of the street's line: the lanes on that side, one of each edge, are on it)
        self.assertEqual(sorted({r[0] for r in doc["rails"]}), [0, 3])

    def test_a_car_park_s_lanes_are_for_its_own_places_only(self):
        R, P, C = self.cross()
        R["edges"]["xy"] = [[int(v * 1000) for v in (P[e][0][0], P[e][0][1], P[e][1][0] - P[e][0][0], P[e][1][1] - P[e][0][1])] for e in range(4)]
        doc, numbers = T.build(C, R, {"heads": []}, {"junctions": []}, {"edges": {"xy": [[-50000, -500, 100000, 0]]}}, log=lambda *_: None,
                               local={0: "aisle"})
        mine = [ln for ln, e in enumerate(doc["lanes"]["edge"]) if e == 0]
        self.assertEqual(doc["local"], [[ln, "aisle"] for ln in mine])
        self.assertEqual(numbers["lanes"]["driving lanes for their own places only, by why"], {"aisle": len(mine)})
        # (the paths into and out of them stay)
        self.assertTrue(set(mine) & set(doc["connectors"]["a"] + doc["connectors"]["b"]))


class Fit(unittest.TestCase):
    """Step 4 of #1188's plan: a path fitted in its junction, off the kerbs, islands and other lanes."""

    class Surface:
        """A street surface of road everywhere but where `hole` says (an island), every square read."""
        cell = 10.0

        class All:
            def __contains__(self, k):
                return True

        def __init__(self, hole):
            self.hole, self.sq = hole, self.All()

        def at(self, x, y):
            return np.where(self.hole(np.asarray(x), np.asarray(y)), 0, 1).astype(np.uint8)

    def lanes(self, level=(0, 0)):
        # an east-west street, lane 0 east at y = -1.75 and lane 1 west at y = 1.75, both 3.5 m wide (edges 0 and 1,
        # both drawn west to east: a lane's points run along its edge, its direction says which way it is driven)
        L = {"edge": [0, 1], "dir": [1, -1], "kind": [0, 0], "w": [350, 350]}
        lines = {0: np.array([[-30.0, -1.75], [30.0, -1.75]]), 1: np.array([[-30.0, 1.75], [30.0, 1.75]])}
        return L, T.strips(L, lines, list(level))

    def test_a_path_on_an_oncoming_lane_or_an_island_is_on_a_fault(self):
        L, st = self.lanes()
        along = np.stack([np.linspace(-20, 20, 24), np.full(24, 1.75)], axis=1)   # (eastward, in lane 1's strip)
        own = np.stack([np.linspace(-20, 20, 24), np.full(24, -1.75)], axis=1)
        bad, names = T.faults([along, own], [(0, 0), (0, 0)], L, st)
        self.assertEqual((bad[1], names[1]), (0, set()))
        self.assertGreater(bad[0], 15)
        self.assertEqual(names[0], {"an oncoming lane"})
        many = [along, None, own, along[:-4], along]
        batch, labels = T.faults(many, [(0, 0)] * len(many), L, st)
        for i, curve in enumerate(many):
            single, label = T.faults([curve], [(0, 0)], L, st)
            self.assertEqual((batch[i], labels[i]), (single[0], label[0]))
        # (on another level the lane is none: a bridge over the path)
        _, st_up = self.lanes(level=(0, 1))
        self.assertEqual(T.faults([along], [(0, 0)], L, st_up)[1][0], set())
        surf = self.Surface(lambda x, y: np.hypot(x, y + 1.75) < 1.0)
        bad, names = T.faults([own], [(0, 0)], L, (st[0][:0], st[1][:0], st[2][:0], st[3][:0], st[4], st[5]), surf)
        self.assertEqual(names[0], {"an island or green"})

    def test_a_curve_over_an_island_takes_other_handles(self):
        p0, t0, p1, t1 = np.zeros(2), np.array([1.0, 0.0]), np.array([10.0, 10.0]), np.array([0.0, 1.0])
        k0, k1, kind = T.curve(p0, t0, p1, t1)
        q = T.bezier(p0, t0, p1, t1, k0, k1, T.N_FIT)
        mid = q[T.N_FIT // 2]
        # (an island 0.6 m round on the curve's middle: the curve kept clears it by half a car's width, CAR_HALF)
        surf = self.Surface(lambda x, y: np.hypot(x - mid[0], y - mid[1]) < 0.6)
        L = {"edge": [], "dir": [], "kind": [], "w": []}
        st = T.strips(L, {})
        lines = [T.bezier(p0, t0, p1, t1, k0, k1)]
        scaled, first, kept = T.fit([(0, p0, t0, p1, t1, k0, k1, kind)], lines, [(0, 1)], L, st, surf)
        self.assertEqual((first[0], kept.get(0)), ({"an island or green"}, None))
        self.assertIn(0, scaled)
        s0, s1 = scaled[0]
        got = T.bezier(p0, t0, p1, t1, k0 * s0, k1 * s1, T.N_FIT)
        self.assertGreater(np.hypot(got[:, 0] - mid[0], got[:, 1] - mid[1]).min(), 0.6 + T.CAR_HALF - 1e-9)
        k = T.curvature(got)
        self.assertLessEqual(np.abs(k).max(), max(np.abs(T.curvature(q)).max(), 1 / T.R_MIN) + 1e-9)
        self.assertFalse((k > 0.005).any() and (k < -0.005).any())   # (it turns one way)

    def test_opposite_left_turns_in_each_other_s_way_are_parted_where_there_is_room(self):
        # from the south heading north, left to the west; from the north heading south, left to the east
        a = (0, np.array([2.0, -10]), np.array([0.0, 1]), np.array([-10.0, 2]), np.array([-1.0, 0]))
        b = (1, np.array([-2.0, 10]), np.array([0.0, -1]), np.array([10.0, -2]), np.array([1.0, 0]))
        tight = [T.bezier(p0, t0, p1, t1, 3.0, 3.0) for _, p0, t0, p1, t1 in (a, b)]   # (each before the middle)
        (_, _, gap, span), = T.opposite_lefts([a + (3.0, 3.0, "arc"), b + (3.0, 3.0, "arc")], tight)
        self.assertGreater(gap, T.CAR)
        self.assertAlmostEqual(span, float(np.hypot(4, 20)), places=6)
        # (each round the far side of the middle: the two curves cross)
        parts = [a + (11.0, 11.0, "arc"), b + (11.0, 11.0, "arc")]
        wide = [T.bezier(p0, t0, p1, t1, 11.0, 11.0) for _, p0, t0, p1, t1 in (a, b)]
        self.assertEqual(T.opposite_lefts(parts, wide)[0][2], 0.0)
        L = {"edge": [], "dir": [], "kind": [], "w": []}
        scaled, kept = {}, {}
        n = T.apart(parts, wide, scaled, kept, [(0, 1), (2, 3)], L, T.strips(L, {}))
        self.assertEqual((n["pairs"], n["of them crossing"], n["pairs moved apart"], n["in each other's way now"]), (1, 1, 1, 0))
        self.assertEqual(n["in each other's way by span, before"], [0, 1, 0, 0])
        self.assertTrue(scaled and all(max(v) <= 1.0 for v in scaled.values()), scaled)   # (shorter handles: before the middle)
        self.assertGreaterEqual(T.opposite_lefts(parts, wide)[0][2], T.CAR)
        # (no sharper than R_MIN, or than it was)
        was = np.abs(T.curvature(T.bezier(*a[1:], 11.0, 11.0, T.N_FIT))).max()
        k = T.curvature(T.bezier(*a[1:], 11.0 * scaled.get(0, (1, 1))[0], 11.0 * scaled.get(0, (1, 1))[1], T.N_FIT))
        self.assertLessEqual(np.abs(k).max(), max(was, 1 / T.R_MIN) + 1e-9)
        # (no room: a junction 8 m across, the build's two curves cross and none of the R_MIN's parts them; kept)
        c = (0, np.array([1.5, -4]), np.array([0.0, 1]), np.array([-4.0, 1.5]), np.array([-1.0, 0]))
        d = (1, np.array([-1.5, 4]), np.array([0.0, -1]), np.array([4.0, -1.5]), np.array([1.0, 0]))
        k0, k1, kind = T.curve(*c[1:])
        parts = [c + (k0, k1, kind), d + (k0, k1, kind)]
        own_ = [T.bezier(p0, t0, p1, t1, k0, k1) for _, p0, t0, p1, t1 in (c, d)]
        scaled = {}
        n = T.apart(parts, own_, scaled, {}, [(0, 1), (2, 3)], L, T.strips(L, {}))
        self.assertEqual((n["of them crossing"], n["pairs moved apart"], n["in each other's way by span, now"], scaled), (1, 0, [1, 0, 0, 0], {}))
        (why, count), = n["pairs no curves parted, by why"].items()
        self.assertEqual(count, 1)
        self.assertIn("sharper than R_MIN", why)
        # (why a pair stays: turns whose lines from end to end cross, whatever the curve; else by the curves tried)
        e = (2, np.array([-8.0, -4]), np.array([0.0, -1]), np.array([10.0, -12]), np.array([1.0, 0]))
        self.assertIn("cross by their ends", T.left_why(a, e, [], [], False))
        self.assertIn("another opposite left turn", T.left_why(a, b, [], [], True))
        self.assertIn("more on a fault", T.left_why(a, b, tight[:1], tight[1:], False))
        far = [T.bezier(*x[1:], 11.0, 11.0) for x in (a, b)]
        self.assertIn("no curve of the handles tried", T.left_why(a, b, far[:1], far[1:], False))


class Round(unittest.TestCase):
    """A path over a kerb or an island is led round it, and nothing about it gets worse (#1505)."""

    class Ground:
        """Road `wide` m either side of the x axis, with an island 4 m by 2 m about the origin."""
        cell, sq = 300.0, {(i, j) for i in (-1, 0) for j in (-1, 0)}

        def __init__(self, wide=10.0, low=None):
            self.wide, self.low = wide, -wide if low is None else low

        def at(self, x, y):
            return np.where((y < self.wide) & (y > self.low) & ~((np.abs(x) < 2) & (np.abs(y) < 1)), 1, 0).astype(np.uint8)

    E = np.array([1.0, 0.0])

    def led(self, ground, beside=(), tracks=(), ways=None, against=None, **kw):
        """The path from (-15, 0) to (15, 0) beside others straight at these y; returns the knots, the counts and the lines."""
        import shapely
        ys = (0.0, *beside)
        ends = [(np.array([-15.0, y]), np.array([15.0, y])) for y in ys]
        lines = [T.bezier(a, self.E, b, self.E, 10, 10) for a, b in ends]
        parts = [(c, a, self.E, b, self.E, 10, 10, "shift") for c, (a, b) in enumerate(ends)]
        # (against: a lane the other way, its line and its number after the paths' own)
        m = 2 * len(ys)
        L = {"edge": list(range(m + 1)), "w": [300] * (m + 1), "dir": [1] * (m + 1), "kind": [0] * (m + 1)}
        st = T.strips(L, {} if against is None else {m: np.asarray(against, float)})
        tl = np.array([shapely.LineString(q) for q in tracks], dtype=object)
        knots, counts = T.ways_round(parts, lines, [(2 * c, 2 * c + 1) for c in range(len(ys))], L, st, ground,
                                     (tl, shapely.STRtree(tl)) if len(tl) else None, ways=ways, **kw)
        return knots, counts, lines

    def why(self, counts):
        return sorted(k for k in counts if k.startswith("left: "))

    def test_round_an_island(self):
        import junction_paths as jp
        knots, n, (q,) = self.led(self.Ground())
        self.assertEqual((sorted(knots), n["led round, no fault left"]), ([0], 1))
        self.assertEqual(jp.check([q], self.Ground())[0], {})
        self.assertGreaterEqual(jp.sharpest(q), T.R_MIN)
        np.testing.assert_allclose((q[0], q[-1]), ((-15, 0), (15, 0)), atol=1e-6)

    def test_no_room_no_way(self):
        knots, n, (q,) = self.led(self.Ground(1.5))
        self.assertEqual((knots, len(self.why(n)), float(np.abs(q[:, 1]).max())), ({}, 1, 0.0))

    def test_a_path_whose_lane_ends_off_the_road_is_left(self):
        knots, n, _ = self.led(self.Ground(), judged={0: False})
        self.assertEqual((knots, n["paths over a kerb or an island once fitted"]), ({}, 0))

    def test_not_into_the_path_beside(self):
        # (road for a way round above alone; a path 3.2 m above is come at, one 7 m above is not)
        ground = self.Ground(10, low=-1.2)
        self.assertEqual(sorted(self.led(ground, beside=(7.0,))[0]), [0])
        knots, n, _ = self.led(ground, beside=(3.2,))
        self.assertEqual((knots, self.why(n)), ({}, ["left: in another path's way"]))
        self.assertEqual(n["pairs of paths a car's way apart or less, before"], n["pairs of paths a car's way apart or less, now"])

    def test_not_into_a_path_led_round_before_it(self):
        # (two islands 5 m apart and road between them alone: the first path takes the room, there is none for a second)
        class Between(self.Ground):
            def at(self, x, y):
                return np.where((y > -1.2) & (y < 6.2) & ~((np.abs(x) < 2) & ((np.abs(y) < 1) | (np.abs(y - 5) < 1))), 1, 0).astype(np.uint8)
        with mock.patch.object(T.Others, "nearer", lambda *a: None):
            self.assertEqual(sorted(self.led(Between(), beside=(5.0,))[0]), [0, 1])
        knots, n, (a, b) = self.led(Between(), beside=(5.0,))
        import shapely
        self.assertEqual((len(knots), self.why(n)), (1, ["left: in another path's way"]))
        self.assertGreaterEqual(shapely.LineString(a).distance(shapely.LineString(b)), T.IN_THE_WAY)

    def test_not_over_the_other_way_s_lane(self):
        # (3 m of it: fewer points on a fault than over the island, and still head on)
        ground = self.Ground(10, low=-1.2)
        self.assertIn(0, self.led(ground, against=[(-0.8, 3.0), (0.8, 3.0)])[0])          # (a lane his way)
        knots, n, _ = self.led(ground, against=[(0.8, 3.0), (-0.8, 3.0)])
        self.assertEqual((knots, self.why(n)), ({}, ["left: against the other way's lane"]))

    def test_each_stiffness_is_tried_on_what_is_measured(self):
        import junction_paths as jp
        seen, asked, real = [], [], jp.way_round

        def round_(*a, **k):
            seen.append(k["stiff"])
            return real(*a, **k)
        with mock.patch.object(jp, "way_round", round_), mock.patch.object(T, "worse_way", lambda old, new, was, now: asked.append((was, now)) or "no"):
            self.led(self.Ground())
        self.assertEqual(seen, sorted(set(seen)))
        self.assertGreaterEqual(len(seen), 3)
        was, now = asked[0]
        self.assertAlmostEqual(was["middle"], 4, delta=0.6)
        self.assertGreater(was["side"], 4)
        self.assertEqual((now["middle"], now["side"], now["faults"]), (0, 0, set()))

    def test_two_paths_that_were_in_each_other_s_way_stay_free_to_move(self):
        ground = self.Ground(10, low=-1.2)
        self.assertIn(0, self.led(ground, beside=(1.7,))[0])

    def test_not_along_a_track_against_its_trams(self):
        ground = self.Ground(10, low=-1.2)
        track = [np.array([[-40.0, 3.0], [40.0, 3.0]])]
        self.assertEqual(sorted(self.led(ground, tracks=track, ways={0: {1}})[0]), [0])
        knots, n, _ = self.led(ground, tracks=track, ways={0: {-1}})
        self.assertEqual((knots, self.why(n)), ({}, ["left: on the rails against the trams, or over one more track"]))

    def test_metres_against_the_trams(self):
        import shapely
        tl = np.array([shapely.LineString([(-40, 1), (40, 1)])], dtype=object)
        track, q = (tl, shapely.STRtree(tl)), T.bezier(np.array([-15.0, 0]), self.E, np.array([15.0, 0]), self.E, 10, 10)
        up = np.array([[0.0, -10], [0, 10]])
        self.assertAlmostEqual(T.against_trams([q], track, {0: {-1}})[0], 30, delta=0.5)
        self.assertEqual(T.against_trams([q, up, None], track, {0: {1}}).tolist(), [0, 0, 0])
        self.assertEqual(T.against_trams([q, up], track, {}).tolist(), [0, 0])
        self.assertEqual(T.against_trams([up], track, {0: {-1}}).tolist(), [0])
        self.assertEqual(T.against_trams([q], track, {0: {-1}}, {"bridges": [[(0, 80)]], "tunnels": [[]]}).tolist(), [0])

    def test_every_batch_is_led(self):
        """Two paths far apart over two islands, a batch each."""
        class Two(self.Ground):
            def at(self, x, y):
                return np.where((np.abs(x) < 2) & ((np.abs(y) < 1) | (np.abs(y - 40) < 1)), 0, 1).astype(np.uint8)
        before, T.FIT_BATCH = T.FIT_BATCH, 1
        try:
            self.assertEqual(sorted(self.led(Two(), beside=(40.0,))[0]), [0, 1])
        finally:
            T.FIT_BATCH = before

    def test_nowhere_worse_than_the_curve_before(self):
        x = np.linspace(-15, 15, 61)
        straight, eased = np.stack([x, 0 * x], axis=1), np.stack([x, 1.5 * np.exp(-(x / 7) ** 2)], axis=1)
        wild = np.stack([x, 3 * np.sin(x / 4)], axis=1)
        corner = np.array([[-15.0, 0], [0, 0], [0, 15]])
        over, wheel = {"middle over a sidewalk"}, {"side over a sidewalk"}

        def of(faults=(), middle=0.0, side=0.0, against=0.0, tracks=0):
            return {"faults": set(faults), "middle": middle, "side": side, "against": against, "tracks": tracks}
        bad = of(over, 5, 6)
        self.assertIsNone(T.worse_way(straight, eased, bad, of()))
        self.assertIsNone(T.worse_way(straight, eased, bad, of(wheel, 0, 2)))
        for new, was, now, why in ((eased, bad, of(over, 6, 0), "further over a kerb"), (eased, bad, of(over, 5, 7), "further over a kerb"),
                                   (eased, of(wheel, 0, 6), of(over, 3, 0), "further over a kerb"),       # (a wheel, then all of it)
                                   (eased, of(), of(wheel, 0, 1), "further over a kerb"),
                                   (eased, bad, of(against=1), "on the rails against the trams, or over one more track"),
                                   (eased, bad, of(tracks=2), "on the rails against the trams, or over one more track"),
                                   (corner, bad, of(), "a turn too sharp"), (eased, bad, of({"kink"}), "a turn too sharp"),
                                   (eased, bad, of({"detour"}), "too long a way"), (wild, bad, of(), "too long a way"),
                                   (eased, bad, of({"s-bend", *wheel}, 0, 2), "out and back, and no kerb the less")):
            self.assertEqual(T.worse_way(straight, new, was, now), why)
        self.assertIsNone(T.worse_way(corner, corner, bad, of()))        # (as sharp as it was)
        self.assertIsNone(T.worse_way(straight, eased, bad, of({"s-bend"})))

    def test_the_file_holds_the_way_round(self):
        """The city's build on a crossing with an island on the way straight on: what the file holds, drawn, runs clear of it."""
        import junction_paths as jp
        R, P, C = Tool().cross()
        R["edges"]["xy"] = [[int(v * 1000) for v in (P[e][0][0], P[e][0][1], P[e][1][0] - P[e][0][0], P[e][1][1] - P[e][0][1])] for e in range(4)]

        class Ground(self.Ground):
            def at(self, x, y):       # (the lane east lies 1.5 m south of the street's line)
                return np.where((np.abs(x) < 0.8) & (np.abs(y + 1.2) < 0.6), 0, 1).astype(np.uint8)

        def built():
            return T.build(C, R, {"heads": []}, {"junctions": []}, {"edges": {"xy": [[-50000, -30500, 100000, 0]]}}, surface=Ground(), log=lambda *_: None)
        ends_of, real = {}, T.ways_round

        def round_(*a, **k):
            got = real(*a, **k)
            ends_of.update({c: T.knot_handles(kn) for c, kn in got[0].items()})
            return got
        with mock.patch.object(T, "ways_round", round_):
            doc, numbers = built()
        with mock.patch.object(T, "ways_round", lambda *a, **k: ({}, {})):
            _, without = built()
        n = numbers["junctions"]["paths led round a kerb or an island"]
        self.assertGreater(n.get("led round, no fault left", 0), 0)
        led = [k[0] for k in doc["connectors"]["k"]]
        pairs, _, lines = jp.drawn(doc, R)
        got, seen = jp.check(lines, Ground())
        self.assertTrue(led and set(led) <= set(seen))
        for k in doc["connectors"]["k"]:       # (the ends' handles are the knots': a reader without knots draws those)
            c = k[0]
            self.assertTrue(any(doc["connectors"]["c"][5 * c:5 * c + 4]))
            np.testing.assert_array_equal(doc["connectors"]["c"][5 * c:5 * c + 4], ends_of[c])
        clear = [c for c in led if not set(got.get(c, ())) & set(jp.OBSTACLES)]
        self.assertGreaterEqual(len(clear), n["led round, no fault left"])
        # (and the count of the paths left on a fault is of the paths as the file has them)
        left = [x["junctions"]["paths fitted in their junction"]["on a fault, by the curve kept"] for x in (without, numbers)]
        self.assertLess(left[1], left[0])


if __name__ == "__main__":
    unittest.main()
