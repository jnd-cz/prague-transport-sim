# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bed trough review set (tools/bed_troughs.py, #548): python -P -E tools/test_bed_troughs.py."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bed_troughs as T  # noqa: E402


class Frame:
    def ll(self, x, y):
        return 50 + y / 1e5, 14 + x / 1e5

    def xy(self, lat, lon):
        return (lon - 14) * 1e5, (lat - 50) * 1e5


DATA = {"path": [[0.0, 0.0], [1000.0, 0.0]], "stops": [{"name": "A", "s": 0.0}, {"name": "B", "s": 600.0}]}


class Places(unittest.TestCase):
    def test_the_deepest_of_each_place_and_none_too_shallow(self):
        t = [[0, 0, 0.45, 1, 0.3], [20, 0, 0.9, 1, 0.5], [200, 0, 0.5, 2, -0.1], [400, 0, 0.3, 3, 0.2]]
        self.assertEqual(T.places(t, card_cm=40, same=50), [[20, 0, 0.9, 1, 0.5], [200, 0, 0.5, 2, -0.1]])

    def test_a_card_says_where_and_offers_the_answers_an_importer_reads(self):
        c = T.card("37", [550.0, 3.0, 0.62, 24, 0.4], Frame(), T.near_stop(DATA, 550.0, 3.0))
        self.assertEqual((c["kind"], c["mag"], c["line"]), ("bed trough", 62, "37"))
        self.assertIn("near B (route s 550, 3 m off the route)", c["info"])
        self.assertIn("40 cm over the bed's edge", c["info"])
        self.assertEqual([o for o in c["options"] if o in T.ANSWER], [T.REAL, T.WALL, T.OURS, T.UNSURE])  # (unsure kept for its note, #729)


class ByRule(unittest.TestCase):
    """#729: the places by class (the ground 4 m out against the bed's edge), a sample of each over the lines."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for d in ("data", "lint", "reports/review"):
            (self.root / d).mkdir(parents=True)
        (self.root / "data" / "truth.json").write_text('{"bedTroughReview": {"answers": []}}', encoding="utf-8")
        self.old, T.ROOT = T.ROOT, self.root

    def tearDown(self):
        T.ROOT = self.old
        shutil.rmtree(self.root)

    def lines(self, troughs):
        """troughs: {line: [trough]}; each line's route along y = 0 from x 0 to 100 km."""
        for line, ts in troughs.items():
            (self.root / "data" / f"line{line}.json").write_text(json.dumps(
                {"path": [[0.0, 0.0], [1e5, 0.0]], "stops": [{"name": "A", "s": 0.0}]}), encoding="utf-8")
            (self.root / "lint" / f"line{line}-canted.json").write_text(json.dumps(
                {"result": {"checks": {"buriedRails": {"sunken": {"all": ts}}}}}), encoding="utf-8")

    def sets(self):
        out = {}
        for p in (self.root / "reports" / "review").glob("bed-troughs-*.json"):
            out[p.stem.split("-")[-1]] = json.loads(p.read_text(encoding="utf-8"))
        return out

    def test_the_class_by_the_ground_4_m_out(self):
        self.assertEqual([T.klass([0, 0, .5, 1, r]) for r in (2.5, 1.0, .3, -.4, .7, -1.2)],
                         ["wall", "wall", "level", "level", "other", "other"])
        self.assertEqual(T.klass([0, 0, .5, 1]), "other")

    def test_a_sample_of_each_class_over_the_lines_and_the_rest_by_its_rule(self):
        # (30 level troughs on two lines, 3 wall ones, 2 other: 10 level cards, every wall and other one)
        level = {"9": [[i * 100.0, 2.0, .6, 1, .1] for i in range(15)], "17": [[i * 100.0, 2.0, .6, 1, -.2] for i in range(15)]}
        level["9"] += [[5000.0, 2.0, .8, 1, 2.0], [5100.0, 2.0, .8, 1, 1.5], [5200.0, 2.0, .9, 1, 1.2], [6000.0, 2.0, .7, 1, .8]]
        level["17"] += [[7000.0, 2.0, .7, 1, -2.0]]
        level["17"] = [[x, y + 1000, *r] for x, y, *r in level["17"]]   # (apart from line 9's, else one place)
        self.lines(level)
        T.cards("lint", ["9", "17"], Frame())
        s = self.sets()
        cards = [c for d in s.values() for c in d["findings"]]
        by = {}
        for c in cards:
            by[c["class"]] = by.get(c["class"], 0) + 1
        self.assertEqual(by, {"level": 10, "wall": 3, "other": 2})
        for line, d in s.items():
            self.assertEqual(T.review_rule.check(d), [], line)
            self.assertEqual(d["rule"], T.SET_RULE)
        level9 = next(c for c in s["9"]["classes"] if c["class"] == "level")
        level17 = next(c for c in s["17"]["classes"] if c["class"] == "level")
        self.assertEqual((level9["members"] + level17["members"], level9["byRule"] + level17["byRule"]), (30, 20))

    def test_an_answer_against_the_rule_splits_its_class(self):
        # (an answered place gets no card; a level trough answered a ditch splits level by route: the part with the
        # answer, on the route, by line; every on-route level trough of line 9 is asked then)
        ts = {"9": [[i * 100.0, 2.0, .6, 1, .1] for i in range(14)] + [[i * 100.0 + 50, 300.0, .6, 1, .1] for i in range(14)]}
        self.lines(ts)
        lat, lon = Frame().ll(0.0, 2.0)
        (self.root / "data" / "truth.json").write_text(json.dumps({"bedTroughReview": {"answers": [
            {"id": "x", "line": "9", "place": [lat, lon], "answer": "real"}]}}), encoding="utf-8")
        T.cards("lint", ["9"], Frame())
        d = self.sets()["9"]
        self.assertEqual(T.review_rule.check(d), [])
        by = {c["class"]: c for c in d["classes"]}
        self.assertEqual(by["level"]["into"], ["level/off", "level/on"])
        self.assertEqual((by["level/on"]["cards"], by["level/on"]["byRule"]), (13, 0))
        self.assertEqual((by["level/off"]["cards"], by["level/off"]["byRule"]), (10, 4))
        self.assertNotIn(Frame().ll(0.0, 2.0), [tuple(c["place"]) for c in d["findings"]])

    def test_a_line_with_no_card_left_has_no_set(self):
        self.lines({"9": [[0.0, 2.0, .3, 1, .1]]})   # (too shallow for a card)
        (self.root / "reports" / "review" / "bed-troughs-9.json").write_text("{}", encoding="utf-8")
        T.cards("lint", ["9"], Frame())
        self.assertEqual(self.sets(), {})


