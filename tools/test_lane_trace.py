# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lanes between the survey's kerb and the traced paint (tools/lane_trace.py, #1681): python -P -E tools/test_lane_trace.py

A made street runs north along x = 0: asphalt 5 m either side of it, painted lines where a test puts them, and a reader
who gave their places some decimetres off."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import lane_ribbons as lr  # noqa: E402
import lane_trace as lt  # noqa: E402

LEN = 40.0


class Photo:
    """Grey asphalt with white lines 0.15 m wide: [(x at y 0, x at y LEN, painted m, gap m)]."""

    def __init__(self, lines):
        self.lines = lines

    def at(self, px, py):
        v = np.full(px.shape, 90.0)
        for a, b, on, off in self.lines:
            there = np.abs(px - (a + (b - a) * py / LEN)) < 0.075
            v[there & (np.mod(py, on + off) < on)] = 220.0
        return np.repeat(v[..., None], 3, axis=2)


def picture(rows, lines=(), marks=()):
    return {"id": "0,20", "quality": "clear", "line": [[0.0, v] for v in np.arange(0, LEN + 1, 2.0)], "rows": [[y, strips] for y, strips in rows],
            "lines": [[*ln, 1] for ln in lines], "marks": [[m, 1] for m in marks]}


def two(middle=0.0, left=-4.7, right=4.7):
    return [["drive", -1, left, middle, "kerb", "asphalt"], ["drive", 1, middle, right, "paint", "asphalt"]]


def road(ring=((-5, -30), (5, -30), (5, 70), (-5, 70))):
    return lr.Survey([{"c": "road", "l": 0, "r": [list(p) for p in ring]}])


def made(pic, photo, sv=None, **place):
    rec, where, seen = lt.build({"slug": "s", "name": "s", "pictures": ["0,20"], **place}, {"0,20": pic}, sv or road(), photo)
    return rec, where, seen


class Tracing(unittest.TestCase):
    def test_a_line_is_found_where_it_is_not_where_it_was_read(self):
        for on, off in ((40, 0), (3, 3)):    # (solid, and dashed: carried over its gaps)
            _, _, seen = made(picture([(10, two()), (30, two())], [["solid", "white", 0, 0.0, LEN, 0.0]]), Photo([(0.3, 0.3, on, off)]))
            self.assertGreater(seen[0]["seen"], lt.SEEN)
            self.assertAlmostEqual(seen[0]["off m"], 0.3, delta=0.06)

    def test_a_line_that_is_not_there_is_not_taken(self):
        rec, _, seen = made(picture([(10, two()), (30, two())], [["solid", "white", 0, 0.0, LEN, 0.0]]), Photo([]))
        self.assertLess(seen[0]["seen"], lt.SEEN)
        self.assertNotIn("paint", rec["lanes"][0]["sr"])

    def test_the_lanes_share_the_line_and_reach_the_kerb(self):
        rec, _, _ = made(picture([(10, two()), (30, two())], [["solid", "white", 0, 0.0, LEN, 0.0]]), Photo([(0.3, -0.3, 40, 0)]))
        a, b = rec["lanes"]
        np.testing.assert_allclose(a["right"], b["left"], atol=0.011)
        np.testing.assert_allclose(np.asarray(a["left"])[:, 0], -5, atol=0.05)    # (the reader had -4.7)
        np.testing.assert_allclose(np.asarray(b["right"])[:, 0], 5, atol=0.05)
        q = np.asarray(a["right"])
        np.testing.assert_allclose(q[:, 0], 0.3 - 0.6 * q[:, 1] / LEN, atol=0.08)

    def test_a_strip_the_picture_cuts_is_no_lane(self):
        rows = [["drive", -1, -18, -16.5, "cut", "asphalt"], *two()]
        rec, _, _ = made(picture([(10, rows), (30, rows)]), Photo([]))
        self.assertEqual(len(rec["lanes"]), 2)


