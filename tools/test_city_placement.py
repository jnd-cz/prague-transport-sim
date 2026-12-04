# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands on the track per edge and direction (tools/city_placement.py, #1025): python -P -E tools/test_city_placement.py.

A made-up graph: a trunk parting at a junction into a straight track and a turn, each with its own street ahead (the
routes part before the conflict); a single track run both ways with a signal, a stop and a crossing; a track no route
takes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_placement as cp  # noqa: E402
import city_placement_check as cc  # noqa: E402
import placement as pl  # noqa: E402
import track_graph  # noqa: E402

MM = track_graph.MM
BUILD = "test0001"


def enc(pts):
    out = [round(pts[0][0] * MM), round(pts[0][1] * MM)]
    x, y = out
    for p in pts[1:]:
        q = round(p[0] * MM), round(p[1] * MM)
        out += [q[0] - x, q[1] - y]
        x, y = q
    return out


EDGES = [[(0, 0), (500, 0)],              # 0: the trunk
         [(500, 0), (1000, 0)],           # 1: straight on
         [(500, 0), (600, 100)],          # 2: the turn
         [(0, 1000), (600, 1000)],        # 3: single track, run both ways
         [(0, 2000), (300, 2000)]]        # 4: no route takes it


def graph():
    return {"build": BUILD, "edges": {"a": [0, 1, 1, 3, 5], "b": [1, 2, 4, 4, 6], "xy": [enc(e) for e in EDGES]},
            "passes": [0, 1, 1, 0, 0, 1, 2, 0], "nodes": {"xy": [], "kind": []}}


def route(edges, trips, shape, stops=()):
    return {"edges": [[e, d, f, t] for e, d, f, t in edges], "trips": trips, "shape": shape, "stops": [list(s) for s in stops]}


def data():
    L2 = 100 * 2 ** 0.5
    return {"graph": graph(),
            "routes": {"graph": BUILD, "routes": [
                route([(0, 1, 0, 500), (1, 1, 0, 500)], 100, "A"),
                route([(0, 1, 0, 500), (2, 1, 0, L2)], 50, "B"),
                route([(3, 1, 0, 600)], 10, "C"),
                route([(3, -1, 600, 0)], 10, "D", [("S1", 395, 3)])]},
            "stops": {"graph": BUILD, "stops": [{"id": "S1", "name": "Stop", "q": [210, 1003], "platform": 0, "point": 0}]},
            "platforms": {"graph": BUILD, "platforms": [{"p": [[200, 1003], [260, 1003], [260, 1006], [200, 1006]]}],
                          "points": [{"on": [205, 1000], "edge": 3, "src": "dtm", "at": [205, 1002.5], "off": -2.5}]},
            "speeds": {"graph": BUILD, "dir": [1, 1, 1, 0, 0]}}


def street(x, y0, y1, w=8):
    return {"p": [[x, y0], [x, y1]], "w": w, "c": 1, "f": 0, "way_id": int(x)}


