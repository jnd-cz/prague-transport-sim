# SPDX-License-Identifier: AGPL-3.0-or-later
"""The streets read from the photo picture by picture (tools/street_reading.py, #556): the chains of road edges and their
pictures, a picture's frame, what a reading may say, two readers' marks paired, the file gathered.
python -P -E tools/test_street_reading.py. No data needed."""
import gzip
import json
import math
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_reading as S  # noqa: E402


def straight(x0, y0, x1, y1, n=11):
    return np.stack([np.linspace(x0, x1, n), np.linspace(y0, y1, n)], axis=1)


class Plan(unittest.TestCase):
    def test_edges_join_straight_on_whatever_way_they_are_drawn(self):
        edges = {1: (0, 1, straight(0, 0, 0, 100)), 2: (2, 1, straight(0, 180, 0, 100)), 3: (1, 3, straight(0, 100, 60, 100))}
        got = S.chains(edges)
        self.assertEqual([ids for ids, _ in got], [[1, 2], [3]])     # (the crossing street is a chain of its own)
        p = got[0][1]
        self.assertEqual(sorted((p[0][1], p[-1][1])), [0.0, 180.0])
        self.assertTrue((np.diff(p[:, 1]) < 0).all() or (np.diff(p[:, 1]) > 0).all())

    def test_a_street_is_cut_into_pictures_and_its_other_half_left_out(self):
        edges = {1: (0, 1, straight(0, 0, 0, 120)), 2: (2, 3, straight(-9, 118, -9, 2)), 3: (4, 5, straight(40, 0, 40, 60)), 4: (6, 7, straight(90, 0, 90, 5))}
        got = S.planned(edges)
        self.assertEqual([(p["n"], p["length"]) for p in got], [(1, 40.0), (2, 40.0), (3, 40.0), (4, 30.0), (5, 30.0)])
        self.assertEqual({p["line"][0][0] for p in got}, {0.0, 40.0})

    def test_a_frame_goes_on_past_its_ends_and_right_is_right(self):
        x, y = S.frame([[0, 0], [0, 25], [0, 50]], [10.0, 53.0], [3.0, -2.0])
        self.assertEqual((x.round(6).tolist(), y.round(6).tolist()), ([3.0, -2.0], [10.0, 53.0]))
        a = np.radians(np.linspace(0, 90, 46))     # (a bend to the left of 60 m: 3 m to the right is at 63)
        line = np.stack([60 * np.cos(a), 60 * np.sin(a)], axis=1)
        x, y = S.frame(line, 47.0, 3.0)
        self.assertAlmostEqual(math.hypot(x, y), 63.0, delta=0.05)

    def test_what_lies_beside_a_picture(self):
        got = S.inside([[0, 0], [0, 50]], [[5, 10], [20, 10], [0, 60], [-12, 49]])
        self.assertEqual(got.tolist(), [True, False, False, True])

    def test_the_rows_are_a_quarter_and_three_quarters_up(self):
        self.assertEqual(S.rows_of({"length": 48.0}), [12.0, 36.0])
        self.assertEqual(S.rows_of({"length": 12.0}), [6.0])


