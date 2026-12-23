# SPDX-License-Identifier: AGPL-3.0-or-later
"""The beds' colour on the orthophoto (tools/track_colours.py, #1407), on a made-up photograph: python -P -E tools/test_track_colours.py"""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_colours as tc  # noqa: E402


class Photo:
    """Asphalt west of x = 50, setts twice as red against blue east of it, a dark line 0.3 m left of the track on y = 0."""
    def at(self, x, y):
        rgb = np.full((*np.broadcast(x, y).shape, 3), 150.0)
        rgb[..., 0] = np.where(x > 50, 200, 150)
        return np.where((np.abs(y - 0.3) < 0.04)[..., None], 90, rgb)


class Colours(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        graph = {"edges": {"xy": [[0, 0, 50000, 0, 50000, 0]]}}
        cls.rows = tc.read(Photo(), graph, [[[0, 48, "embedded", "scheme"], [52, 100, "setts", "junction"]]])

    def test_a_beds_colour_is_told_against_the_asphalt_near_it(self):
        got = tc.against_asphalt(self.rows)
        self.assertEqual(list(got), [("setts", "junction")])
        self.assertAlmostEqual(np.median(got["setts", "junction"]), float(tc.linear(200 / 255) / tc.linear(150 / 255)), delta=0.08)

    def test_a_line_along_the_track_shows_where_it_lies(self):
        n, light, dark = tc.lines(self.rows)["embedded"]
        self.assertGreater(n, 10)
        self.assertAlmostEqual(abs(tc.ACROSS[light.argmin()] - 0.3), 0, delta=0.03)
        self.assertGreater(dark[light.argmin()], 0.9)
        self.assertEqual(dark[np.abs(tc.ACROSS + 0.3).argmin()], 0)


if __name__ == "__main__":
    unittest.main()
