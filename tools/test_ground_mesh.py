# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ground_mesh.py: the file's round trip, the steps' walls, the edge check, the faces of neighbouring squares, and
on every line with data/lineN.ground.*: no T-junction and no crack (every edge used by two triangles or on the box's
border) (#508).

    python -P -E tools/test_ground_mesh.py
    python -P -E tools/test_ground_mesh.py --synthetic   # short edit loop, without the built-line audit
"""
import json
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ground_mesh as gm  # noqa: E402

ROOT = gm.ROOT
Q = gm.Q


def mm(*rows):
    return np.asarray(rows, np.int64)


class File(unittest.TestCase):
    def test_round_trip(self):
        V = mm([0, 0, 200000], [1000, 0, 200100], [1000, -1000, 199900], [0, -1000, 200000], [500, -500, 201234])
        F = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
        cls = np.array([0, 1, 1, 3])
        blob, layout = gm.encode(V, F, cls, shapely.box(0, -1, 1, 0))
        W, by = gm.decode(blob, layout)
        self.assertTrue(np.allclose(np.sort(W * Q, axis=0), np.sort(V, axis=0)))
        got = {tuple(sorted(map(tuple, (W[t] * Q).round().astype(int).tolist()))) for c in by for t in by[c]}
        want = {tuple(sorted(map(tuple, V[t].tolist()))) for t in F}
        self.assertEqual(got, want)
        self.assertEqual({c: len(t) for c, t in by.items()}, {"terrain": 1, "survey": 2, "bed": 0, "plot": 1, "wall": 0})

    def test_the_round_trip_compares_the_triangles_and_their_names(self):
        """#702: the file decodes to the built mesh, else round_trip names the difference. Counting alone read False
        where two vertices stand at one position (once in the file) and True for a wrong triangle with the right counts."""
        V = mm([300000, 0, 200000], [306000, 0, 200100], [306000, -1000, 199900], [300000, -1000, 200000],
               [312000, 0, 200300], [312000, -1000, 200200], [306000, 0, 200100])  # (the last: the second at one position)
        F = np.array([[0, 1, 2], [0, 2, 3], [6, 4, 5], [1, 5, 2]])
        built = {"V": V, "F": F, "cls": np.array([0, 1, 1, 0]), "draw": np.array(["grass", "road", "sidewalk", ""], dtype=object),
                 "area": np.array(["", "road", "sidewalk", ""], dtype=object)}
        blob, layout = gm.encode_tiles(V, F, built["cls"], built["draw"], built["area"])
        self.assertIsNone(gm.round_trip(built, blob, layout))
        self.assertIsNone(gm.round_trip({**built, "F": F[:, [1, 2, 0]]}, blob, layout))  # (from another corner: the same)
        wrong = gm.round_trip({**built, "F": F[:, [0, 2, 1]]}, blob, layout)  # (turned over: the same counts)
        self.assertRegex(wrong, r"^terrain: a triangle decoded as .* 2 differ$")
        moved = V.copy()
        moved[3, 2] += 1
        self.assertRegex(gm.round_trip({**built, "V": moved}, blob, layout), r"^vertices: the \dth position decoded as \[300000, -1000, 200000\]")
        self.assertRegex(gm.round_trip({**built, "draw": np.array(["grass", "road", "road", ""], dtype=object)}, blob, layout),
                         r"^survey: a triangle decoded as .*'sidewalk'.*'road'")
        self.assertEqual(gm.round_trip({**built, "cls": np.array([0, 1, 1, 1])}, blob, layout), "terrain: 2 triangles decoded, 1 built")

    def test_a_file_that_does_not_decode_to_the_mesh_is_not_written(self):
        import tempfile
        root = tempfile.mkdtemp(prefix="test_ground_mesh_")
        os.makedirs(os.path.join(root, "data"))
        V = mm([0, 0, 200000], [1000, 0, 200100], [1000, -1000, 199900])
        built = {"V": V, "F": np.array([[0, 1, 2]]), "cls": np.array([0])}
        keep = gm.ROOT, gm.round_trip
        gm.ROOT, gm.round_trip = root, lambda *a: "vertices: 2 decoded, 3 built"
        try:
            with self.assertRaisesRegex(SystemExit, "line t: the ground file does not decode to the built mesh: vertices"):
                gm.write("t", built, {})
            self.assertEqual(os.listdir(os.path.join(root, "data")), [])
        finally:
            gm.ROOT, gm.round_trip = keep
            import shutil
            shutil.rmtree(root, True)

    def test_the_raster_error_is_measured_on_request(self):
        # (#704: a plain build's report says it was not measured; --error measures it)
        asked = []
        keep, gm.raster_error = gm.raster_error, lambda built, ln: asked.append(ln) or {"all": {}}
        try:
            self.assertEqual(gm.error_report({}, "9", False), gm.NOT_MEASURED)
            self.assertEqual(asked, [])
            self.assertEqual(gm.error_report({}, "9", True), {"all": {}})
            self.assertEqual(asked, ["9"])
        finally:
            gm.raster_error = keep

    def test_a_step_brought_down_to_one_height_is_one_vertex(self):
        """fit_mouths can bring both vertices of a step to one height: weld_coincident makes them one and drops the wall
        between them, so the file decodes to what was built."""
        V = mm([0, 0, 200000], [1000, 0, 200000], [1000, 0, 200000], [0, -1000, 200000], [1000, -1000, 200000])
        F = np.array([[0, 3, 1], [3, 4, 2], [1, 3, 2]])  # (the last: the wall between the two vertices at (1000, 0))
        built = {"V": V, "F": F, "cls": np.array([1, 1, 4]), "draw": np.array(["a", "b", "w"], dtype=object),
                 "area": np.array(["road", "road", ""], dtype=object)}
        self.assertEqual(gm.weld_coincident(built), 1)
        self.assertEqual(len(built["V"]), 4)
        self.assertEqual(built["cls"].tolist(), [1, 1])
        self.assertEqual(built["draw"].tolist(), ["a", "b"])
        W = built["V"][built["F"]]
        self.assertEqual(sorted(map(tuple, W[1].tolist())), [(0, -1000, 200000), (1000, -1000, 200000), (1000, 0, 200000)])
        self.assertEqual(gm.weld_coincident(built), 0)

    def test_tiles_round_trip_and_weld_on_their_border(self):
        # (x 306 m is the border between tiles e-1486 and e-1485, #30: two triangles either side share its two vertices)
        V = mm([300000, 0, 200000], [306000, 0, 200100], [306000, -1000, 199900], [300000, -1000, 200000],
               [312000, 0, 200300], [312000, -1000, 200200])
        F = np.array([[0, 1, 2], [0, 2, 3], [1, 4, 5], [1, 5, 2]])
        cls = np.array([0, 1, 1, 0])
        draw = np.array(["grass", "road", "sidewalk", ""], dtype=object)
        blob, layout = gm.encode_tiles(V, F, cls, draw)
        self.assertEqual([t["name"] for t in layout["tiles"]], ["e-1486_n-2087", "e-1485_n-2087"])
        self.assertEqual(layout["vertices"], 8)  # (the border's two in both tiles)
        self.assertEqual(layout["draw"], {"survey": ["road", "sidewalk"], "terrain": ["grass"]})  # ("": unnamed)
        W, by, names = gm.decode(blob, layout, draw=True)
        self.assertEqual(len(W), 6)  # (welded)
        got = {tuple(sorted(map(tuple, (W[t] * Q).round().astype(int).tolist()))): n
               for c in by for t, n in zip(by[c], names.get(c, [""] * len(by[c])))}
        want = {tuple(sorted(map(tuple, V[F[i]].tolist()))): draw[i] for i in range(4)}
        self.assertEqual(got, want)

    def test_a_border_vertex_decodes_to_its_grid_point_whichever_tile_comes_first(self):
        # (the two tiles' copies of a border vertex were welded to the first tile's floats, #865)
        V = mm([300000, 0, 200000], [306000, 0, 200100], [306000, -1000, 199900], [300000, -1000, 200000],
               [312000, 0, 200300], [312000, -1000, 200200])
        F = np.array([[0, 1, 2], [0, 2, 3], [1, 4, 5], [1, 5, 2]])
        blob, layout = gm.encode_tiles(V, F, np.array([0, 1, 1, 0]))
        W, _ = gm.decode(blob, layout)
        back = dict(layout, tiles=layout["tiles"][::-1])
        W2, _ = gm.decode(blob, back)
        np.testing.assert_array_equal(np.unique(W, axis=0), np.unique(W2, axis=0))
        np.testing.assert_array_equal(W * Q, np.round(W * Q))

    def test_the_file_is_the_same_whatever_order_the_triangles_come_in(self):
        """(#1618: the triangulation gives them in the machine's order. Here a fan, all of whose triangles share their
        lowest vertex)"""
        V = mm([0, 0, 200000], [1000, 0, 200100], [1000, -500, 199900], [1000, -1000, 200000], [500, -1000, 201234], [0, -1000, 200000])
        F = np.array([[0, i, i + 1] for i in range(1, 5)])
        cls, draw = np.ones(4, int), np.array(["road", "sidewalk", "road", "green"], dtype=object)
        got = {gm.encode(V, F[o], cls, shapely.box(0, -1, 1, 0), draw[o], draw[o])[0] for o in map(list, ([0, 1, 2, 3], [2, 0, 3, 1], [3, 2, 1, 0]))}
        self.assertEqual(len(got), 1)

    def test_draw_classes_round_trip_with_their_triangles(self):
        V = mm([0, 0, 200000], [1000, 0, 200100], [1000, -1000, 199900], [0, -1000, 200000], [500, -500, 201234])
        F = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
        cls = np.array([1, 1, 1, 0])
        draw = np.array(["road", "sidewalk", "road", ""], dtype=object)
        blob, layout = gm.encode(V, F, cls, shapely.box(0, -1, 1, 0), draw)
        W, by, names = gm.decode(blob, layout, draw=True)
        self.assertEqual(sorted(layout["draw"]), ["survey"])
        got = {tuple(sorted(map(tuple, (W[t] * Q).round().astype(int).tolist()))): n for t, n in zip(by["survey"], names["survey"])}
        want = {tuple(sorted(map(tuple, V[F[i]].tolist()))): draw[i] for i in range(3)}
        self.assertEqual(got, want)
        V2, by2 = gm.decode(blob, layout)  # (without asking, as before)
        self.assertEqual(len(by2["survey"]), 3)

    def test_survey_classes_round_trip_beside_the_draw_classes(self):
        # (a bed on the survey: drawn as the bed, its survey class the area's under it)
        V = mm([0, 0, 200000], [1000, 0, 200100], [1000, -1000, 199900], [0, -1000, 200000], [500, -500, 201234])
        F = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
        cls = np.array([1, 2, 1, 0])
        draw = np.array(["green", "embedded", "road", ""], dtype=object)
        area = np.array(["median", "tram", "road", ""], dtype=object)
        blob, layout = gm.encode(V, F, cls, shapely.box(0, -1, 1, 0), draw, area)
        W, by, names, areas = gm.decode(blob, layout, draw=True, area=True)
        self.assertEqual(sorted(layout["area"]), ["bed", "survey"])
        for c in ("survey", "bed"):
            got = {tuple(sorted(map(tuple, (W[t] * Q).round().astype(int).tolist()))): (n, a)
                   for t, n, a in zip(by[c], names[c], areas[c])}
            want = {tuple(sorted(map(tuple, V[F[i]].tolist()))): (draw[i], area[i]) for i in range(3) if cls[i] == gm.CLASS_IDS[c]}
            self.assertEqual(got, want)
        W2, by2, names2 = gm.decode(blob, layout, draw=True)  # (the draw classes alone, as before)
        self.assertEqual(sorted(names2), ["bed", "survey"])


class TileBorders(unittest.TestCase):
    """A line crossing a tile's border half a mm between grid points is cut at either mm in the two tiles (#1040)."""

    def test_two_points_a_mm_apart_on_a_border_are_one_and_the_sliver_goes(self):
        from geo import tile_box
        x0, y0, x1, y1 = tile_box(-1487, -2085)      # (the border y1 shared with tile n -2084, north of it)
        X, Y = round(x0 * Q), round(y1 * Q)
        z = 235262
        # south: a sliver between the crossing at either mm, then a triangle to the border's next point; north: the one
        V = np.array([[X + 1000, Y - 1870, z], [X + 1203 - 1, Y, z], [X + 1203, Y, z], [X + 1500, Y, z], [X + 1500, Y - 1870, z],
                      [X + 1200, Y + 170, z]], np.int64)
        F = np.array([[0, 1, 2], [0, 2, 4], [2, 3, 4], [1, 5, 3]])   # (south: 0-2, north: 3 shares the border 1-3)
        V2, F2, n = gm.weld_tile_borders(V, F)
        self.assertEqual(n, 2)                                               # (2 moved onto 1, and one with it)
        self.assertEqual(V2[2].tolist(), V2[1].tolist())
        good = F2[(F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])]
        self.assertEqual(len(good), 3)                                       # (the sliver gone)
        def uses(F, a, b):
            E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
            return int((E == sorted((a, b))).all(1).sum())
        self.assertEqual((uses(F, 2, 3), uses(F, 1, 3)), (1, 1))      # (a crack: each side its own border edge)
        self.assertEqual(uses(good, 1, 3), 2)                         # (welded to the first along it: one edge, both sides)

    def test_a_wall_on_a_border_keeps_its_two_heights(self):
        from geo import tile_box
        x0, y0, x1, y1 = tile_box(-1487, -2085)
        X, Y = round(x0 * Q), round(y1 * Q)
        V = np.array([[X + 1000, Y, 200000], [X + 1001, Y, 203000], [X + 3000, Y + 10, 200000]], np.int64)
        V2, F2, n = gm.weld_tile_borders(V, np.array([[0, 1, 2]]))
        # (a mm apart along the border but 3 m apart in height: a wall's two corners, at one place, each its own)
        self.assertEqual(F2.tolist(), [[0, 1, 2]])
        self.assertEqual(V2[:2].tolist(), [[X + 1000, Y, 200000], [X + 1000, Y, 203000]])

    def test_a_steps_foot_moves_with_its_top(self):
        # (batch J, #1065, line 9 at the border x -1194: a survey area 88 mm over a plot, their step crossing the border
        # at -314.920 for the top and at both -314.921 and -314.920 for the foot, a 1 mm sliver of plot between. Welding
        # the foot's -314.920 alone to -314.921 left the top's edge at -314.920 and the foot's at -314.921: a crack in plan)
        V = np.array([[-1199000, -314417, 192252], [-1199000, -314417, 192340],    # 0, 1: the step's west end, foot and top
                      [-1194000, -314921, 192112], [-1194000, -314920, 192112],    # 2, 3: the foot at the border
                      [-1194000, -314920, 192200],                                 # 4: the top at the border
                      [-1189440, -315380, 192051], [-1189440, -315380, 192074],    # 5, 6: the step's east end
                      [-1194000, -315320, 192124], [-1194000, -313749, 192194],    # 7, 8: the plot's and the area's on the border
                      [-1194720, -313660, 192206]], np.int64)                      # 9: the area's
        survey, plot = [[9, 4, 8], [9, 1, 4], [8, 4, 6]], [[7, 2, 0], [2, 3, 0], [2, 5, 3], [2, 7, 5]]
        walls = [[3, 4, 0], [4, 1, 0], [3, 5, 6], [3, 6, 4]]
        V2, F2, n = gm.weld_tile_borders(V, np.array(survey + plot + walls))
        self.assertEqual(V2[4].tolist(), [-1194000, -314921, 192200])            # (the top moves with the foot, its height kept)
        self.assertEqual(F2[len(survey) + 1].tolist(), [2, 2, 0])                # (the sliver goes)
        flat = F2[(F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])]
        flat = flat[~gm.is_wall(V2, flat)]
        xy = {tuple(p) for p in V2[:, :2].tolist()}
        ids = {p: i for i, p in enumerate(sorted(xy))}
        k = np.array([ids[tuple(p)] for p in V2[:, :2].tolist()])
        E = np.sort(np.vstack([k[flat[:, [0, 1]]], k[flat[:, [1, 2]]], k[flat[:, [2, 0]]]]), axis=1)
        def uses(a, b):
            return int((E == sorted((k[a], k[b]))).all(1).sum())
        self.assertEqual((uses(0, 2), uses(2, 5)), (2, 2))   # (the step's edge in plan: the area's above, the plot's below)


class Lattice(unittest.TestCase):
    def test_rail_candidates_match_whole_lines_at_vertices_and_close_parallel_tracks(self):
        rails = np.array([shapely.LineString([(0, 0, 1), (10, 10, 2), (20, 0, 3), (0, 0, 4)]),
                          shapely.LineString([(0, 0.001, 3), (20, 0.001, 4)])])
        points = shapely.points([(10, 10), (10, 0.0005), (10, -gm.RAIL_NEAR), (10, -gm.RAIL_NEAR - 1e-9),
                                 (0, 0), (1, 8), (20, 0), (1, 1), (2, 1.999)])
        expected = shapely.STRtree(rails).query(points, predicate="dwithin", distance=gm.RAIL_NEAR)
        self.assertEqual(sorted(zip(*gm.rail_hits(rails, points))), sorted(zip(*expected)))

    def test_chunks_preserve_line_order_shared_endpoints_and_precision(self):
        ring = shapely.set_precision(shapely.box(0, 0, 4, 3), 0.001)
        long = shapely.LineString([(i, i * i) for i in range(8)])
        short = shapely.LineString([(3, 5), (4, 6)])
        lines = [shapely.Point(2, 1), ring, shapely.MultiLineString([short, long]), short]
        expected = []
        for line in (ring.boundary, short, long, short):
            c = shapely.get_coordinates(line)
            expected.extend(shapely.LineString(c[i:i + 4]) for i in range(0, len(c) - 1, 3))
        got = gm.chunks(lines, most=4)
        self.assertEqual(list(got), expected)
        self.assertTrue(np.all(shapely.get_precision(got) == 0))
        self.assertEqual(len(gm.chunks([])), 0)

    def test_lines_on_the_tiles_grid_clipped_to_the_area(self):
        # (two pieces side by side get lines at the same x: their faces' corners meet on the shared edge; the grid is
        # S-JTSK's, as the tiles' (#30): x = 1 is E -742,805, y = 4 is N -1,043,020)
        g = shapely.box(2, 0, 14, 8)
        L = gm.lattice(g, 5.0)
        xs = sorted({round(c[0], 6) for part in shapely.get_parts(L) for c in shapely.get_coordinates(part) if
                     abs(c[1] - 0) < 1e-9 or abs(c[1] - 8) < 1e-9})
        self.assertEqual(xs, [6.0, 11.0])
        self.assertAlmostEqual(shapely.length(L), 2 * 8 + 1 * 12)  # (x = 6, 11 across 8 m; y = 4 across 12 m)
        self.assertTrue(g.buffer(1e-9).contains(L))
        self.assertIsNone(gm.lattice(shapely.box(7, 5, 10, 8), 5.0))

    def test_a_cell_the_surface_bends_in_is_cut_finer_and_no_other(self):
        """#697: three 5 m cells in a row (x 1-6, 6-11, 11-16), a wall of 8 m in the middle one."""
        g = shapely.box(1, 4, 16, 9)
        got = gm.bends(g, lambda px, py: np.where(px < 8.5, 8.0, 0.0), 5.0)
        xy = shapely.get_coordinates(got)
        self.assertGreaterEqual(xy[:, 0].min(), 6.0)
        self.assertLessEqual(xy[:, 0].max(), 11.0)
        fine = int(round(5.0 / gm.LATTICE_FINE)) - 1
        self.assertAlmostEqual(shapely.length(got), 2 * fine * 5.0)  # (lines along and across the cell, on the grid)
        self.assertEqual(sorted({round(v, 6) for v in xy[:, 0]} - {6.0, 11.0}), [6.0 + gm.LATTICE_FINE * k for k in range(1, fine + 1)])

    def test_a_plane_and_a_roads_crown_cut_nothing(self):
        g = shapely.box(1, 4, 16, 9)
        self.assertIsNone(gm.bends(g, lambda px, py: 200 + 0.03 * px + 0.01 * py, 5.0))
        self.assertIsNone(gm.bends(g, lambda px, py: 200 - 0.025 * np.abs(px - 8.5), 5.0))  # (a crown: 2.5 % each way)
        self.assertIsNone(gm.bends(shapely.box(7, 5, 10, 8), lambda px, py: np.full(len(px), np.nan), 5.0))  # (no surface)


class Weirs(unittest.TestCase):
    def test_a_corner_on_a_cut_is_seen_square_off_it_on_its_triangles_side(self):
        cut = shapely.MultiLineString([[(0, 0), (10, 0)], [(20, -5), (20, 5)]])
        x, y = gm.off_cuts(np.array([5.0, 5.0, 20.0]), np.array([0.0, 0.0, 1.0]), np.array([4.0, 9.0, 25.0]),
                           np.array([3.0, -0.5, 0.0]), cut, 3.0)
        self.assertEqual(np.round(x, 6).tolist(), [5.0, 5.0, 23.0])
        self.assertEqual(np.round(y, 6).tolist(), [3.0, -3.0, 1.0])

    def test_at_a_cuts_bend_the_segment_by_the_triangle_says_the_side(self):
        """#1618: Šítkov weir's bend (line 17, -993, -1087) on the ground's 1 mm: both segments touch the corner, and the
        far one's line, drawn on past the bend, put a triangle below the weir above it."""
        cut = shapely.LineString([(-998.263, -1087.155), (-992.975, -1087.423), (-933.054, -1137.431)])
        # (triangles round the bend, two by each segment, one in the angle the bend opens and one past its back)
        cx = np.array([-996.0, -996.0, -980.0, -985.0, -994.0, -991.5])
        cy = np.array([-1084.0, -1092.0, -1093.0, -1101.0, -1092.0, -1084.0])
        for cuts in (cut, shapely.reverse(cut)):
            for dx in (0.0, 4e-4, -4e-4):  # (a node off the grid by less than half its step says the same)
                n = len(cx)
                x, y = gm.off_cuts(np.full(n, -992.975 + dx), np.full(n, -1087.423), cx, cy, cuts, 3.0)
                over = [not shapely.LineString([(a, b), (c, d)]).intersects(cut) for a, b, c, d in zip(x, y, cx, cy)]
                self.assertEqual(over, [True] * n)


class LoweredKerbs(unittest.TestCase):
    """#630: a kerb corner at a crossing's lowered stretch (tools/kerbs.py, #303) stands its height over the road."""

    def test_the_stretch_its_ramps_and_the_plain_kerb_beyond(self):
        low = np.array([[0.0, 0.0, 0.02]])
        x = np.array([0.0, 1.9, 2.4, 3.0, 10.0])
        y = np.zeros(5)
        z = gm.lowered_heights(x, y, np.full(5, 100.12), np.full(5, 100.0), low, 4.0, 0.125)
        # (within 2 m the stretch's 2 cm; then 1:8 along the kerb: 0.4 m past it 7 cm, 1 m past it the plain 12 cm)
        self.assertEqual(np.round(z - 100.0, 3).tolist(), [0.02, 0.02, 0.07, 0.12, 0.12])

    def test_a_flush_kerb_and_the_lowest_of_two(self):
        low = np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.02]])
        z = gm.lowered_heights(np.array([2.2]), np.array([0.0]), np.array([100.12]), np.array([100.0]), low, 4.0, 0.125)
        self.assertAlmostEqual(float(z[0]) - 100.0, 0.02, places=6)

    def test_the_rule_read_from_the_survey(self):
        D = {"provenance": {"lists": {"areas": {"checks": {"kerbs": {"lowered": {
            "rule": {"kerb": 0.02, "width": 4.0, "ramp": 0.125},
            "stretches": [{"x": 1, "y": 2, "c": "sidewalk", "h": 0.02}, {"x": 3, "y": 4, "c": "sidewalk", "h": None},
                          {"x": 5, "y": 6, "c": "platform", "h": 0.02}]}}}}}}}
        low, w, r = gm.lowered_kerbs(D)
        self.assertEqual(low.tolist(), [[1.0, 2.0, 0.02]])
        self.assertEqual((w, r), (4.0, 0.125))
        self.assertEqual(len(gm.lowered_kerbs({})[0]), 0)


