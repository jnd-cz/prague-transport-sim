# SPDX-License-Identifier: AGPL-3.0-or-later
"""The terminus loops' resting tracks for review (tools/loop_tracks_review.py, #1161; the tracks are
tools/loop_rests.py's, tools/test_loop_rests.py): python -P -E tools/test_loop_tracks_review.py"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import graph_routes as R  # noqa: E402
import loop_rests as LR  # noqa: E402
import loop_tracks_review as L  # noqa: E402


def loop():
    """A terminus loop: in from the west along edge 0 to the switch at (100, 0), round three tracks bowing east (1 the
    inner, 2 the middle, 3 the outer) to the switch at (100, 10), out west along edge 4."""
    from shapely.geometry import LineString
    lines = [LineString([(0, 0), (100, 0)]),
             LineString([(100, 0), (120, -5), (130, 5), (120, 15), (100, 10)]),
             LineString([(100, 0), (130, -10), (145, 5), (130, 20), (100, 10)]),
             LineString([(100, 0), (140, -15), (160, 5), (140, 25), (100, 10)]),
             LineString([(100, 10), (0, 10)])]
    passes = R.passes_of({"passes": [0, 1, 1, 0, 0, 1, 2, 0, 0, 1, 3, 0, 1, 1, 4, 0, 2, 1, 4, 0, 3, 1, 4, 0]})
    return lines, [x.length for x in lines], passes


class Tracks(unittest.TestCase):
    def test_the_ways_round_and_their_tracks_named_from_the_outer(self):
        lines, lengths, passes = loop()
        ways = LR.ways_round(lengths, passes, [0] * 5, [[0, 1, 0.0, 90.0]], [[4, 1, 5.0, 100.0]])
        self.assertEqual(sorted(ways), [[0, 1], [0, 2], [0, 3]])
        self.assertEqual(LR.tracks_of(ways, lines), {3: "outer", 2: "middle", 1: "inner"})

    def test_the_inner_track_lies_on_the_side_the_loop_turns_to_though_it_is_the_longer(self):
        # (east, round to the left, back west on two tracks side by side: the inner 4 m nearer the loop and 200 m long,
        # the outer 60 m. By the distance from the tracks' own middle the longer was the outer: Březiněveská, #1161)
        from shapely.geometry import LineString
        lines = [LineString([(0, 0), (100, 0), (140, 20), (100, 40)]),
                 LineString([(100, 40), (-100, 40)]),
                 LineString([(100, 44), (40, 44)]),
                 None,
                 LineString([(-100, 40), (-200, 40)])]
        self.assertEqual(LR.tracks_of([[0, 1, 4], [0, 2, 4]], lines), {2: "outer", 1: "inner"})
        # (the same loop run the other way round, each edge against the way it is drawn: the names stay)
        back = {0: -1, 1: -1, 2: -1, 4: -1}
        self.assertEqual(LR.tracks_of([[4, 1, 0], [4, 2, 0]], lines, back), {2: "outer", 1: "inner"})

    def test_one_way_round_is_no_card(self):
        lines, _, _ = loop()
        self.assertEqual(LR.tracks_of([[0, 1]], lines), {})

    def test_a_loops_tracks_run_side_by_side_and_other_streets_do_not(self):
        from shapely.geometry import LineString
        lines, _, _ = loop()
        self.assertLess(LR.side_by_side([1, 2, 3], lines), LR.SIDE)
        far = lines + [LineString([(100, 0), (100, -200), (400, -200), (400, 10), (100, 10)])]   # (round a block)
        self.assertGreater(LR.side_by_side([1, 5], far), LR.SIDE)

    def test_the_lines_ways_find_the_loops_tracks(self):
        lines, lengths, passes = loop()
        a = {"edges": [[0, 1, 0.0, 90.0]]}
        b = {"edges": [[4, 1, 5.0, 100.0]]}
        got = LR.loop_tracks(lengths, passes, [0] * 5, lines, [(a, b)])
        self.assertEqual(sorted((e, name) for e, _, name, *_ in got[0]), [(1, "inner"), (2, "middle"), (3, "outer")])


class PlainFrame:
    """A stand-in for geo.Frame without raw/'s grid (CI): x, y to lat, lon as y, x."""
    def xy(self, la, lo):
        return lo, la

    def ll(self, x, y):
        return y, x


def rests():
    tracks = [{"edge": 1, "dir": 1, "front": 40.0, "room": 50.0, "length": 80.0, "name": "inner"},
              {"edge": 3, "dir": 1, "front": 90.0, "room": 120.0, "length": 150.0, "name": "outer"},
              {"edge": 7, "dir": 1, "front": 5.0, "room": 30.0, "length": 30.0, "name": LR.PLATFORM}]
    lines = {"9": {"track": 1, "by": "rule", "need": 60.0, "most": 3, "turns": ["A>D"]},
             "31": {"track": 0, "by": "fact", "need": 10.0, "most": 1, "turns": ["A>D"]},
             "5": {"track": 2, "by": "only", "need": 20.0, "most": 1, "turns": ["B>E"]}}
    return {"graph": "test", "places": [{"name": "Konec", "tracks": tracks, "turns": {"A>D": [0, 1], "B>E": [2]}, "lines": lines}]}


