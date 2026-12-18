# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tracks per tile (tools/tile_tracks.py, #715 stage D, #31): python -P -E tools/test_tile_tracks.py.
No data needed."""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_file  # noqa: E402
import tile_tracks as tt  # noqa: E402

T, E0, N0 = 500.0, 0.0, 0.0


def graph(edges):
    """A graph of the edges' points (m), as data/city.graph.json holds them (mm, each point a step from the last)."""
    g = {"build": "cafe", "edges": {"a": [], "b": [], "xy": []}}
    for k, pts in enumerate(edges):
        flat, last = [], (0, 0)
        for x, y in pts:
            flat += [round(x * 1000) - last[0], round(y * 1000) - last[1]]
            last = (round(x * 1000), round(y * 1000))
        g["edges"]["a"].append(2 * k)
        g["edges"]["b"].append(2 * k + 1)
        g["edges"]["xy"].append(flat)
    return g


class Points(unittest.TestCase):
    def test_a_points_height_lean_and_lift_are_read_at_its_metres_along_the_edge(self):
        pts = [(0, 0), (3, 0), (10, 0)]
        z = [200.0, 201.0, 202.0, 203.0, 204.0, 205.0]                    # every 2 m: 0.5 m a metre
        lean = [([0, 5000, 10000], 5.0, 1e-5), ([20000], 2.0, 1e-5)]       # 0 to 0.1 m over 10 m, and 0.2 m throughout
        P = tt.edge_points(pts, z, 2.0, lean, ([0, 100], 10.0, 1e-3))
        self.assertEqual([p[5] for p in P], [0.0, 3.0, 10.0])
        self.assertAlmostEqual(P[1][2], 201.5)
        self.assertAlmostEqual(P[2][2], 205.0)
        # (the lean held to LEAN_MAX: 0.2 m and more is 0.1 m; + = the left rail lower)
        self.assertAlmostEqual(P[0][3], -tt.HALF * tt.LEAN_MAX / tt.RAIL_BASE)
        self.assertAlmostEqual(P[1][4], 0.03)

    def test_a_straight_gets_points_where_its_profile_bends(self):
        # (#1407, Plzeňská by Bertramka: a straight 26 m between the graph's points over a crest; the rails drawn
        # straight between them lay under the bed laid on the profile)
        pts = [(0, 0), (26, 0)]
        z = [200 - 0.001 * (2 * k - 13) ** 2 for k in range(14)]          # a crest at 13 m, 169 mm down at either end
        P = tt.edge_points(pts, z, 2.0, [], None)
        self.assertGreater(len(P), 2)
        self.assertEqual((P[0][5], P[-1][5]), (0.0, 26.0))
        for m in [0.5 * k for k in range(53)]:    # (drawn straight between the points: within Z_TOL of the profile)
            i = max(j for j in range(len(P) - 1) if P[j][5] <= m) if m < 26 else len(P) - 2
            a, b = P[i], P[i + 1]
            drawn = a[2] + (b[2] - a[2]) * (m - a[5]) / (b[5] - a[5])
            f = min(13, m / 2.0)
            k = min(int(f), 12)
            self.assertLessEqual(abs(drawn - (z[k] + (z[k + 1] - z[k]) * (f - k))), tt.Z_TOL + 1e-9)
        self.assertEqual([(p[0], p[1]) for p in P], [(p[5], 0) for p in P])   # (on the line, at their metres)
        # (a straight profile: no point added)
        self.assertEqual(len(tt.edge_points(pts, [200 + 0.01 * k for k in range(14)], 2.0, [], None)), 2)

    def test_a_sample_without_a_height_lies_between_its_neighbours_and_an_edge_without_any_has_none(self):
        self.assertEqual(tt.heights_of([200000, None, None, 203000]), [200.0, 201.0, 202.0, 203.0])
        self.assertIsNone(tt.heights_of([None, None]))
        self.assertIsNone(tt.heights_of([]))


class Cut(unittest.TestCase):
    def test_each_segment_goes_to_the_tile_of_its_middle_and_a_run_keeps_both_its_ends(self):
        P = [(x, 10.0) for x in (480, 490, 498, 506, 520, 499, 480)]      # over the border at 500 and back
        runs = tt.cut(P, T, E0, N0)
        self.assertEqual(runs, {(0, 0): [(0, 2), (5, 6)], (1, 0): [(2, 5)]})   # (520 to 499: its middle at 509.5, the east tile's)
        # (every segment once: the runs' segments are the edge's)
        segs = sorted((i, i + 1) for rs in runs.values() for a, b in rs for i in range(a, b))
        self.assertEqual(segs, [(i, i + 1) for i in range(len(P) - 1)])

    def test_the_build_cuts_every_edge_with_heights_and_names_the_ones_without(self):
        g = graph([[(400, 100), (450, 100), (550, 100), (600, 100)], [(0, 0), (10, 0)]])
        heights = {"step": 2.0, "z": [[200000 + 10 * i for i in range(101)], [None] * 6]}
        none = {"step": 2.0, "unit": 1e-5, "crossLevel": [None, None], "cant": [None, None]}
        out, skipped, metres = tt.build(g, heights, none, none, {"lift": {"step": 2.0, "unit": 1e-3, "v": [[60] * 101, None]}}, T, E0, N0)
        self.assertEqual(skipped, [1])
        self.assertAlmostEqual(metres, 200.0)
        self.assertEqual(sorted(out), [(0, 0), (1, 0)])
        (e0, P0), = out[(0, 0)]
        (e1, P1), = out[(1, 0)]
        # (the segment 450-550 has its middle on the border: it is the east tile's, whole)
        self.assertEqual((e0, [p[0] for p in P0]), (0, [400.0, 450.0]))
        self.assertEqual((e1, [p[0] for p in P1]), (0, [450.0, 550.0, 600.0]))
        self.assertEqual(P0[-1][:3], P1[0][:3])   # (the rails meet: the same point in both)


