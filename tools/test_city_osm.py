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


if __name__ == "__main__":
    unittest.main()
