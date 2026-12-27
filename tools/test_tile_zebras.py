# SPDX-License-Identifier: AGPL-3.0-or-later
"""The zebra paint per tile (tools/tile_zebras.py, #1059): python -P -E tools/test_tile_zebras.py. Data for one alone."""
import json
import os
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_file  # noqa: E402
import tile_zebras as tz  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T, E0, N0 = 500.0, 0.0, 0.0


def far(xy):
    return np.full(len(xy), 99.0)


def flat(xs, ys):
    return np.full(len(np.asarray(xs)), 200.0)


class Bars(unittest.TestCase):
    def test_a_bar_on_the_first_half_of_each_metre_three_metres_across(self):
        # (9.7 m in 20 pieces of 0.485 m, as the page walks it: a bar on every other piece)
        B = tz.bars([(0.0, 0.0), (9.7, 0.0)])
        self.assertEqual(len(B), 10)
        self.assertEqual([round(b[0][0], 4) for b in B[:3]], [0.2425, 1.2125, 2.1825])
        mid, ends, corners = B[1]
        self.assertEqual([round(v, 3) for e in ends for v in e], [1.212, tz.HALF, 1.212, -tz.HALF])
        self.assertEqual([round(c[0], 3) for c in corners], [0.97, 1.455, 1.455, 0.97])
        self.assertEqual([c[1] for c in corners], [1.5, 1.5, -1.5, -1.5])

    def test_no_bar_on_a_track_and_none_off_the_ground(self):
        way = [(0.0, 0.0), (19.4, 0.0)]

        def track_dist(xy):           # (a track along x = 10)
            return np.abs(np.asarray(xy)[:, 0] - 10.0)
        out, counts = tz.cut([way], track_dist, flat, T, E0, N0)
        Q = out[(0, 0)]
        self.assertEqual(counts["bars"], 20)
        self.assertEqual(counts["on a track"], 3)                                  # (the bars within 1.75 m of it)
        self.assertEqual(counts["drawn"], 17)
        self.assertTrue((np.abs(Q[:, :, 0].mean(axis=1) - 10.0) >= tz.OFF_TRACK).all())
        self.assertTrue(np.allclose(Q[:, :, 2], 200.0 + tz.OVER))

        def half(xs, ys):             # (no ground east of x = 15)
            return np.where(np.asarray(xs) < 15.0, 200.0, np.nan)
        out, counts = tz.cut([way], far, half, T, E0, N0)
        self.assertGreater(counts["off the ground"], 0)
        self.assertLess(float(out[(0, 0)][:, :, 0].max()), 15.0)

    def test_a_crossing_a_photo_shows_painted_over_the_tracks_keeps_its_bars_there(self):
        ways = [[(0.0, 0.0), (19.4, 0.0)], [(0.0, 50.0), (19.4, 50.0)]]

        def track_dist(xy):
            return np.abs(np.asarray(xy)[:, 0] - 10.0)
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))

            def over_of(*facts):
                with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                    json.dump({"zebraTracks": {"ways": [{"id": i, "at": at} for i, at in facts]}}, f)
                return tz.painted_over([8, 7], ways, root)
            over = over_of((7, [10.0, 51.0]))
            self.assertEqual(over, {1})
            # (8 was read 400 m off, 9 is no way here: the run ends, naming both)
            with self.assertRaisesRegex(SystemExit, r"8 at \[10.0, 400.0\]; 9 at"):
                over_of((7, [10.0, 51.0]), (8, [10.0, 400.0]), (9, [0.0, 0.0]))
        out, counts = tz.cut(ways, track_dist, flat, T, E0, N0, over=over)
        self.assertEqual((counts["painted over a track"], counts["on a track"], counts["drawn"]), (3, 3, 37))
        Q = out[(0, 0)]
        near = np.abs(Q[:, :, 0].mean(axis=1) - 10.0) < tz.OFF_TRACK
        self.assertEqual((int(near.sum()), set(Q[near][:, :, 1].mean(axis=1).round().tolist())), (3, {50.0}))

    @unittest.skipUnless(all(os.path.exists(os.path.join(ROOT, *p)) for p in (("raw", "osm"), ("data", "city.graph.json"))), "no OSM extract or graph here")
    def test_every_crossing_of_the_facts_is_in_the_citys_streets(self):
        import city_osm
        roads = [r for r in city_osm.city_roads()[1] if r.get("z") and len(r["p"]) >= 2]
        self.assertTrue(tz.painted_over([r.get("id") for r in roads], [r["p"] for r in roads]))

    def test_a_bar_goes_to_the_tile_its_middle_lies_in(self):
        out, counts = tz.cut([[(490.3, 100.0), (509.7, 100.0)]], far, flat, T, E0, N0)
        self.assertEqual(sorted(out), [(0, 0), (1, 0)])
        self.assertEqual(sum(len(q) for q in out.values()), counts["drawn"])

    def test_a_cut_of_some_tiles_is_a_cut_of_every_tile_cut_to_them(self):
        ways = [[(490.3, 100.0), (509.7, 100.0)], [(1200.0, 100.0), (1210.0, 100.0)]]
        full, _ = tz.cut(ways, far, flat, T, E0, N0)
        part, _ = tz.cut(ways, far, flat, T, E0, N0, only={(1, 0), (2, 0)})
        self.assertEqual(sorted(part), [(1, 0), (2, 0)])
        for k in part:
            self.assertTrue(np.array_equal(part[k], full[k]))

    def test_a_tiles_key_is_its_bars_and_the_ground_they_stand_on(self):
        index = {"graph": "g1", "tiles": [{"e": e, "n": 0, "ground": {"digest": f"g{e}"}} for e in (0, 1, 2)]}

        def keys(ways, index=index):
            C, _, tl, _ = tz.placed(ways, far, T, E0, N0)
            return tz.keyed(C, tl, index, T, E0, N0)
        ways = [[(490.3, 100.0), (509.7, 100.0)], [(1200.0, 100.0), (1210.0, 100.0)]]
        a = keys(ways)
        self.assertEqual(sorted(a), [(0, 0), (1, 0), (2, 0)])
        b = keys([ways[0], [(1200.0, 101.0), (1210.0, 101.0)]])
        self.assertEqual([k for k in a if a[k] != b[k]], [(2, 0)])
        g = {**index, "tiles": index["tiles"][:1] + [{"e": 1, "n": 0, "ground": {"digest": "new"}}] + index["tiles"][2:]}
        self.assertEqual([k for k in a if a[k] != keys(ways, g)[k]], [(1, 0)])
        # (a bar whose middle lies in tile 0 and a corner on tile 1's ground: tile 0 reads tile 1's ground too)
        C = np.array([[[499.8, 0.0], [500.2, 0.0], [500.2, 3.0], [499.8, 3.0]]])
        x, y = tz.keyed(C, np.array([[0, 0]]), index, T, E0, N0), tz.keyed(C, np.array([[0, 0]]), g, T, E0, N0)
        self.assertNotEqual(x[(0, 0)], y[(0, 0)])


