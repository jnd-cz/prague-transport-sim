# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track between two style borders as pieces and cards (tools/style_pieces.py, #1114):
python -P -E tools/test_style_pieces.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapely.geometry import LineString  # noqa: E402

import geo  # noqa: E402
import style_pieces as P  # noqa: E402
import track_paths  # noqa: E402


def tracks(edges, passes):
    """A toy graph: edges [(x0, y0, x1, y1)] in metres, passes [(edge, end, edge, end)]."""
    g = {"edges": {"a": [0] * len(edges), "xy": [[round(a * 1000), round(b * 1000), round((c - a) * 1000), round((d - b) * 1000)]
                                                  for a, b, c, d in edges]},
         "passes": [v for p in passes for v in p]}
    return track_paths.Tracks(g, [0] * len(edges))


# a street of three edges on end, and a branch leaving at the first node at 17 degrees
STREET = tracks([(0, 0, 100, 0), (100, 0, 200, 0), (200, 0, 300, 0), (100, 0, 200, 30)],
                [(0, 1, 1, 0), (1, 1, 2, 0), (0, 1, 3, 0)])


class Runs(unittest.TestCase):
    def test_an_edges_styles_from_end_to_end_with_the_default_where_no_section_is(self):
        runs = P.edge_runs([[20.0, 50.0, "setts", "scheme"], [50.0, 80.0, "setts", "junction"]], 100.0)
        self.assertEqual([(a, b, st) for a, b, st, _ in runs], [(0.0, 20.0, "panels"), (20.0, 80.0, "setts"), (80.0, 100.0, "panels")])
        self.assertEqual(runs[1][3], {"scheme": 30.0, "junction": 30.0})
        self.assertEqual(runs[0][3], {"default": 20.0})

    def test_a_sliver_joins_its_longer_neighbour(self):
        runs = P.edge_runs([[0.0, 60.0, "grass", "list"], [60.0, 62.0, "embedded", "hole"], [62.0, 100.0, "ballast", "lidar"]], 100.0)
        self.assertEqual([(a, b, st) for a, b, st, _ in runs], [(0.0, 62.0, "grass"), (62.0, 100.0, "ballast")])


class Pieces(unittest.TestCase):
    def test_a_run_goes_on_over_a_node_by_the_straightest_way_and_a_branch_is_its_own_piece(self):
        styles = [[[50.0, 100.0, "setts", "scheme"]], [[0.0, 100.0, "setts", "scheme"]],
                  [[0.0, 30.0, "setts", "junction"], [30.0, 100.0, "embedded", "scheme"]],
                  [[0.0, 104.4, "setts", "scheme"]]]
        runs = [P.edge_runs(styles[e], STREET.length[e]) for e in range(4)]
        cs = P.chains(STREET, runs)
        way = next(c for c in cs if c["style"] == "setts" and len(c["parts"]) == 3)
        self.assertEqual(way["parts"], [(0, 50.0, 100.0), (1, 0.0, 100.0), (2, 0.0, 30.0)])
        self.assertEqual({k: round(v) for k, v in way["by"].items()}, {"scheme": 150, "junction": 30})
        self.assertEqual(sorted((c["style"], len(c["parts"])) for c in cs),
                         [("embedded", 1), ("panels", 1), ("setts", 1), ("setts", 3)])
        ln = P.line_of(STREET, way["parts"])
        self.assertEqual((ln.coords[0], ln.coords[-1], round(ln.length)), ((50.0, 0.0), (230.0, 0.0), 180))

    def test_the_two_tracks_of_a_double_track_are_one_piece_where_their_styles_agree(self):
        T = tracks([(0, 0, 200, 0), (200, 3, 0, 3), (0, 40, 200, 40)], [])
        ps = P.pieces(T, [[[0.0, 200.0, "grass", "list"]], [[0.0, 200.0, "grass", "list"]], [[0.0, 200.0, "grass", "list"]]])
        self.assertEqual(sorted(len(p["tracks"]) for p in ps), [1, 2])
        both = next(p for p in ps if len(p["tracks"]) == 2)
        self.assertEqual((round(both["length"]), round(both["by"]["list"])), (200, 400))
        # (one of them paved for half its length: each track its own pieces)
        ps = P.pieces(T, [[[0.0, 200.0, "grass", "list"]], [[0.0, 100.0, "grass", "list"], [100.0, 200.0, "embedded", "scheme"]], []])
        self.assertEqual(sorted((p["style"], len(p["tracks"]), round(p["length"])) for p in ps),
                         [("embedded", 1, 100), ("grass", 1, 100), ("grass", 1, 200), ("panels", 1, 200)])

    def test_a_pieces_place_on_a_lines_route(self):
        p = {"parts": [[(5, 20.0, 80.0)], [(7, 0.0, 60.0)]]}
        along = {5: [[5, -1, 100.0, 0.0, 1000.0, 1100.0]]}   # (the route runs edge 5 against its direction, from s 1000)
        self.assertEqual(P.route_s(p, along), 1020.0)
        self.assertIsNone(P.route_s(p, {9: [[9, 1, 0.0, 50.0, 0.0, 50.0]]}))


