# SPDX-License-Identifier: AGPL-3.0-or-later
"""The roads' heights in tunnels (tools/road_tunnels.py, #1244): python -P -E tools/test_road_tunnels.py. Made-up roads."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import road_tunnels as rt  # noqa: E402


def roads(edges):
    """The roads file's edges: [(a, b, level, [(x, y) m, ...])]."""
    xy = []
    for *_, p in edges:
        q = np.round(np.array(p, float) * 1000).astype(int)
        xy.append(np.concatenate([q[:1], np.diff(q, axis=0)]).ravel().tolist())
    n = len(edges)
    return {"a": [e[0] for e in edges], "b": [e[1] for e in edges], "level": [e[2] for e in edges], "xy": xy, "car": [1] * n, "psv": [0] * n}


def hill(x, y):
    """Street at 0 m up to x = 0, a hill 20 m high over the tunnel to x = 400, a street at 4 m past it; the ramp of y = 100 at 2 m."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    z = np.where(x <= 0, 0.0, np.where(x >= 400, 4.0, 20.0))
    return np.where(y >= 100, 2.0, z)


class Heights(unittest.TestCase):
    MAIN = [(1, 2, 0, [(-50, 0), (0, 0)]), (2, 3, -1, [(0, 0), (200, 0)]), (3, 4, -1, [(200, 0), (400, 0)]), (4, 5, 0, [(400, 0), (450, 0)])]
    RAMP = [(3, 6, -1, [(200, 0), (200, 100)]), (6, 7, 0, [(200, 100), (200, 150)])]

    def test_even_between_the_portals_at_the_streets_floor(self):
        t = rt.Tunnels(roads(self.MAIN), hill, [1, 2])
        self.assertEqual(t.portals, {2, 4})
        np.testing.assert_allclose(t.height(1, [0, 100, 200]), [0, 1, 2])
        np.testing.assert_allclose(t.height(2, [0, 200]), [2, 4])

    def test_a_fork_underground_is_no_portal(self):
        # (before: the street's height over the fork, 20 m, for the end of all three tunnels)
        t = rt.Tunnels(roads(self.MAIN + self.RAMP), hill, [1, 2, 4])
        self.assertEqual(t.portals, {2, 4, 6})
        fork = (0 / 200 + 4 / 200 + 2 / 100) / (1 / 200 + 1 / 200 + 1 / 100)
        self.assertAlmostEqual(float(t.height(1, [200])[0]), fork, places=6)
        self.assertAlmostEqual(float(t.height(4, [0])[0]), fork, places=6)
        self.assertAlmostEqual(float(t.height(4, [100])[0]), 2, places=6)

    def test_under_a_dip_it_goes_with_the_ground(self):
        dip = lambda x, y: np.where((np.asarray(x) > 150) & (np.asarray(x) < 250), -3.0, hill(x, y))  # noqa: E731
        t = rt.Tunnels(roads(self.MAIN), dip, [1, 2])
        self.assertAlmostEqual(float(t.height(1, [200])[0]), -3 - rt.COVER, places=6)
        self.assertLessEqual(float(t.height(2, [40])[0]), -3 - rt.COVER + 1e-6)
        self.assertAlmostEqual(float(t.height(1, [0])[0]), 0, places=6)
        # (a road under a bridge, `layer` alone, lies open: the even line)
        np.testing.assert_allclose(rt.Tunnels(roads(self.MAIN), dip, []).height(1, [0, 100, 200]), [0, 1, 2])

    def test_the_mouth_is_the_streets_floor_not_the_hills_face(self):
        face = lambda x, y: np.where(np.asarray(x) > -2, 20.0, 0.0)  # noqa: E731
        t = rt.Tunnels(roads(self.MAIN[:3]), face, [1, 2])
        self.assertEqual(t.z[2], 0.0)

    def test_what_is_covered(self):
        self.assertTrue(rt.roofed({"tunnel": "yes"}))
        self.assertTrue(rt.roofed({"covered": "yes", "layer": "-1"}))
        self.assertFalse(rt.roofed({"layer": "-1"}))
        self.assertEqual(rt.covered_edges({"level": [0, -1, -1], "way": [5, 6, 7]}, {5: {"tunnel": "yes"}, 6: {"tunnel": "yes"}, 7: {"layer": "-1"}}), [1])


if __name__ == "__main__":
    unittest.main()
