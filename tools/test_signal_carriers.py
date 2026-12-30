# SPDX-License-Identifier: AGPL-3.0-or-later
"""What carries each signal head (tools/signal_carriers.py, #1035): python -P -E tools/test_signal_carriers.py.

Made-up streets in metres: the tram runs along x at y = 0, its right is -y, its head expected at (5.5, -3.4). Then the
city's own file, where the data has it: no pole in a roadway or on a track without a source or a mark for review."""
import json
import math
import os
import sys
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import signal_carriers as sc  # noqa: E402

WAY = (0.0, 0.0, 1.0, 0.0, False)
TRACK = shapely.LineString([(-50, 0), (50, 0)])


def box(c, y0, y1, level=0):
    return (c, level, shapely.box(-50, y0, 50, y1))


# a street with the track in its middle: the road 8 m either side, the sidewalks behind the kerbs
STREET = [box("road", -8, 8), box("sidewalk", -12, -8), box("sidewalk", 8, 12)]
WIDE = [box("road", -40, 40)]


def tram(pole=(5.5, -3.4), src="rule", **more):
    return {"id": "t", "kind": "tram", "pole": list(pole), "poleSrc": src, **more}


def car(pole, src="rule", **more):
    return {"id": "c", "kind": "car", "pole": list(pole), "poleSrc": src, **more}


def walk(pole, stop, faces, src="rule"):
    return {"id": "w", "kind": "walk", "pole": list(pole), "poleSrc": src, "stop": list(stop), "faces": list(faces)}


def carrier(h, areas, tracks=(TRACK,), way=WAY, open_bed=None, roads=(), **points):
    return sc.Carriers(sc.Ground(areas, tracks, roads, open_bed), **points).of(h, way)


class Trams(unittest.TestCase):
    def test_over_a_lane_it_hangs_from_the_surveys_pole_at_the_kerb(self):
        c = carrier(tram(), STREET, signals=[(6.0, -8.9), (6.0, 8.9)])
        self.assertEqual((c["kind"], c["rule"], c["src"], c["pole"]), ("arm", "signalPole", "survey", [6.0, -8.9]))
        self.assertEqual((c["hang"], c["reach"], c["dir"], c["face"], c["h"]), ([6.0, -3.4], 5.5, 0, 270, sc.HIGH))

    def test_over_a_lane_with_no_surveyed_pole_the_rule_puts_one_behind_the_kerb(self):
        c = carrier(tram(), STREET)
        self.assertEqual((c["kind"], c["rule"], c["src"]), ("arm", "kerb", "rule"))
        self.assertAlmostEqual(c["pole"][1], -8 - sc.KERB_CLEAR, delta=sc.STEP + 0.01)
        self.assertAlmostEqual(c["hang"][1], -3.4, delta=0.01)

    def test_a_new_pole_beside_a_mast_is_that_mast(self):
        c = carrier(tram(), STREET, masts=[(6.2, -9.3, True)])
        self.assertEqual((c["kind"], c["rule"], c["pole"]), ("mast", "tractionMast", [6.2, -9.3]))
        self.assertIn("hang", c)

    def test_between_tracks_it_is_on_the_traction_mast(self):
        two = (TRACK, shapely.LineString([(-50, -6.8), (50, -6.8)]))
        c = carrier(tram(), WIDE, two, masts=[(7.0, -3.4, True)])
        self.assertEqual((c["kind"], c["rule"], c["src"], c["pole"]), ("mast", "tractionMast", "survey", [7.0, -3.4]))
        self.assertNotIn("hang", c)

    def test_an_arm_never_crosses_another_track(self):
        two = (TRACK, shapely.LineString([(-50, -6.0), (50, -6.0)]))
        c = carrier(tram(), STREET, two, signals=[(6.0, -8.9)])
        self.assertFalse(c.get("pole") == [6.0, -8.9], c)

    def test_on_a_platform_it_stands_where_it_is(self):
        c = carrier(tram(), [box("road", -40, -6), box("platform", -6, -1.7)])
        self.assertEqual((c["kind"], c["rule"], c["h"]), ("post", "stands", sc.LOW["tram"]))
        self.assertNotIn("pole", c)    # (its own `pole`: not said twice)

    def test_with_nothing_in_reach_it_is_marked_for_review(self):
        c = carrier(tram(), WIDE)
        self.assertEqual((c["kind"], c["rule"]), ("none", "review"))
        self.assertNotIn("pole", c)

    def test_a_new_pole_stands_on_an_open_bed_and_not_on_a_paved_one(self):
        street = [box("road", -40, -3), box("tram", -3, 3), box("road", 3, 40)]
        self.assertEqual(carrier(tram(), street)["rule"], "kerb")
        self.assertEqual(carrier(tram(), street, open_bed=lambda i, m: False)["rule"], "review")

    def test_a_surveys_pole_in_a_roads_area_stands_on_its_refuge(self):
        p = (6.0, -4.0)
        c = carrier(tram(p, "survey"), WIDE, signals=[p])
        self.assertEqual((c["kind"], c["rule"], c["src"]), ("post", "refuge", "survey"))

    def test_an_island_left_as_a_hole_in_the_road_carries_a_pole(self):
        isle = shapely.box(4, -4.5, 8, -2.5)
        c = carrier(tram(), [("road", 0, WIDE[0][2].difference(isle))])
        self.assertEqual((c["kind"], c["rule"]), ("post", "stands"))


