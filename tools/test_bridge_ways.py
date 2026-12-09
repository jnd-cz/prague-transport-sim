# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ways on bridges on the tiles' models' decks (tools/bridge_ways.py, #1145): python -P -E tools/test_bridge_ways.py.
No data needed: a footbridge's deck, a railing over it, the ground under it."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge_ways as bw  # noqa: E402


def slab(x0, x1, y0, y1, z):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [a, b, c, a, c, d]


def wall(x0, x1, y, z0, z1):
    a, b, c, d = (x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)
    return [a, b, c, a, c, d]


def ground(z=200.0):
    return lambda xs, ys: np.full(len(np.atleast_1d(xs)), z)


class Models(unittest.TestCase):
    def test_the_deck_is_the_lowest_level_face_over_the_floor_and_a_side_is_none(self):
        # (a deck 206.5-207.0 m over ground at 200, a railing's top at 208.1, a pier's top at 201)
        m = bw.Models(slab(0, 30, -2, 2, 206.5) + slab(0, 30, -2, 2, 207.0) + slab(0, 30, 1.9, 2, 208.1) + slab(14, 16, -1, 1, 201.0)
                      + wall(0, 30, -2, 206.5, 207.0))
        self.assertEqual(m.deck_at(15, 0, 200.0, 201.5), 206.5)      # (the floor 1.5 m over the ground: the pier's top is not it)
        self.assertEqual(m.deck_at(15, 0, 207.0), 206.5)             # (from 3 m under the span)
        self.assertIsNone(m.deck_at(15, 0, 180.0))                   # (15 m or more over the span: not this way's)
        self.assertIsNone(m.deck_at(40, 0, 200.0))
        self.assertEqual(len(m.T), 4 * 2)                            # (the wall's faces are no deck's)


class Faces(unittest.TestCase):
    def test_every_level_face_over_the_floor_lowest_first(self):
        # (a footbridge at 190 m and a deck over it at 197 m, a pier's top at 185.5 under the floor, two faces 2 cm apart)
        m = bw.Models(slab(0, 30, -2, 2, 190.0) + slab(0, 30, -2, 2, 190.02) + slab(0, 30, -2, 2, 197.0) + slab(0, 30, -2, 2, 185.5))
        self.assertEqual([round(z, 2) for z in m.faces(15, 0, 186.0)], [190.0, 197.0])


class Chain(unittest.TestCase):
    def test_a_chain_s_points_on_the_model_where_it_carries_them(self):
        # (a footway from (-10, 0) to (40, 0), its ends on the ground at 200, the model's deck from x 0 to 30 at 206.5)
        m = bw.Models(slab(0, 30, -2, 2, 206.5))
        pts = bw.chain_points([[-10.0, 0.0], [40.0, 0.0]], (True, True), ground(), m)
        xs = [p[0] for p in pts]
        self.assertEqual((min(xs), max(xs)), (0.0, 30.0))
        self.assertTrue(all(len(p[2]) == 1 and abs(p[2][0] - 206.5) < 1e-6 for p in pts))
        self.assertEqual(len(pts), 16)                               # (every STEP m on the deck)

    def test_an_end_cut_off_mid_river_takes_the_others_height(self):
        # (the span decides which face is the deck: the far end cut off over the river at 180 m; an open end on the
        # ground at 200 m keeps the span at 200 and finds the deck at 206.5)
        m = bw.Models(slab(0, 30, -2, 2, 206.5))
        g = lambda xs, ys: np.where(np.asarray(xs) > 35, 180.0, 200.0)  # noqa: E731
        self.assertEqual(len(bw.chain_points([[-10.0, 0.0], [40.0, 0.0]], (True, False), g, m)), 16)


if __name__ == "__main__":
    unittest.main()
