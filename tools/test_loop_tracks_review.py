# SPDX-License-Identifier: AGPL-3.0-or-later
"""The terminus loops' resting tracks for review (tools/loop_tracks_review.py, #715, #940):
python -P -E tools/test_loop_tracks_review.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import graph_routes as R  # noqa: E402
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
        ways = L.ways_round(lengths, passes, [0] * 5, [[0, 1, 0.0, 90.0]], [[4, 1, 5.0, 100.0]])
        self.assertEqual(sorted(ways), [[0, 1], [0, 2], [0, 3]])
        self.assertEqual(L.tracks_of(ways, lines), {3: "outer", 2: "middle", 1: "inner"})

    def test_one_way_round_is_no_card(self):
        lines, lengths, passes = loop()
        self.assertEqual(L.tracks_of([[0, 1]], lines), {})


class Import(unittest.TestCase):
    def card(self):
        return {"id": "Spojovací|30", "terminus": "Spojovací", "route": "30", "options": ["outer", "middle", "inner", "unsure"],
                "marks": [{"x": 5652.0, "y": -278.0, "label": "outer"}, {"x": 5653.0, "y": -303.0, "label": "middle"},
                          {"x": 5645.0, "y": -307.0, "label": "inner"}]}

    def test_an_answer_puts_the_line_on_its_track_and_off_the_others(self):
        from geo import Frame
        f = Frame()
        la, lo = map(float, f.ll(5652.0, -278.0))
        truth = {"loopTracks": {"places": [{"terminus": "Spojovací", "tracks": [
            {"name": "outer", "at": [[la, lo]], "lines": ["30", "9"]}], "source": "x"}]}}
        L.apply(truth, self.card(), "middle", "", "2026-12-01", f)
        tracks = truth["loopTracks"]["places"][0]["tracks"]
        self.assertEqual(tracks[0]["lines"], ["9"])                     # (off the outer track)
        self.assertEqual((tracks[1]["name"], tracks[1]["lines"]), ("middle", ["30"]))   # (a new track at the mark)
        L.apply(truth, self.card(), "outer", "odklon přes Spojovací", "2026-12-02", f)
        tracks = truth["loopTracks"]["places"][0]["tracks"]
        self.assertEqual(tracks[0].get("diverted"), [{"line": "30", "since": "2026-12"}])   # (the note: diverted)
        self.assertEqual(tracks[1]["lines"], [])


if __name__ == "__main__":
    unittest.main()