class Facts(unittest.TestCase):
    def test_the_maintainers_pole_is_never_moved_where_one_may_stand(self):
        c = carrier(tram((9.0, -8.5), "fact"), STREET, signals=[(6.0, -8.9)])
        self.assertEqual((c["kind"], c["rule"], c["src"]), ("post", "stands", "fact"))
        self.assertNotIn("pole", c)

    def test_a_head_they_placed_over_the_road_stays_there_and_hangs(self):
        c = carrier(tram((6.0, -4.0), "fact"), STREET, signals=[(6.3, -8.7)])
        self.assertEqual((c["kind"], c["rule"], c["pole"], c["hang"]), ("arm", "signalPole", [6.3, -8.7], [6.0, -4.0]))
        c = carrier(tram((6.0, -4.0), "fact"), WIDE)
        self.assertEqual((c["kind"], c["rule"], c["src"]), ("post", "placed", "fact"))    # (their word over the rule's)

    def test_a_car_head_they_hung_keeps_its_arm_and_its_pole(self):
        c = carrier(car((5.0, -9.0), "fact", arm=[5.0, -4.5]), STREET, signals=[(5.0, -9.0)])
        self.assertEqual((c["kind"], c["src"], c["hang"], c["reach"]), ("arm", "fact", [5.0, -4.5], 4.5))


