# SPDX-License-Identifier: AGPL-3.0-or-later
"""The blind reading of the carriageway (tools/lane_reading.py, #556): strips brought to one station, the comparison's
faults, two readers' agreement, the settled reading, the sample's order, and that no answer writes a fact.
python -P -E tools/test_lane_reading.py. No data needed."""
import json
import os
import sys
import tempfile
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lane_reading as L  # noqa: E402

KINDS = ["drive", "bus", "cycle", "parking", "shoulder", "tram", "median"]


def lane(a, b, d=1, kind="drive", basis="paint"):
    return [kind, d, a, b, basis]


class Strips(unittest.TestCase):
    def test_an_edge_s_strips_at_a_station(self):
        rec = {"strips": [[0, 1, 0, [0, None], [300, None], "1-"], [3, 0, 1, [300, 300], [700, 500], "11", "ap"], [5, 0, 0, [-350, -350], [0, 0]]]}
        self.assertEqual(L.strips_at(rec, 0, KINDS), [("tram", 0, -3.5, 0.0, ""), ("rails", 1, 0.0, 3.0, ""), ("angled", 0, 3.0, 7.0, "1")])
        self.assertEqual([s[0] for s in L.strips_at(rec, 1, KINDS)], ["tram", "parking"])   # (a strip absent here is none)

    def test_an_edge_running_the_other_way_is_turned(self):
        self.assertEqual(L.turned([("drive", 1, 0.5, 3.5, "")], -7.0, -1), [("drive", -1, -10.5, -7.5, "")])
        self.assertEqual(L.turned([("drive", 1, 0.5, 3.5, "")], -7.0, 1), [("drive", 1, -6.5, -3.5, "")])

    def test_two_edges_draw_one_tram_space_and_two_lanes(self):
        got = L.merged([("tram", 0, -6, -2, ""), ("tram", 0, -4, 0, ""), ("drive", 1, 0, 3, ""), ("drive", 1, 0.2, 3, "")])
        self.assertEqual([s[0] for s in got], ["tram", "drive", "drive"])
        self.assertEqual(got[0][2:4], (-6, 0))


class Compare(unittest.TestCase):
    read = [lane(-3.5, 0.0), lane(0.0, 3.5), lane(3.5, 5.5, 0, "parking", "cars")]

    def test_the_same_strips_have_no_fault(self):
        self.assertEqual(L.faults_of(L.compare(self.read, self.read)), [])

    def test_half_a_metre_is_no_fault_and_more_is(self):
        self.assertEqual(L.faults_of(L.compare([lane(0, 3)], [lane(0, 3.5)])), [])
        self.assertEqual(L.faults_of(L.compare([lane(0, 3)], [lane(0, 3.6)])), ["width"])
        self.assertEqual(L.faults_of(L.compare([lane(0, 3)], [lane(0.7, 3.7)])), ["place"])

    def test_a_guessed_edge_is_held_to_no_width(self):
        self.assertEqual(L.faults_of(L.compare([lane(0, 3, basis="guess")], [lane(0, 4)])), [])

    def test_a_lane_on_the_rails_is_held_to_its_place_alone(self):
        self.assertEqual(L.faults_of(L.compare([lane(0, 4, kind="rails")], [lane(0.5, 3.5, kind="rails")])), [])
        self.assertEqual(L.faults_of(L.compare([lane(0, 3, kind="rails")], [lane(1, 4, kind="rails")])), ["place"])
        self.assertIn("on the rails", L.compare([lane(0, 3)], [lane(0, 3, kind="rails")]))

    def test_the_lanes_are_counted_each_way(self):
        got = L.compare([lane(-3, 0, -1), lane(0, 3)], [lane(-3, 0), lane(0, 3)])
        self.assertEqual(got["lane count"], "2 up, read 1 down+1 up")

    def test_a_strip_drawn_as_a_shoulder_is_missing(self):
        build = self.read[:2] + [lane(3.5, 5.5, 0, "shoulder")]
        self.assertEqual(L.faults_of(L.compare(self.read, build)), ["parking missing"])
        self.assertEqual(L.faults_of(L.compare(build, self.read)), ["parking extra"])
        self.assertEqual(L.faults_of(L.compare(self.read, self.read[:2] + [lane(3.5, 5.5, 0, "angled")])), ["parking angle"])
        self.assertEqual(L.faults_of(L.compare([lane(0, 3), lane(3, 4.5, 1, "cycle")], [lane(0, 3)])), ["cycle lane"])

    def test_what_lies_beyond_the_kerbs_read_is_not_compared(self):
        self.assertEqual(L.faults_of(L.compare([lane(0, 3)], [lane(0, 3), lane(-9, -6, -1)])), [])