def ins():
    return {"points": [{"id": 11, "x": 495, "y": 3, "kind": "signal", "reach": pl.SIGNAL_REACH},        # the junction's
                       {"id": 15, "x": 530, "y": 3, "kind": "signal", "reach": pl.SIGNAL_REACH},
                       {"id": 12, "x": 418, "y": 1010, "kind": "signal", "reach": pl.SIGNAL_REACH},    # the single track's
                       {"id": 13, "x": 150, "y": 2005, "kind": "signal", "reach": pl.SIGNAL_REACH},    # no route's track
                       {"id": 14, "x": 300, "y": 1000.5, "kind": "crossing", "reach": pl.CROSSING_REACH}],
            "tram": [],
            "roads": [street(520, -10, 10),     # crosses the straight track 20 m past the junction
                      street(545, 10, 60),      # crosses the turn 64 m on
                      street(420, 990, 1010)]}  # crosses the single track


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = cp.build(data(), ins(), [], {"S1"}, log=lambda *a: None)
        cls.sig = cls.res["signals"]

    def on(self, e, d=None):
        return [s for s in self.sig if s["s0"][0] == e and (d is None or s["dir"] == d)]

    def test_routes_parting_before_the_conflict_keep_a_way_each(self):
        (s,) = self.on(0) + self.on(1)
        self.assertEqual(s["id"], "osm:node/11")
        self.assertEqual(s["rule"], "junctionEdge")          # the most trips' (straight on): its street 20 m on
        self.assertEqual(s["at"][0], 1)
        self.assertAlmostEqual(s["at"][1], 20 - 4 - 4, places=1)
        (w,) = s["ways"]
        self.assertEqual(w["leg"], 2 * 2 + 0)                 # the turn's edge, entered at its first end
        self.assertEqual(w["rule"], "onDemand")               # its street 64 m on: no conflict near, on demand
        self.assertEqual(s["walks"], 2)
        # (as a route reads it: the turn's route its way, the straight one the record)
        walks = {w.name: w for w in self.res["walks"]}
        self.assertEqual(cc.resolve(s, walks["B"])["rule"], "onDemand")
        self.assertEqual(cc.resolve(s, walks["A"])["rule"], "junctionEdge")

    def test_a_signal_on_a_track_run_both_ways_is_placed_for_each(self):
        fwd, back = self.on(3, 1), self.on(3, -1)
        self.assertEqual(len(fwd), 1)
        self.assertEqual(len(back), 1)
        self.assertEqual(fwd[0]["rule"], "junctionEdge")
        self.assertAlmostEqual(fwd[0]["at"][1], 420 - 4 - 4, places=1)
        self.assertEqual(back[0]["rule"], "junctionEdge")
        self.assertAlmostEqual(back[0]["at"][1], 420 + 4 + 4, places=1)   # (its street's near edge the other way)
        self.assertNotIn("ways", fwd[0])

    def test_the_stop_on_single_track_is_placed_the_way_it_is_served(self):
        (st,) = self.res["stops"]
        self.assertEqual((st["id"], st["dir"]), ("S1", -1))
        self.assertEqual(st["sign"], [3, 205.0])
        self.assertEqual(st["point"], [3, 205.0])             # beside its sign
        self.assertEqual((st["signSrc"], st["signOff"], st["side"], st["request"]), ("dtmpoints", -2.5, "right", True))
        self.assertEqual(st["p1"][1], 200.0)                  # the platform's ends along the way it is passed
        self.assertEqual(st["p0"][1], 260.0)

    def test_an_edge_no_route_takes_is_walked_both_ways(self):
        self.assertEqual({s["dir"] for s in self.on(4)}, {1, -1})
        self.assertEqual({s["rule"] for s in self.on(4)}, {"onDemand"})

    def test_crossings_and_roads_have_no_direction(self):
        (c,) = self.res["crossings"]
        self.assertEqual(c, {"id": "osm:node/14", "kind": "crossing", "on": [[3, 300.0]]})
        self.assertIn({"way": 420, "kind": "car", "on": [3, 420.0], "half": 4.0}, self.res["roads"])

    def test_a_speed_per_direction_where_osm_posts_one(self):
        net = cp.Net(graph())
        way = {"tags": {"railway": "tram", "maxspeed:forward": "30", "maxspeed:backward": "20"},
               "geometry": [{"lat": 0, "lon": 1000}, {"lat": 0, "lon": 0}]}   # drawn against the edge
        out = cp.direction_speeds(net, [1, 1, 1, 0, 0], [way], lambda g: [(q["lon"] * 0.6, 1000.0) for q in g])
        self.assertEqual(out, {"3": {"fwd": [[0.0, 600.0, 20]], "back": [[0.0, 600.0, 30]]}})
        self.assertEqual(cp.direction_speeds(net, [1, 1, 1, 0, 0], [{"tags": {"maxspeed": "30"}, "geometry": []}], None), {})


class Check(unittest.TestCase):
    def test_match_pairs_nearest_first(self):
        self.assertEqual(cc.match([10, 20], [19.5, 11, 40], 2), ([(1, 0), (0, 1)], [], [2]))


if __name__ == "__main__":
    unittest.main()
