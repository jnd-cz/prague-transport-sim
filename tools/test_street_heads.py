# SPDX-License-Identifier: AGPL-3.0-or-later
"""The car and walkers' heads and the controllers (tools/street_heads.py, #1035): python -P -E tools/test_street_heads.py.

A made-up crossroads in metres, built by tools/street_graph.py: a street along x with a traffic signal on its western
approach, a side street along y, a signalled zebra across the street 15 m west of the junction; the survey's signal
points at the car head's spot and at the zebra's south end."""
import os
import sys
import unittest
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_graph as sg  # noqa: E402
import street_heads as sh  # noqa: E402
from test_street_graph import graph_of  # noqa: E402


def crossroads(extra=()):
    P = {1: (-100, 0), 2: (-15, 0), 3: (-10, 0), 4: (0, 0), 5: (100, 0), 6: (0, -100), 7: (0, 100),
         8: (-15, -8), 9: (-15, 8), 20: (60, 60)}
    way = lambda wid, ids, tags: (wid, [P[i] for i in ids], ids, tags)  # noqa: E731
    ways = [way(10, [1, 2, 3, 4, 5], {"highway": "secondary", "lanes": "2"}),
            way(11, [6, 4, 7], {"highway": "tertiary"}),
            way(12, [8, 2, 9], {"highway": "footway", "footway": "crossing", "crossing": "traffic_signals"})] +         [way(*w) for w in extra]
    tagged = {2: {"highway": "crossing", "crossing": "traffic_signals"},
              3: {"highway": "traffic_signals", "traffic_signals:direction": "forward"}}
    res = sg.build(ways, set(), tagged, graph_of([((500, 500), (600, 500))]), log=lambda *a: None)
    keys = ("cls", "oneway", "lanes", "level", "car", "psv")
    rn, re_ = sg.columns(res["roads"], keys)
    fn, fe = sg.columns(res["foot"], ("cls", "on"))
    xs = [{k: ([sg.mm(v[0]), sg.mm(v[1])] if k == "xy" else v) for k, v in c.items()} for c in res["crossings"]]
    app = [{**a, "stop": sg.mm(a["stop"])} for a in res["approaches"]]
    return {"nodes": rn, "edges": re_, "junctions": res["junctions"], "approaches": app, "crossings": xs}, \
        {"nodes": fn, "edges": fe}


