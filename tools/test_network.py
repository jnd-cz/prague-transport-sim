# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/network.py: the page's arithmetic and survey reads, the roads' rules on a made-up survey, and
the terrain grid. The page holding the file: tools/test_network_layer.py.

    python -P -E tools/test_network.py
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import network as nw  # noqa: E402


class Arithmetic(unittest.TestCase):
    def test_hypot(self):
        for a, b in ((3, 4), (0, 0), (-1e-3, 2.5), (1e6, 1e-6), (0.1, 0.2)):
            self.assertEqual(nw.hyp(a, b), float(nw.js_hypot(a, b)))
            self.assertAlmostEqual(nw.hyp(a, b), math.hypot(a, b), delta=1e-12 * max(1, abs(a), abs(b)))

    def test_round_halves_up(self):
        self.assertEqual([nw.js_round(v) for v in (2.5, -2.5, -0.4, 0.49)], [3, -2, 0, 0])
        self.assertEqual(nw.cm(-0.125), -12)

    def test_varints(self):
        import ground_mesh as gm
        v = np.random.default_rng(1).integers(-2**40, 2**40, 5000)
        blob = b"xy" + gm.varints(gm.zigzag(v))
        u, off = nw.read_varints(blob, len(v), 2)
        self.assertEqual(off, len(blob))
        self.assertTrue((nw.unzigzag(u) == v).all())


class Geometry(unittest.TestCase):
    def test_smooth_keeps_the_ends(self):
        pts = [[0, 0], [30, 0], [30, 30]]
        out = nw.smooth_polyline(pts, 3, 6)
        self.assertEqual(len(out), 21)
        self.assertEqual(out[0].tolist(), [0, 0])
        self.assertAlmostEqual(out[-1][0], 30, places=9)
        self.assertAlmostEqual(out[-1][1], 30, places=9)
        self.assertGreater(min(math.hypot(x - 30, y) for x, y in out), 1)  # (the corner rounded)

    def test_path_at(self):
        p = nw.Path([[0, 0], [10, 0], [10, 10]])
        x, y, hx, hy = p.at(np.array([-5, 5, 15, 99]))
        self.assertEqual(p.length, 20)
        self.assertEqual(list(zip(x, y)), [(0, 0), (5, 0), (10, 5), (10, 10)])
        self.assertEqual(list(zip(hx, hy)), [(1, 0), (1, 0), (0, 1), (0, 1)])

    def test_route_nearest(self):
        r = nw.Route([[0, 0], [100, 0]], {"before": [[-20, 0]], "after": [[120, 0]]})
        self.assertEqual(r.length, 100)
        self.assertEqual(r.at(50)[:2], (50, 0))
        d, s = r.nearest(33, 3)
        self.assertAlmostEqual(d, 3)
        self.assertAlmostEqual(s, 33)
        self.assertIsNone(r.nearest(500, 500))


class FakeSurvey:
    """A survey of straight bands across y: [(y0, y1, class)], first match; or of boxes [(x0, x1, y0, y1, class)]."""

    def __init__(self, bands, z=None):
        self.bands = bands
        self.z = z  # (the survey's height at points, a function of x, y; level 0 where None)

    def survey(self, x, y):
        return None, (np.zeros(len(x)) if self.z is None else np.asarray(self.z(np.asarray(x), np.asarray(y)), float))

    def class_at(self, x, y):
        out = np.full(len(y), None, dtype=object)
        for b in reversed(self.bands):
            x0, x1, y0, y1, c = b if len(b) == 5 else (-np.inf, np.inf, *b)
            out[(x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)] = c
        return out

    def covered(self, x, y):
        return np.ones(len(x), bool)

    def class_under(self, x, y):
        return np.full(len(x), None, dtype=object)


def roads(survey, *ways):
    data = {"roads": [{"p": p, "w": w, "f": 0, "c": 1, **kw} for p, w, kw in ways]}
    return nw.Network(data, survey, None, None).roads