class Flat:
    """The city frame on a flat earth: no grid, which CI has not; tools/test_geo.py holds the real one."""
    LAT, LON, N, E = 50.08, 14.42, 111_200.0, 71_500.0

    def xy(self, lat, lon):
        return (lon - self.LON) * self.E, (lat - self.LAT) * self.N

    def ll(self, x, y):
        return self.LAT + y / self.N, self.LON + x / self.E


class Cards(unittest.TestCase):
    F = Flat()

    def piece(self):
        T = tracks([(0, 0, 200, 0), (200, 3, 0, 3)], [])
        return P.pieces(T, [[[0.0, 200.0, "setts", "scheme"]], [[0.0, 150.0, "setts", "scheme"], [150.0, 200.0, "setts", "junction"]]])[0]

    def test_a_card_offers_the_style_as_drawn_and_every_style_with_its_ends_placed(self):
        c = P.card(self.piece(), self.F, "near Anděl")
        self.assertEqual(c["options"][:7], [P.UNSURE, "setts, as drawn, between the marks", "asphalt (embedded)", "panels", "grass", "open ballast",
                                            P.TRACKS_DIFFER])   # (the first writes nothing)
        self.assertEqual(c["options"][7:], [P.NOT_READ, P.OTHER, *(n + P.PLACED for n in P.STYLES)])
        self.assertEqual(sorted(c["place_options"]), sorted(n + P.PLACED for n in P.STYLES))   # (as src/reviewFindings.js reads it)
        self.assertTrue(all(c["place_options"][o] == 2 and o in c["options"] for o in c["place_options"]))
        self.assertEqual([(len(ln["pts"]), ln.get("label")) for ln in c["lines"]], [(2, "built: setts"), (2, None)])   # (both tracks drawn)
        ys = sorted(ln["pts"][0][1] for ln in c["lines"])
        self.assertEqual(ys, [-2.5, 5.5])   # (each strip outside its track, the photo between the rails bare)
        self.assertTrue(c["flat"])
        self.assertEqual((c["class"], c["tracks"], c["length"], c["kind"]), ("setts, scheme", 2, 200, "track piece"))
        self.assertEqual([m["label"] for m in c["marks"]], ["from", "to"])
        self.assertTrue(c["id"].startswith("piece-50."))
        a, b = (self.F.xy(*q) for q in c["between"])
        self.assertAlmostEqual(abs(float(b[0]) - float(a[0])), 200.0, delta=0.5)

    def test_an_answer_is_an_exact_piece_between_the_cards_ends_or_the_two_placed(self):
        c = P.card(self.piece(), self.F, "near Anděl")
        e = P.exact(c, {"v": "setts, as drawn, between the marks", "t": 1796601600000}, self.F)[0]
        self.assertEqual((e["style"], e["between"], e.get("placed"), e["drawn"], e["by"]), ("setts", c["between"], None, "setts", "scheme"))
        self.assertIn("2026-12-07", e["source"])
        self.assertEqual((len(e["ends"]), e["ends"]), (2, c["ends"]))   # (each track of the piece by its own two points)
        T = tracks([(0, 0, 200, 0), (200, 3, 0, 3)], [])
        e = P.exact(c, {"v": "grass, its two ends placed", "px": 20.0, "py": 1.0, "px2": 120.0, "py2": 1.5, "note": "to the crossing"}, self.F,
                    (T, P.track_marks.passes_of(T)))[0]
        self.assertEqual(sorted((round(a[0]), round(b[0]), round(a[1]), round(b[1])) for a, b in ([self.F.xy(*q) for q in t] for t in e["ends"])),
                         [(20, 120, 0, 0), (120, 20, 3, 3)])   # (each as it runs)
        self.assertEqual((e["style"], e["placed"], e["note"]), ("grass", True, "to the crossing"))
        a, b = (self.F.xy(*q) for q in e["between"])
        self.assertAlmostEqual(float(a[0]), 20.0, delta=0.05)
        self.assertAlmostEqual(float(b[0]), 120.0, delta=0.05)
        self.assertEqual(P.exact(c, {"v": "asphalt (embedded)"}, self.F)[0]["style"], "embedded")
        self.assertEqual(P.exact(c, {"v": "open ballast"}, self.F)[0]["style"], "ballast")
        for v in ("unsure", P.UNSURE, P.TRACKS_DIFFER, P.NOT_READ, P.OTHER, "grass, its two ends placed", "as read: grass"):   # (points that never came; a reading the card has not)
            self.assertEqual(P.exact(c, {"v": v}, self.F), [])

    def test_an_answer_is_laid_on_the_pieces_own_tracks_alone(self):
        # two tracks 3 m apart, grass and panels: two pieces of one track. An answer to one is not laid on the other
        M = P.track_marks
        T = tracks([(0, 0, 200, 0), (200, 3, 0, 3)], [])
        ps = P.pieces(T, [[[0.0, 200.0, "grass", "list"]], []])
        self.assertEqual([len(p["tracks"]) for p in ps], [1, 1])
        graph = T, M.passes_of(T)
        on = lambda e: {k: v for t in e["ends"] for k, v in M.stretch(*graph, *(self.F.xy(*q) for q in t), reach=M.ONE).items()}  # noqa: E731
        for p in ps:
            c, mine = P.card(p, self.F, "x"), p["parts"][0][0][0]
            self.assertEqual(on(P.exact(c, {"v": "setts"}, self.F)[0]), {mine: [[0.0, 200.0]]})
            # (its ends placed nearer to the other track than to its own: still this piece's)
            r = {"v": "setts, its two ends placed", "px": 30.0, "py": 1.5, "px2": 90.0, "py2": 2.0}
            self.assertEqual({k: [[round(q) for q in x] for x in v] for k, v in on(P.exact(c, r, self.F, graph)[0]).items()},
                             {mine: [[30, 90] if mine == 0 else [110, 170]]})
            self.assertEqual(P.exact(c, {**r, "py": 40.0}, self.F, graph), [])   # (off every track)
        # (placed past the piece's end: on along its track; on a loop, along the loop and not the short way)
        T = STREET
        ends = [[(0.0, 0.0), (100.0, 0.0)]]
        self.assertEqual([(t[0], t[-1]) for t in P.placed_on(T, M.passes_of(T), ends, [(150.0, 1.0), (40.0, 1.0)])], [((40.0, 0.0), (150.0, 0.0))])
        self.assertIsNone(P.placed_on(T, M.passes_of(T), ends, [(150.0, 1.0), (180.0, 1.0)]))
        # (an end placed over PAST m from the piece was not placed for it: a click meant for another card)
        for x, ok in ((179.0, True), (181.0, False)):
            self.assertEqual(P.placed_on(T, M.passes_of(T), ends, [(x, 0.0), (40.0, 0.0)]) is not None, ok)
        # "as read" of a double track: the stretch's place on the other track is beside it
        p = self.piece()
        self.assertEqual([[tuple(round(v) for v in self.F.xy(*q)) for q in t] for t in P.ends_on(p, 0, 50, 80, lambda x, y: list(self.F.ll(x, y)))],
                         [[(50, 0), (80, 0)], [(50, 3), (80, 3)]])

    def test_a_curved_track_is_named_by_points_along_it(self):
        self.assertEqual(P.legs(LineString([(0, 0), (90, 0), (200, 0)])), [(0, 0), (200, 0)])
        round_ = LineString([(0, 0), (60, 0), (60, 60), (0, 60), (0, 5)])    # (its ends 5 m apart, 235 m of track)
        got = P.legs(round_)
        self.assertEqual((got[0], got[-1], len(got)), ((0, 0), (0, 5), 7))

    TABLE = [["ballast", "ballast", "sure", 7], ["embedded", "embedded", "sure", 11], ["setts", "embedded", "sure", 3], ["setts", "setts", "sure", 20]]

    def read(self, runs, **more):
        import style_reading as R
        how, sure = R.outcome("setts", runs)
        return {"track": 0, "runs": runs, "paved": 0.0, "outcome": how, "sure": sure, "twin": "same", **more}

    def test_where_a_pieces_card_stands(self):
        p = self.piece()
        g = lambda *runs: P.group(p, self.read(list(runs)), self.TABLE)  # noqa: E731
        self.assertEqual(g([0, 200, "setts", "sure"]), "same")
        self.assertEqual(g([0, 200, "setts", "likely"]), "likely")
        self.assertEqual(g([0, 120, "setts", "sure"], [120, 200, "ballast", "sure"]), "offered")
        self.assertEqual(g([0, 200, "embedded", "sure"]), "doubtful")    # (setts were read as asphalt: 11 of 14)
        self.assertEqual(g([0, 200, "ballast", "likely"]), "doubtful")
        self.assertEqual(g([0, 200, None, ""]), "unread")
        self.assertEqual(P.group(p, None, self.TABLE), "unread")         # (nothing was read of the city: every piece asked)
        mine = {**p, "by": {"review": 400.0}}
        self.assertIsNone(P.group(mine, self.read([[0, 200, "setts", "sure"]]), self.TABLE))
        self.assertEqual(P.group(mine, self.read([[0, 200, "ballast", "sure"]]), self.TABLE), "marked")   # (never offered against an answer)
        self.assertEqual(P.group({**p, "by": {"scheme": 390.0, "user": 10.0}}, self.read([[0, 200, "ballast", "sure"]]), self.TABLE), "marked")
        # (asphalt is mistaken for closely laid setts, whatever is built there: over default panels, and where it is built)
        import style_reading as R
        for built, runs, want in (("panels", [[0, 200, "embedded", "sure"]], "doubtful"), ("embedded", [[0, 200, "embedded", "sure"]], "likely"),
                                  ("grass", [[0, 90, "ballast", "sure"], [90, 100, None, "paved"], [100, 200, "ballast", "sure"]], "doubtful"),
                                  ("grass", [[0, 200, "ballast", "sure"]], "offered")):
            how, sure = R.outcome(built, runs)
            self.assertEqual(P.group({**p, "style": built}, {"track": 0, "runs": runs, "paved": 0.0, "outcome": how, "sure": sure, "twin": "same"}, self.TABLE), want)
        # (an answer is laid on both tracks: none is offered where the other one differs or was not looked at)
        for twin, want in (("same", "offered"), ("differs", "doubtful"), ("unseen", "doubtful"), (None, "doubtful")):
            self.assertEqual(P.group(p, self.read([[0, 200, "ballast", "sure"]], twin=twin), self.TABLE), want)
        self.assertEqual(P.group({**p, "tracks": p["tracks"][:1]}, self.read([[0, 200, "ballast", "sure"]], twin=None), self.TABLE), "offered")
        self.assertIsNone(P.group({**p, "by": {"piece": 400.0}}, self.read([[0, 200, "ballast", "sure"]]), self.TABLE))

    def test_a_trusted_reading_is_offered_and_gives_a_piece_for_what_differs_and_no_more(self):
        c = P.card(self.piece(), self.F, "near Anděl", self.read([[0, 80, "setts", "sure"], [80, 120, None, ""], [120, 200, "ballast", "sure"]]), self.TABLE, "7 April")
        self.assertEqual(c["options"][0], P.UNSURE)
        self.assertEqual(c["options"][7], "as read: open ballast 120-200 m; the rest stays, on both tracks")
        self.assertEqual(c["options"][1], "setts, as drawn, between the marks")   # (the place, so the key, it has on every card)
        self.assertIn("in 7 of 7", c["info"])
        self.assertEqual([ln["label"] for ln in c["lines"] if "label" in ln], ["built: setts", "read: setts", "read: open ballast"])
        es = P.exact(c, {"v": c["options"][7], "t": 1796601600000}, self.F)
        self.assertEqual([(e["id"], e["card"], e["style"], e["asRead"]) for e in es],
                         [(c["id"] + "-r1", c["id"], "ballast", True)])
        a, b = (self.F.xy(*q) for q in es[0]["between"])
        self.assertAlmostEqual(abs(float(b[0]) - float(a[0])), 80.0, delta=0.2)
        # (the other track ends sooner: the answer says how much of it lies beside what was read)
        short = {**self.piece(), "tracks": [LineString([(0, 0), (200, 0)]), LineString([(150, 3), (0, 3)])]}
        c = P.card(short, self.F, "x", self.read([[0, 200, "ballast", "sure"]]), self.TABLE)
        self.assertEqual(c["options"][7], "as read: open ballast, on both tracks (on the other 150 m of its 150, what lies beside it)")
        c = P.card({**short, "tracks": short["tracks"][::-1]}, self.F, "x", self.read([[0, 150, "ballast", "sure"]]), self.TABLE)     # (read on the shorter one)
        self.assertEqual(c["options"][7], "as read: open ballast, on both tracks (on the other 150 m of its 200, what lies beside it)")

    def test_a_doubtful_reading_is_said_and_not_offered(self):
        c = P.card(self.piece(), self.F, "near Anděl", self.read([[0, 200, "embedded", "sure"]]), self.TABLE)
        self.assertFalse(any(o.startswith(P.AS_READ) for o in c["options"]))
        self.assertIn("in 11 of 14", c["info"])
        c = P.card({**self.piece(), "by": {"user": 400.0}}, self.F, "near Anděl", self.read([[0, 200, "ballast", "sure"]]), self.TABLE, mine=[("mark-3", "setts", True, "")])
        self.assertFalse(any(o.startswith(P.AS_READ) for o in c["options"]))
        self.assertIn("mark-3 says setts", c["info"])
        self.assertEqual((c["how"], c["yours"], c["counter"]), ("marked", ["mark-3"], ["mark-3"]))
        # (an answer the build did not lay counts as much: the piece is a rule's. One that agrees is named beside the offer)
        c = P.card(self.piece(), self.F, "near Anděl", self.read([[0, 200, "ballast", "sure"]]), self.TABLE, mine=[("mark-3", "grass", True, "")])
        self.assertFalse(any(o.startswith(P.AS_READ) for o in c["options"]))
        c = P.card(self.piece(), self.F, "near Anděl", self.read([[0, 200, "ballast", "sure"]]), self.TABLE, mine=[("mark-3", "ballast", False, "to the bridge")])
        self.assertTrue(any(o.startswith(P.AS_READ) for o in c["options"]))
        self.assertIn('mark-3 says open ballast ("to the bridge")', c["info"])
        self.assertIn("on BOTH tracks", c["info"])
        # (what was read between two runs of a style only as paving, or not at all, is said)
        c = P.card(self.piece(), self.F, "near Anděl", self.read([[0, 200, "ballast", "sure"]], taken=[[20.0, 26.0, ""], [40.0, 41.5, ""], [60.0, 62.0, "paved"]]), self.TABLE)
        self.assertIn("Of it 60.0-62.0 m seen only as flat paving", c["info"])
        self.assertIn("Of it 20.0-26.0 m hidden", c["info"])
        c = P.card({**self.piece(), "style": "grass"}, self.F, "near Anděl", {**self.read([[0, 200, None, ""]]), "paved": 0.9}, self.TABLE)
        self.assertIn("flat paving, in shade, so not grass", c["info"])

    def test_two_pieces_of_one_place_get_ids_of_their_own(self):
        cs = [{"id": "piece-50.13279-14.45419", "place": [50.132791, 14.454191]}, {"id": "piece-50.13279-14.45419", "place": [50.132787, 14.454193]},
              {"id": "piece-50.10000-14.40000", "place": [50.1, 14.4]}]
        self.assertEqual(P.own_ids(cs), ["piece-50.13279-14.45419"])    # (said, not dropped in silence)
        self.assertEqual([c["id"] for c in cs], ["piece-50.132791-14.454191", "piece-50.132787-14.454193", "piece-50.10000-14.40000"])
        with self.assertRaises(SystemExit):
            P.own_ids([{"id": "a", "place": [50.1, 14.4]}, {"id": "a", "place": [50.1, 14.4]}])

    def test_an_answer_holds_for_the_piece_it_was_given_for(self):
        now = P.card(self.piece(), self.F, "near Anděl")        # (200 m of both tracks)
        ok = lambda info, v="grass": P.given_for(now, {"v": v, "info": info})  # noqa: E731
        self.assertTrue(ok(now["info"]))
        self.assertTrue(ok("near Anděl: 198 m of both tracks drawn as setts (scheme 198 m)."))   # (the words of the first sets)
        self.assertFalse(ok("near Anděl: 114 m of both tracks built as setts."))
        self.assertFalse(ok("near Anděl: 200 m of one track built as setts."))
        self.assertTrue(ok("near Anděl: 114 m of both tracks built as setts.", "grass" + P.PLACED))    # (its ends are its own)
        self.assertFalse(ok("near Anděl: 200 m of one track built as setts.", "grass" + P.PLACED))
        self.assertFalse(ok(""))
        self.assertTrue(ok("near Anděl: 200 m of both tracks (the shorter 199 m) built as setts."))
        self.assertFalse(ok("near Anděl: 200 m of both tracks (the shorter 150 m) built as setts."))

    def test_an_answer_of_the_maintainer_is_found_along_a_piece(self):
        ev = [{"id": "mark-3", "answer": "setts", "line": LineString([(-500, 0), (500, 0)])}, {"id": "far", "answer": "grass", "line": LineString([(0, 30), (200, 30)])},
              {"id": "ends-there", "answer": "grass", "line": LineString([(200, 0), (300, 0)])}, {"id": "switch", "answer": "border", "line": LineString([(0, 0), (200, 0)])}]
        at = lambda *runs: {i: no for i, _, no, _ in P.answers_at(self.piece(), ev, self.read(list(runs)) if runs else None)}  # noqa: E731
        self.assertEqual(at(), {"mark-3": False, "switch": False})
        self.assertEqual(at([0, 200, "setts", "sure"]), {"mark-3": False, "switch": True})     # (one style where the surface changes)
        self.assertEqual(at([0, 150, "setts", "sure"], [150, 200, "ballast", "sure"]), {"mark-3": True, "switch": False})
        self.assertEqual(at([0, 200, None, ""]), {"mark-3": False, "switch": False})           # (nothing read goes against nothing)
        # (only what an answer to the card would write counts: the answer lies on the stretch that is read as built)
        ev = [{"id": "half", "answer": "ballast", "line": LineString([(0, 3), (90, 3)])}, {"id": "whole", "answer": "none", "line": LineString([(80, 0), (120, 0)])},
              {"id": "kind", "answer": "paved", "line": LineString([(110, 0), (150, 0)])}, {"id": "word", "answer": "note", "line": LineString([(0, 0), (50, 0)]), "note": "here"}]
        self.assertEqual(at([0, 100, "setts", "sure"], [100, 200, "panels", "sure"]), {"half": False, "whole": True, "kind": False, "word": False})
        self.assertEqual(at([0, 200, "setts", "sure"])["half"], True)
        # (farther off than that, but the build would hold it here: tools/track_marks.py takes the tracks within 8 m of its points)
        ev = [{"id": "wide", "answer": "ballast", "line": LineString([(0, -6), (90, -6)]), "held": LineString([(0, 0), (90, 0)])}]
        self.assertEqual(at([0, 200, "setts", "sure"]), {"wide": True})
        self.assertEqual(P.answers_at(self.piece(), [{**ev[0], "answer": "border"}], self.read([[0, 200, "setts", "sure"]]))[0][:3], ("wide", "border", False))   # (a place on another track)

    def test_an_answer_that_names_one_track_says_nothing_of_the_one_beside_it(self):
        read = self.read([[0, 200, "setts", "sure"]])
        one = {**self.piece(), "tracks": self.piece()["tracks"][:1]}
        at = lambda y, **more: [no for *_, no, _ in P.answers_at(one, [{"id": "m", "answer": "grass", "line": LineString([(0, y), (200, y)]), **more}], read)]  # noqa: E731
        self.assertEqual((at(3), at(3, one=True), at(0, one=True)), ([True], [], [True]))

    def test_the_newest_answer_of_a_card_is_read_from_the_lines_and_the_citys_stores(self):
        import json
        import tempfile
        tmp = tempfile.mkdtemp()
        with open(os.path.join(tmp, "line9.json"), "w", encoding="utf-8") as f:
            json.dump({"items": {"a": {"kind": "track piece", "id": "piece-1", "v": "panels", "t": 5},
                                 "b": {"kind": "kerb", "id": "piece-1", "v": "wrong", "t": 9}}}, f)
        with open(os.path.join(tmp, "city.json"), "w", encoding="utf-8") as f:
            json.dump([{"kind": "track piece", "id": "piece-1", "v": "grass", "t": 7},
                       {"kind": "track piece", "id": "piece-gone", "v": "grass", "t": 8}], f)
        got, gone = P.answers_of(tmp, ["line9", "line17", "city"], {"piece-1": {}})
        self.assertEqual({k: v["v"] for k, v in got.items()}, {"piece-1": "grass"})
        self.assertEqual(gone, ["piece-gone"])    # (said, not dropped in silence)
        with open(os.path.join(tmp, "line17.json"), "w", encoding="utf-8") as f:
            json.dump([{"kind": "track piece", "id": "piece-1", "v": P.UNSURE, "t": 99}], f)
        got, _ = P.answers_of(tmp, ["line9", "line17", "city"], {"piece-1": {}})
        self.assertEqual(got["piece-1"]["v"], "grass")   # (not knowing, later and in another store, takes nothing back)

    def test_the_answer_as_a_verdict_on_its_class(self):
        self.assertTrue(P.verdict("setts", "setts"))
        self.assertFalse(P.verdict("setts", "embedded"))
        self.assertIsNone(P.verdict("setts", None))


