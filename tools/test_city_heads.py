# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tram heads where they stand (tools/city_heads.py, #1035): python -P -E tools/test_city_heads.py.

Made-up points in metres round a head on a straight track along x: the pole in the window, the right side first;
the crossings a head guards along a route to past its junction's middle; an answer made a fact, kept or against."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_heads as ch  # noqa: E402
import review_rule  # noqa: E402
import street_heads as sh  # noqa: E402
from test_ties import other_order  # noqa: E402


def tree(pts):
    P = np.asarray(pts, float).reshape(-1, 2)
    return P, [("signal", f"p{i}") for i in range(len(P))], shapely.STRtree(shapely.points(P))


class Net:
    """Straight edges along x, each 200 m."""
    length = [200.0, 200.0, 200.0]

    def at(self, e, m):
        return (200.0 * e + m, 0.0)

    def heading(self, e, m):
        return (1.0, 0.0)


class Pole(unittest.TestCase):
    def test_the_survey_point_nearest_the_spot_else_the_spot(self):
        # (the tram at (0, 0) runs +x, its right is -y: the spot 5.5 m on, 3.4 m right is (5.5, -3.4))
        self.assertEqual(ch.spot(0, 0, 1, 0), (5.5, -3.4))
        # (a point 2 m from the spot on the right, one nearer the head's place, one on the left, one on the track)
        P, ids, t = tree([(7, -4.5), (0.5, -3), (5.5, 3.4), (5.5, -0.2)])
        self.assertEqual(ch.pole_of(0, 0, 1, 0, P, t), ("survey", 0, [7.0, -4.5]))
        # (none on the right within REACH m of it or within OUT_MAX m out: a pole of its own at the spot, or at the
        # footway's crossing it guards 9 m on)
        P, ids, t = tree([(5.5, 3.4), (6, -8), (20, -3)])
        self.assertEqual(ch.pole_of(0, 0, 1, 0, P, t), ("rule", None, [5.5, -3.4]))
        self.assertEqual(ch.pole_of(0, 0, 1, 0, P, t, 9.0), ("crossing", None, [9.0, -3.4]))


class OnePlace(unittest.TestCase):
    def test_of_two_survey_points_at_one_place_the_first_whatever_the_trees_order(self):
        # (#1618: walk@r697456472>0's pole was dtmp:969446 on one machine and dtmp:349538 on another, both at -199.05, 549.75)
        P = np.array([[7.0, -4.5], [30.0, 0.0], [7.0, -4.5], [7.0, -4.5]])
        for order in (contextlib.nullcontext, other_order):
            with order():
                t = sh.survey_tree(P)
                self.assertEqual(ch.pole_of(0, 0, 1, 0, P, t), ("survey", 0, [7.0, -4.5]))
                self.assertEqual(sh.survey_near(t, P, 7.0, -4.0, 2.0), (0, [7.0, -4.5]))


class Guards(unittest.TestCase):
    def test_the_crossings_ahead_to_past_the_junctions_middle(self):
        # (the head at edge 0 m 150 running +; the route on over edges 0 and 1; the junction's middle at edge 1 m 10:
        # it guards the crossings from 150 on to 25 m past that, on both edges; not one behind it nor one far on)
        rec = {"at": [0, 150.0], "dir": 1, "cross": [1, 10.0]}
        routes_on = {(0, 1): [[(0, 1, 0.0, 200.0), (1, 1, 0.0, 200.0), (2, 1, 0.0, 200.0)]]}
        crossings_on = {0: [(140.0, 0), (160.0, 1), (195.0, 2)], 1: [(20.0, 3), (34.0, 4), (80.0, 5)]}
        got = ch.guarded(rec, Net(), routes_on, crossings_on)
        self.assertEqual(sorted((k, round(v)) for k, v in got.items()), [(1, 10), (2, 45), (3, 70), (4, 84)])
        # (no route through it: along its own edge, GUARD_NONE m: the one 10 m on, not the one 45 m on)
        got = ch.guarded({"at": [0, 150.0], "dir": 1}, Net(), {}, crossings_on)
        self.assertEqual(sorted(got), [1])

    def test_an_approach_answer_is_its_clicked_heads_or_as_drawn(self):
        # (#1234: tramHeadPlaces, the heads clicked where they stand as lat/lon; "as drawn" kept as such)
        c = {"id": "approach-1", "near": [50.1, 14.4], "toward": [1.0, 0.0], "nodes": [9], "heads": ["9@2+"], "stops": [],
             "options": [ch.AS_DRAWN, ch.HEADS_AT, ch.UNSURE]}
        ll = lambda xs, ys: ([x / 100 for x in xs], [y / 100 for y in ys])  # noqa: E731
        got = ch.approach_fact(c, {"v": ch.HEADS_AT, "pts": [[10.0, 20.0, 1.5], [30.0, 40.0]]}, "2026-12-12", ll)
        self.assertEqual((got["poles"], got["nodes"], got["toward"]), ([[0.1, 0.2], [0.3, 0.4]], [9], [1.0, 0.0]))
        self.assertTrue(ch.approach_fact(c, {"v": ch.AS_DRAWN}, "2026-12-12", ll)["asDrawn"])
        self.assertEqual(ch.approach_fact(c, {"v": ch.HEADS_AT, "pts": []}, "2026-12-12", ll), "no head clicked")
        self.assertEqual(ch.approach_fact(c, {"v": ch.UNSURE}, "2026-12-12", ll), "unsure")

    def test_a_joined_head_lets_trams_out_by_each_of_its_legs(self):
        # (#1234: two heads joined into one before their switch, city_placement.one_head: the routes by the other leg
        # pass that leg's junction, and leave by it)
        rec = {"at": [0, 150.0], "dir": 1, "cross": [1, 10.0], "merged": ["9@2+"],
               "ways": [{"leg": 4, "cross": [2, 10.0]}]}
        routes_on = {(0, 1): [[(0, 1, 0.0, 200.0), (1, 1, 0.0, 200.0)], [(0, 1, 0.0, 200.0), (2, 1, 0.0, 200.0)]]}
        self.assertEqual(ch.exits_of(rec, Net(), routes_on), [[1, 1], [2, 1]])
        self.assertEqual(ch.exits_of(dict(rec, merged=[]), Net(), routes_on), [[1, 1]])
        # (#1399: a lone head moved before its switch, its routes by both legs: the same)
        self.assertEqual(ch.exits_of(dict(rec, merged=[], rule="beforeSwitch"), Net(), routes_on), [[1, 1], [2, 1]])