class Fit(unittest.TestCase):
    def test_a_road_on_another_level_beside_is_not_its_own(self):
        """Hlavní nádraží's ramp: a parking strip, then a road 3 m down in the tram's cutting; the ramp keeps its own."""
        sv = FakeSurvey([(-4, 4, "road"), (4, 6, "parking"), (6, 15, "road")], z=lambda x, y: np.where(y > 6, -3.0, 0.0))
        r = roads(sv, ([[0, 0], [100, 0]], 8, {}))[0]
        self.assertLess(max(r["fitHi"]), 6.5)
        # (on one level the strip and the road beyond are its carriageway, too wide for it: no fit, its own width)
        r = roads(FakeSurvey([(-4, 4, "road"), (4, 6, "parking"), (6, 15, "road")]), ([[0, 0], [100, 0]], 8, {}))[0]
        self.assertIsNone(r["fitHi"])

    def test_kerbs(self):
        r = roads(FakeSurvey([(-4, 4, "road"), (-9, 9, "sidewalk")]), ([[0, 0], [100, 0]], 8, {}))[0]
        self.assertEqual(set(r["fitLo"]), {-4.25})
        self.assertEqual(set(r["fitHi"]), {4.25})
        self.assertIsNone(r["fitMed"])

    def test_tram_area_at_the_side_trimmed(self):
        # (y = -l: the right side of a road heading east is south)
        r = roads(FakeSurvey([(-4, 4, "road"), (-8, -4, "tram")]), ([[0, 0], [100, 0]], 8, {}))[0]
        self.assertEqual(set(r["fitHi"]), {4.25})

    def test_median_on_a_two_way_road(self):
        sv = FakeSurvey([(-0.5, 0.5, "median"), (-6, 6, "road")])
        two = roads(sv, ([[0, 0], [100, 0]], 12, {}))[0]
        self.assertEqual([set(a) for a in two["fitMed"]], [{-0.75}, {0.75}])
        one = roads(sv, ([[0, 0], [100, 0]], 12, {"o": 1}))[0]
        self.assertIsNone(one["fitMed"])  # (a one-way road's carriageway ends at it: here at the centre)

    def test_parallel_ways_split_the_carriageway(self):
        sv = FakeSurvey([(-4, 7, "road")])
        a, b = roads(sv, ([[0, 0], [100, 0]], 8, {}), ([[0, 3], [100, 3]], 8, {}))
        self.assertEqual(set(a["fitLo"]), {-1.5})  # (the way 3 m to its left takes that side)
        self.assertEqual(set(b["fitHi"]), {1.5})

    def test_plaza_not_fitted(self):
        r = roads(FakeSurvey([(-15, 15, "road")]), ([[0, 0], [100, 0]], 8, {}))[0]
        self.assertIsNone(r["fitLo"])


