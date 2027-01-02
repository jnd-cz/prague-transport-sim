# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tile_platforms.py: a stop's strip as triangles, and its tile's file (#1058).

    python -P -E tools/test_tile_platforms.py
"""
import math
import os
import struct
import sys
import tempfile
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
        project = staticmethod(lambda e, x, y: min(100.0, max(0.0, x if e != 8 else 100.0 - x)))

    def things(self, stops, ground=FLAT, rail_of=lambda e: None if e == 9 else RAIL, **kwargs):
        return tp.furniture(stops, {"a": {"code": "B", "lines": ["9", "22"]}}, self.Net, rail_of, ground, 500, 0, 0, **kwargs)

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

    def test_board_uses_its_own_tile_and_ground_and_only_the_observed_stop(self):
        st = {"id": "a", "name": "Stop", "dir": 1, "point": [7, 40], "post": [[7, 40], -2.3],
              "band": [1.5, 3.9], "p0": [7, 0], "p1": [7, 40], "surveyed": True}
        ground = lambda x, y: 200 + x / 100  # noqa: E731
        out, counts = tp.furniture([st, {**st, "id": "b"}], {"a": {"code": "B"}}, self.Net,
                                   lambda e: RAIL, ground, 500, -35, 0, boards={"a": {}})
        self.assertEqual((counts["signs"], counts["boards"]), (2, 1))
        self.assertEqual(out[(0, -1)]["boards"], [])
        mast = out[(-1, -1)]["boards"][0]
        self.assertEqual(mast, {"id": "a", "name": "Stop", "code": "B", "x": 32, "y": -3, "z": 200.32,
                                "h": 0, "back": 8, "across": 3})
        blob = tp.platforms_file("e-1_n-1", "g", [], (-535, -500, -35, 0), out[(-1, -1)])
        header, _ = tile_file.unpack(blob)
        self.assertEqual((header["boards"], header["o"][2]), ([mast], 200.32))

    def test_a_board_read_on_the_orthophoto_stands_where_it_was_read(self):
        st = {"id": "a", "name": "S", "dir": -1, "point": [7, 40], "post": [[7, 41], 2.3],
              "band": [1.5, 3.9], "p0": [7, 80], "p1": [7, 40], "surveyed": True}
        out, _ = self.things([st], boards={"a": {"at": [58.25, 4.4]}}, shelters=[(58, 4)])   # by a shelter, and past the drawn band
        b = out[(0, 0)]["boards"][0]
        self.assertEqual((b["x"], b["y"], b["back"], b["across"], b["read"]), (58.25, 4.4, 17.2, 4.4, True))
        self.assertNotIn("read", self.things([st], boards={"a": {}})[0][(0, 0)]["boards"][0])
        for at in ([58, -4], [58, 2.0], [58, 13], [90, 4]):        # the other side, in the trams' way, too far, past the platform's end
            with self.assertRaisesRegex(ValueError, "not on its platform"):
                self.things([st], boards={"a": {"at": at}})

    def test_a_board_read_beyond_the_stops_own_edge_stands_on_the_platforms_next(self):
        class Net(self.Net):                                       # edge 8 follows 7 and is drawn towards it: x = 200 - m
            at = staticmethod(lambda e, m: (m, 0.0) if e != 8 else (200.0 - m, 0.0))
            project = staticmethod(lambda e, x, y: min(100.0, max(0.0, x if e != 8 else 200.0 - x)))
        st = {"id": "a", "name": "S", "dir": -1, "point": [7, 80], "post": [[7, 81], 2.3],
              "band": [1.5, 3.9], "p0": [8, 60], "p1": [7, 80], "surveyed": True}
        put = lambda at: tp.furniture([st], {}, Net, lambda e: RAIL, FLAT, 500, 0, 0, boards={"a": {"at": at}})  # noqa: E731
        b = put([120, 4])[0][(0, 0)]["boards"][0]
        self.assertEqual((b["x"], b["y"], b["back"], b["across"]), (120, 4, 39, 4))
        self.assertAlmostEqual(abs(b["h"]), math.pi, places=3)
        with self.assertRaisesRegex(ValueError, "not on its platform"):
            put([150, 4])

    def test_a_board_said_to_be_absent_is_not_among_them(self):
        self.assertEqual(tp.board_sites({"pidBoards": {"a": {}}, "pidBoardsAbsent": {"b": {}}}), {"a": {}})
        with self.assertRaisesRegex(ValueError, "both there and absent"):
            tp.board_sites({"pidBoards": {"a": {}}, "pidBoardsAbsent": {"a": {}}})

    def test_board_clears_shelters_and_vienna_kerb_in_reverse_direction(self):
        st = {"id": "a", "name": "S", "dir": -1, "point": [7, 40], "post": [[7, 40], -5.9],
              "band": [5, 7], "p0": [7, 80], "p1": [7, 40], "vienna": 5}
        out, _ = self.things([st], boards={"a": {}}, shelters=[(51, 6)])
        b = out[(0, 0)]["boards"][0]
        self.assertEqual((b["x"], b["y"], b["back"]), (56, 6.5, 16))
        rule = {**st, "shelter": [[7, 52], -6.5, "P.3"]}
        out, _ = self.things([rule], boards={"a": {}}, shelters=[(47, -6)])
        self.assertEqual(out[(0, 0)]["boards"][0]["back"], 7)
        with self.assertRaisesRegex(ValueError, "no room"):
            self.things([{**st, "p0": [7, 48]}], boards={"a": {}})
        with self.assertRaisesRegex(ValueError, "clearance"):
            self.things([{**st, "band": [5, 6]}], boards={"a": {}})
        with self.assertRaisesRegex(ValueError, "unplaced"):
            self.things([st], boards={"x": {}})

    def test_bridge_board_uses_sloping_sidewalk_not_the_street_below(self):
        import tile_decks
        def deck(z):
            return [(30, -5, z), (38, -5, z + 0.8), (30, -1, z)]

        st = {"id": "a", "name": "S", "dir": 1, "point": [7, 40], "post": [[7, 40], -2.3],
              "band": [1.5, 3.9], "p0": [7, 0], "p1": [7, 40], "surveyed": True}
        # Mast at (32, -3). The triangle's centroid may belong to a neighbouring tile.
        blob = tile_decks.decks_file("near", "g", {"sidewalk": deck(200) + deck(209), "slab": deck(200.3),
                                                   "roof": deck(200.4)}, (33, -500, 533, 0))
        with tempfile.TemporaryDirectory() as root:
            entry = tile_file.put("near", "decks", blob, root)
            tiles = [{"name": "near", "e": 1, "n": -1, "decks": entry}, {"name": "far", "e": 4, "n": -1, "decks": entry}]
            index = {"tile": 500, "origin": [467, 0], "tiles": tiles}
            read = tp.board_decks(index, root)
            out, counts = self.things([st], ground=lambda x, y: 191, boards={"a": {}}, deck=read)
            self.assertEqual((counts["on deck"], out[(0, -1)]["boards"][0]["z"]), (1, 200.2))
            self.assertIsNone(read(32, -3, 191))
            self.assertIsNone(read(35, -1, 200))
            # A published layer in the objects file takes precedence over stale build output.
            tile_file.put("near", "objects", tile_file.objects_file("near", "g", [("decks", blob)]), root)
            tile_file.put("near", "decks", b"stale", root)
            self.assertAlmostEqual(tp.board_decks(index, root)(32, -3, 200.5), 200.2, places=4)

    def test_a_tile_of_signs_alone(self):
        things = {"signs": [{"id": "a", "x": 1.0, "y": 2.0, "z": 201.0, "h": 0.0, "name": "S", "code": None, "lines": [], "request": False}],
                  "shelters": []}
        head, payload = tile_file.unpack(tp.platforms_file("e0_n0", "g1", [], (0.0, 0.0, 500.0, 500.0), things))
        self.assertEqual((head["strips"], head["runs"], head["o"][2], len(payload)), (0, [0, 0], 201.0, 0))
        self.assertEqual(head["signs"], things["signs"])


if __name__ == "__main__":
    unittest.main()
