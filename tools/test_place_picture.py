# SPDX-License-Identifier: AGPL-3.0-or-later
"""A picture of a place for review (tools/place_picture.py, #715): python -P -E tools/test_place_picture.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import place_picture as P  # noqa: E402


class Picture(unittest.TestCase):
    def test_the_city_frame_maps_north_up_onto_the_picture(self):
        px = P.to_px(100.0, 200.0, 50.0, w=1000)
        self.assertEqual(px(100.0, 200.0), (500.0, 500.0))   # (the centre)
        self.assertEqual(px(50.0, 250.0), (0.0, 0.0))        # (north-west, the top left)
        self.assertEqual(px(150.0, 150.0), (1000.0, 1000.0))

    def test_a_platform_names_the_routes_arriving_and_leaving_there(self):
        # (Sídliště Řepy: line 9 arrives at L and leaves from C, line 10 at B and from A; night line 99 as 9)
        mk = lambda ln, a, b: {"route": ln, "status": "covered", "stops": [[a, 0, 0], [b, 0, 0]]}  # noqa: E731
        routes = [mk("9", "X", "L"), mk("9", "C", "X"), mk("10", "Y", "B"), mk("99", "Z", "L"),
                  {"route": "10", "status": "no track", "stops": [["A", 0, 0], ["Y", 0, 0]]}]
        uses = P.platform_uses(routes, {})
        self.assertEqual(uses["L"], ["tram 9 arrives", "tram 99 arrives"])
        self.assertEqual(uses["C"], ["tram 9 leaves"])
        self.assertNotIn("A", uses)   # (a route the graph does not cover names none)
        self.assertEqual(P.platform_uses(routes, {}, {"9"})["L"], ["tram 9 arrives"])   # (--lines keeps its own)


if __name__ == "__main__":
    unittest.main()
