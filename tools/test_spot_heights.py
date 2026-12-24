# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/spot_heights.py: which surface a spot is compared with, and what joins into one place (#63).

    python -P -E tools/test_spot_heights.py
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spot_heights as sh  # noqa: E402


def square(z, x=0.0, slope=0.0):
    """Two triangles over (x, 0)-(x + 10, 10) at height z, rising by `slope` m per m of x."""
    a, b, c, d = ((x + u, v, z + slope * u) for u, v in ((0, 0), (10, 0), (10, 10), (0, 10)))
    return [[a, b, c], [a, c, d]]


class Ground(unittest.TestCase):
    def test_the_height_is_the_planes_at_the_point(self):
        h, c = sh.ground_at(np.array(square(200.0, slope=0.1)), np.array(["road"] * 2, object),
                            np.array([4.0]), np.array([3.0]), np.array([199.0]))
        self.assertAlmostEqual(h[0], 200.4)
        self.assertEqual(c[0], "road")

    def test_of_several_surfaces_the_nearest_in_height(self):
        tri = np.array(square(200.0) + square(206.0))
        cls = np.array(["road"] * 2 + ["deck"] * 2, object)
        h, c = sh.ground_at(tri, cls, np.array([4.0, 4.0]), np.array([3.0, 3.0]), np.array([200.5, 205.0]))
        self.assertEqual((list(h), list(c)), ([200.0, 206.0], ["road", "deck"]))

    def test_no_ground_is_not_a_number(self):
        h, c = sh.ground_at(np.array(square(200.0)), np.array(["road"] * 2, object), np.array([50.0]), np.array([3.0]), np.array([200.0]))
        self.assertTrue(np.isnan(h[0]) and c[0] == "")
        h, _ = sh.ground_at(np.empty((0, 3, 3)), np.empty(0, object), np.array([5.0]), np.array([3.0]), np.array([200.0]))
        self.assertTrue(np.isnan(h[0]))


class Points(unittest.TestCase):
    def test_every_vertex_of_each_kind_of_geometry(self):
        for geom, n in ((("Point", (1, 2, 3)), 1), (("LineString", [(1, 2, 3), (4, 5, 6)]), 2),
                        (("Polygon", [[(0, 0), (1, 0), (0, 0)]]), 3), (("MultiLineString", [("LineString", [(1, 2, 3), (4, 5, 6)])]), 2)):
            out = []
            sh.points_of(geom, out)
            self.assertEqual(len(out), n, geom)
            self.assertTrue(all(len(p) == 2 for p in out))


class Places(unittest.TestCase):
    def test_faults_near_each_other_are_one_place_the_largest_first(self):
        class Tracks:
            def name(self, x, y):
                return "street", "stop"

            def distance(self, g):
                return np.full(len(g), 7.0)
        x = np.array([0.0, 10.0, 20.0, 500.0, 505.0])
        off = np.array([-0.3, -0.4, -0.5, 0.9, 0.0])
        got = sh.gather(np.array([True, True, True, True, False]), x, np.zeros(5), off, np.array(["road"] * 5, object), Tracks())
        self.assertEqual([(p["x"], p["spots"], p["off"], p["track"]) for p in got], [(10, 3, -0.4, 7), (500, 1, 0.9, 7)])


if __name__ == "__main__":
    unittest.main()