class Stairs(unittest.TestCase):
    # (Krejcárek's stairs, line 37 survey area 1339: the foot at 228.56-228.82, the top at 229.75-229.82)
    KREJCAREK = {"c": "stairs", "l": 0, "r": [[3925.7, 328.8, 228.82], [3926.8, 327.2, 228.56], [3928.7, 328.4, 229.82],
                                               [3928.8, 328.5, 229.76], [3927.8, 330.1, 229.75]]}

    def test_one_flight_is_its_plane_foot_to_top(self):
        """#447: the outline's heights triangulated strayed 0.39 m from the straight line between foot and top."""
        s = gm.SurveySurface({"areas": [self.KREJCAREK]}, [0])
        self.assertIn(0, s.flights)
        t = np.linspace(0, 1, 9)
        z = s.at(0, 3926.25 + 2.0 * t, 328.0 + 1.25 * t)
        self.assertLess(float(np.abs(z - (z[0] + (z[-1] - z[0]) * t)).max()), 1e-9)
        self.assertAlmostEqual(float(z[-1] - z[0]), 1.09, delta=0.1)

    def test_stairs_with_a_turn_keep_their_outline(self):
        turn = {"c": "stairs", "l": 0, "r": [[0, 0, 200.0], [2, 0, 200.0], [2, 3, 201.5], [5, 3, 203.0], [5, 5, 203.0], [0, 5, 201.5]]}
        self.assertIsNone(gm.flight(turn))
        s = gm.SurveySurface({"areas": [turn, {"c": "paved", "l": 0, "r": [[0, 0, 1.0], [1, 0, 1.0], [0, 1, 2.0]]}]}, [0, 1])
        self.assertEqual(s.flights, {})
        self.assertAlmostEqual(float(s.at(0, np.array([1.0]), np.array([0.0]))[0]), 200.0)

    # (#447, StairsHeights: a flight 2 m wide rising 0.5 m a metre along x = 0, beside a building's wall at x = 2 whose
    # line the survey gives the building's foot, level at 98.5 m: line 9 area 5662's building side at 224.1 m)
    BESIDE = {"c": "stairs", "l": 0, "r": [[0, 0, 100.0], [2, 0, 98.5], [2, 5, 98.5], [2, 10, 98.5], [0, 10, 105.0], [0, 5, 102.5]]}
    LINES = [("other", np.array([[2, -1, 98.5], [2, 11, 98.5]])), ("stairs", np.array([[0, 0, 100.0], [0, 10, 105.0]])),
             ("stairs", np.array([[0, 0, 100.0], [2, 0, 100.0]])), ("stairs", np.array([[0, 10, 105.0], [2, 10, 105.0]]))]

    @staticmethod
    def flight_lidar(x, y):
        return 100.0 + 0.5 * np.asarray(y, float)

    def test_a_side_on_a_buildings_line_takes_the_stairs_heights_across(self):
        sh = gm.StairsHeights({"areas": [self.BESIDE]}, self.LINES, self.flight_lidar)
        r = sh.outline(self.BESIDE)
        self.assertEqual([q[2] for q in r], [100.0, 100.0, 102.5, 105.0, 105.0, 102.5])
        self.assertEqual((sh.areas, sh.points), (1, 3))
        s = gm.SurveySurface({"areas": [self.BESIDE]}, [0], gm.StairsHeights({"areas": [self.BESIDE]}, self.LINES, self.flight_lidar))
        self.assertIn(0, s.flights)   # (one flight now: across it level)
        np.testing.assert_allclose(s.at(0, np.array([0.5, 1.5]), np.array([4.0, 4.0])), [102.0, 102.0], atol=1e-9)
        self.assertNotIn(0, gm.SurveySurface({"areas": [self.BESIDE]}, [0]).flights)   # (without: the outline's triangles)

    def test_the_stairs_own_side_keeps_its_heights_where_the_lidar_misses_the_flight(self):
        # (the raster level at the building's foot over a narrow flight: the lidar's sampling cannot see narrow places
        # properly; maintainer, 2026-11-23)
        sh = gm.StairsHeights({"areas": [self.BESIDE]}, self.LINES, lambda x, y: np.full(len(x), 98.5))
        self.assertIsNone(sh.outline(self.BESIDE))

    def test_a_point_under_a_deck_is_not_judged(self):
        deck = {"c": "road", "l": 1, "r": [[1.5, 4, 106.0], [3, 4, 106.0], [3, 11, 106.0], [1.5, 11, 106.0]]}
        sh = gm.StairsHeights({"areas": [self.BESIDE, deck]}, self.LINES, self.flight_lidar)
        # (the deck's two keep 98.5 m; the corner between (0, 0) at 100 m and (2, 5) at 98.5 m, 4/29 of the way along)
        np.testing.assert_allclose([q[2] for q in sh.outline(self.BESIDE)], [100.0, 100.0 - 1.5 * 4 / 29, 98.5, 98.5, 105.0, 102.5])

    def test_a_sides_heights_along_a_wall_stay_a_ramp(self):
        # (line 17 area 1063: a flight's side on a wall's line rising with it, 1 m under the raster smeared by the wall;
        # the nearest kept point's height made shelves of it, 222.0, 225.3, 225.6 m along 8 m)
        wall = {"c": "stairs", "l": 0, "r": [[0, 0, 100.0], [2, 0, 100.0], [2, 2, 100.0], [2, 4, 101.0], [2, 6, 102.0],
                                             [2, 8, 103.0], [2, 10, 104.0], [0, 10, 105.0], [0, 5, 102.5]]}
        lines = [("other", np.array([[2, 1, 0.0], [2, 9, 0.0]]))]
        sh = gm.StairsHeights({"areas": [wall]}, lines, self.flight_lidar)
        r = sh.outline(wall)
        z = np.array([q[2] for q in r])
        self.assertTrue((np.diff(z[1:7]) > 0).all())   # (a ramp, no shelves)
        np.testing.assert_allclose(z[2:7], [101.0, 102.0, 103.0, 104.0, 105.0], atol=0.2)   # (the flight's own slope)
        self.assertEqual((sh.areas, sh.points), (1, 5))
        self.assertIsNotNone(gm.flight({**wall, "r": r}))

    def test_a_walls_top_between_two_jumps_takes_the_stairs_heights(self):
        # (line 9 area 5615: the foot's edge at the top's height after a jump of 6.5 m within 0.4 m, a reversed ramp)
        ramp = {"c": "stairs", "l": 0, "r": [[0, 0, 100.0], [0, 10, 105.0], [4, 10, 105.0], [4, 0, 100.0], [3.8, 0, 105.0],
                                             [0.2, 0, 105.0]]}
        self.assertIsNone(gm.flight(ramp))
        s = gm.SurveySurface({"areas": [ramp]}, [0], gm.StairsHeights({"areas": [ramp]}, [], self.flight_lidar))
        self.assertIn(0, s.flights)
        np.testing.assert_allclose(s.at(0, np.array([2.0, 2.0]), np.array([0.5, 9.5])), [100.25, 104.75], atol=1e-9)

    # (#653, level_flight: a flight 2 m wide along y rising 0.5 m a metre as IPR has it, its outline at the top's 105 m
    # all round: the sidewalk it leaves, as stairs 7675 by line 17's ramp, 280.5-280.7 m over 280.7 -> 276.9 m)
    LEVEL = {"c": "stairs", "l": 0, "r": [[0, 0, 105.0], [2, 0, 105.0], [2, 10, 105.0], [0, 10, 104.8]]}

    def test_stairs_at_one_level_over_the_lidars_flight_take_its_plane(self):
        self.assertIsNotNone(gm.flight(self.LEVEL))   # (the outline's own plane: level, a drop of 5 m at its foot)
        sh = gm.StairsHeights({"areas": [self.LEVEL]}, [], self.flight_lidar)
        s = gm.SurveySurface({"areas": [self.LEVEL]}, [0], sh)
        np.testing.assert_allclose(s.at(0, np.array([1.0, 1.0, 1.0]), np.array([0.0, 5.0, 10.0])), [100.0, 102.5, 105.0], atol=1e-6)
        self.assertEqual(sh.levels, 1)
        np.testing.assert_allclose(s.tris[:, :, 2], 100.0 + 0.5 * s.tris[:, :, 1], atol=1e-6)   # (its triangles too)
        lines, _ = self.sides([self.LEVEL], self.flight_lidar)
        P = np.vstack(lines)
        np.testing.assert_allclose(P[:, 2], 100.0 + 0.5 * P[:, 1], atol=1e-6)   # (its sides at the plane)

    def test_stairs_at_one_level_keep_it_over_a_landing_under_a_deck_or_a_roof_or_with_their_own_heights(self):
        def step(x, y):   # (a landing beside a drop: no plane within LEVEL_RMS)
            return np.where(np.asarray(y, float) < 5, 100.0, 105.0)
        self.assertIsNone(gm.StairsHeights({"areas": [self.LEVEL]}, [], step).level_flight(self.LEVEL))
        deck = {"c": "road", "l": 1, "r": [[-1, -1, 108.0], [3, -1, 108.0], [3, 11, 108.0], [-1, 11, 108.0]]}
        self.assertIsNone(gm.StairsHeights({"areas": [self.LEVEL, deck]}, [], self.flight_lidar).level_flight(self.LEVEL))
        roofs = shapely.STRtree([shapely.box(-1, -1, 3, 11)])
        self.assertIsNone(gm.StairsHeights({"areas": [self.LEVEL]}, [], self.flight_lidar, roofs=roofs).level_flight(self.LEVEL))
        self.assertIsNone(gm.StairsHeights({"areas": [self.FLIGHT]}, [], self.flight_lidar).level_flight(self.FLIGHT))
        # (a flight IPR sees falling under LEVEL_FALL: a step or two, the outline's level kept)
        low = gm.StairsHeights({"areas": [self.LEVEL]}, [], lambda x, y: 104.0 + 0.1 * np.asarray(y, float))
        self.assertIsNone(low.level_flight(self.LEVEL))

    @staticmethod
    def two_flights(x, y):   # (up 2 m in 4 m, a landing 3 m long, up 2 m in 4 m: y 0 -> 11, 100 -> 104 m)
        y = np.asarray(y, float)
        return 100.0 + 0.5 * np.clip(y, 0, 4) + 0.5 * np.clip(y - 7, 0, 4)

    def test_a_long_wide_flight_keeps_its_landing_and_a_narrow_one_is_its_plane(self):
        wide = {"c": "stairs", "l": 0, "r": [[0, 0, 104.0], [3, 0, 104.0], [3, 11, 104.0], [0, 11, 104.0]]}
        sh = gm.StairsHeights({"areas": [wide]}, [], self.two_flights)
        f = sh.level_flight(wide)
        self.assertIsInstance(f, gm.FlightProfile)
        y = np.array([1.0, 5.0, 5.5, 6.0, 10.0])
        np.testing.assert_allclose(f.at(np.full(5, 1.5), y), self.two_flights(None, y), atol=0.15)   # (the landing level)
        self.assertTrue((np.diff(f.z) >= 0).all())   # (it rises one way)
        narrow = {**wide, "r": [[0, 0, 104.0], [1.5, 0, 104.0], [1.5, 11, 104.0], [0, 11, 104.0]]}
        self.assertNotIsInstance(gm.StairsHeights({"areas": [narrow]}, [], self.two_flights).level_flight(narrow), gm.FlightProfile)
        short = {**wide, "r": [[0, 0, 104.0], [3, 0, 104.0], [3, 4, 104.0], [0, 4, 104.0]]}
        self.assertNotIsInstance(gm.StairsHeights({"areas": [short]}, [], self.flight_lidar).level_flight(short), gm.FlightProfile)

    # (#653, stepped: the survey's step edges across LEVEL's flight 2 m wide, every 0.3 m from y 0.3 to 4.2, a landing,
    # then from y 5.9 to 9.8 (as line 17's stairs 7675, 14 + 14 step lines), their heights not the steps' (class 5))
    STEPS = [("step", np.array([[0.0, y, 241.5], [2.0, y, 241.5]])) for y in
             [0.3 + 0.3 * k for k in range(14)] + [5.9 + 0.3 * k for k in range(14)]]

    def test_the_surveyed_steps_give_the_flights_and_the_landing(self):
        sh = gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS, self.flight_lidar)
        f = sh.stepped(self.LEVEL, (1.0, 5.0, (0.0, 0.5, 102.5)))   # (a plane 100 -> 105 m along y)
        self.assertIsInstance(f, gm.FlightProfile)
        z = f.at(np.full(5, 1.0), np.array([0.3, 2.25, 4.2, 5.5, 9.8]))
        np.testing.assert_allclose(z[[0, -1]], [100.15, 104.9], atol=1e-6)   # (the plane's at the first and last step)
        self.assertAlmostEqual(float(z[2]), float(z[3]), places=6)   # (the landing level, from its last step)
        rise = (z[-1] - z[0]) / 27
        np.testing.assert_allclose(z[1] - z[0], rise * 6.5, atol=0.02)   # (each step the same rise)
        self.assertEqual(sh.stepped_areas, 1)
        s = gm.SurveySurface({"areas": [self.LEVEL]}, [0], sh)   # (the surface takes it: IPR's plane, then the steps)
        self.assertIsInstance(s.flights[0], gm.FlightProfile)

    # (#715: stairs 7578 at (686, -1047), between a level foot and a street falling along them: six step lines, the upper
    # ones shorter, the two longest as long as each other and drawn opposite ways)
    FAN = {"c": "stairs", "l": 0, "r": [
        [683.06, -1046.63, 220.82], [681.33, -1047.64, 220.84], [682.21, -1049.3, 221.8], [682.39, -1049.52, 221.8],
        [686.02, -1047.37, 221.64], [685.87, -1047.1, 221.64], [689.52, -1044.93, 221.48], [689.35, -1044.67, 221.48],
        [692.98, -1042.53, 221.32], [692.82, -1042.25, 221.32], [696.48, -1040.08, 221.18], [696.25, -1039.83, 221.18],
        [695.82, -1039.02, 220.74], [689.96, -1042.5, 220.75]]}
    FAN_STEPS = [[[681.51, -1047.99], [695.97, -1039.27]], [[696.12, -1039.56], [681.65, -1048.27]],
                 [[681.78, -1048.54], [696.25, -1039.83]], [[692.82, -1042.25], [681.89, -1048.73]],
                 [[682.02, -1048.97], [689.35, -1044.67]], [[685.87, -1047.1], [682.21, -1049.3]]]

    def fan(self, order, far=()):
        lines = [("step", np.array([[*q, 0.0] for q in self.FAN_STEPS[j]])) for j in order] + list(far)
        sh = gm.StairsHeights({"areas": [self.FAN]}, lines, self.unseen)
        return sh.stepped(self.FAN, gm.flight(self.FAN))

    def test_a_flight_past_both_its_end_lines_runs_one_way(self):
        f = self.fan(range(6))
        self.assertIsInstance(f, gm.FlightProfile)
        self.assertTrue((np.diff(f.t) > 0).all())   # (both ends went in: the far one was put one short of the end)
        P = np.array(self.FAN["r"])
        off = np.asarray(gm.flight_at(f, P[:, 0], P[:, 1]), float) - P[:, 2]
        self.assertLess(np.abs(off).max(), 0.25)   # (0.47 m under the top edge before)
        self.assertLess(abs(off[4]), 0.1)          # (the moved spot's corner, (686.02, -1047.37): 221.64 m)

    def test_a_flights_steps_do_not_follow_the_order_they_come_in(self):
        # (the first of the longest lines gives the profile its direction; the tree's order follows every step line of
        # the build, and a box 1,000 m wider turned this flight round)
        rng = np.random.default_rng(7)
        P = np.array(self.FAN["r"])
        ref = np.asarray(gm.flight_at(self.fan(range(6)), P[:, 0], P[:, 1]), float)
        for order in ([0, 2, 1, 3, 4, 5], [5, 4, 3, 2, 1, 0]):
            np.testing.assert_allclose(gm.flight_at(self.fan(order), P[:, 0], P[:, 1]), ref, atol=1e-9)
        for n in (40, 700, 3000):
            far = [("step", np.array([[x, y, 240.0], [x + 2.0, y, 240.0]])) for x, y in rng.uniform(1500, 4000, (n, 2))]
            np.testing.assert_allclose(gm.flight_at(self.fan(range(6), far), P[:, 0], P[:, 1]), ref, atol=1e-9)

    @staticmethod
    def unseen(x, y):   # (IPR sees nothing there: the outline judges, steps_hold)
        return np.full(len(x), np.nan)

    def test_without_a_flight_the_steps_take_the_outlines_ends(self):
        bent = {"c": "stairs", "l": 0, "r": [[0, 0, 100.0], [2, 0, 100.0], [2, 5, 102.6], [2, 10, 105.0], [0, 10, 105.0],
                                             [0, 5, 102.3]]}
        sh = gm.StairsHeights({"areas": [bent]}, self.STEPS, self.unseen)
        f = sh.stepped(bent, None)
        np.testing.assert_allclose(f.at(np.array([1.0, 1.0]), np.array([0.3, 9.8])), [100.0, 105.0], atol=1e-9)

    def test_a_stepped_flight_off_a_height_it_was_not_made_from_is_left(self):
        plane = (1.0, 5.0, (0.0, 0.5, 102.5))
        low = gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS, lambda x, y: self.flight_lidar(x, y) - 1.0)
        self.assertIs(low.stepped(self.LEVEL, plane), plane)   # (IPR sees it 1 m under: no flight of these steps)
        # (IPR 3 m over it reads a cover: the outline judges; LEVEL's lies at the top's level, BESIDE's on the flight)
        cover = lambda x, y: self.flight_lidar(x, y) + 3.0   # noqa: E731
        self.assertIs(gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS, cover).stepped(self.LEVEL, plane), plane)
        on = {**self.LEVEL, "r": [[0, 0, 100.0], [2, 0, 100.0], [2, 10, 105.0], [0, 10, 105.0]]}
        self.assertIsInstance(gm.StairsHeights({"areas": [on]}, self.STEPS, cover).stepped(on, plane), gm.FlightProfile)

    def test_a_step_drawn_twice_is_one_and_past_the_last_line_the_flight_goes_on(self):
        plane = (1.0, 5.0, (0.0, 0.5, 102.5))
        once = gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS, self.flight_lidar).stepped(self.LEVEL, plane)
        twice = self.STEPS + [(k, p + [0, 0.03, 0]) for k, p in self.STEPS[:5]]
        f = gm.StairsHeights({"areas": [self.LEVEL]}, twice, self.flight_lidar).stepped(self.LEVEL, plane)
        y = np.linspace(0.3, 9.8, 20)
        np.testing.assert_allclose(f.at(np.ones(20), y), once.at(np.ones(20), y), atol=0.01)
        upper = gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS[14:], self.flight_lidar).stepped(self.LEVEL, plane)
        self.assertIsInstance(upper, gm.FlightProfile)   # (the lines on the upper flight alone: the plane below them)
        np.testing.assert_allclose(upper.at(np.ones(3), np.array([0.0, 2.0, 5.0])), [100.0, 101.0, 102.5], atol=1e-6)

    def test_a_closed_line_in_the_flight_is_no_step(self):
        # (#715: stairs 64591 by street-over-an-underpass holds pillars drawn as rings, longer round than its steps are
        # wide: the longest line gave the flight no direction (its ends one point) and every step fell out)
        plane = (1.0, 5.0, (0.0, 0.5, 102.5))
        pillar = ("step", np.array([[0.2, 4.4, 241.5], [0.8, 4.4, 241.5], [0.8, 6.0, 241.5], [0.2, 6.0, 241.5], [0.2, 4.4, 241.5]]))
        dot = ("step", np.array([[1.0, 4.6, 241.5], [1.0, 4.6, 241.5]]))
        once = gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS, self.flight_lidar).stepped(self.LEVEL, plane)
        f = gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS + [pillar, dot], self.flight_lidar).stepped(self.LEVEL, plane)
        self.assertIsInstance(f, gm.FlightProfile)
        y = np.linspace(0.3, 9.8, 20)
        np.testing.assert_allclose(f.at(np.ones(20), y), once.at(np.ones(20), y), atol=1e-9)

    def test_too_few_steps_or_lines_along_the_flight_leave_it(self):
        plane = (1.0, 5.0, (0.0, 0.5, 102.5))
        sh = gm.StairsHeights({"areas": [self.LEVEL]}, self.STEPS[:2], self.flight_lidar)
        self.assertIs(sh.stepped(self.LEVEL, plane), plane)
        along = [("step", np.array([[x, 0.5, 241.5], [x, 9.5, 241.5]])) for x in (0.5, 1.0, 1.5, 2.0)]
        sh = gm.StairsHeights({"areas": [self.LEVEL]}, along + self.STEPS[:2], self.flight_lidar)
        self.assertIs(sh.stepped(self.LEVEL, plane), plane)   # (the cheeks' lines: the longest, but no steps)

    def test_a_flights_landing_and_ends_are_lines_across_it(self):
        f = gm.FlightProfile(1.0, 0.0, (0.0, 1.0), [0.0, 2.0, 4.0, 6.0, 10.0], [100.0, 101.0, 102.0, 102.0, 104.0])
        g = gm.profile_lines(f, shapely.box(0, -1, 2, 11))
        ys = sorted(round(float(s.coords[0][1]), 6) for s in shapely.get_parts(g))
        self.assertEqual(ys, [0.0, 4.0, 6.0, 10.0])   # (not at 2: the grade goes on there)
        self.assertTrue(all(abs(s.length - 2.0) < 1e-9 for s in shapely.get_parts(g)))   # (across, inside the area)

    def test_a_flights_corner_stands_apart_only_off_the_others_at_its_point(self):
        cx = np.array([0.0, 0.0, 1.0, 1.0, 2.0])
        cy = np.zeros(5)
        zc = np.array([100.0, 100.1, 100.0, 101.0, 100.0])   # (points 0 and 1: two corners each, the flight's first)
        np.testing.assert_array_equal(gm.flight_apart(cx, cy, zc, np.array([0, 2, 4])), [False, False, True, False, False])

    def test_rising_pools_what_falls(self):
        np.testing.assert_allclose(gm.rising([1.0, 3.0, 2.0, 4.0]), [1.0, 2.5, 2.5, 4.0])
        np.testing.assert_allclose(gm.rising([3.0, 1.0], [1.0, 3.0]), [1.5, 1.5])

    # (#447, stairs_sides: a flight 2 m wide along y rising 0.5 m a metre, x 0-2, and a second flight beside it, x 2-4)
    FLIGHT = {"c": "stairs", "l": 0, "r": [[0, 0, 100.0], [2, 0, 100.0], [2, 10, 105.0], [0, 10, 105.0]]}
    NEXT = {"c": "stairs", "l": 0, "r": [[2, 0, 100.0], [4, 0, 100.0], [4, 10, 105.0], [2, 10, 105.0]]}

    def sides(self, areas, lidar):
        import tempfile
        with tempfile.TemporaryDirectory() as root:  # (no survey lines, no walls: the stairs alone)
            D = {"areas": areas}
            return gm.stairs_sides("0", D, gm.StairsHeights(D, [], lidar), None, root)

    def test_a_flights_outline_is_its_sides_at_its_own_heights_but_where_flights_meet(self):
        lines, sides = self.sides([self.FLIGHT, self.NEXT], self.flight_lidar)
        self.assertEqual(sides, ["l"] * len(lines))   # (anticlockwise outlines: the stairs to the left)
        P = np.vstack(lines)
        self.assertTrue(np.allclose(P[:, 2], 100.0 + 0.5 * P[:, 1]))   # (the flight's plane)
        on_x = lambda x: np.isclose(P[:, 0], x) & (P[:, 1] > 0.5) & (P[:, 1] < 9.5)  # noqa: E731
        self.assertTrue(on_x(0).any() and on_x(4).any())   # (each flight's outer side)
        self.assertFalse(on_x(2).any())   # (where the two meet, the ground beside is the other flight)

    def test_stairs_over_the_lidars_ground_have_no_sides(self):
        # (stairs in the air, a structure: the survey's stairs 3 m over IPR inside them, line 23 (-2255, 641))
        self.assertEqual(self.sides([self.FLIGHT], lambda x, y: 97.0 + 0.5 * np.asarray(y, float)), ([], []))
        # (sunk under it, the raster not seeing into a narrow areaway: they have, line 22 (4557, -2643))
        self.assertTrue(self.sides([self.FLIGHT], lambda x, y: 104.0 + 0.5 * np.asarray(y, float))[0])

    def test_a_stairs_side_holds_no_street(self):
        wall = [{"p": np.array([[0.0, 0.0], [0.0, 10.0]]), "zl": np.array([100.0, 100.0]), "zr": np.array([97.0, 97.0]),
                 "stairs": "l"}]
        cx, cy = np.array([0.5, 0.5]), np.array([5.0, 5.0])
        got, held = gm.hold_at_walls(cx, cy, cx + 0.2, cy, np.array([99.0, 99.0]), np.ones(2, bool), wall,
                                     street=np.array([True, False]))
        self.assertEqual(held.tolist(), [False, True])
        self.assertEqual(got.tolist(), [99.0, 97.0])

    def test_a_point_a_hair_off_a_long_edge_takes_the_edges_height_there(self):
        # (#548: a strip 44 m long and 2.7 m across that falls 2.2 m along; a lattice point on its long edge, 1 mm
        # outside it, lies in none of its triangles. It took the nearest vertex's height, 0.75 m off at 15 m along)
        strip = {"c": "median", "l": 0, "r": [[0, 0, 300.4], [44, 0, 298.2], [44, 2.7, 298.2], [0, 2.7, 300.4]]}
        s = gm.SurveySurface({"areas": [strip]}, [0])
        x = np.array([5.0, 15.0, 22.0, 30.0, 39.0])
        for y in (-0.001, 2.701):
            np.testing.assert_allclose(s.at(0, x, np.full(5, y)), 300.4 - 0.05 * x, atol=1e-6)
        self.assertEqual(s.missed, 10)

    def test_a_long_edge_follows_the_lidars_shape_between_its_surveyed_points(self):
        # (#638, Mariánské hradby: a median 28 m long and 2.5 m across over a crest, surveyed at its four corners, 0.2 m
        # under the lidar at both ends as at a kerb's foot. The lidar's crest stands 0.25 m over its own chord at the
        # middle: the edge takes that, on the survey's heights at its ends)
        crest = lambda x, y: 243.2 - 0.05 * np.asarray(x, float) + 0.25 * (1 - ((np.asarray(x, float) - 14) / 14) ** 2)  # noqa: E731
        strip = {"c": "median", "l": 0, "r": [[0, 0, 243.0], [28, 0, 241.6], [28, 2.5, 241.6], [0, 2.5, 243.0]]}
        x = np.array([0.0, 7.0, 14.0, 21.0, 28.0])
        chord = 243.0 - 0.05 * x
        s = gm.SurveySurface({"areas": [strip]}, [0])
        np.testing.assert_allclose(s.at(0, x, np.full(5, 1.0)), chord, atol=1e-6)  # (without the lidar: the chord)
        s = gm.SurveySurface({"areas": [strip]}, [0], lidar=crest)
        self.assertEqual(s.bends, 2)  # (the two long edges; the ends, 2.5 m, stay)
        got = s.at(0, x, np.full(5, 1.0))
        np.testing.assert_allclose(got[[0, 4]], chord[[0, 4]], atol=1e-6)  # (the surveyed heights stay)
        np.testing.assert_allclose(got[1:4] - chord[1:4], [0.1875, 0.25, 0.1875], atol=0.002)
        # (a yard is not bent, #750 moves it whole; nor an edge the lidar steps along: it runs over a wall's foot;
        # nor one the lidar leaves by 0.6 m: a bank, no vertical curve)
        self.assertEqual(gm.SurveySurface({"areas": [{**strip, "c": "paved"}]}, [0], lidar=crest).bends, 0)
        step = lambda x, y: np.where(np.asarray(x, float) > 13, 243.0, 242.6)  # noqa: E731
        self.assertEqual(gm.SurveySurface({"areas": [strip]}, [0], lidar=step).bends, 0)
        bank = lambda x, y: 243.0 + 0.6 * (1 - ((np.asarray(x, float) - 14) / 14) ** 2)  # noqa: E731
        self.assertEqual(gm.bent(strip["r"], bank)[1], 0)
        self.assertEqual(gm.bent(strip["r"], lambda x, y: np.full(len(x), np.nan))[1], 0)  # (no lidar there)