class Sets(unittest.TestCase):
    """The sets as they lie in reports/review/: what an answer to them can and cannot do."""

    @classmethod
    def setUpClass(cls):
        import json
        folder = os.path.join(P.ROOT, "reports", "review")
        cls.sets = {}
        for n in sorted(os.listdir(folder)):
            if n.startswith("track-pieces-") or n == "city-track-pieces.json":
                with open(os.path.join(folder, n), encoding="utf-8") as f:
                    cls.sets[n] = json.load(f)["findings"]
        with open(os.path.join(folder, "track-style-readings.json"), encoding="utf-8") as f:
            cls.table = json.load(f)["agreement"]
        cls.cards = [c for s in cls.sets.values() for c in s]

    def test_a_piece_is_asked_once(self):
        ids = [c["id"] for c in self.cards]
        self.assertGreater(len(ids), 100)
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_first_answer_writes_nothing_and_a_key_means_one_thing(self):
        # (a key is the answer's place in the list, on every version of the page)
        plain = [P.UNSURE, *P.STYLES, P.TRACKS_DIFFER, None, P.OTHER, *(n + P.PLACED for n in P.STYLES)]
        for c in self.cards:
            said = [o.removesuffix(f", {P.AS_DRAWN}") for o in c["options"]]
            self.assertTrue(said[7] == P.NOT_READ or said[7].startswith(P.AS_READ), c["id"])
            self.assertEqual([*said[:7], None, *said[8:]], plain, c["id"])

    def test_a_reading_is_offered_only_where_it_is_trusted_sure_and_against_no_answer(self):
        import style_reading as R
        n = 0
        for c in self.cards:
            writes = [q for q in c.get("read", ()) if q.get("write")]
            self.assertEqual(bool(writes), any(o.startswith(P.AS_READ) for o in c["options"]), c["id"])
            n += bool(writes)
            self.assertFalse(writes and c.get("counter"), c["id"])
            for q in writes:
                self.assertTrue(q["sure"] == "sure" and R.trusted(self.table, q["style"], q["sure"]) and q["style"] != c["style"], c["id"])
        self.assertGreater(n, 10)     # (15 since two readings settled most of them, #1545)


    @unittest.skipUnless(os.path.exists(os.path.join(P.ROOT, "data", "city.graph.json")), "no built city")
    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_every_easy_answer_names_the_maintainers_own_answers_there_and_goes_against_none(self):
        # (measured here from the cards' own points, not by `answers_at`)
        import style_reading as R
        M, F = P.track_marks, geo.Frame()
        _, _, T, read = P.load()
        graph, bad, n = (T, M.passes_of(T)), [], 0
        ev = [(e, e["line"].buffer(4.5, cap_style="flat").union(e["held"].buffer(0.3, cap_style="flat"))) for e in R.evidence(T, read("truth.json"), F, notes=True)]
        self.assertGreater(len(ev), 200)      # (with those only the review stores held, kept beside the calibration)
        for c in self.cards:
            for q in [r for r in c.get("read", ()) if r.get("write")]:
                for t in q["ends"]:
                    ln = LineString(M.one_track(*graph, [tuple(map(float, F.xy(*x))) for x in t]))
                    for e, band in ev:
                        if ln.intersection(band).length < 1.2:
                            continue
                        n += 1
                        fits = {"paved": R.PAVED, "not grass": ("ballast", *R.PAVED)}.get(e["answer"], (e["answer"],))
                        if e["id"] not in c.get("yours", ()) or e["answer"] not in ("border", "none", "note") and q["style"] not in fits:
                            bad.append((c["id"], q["style"], e["id"], e["answer"]))
        self.assertEqual(bad, [])
        self.assertGreater(n, 0)      # (3 since two readings settled the others, #1545)

    @unittest.skipUnless(os.path.exists(os.path.join(P.ROOT, "data", "city.graph.json")), "no built city")
    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_no_card_of_the_sets_writes_on_a_track_that_is_not_its_pieces(self):
        # (without its tracks named, an answer to a piece of one track was laid on every track within 8 m of its ends)
        M = P.track_marks
        T = P.load()[2]
        graph, bad, F = (T, M.passes_of(T)), [], geo.Frame()
        for c in self.cards:
            for q in [c, *(r for r in c.get("read", ()) if r.get("write"))]:
                for t in q["ends"]:
                    at = [tuple(map(float, F.xy(*x))) for x in t]
                    long = sum(hi - lo for a, b in zip(at, at[1:]) for v in M.stretch(*graph, a, b, reach=M.ONE).values() for lo, hi in v)
                    if long < 0.5 or q is not c and long > q.get("to", 1e9) - q.get("from", 0.0) + 5.0 or q is c and long > c["length"] * 1.1 + 5.0:
                        bad.append((c["id"], round(long, 1)))
        self.assertEqual(bad, [])


