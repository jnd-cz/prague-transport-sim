# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/lamp_levels.py: where another level hides a lamp from the photo.  python -P -E tools/test_lamp_levels.py"""
import os
import sys
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import lamp_levels as Q  # noqa: E402


class Kinds(unittest.TestCase):
    def test_what_osm_ways_are(self):
        for tags, ring, want in (
                ({"highway": "primary", "bridge": "yes"}, False, "deck"), ({"man_made": "bridge"}, True, "deck"), ({"railway": "tram", "bridge": "viaduct"}, False, "deck"),
                ({"building": "roof"}, True, "roof"), ({"highway": "footway", "covered": "yes"}, False, "roof"),
                ({"highway": "footway", "tunnel": "building_passage"}, False, "passage"),
                ({"highway": "footway", "tunnel": "yes", "layer": "-1"}, False, "low"), ({"highway": "footway", "level": "-1"}, False, "low"),
                ({"highway": "trunk", "tunnel": "yes", "layer": "-2"}, False, None), ({"railway": "subway", "tunnel": "yes", "layer": "-1"}, False, None),
                ({"railway": "rail", "tunnel": "yes", "layer": "-1"}, False, None), ({"waterway": "stream", "tunnel": "culvert"}, False, None),
                ({"highway": "proposed", "bridge": "yes"}, False, None), ({"highway": "residential", "bridge": "no"}, False, None), ({"building": "yes"}, True, None)):
            self.assertEqual(Q.kind(tags, ring), want, tags)

    def test_a_ways_width(self):
        self.assertEqual([Q.half(t) for t in ({"width": "7,5 m"}, {"lanes": "4"}, {"highway": "trunk_link"}, {"highway": "footway"}, {"width": "?", "highway": "path"})],
                         [3.75, 6.5, 6.0, Q.WAY, Q.WAY])

    def test_the_surveys_areas(self):
        ring = [[0, 0, None], [9, 0, None], [9, 9, None], [0, 9, None]]
        over, water = Q.surveyed([{"c": c, "l": lv, "r": ring} for c, lv in (("road", 0), ("road", 1), ("roof", 1), ("tunnel", -2), ("underpass", -1), ("water", 0))])
        self.assertEqual([k for k, _, _ in over], ["deck", "roof", "low"])
        self.assertEqual(len(water), 1)


class Places(unittest.TestCase):
    def test_near_a_level_and_over_water(self):
        over = [("deck", shapely.box(0, 0, 40, 10), "bridge"), ("low", shapely.box(100, 0, 104, 50), "underpass"), ("roof", shapely.box(0, 0, 5, 5), "roof")]
        got = Q.levels([(20, 5), (20, 11.9), (20, 12.1), (35, 5), (105, 20), (2, 2), (60, 5)], over, [shapely.box(30, -50, 40, 50)])
        self.assertEqual(got, [("deck", "bridge"), ("deck", "bridge"), None, None, ("low", "underpass"), ("roof", "roof"), None])

    def test_nothing_there(self):
        self.assertEqual(Q.levels([(0, 0)], []), [None])


if __name__ == "__main__":
    unittest.main()
