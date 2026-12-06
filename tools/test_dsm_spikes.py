# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/dsm_spikes.py on a made-up surface: a pole beside a track is pole-like, a crown, a row of trees and a bus on
the track are not, and a lamp on a deck is (the top-hat reads it over the deck, #277)."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dsm_spikes as D  # noqa: E402

N = 128


class Raster:
    """A surface (or terrain) of N x N cells of 1 m, its top-left corner at (0, N): the readers' API."""

    def __init__(self, a):
        self.a, self.e0, self.n0, self.tw, self.th, self.tiles = a, 0.0, float(N), 64, 64, {}

    def cells(self, i, j):
        i, j = np.asarray(i), np.asarray(j)
        out = np.full(i.shape, np.nan, np.float32)
        ok = (i >= 0) & (i < N) & (j >= 0) & (j < N)
        out[ok] = self.a[j[ok], i[ok]]
        return out

    def sample(self, E, N_):
        return self.cells(np.floor(np.asarray(E)).astype(int), np.floor(self.n0 - np.asarray(N_)).astype(int))


def scene():
    """Flat ground at 200 m, a track along row 60 (columns 8-120); the things standing, by (column, row)."""
    g = np.full((N, N), 200.0, np.float32)
    s = g + D.OFFSET
    s[52, 40] += 8.0                                  # a pole 8 m from the track
    yy, xx = np.mgrid[0:N, 0:N]
    s[np.hypot(xx - 80, yy - 50) <= 3.5] += 7.0       # a crown 10 m from the track
    s[(yy == 49) & (xx > 90) & (xx < 118)] += 2.0     # a hedge, and a row of narrow trees standing on it
    for c in range(94, 116, 4):
        s[48, c] += 6.0
    s[59:62, 20:32] += 3.2                            # a bus on the track
    s[64:74, 50:70] += 7.0                            # a deck beside the track, a lamp on it
    s[69, 60] += 4.0
    return s, g


class Spikes(unittest.TestCase):
    def setUp(self):
        s, g = scene()
        self.dsm, self.dtm = Raster(s), Raster(g)
        tracks = [(i, 60) for i in range(8, 121)]
        self.sp = [q for ti in (0, 1) for tj in (0, 1) for q in D.spikes_in(self.dsm, self.dtm, ti, tj, tracks)]

    def at(self, col, row):
        e, n = col + 0.5, N - row - 0.5
        return [q for q in self.sp if abs(q["e"] - e) < 0.6 and abs(q["n"] - n) < 0.6]

    def test_pole(self):
        q, = self.at(40, 52)
        self.assertTrue(D.pole_like(q), q)
        self.assertAlmostEqual(q["h"], 8.0, places=1)
        self.assertEqual(q["track"], 8.0)

    def test_lamp_on_a_deck(self):
        q, = self.at(60, 69)
        self.assertTrue(D.pole_like(q), q)
        self.assertGreater(q["h"], 10.0)

    def test_crown_bus_and_trees(self):
        for q in self.sp:
            far = abs(q["e"] - 40.5) > 1 and abs(q["e"] - 60.5) > 1
            self.assertFalse(far and D.pole_like(q), q)
        crowded = [q for q in self.sp if 90 < q["e"] < 118 and abs(q["n"] - (N - 48.5)) < 1]
        self.assertTrue(crowded and all(q["others"] >= 1 for q in crowded), crowded)

    def test_cells_in_boxes(self):
        lines = [[(0.0, 0.0), (10.0, 0.0)], [(100.0, 100.0), (110.0, 100.0)]]
        both = D.line_cells(lines, -50.0, 150.0)
        one = D.line_cells(lines, -50.0, 150.0, box=[(-1, -1, 11, 1)])
        two = D.line_cells(lines, -50.0, 150.0, box=[(-1, -1, 11, 1), (99, 99, 111, 101)])
        self.assertLess(len(one), len(both))
        self.assertEqual(two, both)


if __name__ == "__main__":
    unittest.main()