class CarsAndWalkers(unittest.TestCase):
    def test_a_car_head_in_the_lane_beside_the_kerb_stands_behind_it(self):
        street = [box("road", -4, 8), box("sidewalk", -9, -4)]
        c = carrier(car((4.6, -3.5)), street, tracks=())
        self.assertEqual((c["kind"], c["rule"]), ("post", "kerb"))
        self.assertAlmostEqual(c["pole"][1], -4.9, delta=sc.STEP + 0.01)

    # (a street 7 m to its right kerb and 5 m to its left one, the car's line at y = 0)
    CARS = [box("road", -7, 5), box("sidewalk", -9, -7), box("sidewalk", 5, 9)]
    LEFT = [box("road", -40, 5), box("sidewalk", 5, 9)]

    def test_on_a_two_way_street_a_car_head_never_takes_the_oncoming_cars_kerb(self):
        head = car((4.6, -4.0))
        c = carrier(head, self.LEFT, tracks=())
        self.assertEqual((c["kind"], c["rule"]), ("none", "review"))
        c = carrier(head, self.LEFT, tracks=(), way=(*WAY[:4], 2))    # (one way, two lanes: either kerb)
        self.assertEqual((c["kind"], c["rule"]), ("arm", "kerb"))
        self.assertGreater(c["pole"][1], 5.0)
        c = carrier(head, self.CARS, tracks=())
        self.assertEqual(c["kind"], "arm")
        self.assertLess(c["pole"][1], -7.0)
        self.assertLessEqual(c["hang"][1], -sc.OWN_LANE)    # (over its own lanes)

    def test_one_lane_one_way_has_a_post_and_two_an_arm(self):
        kinds = [carrier(car((4.6, -4.0)), self.CARS, tracks=(), way=(*WAY[:4], n))["kind"] for n in (1, 2)]
        self.assertEqual(kinds, ["post", "arm"])

    def test_the_surveys_signal_near_the_kerb_is_the_cars_pole_and_one_further_makes_a_doubt(self):
        c = carrier(car((4.6, -4.0)), self.CARS, tracks=(), signals=[(6.5, -9.5)])
        self.assertEqual((c["rule"], c["pole"]), ("signalPole", [6.5, -9.5]))
        self.assertNotIn("doubt", c)
        c = carrier(car((4.6, -4.0)), self.CARS, tracks=(), signals=[(6.5, 25.0)])
        self.assertEqual((c["rule"], c["doubt"]), ("kerb", 1))
        c = carrier(car((4.6, -4.0)), self.CARS, tracks=())
        self.assertEqual((c["kind"], "doubt" in c), ("arm", False))

    def test_a_doubtful_pole_is_a_plain_post_on_its_kerb_and_the_maintainers_head_keeps_its_arm(self):
        far = [(6.5, 25.0)]
        c = sc.Carriers(sc.Ground(self.CARS, []), signals=far)
        got = c.of(car((4.6, -4.0)), WAY)
        self.assertEqual((got["kind"], got["doubt"], got["h"]), ("post", 1, sc.LOW["car"]))
        self.assertFalse({"hang", "reach", "dir"} & set(got))
        self.assertLess(got["pole"][1], -7.0)
        self.assertEqual(c.hung, [])    # (nothing hangs there: the next head on an arm is not moved for it)
        got = carrier(car((4.6, -3.5), "fact", arm=[4.6, -3.5]), self.CARS, tracks=(), signals=far)
        self.assertEqual((got["kind"], got["doubt"], got["hang"]), ("arm", 1, [4.6, -3.5]))

    def test_a_verge_the_survey_left_out_carries_a_cars_pole_but_not_far_past_the_kerb(self):
        c = carrier(car((4.6, -4.0)), [box("road", -5, 5)], tracks=())
        self.assertEqual(c["rule"], "kerb")
        self.assertAlmostEqual(c["pole"][1], -5.9, delta=sc.STEP + 0.01)
        self.assertEqual(carrier(car((4.6, -3.0)), [box("road", -7, 5)], tracks=())["rule"], "review")

    def test_two_heads_on_one_arm_hang_apart(self):
        c = sc.Carriers(sc.Ground(STREET, [TRACK]), signals=[(6.0, -8.9)])
        a, b = (c.of({**tram(), "id": i}, WAY) for i in "ab")
        self.assertEqual(a.get("pole"), b.get("pole"))
        self.assertAlmostEqual(math.dist(a["hang"], b["hang"]), sc.HEAD_GAP, delta=0.02)
        self.assertLess(b["reach"], a["reach"])

    def test_a_mast_of_the_placements_rule_is_no_source(self):
        for sourced, src in ((True, "survey"), (False, "rule")):
            c = carrier(tram(), STREET, masts=[(6.2, -9.3, sourced)])
            self.assertEqual((c["rule"], c["src"]), ("tractionMast", src))

    def test_a_walkers_pole_goes_on_to_the_sidewalk_and_never_hangs(self):
        c = carrier(walk((0, -7), (0, -7), (0, 7)), STREET, tracks=())
        self.assertEqual((c["kind"], c["rule"]), ("post", "kerb"))
        self.assertLess(c["pole"][1], -8.0)
        self.assertNotIn("hang", c)
        self.assertEqual(c["face"], 0)    # (towards those who come from the other end)

    def test_a_walkers_head_with_no_refuge_is_on_the_far_side(self):
        c = carrier(walk((0, 3), (0, 3), (0, -7)), [box("road", -8, 14), box("sidewalk", 14, 18)], tracks=())
        self.assertEqual(c["rule"], "farSide")
        self.assertGreater(c["pole"][1], 14.0)

    def test_a_point_on_a_building_is_a_front(self):
        c = carrier(car((4.0, -12.5), "survey", poleKind=sc.WALL_SIGNAL), STREET, tracks=(), walls=[(4.0, -12.5)])
        self.assertEqual((c["kind"], c["rule"]), ("front", "front"))


