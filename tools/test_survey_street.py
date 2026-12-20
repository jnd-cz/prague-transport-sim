# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/survey_street.py's surface on a made-up street (#1018): the kerbs at the survey's heights and the crown from
the lidar between them, the survey's level kept where the lidar stands off it as a whole, a vertex off the lidar left to
its ring, an area off the lidar as a whole left to the lidar, the survey's level under a deck, no trough along a line
drawn across the street, a ramp's floor its outline does not carry on the lidar, a raised belt's line not held on the
road's side, and a sidewalk flat under a deck beside a wall's top.

    python -P -E tools/test_survey_street.py
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import survey_street as ss  # noqa: E402

W, LEN = 14.0, 120.0  # m: a road 14 m wide from y 0 to 14, x 0 to 120
CROWN = 0.08  # m: the crown at its middle over the kerbs


def plane(x, y):
    return 200.0 + 0.02 * np.asarray(x, float)


def crowned(x, y):
    """The road's ground: the plane, and a parabolic crown 0 at the kerbs, CROWN in the middle."""
    t = np.clip(np.asarray(y, float) / W, 0.0, 1.0)
    return plane(x, y) + 4 * CROWN * t * (1 - t)


class Frame:
    E0 = N0 = 0.0

    def to_jtsk(self, x, y):
        return np.asarray(x, float), np.asarray(y, float)

    def from_jtsk(self, e, n):
        return np.asarray(e, float), np.asarray(n, float)


class Lidar:
    """An IprDtm on 1 m cells centred on whole metres, its heights f(E, N)."""

    def __init__(self, f):
        self.f, self.e0, self.n0, self.tw, self.th, self._fills = f, -300.0, 300.0, 256, 256, {}

    def cells(self, i, j):
        return self.f(self.e0 + np.asarray(i, float), self.n0 - np.asarray(j, float))

    def sample(self, E, N):
        return self.f(np.asarray(E, float), np.asarray(N, float))


def road(z=plane, pts=None, c="road"):
    pts = pts or [(0.0, 0.0), (40.0, 0.0), (80.0, 0.0), (LEN, 0.0), (LEN, W), (80.0, W), (40.0, W), (0.0, W)]
    return {"c": c, "l": 0, "r": [[x, y, float(z(x, y))] for x, y in pts]}


BOX = ((20.0, -20.0), (100.0, 34.0))


def surface(areas, f):
    s = ss.SurveyStreet({"areas": areas}, Lidar(f), Frame())
    return s, (lambda x, y: s.at(BOX, np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))))


