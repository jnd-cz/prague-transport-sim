# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tiles (tools/city_tiles.py, #715 step 4): python -P -E tools/test_city_tiles.py"""
import json
import os
import sys
import tempfile
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_tiles as C  # noqa: E402
import geo  # noqa: E402

E0, N0 = (int(v) for v in geo.tile_index(0.0, 0.0))  # the tile holding the origin
X0, Y0, X1, Y1 = geo.tile_box(E0, N0)


def track(*pts):
    return shapely.LineString(pts)


class Tiles(unittest.TestCase):
    def test_expansion_keeps_current_cells_and_deduplicates(self):
        lines = [track((0, 0), (100, 0))]
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(C.footprint(lines, root), C.tiles(lines))
            os.makedirs(os.path.join(root, "reports"))
            path = os.path.join(root, C.COVERAGE)
            with open(path, "w") as f:
                json.dump([[E0, N0], [E0 + 8, N0], [E0 + 8, N0]], f)
            self.assertEqual(C.footprint(lines, root), sorted(C.tiles(lines) + [(E0 + 8, N0)]))
            with open(path, "w") as f:
                json.dump([[True, 1]], f)
            with self.assertRaises(ValueError):
                C.extra(root)

    def test_used_shapes_in_sequence_share_segments_in_both_directions(self):
        import zipfile
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "feed.zip")
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("trips.txt", "shape_id\na\nb\na\n")
                archive.writestr("shapes.txt", "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
                                 "a,1,1,2\nb,1,1,1\na,1,0,1\na,2,1,3\nb,1,0,2\nc,3,4,1\nc,5,6,2\n")
            frame = type("Frame", (), {"xy": staticmethod(lambda x, y: (x, y))})
            lines = C.pid_segments(path, frame)
        self.assertEqual(len(lines), 2)
        self.assertTrue(shapely.union_all(lines).equals(track((1, 0), (1, 1), (2, 1))))

    def test_pid_plan_clips_regional_routes_and_adds_each_tile_once(self):
        city = shapely.box(X0 + 1, Y0 + 1, X1 + 999, Y1 - 1)
        inside = track((X0 - 20, Y0 + 200), (X1 - 60, Y0 + 200))
        outside = track((X1 + 20, Y1 + 1), (X1 + 900, Y1 + 1))
        distances = C.pid_distances(shapely.linestrings([list(s.coords) for s in (inside, outside)]), city)
        a, b, c = [(E0 + i, N0) for i in range(3)]
        self.assertEqual(distances, {a: 0, b: 60, c: 560})
        existing = {(E0 - 1, N0), a}
        tiers = list(C.pid_plan(existing, distances, 60))
        self.assertEqual([new for _, new, _ in tiers], [set(), set(), {b}, {c}])
        self.assertEqual(tiers[-1][2], existing | {b, c})

    def test_expansion_batches_group_infill_with_routes_and_exclude_existing_tiles(self):
        distances = {(0, 0): 0, (1, 1): 1000, (2, 1): 200, (5, 1): 100, (-5, -1): 0, (-4, -1): 700,
                     (10, 0): 0, (11, 0): 0, (20, 0): 900}
        batches = C.pid_batches([(0, 0)], distances, 250)
        self.assertEqual([counts for counts, _, _ in batches],
                         [(2, 0, 0), (1, 0, 1), (0, 1, 1), (0, 1, 0), (0, 0, 1)])
        self.assertEqual(len({key for _, key, _ in batches}), len(batches))
        self.assertCountEqual([c for _, _, cells in batches for c in cells], distances.keys() - {(0, 0)})

    def test_survey_district_check_includes_the_working_margin(self):
        batches = [((1, 0, 0), (0, 0), [(E0, N0)])]
        districts = {"inside": shapely.box(X0, Y0, X1, Y1), "edge": shapely.box(X1 + 1, Y0, X1 + 100, Y1),
                     "far": shapely.box(X1 + 600, Y0, X1 + 900, Y1)}
        self.assertEqual(C.block_districts(batches, districts), {(0, 0): ["edge", "inside"]})

    def test_partial_survey_does_not_hide_complete_pairs(self):
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "raw", "dtm")
            os.makedirs(folder)
            for code, kind in (("500054", "OPL"), ("500054", "KR"), ("500089", "OPL")):
                with open(os.path.join(folder, f"VS_CZ010_MOMC_{code}_20261031_ZPS_{kind}.gpkg"), "wb"):
                    pass
            self.assertEqual(C.survey_pairs(root, ["500054", "500089", "500097"]), {"500054"})

    def test_the_tiles_a_track_crosses(self):
        # along the middle of a row, from the origin's tile into the second one east of it
        ln = track((X0 + 100, Y0 + 250), (X1 + 600, Y0 + 250))
        self.assertEqual(C.tiles([ln], 0), [(E0, N0), (E0 + 1, N0), (E0 + 2, N0)])
        self.assertEqual(C.tiles([], 100), [])

    def test_a_tile_within_reach_of_a_track_it_does_not_hold(self):
        ln = track((X0 + 100, Y0 + 250), (X0 + 400, Y0 + 250))   # 250 m from the tile's north and south edges
        self.assertEqual(C.tiles([ln], 90), [(E0, N0)])
        # 100 m from its west and east edges: those two; the corners' tiles lie sqrt(100^2 + 250^2) = 269 m off
        self.assertEqual(C.tiles([ln], 150), [(E0 - 1, N0), (E0, N0), (E0 + 1, N0)])
        self.assertEqual(len(C.tiles([ln], 260)), 5)   # with the north and south ones
        self.assertEqual(len(C.tiles([ln], 270)), 9)   # and the corners
        # the square against the line, not against its points: a long straight passes a tile between two of them
        far = track((X0 - 2000, Y1 + 50), (X1 + 2000, Y1 + 50))
        self.assertIn((E0, N0), C.tiles([far], 60))
        self.assertNotIn((E0, N0), C.tiles([far], 40))

    def test_the_ring_a_build_reads(self):
        self.assertEqual(len(C.ring([(E0, N0)])), 9)
        self.assertEqual(len(C.ring([(E0, N0), (E0 + 1, N0)])), 12)
        self.assertEqual(C.ring([(E0, N0)], 0), [(E0, N0)])

    def test_metres_of_track_in_a_tile(self):
        ln = track((X0 + 100, Y0 + 250), (X1 + 600, Y0 + 250))
        m = C.track_metres([ln], [(E0, N0), (E0 + 1, N0), (E0 + 2, N0), (E0, N0 + 1)])
        self.assertEqual([round(m[k]) for k in sorted(m)], [400, 0, 500, 100])

    def test_the_lines_listing_a_tile_today(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            for ln, cells in (("9", [(1, 2), (3, 4)]), ("22", [(1, 2)])):
                with open(os.path.join(root, "data", f"line{ln}.ground.json"), "w", encoding="utf-8") as f:
                    json.dump({"tiles": [{"name": geo.tile_name(e, n), "e": e, "n": n} for e, n in cells]}, f)
            self.assertEqual(C.listed(root), {(1, 2): ["9", "22"], (3, 4): ["9"]})

    def test_the_reach_is_the_lines_ground_reach(self):
        # (the city's world covers what the lines' worlds do: one number, written in two tools)
        try:
            import ground_partition
        except ImportError as e:
            self.skipTest(str(e))
        self.assertEqual(C.REACH, ground_partition.CORRIDOR)

    def test_every_tile_the_lines_list_is_the_networks(self):
        graph = os.path.join(C.ROOT, "data", "city.graph.json")
        if not os.path.exists(graph) or not C.listed():
            self.skipTest("no built data in this checkout")
        with open(graph, encoding="utf-8") as f:
            r = C.report(json.load(f))
        self.assertEqual(r["listed_outside"], [])
        self.assertGreaterEqual(r["tiles"], r["listed_distinct"])


if __name__ == "__main__":
    unittest.main()
