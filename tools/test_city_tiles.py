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
