# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tram heads a rule changed, for review (tools/signal_review.py, #1068): python -P -E tools/test_signal_review.py.

The classes from two made-up city files, the answers into a made-up data/truth.json, and the build reading them
(tools/placement.py head_facts, head_fact, raw_signals' `keep`)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import placement as pl  # noqa: E402
import signal_review as sr  # noqa: E402


def rec(node, edge, m, d=1, rule="junctionEdge", drop=False):
    return {"id": f"osm:node/{node}", "at": [edge, m], "s0": [edge, m], "dir": d, "rule": rule,
            **({"drop": True} if drop else {})}


class Classes(unittest.TestCase):
    def test_each_head_in_one_build_alone_has_its_class(self):
        before = [rec(1, 5, 100), rec(2, 5, 300), rec(3, 7, 50), rec(4, 7, 200, -1)]
        after = [rec(1, 5, 104),                                  # the same head, 4 m on: not asked
                 rec(2, 5, 300, rule="inJunction", drop=True),    # dropped inside a junction
                 rec(9, 7, 120, rule="tramHead"), rec(8, 7, 260), rec(7, 9, 10), rec(4, 7, 230, -1)]
        by = sr.members(before, after, {9: "tram", 8: "crossing", 7: None, 4: None})
        got = {c: [k for k, _, _ in v] for c, v in by.items()}
        self.assertEqual(got, {"guards": ["3@7+"], "junction": ["2@5+"], "mapped": ["9@7+"], "crossing": ["8@7+"],
                               "road": ["4@7-", "7@9+"]})   # (node 4 moved 30 m: asked where it stands now)

    def test_an_answer_keeps_the_rule_by_its_class(self):
        truth = {"tramSignals": {"facts": [{"id": "3@7+", "class": "guards", "head": False},
                                           {"id": "9@7+", "class": "mapped", "head": False},
                                           {"id": "8@7+", "class": "road", "head": True, "at": [1.0, 2.0]},
                                           {"id": "7@9+", "class": "road", "head": True}]}}
        # (a head in the wrong position goes against the rule that placed it)
        self.assertEqual(sr.verdicts(truth), {"3@7+": True, "9@7+": False, "8@7+": False, "7@9+": True})

    def test_the_answers_by_the_side_of_the_change(self):
        self.assertEqual(sr.PLACES, {sr.MISSING: 2, sr.MOVED: 2})   # (the stop line, then the head)
        self.assertEqual({v for v, h in sr.HEAD.items() if h}, {sr.MISSING, sr.MOVED, sr.RIGHT})


class Import(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        for d in ("data", "reports/review", "reports/reviews"):
            os.makedirs(os.path.join(self.root, d))
        with open(os.path.join(self.root, "data", "truth.json"), "w", encoding="utf-8") as f:
            f.write('{\n "note": "facts",\n "readers": {\n  "stops": "x"\n },\n "stops": {}\n}\n')
        card = {"kind": sr.KIND, "id": "9@7+", "node": 9, "edge": 7, "dir": 1, "toward": [1.0, 0.0], "class": "mapped",
                "x": 1.0, "y": 2.0, "options": [sr.RIGHT, sr.MOVED, sr.FALSE, sr.UNSURE]}
        with open(os.path.join(self.root, "reports", "review", sr.SET), "w", encoding="utf-8") as f:
            gone = {**card, "class": "guards", "options": [sr.GONE, sr.MISSING, sr.UNSURE]}
            json.dump({"findings": [card, {**gone, "id": "3@7+", "node": 3}, {**card, "id": "4@7+", "node": 4},
                                    {**card, "id": "6@7+", "node": 6},
                                    {**gone, "id": "5@7+", "node": 5}]}, f)
        with open(os.path.join(self.root, "reports", "reviews", "line17.json"), "w", encoding="utf-8") as f:
            json.dump({"items": {"a": {"kind": sr.KIND, "id": "9@7+", "v": sr.FALSE, "t": 1764900000000},
                                 "b": {"kind": sr.KIND, "id": "3@7+", "v": sr.UNSURE, "t": 1764900000000},
                                 "c": {"kind": sr.KIND, "id": "4@7+", "v": sr.MOVED, "t": 1764900000000},
                                 "c2": {"kind": sr.KIND, "id": "6@7+", "v": sr.MOVED, "t": 1764900000000,
                                        "px": 30.0, "py": 2.5},
                                 "d": {"kind": sr.KIND, "id": "5@7+", "v": sr.MISSING, "t": 1764900000000,
                                       "px": 30.0, "py": 2.5, "px2": 33.0, "py2": 8.0}}}, f)

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_the_answers_become_facts_the_build_reads(self):
        self.assertEqual(sr.do_import(self.root), 2)   # (held: the unsure one, and the moved ones short of two points)
        with open(os.path.join(self.root, "data", "truth.json"), encoding="utf-8") as f:
            truth = json.load(f)
        self.assertIn("tramSignals", truth["readers"])
        fact, missing = truth["tramSignals"]["facts"]
        self.assertEqual((fact["node"], fact["head"], fact["answer"]), (5, True, sr.MISSING))
        self.assertEqual((fact["at"], fact["pole"]), ([30.0, 2.5], [33.0, 8.0]))
        self.assertEqual((missing["node"], missing["head"], missing["answer"]), (9, False, sr.FALSE))
        facts = pl.head_facts(self.root)
        self.assertEqual(pl.head_at(facts, 5, 1.0, 0.0), (30.0, 2.5))
        self.assertIsNone(pl.head_at(facts, 9, 1.0, 0.0))
        self.assertIs(pl.head_fact(facts, 9, 0.9, 0.1), False)     # (the tram running that way)
        self.assertIsNone(pl.head_fact(facts, 9, -1.0, 0.0))       # (the other way: the rules decide)
        self.assertIsNone(pl.head_fact(facts, 3, 1.0, 0.0))

    def test_a_fact_with_no_way_holds_in_every_direction(self):
        # (a junction whose signals were taken down: Myslbekova's, maintainer #1068)
        with open(os.path.join(self.root, "data", "truth.json"), "w", encoding="utf-8") as f:
            json.dump({"tramSignals": {"facts": [{"id": "7@*", "node": 7, "head": False}]}}, f)
        facts = pl.head_facts(self.root)
        self.assertEqual([pl.head_fact(facts, 7, hx, hy) for hx, hy in ((1, 0), (-1, 0), (0, 1))], [False] * 3)
        self.assertIsNone(pl.head_at(facts, 7, 1, 0))


class Keep(unittest.TestCase):
    def test_a_kept_head_is_not_dropped_inside_a_junction(self):
        self.assertEqual([d.get('keep') for d in pl.raw_signals([(486, 1), (600, 2)], 1000, keep={2})], [None, True])
        R = pl.Route([[0, 0], [1000, 0]])
        roads = [{'p': [[x, -40], [x, 40]], 'w': 8, 'c': 1} for x in (500, 520)]
        C = pl.route_conflicts(R, roads, [], None, [], [])
        for keep, rules in ((True, ['junctionEdge', 'junctionEdge']), (False, ['junctionEdge', 'inJunction'])):
            raw = [{'s': 480, 'cross': 500}, {'s': 505, 'cross': 520, **({'keep': True} if keep else {})}]
            self.assertEqual([d.get('rule') for d in pl.place_signals(raw, C, [], [])[0]], rules)

    def test_a_placed_stop_line_stands_where_placed(self):
        # (a car signal at 512 and the maintainer's stop line at 492: the group stands at 492, not 6 m before the
        # first signal, nor at the junction's edge 4 m before 500; and a platform there leaves it)
        raw = pl.raw_signals([(512, 1), (492, 2, 'placed')], 1000)
        self.assertEqual([(d['s'], d.get('placed'), d.get('keep')) for d in raw], [(492, True, True)])
        R = pl.Route([[0, 0], [1000, 0]])
        C = pl.route_conflicts(R, [{'p': [[500, -40], [500, 40]], 'w': 8, 'c': 1}], [], None, [], [])
        placed = pl.place_signals(raw, C, [], [])[0]
        self.assertEqual([(d['s'], d['rule']) for d in placed], [(492, 'placedHead')])
        placed, _ = pl.platform_rule(placed, [{'p0': 450}], [495])
        self.assertEqual([(d['s'], d['rule']) for d in placed], [(492, 'placedHead')])


if __name__ == "__main__":
    unittest.main(verbosity=2)