class Walls(unittest.TestCase):
    def test_a_street_corner_on_a_wall_takes_its_height_there(self):
        # (#653: a wall's top rising 229.6 -> 230.0 m along x = 0..4, its foot at 228.5, top and foot at one place at
        # x = 4. A sidewalk corner on its top 0.10 m under it takes it; one 0.12 m under it does not: the wall stands over
        # it, a low wall (#776: the platform climbed the cheek walls at Krejcárek's ramp); one where the wall holds its
        # top and its foot, the nearer, down to it; one 2 m off any, or off the outline, keeps its own; a lawn corner is
        # not moved, nor one on another level's wall)
        wall = {"c": "wall", "l": 0, "r": [[0, 0, 229.6], [4, 0, 230.0], [4, 0, 228.5], [4, 0.3, 228.5], [0, 0.3, 228.5]]}
        upper = {"c": "wall", "l": 1, "r": [[0, 1, 300.0], [4, 1, 300.0], [4, 1.3, 300.0]]}
        D = {"areas": [wall, upper]}
        x = np.array([2.0, 0.0, 4.0, 2.0, 2.0, 2.0, 2.0])
        y = np.array([0.0, 0.0, 0.0, 0.0, 0.5, 0.0, 1.0])
        z = np.array([229.68, 229.50, 228.70, 227.60, 229.70, 229.75, 299.90])
        street = np.array([True, True, True, True, True, False, True])
        got = gm.snap_to_walls(D, x, y, z, street)
        self.assertEqual(np.round(got, 3).tolist(), [229.68, 229.6, 228.5, 227.6, 229.7, 229.75, 299.9])


    def test_a_walls_face_runs_straight_across_between_its_sides(self):
        # (#653: a battered wall 1 m across, its foot rising 228 -> 229 m along 10 m, its top at 230: across it between
        # the two, on its outline the outline's)
        a = {"c": "wall", "l": 0, "r": [[0, 0, 228.0], [10, 0, 229.0], [10, 1, 230.0], [0, 1, 230.0]]}
        got = gm.across_outline(gm.ring_segments(a), np.array([5.0, 5.0, 5.0, 2.0, 0.0]), np.array([0.0, 0.5, 1.0, 0.25, 0.5]))
        self.assertEqual(np.round(got, 3).tolist(), [228.5, 229.25, 230.0, 228.65, 229.0])

    def test_the_weld_ignores_the_corners_order(self):
        # (#664: two road areas of one rank meet at (0, 0) with their own surfaces, 193.49 and 193.32 m (line 22 by a
        # bridge's track, (-1114, -537)): the point takes the middle in either order; a terrain corner under them 0.6 m off
        # is a wall and keeps its own, one 0.2 m off takes the top's; a raised corner of the same rank beside a plain one
        # takes the middle too; the two sides of a weir keep their levels)
        cx = np.array([0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 2.0, 2.0])
        cy = np.zeros(9)
        zc = np.array([193.49, 193.32, 194.0, 193.6, 10.0, 10.2, 10.0, 5.0, 4.0])
        prio = np.array([2.02, 2.02, 3.0, 3.0, 2.03, 2.03, 3.0, 2.95, 2.95])
        kind = np.array(["survey", "survey", "terrain", "terrain", "survey", "raised", "terrain", "pool", "pool"], dtype=object)
        zf, steps, n = gm.weld(cx, cy, zc, prio, kind)
        self.assertEqual(n, 3)
        self.assertEqual(np.round(zf, 3).tolist(), [193.405, 193.405, 194.0, 193.405, 10.1, 10.1, 10.1, 5.0, 4.0])
        o = np.array([1, 0, 3, 2, 6, 5, 4, 8, 7])
        zf2, _, _ = gm.weld(cx[o], cy[o], zc[o], prio[o], kind[o])
        self.assertEqual(np.round(zf2, 3).tolist(), np.round(zf[o], 3).tolist())

    def test_a_corner_on_the_lidar_yields_to_a_surveyed_one_of_its_rank(self):
        # (#664: a paved yard on the lidar (`g`) and one on its own outline share (0, 0), 0.5 m apart (line 37's pairs, p50
        # 0.48 m): the surveyed edge holds, in either order, and the report counts the lidar's corner; a rank above still
        # wins over both)
        self.assertLess(gm.YIELD, 0.005)  # (under the ranks' 0.01 steps: a yielding corner never passes another rank)
        cx, cy = np.array([0.0, 0.0, 1.0, 1.0]), np.zeros(4)
        zc = np.array([250.5, 250.0, 250.5, 249.0])
        p = 2.0 + (10 - 2) / 100
        prio = np.array([p + gm.YIELD, p, p + gm.YIELD, p - 0.01])
        kind = np.array(["survey"] * 4, dtype=object)
        label = np.array(["lidar", "survey", "lidar", "survey"], dtype=object)
        zf, steps, _ = gm.weld(cx, cy, zc, prio, kind, label)
        self.assertEqual(np.round(zf, 3).tolist(), [250.0, 250.0, 249.0, 249.0])
        self.assertEqual(steps["ties"]["lidar corners yielded"], {"over 1 cm": 1, "over 5 cm": 1, "over 20 cm": 1})
        o = np.array([1, 0, 3, 2])
        zf2, _, _ = gm.weld(cx[o], cy[o], zc[o], prio[o], kind[o], label[o])
        self.assertEqual(np.round(zf2, 3).tolist(), np.round(zf[o], 3).tolist())

    def test_a_lidar_corner_whose_outline_stands_apart_keeps_its_height(self):
        # (#664: line 37 (3400, 9): the lidar 243.36 m, its area's own outline 248.28, the surveyed edge 248.16: one edge,
        # welded; (4430, 1469): the lidar 199.94, its outline 199.65, the edge 205.43: two levels, a step)
        cx, cy = np.array([0.0, 0.0, 1.0, 1.0]), np.zeros(4)
        p = 2.0 + (10 - 2) / 100
        zc = np.array([243.36, 248.16, 199.94, 205.43])
        prio = np.array([p + gm.YIELD, p, p + gm.YIELD, p])
        kind = np.array(["survey"] * 4, dtype=object)
        label = np.array(["lidar", "survey", "lidar", "survey"], dtype=object)
        zown = np.array([248.28, np.nan, 199.65, np.nan])
        zf, steps, _ = gm.weld(cx, cy, zc, prio, kind, label, zown)
        self.assertEqual(np.round(zf, 3).tolist(), [248.16, 248.16, 199.94, 205.43])
        self.assertEqual(steps["ties"]["lidar apart"], 1)

    def test_a_lawn_on_the_lidar_meets_a_sidewalks_edge_and_a_road_keeps_its_kerb(self):
        # (#770, Královka's loop, line 23: the lawn's corner at (-2857.88, 147.92) on the lidar, 299.004 m, the sidewalk's
        # there 299.146: no kerb, the lawn meets the edge; at (-2884.76, 199.0) the sidewalk stands 0.328 m over the
        # lawn, more than MEET_STEP: that stands; a road's corner under a sidewalk's keeps its kerb at any height)
        cx, cy = np.array([0.0, 0.0, 1.0, 1.0, 2.0, 2.0]), np.zeros(6)
        zc = np.array([299.146, 299.004, 297.450, 297.122, 299.146, 299.004])
        walk, lawn, road = 2.0 + (10 - 6) / 100, 2.0 + (10 - 2) / 100 + gm.YIELD, 2.0 + (10 - 8) / 100
        prio = np.array([walk, lawn, walk, lawn, walk, road])
        kind = np.array(["raised", "survey"] * 3, dtype=object)
        label = np.array(["street", "lidar", "street", "lidar", "street", "street"], dtype=object)
        zf, steps, _ = gm.weld(cx, cy, zc, prio, kind, label)
        self.assertEqual(np.round(zf, 3).tolist(), [299.146, 299.146, 297.450, 297.122, 299.146, 299.004])
        self.assertEqual(steps["ties"]["lidar corners met a raised edge"], {"over 3 cm": 1, "over 10 cm": 1, "over 20 cm": 0})
        self.assertEqual(steps["kerb"]["corners"], 2)

    def test_what_the_weld_moves_at_a_lawns_edge_fades_into_the_lawn(self):
        # (#770, Královka's loop, line 23: the lawn's border corner (-2889.000, 144.046) welded from the lidar's 298.986 m
        # to the tram area's 298.916; its lattice corner 4.6 cm inside stayed, a sliver 7 cm tall. Here the edge corner
        # at (0, 0), corners 0.046, 1.5 and 4 m inside, a pin at (1.5, 2) where the lawn meets a path at its own height,
        # and another lawn's corners at the same places)
        x = np.array([0.0, 0.0, 0.046, 1.5, 4.0, 0.046, 1.5, 1.5, 1.5])
        y = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, 2.0])
        lidar = np.array([True, False, True, True, True, True, True, True, False])
        area = np.array([7, -1, 7, 7, 7, 8, 8, 7, -1])
        zc = np.array([298.986, 298.916, 298.986, 299.1, 299.4, 298.986, 299.1, 299.2, 299.2])
        zf = zc.copy()
        zf[0] = 298.916
        out, n = gm.meet_lidar(x, y, zc, zf, lidar, area)
        # (the edge corner its own shift; 4.6 cm in nearly all of it; 1.5 m in half of what the edge and the pin give by
        # their distances; none past MEET_FADE, in the other lawn or at the pin)
        self.assertEqual(np.round(out - zc, 4).tolist(), [-0.07, 0.0, -0.0689, -0.0224, 0.0, 0.0, 0.0, 0.0, 0.0])
        self.assertEqual(n, 3)
        # (a corner a wall line holds stays; a shift over MEET_STEP is two levels, not an edge to fade from)
        held = np.zeros(9, bool)
        held[2] = True
        self.assertEqual(np.round(gm.meet_lidar(x, y, zc, zf, lidar, area, held)[0] - zc, 4)[2], 0.0)
        zf[0] = 298.986 - gm.MEET_STEP - 0.01
        self.assertEqual(gm.meet_lidar(x, y, zc, zf, lidar, area)[1], 0)

    def test_edge_corners_as_near_all_count_whatever_their_order(self):
        # (#715: a lattice corner of a lawn with ten edge corners 1 m off, more than MEET_NEAR, six to be moved 0.1 m up
        # and four 0.2 m down: it took eight of them by the order a tree gave them, and that moved with the box)
        a = np.linspace(0, 2 * np.pi, 10, endpoint=False)
        ex, ey = np.cos(a), np.sin(a)
        x = np.concatenate([[0.0], ex, ex])
        y = np.concatenate([[0.0], ey, ey])
        lidar = np.concatenate([[True], np.ones(10, bool), np.zeros(10, bool)])
        area = np.concatenate([[7], np.full(10, 7), np.full(10, -1)])
        zc = np.full(21, 200.0)
        zf = zc.copy()
        zf[1:11] = 200.0 + np.where(np.arange(10) % 3 == 0, -0.2, 0.1)
        got = []
        for o in (np.arange(21), np.concatenate([[0], np.arange(20, 0, -1)]), np.concatenate([[0], np.roll(np.arange(1, 21), 7)])):
            out, _ = gm.meet_lidar(x[o], y[o], zc[o], zf[o], lidar[o], area[o])
            got.append(round(float(out[0] - 200.0), 9))
        self.assertEqual(len(set(got)), 1)
        self.assertAlmostEqual(got[0], -0.02 * (1 - 1 / gm.MEET_FADE), places=9)

    def test_a_lidar_corner_a_wall_holds_keeps_the_walls_level(self):
        # (#770: line 37 (3389.13, -10.60), the cutting's wall north of Ohrada: the paved ground's corner on the wall's
        # line, held at the foot's 244.59 m; its area's own outline there 248.44 (the area runs behind the wall's top
        # too); the top strip's corner 248.03. Not held it is one edge, welded, as above)
        cx, cy = np.array([0.0, 0.0, 1.0, 1.0]), np.zeros(4)
        p = 2.0 + (10 - 2) / 100
        zc = np.array([244.59, 248.03, 244.59, 248.03])
        prio = np.array([p + gm.YIELD, p, p + gm.YIELD, p])
        kind = np.array(["survey"] * 4, dtype=object)
        label = np.array(["lidar", "survey", "lidar", "survey"], dtype=object)
        zown = np.array([248.44, np.nan, 248.44, np.nan])
        held = np.array([True, False, False, False])
        zf, steps, _ = gm.weld(cx, cy, zc, prio, kind, label, zown, held)
        self.assertEqual(np.round(zf, 3).tolist(), [244.59, 248.03, 248.03, 248.03])
        self.assertEqual(steps["ties"]["lidar apart"], 1)
        # (#771: a lawn, of a lower rank than the paved strip it stands at the foot of: line 17 (-724.65, -2546.51))
        prio = np.array([2.0 + (10 - 0) / 100 + gm.YIELD, p, 2.0 + (10 - 0) / 100 + gm.YIELD, p])
        zf, steps, _ = gm.weld(cx, cy, np.array([193.68, 197.88, 193.68, 197.88]), prio, kind, label,
                               np.array([197.16, np.nan, 197.16, np.nan]), held)
        self.assertEqual(np.round(zf, 3).tolist(), [193.68, 197.88, 197.88, 197.88])

    def test_the_water_keeps_its_level_under_a_bank_of_its_rank(self):
        # (#664: survey water at OSM's level, 184.68 m, and its quay of one rank, 189.97 m, share a point (line 17's Vltava
        # by (-472, 324)): the quay keeps its top, the water its level, a step for the wall; the middle stood at 187.33)
        cx, cy = np.zeros(3), np.zeros(3)
        p = 2.0 + (10 - 2) / 100
        zc = np.array([184.68, 189.97, 189.5])
        prio = np.array([p + gm.YIELD, p, 3.0])
        kind = np.array(["pool", "survey", "terrain"], dtype=object)
        zf, steps, _ = gm.weld(cx, cy, zc, prio, kind)
        self.assertEqual(np.round(zf, 3).tolist(), [184.68, 189.97, 189.97])
        self.assertEqual(steps["ties"]["pool corners yielded"]["over 20 cm"], 1)

    def test_survey_water_keeps_its_level_under_a_bank_of_a_higher_rank(self):
        # (#733: the Botic's water under Pod Jezerkou's bridge, 202.55 m, shares a corner with the sidewalk at the bridge's
        # end, 205.96 m: outside OSM's water it took the sidewalk's height)
        prio, kind = gm.survey_ranks(np.array(["water", "sidewalk", "paved"]), np.array([False, False, True]))
        self.assertEqual(kind.tolist(), ["pool", "raised", "survey"])
        self.assertGreater(prio[0], prio[1])
        zf, _, _ = gm.weld(np.zeros(2), np.zeros(2), np.array([202.55, 205.96]), prio[:2], kind[:2])
        self.assertEqual(np.round(zf, 2).tolist(), [202.55, 205.96])

    def test_equal_rank_survey_heights_apart_are_a_step(self):
        # (#664: line 37's parking areas #3121 and #3130 share (6459.6, 827.4) at 203.19 and 202.06 m: each keeps its own,
        # and the corners under them take the nearer, a terrain one 0.44 m off welded, one 0.6 m off kept (STEP's wall);
        # two 0.15 m apart take the middle; a bed's two heights are not the survey's and take theirs as before)
        cx = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 2.0, 2.0])
        cy = np.zeros(9)
        p = 2.0 + (10 - 2) / 100
        zc = np.array([203.19, 202.06, 202.5, 202.1, 203.8, 10.0, 10.15, 5.0, 5.3])
        prio = np.array([p, p, 3.0, p + 0.01, 3.0, p, p, 1.0, 1.0])
        kind = np.array(["survey", "survey", "terrain", "survey", "terrain", "survey", "survey", "bed", "bed"], dtype=object)
        zf, steps, _ = gm.weld(cx, cy, zc, prio, kind)
        self.assertEqual(np.round(zf, 3).tolist(), [203.19, 202.06, 202.06, 202.06, 203.8, 10.075, 10.075, 5.15, 5.15])
        self.assertEqual(steps["ties"]["survey steps"], 1)
        o = np.array([1, 0, 4, 3, 2, 6, 5, 8, 7])
        zf2, _, _ = gm.weld(cx[o], cy[o], zc[o], prio[o], kind[o])
        self.assertEqual(np.round(zf2, 3).tolist(), np.round(zf[o], 3).tolist())

    def test_a_wall_area_whose_sides_part_stands_upright(self):
        # (#697: Chotkova's road wall, line 23 area 842: its foot's side at 205.3 m, its top's 1.7 m behind at 208.5)
        segs = gm.ring_segments({"r": [[0, 0, 205.3], [30, 0, 205.3], [30, 1.7, 208.5], [0, 1.7, 208.5]]})
        x = np.full(4, 15.0)
        y = np.array([0.0, 0.85, 1.7, 0.0])  # (on the foot's outline, inside, on the top's outline, on the foot's again)
        z, lifted = gm.wall_face(segs, x, y, x + 0.3, np.array([0.4, 0.9, 1.3, 0.4]))
        self.assertTrue(np.allclose(z, 208.5))  # (the top level right across, the foot's corners lifted to it)
        self.assertEqual(lifted.tolist(), [True, False, False, True])
        # (a low wall, its sides 0.5 m apart in height: between them as before, #653)
        low = gm.ring_segments({"r": [[0, 0, 205.3], [30, 0, 205.3], [30, 1.7, 205.8], [0, 1.7, 205.8]]})
        z, lifted = gm.wall_face(low, x, y, x + 0.3, np.array([0.4, 0.9, 1.3, 0.4]))
        self.assertTrue(np.allclose(z, [205.3, 205.55, 205.8, 205.3], atol=0.02))
        self.assertFalse(lifted.any())
        # (a bastion's battered face, 5 m across and 16.5 m up, line 23 area 860: between its sides too)
        wide = gm.ring_segments({"r": [[0, 0, 307.8], [60, 0, 307.8], [60, 5, 324.3], [0, 5, 324.3]]})
        z, lifted = gm.wall_face(wide, np.full(2, 30.0), np.array([0.0, 2.5]), np.full(2, 30.3), np.array([0.4, 2.8]))
        self.assertTrue(np.allclose(z, [307.8, 316.05], atol=0.1))
        self.assertFalse(lifted.any())

    def test_a_paved_strip_that_climbs_a_wall_is_a_wall(self):
        # (#697: a parapet along a path surveyed as paved, 0.4 m across, its foot's side 1.5 m under its top's)
        strip = [[0, 0, 186.0], [40, 0, 186.2], [40, 0.4, 187.7], [0, 0.4, 187.5]]
        self.assertTrue(gm.wall_like({"c": "wall", "r": strip}))
        self.assertTrue(gm.wall_like({"c": "paved", "r": strip}))
        self.assertFalse(gm.wall_like({"c": "paved", "g": 1, "r": strip}))  # (on the lidar: the city mesh's)
        self.assertFalse(gm.wall_like({"c": "paved", "r": [[0, 0, 186.0], [40, 0, 186.2], [40, 0.4, 186.3], [0, 0.4, 186.1]]}))
        yard = [[0, 0, 186.0], [40, 0, 186.2], [40, 0.4, 187.7], [40, 12, 187.7], [0, 12, 187.5]]  # (a yard: 12 m across)
        self.assertFalse(gm.wall_like({"c": "paved", "r": yard}))
        self.assertFalse(gm.wall_like({"c": "green", "r": strip}))

    def test_a_lifted_wall_corner_is_welded_apart_from_the_ground_at_its_foot(self):
        cx, cy = np.zeros(4), np.zeros(4)
        zc = np.array([208.5, 208.5, 205.3, 205.36])  # (two wall faces' corners at the top; the road and a lawn at the foot)
        prio = np.array([2.05, 2.05, 2.02, 2.09])
        kind = np.array(["survey"] * 4, dtype=object)
        zf, _, _ = gm.weld(cx, cy, zc, prio, kind)
        self.assertEqual(np.round(zf, 2).tolist(), [205.3, 205.3, 205.3, 205.3])
        zf, _, _ = gm.weld(cx, cy, zc, prio, kind, apart=np.array([True, True, False, False]))
        self.assertEqual(np.round(zf, 2).tolist(), [208.5, 208.5, 205.3, 205.3])

    def test_a_steps_walls_do_not_follow_the_order_of_its_triangles(self):
        """#738: the two sides of a step's edge were taken in the order of their triangles, which follows the faces'
        noding: a line added elsewhere in the tile turned the order and the wall's quad took its other split."""
        # (two squares side by side, the right one a step higher at both corners of the edge between them)
        V = mm([0, 0, 200000], [1000, 0, 200000], [1000, 1000, 200000], [0, 1000, 200000],
               [1000, 0, 200300], [2000, 0, 200300], [2000, 1000, 200300], [1000, 1000, 200500])
        F = np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7]])
        def canon(W):  # (each wall by its corners in its winding, from its least one)
            out = []
            for w in W.tolist():
                c = [tuple(V[i].tolist()) for i in w]
                out.append(min(tuple(c[k:] + c[:k]) for k in range(3)))
            return sorted(out)
        walls = gm.step_walls(V, F)
        self.assertEqual(len(walls), 2)
        for order in ([0, 1, 2, 3], [2, 3, 0, 1], [3, 1, 2, 0]):
            for k in range(3):  # (and each triangle from another corner, its winding kept)
                G = np.array([np.roll(f, -(k * (i + 1)) % 3) for i, f in enumerate(F[order])])
                self.assertEqual(canon(gm.step_walls(V, G)), canon(walls), (order, k))

    def test_step_faces_on_a_wall_line(self):
        V = np.array([[0, 0, 0], [1000, 0, 0], [1000, 0, 3000], [0, 5000, 0], [1000, 5000, 0], [1000, 5000, 2000]])
        W = np.array([[0, 1, 2], [3, 4, 5]])
        self.assertEqual(gm.on_lines(V, W, [np.array([[-2.0, 0.0], [4.0, 0.0]])]).tolist(), [True, False])

    def test_an_outline_that_climbs_a_wall_is_on_two_levels(self):
        # (#761: the Modřany abutment's sidewalk, area 7214 of line 17: 198.48 -> 200.80 m in 0.49 m of its outline)
        street = {"r": [[0, 0, 198.0], [10, 0, 198.15], [10, 3, 198.3], [0, 3, 198.1]]}  # (a kerb's 15 cm is no wall)
        self.assertFalse(gm.climbs(street))
        two = {"r": [[0, 0, 198.15], [1.1, 0, 198.48], [1.15, 0.49, 200.8], [10, 0.5, 200.4], [10, 3, 204.0], [0, 3, 201.7]]}
        self.assertTrue(gm.climbs(two))
        self.assertTrue(gm.climbs({"r": street["r"], "h": [[[4, 1, 198.1], [4.3, 1, 199.4], [4.3, 2, 199.4]]]}))  # (a hole's outline too)
        self.assertFalse(gm.climbs({"r": [[0, 0, None], [0.5, 0, 203.0], [5, 4, 203.0]]}))  # (a point without a height)
        self.assertFalse(gm.climbs({"r": [[0, 0, 198.0], [6, 0, 201.0], [6, 5, 201.0]]}))  # (a ramp: 3 m in 6 m)

    def test_the_terrains_two_sides_of_a_held_wall_keep_their_levels(self):
        # (#697: two terrain corners at one point on a surveyed wall line, held at its sides' levels, took the middle;
        # unheld ones still do)
        cx, cy = np.array([0.0, 0.0, 1.0, 1.0]), np.zeros(4)
        zc = np.array([208.6, 211.6, 208.6, 211.6])
        prio, kind = np.full(4, 3.0), np.array(["terrain"] * 4, dtype=object)
        zf, _, _ = gm.weld(cx, cy, zc, prio, kind, held=np.array([True, True, False, False]))
        self.assertEqual(np.round(zf, 3).tolist(), [208.6, 211.6, 210.1, 210.1])


