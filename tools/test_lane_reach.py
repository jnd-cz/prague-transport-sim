# SPDX-License-Identifier: AGPL-3.0-or-later
"""The turns the cars can reach from their lanes (tools/lane_reach.py, #1508), on a made-up approach:
python -P -E tools/test_lane_reach.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lane_reach as r  # noqa: E402

EAST, NORTH = [100, 0], [0, 100]


def files(lanes, paths, length=100.0):
    """The two files of an approach: lanes [(edge, i, off, w)] all one way, 100 m; paths [(a, b, heading out, heading in)]."""
    L = {k: [] for k in ("edge", "dir", "i", "kind", "off", "w", "from", "to")}
    for e, i, off, w in lanes:
        for k, v in zip(L, (e, 1, i, 0, off, w, 0, length * 100)):
            L[k].append(v)
    c = [x for _, _, h, q in paths for x in (*h, -q[0], -q[1], 1)]
    n = 1 + max(e for e, *_ in lanes)
    return ({"kinds": ["drive", "bus"], "lanes": L, "connectors": {"a": [p[0] for p in paths], "b": [p[1] for p in paths], "c": c}, "joins": {"a": [], "b": []}},
            {"edges": {"length": [length * 1000] * n}})


def sets(f, R):
    lanes, per = r.driven(f)
    out, into, ways = r.turns(f, lanes)
    D = r.dead(out, per, into)
    return D, r.by_change(f, R, D, out, per, into), r.never(out, ways, f["lanes"])


# the street (edge 1) after edge 0: its left lane turns left into edge 3, its right one goes straight on into edge 2
def approach(off=-160, w=320, both=False):
    lanes = [(0, 0, 0, 300), (1, 0, off, w), (1, 1, 160, 320), (2, 0, 0, 300), (3, 0, 0, 300)]
    paths = [(0, 2, EAST, EAST), (1, 4, EAST, NORTH), (2, 3, EAST, EAST)] + ([(0, 1, EAST, EAST)] if both else [])
    return files(lanes, paths)


LEFT = ((1, 1), (3, 1))


class Reach(unittest.TestCase):
    def test_a_turn_from_a_lane_nothing_leads_into_is_dead_and_reached_by_changing(self):
        D, change, _ = sets(*approach())
        self.assertEqual(D, {LEFT})
        self.assertEqual(change, {LEFT})

    def test_a_lane_that_is_fed_has_no_dead_turn(self):
        self.assertEqual(sets(*approach(both=True))[0], set())

    def test_an_island_between_the_lanes_lets_no_car_over(self):
        D, change, _ = sets(*approach(off=-260))  # (1 m between the strips)
        self.assertEqual((D, change), ({LEFT}, set()))

    def test_a_lane_that_begins_just_before_the_line_is_too_short_to_go_over_to(self):
        there = [None] * 9 + [-160, -160]
        self.assertEqual(sets(*approach(off=there))[1], set())
        self.assertEqual(sets(*approach(off=[None] * 5 + [-160] * 6))[1], {LEFT})

    def test_a_square_turn_beside_the_way_straight_on_is_never_drawn(self):
        f, R = files([(0, 0, 0, 300), (1, 0, 0, 300), (2, 0, 0, 300)], [(0, 1, EAST, EAST), (0, 2, EAST, NORTH)])
        self.assertEqual(sets(f, R)[2], {((0, 1), (2, 1))})
        # (a bend of 60 degrees: 0.5 against 1, chance makes up for it)
        f, R = files([(0, 0, 0, 300), (1, 0, 0, 300), (2, 0, 0, 300)], [(0, 1, EAST, EAST), (0, 2, EAST, [50, 87])])
        self.assertEqual(sets(f, R)[2], set())


if __name__ == "__main__":
    unittest.main()
