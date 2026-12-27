# SPDX-License-Identifier: AGPL-3.0-or-later
"""The buildings, walls and trees per tile (tools/tile_objects.py, #715 stage D step 5): python -P -E tools/test_tile_objects.py.

Made-up models in metres on a flat ground at 200 m: a flat-roofed block over a track (a passage, lifted), a tall flat
block on OSM's apartments (a panel house, its foundation sunk), a church, a bridge model left as it is, one block over a
tile's edge; trees and a wall; their files and the index's entries in a temporary data folder."""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_file  # noqa: E402
import tile_objects as to  # noqa: E402

T, E0, N0 = 500.0, 0.0, 0.0    # (tiles of 500 m from the frame's origin, for the test)


def box(x0, y0, x1, y1, z0, z1):
    """A block's triangles: its four walls and its flat roof (corners in turn, as data/city.bld.bin's)."""
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    tri = []
    for i in range(4):
        (ax, ay), (bx, by) = c[i], c[(i + 1) % 4]
        tri += [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z0), (bx, by, z1), (ax, ay, z1)]
    tri += [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    return np.array(tri, float)


def bld(models, q=0.05):
    """data/city.geo.json's `buildings` and data/city.bld.bin of `models` [(points, kind)], one chunk each."""
    blob, chunks, v = bytearray(), [], 0
    for P, k in models:
        o = [round(float(P[:, 0].mean()), 1), round(float(P[:, 1].mean()), 1), round(float(P[:, 2].mean()), 1)]
        blob += np.rint((P - o) / q).astype("<i2").tobytes()
        chunks.append({"o": o, "v": v, "n": len(P), "b": [len(P)], **({"k": [k]} if k else {})})
        v += len(P)
    return {"file": "city.bld.bin", "q": q, "chunks": chunks}, bytes(blob)


class Rules(unittest.TestCase):
    def test_arch_reader_selects_only_bridge_models(self):
        data, blob = bld([(box(0, 0, 1, 1, 190, 200), 0), (box(1, 1, 3, 3, 200, 202), 1)])
        (p, k), = to.decode_buildings(data, blob, only_kind=1)
        self.assertEqual(k, 1)
        np.testing.assert_array_equal(p, to.decode_buildings(data, blob)[1][0])

    def test_completed_walk_changes_only_the_model_tiles_reaching_it(self):
        from unittest.mock import patch
        import geo
        # The model belongs to tile 0 but reaches tile 1. Its neighbour in 2 does not.
        data, blob = bld([(box(410, 20, 530, 40, 190, 200), 1), (box(1250, 0, 1255, 5, 200, 202), 0)])
        entries = [{"e": i, "n": 0} for i in range(3)]
        index = {"tile": T, "origin": [E0, N0], "tiles": entries}
        with tempfile.TemporaryDirectory() as root:
            os.mkdir(os.path.join(root, "data"))

            def keys(end, source):
                walk = {"id": "test", "axis": [510, 30, 600, 30], "spans": [0, end], "completeWalk": "right", "source": source}
                with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                    json.dump({"bridgeEdges": {"crossings": [walk]}}, f)
                with patch("layer_keys.now", return_value={geo.tile_name(i, 0): {} for i in range(3)}):
                    return to.plan(index, {"buildings": data}, blob, None, root=root, every=True, log=lambda _: None)[2]
            before = keys(75, "citation")
            self.assertEqual(before, keys(75, "revised citation"))
            after = keys(80, "citation")
            self.assertEqual({k for k in after if after[k] != before[k]}, {geo.tile_name(i, 0) for i in range(2)})

    def test_expanding_the_index_preserves_overlapping_footprints_and_breaks_new_ties_by_way(self):
        square = [(0, 0), (1, 0), (1, 1), (0, 1)]
        rail = [{"id": 7, "k": "retail", "p": square}, {"id": 8, "k": "yes", "p": square}]
        outer = [{"id": 3, "k": "office", "p": square},
                 {"id": 2, "k": "garage", "p": [(x + 2, y) for x, y in square]},
                 {"id": 1, "k": "church", "p": [(x + 2, y) for x, y in square]}]
        original = to.building_kinds(rail, log=lambda _: None)
        for extra in (outer, outer[::-1]):
            kind = to.building_kinds(rail, extra, log=lambda _: None)
            self.assertEqual(original(0.5, 0.5), kind(0.5, 0.5))
            self.assertEqual(kind(2.5, 0.5), "church")
            self.assertEqual(kind(4, 4), "yes")

    def test_building_box_culls_only_points_clear_of_every_track(self):
        import shapely
        tree = shapely.STRtree([shapely.LineString([(-50, 0), (50, 0)]), shapely.LineString([(0, 0), (0, 5)])])
        for xy in ([(0, 0)], [(-20, 25), (30, -25)], [(-5, 0), (6, to.PASSAGE_NEAR), (7, 9)], [(99, 99), (100, 100)]):
            xs, ys = np.asarray(xy).T
            want = np.zeros(len(xy), bool)
            want[tree.query(shapely.points(xy), predicate="dwithin", distance=to.PASSAGE_NEAR)[0]] = True
            np.testing.assert_array_equal(to.passage_points(tree, xs, ys), want)

    def test_the_classes(self):
        # (the build's alone since #1145: the page draws each building in its tile's class and classifies none)
        with open(os.path.join(to.ROOT, "src", "buildings.js"), encoding="utf-8") as f:
            self.assertNotIn("buildingClass", f.read())
        self.assertEqual(to.building_class("apartments", 0.9, 20, 300), "panel")
        self.assertEqual(to.building_class("yes", 0.95, 5, 700), "industrial")
        self.assertEqual(to.building_class("chapel", 0, 5, 10), "church")
        self.assertEqual(to.building_class("yes", 0.2, 30, 900), "old")
        self.assertAlmostEqual(to.flat_share(box(0, 0, 10, 10, 0, 5)), 1.0)


class Cut(unittest.TestCase):
    def setUp(self):
        self.models = [(box(100, 103, 120, 107, 201.0, 215.0), 0),    # (over the track along y = 105, its corners within 2.5 m)
                       (box(300, 300, 330, 330, 200.0, 230.0), 0),    # (on OSM's apartments: a panel house, 30 x 30 m)
                       (box(350, 100, 360, 110, 200.0, 220.0), 0),    # (on OSM's chapel)
                       (box(200, 400, 260, 410, 205.0, 209.0), 1),    # (a bridge model)
                       (box(495, 50, 515, 60, 200.0, 210.0), 0)]      # (over the edge of tiles 0 and 1, more in 1)
        bgeo, blob = bld(self.models)
        self.geo = {"buildings": bgeo, "trees": [[50.0, 60.0, 1], [700.0, 60.0, 4]],
                    "walls": [{"p": [[10.0, 10.0], [20.0, 10.0]], "h": 3}]}
        self.blob = blob
        ground = lambda xs, ys: np.full(len(np.asarray(xs)), 200.0)  # noqa: E731
        near = lambda xs, ys: np.abs(np.asarray(ys) - 105.0) < to.PASSAGE_NEAR  # noqa: E731

        def kind_at(x, y):
            return "apartments" if 300 <= x <= 330 else "chapel" if 350 <= x <= 360 else "yes"
        self.out, self.counts = to.cut(self.geo, blob, ground, near, kind_at, T, E0, N0, log=lambda *a: None)

    def test_each_object_to_its_tile_with_the_builds_heights(self):
        b0 = {round(float(P[:, 0].min())): (P, c, k, lift) for P, c, k, lift in self.out[(0, 0)]["buildings"]}
        # (the passage: its points under the ground plus PASSAGE_CLEAR come up to 206.3; not sunk)
        P, c, k, lift = b0[100]
        self.assertEqual((lift, round(float(P[:, 2].min()), 2)), (206.3, 206.3))
        # (the panel house: its foundation sunk SINK m; the chapel a church; the bridge as it was)
        P, c, k, lift = b0[300]
        self.assertEqual((c, lift, round(float(P[:, 2].min()), 2)), ("panel", 0.0, 197.5))
        self.assertEqual(b0[350][1], "church")
        P, c, k, lift = b0[200]
        self.assertEqual((c, k, round(float(P[:, 2].min()), 2)), ("bridge", 1, 205.0))
        # (the block over the tiles' edge, its middle at x 505: whole in tile 1, its box reaching both)
        self.assertEqual(len(self.out[(1, 0)]["buildings"]), 1)
        self.assertEqual(self.counts["span"], {1: 4, 2: 1})
        self.assertEqual(self.out[(0, 0)]["trees"], [[50.0, 60.0, 1, 200.0]])
        self.assertEqual(self.out[(1, 0)]["trees"], [[700.0, 60.0, 4, 200.0]])
        self.assertEqual(self.out[(0, 0)]["walls"], [{"p": [[10.0, 10.0, 200.0], [20.0, 10.0, 200.0]], "h": 3}])

    def test_a_run_of_some_tiles_writes_theirs_as_a_run_of_every_tile(self):
        # (#1243: the tiles asked for get the records a run of every tile gives them, and no other tile any; the trees
        # are planted with the buildings within the margin as roofs, which are not written)
        ground = lambda xs, ys: np.full(len(np.asarray(xs)), 200.0)  # noqa: E731
        near = lambda xs, ys: np.abs(np.asarray(ys) - 105.0) < to.PASSAGE_NEAR  # noqa: E731
        seen = []

        def plant(trees, buildings, keep=None):
            seen.append((len(trees), len(buildings)))
            return [[t[0], t[1], t[2], 200.0] for t in trees], {}
        full, _ = to.cut(self.geo, self.blob, ground, near, lambda x, y: "yes", T, E0, N0, log=lambda *a: None, plant=plant)
        for only in ({(1, 0)}, {(0, 0)}):
            part, _ = to.cut(self.geo, self.blob, ground, near, lambda x, y: "yes", T, E0, N0, log=lambda *a: None,
                             plant=plant, only=only, margin=100.0)
            self.assertEqual(set(part), only)
            for layer in to.LAYERS:
                a, b = full[next(iter(only))].get(layer, []), part[next(iter(only))].get(layer, [])
                self.assertEqual(len(a), len(b), layer)
                for x, y in zip(a, b):
                    if layer == "buildings":
                        self.assertTrue(np.array_equal(x[0], y[0]) and x[1:] == y[1:])
                    else:
                        self.assertEqual(x, y)
        # (tile 1: its own block, none of tile 0's within 100 m of it (the chapel ends 140 m off), its own tree alone;
        # tile 0: its four blocks and, as a roof, tile 1's over the edge, its own tree alone)
        self.assertEqual(seen[1:], [(1, 1), (1, 5)])

    def test_the_tiles_an_objects_box_reaches(self):
        r = to.reach(self.geo, self.blob, T, E0, N0)
        self.assertEqual(r[(1, 0)], {(0, 0), (1, 0)})     # (the block over the edge, its middle in tile 1)
        self.assertEqual(r[(0, 0)], {(0, 0)})

    def test_a_solid_that_is_a_stops_shelter_is_left_out(self):
        # (a 4 x 1.9 m shelter along x at (52, 300); a solid 3.6 x 1.8 m and 2.6 m high on it is the shelter; the house
        # 3 m beside it covers none of it; a 12 m tower on the footprint is too tall to be one; a metre-wide record is
        # no shelter)
        recs = [{"kind": "shelter", "x": 52.0, "y": 300.0, "heading": 0.0, "length": 4.0, "width": 1.9},
                {"kind": "shelter", "x": 80.0, "y": 300.0, "heading": 30.0, "length": 4.0, "width": 1.9},
                {"kind": "shelter", "x": 400.0, "y": 400.0, "heading": 0.0, "length": 4.0, "width": 1.0},
                {"kind": "bench", "x": 52.0, "y": 300.0}]
        boxes = to.shelter_boxes(recs)
        self.assertEqual(len(boxes), 2)
        self.assertEqual(len(boxes[0][0]), 8 * 4)                                 # (a sample every 0.5 m)
        solid, house = box(50.2, 299.1, 53.8, 300.9, 200.0, 202.6), box(57, 296, 67, 306, 200.0, 208.0)
        tower = box(50.2, 299.1, 53.8, 300.9, 200.0, 212.0)
        self.assertTrue(to.surrogate(solid, boxes))
        self.assertFalse(to.surrogate(house, boxes))
        self.assertFalse(to.surrogate(tower, boxes))
        self.assertFalse(to.surrogate(box(48, 296, 58, 304, 200.0, 203.0), boxes))   # (a kiosk over it: 10 times its area)
        bgeo, blob = bld([(solid, 0), (house, 0), (solid, 1)])
        ground = lambda xs, ys: np.full(len(np.asarray(xs)), 200.0)  # noqa: E731
        out, counts = to.cut({"buildings": bgeo}, blob, ground, lambda xs, ys: np.zeros(len(np.asarray(xs)), bool),
                             lambda x, y: "yes", T, E0, N0, log=lambda *a: None, shelters=boxes)
        self.assertEqual(counts["surrogates"], 1)
        self.assertEqual(sorted(k for _, _, k, _ in out[(0, 0)]["buildings"]), [0, 1])   # (the house, and a bridge model stays)
        self.assertEqual(self.counts["surrogates"], 0)

    def test_a_bridge_model_goes_through_the_cutter_and_stays_in_its_own_tile(self):
        class Half:      # (a cutter that leaves the model's first triangle, moved far east: what it returns is written)
            def cut(self, P):
                return np.asarray(P, float)[:3] + np.array([900.0, 0.0, 0.0])

        class Nothing:
            def cut(self, P):
                return np.zeros((0, 3))
        ground = lambda xs, ys: np.full(len(np.asarray(xs)), 200.0)  # noqa: E731
        near = lambda xs, ys: np.zeros(len(np.asarray(xs)), bool)  # noqa: E731
        out, _ = to.cut(self.geo, self.blob, ground, near, lambda x, y: "yes", T, E0, N0, log=lambda *a: None, bridges=Half())
        got = [(P, c, k) for P, c, k, _ in out[(0, 0)]["buildings"] if k == 1]
        self.assertEqual([(len(P), c) for P, c, _ in got], [(3, "bridge")])       # (in the tile of its uncut middle)
        self.assertGreater(float(got[0][0][:, 0].min()), 1000)
        out, _ = to.cut(self.geo, self.blob, ground, near, lambda x, y: "yes", T, E0, N0, log=lambda *a: None, bridges=Nothing())
        self.assertFalse(any(k == 1 for layers in out.values() for _, _, k, _ in layers["buildings"]))   # (nothing left: no record)

    def test_the_index_says_whether_the_bridge_models_are_cut(self):
        for cut, want in ((False, None), (True, 1)):
            with tempfile.TemporaryDirectory() as root:
                os.makedirs(os.path.join(root, "data", "tiles"))
                index = {"tile": T, "origin": [E0, N0], "graph": "g1", "tiles": []}
                to.write(self.out, "g1", 0.05, index, root, bridges_cut=cut)
                with open(os.path.join(root, "data", "tiles.json"), encoding="utf-8") as f:
                    self.assertEqual(json.load(f)["layers"]["buildings"].get("bridges"), want)

    def test_the_files_and_the_index(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data", "tiles"))
            # (an index with a ground entry of tile 0, and an earlier walls file of tile 1 that now has none)
            index = {"tile": T, "origin": [E0, N0], "graph": "g1",
                     "tiles": [{"name": "e0_n0", "e": 0, "n": 0, "box": [0, 0, 500, 500], "ground": {"bytes": 9, "digest": "x"}}]}
            tile_file.put("e1_n0", "walls", b"old", root)
            sizes = to.write(self.out, "g1", 0.05, index, root)[0]
            with open(os.path.join(root, "data", "tiles.json"), encoding="utf-8") as f:
                idx = json.load(f)
            t = {e["name"]: e for e in idx["tiles"]}
            self.assertEqual(t["e0_n0"]["ground"], {"bytes": 9, "digest": "x"})    # (the ground's entry kept)
            self.assertEqual((t["e0_n0"]["buildings"]["count"], t["e1_n0"]["buildings"]["count"]), (4, 1))
            self.assertNotIn("walls", t["e1_n0"])
            self.assertFalse(os.path.exists(tile_file.path("e1_n0", "walls", root)))
            # (two files a tile at the most, #1149: the layers are sections of its objects file)
            self.assertEqual(sorted(os.listdir(os.path.join(root, "data", "tiles"))), ["e0_n0.objects.bin", "e1_n0.objects.bin"])
            with open(tile_file.path("e0_n0", "objects", root), "rb") as f:
                blob = f.read()
            self.assertEqual(t["e0_n0"]["objects"], {"bytes": len(blob), "digest": tile_file.digest(blob)})
            self.assertEqual(list(tile_file.sections(blob)), [k for k in ("buildings", "trees", "walls") if k in t["e0_n0"]])
            self.assertEqual(idx["layers"]["buildings"]["classes"], list(to.CLASSES))
            self.assertEqual(sorted(sizes), ["buildings", "trees", "walls"])
            # (the buildings file read back: its vertices within q of the placed points, in order)
            h, payload = tile_file.read("e0_n0", "buildings", root)
            V = np.frombuffer(payload, "<i2").reshape(-1, 3) * h["q"] + np.asarray(h["o"])
            P = np.concatenate([P for P, *_ in self.out[(0, 0)]["buildings"]])
            self.assertLess(float(np.abs(V - P).max()), 0.026)
            self.assertEqual(h["b"], [len(P) for P, *_ in self.out[(0, 0)]["buildings"]])
            self.assertEqual([to.CLASSES[c] for c in h["c"]], [c for _, c, _, _ in self.out[(0, 0)]["buildings"]])
            self.assertEqual(h["k"], [0, 0, 0, 1])
            with open(tile_file.path("e0_n0", "buildings", root), "rb") as f:
                self.assertEqual(tile_file.digest(f.read()), t["e0_n0"]["buildings"]["digest"])


class Ground_triangles(unittest.TestCase):
    """CityGround.triangles: the ground's triangles in a box, as `levels` reads them (tools/tile_decks.py ground_cut)."""

    def ground(self):
        import network
        G = network.GRID
        side = int(T // G) + 1
        # (a tile at (0, 0) of two triangles in its first cell: a street's and a bed's, sloping; network.Survey._tile's arrays)
        lx, ly, lz = np.array([0.0, G, G, 0.0]), np.array([0.0, 0.0, G, G]), np.array([200.0, 200.5, 201.0, 200.2])
        start = np.zeros(side * side + 1, np.int64)
        start[1:] = 2
        g = {"x0": 0.0, "y0": 0.0, "side": side, "start": start, "tris": np.array([0, 1]), "TV": np.array([[0, 1, 2], [0, 2, 3]]),
             "lx": lx, "ly": ly, "lz": lz, "TK": np.array([0, 1], np.int8), "TA": np.array([1, 0])}

        class Survey:
            kinds, names = ["survey", "bed"], ["", "road"]

            def _tile(self, key):
                return g

        cg = to.CityGround.__new__(to.CityGround)
        cg.root, cg.T, cg.E0, cg.N0, cg.samples = "", T, E0, N0, None
        cg.names, cg.sv = {(0, 0): "e0_n0"}, {(0, 0): Survey()}
        return cg

    def test_the_triangles_in_a_box_are_those_levels_reads(self):
        cg = self.ground()
        V, K, C = cg.triangles(0.2, 0.2, 1.0, 1.0)
        self.assertEqual(V.shape, (2, 3, 3))
        self.assertEqual(K.tolist(), ["survey", "bed"])
        self.assertEqual(C.tolist(), ["road", ""])
        xs, ys = np.array([1.5, 0.3]), np.array([0.3, 1.5])
        pt, z, kind, _ = cg.levels(xs, ys)
        for p, h, k in zip(pt.tolist(), z.tolist(), kind.tolist()):
            t = V[K.tolist().index(k)]
            a, b, c = t
            d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            u = ((xs[p] - a[0]) * (c[1] - a[1]) - (ys[p] - a[1]) * (c[0] - a[0])) / d
            w = ((b[0] - a[0]) * (ys[p] - a[1]) - (b[1] - a[1]) * (xs[p] - a[0])) / d
            self.assertAlmostEqual(a[2] + u * (b[2] - a[2]) + w * (c[2] - a[2]), h)
        # (off the tiles: none)
        self.assertEqual(len(cg.triangles(900.0, 900.0, 950.0, 950.0)[0]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
