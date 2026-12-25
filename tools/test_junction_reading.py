# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_reading.py: the pictures' frames and groups, what a record may say, two readers' fields, the files (#1505).

    python -P -E tools/test_junction_reading.py          # no data needed
"""
import copy
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junction_reading as jr  # noqa: E402

LEG = {"n": 3, "id": "0,0", "centre": [0, 0], "plain": ["0003.jpg"], "build": ["0003.build-1.jpg"],
       "arms": {"A": {"half": 6, "o": [0, 10], "in": [0, -1]}, "B": {"half": 6, "o": [10, 0], "in": [-1, 0]}, "C": {"half": 6, "o": [0, -10], "in": [0, 1]}},
       "paths": [[1, "A", 1, "B", 1], [2, "A", 1, "C", 1]], "k": [70, 71]}


def arm(arrow="none"):
    return {"q": "clear", "strips": [["drive", "out", -3.5, 0, "paint", ""], ["drive", "in", 0, 3.5, "paint", arrow]],
            "stop": [[0, 3.5, 4]], "zebra": [], "signal": 0, "note": ""}


RECORD = {"n": 3, "quality": "clear", "why": "", "arms": {"A": arm("left+through"), "B": arm(), "C": arm()}, "islands": [[-1, -1, 1, 1, "refuge"]],
          "moves": [["A", 1, "B", 1, "arrow"], ["A", 1, "C", 1, "arrow"], ["C", 1, "A", 1, "shape"], ["C", 1, "B", 1, "shape"]],
          "never": [["B", "A", "line"]], "paths": {"1": [], "2": [["island", 0, 0]]}, "missing": [["C", 1, "B"]], "note": ""}


def changed(**kw):
    r = copy.deepcopy(RECORD)
    for k, v in kw.items():
        r[k] = v
    return r


class Records(unittest.TestCase):
    def test_a_good_one(self):
        self.assertEqual(jr.problems(RECORD, LEG), [])

    def refused(self, r, word):
        got = jr.problems(r, LEG)
        self.assertTrue(any(word in x for x in got), got)

    def test_names_and_numbers_of_the_legend(self):
        self.refused(changed(arms={k: RECORD["arms"][k] for k in "AB"}), "arms ['A', 'B']")
        self.refused(changed(paths={"1": []}), "paths missing ['2']")
        self.refused(changed(paths={"1": [], "2": [], "9": []}), "not in the pictures ['9']")
        self.refused(changed(moves=[["A", 2, "B", 1, "arrow"]], missing=[]), "has 1 lanes in")
        self.refused(changed(moves=[["A", 1, "B", 2, "arrow"]], missing=[]), "has 1 lanes out")

    def test_a_lane_no_car_fits(self):
        for a, b in ((0, 1.5), (0, 7.5)):
            r = changed()
            r["arms"]["B"]["strips"] = [["drive", "in", a, b, "guess", "?"]]
            self.refused(r, "a lane of")

    def test_gaps_and_the_rulers_end(self):
        r = changed()
        r["arms"]["B"]["strips"][1][2] = 0.6
        self.refused(r, "does not begin")
        r = changed()
        r["arms"]["B"]["strips"].append(["parking", "-", 3.5, 11, "cars", ""])
        self.refused(r, "past the ruler")

    def test_what_says_two_things(self):
        self.refused(changed(never=[["A", "B", "line"]]), "a move drives it")
        self.refused(changed(missing=[["B", 1, "A"]]), "no such move")

    def test_a_path_not_judged(self):
        r = changed(paths={"1": "?", "2": []})
        self.assertEqual(jr.problems(r, LEG), [])
        self.assertEqual(list(jr.fields(r, LEG)["path right"]), ["2"])

    def test_words(self):
        r = changed()
        r["arms"]["A"]["strips"][1][5] = "straight"
        self.refused(r, "arrow")
        self.refused(changed(paths={"1": [["bad", 0, 0]], "2": []}), "path 1")


class Fields(unittest.TestCase):
    def test_the_drivers_left_first(self):
        a = {"strips": [["drive", "out", -7, -3.5, "", ""], ["drive", "out", -3.5, 0, "", ""], ["bus", "in", 0, 3, "", "none"]]}
        self.assertEqual([s[2] for s in jr.lanes_read(a, "out")], [-3.5, -7])
        self.assertEqual([s[0] for s in jr.lanes_read(a, "in")], ["bus"])

    def test_turns(self):
        # (from the north: a car coming in drives south, the east is on its left)
        self.assertEqual([jr.turn_kind(LEG, "A", "B"), jr.turn_kind(LEG, "A", "C"), jr.turn_kind(LEG, "C", "B")], ["left", "through", "right"])

    def test_agreement(self):
        other = changed(paths={"1": [], "2": []})
        other["arms"]["A"]["strips"][1][5] = "?"
        T, off = jr.agree({3: RECORD}, {3: other}, {3: LEG}, log=lambda *_: None)
        self.assertEqual((T["arrows"]["same"], T["arrows"]["n"]), (3, 3))    # (what one could not see is no difference)
        self.assertEqual((T["path right"]["same"], T["path right"]["n"], T["path right"]["both"]), (1, 2, 1))
        self.assertEqual(off["path through an obstacle"], [(3, "2", True, False)])
        self.assertFalse(jr.fields(RECORD, LEG)["left turn's own lane"]["AB"])

    def test_against_the_survey(self):
        got = jr.against({3: RECORD}, {3: LEG}, {"70": {"side over a sidewalk": [1, 2]}, "71": {"middle over an island or green": [0, 0]}}, log=lambda *_: None)
        self.assertEqual(got["an obstacle"]["n"], {"both": 1, "the check": 1})
        self.assertEqual(got["an obstacle"]["only"]["the check"], [[3, "1", ("side over a sidewalk", 1, 2)]])


class Seams(unittest.TestCase):
    def test_where_a_lane_crosses_the_ruler(self):
        o, way, right = np.array([10.0, 0.0]), np.array([0.0, 1.0]), np.array([1.0, 0.0])
        self.assertAlmostEqual(jr.crossing(np.array([[12.0, -5.0], [14.0, 5.0]]), o, way, right), 3.0)
        self.assertAlmostEqual(jr.crossing(np.array([[12.0, -9.0], [11.5, -2.0]]), o, way, right), 1.5)    # (it ends short of it)

    def test_the_same_lanes(self):
        self.assertIsNone(jr.meets([1.0, 4.5], [4.2, 1.5]))
        self.assertEqual(jr.meets([1.0], [1.0, 4.0]), "count")
        self.assertEqual(jr.meets([1.0, 4.0], [1.0, 5.0]), "place")


class Lefts(unittest.TestCase):
    def test_a_row_an_arm_cars_come_in_by(self):
        doc = {"junctions": [{"id": "0,0", "frames": LEG["arms"], **{k: RECORD[k] for k in ("arms", "moves")}}]}
        text, n = jr.lefts(doc, {"junctions": [{"id": "0,0", "lines": ["9", "22"]}]}, log=lambda *_: None)
        rows = [r.split("\t") for r in text.splitlines()]
        self.assertEqual(len(rows) - 1, n["arms cars come in by"])
        a = dict(zip(rows[0], rows[1]))
        self.assertEqual((a["arm"], a["lines"], a["left to"], a["left's own lane"]), ("A", "9,22", "B", "0"))    # (one lane for all its ways)


class Pictures(unittest.TestCase):
    def test_a_large_junction_is_cut_into_parts(self):
        scale, parts = jr.boxes((-20, -20, 20, 20))
        self.assertEqual((scale, parts), (jr.SCALE, []))
        scale, parts = jr.boxes((-80, -30, 80, 30))
        self.assertLess(scale, jr.FINE)
        self.assertEqual(len(parts), 3)
        self.assertEqual((parts[0][0], parts[-1][2]), (-80, 80))
        self.assertTrue(all(b[0] < a[2] for a, b in zip(parts, parts[1:])))

    def test_the_arms_in_rows(self):
        self.assertEqual(jr.rows_of([500, 500, 500, 700, 900], 1560), [[0, 1, 2], [3], [4]])
        self.assertEqual(jr.rows_of([2000, 10], 1560), [[0], [1]])

    def test_the_paths_groups(self):
        paths = [{"from": a, "no": i} for i, a in enumerate("A" * 4 + "B" * 5 + "C" * 13)]
        self.assertEqual([len(g) for g in jr.groups_of(paths)], [9, 10, 3])

    def test_a_place_and_its_pixel(self):
        class Photo:
            def at(self, x, y):
                return np.repeat(np.where(y > 100, 200.0, 20.0)[..., None], 3, axis=2)
        v = jr.View(Photo(), (50, 100), (-10, -10, 10, 10), 10)
        self.assertEqual(v.px((50, 100))[0].tolist(), [jr.RULER + 100, jr.RULER + 100])
        self.assertGreater(v.a[0].mean(), v.a[-1].mean())   # (the north is up)


class Files(unittest.TestCase):
    def test_gathered_packed_and_back(self):
        quiet = lambda *_: None  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            jr.save(os.path.join(d, "plan.json"), {"lanes": "x", "junctions": [{"n": 3, "id": "0,0", "node": 5}, {"n": 4, "id": "9,9", "node": 6}]})
            jr.save(os.path.join(d, "0003.json"), LEG)
            jr.save(os.path.join(d, "0004.json"), {**LEG, "n": 4})
            jr.save(os.path.join(d, "read", "A-001.json"), {"reader": "A", "junctions": [RECORD, changed(n=4, paths={})]})
            raw = os.path.join(d, "raw", "readings.json.gz")
            doc = jr.gather(["A"], d, raw, quiet)
            self.assertEqual([j["node"] for j in doc["junctions"]], [5])       # (the refused record is left out)
            self.assertEqual(doc["junctions"][0]["paths"], {"71": [["island", 0, 0]]})   # (by the lanes' file's number)
            packed = os.path.join(d, "raw", "readers.json.gz")
            jr.pack(d, packed, quiet)
            first = open(packed, "rb").read()
            back = os.path.join(d, "back")
            jr.unpack(back, packed, quiet)
            jr.pack(back, packed, quiet)
            self.assertEqual(open(packed, "rb").read(), first)
            with open(os.path.join(back, "read", "A-001.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["junctions"][0], RECORD)

    def test_an_arm_under_road_works_is_marked_in_the_build_s_file(self):
        quiet = lambda *_: None  # noqa: E731
        why = "Road works at A: yellow lines put both ways on one carriageway"
        with tempfile.TemporaryDirectory() as d:
            jr.save(os.path.join(d, "plan.json"), {"lanes": "x", "junctions": [{"n": 3, "id": "0,0", "node": 5}]})
            jr.save(os.path.join(d, "0003.json"), LEG)
            jr.save(os.path.join(d, "read", "A-001.json"), {"reader": "A", "junctions": [changed(why=why)]})
            j = jr.gather(["A"], d, os.path.join(d, "raw", "readings.json.gz"), quiet)["junctions"][0]
        self.assertEqual((j["why"], sorted(k for k, a in j["arms"].items() if a.get("works"))), (why, ["A"]))

    def test_an_arm_marked_by_hand_is_under_works(self):
        quiet = lambda *_: None  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            jr.save(os.path.join(d, "plan.json"), {"lanes": "x", "junctions": [{"n": 3, "id": "0,0", "node": 5}]})
            jr.save(os.path.join(d, "0003.json"), LEG)
            jr.save(os.path.join(d, "read", "A-001.json"), {"reader": "A", "junctions": [RECORD]})
            jr.save(os.path.join(d, "works.json"), {"3": {"A": "part", "B": "lasting"}})
            raw = os.path.join(d, "raw", "r.json.gz")
            j = jr.gather(["A"], d, raw, quiet)["junctions"][0]
            jr.pack(d, raw, quiet)
            jr.unpack(os.path.join(d, "back"), raw, quiet)
            self.assertTrue(os.path.exists(os.path.join(d, "back", "works.json")))
        self.assertEqual([k for k, a in j["arms"].items() if a.get("works")], ["A"])

    def test_a_strip_a_lane_wide_beside_a_lane_in_is_listed(self):
        def listed(*strips, **more):
            return jr.shut_perhaps({"junctions": [{"id": "0,0", "arms": {"A": {"strips": [list(s) for s in strips], **more}}}]})
        lane, bay = ("drive", "in", 0.0, 3.2, "paint", ""), ("shoulder", "-", 3.2, 6.8, "guess", "")
        self.assertEqual(listed(lane, bay), [("0,0", "A", 3.6)])
        self.assertEqual(listed(("shoulder", "-", -3.0, 0.0, "guess", ""), lane), [("0,0", "A", 3.0)])
        self.assertEqual(listed(lane, bay, works=1), [])
        self.assertEqual(listed(lane, (*bay[:4], "paint", "")), [])                                # (hatching, a stop's box)
        self.assertEqual(listed(lane, ("shoulder", "-", 3.2, 5.0, "guess", "")), [])
        self.assertEqual(listed(("drive", "out", 0.0, 3.2, "paint", ""), bay), [])

    def test_the_arms_a_record_has_under_works(self):
        arms = set(RECORD["arms"])
        note = lambda text: changed(arms={**RECORD["arms"], "A": {**RECORD["arms"]["A"], "note": text}})  # noqa: E731
        for r, want in ((RECORD, set()),
                        (changed(why="road works beside A, B half in shade"), {"A"}),
                        (changed(why="temporary yellow paint and signs"), arms),               # (none named: all)
                        (changed(note="path 1 runs over the works"), set()),
                        (changed(note="temporary orange markings at the time of the photo"), arms),
                        (note("the left lane's arrow is crossed out in yellow"), {"A"}),
                        (note("yellow zigzag of a stop; an orange car waits; a yellow keep-clear box"), set()),
                        (note("yellow lines of works in the summer flight"), set()),           # (the lanes are the April flight's)
                        (note("yellow works arrows of the summer flight are gone in the newer one"), set()),
                        (note("the lanes are the summer flight's, works stand there in the leaf-off one"), {"A"}),
                        (changed(why="road works at A", works=["B"]), {"B"}),                  # (the field goes before the words)
                        (changed(why="road works at A", works=[]), set())):
            self.assertEqual(jr.under_works(r), want, (r["why"], r["note"], r["arms"]["A"]["note"]))
        self.assertTrue(jr.problems(changed(works=["Z"]), LEG))

    def test_what_its_reader_takes_back_is_not_built_from(self):
        a, b = RECORD["moves"][0][0], RECORD["moves"][0][2]
        self.assertTrue(jr.problems(changed(withdrawn=["Z"]), LEG))
        self.assertTrue(jr.problems(changed(withdrawn=[f"{a}-{b}-{a}"]), LEG))
        way = changed(withdrawn=[f"{a}-{b}"])
        self.assertEqual(jr.problems(way, LEG), [])
        self.assertFalse([m for m in jr.stood_by(way)["moves"] if (m[0], m[2]) == (a, b)])
        self.assertEqual(jr.stood_by(way)["arms"], RECORD["arms"])
        arm = jr.stood_by(changed(withdrawn=[a]))
        self.assertEqual(arm["arms"][a]["q"], "unreadable")
        self.assertFalse([m for m in arm["moves"] + arm["never"] if a in m])
        self.assertEqual(jr.stood_by(RECORD), RECORD)

    def test_a_second_look_at_an_arm(self):
        def look(first, second, says, never=("A", "C", "arrow")):
            r = changed(arms={**RECORD["arms"], "A": arm(first)}, moves=RECORD["moves"][:1], never=[list(never)], missing=[],
                        again={"A": {"arrows": [second], "ways": {"C": says}, "note": ""}})
            self.assertEqual(jr.problems(r, LEG), [])
            got = jr.looked_again(r)
            self.assertEqual(r["arms"]["A"], arm(first))       # (the first reading stays as it is)
            return got["arms"]["A"]["strips"][1][5], got["never"], got.get("borne")
        self.assertEqual(look("?", "left", ["closed", "arrow"]), ("left", [["A", "C", "arrow"]], ["A-C"]))
        self.assertEqual(look("?", "?", ["closed", "arrow"]), ("?", [["A", "C", "arrow"]], None))
        self.assertEqual(look("left", "through", ["open", "arrow"]), ("?", [], None))
        self.assertEqual(look("left", "?", ["?", ""]), ("left", [["A", "C", "arrow"]], None))
        self.assertEqual(look("none", "none", ["closed", "line"]), ("none", [], None))
        # (two of three have it closed, by an island where the first had an arrow; the third alone closes nothing)
        for says, third, left in ((["closed", "island"], ["closed", "island"], [["A", "C", "island"]]), (["closed", "island"], ["closed", "line"], []),
                                  (["open", "shape"], ["closed", "arrow"], []), (["?", ""], ["open", "shape"], [["A", "C", "arrow"]])):
            r = changed(arms={**RECORD["arms"], "A": arm("none")}, moves=RECORD["moves"][:1], never=[["A", "C", "arrow"]], missing=[],
                        again={"A": {"arrows": ["none"], "ways": {"C": says}, "third": {"C": third}, "note": ""}})
            self.assertEqual((jr.problems(r, LEG), jr.looked_again(r)["never"]), ([], left))
        r = changed(again={"C": {"arrows": ["?"], "ways": {}, "note": "", "unseen": [RECORD["arms"]["C"]["strips"][0][2:4]]}})
        self.assertEqual((jr.problems(r, LEG), [s[4] for s in jr.looked_again(r)["arms"]["C"]["strips"]]), ([], ["guess", "paint"]))
        r["again"]["C"]["unseen"] = [[7, 9]]
        self.assertTrue(jr.problems(r, LEG))
        self.assertTrue(jr.problems(changed(again={"A": {"arrows": [], "ways": {}, "note": ""}}), LEG))
        self.assertTrue(jr.problems(changed(again={"A": {"arrows": ["left"], "ways": {"A": ["open", ""]}, "note": ""}}), LEG))
        self.assertEqual(jr.looked_again(RECORD), RECORD)

    def look(self, *bases, hid="", **kw):
        """An arm read alone: its two lanes by these bases."""
        x = arm("left")
        for t, b in zip(x["strips"], bases):
            t[4] = b
        return {**x, "n": 3, "arm": "A", "hid": hid, "by": "summer", **kw}

    def test_an_arm_read_alone_says_what_hides_it(self):
        with tempfile.TemporaryDirectory() as d:
            jr.save(os.path.join(d, "0003.json"), LEG)
            ok = lambda x: jr.alone_problems(x, d) == []  # noqa: E731
            self.assertTrue(ok(self.look("paint", "kerb")))
            self.assertTrue(ok(self.look("guess", "guess", hid="unpainted")))
            self.assertTrue(ok({**self.look(hid="bridge"), "q": "unreadable", "strips": []}))
            self.assertFalse(ok(self.look("paint", "guess")))            # (a guess, and nothing that hides it)
            self.assertFalse(ok(self.look("paint", "paint", hid="shade")))
            self.assertFalse(ok(self.look("paint", "paint", by="")))
            self.assertFalse(ok({**self.look("paint", "paint"), "arm": "Z"}))
            jr.save(os.path.join(d, "arms", "read", "L-1.json"), {"arms": [self.look("paint", "kerb"), {**self.look("guess"), "arm": "B"}]})
            got, refused = jr.alone("L", d)
            self.assertEqual((list(got), list(refused)), ([(3, "A")], [(3, "B")]))

    def test_an_arm_read_anew(self):
        def first(*bases):
            r = changed()
            for t, b in zip(r["arms"]["A"]["strips"], bases):
                t[4] = b
            return r
        for had, look, word, taken in (
                (("guess", "guess"), self.look("kerb", "cars"), "seen now", True),
                (("guess", "guess"), self.look("kerb", "guess", hid="shade"), "seen in part", True),
                (("guess", "guess"), self.look("guess", "guess", hid="unpainted"), "none seen again", False),
                (("paint", "guess"), self.look("paint", "paint"), "seen now", True),
                (("paint", "guess"), self.look("paint", "guess", hid="cars"), "no more seen, the first kept", False),
                (("guess", "guess"), {**self.look(hid="crowns"), "q": "unreadable", "strips": []}, "none seen again", False)):
            r = first(*had)
            got, told = jr.anew(r, {"A": look})
            self.assertEqual((told, got["arms"]["A"]["strips"] == look["strips"]), ({"A": word}, taken), word)
            self.assertEqual(got["moves"], r["moves"])
        self.assertEqual(jr.anew(first("guess", "guess"), {"A": self.look("guess", "guess", hid="unpainted")})[0]["arms"]["A"]["hid"], "unpainted")
        # a lane the first saw that the second has elsewhere: neither is known the better, the first stays
        off = self.look("paint", "paint")
        off["strips"] = [["drive", "out", -6, -2, "paint", ""], ["drive", "in", -2, 3.5, "paint", "left"]]
        got, told = jr.anew(first("paint", "guess"), {"A": off})
        self.assertEqual((told["A"], got["arms"]["A"]["strips"][0][2]), ("seen otherwise, the first kept", -3.5))
        # (a third reader decides; one who sees neither's lanes leaves a guess)
        mine = first("paint", "guess")
        for third, word, strips in ((off, "seen otherwise, the third as the second", off["strips"]),
                                    (self.look("paint", "guess", hid="cars"), "seen otherwise, the third as the first", mine["arms"]["A"]["strips"])):
            got, told = jr.anew(mine, {"A": off}, {"A": third})
            self.assertEqual((told["A"], got["arms"]["A"]["strips"]), (word, strips))
        far = {**off, "strips": [["drive", "in", -6, -2, "paint", "left"], ["drive", "out", -2, 3.5, "paint", ""]]}
        got, told = jr.anew(mine, {"A": off}, {"A": far})
        self.assertEqual((told["A"], jr.seen_lanes(got["arms"]["A"])[1]), ("seen three ways, a guess", 0))
        self.assertEqual(jr.anew(RECORD, {}), (RECORD, {}))

    def test_an_arm_held_to_august(self):
        def look(works, *bases, by="summer", at=0, **more):
            x = self.look(*bases, by=by, **more)
            return {**x, "works": works, "strips": [[*s[:2], s[2] + at, s[3] + at, *s[4:]] for s in x["strips"]]}
        guessed, april = changed(), [list(s) for s in RECORD["arms"]["A"]["strips"]]
        for s in guessed["arms"]["A"]["strips"]:
            s[4] = "guess"
        here, there = look(0, "paint", "paint"), look(0, "paint", "paint", at=1.5)
        for r, x, works, word, lanes, after, mark in (
                # works in April alone: the look's lanes take the place of the works' own, however they lie, and the mark goes
                (RECORD, there, {"A"}, "open in August, every lane seen", there["strips"], set(), "read"),
                (RECORD, look(0, "guess", "guess", hid="unpainted"), {"A"}, "open in August, no lane seen", look(0, "guess", "guess")["strips"], set(), None),
                # works in both: left out; in August alone: April's lanes are the lasting ones, the works a note
                (RECORD, look(1, "paint", "paint", at=1.5), {"A"}, "still under works in August", april, {"A"}, None),
                (RECORD, look(1, "paint", "paint", at=1.5), set(), "under works in August, April's lanes stand", april, set(), "works"),
                # no works: a guess is filled in; of a lane seen otherwise in April the first stays
                (guessed, there, set(), "seen now", there["strips"], set(), "read"),
                (guessed, look(0, "paint", "paint", by="leafoff"), set(), "seen now", here["strips"], set(), None),
                (RECORD, here, set(), "the same", april, set(), "read"),
                (RECORD, there, set(), "seen otherwise, April's stand", april, set(), "disputed")):
            got, left, told = jr.by_august(r, {"A": x}, works)
            a = got["arms"]["A"]
            self.assertEqual((told, left, a.get("august")), ({"A": word}, after, mark), word)
            self.assertEqual([s[:5] for s in a["strips"]], [s[:5] for s in lanes], word)
        # (what the works' lanes closed goes with them, and the ways name no lane; another arm's stay)
        r = changed(never=[["A", "B", "arrow"], ["C", "A", "arrow"]], borne=["A-B", "C-A"])
        got = jr.by_august(r, {"A": there}, {"A", "C"})
        self.assertEqual((got[0]["never"], got[0]["borne"], got[1]), ([["C", "A", "arrow"]], ["C-A"], {"C"}))
        self.assertTrue(got[0]["moves"] and all(m[1] == 0 for m in got[0]["moves"] if m[0] == "A"))
        self.assertEqual(r["arms"], RECORD["arms"])

    def test_august_by_two_readers(self):
        def look(*bases, works=0, at=0, by="summer", **more):
            x = {**self.look(*bases, by=by, **more), "works": works}
            return {**x, "strips": [[*s[:2], s[2] + at, s[3] + at, *s[4:]] for s in x["strips"]]}
        guessed, other = changed(), look("paint", "paint", at=1.5)
        for s in guessed["arms"]["A"]["strips"]:
            s[4] = "guess"
        bus, arrow = look("paint", "paint"), look("paint", "paint")
        lane = next(k for k, s in enumerate(bus["strips"]) if s[0] in jr.DRIVEN and s[1] == "in")
        bus["strips"][lane][0] = "bus"
        arrow["strips"][lane][5] = "right" if arrow["strips"][lane][5] != "right" else "left"
        alone = "seen to one reader or otherwise to two, April's stand"
        for r, x, y, works, word, taken, left, mark in (
                # one reader's lanes are never taken, two who saw them otherwise neither
                (RECORD, other, None, {"A"}, "open in August to one reader or otherwise to two, left out", 0, {"A"}, None),
                (RECORD, other, look("paint", "paint"), {"A"}, "open in August to one reader or otherwise to two, left out", 0, {"A"}, None),
                (guessed, other, None, set(), alone, 0, set(), None),
                (RECORD, other, None, set(), "seen otherwise, April's stand", 0, set(), "disputed"),
                (RECORD, other, look("paint", "paint"), set(), "seen otherwise, April's stand", 0, set(), "disputed"),
                (RECORD, bus, look("paint", "paint"), set(), "seen otherwise, April's stand", 0, set(), "disputed"),
                # both saw them: taken
                (RECORD, other, other, {"A"}, "open in August, every lane seen", 1, set(), "read"),
                (guessed, other, other, set(), "seen now", 1, set(), "read"),
                (RECORD, other, other, set(), "other lanes in August", 1, set(), "read"),
                (RECORD, bus, bus, set(), "other lanes in August", 1, set(), "read"),
                (RECORD, arrow, arrow, set(), "other arrows in August", 1, set(), "read"),
                (RECORD, arrow, look("paint", "paint"), set(), "the same", 0, set(), "read"),
                # but not where a lane is hidden to them, or their lanes are the older picture's
                (RECORD, look("paint", "guess", at=1.5, hid="shade"), look("paint", "guess", at=1.5, hid="shade"), set(), "seen otherwise, April's stand", 0, set(), "disputed"),
                (RECORD, look("paint", "guess", hid="shade"), look("paint", "guess", hid="shade"), set(), "some of April's lanes seen, April's stand", 0, set(), None),
                (RECORD, {**other, "by": "leafoff"}, other, set(), "seen otherwise, April's stand", 0, set(), "disputed"),
                # works to one of the two
                (RECORD, look("paint", "paint", works=1), look("paint", "paint"), set(), "under works in August to one of two, April's lanes stand", 0, set(), "disputed"),
                (RECORD, look("paint", "paint", works=1), look("paint", "paint"), {"A"}, "still under works in August", 0, {"A"}, None)):
            got, still, told = jr.by_august(r, {"A": x}, works, {"A": y} if y else {})
            a = got["arms"]["A"]
            self.assertEqual((told, still, a.get("august")), ({"A": word}, left, mark), word)
            self.assertEqual(a["strips"], (x if taken else r["arms"]["A"])["strips"], word)
        got = jr.by_august(RECORD, {}, {"B"}, {}, same={"A", "B"})[0]["arms"]
        self.assertEqual((got["A"].get("august"), got["B"].get("august")), ("same", None))

    def test_gathered_with_the_looks_on_august(self):
        quiet = lambda *_: None  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            jr.save(os.path.join(d, "plan.json"), {"lanes": "x", "junctions": [{"n": 3, "id": "0,0", "node": 5}]})
            jr.save(os.path.join(d, "0003.json"), LEG)
            jr.save(os.path.join(d, "read", "A-001.json"), {"reader": "A", "junctions": [RECORD]})
            jr.save(os.path.join(d, "works.json"), {"3": {"A": "temporary"}})
            raw = os.path.join(d, "raw", "r.json.gz")
            of = lambda **more: jr.gather(["A"], d, raw, quiet, **more)["junctions"][0]["arms"]["A"]  # noqa: E731
            x = {**self.look("paint", "paint"), "works": 0}
            jr.save(os.path.join(d, "arms", "read", "U-1.json"), {"arms": [x]})
            self.assertEqual((of().get("works"), of(august=["U"]).get("works"), of(august=["U"]).get("august")), (1, None, "read"))
            self.assertEqual(of(august=["U", "V"]).get("works"), 1)      # (one reader of two)
            jr.save(os.path.join(d, "arms", "read", "V-1.json"), {"arms": [x]})
            self.assertEqual(of(august=["U", "V"]).get("works"), None)
            # (a second reader of before held April's picture to be the newer: their field lifts no mark; and a look on August has to say it)
            self.assertEqual(of(second="U").get("works"), 1)
            jr.save(os.path.join(d, "arms", "read", "U-1.json"), {"arms": [{k: v for k, v in x.items() if k != "works"}]})
            self.assertEqual(of(august=["U"]).get("works"), 1)
            # (small pictures compared: the same only where nobody says otherwise)
            jr.save(os.path.join(d, "draws.json"), {jr.COMPARED: {"Y": [[3, "B", "same", "", ""], [3, "C", "same", "", ""]], "Z": [[3, "C", "cannot", "", ""]]}})
            self.assertEqual(jr.same_in_august(os.path.join(d, "draws.json")), {3: {"B"}})

    def test_moves_of_an_arm_whose_lanes_change(self):
        r = changed()
        for t in r["arms"]["A"]["strips"]:
            t[4] = "guess"
        two = self.look("paint", "paint")
        two["strips"] = [["drive", "out", -7, -3.5, "paint", ""], ["drive", "out", -3.5, 0, "paint", ""], ["drive", "in", 0, 3, "paint", "left"], ["drive", "in", 3, 6, "paint", "through"]]
        got = jr.anew(r, {"A": two})[0]
        # (the ways stay allowed, their lanes are not known; the arrow for left alone says whose the left turn is)
        self.assertEqual(got["moves"], [["A", 0, "B", 1, "arrow"], ["A", 0, "C", 1, "arrow"], ["C", 1, "A", 0, "shape"], ["C", 1, "B", 1, "shape"]])
        for arrow, own in (("left", "1"), ("left+through", "")):
            two["strips"][2][5] = arrow
            j = {"id": "0,0", "frames": LEG["arms"], **{k: jr.anew(r, {"A": two})[0][k] for k in ("arms", "moves")}}
            rows = [t.split("\t") for t in jr.lefts({"junctions": [j]}, {"junctions": []}, log=lambda *_: None)[0].splitlines()]
            self.assertEqual(dict(zip(rows[0], rows[1]))["left's own lane"], own)

    def test_a_draw_is_its_seeds(self):
        plan = {"junctions": [{"n": n} for n in range(1, 101)]}
        self.assertEqual(jr.drawn(plan, 10, 1), jr.drawn(plan, 10, 1))
        self.assertFalse(set(jr.drawn(plan, 30, 2, leave=range(1, 51))) & set(range(1, 51)))


if __name__ == "__main__":
    unittest.main()
