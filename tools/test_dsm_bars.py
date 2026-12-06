# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/dsm_bars.py on a made-up surface: a beam across a railway is a portal, one along it a bar, one ending at a
traffic light an arm, one over a tram track a bracket; a pole, a bus and a crown are no bars (#277)."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dsm_bars as B  # noqa: E402
from test_dsm_spikes import N, Raster  # noqa: E402


def scene():
    """Flat ground at 200 m; a railway along row 40, columns 0-127."""
    g = np.full((N, N), 200.0, np.float32)
    s = g + 0.13
    s[30:51, 30] += 8.0          # a portal's beam across the railway (column 30, rows 30-50)
    s[36, 60:80] += 7.0          # a beam along it, 4 m off
    s[90, 10:22] += 6.5          # a light's arm over a road, its mast at column 10
    s[89:99, 45] += 6.0          # a pole's arm over the tram track (row 95)
    s[100, 60] += 9.0            # a pole
    s[98:101, 80:92] += 3.2      # a bus
    yy, xx = np.mgrid[0:N, 0:N]
    s[np.hypot(xx - 100, yy - 100) <= 4] += 8.0   # a crown
    return s, g


class Bars(unittest.TestCase):
    def test_bars(self):
        s, g = scene()
        dsm, dtm = Raster(s), Raster(g)
        rail = [(i, 40) for i in range(N)]
        tram = [(i, 95) for i in range(N)]
        bars = [q for ti in (0, 1) for tj in (0, 1) for q in B.bars_in(dsm, dtm, ti, tj, tram, rail)]
        self.assertEqual(len(bars), 4, bars)
        rails = [(float(i) + 0.5, N - 40.5, 1.0, 0.0) for i in range(N)]
        trams = [(i / 2 + 0.25, N - 95.5) for i in range(2 * N)]
        B.tell(bars, rails, np.array([[10.5, N - 90.5]]), trams)
        kinds = sorted((q["kind"], q["len"]) for q in bars)
        self.assertEqual([k for k, _ in kinds], ["arm", "bar", "bracket", "portal"], bars)
        portal = next(q for q in bars if q["kind"] == "portal")
        self.assertEqual(portal["len"], 21.0)
        self.assertEqual(portal["cross"], 90)
        self.assertAlmostEqual(portal["h"], 8.0, places=1)


if __name__ == "__main__":
    unittest.main()
