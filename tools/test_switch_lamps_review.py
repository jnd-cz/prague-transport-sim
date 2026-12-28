# SPDX-License-Identifier: AGPL-3.0-or-later
"""The switch lamps' review where the ways part to both sides (tools/switch_lamps_review.py, #1252) and its answers
read by tools/city_placement.py hang_lamps: python -P -E tools/test_switch_lamps_review.py"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_placement as cp  # noqa: E402
import switch_lamps_review as S  # noqa: E402
from test_city_placement import BUILD, enc  # noqa: E402


class Frame:
    """A frame of its own: lat, lon a thousandth of the metres (no grid needed)."""
    def xy(self, la, lo):
        return la * 1000.0, lo * 1000.0

    def ll(self, x, y):
        return x / 1000.0, y / 1000.0


def graph(turn):
    """The way in from the west to (500, 0); two ways on, 50 m to the north-east and to the south-east, each at
    `turn` = (degrees, degrees) off the way in (+ left)."""
    import math
    edges = [[(0, 0), (500, 0)]] + [[(500, 0), (500 + 50 * math.cos(math.radians(t)), 50 * math.sin(math.radians(t)))] for t in turn]
    return {"build": BUILD, "edges": {"a": [0, 1, 1], "b": [1, 2, 3], "xy": [enc(e) for e in edges]},
            "passes": [0, 1, 1, 0, 0, 1, 2, 0]}


def cards(turn, facts=()):
    g = graph(turn)
    return S.cards([{"id": "switch:1", "trunk": 1}], cp.Net(g), g, Frame(), facts)


class Cards(unittest.TestCase):
    def test_a_card_where_the_ways_part_to_both_sides(self):
        (c,) = cards((5, -12))
        self.assertEqual((c["id"], c["heading"], c["kind"]), ("switch@0.50000,0.00000>0", 0.0, S.KIND))
        self.assertEqual([ln["color"] for ln in c["lines"][:2]], [S.COLORS["straight"], S.COLORS["right"]])
        self.assertIn(S.SIDES, c["options"])

    def test_none_where_both_turn_one_way_or_one_runs_straight_on(self):
        self.assertEqual(cards((5, 12)), [])
        self.assertEqual(cards((1, -12)), [])

    def test_none_where_the_ways_ahead_tell_left_and_right(self):
        # (each way 45 degrees off 30 m on: the rule ahead shows left and right, as a signal reads the route)
        self.assertEqual(cards((45, -45)), [])
        g = graph((45, -45))
        recs = [{"id": "switch:1", "trunk": 1}]
        n = cp.hang_lamps(recs, cp.Net(g), g, [])
        self.assertEqual((recs[0]["lampShows"], n["sides ahead"]), ("sides", 1))
        # (an answer the rule does not give keeps its card: straight as marked where the rule shows left and right)
        (c,) = cards((45, -45), [{"at": [0.5, 0.0], "heading": 0.0, "shows": "rule"}])
        self.assertEqual(c["recorded"]["v"], S.RULE)

    def test_signal_disagreement_includes_a_straight_fork_and_marks_the_leg(self):
        g = graph((0, -12))
        row = {"leg": 4, "lamp": "right", "signal": "straight", "lines": ["9"]}
        switches = [{"id": "switch:1", "trunk": 1, "number": "609"}]
        sets = (switches, cp.Net(g), g, Frame())
        self.assertEqual(S.cards(*sets, signals={}), [])
        (c,) = S.cards(*sets, signals={1: [row]})
        self.assertIn("609", c["title"])
        self.assertIn("Lamp right, signal straight", c["info"])
        self.assertLess(c["marks"][1]["y"], 0)
        self.assertEqual(c["id"], cards((5, -12))[0]["id"])

    def test_an_answer_is_a_fact_the_card_shows_and_the_placement_reads(self):
        (c,) = cards((5, -12))
        section = S.apply({}, c, S.SIDES, "a branch both ways", "2026-12-12")
        (f,) = section["places"]
        self.assertEqual((f["at"], f["heading"], f["shows"]), ([0.5, 0.0], 0.0, "sides"))
        self.assertEqual(cards((5, -12), section["places"])[0]["recorded"]["v"], S.SIDES)
        S.apply(section, c, S.NONE, None, "2026-12-13")   # (the newer answer replaces it)
        self.assertEqual([f["shows"] for f in section["places"]], ["none"])
        # (another switch's way in, the other way: not this one's)
        self.assertIsNone(S.fact_for([dict(f, heading=180.0)], Frame(), (500, 0), (1.0, 0.0)))

    def test_hang_lamps_writes_the_answer_on_the_record(self):
        import geo
        g = graph((5, -12))
        recs = [{"id": "switch:1", "trunk": 1}]
        real = geo.Frame
        geo.Frame = Frame
        try:
            n = cp.hang_lamps(recs, cp.Net(g), g, [], [{"at": [0.5, 0.0], "heading": 0.0, "shows": "other"}])
        finally:
            geo.Frame = real
        self.assertEqual((recs[0]["lampShows"], n["answered"]), ("other", 1))

    def test_import_of_signal_card_credits_its_set(self):
        (c,) = cards((5, -12))
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "reviews").mkdir()
            (t / S.SIGNALS).write_text(json.dumps({"findings": [c]}), encoding="utf-8")
            (t / "reviews" / "city.json").write_text(json.dumps([{"id": c["id"], "kind": S.KIND, "v": S.RULE}]), encoding="utf-8")
            (t / "truth.json").write_text(json.dumps({"readers": {}}, indent=1) + "\n", encoding="utf-8")
            S.do_import(t / "reviews", t / "truth.json", t)
            (f,) = json.loads((t / "truth.json").read_text(encoding="utf-8"))["switchLamps"]["places"]
            self.assertIn(S.SIGNALS, f["source"])

    def test_the_import_takes_the_newest_answer_of_each_card(self):
        (c,) = cards((5, -12))
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "review").mkdir()
            (t / "reviews").mkdir()
            (t / "review" / S.SET).write_text(json.dumps({"findings": [c]}), encoding="utf-8")
            (t / "reviews" / "city.json").write_text(json.dumps({"items": {
                "a": {"id": c["id"], "kind": S.KIND, "v": S.SIDES, "t": 1}, "b": {"id": c["id"], "kind": S.KIND, "v": S.OTHER, "t": 2}}}),
                encoding="utf-8")
            (t / "truth.json").write_text(json.dumps({"note": "", "readers": {}}, indent=1) + "\n", encoding="utf-8")
            S.do_import(str(t / "reviews"), t / "truth.json", t / "review")
            truth = json.loads((t / "truth.json").read_text(encoding="utf-8"))
        self.assertEqual([f["shows"] for f in truth["switchLamps"]["places"]], ["other"])
        self.assertIn("switchLamps", truth["readers"])


if __name__ == "__main__":
    unittest.main()
