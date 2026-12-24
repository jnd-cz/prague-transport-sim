# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track style cards read a second time and what the readings settle (tools/style_second.py, #1545):
python -P -E tools/test_style_second.py."""
import json
import os
import sys
import tempfile
import unittest

from shapely.geometry import LineString

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style_pieces as SP  # noqa: E402
import style_reading as R  # noqa: E402
import style_second as Z  # noqa: E402

LINE = LineString([(0, 0), (100, 0)])


def reading(*runs, other="same"):
    """A reading of LINE: (from, to, style, sure) runs."""
    return R.Reading([LINE], {0: [[*r, ""] for r in runs]}, {0: [[0.0, 100.0, other]]})


def piece(style, two=False):
    t = [LINE] + ([LineString([(0, 3), (100, 3)])] if two else [])
    return {"style": style, "by": {"scheme": 100.0}, "length": 100.0, "tracks": t}


def settled(style, *readings, two=False, mine=(), third=None):
    p = piece(style, two)
    c = R.compared([p], Z.Agreed(*readings))[0]
    return Z.settle(p, c, mine, R.compared([p], third)[0] if third else None)


ALL = lambda st, sure="sure": reading((0, 100, st, sure))  # noqa: E731


class Settled(unittest.TestCase):
    def test_what_two_read_as_it_is_built_loses_its_card_and_writes_nothing(self):
        self.assertEqual(settled("grass", ALL("grass"), ALL("grass", "likely")), ("built", ""))

    def test_what_two_read_otherwise_in_a_trusted_style_is_a_fact(self):
        self.assertEqual(settled("embedded", ALL("setts"), ALL("setts")), ("read", ""))

    def test_asphalt_over_setts_is_ruled_and_over_anything_else_stays_a_card(self):
        self.assertEqual(settled("setts", ALL("embedded"), ALL("embedded")), ("ruled", ""))
        self.assertEqual(settled("panels", ALL("embedded"), ALL("embedded")), (None, "asphalt"))

    def test_two_who_differ_or_did_not_see_it_settle_nothing(self):
        self.assertEqual(settled("panels", ALL("grass"), ALL("ballast"))[0], None)
        half = reading((0, 50, "setts", "sure"), (50, 100, "unreadable", "sure"))
        self.assertEqual(settled("panels", ALL("setts"), half), (None, "differ"))
        self.assertEqual(settled("panels", ALL("unreadable"), ALL("unreadable")), (None, "unseen"))

    def test_an_answer_of_the_maintainer_that_goes_against_it_keeps_the_card(self):
        mine = [("mark-1", "grass", True, "")]
        self.assertEqual(settled("embedded", ALL("setts"), ALL("setts"), mine=mine), (None, "answer"))

    def test_the_other_track_must_be_seen_laid_the_same(self):
        self.assertEqual(settled("embedded", ALL("setts"), ALL("setts"), two=True), ("read", ""))
        apart = reading((0, 100, "setts", "sure"), other="differs")
        self.assertEqual(settled("embedded", ALL("setts"), apart, two=True), (None, "twin"))

    def test_a_third_reader_puts_a_card_back_and_one_who_saw_nothing_does_not(self):
        two = ALL("setts"), ALL("setts")
        self.assertEqual(settled("embedded", *two, third=ALL("embedded")), (None, "third"))
        self.assertEqual(settled("embedded", *two, third=ALL("setts", "likely")), ("read", ""))
        a_little = reading((0, 90, "setts", "sure"), (90, 100, "panels", "sure"))
        self.assertEqual(settled("embedded", *two, third=a_little), ("read", ""))

    def test_two_of_three_settle_what_the_first_two_did_not_agree_on(self):
        self.assertEqual(settled("panels", ALL("grass"), ALL("ballast"), ALL("grass")), ("read", ""))

    def test_every_reason_a_card_stays_has_its_words(self):
        self.assertEqual(sorted(Z.WHY), ["answer", "asphalt", "differ", "third", "twin", "unseen"])


class Sheets(unittest.TestCase):
    ROWS = [[0, 0.0, 80.0], [0, 80.0, 100.0], [0, 20.0, 50.0]]

    def test_short_stretches_share_a_row_and_every_one_is_drawn_once(self):
        got = Z.packed(self.ROWS)
        self.assertEqual(sorted(n for r in got for n in r), [0, 1, 2])
        self.assertEqual(sorted(map(len, got)), [1, 2])

    def test_a_readers_line_is_held_to_its_stretch(self):
        ok = {"n": 1, "runs": [[0, 20, "setts", "sure"]], "other": "none"}
        self.assertIsNone(Z.wrong(ok, self.ROWS))
        self.assertIsNotNone(Z.wrong({**ok, "other": "perhaps"}, self.ROWS))
        self.assertIsNotNone(Z.wrong({**ok, "n": 7}, self.ROWS))
        self.assertIsNotNone(Z.wrong({**ok, "runs": [[0, 12, "setts", "sure"]]}, self.ROWS))

    def test_the_last_line_of_a_stretch_wins_and_what_is_missing_is_said(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "rows.json"), "w", encoding="utf-8") as f:
                json.dump({"rows": self.ROWS, "sheets": [[0, 1, 2]]}, f)
            path = os.path.join(tmp, "a.jsonl")
            with open(path, "w", encoding="utf-8") as f:
                for st in ("grass", "setts"):
                    f.write(json.dumps({"n": 1, "runs": [[0, 20, st, "sure"]], "other": "none"}) + "\n")
            said = []
            self.assertEqual(Z.read_file(path, self.ROWS, said.append)[0][1]["runs"][0][2], "setts")
            self.assertEqual(Z.check(path, [0], tmp, said.append), 1)
            self.assertIn("2 missing: 0, 2", said[-1])


class Committed(unittest.TestCase):
    """What the readings wrote, as it lies in the repository."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(Z.ROOT, "data", "truth.json"), encoding="utf-8") as f:
            cls.facts = json.load(f)["trackPieces"]["answers"]
        cls.read = [a for a in cls.facts if a["source"].startswith(SP.PHOTO)]

    def test_a_fact_of_the_photos_says_so_and_is_of_a_trusted_style(self):
        self.assertGreater(len(self.read), 100)
        for a in self.read:
            self.assertIn(a["style"], Z.TRUSTED, a["id"])
            self.assertNotEqual(a["style"], a["drawn"], a["id"])
            self.assertNotIn("maintainer", a["source"], a["id"])

    def test_no_card_has_an_answer_of_the_maintainer_and_a_fact_of_the_photos(self):
        theirs = {a.get("card", a["id"]) for a in self.facts} - {a["card"] for a in self.read}
        self.assertEqual({a["card"] for a in self.read} & theirs, set())
        self.assertEqual(len({a["id"] for a in self.facts}), len(self.facts))

    def test_a_settled_piece_is_asked_in_no_set(self):
        folder, asked, gone = os.path.join(Z.ROOT, "reports", "review"), set(), {}
        for n in os.listdir(folder):
            if n.startswith("track-pieces-") or n == "city-track-pieces.json":
                with open(os.path.join(folder, n), encoding="utf-8") as f:
                    body = json.load(f)
                asked |= {c["id"] for c in body["findings"]}
                gone.update({c["id"]: c for c in body.get("settled", ())})
        self.assertEqual(asked & set(gone), set())
        self.assertEqual([i for i, c in gone.items() if not (c["v"] and c["by"] == "photo" and c["look"])], [])


if __name__ == "__main__":
    unittest.main()