class Terraces(unittest.TestCase):
    """#663: a raised courtyard, line 37 (7590, 743): beds 2.1-3.7 m over the lidar inside walls as high."""

    @staticmethod
    def box(x0, y0, x1, y1, z):
        return [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]

    def setUp(self):
        b = self.box
        self.D = {"areas": [
            {"c": "green", "g": 1, "r": b(0, 0, 10, 10, 210.0)},        # 0 a bed, 4 m over the lidar, by wall 1
            {"c": "wall", "r": b(0, -0.3, 10, 0, 210.0)},               # 1 its wall, as high
            {"c": "green", "g": 1, "r": b(30, 0, 40, 10, 210.0)},       # 2 as high, no wall: a deck, a roof
            {"c": "green", "g": 1, "r": b(60, 0, 70, 10, 206.2)},       # 3 a lawn on the ground by wall 4
            {"c": "wall", "r": b(60, -0.3, 70, 0, 207.5)},              # 4 a garden wall on the ground
            {"c": "green", "r": b(0, 20, 10, 30, 210.0)},               # 5 off the lidar: its own outline already
            {"c": "green", "g": 1, "l": 1, "r": b(0, 40, 10, 50, 210.0)},  # 6 on a structure's level
            # 7 a footpath from the street up onto the bed's terrace: 3 of its 6 points at the bed's height
            {"c": "sidewalk", "r": [[10, 0, 210.0], [12, 0, 210.0], [12, 10, 210.0], [12, 20, 206.1], [10, 20, 206.0], [10, 10, 208.0]]},
            # 8 the street's sidewalk along the terrace's foot: it touches the bed, none of its points over the lidar
            {"c": "sidewalk", "r": b(-3, 0, 0, 10, 206.05)},
        ]}
        self.lidar = lambda x, y: np.full(np.shape(x), 206.0)

    def test_a_lidar_area_over_the_lidar_by_a_wall_as_high_is_a_terrace(self):
        self.assertEqual(gm.terraces(self.D, list(range(9)), self.lidar), {0})

    def test_a_footpath_onto_a_terrace_stands_on_it_and_a_streets_sidewalk_at_its_foot_does_not(self):
        self.assertEqual(gm.beside(self.D, [7, 8], {0}, self.lidar), {7})
        self.assertEqual(gm.beside(self.D, [7, 8], set(), self.lidar), set())


class InARockTunnel(unittest.TestCase):
    """#771: the Vyšehrad tunnel's south mouth, line 17 s 11385.8: the survey's road 4.3 m over the track."""

    L = {"path": [[0.0, 0.0], [300.0, 0.0]], "tunnels": [[100.0, 140.0], [200.0, 210.0]],
         "heights": {"step": 2.0, "path": [193.0] * 151}}

    @staticmethod
    def hill(x, y):  # (20 m of rock over the first tunnel, a road's bridge 6 m over the second)
        x = np.asarray(x, float)
        return np.where((x > 98) & (x < 142), 213.0, np.where((x > 199) & (x < 211), 199.0, 193.0))

    def test_a_tunnel_under_rock_is_one_and_a_road_over_the_track_is_not(self):
        self.assertEqual(gm.rock_tunnels(self.L, self.hill), [(100.0, 140.0)])

    def test_the_corridor_and_the_rails_level(self):
        x = np.array([99.0, 99.8, 120.0, 120.0, 140.4, 141.0, 205.0])
        y = np.array([0.0, 2.0, 8.0, 9.0, -3.0, 0.0, 0.0])
        inside, rail = gm.in_the_rock(self.L, [(100.0, 140.0)], x, y)
        self.assertEqual(inside.tolist(), [False, True, True, False, True, False, False])
        self.assertEqual(rail[inside].tolist(), [193.0, 193.0, 193.0])

    def test_a_portals_masonry_comes_down_with_the_corridor(self):
        # (the north gate, line 17 area 1237: a wall-like strip with a corner on the hill inside the corridor and its
        # wing wall's line running 12 m on past the tunnel's end; a road with a corner on the hill is no masonry, and a
        # wall 40 m on is another wall)
        x = np.array([139.0, 144.0, 152.0, 139.0, 150.0, 190.0])
        y = np.array([3.0, 4.0, 5.0, -3.0, -5.0, 4.0])
        z = np.array([197.2, 196.0, 193.2, 197.0, 196.0, 196.0])
        area = np.array([7, 7, 7, 8, 8, 7])
        inside, rail = gm.in_the_rock(self.L, [(100.0, 140.0)], x, y)
        self.assertEqual(inside.tolist(), [True, False, False, True, False, False])
        inside, rail = gm.portal_masonry(self.L, [(100.0, 140.0)], inside, rail, x, y, z, area, lambda a: a == 7)
        self.assertEqual(inside.tolist(), [True, True, True, True, False, False])
        self.assertEqual(gm.off_the_hill(z, np.where(inside, rail, np.nan))[0].tolist(), [193.0, 193.0, 193.2, 193.0, 196.0, 196.0])

    def test_a_corner_on_the_hill_comes_down_to_the_rails(self):
        z, high = gm.off_the_hill([197.3, 193.4, 205.0], [193.0, 193.0, np.nan])
        self.assertEqual(z.tolist(), [193.0, 193.4, 205.0])
        self.assertEqual(high.tolist(), [True, False, False])


class Pits(unittest.TestCase):
    def test_a_small_green_area_inside_a_sidewalk_is_a_pit(self):
        # (#696: a tree pit of 2 m2 and a bed of 30 m2 in a sidewalk; a lawn of 100 m2 in it; a pit with one side on the
        # road; a green area on another level)
        def rect(x0, y0, x1, y1, c, l=0):
            return {"c": c, "l": l, "r": [[x0, y0, 190.0], [x1, y0, 190.0], [x1, y1, 190.0], [x0, y1, 190.0]]}
        D = {"areas": [rect(0, 0, 60, 12, "sidewalk"), rect(2, 2, 3, 4, "green"), rect(10, 2, 16, 7, "green"),
                       rect(20, 1, 40, 6, "green"), rect(50, -1, 52, 1, "green"), rect(2, 6, 3, 8, "green", 1),
                       rect(0, -8, 60, 0, "road")]}
        self.assertEqual(gm.pits(D, list(range(7))), {1, 2})
        self.assertEqual(gm.pits(D, [3, 6]), set())


class LowWalls(unittest.TestCase):
    def test_a_walls_corner_over_the_ground_at_its_point_stands_apart(self):
        # (#696, #776: a low wall's top 0.5 m over the sidewalk it shares a point with; one level with it; one over
        # nothing; the sidewalk's own corner; one 1.5 m over a lawn's corner on the lidar, which the weld joins to it)
        cx, cy = np.array([0.0, 0.0, 1.0, 1.0, 2.0, 0.0, 3.0, 3.0]), np.zeros(8)
        z = np.array([192.6, 192.1, 192.15, 192.1, 192.6, 192.1, 195.6, 194.1])
        wall = np.array([True, False, True, False, True, False, True, False])
        street = np.array([False, True, False, True, False, True, False, False])
        self.assertEqual(gm.standing(cx, cy, z, wall, street).tolist(), [True] + [False] * 7)


class BeltKerbs(unittest.TestCase):
    """#606: a tram belt along y >= 0, a road along y < 0, sharing the points on y = 0."""

    def corners(self):
        # (per point x = 0, 5, 10: a road corner of a triangle centred 2 m south and one centred 0.4 m south, a tram
        # corner of a triangle centred 2 m north)
        x = np.repeat([0.0, 5.0, 10.0], 3)
        ty = np.tile([-2.0, -0.4, 2.0], 3)
        road = np.tile([True, True, False], 3)
        return x, np.zeros(9), x, ty, road, ~road

    def test_a_raised_belts_edge_is_a_kerb(self):
        # (the street surface steps 0.25 m through its cells at the edge: 200.0 m on the road 0.5 m out, 200.25 m on
        # the belt. Read at the point every corner had 200.125 m, and the weld gave the road's the tram's)
        x, y, tx, ty, road, tram = self.corners()

        def surface(px, py):
            return 200.0 + 0.25 * np.clip(np.asarray(py, float) / 1.0 + 0.5, 0, 1) + 0 * np.asarray(px, float)
        z, kerb = gm.belt_kerbs(x, y, tx, ty, np.full(9, 200.125), road, tram, surface, 0.07)
        np.testing.assert_allclose(z[road], 200.0, atol=1e-9)  # (the lowest of the road's readings, the short one too)
        np.testing.assert_allclose(z[tram], 200.25, atol=1e-9)
        self.assertEqual(kerb.tolist(), road.tolist())
        # (the weld: the tram's corner is the point's top; the road's keeps its own as a kerb, and without the mark
        # takes the top's)
        prio, kind = np.where(tram, 2.01, 2.02), np.full(9, "survey", dtype=object)
        zf, steps, _ = gm.weld(x, y, z, prio, kind, kerbs=kerb)
        np.testing.assert_allclose(zf, z, atol=1e-9)
        zf, _, _ = gm.weld(x, y, z, prio, kind)
        np.testing.assert_allclose(zf, 200.25, atol=1e-9)

    def test_a_level_belts_edge_is_none(self):
        # (the belt 0.05 m over the road, under the raised belt's 0.07 m, and the road's crossfall beside it: nothing
        # moves; nor where the road's corners share no point with the tram's)
        x, y, tx, ty, road, tram = self.corners()
        z0 = np.full(9, 200.02)
        z, kerb = gm.belt_kerbs(x, y, tx, ty, z0, road, tram, lambda px, py: 200.0 + 0.05 * (np.asarray(py, float) > 0), 0.07)
        self.assertTrue(np.allclose(z, z0) and not kerb.any())
        z, kerb = gm.belt_kerbs(x + np.where(tram, 1.0, 0.0), y, tx, ty, z0, road, tram,
                                lambda px, py: 200.0 + 0.3 * (np.asarray(py, float) > 0), 0.07)
        self.assertTrue(np.allclose(z, z0) and not kerb.any())


class Platforms(unittest.TestCase):
    """#776: a platform 40 m long on the right of a straight track that climbs 1 %, its edge 1.35 m from the axis."""

    L = {"path": [[0.0, 0.0], [100.0, 0.0]], "heights": {"step": 2.0, "path": [200.0 + 0.02 * i for i in range(51)]},
         "platforms": [{"path": "route", "s0": 30.0, "s1": 70.0, "side": -1, "vienna": None, "name": "Test"}]}

    def corners(self):
        xs, ys = np.meshgrid(np.arange(20.0, 81.0, 1.0), -np.arange(1.5, 7.1, 0.5))
        return xs.ravel(), ys.ravel()

    def test_a_platform_is_a_plane_over_the_rail_top(self):
        x, y = self.corners()
        rng = np.random.default_rng(1)
        z = 200.0 + 0.01 * x + 0.20 + 0.01 * -y + rng.normal(0, 0.05, len(x))  # (0.20 m at the axis, 1 % crossfall, bumps)
        z[(np.abs(x - 50) < 1.5) & (y < -5.6)] += 1.2  # (a wall's top behind the band)
        got, moved = gm.platform_planes(self.L, x, y, z, np.ones(len(x), bool))
        band = (x >= 32) & (x <= 68) & (y >= -4.0)
        plane = 200.0 + 0.01 * x + 0.20 + 0.01 * -y + 1.28 * 0.05  # (at the top of the bumps: their 90th percentile)
        self.assertLess(np.abs(got[band] - plane[band]).max(), 0.025)
        self.assertTrue(moved[band].all())
        out = (x < 30) | (x > 70) | (y < -5.5)
        self.assertTrue(np.allclose(got[out], z[out]) and not moved[out].any())

    def test_a_platform_keeps_its_high_kerb(self):
        # (an island between the bed and a road 0.12 m higher: the street surface runs straight from one kerb's top to
        # the other's, 5 % across. The plane takes 2 % and keeps the high side within 1.5 cm; at the corners' middle it
        # lay 3.7 cm under it. A road climbing 8 cm against the rails along the stop: the plane keeps its high end)
        x, y = self.corners()
        z = 200.0 + 0.01 * x + 0.05 * -y
        got, _ = gm.platform_planes(self.L, x, y, z, np.ones(len(x), bool))
        high = (x >= 32) & (x <= 68) & (y == -4.0)
        self.assertGreater((got[high] - z[high]).min(), -0.015)
        z = 200.0 + 0.01 * x + 0.20 + 0.002 * (x - 30)
        got, _ = gm.platform_planes(self.L, x, y, z, np.ones(len(x), bool))
        end = (x >= 60) & (x <= 68) & (y >= -4.0)
        self.assertGreater((got[end] - z[end]).min(), -0.02)

    def test_a_surveyed_platform_takes_its_plane_right_across(self):
        # (an area the survey has as a platform, its corners on its two edges alone, 1.5 and 5.5 m from the axis: the
        # edge at the track level along at 0.25 m over the rail top, the back edge at the survey's few points, wandering
        # 0.2 m. All of it lies on the plane, level across: corners at one distance tell no crossfall. Not marked as
        # the survey's platform, the back edge lies past the band's fade and keeps its own heights)
        x = np.concatenate([np.arange(20.0, 81.0, 1.0)] * 2)
        y = np.concatenate([np.full(61, -1.5), np.full(61, -5.5)])
        z = 200.0 + 0.01 * x + np.where(y > -2, 0.25, 0.12 + 0.1 * np.sin(x / 3.0))
        got, moved = gm.platform_planes(self.L, x, y, z, np.ones(len(x), bool), wide=np.ones(len(x), bool))
        mid = (x >= 32) & (x <= 68)
        self.assertLess(np.abs(got[mid] - (200.0 + 0.01 * x[mid] + 0.25)).max(), 1e-6)
        self.assertTrue(moved[mid].all())
        got, moved = gm.platform_planes(self.L, x, y, z, np.ones(len(x), bool))
        back = mid & (y < -2)
        self.assertTrue(np.allclose(got[back], z[back]) and not moved[back].any())
        self.assertLess(np.abs(got[mid & (y > -2)] - (200.0 + 0.01 * x[mid & (y > -2)] + 0.25)).max(), 1e-6)

    def test_other_platforms_and_other_corners_are_left(self):
        x, y = self.corners()
        z = 200.0 + 0.01 * x + 0.20 + 0.03 * np.sin(x)
        self.assertTrue(np.allclose(gm.platform_planes(dict(self.L, platforms=[dict(self.L["platforms"][0], vienna=3.2)]), x, y, z,
                                                       np.ones(len(x), bool))[0], z))  # (a Vienna-type stop)
        self.assertTrue(np.allclose(gm.platform_planes(self.L, x, -y, z, np.ones(len(x), bool))[0], z))  # (the other side)
        self.assertTrue(np.allclose(gm.platform_planes(self.L, x, y, z, np.zeros(len(x), bool))[0], z))  # (no raised corner)

    def test_a_slices_platform_reads_its_own_track(self):
        # (a tile's slice of the city has no route, #715: the platform carries its track's path and top of rail and takes
        # the same plane; where its track has no heights its corners are left)
        x, y = self.corners()
        z = 200.0 + 0.01 * x + 0.20 + 0.01 * -y + 0.03 * np.sin(x)
        ok = np.ones(len(x), bool)
        pf = {k: v for k, v in self.L["platforms"][0].items() if k != "path"}
        own = {"platforms": [dict(pf, rail={"p": self.L["path"], "zs": self.L["heights"]["path"], "step": 2.0})]}
        a, ma = gm.platform_planes(self.L, x, y, z, ok)
        b, mb = gm.platform_planes(own, x, y, z, ok)
        self.assertTrue(np.allclose(a, b) and (ma == mb).all() and ma.any())
        gap = list(self.L["heights"]["path"])
        gap[30:] = [None] * (len(gap) - 30)   # (no heights past 60 m)
        b, mb = gm.platform_planes({"platforms": [dict(pf, rail={"p": self.L["path"], "zs": gap, "step": 2.0})]}, x, y, z, ok)
        self.assertTrue(mb[x < 59].any() and not mb[x > 61].any() and np.allclose(b[x > 61], z[x > 61]))
        self.assertTrue(np.allclose(gm.platform_planes({"platforms": [dict(own["platforms"][0], vienna=3.2)]}, x, y, z, ok)[0], z))

    def test_a_bare_hole_in_a_sidewalk_is_its_own_ground(self):
        def ring(x0, y0, x1, y1):
            return [[x0, y0, 190.0], [x1, y0, 190.0], [x1, y1, 190.0], [x0, y1, 190.0]]
        walk = {"c": "sidewalk", "l": 0, "r": ring(0, 0, 60, 12), "h": [ring(5, 4, 9, 5.5), ring(20, 3, 26, 7), ring(40, 2, 55, 10)]}
        D = {"areas": [walk, {"c": "green", "l": 0, "r": ring(20, 3, 26, 7)}]}
        got = gm.bare_holes(D, [0, 1])  # (a shelter's footprint; a hole a bed fills; a hole of 120 m2)
        self.assertEqual([round(g.area, 1) for g in got], [6.0])


class StreetsBuiltHere(unittest.TestCase):
    def test_squares_built_in_this_process_take_the_files_place(self):
        # (ground_place.py --streets: a square of the street surface built by the tools at hand is read instead of the
        # line's file, here a line without one, #653)
        import street_profile as sp
        n = int(round(300.0 / sp.SW_CELL))
        zw = np.full((n, n), np.nan)
        zw[0:10, 0:10] = 200.0   # (rows from the square's north-west corner)

        def none(ln, root=None, box=None):
            raise OSError("no file")
        keep = sp.read_streets
        sp.read_streets = none
        try:
            self.assertTrue(np.isnan(gm.Streets("99").at("sidewalk", np.array([2.0]), np.array([298.0])))[0])
            gm.STREETS["99"] = {(0, 0): (0.0, 300.0, np.full((n, n), np.nan), zw)}
            z = gm.Streets("99").at("sidewalk", np.array([2.0]), np.array([298.0]))
        finally:
            sp.read_streets = keep
            gm.STREETS.clear()
        self.assertAlmostEqual(float(z[0]), 200.0)