class Readers(unittest.TestCase):
    def test_a_station_one_calls_unreadable_is_not_judged(self):
        one = [{"n": 1, "quality": "clear", "strips": [lane(0, 3)]}, {"n": 2, "quality": "clear", "strips": [lane(0, 3)]}]
        two = [{"n": 1, "quality": "partly", "strips": [lane(0, 3.8)]}, {"n": 2, "quality": "unreadable", "strips": [lane(0, 9)]}]
        n = L.agreement(one, two)
        self.assertEqual((n["stations"], n["readable to both or to neither"], n["judged"]), (2, 1, 1))
        self.assertEqual((n["lane count"], n["lanes"], n["lane width within 0.5 m"], n["all of it"]), (1, 1, 0, 0))

    def test_the_second_look_replaces_the_first_reader(self):
        doc = {"readers": {"A": [{"n": 1, "quality": "partly", "strips": [lane(0, 3)], "note": "x"}], "B": [{"n": 1, "strips": []}]},
               "settled": [{"n": 1, "quality": "clear", "strips": [lane(0, 4)]}]}
        self.assertEqual(L.final(doc), {1: {"n": 1, "quality": "clear", "strips": [lane(0, 4)], "note": "x"}})

    def test_a_station_counts_once_in_each_group(self):
        rows = [({"kind": "a"}, {"quality": "clear"}, {}), ({"kind": "a"}, {"quality": "clear"}, {"parking missing": "1", "cycle lane": "missing"})]
        self.assertEqual(L.table(rows, lambda s, r: s["kind"])["all"], Counter({"stations": 2, "right": 1, "strip missing": 1}))


class Set(unittest.TestCase):
    path = L.SET

    def test_no_answer_and_an_unsure_one_count_for_nothing(self):
        """The answers are counted, never written: a card left alone has no record, and one of another kind or with a
        word that is no answer of this set is none of its own."""
        doc = {"findings": [{"id": "w1@0,0"}, {"id": "w2@0,0"}]}
        items = {"a": {"kind": "lane-reading", "id": "w1@0,0", "v": "unsure", "t": 1}, "b": {"kind": "carriageway", "id": "w2@0,0", "v": "right", "t": 1},
                 "c": {"kind": "lane-reading", "id": "w2@0,0", "v": "right", "t": 2}}
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "city.json"), "w", encoding="utf-8") as f:
                json.dump({"items": items}, f)
            before = sorted(os.listdir(d))
            self.assertEqual({k: r["v"] for k, r in L.answers(doc, d).items()}, {"w1@0,0": "unsure"})
            self.assertEqual(sorted(os.listdir(d)), before)
        self.assertEqual(L.answers(doc, os.path.join(d, "gone")), {})

    def test_the_committed_set_holds_together(self):
        with open(self.path, encoding="utf-8") as f:
            text = f.read()
        doc = json.loads(text)
        self.assertEqual(L.dumped(doc), text)
        kinds, numbers = {k for k, _ in L.KINDS}, {s["n"] for s in doc["stations"]}
        self.assertTrue(all(s["kind"] in kinds for s in doc["stations"]))
        for r in [r for rs in doc["readers"].values() for r in rs] + doc["settled"]:
            self.assertIn(r["n"], numbers)
            self.assertIn(r["quality"], L.QUALITY)
            for k, d, a, b, basis in r["strips"]:
                self.assertTrue(k in L.READ_KINDS and d in (-1, 0, 1) and a < b and basis in L.BASIS, (r["n"], k, d, a, b, basis))
        self.assertTrue(all(c in L.CAUSES for v in doc["because"].values() for c in v))
        ids = {s["id"] for s in doc["stations"]}
        for c in doc["findings"]:
            self.assertIn(c["id"], ids)
            self.assertEqual(c["options"], list(L.ANSWERS))
            self.assertNotIn("v", c)   # (no answer is given beforehand)


class Sample(unittest.TestCase):
    def test_a_station_passed_over_is_replaced_by_its_kind_s_next(self):
        class Net:
            E = {"way": {i: i for i in range(40)}}

            def at(self, e, q):
                return e * 1000.0, 0.0, 1.0, 0.0, 5.0
        stations = [{"e": e, "q": 0, "kind": "bridge"} for e in range(40)]
        one = L.sample(Net(), stations)
        self.assertEqual([s["n"] for s in one], [1, 2, 3, 4])
        two = L.sample(Net(), stations, one, {one[1]["id"]})
        self.assertEqual(two[:4], one)
        self.assertEqual(len(two), 5)
        self.assertEqual(L.sample(Net(), stations, two, {one[1]["id"]}), two)


if __name__ == "__main__":
    unittest.main()
