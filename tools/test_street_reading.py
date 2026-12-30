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


class Photo:
    """A photo that is black left of the street's line and grey right of it."""
    def at(self, x, y):
        return np.repeat(np.where(x < 0, 10.0, 150.0)[..., None], 3, axis=2)


def quiet(*_):
    pass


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

    def test_a_stretch_is_added_behind_the_plan_s_pictures(self):
        edges = {1: (0, 1, straight(0, 0, 0, 120)), 2: (1, 2, straight(0, 120, 80, 120)), 3: (2, 3, straight(80, 120, 170, 120)), 4: (4, 2, straight(80, 20, 80, 120))}
        doc = {"pictures": [{"n": 7, "length": 50.0, "line": straight(0, 0, 0, 50).tolist()}]}
        got = S.added(doc, edges, [[2, 5, 55], [2, 55, 5], [1, 10, 40], [4, 95, 45]], log=quiet)["pictures"]
        self.assertEqual([(p["n"], p["length"]) for p in got], [(7, 50.0), (8, 50.0), (9, 50.0)])   # (the same one from its other end and a planned one: not twice)
        self.assertEqual((got[1]["line"][0], got[1]["line"][-1]), ([5.0, 120.0], [55.0, 120.0]))
        self.assertEqual((got[2]["line"][0], got[2]["line"][-1]), ([80.0, 115.0], [80.0, 65.0]))      # (away from the junction, against its edge)
        self.assertEqual(len(doc["pictures"]), 1)

    def test_a_picture_of_the_street_it_crosses_does_not_count(self):
        edges = {1: (0, 1, straight(0, 0, 0, 100))}
        doc = {"pictures": [{"n": 1, "length": 50.0, "line": straight(-25, 0, 25, 0).tolist()}, {"n": 2, "length": 40.0, "line": straight(6, 100, 6, 60).tolist()}]}
        got = S.added(doc, edges, [[1, 2, 52], [1, 95, 65]], log=quiet)["pictures"]
        self.assertEqual([(p["n"], p["line"][0], p["length"]) for p in got[2:]], [(3, [0.0, 2.0], 50.0)])

    def test_a_short_edge_goes_on_straight_and_only_what_is_not_shown_is_taken(self):
        edges = {1: (0, 1, straight(0, 0, 0, 20)), 2: (2, 1, straight(0, 90, 0, 20)), 3: (1, 3, straight(0, 20, 50, 20))}
        got = S.added({"pictures": [{"n": 1, "length": 20.0, "line": straight(0, 40, 0, 60).tolist()}]}, edges, [[1, 4, 54]], log=quiet)["pictures"]
        self.assertEqual(got[1]["line"][0], [0.0, 4.0])
        self.assertAlmostEqual(got[1]["line"][-1][1], 39.0, delta=2.0)
        self.assertEqual({p[0] for p in got[1]["line"]}, {0.0})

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

    def test_a_row_no_street_has_is_named(self):
        lane = lambda a, b: ["drive", 1, a, b, "paint", "asphalt"]   # noqa: E731
        row = self.good["rows"][0]
        for rows in ([[12.0, [lane(-18 + 4 * i, -14 + 4 * i) for i in range(9)]]], [[12.0, [lane(-30.0, 30.0)]]], [[500.0, row[1]]], [row, [12.0, [lane(0, 3.5)]]]):
            self.assertTrue(self.wrong(rows=rows), rows)
        self.assertEqual(self.wrong(rows=[row, [14.0, row[1]]]), [])

    def test_a_picture_not_in_the_plan_and_a_second_answer_stop_the_gathering(self):
        doc = {"flight": "leafoff", "pictures": [{"n": 1, "length": 48.0, "line": [[0, 0], [0, 48]], "id": "0,24"}]}
        for files, said in (([[self.good], [{**self.good, "n": 99}]], "not in the plan: A: .99."), ([[self.good], [{**self.good, "quality": "shade"}]], "two readings of picture 1"),
                            ([[self.good], [self.good]], None)):
            with tempfile.TemporaryDirectory() as d:
                os.makedirs(os.path.join(d, "read"))
                for i, recs in enumerate(files):
                    with open(os.path.join(d, "read", f"A-{i:03d}.json"), "w", encoding="utf-8") as f:
                        json.dump({"reader": "A", "read": recs}, f)
                go = lambda: S.gather(doc, ["A"], d, os.path.join(d, "raw", "r.json.gz"), log=quiet, photo=Photo())   # noqa: B023, E731
                if said:
                    self.assertRaisesRegex(SystemExit, said, go)
                else:
                    go()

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
            S.gather(doc, ["A", "B"], d, path, log=quiet, photo=Photo())
            with gzip.open(path, "rt", encoding="utf-8") as f:
                got = json.load(f)["pictures"]
        self.assertEqual([(p["id"], p["readers"], len(p["rows"])) for p in got], [("0,24", 2, len(got[0]["rows"]))])
        self.assertIn("ŠKOLA", [m[0][1] for m in got[0]["marks"]])

    def test_a_row_says_how_much_of_its_road_lies_in_the_shade(self):
        pic = {"n": 1, "line": [[0, 0], [0, 48]]}
        road = lambda a, b: [["parking", 0, a - 2, a, "cars", "asphalt"], ["drive", 1, a, b, "paint", "asphalt"]]   # noqa: E731
        self.assertEqual([S.dark(Photo(), pic, 24.0, road(*x)) for x in ((0.1, 3.1), (-6.0, 0.0), (-3.0, 3.0))], [0.0, 1.0, 0.5])
        self.assertEqual(S.dark(Photo(), pic, 24.0, [["tram", 0, -3, 0, "rails", "setts"]]), 0.0)

    def test_a_reading_that_is_not_well_formed_is_refused_and_counted(self):
        bad = {**self.good, "rows": [[12.0, [["drive", 1, 3.0, 0.0, "paint", "asphalt"]]]]}
        said = []
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "read"))
            for r, rec in (("A", bad), ("B", self.good)):
                with open(os.path.join(d, "read", f"{r}-001.json"), "w", encoding="utf-8") as f:
                    json.dump({"reader": r, "read": [rec]}, f)
            path = os.path.join(d, "raw", "readings.json.gz")
            S.gather({"flight": "leafoff", "pictures": [{"n": 1, "length": 48.0, "line": [[0, 0], [0, 48]], "id": "0,24"}]}, ["A", "B"], d, path, log=said.append, photo=Photo())
            with gzip.open(path, "rt", encoding="utf-8") as f:
                got = json.load(f)["pictures"]
        self.assertEqual((got[0]["readers"], got[0]["rows"][0][1]), (1, self.good["rows"][0][1]))
        self.assertIn("1 readings refused, not well formed", said[0])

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


