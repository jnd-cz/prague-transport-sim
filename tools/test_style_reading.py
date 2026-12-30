# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track's styles read on the orthophoto (tools/style_reading.py, #1114): the strips, the readers' rows, what they
say of a piece and when a reading may be offered: python -P -E tools/test_style_reading.py."""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
from shapely.geometry import LineString

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style_reading as R  # noqa: E402
import track_paths  # noqa: E402


def tracks(edges, passes=()):
    g = {"edges": {"a": [0] * len(edges), "xy": [[round(a * 1000), round(b * 1000), round((c - a) * 1000), round((d - b) * 1000)]
                                                  for a, b, c, d in edges]},
         "passes": [v for p in passes for v in p]}
    return track_paths.Tracks(g, [0] * len(edges))


class Strips(unittest.TestCase):
    def test_a_double_track_is_one_strip_and_a_track_across_it_its_own(self):
        T = tracks([(0, 0, 200, 0), (200, 3, 0, 3), (100, -60, 100, 60)])
        ss, seen = R.strips(T, [("ride", [(0, 0.0, 200.0)]), ("rest", [(1, 0.0, 200.0)]), ("rest", [(2, 0.0, 120.0)])])
        self.assertEqual([(s["tier"], round(s["line"].length)) for s in ss], [("ride", 200), ("rest", 120)])
        k, s, off = seen.near(50.0, 3.0, -1.0, 0.0)   # (the other track, whichever way it runs: 3 m to the strip's left)
        self.assertEqual((k, round(s), round(off)), (0, 50, -3))
        self.assertIsNone(seen.near(50.0, 40.0, 1.0, 0.0))

    def test_a_routes_parts_between_two_platforms(self):
        route = {"edges": [[4, 1, 0.0, 100.0], [5, -1, 80.0, 0.0]], "stops": [["A", 30.0], ["B", 140.0]]}
        self.assertEqual(R.route_parts(route, "A", "B"), [(4, 30.0, 100.0), (5, 80.0, 40.0)])
        self.assertIsNone(R.route_parts(route, "B", "A"))

    def test_rows_of_80_m_at_most_with_no_crumb_at_the_end(self):
        got = R.rows([{"line": LineString([(0, 0), (164, 0)])}, {"line": LineString([(0, 0), (82, 0)])}])
        self.assertEqual([(k, round(a), round(b)) for k, a, b in got], [(0, 0, 82), (0, 82, 164), (1, 0, 82)])

    def test_the_straightened_photo_runs_along_the_line_with_its_left_side_up(self):
        class Photo:   # (a picture whose red is the place's x and whose green is its y)
            def at(self, X, Y):
                return np.stack([X, Y, 0 * X], axis=-1)
        got = R.strip_photo(Photo(), LineString([(100, 50), (100, 150)]), 0, 100, wide=8, scale=2)   # (north: left is west)
        self.assertEqual(got.shape, (32, 200, 3))
        self.assertLess(got[0, 100, 0], 100)
        self.assertGreater(got[-1, 100, 0], 100)
        self.assertLess(got[16, 0, 1], got[16, -1, 1])


class Rows(unittest.TestCase):
    D = {"strips": [{"line": LineString([(0, 0), (150, 0)])}], "rows": [[0, 0.0, 75.0], [0, 75.0, 150.0]]}

    def test_a_readers_rows_are_checked_and_the_last_line_of_a_row_wins(self):
        rows = [{"row": 0, "runs": [[0, 75, "grass", "sure"]]}, {"row": 0, "runs": [[0, 30, "grass", "sure"], [30, 75, "setts", "likely"]]},
                {"row": 1, "runs": [[0, 40, "grass", "sure"]]}, {"row": 1, "runs": [[0, 75, "gras", "sure"]]}, {"row": 9, "runs": []}]
        said = []
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "a.jsonl"), "w", encoding="utf-8") as f:
                f.write("\n".join(json.dumps(r) for r in rows) + "\n{broken\n")
            got = R.read_rows(tmp, self.D, lambda *a: said.append(" ".join(map(str, a))))
        self.assertEqual(list(got), [0])
        self.assertEqual(len(got[0]["runs"]), 2)
        self.assertEqual(len(said), 4)

    def test_rows_join_along_their_strip(self):
        got = {0: {"runs": [[0, 60, "grass", "sure"], [60, 74.6, "unreadable", "sure"]], "why": "tree"},
               1: {"runs": [[0, 5, "unreadable", "sure"], [5, 75, "grass", "sure"]], "why": "tree"}}
        self.assertEqual(R.on_strips(got, self.D)[0], [[0, 60, "grass", "sure", ""], [60, 80.0, "unreadable", "sure", "tree"], [80.0, 150.0, "grass", "sure", ""]])


class Pieces(unittest.TestCase):
    READING = R.Reading([LineString([(0, 0), (100, 0)])], {0: [[0, 60, "grass", "sure", ""], [60, 100, "paved", "sure", "shade"]]})

    def test_a_reading_by_place_holds_for_both_tracks_and_either_way(self):
        self.assertEqual(self.READING.at(30, 0, 1, 0)[:2], ("grass", "sure"))
        self.assertEqual(self.READING.at(30, 3, -1, 0)[:2], ("grass", "sure"))
        self.assertIsNone(self.READING.at(30, 30, 1, 0))
        runs = self.READING.along(LineString([(100, 3), (20, 3)]))   # (the other track, against the strip)
        self.assertEqual([s for _, _, s, _ in runs], ["paved", "grass"])
        self.assertAlmostEqual(runs[0][1], 40.0, delta=0.3)

    def test_how_the_other_track_looks_along_a_stretch(self):
        r = R.Reading([LineString([(0, 0), (100, 0)])], {0: [[0, 100, "setts", "sure", ""]]}, {0: [[0, 40, "same"], [40, 60, "differs"], [60, 80, "same"]]})
        t = LineString([(0, 0), (100, 0)])
        self.assertEqual([r.twin(t, 5, 35), r.twin(t, 30, 55), r.twin(t, 65, 95), r.twin(t, 65, 80)], ["same", "differs", "unseen", "same"])
        p = {"style": "grass", "tracks": [t, LineString([(0, 3), (100, 3)])]}
        self.assertEqual((R.compared([p], r)[0]["twin"], R.compared([{**p, "tracks": [t]}], r)[0]["twin"]), ("differs", None))

    def test_a_reading_is_cleaned_of_slivers_and_a_tram_between(self):
        got = R.cleaned([[0, 2, "embedded", "sure"], [2, 40, "grass", "sure"], [40, 50, "unreadable", "sure"], [50, 60, "grass", "likely"],
                         [60, 90, "paved", "sure"], [90, 100, "setts", "likely"]])
        self.assertEqual(got, [[0, 60, "grass", "likely"], [60, 90, None, "paved"], [90, 100, "setts", "likely"]])   # (38 of 48 m for sure)

    def test_paving_seen_in_grass_stays_and_a_joined_end_moves_no_border(self):
        path = [[0, 40, "grass", "sure"], [40, 46, "paved", "sure"], [46, 90, "grass", "sure"]]
        self.assertEqual(R.cleaned(path), [[0, 40, "grass", "sure"], [40, 46, None, "paved"], [46, 90, "grass", "sure"]])
        self.assertEqual(R.outcome("grass", R.cleaned(path)), ("inside", False))
        self.assertEqual(R.cleaned([[a, b, "setts" if st == "grass" else st, s] for a, b, st, s in path]), [[0, 90, "setts", "sure"]])
        # (a crossing of 4 m between two beds, the second cut off by the piece's end after 2 m)
        bed = [[0, 4, "ballast", "sure"], [4, 8, "embedded", "sure"], [8, 10, "ballast", "sure"]]
        self.assertEqual(R.cleaned(bed), [[0, 4, "ballast", "sure"], [4, 10, "embedded", "sure"]])
        self.assertEqual(R.cores(bed), [[0, 4, "ballast", "sure"], [4, 8, "embedded", "sure"]])

    def test_how_a_piece_stands_to_its_reading(self):
        self.assertEqual(R.outcome("grass", [[0, 100, "grass", "sure"]]), ("same", True))
        self.assertEqual(R.outcome("grass", [[0, 80, "grass", "sure"], [80, 100, "embedded", "likely"]]), ("border", False))
        self.assertEqual(R.outcome("grass", [[0, 40, "grass", "sure"], [40, 50, "embedded", "sure"], [50, 100, "grass", "sure"]]), ("inside", True))
        self.assertEqual(R.outcome("grass", [[0, 60, "ballast", "sure"], [60, 100, "grass", "sure"]]), ("other", True))
        self.assertEqual(R.outcome("grass", [[0, 80, None, ""], [80, 100, "grass", "sure"]]), ("unread", False))
        self.assertEqual(R.outcome("setts", [[0, 40, None, "paved"], [40, 100, "setts", "sure"]]), ("same", True))   # (paved says nothing against setts)
        self.assertEqual(R.outcome("setts", [[0, 40, None, "other"], [40, 100, "setts", "sure"]]), ("border", False))

    def test_a_built_piece_is_compared_along_its_track_nearest_the_strip(self):
        p = {"style": "grass", "tracks": [LineString([(80, 3), (0, 3)]), LineString([(0, 0), (80, 0)])]}
        c = R.compared([p], self.READING)[0]
        self.assertEqual((c["track"], c["outcome"], c["sure"], [r[2] for r in c["runs"]]), (1, "border", False, ["grass", None]))   # (paving, its kind hidden, is not grass)
        self.assertAlmostEqual(c["runs"][0][1], 60.0, delta=0.8)
        self.assertAlmostEqual(c["paved"], 0.25, delta=0.02)


class Settled(unittest.TestCase):
    """What the readings lay where only the default panels lie (the maintainer, 2026-12-24, #1114)."""
    TABLE = [["ballast", "ballast", "sure", 7], ["setts", "setts", "sure", 20], ["embedded", "embedded", "sure", 9], ["setts", "embedded", "sure", 3]]
    LINE, OTHER = LineString([(0, 0), (100, 0)]), LineString([(110, 3), (0, 3)])

    def reading(self, runs, twins=()):
        return R.Reading([LineString([(0, 0), (110, 0)])], {0: runs}, {0: list(twins)})

    def test_a_track_beside_the_one_read_is_laid_only_where_it_was_seen_the_same(self):
        runs = [[0, 60, "ballast", "sure", ""], [60, 64, "paved", "sure", ""], [64, 110, "ballast", "sure", ""]]
        p = lambda *ts: {"style": "panels", "tracks": list(ts)}  # noqa: E731
        near = lambda lay: [[(round(a), round(b), s) for a, b, s in t] for t in lay]  # noqa: E731
        self.assertEqual(near(R.to_lay(p(self.LINE), self.reading(runs), self.TABLE)), [[(0, 60, "ballast"), (64, 100, "ballast")]])
        self.assertIsNone(R.to_lay(p(self.OTHER), self.reading(runs), self.TABLE))
        self.assertIsNone(R.to_lay(p(self.OTHER), self.reading(runs, [[0, 60, "differs"]]), self.TABLE))
        # (each track by its own length: the other one is 10 m longer; its first 46 m were not looked at)
        got = near(R.to_lay(p(self.LINE, self.OTHER), self.reading(runs, [[0, 60, "same"]]), self.TABLE))
        self.assertEqual(got, [[(0, 60, "ballast"), (64, 100, "ballast")], [(50, 110, "ballast")]])

    def test_only_a_trusted_reading_against_the_panels_is_laid_and_to_a_near_end(self):
        r = self.reading([[0, 2, "unreadable", "sure", ""], [2, 40, "setts", "sure", ""], [40, 70, "embedded", "sure", ""], [70, 90, "setts", "likely", ""],
                          [90, 110, "panels", "sure", ""]])
        self.assertEqual([[(round(a), round(b), s) for a, b, s in t] for t in R.to_lay({"style": "panels", "tracks": [self.LINE]}, r, self.TABLE)],
                         [[(0, 40, "setts")]])

    def test_it_lies_on_the_edges_where_they_have_no_section(self):
        T = tracks([(0, 0, 60, 0), (100, 0, 60, 0)])
        p = {"tracks": [self.LINE], "parts": [[(0, 0.0, 60.0), (1, 40.0, 0.0)]]}
        got = R.on_edges(T, [(p, None, [[(10.0, 90.0, "ballast")]])], [[[20.0, 25.0, "embedded", "junction"]], []])
        self.assertEqual(got, {0: [[10.0, 20.0, "ballast", "photo"], [25.0, 60.0, "ballast", "photo"]], 1: [[10.0, 40.0, "ballast", "photo"]]})

    def test_a_city_with_no_section_on_its_track(self):
        truth = {k: {"answers": []} for k in ("grassReview", "openTrackReview", "trackSurfaceReview", "trackPieces")} | {"trackStyles": []}
        T, flat = tracks([(0, 0, 60, 0), (60, 0, 100, 0)], [(0, 1, 1, 0)]), type("F", (), {"xy": staticmethod(lambda a, b: (a, b))})
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(R.settled(T, [[], []], truth, tmp, flat, lambda *a: None), [])     # (a checkout without readings)
            os.makedirs(os.path.join(tmp, os.path.dirname(R.KEPT)))
            R.write_kept({"agreement": self.TABLE, "strips": [{"tier": "ride", "line": [[0, 0], [100, 0]], "length": 100.0, "runs": [[0, 100.0, "ballast", "sure", ""]]}]}, tmp)
            lay = lambda st: R.on_edges(T, R.settled(T, st, truth, tmp, flat, lambda *a: None), st)  # noqa: E731
            self.assertEqual(lay([[], []]), {0: [[0.0, 60.0, "ballast", "photo"]], 1: [[0.0, 40.0, "ballast", "photo"]]})
            self.assertEqual(lay([[[0.0, 60.0, "panels", "scheme"]], []]), {})     # (a source lays panels on part of the piece: not the default's)
            # (an exact piece of panels in it: the default's metres either side are laid as before; and one that is most of it, #1545)
            self.assertEqual(lay([[[20.0, 23.5, "panels", "piece"]], []]), {0: [[0.0, 20.0, "ballast", "photo"], [23.5, 60.0, "ballast", "photo"]],
                                                                            1: [[0.0, 40.0, "ballast", "photo"]]})
            self.assertEqual(lay([[[0.0, 60.0, "panels", "piece"]], []]), {1: [[0.0, 40.0, "ballast", "photo"]]})
            self.assertEqual(lay([[[0.0, 60.0, "panels", "piece"]], [[0.0, 40.0, "panels", "piece"]]]), {})
            # (a sliver of 2 m the default has beside a long exact piece takes no style of its own; 12 m of it do)
            self.assertEqual(lay([[[0.0, 60.0, "panels", "piece"]], [[0.0, 38.0, "panels", "piece"]]]), {})
            self.assertEqual(lay([[[0.0, 60.0, "panels", "piece"]], [[0.0, 28.0, "panels", "piece"]]]), {1: [[28.0, 40.0, "ballast", "photo"]]})
            truth["trackPieces"]["answers"] = [{"id": "mine", "style": "panels", "between": [[10, 0], [50, 0]]}]
            self.assertEqual(lay([[], []]), {})     # (an answer of the maintainer against it, laid in the build or not)


class Trust(unittest.TestCase):
    TABLE = [["setts", "setts", "sure", 26], ["panels", "setts", "sure", 1], ["embedded", "embedded", "sure", 11], ["setts", "embedded", "sure", 3],
             ["grass", "grass", "sure", 9], ["panels", "panels", "likely", 3]]

    def test_a_reading_is_trusted_by_all_it_was_mistaken_for_whatever_is_built(self):
        self.assertEqual(R.record(self.TABLE, "embedded", "sure"), (11, 14, {"setts": 3}))
        self.assertFalse(R.trusted(self.TABLE, "embedded", "sure"))    # (asphalt is mistaken for close-laid setts)
        self.assertEqual(R.record(self.TABLE, "setts", "sure"), (26, 27, {"panels": 1}))
        self.assertTrue(R.trusted(self.TABLE, "setts", "sure"))
        self.assertFalse(R.trusted(self.TABLE, "panels", "likely"))    # (three answers are too few)
        self.assertFalse(R.trusted((), "grass", "sure"))

    def test_only_the_held_back_answers_that_name_a_style_count(self):
        marks = [{"teach": False, "answer": "setts", "read": "setts", "sure": "sure"}, {"teach": True, "answer": "setts", "read": "setts", "sure": "sure"},
                 {"teach": False, "answer": "border", "read": "border", "sure": "sure"}, {"teach": False, "answer": "grass", "read": None, "sure": ""}]
        self.assertEqual(R.tally(marks), [["setts", "setts", "sure", 1]])

    def test_an_answer_is_judged_by_what_was_read_along_it(self):
        e = lambda i, answer, a, b: {"id": i, "answer": answer, "what": "", "note": "", "teach": False, "line": LineString([(a, 0), (b, 0)])}  # noqa: E731
        got = {m["id"]: (m["read"], m["right"]) for m in R.judged(
            [e("right", "grass", 0, 50), e("wrong", "ballast", 0, 50), e("hidden", "setts", 65, 100), e("not", "not grass", 0, 50)], Pieces.READING)}
        self.assertEqual(got, {"right": ("grass", True), "wrong": ("grass", False), "hidden": (None, None), "not": ("grass", False)})

    def test_a_third_of_the_squares_teaches_and_a_square_is_never_split(self):
        self.assertEqual(R.teaches(10, 10), R.teaches(490, 490))
        n = sum(R.teaches(i * R.SQUARE + 1, j * R.SQUARE + 1) for i in range(40) for j in range(40)) / 1600
        self.assertAlmostEqual(n, 1 / R.TEACH, delta=0.05)


class Kept(unittest.TestCase):
    def test_the_kept_file_reads_back_by_place(self):
        body = {"agreement": Trust.TABLE, "strips": [{"tier": "ride", "line": [[0, 0], [100, 0]], "length": 100.2, "runs": [[0, 100.2, "setts", "sure", ""]]}]}
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(R.kept(tmp))
            os.makedirs(os.path.join(tmp, os.path.dirname(R.KEPT)))
            with open(os.path.join(tmp, R.KEPT), "w", encoding="utf-8") as f:
                json.dump(body, f)
            reading, got = R.kept(tmp)
        self.assertEqual(reading.at(99.8, 0, 1, 0)[:2], ("setts", "sure"))
        self.assertEqual(got["agreement"], Trust.TABLE)

    def test_later_looks_go_into_the_kept_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, os.path.dirname(R.KEPT)))
            R.write_kept({"agreement": [], "strips": [{"tier": "ride", "line": [[0, 0], [100, 0]], "length": 100.0, "runs": [[0, 100.0, "ballast", "sure", ""]]}]}, tmp)
            R.amend([{"line": [[0, 0], [100, 0]], "runs": [[10, 40, "unreadable", "sure", "works"]]}, {"line": [[80, 3], [20, 3]], "other": "same"}], tmp, lambda *a: None)
            reading, body = R.kept(tmp)
        self.assertEqual(body["strips"][0]["runs"], [[0, 10.0, "ballast", "sure", ""], [10.0, 40.0, "unreadable", "sure", "works"], [40.0, 100.0, "ballast", "sure", ""]])
        self.assertEqual(body["strips"][0]["twins"], [[20.0, 80.0, "same"]])
        self.assertEqual(body["about"], R.ABOUT)

    def test_the_kept_figures_hold_what_the_cards_go_by(self):
        root = R.ROOT
        with open(os.path.join(root, R.JUDGED), encoding="utf-8") as f:
            cal = json.load(f)
        self.assertEqual(R.tally(cal["answers"]), R.kept(root)[1]["agreement"])
        self.assertGreater(len(cal["second"]), 200)
        self.assertEqual(R.kept(root)[1]["about"], R.ABOUT)
        self.assertTrue(all(a["teach"] == R.teaches(*((int(v) + 0.5) * R.SQUARE for v in a["square"].split(","))) for a in cal["answers"]))

    def test_a_second_reading_and_the_placed_ends_against_the_first(self):
        said = []
        R.twice([{"row": 1, "first": [[0, 20, "grass", "sure"], [20, 40, "setts", "sure"]], "second": [[0, 20.4, "grass", "sure"], [20.4, 40, "setts", "sure"]]},
                 {"row": 2, "first": [[0, 40, "setts", "sure"]], "second": [[0, 30, "setts", "sure"], [30, 40, "embedded", "sure"]]}], said.append)
        self.assertIn("1 borders in both, 0.4 m apart", said[-1])
        self.assertIn("1 of the second's not in the first", said[-1])
        flat = type("F", (), {"xy": staticmethod(lambda a, b: (a, b))})
        got = R.placed([{"placed": True, "between": [[60.3, 0], [10, 0]]}, {"placed": True, "between": [[61, 0], [90, 50]]}, {"between": [[0, 0], [5, 0]]}],
                       Pieces.READING, flat, said.append)
        self.assertEqual([round(o, 1) for o, _ in got], [0.3, 50.0, float("inf")])   # (an end two pieces share once; one off every strip)
        self.assertIn("3 ends the maintainer placed: a read border within 5 m of 1", said[-1])

    def test_a_list_of_sheets(self):
        self.assertEqual(R.numbers("3-5,9"), {3, 4, 5, 9})


if __name__ == "__main__":
    unittest.main()
