# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_ground.py: a tile's run counted step by step, the tiles' order, the reports added up (#715 stage C5).
Nothing is built here: the build itself is tools/ground_mesh.py's, tried on a tile by the tool.

    python -P -E tools/test_city_ground.py
"""
import json
import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_ground as cg  # noqa: E402
import city_tile  # noqa: E402
import geo  # noqa: E402
import ground_place as gpl  # noqa: E402

# (the build's log on the trial tile, 2026-12-03, its numbers shortened)
LOG = """line city: partition in 39 s (peak 5.3 GB)
  beds: 15152 rows, 13004 rail and row pieces on the ground, 6 s (peak 5.3 GB)
  4 covers over passages, the raster cut out under 275 m2 (peak 5.3 GB)
  abutment at (-1007.5, -1512.2): 2 bed ends [0.0, 0.0] m over the face, the ground 193.84 (peak 5.3 GB)
  5 abutment lines, 307 wall stretches (25 on 116 stairs sides) (peak 5.3 GB)
  166,307 lines, 9,095 whole triangles noded with them, 82 street and lidar pieces cut finer, 35 s (peak 5.3 GB)
  177,350 faces in 9 squares, 6 s (peak 5.3 GB)
  owners: 304 faces in no piece (0.270 m²) took the nearest's, 1 s (peak 5.3 GB)
  579,989 face triangles, 2 s (peak 5.3 GB)
  stairs: 26 on their own heights (144 outline points moved, StairsHeights), 12 at one level (peak 5.3 GB)
  heights: 11 corners without one {'bed': 11}, 307 wall stretches hold 24,013 corners, 53 s (peak 5.3 GB)
  550 stairs corners on their sides' stretches stand apart, 1,068 of stairs on their own flight (peak 5.3 GB)
  weld: 295,981 points, 356,477 vertices, steps [('kerb', 91943)], 9 s (peak 5.3 GB)
  128,601 wall triangles, 1 s (peak 5.3 GB)
  edges checked, 1 s (peak 5.3 GB)
  rails checked, 2 s (peak 5.3 GB)""".splitlines()


def loc(tri=(0, 0), ver=(0, 0), points=0, cm=0.0, near=None, by=None):
    p = {"points": points, "median cm": cm, "max cm": cm, "over 1 / 5 / 20 cm": [points, 0, 0]}
    if near is not None:
        p["near the route"] = {"points": near, "median cm": cm, "max cm": cm, "over 1 / 5 / 20 cm": [near, 0, 0]}
        p["past it"] = {"points": points - near, "median cm": cm, "max cm": cm, "over 1 / 5 / 20 cm": [points - near, 0, 0]}
    if by:
        p["by what gave the height"] = {k: {"points": v, "max cm": cm} for k, v in by.items()}
    return {"vertices": {"built": 100, "written": 100, "only built": ver[0], "only written": ver[1]},
            "triangles": {"built": 50, "written": 50, "only built": tri[0], "only written": tri[1]},
            "same %": 100.0 - ver[1], "points at another height": p}


def report(tile, seconds, gb, lines=None, margins=None):
    return {"tile": tile, "seconds": seconds, "peak GB": gb,
            "steps": [{"what": "the slice cut", "s": 10.0, "peak GB": 1.0}, {"what": "35 street squares built", "s": 900.0, "peak GB": 2.0}],
            "builds": {"ring 1": {"box m": 1500, "seconds": seconds - 10, "peak GB": gb,
                                  "steps": [{"what": "partition", "s": 40.0, "peak GB": gb}, {"what": "heights", "s": 50.0, "peak GB": gb}]}},
            "lines": {ln: {"locality": v} for ln, v in (lines or {}).items()}, "margins": margins or {}}


class TheBuildsSteps(unittest.TestCase):
    def test_linux_worker_peak_starts_at_exec(self):
        with mock.patch.object(sys, "platform", "linux"), mock.patch("builtins.open", mock.mock_open(
                read_data="Name: python\nVmHWM: 1572864 kB\nVmRSS: 512 kB\n")):
            self.assertEqual(cg.worker_peak_gb(), 1.5)

    def test_each_line_of_the_log_names_its_step(self):
        got = [cg.build_step(m) for m in LOG]
        self.assertEqual(got, ["partition", "beds", "covers", None, "abutments and walls", "lines noded", "faces", "owners",
                               "face triangles", "stairs", "heights", "stairs' sides", "weld", "wall triangles", "edge check",
                               "rail check"])

    def test_a_step_is_counted_from_the_end_of_the_one_before(self):
        now = [100.0]
        st = cg.Steps(clock=lambda: now[0], peak=lambda: 1.234)
        now[0] = 103.0
        st.done("a")
        now[0] = 110.5
        st.done("b")
        self.assertEqual(st.rows, [{"what": "a", "s": 3.0, "peak GB": 1.23}, {"what": "b", "s": 7.5, "peak GB": 1.23}])
        self.assertEqual(st.seconds(), 10.5)


class TheBox(unittest.TestCase):
    def test_a_margin_is_metres_round_the_tile(self):
        x0, y0, x1, y1 = geo.tile_box(3, 5)
        self.assertEqual(city_tile.box_of(3, 5, margin=100.0), (x0 - 100.0, y0 - 100.0, x1 + 100.0, y1 + 100.0))
        self.assertEqual(city_tile.box_of(3, 5, margin=0.0), (x0, y0, x1, y1))
        a, b = geo.tile_box(2, 4), geo.tile_box(4, 6)
        self.assertEqual(city_tile.box_of(3, 5), (a[0], a[1], b[2], b[3]))

    def test_a_smaller_box_is_expected_sooner(self):
        ring, m100 = cg.expected(), cg.expected(margin=100.0)
        self.assertLess(m100, ring)
        self.assertAlmostEqual(ring, cg.BEFORE_S + sum(cg.BUILD_S))
        self.assertGreater(cg.expected(margins=(100.0, 200.0)), ring)
        self.assertGreater(cg.expected(streets=True), ring + 30 * cg.SQUARE_S)


class TheOrder(unittest.TestCase):
    def test_return_the_lane_budget_within_the_turn_and_free_memory(self):
        peaks = [8, 6, 6, 5, 5, 4, 4, 4]
        room = {"gb": 21, "cores": 8}
        self.assertEqual(cg.block_limits(room, 8, peaks, 7), (7, 14))
        self.assertEqual(cg.released_limits(room, {"gb": 10, "cores": 8}, 8, peaks, 12), (8, 21))
        self.assertEqual(cg.released_limits(room, {"gb": 6, "cores": 5}, 8, peaks, 10), (5, 16))
        self.assertEqual(cg.block_limits(room, 2, peaks, 7), (2, 14))
        self.assertEqual(cg.block_limits({"gb": 3, "cores": 1}, 8, peaks, 7), (1, 8))

    def test_every_eighth_tile_goes_first(self):
        tiles = list(range(20))
        got = cg.order(tiles)
        self.assertEqual(got[:3], [0, 8, 16])
        self.assertEqual(got[3:5], [4, 12])
        self.assertEqual(sorted(got), tiles)


class NearTheRoute(unittest.TestCase):
    def test_the_points_at_another_height_are_counted_near_and_past(self):
        V = np.array([[0, 0, 1000], [5000, 0, 1000], [5000, 5000, 1000], [0, 5000, 1000], [2500, 2500, 1000]], np.int64)
        F = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
        C = np.zeros(4, int)
        V2 = V.copy()
        V2[4, 2] += 250   # (2.5, 2.5): near
        V2[1, 2] += 30    # (5, 0): past
        rep = gpl.locality((V2, F, C), (V, F, C), near=lambda xy: xy[:, 0] < 3.0)
        p = rep["points at another height"]
        self.assertEqual(p["points"], 2)
        self.assertEqual((p["near the route"]["points"], p["near the route"]["max cm"]), (1, 25.0))
        self.assertEqual((p["past it"]["points"], p["past it"]["max cm"]), (1, 3.0))

    def test_no_point_moved_counts_none(self):
        V = np.array([[0, 0, 1000], [5000, 0, 1000], [5000, 5000, 1000]], np.int64)
        F = np.array([[0, 1, 2]])
        p = gpl.locality((V, F, np.zeros(1, int)), (V, F, np.zeros(1, int)), near=lambda xy: xy[:, 0] < 3.0)["points at another height"]
        self.assertEqual((p["points"], p["near the route"]["points"], p["past it"]["points"]), (0, 0, 0))


class TheSummary(unittest.TestCase):
    def test_the_same_is_no_vertex_and_no_triangle_in_one_only(self):
        self.assertTrue(cg.same(loc()))
        self.assertFalse(cg.same(loc(tri=(0, 1))))
        self.assertFalse(cg.same(loc(ver=(1, 0))))

    def test_the_reports_add_up(self):
        reps = [report("a", 200.0, 5.0, {"9": loc(ver=(0, 10), points=8, cm=2.0, near=3, by={"bed": 6, "street": 2})},
                       {"100 m": loc(), "200 m": loc()}),
                report("b", 300.0, 6.0, {"9": loc(ver=(0, 30), points=4, cm=7.0, near=4, by={"bed": 4}), "17": loc()},
                       {"100 m": loc(tri=(2, 3), ver=(1, 1), points=5, cm=4.0), "200 m": loc()})]
        s = cg.summary(reps)
        self.assertEqual((s["tiles"], s["seconds"]["median"], s["seconds"]["most"], s["peak GB"]["most"]), (2, 250.0, 300.0, 6.0))
        self.assertEqual(s["steps"]["street squares built"]["n"], 2)
        self.assertEqual(s["builds"]["ring 1"]["steps"]["partition"]["median"], 40.0)
        nine = s["lines"]["9"]
        self.assertEqual((nine["tiles"], nine["the same %"], nine["points at another height"]), (2, 80.0, 12))
        self.assertEqual((nine["near the route"]["points"], nine["near the route"]["max cm"], nine["past it"]["points"]), (7, 7.0, 5))
        self.assertEqual(list(nine["by what gave the height"].items())[0], ("bed", {"points": 10, "max cm": 7.0}))
        self.assertEqual(nine["near the route"]["the worst tiles"], ["b", "a"])
        self.assertEqual(s["lines"]["17"]["the same %"], 100.0)
        m = s["margins"]["100 m"]
        self.assertEqual((m["tiles"], m["the same"], m["triangles in one only"], m["vertices in one only"], m["max cm"]), (2, 1, 5, 2, 4.0))
        self.assertEqual(m["not the same"][0]["tile"], "b")
        self.assertEqual(s["margins"]["200 m"]["the same"], 2)
        text = "\n".join(cg.summary_lines(s))
        self.assertIn("100 m against the ring: 1 of 2 tiles the same", text)
        self.assertIn("line 9: 2 tiles, 80.0 % of its vertices the same", text)

    def test_a_report_with_more_margins_is_of_the_run_too(self):
        rep = {"run": {"ring": 1, "margin": None, "margins": [100.0, 200.0]}, "steps": []}
        self.assertTrue(cg.fits(rep, {"ring": 1, "margin": None, "margins": []}))
        self.assertTrue(cg.fits(rep, {"ring": 1, "margin": None, "margins": [100.0]}))
        self.assertFalse(cg.fits(rep, {"ring": 1, "margin": None, "margins": [50.0]}))
        self.assertFalse(cg.fits(rep, {"ring": 1, "margin": 100.0, "margins": []}))
        self.assertFalse(cg.fits(None, {"ring": 1, "margin": None, "margins": []}))
        self.assertFalse(cg.fits({"tile": "old"}, {"ring": 1, "margin": None, "margins": []}))

    def test_a_blocks_line_names_the_tiles_that_differ(self):
        rep = {"tile": "a", "run": {"block": 2, "margin": 100.0},
               "block": {"seconds": 120.0, "the tiles alone, seconds": 260.0, "tiles the same": 3, "tiles": 4},
               "tiles": {"a": loc(), "b": loc(tri=(2, 3), ver=(1, 1), points=5, cm=4.0), "c": {"empty": True}, "d": loc()}}
        text = cg.block_line(rep)
        self.assertIn("block 2 x 2, 100 m: 120 s as one box, 260 s the tiles alone; 3 of 4 tiles the same", text)
        self.assertIn("; b: 2 / 3 triangles and 1 / 1 vertices in one only, 5 points at another height (max 4.0 cm)", text)
        self.assertNotIn("; a:", text)

    def test_a_tiles_border_and_the_seams_between_neighbours(self):
        x0, y0, x1, y1 = geo.tile_box(3, 5)
        mm = lambda *rows: np.array([[round(x * 1000), round(y * 1000), z] for x, y, z in rows], np.int64)  # noqa: E731
        west = mm((x1, y0 + 10, 200000), (x1, y0 + 20, 200500), (x1, y0 + 20, 201500), (x0 + 5, y0 + 5, 1), (x0, y0 + 7, 2))
        b = cg.border_of(west, (x0, y0, x1, y1))
        self.assertEqual(b["E"], [(round((y0 + 10) * 1000), 200000), (round((y0 + 20) * 1000), 200500), (round((y0 + 20) * 1000), 201500)])
        self.assertEqual((len(b["W"]), b["S"], b["N"]), (1, [], []))
        ex0, ey0, ex1, ey1 = geo.tile_box(4, 5)
        east_same = mm((ex0, y0 + 10, 200000), (ex0, y0 + 20, 200500), (ex0, y0 + 20, 201500))
        east_off = mm((ex0, y0 + 10, 200030), (ex0, y0 + 20, 200500), (ex0, y0 + 20, 201500), (ex0, y0 + 30, 5))
        reps = lambda east: [{"tile": geo.tile_name(3, 5), "border": {"200 m": b}},  # noqa: E731
                             {"tile": geo.tile_name(4, 5), "border": {"200 m": cg.border_of(east, (ex0, ey0, ex1, ey1))}}]
        self.assertEqual(cg.seams(reps(east_same), "ring 1")["sides"], 0)
        s = cg.seams(reps(east_same), "200 m")
        self.assertEqual((s["sides"], s["the same"], s["not the same"]), (1, 1, []))
        s = cg.seams(reps(east_off), "200 m")
        self.assertEqual((s["sides"], s["the same"], s["points in one tile only"], s["points at another height"], s["most cm"]), (1, 0, 1, 1, 3.0))
        self.assertEqual(s["not the same"][0]["tiles"], [geo.tile_name(3, 5), geo.tile_name(4, 5)])
        # (a wall on the tiles' line is one tile's: the other has its top's height alone at that place)
        s = cg.seams(reps(mm((ex0, y0 + 10, 200000), (ex0, y0 + 20, 201500))), "200 m")
        self.assertEqual((s["the same"], s["with a wall"], s["points in one tile only"], s["not the same"]), (0, 1, 0, []))
        # (through a file: lists in place of tuples)
        import json
        self.assertEqual(cg.seams(json.loads(json.dumps(reps(east_same))), "200 m")["the same"], 1)

    def test_tiles_fall_in_blocks_on_a_fixed_grid(self):
        tiles = [(-1487, -2089), (-1486, -2089), (-1485, -2088), (-1484, -2088), (3, 5)]
        b = cg.blocks_of(tiles, 3)
        self.assertEqual(b, {(-496, -697): [(-1487, -2089), (-1486, -2089)], (-495, -696): [(-1485, -2088), (-1484, -2088)], (1, 1): [(3, 5)]})
        self.assertEqual(cg.blocks_of(tiles[:1], 3), {(-496, -697): [(-1487, -2089)]})   # (the same block whatever else is asked)
        x0, y0, x1, y1 = geo.tile_box(3, 5)
        self.assertEqual(cg.block_box([(3, 5), (4, 6)], 200.0), (x0 - 200, y0 - 200, x1 + 500 + 200, y1 + 500 + 200))

    def test_a_blocks_cost_is_its_last_runs_at_that_size_else_by_its_tiles(self):
        import tempfile
        todo = [((1, 1), [(3, 5)] * 9), ((2, 1), [(6, 5)] * 4)]
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cg.block_costs(todo, 3, d), {(1, 1): (cg.BLOCK_S[0] + 9 * cg.BLOCK_S[1], 1.5 + 0.33 * 9),
                                                          (2, 1): (cg.BLOCK_S[0] + 4 * cg.BLOCK_S[1], 1.5 + 0.33 * 4)})
            with open(os.path.join(d, "blocks.json"), "w", encoding="utf-8") as f:
                json.dump([{"block": [1, 1], "run": [3, 200.0, "c", "d"], "seconds": 90.0, "peak GB": 4.0},
                           {"block": [2, 1], "run": [4, 200.0, "c", "d"], "seconds": 50.0, "peak GB": 9.0}], f)   # (another size)
            c = cg.block_costs(todo, 3, d)
            self.assertEqual(c[(1, 1)][0], 90.0)
            self.assertAlmostEqual(c[(1, 1)][1], 4.0 * 1.15 + 0.3)
            self.assertEqual(c[(2, 1)][0], cg.BLOCK_S[0] + 4 * cg.BLOCK_S[1])
            self.assertEqual(cg.block_costs(todo, 3, d, gb=6.0)[(2, 1)][1], 6.0)

    def test_full_block_estimates_survive_a_partial_build_in_another_checkout(self):
        import tempfile
        todo = [((1, 1), [(3, 5), (4, 5)])]
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, TRAMDATA_CACHE=d):
            report = {"block": [1, 1], "run": [3], "asked": [geo.tile_name(*t) for t in todo[0][1]], "seconds": 88, "peak GB": 4}
            cg.remember_costs([report], 3)
            cg.remember_costs([{**report, "asked": report["asked"][:1], "seconds": 9}], 3)
            self.assertEqual(cg.block_costs(todo, 3, d)[(1, 1)], (88, 4 * 1.15 + 0.3))
            self.assertNotEqual(cg.block_costs([((1, 1), [(5, 5)])], 3, d)[(1, 1)][0], 88)
            with open(cg.cost_file(3), "w") as f:
                f.write("truncated")
            self.assertNotEqual(cg.block_costs(todo, 3, d)[(1, 1)][0], 88)

    def test_unchanged_spatial_digests_and_changes_to_sources_grid_or_cache(self):
        import tempfile
        import tile_keys
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cg, "ROOT", d):
            osm = Path(d, "osm")
            osm.write_bytes(b"extract")
            a, b = geo.tile_name(3, 5), geo.tile_name(4, 5)
            with mock.patch.object(city_tile, "osm_cache", return_value=str(osm)), \
                    mock.patch.object(tile_keys, "places", side_effect=lambda cells, **kw: {geo.tile_name(*t): {} for t in cells}) as make:
                cg.cached_places([a], d, d)
                self.assertEqual(cg.cached_places([a], d, d), {a: {}})
                self.assertEqual(make.call_count, 1)
                for source in [osm, Path(d, "mesh.npz"), Path(d, "data", "city.streets.bin"), Path(d, "tools", "boxed.py")]:
                    source.parent.mkdir(exist_ok=True)
                    source.write_bytes(b"new")
                    cg.cached_places([a], d, d)
                self.assertEqual(make.call_count, 5)
                self.assertEqual(cg.cached_places([b], d, d), {b: {}})
                path = Path(d, "places.json")
                saved = json.loads(path.read_text())
                saved["places"][b]["areas"] = "broken"
                path.write_text(json.dumps(saved))
                self.assertEqual(cg.cached_places([b], d, d), {b: {}})
                self.assertEqual(make.call_count, 7)

    def test_a_meshs_digest_does_not_go_by_the_order_of_its_triangles_or_vertices(self):
        V = np.array([[0, 0, 5], [1000, 0, 5], [0, 1000, 7], [1000, 1000, 9]], np.int64)
        F = np.array([[0, 1, 2], [1, 3, 2]])
        cls = np.array([1, 2])
        d = cg.mesh_digest(V, F, cls)
        perm = np.array([2, 0, 3, 1])                       # (the vertices in another order, the triangles too, each turned)
        inv = np.argsort(perm)
        self.assertEqual(cg.mesh_digest(V[perm], inv[F][::-1][:, [1, 2, 0]], cls[::-1]), d)
        self.assertNotEqual(cg.mesh_digest(V, F[:, [0, 2, 1]], cls), d)      # (a triangle facing the other way)
        self.assertNotEqual(cg.mesh_digest(V, F, np.array([2, 1])), d)       # (the classes swapped)
        moved = V.copy()
        moved[3, 2] += 1
        self.assertNotEqual(cg.mesh_digest(moved, F, cls), d)                # (a height 1 mm off)
        self.assertEqual(len(cg.mesh_digest(V[:0], F[:0], cls[:0])), 16)

    @staticmethod
    def built(d, tiles=((3, 5), (4, 5)), draw=("", "")):
        """Built tiles as --build leaves them (TILE.bin, TILE.json in d/tiles), one triangle each, and an empty
        checkout d/root with its city graph: (out, root)."""
        import ground_mesh as gm
        out, root = os.path.join(d, "tiles"), os.path.join(d, "root")
        os.makedirs(out, exist_ok=True)
        os.makedirs(os.path.join(root, "data"), exist_ok=True)
        with open(os.path.join(root, "data", "city.graph.json"), "w", encoding="utf-8") as f:
            json.dump({"build": "abcd1234"}, f)
        for k, (e, n) in enumerate(tiles):
            bx = geo.tile_box(e, n)
            V = np.array([[bx[0] + 10, bx[1] + 10, 200.0 + k], [bx[0] + 60, bx[1] + 10, 200.5], [bx[0] + 10, bx[1] + 60, 201.0]])
            Vq = np.round(V * gm.Q).astype(np.int64)
            F, cls = np.array([[0, 1, 2]]), np.array([gm.CLASS_IDS["terrain"]])
            blob, lay = gm.encode_tiles(Vq, F, cls, np.array([draw[k % len(draw)]], dtype=object), np.array([""], dtype=object))
            name = geo.tile_name(e, n)
            with open(os.path.join(out, f"{name}.bin"), "wb") as f:
                f.write(blob)
            with open(os.path.join(out, f"{name}.json"), "w", encoding="utf-8") as f:
                json.dump({"tile": name, "e": e, "n": n, "layout": lay["tiles"][0]["layout"], "covered": [7 + k], "digest": "d",
                           "built": {"triangles": 1}, "border": cg.border_of(Vq, bx)}, f)
        return out, root

    def test_built_tiles_join_into_a_file_and_stand_against_their_reports_alone(self):
        import tempfile
        from unittest import mock
        import ground_mesh as gm
        with tempfile.TemporaryDirectory() as d:
            out, root = self.built(d)
            names = [geo.tile_name(3, 5), geo.tile_name(4, 5), geo.tile_name(9, 9)]
            n, missing, size = cg.assemble(names, out, root)
            self.assertEqual((n, missing), (2, [geo.tile_name(9, 9)]))
            with open(os.path.join(root, "data", "city.ground.json"), encoding="utf-8") as f:
                layout = json.load(f)
            with open(os.path.join(root, "data", "city.ground.bin"), "rb") as f:
                blob = f.read()
            self.assertEqual((len(blob), layout["triangles"], layout["covered"], [t["name"] for t in layout["tiles"]]), (size, 2, [7, 8], names[:2]))
            V, by = gm.decode(blob, layout)                  # (it decodes as a line's file does)
            self.assertEqual((len(V), sum(len(f) for f in by.values())), (6, 2))
            # (against the tiles' reports alone: one the same, one with another border)
            alone = {names[0]: {"border": {"200 m": {k: [] for k in "WESN"}}, "built": {"triangles": 1}},
                     names[1]: {"border": {"200 m": {"W": [[1, 2]], "E": [], "S": [], "N": []}}, "built": {"triangles": 1}}}
            with mock.patch.object(cg, "report_of", side_effect=lambda t: alone.get(t)):
                r = cg.against_alone(names, out=out)
            self.assertEqual((r["tiles"], r["border the same"], r["built the same"], [x["tile"] for x in r["not the same"]]), (2, 1, 2, [names[1]]))

    def test_built_tiles_published_a_file_each_with_the_index(self):
        # (#715 stage D: the page fetches a tile's file as its window reaches it; each decodes as a line's file's tile)
        import tempfile
        import ground_mesh as gm
        import tile_file
        with tempfile.TemporaryDirectory() as d:
            out, root = self.built(d, draw=("grass", "paving"))
            a, b, gone = geo.tile_name(3, 5), geo.tile_name(4, 5), geo.tile_name(9, 9)
            os.makedirs(os.path.join(root, "data", "tiles"))
            with open(tile_file.path(gone, "ground", root), "wb") as f:   # (a tile with ground in an earlier build only)
                f.write(b"old")
            with open(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as f:   # (another layer's entries)
                json.dump({"tiles": [{"name": a, "trees": {"bytes": 9, "digest": "t"}}, {"name": gone, "ground": {"bytes": 3}}]}, f)
            n, missing, size = cg.publish([a, b, gone], out, root)
            self.assertEqual((n, missing), (2, [gone]))
            self.assertFalse(os.path.exists(tile_file.path(gone, "ground", root)))
            index = tile_file.load_index(root)
            self.assertEqual((index["graph"], index["tile"], [t["name"] for t in index["tiles"]]), ("abcd1234", gm.TILE, [a, b]))
            self.assertEqual(index["tiles"][0]["trees"], {"bytes": 9, "digest": "t"})      # (the other layer's kept)
            self.assertEqual(index["layers"]["ground"]["classes"]["terrain"], 2)
            self.assertEqual(index["layers"]["ground"]["draw"]["terrain"], ["grass", "paving"])
            total = 0
            for t in index["tiles"]:
                with open(tile_file.path(t["name"], "ground", root), "rb") as f:
                    blob = f.read()
                total += len(blob)
                self.assertEqual((t["ground"]["bytes"], t["ground"]["digest"], t["box"]),
                                 (len(blob), tile_file.digest(blob), [round(v, 3) for v in geo.tile_box(t["e"], t["n"])]))
                head, payload = tile_file.unpack(blob)
                self.assertEqual((head["tile"], head["graph"]), (t["name"], "abcd1234"))
                self.assertEqual((len(blob) - len(payload)) % 8, 0)                       # (the payload 8-byte aligned)
                with open(os.path.join(out, f"{t['name']}.bin"), "rb") as f:
                    self.assertEqual(payload, f.read())
                lay = {"tile": gm.TILE, "tiles": [{"name": t["name"], "e": t["e"], "n": t["n"], "offset": 0,
                                                    "bytes": len(payload), "layout": head["layout"]}]}
                V, by = gm.decode(payload, lay)
                self.assertEqual((len(V), sum(len(f) for f in by.values())), (3, 1))
            self.assertEqual(total, size)

    def test_repeat_publication_checks_files_and_reuses_far_ground(self):
        import tempfile
        from pathlib import Path
        import tile_file
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cg, "far_file", wraps=cg.far_file) as build:
            out, root = self.built(d)
            names = [geo.tile_name(3, 5), geo.tile_name(4, 5)]
            cg.publish(names, out, root)
            a, b = [Path(tile_file.path(t, "ground", root)) for t in names]
            far, index = Path(root, "data/tiles/far.bin"), Path(root, "data/tiles.json")
            expected = {p: p.read_bytes() for p in (a, b, far, index)}
            for p in expected:
                os.utime(p, (100, 100))
            cg.publish(names, out, root)
            self.assertEqual(build.call_count, 1)
            self.assertTrue(all(p.stat().st_mtime == 100 for p in expected))
            a.unlink()
            b.write_bytes(b"bad")
            far.write_bytes(b"bad")
            index.write_bytes(b"bad")
            cg.publish(names, out, root)
            self.assertEqual(build.call_count, 2)
            self.assertEqual({p: p.read_bytes() for p in expected}, expected)
            cg.publish(names[:1], out, root)
            self.assertEqual(build.call_count, 3)

    def test_the_far_grid_takes_the_highest_flat_triangle_at_each_point(self):
        # (src/groundWorker.js coarse: walls and upright triangles left out, a point on an edge in, NaN off the ground)
        bx = geo.tile_box(3, 5)
        x0, y0 = bx[0], bx[1]
        V = np.array([[x0, y0, 200.0], [x0 + 40, y0, 200.0], [x0, y0 + 40, 204.0],          # 0-2: the terrain
                      [x0, y0, 210.0], [x0 + 20, y0, 210.0], [x0, y0 + 20, 210.0],          # 3-5: a deck over its corner
                      [x0 + 20, y0, 300.0], [x0 + 20, y0, 250.0], [x0 + 40, y0 + 1, 260.0]])  # 6-8: upright, a wall
        by = {"terrain": np.array([[0, 1, 2]]), "survey": np.array([[3, 4, 5], [6, 7, 8]]), "wall": np.array([[0, 6, 7]])}
        draw = {"terrain": np.array(["grass"], dtype=object), "survey": np.array(["deck", "x"], dtype=object)}
        z, who = cg.far_grid(V, by, draw, bx)
        n = int(round(500 / cg.FAR_STEP)) + 1
        self.assertEqual(len(z), n * n)
        self.assertEqual((z[0], who[0]), (210.0, ("survey", "deck")))              # (the deck over the terrain)
        self.assertEqual((z[1], who[1]), (210.0, ("survey", "deck")))              # (20 m east: on the deck's edge)
        self.assertEqual((z[2], who[2]), (200.0, ("terrain", "grass")))            # (40 m east: the terrain's corner)
        self.assertAlmostEqual(z[n + 1], 202.0)                                     # (20, 20: half way up the terrain)
        self.assertTrue(np.isnan(z[3]) and who[3] is None)                          # (60 m east: off the ground)
        self.assertEqual(int(np.isfinite(z).sum()), 6)    # (0,0 1,0 2,0 0,1 1,1 0,2; the upright one adds none)

    def test_the_far_file_holds_every_published_tile_in_the_index_order(self):
        import tempfile
        import tile_file
        with tempfile.TemporaryDirectory() as d:
            out, root = self.built(d, draw=("grass", "paving"))
            a, b = geo.tile_name(3, 5), geo.tile_name(4, 5)
            cg.publish([b, a], out, root)
            index = tile_file.load_index(root)
            with open(os.path.join(root, "data", "tiles", "far.bin"), "rb") as f:
                blob = f.read()
            self.assertEqual(index["far"], {"file": "tiles/far.bin", "bytes": len(blob), "digest": tile_file.digest(blob),
                                            "step": cg.FAR_STEP, "n": 26})
            head, payload = tile_file.unpack(blob)
            self.assertEqual((head["tiles"], head["n"], head["unit"]), ([a, b], 26, 0.01))
            self.assertEqual(sorted(map(tuple, head["styles"])), [("terrain", "grass"), ("terrain", "paving")])
            n2, k = 26 * 26, 2
            self.assertEqual(len(payload), 4 * k + 2 * k * n2 * 2)
            base = np.frombuffer(payload[:4 * k], "<f4")
            zc = np.frombuffer(payload[4 * k:4 * k + 2 * k * n2], "<u2").reshape(k, n2)
            st = np.frombuffer(payload[4 * k + 2 * k * n2:], "<u2").reshape(k, n2)
            # (each tile's one triangle, 10-60 m from its corner: the grid points (20, 20), (40, 20), (20, 40) on it)
            self.assertEqual([int((zc[t] != cg.FAR_NONE).sum()) for t in range(k)], [3, 3])
            p = 26 + 1
            self.assertAlmostEqual(float(base[0]) + zc[0, p] / 100, 200.0 + 0.5 * 0.2 + 1.0 * 0.2, places=2)
            self.assertEqual([tuple(head["styles"][st[t, p]]) for t in range(k)], [("terrain", "grass"), ("terrain", "paving")])

    def test_no_report_is_an_empty_summary(self):
        s = cg.summary([])
        self.assertEqual((s["tiles"], s["seconds"], s["lines"]), (0, {"n": 0}, {}))
        self.assertIn("0 tiles", cg.summary_lines(s)[0])


if __name__ == "__main__":
    unittest.main()
