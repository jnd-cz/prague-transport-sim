# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/dsm_corridor.py on a made-up viaduct: heights over the rail, not the terrain; a portal over both tracks, a
pole's arm from one side, a pole and a crown beside the track (#277)."""
import os
import sys
import unittest

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dsm_corridor as C  # noqa: E402
from test_dsm_spikes import N, Raster  # noqa: E402


class Rails:
    """Two tracks along rows 60 and 63, their rails at 208 m: a deck 8 m over the ground."""

    def __init__(self):
        xs = np.arange(0.0, N, 0.5)
        self.E = np.r_[xs, xs]
        self.N = np.r_[np.full(len(xs), N - 60.5), np.full(len(xs), N - 63.5)]
        self.Z = np.full(len(self.E), 208.0)
        self.edge = np.r_[np.zeros(len(xs), int), np.ones(len(xs), int)]
        self.s = np.r_[xs, xs]
        self.tree = cKDTree(np.column_stack([self.E, self.N]))

    def bed(self, e, s):
        return "ballast", True


def scene():
    g = np.full((N, N), 200.0, np.float32)
    s = g + C.OFFSET
    s[56:68, :] = 208.0 + C.OFFSET            # the deck, 12 m wide, the tracks on it
    s[57:67, 30] += 7.0                        # a portal over both tracks (rows 57-66)
    s[56:62, 70] += 6.5                        # a pole's arm from the north edge over the first track
    s[57, 100] += 9.0                          # a pole on the deck's edge
    s[57:67, 50] += 5.6                        # a span at the wire's height
    s[61, 85:90] += 4.0                        # a tram's pantograph, over the track alone
    s[54:70, 115:120] += 7.0                   # a footbridge over the tracks, 5 m wide
    yy, xx = np.mgrid[0:N, 0:N]
    s[np.hypot(xx - 110, yy - 75) <= 3] += 9.0  # a crown beside the viaduct
    return s, g


class Corridor(unittest.TestCase):
    def test_pieces(self):
        s, g = scene()
        dsm, dtm, rails = Raster(s), Raster(g), Rails()
        rel, th, dist, ce, cn = C.rel_block(dsm, dtm, rails, 0, 0, N, N)
        self.assertAlmostEqual(float(rel[61, 10]), 0.0, places=3)        # the deck reads 0 over the rail
        got = C.pieces(rel, th, dist, ce, cn, rails, lambda j, i: True)
        kinds = sorted((q["kind"], round((q["a"][0] + q["b"][0]) / 2)) for q in got)
        self.assertEqual(kinds, [("bracket", 70), ("portal", 30), ("span", 50)], got)
        portal = next(q for q in got if q["kind"] == "portal")
        self.assertEqual((portal["tracks"], portal["bed"], portal["bridge"], portal["across"]), (2, "ballast", True, 3.0))
        self.assertIn(portal["at"][0], (0, 1))
        self.assertAlmostEqual(portal["at"][1], 30.5, delta=1.0)             # (m along the track it crosses)
        self.assertAlmostEqual(portal["h"], 7.0, places=1)
        self.assertGreaterEqual(portal["len"], 10.0)
        self.assertEqual(portal["w90"], portal["w50"])                  # (a frame: level to its ends)

    def test_rail_from_the_surface_where_the_heights_have_none(self):
        s, g = scene()
        rails = Rails()
        rails.Z[40:60] = np.nan
        self.assertEqual(C.Rails.fill(rails, Raster(s)), 20)
        self.assertTrue(np.allclose(rails.Z[40:60], 208.0, atol=0.01))


if __name__ == "__main__":
    unittest.main()