class BesideAThinWall(unittest.TestCase):
    def test_a_road_beside_a_thin_wall_keeps_its_surface_from_past_the_smear(self):
        # (#779: a wall 0.3 m across along y = 0..0.3, a ramp at 258 m south of it and a road at 261 m north; the
        # raster spreads the step over 1.5 m either side, and so does the road's own surface. Corners 0.5 m and on the
        # wall, either side, take the surface 1.5 m out; one 2 m off is left; so are all on a surface level out there)
        D = {"areas": [{"c": "wall", "l": 0, "r": [[0, 0, 260.4], [10, 0, 260.4], [10, 0.3, 260.4], [0, 0.3, 260.4]]},
                       {"c": "wall", "l": 0, "r": [[0, 20, 260.4], [10, 20, 260.4], [10, 23, 260.4], [0, 23, 260.4]]},
                       {"c": "wall", "l": 1, "r": [[0, 40, 260.4], [10, 40, 260.4], [10, 40.3, 260.4], [0, 40.3, 260.4]]}]}
        walls = gm.thin_walls(D)
        self.assertEqual(len(walls), 4)

        def smeared(px, py):
            return 258.0 + 3.0 * np.clip((np.asarray(py, float) + 1.5) / 3.3, 0, 1)
        x = np.full(5, 5.0)
        y = np.array([-0.5, 0.0, 0.3, 0.8, -2.0])
        ty = np.array([-0.7, -0.2, 0.5, 1.0, -2.2])
        z, held = gm.off_the_smear(walls, x, y, x, ty, smeared(x, y), smeared)
        self.assertEqual(held.tolist(), [True, True, True, True, False])
        np.testing.assert_allclose(z, [258.0, 258.0, 261.0, 261.0, smeared(5.0, -2.0)], atol=1e-9)
        flat = lambda px, py: np.full(len(np.atleast_1d(px)), 258.0)  # noqa: E731
        self.assertFalse(gm.off_the_smear(walls, x, y, x, ty, flat(x, y) + 0.04, flat)[1].any())
        self.assertFalse(gm.off_the_smear(walls, x, y, x, ty, smeared(x, y), lambda px, py: np.full(len(px), np.nan))[1].any())
        # (the surface out there 5 m over the lidar, a deck's level: left; on the lidar: taken)
        self.assertFalse(gm.off_the_smear(walls, x, y, x, ty, smeared(x, y), lambda px, py: smeared(px, py) + 5.0, smeared)[1].any())
        self.assertEqual(gm.off_the_smear(walls, x, y, x, ty, smeared(x, y), smeared, smeared)[1].sum(), 4)

    def test_a_road_beside_a_thicker_wall_keeps_its_surface_too(self):
        # (#653: a wall 2 m across along y = 0..2, its foot on the road at 187.2 m south of it, the road's surface
        # smeared up the face within 1.5 m; read beside walls up to WALL_WIDE, the corner on the foot takes the road's
        # own level; an area 4 m across, a battered face (2.9 m by wall_width), is not read)
        D = {"areas": [{"c": "wall", "l": 0, "r": [[0, 0, 187.3], [10, 0, 187.3], [10, 2, 193.3], [0, 2, 193.3]]},
                       {"c": "wall", "l": 0, "r": [[0, 20, 187.3], [10, 20, 187.3], [10, 24, 193.3], [0, 24, 193.3]]}]}
        self.assertEqual((len(gm.thin_walls(D)), len(gm.thin_walls(D, gm.WALL_WIDE))), (0, 4))

        def smeared(px, py):
            return 187.2 + 1.2 * np.clip(1 + np.asarray(py, float) / 1.5, 0, 1)
        x, y, ty = np.array([5.0]), np.array([0.0]), np.array([-0.2])
        z, held = gm.off_the_smear(gm.thin_walls(D, gm.WALL_WIDE), x, y, x, ty, smeared(x, y), smeared, smeared)
        self.assertEqual(held.tolist(), [True])
        self.assertAlmostEqual(float(z[0]), 187.2, places=6)
        x, y, ty = np.array([5.0]), np.array([20.0]), np.array([19.8])
        self.assertFalse(gm.off_the_smear(gm.thin_walls(D, gm.WALL_WIDE), x, y, x, ty, smeared(x, y - 20), smeared, smeared)[1].any())

    def test_a_road_beside_a_stair_well_keeps_its_surface_too(self):
        # (#653: stairs 2 m wide along y = 0..2 in a well down to 208.4 m, their side on the road at 212.1 m south of
        # them; the road's surface smeared down into the well within 1.5 m. The well's rim is read as a wall's: the
        # corners on the rim and 0.5 m out take the road's own level. A flight at y = 30..32 with the ground level
        # across its outline is not read, nor are level-1 stairs)
        D = {"areas": [{"c": "stairs", "l": 0, "r": [[0, 0, 212.1], [10, 0, 212.1], [10, 2, 208.4], [0, 2, 208.4]]},
                       {"c": "stairs", "l": 1, "r": [[0, 20, 212.1], [10, 20, 212.1], [10, 22, 208.4], [0, 22, 208.4]]},
                       {"c": "stairs", "l": 0, "r": [[0, 30, 212.1], [10, 30, 212.1], [10, 32, 212.4], [0, 32, 212.4]]},
                       {"c": "road", "l": 0, "r": [[0, -6, 212.1], [10, -6, 212.1], [10, 0, 212.1], [0, 0, 212.1]]}]}

        def lidar(px, py):
            px, py = np.asarray(px, float), np.asarray(py, float)
            return np.where((px > 0) & (px < 10) & (py > 0) & (py < 2), 208.4, 212.1)
        self.assertEqual(sorted(gm.stairs_edges(D, lidar)[:, :, 1].min(1).tolist()), [0, 0, 0, 2])

        def smeared(px, py):
            return 212.1 - 2.5 * np.clip(1 + np.asarray(py, float) / 1.5, 0, 1)
        x, y, ty = np.array([5.0, 5.0]), np.array([0.0, -0.5]), np.array([-0.2, -0.7])
        z, held = gm.off_the_smear(gm.stairs_edges(D, lidar), x, y, x, ty, smeared(x, y), smeared, smeared, steep=False)
        self.assertEqual(held.tolist(), [True, True])
        np.testing.assert_allclose(z, [212.1, 212.1], atol=1e-6)
        # (a road falling 0.5 m in 1 m out there, a bank's: left, where a wall's reading runs level from 1.5 m out)
        def bank(px, py):
            return smeared(px, py) + 0.5 * np.minimum(np.asarray(py, float) + 1.5, 0)
        args = (gm.stairs_edges(D, lidar), x, y, x, ty, bank(x, y), bank, bank)
        self.assertEqual((gm.off_the_smear(*args)[1].tolist(), gm.off_the_smear(*args, steep=False)[1].tolist()),
                         ([True, True], [False, False]))
        # (a flight standing over the ground beside it is no well: not read)
        self.assertEqual(len(gm.stairs_edges(D, lambda px, py: 424.2 - lidar(px, py))), 0)

    def test_a_sidewalks_edge_over_a_sunk_road_is_such_a_wall(self):
        # (a sidewalk north of y = 0 surveyed at 200.4 m, its kerb edge along a ramp falling east from 200.3 m: the
        # edge from where it stands 0.3 m over a kerb on the ramp, 20 m of 0.25 m pieces less the first 3 m; beside a
        # level road, none. The lidar reads the sidewalk inside, the road outside)
        D = {"areas": [{"c": "sidewalk", "l": 0, "k": [[1, 0, 0, 0]],
                        "r": [[0, 0, 200.4], [20, 0, 200.4], [20, 4, 200.4], [0, 4, 200.4]]}]}

        def lidar(inside, road):
            return lambda px, py: np.where(np.asarray(py, float) > 0, inside, road(px, py))
        ramp = lambda px, py: 200.3 - 0.1 * np.asarray(px, float)  # noqa: E731
        level = lambda z: (lambda px, py: np.full(len(px), z))  # noqa: E731
        e = gm.kerb_walls(D, ramp, lidar(200.4, ramp))
        self.assertEqual(e.shape, (68, 2, 2))
        self.assertAlmostEqual(float(e[:, :, 0].min()), 3.0)
        self.assertEqual(gm.kerb_walls(D, level(200.3), lidar(200.4, level(200.3))).shape, (0, 2, 2))
        # (the outline carries a parapet's top, 1.1 m over the walkway, the road a kerb under that: no wall; the
        # road 1.5 m over the walkway: a wall, by the lidar's level, #770)
        self.assertEqual(gm.kerb_walls(D, level(199.2), lidar(199.3, level(199.2))).shape, (0, 2, 2))
        self.assertEqual(gm.kerb_walls(D, level(200.8), lidar(199.3, level(200.8))).shape, (80, 2, 2))
        # (#800: the same with the lidar level across the edge, the road's surface 1.5 m over it on both sides, a
        # deck's: the step from the road to the lidar 1 m in is the wall's)
        self.assertEqual(gm.kerb_walls(D, level(200.8), level(199.3)).shape, (80, 2, 2))
        # (the road 0.8 m over the outline and the lidar inside 0.45 m over it, 0.35 m under the road: a slope, not
        # the wall the heights make; with the lidar at the outline's height, a wall)
        self.assertEqual(gm.kerb_walls(D, level(201.2), lidar(200.85, level(201.2))).shape, (0, 2, 2))
        self.assertEqual(gm.kerb_walls(D, level(201.2), lidar(200.4, level(201.2))).shape, (80, 2, 2))

    def test_in_a_corner_of_two_walls_the_surface_is_read_clear_of_both(self):
        # (walls along y = 0 and along x = 0, a pit at 258 m in their corner whose surface is smeared within 1.5 m of
        # either: a corner on the first wall 0.2 m from the second takes the surface 1.5 m from both)
        D = {"areas": [{"c": "wall", "l": 0, "r": [[0, 0, 261], [10, 0, 261], [10, 0.3, 261], [0, 0.3, 261]]},
                       {"c": "wall", "l": 0, "r": [[-0.3, -10, 261], [0, -10, 261], [0, 0.3, 261], [-0.3, 0.3, 261]]}]}

        def pit(px, py):
            px, py = np.asarray(px, float), np.asarray(py, float)
            return np.where((px > 0) & (py < 0), 258.0 + 3.0 * np.clip(1 - np.minimum(px, -py) / 1.5, 0, 1), 261.0)
        x, y = np.array([0.2]), np.array([0.0])
        z, held = gm.off_the_smear(gm.thin_walls(D), x, y, np.array([0.4]), np.array([-0.3]), pit(x, y), pit)
        self.assertTrue(held[0])
        self.assertAlmostEqual(float(z[0]), 258.0, places=6)

    def test_at_a_walls_end_the_point_out_is_not_through_the_wall(self):
        # (a road's corner at the wall's end, its triangle north of the wall: the short edge across the wall's end
        # points along the wall into the pit south of it; the corner takes the road's own side)
        D = {"areas": [{"c": "wall", "l": 0, "r": [[0, 0, 261], [10, 0, 261], [10, 0.3, 261], [0, 0.3, 261]]}]}

        def ground(px, py):
            return np.where(np.asarray(py, float) < 0.15, 258.0, 261.0)
        x, y = np.array([0.0]), np.array([0.3])
        z, held = gm.off_the_smear(gm.thin_walls(D), x, y, np.array([0.3]), np.array([0.6]), np.array([259.5]), ground)
        self.assertEqual((held.tolist(), z.tolist()), ([True], [261.0]))

    def test_a_ramp_runs_on_to_the_wall_at_its_own_grade(self):
        # (a ramp falling 15 % towards the wall's foot: the corner at the wall lies on the ramp's line, not level with
        # the surface 1.5 m out; a surface 40 % steeper there is another wall's smear: level)
        D = {"areas": [{"c": "wall", "l": 0, "r": [[0, 0, 260.4], [10, 0, 260.4], [10, 0.3, 260.4], [0, 0.3, 260.4]]}]}
        walls = gm.thin_walls(D)

        x, y, ty = np.full(2, 5.0), np.array([0.0, -1.0]), np.array([-0.2, -1.2])
        for grade, at_wall in ((0.15, 258.0), (0.4, 258.6)):
            ramp = lambda px, py, grade=grade: 258.0 - grade * np.asarray(py, float)  # noqa: E731
            z, held = gm.off_the_smear(walls, x, y, x, ty, np.full(2, 259.0), ramp)
            self.assertTrue(held.all())
            np.testing.assert_allclose(z, [at_wall, 258.0 + grade * (1.0 if grade < 0.2 else 1.5)], atol=1e-9)


class BesideAStrip(unittest.TestCase):
    """(#786) a sidewalk beside a paved strip that is a wall's face: read on its own side, snapped to the strip's line"""
    D = {"areas": [{"c": "paved", "l": 0, "r": [[0, 0, 194.8], [10, 0, 194.8], [10, 0.2, 197.4], [0, 0.2, 197.4]]},
                   {"c": "paved", "l": 0, "r": [[0, 20, 194.8], [10, 20, 194.8], [10, 26, 197.4], [0, 26, 197.4]]},
                   {"c": "wall", "l": 1, "r": [[0, 40, 194.8], [10, 40, 194.8], [10, 40.2, 197.4], [0, 40.2, 197.4]]}]}

    def test_a_walls_face_in_plan_is_a_wall_area(self):
        # (the strip 0.2 m across with its foot's line and its top's; not the yard 6 m across, nor a wall on a deck)
        self.assertEqual(gm.wall_areas(self.D), [0])
        self.assertEqual(gm.outline_edges(self.D, [0]).shape, (4, 2, 2))

    def test_a_sidewalks_corner_by_a_wall_reads_its_own_side(self):
        # a ramp at 194.8 m south of the strip and a platform at 197.4 m north of it; the surface's cells are 0.5 m, and
        # read between cells within half a metre of the strip it mixes the two. Corners on the strip's two lines and
        # 0.4 m off them take the surface 0.75 m out on their triangle's side; one 1 m off is left
        walls = gm.outline_edges(self.D, [0])

        def read(px, py):
            return 194.8 + 2.6 * np.clip((np.asarray(py, float) + 0.4) / 1.0, 0, 1)
        x = np.full(5, 5.0)
        y = np.array([0.2, 0.6, 0.0, -0.4, 1.2])
        ty = np.array([0.5, 0.9, -0.3, -0.6, 1.5])
        z, held = gm.own_side(walls, x, y, x, ty, read(x, y), read)
        np.testing.assert_allclose(z, [197.4, 197.4, 194.8, 194.8, 197.4], atol=1e-9)
        self.assertEqual(held.tolist(), [True, False, True, False, False])
        # (no surface out there: left)
        self.assertFalse(gm.own_side(walls, x, y, x, ty, read(x, y), lambda px, py: np.full(len(px), np.nan))[1].any())

    def test_a_streets_corner_at_a_decks_edge_reads_its_own_side(self):
        # (#1638, line 37's east end: a sidewalk at 239.7 m ends on the edge of the deck over a passage at 235.4 m, and the
        # surface between their cells is halfway. Each side's corner takes its own level; a slope of 10 % is left)
        edges = gm.deck_edges(shapely.box(0, 0, 10, 8))
        self.assertEqual(edges.shape, (4, 2, 2))
        self.assertEqual(gm.deck_edges(None).shape, (0, 2, 2))

        def read(px, py):
            return 235.4 + 4.3 * np.clip(0.5 - np.asarray(py, float), 0, 1)
        x, y, ty = np.full(3, 5.0), np.array([0.0, 0.0, -1.2]), np.array([-0.3, 0.3, -1.5])
        survey = np.array([239.7, 235.4, 239.7])
        z, held = gm.off_the_edge(edges, x, y, x, ty, read(x, y), read, lambda k: survey[k], read)
        np.testing.assert_allclose(z, [239.7, 235.4, 239.7], atol=1e-9)
        self.assertEqual(held.tolist(), [True, True, False])
        self.assertFalse(gm.off_the_edge(edges, x, y, x, ty, 0.1 * y, lambda px, py: 0.1 * np.asarray(py), lambda k: 0.0 * k, lambda px, py: 0.1 * np.asarray(py))[1].any())
        self.assertFalse(gm.off_the_edge(gm.deck_edges(None), x, y, x, ty, read(x, y), read, lambda k: survey[k], read)[1].any())
        # (Divadelní: the surface before the deck is wrong, the survey has the road at the passage's level; and no survey)
        low = np.full(3, 235.4)
        self.assertEqual(gm.off_the_edge(edges, x, y, x, ty, read(x, y), read, lambda k: low[k], read)[1].tolist(), [False, True, False])
        self.assertFalse(gm.off_the_edge(edges, x, y, x, ty, read(x, y), read, lambda k: np.full(len(k), np.nan), read)[1].any())
        # (the Modřany viaduct: the surface out there follows the tracks onto the deck, the lidar has the low road, and the
        # survey has the road 0.8 m under that surface)
        def lidar(px, py):
            return np.full(len(px), 235.4)
        ramp = np.array([238.9, 235.4, 238.9])
        self.assertEqual(gm.off_the_edge(edges, x, y, x, ty, read(x, y), read, lambda k: ramp[k], lidar)[1].tolist(), [False, True, False])
        # (the stairs: the lidar's well lies over the sidewalk too, and the survey has the sidewalk at the surface's height)
        z, held = gm.off_the_edge(edges, x, y, x, ty, read(x, y), read, lambda k: survey[k], lidar)
        np.testing.assert_allclose(z, [239.7, 235.4, 239.7], atol=1e-9)
        self.assertEqual(held.tolist(), [True, True, False])
        # (and a corner 4 m over the lidar, its own side 0.5 m over it: the lidar, as off_the_deck has it)
        z, held = gm.off_the_edge(edges, x[:1], y[:1], x[:1], ty[:1], np.array([239.4]), lambda px, py: np.full(len(px), 235.9),
                                  lambda k: np.full(len(k), 235.4), lambda px, py: np.full(len(px), 235.4))
        self.assertEqual((z.tolist(), held.tolist()), ([235.4], [True]))

    def test_a_street_beside_a_passage_stays_off_its_floor(self):
        # (#1638, beside Divadelní's passage, line 9 (-618, -600): the sidewalk of 193.3 m and the floor of 188 m, the street
        # surface running down to it over 4 m, the raster over 2 m)
        deck = shapely.box(0, 0, 10, 20)

        def fill(d, reach):
            return 193.3 - 5.3 * np.clip(1 - np.asarray(d, float) / reach, 0, 1)

        def lidar(px, py):
            return fill(np.asarray(px, float) - 10, 2.0)
        x = np.array([10.2, 11.0, 12.5, 13.5, 14.5, 9.0])
        y, tx = np.full(6, 10.0), np.array([10.6, 11.4, 12.9, 13.9, 14.9, 8.7])
        z = np.r_[fill(x[:5] - 10, 4.8), 188.0]
        street, low = np.array([193.3] * 5 + [188.0]), np.full(6, 188.0)   # (the last corner is the floor's, under the deck)
        got, up = gm.off_the_floor(deck, x, y, tx, y, z, street, lidar)
        np.testing.assert_allclose(got, np.r_[np.full(4, 193.3), z[4], 188.0], atol=1e-9)
        self.assertEqual(up.tolist(), [True, True, True, True, False, False])   # (4.5 m out: past FLOOR_REACH)
        # (the survey's outline has the deck's top and the lidar the low street all the way out, or the raster lies over a
        # road surveyed at the floor: the street stays)
        self.assertFalse(gm.off_the_floor(deck, x, y, tx, y, low, street, lambda px, py: np.full(len(px), 188.0))[1].any())
        self.assertFalse(gm.off_the_floor(deck, x, y, tx, y, low, low, lambda px, py: np.full(len(px), 193.3))[1].any())
        # (a wall's top out there is not the street's level: only what the raster has at the corner itself counts)
        wall = gm.off_the_floor(deck, x[:1], y[:1], tx[:1], y[:1], np.array([188.0]), np.array([192.0]),
                                lambda px, py: np.where(np.asarray(px) > 11, 198.0, 188.0))
        self.assertFalse(wall[1].any())
        # (nor its face, which passes the survey's height on the way up)
        face = gm.off_the_floor(deck, x[:1], y[:1], tx[:1], y[:1], np.array([188.0]), np.array([192.0]),
                                lambda px, py: 188.0 + 1.6 * np.maximum(np.asarray(px, float) - 10, 0))
        self.assertFalse(np.any(face[0] > 189))
        # (at a wall's foot the outline and the raster climb the wall together: the lane a step on keeps the road where it
        # is, out from the deck as well as into the triangle)
        for lane in (lambda px, py: np.where(np.asarray(px) > 11.5, 188.0, 193.3), lambda px, py: np.where(np.asarray(py) > 10.8, 188.0, 193.3)):
            foot = gm.off_the_floor(deck, x[1:2], y[1:2], tx[1:2], y[1:2] + 0.5, np.array([188.0]), np.array([191.0]), lane)
            self.assertFalse(foot[1].any())
        # (nor the far kerb of a low walk across the passage's mouth, its triangle back towards the deck but 2 m off it: the
        # outline and the raster have the street behind it, the walk is low)
        def mouth(px, py):
            return np.where(np.asarray(px) > 13.2, 193.3, 188.0)
        self.assertFalse(gm.off_the_floor(deck, x[3:4], y[3:4], tx[3:4] - 1.1, y[3:4], np.array([188.0]), np.array([193.3]), mouth)[1].any())
        # (only the look out from the deck sees this lane: the triangle runs along the edge)
        along = gm.off_the_floor(deck, x[1:2], y[1:2], x[1:2], y[1:2] + 3, np.array([188.0]), np.array([191.0]),
                                 lambda px, py: np.where(np.asarray(px) > 11.5, 188.0, 193.3))
        self.assertFalse(along[1].any())
        # (a wall square to the deck's edge: the triangle back towards the deck sees no lane, the one along it does, and the
        # corner they share stays for both, or the street would tear there; another street's corner there has its own say)
        def square(px, py):
            return np.where(np.abs(np.asarray(py) - 10) < 0.8, 193.0, 188.0)
        two = gm.off_the_floor(deck, np.full(3, 11.5), np.full(3, 10.0), np.array([11.5, 10.6, 10.6]), np.array([12.0, 10.4, 10.4]),
                               np.full(3, 188.0), np.array([191.0, 191.0, 192.0]), square)
        self.assertEqual(two[1].tolist(), [False, False, True])
        # (a road and its sidewalk a kerb apart are one street there)
        kerb = gm.off_the_floor(deck, np.full(2, 11.5), np.full(2, 10.0), np.array([11.5, 10.6]), np.array([12.0, 10.4]),
                                np.full(2, 188.0), np.array([191.0, 191.1]), square)
        self.assertFalse(kerb[1].any())
        # (three areas in a chain of kerbs, in any order, decide as one; a corner 2 m along the edge and one the survey does
        # not have are their own)
        own, y3 = np.array([191.25, 191.0, 191.5, 191.0, np.nan]), np.array([10.0, 10.0, 10.0, 12.0, 12.0])
        for turn in ([0, 1, 2, 3, 4], [2, 0, 1, 4, 3], [4, 3, 2, 1, 0]):
            tx3, ty3 = np.array([10.6, 11.5, 10.6, 10.6, 10.6]), np.array([10.4, 12.0, 10.4, 11.9, 11.9])
            three = gm.off_the_floor(deck, np.full(5, 11.5), y3[turn], tx3[turn], ty3[turn], np.full(5, 188.0), own[turn],
                                     lambda px, py: np.where((np.abs(np.asarray(py) - 10) < 0.8) | (np.asarray(py) > 11.7), 193.0, 188.0))
            self.assertEqual(three[1].tolist(), (np.array([False, False, False, True, False])[turn]).tolist())
        # (exactly a FLOOR_SAME of 0.3 m apart is together, whatever the floats make of it)
        for low in (191.0, 192.4, 193.1):
            pair = gm.off_the_floor(deck, np.full(2, 11.5), np.full(2, 10.0), np.array([11.5, 10.6]), np.array([12.0, 10.4]),
                                    np.full(2, 188.0), np.array([low, low + 0.3]), square)
            self.assertFalse(pair[1].any())
        # (a sidewalk already right does not keep its road down where the lidar falls a little on the way out)
        for own in ([193.3, 193.4], [193.3, 193.3]):
            right = gm.off_the_floor(deck, np.full(2, 11.5), np.full(2, 10.0), np.full(2, 12.0), np.array([10.4, 9.6]), np.array([188.0, 193.3]),
                                     np.array(own), lambda px, py: 193.3 - 0.01 * (np.asarray(px, float) - 11.5))
            np.testing.assert_allclose(right[0], [193.3, 193.3], atol=1e-9)
        # (the triangle across the deck's edge, its centre under the deck, takes the height of the corner outside with it)
        across = gm.off_the_floor(deck, np.full(2, 10.4), np.full(2, 10.0), np.array([11.0, 9.6]), np.full(2, 10.0), np.array([190.0, 188.0]),
                                  np.full(2, 193.3), lidar)
        self.assertEqual((across[0].tolist(), across[1].tolist()), ([193.3, 193.3], [True, True]))
        # (the raster 2.5 m out has the survey's level and a metre on has not: a face passing it, not the street)
        def step(px, py):
            return np.interp(px, [10.0, 10.9, 11.1, 12.3, 12.5, 13.5], [188.0, 188.0, 190.1, 190.1, 192.0, 193.0])
        self.assertFalse(gm.off_the_floor(deck, x[:1], y[:1], tx[:1], y[:1], np.array([188.0]), np.array([192.0]), step)[1].any())
        # (past those 2.5 m the raster at the corner itself is what counts: a gutter in the street)
        self.assertFalse(gm.off_the_floor(deck, np.array([13.9]), y[:1], np.array([14.9]), y[:1], np.array([188.0]), np.array([193.3]),
                                          lambda px, py: np.where(np.abs(np.asarray(px) - 13.9) < 0.2, 188.0, 193.3))[1].any())
        # (a corner in under the deck, its triangle outside; and where the raster has nothing a step on)
        self.assertFalse(gm.off_the_floor(deck, np.array([9.5]), y[:1], np.array([10.4]), y[:1], np.array([188.0]), np.array([193.3]),
                                          lambda px, py: np.full(len(px), 193.3))[1].any())
        self.assertFalse(gm.off_the_floor(deck, x[3:4], y[3:4], tx[3:4], y[3:4], np.array([188.0]), np.array([193.3]),
                                          lambda px, py: np.where(np.asarray(px) > 14, np.nan, 193.3))[1].any())
        # (under the deck nothing is raised, whatever the two have there)
        self.assertFalse(gm.off_the_floor(deck, x[5:], y[5:], tx[5:], y[5:], z[5:], np.array([193.3]), lambda px, py: np.full(len(px), 193.3))[1].any())
        # (never down, and nothing without a deck or a survey)
        self.assertFalse(gm.off_the_floor(deck, x, y, tx, y, np.full(6, 194.0), street, lidar)[1].any())
        self.assertFalse(gm.off_the_floor(None, x, y, tx, y, z, street, lidar)[1].any())
        self.assertFalse(gm.off_the_floor(deck, x, y, tx, y, z, np.full(6, np.nan), lidar)[1].any())

    def test_past_a_walls_corner_a_corner_reads_out_towards_itself(self):
        # (#812, as under Letná's wall, line 17 (-176.28, 582.61): past the strip's corner (10, 0) the surface is the
        # ramp's, 194.8 m; square to the strip's south edge, beside the strip, the platform's 197.4 m. A corner 0.5 m
        # past the vertex, nearly on the south edge's line: both edges at the vertex are as near, and the point out runs
        # from the vertex towards the corner)
        walls = gm.outline_edges(self.D, [0])

        def read(px, py):
            return np.where(np.asarray(px, float) < 10.2, 197.4, 194.8)
        z, held = gm.own_side(walls, np.array([10.5]), np.array([-0.05]), np.array([10.5]), np.array([-0.05]), np.array([194.8]), read)
        self.assertEqual((z.tolist(), held.tolist()), ([194.8], [False]))
        # (one beside the south edge, not past its end, still reads square to it)
        z, held = gm.own_side(walls, np.array([9.0]), np.array([-0.3]), np.array([9.0]), np.array([-0.3]), np.array([194.8]), read)
        self.assertEqual((z.tolist(), held.tolist()), ([197.4], [True]))

    def test_past_a_lines_open_end_a_corner_reads_square_to_it(self):
        # (#812, as in the gap between two pieces of a thin wall at yard-at-a-sidewalk, line 23 (-2382.0, 276.16): the
        # wall's line from (0, 0) to (10, 0) in 1 m edges, the corner's side south at 197.4 m, the line's way on past its
        # end the low side's 194.8 m. A corner 0.5 m past the end, nearly in the line's way, reads square from the end
        # on its triangle's side, not along the line)
        walls = np.array([[[k, 0.0], [k + 1.0, 0.0]] for k in range(10)])

        def read(px, py):
            return np.where(np.asarray(py, float) < -0.3, 197.4, 194.8)
        z, held = gm.own_side(walls, np.array([10.5]), np.array([-0.05]), np.array([10.5]), np.array([-0.2]), np.array([194.8]), read)
        self.assertEqual((z.tolist(), held.tolist()), ([197.4], [True]))

    def test_an_outline_turns_where_another_edge_goes_another_way(self):
        # (a ring's corners turn; a straight run's vertices, a line's open ends and an edge lying over another do not)
        ring = gm.outline_edges(self.D, [0])
        self.assertEqual([v.tolist() for v in gm.turning(ring[:, 0], ring[:, 1])], [[True] * 4, [True] * 4])
        line = np.array([[[0.0, 0.0], [1.0, 0.0]], [[1.0, 0.0], [2.0, 0.01]], [[2.0, 0.01], [2.0, 1.0]], [[0.0, 0.0], [1.0, 0.0]]])
        ta, tb = gm.turning(line[:, 0], line[:, 1])
        self.assertEqual((ta.tolist(), tb.tolist()), ([False, False, True, False], [False, True, False, False]))

    def test_a_corner_on_the_outline_reads_square_to_it(self):
        # (#812, as at modranska-skola-ramp, line 17 (-2482, -8420): a corner on the vertex where the strip's south
        # edge bends by 0.6 degrees, its triangle along the wall. Towards the triangle's centre the point out lay 0.09 m
        # off the outline, where the surface mixes the two sides' cells (195.6 m), and the sidewalk at the wall's foot
        # stood in teeth; square to the edge it is the ramp's 194.8 m)
        D = {"areas": [{"c": "paved", "l": 0, "r": [[0, 0, 194.8], [5, 0, 194.8], [10, 0.05, 194.8], [10, 0.25, 197.4],
                                                    [0, 0.2, 197.4]]}]}

        def read(px, py):
            return 194.8 + 2.6 * np.clip((np.asarray(py, float) + 0.4) / 1.0, 0, 1)
        z, held = gm.own_side(gm.outline_edges(D, [0]), np.array([5.0]), np.array([0.0]), np.array([5.4]), np.array([-0.05]),
                              np.array([195.4]), read)
        np.testing.assert_allclose(z, [194.8], atol=1e-9)
        self.assertEqual(held.tolist(), [True])

    def test_a_street_corner_on_the_strips_line_takes_its_height(self):
        # (as on a wall area: on the top's line 0.05 m under it, and on the foot's line 0.2 m over it, the line's height;
        # 0.25 m under the top's line the top stands as a low wall)
        x = np.full(3, 5.0)
        y = np.array([0.2, 0.0, 0.2])
        z = gm.snap_to_walls(self.D, x, y, np.array([197.35, 195.0, 197.15]), np.ones(3, bool))
        np.testing.assert_allclose(z, [197.4, 194.8, 197.15], atol=1e-9)