class Made(unittest.TestCase):
    def test_a_signalled_node_with_no_way_gets_a_crossing_across_the_nearest_car_road(self):
        road = {"p": [[0.0, 0.0], [100.0, 0.0]], "w": 8.0, "c": 1, "f": 0}
        foot = {"p": [[0.0, 3.0], [100.0, 3.0]], "w": 3.0, "c": 0, "f": 1}
        narrow = {"p": [[0.0, 1.0], [100.0, 1.0]], "w": 3.0, "c": 1, "f": 0}
        painted = [[(60.0, -4.0), (60.0, 4.0)]]
        got = tz.made([(30.0, 0.5), (61.0, 0.0), (30.0, 40.0)], painted, [road, foot, narrow])
        # (the first: kerb to kerb across the 8 m road; the second has its painted way 1 m off; the third no road near)
        self.assertEqual(len(got), 1)
        (ax, ay), (bx, by) = got[0]
        self.assertEqual((ax, bx), (30.0, 30.0))
        self.assertEqual(sorted((round(ay, 6), round(by, 6))), [-3.5, 4.5])


class File(unittest.TestCase):
    def test_the_files_and_the_index(self):
        out, _ = tz.cut([[(100.0, 100.0), (109.7, 100.0)]], far, flat, T, E0, N0)
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data", "tiles"))
            index = {"tile": T, "origin": [E0, N0], "graph": "g1",
                     "tiles": [{"name": "e0_n0", "e": 0, "n": 0, "box": [0, 0, 500, 500], "ground": {"bytes": 9, "digest": "x"}},
                               {"name": "e1_n0", "e": 1, "n": 0, "box": [500, 0, 1000, 500], "ground": {"bytes": 9, "digest": "y"}}]}
            tile_file.put("e1_n0", "zebras", b"old", root)   # (an earlier build's bars on a tile that has none now)
            tz.write(out, "g1", index, root)
            with open(os.path.join(root, "data", "tiles.json"), encoding="utf-8") as f:
                idx = json.load(f)
            t = {e["name"]: e for e in idx["tiles"]}
            self.assertEqual(t["e0_n0"]["ground"], {"bytes": 9, "digest": "x"})       # (the ground's entry kept)
            self.assertEqual(t["e0_n0"]["zebras"]["count"], len(out[(0, 0)]))
            self.assertEqual(idx["layers"]["zebras"], {"over": tz.OVER})
            self.assertFalse(os.path.exists(tile_file.path("e1_n0", "zebras", root)))
            self.assertEqual(os.listdir(os.path.join(root, "data", "tiles")), ["e0_n0.objects.bin"])   # (#1149)
            h, payload = tile_file.read("e0_n0", "zebras", root)
            v = np.array(struct.unpack(f"<{len(payload) // 4}f", payload)).reshape(-1, 4, 3) + np.asarray(h["o"])
            self.assertEqual(h["bars"], len(v))
            # (tile 0, 0 of the real grid lies 1,000 km from the city's frame: single floats from its middle hold 3 cm
            # there, a tenth of a millimetre in the city; the bars' own round trip is tile_file's)
            self.assertLess(float(np.abs(v - out[(0, 0)]).max()), 0.05)
            h2, p2 = tile_file.unpack(tz.zebras_file("e0_n0", "g1", out[(0, 0)], (0.0, 0.0, 500.0, 500.0)))
            v2 = np.array(struct.unpack(f"<{len(p2) // 4}f", p2)).reshape(-1, 4, 3) + np.asarray(h2["o"])
            self.assertLess(float(np.abs(v2 - out[(0, 0)]).max()), 1e-4)


if __name__ == "__main__":
    unittest.main()