class Judge(unittest.TestCase):
    """The judge's sample and the readers' files: another machine can draw, score and gather again."""

    def test_the_draw_is_the_seed_s_and_leaves_the_temporary_pictures(self):
        doc = {"pictures": [{"n": n} for n in range(1, 401)]}
        got = S.drawn(doc, 30, 1223, {5, 6, 7})
        self.assertEqual((got, len(set(got)), set(got) & {5, 6, 7}), (S.drawn(doc, 30, 1223, {5, 6, 7}), 30, set()))
        self.assertNotEqual(got, S.drawn(doc, 30, 1224, {5, 6, 7}))

    def test_pictures_added_later_do_not_change_an_earlier_draw(self):
        doc = {"pictures": [{"n": n} for n in range(1, 401)]}
        more = {"pictures": doc["pictures"] + [{"n": n} for n in range(500, 700)]}
        self.assertEqual(S.drawn(more, 30, 1223, {5}, last=400), S.drawn(doc, 30, 1223, {5}))

    @unittest.skipUnless(os.path.exists(S.READERS), "no raw/street-reading/readers.json.gz")
    def test_the_judge_s_pictures_are_the_ones_the_kept_draw_gives(self):
        with tempfile.TemporaryDirectory() as d:
            S.unpack(d, log=quiet)
            got = []
            for name in ("plan.json", "judge.json", "draw.json"):
                with open(os.path.join(d, name), encoding="utf-8") as f:
                    got.append(json.load(f))
            doc, judge, draw = got
            self.assertEqual(S.drawn(doc, draw["n"], draw["seed"], S.temporary(d, draw["temporary"]), draw["last"]), judge)
            self.assertEqual(sorted(S.reader("J", d)), judge)       # (all of them read, and no other)

    def test_a_reader_is_scored_by_the_build_s_own_rule(self):
        doc = {"pictures": [{"n": 1, "length": 48.0}]}
        two = {**Reading.good, "rows": [[12.5, [["drive", 1, -3.0, 0.1, "paint", "asphalt"], ["parking", 0, 0.1, 2.0, "cars", "asphalt"]]]]}
        self.assertEqual(S.lane_reading.faults_of(S.between_readers(doc, {1: Reading.good}, {1: Reading.good})[0][3]), [])
        self.assertEqual(S.lane_reading.faults_of(S.between_readers(doc, {1: Reading.good}, {1: two})[0][3]), ["cycle lane", "parking extra"])

    def test_the_readers_files_go_there_and_back(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            os.makedirs(os.path.join(a, "read"))
            files = {"plan.json": {"pictures": []}, "judge.json": [1, 2], os.path.join("read", "J-451.json"): {"read": [Reading.good]}}
            for name, doc in files.items():
                with open(os.path.join(a, name), "w", encoding="utf-8") as f:
                    json.dump(doc, f)
            path = os.path.join(a, "raw", "readers.json.gz")
            S.pack(a, path, log=quiet)
            S.unpack(b, path, log=quiet)
            S.unpack(b, path, log=quiet)                            # (again: the same files are left)
            for name, doc in files.items():
                with open(os.path.join(b, name), encoding="utf-8") as f:
                    self.assertEqual(json.load(f), doc)
            with open(os.path.join(b, "judge.json"), "w", encoding="utf-8") as f:
                f.write("[3]")
            with self.assertRaises(SystemExit):                     # (another judge's list is not written over)
                S.unpack(b, path, log=quiet)


if __name__ == "__main__":
    unittest.main()