class AtATurn(unittest.TestCase):
    def test_a_corner_past_two_pieces_at_a_turn_takes_the_piece_before(self):
        # (#812, the stairwell's turn by street-over-an-underpass, line 17 (-1446.58, -9111.23): a strip's outline runs
        # west to the turn and north from it, the stairwell inside (its floor's side `out`). wall_lines ends the piece
        # before on the point beside the turn (211.56 m) and starts the piece after on the turn's own reading, taken along
        # the wall before it (216.76 m for the floor's 210.50). A corner 0.77 m past both, as near each, takes the
        # piece before, whose line runs farther from its triangle)
        n = 6
        before = {"p": np.column_stack([np.arange(n - 1, -1, -1, dtype=float), np.zeros(n)]), "zl": np.full(n, 215.3),
                  "zr": np.full(n, 211.56), "gl": np.zeros(n), "gr": np.zeros(n), "out": "r"}
        after = {"p": np.column_stack([np.zeros(n), np.arange(n, dtype=float)]), "zl": np.full(n, 215.3),
                 "zr": np.r_[216.76, np.full(n - 1, 210.5)], "gl": np.zeros(n), "gr": np.zeros(n), "out": "r"}
        for walls in ([before, after], [after, before]):
            z, held = gm.hold_at_walls(np.array([-0.31]), np.array([-0.70]), np.array([-0.42]), np.array([-0.82]),
                                       np.array([215.3]), np.array([True]), walls)
            self.assertEqual(held.tolist(), [True])
            np.testing.assert_allclose(z, [211.56], atol=1e-9)


class APairsEnd(unittest.TestCase):
    def test_the_strip_between_two_wall_lines_holds_nothing_past_their_end(self):
        # (#770: a wall's foot line along x = 0 from y = 0 north, its right side the strip to the top line at 271.18 m,
        # its left the ground at 272.5 m. A corner on the strip's side beside the line takes the strip's level; 0.4 m
        # past the end, within reach of the stretch's second segment, it is left; 1 m past it is out of reach)
        n = 6
        foot = {"p": np.column_stack([np.zeros(n), np.arange(n, dtype=float)]), "zl": np.full(n, 272.5), "zr": np.full(n, 271.18),
                "gl": np.zeros(n), "gr": np.zeros(n), "sr": np.ones(n, bool)}
        cx = np.array([0.3, 0.3, 0.3])
        cy = np.array([2.0, -0.4, -1.0])
        z, held = gm.hold_at_walls(cx, cy, cx, cy - 0.1, np.full(3, 272.6), np.ones(3, bool), [foot])
        self.assertEqual((held.tolist(), np.round(z, 2).tolist()), ([True, False, False], [271.18, 272.6, 272.6]))
        # (a side read from the raster holds on there, as before)
        plain = {k: v for k, v in foot.items() if k != "sr"}
        z0, _ = gm.hold_at_walls(cx, cy, cx, cy - 0.1, np.full(3, 272.6), np.ones(3, bool), [plain])
        self.assertEqual(np.round(z0, 2).tolist(), [271.18, 271.18, 272.6])
        # (the same line cut in two at y = 3: at the joint the strip runs on, and the corners beside it are held)
        a = {k: v[:4] for k, v in foot.items()}
        b = {k: v[3:] for k, v in foot.items()}
        z, held = gm.hold_at_walls(np.array([0.3, 0.3]), np.array([2.9, 3.1]), np.array([0.4, 0.4]), np.array([3.1, 2.9]),
                                   np.full(2, 272.6), np.ones(2, bool), [a, b])
        self.assertEqual(np.round(z, 2).tolist(), [271.18, 271.18])


class UnderADeck(unittest.TestCase):
    def test_a_street_corner_at_the_decks_level_under_a_span_lies_on_the_lidar(self):
        # (#761: the road under the Modřany viaduct; the ramp's own strip, 0.3 m off the lidar, keeps the street surface)
        z, low = gm.off_the_deck([205.3, 204.7, 198.3, np.nan], [197.6, 204.4, 198.2, 197.0])
        self.assertEqual(low.tolist(), [True, False, False, False])
        self.assertEqual(z[:3].tolist(), [197.6, 204.7, 198.3])
        self.assertTrue(np.isnan(z[3]))

    def test_inside_a_decks_edge_the_survey_says_which_level_a_corner_has(self):
        # (#1638: U Kina's road under Modřany's road bridge, 193.0 m between the levels, 191.8 m in the survey and the
        # lidar; a ramp the survey has at 193.0 m, one it does not know, and one 0.4 m over the lidar stay)
        survey = np.array([191.8, 193.0, np.nan, 191.8])
        z, low = gm.off_the_deck([193.0, 193.0, 193.0, 192.2], [191.8] * 4, lambda k: survey[k])
        self.assertEqual(low.tolist(), [True, False, False, False])
        self.assertEqual(z.tolist(), [191.8, 193.0, 193.0, 192.2])

    def test_a_street_under_a_decks_edge_does_not_take_the_decks_top(self):
        # (#1638, Modřany (-2495.6, -9064.9): the strip under the bridge's edge has one corner on the bridge's top, where
        # the road going on from it has 191.7 m. The strip takes the road's; the lidar at the top's level, nothing)
        D = {"areas": [{"c": "road", "l": 0, "r": [[8, 0, 191.8], [10, 0, 196.6], [10, 6, 191.7], [8, 6, 192.0]]},
                       {"c": "road", "l": 0, "r": [[10, 0, 191.7], [40, 0, 192.0], [40, 6, 192.0], [10, 6, 191.7]]},
                       {"c": "road", "l": 1, "r": [[0, 0, 196.7], [10, 0, 196.6], [10, 6, 196.6], [0, 6, 196.7]]}]}
        deck = shapely.box(0, 0, 10, 6)
        tops = gm.off_the_tops(D, [0, 1, 2], deck, lambda x, y: np.full(len(x), 191.7))
        self.assertEqual({a: [q[2] for q in A["r"]] for a, A in tops.items()}, {0: [191.8, 191.7, 191.7, 192.0]})
        self.assertEqual(D["areas"][0]["r"][1][2], 196.6)
        self.assertEqual(gm.off_the_tops(D, [0, 1, 2], deck, lambda x, y: np.full(len(x), 196.0)), {})
        self.assertEqual(gm.off_the_tops(D, [0, 1, 2], None, None), {})

    def test_a_deck_that_is_not_ours_is_any_survey_area_over_level_0_but_a_roof(self):
        # (#824: Slánská's road bridge, line 9 (-8253, -1375), the survey's deck and road at level 1; a shelter's roof
        # over a sidewalk is none, nor a level-0 area)
        def sq(c, x0, l):
            return {"c": c, "l": l, "r": [[x0, 0, 1.0], [x0 + 10, 0, 1.0], [x0 + 10, 10, 1.0], [x0, 10, 1.0]]}
        D = {"areas": [sq("deck", 0, 1), sq("road", 20, 2), sq("roof", 40, 1), sq("road", 60, 0)]}
        x, y = np.array([5.0, 25.0, 45.0, 65.0, 15.0, 11.0]), np.full(6, 5.0)
        got = gm.under_decks(D, shapely.box(-10, -10, 80, 20), x, y)
        # (and under a deck's edge, DECK_EDGE: the Slánská deck's south-west corner, 0.5 m outside its outline)
        self.assertEqual(got.tolist(), [True, True, False, False, False, True])
        self.assertFalse(gm.under_decks(D, shapely.box(30, -10, 80, 20), x[2:], y[2:]).any())
        # (and round a level-1 street; but a point on a stairs' outline there is under no edge: the rim of the stairs'
        # well beside a cover over a passage, line 37 (9264.8, 957.8), #653. Under the street it is under it)
        px, py = np.array([19.0, 31.0]), np.full(2, 5.0)
        self.assertEqual(gm.under_decks(D, shapely.box(-10, -10, 80, 20), px, py).tolist(), [True, True])
        D["areas"].append({"c": "stairs", "l": 0, "r": [[31, 2, 1.0], [34, 2, 1.0], [34, 8, 1.0], [31, 8, 1.0]]})
        self.assertEqual(gm.under_decks(D, shapely.box(-10, -10, 80, 20), px, py).tolist(), [True, False])
        D["areas"][-1]["r"] = [[29, 2, 1.0], [34, 2, 1.0], [34, 8, 1.0], [29, 8, 1.0]]
        self.assertTrue(gm.under_decks(D, shapely.box(-10, -10, 80, 20), np.array([29.0]), np.array([5.0])).all())

    def test_a_street_that_comes_to_a_deck_at_its_height_stays_up(self):
        # (#733: Pod Jezerkou's bridge over a brook, the deck north of y = 0 at 206 m; the raster falls into the brook
        # within 1 m of it, the street south of it at 206. A corner of the street's triangle stays, one of the bank's
        # triangle under the deck does not)
        deck = shapely.box(-20, 0, 20, 12)
        brook = lambda x, y: np.where(np.asarray(y) > -1.0, 202.5, 205.9)  # noqa: E731
        x, y = np.array([0.0, 5.0, 0.0]), np.array([0.0, -0.5, 0.0])
        got = gm.lands(deck, x, y, np.array([1.0, 5.0, 1.0]), np.array([-4.0, -6.0, 3.0]), np.full(3, 206.0), brook)
        self.assertEqual(got.tolist(), [True, True, False])
        # (a street passing under the deck, its surface at the deck's level by its edge, Slánská's: the raster out there
        # is the low street's; and no deck, no end)
        low = gm.lands(deck, x, y, np.array([1.0, 5.0, 1.0]), np.array([-4.0, -6.0, -3.0]), np.full(3, 206.0),
                       lambda x, y: np.full(len(x), 202.0))
        self.assertFalse(low.any())
        self.assertFalse(gm.lands(None, x, y, x, y, np.full(3, 206.0), brook).any())

    def test_a_street_whose_outline_runs_on_under_the_deck_stays_up(self):
        # (#1638: Modřanská over the passage by Generála Šišky, the deck y 0-12 at 197.5 m, the passage under it y 2-10
        # on 194.2; the road from the south ends at the passage's wall, y = 2. The raster's slot is 0.5 m wider than
        # the deck. The passage's own walk runs on out of both of the deck's ends, x = -20 and 20, at its low level)
        def area(c, x0, y0, x1, y1):
            return {"c": c, "l": 0, "r": [[x0, y0, 0.0], [x1, y0, 0.0], [x1, y1, 0.0], [x0, y1, 0.0]]}
        D = {"areas": [area("road", -20, -30, 20, 2), area("sidewalk", -40, 2, 40, 10)]}
        # (the fifth: by the deck's end, whose open mouth is nearer than the road's side)
        deck = shapely.box(-20, 0, 20, 12)
        def lidar(x, y):  # noqa: E306
            x, y = np.asarray(x, float), np.asarray(y, float)
            return np.where((y > -0.5) & (y < 12.5) | (np.abs(x) > 20), 194.2, 197.4)
        x, y = np.array([0.0, 0.0, -19.0, 0.0, 19.0, 0.0]), np.array([2.0, 2.0, 5.0, 6.0, 2.0, -1.0])
        survey = np.array([197.5, 194.2, 194.2, 194.2, 197.5, 197.5])
        got = gm.lands_inside(D, deck, x, y, [0, 1, 1, 1, 0, 0], np.full(6, 197.5), lidar, lambda k: survey[k])
        # (the road's corner at the wall; the walk's there, by its end and in its middle not; off the deck: lands)
        self.assertEqual(got.tolist(), [True, False, False, False, True, False])
        self.assertFalse(gm.lands_inside(D, None, x, y, [0, 1, 1, 1, 0, 0], np.full(6, 197.5), lidar, lambda k: survey[k]).any())
        # (the road by Hlavní nádraží and the one under Libeňský most: the embankment beside the deck is at the deck's level
        # and the street surface follows it, but the survey has this road on the passage's floor. Without its word: as before)
        self.assertFalse(gm.lands_inside(D, deck, x, y, [0, 1, 1, 1, 0, 0], np.full(6, 197.5), lidar, lambda k: np.full(len(k), 194.4)).any())
        self.assertEqual(gm.lands_inside(D, deck, x, y, [0, 1, 1, 1, 0, 0], np.full(6, 197.5), lidar, lambda k: np.full(len(k), np.nan)).tolist(), got.tolist())

    def test_the_lowest_surveyed_point_round_a_corner(self):
        # (#1638, area 185 by Hlavní nádraží: the foot of the embankment's face at 197.8 m and its top at 203.3 m, 12 m
        # apart, and 200.5 m between them that nobody surveyed; a street with no foot there)
        D = {"areas": [{"c": "road", "l": 0, "r": [[0, 0, 197.8], [12, 0, 203.3], [12, 10, 203.3], [0, 10, 197.8]]},
                       {"c": "road", "l": 0, "r": [[20, 0, 197.4], [40, 0, 197.6], [40, 10, 197.6], [20, 10, 197.4]]}]}
        s = gm.SurveySurface(D, [0, 1])
        x, y = np.array([6.0, 12.0, 99.0]), np.array([5.0, 4.0, 5.0])
        self.assertGreater(s.at(0, x[:1], y[:1])[0], 200)
        np.testing.assert_allclose(s.low(0, x, y), [197.8, 197.8, np.nan])
        np.testing.assert_allclose(s.low(1, np.array([30.0, 6.0]), np.array([5.0, 5.0])), [197.4, np.nan])
        # (both through lands_inside, corners on the decks' edges y = 10 over a lidar of the low street under them: the
        # first comes down, though the height between its points would keep it, the second stays. Its build: groundPlaces
        # hlavni-nadrazi-under-the-magistrala and generala-sisky-underpass)
        deck, cx, cy = shapely.union_all([shapely.box(0, 8.5, 12, 20), shapely.box(20, 8.5, 40, 20)]), np.array([6.0, 30.0]), np.array([9.0, 9.0])
        lidar = lambda x, y: np.where(np.asarray(y) > 8.2, np.where(np.asarray(x) < 15, 197.6, 194.2), np.where(np.asarray(x) < 15, 201.0, 197.4))  # noqa: E731
        z, own = np.array([201.0, 197.5]), np.array([0, 1])
        by = lambda f: lambda k: np.concatenate([f(int(own[i]), cx[[i]], cy[[i]]) for i in k])  # noqa: E731
        self.assertEqual(gm.lands_inside(D, deck, cx, cy, own, z, lidar, by(s.at)).tolist(), [True, True])
        self.assertEqual(gm.lands_inside(D, deck, cx, cy, own, z, lidar, by(s.low)).tolist(), [False, True])

    def test_a_square_on_the_lidar_comes_up_to_the_deck(self):
        # (#733: the square by Divadlo pod Palmovkou, the raster's cells at the deck's edge half the brook's)
        D = {"areas": [{"c": "paved", "l": 1, "r": [[-20, 0, 186.8], [20, 0, 186.8], [20, 12, 186.8], [-20, 12, 186.8]]}]}
        deck = gm.deck_area(D, shapely.box(-30, -30, 30, 30))
        raster = lambda x, y: np.where(np.asarray(y) > -1.0, 184.7, 186.7)  # noqa: E731
        x, y = np.array([0.0, 0.0, 5.0]), np.array([0.0, 0.0, -9.0])
        tx, ty = np.array([1.0, 1.0, 6.0]), np.array([-2.0, 3.0, -10.0])
        z, up = gm.yard_at_deck(D, deck, x, y, tx, ty, np.array([184.7, 184.7, 186.7]), raster)
        self.assertEqual((z.tolist(), up.tolist()), ([186.7, 184.7, 186.7], [True, False, False]))
        # (a yard under the deck's level stays on the raster, a step down from the deck)
        z, up = gm.yard_at_deck(D, deck, x, y, tx, ty, np.full(3, 183.0), lambda x, y: np.full(len(x), 185.6))
        self.assertFalse(up.any())

    def test_the_trams_area_under_a_cover_lies_at_the_rails(self):
        # (#788: in a tunnel of the route, off the rock: a corner of the tram's area 4 m over the rails beside it at
        # the rails' level; one at the rails, and one outside the tunnel, left)
        L = {"path": [[0.0, 0.0], [100.0, 0.0]], "heights": {"step": 1.0, "path": [197.4] * 101}, "tunnels": [[40.0, 60.0]]}
        inside, rail = gm.in_the_rock(L, [tuple(v) for v in L["tunnels"]], np.array([50.0, 50.0, 20.0]), np.array([2.0, -3.0, 2.0]))
        self.assertEqual(inside.tolist(), [True, True, False])
        z, floor = gm.off_the_hill([201.4, 197.5, 204.0], np.where(inside, rail, np.nan))
        self.assertEqual((z.tolist(), floor.tolist()), ([197.4, 197.5, 204.0], [True, False, False]))


