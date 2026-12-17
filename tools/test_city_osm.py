# SPDX-License-Identifier: AGPL-3.0-or-later
"""OSM's layers round the city's tracks (tools/city_osm.py, #715 step 4): python -P -E tools/test_city_osm.py"""
import os
import sys
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_osm as C  # noqa: E402


def plain(lat, lon):
    return lat, lon


def way(pts, **tags):
    return {"tags": tags, "geometry": [{"lat": x, "lon": y} for x, y in pts]}


SQUARE = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
TRACK = [shapely.LineString([(0, -100), (500, -100)])]


class Green(unittest.TestCase):
    def test_derived_layer_cache_checks_graph_extract_grid_and_payload(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        import geo
        import osm_local
        with tempfile.TemporaryDirectory() as root, mock.patch.dict(os.environ, TRAMDATA_CACHE=root), \
                mock.patch.object(geo, "GRID_DIR", root), mock.patch.object(osm_local, "base_id", return_value="one") as base:
            grid = Path(root) / geo.GRID
            grid.write_bytes(b"grid")
            build = mock.Mock(return_value=[{"p": [[1, 2]]}])
            self.assertEqual(C.cached_layer("green", {}, build), C.cached_layer("green", {}, build))
            self.assertEqual(build.call_count, 1)
            next((Path(root) / "city-osm").iterdir()).write_bytes(b"bad")
            C.cached_layer("green", {}, build)
            C.cached_layer("green", {"edges": []}, build)
            base.return_value = "two"
            C.cached_layer("green", {}, build)
            grid.write_bytes(b"new")
            C.cached_layer("green", {}, build)
            self.assertEqual(build.call_count, 5)

    def test_what_counts_as_green(self):
        self.assertTrue(C.is_green({"landuse": "grass"}) and C.is_green({"leisure": "park"}) and C.is_green({"natural": "scrub"}))
        self.assertFalse(C.is_green({"landuse": "residential"}) or C.is_green({"natural": "water"}) or C.is_green({}))

    def test_a_ring_as_a_line_keeps_it(self):
        # points 0.6 m and nearer to the one kept before are left out, the closing point too; to 0.1 m
        self.assertEqual(C.ring([(0, 0), (0.3, 0), (10.04, 0), (10, 10), (0, 10), (0.2, 0.1)]),
                         [[0, 0], [10.0, 0], [10, 10], [0, 10]])

    def test_green_within_reach_of_a_track(self):
        far = [(x, y + 200) for x, y in SQUARE]
        out = C.green([way(SQUARE, landuse="grass"), way(far, landuse="grass"), way(SQUARE, landuse="forest"),
                       way(SQUARE, building="yes"), way([(0, 0), (10, 0)], leisure="park")], plain, TRACK)
        # (the far one is 300 m from the track; a way of two points is no area)
        self.assertEqual([a["t"] for a in out], ["grass", "wood"])
        self.assertEqual(out[0]["p"], [[0, 0], [10, 0], [10, 10], [0, 10]])
        self.assertEqual(len(C.green([way(far, landuse="grass")], plain, TRACK, reach=310)), 1)


class Roads(unittest.TestCase):
    def test_a_roads_record_as_a_line_has_it(self):
        pts = [(0.04, 0.0), (10.0, 20.06)]
        self.assertEqual(C.road({"highway": "secondary", "lanes": "4", "name": "Street", "oneway": "yes"}, pts),
                         {"p": [[0.0, 0.0], [10.0, 20.1]], "w": 12.8, "f": 0, "c": 1, "n": "Street", "ln": 4, "o": 1})
        self.assertEqual(C.road({"highway": "footway", "footway": "crossing", "crossing": "zebra"}, pts)["z"], 1)
        self.assertEqual(C.road({"highway": "residential", "access": "private"}, pts)["c"], 0)     # no cars
        self.assertEqual(C.road({"highway": "service", "tunnel": "yes", "oneway": "-1"}, pts),
                         {"p": [[0.0, 0.0], [10.0, 20.1]], "w": 4, "f": 0, "c": 0, "t": 1, "o": -1})

    def test_the_roads_within_reach_with_their_ways_and_nodes(self):
        near = {"id": 7, "nodes": [1, 2], "tags": {"highway": "residential"}, "geometry": [{"lat": 0, "lon": 0}, {"lat": 50, "lon": 0}]}
        far = {"id": 8, "nodes": [3, 4], "tags": {"highway": "residential"}, "geometry": [{"lat": 0, "lon": 400}, {"lat": 50, "lon": 400}]}
        passage = {"id": 9, "nodes": [5, 6], "tags": {"highway": "footway", "tunnel": "building_passage"},
                   "geometry": [{"lat": 0, "lon": 0}, {"lat": 5, "lon": 0}]}
        rail = {"id": 10, "nodes": [7, 8], "tags": {"railway": "tram"}, "geometry": [{"lat": 0, "lon": 0}, {"lat": 5, "lon": 0}]}
        out = C.roads([near, far, passage, rail], plain, TRACK)
        self.assertEqual([(r["id"], r["nodes"], r["w"]) for r in out], [(7, [1, 2], 6.5)])   # (far is 500 m from the track)

    def test_the_crossing_nodes_on_the_tracks(self):
        nodes = [{"id": 1, "lat": 100, "lon": -98, "tags": {"highway": "crossing"}},
                 {"id": 2, "lat": 200, "lon": -100, "tags": {"railway": "tram_level_crossing"}},
                 {"id": 3, "lat": 300, "lon": -60, "tags": {"highway": "crossing"}},              # 40 m from the track
                 {"id": 4, "lat": 400, "lon": -100, "tags": {"highway": "traffic_signals"}}]
        self.assertEqual(C.crossing_nodes(nodes, plain, TRACK),
                         [{"at": [100.0, -98.0], "id": 1}, {"at": [200.0, -100.0], "id": 2, "level": 1}])


class Buildings(unittest.TestCase):
    def test_the_buildings_within_reach_as_a_line_has_them(self):
        def house(i, y, **tags):
            return {"id": i, "tags": tags, "geometry": [{"lat": x, "lon": v} for x, v in ((0, y), (10, y), (10, y + 10), (0, y + 10), (0, y))]}
        ways = [house(1, -90, building="yes", **{"building:levels": "4"}), house(2, -90, building="garage"),
                house(3, 300, building="yes"), house(4, -90, building="roof"), house(5, -90, building="yes", min_height="6"),
                house(6, -90, highway="residential"), house(7, -90, building="church", height="31,5 m")]
        out = C.buildings(ways, plain, TRACK, reach=25)
        self.assertEqual([(b["id"], b["h"], b["k"]) for b in out], [(1, 14.3, "yes"), (2, 3.0, "garage"), (7, 31.5, "church")])
        self.assertEqual(out[0]["p"], [[0, -90], [10, -90], [10, -80], [0, -80]])
        self.assertEqual(C.height({"building": "house"}, 5), 9.0)       # (by its kind, the way's id varying the guess)
        self.assertEqual(C.height({"building": "yes", "height": "tall"}, 7), 14.0)


if __name__ == "__main__":
    unittest.main()
