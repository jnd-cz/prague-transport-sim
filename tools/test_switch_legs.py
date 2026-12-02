# SPDX-License-Identifier: AGPL-3.0-or-later
"""A switch's two tracks against each other (tools/bench/switch_legs.py, #971): python -P -E tools/test_switch_legs.py"""
import math
import os
import sys
import unittest

from shapely.geometry import LineString

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import switch_legs as S  # noqa: E402

# the stem (0) west to east to the switch at x 100; the through track (1) on to x 200; the leg (2) leaving it on a
# curve of 50 m radius: 0.36 m beside the through track 6 m on, 0.49 m at 7 m
ARC = [(100 + 50 * math.sin(a / 50), 50 - 50 * math.cos(a / 50)) for a in range(0, 61)]
LINES = [LineString([(0, 0), (100, 0)]), LineString([(100, 0), (200, 0)]), LineString(ARC)]
PASSES = [0, 1, 1, 0, 0, 1, 2, 0]


def flat(n, mm):
    return [mm] * n


class Legs(unittest.TestCase):
    def test_an_edges_height_between_its_samples(self):
        self.assertAlmostEqual(S.z_at([100000, 100200, 100400], 2.0, 1.0), 100.1)
        self.assertAlmostEqual(S.z_at([100000, 100200, 100400], 2.0, 9.0), 100.4, places=5)   # (past the last sample: the last)
        self.assertIsNone(S.z_at([100000, None, 100400], 2.0, 1.0))
        self.assertIsNone(S.z_at([], 2.0, 1.0))

    def test_the_pairs_are_the_edges_one_end_passes_onto(self):
        self.assertEqual(S.pairs(PASSES), [((1, 0), (2, 0))])
        # reached from a second stem too they are one pair still, and the two stems are a pair of their own: they
        # come together as the legs part
        self.assertEqual(S.pairs(PASSES + [3, 1, 1, 0, 3, 1, 2, 0]), [((0, 1), (3, 1)), ((1, 0), (2, 0))])

    def test_the_legs_are_compared_while_they_run_together(self):
        # the leg climbs 1 % from the switch, the through track is level: 6 cm apart at 6 m, where they part
        zs = [flat(51, 100000), flat(51, 100000), [100000 + 20 * k for k in range(32)]]
        (d, e1, e2, far, xy), = S.legs(LINES, zs, 2.0, PASSES)
        self.assertEqual((e1, e2, far, xy), (1, 2, 6.0, (100.0, 0.0)))
        self.assertAlmostEqual(d, 0.06, places=3)
        # one height on both: nothing apart
        self.assertEqual(S.legs(LINES, [flat(51, 100000)] * 3, 2.0, PASSES)[0][0], 0.0)

    def test_tracks_that_part_at_once_are_no_pair(self):
        lines = LINES[:2] + [LineString([(100, 0), (100, 60)])]
        self.assertEqual(S.legs(lines, [flat(51, 100000)] * 3, 2.0, PASSES), [])


if __name__ == "__main__":
    unittest.main()
