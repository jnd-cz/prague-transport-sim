# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands under a roof on posts (tools/tile_canopies.py, #199): python -P -E tools/test_tile_canopies.py

On test_tile_passages.py's level ground at 200 m, with its track along y = 0 and the wire 5.5 m over the rails."""
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_canopies as tc  # noqa: E402
import zps_pieces as zp  # noqa: E402
from test_tile_objects import box  # noqa: E402
from test_tile_passages import area, inside, openings  # noqa: E402


class Stands(unittest.TestCase):
    """What stands under a roof 20 x 6 m, 1 m from the trams' space, its underside at 203.2."""
    PLAN = shapely.box(-10, 3, 10, 9)
    P = box(-10, 3, 10, 9, 197.5, 203.5)

    def stand(self, look=None, **pieces):
        o = openings(survey=zp.Pieces(roofs=[self.PLAN], **pieces), looks=look or ())
        return o.cut(self.P)

    def test_a_staircase_that_fills_its_roof_is_a_glass_box_open_at_one_end(self):
        out, parts, what = self.stand(stairs=[self.PLAN], walks=[shapely.box(10, 0, 20, 12)])
        self.assertEqual((len(out), what["kinds"], what["stands"]["box"], what["stands"]["posts"]), (0, ["roof"], 1, 0))
        glass = [q for q, k, _ in parts if k == tc.GLASS]
        self.assertEqual(len(glass), 1)
        self.assertAlmostEqual(area(glass[0]), (2 * 19.76 + 5.76) * (3.2 - tc.LOW), delta=0.3)
        self.assertLess(float(glass[0][:, 0].max()), 9.9)
        self.assertEqual(inside(glass[0], 9.7, 10, 4, 8, 200, 204), 0)       # (the end with a walk before it is open)

    def test_the_posts_stand_in_line_with_the_stairs_wall_and_not_at_the_tracks(self):
        stair = shapely.box(2, 5.5, 9, 8.5)
        out, parts, what = self.stand(stairs=[stair], edges=[shapely.LineString([(2, 5.5), (2, 8.5)])])
        self.assertEqual((what["stands"]["box"], what["stands"]["stairs"]), (0, 1))
        self.assertGreaterEqual(what["stands"]["posts"], 4)
        low = np.concatenate([q for q, k, _ in parts[1:]])
        self.assertGreater(float(low[:, 1].min()), 5.3)
        glass = next(q for q, k, _ in parts if k == tc.GLASS)
        self.assertEqual(inside(glass, 1.9, 2.3, 5.8, 8.2, 200, 204), 0)     # (open where the survey draws the edge alone)

    def test_surveyed_feet_carry_a_roof_and_a_look_colours_it(self):
        feet = [shapely.box(x, y, x + 0.3, y + 0.3) for x in (-8, -3, 3, 8) for y in (4, 7.5)]
        look = [{"at": [0, 6], "reach": 5, "roof": "#111111", "frame": "#222222", "wall": "#333333"}]
        o = openings(survey=zp.Pieces(pillars=feet), roofs=[self.PLAN], looks=look)
        out, parts, what = o.cut(self.P)
        self.assertEqual((what["stands"]["posts"], what["stands"]["surveyed"]), (8, 8))
        self.assertEqual([c for _, _, c in parts], ["#111111", "#222222"])
        # (a roof no source says anything under: one row down its middle)
        _, parts, what = openings(survey=zp.Pieces(), roofs=[self.PLAN]).cut(self.P)
        self.assertLess(float(np.abs(parts[1][0][:, 1] - 6).max()), 0.2)

    def test_a_tower_over_a_staircase_is_no_roof(self):
        o = openings(survey=zp.Pieces(roofs=[self.PLAN], stairs=[self.PLAN]))
        self.assertIsNone(o.cut(box(-10, 3, 10, 9, 197.5, 215.0))[2])


if __name__ == "__main__":
    unittest.main()