class TwoSided(unittest.TestCase):
    """#765: the wall under Letná, line 17 area 4166: a paved strip 0.44 m across, its foot's line along the road and
    its top's behind it, joining gradually at the ends."""

    @staticmethod
    def strip(top, n=16, step=2.0, width=0.44):
        foot = [[i * step, 0.0, 191.2] for i in range(n + 1)]
        back = [[i * step, width, 191.2 + top * min(1.0, i / 3, (n - i) / 3)] for i in range(n, -1, -1)]
        return {"c": "paved", "r": foot + back}

    def test_a_strip_with_its_foot_one_side_and_its_top_the_other_is_a_wall(self):
        a = self.strip(3.0)
        self.assertFalse(gm.climbs(a))
        self.assertTrue(gm.two_sided(a))
        self.assertTrue(gm.wall_like(a))

    def test_a_level_strip_and_a_low_edging_are_not(self):
        self.assertFalse(gm.two_sided(self.strip(0.0)))
        self.assertFalse(gm.wall_like(self.strip(0.4)))  # (under WALL_FACE)

    def test_a_strip_on_the_lidar_and_a_wide_area_are_not_walls(self):
        self.assertFalse(gm.wall_like(dict(self.strip(3.0), g=1)))
        self.assertFalse(gm.wall_like(self.strip(3.0, width=4.0)))


class Abutments(unittest.TestCase):
    """#763: the Modřany viaduct's abutment, line 17 (-2393, -9247): the bed's end 1.3 m over the face, the wing
    walls' lines turning at its corners and running on at the street's level."""

    outline = shapely.box(0, -3, 50, 3)  # (the bed on the ramp, its end at x = 0; the deck runs on to -x)
    tracks = [np.array([[60.0, 0.0], [-10.0, 0.0]])]

    @staticmethod
    def bed_at(x, y):
        return np.full(np.shape(x), 106.5)

    @staticmethod
    def lidar(x, y):  # (the street at 100 m, the ramp's top at 106 m, the face at x = 1.3 smeared over 1 m)
        return 100.0 + 6.0 * np.clip(np.asarray(x, float) - 0.8, 0, 1)

    wings = [np.array([[20, -4, 103.0], [1.3, -4, 103.0], [1.3, -4.5, 100.2], [-10, -4.5, 100.1]]),
             np.array([[20, 4, 103.0], [1.4, 4, 103.0]])]

    def ends(self, lines):
        self.assertEqual(len(lines), 1)
        return sorted(np.round(lines[0][:, :2], 2).tolist())

    def test_the_face_is_where_the_lidar_steps_under_the_beds_end_between_the_wing_walls_corners(self):
        got = gm.abutments(self.tracks, self.outline, self.bed_at, self.lidar, self.wings)
        self.assertEqual(self.ends(got), [[1.3, -4.0], [1.4, 4.0]])  # (not the low wall's points along the street)

    def test_without_wing_walls_it_runs_to_the_beds_edges(self):
        got = gm.abutments(self.tracks, self.outline, self.bed_at, self.lidar, [])
        self.assertEqual(self.ends(got), [[1.3, -3.0], [1.3, 3.0]])

    def test_over_a_slope_with_no_step_the_face_is_the_beds_end(self):
        # (an embankment's cone under the deck's end: Krejcárek, line 37 (3954, 380))
        got = gm.abutments(self.tracks, self.outline, self.bed_at, lambda x, y: 103.0 + 0.6 * np.clip(np.asarray(x, float), -9, 5), [])
        self.assertEqual(self.ends(got), [[0.0, -3.0], [0.0, 3.0]])

    def test_off_the_lines_bridges_a_beds_end_is_no_abutment(self):
        # (line 17 s 3088: the beds stop over an underpass the line has no span for)
        args = (self.tracks, self.outline, self.bed_at, self.lidar, self.wings)
        self.assertEqual(len(gm.abutments(*args, decks=shapely.box(-20, -12, 5, 12))), 1)
        self.assertEqual(gm.abutments(*args, decks=shapely.box(100, 100, 120, 120)), [])

    def test_a_bed_that_ends_on_the_ground_is_no_abutment(self):
        self.assertEqual(gm.abutments(self.tracks, self.outline, self.bed_at, lambda x, y: np.full(np.shape(x), 106.0), []), [])


class WallsMeeting(unittest.TestCase):
    """#763: two stretches meeting at a corner (a wing wall and the abutment's line): the ramp's top north-east of
    it at 106 m, the street round it at 100 m."""

    @staticmethod
    def stretch(p, zl, zr):
        n = len(p)
        return {"p": np.array(p, float), "zl": np.full(n, zl), "gl": np.zeros(n), "zr": np.full(n, zr), "gr": np.zeros(n)}

    def hold(self, walls, corners):
        c = np.array(corners, float)  # (rows of the corner's x, y and its triangle's centre's x, y)
        z, held = gm.hold_at_walls(c[:, 0], c[:, 1], c[:, 2], c[:, 3], np.full(len(c), 103.0), np.ones(len(c), bool), walls)
        return z.tolist(), held.tolist()

    def setUp(self):
        self.wing = self.stretch([[10, 0], [5, 0], [0, 0]], 100.0, 106.0)  # (westwards: the street to its left, south)
        self.face = self.stretch([[0, 0], [0, 5], [0, 10]], 100.0, 106.0)  # (northwards: the street to its left, west)

    def test_the_corner_outside_two_meeting_walls_is_the_streets(self):
        z, held = self.hold([self.wing, self.face], [
            [-0.5, -0.5, -0.6, -0.3],  # (past both walls' ends)
            [-1.0, 0.2, -0.8, 0.1],    # (past the wing's end, north of its line run on: west of the face)
            [0.0, 0.0, -0.3, 0.5],     # (the meeting point itself, in a triangle west of the face)
            [0.0, 0.0, 0.5, 0.5],      # (and in one on the ramp)
            [0.0, 0.0, 0.4, -0.4],     # (and in one south of the wing)
        ])
        self.assertEqual(z, [100.0, 100.0, 100.0, 106.0, 100.0])
        self.assertTrue(all(held))

    def test_beside_a_strips_outline_every_corner_is_outside_the_strip(self):
        # (#771: the end of the wing wall by the Vyšehrad tunnel's north mouth, line 17 (-727.35, -2547.76): the strip's
        # north edge running west, the strip to its left, and its end's edge running south. The sidewalk's corner 1 m
        # past the end, in a triangle whose centre lies left of the north edge's line run on, took the strip's level)
        north = dict(self.stretch([[10, 0], [5, 0], [0, 0]], 106.0, 100.0), out="r")
        end = dict(self.stretch([[0, 0], [0.3, -0.6], [0.6, -1.2]], 106.0, 100.0), out="r")
        z, held = self.hold([north, end], [[-1.0, -0.1, -0.7, -2.2], [5.0, 0.5, 5.0, 0.8], [5.0, -0.8, 5.0, -1.1]])
        self.assertEqual(z, [100.0, 100.0, 106.0])  # (the last behind the strip: at its level, as at a wall line)
        plain = [self.stretch([[10, 0], [5, 0], [0, 0]], 106.0, 100.0)]
        self.assertEqual(self.hold(plain, [[5.0, 0.0, 5.0, -0.2]])[0], [106.0])  # (a wall line: by the triangle's side)
        # (a street's corner keeps its own surface beside a strip, #770; a wall line holds it)
        c = np.array([[5.0, 0.5, 5.0, 0.8], [5.0, 0.6, 5.0, 0.9]])
        args = (c[:, 0], c[:, 1], c[:, 2], c[:, 3], np.full(2, 103.0), np.ones(2, bool))
        self.assertEqual(gm.hold_at_walls(*args, [north], None, np.array([True, False]))[0].tolist(), [103.0, 100.0])
        self.assertEqual(gm.hold_at_walls(*args, plain, None, np.array([True, False]))[0].tolist(), [100.0, 100.0])

    def test_a_line_across_a_structure_leaves_the_decks_own_surface(self):
        face = dict(self.face, across=True)
        c = np.array([[-0.5, 5.0, -0.6, 5.0], [-0.5, 6.0, -0.6, 6.0]])
        z, held = gm.hold_at_walls(c[:, 0], c[:, 1], c[:, 2], c[:, 3], np.full(2, 106.3), np.ones(2, bool), [face], np.array([True, False]))
        self.assertEqual(z.tolist(), [106.3, 100.0])  # (the deck's own corner stays; the street's under it is held)
        self.assertEqual(held.tolist(), [False, True])

    def test_a_corner_past_a_walls_free_end_is_left(self):
        z, held = self.hold([self.wing], [[-0.5, 0.2, -0.6, 0.3], [2.0, 0.5, 2.0, 0.3]])
        self.assertEqual(z, [103.0, 106.0])
        self.assertEqual(held, [False, True])


class Lidar(unittest.TestCase):
    def test_the_city_mesh_under_the_survey_answers_on_its_triangles_planes_only(self):
        # (a lawn on the lidar ground takes the city mesh's height: its triangles under the classes above, "under")
        x, y, z = np.array([0., 10, 10, 0]), np.array([0., 0, 10, 10]), np.array([100., 110, 120, 110])  # z = 100 + x + y
        T = np.array([[0, 1, 2], [0, 2, 3]])
        got = gm.city_at({"x": x, "y": y, "z": z, "T": T, "under": np.array([0, 1])}, np.array([5., 2, 20]), np.array([2., 5, 20]))
        self.assertAlmostEqual(got[0], 107)
        self.assertAlmostEqual(got[1], 107)
        self.assertTrue(np.isnan(got[2]))  # (off the mesh)
        got = gm.city_at({"x": x, "y": y, "z": z, "T": T, "under": np.array([0])}, np.array([2.]), np.array([5.]))
        self.assertTrue(np.isnan(got[0]))  # (a triangle no class lies over is not asked)


class MeetRaised(unittest.TestCase):
    """A yard x 0-10 at 100 m; a sidewalk at x < 0 sharing its corners at x 0; a road at x > 10 sharing those at x 10."""
    def corners(self, side):
        # (sc, x, y, zs; sa: the areas, for the test of two yards)
        ys = np.arange(0, 11, 1.0)
        x = np.concatenate([np.zeros(11), np.full(11, 10.0), np.full(11, 1.0), np.full(11, 2.0), np.full(11, 5.0),
                            np.zeros(11), np.full(11, 10.0)])
        y = np.tile(ys, 7)
        sc = np.array(["paved"] * 55 + ["sidewalk"] * 11 + ["road"] * 11)
        sa = np.array([0] * 55 + [1] * 11 + [2] * 11)
        zs = np.concatenate([np.full(55, 100.0), np.full(11, 100.0 + side), np.full(11, 99.9)])
        return sc, sa, x, y, zs

    def test_the_yard_meets_the_sidewalk_and_fades_inward(self):
        sc, sa, x, y, zs = self.corners(0.2)
        z, s = gm.meet_raised(sc, x, y, zs)
        np.testing.assert_allclose(z[:11], 100.2)  # (on the edge: the sidewalk's)
        self.assertTrue(np.all(z[22:33] < 100.2) and np.all(z[22:33] > 100.0))  # (1 m in: part of it)
        np.testing.assert_allclose(z[44:55], 100.0)  # (5 m in: none)
        np.testing.assert_allclose(z[11:22], 100.0)  # (at the road: pinned)
        np.testing.assert_allclose(z[55:], zs[55:])  # (the others left)

    def test_a_larger_step_stands(self):
        sc, sa, x, y, zs = self.corners(0.5)
        z, s = gm.meet_raised(sc, x, y, zs)
        np.testing.assert_allclose(z, zs)

    def test_two_yards_on_a_shared_edge_shift_alike(self):
        # (the corners 1 m in shared by a second yard: each of the two corners at a place shifts alike)
        sc, sa, x, y, zs = self.corners(0.2)
        z, _ = gm.meet_raised(np.concatenate([sc, sc[22:33]]), np.concatenate([x, x[22:33]]), np.concatenate([y, y[22:33]]),
                              np.concatenate([zs, zs[22:33]]))
        np.testing.assert_allclose(z[-11:], z[22:33])

    def test_the_shift_is_the_same_whatever_else_the_box_holds(self):
        # (each edge corner a point of 9 faces, 1 mm apart, as at lattice-cell, line 23 (-787.3, 559.0): weighed per corner,
        # the 8 nearest were copies of one point, which by the KD tree's order; here the corners shuffled and a second
        # yard 100 m off, meeting its own sidewalk, put in the box, #812)
        sc, sa, x, y, zs = self.corners(0.2)
        rep = np.r_[np.repeat(np.arange(11), 9), np.arange(11, len(x))]
        sc, x, y = sc[rep], x[rep], y[rep]
        zs = zs[rep] + np.r_[np.tile(np.linspace(-5e-4, 5e-4, 9), 11), np.zeros(len(rep) - 99)]
        z0, _ = gm.meet_raised(sc, x, y, zs)
        rng = np.random.default_rng(812)
        o = rng.permutation(len(x))
        far = 100.0 + rng.uniform(0, 40, 300)
        sc2 = np.r_[sc[o], np.where(np.arange(300) < 150, "paved", "sidewalk")]
        x2 = np.r_[x[o], far]
        y2 = np.r_[y[o], np.r_[np.arange(150) * 0.2, np.arange(150) * 0.2]]
        x2[-150:] = x2[-300:-150]  # (the far sidewalk's corners on the far yard's)
        zs2 = np.r_[zs[o], np.full(150, 100.0), np.full(150, 100.1)]
        z1, _ = gm.meet_raised(sc2, x2, y2, zs2)
        np.testing.assert_array_equal(z1[:len(x)][np.argsort(o)], z0)
        np.testing.assert_allclose(z0[:99], zs[:99] + 0.2, atol=1e-9)  # (on the edge: each corner its point's step)

    def test_the_fade_reads_an_edge_points_grid_point_whichever_copy_comes_first(self):
        # (a point's copies a fraction of a mm apart in one mm: its distances were the first copy's, by the order the
        # corners came in, #865)
        sc, sa, x, y, zs = self.corners(0.2)
        rep = np.r_[np.arange(11), np.arange(11), np.arange(11, len(x))]
        sc, x, y, zs = sc[rep], x[rep].copy(), y[rep], zs[rep]
        x[11:22] += 0.0003
        z0, _ = gm.meet_raised(sc, x, y, zs)
        o = np.r_[np.arange(11, 22), np.arange(11), np.arange(22, len(x))]  # (the copies first)
        z1, _ = gm.meet_raised(sc[o], x[o], y[o], zs[o])
        np.testing.assert_allclose(z1[np.argsort(o)], z0, rtol=0, atol=1e-12)
        self.assertTrue(np.all(z0[33:44] < 100.2) and np.all(z0[33:44] > 100.0))  # (1 m in: part of the step)


class Picks(unittest.TestCase):
    def test_a_points_copies_are_its_grid_point_whatever_their_order(self):
        x, y = np.array([5.0001, 5.0004, 7.0, 4.9998]), np.array([1.0, 1.0003, -2.0, 0.9999])
        a, b = gm.mm_points(x, y), gm.mm_points(x[::-1], y[::-1])
        np.testing.assert_array_equal(a[0], [5.0, 7.0])
        np.testing.assert_array_equal(a[1], [1.0, -2.0])
        self.assertEqual(a[2].tolist(), [0, 0, 1, 0])
        np.testing.assert_array_equal(b[0], a[0])
        self.assertEqual(b[2].tolist(), a[2][::-1].tolist())

    def test_a_rail_point_and_its_copies_read_alike_in_any_order(self):
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {})]))
        x, y = np.array([0.7203, -0.72, 0.7199, 0.0]), np.array([50.0002, 30.0, 49.9999, 50.0])
        got, low = gm.on_rails(x, y, beds, shapely.box(-3, 0, 3, 90))
        o = np.array([2, 3, 0, 1])
        got2, low2 = gm.on_rails(x[o], y[o], beds, shapely.box(-3, 0, 3, 90))
        np.testing.assert_array_equal(got2[np.argsort(o)], got)
        np.testing.assert_array_equal(low2[np.argsort(o)], low)
        self.assertEqual(got[0], got[2])
        self.assertEqual(np.isfinite(got).tolist(), [True, True, True, False])


class Steps(unittest.TestCase):
    def square_with_a_step(self):
        # two triangles meeting along x = 1000, the right one 0.1 m higher: its own vertices on the edge
        V = mm([0, 0, 0], [1000, 0, 0], [1000, 1000, 0], [1000, 0, 100], [1000, 1000, 100], [2000, 0, 100])
        F = np.array([[0, 1, 2], [3, 5, 4]])
        return V, F

    def test_a_step_gets_its_wall(self):
        V, F = self.square_with_a_step()
        w = gm.step_walls(V, F)
        self.assertEqual(len(w), 2)
        self.assertTrue(gm.is_wall(V, w).all())

    def test_the_wall_faces_down_the_step(self):
        V, F = self.square_with_a_step()
        for w in gm.step_walls(V, F):
            P = V[w].astype(float)
            n = np.cross(P[1] - P[0], P[2] - P[0])
            self.assertLess(n[0], 0)  # (the lower triangle is at x < 1000)

    def test_every_triangle_faces_up(self):
        V, F = self.square_with_a_step()
        F = np.vstack([F, F[:, ::-1]])
        P = V[gm.face_up(V, F)].astype(float)
        self.assertTrue((np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])[:, 2] > 0).all())
        w = gm.step_walls(V, F[:2])
        self.assertTrue((gm.face_up(V, w) == w).all())  # (an upright one as it is)

    def test_edges_used_once_found_and_closed_by_the_walls(self):
        V, F = self.square_with_a_step()
        box = shapely.box(0, 0, 2, 1)
        self.assertEqual(gm.edge_check(V, F, box)["used once inside the box"], 2)  # (the open sides, not the step)
        # (a T-junction: a vertex on an edge that the triangle across it does not have)
        V2 = mm([0, 0, 0], [2000, 0, 0], [1000, 1000, 0], [1000, -1000, 0], [500, -500, 0], [500, 0, 0])
        F2 = np.array([[0, 1, 2], [0, 4, 5], [5, 4, 3], [5, 3, 1]])
        r = gm.edge_check(V2, F2, shapely.box(-10, -10, 10, 10))
        self.assertGreaterEqual(r["used once inside the box"], 3)


class Border(unittest.TestCase):
    def test_edges_on_a_polygon_border_are_not_cracks(self):
        # (a diamond of two triangles: its four sides on the border of a diamond-shaped ground, none a crack)
        V = mm([0, -1000, 0], [1000, 0, 0], [0, 1000, 0], [-1000, 0, 0])
        F = np.array([[0, 1, 2], [0, 2, 3]])
        area = shapely.Polygon([(0, -1), (1, 0), (0, 1), (-1, 0)])
        self.assertEqual(gm.edge_check(V, F, area)["used once inside the box"], 0)
        self.assertEqual(gm.edge_check(V, F[:1], area)["used once inside the box"], 1)  # (the diagonal, inside)


class Faces(unittest.TestCase):
    def test_the_indexes_per_key_as_a_mask_per_key_picks_them(self):
        rng = np.random.default_rng(3)
        keys, mask = rng.integers(0, 40, 5000), rng.random(5000) < 0.6
        got = gm.by_key(keys, mask)
        self.assertEqual([k for k, _ in got], np.unique(keys[mask]).tolist())
        for k, idx in got:
            np.testing.assert_array_equal(idx, np.flatnonzero(mask & (keys == k)))
        self.assertTrue(all(isinstance(k, int) for k, _ in got))
        self.assertEqual(gm.by_key(keys, np.zeros(5000, bool)), [])

    def _area_and_lines(self):
        """An area like the beds' outline (bands with holes over 1.2 km, on the mm grid and keeping it) and 3,000 lines
        up to 12 m long across it."""
        rng = np.random.default_rng(5)
        bands = [shapely.LineString([(0, 60 * k), (300, 60 * k + 37.5), (700, 60 * k - 20.25), (1200, 60 * k + 11.125)]).buffer(4.0, quad_segs=3)
                 for k in range(6)]
        holes = shapely.union_all([shapely.Point(x, y).buffer(1.5, quad_segs=2) for x, y in rng.uniform(0, 1200, (400, 2)) * [1, 0.3]])
        area = shapely.set_precision(shapely.set_precision(shapely.union_all(bands).difference(holes), 1e-6), 0.001)
        c = rng.uniform(0, 1, (3000, 2)) * [1200, 360] - [0, 30]
        d = rng.uniform(-6, 6, (3000, 2))
        return area, np.array([shapely.LineString([p - q, p, p + q * [1, 0.7]]) for p, q in zip(c, d)], dtype=object)

    def test_many_short_lines_clipped_by_a_large_area_cell_by_cell_as_by_the_whole(self):
        area, lines = self._area_and_lines()
        area = gm.free(area)
        lines = np.concatenate([lines, np.array([shapely.LineString([(-10, 0), (1210, 5)]), shapely.LineString([(100, -40), (130, 400)])],
                                                dtype=object)])   # (two long ones)
        same = lambda g: [q.wkb for q in shapely.normalize(gm.on_um(g))]  # noqa: E731
        whole = shapely.intersection(lines, area)
        for cell in (200.0, 55.0):
            self.assertEqual(same(gm.clip_lines(lines, area, cell)), same(whole))   # (on the µm the same lines, bit for bit)
        self.assertGreater(sum(not g.is_empty for g in whole), 300)
        self.assertEqual(len(gm.clip_lines([], area)), 0)

    def test_a_line_cut_by_a_piece_without_its_grid_ends_the_same_whatever_the_piece_holds_far_off(self):
        area, lines = self._area_and_lines()
        self.assertEqual(float(shapely.get_precision(area)), 0.001)
        near = np.array([g.bounds[2] < 600 for g in lines])   # (the lines 100 m or more from where a box cuts the area)
        same = lambda g: [q.wkb for q in shapely.normalize(gm.on_um(g))]  # noqa: E731
        box = shapely.box(-100, -100, 700, 500)
        kept = sum(a != b for a, b in zip(same(shapely.intersection(lines[near], area)), same(shapely.intersection(lines[near], area.intersection(box)))))
        self.assertGreater(kept, 10)   # (with the grid kept: 33 of 1,477 with GEOS 3.14.1, the reason for free())
        loose = gm.free(area)
        self.assertEqual(same(shapely.intersection(lines[near], loose)), same(shapely.intersection(lines[near], loose.intersection(box))))

    def test_a_lattice_lines_ends_are_on_the_um(self):
        # (an outline no lattice line meets at a grid point: every end is a crossing GEOS computed)
        g = shapely.Polygon([(0.137, 0.211), (23.713, 1.409), (21.301, 17.823), (2.559, 19.017)])
        for got in (gm.lattice(g), gm.lattice(g, 1.0), gm.bends(g, lambda x, y: 2.0 * np.sin(x))):
            c = shapely.get_coordinates(got)
            self.assertGreater(len(c), 8)
            np.testing.assert_array_equal(c, np.round(c, 6))
        # (and where they were: a crossing moves by less than a µm)
        raw = shapely.get_coordinates(gm.lattice(g))
        self.assertTrue(g.buffer(2e-6).covers(shapely.MultiPoint(raw)))

    def test_distant_line_keeps_the_diagonal_and_height_of_a_lattice_face(self):
        # A 5 m cell with four heights like the lidar green on line 23. Two entries per tree node reproduce
        # the changed order of a real tile's spatial query with only one line outside this cell.
        a, b, c, d = (5, 5), (10, 5), (10, 10), (5, 10)
        sides = [shapely.LineString(edge) for edge in [(c, b), (b, a), (d, a), (c, d)]]
        heights = {a: 207.07, b: 209.15, c: 212.81, d: 213.63}
        centre = shapely.Point(7.5, 7.5)

        def diagonal(extra):
            lines = np.asarray(sides + extra, dtype=object)
            tree = shapely.STRtree(lines, node_capacity=2)
            faces = gm.tile_faces((0, 0, 40, 40), tree, lines, None, None)
            cell = next(face for face in faces if face.contains(centre))
            first, second = shapely.get_parts(shapely.constrained_delaunay_triangles(cell))
            return frozenset(first.intersection(second).coords)

        before = diagonal([])
        after = diagonal([shapely.LineString([(1, 11), (2, 12)])])
        self.assertEqual(sum(heights[p] for p in before) / 2, sum(heights[p] for p in after) / 2)
        self.assertEqual(before, after)

    def test_neighbouring_squares_share_the_border_vertices(self):
        lines = np.asarray([shapely.box(0.3, 0.3, 1.7, 0.9).boundary, shapely.LineString([(0.1, 0.5), (1.9, 0.45)])], dtype=object)
        tree = shapely.STRtree(lines)
        a = gm.tile_faces((0, 0, 1, 1), tree, lines, None, None)
        b = gm.tile_faces((1, 0, 2, 1), tree, lines, None, None)
        on = lambda fs: {tuple(np.round(p, 9)) for f in fs for p in shapely.get_coordinates(f) if abs(p[0] - 1) < 1e-12}  # noqa: E731
        self.assertEqual(on(a), on(b))
        self.assertAlmostEqual(float(shapely.area(a).sum() + shapely.area(b).sum()), 2.0)

    def test_plane(self):
        tri = np.array([[[0, 0, 1], [1, 0, 2], [0, 1, 3]]], float)
        self.assertAlmostEqual(float(gm.plane(tri, np.array([0.5]), np.array([0.5]))[0]), 2.5)


