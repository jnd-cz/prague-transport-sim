# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tile_keys.py: a tile's key from the city's files by place and from what its block's process read (#715 C5).
Small made-up cities here; the keys of the real city are tools/city_ground.py --plan's.

    python -P -E tools/test_tile_keys.py
"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402
import tile_keys as K  # noqa: E402

E0, N0 = -1487, -2089   # (Anděl's tile)


def box(e, n):
    return geo.tile_box(e, n)


def graph(edges, passes=(), kinds=None):
    """A graph of `edges` [[(x, y), ...]] (metres), each end a node of its own, in track_graph's file shape."""
    xy, nodes, a, b = [], [], [], []
    for p in edges:
        flat = [round(p[0][0] * 1000), round(p[0][1] * 1000)]
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            flat += [round(x1 * 1000) - round(x0 * 1000), round(y1 * 1000) - round(y0 * 1000)]
        xy.append(flat)
        a.append(len(nodes) // 2)
        nodes += [round(p[0][0] * 1000), round(p[0][1] * 1000)]
        b.append(len(nodes) // 2)
        nodes += [round(p[-1][0] * 1000), round(p[-1][1] * 1000)]
    n = len(edges)
    return {"format": 1, "build": "test", "nodes": {"xy": nodes, "kind": kinds or ["end"] * (len(nodes) // 2)},
            "edges": {"a": a, "b": b, "src": ["di"] * n, "records": [[f"{p[0][0]:.0f}"] for p in edges], "length": [1] * n, "xy": xy},
            "passes": [v for p in passes for v in p]}


def city(edges, heights=None, passes=()):
    g = graph(edges, passes)
    d = {"city.graph.json": g}
    if heights is not None:
        d["city.heights.json"] = {"format": 1, "graph": "test", "step": 2.0, "z": heights, "src": [[]] * len(edges)}
    return d


def renumbered(edges, heights, passes, order):
    """The same city with its edges in another order (order[k]: the old index of the new k-th)."""
    new = {old: k for k, old in enumerate(order)}
    return ([edges[o] for o in order], [heights[o] for o in order],
            [(new[a], ka, new[b], kb) for a, ka, b, kb in passes])


class Spread(unittest.TestCase):
    def test_a_record_within_reach_of_a_tile_goes_into_it(self):
        S = K.Sums([(E0, N0), (E0 + 5, N0)])
        x0, y0, x1, y1 = box(E0, N0)
        B = [(x1 + 199, y0 + 10, x1 + 199.5, y0 + 20),     # 199 m east of the tile
             (x1 + 201, y0 + 10, x1 + 202, y0 + 20),       # 201 m east
             (x0 - 150, y1 + 150, x0 - 140, y1 + 160)]     # 150 m off its north-west corner
        rec, tile = S.spread(B, 200.0)
        self.assertEqual(sorted(zip(rec.tolist(), tile.tolist())), [(0, 0), (2, 0)])

    def test_a_long_record_reaches_every_tile_it_passes(self):
        S = K.Sums([(E0 + k, N0) for k in range(6)])
        x0, y0, _, _ = box(E0, N0)
        rec, tile = S.spread([(x0 + 10, y0 + 10, x0 + 2600, y0 + 20)], 200.0)
        self.assertEqual(sorted(tile.tolist()), list(range(6)))

    def test_a_record_of_no_place_reaches_none(self):
        S = K.Sums([(E0, N0)])
        rec, _ = S.spread([(-np.inf, -np.inf, np.inf, np.inf), (np.nan, 0, 1, 1)], 200.0)
        self.assertEqual(len(rec), 0)


class Places(unittest.TestCase):
    def setUp(self):
        x0, y0, x1, y1 = box(E0, N0)
        self.cells = [(E0, N0), (E0 + 3, N0)]
        self.edges = [[(x0 + 10, y0 + 10), (x0 + 200, y0 + 10)],
                      [(x0 + 200, y0 + 10), (x0 + 400, y0 + 50)],
                      [(x1 + 1010, y0 + 100), (x1 + 1100, y0 + 100)]]   # (in the far tile only)
        self.heights = [[100, 101], [101, 102, 103], [200, 201]]
        self.passes = [(0, 1, 1, 0)]

    def digests(self, edges=None, heights=None, passes=None):
        return K.places_of(city(edges or self.edges, heights or self.heights, passes or self.passes), self.cells)

    def test_the_same_city_the_same_keys(self):
        self.assertEqual(self.digests(), self.digests())

    def test_expansion_invalidates_the_neighbor_but_leaves_the_far_tile_alone(self):
        a = city(self.edges)
        cells = [self.cells[0], (E0 + 8, N0)]
        before = K.places_of(a, cells)
        a["extra tiles"] = [(E0 + 9, N0)]
        after = K.places_of(a, cells)
        self.assertEqual([k for k in before if before[k] != after[k]], [geo.tile_name(*cells[1])])

    def test_edges_renumbered_keep_every_key(self):
        e, h, p = renumbered(self.edges, self.heights, self.passes, [2, 0, 1])
        self.assertEqual(self.digests(e, h, p), self.digests())

    def test_an_edge_changed_changes_the_tiles_it_reaches_only(self):
        near, far = K.geo.tile_name(*self.cells[0]), K.geo.tile_name(*self.cells[1])
        h = [list(v) for v in self.heights]
        h[2][0] = 199
        a, b = self.digests(), self.digests(heights=h)
        self.assertNotEqual(a[far]["edges"], b[far]["edges"])
        self.assertEqual(a[near], b[near])

    def test_a_long_edge_changed_far_from_a_tile_leaves_its_key(self):
        # (#1044's proof: a change along a long edge 300 m from a tile left it stale and its mesh as it was)
        x0, y0, x1, y1 = box(E0, N0)
        long = [(x0 + 10 + 10 * k, y0 + 100) for k in range(200)]            # (2 km east from the tile)
        edges, heights = [long], [[100 + k for k in range(1000)]]
        cells = [(E0, N0), (E0 + 3, N0)]
        a = K.places_of(city(edges, heights, []), cells)
        far = [list(heights[0])]
        far[0][900] += 1                                                     # (1.8 km along: in the far tile's reach)
        b = K.places_of(city(edges, far, []), cells)
        near, there = K.geo.tile_name(*cells[0]), K.geo.tile_name(*cells[1])
        self.assertEqual(a[near]["edges"], b[near]["edges"])
        self.assertNotEqual(a[there]["edges"], b[there]["edges"])
        # (a gap in the heights from the near tile to the change: the gap is filled between its ends, so the near
        # tile's stretch reaches the far end's height)
        gap = [list(heights[0])]
        for k in range(100, 905):
            gap[0][k] = None
        c = K.places_of(city(edges, gap, []), cells)
        gap[0][905] += 1
        d = K.places_of(city(edges, gap, []), cells)
        self.assertNotEqual(c[near]["edges"], d[near]["edges"])

    def test_a_pass_changed_changes_the_edges_it_joins(self):
        near = K.geo.tile_name(*self.cells[0])
        a, b = self.digests(), self.digests(passes=[(0, 1, 1, 1)])
        self.assertNotEqual(a[near]["edges"], b[near]["edges"])

    def test_a_field_that_is_no_record_reaches_every_tile(self):
        c = city(self.edges, self.heights, self.passes)
        a = K.places_of(c, self.cells)
        c["city.heights.json"]["step"] = 1.0
        b = K.places_of(c, self.cells)
        self.assertTrue(all(a[t]["fields"] != b[t]["fields"] and a[t]["edges"] == b[t]["edges"] for t in a))

    def test_the_street_files_own_keys_are_no_part_of_a_key(self):
        # (#1208: the squares' keys the street file holds change with every build of it; its cell is a field)
        c = city(self.edges, self.heights, self.passes)
        c["city.streets.json"] = {"format": 1, "cell": 300.0, "squares": [], "keys": {"tiles": {}, "reads": {"a": 1}}}
        a = K.places_of(c, self.cells)
        c["city.streets.json"]["keys"] = {"tiles": {}, "reads": {"b": 2}}
        self.assertEqual(K.places_of(c, self.cells), a)
        c["city.streets.json"]["cell"] = 150.0
        b = K.places_of(c, self.cells)
        self.assertTrue(all(a[t]["fields"] != b[t]["fields"] for t in a))

    def test_the_street_files_survey_log_and_a_left_file_are_no_part_of_a_key(self):
        # (#1208: the survey log, a summary of the whole city, made every square and tile stale; the squares' own file
        # is no input of their keys, load(leave=))
        c = city(self.edges, self.heights, self.passes)
        c["city.streets.json"] = {"cell": 300.0, "squares": [], "survey": {"carriageway": {"areas": 1}}}
        a = K.places_of(c, self.cells)
        c["city.streets.json"]["survey"] = {"carriageway": {"areas": 2}}
        self.assertEqual(K.places_of(c, self.cells), a)
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            for name, v in (("city.graph.json", c["city.graph.json"]), ("city.streets.json", c["city.streets.json"])):
                with open(os.path.join(root, "data", name), "w", encoding="utf-8") as f:
                    json.dump(v, f)
            self.assertIn("city.streets.json", K.load(root, mesh=False, osm=False))
            self.assertEqual(set(K.load(root, mesh=False, osm=False, leave=("city.streets.json",))), {"city.graph.json"})

    def test_shelters_and_posted_headroom_by_place(self):
        # (#1208: both sat whole in every tile's fields: one shelter changed made every tile and square stale)
        x0, y0, x1, _ = box(E0, N0)
        c = city(self.edges, self.heights, self.passes)
        c["city.dtm.json"] = {"areas": [], "shelters": [{"x": x0 + 20, "y": y0 + 20, "ring": [[x0 + 18, y0 + 19], [x0 + 22, y0 + 21]]},
                                                        {"x": x1 + 1050, "y": y0 + 20, "ring": [[x1 + 1048, y0 + 19], [x1 + 1052, y0 + 21]]}]}
        c["city.structures.json"] = {"format": 1, "graph": 1, "headroom": [{"p": [[x0 + 30, y0 + 5], [x0 + 60, y0 + 5]], "mh": 3.3}]}
        a = K.places_of(c, self.cells)
        near, far = K.geo.tile_name(*self.cells[0]), K.geo.tile_name(*self.cells[1])
        c["city.dtm.json"]["shelters"][1]["x"] += 1
        b = K.places_of(c, self.cells)
        self.assertEqual(a[near], b[near])
        self.assertNotEqual(a[far]["areas"], b[far]["areas"])
        self.assertEqual(a[far]["fields"], b[far]["fields"])
        c["city.structures.json"]["headroom"][0]["mh"] = 3.5
        d = K.places_of(c, self.cells)
        self.assertNotEqual(b[near]["edges"], d[near]["edges"])
        self.assertEqual(b[far], d[far])

    def test_the_tracks_frame_by_place(self):
        # (#1407: an edge's run and s with its stretch, a junction's area by its outline)
        x0, y0, x1, _ = box(E0, N0)
        c = city(self.edges, self.heights, self.passes)
        ring = lambda x: {"p": [[x, y0 + 5], [x + 9, y0 + 5], [x + 9, y0 + 9]], "h": []}  # noqa: E731
        n = len(self.edges)
        c["city.trackframe.json"] = {"format": 1, "graph": 1, "unit": 0.0001, "run": [7] * n, "dir": [1] * n, "ph": [[0, 5]] * n, "junction": [[]] * n,
                                     "areas": [ring(x0 + 20), ring(x1 + 1050)]}
        a = K.places_of(c, self.cells)
        near, far = K.geo.tile_name(*self.cells[0]), K.geo.tile_name(*self.cells[1])
        c["city.trackframe.json"]["areas"][1] = ring(x1 + 1051)
        b = K.places_of(c, self.cells)
        self.assertEqual(a[near], b[near])
        self.assertNotEqual(a[far]["areas"], b[far]["areas"])
        c["city.trackframe.json"]["run"] = [8] + [7] * (n - 1)
        d = K.places_of(c, self.cells)
        self.assertNotEqual(b[near]["edges"], d[near]["edges"])

    def test_the_frame_is_an_input_of_the_ground_alone(self):
        # (the street's squares and the objects are keyed without a mesh: neither reads it, #1407)
        from unittest import mock
        for mesh, left in ((None, False), ("a folder", False), (False, True)):
            with mock.patch.object(K, "load") as load, mock.patch.object(K, "places_of"):
                K.places([], mesh=mesh, leave=("city.streets.json",))
            self.assertEqual(K.FRAME in load.call_args.args[3], left)
            self.assertIn("city.streets.json", load.call_args.args[3])

    def test_the_survey_by_place_and_a_line_of_no_place_everywhere(self):
        x0, y0, _, _ = box(E0, N0)
        c = city(self.edges, self.heights, self.passes)
        c["city.dtm.json"] = {"areas": [{"c": "road", "l": 0, "r": [[x0 + 5, y0 + 5, 200.0], [x0 + 50, y0 + 5, 200.0], [x0 + 50, y0 + 50, 200.0]]}]}
        c["city.zps.json"] = {"kinds": ["a"], "lines": [[0, 0, 0, x0 + 1, y0 + 1, 200.0, x0 + 9, y0 + 9, 200.0], [0, 0, 0, None, None, None]]}
        a = K.places_of(c, self.cells)
        near, far = K.geo.tile_name(*self.cells[0]), K.geo.tile_name(*self.cells[1])
        self.assertTrue(a[near]["areas"].endswith(".1") and a[far]["areas"].endswith(".0"))
        self.assertTrue(a[near]["lines"].endswith(".2") and a[far]["lines"].endswith(".1"))   # (the line of no place in both)

    def test_a_stop_point_keeps_its_key_when_its_edge_is_renumbered(self):
        # (batch I renumbered the edges: city.platforms.json's points named 426 for 429, and every tile went stale)
        x0, y0, _, _ = box(E0, N0)
        e, h, p = renumbered(self.edges, self.heights, self.passes, [2, 0, 1])

        def with_point(edges, heights, passes, edge):
            c = city(edges, heights, passes)
            c["city.speeds.json"] = {"dir": [1] * len(edges)}
            c["city.platforms.json"] = {"platforms": [], "points": [{"on": [x0 + 100, y0 + 12], "edge": edge, "src": "truth"}]}
            return K.places_of(c, self.cells)
        self.assertEqual(with_point(e, h, p, 1), with_point(self.edges, self.heights, self.passes, 0))   # (edge 0 is now 1)

    def test_a_fill_reaches_its_own_tiles_and_the_files_words_none(self):
        x0, y0, _, _ = box(E0, N0)
        fills = {"about": "pits", "rule": {"a": 1}, "filled": [{"x": x0 + 50, "y": y0 + 50, "cells": [[10, 10, 200.0], [11, 12, 200.0]]}]}
        c = city(self.edges, self.heights, self.passes)
        c["ipr.fills.json"] = fills
        a = K.places_of(c, self.cells)
        c["ipr.fills.json"] = dict(fills, about="pits and ramps", rule={"a": 2})
        self.assertEqual(K.places_of(c, self.cells), a)
        near, far = K.geo.tile_name(*self.cells[0]), K.geo.tile_name(*self.cells[1])
        self.assertTrue(a[near]["fills"].endswith(".1") and a[far]["fills"].endswith(".0"))

    def test_geoportal_walls_trees_and_lod2_chunks_by_their_extent(self):
        x0, y0, x1, _ = box(E0, N0)
        far = K.geo.tile_name(*self.cells[1])
        verts = np.array([[0, 0, 0], [100, 0, 0], [0, 100, 20]], "<i2")       # (5 m at q 0.05)
        geo_file = {"walls": [{"p": [[x0 + 5, y0 + 5], [x0 + 30, y0 + 5]], "h": 3}], "trees": [[x0 + 50, y0 + 50, 1]],
                    "buildings": {"file": "city.bld.bin", "q": 0.05,
                                  "chunks": [{"o": [x1 + 1400.0, y0 + 50.0, 300.0], "v": 0, "n": 3, "b": [3]}]}}
        c = city(self.edges, self.heights, self.passes)
        c["city.geo.json"], c["city.bld.bin"] = geo_file, verts.tobytes()
        a = K.places_of(c, self.cells)
        near = K.geo.tile_name(*self.cells[0])
        self.assertTrue(a[near]["geo"].endswith(".2") and a[far]["geo"].endswith(".1"))
        c["city.bld.bin"] = np.array([[0, 0, 0], [100, 0, 0], [0, 100, 21]], "<i2").tobytes()   # (a vertex 5 cm up)
        b = K.places_of(c, self.cells)
        self.assertNotEqual(a[far]["geo"], b[far]["geo"])
        self.assertEqual(a[near], b[near])

    def test_a_triangle_hashed_from_its_least_corner_on(self):
        o = np.array([0.0, 0.0])
        x0, y0, _, _ = box(E0, N0)
        V = np.array([[x0 + 10, -(y0 + 10), 200], [x0 + 20, -(y0 + 10), 201], [x0 + 10, -(y0 + 20), 202]], np.int32)
        out = []
        for F in ([[0, 1, 2]], [[1, 2, 0]], [[0, 2, 1]]):   # (the same turned; then the other way round)
            S = K.Sums(self.cells[:1])
            K._add_mesh(S, V, np.array(F, np.uint32), o, 200.0)
            out.append(S.digests()[K.geo.tile_name(*self.cells[0])]["terrain"])
        self.assertEqual(out[0], out[1])
        self.assertNotEqual(out[0], out[2])


class Fields(unittest.TestCase):
    def test_lists_of_an_entry_per_edge_and_the_rest(self):
        per, rest = K.split_fields({"format": 1, "graph": "x", "provenance": {}, "step": 2.0, "styles": [1, 2, 3],
                                    "lift": {"step": 5, "v": [[], [1], []]}, "headroom": [1, 2]}, 3)
        self.assertEqual(sorted(per), ["lift.v", "styles"])
        self.assertEqual(rest, {"format": 1, "step": 2.0, "lift.step": 5, "headroom": [1, 2]})


class Stale(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "tools"))
        os.makedirs(os.path.join(self.root, "data"))
        self.write("tools/a.py", "x = 1\n")
        self.write("data/truth.json", json.dumps({"groundPlaces": {"p": 1}, "stops": {"s": 1}}))
        self.write("raw/grid.tif", "raster")
        import stepcache
        self.hashes = stepcache.Hashes(self.root)
        self.reads = {"python": sys.version.split()[0], "packages": {}, "modules": {"tools/a.py": self.hashes.state("tools/a.py")},
                      "inputs": {"raw/grid.tif": self.hashes.state("raw/grid.tif"),
                                 "data/truth.json": {"sections": {"groundPlaces": stepcache.section_hash({"p": 1})}},
                                 "data/city.dtm.json": "an old hash"},
                      "listings": {}}
        self.now = {"t1": {s: "0" for s in K.SOURCES}, "t2": {s: "0" for s in K.SOURCES}}
        self.keys = {"format": K.FORMAT, "tiles": {}, "reads": {}}
        K.note_block(self.keys, ["t1"], self.now, self.reads)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def write(self, r, text):
        p = os.path.join(self.root, r)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def stale(self, now=None):
        return K.stale(["t1", "t2"], now or self.now, self.keys, self.root)

    def test_nothing_changed_but_a_tile_never_built(self):
        self.assertEqual(self.stale(), {"t2": ["not built"]})   # (a placed file's own hash is no reason: data/city.dtm.json)

    def test_a_module_changed(self):
        self.write("tools/a.py", "x = 2\n")
        self.assertEqual(self.stale()["t1"], ["code tools/a.py"])

    def test_the_queues_modules_are_no_code_of_a_tile(self):
        # (#1208: keys from before hold the heavy jobs' queue among a block's modules; a change there is no reason)
        import stepcache
        for r in stepcache.QUEUE:
            self.write(r, "q = 1\n")
            self.reads["modules"][r] = self.hashes.state(r)
            self.reads["inputs"][r] = self.hashes.state(r)
        K.note_block(self.keys, ["t1"], self.now, self.reads)
        for r in stepcache.QUEUE:
            self.write(r, "q = 22\n")
        self.assertNotIn("t1", self.stale())
        self.write("tools/a.py", "x = 2\n")
        self.assertEqual(self.stale()["t1"], ["code tools/a.py"])

    def test_the_extracts_hash_sidecar_is_no_input(self):
        # (#1208: osm_local.base_id writes it with the extract's date: another in each checkout that fetched anew)
        import stepcache
        for r in stepcache.DERIVED:
            self.write(r, "1:1 abc\n")
            self.reads["inputs"][r] = self.hashes.state(r)
        K.note_block(self.keys, ["t1"], self.now, self.reads)
        for r in stepcache.DERIVED:
            self.write(r, "1:2 abc\n")
        self.assertNotIn("t1", self.stale())

    def test_a_raster_changed(self):
        self.write("raw/grid.tif", "another raster")
        self.assertEqual(self.stale()["t1"], ["input raw/grid.tif"])

    def test_truth_by_the_sections_read(self):
        self.write("data/truth.json", json.dumps({"groundPlaces": {"p": 1}, "stops": {"s": 2}}))
        self.assertNotIn("t1", self.stale())
        self.write("data/truth.json", json.dumps({"groundPlaces": {"p": 2}, "stops": {"s": 2}}))
        self.assertEqual(self.stale()["t1"], ["input data/truth.json"])

    def test_a_place_changed(self):
        now = {t: dict(v) for t, v in self.now.items()}
        now["t1"]["edges"] = "1"
        self.assertEqual(self.stale(now)["t1"], ["places edges"])

    def test_keys_written_and_read_back(self):
        K.save_keys(self.root, self.keys)
        self.assertEqual(K.load_keys(self.root), self.keys)
        self.assertEqual(K.load_keys(os.path.join(self.root, "none"))["tiles"], {})


if __name__ == "__main__":
    unittest.main()