class File(unittest.TestCase):
    def test_a_tiles_file_holds_its_pieces_points_about_the_tiles_middle(self):
        pieces = [(7, [(510.0, 20.0, 230.0, 0.01, 0.06, 12.5), (520.0, 20.0, 230.5, 0.02, 0.06, 22.5)]),
                  (9, [(700.0, 400.0, 231.0, 0.0, 0.0, 0.0), (700.0, 410.0, 231.0, 0.0, 0.01, 10.0)])]
        header, payload = tile_file.unpack(tt.tracks_file("e1_n0", "cafe", pieces, (500.0, 0.0, 1000.0, 500.0)))
        self.assertEqual((header["layer"], header["graph"], header["o"][:2]), ("tracks", "cafe", [750.0, 250.0]))
        self.assertEqual(header["pieces"], [[7, 2, 1, 12.5], [9, 2, 0, 0.0]])   # (rails over their bed: their sides drawn)
        v = struct.unpack(f"<{len(payload) // 4}f", payload)
        self.assertEqual(len(v), 4 * 5)
        ox, oy, oz = header["o"]
        self.assertAlmostEqual(ox + v[0], 510.0, places=3)
        self.assertAlmostEqual(oy + v[1], 20.0, places=3)
        self.assertAlmostEqual(oz + v[2], 230.0, places=3)
        self.assertAlmostEqual(v[3], 0.01, places=6)
        self.assertAlmostEqual(v[4], 0.06, places=6)
        self.assertEqual(len(payload) % 8, 0)   # (the page reads the floats in place)

    def test_with_the_wires_height_a_point_has_it_as_its_sixth_value(self):
        pieces = [(7, [(510.0, 20.0, 230.0, 0.01, 0.06, 12.5, 5.34), (520.0, 20.0, 230.5, 0.02, 0.06, 22.5, 4.17)])]
        header, payload = tile_file.unpack(tt.tracks_file("e1_n0", "cafe", pieces, (500.0, 0.0, 1000.0, 500.0)))
        v = struct.unpack(f"<{len(payload) // 4}f", payload)
        self.assertEqual(len(v), 2 * 6)
        self.assertAlmostEqual(v[5], 5.34, places=5)
        self.assertAlmostEqual(v[11], 4.17, places=5)
        self.assertAlmostEqual(v[9], 0.02, places=6)      # (the others where they were)

    def test_a_point_takes_the_wires_height_at_its_metres_and_normal_on_an_edge_with_none(self):
        g = graph([[(400, 100), (450, 100), (500, 100)], [(0, 0), (10, 0)]])
        heights = {"step": 2.0, "z": [[230000] * 51, [230000] * 6]}
        none = {"step": 2.0, "unit": 1e-5, "crossLevel": [None, None], "cant": [None, None]}
        wire = {"normal": 5.34, "step": 2.0, "unit": 0.001, "h": {"0": [5340] * 25 + [4200] * 26}}
        out, _, _ = tt.build(g, heights, none, none, {}, T, E0, N0, wire)
        by = {}
        for pcs in out.values():
            for e, P in pcs:
                by.setdefault(e, []).extend(P)
        self.assertEqual(sorted({round(p[5]): round(p[6], 2) for p in by[0]}.items()), [(0, 5.34), (50, 4.2), (100, 4.2)])
        self.assertEqual({p[6] for p in by[1]}, {5.34})

    def test_a_pieces_stretches_under_a_structure(self):
        # (the wire file's roofs at the edge's points 50 to 60 m, every 2 m: the stretch 49-61 m, in the piece's record
        # after its first metre; an edge with none has no fifth value)
        g = graph([[(400, 100), (450, 100), (500, 100)], [(0, 0), (10, 0)]])
        heights = {"step": 2.0, "z": [[230000] * 51, [230000] * 6]}
        none = {"step": 2.0, "unit": 1e-5, "crossLevel": [None, None], "cant": [None, None]}
        wire = {"normal": 5.34, "step": 2.0, "unit": 0.001, "h": {}, "roofs": [[450.0 + k * 2, 100.0] for k in range(6)]}
        out, _, _ = tt.build(g, heights, none, none, {}, T, E0, N0, wire)
        by = {e: rest for pcs in out.values() for e, _, *rest in pcs}
        self.assertEqual(by[0], [[[49.0, 61.0]]])
        self.assertEqual(by[1], [[]])
        pcs = [pc for pcs in out.values() for pc in pcs]
        header, _ = tile_file.unpack(tt.tracks_file("e0_n0", "cafe", pcs, (0.0, 0.0, 500.0, 500.0)))
        self.assertEqual({p[0]: p[4:] for p in header["pieces"]}, {0: [[[49.0, 61.0]]], 1: []})


if __name__ == "__main__":
    unittest.main()