class Import(unittest.TestCase):
    def test_the_import_writes_the_answers_into_the_truth_file_and_names_its_reader(self):
        # (run end to end on files: it failed on the truth file's path the first time answers came, 2026-12-07)
        import json
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as root:
            for d in ("data", "reports/review", "reports/reviews"):
                os.makedirs(os.path.join(root, d))
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8", newline="\n") as f:
                f.write('{\n "readers": {\n  "trackStyles": "x"\n },\n "trackStyles": []\n}\n')
            cards = [{"id": "piece-a", "style": "panels", "by": "default", "between": [[50.0, 14.0], [50.001, 14.0]], "ends": [[[50.0, 14.0], [50.001, 14.0]]], "info": "x: 111 m of one track built as panels"},
                     {"id": "piece-b", "style": "setts", "by": "scheme", "between": [[50.1, 14.0], [50.101, 14.0]], "ends": [[[50.1, 14.0], [50.101, 14.0]]], "info": "x: 111 m of one track built as setts"},
                     {"id": "piece-c", "style": "setts", "by": "scheme", "between": [[50.2, 14.0], [50.201, 14.0]], "ends": [[[50.2, 14.0], [50.201, 14.0]]], "info": "x: 111 m of one track built as setts"}]
            with open(os.path.join(root, "reports", "review", "track-pieces-37.json"), "w", encoding="utf-8") as f:
                json.dump({"findings": cards}, f)
            store = {"items": {"a": {"kind": "track piece", "id": "piece-a", "v": "open ballast", "t": 1796600000000, "note": "by the depot", "info": cards[0]["info"]},
                               "c": {"kind": "track piece", "id": "piece-c", "v": "grass", "t": 1796600000000, "info": "x: 61 m of one track built as setts"},
                               "b": {"kind": "track piece", "id": "piece-b", "v": "unsure", "t": 1796600000000}}}
            with open(os.path.join(root, "reports", "reviews", "line37.json"), "w", encoding="utf-8") as f:
                json.dump(store, f)
            with mock.patch.object(P, "ROOT", root), mock.patch.object(geo, "Frame", Flat), mock.patch("builtins.print") as said:
                P.do_import(["37"], "reports/reviews")
                P.do_import(["37"], "reports/reviews")   # (a second run leaves the file as it is)
                with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                    t = json.load(f)
                # (the card written again with a reading, answered anew "as read": its pieces take the earlier one's place)
                cards[0].update(options=["as read: grass, setts"], read=[{"style": "grass", "write": True, "between": [[50.0, 14.0], [50.0005, 14.0]], "ends": []},
                                                                         {"style": "setts", "write": True, "between": [[50.0005, 14.0], [50.001, 14.0]], "ends": []}])
                with open(os.path.join(root, "reports", "review", "track-pieces-37.json"), "w", encoding="utf-8") as f:
                    json.dump({"findings": cards}, f)
                store["items"]["a"].update(v="as read: grass, setts", t=1796700000000)
                with open(os.path.join(root, "reports", "reviews", "line37.json"), "w", encoding="utf-8") as f:
                    json.dump(store, f)
                P.do_import(["37"], "reports/reviews")
            with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                again = json.load(f)
        self.assertEqual([(a["id"], a["style"]) for a in again["trackPieces"]["answers"]], [("piece-a-r0", "grass"), ("piece-a-r1", "setts")])
        self.assertEqual([(a["id"], a["style"], a["drawn"], a["note"]) for a in t["trackPieces"]["answers"]], [("piece-a", "ballast", "panels", "by the depot")])
        self.assertTrue(any("another length" in str(c) and "piece-c" in str(c) for c in said.call_args_list))   # (given for 61 m: named, not laid)
        self.assertTrue(any("piece-a writes ballast 111 m (its card: 111 m of one track)" in str(c) for c in said.call_args_list), said.call_args_list)
        self.assertIn("trackPieces", t["readers"])
        self.assertEqual(t["trackStyles"], [])


if __name__ == "__main__":
    unittest.main()
