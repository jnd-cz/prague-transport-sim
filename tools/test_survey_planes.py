# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/bench/survey_planes.py's surfaces and counts on made-up areas (#1018): the triangulated outline and the
membrane hold a tilted plane, the membrane stays under a single high vertex, a vertex without a height takes its ring's,
the waves count as lint.js streetWaviness does, a narrow strip keeps its long-wave mean, and a tunnel under the street
is no cover over it.

    python -P -E tools/test_survey_planes.py
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import shapely  # noqa: E402

import survey_planes as sp  # noqa: E402


def plane(x, y):
    return 200.0 + 0.04 * x - 0.02 * y


def square(n=20.0, z=plane):
    pts = [(0.0, 0.0), (n, 0.0), (n, n), (0.0, n)]
    return [[x, y, z(x, y)] for x, y in pts]


def cells(poly, n):
    """Cell centres on whole metres + 0.5 over the square, a margin of one cell round it."""
    xs = np.arange(-1.5, n + 1.5, 1.0)
    ys = np.arange(n + 0.5, -1.5, -1.0)
    cx, cy = np.meshgrid(xs, ys)
    return cx, cy, shapely.contains_xy(poly, cx, cy)


class Surfaces(unittest.TestCase):
    def test_tilted_plane(self):
        r = square()
        poly = shapely.Polygon([q[:2] for q in r])
        rings = [sp.Ring(r)]
        cx, cy, inside = cells(poly, 20.0)
        tri = sp.tri_surface(poly, rings, cx[inside], cy[inside])
        self.assertLess(np.abs(tri - plane(cx[inside], cy[inside])).max(), 1e-6)
        sm = sp.membrane(inside, rings, cx, cy)
        # (an outside neighbour takes the outline's height 0.5 m in from it: a 4 % slope's 2 cm at most, at the edge)
        self.assertLess(np.abs(sm[inside] - plane(cx[inside], cy[inside])).max(), 0.02)

    def test_one_high_vertex(self):
        r = square(z=lambda x, y: 200.0)
        r.insert(1, [10.0, 0.0, 201.0])  # a vertex 1 m up in the middle of the south edge
        poly = shapely.Polygon([q[:2] for q in r])
        cx, cy, inside = cells(poly, 20.0)
        sm = sp.membrane(inside, [sp.Ring(r)], cx, cy)
        self.assertLess(np.nanmax(sm), 201.0)
        self.assertLess(abs(sm[inside & (cy > 15)].mean() - 200.0), 0.05)  # (the far side stays on its outline)

    def test_vertex_without_height(self):
        r = [[0.0, 0.0, 200.0], [10.0, 0.0, None], [20.0, 0.0, 202.0], [20.0, 10.0, 202.0], [0.0, 10.0, 200.0]]
        ring = sp.Ring(r)
        self.assertAlmostEqual(ring.z[1], 201.0, places=6)
        z, d = ring.at(np.array([5.0]), np.array([-1.0]))
        self.assertAlmostEqual(z[0], 200.5, places=6)
        self.assertAlmostEqual(d[0], 1.0, places=6)


class Waves(unittest.TestCase):
    def test_as_the_lint(self):
        n = 60
        k = np.arange(n)
        z = 200 + 0.02 * k  # a steady slope: no wave
        cls = np.array(["road"] * n, object)
        line = np.zeros(n)
        self.assertEqual(sp.waves(z, cls, line, k), {"road": [n - 20, 0]})
        bump = z.copy()
        bump[30] += 0.2
        got = sp.waves(bump, cls, line, k)["road"]
        self.assertEqual(got[0], n - 20)
        self.assertEqual(got[1], 1)  # (the bump's neighbours stand 1 cm off the mean it lifts)
        # a class change inside the window, and a missing sample, end the windows across them
        cls2 = cls.copy()
        cls2[30] = "sidewalk"
        self.assertEqual(sp.waves(z, cls2, line, k)["road"][0], n - 20 - 21)
        z3 = z.copy()
        z3[30] = np.nan
        self.assertEqual(sp.waves(z3, cls, line, k)["road"][0], n - 20 - 21)


class Bands(unittest.TestCase):
    def test_narrow_strip(self):
        w = np.zeros((9, 80), bool)
        w[4:7, :] = True  # a sidewalk 3 m wide
        d = np.where(w, 0.1, 0.0)
        m = sp.box_mean(d, w, 21)
        self.assertTrue(np.isfinite(m[w]).all())
        self.assertLess(np.abs(m[w] - 0.1).max(), 1e-9)


class EdgeSteps(unittest.TestCase):
    def test_crossfall_is_no_kerb(self):
        """A tram belt 6 m wide (y 0-6) in a street falling 2.5 % away from it either side: flush, then raised 12 cm."""
        r = [[0.0, 0.0, 200.0], [40.0, 0.0, 200.0], [40.0, 6.0, 200.0], [0.0, 6.0, 200.0]]
        ring, poly = sp.Ring(r), shapely.Polygon([q[:2] for q in r])

        def ground(kerb):
            def f(x, y):
                out = np.maximum(-y, y - 6.0)  # m out from the belt
                return 200.0 - 0.025 * np.maximum(out, 0.0) - np.where(out > 0, kerb, 0.0)
            return f
        xy, nrm, st = sp.edge_steps(ring, poly, ground(0.0))
        long_side = np.abs(nrm[:, 1]) > 0.9
        self.assertLess(np.abs(st[long_side]).max(), 1e-9)  # (the crossfall's 5 cm over 2 m taken out)
        xy, nrm, st = sp.edge_steps(ring, poly, ground(0.12))
        self.assertLess(np.abs(st[np.abs(nrm[:, 1]) > 0.9] + 0.12).max(), 1e-9)
        self.assertTrue((nrm[xy[:, 1] < 0.1, 1] < 0).all())  # (normals point out of the belt)


class Covers(unittest.TestCase):
    def test_over(self):
        self.assertTrue(sp.over({"building": "yes"}))
        self.assertTrue(sp.over({"highway": "footway", "tunnel": "building_passage"}))
        self.assertTrue(sp.over({"railway": "rail", "bridge": "viaduct"}))
        self.assertFalse(sp.over({"highway": "primary", "tunnel": "yes"}))
        self.assertFalse(sp.over({"highway": "primary"}))


if __name__ == "__main__":
    unittest.main()
