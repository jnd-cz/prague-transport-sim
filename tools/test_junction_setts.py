# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_setts.py on small nets: where a junction begins and ends, what is filled, whose surface it takes, which asphalt stays.

    python -P -E tools/test_junction_setts.py
"""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (python -P leaves it out)
import junction_setts as js  # noqa: E402

EVERYWHERE = shapely.box(-1000, -1000, 1000, 1000)


def net(*lines, width=170):
    tracks = [{"p": [[float(x), float(y)] for x, y in p]} for p in lines]
    beds = [{k: [width] * (js.edge_beds.samples(shapely.LineString(t["p"]).length)) for k in ("l", "r")} | {"meet": [0] * 999} for t in tracks]
    return tracks, beds


def straight(x0, x1, y=0.0):
    return [(x0 + (x1 - x0) * k / 20, y) for k in range(21)]


def branch(x0, r=40, to=60):
    """A curve that leaves y = 0 at x0 to the left."""
    return [(x0 + r * math.sin(math.radians(a)), r - r * math.cos(math.radians(a))) for a in range(0, to + 1, 2)]


def whole(lines, style):
    return [[[0.0, shapely.LineString(p).length, s, "scheme"]] for p, s in zip(lines, style)]


class Junctions(unittest.TestCase):
    def test_a_streets_two_tracks_are_no_junction(self):
        self.assertEqual(js.special([shapely.LineString(straight(0, 100)), shapely.LineString(straight(0, 100, 3.0))]), [[], []])

    def test_two_edges_end_to_end_are_no_junction(self):
        self.assertEqual(js.special([shapely.LineString(straight(0, 50)), shapely.LineString(straight(50, 100))]), [[], []])

    def test_a_switch_is_one_until_its_tracks_are_clear(self):
        main, leg = js.special([shapely.LineString(straight(50, 150)), shapely.LineString(branch(50))])
        self.assertAlmostEqual(main[0][0], 0, delta=0.1)
        # (clear of each other where the lines are 2.6 m apart: a curve of 40 m is there after some 14.4 m)
        self.assertAlmostEqual(leg[0][1], math.sqrt(2 * 40 * 2.6), delta=1)

    def test_from_fork_to_fork(self):
        self.assertEqual(js.stretches([(10, 20), (50, 60), (120, 130)], 200), [(8, 62), (118, 132)])
        self.assertEqual(js.stretches([(0, 5)], 6), [(0.0, 6)])

    def test_the_hole_between_three_tracks_is_filled_and_an_island_is_not(self):
        way = lambda a, b: [(a[0] + (b[0] - a[0]) * k / 20, a[1] + (b[1] - a[1]) * k / 20) for k in range(21)]  # noqa: E731
        lines = [way((-15, 0), (15, 0)), way((-14, -4), (4, 14)), way((14, -4), (-4, 14))]   # (they cross two by two)
        tracks, beds = net(*lines)
        (j,) = js.junctions(tracks, beds, whole(lines, ["setts"] * 3), lambda g: EVERYWHERE)
        self.assertTrue(j["setts"])
        self.assertTrue(j["area"].contains(shapely.Point(0, 4)))   # (4 m from the first, 4.2 m from the others)
        self.assertGreater(j["fill"].area, 5)
        (k,) = js.junctions(tracks, beds, whole(lines, ["setts"] * 3), lambda g: EVERYWHERE.difference(j["fill"].buffer(0.1)))
        self.assertAlmostEqual(k["fill"].area, 0, places=3)

    def test_a_large_hole_keeps_its_own_surface(self):
        ring = lambda r: shapely.Point(0, 0).buffer(r + 1.7, 64).difference(shapely.Point(0, 0).buffer(r - 1.7, 64))  # noqa: E731
        self.assertAlmostEqual(js.fill(ring(5), EVERYWHERE)[1].area, math.pi * 3.3 ** 2, delta=0.2)
        self.assertAlmostEqual(js.fill(ring(8), EVERYWHERE)[1].area, 0, delta=0.2)

    def test_a_gap_is_filled_as_far_as_it_is_narrow(self):
        # (between two beds side by side to 2 x WEDGE; where two run apart at 45 degrees to about 1 m, by the closing's square corners)
        pair = lambda gap: shapely.union_all([shapely.box(0, 0, 40, 3), shapely.box(0, 3 + gap, 40, 6 + gap)])  # noqa: E731
        self.assertAlmostEqual(js.fill(pair(3.8), EVERYWHERE)[1].area, 40 * 3.8, delta=0.5)
        self.assertAlmostEqual(js.fill(pair(4.2), EVERYWHERE)[1].area, 0, delta=0.5)
        leg = lambda a: shapely.LineString([(0, 0), (40 * math.cos(math.radians(a)), 40 * math.sin(math.radians(a)))]).buffer(1.7, cap_style="flat")  # noqa: E731
        area = js.fill(shapely.union_all([leg(0), leg(45)]), EVERYWHERE)[0]
        at = lambda gap: shapely.Point((1.7 + gap / 2) / math.sin(math.radians(22.5)) * math.cos(math.radians(22.5)), 1.7 + gap / 2)  # noqa: E731
        self.assertTrue(area.contains(at(0.6)))
        self.assertFalse(area.contains(at(2.0)))

    def switch(self, main, leg, seen=lambda line, s: None):
        """A switch at (50, 0), the leg to the left: each of the two [(m it lasts, style, source), ...], the last to the end."""
        lines, styles = [straight(50, 90), branch(50)], []
        for p, runs in zip(lines, (main, leg)):
            at, out = 0.0, []
            for m, style, source in runs:
                out.append([at, at + m, style, source])
                at += m
            out[-1][1] = shapely.LineString(p).length
            styles.append(out)
        (j,) = js.junctions(*net(*lines), styles, lambda g: EVERYWHERE, seen)
        return j

    SETTS, ASPHALT = [(0, "setts", "scheme")], [(0, "embedded", "scheme")]

    def test_a_junction_of_setts_is_one_where_they_are_most_of_it(self):
        self.assertTrue(self.switch([(12, "setts", "scheme"), (0, "embedded", "scheme")], self.SETTS)["setts"])
        most = self.switch([(14, "setts", "scheme"), (0, "embedded", "scheme")], self.ASPHALT)
        self.assertAlmostEqual(most["m2"]["setts"] / sum(most["m2"].values()), 0.43, delta=0.02)
        self.assertFalse(most["setts"])
        self.assertIsNone(most["area"])
        self.assertFalse(self.switch(self.ASPHALT, self.ASPHALT, lambda line, s: "setts")["setts"])   # (none of setts as built: left alone)

    # (a place on the leg clear of the main track's bed, and one on the main clear of the leg's)
    LEG, MAIN = shapely.Point(50 + 40 * math.sin(math.radians(20)), 40 - 40 * math.cos(math.radians(20)) + 1.0), shapely.Point(64, -1)

    def test_asphalt_stays_where_nobody_says_setts(self):
        j = self.switch(self.SETTS, self.ASPHALT)
        self.assertEqual({q[4] for q in j["asphalt"]}, {"not read"})
        self.assertFalse(any(q[3] for q in j["asphalt"]))

    def test_asphalt_read_as_setts_turns(self):
        j = self.switch(self.SETTS, self.ASPHALT, lambda line, s: "setts")
        self.assertTrue(j["area"].contains(self.LEG) and j["area"].contains(self.MAIN))

    def test_asphalt_answered_stays_whatever_the_reading(self):
        for source in ("user", "surface", "review", "piece"):
            j = self.switch(self.SETTS, [(0, "embedded", source)], lambda line, s: "setts")
            self.assertEqual({q[4] for q in j["asphalt"]}, {"answered"}, source)
            if j["setts"]:
                self.assertFalse(j["area"].contains(self.LEG), source)

    def test_the_area_leaves_out_an_answer_where_its_track_leaves_the_setts(self):
        j = self.switch(self.SETTS, [(8, "setts", "scheme"), (0, "embedded", "user")])
        tracks, beds = net(straight(50, 90), branch(50))
        own, main = js.bed_of(tracks[1], beds[1], 8.5, 16), js.bed_of(tracks[0], beds[0], 0, 16)
        self.assertGreater(own.intersection(main).area, 2)
        self.assertAlmostEqual(j["area"].intersection(own).area, 0, places=3)

    def test_asphalt_read_as_asphalt_stays_and_is_cut_out(self):
        j = self.switch([(0, "setts", "scheme")], [(5, "setts", "scheme"), (0, "embedded", "scheme")], lambda line, s: "embedded")
        self.assertTrue(j["setts"])
        self.assertTrue(j["area"].contains(self.MAIN))
        self.assertFalse(j["area"].contains(self.LEG))

    def test_what_is_not_read_goes_with_the_rest(self):
        why = lambda *read: js.judged([(0, 10 * k, 10 * k + m, q, False) for k, (m, q) in enumerate(read)])[-1][3:]  # noqa: E731
        self.assertEqual(why((9, "setts"), (9, None)), (True, "not read, the rest setts"))
        self.assertEqual(why((3, "setts"), (9, None)), (False, "not read"))   # (too little was read)
        self.assertEqual(why((9, "setts"), (2, "embedded"), (9, None)), (False, "not read"))   # (as at Chotkovy sady)
        self.assertEqual(why((9, None)), (False, "not read"))

    def test_a_leg_in_grass_is_no_part_of_the_area(self):
        for style in ("grass", "ballast", "panel"):
            j = self.switch(self.SETTS, [(5, "setts", "scheme"), (0, style, "scheme")])
            self.assertTrue(j["setts"])
            self.assertFalse(j["area"].contains(self.LEG), style)

    def test_a_bed_of_grass_between_two_of_setts_is_not_filled_over(self):
        lines = [straight(-30, 30, y) for y in (0, 3, 6)] + [[(0, -4 + k) for k in range(15)]]   # (and a track across all three)
        tracks, beds = net(*lines)
        for style, over in (("grass", False), ("embedded", True)):
            (j,) = js.junctions(tracks, beds, whole(lines, ["setts", style, "setts", "setts"]), lambda g: EVERYWHERE, lambda line, s: "setts")
            self.assertEqual(j["area"].contains(shapely.Point(3, 3)), over, style)

    def test_a_reading_is_of_the_track_it_lies_on(self):
        seen = js.reader({"strips": [{"line": [[0, 0], [100, 0]], "runs": [[0, 40, "setts", "sure", ""], [40, 60, "unsure", "", ""], [60, 100, "embedded", "likely", ""]]}]})
        beside = lambda y: shapely.LineString([(0, y), (100, y)])  # noqa: E731
        self.assertEqual([seen(beside(0.5), s) for s in (20, 50, 80)], ["setts", None, "embedded"])
        self.assertIsNone(seen(beside(3.0), 20))   # (the street's second track)
        self.assertIsNone(seen(shapely.LineString([(20, -20), (20, 20)]), 20))   # (one across it)
        self.assertEqual(seen(shapely.LineString([(100, 0), (0, 0)]), 80), "setts")   # (drawn the other way)
        self.assertEqual(js.pieces(beside(0), 30, 70, seen), [(30, 40, "setts"), (40, 60, None), (60, 70, "embedded")])

    def test_the_kept_readings_are_read_and_a_missing_file_stops_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "readings.json"
            f.write_text(json.dumps({"strips": [{"line": straight(0, 100), "runs": [[0, 50, "setts", 1], [50, 100, "embedded", 1]]}]}), encoding="utf-8")
            seen, sha = js.kept_readings(f)
            line = shapely.LineString(straight(0, 100))
            self.assertEqual([seen(line, 20), seen(line, 80)], ["setts", "embedded"])
            self.assertEqual(len(sha), 8)
            with self.assertRaises(FileNotFoundError):
                js.kept_readings(Path(d) / "none.json")
        self.assertTrue(js.READINGS.exists())   # (committed: reports/review)

    def test_the_street_is_the_survey_s_own_ground_and_no_island(self):
        ring = lambda x0, y0, x1, y1: [[x0, y0, 200], [x1, y0, 200], [x1, y1, 200], [x0, y1, 200]]  # noqa: E731
        dtm = {"areas": [{"c": "road", "r": ring(0, 0, 10, 10), "h": [ring(4, 4, 6, 6)]}, {"c": "island", "r": ring(10, 0, 20, 10)},
                         {"c": "tram", "r": ring(20, 0, 30, 10)}, {"c": "road", "l": 1, "r": ring(30, 0, 40, 10)}]}
        street = js.streets(dtm)([(0, 0, 0, shapely.box(0, 0, 50, 10))])
        self.assertEqual([street.contains(shapely.Point(x, 5)) for x in (2, 5, 15, 25, 35)], [True, False, False, True, False])

    def test_what_is_written_is_read_back(self):
        lines = [straight(50, 90), branch(50)]
        found = js.junctions(*net(*lines), whole(lines, ["setts", "setts"]), lambda g: EVERYWHERE)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(js.write(found, "abc", Path(d) / "j.json"), 1)
            back = json.loads((Path(d) / "j.json").read_text(encoding="utf-8"))
        self.assertEqual((back["format"], back["graph"], back["readings"]), (1, "abc", None))
        r = back["areas"][0][0]
        self.assertAlmostEqual(shapely.Polygon(list(zip(r[::2], r[1::2]))).area, found[0]["area"].area, delta=0.03 * found[0]["area"].area)

    def test_a_hole_is_written_too(self):
        q = shapely.Point(0, 0).buffer(12).difference(shapely.Point(0, 0).buffer(6))
        with tempfile.TemporaryDirectory() as d:
            js.write([{"setts": True, "area": q}, {"setts": False, "area": None}], "abc", Path(d) / "j.json", "0123abcd")
            back = json.loads((Path(d) / "j.json").read_text(encoding="utf-8"))
        self.assertEqual([len(rings) for rings in back["areas"]], [2])
        self.assertEqual(back["readings"], "0123abcd")


if __name__ == "__main__":
    unittest.main()