class Answers(unittest.TestCase):
    def setUp(self):
        self.res = {"net": Net(), "heads": [{"id": "5@0+", "at": [0, 100.0], "dir": 1}]}
        self.card = {"id": "5@0+", "node": 5, "edge": 0, "dir": 1, "toward": [1.0, 0.0], "x": 100.0, "y": 0.0,
                     "class": "survey", "pole": [104.0, -3.0], "options": [ch.RIGHT, ch.ELSE, ch.NONE_HERE, ch.UNSURE]}

    def test_an_answer_is_a_fact_kept_or_against_its_rule(self):
        f = ch.fact(self.card, {"v": ch.RIGHT}, "2026-12-06", self.res)
        self.assertEqual((f["pole"], f["head"], f["poleKept"], f["poleClass"]), ([104.0, -3.0], True, True, "survey"))
        # (placed 2.2 m from the rule's pole: kept; 16 m: against)
        self.assertTrue(ch.fact(self.card, {"v": ch.ELSE, "px": 106.0, "py": -2.0}, "d", self.res)["poleKept"])
        f = ch.fact(self.card, {"v": ch.ELSE, "px": 90.0, "py": 6.0}, "d", self.res)
        self.assertEqual((f["pole"], f["poleKept"]), ([90.0, 6.0], False))
        # (onto #1068's fact of the head: its answer and stop line kept, the pole the newer answer's)
        old = {"id": "5@0+", "head": True, "at": [98.0, 0.0], "pole": [101.0, -3.0], "class": "mapped", "answer": "wrong"}
        m = ch.merged(old, f)
        self.assertEqual((m["class"], m["answer"], m["at"], m["pole"], m["poleKept"]), ("mapped", "wrong", [98.0, 0.0], [90.0, 6.0], False))
        f = ch.fact(self.card, {"v": ch.NONE_HERE}, "d", self.res)
        self.assertEqual((f["head"], f["poleKept"], "pole" in f), (False, False, False))
        self.assertFalse(ch.merged(old, f)["head"])
        self.assertEqual(ch.fact(self.card, {"v": ch.ELSE}, "d", self.res), "its head was not placed")
        self.assertEqual(ch.fact(self.card, {"v": ch.UNSURE}, "d", self.res), "unsure")

    def test_the_verdicts_are_the_rule_as_it_is_now_against_the_answered_pole(self):
        heads = [{"id": "5@0+", "fact": "5@0+", "_rule": ("survey", [104.0, -3.0])},
                 {"id": "6@1+", "fact": "6@0+", "_rule": ("rule", [5.5, -3.4])}, {"id": "7@0+", "_rule": ("rule", [0.0, 0.0])}]
        truth = {"tramSignals": {"facts": [{"id": "5@0+", "pole": [105.0, -2.0]}, {"id": "6@0+", "pole": [15.0, -3.4]}]}}
        self.assertEqual(ch.verdicts({"heads": heads}, truth), {"5@0+": True, "6@1+": False})

    def test_a_head_finds_its_fact_by_key_by_the_way_it_runs_or_where_it_was_placed(self):
        east, north = [1.0, 0.0], [0.0, 1.0]
        a = {"id": "5@0+", "node": 5, "toward": north, "head": True, "at": [0.0, 0.0]}
        b = {"id": "5@3+", "node": 5, "toward": east, "head": True, "at": [50.0, 0.0]}
        c = {"id": "8@9-", "node": 8, "toward": east, "head": True, "at": [200.0, 0.0]}
        facts = {5: [a, b], 8: [c]}
        self.assertIs(ch.fact_of(facts, "5@3+", 5, 0.0, 0.0, 0.0, 1.0, False), b)    # (its key first)
        # (the placement stood it on another edge since the answer: the node and the way the tram runs)
        self.assertIs(ch.fact_of(facts, "5@4+", 5, 0.0, 0.0, 0.0, 1.0, False), a)
        self.assertIs(ch.fact_of(facts, "5@4-", 5, 0.0, 0.0, 1.0, 0.0, False), b)
        self.assertIsNone(ch.fact_of(facts, "5@4-", 5, 0.0, 0.0, -1.0, 0.0, False))
        # (a placed head under a nearer node's id: the fact whose stop line it stands on, running its way)
        self.assertIs(ch.fact_of(facts, "9@2-", 9, 200.5, 0.0, 1.0, 0.0, True), c)
        self.assertIsNone(ch.fact_of(facts, "9@2-", 9, 200.5, 0.0, -1.0, 0.0, True))
        self.assertIsNone(ch.fact_of(facts, "9@2-", 9, 203.0, 0.0, 1.0, 0.0, True))
        self.assertIsNone(ch.fact_of(facts, "9@2-", 9, 200.5, 0.0, 1.0, 0.0, False))


    def test_a_car_cards_stop_line_answer_places_the_line_then_the_head(self):
        c = {"id": "car@7+>9", "head_kind": "car", "class": "car/edge", "x": 0.0, "y": -16.0, "pole": [4.6, -14.0],
             "options": [ch.RIGHT, ch.ELSE, ch.STOP_ELSE, ch.NONE_HERE, ch.UNSURE]}
        # (the second click the head on its arm: its pole the card's, within sh.ARM m; beyond, the build finds one)
        f = ch.street_fact(c, {"v": ch.STOP_ELSE, "px": 0.2, "py": -9.0, "px2": 4.0, "py2": -7.5}, "d")
        self.assertEqual((f["stop"], f["arm"], f["pole"], f["stopKept"], f["kept"]),
                         ([0.2, -9.0], [4.0, -7.5], [4.6, -14.0], False, False))
        f = ch.street_fact(c, {"v": ch.STOP_ELSE, "px": 0.0, "py": -16.5, "px2": -6.0, "py2": -2.0}, "d")
        self.assertEqual((f["arm"], "pole" in f, f["stopKept"], f["kept"]), ([-6.0, -2.0], False, True, False))
        self.assertEqual(ch.street_fact(c, {"v": ch.STOP_ELSE, "px": 0.2, "py": -9.0}, "d"),
                         "its stop line and its head were not both placed")
        f = ch.street_fact(c, {"v": ch.RIGHT}, "d")
        self.assertEqual(("stop" in f, f["kept"]), (False, True))


