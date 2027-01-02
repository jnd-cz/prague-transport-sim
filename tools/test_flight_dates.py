# SPDX-License-Identifier: AGPL-3.0-or-later
"""The days an orthophoto can have been flown on (tools/flight_dates.py, #735): the sun against the almanac, a sun found
again from the shadows of made-up buildings, the days of a declination, the verdict on a stated day, the places taken.
python -P -E tools/test_flight_dates.py. No data and no network needed."""
import datetime as dt
import math
import os
import sys
import unittest

import numpy as np
from scipy.ndimage import map_coordinates

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flight_dates as D  # noqa: E402

UTC = dt.timezone.utc
LAT, LON = 50.08, 14.43
BOXES = ((60.1, 100.3, 120.6, 112.1, 30.0), (170.4, 70.8, 190.9, 130.4, 24.0), (100.7, 190.2, 180.2, 204.7, 40.0),
         (220.9, 180.6, 236.3, 240.9, 18.0))   # west, south, east, north, height: m from the scene's south-west corner


def scene(az, up, seed=1):
    """(photo, surface, ground) of 300 m with BOXES under a sun at a grid azimuth and height. The shade is worked out from
    each box's walls, not by the tool's march; the surface is IPR's kind: 1 m cells, the boxes BULGE wider, read between
    the cells' centres."""
    n = int(300 / D.CELL)
    c = (np.arange(n) + .5) * D.CELL
    X, Y = np.meshgrid(c, 300 - c)
    e, k = math.sin(math.radians(az)), math.cos(math.radians(az))
    ground = 200 + .01 * X
    shade = np.zeros(X.shape, bool)
    m = np.arange(300) + .5
    U, V = np.meshgrid(m, 300 - m)
    cells = 200 + .01 * U
    for w, s, ea, no, h in BOXES:
        b = D.BULGE
        cells[(U > w - b) & (U < ea + b) & (V > s - b) & (V < no + b)] = 200 + .01 * (w + ea) / 2 + h
        near, far = np.zeros(X.shape), np.full(X.shape, h / math.tan(math.radians(up)))
        for p, d, lo, hi in ((X, e, w, ea), (Y, k, s, no)):   # (the stretch toward the sun that is between the walls)
            if abs(d) < 1e-9:
                far = np.where((p > lo) & (p < hi), far, -1)
                continue
            a, z = (lo - p) / d, (hi - p) / d
            near, far = np.maximum(near, np.minimum(a, z)), np.minimum(far, np.maximum(a, z))
        shade |= far > near
    rng = np.random.default_rng(seed)
    patches = np.kron(rng.uniform(80, 150, (n // 40, n // 40)), np.ones((40, 40)))   # (grounds of several greys, 20 m each)
    at = (np.arange(n) + .5) * D.CELL - .5   # (the fine grid in cells of the coarse one)
    surface = map_coordinates(cells, np.meshgrid(at, at, indexing="ij"), order=1, mode="nearest")
    photo = np.where(shade, .35, 1) * patches + rng.normal(0, 6, X.shape)
    return np.clip(photo, 0, 255), surface.astype(np.float32), ground.astype(np.float32)


class Sun(unittest.TestCase):
    def test_the_almanac(self):
        for (month, day, hour, minute), dec in (((3, 20, 14, 46), 0.0), ((6, 21, 8, 24), 23.44), ((9, 23, 0, 5), 0.0),
                                                ((12, 21, 20, 50), -23.44)):
            when = dt.datetime(2026, month, day, hour, minute, tzinfo=UTC)
            self.assertAlmostEqual(D.sun(when, LAT, LON)[2], dec, delta=.02, msg=when)

    def test_it_stands_south_when_the_equation_of_time_says(self):
        for when in (dt.datetime(2026, 11, 3, 11, 43, 35, tzinfo=UTC), dt.datetime(2026, 2, 11, 12, 14, 13, tzinfo=UTC)):
            az, up, dec = D.sun(when, LAT, 0.0)
            self.assertAlmostEqual(az, 180, delta=.1, msg=when)
            self.assertAlmostEqual(up, 90 - LAT + dec, delta=.06, msg=when)   # (refraction lifts it by up to 0.03)

    def test_back_from_where_it_stands(self):
        when = dt.datetime(2026, 4, 8, 8, 30, tzinfo=UTC)
        az, up, dec = D.sun(when, LAT, LON)
        self.assertAlmostEqual(D.declination(az, up, LAT), dec, delta=.03)
        self.assertLess(abs((D.clock(when.date(), az, LAT, LON) - when).total_seconds()), 5)
        self.assertEqual(D.clock(when.date(), az, LAT, LON).utcoffset(), dt.timedelta(hours=2))   # (summer time)


class Shadows(unittest.TestCase):
    def test_the_sun_is_found_from_the_shade(self):
        for az, up in ((190.0, 47.0), (221.0, 54.0), (165.0, 35.0)):
            r, a, u = D.fit(*scene(az, up))
            self.assertGreater(r, .7)
            self.assertAlmostEqual(a, az, delta=.8)
            self.assertAlmostEqual(u, up, delta=.5)   # (0.05 to 0.45 low: what 1 m cells leave, most with a sun across the walls)

    def test_a_picture_without_shade_is_no_reading(self):
        _, surface, ground = scene(190.0, 47.0)
        flat = np.random.default_rng(2).normal(120, 6, surface.shape)
        self.assertLess(D.fit(flat, surface, ground)[0], D.FIT)

    def test_only_where_the_way_to_the_sun_is_in_the_picture(self):
        rows, cols = D.inside((600, 600), 180.0, .5)   # (grid south: the lowest REACH is cut off)
        self.assertEqual((rows.start, cols.start), (0, 0))
        self.assertAlmostEqual(rows.stop, 600 - D.REACH / .5, delta=2)
        rows, cols = D.inside((600, 600), 90.0, .5)
        self.assertAlmostEqual(cols.stop, 600 - D.REACH / .5, delta=2)


class Days(unittest.TestCase):
    def test_two_spans_a_year_and_one_at_midsummer(self):
        april = D.spans(7.1, .8, 2026)
        self.assertEqual(len(april), 2)
        self.assertTrue(april[0][0] <= dt.date(2026, 4, 7) <= dt.date(2026, 4, 8) <= april[0][1])
        self.assertEqual((april[1][0].month, len(D.spans(23.3, .8, 2026))), (9, 1))
        june = D.spans(23.3, .8, 2026)[0]
        self.assertGreater((june[1] - june[0]).days, 30)   # (June is not told apart)

    def places(self, decs, fit=.7):
        return [{"fit": fit, "declination": d} for d in decs]

    def test_a_stated_day(self):
        april, june = dt.date(2026, 4, 8), dt.date(2024, 6, 8)
        v = D.judge(self.places([7.0, 7.3, 7.4, 7.2, 9.1]), [april, june], 2026)
        self.assertEqual([v["claims"][d.isoformat()]["says"] for d in (april, june)], ["fits", "does not fit"])
        self.assertEqual(v["read"], 5)

    def test_what_is_not_told(self):
        june = dt.date(2024, 6, 8)
        few = D.judge(self.places([7.0, 7.3]), [june], 2026)
        self.assertEqual(few["claims"][june.isoformat()]["says"], "too few places to rule it out")
        none = D.judge(self.places([7.0] * 6, fit=D.FIT - .01), [june], 2026)
        self.assertEqual((none["read"], none["spans"], none["claims"]), (0, [], {}))
        apart = D.judge(self.places([2.0, 5.0, 8.0, 11.0]), [], 2026)   # (places that disagree widen the days)
        self.assertGreater(apart["tolerance"], D.TOLERANCE)


class Places(unittest.TestCase):
    def test_what_a_place_is_worth(self):
        h = np.zeros((2, 30, 30))
        self.assertEqual(D.worth(h), 0)          # nothing stands there
        h[:, :6, :20] = 25.0
        good = D.worth(h)
        self.assertGreater(good, 0)
        crowns = h.copy()
        crowns[1, :6, :20] += 1.5
        self.assertEqual(D.worth(crowns), 0)     # no roof is so steep
        for bad in (np.nan, D.HIGHEST + 1):
            spoilt = h.copy()
            spoilt[0, 0, 0] = bad
            self.assertEqual(D.worth(spoilt), 0)

    def test_the_best_places_that_share_no_tile(self):
        tiles = {(i, j) for i in range(7) for j in range(3)} | {(20, 20)}

        def heights(i, j):
            h = np.zeros((2, 30, 30))
            h[:, :3 + (i == 2), :20] = 25.0
            return h
        self.assertEqual(D.choose(tiles, heights, 5), [(2, 0)])          # (0 and 4 would share tiles with the best, 2)
        self.assertEqual(len(D.choose(tiles - {(2, 1)}, heights, 5)), 1)  # a place lacking a tile is none


if __name__ == "__main__":
    unittest.main()
