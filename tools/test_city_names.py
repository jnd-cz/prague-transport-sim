# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_names.py: the streets along the tracks and the city's quarters by name (#1107). No data needed.

    python -P -E tools/test_city_names.py
"""
import sys
import unittest
from pathlib import Path

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_names as cn  # noqa: E402

XY = lambda lat, lon: (lon * 1000.0, lat * 1000.0)  # noqa: E731  (a degree a kilometre: the test's frame)


def way(name, pts, **tags):
    return {'type': 'way', 'tags': {'highway': 'residential', **({'name': name} if name else {}), **tags},
            'geometry': [{'lat': y / 1000.0, 'lon': x / 1000.0} for x, y in pts]}


class Streets(unittest.TestCase):
    TRACK = [shapely.LineString([(0, 0), (500, 0)])]

    def test_the_named_ways_within_reach_of_a_track_as_a_lines_roads_carry_them(self):
        got = cn.streets([way('Along', [(0, 10), (400, 10)]), way('Across', [(250, -300), (250, 300)]),
                          way('Far', [(0, 500), (400, 500)]), way(None, [(0, 20), (400, 20)]), way('One point', [(5, 5)])],
                         XY, self.TRACK)
        self.assertEqual([s['n'] for s in got], ['Along', 'Across'])
        self.assertEqual(got[0]['p'], [[0.0, 10.0], [400.0, 10.0]])

    def test_a_way_whose_points_are_all_far_but_which_passes_the_track_is_within_reach(self):
        got = cn.streets([way('Long', [(250, -2000), (250, 2000)])], XY, self.TRACK)
        self.assertEqual(len(got), 1)


class Places(unittest.TestCase):
    def test_the_quarters_named_and_nothing_else(self):
        node = lambda name, place, x, y: {'type': 'node', 'lat': y / 1000.0, 'lon': x / 1000.0, 'tags': {'place': place, **({'name': name} if name else {})}}  # noqa: E731
        got = cn.places([node('Libeň', 'suburb', 10, 20), node('Praha', 'city', 0, 0), node(None, 'quarter', 5, 5),
                         node('Balabenka', 'neighbourhood', 30, 40)], XY)
        self.assertEqual(got, [{'n': 'Balabenka', 'kind': 'neighbourhood', 'x': 30.0, 'y': 40.0}, {'n': 'Libeň', 'kind': 'suburb', 'x': 10.0, 'y': 20.0}])


if __name__ == '__main__':
    unittest.main()