class Import(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "reports" / "review").mkdir(parents=True)
        (self.root / "reports" / "reviews").mkdir(parents=True)
        (self.root / "data").mkdir()
        (self.root / "data" / "truth.json").write_text('{\n "note": "x",\n "readers": {\n  "note": "y"\n }\n}\n', encoding="utf-8")
        c = T.card("37", [550.0, 3.0, 0.62, 24, 0.4], Frame(), "near B")
        (self.root / "reports" / "review" / "bed-troughs-37.json").write_text(json.dumps({"findings": [c]}), encoding="utf-8")
        (self.root / "reports" / "reviews" / "line37.json").write_text(json.dumps(
            {"items": {c["id"]: {"id": c["id"], "kind": "bed trough", "v": T.WALL, "t": 1794592958642, "note": "a wall"}}}),
            encoding="utf-8")
        self.old, T.ROOT = T.ROOT, self.root

    def tearDown(self):
        T.ROOT = self.old
        shutil.rmtree(self.root)

    def test_an_answer_becomes_a_fact_with_its_reader(self):
        T.do_import(["37"], "reports/reviews")
        truth = json.loads((self.root / "data" / "truth.json").read_text(encoding="utf-8"))
        (a,) = truth["bedTroughReview"]["answers"]
        self.assertEqual((a["answer"], a["note"], a["line"]), ("wall", "a wall", "37"))
        self.assertIn("2026-11-13", a["source"])
        self.assertEqual(truth["readers"]["bedTroughReview"], T.READER)

    def test_an_answer_to_a_card_no_set_holds_now_is_taken_at_its_place(self):
        # (#729: a set written again by rule and sample, or on a new build, has dropped the card answered on the host)
        c = T.card("37", [900.0, 5.0, 0.5, 2, 0.1], Frame(), "near B")
        (self.root / "reports" / "reviews" / "line37.json").write_text(json.dumps(
            {"items": {c["id"]: {"id": c["id"], "kind": "bed trough", "v": T.UNSURE, "t": 1794592958642, "x": 900.0, "y": 5.0,
                                 "note": "a shelter's footprint"}}}), encoding="utf-8")
        T.do_import(["37"], "reports/reviews", Frame())
        (a,) = json.loads((self.root / "data" / "truth.json").read_text(encoding="utf-8"))["bedTroughReview"]["answers"]
        self.assertEqual((a["id"], a["answer"], a["line"], a["place"]), (c["id"], "unsure", "37", c["place"]))


if __name__ == "__main__":
    unittest.main()