class Reading(unittest.TestCase):
    good = {"n": 1, "quality": "clear", "why": "", "note": "",
            "rows": [[12.0, [["drive", 1, -3.0, 0.0, "paint", "asphalt"], ["cycle", 1, 0.0, 1.5, "kerb", "asphalt"]]]],
            "lines": [["cycle dashed", "white", 0.0, 0.0, 48.0, 0.1, 1]],
            "marks": [["arrow", "left+through", 5.0, 9.0, -2.0, -1.0, 1, 1], ["zebra", "", 20.0, 24.0, -3.0, 1.5, 0, 1, 4.0], ["word", "ŠKOLA", 30, 32, -3, 0, 1, 0]]}

    def wrong(self, **new):
        return S.problems({**self.good, **new}, 48.0)

    def test_a_good_one(self):
        self.assertEqual(self.wrong(), [])
        self.assertEqual(self.wrong(quality="unreadable", rows=[]), [])

    def test_what_is_not_in_the_vocabulary_or_the_picture_is_named(self):
        self.assertEqual(len(self.wrong(rows=[])), 1)
        self.assertEqual(len(self.wrong(rows=[[12.0, [["lane", 1, 0, 3, "paint", "asphalt"]]]])), 1)
        self.assertEqual(len(self.wrong(rows=[[12.0, [["drive", 1, 0, 3, "paint", "asphalt"], ["drive", 1, 2, 5, "paint", "asphalt"]]]])), 1)
        self.assertEqual(len(self.wrong(lines=[["dashed", "white", 40.0, 0.0, 10.0, 0.0, 1], ["dashed", "white", 0, 0, 70, 0, 1]])), 2)
        self.assertEqual(len(self.wrong(marks=[["arrow", "up", 5, 9, -2, -1, 1, 1], ["zebra", "", 60, 64, 0, 3, 0, 1], ["sign", "", 1, 2, 0, 1, 0, 1]])), 3)

    def test_two_readers_marks_pair_by_place(self):
        a = [["zebra", "", 20, 24, -3, 3, 0, 1], ["bike", "lane", 10, 12, 1, 2, 1, 1]]
        b = [["zebra", "worn", 20.8, 25, -3, 4, 0, 1], ["bike", "lane", 14, 16, 1, 2, 1, 1]]
        pairs, one, two = S.paired(a, b)
        self.assertEqual(([p[1][1] for p in pairs], one, two), (["worn"], a[1:], b[1:]))

    def test_the_file_holds_each_reader_s_words_with_the_frame(self):
        doc = {"flight": "leafoff", "pictures": [{"n": 1, "length": 48.0, "line": [[0, 0], [0, 48]], "id": "0,24"}, {"n": 2, "length": 48.0, "line": [], "id": "9,9"}]}
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "read"))
            for r in "AB":
                with open(os.path.join(d, "read", f"{r}-001.json"), "w", encoding="utf-8") as f:
                    json.dump({"reader": r, "read": [self.good]}, f)
            path = os.path.join(d, "raw", "readings.json.gz")
            S.gather(doc, ["A", "B"], d, path, log=lambda *_: None)
            with gzip.open(path, "rt", encoding="utf-8") as f:
                got = json.load(f)["pictures"]
        self.assertEqual([(p["id"], p["readers"], len(p["rows"])) for p in got], [("0,24", 2, len(got[0]["rows"]))])
        self.assertIn("ŠKOLA", [m[0][1] for m in got[0]["marks"]])

    def test_a_row_stands_where_two_have_the_same_lanes(self):
        def read(*kinds):
            return {"quality": "clear", "rows": [[11, [[k, 1, 3.0 * i, 3.0 * i + 3, "paint", "asphalt"] for i, k in enumerate(kinds)]]], "marks": []}
        one, two, three = read("drive", "drive"), read("drive", "bus"), read("drive", "bus")
        self.assertEqual([len(x) for x in S.settled([one])], [1, 0, 0])
        self.assertEqual([len(x) for x in S.settled([one, two])], [0, 1, 0])                    # (the build does not see it)
        self.assertEqual(S.settled([one, two, three])[0], two["rows"])                          # (a third reader's word)
        self.assertEqual(S.settled([dict(one, quality="unreadable"), two])[0], two["rows"])
        self.assertEqual(len(S.settled([read("drive", "parking"), read("drive", "shoulder")])[0]), 1)

    def test_a_mark_one_reader_missed_is_kept(self):
        a = ["stop line", "", 20.0, 20.5, 0.0, 3.0, 1, 1]
        b = ["zebra", "", 30.0, 34.0, -3.0, 3.0, 0, 1, 4.0]
        reads = [{"quality": "clear", "rows": [], "marks": m} for m in ([a], [a[:7] + [0], b])]
        self.assertEqual([(m[0], n) for m, n in S.settled(reads)[2]], [("stop line", 2), ("zebra", 1)])


if __name__ == "__main__":
    unittest.main()