class WalkAnswers(unittest.TestCase):
    def test_a_segment_card_answers_both_its_heads(self):
        c = {"id": "walk@r2", "heads": ["walk@r2>0", "walk@r2>1"], "poles": [[0.0, -3.0], [0.0, 3.0]],
             "class": "walk/end", "x": 0.0, "y": 0.0,
             "marks": [{"x": 0.0, "y": -2.0, "label": "end A"}, {"x": 0.0, "y": 2.0, "label": "end B"}]}
        a, b = ch.street_fact(c, {"v": ch.WALK_ELSE, "px": 0.5, "py": -3.5, "px2": 0.0, "py2": 3.0}, "d")
        self.assertEqual((a["id"], a["pole"], a["kept"], b["id"], b["pole"], b["kept"]),
                         ("walk@r2>0", [0.5, -3.5], True, "walk@r2>1", [0.0, 3.0], True))
        # (clicked B's head first: each click is its nearer end's)
        a, b = ch.street_fact(c, {"v": ch.WALK_ELSE, "px": 0.0, "py": 3.0, "px2": 0.5, "py2": -3.5}, "d")
        self.assertEqual((a["pole"], b["pole"]), ([0.5, -3.5], [0.0, 3.0]))
        self.assertEqual([f["head"] for f in ch.street_fact(c, {"v": ch.WALK_NONE}, "d")], [False, False])
        self.assertEqual(ch.street_fact(c, {"v": ch.WALK_SEG, "note": "to the island"}, "d"),
                         "the segment drawn wrong: to the island")
        self.assertEqual(ch.street_fact(c, {"v": ch.WALK_ELSE, "px": 0.5, "py": -3.5}, "d"),
                         "its two heads were not both placed")



