# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track between two style borders as pieces and cards (tools/style_pieces.py, #1114):
python -P -E tools/test_style_pieces.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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


class Cards(unittest.TestCase):
    F = geo.Frame()

    def piece(self):
        T = tracks([(0, 0, 200, 0), (200, 3, 0, 3)], [])
        return P.pieces(T, [[[0.0, 200.0, "setts", "scheme"]], [[0.0, 150.0, "setts", "scheme"], [150.0, 200.0, "setts", "junction"]]])[0]

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_card_offers_the_style_as_drawn_and_every_style_with_its_ends_placed(self):
        c = P.card(self.piece(), self.F, "near Anděl")
        self.assertEqual(c["options"][:2], [P.UNSURE, "setts, as drawn, between the marks"])   # (the first writes nothing)
        self.assertEqual(c["options"][2:6], ["asphalt (embedded)", "panels", "grass", "open ballast"])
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

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_an_answer_is_an_exact_piece_between_the_cards_ends_or_the_two_placed(self):
        c = P.card(self.piece(), self.F, "near Anděl")
        e = P.exact(c, {"v": "setts, as drawn, between the marks", "t": 1796601600000}, self.F)[0]
        self.assertEqual((e["style"], e["between"], e.get("placed"), e["drawn"], e["by"]), ("setts", c["between"], None, "setts", "scheme"))
        self.assertIn("2026-12-07", e["source"])
        e = P.exact(c, {"v": "grass, its two ends placed", "px": 20.0, "py": 1.0, "px2": 120.0, "py2": 1.5, "note": "to the crossing"}, self.F)[0]
        self.assertEqual((e["style"], e["placed"], e["note"]), ("grass", True, "to the crossing"))
        a, b = (self.F.xy(*q) for q in e["between"])
        self.assertAlmostEqual(float(a[0]), 20.0, delta=0.05)
        self.assertAlmostEqual(float(b[0]), 120.0, delta=0.05)
        self.assertEqual(P.exact(c, {"v": "asphalt (embedded)"}, self.F)[0]["style"], "embedded")
        self.assertEqual(P.exact(c, {"v": "open ballast"}, self.F)[0]["style"], "ballast")
        for v in ("unsure", P.UNSURE, P.TRACKS_DIFFER, "grass, its two ends placed", "as read: grass"):   # (points that never came; a reading the card has not)
            self.assertEqual(P.exact(c, {"v": v}, self.F), [])

    TABLE = [["ballast", "ballast", "sure", 7], ["embedded", "embedded", "sure", 11], ["setts", "embedded", "sure", 3]]

    def read(self, runs, **more):
        import style_reading as R
        how, sure = R.outcome("setts", runs)
        return {"track": 0, "runs": runs, "paved": 0.0, "outcome": how, "sure": sure, **more}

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
        self.assertEqual(P.group(mine, self.read([[0, 200, "ballast", "sure"]]), self.TABLE), "offered")
        self.assertIsNone(P.group({**p, "by": {"piece": 400.0}}, self.read([[0, 200, "ballast", "sure"]]), self.TABLE))

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_trusted_reading_is_offered_and_gives_a_piece_for_each_style_seen(self):
        c = P.card(self.piece(), self.F, "near Anděl", self.read([[0, 80, "setts", "sure"], [80, 120, None, ""], [120, 200, "ballast", "sure"]]), self.TABLE, "7 April")
        self.assertEqual(c["options"][0], P.UNSURE)
        self.assertEqual(c["options"][1], "as read: setts 0-80 m, open ballast 120-200 m")
        self.assertIn("in 7 of 7", c["info"])
        self.assertEqual([ln["label"] for ln in c["lines"] if "label" in ln], ["built: setts", "read: setts", "read: open ballast"])
        es = P.exact(c, {"v": c["options"][1], "t": 1796601600000}, self.F)
        self.assertEqual([(e["id"], e["card"], e["style"], e["asRead"]) for e in es],
                         [(c["id"] + "-r0", c["id"], "setts", True), (c["id"] + "-r1", c["id"], "ballast", True)])
        a, b = (self.F.xy(*q) for q in es[1]["between"])
        self.assertAlmostEqual(abs(float(b[0]) - float(a[0])), 80.0, delta=0.2)

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_doubtful_reading_is_said_and_not_offered(self):
        c = P.card(self.piece(), self.F, "near Anděl", self.read([[0, 200, "embedded", "sure"]]), self.TABLE)
        self.assertFalse(any(o.startswith(P.AS_READ) for o in c["options"]))
        self.assertIn("in 11 of 14", c["info"])
        c = P.card({**self.piece(), "style": "grass"}, self.F, "near Anděl", {**self.read([[0, 200, None, ""]]), "paved": 0.9}, self.TABLE)
        self.assertIn("flat paving, in shade, so not grass", c["info"])

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_sweep_confirms_the_pieces_one_photo_shows_and_no_longer_one(self):
        T = tracks([(0, 0, 50, 0), (50, 0, 100, 0), (100, 0, 400, 0)], [(0, 1, 1, 0), (1, 1, 2, 0)])
        ps = sorted(P.pieces(T, [[[0.0, 50.0, "setts", "scheme"]], [[0.0, 50.0, "grass", "list"]], [[0.0, 300.0, "ballast", "lidar"]]]),
                    key=lambda p: p["tracks"][0].bounds[0])
        made = {}
        for p in ps:
            c = P.card(p, self.F, "near Anděl")
            made[c["id"]] = (p, c)
        ids = list(made)
        got = P.sweeps(list(zip((0.0, 50.0, 100.0), ids)), made)
        self.assertEqual(got, [(0.0, ids[:2]), (100.0, [ids[2]])])
        s = P.sweep(ids[:2], made, self.F, "near Anděl")
        self.assertEqual(s["options"][0], P.UNSURE)
        self.assertEqual([(e["id"], e["style"], e["sweep"]) for e in P.exact(s, {"v": P.ALL}, self.F)], [(ids[0], "setts", s["id"]), (ids[1], "grass", s["id"])])
        for v in (P.UNSURE, P.SOME):
            self.assertEqual(P.exact(s, {"v": v}, self.F), [])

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
        got = P.answers_of(tmp, ["line9", "line17", "city"], {"piece-1": {}})
        self.assertEqual({k: v["v"] for k, v in got.items()}, {"piece-1": "grass"})

    def test_the_answer_as_a_verdict_on_its_class(self):
        self.assertTrue(P.verdict("setts", "setts"))
        self.assertFalse(P.verdict("setts", "embedded"))
        self.assertIsNone(P.verdict("setts", None))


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
            cards = [{"id": "piece-a", "style": "panels", "by": "default", "between": [[50.0, 14.0], [50.001, 14.0]]},
                     {"id": "piece-b", "style": "setts", "by": "scheme", "between": [[50.1, 14.0], [50.101, 14.0]]}]
            with open(os.path.join(root, "reports", "review", "track-pieces-37.json"), "w", encoding="utf-8") as f:
                json.dump({"findings": cards}, f)
            store = {"items": {"a": {"kind": "track piece", "id": "piece-a", "v": "open ballast", "t": 1796600000000, "note": "by the depot"},
                               "b": {"kind": "track piece", "id": "piece-b", "v": "unsure", "t": 1796600000000}}}
            with open(os.path.join(root, "reports", "reviews", "line37.json"), "w", encoding="utf-8") as f:
                json.dump(store, f)
            with mock.patch.object(P, "ROOT", root), mock.patch.object(geo, "Frame", lambda: None), mock.patch("builtins.print"):
                P.do_import(["37"], "reports/reviews")
                P.do_import(["37"], "reports/reviews")   # (a second run leaves the file as it is)
                with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                    t = json.load(f)
                # (the card written again with a reading, answered anew "as read": its pieces take the earlier one's place)
                cards[0].update(options=["as read: grass, setts"], read=[{"style": "grass", "between": [[50.0, 14.0], [50.0005, 14.0]]},
                                                                         {"style": "setts", "between": [[50.0005, 14.0], [50.001, 14.0]]}])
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
        self.assertIn("trackPieces", t["readers"])
        self.assertEqual(t["trackStyles"], [])


if __name__ == "__main__":
    unittest.main()
