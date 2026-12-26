# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/pole_review.py: the track no support of the overhead line is known along, a card a window, and the answers
into data/truth.json (#277), on a track of one edge.

    python -P -E tools/test_pole_review.py
"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pole_review as P  # noqa: E402
import ti_supports as T  # noqa: E402


class Frame:
    def to_jtsk(self, x, y):
        return -x - 740000.0, -y - 1040000.0


def sources(**kw):
    out = {k: np.zeros((0, 2)) for k in ("archive", "service", "osm", "lamp", "placed")}
    out.update({k: np.asarray(v, float).reshape(-1, 2) for k, v in kw.items()})
    return out


class Cards(unittest.TestCase):
    # (a track 400 m east from x 0, poles at both ends: the gap from 25 to 375 m, in the grid's squares of 140 m)
    lines = [shapely.LineString([(0, 10), (400, 10)])]

    def test_a_card_a_square_the_gap_passes_through(self):
        S = sources(archive=[(0, 12), (400, 12)], osm=[(150, 15)])
        st = T.gaps(self.lines, P.known({k: v for k, v in S.items() if k != "osm"}))
        self.assertEqual(st, [(0, 25.0, 375.0, 350.0)])
        c = P.cards(self.lines, st, S, Frame(), names=lambda x, y: "Test")
        self.assertEqual([q["x"] for q in c], [70.0, 210.0, 350.0])            # (the squares 0-140, 140-280, 280-420)
        self.assertEqual([q["id"] for q in c], ["poles@-740070,-1040070", "poles@-740210,-1040070", "poles@-740350,-1040070"])
        self.assertEqual([q["title"] for q in c], ["115 m near Test", "140 m near Test", "95 m near Test"])
        self.assertEqual(c[0]["place_options"], {P.POLES: "many"})
        first = {(m["x"], m["color"]) for m in c[0]["marks"]}
        self.assertEqual(first, {(0.0, P.COLORS["archive"]), (150.0, P.COLORS["osm"]), (25.0, P.COLORS["gap"])})
        # (the gap's track in each square, #1046: from its end at 25 m to the square's edge, through the next ones)
        self.assertEqual([[q["pts"] for q in k["lines"]] for k in c],
                         [[[[25.0, 10.0], [140.0, 10.0]]], [[[140.0, 10.0], [280.0, 10.0]]], [[[280.0, 10.0], [375.0, 10.0]]]])

    def test_a_track_under_a_roof_needs_no_support(self):
        hall = shapely.box(100, 0, 300, 20)
        covered = P.roofs(self.lines, [[]], [hall, shapely.box(1000, 1000, 1010, 1010)])
        st = T.gaps(self.lines, np.array([(0, 12), (400, 12)], float), covered=covered)
        self.assertEqual(st, [(0, 25.0, 100.0, 75.0), (0, 300.0, 375.0, 75.0)])   # (the hall's 200 m left out)
        covered = P.roofs(self.lines, [[[150.0, 250.0]]], [])                   # (a tunnel from 150 to 250 m)
        self.assertEqual(T.gaps(self.lines, np.array([(0, 12), (400, 12)], float), covered=covered), [(0, 25.0, 145.0, 120.0), (0, 255.0, 375.0, 120.0)])

    def test_the_surface_models_spikes_no_source_explains(self):
        from geo import ORIGIN
        S = sources(archive=[(0, 12), (400, 12)])
        c = P.cards(self.lines, T.gaps(self.lines, P.known(S)), S, Frame())
        seen = []

        def scan(box, log):
            seen.append(box)
            return [{"e": x + ORIGIN[0], "n": y + ORIGIN[1], "h": h} for x, y, h in
                    [(100, 15, 8.0), (1.5, 12, 9.0), (160, 5, 6.0), (220, 4, 7.0), (900, 4, 7.0)]]
        got = P.dsm_hints(c, S, np.array([(220.5, 4.0)]), scan=scan)
        self.assertEqual(seen, [[(0.0, 0.0, 140.0, 140.0), (140.0, 0.0, 280.0, 140.0), (280.0, 0.0, 420.0, 140.0)]])
        # (the one 1.5 m from the archive's pole is that pole; the one by a lamp of the archive is the lamp)
        self.assertEqual(got, {c[0]["id"]: [(100.0, 15.0, 8.0)], c[1]["id"]: [(160.0, 5.0, 6.0)]})

        def bars(box, log):
            o = np.array(ORIGIN)
            return [{"kind": k, "a": list(o + a), "b": list(o + b), "h": 6.0} for k, a, b in
                    [("bracket", (300, 4), (300, 14)), ("portal", (100, 0), (100, 20)), ("bracket", (900, 4), (900, 14))]]
        arms = P.bracket_hints(c, scan=bars)
        self.assertEqual(list(arms), [c[2]["id"]])                    # (a portal is no bracket; one outside every square)
        self.assertEqual(arms[c[2]["id"]][0]["a"], [ORIGIN[0] + 300, ORIGIN[1] + 4])

    def test_the_services_supports_that_carry_the_wire(self):
        class Plain:
            def from_jtsk(self, e, n):
                return e, n

        def ans(e, kind, owner, desc="n/a"):
            return {"e": e, "n": 0.0, "features": [{"layer": "sdil_st_ti_podp_zar", "podpernezarizeni_t": kind,
                                                    "nazevvlastnika": owner, "popisobjektu": desc}]}
        dpp, city = "Dopravní podnik hl. m. Prahy", "HLAVNÍ MĚSTO PRAHA"
        scan = {"found": {k: r for k, r in enumerate([
            ans(0.0, "sloup trakčního vedení", dpp, "sloup - 101"), ans(50.0, "sloup trakčního vedení", dpp, "sloup - 701"),
            ans(10.0, "sloup trakčního vedení", city), ans(90.0, "sloup trakčního vedení", city), ans(200.0, "hák", city)])}}
        got = sorted(P.service_points({}, Plain(), scan)[:, 0].tolist())
        self.assertEqual(got, [0.0, 50.0, 90.0])     # (the city's 10 m from DPP's is a lamp; the hook a lamp's span wire)

    def test_a_bridges_lamp_posts_carry_the_wire(self):
        lamps = np.array([(200, 14), (200, 80)], float)
        self.assertEqual(P.bridge_lamps(lamps, self.lines, [[[180.0, 260.0]]]).tolist(), [[200.0, 14.0]])
        self.assertEqual(len(P.bridge_lamps(lamps, self.lines, [[]])), 0)


class Photo(unittest.TestCase):
    """What two readers saw on the photos (#1545)."""

    @staticmethod
    def seen(*rows):
        return [dict(zip(("x", "y", "kind", "by", "sure"), r)) for r in rows]

    def test_a_support_both_saw_and_what_only_one_did(self):
        read = self.seen((10.0, 5.0, "mast", "A", "high"), (10.4, 5.0, "mast", "B", "medium"), (50.0, 5.0, "mast", "A", "high"),
                         (80.0, 5.0, "mast", "A", "high"), (80.1, 5.0, "mast", "A", "high"),              # (one reader twice is one reader)
                         (90.0, 5.0, "mast", "A", "high"), (90.1, 5.0, "mast", "B", "low"),               # (unsure: none)
                         (120.0, 5.0, "wall", "A", "high"), (120.0, 5.0, "wall", "B", "high"))            # (a building carries it: no pole)
        two, one = P.agreed(read)
        self.assertEqual(two, [(10.2, 5.0)])
        self.assertEqual(one, [(50.0, 5.0), (80.0, 5.0), (90.0, 5.0)])

    def test_a_fact_stands_where_none_is_known_by_the_track_and_at_the_archives_point(self):
        gap = shapely.LineString([(0, 0), (300, 0)])
        got = P.photo_facts([(10.0, 5.0), (50.0, 5.0), (100.0, 5.0), (150.0, 90.0)], np.array([[11.0, 5.0]]), np.array([[50.5, 5.0]]),
                            gap, Frame(), "read")
        self.assertEqual([(q["x"], q["y"]) for q in got], [(50.5, 5.0), (100.0, 5.0)])   # (the first known, the last too far off)
        self.assertIn("archive", got[0]["how"])
        self.assertEqual(got[1]["id"], "poles@-740070,-1040070")


class Import(unittest.TestCase):
    def test_the_newest_answer_of_each_card_into_the_truth(self):
        with tempfile.TemporaryDirectory() as root:
            for d in ("data", os.path.join("reports", "review"), os.path.join("reports", "reviews")):
                os.makedirs(os.path.join(root, d))
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump({"readers": {}, "tractionPoles": {"note": "n", "poles": [{"id": "poles@a", "x": 1, "y": 1, "source": "old"}],
                                                            "walls": []}}, f, indent=1)
            cards = [{"id": "poles@a", "x": 70.0, "y": 70.0}, {"id": "poles@b", "x": 210.0, "y": 70.0},
                     {"id": "poles@c", "x": 350.0, "y": 70.0}, {"id": "poles@d", "x": 490.0, "y": 70.0}]
            with open(os.path.join(root, P.SET), "w", encoding="utf-8") as f:
                json.dump({"findings": cards}, f)
            items = {"1": {"kind": P.KIND, "id": "poles@a", "v": P.POLES, "t": 2, "px": 60, "py": 65, "pts": [[60, 65], [95.5, 66]]},
                     "2": {"kind": P.KIND, "id": "poles@a", "v": P.UNSURE, "t": 1},
                     "3": {"kind": P.KIND, "id": "poles@b", "v": P.WALLS, "t": 1},
                     "4": {"kind": P.KIND, "id": "poles@c", "v": P.POLES, "t": 1, "px": 300, "py": 70},   # (one point: held)
                     "5": {"kind": "other", "id": "poles@d", "v": P.WALLS, "t": 1}}
            with open(os.path.join(root, "reports", "reviews", "line17.json"), "w", encoding="utf-8") as f:
                json.dump({"items": items}, f)
            P.do_import(root=root)
            with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                t = json.load(f)
            sec, readers = t["tractionPoles"], t["readers"]
        self.assertEqual([(q["id"], q["x"], q["y"]) for q in sec["poles"]], [("poles@a", 60.0, 65.0), ("poles@a", 95.5, 66.0)])
        self.assertEqual([(q["id"], q["x"]) for q in sec["walls"]], [("poles@b", 210.0)])
        self.assertEqual(sec["note"], "n")
        self.assertEqual(readers, {"tractionPoles": P.READER})

    def test_points_taken_away(self):
        # (#1046: an answer placing again from its saved points drops one; another card's answer takes away a pole an
        # earlier answer of a neighbour placed; every point taken away saves no poles, and is no held answer)
        with tempfile.TemporaryDirectory() as root:
            for d in ("data", os.path.join("reports", "review"), os.path.join("reports", "reviews")):
                os.makedirs(os.path.join(root, d))
            old = [{"id": "poles@a", "x": 60.0, "y": 65.0, "source": "old"}, {"id": "poles@a", "x": 95.5, "y": 66.0, "source": "old"},
                   {"id": "poles@c", "x": 300.0, "y": 70.0, "source": "old"}]
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump({"readers": {}, "tractionPoles": {"note": "n", "poles": old, "walls": []}}, f, indent=1)
            cards = [{"id": "poles@a", "x": 70.0, "y": 70.0}, {"id": "poles@b", "x": 210.0, "y": 70.0}, {"id": "poles@c", "x": 350.0, "y": 70.0}]
            with open(os.path.join(root, P.SET), "w", encoding="utf-8") as f:
                json.dump({"findings": cards}, f)
            items = {"1": {"kind": P.KIND, "id": "poles@b", "v": P.POLES, "t": 3, "px": 200, "py": 70, "pts": [[200, 70]],
                           "rm": [[95.5, 66.0]]},
                     "2": {"kind": P.KIND, "id": "poles@c", "v": P.POLES, "t": 3, "pts": []}}
            with open(os.path.join(root, "reports", "reviews", "line17.json"), "w", encoding="utf-8") as f:
                json.dump({"items": items}, f)
            P.do_import(root=root)
            with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                sec = json.load(f)["tractionPoles"]
        self.assertEqual([(q["id"], q["x"], q["y"]) for q in sec["poles"]], [("poles@a", 60.0, 65.0), ("poles@b", 200.0, 70.0)])
        self.assertEqual(P.facts_of(cards[2], {"v": P.POLES, "pts": []}, "s"), {"poles": [], "rm": []})

    def test_a_corrected_pole_stays_corrected(self):
        # (#1234: a pole placed on a raised deck, set back by what the photo shifts it: its answer imported again keeps it)
        old = [{"id": "poles@a", "x": 60.0, "y": 66.9, "poleWas": [60.0, 65.0], "source": "corrected"}, {"id": "poles@a", "x": 9.0, "y": 9.0}]
        new = [{"id": "poles@a", "x": 60.0, "y": 65.0}, {"id": "poles@a", "x": 80.0, "y": 65.0}, {"id": "poles@b", "x": 60.0, "y": 65.0}]
        self.assertEqual(P.corrected(new, old), [old[0], new[1], new[2]])
        # (and a confirmed mark taken out since stays out, of its own card alone)
        self.assertEqual(P.corrected(new, old, none=[{"id": "poles@a", "x": 80.0, "y": 65.0}, {"id": "poles@c", "x": 60.0, "y": 65.0}]), [old[0], new[2]])

    def test_a_pole_placed_twice_or_on_a_known_support(self):
        # (#277: neighbours' squares overlap on the page's photo, so one pole was placed in two cards; a click on a
        # white mark placed a pole on the archive's own. Two poles of one card 2.26 m apart stay: a pair in a depot)
        poles = [{"id": "poles@a", "x": 100.0, "y": 10.0}, {"id": "poles@a", "x": 102.26, "y": 10.0},
                 {"id": "poles@a", "x": 50.0, "y": 10.0}, {"id": "poles@b", "x": 101.0, "y": 11.0},
                 {"id": "poles@b", "x": 140.0, "y": 10.0}, {"id": "poles@b", "x": 200.2, "y": 10.3}]
        kept, dropped = P.dedupe(poles, {"osm": np.array([[50.0, 10.5]]), "archive": np.array([[200.0, 10.0]])})
        self.assertEqual([(q["id"], q["x"], q.get("on")) for q in kept],
                         [("poles@a", 100.0, None), ("poles@a", 102.26, None), ("poles@a", 50.0, None),   # (OSM's: a check only)
                          ("poles@b", 140.0, None), ("poles@b", 200.2, "archive")])
        self.assertEqual([(q["x"], why) for q, why in dropped], [(101.0, "placed in poles@a too")])


if __name__ == "__main__":
    unittest.main()