class NamedPlaces(unittest.TestCase):
    def test_the_named_places_go_into_the_set_and_its_counts_hold(self):
        a, b, c = sorted(ch.STREET_PLACES)[:3]
        street = ch.sg.CLASSES.index("residential")
        head = lambda i, cls: {"id": i, "kind": "car", "ctl": "j1", "_app": (0, 1), "_rule": (cls, [0, 0])}  # noqa: E731
        res = {"cars": [head(a, "edge"), head(b, "edge"), head(c, "survey"), head("car@1+>2", "edge")], "walkers": [],
               "points": np.array([[3.0, 4.0], [90.0, 0.0]]), "R": mock.Mock(edges=[{"cls": street}])}
        part = "car/edge/minor"
        classes = [{"class": "car/edge", "rule": "r", "members": 3, "splitBy": "street", "into": [part]},
                   {"class": part, "rule": "r", "members": 3, "answered": 0, "cards": 1, "byRule": 0, "later": 2},
                   {"class": "car/survey", "rule": "r", "members": 1, "answered": 0, "cards": 0, "byRule": 1}]
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "reports", "review", ch.STREET_SET)
            os.makedirs(os.path.dirname(path))
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"classes": classes, "findings": [{"id": a, "class": part, "old": 1},
                                                            {"id": "walk@9", "class": part, "old": 1}]}, fh)
            card = lambda res, h, cls, n: {"id": h["id"], "class": cls, "info": f"{n}", "marks": [{"x": 0.0, "y": 0.0}]}  # noqa: E731
            with mock.patch.object(ch, "street_card", card), contextlib.redirect_stdout(io.StringIO()):
                ch.write_street_places(res, root)
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        self.assertEqual(review_rule.check(doc), [])
        self.assertEqual(doc["classes"], classes)
        self.assertEqual([(f["id"], f["class"], f.get("named")) for f in doc["findings"]],
                         [(a, part, None), ("walk@9", part, None), (b, part, True), (c, "car/survey", True)])
        self.assertEqual(doc["findings"][1], {"id": "walk@9", "class": part, "old": 1})    # (another card, as it was)
        self.assertEqual([(m["x"], m["y"]) for m in doc["findings"][0]["marks"][1:]], [(3.0, 4.0)])    # (within SURVEY_SHOWN)


class SharePoles(unittest.TestCase):
    def test_a_head_stands_on_a_pole_trusted_as_much_or_more_within_reach(self):
        # (Kobylisy: the tram head's placed pole and the walkers' heads' rule's 0.25 m apart; a car head's survey pole
        # with a walkers' rule's 1.2 m off; two survey poles 1 m apart stay; a rule's 2 m off stays its own)
        hs = [{"id": "t", "kind": "tram", "pole": [0.0, 0.0], "poleSrc": "fact"},
              {"id": "w1", "kind": "walk", "pole": [0.0, 0.25], "poleSrc": "rule"},
              {"id": "w2", "kind": "walk", "pole": [0.0, 0.25], "poleSrc": "rule"},
              {"id": "c", "kind": "car", "pole": [50.0, 0.0], "poleSrc": "survey", "poleId": "s1", "poleKind": "signal"},
              {"id": "w3", "kind": "walk", "pole": [51.2, 0.0], "poleSrc": "rule"},
              {"id": "c2", "kind": "car", "pole": [50.0, 1.0], "poleSrc": "survey", "poleId": "s2", "poleKind": "signal"},
              {"id": "w4", "kind": "walk", "pole": [100.0, 0.0], "poleSrc": "rule"},
              {"id": "w5", "kind": "walk", "pole": [102.0, 0.0], "poleSrc": "rule"}]
        moved = []
        self.assertEqual(ch.share_poles(hs, moved.append), 3)
        by = {h["id"]: h for h in hs}
        self.assertEqual([h["id"] for h in moved], ["w1", "w2", "w3"])
        self.assertEqual((by["w1"]["pole"], by["w1"]["poleSrc"]), ([0.0, 0.0], "fact"))
        self.assertEqual((by["w3"]["pole"], by["w3"]["poleSrc"], by["w3"]["poleId"]), ([50.0, 0.0], "survey", "s1"))
        self.assertEqual((by["c2"]["pole"], by["w4"]["pole"], by["w5"]["pole"]), ([50.0, 1.0], [100.0, 0.0], [102.0, 0.0]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