class Where(unittest.TestCase):
    def test_blocked_on_a_track_and_in_a_road_by_the_survey_or_by_osms_lanes(self):
        g = sc.Ground(STREET, [TRACK])
        self.assertEqual([g.blocked((0, y)) for y in (1.0, -5, -9)], ["track", "road", None])
        # (no area within SURVEYED m: the road's own lanes speak, 3 m on its right and 6 m on its left)
        g = sc.Ground([], [], [(shapely.LineString([(-50, 0), (50, 0)]), 3.0, 6.0)])
        self.assertEqual([g.blocked((0, y)) for y in (-2.9, -3.1, 5.9, 6.1)], ["road", None, "road", None])

    def test_a_bridge_over_a_road_is_what_carries(self):
        g = sc.Ground([box("road", -8, 8), box("sidewalk", -6, -2, 1)], [])
        self.assertEqual((g.blocked((0, -4)), g.blocked((0, 0))), (None, "road"))

    def test_the_review_list_has_the_unused_signals_before_the_line_on_the_right(self):
        lost, other = {**tram(), "carrier": {"kind": "none"}}, {**tram((-20.0, -3.0)), "carrier": {"kind": "post"}}
        points = [(-8.0, -3.0), (-15.0, -4.0), (-20.0, -3.0), (-8.0, 3.0), (6.0, -3.0), (-40.0, -3.0)]
        (h, near), = sc.waiting([lost, other], [WAY, WAY], sc.Points(points))    # (used, left, past the line, too far)
        self.assertIs(h, lost)
        self.assertEqual([(q, on) for _, _, q, on in near], [(points[0], []), (points[1], [])])
        # (a walker's head stands on the first: it may be the tram's pole too, and the list says whose it is already)
        walk = {**tram(points[0]), "id": "walk", "kind": "walk", "carrier": {"kind": "post"}}
        (_, near), = sc.waiting([lost, other, walk], [WAY, WAY, WAY], sc.Points(points))
        self.assertEqual([(q, on) for _, _, q, on in near], [(points[0], ["walk"]), (points[1], [])])

    def test_the_review_list_is_strictly_before_the_line_and_knows_a_pole_to_the_centimetre(self):
        # (the cases of #1630: a car head's arm hangs from the first pole, not where the head is; at the line; 0.5 m past it)
        lost = tram(carrier={"kind": "none"})
        other = car((5.0, -3.0), carrier={"kind": "arm", "pole": [-8.0, -3.0]})
        points = [(-8.004, -3.003), (-8.01, -3.0), (0.0, -3.0), (0.5, -3.0)]
        (_, near), = sc.waiting([lost, other], [WAY, WAY], sc.Points(points))
        self.assertEqual([(q, on) for _, _, q, on in near], [(points[0], [other["id"]]), (points[1], [])])

    def test_the_check_counts_before_and_after_and_fails_on_what_nothing_accounts_for(self):
        g = sc.Ground(STREET, [TRACK])
        good, bad = tram(), {**tram(), "id": "bad"}
        good["carrier"] = sc.Carriers(g).of(good, WAY)
        bad["carrier"] = {"kind": "post", "rule": "kerb", "src": "rule", "pole": [5.5, -5.0], "h": 2.9, "face": 270}
        before, after, left = sc.check([good, bad], g)
        self.assertEqual((before["tram", "road"], after["tram", "road"], dict(left)), (2, 1, {"nothing": ["bad"]}))


class City(unittest.TestCase):
    def test_no_pole_of_the_citys_in_a_roadway_or_on_a_track(self):
        names = ("heads", "graph", "roads", "dtm", "styles")
        data = os.path.join(sc.ROOT, "data")
        if not all(os.path.exists(os.path.join(data, f"city.{n}.json")) for n in names):
            self.skipTest("no city's data")

        def load(n):
            with open(os.path.join(data, f"city.{n}.json"), encoding="utf-8") as fh:
                return json.load(fh)
        doc = load("heads")
        if not any("carrier" in h for h in doc["heads"]):
            self.skipTest("the heads were built before their carriers (#1035): the next data batch has them")
        import city_placement as cp
        import street_heads as sh
        net, R = cp.Net(load("graph")), sh.Graph(load("roads"))
        ground = sc.ground_of(load("dtm"), net, R, load("styles")["styles"])
        self.assertEqual([h["id"] for h in doc["heads"] if "carrier" not in h], [])
        before, after, left = sc.check(doc["heads"], ground)
        print(f"poles in a roadway or on a track: {sum(before.values())} before, {sum(after.values())} after "
              f"({', '.join(f'{len(v)} {k}' for k, v in sorted(left.items()))})")
        self.assertEqual(left.get("nothing", []), [])
        for h in doc["heads"]:
            c = h["carrier"]
            self.assertIn(c["kind"], sc.KINDS)
            if "hang" in c:
                self.assertAlmostEqual(math.dist(sc.pole_at(h), c["hang"]), c["reach"], delta=0.03)
                self.assertLessEqual(c["reach"], sc.FACT_REACH + sc.MAST_SHARE)
            self.assertFalse("hang" in c and h["kind"] == "walk", h["id"])
            self.assertFalse("hang" in c and "doubt" in c and h["poleSrc"] != "fact" and not h.get("arm"), h["id"])
            if h["kind"] == "car" and h["poleSrc"] not in ("fact", "survey") and c["kind"] != "none":
                x, y, hx, hy, lanes = sc.way_of(h, net, R)
                p = c.get("hang") or sc.pole_at(h)
                if not lanes:    # (a two-way street: over its own lanes, not the oncoming cars')
                    self.assertGreaterEqual((p[0] - x) * hy - (p[1] - y) * hx, -0.01, h["id"])


if __name__ == "__main__":
    unittest.main()
