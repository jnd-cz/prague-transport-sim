# SPDX-License-Identifier: AGPL-3.0-or-later
"""Posted speeds along a line from the OSM tram ways, and the maintainer's posted speeds over them (tools/osm_speeds.py,
#612): python -I tools/test_osm_speeds.py.

A way's correction in data/truth.json `postedSpeeds` holds over its `maxspeed`, and its state says whether OSM
still tags what the fact corrects (holds), now tags the same (matches: no longer needed) or tags something else
(changed: look again; #670). Along a
synthetic track the samples read the way under them, the corrected one at its corrected speed, and not a parallel
way 3 m off or one crossing it. The repository's facts each name a way, the speed OSM tagged, the posted one, a
source and a quote, and the section names its reader.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import osm_speeds as O  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = {"id": "fact-65", "way": 2, "osm": 60, "maxspeed": 65}


def way(wid, nodes, maxspeed=None):
    return {"type": "way", "id": wid, "nodes": nodes, "tags": {"maxspeed": maxspeed} if maxspeed else {}}


class Corrections(unittest.TestCase):
    def test_keyed_by_way(self):
        self.assertEqual(O.corrections({"postedSpeeds": [FIX]}), {2: FIX})
        self.assertEqual(O.corrections({}), {})

    def test_the_correction_holds_and_states_what_osm_tags(self):
        fixes = O.corrections({"postedSpeeds": [FIX]})
        for tagged, state, now in (("60", "holds", 60), ("65", "matches", 65), ("70", "changed", 70), (None, "changed", None)):
            speeds, facts = O.way_speeds([way(1, [], "50"), way(2, [], tagged), {"type": "node", "id": 9}], fixes)
            self.assertEqual(speeds, {1: 50, 2: 65}, tagged)
            self.assertEqual(facts, [{"id": "fact-65", "state": state, "way": 2, "now": now, "recorded": 60, "fact": 65}])

    def test_maxspeed_values(self):
        self.assertEqual([O.speed({"maxspeed": v}) for v in ("50", "40;30", "65 km/h", "none", "walk")], [50, 40, 65, 0, 0])
        self.assertEqual(O.speed(None), 0)


class Along(unittest.TestCase):
    def test_the_samples_read_the_corrected_way(self):
        # a straight 200 m track along x; way 1 under its first half (50), way 2 under the second (OSM 60, posted 65),
        # way 3 parallel 3 m off (80) and way 4 crossing at x 50 (30): neither is under the track
        nodes = {1: (0.0, 0.0), 2: (100.0, 0.0), 3: (200.0, 0.0), 4: (0.0, 3.0), 5: (200.0, 3.0),
                 6: (50.0, -20.0), 7: (50.0, 20.0)}
        els = [way(1, [1, 2], "50"), way(2, [2, 3], "60"), way(3, [4, 5], "80"), way(4, [6, 7], "30")]
        speeds, _ = O.way_speeds(els, O.corrections({"postedSpeeds": [FIX]}))
        osm, ded, by_way = O.along([[0.0, 0.0], [200.0, 0.0]], els, nodes, [], speeds)
        self.assertEqual(len(osm), 41)
        self.assertEqual(set(osm[:20]), {50})
        self.assertEqual(set(osm[21:]), {65})
        self.assertNotIn(80, osm)
        self.assertNotIn(30, osm)
        self.assertEqual(set(by_way), {1, 2})
        self.assertEqual(by_way[1] + by_way[2], 41)
        self.assertEqual(set(ded), {1})  # no road along it

    def test_a_road_along_it_is_not_dedicated(self):
        nodes = {1: (0.0, 0.0), 2: (200.0, 0.0)}
        els = [way(1, [1, 2], "50")]
        road = {"p": [[0.0, 2.0], [100.0, 2.0]], "w": 6, "c": 1}
        osm, ded, _ = O.along([[0.0, 0.0], [200.0, 0.0]], els, nodes, [road], {1: 50})
        self.assertEqual(set(ded[:20]), {0})
        self.assertEqual(set(ded[22:]), {1})
        self.assertEqual(set(osm), {50})


class Facts(unittest.TestCase):
    def test_the_repository_facts(self):
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as fh:
            truth = json.load(fh)
        self.assertIn("tools/osm_speeds.py", truth["readers"]["postedSpeeds"])
        facts = truth["postedSpeeds"]
        self.assertEqual(len(O.corrections(truth)), len(facts), "one fact per way")
        for f in facts:
            self.assertTrue(isinstance(f["way"], int) and f["way"] > 0, f)
            self.assertTrue(isinstance(f["osm"], int) and isinstance(f["maxspeed"], int) and f["osm"] != f["maxspeed"], f)
            self.assertTrue(f["id"] and f["source"] and f["quote"] and f["text"], f)
        self.assertEqual(O.corrections(truth)[412908226]["maxspeed"], 65)



class Graph(unittest.TestCase):
    """The city's track graph's speeds (data/city.speeds.json, #715): each edge's runs, and the way trams run."""

    def test_speeds_and_the_way_trams_run_on_each_edge(self):
        # (a test frame: a way's points are (lat, lon) = (y, x) in metres)
        xy = lambda lats, lons: (list(lons), list(lats))  # noqa: E731
        geo = lambda pts: [{"lat": y, "lon": x} for x, y in pts]  # noqa: E731
        # edges: 0 from x = 0 to 100 along y = 0; 1 from (100, 0) back to (0, 0) along y = 4; 2 along y = 50, no way
        g = {"build": "0badc0de", "edges": {"a": [0, 2, 4], "b": [1, 3, 5],
                                           "xy": [[0, 0, 100000, 0], [100000, 4000, -100000, 0], [0, 50000, 100000, 0]]}}
        ways = [{"id": 1, "geometry": geo([(0, 0), (60, 0)]), "tags": {"maxspeed": "50", "oneway": "yes"}},
                {"id": 2, "geometry": geo([(60, 0), (100, 0)]), "tags": {"maxspeed": "60", "oneway": "yes"}},
                {"id": 3, "geometry": geo([(0, 4), (100, 4)]), "tags": {"oneway": "yes"}},
                {"id": 4, "geometry": geo([(50, -20), (50, 20)]), "tags": {"maxspeed": "15", "oneway": "-1"}}]  # (crossing them)
        v, d, facts, by_way = O.graph_speeds(g, ways, xy, {2: FIX})
        self.assertEqual(v[0], [[0.0, 60.0, 50], [60.0, 100.0, 65]])  # (way 2's correction holds over its 60)
        self.assertEqual(v[1], [[0.0, 100.0, 0]])  # (way 3 posts nothing)
        self.assertEqual(v[2], [[0.0, 100.0, 0]])
        # (edge 0 runs with its ways; edge 1 runs from x = 100 to 0 against way 3, drawn from 0 to 100; the crossing
        # way 4 votes for neither)
        self.assertEqual(d, [1, -1, 0])
        self.assertEqual([(f["way"], f["now"], f["fact"]) for f in facts], [(2, 60, 65)])  # (the one fact met, its state stated)
        self.assertNotIn(4, by_way)

    def test_a_run_ends_at_the_node_where_the_speed_changes_not_at_a_sample(self):
        # (the maintainer, #715, 2026-11-30: the 5 m samples rounded the change by up to 2.5 m) ways 1 and 2 meet at
        # x = 62.3, between the samples at 60 and 65; way 5 ends at x = 37.4 with no way after it on edge 1
        xy = lambda lats, lons: (list(lons), list(lats))  # noqa: E731
        geo = lambda pts: [{"lat": y, "lon": x} for x, y in pts]  # noqa: E731
        g = {"build": "0badc0de", "edges": {"a": [0, 2], "b": [1, 3], "xy": [[0, 0, 100000, 0], [0, 50000, 100000, 0]]}}
        ways = [{"id": 1, "geometry": geo([(0, 0.5), (62.3, 0.5)]), "tags": {"maxspeed": "50"}},
                {"id": 2, "geometry": geo([(62.3, 0.5), (100, 0.5)]), "tags": {"maxspeed": "40"}},
                {"id": 3, "geometry": geo([(100, 0.5), (130, 0.5)]), "tags": {"maxspeed": "40"}},
                {"id": 5, "geometry": geo([(0, 50), (37.4, 50)]), "tags": {"maxspeed": "30"}}]
        v, _, _, _ = O.graph_speeds(g, ways, xy, {})
        self.assertEqual(v[0], [[0.0, 62.3, 50], [62.3, 100.0, 40]])
        self.assertEqual(v[1], [[0.0, 37.4, 30], [37.4, 100.0, 0]])
        # (two ways of one speed meeting are one run)
        ways[1]["tags"]["maxspeed"] = "50"
        v, _, _, _ = O.graph_speeds(g, ways, xy, {})
        self.assertEqual(v[0], [[0.0, 100.0, 50]])

    def test_a_curve_converging_at_a_fork_is_not_the_straights_way(self):
        # (#1268: north of Okrouhlická the western curve's way, 10 km/h, lay nearer the straight's edge than its own way
        # within 6 m of the switch) edge 0 runs along y = 0 to the switch at x = 100; way 1, the straight's, lies 0.3 m
        # beside it; way 2, a curve, comes in from y = 30 and meets the straight 0.1 m from the edge over its last 8 m
        xy = lambda lats, lons: (list(lons), list(lats))  # noqa: E731
        geo = lambda pts: [{"lat": y, "lon": x} for x, y in pts]  # noqa: E731
        g = {"build": "0badc0de", "edges": {"a": [0], "b": [1], "xy": [[0, 0, 100000, 0]]}}
        ways = [{"id": 1, "geometry": geo([(0, 0.3), (100, 0.3)]), "tags": {"maxspeed": "15"}},
                {"id": 2, "geometry": geo([(40, 30), (92, 0.1), (100, 0.1)]), "tags": {"maxspeed": "10"}}]
        v, _, _, _ = O.graph_speeds(g, ways, xy, {})
        self.assertEqual(v[0], [[0.0, 100.0, 15]])
        # (a way the track goes on by stays the track's, the sample at their shared node too: way 1 ends at x = 70.3,
        # way 3 goes on from there, nearer the edge)
        straight = [{"id": 1, "geometry": geo([(0, 0.3), (70.3, 0.3)]), "tags": {"maxspeed": "15"}},
                    {"id": 3, "geometry": geo([(70.3, 0.3), (100, 0.1)]), "tags": {"maxspeed": "50"}}]
        v, _, _, _ = O.graph_speeds(g, straight, xy, {})
        self.assertEqual(v[0], [[0.0, 70.3, 15], [70.3, 100.0, 50]])


if __name__ == "__main__":
    unittest.main()
