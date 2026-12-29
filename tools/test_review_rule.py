# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/review_rule.py: review sets by rule and sample (#729). python -I tools/test_review_rule.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review_rule as R  # noqa: E402


class Plan(unittest.TestCase):
    def test_a_class_shows_its_sample_and_the_rule_decides_the_rest(self):
        keys = [f"s{i}" for i in range(34)]
        cs, cards, by_rule = R.plan({"osm": keys}, {"osm": "OSM's stop position"})
        self.assertEqual(cs, [{"class": "osm", "rule": "OSM's stop position", "members": 34, "answered": 0, "against": 0,
                               "cards": R.SAMPLE, "byRule": 34 - R.SAMPLE}])
        self.assertEqual(sorted(cards), sorted(R.order(keys)[:R.SAMPLE]))
        self.assertEqual(set(cards) | set(by_rule), set(keys))
        self.assertFalse(set(cards) & set(by_rule))

    def test_the_sample_stays_when_members_come_or_go(self):
        keys = [f"s{i}" for i in range(40)]
        first = set(R.plan({"c": keys}, {"c": "r"})[1])
        more = set(R.plan({"c": keys + [f"t{i}" for i in range(5)]}, {"c": "r"})[1])
        # (a new member takes a card only where its hash sorts before one of the sample's)
        self.assertGreaterEqual(len(first & more), R.SAMPLE - 5)
        fewer = [k for k in keys if k not in sorted(first)[:2]]
        self.assertTrue(first - set(sorted(first)[:2]) <= set(R.plan({"c": fewer}, {"c": "r"})[1]))

    def test_answers_that_keep_the_rule_fill_the_sample_and_unsure_ones_do_not(self):
        keys = [f"s{i}" for i in range(30)]
        verdicts = {k: True for k in keys[:6]} | {keys[6]: None}
        cs, cards, by_rule = R.plan({"c": keys}, {"c": "r"}, verdicts)
        c = cs[0]
        self.assertEqual((c["answered"], c["against"], c["cards"], c["byRule"]), (7, 0, R.SAMPLE - 6, 30 - 7 - (R.SAMPLE - 6)))
        self.assertFalse(set(cards) & set(verdicts))
        done = {k: True for k in keys[:R.SAMPLE]}
        self.assertEqual(R.plan({"c": keys}, {"c": "r"}, done)[1], {})

    def test_what_was_asked_and_not_answered_keeps_its_card_whatever_the_sample_holds(self):
        keys = [f"s{i}" for i in range(30)]
        done, left = {k: True for k in keys[:R.SAMPLE]}, set(keys[20:23])
        cs, cards, by_rule = R.plan({"c": keys}, {"c": "r"}, done, must=left)
        self.assertEqual(set(cards), left)
        self.assertEqual(cs[0]["members"], cs[0]["answered"] + cs[0]["cards"] + cs[0]["byRule"])
        # (they are of the sample, not beside it)
        self.assertEqual(len(R.plan({"c": keys}, {"c": "r"}, {k: True for k in keys[:4]}, must=left)[1]), R.SAMPLE - 4)

    def test_what_a_word_on_the_whole_class_decides_gets_no_card_and_proves_nothing(self):
        keys = [f"s{i}" for i in range(30)]
        cs, cards, by_rule = R.plan({"c": keys}, {"c": "r"}, ruled=keys[:15])
        self.assertEqual((len(cards), cs[0]["answered"], cs[0]["byRule"]), (R.SAMPLE, 0, 20))
        self.assertFalse(set(cards) & set(keys[:15]))
        self.assertEqual(set(R.plan({"c": keys}, {"c": None}, ruled=keys[:15])[1]), set(keys[15:]))

    def test_an_answer_against_the_rule_splits_the_class_and_samples_each_part_again(self):
        keys = [f"{d}-{i}" for d in ("a", "b") for i in range(25)]
        ways = [("district", lambda k: k[0])]
        cs, cards, by_rule = R.plan({"c": keys}, {"c": "r"}, {"a-0": False}, {"c": ways})
        by = {c["class"]: c for c in cs}
        self.assertEqual(by["c"]["splitBy"], "district")
        self.assertEqual(by["c"]["into"], ["c/a", "c/b"])
        self.assertNotIn("cards", by["c"])
        # (the part with the answer against has no finer key: every member asked; the other is sampled)
        self.assertEqual((by["c/a"]["cards"], by["c/a"]["byRule"], by["c/a"]["parent"]), (24, 0, "c"))
        self.assertEqual((by["c/b"]["cards"], by["c/b"]["byRule"]), (R.SAMPLE, 25 - R.SAMPLE))
        self.assertEqual(by["c/b"]["rule"], "r (district: b)")
        self.assertEqual(sum(v == "c/a" for v in cards.values()), 24)
        self.assertEqual(R.check({"classes": cs, "findings": [{"class": v} for v in cards.values()]}), [])

    def test_a_finer_key_splits_the_part_again(self):
        keys = [f"{d}{e}-{i}" for d in "ab" for e in "xy" for i in range(15)]
        ways = [("district", lambda k: k[0]), ("street", lambda k: k[1])]
        cs = R.plan({"c": keys}, {"c": "r"}, {"ax-0": False}, {"c": ways})[0]
        by = {c["class"]: c for c in cs}
        self.assertEqual(by["c/a"]["into"], ["c/a/x", "c/a/y"])
        self.assertEqual(by["c/a/x"]["cards"], 14)
        self.assertEqual(by["c/a/y"]["cards"], R.SAMPLE)
        self.assertEqual(by["c/b"]["cards"], R.SAMPLE)

    def test_a_key_that_parts_nothing_is_skipped_and_without_keys_every_member_is_asked(self):
        keys = [f"s{i}" for i in range(20)]
        cs = R.plan({"c": keys}, {"c": "r"}, {"s0": False}, {"c": [("all one", lambda k: 1)]})[0]
        self.assertEqual([(c["class"], c["cards"], c["byRule"]) for c in cs], [("c", 19, 0)])

    def test_a_round_asks_some_of_a_part_whose_rule_failed_and_the_rest_wait(self):
        keys = [f"s{i}" for i in range(30)]
        cs, cards, by_rule = R.plan({"c": keys}, {"c": "r"}, {"s0": False}, rounds={"c": 5})
        self.assertEqual([(c["cards"], c["byRule"], c["later"]) for c in cs], [(5, 0, 24)])
        self.assertEqual((len(cards), by_rule), (5, {}))
        self.assertEqual(R.check({"classes": cs, "findings": [{"class": v} for v in cards.values()]}), [])
        # (a class with no rule is not a round's: every member asked)
        self.assertEqual(R.plan({"c": keys}, {"c": None}, rounds={"c": 5})[0][0]["cards"], 30)

    def test_no_rule_asks_every_member(self):
        cs, cards, _ = R.plan({"far": ["a", "b", "c"]}, {"far": None}, {"a": True})
        self.assertEqual((cs[0]["cards"], cs[0]["byRule"]), (2, 0))
        self.assertEqual(set(cards), {"b", "c"})


