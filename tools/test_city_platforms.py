# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's platforms (tools/city_platforms.py, #715 step 4): python -P -E tools/test_city_platforms.py"""
import json
import os
import sys
import tempfile
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_platforms as C  # noqa: E402
from placement import Route  # noqa: E402


def plain(lat, lon):
    """A frame for the tests: a position's two numbers are its metres."""
    return lat, lon


def way(pts, **tags):
    return {"tags": {"railway": "platform", **tags}, "geometry": [{"lat": x, "lon": y} for x, y in pts]}


# two tracks 3 m apart, east and back west, y 0 and y 3; a route along each in its direction
EAST, WEST = [(0.0, 0.0), (400.0, 0.0)], [(400.0, 3.0), (0.0, 3.0)]
ROUTES = [(shapely.LineString(p), Route(p)) for p in (EAST, WEST)]
TRACKS = [shapely.LineString(EAST), shapely.LineString(WEST)]


class Platforms(unittest.TestCase):
    def test_the_routes_that_cover_every_track_run(self):
        routes = [{"shape": "b", "status": "covered", "edges": [[1, 1, 0, 9], [2, 1, 0, 9]]},
                  {"shape": "a", "status": "covered", "edges": [[1, 1, 0, 9], [2, 1, 0, 9], [3, 1, 0, 9]]},
                  {"shape": "c", "status": "covered", "edges": [[2, -1, 9, 0]]},      # the same edge the other way
                  {"shape": "d", "status": "covered", "edges": [[3, 1, 0, 9]]},       # nothing a and c have not
                  {"shape": "e", "status": "no track", "edges": [[7, 1, 0, 9]]}]
        self.assertEqual(C.covering(routes), ["a", "c"])
        self.assertEqual(C.covering([]), [])

    def test_a_routes_points_over_its_pieces(self):
        lines = [shapely.LineString([(0, 0), (10, 0)]), shapely.LineString([(20, 0), (10, 0)])]
        # edge 0 from its 2 m to its end, then edge 1 against its line from its end to its 4 m
        self.assertEqual(C.route_points(lines, [[0, 1, 2.0, 10.0], [1, -1, 10.0, 4.0]]), [(2.0, 0.0), (10.0, 0.0), (16.0, 0.0)])

    def test_osm_platforms_beside_a_track(self):
        ways = [way([(100, -3), (160, -3)], shelter="yes", width="2,5 m"),      # beside the east track
                way([(100, 40), (160, 40)]),                                      # 37 m off any track
                way([(200, -3), (260, -3)], subway="yes"),                        # a metro platform
                way([(300, -2), (360, -2), (360, -5), (300, -5), (300, -2)])]     # an area
        out = C.osm_platforms(ways, plain, TRACKS)
        self.assertEqual([(p["p"][0], p["area"], p["w"], p["shelter"]) for p in out],
                         [([100.0, -3.0], 0, 2.5, 1), ([300.0, -2.0], 1, 0, 0)])
        self.assertEqual(len(out[1]["p"]), 4)   # (an area's ring, its closing point dropped)

    def test_each_stop_on_the_platform_of_its_side_and_the_rest_marked(self):
        osm = C.osm_platforms([way([(100, -3), (160, -3)]),          # right of the east track
                               way([(100, 6), (160, 6)]),            # right of the west track
                               way([(162, -3), (170, -3)]),          # another OSM way of the first platform
                               way([(300, -3), (340, -3)])],         # no stop there
                              plain, TRACKS)
        stops = [{"id": "A", "name": "Stop", "code": "A", "q": [158.0, -1.5], "lines": ["9"]},
                 {"id": "B", "name": "Stop", "code": "B", "q": [102.0, 4.5], "lines": ["9"]},
                 {"id": "C", "name": "Far", "code": "A", "q": [390.0, -1.5], "lines": ["9"]}]   # no platform within reach
        out = C.platforms(osm, stops, ROUTES)
        self.assertEqual([(p.get("id"), p.get("twin", 0), p.get("unused", 0), p["fb"]) for p in out],
                         [("A", 0, 0, 0), ("B", 0, 0, 0), (None, 1, 0, 0), (None, 0, 1, 0), ("C", 0, 0, 1)])
        self.assertEqual(out[4]["p"], [[390.0, -1.5]])   # (PID's point stands for the platform OSM has not)

    def test_a_lines_platforms_against_the_citys(self):
        city = [{"p": [[0, 0], [9, 0]], "area": 0, "w": 0, "shelter": 0, "name": "A", "id": "1", "code": "A", "fb": 0},
                {"p": [[0, 5], [9, 5]], "area": 0, "w": 0, "shelter": 0, "name": "B", "id": "2", "code": "B", "fb": 0}]
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            mine = [{**city[0], "side": -1, "s0": 4.0},               # (where the line draws it: not compared)
                    {**city[1], "id": None, "unused": 1},             # the line saw no stop there
                    {"p": [[50, 0], [59, 0]], "name": "C"}]           # not the city's
            with open(os.path.join(root, "data", "line9.json"), "w", encoding="utf-8") as f:
                json.dump({"platforms": mine}, f)
            with open(os.path.join(root, "data", "line9.dtm.json"), "w", encoding="utf-8") as f:
                json.dump({}, f)                                      # (another file of the line: not read)
            (ln, total, same, differ, missing), = C.lines_check(city, root)
        self.assertEqual((ln, total, same, missing), ("9", 3, 1, ["C"]))
        self.assertEqual(differ, [("B", "B", {"id": (None, "2"), "unused": (1, None)})])


if __name__ == "__main__":
    unittest.main()