class Heads(unittest.TestCase):
    def setUp(self):
        roads, foot = crossroads()
        self.R, self.F = sh.Graph(roads), sh.Graph(foot)
        self.roads = roads
        self.of = [-1] * len(self.R.ids)
        for j, v in enumerate(roads["junctions"]):
            for i in v:
                self.of[i] = j
        self.ctl = sh.junction_ctl(self.R, roads["junctions"])
        # (the survey: a signal at the western approach's spot, 1 m past its stop line and its lane's 3.25 m plus 1 m
        # to the right, i.e. south; one at the zebra's south end)
        self.S = np.array([[-9.0, -4.4], [-15.3, -3.6]])
        self.T = sh.survey_tree(self.S)

    def test_the_controller_is_the_junctions_lowest_osm_node(self):
        (j,) = [j for j, v in enumerate(self.roads["junctions"]) if 4 in [self.R.ids[i] for i in v]]
        self.assertEqual(self.ctl[j], "j4")
        self.assertEqual(sh.signalled_junctions(self.roads["approaches"]), {j})

    def test_a_car_head_per_approach_its_pole_on_the_survey_or_at_the_spot(self):
        sig = sh.signalled_junctions(self.roads["approaches"])
        cars = {h["id"]: h for h in sh.car_heads(self.R, self.roads["junctions"], self.of, self.roads["approaches"], sig,
                                                   self.ctl, self.S, self.T)}
        # (four ways into it: the street from each side, the side street from each side; a way's two by their direction)
        self.assertEqual(sorted(cars), ["car@10+>4", "car@10->4", "car@11+>4", "car@11->4"])
        west = [h for h in sh.car_heads(self.R, self.roads["junctions"], self.of, self.roads["approaches"], sig,
                                          self.ctl, self.S, self.T) if h["stopSrc"] == "osm"]
        self.assertEqual(len(west), 1)
        (w,) = west
        self.assertEqual((w["cls"], w["pole"], w["ctl"]), ("survey", [-9.0, -4.4], "j4"))
        # (the other approaches have no stop line mapped: the junction's edge, EDGE_AT before the node by the
        # street's class, their pole at the spot)
        edge = {h["id"]: h for h in cars.values() if h["stopSrc"] == "edge"}
        self.assertEqual(sorted(edge), ["car@10->4", "car@11+>4", "car@11->4"])
        self.assertTrue(all(h["cls"] == "edge" for h in edge.values()))
        x, y = self.R.point(
            edge["car@11+>4"]["stop"][0], edge["car@11+>4"]["stop"][1] / 1000)[:2]
        self.assertEqual((round(x, 1), round(y, 1)), (0.0, -sg.EDGE_AT["main"]))    # (tertiary: a main road)
        self.assertEqual(len(w["exits"]), 3)

    def test_a_service_road_gets_a_head_only_where_osm_maps_something_before_the_junction(self):
        roads, _ = crossroads([(13, [20, 4], {"highway": "service", "service": "parking_aisle"})])
        R = sh.Graph(roads)
        of = [-1] * len(R.ids)
        for j, v in enumerate(roads["junctions"]):
            for i in v:
                of[i] = j
        sig = sh.signalled_junctions(roads["approaches"])
        cars = sh.car_heads(R, roads["junctions"], of, roads["approaches"], sig, sh.junction_ctl(R, roads["junctions"]),
                            self.S, self.T)
        self.assertEqual(sorted(h["id"] for h in cars), ["car@10+>4", "car@10->4", "car@11+>4", "car@11->4"])

    def test_a_stop_line_placed_by_the_maintainer_lies_on_its_street(self):
        sig = sh.signalled_junctions(self.roads["approaches"])
        cars = {h["id"]: h for h in sh.car_heads(self.R, self.roads["junctions"], self.of, self.roads["approaches"], sig,
                                                   self.ctl, self.S, self.T)}
        h = cars["car@11+>4"]    # (the side street from the south)
        q, mm_, dq = sh.stop_on(self.R, self.of, *h["_app"], (1.5, -7.0))
        x, y = self.R.point(q, mm_ / 1000)[:2]
        self.assertEqual((round(x, 1), round(y, 1), dq), (0.0, -7.0, h["_app"][1]))
        self.assertIsNone(sh.stop_on(self.R, self.of, *h["_app"], (25.0, -7.0)))    # (beyond STOP_FACT_REACH)

    def moved(self, points, keep=(), walked=(), osm=None):
        S = np.array(points, float)
        sig = sh.signalled_junctions(self.roads["approaches"])
        cars = sh.car_heads(self.R, self.roads["junctions"], self.of, self.roads["approaches"], sig, self.ctl, S,
                            sh.survey_tree(S))
        for h in cars if osm else ():
            h["_osm"] = osm
        got = sh.to_signals(self.R, self.of, cars, S, keep=keep, walked=walked)
        return got, {h["id"]: h for h in cars}

    def test_a_line_in_the_junctions_mouth_goes_back_to_the_surveys_signal(self):
        # (the side street from the south: its line at the junction's edge, its signal 11 m before that)
        at = -sg.EDGE_AT["main"]
        got, cars = self.moved([[4.0, at - 11.0]])
        self.assertEqual(got, [("car@11+>4", 11.0 + sh.CAR_AHEAD)])
        h = cars["car@11+>4"]
        x, y = self.R.point(h["stop"][0], h["stop"][1] / 1000)[:2]
        self.assertEqual((round(x, 1), round(y, 1)), (0.0, round(at - 11.0 - sh.CAR_AHEAD, 1)))
        self.assertEqual((h["stopSrc"], h["stopWas"], h["poleSrc"], h["pole"]), ("survey", "edge", "survey", [4.0, at - 11.0]))
        # (the first of two round a zebra)
        self.assertEqual(self.moved([[4.0, at - 11.0], [4.0, at - 7.0]])[0], got)

    def test_a_pole_of_a_walkers_head_is_no_sign_of_a_signal_osm_does_not_map(self):
        # (car@1343045353+>1826343255, a road out of its junction: OSM maps no signal, the pole is a walkers' crossing's)
        p = [4.0, -sg.EDGE_AT["main"] - 11.0]
        moves = [("car@11+>4", 11.0 + sh.CAR_AHEAD)]
        for osm, walked, want in (("none", [p], []), ("none", [], moves), ("signals", [p], moves), ("give_way", [p], moves)):
            self.assertEqual(self.moved([p], walked=walked, osm=osm)[0], want, (osm, walked))

    def test_a_line_stays_with_a_signal_past_it_or_none_of_its_own_before_it(self):
        at = -sg.EDGE_AT["main"]
        self.assertEqual(self.moved([[4.0, at - 11.0], [4.0, at + 9.0]])[0], [])    # (one past it)
        self.assertEqual(self.moved([[-4.0, at - 11.0]])[0], [])    # (left of its street)
        self.assertEqual(self.moved([[4.0, at - 21.0]])[0], [])     # (over LINE_BACK m before it)
        self.assertEqual(self.moved([[4.0, at - 11.0]], keep={"car@11+>4"})[0], [])    # (the maintainer's line)

    def test_the_walkers_heads_at_both_ends_of_the_zebra_under_the_junctions_controller(self):
        sig = sh.signalled_junctions(self.roads["approaches"])
        walk, none = sh.walker_heads(self.R, self.F, self.roads["crossings"], self.of, sig, self.ctl, {}, self.S, self.T,
                                     {2})
        self.assertEqual(none, [])
        # (no survey there: the segment spans the street's lanes, one each way of 3.25 m)
        self.assertEqual(sorted(h["stop"] for h in walk), [[-15.0, -3.25], [-15.0, 3.25]])
        s = {tuple(h["stop"]): h for h in walk}
        self.assertEqual((s[(-15.0, -3.25)]["cls"], s[(-15.0, -3.25)]["pole"]), ("survey", [-15.3, -3.6]))
        self.assertEqual((s[(-15.0, 3.25)]["cls"], s[(-15.0, 3.25)]["faces"]), ("lanes", [-15.0, -3.25]))
        self.assertEqual(s[(-15.0, 3.25)]["pole"], [-15.0, 5.25])    # (BACK 2 m past the lanes, on the sidewalk)
        self.assertTrue(all(h["ctl"] == "j4" and h["group"] == "walk@r2" and h.get("button") for h in walk))
        self.assertEqual(walk[0]["moves"], {"crossing": "r2", "crossings": ["r2"], "roads": [10]})
        self.assertTrue(all("_joins" not in h for h in walk))    # (one controller's crossing)

    def test_a_crossing_on_a_bend_of_its_street_has_its_ends_whichever_way_a_millimetre_falls(self):
        # (#1618: crossing 244214244's node is a point of the street's line, 66,458 mm along it in one build and 66,459 in
        # another; read past the bend the street runs with the footway, and the walkers' heads were gone)
        street = [{"a": 0, "b": 1, "length": 40.0, "pts": [(0.0, 0.0), (20.0, 0.0), (36.0, 12.0)]}]
        R = sh.Graph.__new__(sh.Graph)
        R.edges = street
        F = sh.Graph.__new__(sh.Graph)
        F.xy = [(20.0, 0.0), (23.0, 4.0), (17.0, -4.0)]
        F.edges = [{"a": 0, "b": 1, "length": 5.0, "on": 0, "pts": [F.xy[0], F.xy[1]]},
                   {"a": 0, "b": 2, "length": 5.0, "on": 0, "pts": [F.xy[0], F.xy[2]]}]
        F.at = [[0, 1], [0], [1]]
        for mm in (19999, 20000, 20001):
            ends, mirrored = sh.crossing_ends(F, R, {"kind": "road", "road": [0, mm], "foot": 0})
            self.assertEqual((sorted(ends), mirrored), ([(17.0, -4.0), (23.0, 4.0)], False), mm)
        # (a metre past the bend the footway runs along the street: no crossing's end)
        self.assertEqual(sh.crossing_ends(F, R, {"kind": "road", "road": [0, 21000], "foot": 0}), ([], False))

    def test_a_segments_controllers_are_its_crossings_each_once_a_trams_first(self):
        sig = sh.signalled_junctions(self.roads["approaches"])
        by = {sh.crossing_key(c): c for c in self.roads["crossings"]}
        self.assertEqual(sh.segment_ctls(self.R, self.of, sig, self.ctl, {}, by, ["r2"]), ["j4"])
        self.assertEqual(sh.segment_ctls(self.R, self.of, sig, self.ctl, {"r2": "c9"}, by, ["r2"]), ["c9", "j4"])
        self.assertEqual(sh.segment_ctls(self.R, self.of, sig, self.ctl, {"r2": "j4"}, by, ["r2"]), ["j4"])
        self.assertEqual(sh.segment_ctls(self.R, self.of, set(), self.ctl, {}, by, ["r2"]), [])    # (none signalled)

    def test_the_controllers_one_walk_crosses_are_one_its_own(self):
        # (Plzeňská and Radlická: a zebra across both carriageways, each its junction's; the walk took the first and the
        # other's cars went on green through the walkers', #733)
        walkers = [{"ctl": "j4", "_joins": ["j9"]}, {"ctl": "j4", "_joins": ["j9"]}, {"ctl": "j9", "_joins": ["j7"]},
                   {"ctl": "j5"}, {"ctl": "j6", "_joins": ["j5"]}]
        self.assertEqual(sh.joined_ctls(walkers), {"j9": "j4", "j7": "j4", "j5": "j6"})
        self.assertEqual(sh.joined_ctls([{"ctl": "j4"}]), {})

    def test_an_island_parts_the_walk_into_segments_each_with_its_two_heads(self):
        # (the survey: the carriageway each way, an island 2 m deep between, 2 m off the crossing's node)
        box = lambda c, y0, y1: {"c": c, "l": 0, "r": [[-30, y0, 0], [0, y0, 0], [0, y1, 0], [-30, y1, 0]]}  # noqa: E731
        areas, atree = sh.survey_areas({"areas": [box("road", -6, -2), box("island", -2, 0.5), box("road", 0.5, 6),
                                                  box("sidewalk", -9, -6), box("sidewalk", 6, 9)]})
        sig = sh.signalled_junctions(self.roads["approaches"])
        walk, _ = sh.walker_heads(self.R, self.F, self.roads["crossings"], self.of, sig, self.ctl, {}, self.S, self.T,
                                  set(), None, areas, atree)
        by = defaultdict(list)
        for h in walk:
            by[h["group"]].append(sorted(h["stop"]))
        # (the crossing's node lies on the island, within 1 m of the far run: that segment its own; the near one, no
        # crossing mapped on it, the walk's by its order)
        self.assertEqual(dict(by), {"walk@r2": [[-15.0, 0.5], [-15.0, 6.0]], "walk@r2~0": [[-15.0, -6.0], [-15.0, -2.0]]})
        self.assertTrue(all(h["cls"] in ("end", "survey") and h["basis"] == "survey" for h in walk))
        # (with no survey point near, 1 m past the end: onto the 2.5 m island, onto the sidewalk)
        self.assertEqual({h["id"]: h["pole"] for h in walk if h["cls"] == "end"},
                         {"walk@r2>0": [-15.0, -0.5], "walk@r2>1": [-15.0, 7.0]})

    def test_two_crossing_nodes_on_one_zebra_are_one_walk(self):
        # (Divadlo Na Fidlovačce: a carriageway's crossing node each, 8 m apart, their own ends not meeting, the survey's
        # street one run between the two kerbs: each walk gave it two heads, one pair red and one green in one place)
        box = lambda c, y0, y1: {"c": c, "l": 0, "r": [[-30, y0, 0], [30, y0, 0], [30, y1, 0], [-30, y1, 0]]}  # noqa: E731
        areas, atree = sh.survey_areas({"areas": [box("road", -8, 8), box("sidewalk", -11, -8), box("sidewalk", 8, 11)]})

        class F:    # (the crossings' nodes)
            xy = [(0.0, -4.0), (0.0, 4.0)]

        class R:
            edges = [{"a": 0, "b": 1, "lanes": [2, 0], "oneway": 1, "way": 5, "cls": "secondary", "length": 60.0}] * 2
            point = staticmethod(lambda e, m: (0.0, 0.0, 1.0, 0.0))
        rec = lambda n, y: (f"r{n}", {"kind": "road", "road": [n, 30000], "foot": n}, [(0.0, y - 1.5), (0.0, y + 1.5)])  # noqa: E731
        recs = [rec(0, -4.0), rec(1, 4.0)]
        self.assertEqual(sh.walks(F, recs), [[0], [1]])
        ((got, (_, _, segs)),), was = sh.joined_walks(F, R, recs, areas, atree)
        self.assertEqual([r[0] for r in got], ["r0", "r1"])
        self.assertEqual([(sorted(ks), basis) for _, _, ks, basis in segs], [(["r0", "r1"], "survey")])
        self.assertEqual(sorted(i for i, _, _ in was), ["walk@r0>0", "walk@r0>1", "walk@r1>0", "walk@r1>1"])
        # (across a street 20 m on: another walk)
        F.xy = [(0.0, -4.0), (20.0, 4.0)]
        recs[1] = ("r1", recs[1][1], [(20.0, 2.5), (20.0, 5.5)])
        self.assertEqual([len(r) for r, _ in sh.joined_walks(F, R, recs, areas, atree)[0]], [1, 1])

    def test_a_level_crossing_off_the_junctions_node_is_the_junctions(self):
        # (a tram crossing the side street 12 m south of the junction: its own node, the junction found along the road)
        e = next(k for k, f in enumerate(self.R.edges) if f["way"] == 11 and 4 in (self.R.ids[f["a"]], self.R.ids[f["b"]]))
        f = self.R.edges[e]
        node4 = f["b"] if self.R.ids[f["b"]] == 4 else f["a"]
        far = f["a"] if node4 == f["b"] else f["b"]
        j = sh.junction_near(self.R, self.of, [(node4, 12.0), (far, f["length"] - 12.0)], signalled=set())
        self.assertEqual(self.ctl[j], "j4")
        # (a crossing at the side street's far end, 100 m out: beyond CTL_REACH m, a controller of its own)
        self.assertEqual(sh.junction_near(self.R, self.of, [(far, 0.0)]), -1)
        h = {"guards": [["l99", 3.0]], "at": [0, 1.0]}
        self.assertEqual(sh.tram_ctl(h, {"l99": {"kind": "level", "road": far}}, self.of, self.ctl, self.R), "cl99")
        self.assertEqual(sh.crossing_key({"kind": "tram", "id": 0, "track": [5, 1200]}), "t@5:1200")


if __name__ == "__main__":
    unittest.main(verbosity=2)