class Restrict(unittest.TestCase):
    def test_each_lines_counts_add_up_to_the_networks(self):
        keys = [f"{line}-{i}" for line in ("9", "17") for i in range(20)]
        verdicts = {"9-0": True, "17-0": False}
        leaf = {}
        cs, cards, by_rule = R.plan({"c": keys}, {"c": "r"}, verdicts, {"c": [("line", lambda k: k.split("-")[0])]}, leaf=leaf)
        self.assertEqual(set(leaf), set(keys))
        per = {line: R.restrict(cs, leaf, verdicts, cards, [k for k in keys if k.startswith(line + "-")]) for line in ("9", "17")}
        for line, got in per.items():
            mine = [k for k in keys if k.startswith(line + "-")]
            self.assertEqual(R.check({"classes": got, "findings": [{"class": cards[k]} for k in mine if k in cards]}), [], line)
            self.assertEqual(got[0]["into"], [f"c/{line}"])
        by = {c["class"]: c for c in per["9"]}
        self.assertEqual((by["c/9"]["members"], by["c/9"]["answered"], by["c/9"]["cards"], by["c/9"]["byRule"]), (20, 1, R.SAMPLE - 1, 20 - R.SAMPLE))
        self.assertEqual(sum(c["byRule"] for got in per.values() for c in got if "byRule" in c), len(by_rule))

    def test_a_class_with_no_member_on_the_line_is_left_out(self):
        leaf = {}
        cs, cards, _ = R.plan({"a": ["x1", "x2"], "b": ["y1"]}, {"a": "r", "b": "s"}, leaf=leaf)
        self.assertEqual([c["class"] for c in R.restrict(cs, leaf, {}, cards, ["x1", "x2"])], ["a"])


class Check(unittest.TestCase):
    def test_a_set_without_classes_holds(self):
        self.assertEqual(R.check({"findings": [{"x": 1, "y": 2}]}), [])

    def test_counts_that_do_not_add_up_and_cards_of_unknown_classes(self):
        doc = {"classes": [{"class": "c", "members": 5, "answered": 1, "cards": 2, "byRule": 1}],
               "findings": [{"class": "c"}, {"class": "d"}]}
        got = R.check(doc)
        self.assertEqual(len(got), 2)
        self.assertIn("not answered + cards + byRule", got[0])
        self.assertIn("'d'", got[1])

    def test_the_city_stop_points_form_holds(self):
        # (tools/city_stops_review.py: `stops` for members, no byRule)
        doc = {"classes": [{"class": "osm", "rule": "r", "stops": 34, "answered": 34, "against": 1, "cards": 0}],
               "findings": [{"class": "osm"}]}
        self.assertEqual(R.check(doc), [])


if __name__ == "__main__":
    unittest.main()