class Cards(unittest.TestCase):
    def test_a_card_for_each_line_reaching_two_loop_tracks_the_rules_guess_and_the_fact_given(self):
        truth = {"loopTracks": {"places": [{"terminus": "Konec", "tracks": [{"name": "inner", "at": [[0.0, 40.0]], "lines": ["31"]}]}]}}
        got = L.cards(rests(), lambda e, off: (float(off), float(e)), truth, PlainFrame(), {"A": "B", "D": "A"})
        self.assertEqual([c["id"] for c in got], ["Konec|9", "Konec|31"])
        nine, one = got
        self.assertEqual(nine["options"], ["inner", "outer", L.UNSURE])
        self.assertIn("Our guess: outer (the rule", nine["info"])
        self.assertIn("arrive at Konec B and leave from Konec A", nine["info"])
        self.assertEqual(one["recorded"], {"v": "inner", "t": 0})
        self.assertNotIn("recorded", nine)

    def test_the_marks_and_the_pin_stand_on_the_rails(self):
        # (on the city's tiles the ground of a place far off came later: marks under the ground or in the air, #1168)
        got = L.cards(rests(), lambda e, off: (float(off), float(e), 200.0 + e), {}, PlainFrame(), {})
        for c in got:
            self.assertTrue(all(m["z"] == 200.0 + m["edge"] for m in c["marks"]))
            self.assertEqual(c["z"], round(sum(m["z"] for m in c["marks"]) / len(c["marks"]), 2))
        h = {"step": 2.0, "z": [[200000, 201000, None], []]}
        self.assertEqual((L.rail(h, 0, 1.0), L.rail(h, 0, 3.0), L.rail(h, 1, 0.0)), (200.5, 201.0, None))

    def test_an_answer_puts_the_line_on_its_track_and_off_the_others(self):
        f = PlainFrame()   # (the real frame needs raw/'s grid, which CI has not)
        card = {"id": "Spojovací|30", "terminus": "Spojovací", "route": "30", "options": ["outer", "middle", "inner", "unsure"],
                "marks": [{"x": 5652.0, "y": -278.0, "label": "outer"}, {"x": 5653.0, "y": -303.0, "label": "middle"},
                          {"x": 5645.0, "y": -307.0, "label": "inner"}]}
        la, lo = map(float, f.ll(5652.0, -278.0))
        truth = {"loopTracks": {"places": [{"terminus": "Spojovací", "tracks": [
            {"name": "outer", "at": [[la, lo]], "lines": ["30", "9"]}], "source": "x"}]}}
        L.apply(truth, card, "middle", "", "2026-12-01", f)
        tracks = truth["loopTracks"]["places"][0]["tracks"]
        self.assertEqual(tracks[0]["lines"], ["9"])                     # (off the outer track)
        self.assertEqual((tracks[1]["name"], tracks[1]["lines"]), ("middle", ["30"]))   # (a new track at the mark)
        L.apply(truth, card, "outer", "odklon přes Spojovací", "2026-12-02", f)
        tracks = truth["loopTracks"]["places"][0]["tracks"]
        self.assertEqual(tracks[0].get("diverted"), [{"line": "30", "since": "2026-12"}])   # (the note: diverted)
        self.assertEqual(tracks[1]["lines"], [])

    def test_answers_on_tracks_side_by_side_stay_apart(self):
        # (Březiněveská's marks 3.5 m apart: line 17's outer went onto the inner track a point 3.5 m off it had, #1161)
        f = PlainFrame()
        marks = [{"x": 0.0, "y": 0.0, "label": "outer"}, {"x": 0.0, "y": 3.5, "label": "inner"}]
        card = lambda ln: {"id": f"Konec|{ln}", "terminus": "Konec", "route": ln, "options": ["outer", "inner", "unsure"], "marks": marks}
        truth = {"loopTracks": {"places": []}}
        L.apply(truth, card("3"), "inner", "", "2026-12-09", f)
        L.apply(truth, card("17"), "outer", "", "2026-12-09", f)
        tracks = truth["loopTracks"]["places"][0]["tracks"]
        self.assertEqual([(t["name"], t["lines"]) for t in tracks], [("inner", ["3"]), ("outer", ["17"])])

    def test_the_newest_answer_from_any_pages_file(self):
        found = {"Konec|9": {"options": ["inner", "outer", "unsure"]}}
        with tempfile.TemporaryDirectory() as d:
            Path(d, "line17.json").write_text(json.dumps({"items": {"k": {"id": "Konec|9", "kind": L.KIND, "v": "inner", "t": 5}}}), encoding="utf-8")
            Path(d, "city.json").write_text(json.dumps({"items": {"k": {"id": "Konec|9", "kind": L.KIND, "v": "outer", "t": 9},
                                                                  "u": {"id": "Konec|9", "kind": L.KIND, "v": "unsure", "t": 12}}}), encoding="utf-8")
            self.assertEqual(L.newest(d, found)["Konec|9"]["v"], "outer")

    def test_the_set_is_answered_by_card_id(self):
        # (one terminus's lines share its point: by place the page gave them one answer, #1164)
        s = json.loads(Path(L.ROOT, "reports", "review", L.SET).read_text(encoding="utf-8"))
        self.assertEqual(s["answer_key"], "id")
        ids = [c["id"] for c in s["findings"]]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