class Lanes(unittest.TestCase):
    """laneOffset on a road along x fitted to kerbs at ±4.25 m (+ right of the car's direction)."""

    def setUp(self):
        self.sv = FakeSurvey([(-4, 4, "road"), (-9, 9, "sidewalk")])

    def build(self, w=8, **kw):
        data = {"roads": [{"p": [[0, 0], [100, 0]], "w": w, "f": 0, "c": 1, **kw}]}
        return nw.Network(data, self.sv, None, None)

    def test_two_way(self):
        R = self.build()
        r = R.roads[0]
        self.assertEqual([round(R.lane_offset(r, 50, d), 6) for d in (1, -1)], [2.55, 2.55])  # (1.7 m in from the kerb)
        self.assertEqual([(x["dir"], x["from"], x["to"]) for x in R.lanes], [(1, "0,0", "100,0"), (-1, "100,0", "0,0")])
        a, b = R.lanes
        self.assertAlmostEqual(a["path"].p[len(a["path"].p) // 2][1], -2.55)  # (right of eastbound: south)
        self.assertAlmostEqual(b["path"].p[len(b["path"].p) // 2][1], 2.55)
        self.assertAlmostEqual(a["path"].p[0][0], 5)  # (trimmed 5 m back from the junction)

    def test_one_way_two_lanes(self):
        R = self.build(o=1, ln=2)
        r = R.roads[0]
        self.assertEqual(len(R.lanes), 2)
        self.assertEqual([round(R.lane_offset(r, 50, 1, k), 6) for k in (0, 1)], [2.55, -0.7])  # (3.25 m apart)

    def test_narrow_street_on_its_own_track(self):
        R = self.build()
        r = {**R.roads[0], "fitLo": [-2.0] * 26, "fitHi": [2.0] * 26, "trk": [[-0.8, 0.8]] * 26}
        self.assertEqual(R.lane_offset(r, 50, 1), 0.8)  # (the band right of the tracks' middle is under 3.2 m)
        self.assertEqual(R.lane_offset(r, 50, -1), 0.8)


class Walks(unittest.TestCase):
    @staticmethod
    def net(survey, ways, buildings=()):
        data = {"roads": [{"p": p, "w": w, "f": f, "c": int(not f), **kw} for p, w, f, kw in ways],
                "buildings": [{"p": b} for b in buildings]}
        return nw.Network(data, survey, None, None)

    def test_footway_cut_on_the_carriageway(self):
        n = self.net(FakeSurvey([(80, 120, -50, 50, "road")]), [([[0, 0], [200, 0]], 3, 1, {})])
        ends = sorted((round(w["path"].p[0][0]), round(w["path"].p[-1][0])) for w in n.walks if not w["link"])
        self.assertEqual(ends, [(0, 78), (122, 200)])  # (every 2 m: the last point off it on each side)

    def test_footway_drawn_on_the_road_moved_onto_the_sidewalk(self):
        # (#683: OSM's footway 1.5 m onto the carriageway, the survey's sidewalk beside it: moved onto it, not cut)
        n = self.net(FakeSurvey([(-4, 4, "road"), (4, 9, "sidewalk")]), [([[0, 2.5], [100, 2.5]], 3, 1, {})])
        W = [w for w in n.walks if not w["link"]]
        self.assertEqual(len(W), 1)
        self.assertEqual(round(W[0]["path"].length), 100)
        self.assertTrue(all(4 <= y <= 5 for _, y in W[0]["path"].p.tolist()[1:-1]))

    def test_short_crossing_kept(self):
        n = self.net(FakeSurvey([(99, 103, -50, 50, "road")]), [([[0, 0], [200, 0]], 3, 1, {})])
        self.assertEqual(sum(1 for w in n.walks if not w["link"]), 1)

    def test_sidewalks_on_the_survey(self):
        sv = FakeSurvey([(-4, 4, "road"), (-7, 7, "sidewalk")])
        n = self.net(sv, [([[0, 0], [100, 0]], 8, 0, {})])
        ys = sorted(round(float(np.median(w["path"].p[:, 1])), 2) for w in n.walks if not w["link"])
        self.assertEqual(ys, [-5.75, 5.75])  # (the kerb at 4.25, the sidewalk from 4.75, 1 m into it)

    def test_ends_joined_and_linked(self):
        sv = FakeSurvey([(-100, 100, "sidewalk")])
        n = self.net(sv, [([[0, 0], [60, 0]], 3, 1, {}), ([[60.2, 0], [120, 0]], 3, 1, {}), ([[0, 2], [0, 60]], 3, 1, {})])
        a = n.walks[0]
        self.assertIn((1, 0), a["links"][1])  # (0.2 m apart: joined)
        links = [w for w in n.walks if w["link"]]
        self.assertTrue(any(w["links"] == [[(0, 0)], [(2, 0)]] for w in links), links)  # (2 m apart: a link walk)

    def test_door(self):
        sv = FakeSurvey([(-100, 100, "sidewalk")])
        n = self.net(sv, [([[0, 0], [60, 0]], 3, 1, {})], [[[20, 3], [30, 3], [30, 13], [20, 13]]])
        d = n.doors[0]
        self.assertEqual((d["walk"], d["s"], d["x"], d["y"]), (0, 20, 20, 0))
        self.assertAlmostEqual(math.hypot(d["ix"] - 20, d["iy"] - 3), 1.5)


def at_end(net, k, e):
    """The other walks' ends at walk k's end e: {(walk, 0 or 1)}."""
    W = net.walks
    return {(j, int(s > 0.5)) for j, s in W[k]["links"][e]}


class Graph(unittest.TestCase):
    """The footway graph (#683): walks meet only at their ends; OSM's crossings; the corners crossed; off the tracks."""

    @staticmethod
    def net(ways, survey=None, route=None):
        data = {"roads": [{"p": p, "w": w, "f": f, "c": int(not f), **kw} for p, w, f, kw in ways]}
        return nw.Network(data, survey or FakeSurvey([]), route, None)

    def test_kinds(self):
        k = nw.crossing_kind
        self.assertEqual(k({"crossing": "traffic_signals"}), "signals")
        self.assertEqual(k({"crossing": "uncontrolled", "crossing:markings": "zebra"}), "zebra")
        self.assertEqual(k({"crossing": "uncontrolled"}), "zebra")  # (Prague's: marked, no light)
        self.assertEqual(k({"crossing": "uncontrolled", "crossing:markings": "no"}), "none")
        self.assertEqual(k({"crossing": "unmarked"}), "none")
        self.assertEqual(k({}), "none")

    def test_crossing_matched_by_its_ends(self):
        data = {"roads": [{"p": [[0, 0], [0, 8]], "f": 1}, {"p": [[10, 0], [10, 8]], "f": 1},
                          {"p": [[20, 0], [20, 8]], "f": 0}]}
        n = nw.mark_crossings(data, [((0.1, 8.1), (0.2, -0.1), "zebra"), ((10, 0), (10, 9), "signals"),
                                     ((20, 0), (20, 8), "none")])
        self.assertEqual(n, 1)  # (the second's far end 1 m off; the third no footway)
        self.assertEqual([r.get("x") for r in data["roads"]], ["zebra", None, None])

    def test_crossing_whole_on_the_carriageway(self):
        # (an 8 m crossing on the road: kept whole; a plain footway lying on it alone is dropped; one running on across
        # it, its part there a crossing of kind none, #683)
        sv = FakeSurvey([(-4, 4, "road")])
        n = self.net([([[0, -40], [0, -4.5], [0, 4.5], [0, 40]], 3, 1, {}), ([[5, -4], [5, 4]], 3, 1, {"x": "zebra"}),
                      ([[-5, -4], [-5, 4]], 3, 1, {})], sv)
        osm = [w for w in n.walks if w.get("x", {}).get("src") == "osm"]
        self.assertEqual([(w["x"]["k"], round(w["path"].length, 6)) for w in osm], [("zebra", 8)])
        cut = [w for w in n.walks if w.get("x", {}).get("src") == "cut"]
        self.assertEqual({round(x) for w in cut for x, _ in w["path"].p.tolist()}, {0})
        self.assertEqual(round(sum(w["path"].length for w in cut)), 12)  # (from the last point off it to the next)
        self.assertFalse(any(round(x) == -5 for w in n.walks for x, _ in w["path"].p.tolist()))

    def test_a_join_into_a_middle_cuts_it(self):
        n = self.net([([[0, 0], [100, 0]], 3, 1, {}), ([[50, 0.5], [50, 60]], 3, 1, {})])
        W = [w for w in n.walks if not w["link"]]
        self.assertEqual(sorted((round(w["path"].p[0][0]), round(w["path"].p[-1][0])) for w in W), [(0, 50), (50, 50), (50, 100)])
        a = next(k for k, w in enumerate(n.walks) if round(w["path"].p[0][0]) == 0)
        b = next(k for k, w in enumerate(n.walks) if round(w["path"].p[0][0]) == 50 and round(w["path"].p[-1][0]) == 100)
        c = next(k for k, w in enumerate(n.walks) if round(w["path"].p[-1][1]) == 60)
        self.assertEqual(at_end(n, a, 1), {(b, 0), (c, 0)})  # (one walking along takes the way in, both ways)
        self.assertEqual(at_end(n, b, 0), {(a, 1), (c, 0)})

    def test_corner_crossings(self):
        # a T junction: the main road along y = 0, the side road down x = 50, sidewalks 2.5 m beyond the kerbs
        ways = [([[0, 0], [50, 0], [100, 0]], 5, 0, {}), ([[50, 0], [50, -100]], 5, 0, {}),
                ([[0, 5], [100, 5]], 2, 1, {}), ([[0, -5], [45, -5]], 2, 1, {}), ([[45, -5], [45, -100]], 2, 1, {}),
                ([[55, -100], [55, -5]], 2, 1, {}), ([[55, -5], [100, -5]], 2, 1, {})]
        n = self.net(ways)
        xs = sorted(tuple(float(round(v, 1)) for q in sorted(w["path"].p.tolist()) for v in q) for w in n.walks if w.get("x"))
        # (across the side road and the main road's east arm 5.5 m from the junction: the widest other arm's kerb 2.5 m,
        # and 3 m on; across its west arm where the side road's west sidewalk ends heading into it)
        want = [(45.0, -5.5, 55.0, -5.5), (45.0, -5.0, 45.0, 5.0), (55.5, -5.0, 55.5, 5.0)]
        self.assertEqual(len(xs), len(want), xs)  # (each within 0.6 m: the ends at a node meet at one point)
        self.assertTrue(all(any(max(abs(a - b) for a, b in zip(x, w)) <= 0.6 for x in xs) for w in want), xs)
        self.assertEqual(sorted(w["x"]["src"] for w in n.walks if w.get("x")), ["corner", "corner", "end"])
        self.assertTrue(all(w["x"]["k"] == "none" for w in n.walks if w.get("x")))
        import walk_graph
        st = walk_graph.stats({"walks": [nw.walk_record(w) for w in n.walks]})
        self.assertEqual((st["pieces"], st["middle"]), (1, 0))

    def test_no_corner_crossing_where_osm_has_one(self):
        ways = [([[0, 0], [50, 0], [100, 0]], 5, 0, {}), ([[50, 0], [50, -100]], 5, 0, {}),
                ([[0, 5], [100, 5]], 2, 1, {}), ([[0, -5], [45, -5]], 2, 1, {}), ([[45, -5], [45, -100]], 2, 1, {}),
                ([[55, -100], [55, -5]], 2, 1, {}), ([[55, -5], [100, -5]], 2, 1, {}), ([[45, -12], [55, -12]], 2, 1, {"x": "zebra"})]
        n = self.net(ways)
        self.assertEqual(sorted(w["x"]["src"] for w in n.walks if w.get("x")), ["corner", "end", "osm"])

    def test_off_the_tracks(self):
        # (a footway coming within 2 m of the track for 50 m: that part cut out, the rest kept; before, dropped whole)
        rt = nw.Route([[0, 0], [100, 0]])
        n = self.net([([[0, 20], [20, 20], [20, 2], [80, 2], [80, 20], [100, 20]], 3, 1, {})], route=rt)
        W = [w for w in n.walks if not w["link"]]
        self.assertEqual(len(W), 2)
        self.assertTrue(all(min(rt.nearest(x, y)[0] for x, y in w["path"].p) >= nw.TRACK_CLEAR for w in W))

    def test_crossing_over_the_tracks(self):
        rt = nw.Route([[0, 0], [100, 0]])
        n = self.net([([[0, 6], [100, 6]], 3, 1, {}), ([[0, -6], [100, -6]], 3, 1, {}),
                      ([[50, 6], [50, -6]], 3, 1, {"x": "signals"}), ([[20, 6], [20, -6]], 3, 1, {}),
                      ([[80, 6], [80, 1]], 3, 1, {})], route=rt)
        # (OSM's crossing whole; a plain footway running on across the tracks: its part over them a crossing of kind
        # none, #683; one ending at them: cut there, no crossing)
        xs = sorted((w["x"]["src"], w["x"]["k"], w["x"]["trk"], round(w["path"].p[0][0])) for w in n.walks if w.get("x"))
        self.assertEqual(xs, [("cut", "none", True, 20), ("osm", "signals", True, 50)])
        import walk_graph
        st = walk_graph.stats({"walks": [nw.walk_record(w) for w in n.walks]})
        self.assertEqual(st["pieces"], 1)

    def test_under_the_trams_bridge(self):
        # (#683: the track on a bridge from s 40 to 60: a footway passing under it runs on whole, no crossing; one
        # crossing the track at grade at s 20 has its part over the tracks a crossing)
        rt = nw.Route([[0, 0], [100, 0]])
        data = {"roads": [{"p": p, "w": 3, "f": 1, "c": 0} for p in
                          ([[0, 6], [100, 6]], [[0, -6], [100, -6]], [[50, 6], [50, -6]], [[20, 6], [20, -6]])],
                "bridges": [[40, 60]]}
        n = nw.Network(data, FakeSurvey([]), rt, None)
        xs = [round(w["path"].p[0][0]) for w in n.walks if w.get("x")]
        self.assertEqual(xs, [20])
        under = [w for w in n.walks if not w.get("x") and round(w["path"].p[0][0]) == 50 and round(w["path"].p[-1][0]) == 50]
        self.assertEqual(round(sum(w["path"].length for w in under)), 12)

    def test_platforms_walked_and_reached(self):
        # (#683: a walk along each platform, its middle where OSM draws an area; a footway across the road ending at the
        # platform, its part on the road a crossing to it)
        data = {"roads": [{"p": [[0, -10], [60, -10]], "w": 2, "f": 1, "c": 0},
                          {"p": [[30, -10], [30, 0], [30, 2]], "w": 2, "f": 1, "c": 0}],
                "platforms": [{"p": [[10, 3], [50, 3], [50, 5], [10, 5]], "area": 1},
                              {"p": [[10, 20], [50, 20]], "area": 0}]}
        n = nw.Network(data, FakeSurvey([(-8, 1.9, "road")]), None, None)
        plat = [w for w in n.walks if w.get("platform")]
        # (the area's walk along y 4 from x 11 to 49, cut where the footway joins it; the line's whole)
        self.assertEqual(sorted(round(w["path"].length) for w in plat), [19, 19, 40])
        self.assertTrue(all(round(y) == 4 for w in plat if w["path"].length < 30 for _, y in w["path"].p.tolist()))
        cut = [w for w in n.walks if w.get("x", {}).get("src") == "cut"]
        self.assertTrue(cut and max(y for w in cut for _, y in w["path"].p.tolist()) >= 2, cut)

    def test_walkable(self):
        w = nw.walkable
        self.assertTrue(w({"highway": "steps"}))
        self.assertTrue(w({"highway": "path"}))
        self.assertTrue(w({"highway": "service", "tunnel": "building_passage"}))  # (a passage through a building)
        self.assertTrue(w({"highway": "steps", "tunnel": "yes"}))  # (an underpass's steps)
        self.assertTrue(w({"highway": "steps", "bridge": "yes"}))  # (a footbridge's)
        self.assertTrue(w({"highway": "cycleway", "foot": "designated"}))
        self.assertFalse(w({"highway": "cycleway"}))
        self.assertFalse(w({"highway": "path", "access": "private"}))
        self.assertFalse(w({"highway": "steps", "foot": "no"}))
        self.assertFalse(w({"highway": "service", "tunnel": "yes"}))

    def test_crossing_at_a_lone_node(self):
        data = {"roads": [{"p": p, "w": w, "f": f, "c": int(not f)} for p, w, f in
                          (([[0, 0], [100, 0]], 5, 0), ([[0, 5], [100, 5]], 2, 1), ([[0, -5], [100, -5]], 2, 1))],
                "crossingNodes": [(50.0, 0.3, "zebra", False)]}
        n = nw.Network(data, FakeSurvey([]), None, None)
        xs = [w for w in n.walks if w.get("x")]
        self.assertEqual([(w["x"]["k"], w["x"]["src"], sorted(map(tuple, w["path"].p.round(1).tolist()))) for w in xs],
                         [("zebra", "node", [(50.0, -5.0), (50.0, 5.0)])])

    def test_an_underpass_meets_the_streets_at_its_ends(self):
        # (an underpass under a sidewalk, and a footway ending 0.5 m from its middle: joined to the sidewalk, not to it)
        n = self.net([([[-50, 0], [50, 0]], 2, 1, {}), ([[0, -20], [0, 20]], 2, 1, {"t": 1}),
                      ([[0.5, 3], [0.5, 40]], 2, 1, {})])
        U = [k for k, w in enumerate(n.walks) if w.get("under")]
        self.assertEqual(len(U), 1)  # (whole: nothing cut it)
        self.assertEqual(round(n.walks[U[0]]["path"].length), 40)
        self.assertFalse(any(k == U[0] and 0.5 < s < 39.5 for w in n.walks for e in w["links"] for k, s in e))

    def test_a_metro_entrance_is_a_door(self):
        data = {"roads": [{"p": [[0, 0], [60, 0]], "w": 2, "f": 1, "c": 0}], "entrances": [(20.0, 6.0)]}
        n = nw.Network(data, FakeSurvey([]), None, None)
        self.assertEqual([(d["walk"], d["s"], d["ix"], d["iy"], d.get("metro")) for d in n.doors], [(0, 20, 20.0, 6.0, True)])
        self.assertEqual(nw.door_record(n.doors[0])[-1], 1)

    def test_a_footbridges_steps_are_a_ramp(self):
        # (steps up to a footbridge's deck, the line's footway on a bridge: the steps' top end takes the deck's way)
        data = {"roads": [{"p": [[0, 0], [40, 0]], "w": 2, "f": 1, "c": 0, "b": 1},
                          {"p": [[-30, 0], [-12, 0]], "w": 2, "f": 1, "c": 0}],
                "walkways": [{"p": [[-12, 0], [0, 0]], "f": 1, "c": 0, "w": 2, "kind": "steps", "lift": 1}]}
        n = nw.Network(data, FakeSurvey([]), None, None)
        R = [w for w in n.walks if w.get("ramp")]
        self.assertEqual(len(R), 1)
        self.assertEqual([k for _, _, k in R[0]["ramp"]], [None, 0])  # (data.roads' index 0: the deck)

    def test_islands_dropped(self):
        n = self.net([([[0, 0], [100, 0]], 3, 1, {}), ([[0, 50], [20, 50]], 3, 1, {})])
        self.assertEqual([round(w["path"].length) for w in n.walks], [100])

    def test_a_short_dead_end_dropped(self):
        # (#683, line 17: a 3 m stub joined in its middle to a footway; the walkers on it turned back twice and left)
        n = self.net([([[0, 0], [100, 0]], 3, 1, {}), ([[50, 0.5], [50, 3]], 3, 1, {}), ([[30, 0.5], [30, 20]], 3, 1, {})])
        self.assertEqual(sorted(round(w["path"].length) for w in n.walks if not w["link"]), [20, 20, 30, 50])  # (the stub gone; the cut where it met stays)

    def test_a_link_left_with_a_dead_end_dropped(self):
        # (#1075, line 17 at (418, 621): with the stubs gone, a link to their node stayed with its other end on nothing)
        # a 2 m walk whose start a 5 m link joins to a footway's middle, its end on nothing: the walk goes, then the link
        w = lambda p: {"path": nw.Path(p), "deck": False, "way": None, "link": False}  # noqa: E731
        walks = nw.Network._cut(None, [w([[0, 0], [100, 0]]), w([[50, 5], [50, 7]])], [[50.0], []], [],
                                [((1, 0.0), (0, 50.0), [[50, 5], [50, 0]])])
        self.assertEqual([x for x in walks if x["link"]], [])
        self.assertEqual(sorted(round(x["path"].length) for x in walks), [50, 50])

    def test_a_small_ring_cut(self):
        # (#1075, line 23 at (808, -116): a short walk, each of its ends linked to one node of a footway; walkers went round
        # it on the spot) a 2 m walk, 2 m beside a footway's middle, each end linked to it: the ring, 6.5 m round, is cut,
        # and what hangs on nothing after goes
        w = lambda p: {"path": nw.Path(p), "deck": False, "way": None, "link": False}  # noqa: E731
        walks = nw.Network._cut(None, [w([[0, 0], [100, 0]]), w([[49, 2], [51, 2]])], [[50.0], []], [],
                                [((1, 0.0), (0, 50.0), [[49, 2], [50, 0]]), ((1, 2.0), (0, 50.0), [[51, 2], [50, 0]])])
        self.assertEqual(sorted(round(x["path"].length) for x in walks), [50, 50])


class Signals(unittest.TestCase):
    def test_resample_heights(self):
        z = nw.resample_heights([10, 12, None], 2, 5, 1)
        self.assertEqual(z[:3].tolist(), [10, 11, 12])
        self.assertTrue(np.isnan(z[3:]).all())

    def sig(self, **kw):
        s = object.__new__(nw.Signals)
        s.zebras, s.osm_stops, s.jpos = [], [], {"100,0": [100, 0]}
        s.__dict__.update(kw)
        return s

    def test_stop_line_before_a_zebra(self):
        s = self.sig(zebras=[[[48, -3], [48, 3]]])
        s.stop_line_at = lambda *a: (0, "edge")
        lane = {"path": nw.Path([[0, 0], [50, 0]]), "to": "100,0"}
        self.assertEqual(s.stop_line(lane, "cross", 60, 0, []), (4, "edge"))  # (2 m before the zebra at 48 m)

    def test_osm_stop_line(self):
        s = self.sig(osm_stops=[{"x": 45, "y": 1, "hx": 1, "hy": 0}, {"x": 44, "y": 1, "hx": -1, "hy": 0}])
        lane = {"path": nw.Path([[0, 0], [50, 0]]), "to": "100,0"}
        self.assertEqual(s.osm_stop(lane, 60, 0), 5)  # (the node serving the other direction left out)
        s.jpos = {"100,0": [46, 0]}
        self.assertIsNone(s.osm_stop(lane, 60, 0))  # (on the junction's own node: no stop line)

    def test_over_bridge(self):
        """profile.overBridge(): more than 8 m inside a span and over 3 m above the ground under it, the survey's, past
        its tiles the terrain grid (the signals and pedestrian crossings on the road under a bridge, #823)."""
        class Survey:
            def __init__(self, z, grid=None):
                self.z, self.grid = z, grid

            def survey(self, xs, ys):
                return None, np.array([self.z])

        class Grid:
            def height(self, xs, ys):
                return np.array([4.0])

        class P:
            bridges = [(100, 200)]

            def height(self, s):
                return 10.0

        class R:
            def at(self, s):
                return s, 0, 1, 0
        s = self.sig(profile=P(), route=R())
        s.survey = Survey(5.0)
        self.assertEqual([s.over_bridge(x) for x in (50, 105, 150, 195)], [False, False, True, False])
        s.survey = Survey(7.5)
        self.assertFalse(s.over_bridge(150))  # (2.5 m above the road)
        s.survey = Survey(np.nan, Grid())
        self.assertTrue(s.over_bridge(150))  # (no survey there: the grid's 4 m)


class Heights(unittest.TestCase):
    def test_terrain_grid_on_the_cells_triangles(self):  # (what the over-bridge test reads past the ground's tiles)
        import base64
        raw = np.array([0, 10, 20, 40], "<i2")  # (2 x 2: rows going south, 0.1 m units over the base)
        g = nw.TerrainGrid({"data": base64.b64encode(raw.tobytes()).decode(), "base": 100, "scale": 0.1,
                            "x0": 0, "y0": 0, "dx": 10, "dy": -10, "nx": 2, "ny": 2})
        self.assertEqual(np.round(g.height([0, 10, 0, 5, 9], [0, 0, -10, -2.5, -9]), 3).tolist(), [100, 101, 102, 101, 103.5])

    def test_sections_every_2_m(self):
        self.assertEqual(nw.sections(10, 20), [10, 12, 14, 16, 18, 20])
        self.assertEqual(nw.sections(0, 1), [0, 0.5, 1])  # (at least two)

    def test_what_start_stands_on(self):
        """heights(): the ways' ends once a chain, each head's surface at its cm point, and a platform's zo (a strip the
        survey does not draw), zs (a Vienna-type one's sign on the opposite path) and zh (an opposite one's shelter)."""
        class G:
            way_of = {3: 0, 5: 0, 7: 1}

            def way_ends(self):
                return {3: (1.0, 2.0), 5: (1.0, 2.0), 7: (3.0, 4.0)}

            def surface_many(self, xs, ys):
                return [x + y / 100 for x, y in zip(xs, ys)]

            def surface(self, x, y):
                return x + y / 100

            def track_at(self, x, y):
                return 1000 + x
        route = nw.Route([[0, 0], [100, 0]])
        back = nw.Route([[100, 10], [0, 10]])

        class SG:
            heads = [(1.234, 0.0, 0.0)]
            ped_heads = []

        class ST:
            platforms = [
                {"i": 0, "rt": route, "back": False, "s0": 10, "s1": 14, "side": -1, "outer": 4.0, "kerb": None, "surveyed": False},
                {"i": 1, "rt": route, "back": False, "s0": 10, "s1": 14, "side": -1, "outer": 4.0, "kerb": None, "surveyed": True},
                {"i": 2, "rt": back, "back": True, "s0": 20, "s1": 40, "side": -1, "outer": 5.0, "kerb": 3.0, "surveyed": True},
                {"i": 3, "rt": back, "back": True, "s0": 20, "s1": 40, "side": -1, "outer": 5.0, "kerb": 3.0, "surveyed": True,
                 "shared": True}]
            stops = []
        data = {"platforms": [{}, {}, {"stop": [70, 10], "shelter": 1}, {}], "stops": []}
        z = nw.heights(G(), data, SG, ST)
        self.assertEqual(z["ways"], [[3, 1.0, 2.0], [7, 3.0, 4.0]])
        self.assertAlmostEqual(z["heads"][0], 1.23)
        self.assertEqual(sorted(z["platforms"]), [0, 2])
        self.assertEqual([round(v, 4) for v in z["platforms"][0]["zo"]], [9.96, 11.96, 13.96])  # (4 m right of the route: south)
        # (the back path runs west: 3.8 m right of it is north, at the stop's s 30)
        self.assertAlmostEqual(z["platforms"][2]["zs"], 70 + 13.8 / 100)
        self.assertAlmostEqual(z["platforms"][2]["zh"], 1000 + 70)


    def test_our_stop_once_for_every_set(self):
        """stop_heights(): a Vienna-type stop's sign (at its pole where the build knows it) and shelter on the sidewalk,
        a stand-in platform's outer kerb; nothing for one on an OSM platform (#694: one record whatever the set)."""
        class G:
            def surface(self, x, y):
                return x + y / 100

            def surface_many(self, xs, ys):
                return [x + y / 100 for x, y in zip(xs, ys)]
        route = nw.Route([[0, 0], [100, 0]])
        z = nw.stop_heights(G(), {"sign": 52, "signOff": -4}, {"target": 50, "kerb": 3.0, "stand": False}, route)
        self.assertAlmostEqual(z["zs"], 52 - 4 / 100)                  # (the pole: 4 m right of the route, south)
        self.assertAlmostEqual(z["zh"], 38 - 5.4 / 100)                # (12 m back, 2.4 m past the 3 m kerb)
        z = nw.stop_heights(G(), {"sign": 50}, {"target": 50, "kerb": 3.0, "stand": False}, route)
        self.assertAlmostEqual(z["zs"], 50.5 - 3.6 / 100)              # (no pole known: half a metre on, 0.6 m past the kerb)
        z = nw.stop_heights(G(), {}, {"target": 50, "kerb": None, "stand": True}, route)
        self.assertEqual(sorted(z), ["zo"])
        self.assertEqual(len(z["zo"]), len(nw.sections(19, 49)))
        self.assertAlmostEqual(z["zo"][0], 19 - 4.1 / 100)
        self.assertEqual(nw.stop_heights(G(), {}, {"target": 50, "kerb": None, "stand": False}, route), {})


class DeckStretches(unittest.TestCase):
    """A road OSM tags no bridge where the survey's deck carries it (#1018): Hlavní nádraží's ramp over the tram's cutting."""

    @staticmethod
    def net(ground, road=None, more=()):
        from types import SimpleNamespace

        class Survey:
            grid = None

            def survey(self, x, y):
                return np.ones(len(x), np.int32), np.asarray(ground(np.asarray(x, float)), float)
        road = road or {"b": 0, "t": 0, "path": nw.Path([[0, 0], [60, 0]]), "ends": ["A", "B"]}
        return SimpleNamespace(roads=[road, *more], survey=Survey()), road

    @staticmethod
    def decks(z, x0=20, x1=40):
        class D:
            def at(self, x, y, ref=None):
                x = np.asarray(x, float)
                return np.where((x >= x0) & (x <= x1), z(x), np.nan)
        return D()

    def test_the_ramp_over_the_cutting(self):
        net, road = self.net(lambda x: np.where((x > 20) & (x < 40), 197.0, 205.0 - 0.05 * x))
        n = nw.Network.deck_stretches(net, self.decks(lambda x: 205.0 - 0.05 * x))
        self.assertEqual(n, 1)
        [st] = road["dk"]
        # (the deck from 20 to 40 m, at the road's level at its ends: from 2 m before it to 2 m past it, the road's own
        # surface there)
        self.assertAlmostEqual(st[0], 18, delta=0.01)
        self.assertAlmostEqual(st[3], 42, delta=0.01)
        self.assertAlmostEqual(st[2], 204.1, delta=0.01)
        self.assertAlmostEqual(st[5], 202.9, delta=0.01)

    def test_a_street_under_a_bridge(self):
        net, road = self.net(lambda x: np.full(np.shape(x), 200.0))
        self.assertEqual(nw.Network.deck_stretches(net, self.decks(lambda x: np.full(np.shape(x), 207.0))), 0)
        self.assertIsNone(road["dk"])

    def test_the_road_leaves_the_ground_onto_a_deck_that_runs_on(self):
        """Onto the deck at one end, the deck on past the road's end, where a bridge goes on: the deck's own height."""
        bridge = {"b": 1, "t": 0, "path": nw.Path([[60, 0], [90, 0]]), "ends": ["B", "C"]}
        net, road = self.net(lambda x: np.where(x > 50, 197.0, 205.0), more=[bridge])
        self.assertEqual(nw.Network.deck_stretches(net, self.decks(lambda x: np.full(np.shape(x), 205.0), 40, 70)), 1)
        self.assertEqual(len(road["dk"][0]), 6)
        self.assertAlmostEqual(road["dk"][0][5], 205.0)

    def test_a_deck_over_the_roads_end_where_it_goes_on_at_the_street(self):
        """Kartouzská by Anděl: the viaduct's deck comes down to the street along it, 4.4 m over it at its end, where
        the street goes on on the ground: the road does not climb onto it."""
        street = {"b": 0, "t": 0, "path": nw.Path([[-30, 0], [0, 0]]), "ends": ["Z", "A"]}
        net, road = self.net(lambda x: np.full(np.shape(x), 200.0), more=[street])
        self.assertEqual(nw.Network.deck_stretches(net, self.decks(lambda x: 204.4 - 0.2 * x, 0, 30)), 0)
        self.assertIsNone(road["dk"])

    def test_one_sample_is_no_stretch(self):
        net, road = self.net(lambda x: np.where(x > 59, 197.0, 205.0))
        self.assertEqual(nw.Network.deck_stretches(net, self.decks(lambda x: np.full(np.shape(x), 205.0), 55, 70)), 0)

    def test_a_stretch_runs_on_where_the_street_meets_the_deck_beneath_it(self):
        """Hlavní nádraží's place: the street built up to the deck's level for 4 m under it, then the cutting again."""
        net, road = self.net(lambda x: np.where((x > 20) & (x < 30) | (x > 34) & (x < 40), 197.0, 205.0 - 0.05 * x))
        self.assertEqual(nw.Network.deck_stretches(net, self.decks(lambda x: 205.0 - 0.05 * x)), 1)
        self.assertEqual(len(road["dk"]), 1)

    def test_of_overlapping_decks_the_one_at_the_roads_level(self):
        """Hlavní nádraží's sister ramp: two decks 0.5 m apart over its foot, the lower on the lidar."""
        sq = lambda z: {"c": "road", "l": 1, "r": [[0, 0, z], [10, 0, z], [10, 10, z], [0, 10, z]]}  # noqa: E731
        d = nw.Decks("9", areas=[sq(203.6), sq(203.1)])
        self.assertAlmostEqual(d.at([5.0], [5.0])[0], 203.6)
        self.assertAlmostEqual(d.at([5.0], [5.0], ref=np.array([202.9]))[0], 203.1)

    def test_bridges_keep_their_own(self):
        net, road = self.net(lambda x: np.where((x > 20) & (x < 40), 197.0, 205.0), {"b": 1, "t": 0, "path": nw.Path([[0, 0], [60, 0]])})
        self.assertEqual(nw.Network.deck_stretches(net, self.decks(lambda x: np.full(np.shape(x), 205.0))), 0)


if __name__ == "__main__":
    unittest.main()
