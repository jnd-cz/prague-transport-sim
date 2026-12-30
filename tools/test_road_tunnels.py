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

    # a street 6 m up on a deck over a road that runs under it on its own floor (#1638, Divadelní under Národní): the
    # tunnel x 0-40, the deck x 5-35
    PASSAGE = [(1, 2, 0, [(-50, 0), (0, 0)]), (2, 3, -1, [(0, 0), (40, 0)]), (3, 4, 0, [(40, 0), (90, 0)])]

    @staticmethod
    def deck(x, y):
        return [[6.0] if 5 <= v <= 35 else [] for v in np.asarray(x, float)]

    def test_a_road_in_a_passage_lies_on_its_floor(self):
        floor = lambda x, y: np.where(np.abs(np.asarray(x, float) - 20) < 6, 0.2, 0.0)  # noqa: E731
        st = [0, 10, 20, 30, 40]
        # (before: 2.2 m under the floor in the middle, a car sunk in the road)
        self.assertAlmostEqual(float(rt.Tunnels(roads(self.PASSAGE), floor, [1]).height(1, [20])[0]), 0.2 - 0.12 * 20, places=6)
        t = rt.Tunnels(roads(self.PASSAGE), floor, [1], self.deck)
        self.assertEqual(t.passages, {1})
        np.testing.assert_allclose(t.height(1, st), [0, 0, 0.2, 0, 0], atol=1e-9)
        # (a floor on a slope is no even line's: Nad Zlíchovem)
        slope = lambda x, y: np.clip(np.asarray(x, float), -12, 52) * 0.05 + np.where(np.asarray(x) > 0, 0.6, 0.0)  # noqa: E731
        t = rt.Tunnels(roads(self.PASSAGE), slope, [1], self.deck)
        np.testing.assert_allclose(t.height(1, [10, 20, 30]), slope(np.array([10, 20, 30]), 0))
        # (a hump that closes the passage: the even line through it)
        hump = lambda x, y: np.where(np.abs(np.asarray(x, float) - 28) < 3, 5.0, 0.0)  # noqa: E731
        np.testing.assert_allclose(rt.Tunnels(roads(self.PASSAGE), hump, [1], self.deck).height(1, st + [28]), [0] * 6, atol=1e-9)

    def test_the_ground_a_tunnel_is_cut_under_stays_its_cover(self):
        # (the street over the passage filled into the ground, as before #1638: 6 m over the line, the deck on it)
        filled = lambda x, y: np.where((np.asarray(x) >= 5) & (np.asarray(x) <= 35), 6.0, 0.0)  # noqa: E731
        t = rt.Tunnels(roads(self.PASSAGE), filled, [1], self.deck)
        self.assertEqual((t.passages, t.decked), (set(), {}))
        # (a tunnel under a hill with a bridge at its mouth, 5 of 200 m; and one far from its portals under a river's bridge)
        near = rt.Tunnels(roads(self.MAIN), lambda x, y: np.zeros(len(x)), [1, 2], lambda x, y: [[6.0] if v < 5 else [] for v in x])
        far = rt.Tunnels(roads(self.MAIN), lambda x, y: np.zeros(len(x)), [1, 2], lambda x, y: [[6.0] if 60 < v < 340 else [] for v in x])
        for t in (near, far):
            self.assertEqual(t.passages, set())
            self.assertAlmostEqual(float(t.height(1, [100])[0]), -rt.COVER, places=6)

    def test_a_fork_in_a_passage_lies_on_the_floor(self):
        # (Průběžná's crossing under the railway: the fork 5 m under its floor drew the roads down to it)
        E = roads([(1, 2, 0, [(-50, 0), (0, 0)]), (2, 3, -1, [(0, 0), (30, 0)]), (3, 4, -1, [(30, 0), (60, 0)]), (4, 5, 0, [(60, 0), (99, 0)])])
        t = rt.Tunnels(E, lambda x, y: np.zeros(len(x)), [1, 2], lambda x, y: [[6.0]] * len(x))
        self.assertEqual((t.passages, t.portals), ({1, 2}, {2, 4}))
        np.testing.assert_allclose(t.height(1, [0, 15, 30]), [0, 0, 0], atol=1e-9)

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
