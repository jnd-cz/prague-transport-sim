# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_setts.py on small nets: where a junction begins and ends, what is filled, whose surface it takes.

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
        # (clear of each other where the lines are 2 x HALF apart: a curve of 40 m is there after some 14 m)
        self.assertAlmostEqual(leg[0][1], math.sqrt(2 * 40 * 2 * js.HALF), delta=2)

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

    def test_a_junction_is_of_one_surface(self):
        lines = [straight(50, 90), branch(50)]
        tracks, beds = net(*lines)
        one = lambda *s: js.junctions(tracks, beds, whole(lines, s), lambda g: EVERYWHERE)[0]  # noqa: E731
        self.assertTrue(one("setts", "embedded")["setts"])
        self.assertFalse(one("embedded", "embedded")["setts"])
        self.assertIsNone(one("embedded", "embedded")["area"])

    def test_what_is_written_is_read_back(self):
        lines = [straight(50, 90), branch(50)]
        found = js.junctions(*net(*lines), whole(lines, ["setts", "setts"]), lambda g: EVERYWHERE)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(js.write(found, "abc", Path(d) / "j.json"), 1)
            back = json.loads((Path(d) / "j.json").read_text(encoding="utf-8"))
        r = back["areas"][0][0]
        self.assertAlmostEqual(shapely.Polygon(list(zip(r[::2], r[1::2]))).area, found[0]["area"].area, delta=0.03 * found[0]["area"].area)


if __name__ == "__main__":
    unittest.main()
