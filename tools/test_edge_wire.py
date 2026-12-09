# SPDX-License-Identifier: AGPL-3.0-or-later
"""The wire's height over the city's edges (tools/edge_wire.py, tools/wire.py; #1059): python -P -E tools/test_edge_wire.py.
No data needed: a track, a slab over it, a deck it runs on."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edge_wire  # noqa: E402
import wire  # noqa: E402

TRACK = {"smooth": [[float(x), 0.0] for x in range(-300, 301, 3)], "z": [200.0] * 201}


def slab(x0, x1, y0, y1, z):
    """Two triangles of a level slab."""
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [(a, b, c), (a, c, d)]


def ceilings(tris, tracks=(TRACK,)):
    own, near = edge_wire.indexes([(i, t) for i, t in enumerate(tracks)])
    C = wire.Ceilings()
    for a, b, c in tris:
        wire.scan(C, own, near, a, b, c)
    return C


class Scan(unittest.TestCase):
    def test_a_slab_over_the_track_is_read_over_the_collector_only(self):
        C = ceilings(slab(0, 6, -8, 8, 204.8))
        pts = [p for c in C.cells.values() for p in c]
        self.assertGreater(len(pts), 100)
        self.assertTrue(all(abs(p[1]) <= wire.REACH for p in pts))          # (within the collector's reach of the track)
        self.assertTrue(all(p[2] == 204.8 and p[3] == 200.0 for p in pts))    # (its height, the rail under it)
        self.assertLessEqual(max(abs(p[1]) for p in pts) - wire.REACH, 0)
        self.assertGreater(max(abs(p[1]) for p in pts), wire.REACH - wire.SCAN)

    def test_a_deck_the_track_runs_on_and_a_roof_far_over_it_are_not(self):
        self.assertEqual(ceilings(slab(0, 6, -8, 8, 199.5)).count, 0)                       # (a deck under the rails)
        self.assertEqual(ceilings(slab(0, 6, -8, 8, 200.0 + wire.WIRE_FROM - 0.01)).count, 0)   # (beside the car body)
        self.assertEqual(ceilings(slab(0, 6, -8, 8, 200.0 + wire.TOP_OVER + 1)).count, 0)   # (higher than a model's top is read)
        self.assertEqual(ceilings(slab(0, 6, 5, 20, 204.8)).count, 0)                       # (beside the track)

    def test_the_segments_answer_as_the_pages_index(self):
        S = wire.Segments(10)
        S.add((0.0, 0.0), (10.0, 0.0), 200.0, 201.0)
        self.assertTrue(S.within(5.0, 0.9, 1.0))
        self.assertFalse(S.within(5.0, 1.0, 1.0))                                           # (nearer than r, not at it)
        self.assertAlmostEqual(S.height_at(2.5, 3.0, 6), 200.25)
        self.assertIsNone(S.height_at(2.5, 7.0, 6))
        self.assertEqual(S.lowest(12.0, 0.0, 2.0), 200.0)                                   # (the segment's lower end, wherever)
        self.assertIsNone(S.lowest(12.0, 0.0, 1.9))


class Heights(unittest.TestCase):
    def setUp(self):
        C = ceilings(slab(0, 6, -8, 8, 204.8) + slab(0, 6, -8, 8, 206.0))
        C.lift(lambda x, y: 0)
        self.W = wire.make_wire([TRACK], C, edge_wire.NORMAL)

    def test_many_places_at_once_answer_as_one_by_one(self):
        r = np.random.default_rng(3)
        xs, ys, zs = r.uniform(-300, 300, 400), r.uniform(-12, 12, 400), r.uniform(198, 204, 400)
        many = wire.over_many(self.W, xs, ys, zs)
        one = [self.W.over(x, y, z) for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist())]
        self.assertLess(float(np.abs(many - np.array(one)).max()), 1e-9)
        self.assertLess(float(many.min()), edge_wire.NORMAL - 0.5)                         # (and some of them are under the slab)

    def test_the_wire_under_the_slab_and_normal_far_from_it(self):
        self.assertAlmostEqual(self.W.over(3.0, 0.0, 200.0), 4.8 - wire.WIRE_UNDER, places=6)
        self.assertEqual(self.W.over(299.0, 0.0, 200.0), edge_wire.NORMAL)

    def test_a_measured_clearance_lifts_the_underside_to_it_and_no_further(self):
        # (a footbridge 3.65 m over the rails in the model, 1 m thick; measured at 4.15 m: data/truth.json measuredClearances)
        measured = wire.measured_at([{"x": 3.0, "y": 0.0, "reach": 15.0, "rail": 4.15}])
        self.assertEqual((measured(3.0, 10.0), measured(3.0, 20.0)), (4.15, 0))
        C = ceilings(slab(0, 6, -8, 8, 203.65) + slab(0, 6, -8, 8, 204.65))
        lifted = C.lift(lambda x, y: 0, measured)
        # (the whole model comes up 0.5 m: its underside to the height measured, its top with it)
        self.assertTrue(lifted and all(abs(p["shift"] - 0.5) < 1e-9 and p["mh"] == 4.15 for p in lifted))
        self.assertEqual(sorted({round(p["z"], 3) for p in lifted}), [204.15, 205.15])
        W = wire.make_wire([TRACK], C, edge_wire.NORMAL)
        self.assertAlmostEqual(W.over(3.0, 0.0, 200.0), 4.15 - wire.WIRE_UNDER, places=6)
        self.assertFalse(W.impossible)
        # (without it the legal clearance asks more than the model's slab leaves: the underside to SLAB_LEFT under its top)
        C = ceilings(slab(0, 6, -8, 8, 203.65) + slab(0, 6, -8, 8, 204.65))
        C.lift(lambda x, y: 0)
        self.assertAlmostEqual(wire.make_wire([TRACK], C, edge_wire.NORMAL).over(3.0, 0.0, 200.0), 4.65 - wire.SLAB_LEFT - wire.WIRE_UNDER, places=6)


class Tracks(unittest.TestCase):
    def test_a_track_gets_a_point_every_step_at_most_with_its_height_between(self):
        sm, zs = edge_wire.densify([(0.0, 0.0), (6.0, 0.0), (7.0, 0.0)], [200.0, 203.0, 203.0])
        self.assertEqual([p[0] for p in sm], [0.0, 1.5, 3.0, 4.5, 6.0, 7.0])
        self.assertEqual(zs, [200.0, 200.75, 201.5, 202.25, 203.0, 203.0])

    def test_only_the_models_triangles_near_a_track_are_scanned(self):
        over, wall, far = slab(0, 6, -8, 8, 205.0), [((2.0, 0.5, 200.0), (2.0, 0.5, 206.0), (3.0, 0.5, 206.0))], slab(0, 6, 40, 50, 205.0)
        models = [(np.array([p for t in over + wall + far for p in t], float), 1), (np.array([p for t in over for p in t], float), 0)]
        got = edge_wire.models_near(models, [(0, TRACK)])
        self.assertEqual(len(got), 3)                                                       # (the slab's two and the wall on edge; no building)
        self.assertTrue(all(math.isfinite(v) for v in got.ravel().tolist()))


class Share(unittest.TestCase):
    @staticmethod
    def edges(*tracks, step=2.0):
        """{edge: [xs, ys, rails, wire]} of straight tracks along x: (y, rail, wire as f(x)), every `step` m."""
        out = {}
        for k, (y, z, w) in enumerate(tracks):
            xs = np.arange(-200.0, 200.0 + 1e-9, step)
            out[k] = [xs, np.full(len(xs), y), np.full(len(xs), z), np.array([w(x) for x in xs])]
        return out

    def test_side_by_side_the_wires_come_to_one_height_and_climb_back(self):
        # (A lowered under a structure at x 0..4 to 4.2 m, back at 1 in 250; B 3.5 m beside it, its rails 0.2 m higher,
        # with nothing over it; C 8 m off, past a track spacing)
        low = lambda x: min(edge_wire.NORMAL, 4.2 + max(0.0, abs(x - 2) - 2) * wire.WIRE_GRADE)  # noqa: E731
        E = self.edges((0.0, 200.0, low), (3.5, 200.2, lambda x: edge_wire.NORMAL), (8.0, 200.0, lambda x: edge_wire.NORMAL))
        n, worst, before, after = edge_wire.share(E, 2.0)
        A, B, C = (E[k][2] + E[k][3] for k in range(3))
        self.assertTrue(np.allclose(A, 200.0 + np.array([low(x) for x in E[0][0]])))       # (A keeps its own)
        self.assertTrue(np.allclose(B, A, atol=0.0006))                                     # (B at A's height above sea level)
        self.assertAlmostEqual(float(E[1][3][100]), 4.0, places=3)                          # (4.0 m over its own rail at x 0)
        self.assertTrue(np.allclose(E[2][3], edge_wire.NORMAL))                             # (C as it was)
        self.assertGreater(n, 0)
        self.assertLess(after, 0.001)

    def test_no_lower_than_a_collector_reaches_and_a_loop_does_not_ratchet(self):
        # (B's rails 0.3 m higher than A's at the structure: no lower than WIRE_MIN over them)
        E = self.edges((0.0, 200.0, lambda x: 3.9 if abs(x) < 3 else edge_wire.NORMAL), (3.5, 200.3, lambda x: edge_wire.NORMAL))
        edge_wire.share(E, 2.0)
        self.assertGreaterEqual(float(E[1][3].min()), wire.WIRE_MIN - 1e-9)
        # (two tracks whose rails differ by a cant changing along them: the wire comes down by the rails' difference
        # at most, not lap by lap)
        cant = lambda x: 0.1 * math.sin(x / 15)  # noqa: E731
        E = self.edges((0.0, 200.0, lambda x: 4.6), (3.5, 200.0, lambda x: edge_wire.NORMAL))
        E[1][2] = E[1][2] + np.array([cant(x) for x in E[1][0]])
        edge_wire.share(E, 2.0)
        self.assertGreater(float(E[1][3].min()), 4.6 - 0.1 - 0.01)


class TheFile(unittest.TestCase):
    """data/city.wire.json as built (skipped where the build is not there or is one before #1145's fields)."""
    def test_the_low_points_and_the_roofs_a_lines_page_makes_its_wire_from(self):
        import json
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "city.wire.json")
        if not os.path.exists(path):
            self.skipTest("no data/city.wire.json")
        with open(path, encoding="utf-8") as f:
            w = json.load(f)
        if "low" not in w:
            self.skipTest("a build before the low points (#1145)")
        u, normal = w["unit"], w["normal"]
        self.assertTrue(w["low"] and w["roofs"])
        lows = [p[3] * u for p in w["low"]]
        # (a low point is where the rule lowered the wire: under the normal height, never under what a collector reaches)
        self.assertTrue(all(wire.WIRE_MIN - 1e-6 <= h < normal for h in lows), (min(lows), max(lows)))
        self.assertEqual(w["low"], sorted(w["low"]))
        # (the edges' heights are the same wire's: none lower than a collector reaches, the lowest no higher than the
        # lowest low point; it may be lower, beside a structure where the rails stand higher than under it: 4.03 m
        # against 4.10 in batch N's build)
        lowest = min(min(v) for v in w["h"].values()) * u
        self.assertTrue(wire.WIRE_MIN - 1e-6 <= lowest <= min(lows) + 0.005, (lowest, min(lows)))
        # (every place the wire drops at has low points within the 60 m that make a place)
        for d in w["drops"]:
            self.assertTrue(any(abs(p[0] - d["x"]) < 61 and abs(p[1] - d["y"]) < 61 for p in w["low"]), d)
        self.assertTrue(all(len(p) == 2 for p in w["roofs"]))


if __name__ == "__main__":
    unittest.main()
