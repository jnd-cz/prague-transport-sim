# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track style cards read a second time and what the readings settle (tools/style_second.py, #1545):
python -P -E tools/test_style_second.py."""
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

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

    def test_asphalt_over_setts_is_ruled_and_over_anything_else_a_fact(self):
        self.assertEqual(settled("setts", ALL("embedded"), ALL("embedded")), ("ruled", ""))
        self.assertEqual(settled("panels", ALL("embedded"), ALL("embedded")), ("read", ""))

    def test_setts_read_partly_as_asphalt_keep_that_part(self):
        both = reading((0, 40, "embedded", "sure"), (40, 100, "panels", "sure"))
        p = piece("setts")
        c = R.compared([p], Z.Agreed(both, both))[0]
        self.assertEqual(Z.settle(p, c), ("read", ""))
        self.assertEqual([(round(a), round(b), st) for a, b, st, _ in Z.written(p, c)], [(40, 100, "panels")])

    def test_asphalt_is_laid_on_the_read_track_alone_where_the_other_was_not_seen_the_same(self):
        for other, tracks in (("same", 2), ("differs", 1), ("unseen", 1)):
            p, r = piece("panels", two=True), reading((0, 100, "embedded", "sure"), other=other)
            c = R.compared([p], Z.Agreed(r, r))[0]
            self.assertEqual(Z.settle(p, c), ("read", ""), other)
            with mock.patch("geo.Frame", lambda: mock.Mock(ll=lambda x, y: (50 + y / 1e5, 14 + x / 1e5))):    # (CI has no shift grid)
                self.assertEqual([len(f["ends"]) for f in Z.facts(p, c, "piece-x", "2026-12-24")], [tracks], other)

    def test_two_who_differ_or_did_not_see_it_settle_nothing(self):
        self.assertEqual(settled("panels", ALL("grass"), ALL("ballast")), (None, "differ"))     # (seen by both: not "no flight shows it")
        self.assertEqual(settled("panels", ALL("grass"), ALL("unreadable")), (None, "unseen"))
        half = reading((0, 50, "setts", "sure"), (50, 100, "unreadable", "sure"))
        self.assertEqual(settled("panels", ALL("setts"), half), (None, "differ"))
        self.assertEqual(settled("panels", ALL("unreadable"), ALL("unreadable")), (None, "unseen"))

    def test_an_answer_of_the_maintainer_that_goes_against_it_keeps_the_card(self):
        mine = [("mark-1", "grass", True, "")]
        self.assertEqual(settled("embedded", ALL("setts"), ALL("setts"), mine=mine), (None, "answer"))

    def test_the_other_track_must_be_seen_laid_the_same(self):
        self.assertEqual(settled("embedded", ALL("setts"), ALL("setts"), two=True), ("read", ""))
        for word in ("differs", "unseen"):     # (seen the same by one alone: one observation lays nothing on a track)
            apart = reading((0, 100, "setts", "sure"), other=word)
            self.assertEqual(settled("embedded", ALL("setts"), apart, two=True), (None, "twin"), word)

    def test_the_other_track_read_itself_is_the_second_who_saw_it(self):
        p, one = piece("embedded", two=True), ALL("setts")
        c = R.compared([p], Z.Agreed(one, one))[0]
        dark = reading((0, 100, "setts", "sure"), other="unseen")
        its = lambda *runs: Z.Own([p["tracks"][1]], {0: [[*r, ""] for r in runs]}, {0: [[0.0, 100.0, "same"]]})  # noqa: E731
        said = lambda *r, beside=None: Z.other_track(p, c, c["runs"][0], r, beside)  # noqa: E731
        self.assertEqual((said(one, dark), said(one, one), said(one, None)), ("unseen", "same", "unseen"))
        self.assertEqual(said(one, dark, beside=its((0, 100, "setts", "sure"))), "same")
        self.assertEqual(said(dark, dark, beside=its((0, 100, "setts", "sure"))), "unseen")
        self.assertEqual(said(one, one, beside=its((0, 70, "setts", "sure"), (70, 100, "grass", "sure"))), "differs")
        self.assertEqual(said(one, dark, beside=its((0, 100, "unreadable", "sure"))), "unseen")
        # (and a reading of the one track is none of the other, though the strip shows both)
        on_one = Z.Own([LINE], {0: [[0, 100, "setts", "sure", ""]]}, {})
        self.assertEqual(said(one, dark, beside=on_one), "unseen")

    def test_a_gap_filled_is_no_agreement(self):
        gaps = [(0, 14, "ballast", "sure"), (14, 25, "unreadable", "sure"), (25, 39, "ballast", "sure"), (39, 50, "unreadable", "sure"),
                (50, 64, "ballast", "sure"), (64, 75, "unreadable", "sure"), (75, 89, "ballast", "sure"), (89, 100, "unreadable", "sure")]
        p = piece("panels")
        c = R.compared([p], Z.Agreed(ALL("ballast"), reading(*gaps)))[0]
        self.assertGreater(c["runs"][0][1], 85)     # (one run, its gaps filled: 56 m of it read by both)
        self.assertEqual(Z.settle(p, c), (None, "differ"))
        self.assertEqual(settled("ballast", ALL("ballast"), reading(*gaps)), (None, "differ"))

    def test_a_run_the_two_contradict_each_other_on_is_not_laid(self):
        # (81 of 100 m alike, and one of them saw paving across the rest)
        crossing = reading((0, 40, "ballast", "sure"), (40, 51, "setts", "sure"), (51, 60, "ballast", "sure"), (60, 68, "setts", "sure"),
                           (68, 100, "ballast", "sure"))
        self.assertEqual(settled("panels", ALL("ballast"), crossing), (None, "differ"))
        paving = reading((0, 40, "ballast", "sure"), (40, 48, "paved", "sure"), (48, 60, "ballast", "sure"), (60, 68, "paved", "sure"),
                         (68, 100, "ballast", "sure"))
        self.assertEqual(settled("panels", ALL("ballast"), paving), (None, "differ"))     # (paved is no ballast)
        self.assertEqual(settled("panels", ALL("setts"), reading((0, 80, "setts", "sure"), (80, 100, "paved", "sure"))), ("read", ""))

    def test_a_third_reader_puts_a_card_back_and_one_who_saw_nothing_does_not(self):
        two = ALL("setts"), ALL("setts")
        self.assertEqual(settled("embedded", *two, third=ALL("embedded")), (None, "third"))
        self.assertEqual(settled("embedded", *two, third=ALL("setts", "likely")), ("read", ""))
        a_little = reading((0, 90, "setts", "sure"), (90, 100, "panels", "sure"))
        self.assertEqual(settled("embedded", *two, third=a_little), ("read", ""))
        part = reading((0, 85, "grass", "sure"), (85, 100, "setts", "sure"))    # (a short stretch, all of it something else to the third)
        self.assertEqual(settled("grass", part, part, third=reading((0, 85, "grass", "sure"), (85, 100, "other", "sure"))), (None, "third"))

    def test_two_against_two_say_nothing(self):
        A, S, G = ALL("embedded"), ALL("setts"), ALL("grass")
        style = lambda *r: R.compared([piece("panels")], Z.Agreed(*r))[0]["runs"][0][2]  # noqa: E731
        self.assertEqual([style(A, S, A), style(A, S, G, S), style(A, A, S)], ["embedded", "setts", "embedded"])
        self.assertNotIn(style(A, S, A, S), ("embedded", "setts"))

    def test_asphalt_is_held_to_the_older_flights_and_nothing_else_is(self):
        p = piece("panels")
        c = R.compared([p], Z.Agreed(ALL("embedded"), ALL("embedded")))[0]
        old = lambda r: R.compared([p], r)[0]  # noqa: E731
        self.assertTrue(Z.confirmed(p, c, old(ALL("embedded", "likely"))))
        self.assertFalse(Z.confirmed(p, c, None))
        self.assertFalse(Z.confirmed(p, c, old(ALL("paved"))))
        self.assertFalse(Z.confirmed(p, c, old(reading((0, 80, "embedded", "sure"), (80, 100, "setts", "sure")))))
        # each stretch by itself: a long one borne out says nothing of a short one that was seen to be something else (an open pit)
        two = reading((0, 50, "embedded", "sure"), (50, 85, "setts", "sure"), (85, 100, "embedded", "sure"))
        c2, pit = R.compared([p], Z.Agreed(two, two))[0], (85, 100, "other", "sure")
        self.assertTrue(Z.confirmed(p, c2, old(two)))
        self.assertFalse(Z.confirmed(p, c2, old(reading((0, 85, "embedded", "sure"), pit))))
        self.assertFalse(Z.confirmed(p, c2, old(reading((0, 85, "embedded", "sure"), (85, 100, "unreadable", "sure")))))
        self.assertTrue(Z.confirmed(p, R.compared([p], Z.Agreed(ALL("grass"), ALL("grass")))[0], None))

    def test_two_of_three_settle_what_the_first_two_did_not_agree_on(self):
        self.assertEqual(settled("panels", ALL("grass"), ALL("ballast"), ALL("grass")), ("read", ""))

    def test_every_reason_a_card_stays_has_its_words(self):
        self.assertEqual(sorted(Z.WHY), ["answer", "beside", "differ", "older", "third", "twin", "unseen"])


def beside(style):
    """A piece of one track, 3 m beside the strip (LINE) that was read."""
    return {**piece(style), "tracks": [LineString([(0, 3), (100, 3)])]}


class OfItsOwnTrack(unittest.TestCase):
    """A strip shows the track beside it too: what was read of the one is no reading of the other (the review of PR #1553)."""

    def its_own(self, p, *readings):
        c = R.compared([p], Z.Agreed(*readings))[0]
        self.assertEqual(Z.settle(p, c), ("read", ""))      # (the words are there: only whose track they are of is in question)
        return Z.its_own(p, c, readings)

    def test_a_track_read_itself_needs_no_word_of_the_other(self):
        r = reading((0, 100, "grass", "sure"), other="differs")
        self.assertTrue(self.its_own(piece("panels"), r, r))

    def test_a_track_beside_the_read_one_needs_two_who_saw_it_the_same(self):
        word = lambda w: reading((0, 100, "grass", "sure"), other=w)  # noqa: E731
        p = beside("panels")
        self.assertTrue(self.its_own(p, word("same"), word("same")))
        self.assertFalse(self.its_own(p, word("same"), word("unseen")))
        self.assertFalse(self.its_own(p, word("same"), word("same"), word("differs")))
        self.assertTrue(self.its_own(p, word("unseen"), word("same"), word("same")))

    def test_a_piece_partly_beside_the_strip_is_held_to_two_thirds_of_its_run(self):
        r = reading((0, 100, "grass", "sure"), other="unseen")
        bent = lambda x: {**piece("panels"), "tracks": [LineString([(0, 0), (x, 0), (x + 3, 3), (100, 3)])]}  # noqa: E731
        self.assertTrue(self.its_own(bent(80), r, r))
        self.assertFalse(self.its_own(bent(50), r, r))

    def test_a_track_seen_laid_otherwise_is_not_settled_as_built_by_the_one_beside_it(self):
        same, differs = ALL("grass"), reading((0, 100, "grass", "sure"), other="differs")
        self.assertTrue(Z.said_other(beside("grass"), (same, differs)))
        self.assertFalse(Z.said_other(beside("grass"), (same, same, None)))
        self.assertFalse(Z.said_other(piece("grass"), (same, differs)))      # (its own strip)

    def test_two_who_read_the_track_by_itself_settle_it_whatever_was_read_beside_it(self):
        p, near = beside("panels"), ALL("grass")
        c = R.compared([p], Z.Agreed(near, near))[0]
        own = lambda *runs: Z.Own(p["tracks"], {0: [[*r, ""] for r in runs]}, {})  # noqa: E731
        paved = own((0, 100, "setts", "sure"))
        got = Z.by_itself(p, c, paved, paved)
        self.assertEqual((Z.settle(p, got), [r[2] for r in Z.written(p, got)]), (("read", ""), ["setts"]))
        self.assertEqual(Z.settle(p, Z.by_itself(p, c, paved, own((0, 100, "grass", "sure")))), (None, "differ"))
        self.assertEqual(Z.settle(p, Z.by_itself(p, c, *[own((0, 100, "unreadable", "sure"))] * 2)), (None, "unseen"))
        self.assertEqual(Z.settle(p, Z.by_itself(p, c, *[own((0, 100, "panels", "sure"))] * 2)), ("built", ""))
        self.assertIsNone(Z.by_itself(p, c, *[Z.Own([LINE], {0: [[0, 100, "grass", "sure", ""]]}, {})] * 2))      # (the other track's own)

    def test_only_the_stretch_in_doubt_is_read_and_judged(self):
        p, near = beside("panels"), reading((0, 40, "grass", "sure"), (40, 100, "panels", "sure"))
        c = R.compared([p], Z.Agreed(near, near))[0]
        self.assertEqual([[round(a), round(b)] for a, b in Z.in_doubt(p, c)], [[0, 43]])
        half = Z.Own([LineString([(0, 3), (43, 3)])], {0: [[0, 38, "grass", "sure", ""], [38, 43, "panels", "sure", ""]]}, {})
        got = Z.by_itself(p, c, half, half)
        self.assertEqual(Z.settle(p, got), ("read", ""))
        self.assertEqual([(round(a), round(b), st) for a, b, st, _ in Z.written(p, got)], [(0, 38, "grass")])

    def test_asphalt_names_the_word_it_is_laid_on(self):
        p = piece("panels")
        with mock.patch("geo.Frame", lambda: mock.Mock(ll=lambda x, y: (50 + y / 1e5, 14 + x / 1e5))):
            for st in ("embedded", "setts"):
                c = {**R.compared([p], Z.Agreed(ALL(st), ALL(st)))[0], "own": True}
                source = Z.facts(p, c, "piece-x", "2026-12-29")[0]["source"]
                self.assertEqual(("yes to asphalt" in source, "by itself" in source), (st == "embedded", True), source)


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
            self.assertIn(a["style"], (*Z.TRUSTED, "embedded"), a["id"])
            self.assertNotEqual((a["style"], a["drawn"]), ("embedded", "setts"), a["id"])
            self.assertNotEqual(a["style"], a["drawn"], a["id"])
            self.assertEqual("the maintainer's word, \"yes to asphalt\"" in a["source"], a["style"] == "embedded", a["id"])

    def test_no_card_has_an_answer_of_the_maintainer_and_a_fact_of_the_photos(self):
        theirs = {a.get("card", a["id"]) for a in self.facts if not a["source"].startswith(SP.PHOTO)}
        self.assertGreater(len(theirs), 10)
        self.assertEqual({a["card"] for a in self.read} & theirs, set())
        self.assertEqual(len({a["id"] for a in self.facts}), len(self.facts))

    def test_what_no_flight_shows_is_one_set_along_the_lines_whose_first_answer_writes_nothing(self):
        with open(os.path.join(Z.ROOT, "reports", "review", SP.UNSEEN), encoding="utf-8") as f:
            cs = json.load(f)["findings"]
        self.assertEqual([c["mag"] for c in cs], list(range(len(cs), 0, -1)))
        along = [(c["title"].split(",")[0], c["s0"]) for c in cs if "s0" in c]
        self.assertGreater(len(along), 50)
        for a, b in zip(along, along[1:]):
            self.assertTrue(a[0] != b[0] or a[1] <= b[1], (a, b))
        self.assertEqual({c["options"][0] for c in cs}, {SP.UNSURE})
        self.assertEqual({SP.exact(c, {"v": c["options"][0]}, None) == [] for c in cs}, {True})

    def test_a_settled_piece_is_asked_in_no_set(self):
        folder, asked, gone = os.path.join(Z.ROOT, "reports", "review"), set(), {}
        for n in os.listdir(folder):
            if n.startswith("track-pieces-") or n == "city-track-pieces.json":
                with open(os.path.join(folder, n), encoding="utf-8") as f:
                    body = json.load(f)
                asked |= {c["id"] for c in body["findings"]}
                gone.update({c["id"]: c for c in body.get("settled", ())})
        self.assertEqual(asked & set(gone), set())
        self.assertGreater(len(gone), 100)
        seen = re.compile(r".+; April 2026: [^;\s].*; August 2026: [^;\s]")
        once = re.compile(r".+: read once, on the flight of April 2026; ")
        self.assertEqual([(i, c["look"]) for i, c in gone.items()
                          if not c["v"] or not {"photo": seen, "ruling": once}[c["by"]].match(c["look"])], [])


TWO = LineString([(0, 3), (100, 3)])


def its(one, two=None):
    """A reading of each track of a double track by itself: (from, to, style, sure) runs of LINE and of TWO."""
    got = [(ln, r) for ln, r in ((LINE, one), (TWO, two)) if r]
    return Z.Own([ln for ln, _ in got], {i: [[*x, ""] for x in r] for i, (_, r) in enumerate(got)}, {})


class OnceMore(unittest.TestCase):
    """The cards still waiting, each track read by itself by two more (#1545, 30 December 2026)."""
    SETTS, SLABS, TAR = [(0, 100, "setts", "sure")], [(0, 100, "panels", "sure")], [(0, 100, "embedded", "sure")]
    PART = [(0, 40, "panels", "sure"), (40, 100, "embedded", "sure")]

    def said(self, style, a, b, mine=lambda p, c: (), two=True, **k):
        got = Z.once_more(piece(style, two), mine, a, b, **k)
        return got and (got[:2], [(n, round(r[0]), round(r[1]), r[2]) for n, r in got[2]["lays"]])

    def test_each_track_is_laid_as_it_was_read_itself(self):
        r = its(self.PART, self.TAR)
        self.assertEqual(self.said("embedded", r, r), (("read", ""), [(0, 0, 40, "panels")]))
        self.assertEqual(self.said("embedded", its(self.TAR, self.TAR), its(self.TAR, self.TAR)), (("built", ""), []))
        self.assertEqual(self.said("setts", its(self.TAR, self.SETTS), its(self.TAR, self.SETTS)), (("ruled", ""), []))

    def test_nothing_is_settled_by_one_or_on_one_track_of_two(self):
        r = its(self.SLABS, self.SLABS)
        self.assertIsNone(self.said("embedded", None, None))
        self.assertIsNone(self.said("embedded", Z.Own([LineString([(500, 0), (600, 0)])], {0: [[0, 100, "setts", "sure", ""]]}, {}), None))
        self.assertEqual(self.said("embedded", r, None)[0], (None, "once"))
        self.assertEqual(self.said("embedded", r, its(self.SLABS))[0], (None, "once"))
        self.assertEqual(self.said("embedded", its(self.SLABS), its(self.SLABS))[0], (None, "unseen"))

    def test_both_must_be_sure_and_say_the_same(self):
        maybe = its([(0, 100, "panels", "likely")], self.SLABS)
        self.assertEqual(self.said("embedded", maybe, its(self.SLABS, self.SLABS))[0], (None, "unsure"))
        self.assertEqual(self.said("embedded", its(self.SETTS, self.SLABS), its([(0, 100, "grass", "sure")], self.SLABS))[0], (None, "differ"))
        # (a stretch to be laid is sure by itself, whatever the rest of the track is)
        end = [(0, 80, "embedded", "sure"), (80, 100, "panels", "likely")]
        self.assertEqual(self.said("embedded", its(end, self.TAR), its(end, self.TAR))[0], (None, "unsure"))

    def test_asphalt_waits_and_so_does_what_goes_against_an_answer_or_an_earlier_two(self):
        r, tar = its(self.SLABS, self.SLABS), its(self.TAR, self.TAR)
        self.assertEqual(self.said("panels", tar, tar)[0], (None, "asphalt"))
        self.assertEqual(self.said("embedded", r, r, mine=lambda p, c: [("mark-1", "grass", True, "")])[0], (None, "answer"))
        self.assertEqual(self.said("embedded", r, r, earlier=[its(self.SETTS), its(self.SETTS)])[0], (None, "earlier"))
        self.assertEqual(self.said("embedded", r, r, earlier=[its(self.SETTS), its(self.SLABS)])[0], ("read", ""))

    def test_a_stretch_speaks_for_its_own_metres_where_the_next_one_begins(self):
        # (two of one track end to end, the first by a hair nearer to it: the last 2 m before the join and after it)
        halves = [LineString([(0, 0.004), (50, 0.004)]), LineString([(50, 0), (100, 0)])]
        r = Z.Own(halves, {0: [[0, 50, "setts", "sure", ""]], 1: [[0, 50, "panels", "sure", ""]]}, {})
        on = LineString([(0, 0.003), (100, 0.003)])
        self.assertIn(None, [x[2] for x in r.along(on)])
        r.seen.ends = {0: 50.0, 1: 50.0}
        self.assertEqual([(round(a), round(b), st) for a, b, st, _ in r.along(on)], [(0, 50, "setts"), (50, 100, "panels")])

    def test_a_last_look_holds_what_it_does_not_bear_out(self):
        r = its(self.PART, self.TAR)
        self.assertEqual(self.said("embedded", r, r, looked=its(self.TAR[:0] or None, self.SLABS))[0], (None, "looked"))
        self.assertEqual(self.said("embedded", r, r, looked=its(self.PART, self.TAR))[0], ("read", ""))

    def test_its_facts_are_of_one_track_each_and_name_the_flights(self):
        r = its(self.SLABS, self.PART)
        c = Z.once_more(piece("embedded", two=True), lambda p, c: (), r, r)[2]
        with mock.patch("geo.Frame", lambda: mock.Mock(ll=lambda x, y: (50 + y / 1e5, 14 + x / 1e5))):    # (CI has no shift grid)
            got = Z.facts(piece("embedded", two=True), c, "piece-x", "2026-12-31")
        self.assertEqual([(f["id"], f["style"], len(f["ends"]), f["ends"][0][0][0]) for f in got],
                         [("piece-x-p0", "panels", 1, 50.0), ("piece-x-p1", "panels", 1, 50.00003)])
        self.assertIn("7-8 April 2024, 7-8 April and 12-13 August 2026 by two readers apart, this very track by itself", got[0]["source"])
        self.assertTrue(got[0]["source"].startswith(SP.PHOTO))
        words = Z.look(c, [{"by": "again", "april": "clear, joints", "august": "clear", "april2024": "joints every 3 m"}])
        self.assertIn("track 2: ", words)
        self.assertIn("April 2024: joints every 3 m", words)


if __name__ == "__main__":
    unittest.main()
