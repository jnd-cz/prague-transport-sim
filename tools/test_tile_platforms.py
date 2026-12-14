# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tile_platforms.py: a stop's strip as triangles, and its tile's file (#1058).

    python -P -E tools/test_tile_platforms.py
"""
import math
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_file  # noqa: E402
import tile_platforms as tp  # noqa: E402

AT = lambda m: (m, 0.0)             # noqa: E731  (a track along the x axis)
HEAD = lambda m: (1.0, 0.0)         # noqa: E731
RAIL = lambda m: 200.0 + 0.01 * m   # noqa: E731  (a 1 % climb)
FLAT = lambda x, y: 199.9           # noqa: E731
CLEAR = lambda pts: True            # noqa: E731


def strip(d=1, m0=10.0, m1=50.0, ground=FLAT, clear=CLEAR, outer=4.1):
    return tp.strip(AT, HEAD, RAIL, d, m0, m1, 1.5, outer, ground, clear)


class Strip(unittest.TestCase):
    def test_a_strip_lies_right_of_the_way_trams_run(self):
        tops, kerbs, left = strip()
        self.assertEqual(left, 0.0)
        self.assertEqual(len(tops), 20 * 2)                        # 20 pieces of 2 m, two triangles each
        self.assertEqual(len(kerbs), 20 * 4 + 2 * 2)               # the two long faces, and the two ends
        ys = {round(p[1], 3) for t in tops for p in t}
        self.assertEqual(ys, {-1.5, -4.1})                         # right of a track running +x
        self.assertEqual({round(p[1], 3) for t in strip(d=-1, m0=50.0, m1=10.0)[0] for p in t}, {1.5, 4.1})
        for t in tops:
            for x, _, z in t:
                self.assertAlmostEqual(z, RAIL(x) + tp.TOP)        # TOP over the top of rail there

    def test_the_kerbs_go_down_to_the_rail_and_the_ground(self):
        _, kerbs, _ = strip()
        zs = lambda y: sorted({round(p[2] - RAIL(p[0]), 3) for t in kerbs for p in t if abs(p[1] - y) < 1e-6})  # noqa: E731
        self.assertEqual(zs(-1.5)[0], -tp.KERB_UNDER)              # the track's side: under the top of rail
        self.assertAlmostEqual(min(p[2] for t in kerbs for p in t if abs(p[1] + 4.1) < 1e-6), 199.9 - tp.GROUND_UNDER)
        # (ground over the strip's top: the far face still ends under the top; off the tiles: as the track's side)
        _, high, _ = strip(ground=lambda x, y: 205.0)
        self.assertTrue(all(p[2] <= RAIL(p[0]) + tp.TOP + 1e-9 for t in high for p in t))
        _, off, _ = strip(ground=lambda x, y: math.nan)
        self.assertTrue(all(math.isfinite(p[2]) for t in off for p in t))
        _, deck, _ = strip(ground=lambda x, y: 190.0)             # (the ground 10 m under a deck's track: no wall down to it)
        self.assertAlmostEqual(min(p[2] - RAIL(p[0]) for t in deck for p in t), -tp.KERB_UNDER)

    def test_a_cross_section_near_another_track_is_left_out(self):
        clear = lambda pts: not any(29.0 < x < 33.0 for x, _ in pts)   # noqa: E731  (another track crosses at 30-32 m)
        tops, kerbs, left = strip(clear=clear)
        self.assertEqual(left, 4.0)                                # the sections at 30 and 32 m
        self.assertEqual(len(tops), (20 - 3) * 2)                  # the three pieces that touch them
        self.assertEqual(len(kerbs), (20 - 3) * 4 + 4 * 2)         # an end face either side of the gap too
        self.assertFalse(any(28.0 < p[0] < 34.0 for t in tops for p in t))

    def test_the_strips_of_a_tile(self):
        class Net:
            at = staticmethod(lambda e, m: (m, 0.0))
            heading = staticmethod(lambda e, m: (1.0, 0.0))
        stops = [{"id": "a", "dir": 1, "strip": [[7, 10.0], [7, 50.0], 1.5, 4.1]}, {"id": "b", "dir": 1},
                 {"id": "c", "dir": 1, "strip": [[7, 10.0], [8, 5.0], 1.5, 4.1]},      # on two edges
                 {"id": "d", "dir": -1, "strip": [[9, 620.0], [9, 600.0], 1.5, 4.1]}]  # an edge with no heights
        out, c = tp.build(stops, Net, lambda e: None if e == 9 else RAIL, FLAT, lambda e, pts: math.inf, 500, 0, 0)
        self.assertEqual((c["strips"], c["drawn"], c["two edges"], c["no heights"], c["metres"]), (3, 1, 1, 1, 40.0))
        self.assertEqual(list(out), [(0, 0)])
        blob = tp.platforms_file("e0_n0", "g1", out[(0, 0)], (0.0, 0.0, 500.0, 500.0))
        head, payload = tile_file.unpack(blob)
        self.assertEqual((head["layer"], head["graph"], head["strips"], head["runs"]), ("platforms", "g1", 1, [120, 252]))
        self.assertEqual(len(payload), (120 + 252) * 3 * 4)
        x, y, z = struct.unpack_from("<3f", payload)              # the first top corner, from the origin
        self.assertAlmostEqual(x + head["o"][0], 10.0, places=3)
        self.assertAlmostEqual(y + head["o"][1], -1.5, places=3)
        self.assertAlmostEqual(z + head["o"][2], RAIL(10.0) + tp.TOP, places=3)


class Furniture(unittest.TestCase):
    class Net:
        at = staticmethod(lambda e, m: (m, 0.0) if e != 8 else (100.0 - m, 0.0))   # (edge 8 is drawn the other way)
        length = {7: 100.0, 8: 100.0, 9: 100.0}

    def things(self, stops, ground=FLAT, rail_of=lambda e: None if e == 9 else RAIL):
        return tp.furniture(stops, {"a": {"code": "B", "lines": ["9", "22"]}}, self.Net, rail_of, ground, 500, 0, 0)

    def test_a_sign_and_a_shelter_stand_right_of_the_way_trams_run(self):
        st = {"id": "a", "name": "Stop", "dir": 1, "point": [7, 40.0], "surveyed": True, "request": True,
              "post": [[7, 40.5], -2.3], "shelter": [[7, 28.0], -3.4, "P.3"]}
        out, c = self.things([st, {"id": "x", "name": "No record", "dir": 1, "point": [7, 60.0]}])
        t = out[(0, -1)]                                           # (y < 0: the tile south of the track)
        self.assertEqual(t["signs"], [{"id": "a", "x": 40.5, "y": -2.3, "z": 199.9, "h": 0.0, "name": "Stop", "code": "B",
                                       "lines": ["9", "22"], "request": True}])
        self.assertEqual(t["shelters"], [{"id": "a", "x": 28.0, "y": -3.4, "z": 199.9, "h": 0.0, "name": "Stop", "model": "P.3"}])
        self.assertEqual((c["signs"], c["shelters"], c["on the ground"]), (1, 1, 2))
        # the other way along the edge: its right is the other side, its heading west
        back, _ = self.things([{**st, "dir": -1}])
        g = back[(0, 0)]["signs"][0]
        self.assertEqual((g["x"], g["y"]), (40.5, 2.3))
        self.assertAlmostEqual(abs(g["h"]), math.pi, places=3)

    def test_the_height_is_the_grounds_only_on_a_surveyed_platform_near_the_strips_top(self):
        st = {"id": "b", "name": "S", "dir": 1, "point": [7, 40.0], "post": [[7, 40.0], -2.3]}
        z = lambda s, **k: self.things([s], **k)   # noqa: E731
        top = round(RAIL(40.0) + tp.TOP, 2)
        out, c = z(st)                                             # no surveyed platform: the strip's top
        self.assertEqual((out[(0, -1)]["signs"][0]["z"], c["on the top"]), (top, 1))
        out, c = z({**st, "vienna": 3.2})                          # a Vienna-type stop: the sidewalk
        self.assertEqual(out[(0, -1)]["signs"][0]["z"], 199.9)
        out, c = z({**st, "surveyed": True}, ground=lambda x, y: 190.0)   # a deck's underside, a hole: not it
        self.assertEqual((out[(0, -1)]["signs"][0]["z"], c["ground too far"], c["far"]), (top, 1, [("S", "b", round(190.0 - RAIL(40.0) - tp.TOP, 2))]))
        out, c = z({**st, "surveyed": True}, ground=lambda x, y: math.nan)
        self.assertEqual(out[(0, -1)]["signs"][0]["z"], top)
        out, c = z({**st, "point": [9, 40.0], "post": [[9, 40.0], -2.3]}, ground=lambda x, y: math.nan)   # neither
        self.assertEqual((out, c["no height"]), ({}, 1))

    def test_a_pole_on_the_next_edge_drawn_the_other_way_keeps_the_stops_heading(self):
        st = {"id": "c", "name": "S", "dir": 1, "point": [7, 99.0], "surveyed": True, "post": [[8, 99.5], -2.3]}
        g = self.things([st])[0][(0, -1)]["signs"][0]
        self.assertEqual((g["x"], g["y"], g["h"]), (0.5, -2.3, 0.0))

    def test_a_tile_of_signs_alone(self):
        things = {"signs": [{"id": "a", "x": 1.0, "y": 2.0, "z": 201.0, "h": 0.0, "name": "S", "code": None, "lines": [], "request": False}],
                  "shelters": []}
        head, payload = tile_file.unpack(tp.platforms_file("e0_n0", "g1", [], (0.0, 0.0, 500.0, 500.0), things))
        self.assertEqual((head["strips"], head["runs"], head["o"][2], len(payload)), (0, [0, 0], 201.0, 0))
        self.assertEqual(head["signs"], things["signs"])


if __name__ == "__main__":
    unittest.main()