class Shape(unittest.TestCase):
    def test_a_lane_goes_round_a_marked_island(self):
        pic = picture([(10, two()), (30, two())], marks=[["hatching", "", 15, 25, -0.1, 1.2, 0, 1]])
        rec, _, _ = made(pic, Photo([]))
        q = np.asarray(rec["lanes"][1]["left"])
        self.assertGreater(q[np.argmin(np.abs(q[:, 1] - 20)), 0], 1.1)
        self.assertLess(q[np.argmin(np.abs(q[:, 1] - 2)), 0], 0.1)
        self.assertLess(np.abs(np.diff(q[:, 0])).max(), lt.SPREAD * lt.BIN + 0.02)

    def test_an_island_leaves_a_lane_its_least_width(self):
        pic = picture([(10, two()), (30, two())], marks=[["island", "", 15, 25, -0.1, 2.4, 0, 1]])
        sv = road(((-5, -30), (4.0, -30), (4.0, 70), (-5, 70)))
        rec, _, _ = made(pic, Photo([]), sv)
        r = rec["lanes"][1]
        self.assertGreater((np.asarray(r["right"]) - np.asarray(r["left"]))[:, 0].min(), lt.BEGIN - 0.02)

    def test_lanes_end_each_at_its_place_on_a_stop_line_aslant(self):
        # (two lanes bending right, the line square to them: the left one's end lies farther on)
        bent = [[y, [["drive", 1, x, x + 3, "paint", "asphalt"], ["drive", 1, x + 3, x + 6, "paint", "asphalt"]]] for y, x in ((10, -3.0), (25, -3.0), (36, -1.5))]
        pic = {**picture([], marks=[["stop line", "", 30, 34, -2.0, 4.0, 1, 1]]), "rows": bent}
        sv = road(((-9, -30), (9, -30), (9, 70), (-9, 70)))
        rec, _, _ = made(pic, Photo([]), sv)
        left, right = (r["mid"][-1][1] for r in rec["lanes"])
        self.assertGreater(left, right + 1)
        self.assertTrue(30 <= right < left <= 34)

    def test_a_side_street_does_not_widen_the_lane(self):
        sv = road(((-5, -30), (5, -30), (5, 17), (6.8, 19), (6.8, 23), (5, 25), (5, 70), (-5, 70)))
        rec, _, _ = made(picture([(10, two()), (30, two())]), Photo([]), sv)
        q = np.asarray(rec["lanes"][1]["right"])
        self.assertLess(np.abs(np.diff(q[:, 0])).max(), lt.SPREAD * lt.BIN + 0.02)

    def test_a_lane_that_begins_opens_beside_the_others(self):
        three = [["drive", -1, -4.7, -1.6, "kerb", "asphalt"], ["drive", -1, -1.6, 1.4, "paint", "asphalt"], ["drive", 1, 1.4, 4.7, "paint", "asphalt"]]
        rec, _, _ = made(picture([(8, two(1.4)), (34, three)]), Photo([]))
        self.assertEqual(len(rec["lanes"]), 3)
        n = lr.judge({**rec, "paths": []}, road(), {"at": [0, 20], "half": 30})
        self.assertEqual((round(n["over a lane m"]), round(n["off road m"])), (0, 0))

    def test_a_picture_turned_twice_is_itself(self):
        pic = picture([(10, two(0.5)), (30, two(0.2))], [["solid", "white", 0, 0.5, 30, 0.2]], [["stop line", "", 35, 35.4, 0.2, 4.7, 1, 1]])
        got = lt.flipped(lt.flipped(pic))
        for f in ("rows", "lines", "marks"):
            self.assertEqual(repr(np.round(np.asarray([v for v in flat(got[f]) if not isinstance(v, str)], float), 6).tolist()),
                             repr(np.round(np.asarray([v for v in flat(pic[f]) if not isinstance(v, str)], float), 6).tolist()))

    def test_a_part_of_a_picture_keeps_what_lies_in_it(self):
        got = lt.named("0,20@20:40", {"0,20": picture([(10, two()), (30, two())])})
        self.assertEqual([r[0] for r in got["rows"]], [10.0])
        self.assertEqual(got["line"][0], [0.0, 20.0])


def flat(v):
    return [w for u in v for w in flat(u)] if isinstance(v, (list, tuple)) else [v]


class Turning(unittest.TestCase):
    def test_a_turn_keeps_off_the_corner(self):
        # (north up a street 5 m wide, then right into one 5 m wide; the kerb's corner at 5, 0 is sharp)
        import shapely
        ground = shapely.union_all([shapely.box(0, -40, 5, 5), shapely.box(0, 0, 40, 5)])
        rooms = lt.Room(ground, (-5, -45, 45, 10))
        before = np.stack([np.full(21, 2.5), np.arange(-20, -9.5, 0.5)], axis=1)
        after = np.stack([np.arange(10, 20.5, 0.5), np.full(21, 2.5)], axis=1)
        way, _ = lt.turn(before, after, rooms, rooms)
        self.assertGreater(lr.room(lr.swept(way), ground), 0.2)
        self.assertGreater(lr.radius(way), 5.0)
        for lane_end in (before[-1], after[0]):      # (it lies on both lanes where it leaves and joins them)
            self.assertLess(shapely.LineString(way).distance(shapely.Point(lane_end)), 0.05)

    def test_a_lane_ends_where_its_turn_begins(self):
        for way in (1, -1):
            q = [[0.0, float(v)] for v in range(11)]
            lane = {"dir": way, **{f: list(q) for f in ("mid", "left", "right", "sl", "sr", "on")}}
            lt.cut(lane, np.array([0.0, 6.0]), True)
            self.assertEqual([lane["mid"][0][1], lane["mid"][-1][1]], [0, 6] if way == 1 else [6, 10])


if __name__ == "__main__":
    unittest.main()