class Surface(unittest.TestCase):
    def test_kerbs_and_crown(self):
        _, at = surface([road()], crowned)
        x = np.arange(30.0, 90.0, 1.0)
        # (at the kerbs, the survey's line; in the middle, most of the crown the lidar shows: the smoothing along the
        # street (CROWN_WAVE) takes some of a crown 14 m across, never adds to it)
        self.assertLess(np.abs(at(x, np.full(len(x), 0.5)) - plane(x, 0)).max(), 0.02)
        rise = at(x, np.full(len(x), W / 2)) - plane(x, 0)
        self.assertGreater(rise.min(), 0.5 * CROWN)
        self.assertLess(rise.max(), CROWN + 0.005)
        self.assertLess(np.ptp(rise), 0.01)  # (the same all along)

    def test_level_stays_the_surveys(self):
        """The lidar 0.12 m over the survey everywhere, a slow wave along: the kerbs stay on the survey's level."""
        _, at = surface([road()], lambda x, y: crowned(x, y) + 0.12 + 0.05 * np.sin(2 * math.pi * np.asarray(x) / 40.0))
        x = np.arange(30.0, 90.0, 1.0)
        self.assertLess(np.abs(at(x, np.full(len(x), 0.5)) - plane(x, 0)).max(), 0.03)

    def test_vertex_off(self):
        a = road()
        a["r"][1][2] += 1.0  # (the vertex at (40, 0) a metre up)
        s, at = surface([a], crowned)
        v = s.verdict(0)
        self.assertEqual((v["source"], v["dropped"]), ("survey", 1))
        # (the two segments either side, 80 m of kerb, hold no height: the membrane runs on from the rest, the crown
        # from the lidar, nowhere near the vertex's metre)
        x = np.arange(10.0, 75.0, 5.0)
        self.assertLess(np.abs(at(x, np.full(len(x), 0.5)) - plane(x, 0.0)).max(), 0.06)

    def test_area_off(self):
        s, at = surface([road(z=lambda x, y: plane(x, y) + 1.5)], crowned)
        v = s.verdict(0)
        self.assertEqual((v["source"], v["why"]), ("lidar", "off"))
        self.assertTrue(np.isnan(at([60.0], [7.0])[0]))  # (left to the raster: street_profile's fallback)
        self.assertEqual(len(s.log()["lidar"]), 1)

    def test_under_a_deck(self):
        """IPR 1 m high under a deck across the road from x 50 to 70: the survey's level there, crown and all fading."""
        deck = {"c": "road", "l": 1, "r": [[50.0, -5.0, 206.0], [70.0, -5.0, 206.0], [70.0, 19.0, 206.0], [50.0, 19.0, 206.0]]}

        def f(x, y):
            x = np.asarray(x, float)
            return crowned(x, y) + np.where((x > 48) & (x < 72), 1.0, 0.0)
        _, at = surface([road(), deck], f)
        x = np.arange(52.0, 69.0, 1.0)
        for y in (0.5, W / 2, W - 0.5):
            self.assertLess(np.abs(at(x, np.full(len(x), y)) - crowned(x, y)).max(), CROWN + 0.01)

    def test_up_to_a_deck_over_a_brook(self):
        # (the road ends on a deck at x 80; the raster has no bridge and falls 4 m over its last 5 m, the outline stays
        # at the street's level. Those cells are filled (tools/ipr_pits.py falls, #733): the surface runs level up to
        # the deck, where with the raster as it is it went down with it)
        end = [(0.0, 0.0), (40.0, 0.0), (80.0, 0.0), (80.0, W), (40.0, W), (0.0, W)]
        falls = lambda x, y: 206.0 - 4.0 * np.clip((np.asarray(x, float) - 75.0) / 5.0, 0.0, 1.0)  # noqa: E731
        areas = [road(lambda x, y: 206.0, end), dict(road(lambda x, y: 206.0, [(80.0, 0.0), (95.0, 0.0), (95.0, W), (80.0, W)]), l=1)]
        x, y = np.meshgrid(np.arange(60.0, 79.6, 0.5), np.arange(1.0, W, 1.0))
        got = {}
        for name in ("raster", "filled"):
            L = Lidar(falls if name == "raster" else lambda x, y: np.maximum(falls(x, y), 205.99))
            if name == "filled":   # (column, row of the cells of x 75-79, y 0-14, as IprDtm keeps them: by tile)
                i, j = np.meshgrid(np.arange(375, 380), np.arange(286, 301))
                L._fills = {}
                for tx, ty in {(int(a) // 256, int(b) // 256) for a, b in zip(i.ravel(), j.ravel())}:
                    m = (i // 256 == tx) & (j // 256 == ty)
                    L._fills[(tx, ty)] = (j[m] - ty * 256, i[m] - tx * 256, np.full(int(m.sum()), 206.0))
            s = ss.SurveyStreet({"areas": areas}, L, Frame())
            got[name] = float(np.nanmin(s.at(BOX, x.ravel(), y.ravel())))
        self.assertLess(got["raster"], 205.0)
        self.assertGreater(got["filled"], 205.95)

    def test_split_across(self):
        """A road split at x 60 by a line drawn straight from kerb to kerb, under the crown: no trough along it."""
        a = road(pts=[(0.0, 0.0), (60.0, 0.0), (60.0, W), (0.0, W)])
        b = road(pts=[(60.0, 0.0), (LEN, 0.0), (LEN, W), (60.0, W)])
        _, split = surface([a, b], crowned)
        _, whole = surface([road()], crowned)
        x = np.arange(50.0, 71.0, 0.5)
        for y in (2.0, W / 2, W - 2.0):
            self.assertLess(np.abs(split(x, np.full(len(x), y)) - whole(x, np.full(len(x), y))).max(), 0.005)

    def test_ramp_floor(self):
        """IPR 2 m under the outline's level over 80 m2 of open ground (a ramp's floor its outline does not carry): IPR
        there, the survey's level 3 m off it."""
        def f(x, y):
            x, y = np.asarray(x, float), np.asarray(y, float)
            return plane(x, y) - np.where((x > 55) & (x < 65) & (y > 3) & (y < 11), 2.0, 0.0)
        s, at = surface([road()], f)
        self.assertLess(abs(at([60.0], [7.0])[0] - f(60.0, 7.0)), 0.05)
        x = np.arange(30.0, 50.0, 1.0)
        self.assertLess(np.abs(at(x, np.full(len(x), 7.0)) - plane(x, 7.0)).max(), 0.03)
        self.assertTrue((s.grid(BOX)["src"] == 3).any())

    def test_raised_belt(self):
        """A tram belt (y 14-20) 0.12 m over the road, their shared line at the belt's top: a line between two of the
        street's areas is not held, so the road's edge comes down to the lidar; its far kerb stays the survey's."""
        belt = road(pts=[(0.0, W), (LEN, W), (LEN, 20.0), (0.0, 20.0)], z=lambda x, y: plane(x, y) + 0.12, c="tram")
        r = road()
        for q in r["r"]:
            if q[1] == W:
                q[2] += 0.12

        def f(x, y):
            y = np.asarray(y, float)
            return plane(x, y) + np.where(y > W, 0.12, 0.0)
        s, at = surface([r, belt], f)
        x = np.arange(30.0, 90.0, 1.0)
        near = at(x, np.full(len(x), W - 1.5))
        self.assertLess(np.abs(near - plane(x, 0)).max(), 0.05)  # (the survey's line 0.12 over it, 1.5 m away)
        self.assertLess(np.abs(at(x, np.full(len(x), 0.5)) - plane(x, 0)).max(), 0.02)
        G = s.grid(BOX)
        self.assertGreater(int(G["held"].sum()), 0)


class Walkway(unittest.TestCase):
    def test_wall_top_behind_the_walk(self):
        """A sidewalk 4 m wide passing under a deck (no IPR read there), its kerb at y 0, its back at y 4 on its own
        level but under the deck, where it runs along an upright wall's top 1.3 m higher: the walk stays flat at its
        kerb's level there, not a 30 % slope."""
        xs = np.arange(0.0, 121.0, 10.0)
        kerb = [[x, 0.0, 200.1] for x in xs]
        back = [[x, 4.0, 200.1 + (1.3 if 40 <= x <= 80 else 0.0)] for x in xs[::-1]]
        walk = {"c": "sidewalk", "l": 0, "r": kerb + back, "k": [[1] * (len(xs) - 1) + [0] * (len(xs) + 1)]}
        deck = {"c": "deck", "l": 1, "r": [[30.0, -5.0, 206.0], [90.0, -5.0, 206.0], [90.0, 9.0, 206.0], [30.0, 9.0, 206.0]]}
        s = ss.SurveyStreet({"areas": [walk, deck]}, Lidar(lambda x, y: np.full(np.shape(x), 200.1)), Frame(),
                            classes=ss.WALKS)
        v = s.verdict(0)
        self.assertEqual((v["source"], v["dropped"]), ("survey", 5))
        x = np.arange(45.0, 76.0, 5.0)
        for y in (1.0, 2.0, 3.0):
            z = s.at(BOX, x, np.full(len(x), y))
            self.assertLess(np.abs(z - 200.1).max(), 0.03)


class Membrane(unittest.TestCase):
    def test_cut_runs_on(self):
        """An area cut by the grid has no condition at the cut: a slope runs on through it."""
        a = road(z=lambda x, y: 200.0 + 0.05 * x)
        s, at = surface([a], lambda x, y: 200.0 + 0.05 * np.asarray(x, float))
        x = np.arange(-25.0, -10.0, 1.0)  # (the box's margin ends 50 m past x 20: the area runs on past -30)
        self.assertTrue(np.isfinite(at(x + 60, np.full(len(x), 7.0))).all())


if __name__ == "__main__":
    unittest.main()
