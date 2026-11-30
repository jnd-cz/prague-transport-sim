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

    def test_a_loops_tracks_run_side_by_side_and_other_streets_do_not(self):
        from shapely.geometry import LineString
        lines, _, _ = loop()
        self.assertLess(L.side_by_side([1, 2, 3], lines), L.SIDE)
        far = lines + [LineString([(100, 0), (100, -200), (400, -200), (400, 10), (100, 10)])]   # (round a block)
        self.assertGreater(L.side_by_side([1, 5], far), L.SIDE)


class Pairs(unittest.TestCase):
    def route(self, line, direction, first, last, trips, start, end, **kw):
        r = {"route": line, "direction": direction, "status": "covered", "edges": [[0, 1, 0.0, 1.0]], "trips": trips,
             "stops": [[first, 0, 0], [last, 0, 0]], "_at": (start, end)}
        r.update(kw)
        return r

    def test_an_arrival_turns_to_the_departure_the_other_way_by_name_else_nearby(self):
        names = {"M2": "Sídliště Modřany", "L1": "Levského", "K1": "Kobylisy", "K2": "Kobylisy", "R1": "Řepy", "R2": "Řepy",
                 "X": "Kotlářka"}
        routes = [
            self.route("17", 0, "K1", "M2", 80, (0, 5000), (0, 0)),      # (arrives at Sídliště Modřany)
            self.route("17", 1, "L1", "K2", 81, (200, 0), (0, 5000)),    # (leaves from Levského, 200 m on)
            self.route("9", 0, "X", "R2", 300, (0, 900), (0, 0)),        # (arrives at Řepy)
            self.route("9", 1, "R1", "X", 290, (5, 0), (0, 900)),        # (and leaves from Řepy the other way)
            self.route("9", 0, "R1", "X", 20, (5, 0), (0, 900)),         # (the same way: no turn)
            self.route("9", 1, "R1", "X", 9, (5, 0), (0, 900), pullOut=1.0)]   # (out of the depot: no loop)
        end = lambda r, i: r["_at"][i]  # noqa: E731
        got = L.pairs(routes, names, end)
        self.assertEqual({k: (a["trips"], b["trips"]) for k, (a, b) in got.items()},
                         {("Sídliště Modřany", "Levského", "17"): (80, 81), ("Kobylisy", "Kobylisy", "17"): (81, 80),
                          ("Řepy", "Řepy", "9"): (300, 290),
                          ("Kotlářka", "Kotlářka", "9"): (290, 300)})


class PlainFrame:
    """A stand-in for geo.Frame without raw/'s grid (CI): x, y to lat, lon as y, x."""
    def xy(self, la, lo):
        return lo, la

    def ll(self, x, y):
        return y, x


class Import(unittest.TestCase):
    def card(self):
        return {"id": "Spojovací|30", "terminus": "Spojovací", "route": "30", "options": ["outer", "middle", "inner", "unsure"],
                "marks": [{"x": 5652.0, "y": -278.0, "label": "outer"}, {"x": 5653.0, "y": -303.0, "label": "middle"},
                          {"x": 5645.0, "y": -307.0, "label": "inner"}]}

    def test_an_answer_puts_the_line_on_its_track_and_off_the_others(self):
        f = PlainFrame()   # (the real frame needs raw/'s grid, which CI has not)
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