def level_line(tracks):
    """A line of straight level tracks at 200 m (top of rail), no lift: bed_surface.Beds' input."""
    n = 60
    return {"path": [[0, -10], [0, 110]], "pathExt": {"before": [], "after": []}, "heights": {"step": 2.0},
            "lift": {"step": 2, "unit": 0.001, "v": [0] * n},
            "tracks": [{"p": p, "zs": [200.0] * 62, "bed": {"l": [200] * 62, "r": [200] * 62, "meet": [0] * 62}, **extra}
                       for p, extra in tracks]}


class Rails(unittest.TestCase):
    def test_a_raised_area_across_the_track_is_a_crossing_one_beside_it_is_not(self):
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {})]))
        survey = [{"c": "sidewalk", "g": shapely.box(-5, 40, 5, 45)},  # (across: the axis in it)
                  {"c": "sidewalk", "g": shapely.box(0.5, 60, 4, 70)},  # (beside, over the right rail only)
                  {"c": "road", "g": shapely.box(-5, 80, 5, 85)}]  # (not raised)
        self.assertEqual(gm.crossing_pieces(survey, beds).tolist(), [True, False, False])

    def test_a_crossing_is_where_the_axis_runs_through_the_piece_not_the_whole_piece(self):
        # (#715: a sidewalk along a track that crosses it 350 m on was a crossing all along, in a box that held the
        # crossing; beside the track, far from it, its corners lie as its own, whatever the box)
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {})]))
        walk = {"c": "sidewalk", "g": shapely.Polygon([(0.5, 0), (4, 0), (4, 95), (-5, 95), (-5, 90), (0.5, 90)])}
        x = gm.crossings([walk], beds)[0]
        self.assertIsNotNone(x)
        self.assertEqual([round(v, 3) for v in x.bounds], [0.0, 90.0, 0.0, 95.0])
        far, near = shapely.Point(1.0, 20.0), shapely.Point(1.0, 88.0)
        self.assertFalse(shapely.dwithin(x, far, gm.CROSS_NEAR))
        self.assertTrue(shapely.dwithin(x, near, gm.CROSS_NEAR))

    def test_corners_on_the_rails_inside_the_outline(self):
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {}), ([[10, 0], [10, 100]], {"b": 1})]))
        x = np.array([-0.72, 0.72, 0.7205, 0.0, -0.72, 9.28])
        y = np.array([50.0, 50.0, 30.0, 50.0, 95.0, 50.0])
        got, low = gm.on_rails(x, y, beds, shapely.box(-3, 0, 3, 90))
        # (on the left and right rails; 0.5 mm off; between the rails; past the outline; on a bridge's rail)
        self.assertEqual(np.isfinite(got).tolist(), [True, True, True, False, False, False])
        self.assertTrue(np.allclose(got[:3], 200.0 - bed_surface.BED_BELOW))
        self.assertTrue(np.allclose(low[:3], 200.0 - bed_surface.BED_BELOW))

    def test_lines_where_a_style_changes_and_along_beds_inside_the_outline(self):
        # (#676: the route's style changes at y 40, a line across the bed there; two paired tracks 4 m apart, their beds
        # meeting at x 2 inside the outline: one line along the middle, not two mm apart)
        import bed_surface
        L = level_line([([[0, 0], [0, 100]], {}), ([[4, 0], [4, 100]], {})])
        L["styles"] = [{"s0": 0, "s1": 50, "style": "panels"}, {"s0": 50, "s1": 200, "style": "embedded"}]
        beds = bed_surface.Beds(L)
        outline = shapely.box(-2, 0, 6, 100)
        got = gm.rail_lines(beds, outline)
        across = [g for g in got if abs(g.centroid.y - 40) < 0.05 and g.length > 3]
        self.assertTrue(across)
        middle = [g for g in got if abs(g.bounds[0] - 2) < 1e-6 and abs(g.bounds[2] - 2) < 1e-6 and g.length > 50]
        self.assertEqual(len(middle), 1)
        # (the outer edges lie on the outline: no line of their own)
        self.assertFalse([g for g in gm.bed_edges(beds, outline) if g.bounds[0] < -1.9 or g.bounds[2] > 5.9])

    def test_a_kerb_reads_the_lowest_road_at_its_point_in_any_order(self):
        # (sidewalk-under-a-road-wall (1890.79, -2067.04): two road areas meeting at the kerb's point at another height;
        # the first by the corners' order, which the box sets, was taken, #812)
        keys, z = np.array([7, 3, 7, 5, 3]), np.array([225.874, 10.0, 225.782, 4.0, 9.0])
        for o in ([0, 1, 2, 3, 4], [2, 4, 3, 0, 1]):
            k, low = gm.lowest_at(keys[o], z[o])
            self.assertEqual(k.tolist(), [3, 5, 7])
            self.assertEqual(low.tolist(), [9.0, 4.0, 225.782])

    def test_a_bed_edge_is_cut_back_the_same_wherever_the_outline_is_split(self):
        # (rasinovo-quay, line 17: a bed's edge 5 cm off a corner of the beds' outline, (-732.837, -1495.619); the outline
        # there whole, or split at that corner where its ring started in the larger box: the edge ended at
        # (-732.8658, -1495.6556) or 0.25 mm off it, #812)
        edge = shapely.LineString([(-732.9916, -1496.2), (-732.9702, -1496.1075), (-732.7483, -1495.1466), (-732.6921, -1495.0)])
        path = [(-732.6903, -1495.1269), (-732.753, -1495.277), (-732.837, -1495.619), (-732.712, -1495.563), (-731.272, -1494.477)]
        whole = gm.cut_back(edge, [shapely.LineString(path)])[0]
        split = gm.cut_back(edge, [shapely.LineString(path[:3]), shapely.LineString(path[2:])])[0]
        self.assertTrue(shapely.normalize(whole).equals_exact(shapely.normalize(split), 0.0))
        self.assertLess(whole.distance(shapely.Point(-732.837, -1495.619)), gm.EDGE_APART + 1e-9)

    def test_bed_edges_are_the_same_wherever_the_outlines_ring_starts(self):
        # (#715, e-1490_n-2084: the outline's ring is cut in chunks of 64 points from where it starts, and that went by
        # the box; a bed's edge ending at a notch of the outline joined an outline vertex 9 cm on in one box only)
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {}), ([[4, 0], [4, 100]], {})]))
        notch = shapely.Polygon([(1.93, 59.0), (2.09, 60.06), (2.2, 60.5), (2.15, 61.0)])
        outline = shapely.segmentize(shapely.box(-2, 0, 6, 100).difference(notch), 0.5)
        ring = shapely.get_coordinates(outline.exterior)[:-1]
        got = []
        for k in (0, 37, 101, 250, 333):
            r = np.roll(ring, -k, axis=0)
            o = shapely.Polygon(np.vstack([r, r[:1]]))
            got.append(sorted(shapely.to_wkb(shapely.normalize(g)) for g in gm.bed_edges(beds, o)))
        self.assertTrue(got[0])
        for g in got[1:]:
            self.assertEqual(g, got[0])

    def test_a_point_off_the_rail_is_judged_at_the_rail(self):
        # (the outline's edge on the right rail: a point 0.5 mm past it lies outside, its foot on the rail on the edge;
        # it counts, at the rail's height)
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {})]))
        got, _ = gm.on_rails(np.array([0.7205]), np.array([50.0]), beds, shapely.box(-3, 0, 0.72, 90))
        self.assertTrue(np.allclose(got, 200.0 - bed_surface.BED_BELOW))

    def test_the_band_takes_what_reaches_a_rail(self):
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {})]))
        outline = shapely.box(-3, 0, 3, 90)
        island = shapely.box(0.5, 40, 4, 50)  # (beside the track, over its right rail)
        hall = shapely.box(-3, 90, 3, 95)  # (a plot where the tracks end: the outline's end)
        far = shapely.box(2, 60, 4, 70)
        band = gm.rail_band(beds, outline, [island, hall, far])
        self.assertAlmostEqual(band.intersection(island).area, 10 * 2 * gm.RAIL_CLEAR, places=4)
        self.assertGreater(band.intersection(hall).area, 0)  # (the rails' ends, rounded)
        self.assertEqual(band.intersection(far).area, 0)
        self.assertTrue(band.contains(shapely.Point(0.72, 45)))
        self.assertFalse(band.contains(shapely.Point(0.80, 45)))

    def test_land_cover_as_the_page_colours_its_terrain(self):
        L = {"green": [{"p": [[0, 0], [10, 0], [10, 10], [0, 10]]}, {"p": [[20, 0], [30, 0], [30, 10], [20, 10]], "t": "wood"}],
             "water": [[[5, 5], [25, 5], [25, 8], [5, 8]]]}
        got = gm.land_cover(L, np.array([2, 22, 15, 40, 8]), np.array([2, 2, 6, 40, 6]))
        self.assertEqual(got.tolist(), ["grass", "wood", "water", "", "water"])

    def test_no_crossing_on_a_bridge(self):
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {"b": 1})]))
        self.assertFalse(gm.crossing_pieces([{"c": "sidewalk", "g": shapely.box(-5, 40, 5, 45)}], beds).any())

    def test_ground_over_a_rail_head_is_found(self):
        import bed_surface
        beds = bed_surface.Beds(level_line([([[0, 0], [0, 100]], {})]))
        top = 200.0
        # (a plane 1 cm under the top of rail, and over y 40..45 a square 0.1 m over it)
        V = mm([-5000, 0, 199990], [5000, 0, 199990], [5000, 100000, 199990], [-5000, 100000, 199990],
               [-5000, 40000, int((top + 0.1) * Q)], [5000, 40000, int((top + 0.1) * Q)], [5000, 45000, int((top + 0.1) * Q)],
               [-5000, 45000, int((top + 0.1) * Q)])
        F = np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7]])
        cls = np.array([0, 0, 1, 1])
        r = gm.heads_check(V, F, cls, beds, shapely.box(-3, 0, 3, 100), [("on it", 0, 42), ("away", 0, 80)])
        self.assertGreater(r["under the ground"], 0)
        self.assertGreater(r["on it"]["under the ground"], 0)
        self.assertAlmostEqual(r["on it"]["highest over the top of rail, mm"], 100, delta=1)
        self.assertEqual(r["away"]["under the ground"], 0)
        self.assertEqual(set(r["by the class over them"]), {"survey"})
        self.assertTrue(all(39 <= p[1] <= 46 and abs(p[2] - 10) < 0.2 for p in r["worst places: x, y, cm over, class"]))


class Built(unittest.TestCase):
    def test_every_built_line_has_no_t_junction_and_no_crack(self):
        # (the lines' files: data/city.ground.bin, the city's tiles assembled by tools/city_ground.py --assemble, is not one)
        names = [f[4:-len(".ground.bin")] for f in sorted(os.listdir(os.path.join(ROOT, "data")))
                 if f.startswith("line") and f.endswith(".ground.bin")]
        if not names:
            self.skipTest("no data/lineN.ground.bin: python -P -E tools/ground_mesh.py --line N")
        for ln in names:
            with self.subTest(line=ln):
                layout = json.load(open(os.path.join(ROOT, "data", f"line{ln}.ground.json"), encoding="utf-8"))
                blob = open(os.path.join(ROOT, "data", f"line{ln}.ground.bin"), "rb").read()
                V, by = gm.decode(blob, layout)
                Vq = np.round(V * Q).astype(np.int64)
                F = np.vstack([t for t in by.values() if len(t)])
                L = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
                import ground_partition
                r = gm.edge_check(Vq, F, ground_partition.line_area(L))
                self.assertEqual(r["used once inside the box"], 0, f"line {ln}: {r}")
                self.assertEqual(r["used more than twice"], 0, f"line {ln}: {r}")
                # (every triangle faces up: the page's normals average over its neighbours, gm.face_up)
                flat = F[~gm.is_wall(Vq, F)]
                P = Vq[flat].astype(float)
                down = int((np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])[:, 2] < 0).sum())
                self.assertEqual(down, 0, f"line {ln}: {down:,} triangles face down")


def need_of(t):
    return 200.0 + t.tt.BOX + t.tt.ROOF_UNDER


class Tubes(unittest.TestCase):
    """The ground over a tunnel's tube and before its mouths (tools/tile_tunnels.py's plans, #1152)."""

    def setUp(self):
        import tile_tunnels as tt
        self.tt = tt
        self.plan = tt.plan([(1, 0.0, 40.0, [(0.0, 0.0), (40.0, 0.0)], [200.0, 200.0])])
        self.p = tt.shaped(self.plan, lambda xs, ys: np.full(len(np.asarray(xs)), 207.0))

    def test_a_face_over_the_tube_stands_over_its_roof_and_one_before_a_mouth_lies_at_the_rails(self):
        # (four faces: in the tube sloping into the mouth, in it under the street, before the mouth, beside that)
        cx = np.array([10, 12, 11, 20, 22, 21, -5, -3, -4, -5, -3, -4], float)
        cy = np.array([0, 0, 1, 0, 0, 1, 0, 0, 1, 20, 20, 21], float)
        zc = np.array([201, 203, 206.5, 207, 207, 207, 204, 200.2, 206, 206, 206, 206], float)
        z, up, down, apart = gm.tube_ground([self.p], cx, cy, zc)
        self.assertFalse(apart.any())                                    # (no corner of these on a mouth's line)
        on = gm.tube_ground([self.p], np.array([0.0, 2.0, 1.0]), np.array([-1.0, 0.0, 1.0]), np.array([201.0, 207.0, 207.0]))
        self.assertEqual((on[0].tolist(), on[3].tolist()), ([need_of(self), 207.0, 207.0], [True, False, False]))
        need = 200.0 + self.tt.BOX + self.tt.ROOF_UNDER
        self.assertEqual(z.tolist(), [need, need, 206.5, 207.0, 207.0, 207.0, 200.0, 200.2, 200.0, 206.0, 206.0, 206.0])
        self.assertEqual((up, down), (2, 2))
        self.assertEqual(zc[0], 201.0)                                   # (the heights given are left as they were)
        nan = zc.copy()
        nan[3] = np.nan
        self.assertEqual(gm.tube_ground([self.p], cx, cy, nan)[0][3], need)  # (a corner with no height over a tube takes its roof's)

    def test_a_tubes_runs_are_not_the_rock_tunnels_nor_the_covered_trams(self):
        L = {"tracks": [{"p": [[0, 0], [40, 0]], "tunnels": [[0, 40]]}, {"p": [[0, 100], [40, 100]], "tunnels": [[0, 40]]}]}
        runs = gm.runs_of(L, "tunnels")
        self.assertEqual(gm.off_tubes(L, runs, [self.p]), [(0.0, 40.0, 1)])
        self.assertEqual(gm.off_tubes(L, runs, []), runs)

    def test_the_ground_agrees_with_the_square_ones_and_the_round(self):
        self.assertEqual(self.plan.shape, "square")
        self.assertEqual(gm.tubes_of({"tubes": [self.plan]}), [self.plan])
        self.tt.shaped(self.plan, lambda xs, ys: np.full(len(np.asarray(xs)), 220.0))
        self.assertEqual(self.plan.shape, "round")
        self.assertEqual(gm.tubes_of({"tubes": [self.plan]}), [self.plan])
        self.assertEqual(gm.tubes_of({}), [])

    def test_a_round_tubes_runs_keep_the_rock_tunnels_rules_round_it(self):
        L = {"tracks": [{"p": [[0, 0], [40, 0]], "tunnels": [[0, 40]]}]}
        runs = gm.runs_of(L, "tunnels")
        rock = self.tt.shaped(self.tt.plan([(1, 0.0, 40.0, [(0.0, 0.0), (40.0, 0.0)], [200.0, 200.0])]),
                              lambda xs, ys: np.full(len(np.asarray(xs)), 220.0))
        self.assertEqual(gm.off_tubes(L, runs, [rock]), runs)

    def test_beside_a_round_tube_between_its_mouths_is_the_hills(self):
        p = self.tt.shaped(self.tt.plan([(1, 0.0, 40.0, [(0.0, 0.0), (40.0, 0.0)], [200.0, 200.0])]),
                           lambda xs, ys: np.full(len(np.asarray(xs)), 220.0))
        g = gm.beside_tubes([p])
        # (beside it between the mouths; not in it, not before a mouth, not past the reach)
        side = float(p.hi[0]) + 1.0
        self.assertEqual(shapely.contains_xy(g, [20.0, 20.0, -2.0, 20.0], [side, 0.0, side, side + gm.BESIDE_REACH + 1.0]).tolist(),
                         [True, False, False, False])
        self.assertIsNone(gm.beside_tubes([self.p]))                    # (a square tube's sides are the cutting's)

    def test_over_and_beside_a_round_tube_the_ground_is_no_lower_than_the_hill(self):
        # (a grass strip reaching 2 m into the hill beside the vault, at 201 m; one over the vault at 201 m; one before
        # the mouth: the hill's 220 m over and beside, the rails' before)
        p = self.tt.shaped(self.tt.plan([(1, 0.0, 40.0, [(0.0, 0.0), (40.0, 0.0)], [200.0, 200.0])]),
                           lambda xs, ys: np.full(len(np.asarray(xs)), 220.0))
        y = float(p.hi[0]) + 2.0
        cx = np.array([1.0, 2.0, 1.5, 1.0, 2.0, 1.5, -2.0, -3.0, -2.5])
        cy = np.array([y, y, y + 1.0, 0.0, 0.5, -0.5, 0.0, 0.5, -0.5])
        hill = lambda xs, ys: np.full(len(np.asarray(xs)), 220.0)
        z = gm.tube_ground([p], cx, cy, np.full(9, 201.0), hill)[0]
        self.assertEqual(z.tolist(), [220.0] * 6 + [200.0] * 3)
        self.assertEqual(gm.tube_ground([p], cx, cy, np.full(9, 201.0))[0][:3].tolist(), [201.0] * 3)   # (no hill given: as it was)

    def test_before_a_round_tubes_mouth_the_cuts_sides_stand_apart(self):
        # (a hill 20 m over the rails: before the start's mouth a face of the cut on its side line, one in the middle of
        # it, and one over the vault on the mouth's line)
        p = self.tt.shaped(self.tt.plan([(1, 0.0, 40.0, [(0.0, 0.0), (40.0, 0.0)], [200.0, 200.0])]),
                           lambda xs, ys: np.full(len(np.asarray(xs)), 220.0))
        side = float(p.hi[0]) + self.tt.WING_PAD
        cx = np.array([-2.0, -3.0, -2.5, -4.0, -5.0, -4.5, 0.0, 2.0, 1.0], float)
        cy = np.array([side, side - 1.0, side - 0.5, -0.5, 0.5, 0.0, 0.0, 0.5, -0.5], float)
        z, up, down, apart = gm.tube_ground([p], cx, cy, np.full(9, 220.0))
        self.assertEqual(z[:6].tolist(), [200.0] * 6)                    # (the cut lies at the rails')
        self.assertEqual(z[6:].tolist(), [220.0] * 3)                    # (the hill over the vault stays)
        self.assertEqual(apart.tolist(), [True, False, False, False, False, False, True, False, False])

    def test_a_mouth_stands_open_in_the_steps_walls(self):
        # (a step along x = 0 from y = -10 to 10, the tube's mouth -2.2..2.2 of it: its wall's faces there are left out)
        V = mm([0, -10000, 200000], [0, -2200, 200000], [0, 2200, 200000], [0, 10000, 200000],
               [0, -10000, 207000], [0, -2200, 207000], [0, 2200, 207000], [0, 10000, 207000])
        walls = np.array([[0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6]])
        on = gm.on_lines(V, walls, [np.asarray(q, float) for q in self.p.mouths()])
        self.assertEqual(on.tolist(), [False, False, True, True, False, False])

    def test_an_opening_is_the_cuttings_and_its_edge_in_the_tube_the_mouth(self):
        # (the west mouth opens along a half circle 1.9 m into the tube, its arms at y -1.9 and 1.9 out to x -12)
        arc = [(1.9 * np.cos(a), 1.9 * np.sin(a)) for a in np.linspace(-np.pi / 2, np.pi / 2, 13)]
        U = np.array([(-12.0, -1.9)] + arc + [(-12.0, 1.9)])
        p = self.tt.opened(self.p, (), lambda box: [U])
        self.assertEqual(p.opening_from, ["survey", None])
        # (a face in the opening inside the tube's end lies at the rails; one beside it in the tube's end stands over the roof)
        cx = np.array([0.4, 1.0, 0.6, 0.5, 1.0, 0.7], float)
        cy = np.array([-0.3, 0.0, 0.3, -2.1, -2.1, -1.9], float)
        zc = np.full(6, 207.0)
        z, up, down, apart = gm.tube_ground([p], cx, cy, zc)
        need = 200.0 + self.tt.BOX + self.tt.ROOF_UNDER
        self.assertEqual(z.tolist(), [200.0] * 3 + [max(207.0, need)] * 3)
        # (a face over the roof with a corner on the half circle: that one stands apart)
        on = gm.tube_ground([p], np.array([1.9, 3.0, 3.0]), np.array([0.0, 0.5, -0.5]), np.full(3, 207.0))[3]
        self.assertEqual(on.tolist(), [True, False, False])


if __name__ == "__main__":
    # Keep every fixture in the edit loop. The ordinary suite still checks every built line (#1385).
    if "--synthetic" in sys.argv:
        sys.argv.remove("--synthetic")
        fixtures = [name for name, cls in globals().items()
                    if isinstance(cls, type) and issubclass(cls, unittest.TestCase) and cls is not Built]
        unittest.main(defaultTest=fixtures)
    else:
        unittest.main()
