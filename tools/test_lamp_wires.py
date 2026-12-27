# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which lamps hang on a wire over the street and which are left out of the roadway (tools/lamp_wires.py, #1089):
python -P -E tools/test_lamp_wires.py. No data needed: a street of made-up houses, 20 m from front to front."""
import os
import sys
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lamp_types as lt  # noqa: E402
import lamp_wires as lw  # noqa: E402

# the street along x, its middle y 0: pavements 3 m wide at the houses, a tram bed in the middle, an island at x 300 to 310
box = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]  # noqa: E731
AREAS = [{"c": c, "l": n, "r": r} for c, n, r in [
    ("road", 0, box(0, -7, 1000, -2)), ("road", 0, box(0, 2, 1000, 7)), ("tram", 0, box(0, -2, 1000, 2)),
    ("sidewalk", 0, box(0, 7, 1000, 10)), ("sidewalk", 0, box(0, -10, 1000, -7)), ("island", 0, box(300, -1, 310, 1)), ("road", 1, box(0, 30, 1000, 40))]]
HOUSES = [shapely.Polygon(box(0, 10, 600, 25)), shapely.Polygon(box(0, -25, 600, -10))]   # (from x 600 on the street has none)
SURFACES = lw.Surfaces(AREAS)


def decide(lamps, hooks=(), reading=None, photo=(), tracks=()):
    """`lamps`: (x, y) or (x, y, what else its point says)."""
    points = [{"id": f"l{i}", "xy": p[:2], "wall": False, "on": False} | (p[2] if len(p) > 2 else {}) for i, p in enumerate(lamps)]
    return lw.decide(points, SURFACES.inside([p["xy"] for p in points]), lw.Town(HOUSES, hooks, tracks), reading or {}, set(photo))


class Wires(unittest.TestCase):
    def test_how_far_inside_the_roadway(self):
        got = SURFACES.inside([(50, 0), (50, 6.5), (50, 5), (50, 8), (305, 0), (301.5, 1.4), (50, 35), (50, 20)])
        self.assertEqual([None if v is None else round(v, 2) for v in got], [3.0, 0.5, 2.0, None, None, 0.4, None, None])
        # (the bed and the lanes are one roadway; a pavement, an island, a road on a bridge and a yard are none)

    def test_a_hook_near_hangs_it_and_nothing_else_leaves_it_out(self):
        got = decide([(50, 0), (200, 0), (50, 8.5), (150, 6.4)], hooks=[(50, 10)])
        self.assertEqual(got[0], ("span", "hook", [50.0, -10.0, 50.0, 10.0, 0.5]))
        self.assertEqual(got[1], ("none", "roadway", None))
        self.assertNotIn(2, got)                                   # (on the pavement under the hook: the rules by place)
        self.assertNotIn(3, got)                                   # (0.6 m inside: a survey's slip, not a lamp in the road)
        self.assertEqual(decide([(50, 6.4)], hooks=[(50, 10)])[0][:2], ("span", "hook"))   # (with a hook it is one)

    def test_what_stands_by_a_support_or_a_house_stays(self):
        self.assertEqual(decide([(50, 0, {"on": True}), (200, 0, {"on": True})], hooks=[(50, 10)]), {})

    def test_the_reading_goes_first(self):
        words = {"l0": "gone", "l1": "stands", "l2": "span", "l3": "gone", "l4": "stands"}
        got = decide([(50, 0), (200, 0), (400, 8.5), (450, 8.5), (100, 0)], hooks=[(50, 10), (100, 10)], reading=words)
        self.assertEqual(got[0], ("none", "gone", None))
        self.assertNotIn(1, got)                                   # (a column the photo shows, on a strip the survey has not)
        self.assertEqual(got[2][:2], ("span", "read"))             # (over a pavement's edge)
        self.assertNotIn(3, got)                                   # (off the road: another rule's, #1546)
        self.assertEqual(got[4][:2], ("span", "hook"))             # (a hook over a reader's `arm`: 85 of 89 hang)

    def test_the_code_on_a_building_over_the_road(self):
        got = decide([(50, 1, {"wall": True}), (90, 9.8, {"wall": True}), (130, 6.4, {"wall": True})])
        self.assertEqual({i: v[:2] for i, v in got.items()}, {0: ("span", "wall")})

    def test_a_photographed_street(self):
        self.assertEqual(decide([(50, 0), (90, 0)], photo=[0])[0][:2], ("span", "photo"))

    def test_two_lamps_where_the_point_lies_at_a_third(self):
        self.assertEqual(decide([(50, 3)], hooks=[(50, 10)])[0][2], [50.0, -10.0, 50.0, 10.0, 0.35, 0.65])
        self.assertEqual(decide([(50, 1.5)], hooks=[(50, 10)])[0][2][4:], [0.575])
        # (both lamps in the archive, one of them twice: one record has the wire, the others are not drawn)
        got = decide([(50, 3), (50.8, -3.4), (49.6, 2)], hooks=[(50, 10)])
        self.assertEqual([got[i][1] for i in range(3)], ["hook", "same", "same"])
        self.assertEqual(got[0][2][4:], [0.33, 0.65])

    def test_no_column_in_a_tram_s_way_where_the_survey_has_no_street(self):
        track, lamps = [[(0, 16), (1000, 16)]], [(700, 17), (800, 17.8), (900, 16)]
        got = decide(lamps, reading={"l2": "stands"}, tracks=track)
        self.assertEqual(got, {0: ("none", "roadway", None)})      # (1.8 m off it may stand; so may one the photo shows)
        self.assertEqual(decide(lamps), {})

    def test_a_wire_runs_square_across_and_to_the_front_drawn(self):
        # (the hook 1 m inside the house as drawn, and one across)
        a = decide([(50, 3)], hooks=[(50.5, 11), (49.5, -10)])[0][2]
        self.assertEqual((a[1], a[3]), (-10.0, 10.0))
        self.assertLess(abs(a[0] - a[2]), 2.5)
        b = decide([(50, 0, {"wall": True})])[0][2]                # (no hook: the shortest way from house to house)
        self.assertEqual((abs(b[1]), abs(b[3]), b[0], b[2]), (10.0, 10.0, 50.0, 50.0))

    def test_no_house_to_tie_it_to(self):
        self.assertEqual(decide([(900, 0, {"wall": True})])[0], ("none", "nowire", None))

    def test_the_same_whatever_the_order(self):
        lamps, hooks = [(40 + 25 * i, (-1) ** i * 3) for i in range(12)], [(40 + 25 * i, (-1) ** i * 10) for i in range(12)]
        one, two = decide(lamps, hooks), decide(lamps, hooks[::-1])
        self.assertEqual(one, two)
        self.assertEqual({len(v[2]) for v in one.values()}, {6})

    def test_the_types_ask_first(self):
        f = {"groups": [
            {"kind": "light_on_pole", "id": ["a", "b", "c", "d"], "xy": [50, 0, 200, 0, 90, 8.5, 140, 0], "on": [None, None, None, "p"]},
            {"kind": "light_on_building", "id": ["w", "v"], "xy": [50.4, -0.4, 90, 0]}, {"kind": "catenary_pole", "id": ["p"], "xy": [140, 0.2]}]}
        roads = {"classes": ["primary"], "edges": {"xy": [[0, 0, 1000000, 0]], "cls": [0], "car": [1], "psv": [1], "level": [0]}}
        log = lt.assign(f, roads, [], [], (), (SURFACES, lw.Town(HOUSES, [(50, 10)]), {}))
        g, w, _ = f["groups"]
        self.assertEqual((g["lamp"], g["lampBy"]), (["span", "none", "crook:green", "crook:green"], ["hook", "roadway", "inner", "inner"]))
        self.assertEqual(g["wire"], [[50.0, -10.0, 50.0, 10.0, 0.5], None, None, None])
        self.assertEqual((g["mast"][3], g["heading"][0]), ([140, 0.2], None))
        self.assertEqual((w["lamp"], w["lampBy"]), (["none", "span"], ["same", "wall"]))   # (the first is the wire's own lamp again)
        self.assertEqual((log["span", "hook"], log["span", "wall"], log["wired"]), (1, 1, 2))
        self.assertIn("  on wires over the street: 2 lamps on 2 wires", lt.say(log))


if __name__ == "__main__":
    unittest.main(verbosity=1)
