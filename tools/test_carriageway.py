# SPDX-License-Identifier: AGPL-3.0-or-later
"""The carriageway's division (tools/carriageway.py, #556): one station's strips from plain numbers, a kerb along an
edge, the stations and what crosses them, an edge's record, the sample's classes and the score.
python -P -E tools/test_carriageway.py. No data needed."""
import json
import os
import sys
import tempfile
import unittest
import unittest.mock

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carriageway as C  # noqa: E402


def of(res, kind, d=None):
    return [s for s in res["strips"] if s[0] == kind and (d is None or s[1] == d)]


def covered(res, lo, hi):
    """The strips tile [lo, hi] with no overlap and no gap."""
    xs = sorted((s[3], s[4]) for s in res["strips"])
    ok = abs(xs[0][0] - lo) < 1e-6 and abs(xs[-1][1] - hi) < 1e-6
    return ok and all(abs(a[1] - b[0]) < 1e-6 for a, b in zip(xs, xs[1:]))


class Divide(unittest.TestCase):
    def test_a_two_way_street_shares_its_width_evenly(self):
        r = C.divide(-3.0, 3.0, [], 0, [0, 0], 4.5)
        self.assertEqual([(s[1], s[3], s[4]) for s in of(r, "drive")], [(1, 0.0, 3.0), (-1, -3.0, 0.0)])
        self.assertEqual((r["tram"], r["fit"], r["dropped"], r["narrow"]), (0, {1: 1, -1: 1}, 0, False))
        self.assertTrue(covered(r, -3, 3))

    def test_the_directions_part_by_their_lanes_not_at_osm_s_line(self):
        r = C.divide(-2.0, 7.0, [], 0, [2, 1], 4.0)
        self.assertEqual([s[3:5] for s in of(r, "drive", -1)], [(-2.0, 1.0)])
        self.assertEqual([s[3:5] for s in of(r, "drive", 1)], [(1.0, 4.0), (4.0, 7.0)])
        self.assertEqual([s[2] for s in of(r, "drive", 1)], [0, 1])   # (numbered from the driver's left)

    def test_a_lane_is_capped_and_the_rest_is_a_shoulder_at_the_kerb(self):
        r = C.divide(-6.0, 6.0, [], 0, [1, 1], 3.75)
        self.assertEqual([round(s[4] - s[3], 2) for s in of(r, "drive")], [3.75, 3.75])
        self.assertEqual(sorted((s[2], round(s[4] - s[3], 2)) for s in of(r, "shoulder")), [(-1, 2.25), (1, 2.25)])
        self.assertTrue(covered(r, -6, 6))
        # (under SHOULDER m left: the lanes take it)
        r = C.divide(-4.0, 4.0, [], 0, [1, 1], 3.75)
        self.assertEqual(of(r, "shoulder"), [])
        self.assertEqual([s[4] - s[3] for s in of(r, "drive")], [4.0, 4.0])

    def test_a_one_way_street_s_shoulders_lie_at_both_kerbs(self):
        r = C.divide(-4.0, 4.0, [], 1, [1, 0], 4.5)
        self.assertEqual([s[3:5] for s in of(r, "drive")], [(-2.25, 2.25)])
        self.assertEqual(len(of(r, "shoulder")), 2)
        back = C.divide(-2.0, 2.0, [], -1, [0, 0], 4.5)
        self.assertEqual([(s[1], s[3], s[4]) for s in of(back, "drive")], [(-1, -2.0, 2.0)])

    def test_fewer_lanes_fit_than_osm_counts(self):
        r = C.divide(-4.0, 4.0, [], 1, [4, 0], 4.0)
        self.assertEqual((r["fit"], r["dropped"]), ({1: 3}, 1))
        self.assertEqual(len(of(r, "drive")), 3)
        # (the edge's count held where it does not fit: narrow lanes, said)
        r = C.divide(-2.0, 2.0, [], 1, [1, 0], 4.0, force={1: 2})
        self.assertEqual([s[4] - s[3] for s in of(r, "drive")], [2.0, 2.0])
        self.assertTrue(r["narrow"])

    def test_a_narrow_two_way_street_is_one_lane_used_both_ways(self):
        r = C.divide(-2.0, 2.0, [], 0, [0, 0], 4.5)
        self.assertEqual(r["fit"], {0: 1})
        self.assertEqual([(s[1], s[2], s[3], s[4]) for s in of(r, "drive")], [(0, 0, -2.0, 2.0)])
        self.assertFalse(r["narrow"])
        # from SINGLE m a lane each way
        r = C.divide(-2.5, 2.5, [], 0, [0, 0], 4.5)
        self.assertEqual((r["fit"], r["narrow"]), ({1: 1, -1: 1}, False))
        # parking takes its strip first: 6.4 m with a 2 m strip leaves one lane
        self.assertEqual(C.divide(-3.2, 3.2, [], 0, [0, 0], 4.5, park=((0.0, None), (2.0, 1)))["fit"], {0: 1})
        # a one-way street never; nor a street with a track, which parts the directions
        self.assertEqual(C.divide(-1.5, 1.5, [], 1, [0, 0], 4.5)["fit"], {1: 1})
        self.assertEqual(C.divide(-2.0, 2.0, [0.0], 0, [0, 0], 4.5)["fit"], {1: 1, -1: 1})

    def test_the_edge_s_shape_holds_at_every_station(self):
        wide = C.divide(-3.5, 3.5, [], 0, [0, 0], 4.5, force={0: 1})     # one lane both ways on a wider station
        self.assertEqual([(s[1], s[4] - s[3]) for s in of(wide, "drive")], [(0, 4.5)])
        self.assertEqual(len(of(wide, "shoulder")), 2)
        tight = C.divide(-2.0, 2.0, [], 0, [0, 0], 4.5, force={1: 1, -1: 1})   # a lane each way on a narrow one
        self.assertEqual(([s[1] for s in of(tight, "drive")], tight["narrow"]), ([1, -1], True))
        tracked = C.divide(-2.0, 2.0, [0.0], 0, [0, 0], 4.5, force={0: 1})
        self.assertEqual(sorted(s[1] for s in of(tracked, "drive")), [-1, 1])
        self.assertEqual([(s[1], s[3], s[4]) for s in C.on_line("service", 0, [0, 0], {0: 1})], [(0, -1.375, 1.375)])

    def test_a_shoulder_lies_outside_the_cycle_lane(self):
        # (read on the orthophoto: a 6.7 m lane beside a cycle lane, the cap not applied)
        r = C.divide(0.0, 10.0, [], 1, [1, 0], 4.0, cyc=(1, 0), kerb=(False, True))
        self.assertEqual([s[3:5] for s in of(r, "drive")], [(0.0, 4.0)])
        self.assertEqual([s[3:5] for s in of(r, "cycle")], [(4.0, 5.5)])
        self.assertEqual([s[3:5] for s in of(r, "shoulder")], [(5.5, 10.0)])
        self.assertTrue(covered(r, 0, 10))

    def test_a_car_park_s_aisle_has_stalls_not_shoulders(self):
        r = C.divide(-7.0, 7.0, [], 0, [0, 0], 4.5)
        got = C.lot_parking(r["strips"], (-8.0, 9.0))
        self.assertEqual(sorted((s[0], s[2], C.src_of(s[5]), C.ORIENT[C.orient_of(s[5])]) for s in got if s[0] == "parking"),
                         [("parking", -1, 0, "parallel"), ("parking", 1, 0, "parallel")])
        self.assertEqual([s for s in got if s[0] == "shoulder"], [])
        self.assertIs(C.lot_parking(r["strips"], None), r["strips"])
        # OSM's aisle where the survey has no parking area: the same stalls, of OSM's tag
        got = C.lot_parking(r["strips"], None, True)
        self.assertEqual(sorted(C.SOURCES[C.src_of(s[5])] for s in got if s[0] == "parking"), ["osm tag", "osm tag"])
        self.assertEqual(C.class_of({"src": "s", "tram": 0, "lot": True, "strips": got}), "car park")

    def test_tracks_with_room_beside_them_are_reserved(self):
        r = C.divide(-7.0, 7.0, [-1.5, 1.5], 0, [1, 1], 3.75)
        self.assertEqual(r["tram"], C.TRAM.index("reserved"))
        self.assertEqual([s[3:5] for s in of(r, "tram")], [(-3.25, 3.25)])
        self.assertEqual([(s[1], s[3], s[4], s[5]) for s in of(r, "drive")], [(1, 3.25, 7.0, None), (-1, -7.0, -3.25, None)])
        self.assertTrue(covered(r, -7, 7))

    def test_tracks_with_no_room_beside_them_are_shared_each_way_on_its_track(self):
        r = C.divide(-4.5, 4.5, [-1.5, 1.5], 0, [1, 1], 3.75)
        self.assertEqual(r["tram"], C.TRAM.index("shared"))
        fwd, back = of(r, "drive", 1)[0], of(r, "drive", -1)[0]
        self.assertEqual((fwd[5], back[5]), ("1", "1"))
        self.assertAlmostEqual((fwd[3] + fwd[4]) / 2, 1.5)    # (on the right-hand track of its direction)
        self.assertAlmostEqual((back[3] + back[4]) / 2, -1.5)
        self.assertEqual(r["dropped"], 0)

    def test_a_second_lane_fits_beside_the_tracks_and_the_first_is_not_on_them(self):
        r = C.divide(-9.0, 9.0, [-1.5, 1.5], 0, [2, 2], 3.75)
        self.assertEqual(r["tram"], C.TRAM.index("reserved"))
        self.assertEqual(len(of(r, "drive", 1)), 2)
        # one fits beside, OSM counts two: the other on the rails
        r = C.divide(-6.5, 6.5, [-1.5, 1.5], 0, [2, 2], 3.75)
        self.assertEqual(r["tram"], C.TRAM.index("shared"))
        self.assertEqual([s[5] for s in of(r, "drive", 1)], ["1", None])   # (the driver's left lane is the rails')

    def test_a_one_way_road_s_tracks_divide_it_too(self):
        # (#840, Čechův most: the lanes are placed beside the tracks, not from the kerb through them)
        r = C.divide(-1.5, 6.0, [0.0], 1, [2, 0], 4.0, kerb=(False, True))
        self.assertEqual(r["tram"], C.TRAM.index("shared"))
        lanes = of(r, "drive", 1)
        self.assertEqual([s[5] for s in lanes], ["1", None])
        self.assertGreaterEqual(lanes[1][3], C.TRAM_HALF)

    def test_tram_spaces_merge_under_a_lane_apart(self):
        self.assertEqual(len(C.tram_spaces([-1.5, 1.5], -9, 9)), 1)
        self.assertEqual(len(C.tram_spaces([-4.0, 4.0], -9, 9)), 2)
        self.assertEqual(C.tram_spaces([0.0], -1.0, 9)[0][:2], (-1.0, 1.75))   # (cut to the share)

    def test_a_bed_beside_the_share_is_its_kind_when_no_track_is_in_it(self):
        self.assertEqual(C.divide(0.0, 7.0, [], 1, [2, 0], 3.75, bed=True)["tram"], C.TRAM.index("bed"))

    def test_parking_at_the_kerbs_is_a_strip_nobody_drives_on(self):
        r = C.divide(-5.0, 5.0, [], 0, [0, 0], 4.5, park=((2.0, 1), (4.5, 1)))
        self.assertEqual(sorted((s[2], s[3], s[4], s[5]) for s in of(r, "parking")), [(-1, -5.0, -3.0, 1), (1, 0.5, 5.0, 1)])
        # (3.5 m is left between them: one lane used both ways)
        self.assertEqual([(s[1], s[3], s[4]) for s in of(r, "drive")], [(0, -3.0, 0.5)])
        self.assertTrue(covered(r, -5, 5))

    def test_parking_leaves_room_to_drive(self):
        r = C.divide(-2.5, 2.5, [], 1, [1, 0], 4.5, park=((2.0, 3), (2.0, 3)))
        self.assertEqual(sum(s[4] - s[3] for s in of(r, "drive")), 3.0)
        self.assertEqual(len(of(r, "parking")), 1)   # (the second would leave 1 m to drive on: 0.5 m of it is no strip)

    def test_a_strip_under_the_minimum_is_no_strip(self):
        r = C.divide(-2.0, 2.0, [], 1, [1, 0], 4.5, park=((0.5, 1), (0.0, None)))
        self.assertEqual(of(r, "parking"), [])

    def test_a_row_of_parking_in_the_middle_parts_the_directions(self):
        r = C.divide(-7.0, 7.0, [], 0, [1, 1], 4.0, inner=[(-1.0, 1.5, 1)])
        self.assertEqual([(s[2], s[3], s[4]) for s in of(r, "parking")], [(0, -1.0, 1.5)])
        self.assertTrue(all(s[4] <= -1.0 + 1e-9 for s in of(r, "drive", -1)))
        self.assertTrue(all(s[3] >= 1.5 - 1e-9 for s in of(r, "drive", 1)))

    def test_a_cycle_lane_lies_at_its_direction_s_kerb(self):
        r = C.divide(-5.0, 5.0, [], 0, [1, 1], 4.0, cyc=(1, 0))
        self.assertEqual([(s[1], s[3], s[4]) for s in of(r, "cycle")], [(1, 3.5, 5.0)])
        # a contraflow lane on a one-way street: at the other kerb, ridden against it
        r = C.divide(-3.0, 3.0, [], 1, [1, 0], 4.5, cyc=(0, 5))
        self.assertEqual([(s[1], s[3], s[4]) for s in of(r, "cycle")], [(-1, -3.0, -1.5)])
        # no room for it beside a lane: none
        self.assertEqual(of(C.divide(-1.8, 1.8, [], 1, [1, 0], 4.5, cyc=(1, 0)), "cycle"), [])

    def test_a_dashed_cycle_strip_leaves_every_car_lane_a_narrow_one(self):
        # (OSM's soft_lane, kind 6: cars may run over it, so the lane beside it may be under MIN_LANE)
        r = C.divide(-1.9, 1.9, [], 1, [1, 0], 4.5, cyc=(6, 0))
        self.assertEqual([(s[1], round(s[3], 2), round(s[4], 2)) for s in of(r, "cycle")], [(1, 0.4, 1.9)])
        self.assertEqual([(round(s[3], 2), round(s[4], 2)) for s in of(r, "drive")], [(-1.9, 0.4)])
        r = C.divide(0.0, 6.0, [], 1, [2, 0], 4.5, cyc=(6, 0))     # (two lanes of 2.25 m)
        self.assertEqual((len(of(r, "drive")), len(of(r, "cycle")), r["dropped"]), (2, 1, 0))
        r = C.divide(0.0, 5.6, [], 1, [2, 0], 4.5, cyc=(6, 0))     # (no room for both and the strip: the lanes stay)
        self.assertEqual((len(of(r, "drive")), of(r, "cycle")), (2, []))

    def test_a_shoulder_is_not_put_at_a_limit_that_is_no_kerb_when_one_is(self):
        r = C.divide(0.0, 8.0, [], 1, [1, 0], 4.0, kerb=(False, True))
        self.assertEqual([(s[2], s[3], s[4]) for s in of(r, "shoulder")], [(1, 4.0, 8.0)])

    def test_the_cap_by_class(self):
        self.assertEqual(C.cap("primary", 0), 4.0)
        self.assertEqual(C.cap("primary_link", 1), 3.75)
        self.assertEqual(C.cap("residential", 3), 4.5)
        self.assertEqual(C.cap("motorway"), 3.75)


class Estimate(unittest.TestCase):
    def test_paragraph_25_by_the_width(self):
        both = dict(kerb=(True, True), sidewalk=(True, True), zone=False)
        self.assertEqual(C.estimate("residential", 0, 7.9, [], -3.95, 3.95, **both), (0.0, 0.0))
        self.assertEqual(C.estimate("residential", 0, 8.0, [], -4, 4, **both), (0.0, 2.0))    # one side: the right
        self.assertEqual(C.estimate("residential", 0, 10.0, [], -5, 5, **both), (2.0, 2.0))
        self.assertEqual(C.estimate("residential", 1, 5.0, [], -2.5, 2.5, **both), (0.0, 2.0))
        self.assertEqual(C.estimate("residential", 1, 7.0, [], -3.5, 3.5, **both), (2.0, 2.0))

    def test_not_on_other_classes_in_a_zone_or_without_a_sidewalk(self):
        both = dict(kerb=(True, True), sidewalk=(True, True))
        self.assertEqual(C.estimate("secondary", 0, 12, [], -6, 6, zone=False, **both), (0.0, 0.0))
        self.assertEqual(C.estimate("living_street", 0, 12, [], -6, 6, zone=False, **both), (0.0, 0.0))
        self.assertEqual(C.estimate("residential", 0, 12, [], -6, 6, zone=True, **both), (0.0, 0.0))
        self.assertEqual(C.estimate("residential", 0, 12, [], -6, 6, kerb=(True, True), sidewalk=(True, False), zone=False),
                         (2.0, 0.0))
        self.assertEqual(C.estimate("residential", 0, 12, [], -6, 6, kerb=(False, True), sidewalk=(True, True), zone=False),
                         (0.0, 2.0))

    def test_a_parked_car_keeps_from_the_rail(self):
        both = dict(kerb=(True, True), sidewalk=(True, True), zone=False)
        # tracks at ±1.5: a car at the kerb of a 12 m street ends 2.5 m from the axis, 1.8 m from the rail
        self.assertEqual(C.estimate("residential", 0, 12, [-1.5, 1.5], -6, 6, **both), (0.0, 0.0))
        self.assertEqual(C.estimate("residential", 0, 18, [-1.5, 1.5], -9, 9, **both), (2.0, 2.0))


class Along(unittest.TestCase):
    def test_a_mouth_takes_its_neighbours_median(self):
        got = C.smooth([4.0, 4.0, 19.75, 4.25, 4.0, 4.0])
        self.assertEqual(got.tolist(), [4.0, 4.0, 4.0, 4.25, 4.0, 4.0])

    def test_a_widening_of_three_stations_stays(self):
        v = [4.0, 4.0, 6.5, 6.5, 6.5, 4.0, 4.0]
        self.assertEqual(C.smooth(v).tolist()[2:5], [6.5, 6.5, 6.5])

    def test_a_kerb_not_read_is_filled(self):
        self.assertEqual(C.smooth([np.nan, 3.0, 3.0, np.nan, 3.0]).tolist(), [3.0] * 5)
        self.assertTrue(np.isnan(C.smooth([np.nan, np.nan])).all())

    def test_a_narrow_lane_beside_the_rails(self):
        # 2.25 m beside the tram's space: a narrow lane, not the rails (the maintainer: Zborovská's car lanes)
        wide = dict(lo=-7.0, hi=7.0, tracks=[-1.5, 1.5], oneway=0, lanes=[1, 1], widest=3.75)
        got = C.divide(**dict(wide, hi=5.5), force={1: 1, -1: 1})
        self.assertEqual(got["tram"], 2)
        self.assertTrue(got["narrow"])
        lane = [s for s in got["strips"] if s[0] == "drive" and s[1] == 1][0]
        self.assertEqual((lane[3], lane[4], lane[5]), (3.25, 5.5, None))
        self.assertEqual(C.divide(**dict(wide, hi=5.15), force={1: 1, -1: 1})["tram"], 3)   # (1.9 m: the rails)

    def test_a_lone_narrow_station_keeps_its_lane_beside_the_rails(self):
        wide = dict(lo=-7.0, hi=7.0, tracks=[-1.5, 1.5], oneway=0, lanes=[1, 1], widest=3.75)
        tight = dict(wide, hi=5.15)   # 1.9 m beside the space: the lane would go onto the rails
        count = {1: 1, -1: 1}
        args = {0: wide, 1: tight, 2: wide}
        res = {q: C.divide(**a, force=count) for q, a in args.items()}
        self.assertEqual([res[q]["tram"] for q in range(3)], [2, 3, 2])
        self.assertEqual(C.even([0, 1, 2], res, args, count), 1)
        self.assertEqual(res[1]["tram"], 2)
        # two such stations in a row are a narrow stretch: they stay shared
        args = {0: wide, 1: tight, 2: tight, 3: wide}
        res = {q: C.divide(**a, force=count) for q, a in args.items()}
        self.assertEqual(C.even([0, 1, 2, 3], res, args, count), 0)

    def test_lanes_about_osm_s_line(self):
        got = C.on_line("residential", 0, [0, 0])
        self.assertEqual([(s[1], s[3], s[4]) for s in got], [(1, 0.0, 2.75), (-1, -2.75, 0.0)])
        got = C.on_line("secondary", 1, [2, 0])
        self.assertEqual([(s[2], s[3]) for s in got], [(0, -3.25), (1, 0.0)])
        self.assertEqual(len(C.on_line("residential", 0, [0, 0], {1: 2, -1: 1})), 3)   # (the edge's count)

    def test_turn_lanes_listing_more_lanes_than_the_lanes_tag_counts(self):
        self.assertEqual(C.more_lanes([2, 0], {1: 3}), [3, 0])      # (lanes=2, turn:lanes=left|through|through)
        self.assertEqual(C.more_lanes([3, 0], {1: 2}), [3, 0])      # (fewer listed: the count stays)
        self.assertEqual(C.more_lanes([2, 1], {-1: 2}), [2, 2])
        self.assertEqual(C.more_lanes([0, 0], {1: 3}), [0, 0])      # (no count: the rules' own, both ways)
        self.assertEqual(C.more_lanes([2, 2], None), [2, 2])

    def test_a_bus_stop_s_kerb_has_a_bay_where_the_carriageway_has_room(self):
        none = ((0.0, None), (0.0, None))
        bay = (3.0, C.BAY_SRC + 10)
        # 19.3 m, one lane back and three ahead (Ohrada's western arm), a stop at each kerb: 3.3 m are left beside
        # four lanes of 4 m, so each kerb has its bay and the lanes 3.3 m each
        got = C.with_bays(none, {0, 1}, -11.4, 7.9, [], 0, [3, 1], 4.0)
        self.assertEqual(got, (bay, bay))
        res = C.divide(-11.4, 7.9, [], 0, [3, 1], 4.0, park=got)
        self.assertEqual([(s[3], s[4]) for s in of(res, "parking")], [(-11.4, -8.4), (4.9, 7.9)])
        self.assertEqual(len(of(res, "drive", 1)), 3)
        self.assertTrue(all(abs((s[4] - s[3]) - 13.3 / 4) < 0.01 for s in of(res, "drive")))
        self.assertEqual(C.SOURCES[C.src_of(got[0][1])], "bus stop")
        # a stop at one kerb only: the other keeps what it has
        self.assertEqual(C.with_bays(none, {1}, -11.4, 7.9, [], 0, [3, 1], 4.0), ((0.0, None), bay))
        # two lanes on 9.5 m: 1.5 m are left beside them at their widest, the bus stops in its lane; nor on 6 m one way
        self.assertEqual(C.with_bays(none, {1}, -4.75, 4.75, [], 0, [1, 1], 4.0), none)
        self.assertEqual(C.with_bays(none, {0}, -3.0, 3.0, [], 1, [1, 0], 4.5), none)
        # two lanes on 11 m: a bay of 3 m; with a stop at each kerb the second has 1.5 m left beside lanes of
        # 3.25 m: no bay of that
        self.assertEqual(C.with_bays(none, {1}, -5.5, 5.5, [], 0, [0, 0], 4.0), ((0.0, None), bay))
        self.assertEqual(C.with_bays(none, {0, 1}, -5.5, 5.5, [], 0, [1, 1], 4.0), (bay, (0.0, None)))
        # a kerb another source gives a strip keeps it, and its width counts against the other kerb's bay
        tsk = (2.0, 1 + 10)
        self.assertEqual(C.with_bays((tsk, (0.0, None)), {0, 1}, -6.5, 6.5, [], 0, [1, 1], 4.0), (tsk, bay))
        self.assertEqual(C.with_bays((tsk, (0.0, None)), {1}, -6.0, 6.0, [], 0, [1, 1], 4.0), (tsk, (0.0, None)))
        # the tram's space is not the lanes' room
        self.assertEqual(C.with_bays(none, {1}, -6.5, 6.5, [0.0], 0, [1, 1], 4.0), none)   # (13 m less 3.5 m)
        self.assertEqual(C.with_bays(none, {1}, -6.5, 6.5, [], 0, [1, 1], 4.0), ((0.0, None), bay))

    def test_a_stop_s_post_on_its_road_edge_and_its_bay_s_reach(self):
        # a street east along y = 0 (edge 5, both ways) and one north along x = 200 (edge 6, one way north)
        P = {5: np.array([[0.0, 0.0], [100.0, 0.0]]), 6: np.array([[200.0, 0.0], [200.0, 100.0]])}
        posts = np.array([[60.0, -7.0], [40.0, 6.0], [207.0, 50.0], [194.0, 50.0], [60.0, 300.0]])
        got = C.stops_on_edges(posts, P, {5: 0, 6: 1})
        # (right of a to b, the buses run east: 30 m before the post, 10 m past it; at the left kerb they run west)
        self.assertEqual(sorted(got[5]), [(40.0, 0, -6.0, 30.0, 70.0), (60.0, 1, 7.0, 30.0, 70.0)])
        # (a one-way street: both kerbs its way; the post far from any road is no edge's)
        self.assertEqual(sorted(got[6]), [(50.0, 0, -6.0, 20.0, 60.0), (50.0, 1, 7.0, 20.0, 60.0)])
        self.assertEqual(sum(len(v) for v in got.values()), 4)
        self.assertEqual(dict(C.stops_on_edges(None, P, {5: 0, 6: 1})), {})

    def test_the_timetable_s_bus_stops(self):
        import zipfile

        class Frame:
            def xy(self, lat, lon):
                return [v * 10 for v in lon], [v * 10 for v in lat]
        with tempfile.TemporaryDirectory() as d:
            z = os.path.join(d, "gtfs.zip")
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("routes.txt", "route_id,route_type\nT,0\nB,3\nO,11\n")
                f.writestr("trips.txt", "trip_id,route_id\nt1,T\nb1,B\no1,O\n")
                f.writestr("stop_times.txt", "trip_id,stop_id\nt1,S1\nb1,S2\nb1,S3\no1,S3\no1,S4\n")
                f.writestr("stops.txt", "stop_id,stop_lat,stop_lon\nS1,1,2\nS2,3,4\nS3,5,6\nS4,7,8\nS5,9,9\n")
            got = C.bus_stops(Frame(), z)
            self.assertEqual(got.tolist(), [[40.0, 30.0], [60.0, 50.0], [80.0, 70.0]])   # (the tram's stop and the unused one: no)
            self.assertIsNone(C.bus_stops(Frame(), os.path.join(d, "none.zip")))

    def test_a_way_s_lanes_by_the_maintainer_s_word_over_osm_s_tags(self):
        import osm_local
        ways = [{"id": 1, "tags": {"highway": "secondary", "turn:lanes:forward": "left|through"}},
                {"id": 2, "tags": {"highway": "primary", "oneway": "yes", "turn:lanes": "left|through|right"}},
                {"id": 4, "tags": {"highway": "residential"}}]
        with unittest.mock.patch.object(osm_local, "ways", lambda want, **k: [w for w in ways if want(w["tags"])]):
            self.assertEqual(C.turn_counts({}), {1: {1: 2}, 2: {1: 3}})
            # (a fact over a way's own tag, and one for a way OSM gives no turn lanes)
            facts = {1: {"turn:lanes:forward": "left|through|right"}, 4: {"turn:lanes:backward": "through|right"}}
            self.assertEqual(C.turn_counts(facts), {1: {1: 3}, 2: {1: 3}, 4: {-1: 2}})
        truth = {"roadLanes": {"facts": [{"way": 7, "tags": {"turn:lanes:forward": "left|through"}, "osm": {"lanes": "2"}}]}}
        with unittest.mock.patch.object(C, "load", lambda name: truth):
            self.assertEqual(C.lane_facts(), {7: {"turn:lanes:forward": "left|through"}})
        with unittest.mock.patch.object(C, "load", lambda name: {}):
            self.assertEqual(C.lane_facts(), {})


class Across(unittest.TestCase):
    def setUp(self):
        self.P = {0: np.array([[0.0, 0.0], [40.0, 0.0]]), 1: np.array([[0.0, 6.0], [40.0, 6.0]]),
                  2: np.array([[20.0, -30.0], [20.0, 30.0]])}
        self.st, self.where = C.stations(self.P, [0])
        self.cross = C.cross_lines(self.st)

    def test_stations_every_ten_metres_with_the_normal_to_the_right(self):
        self.assertEqual(self.st["s"].tolist(), [5.0, 15.0, 25.0, 35.0])
        self.assertEqual((self.st["nx"][0], self.st["ny"][0]), (0.0, -1.0))   # (heading east: the right is south)
        self.assertEqual(self.where, {0: (0, 4)})
        st, _ = C.stations({0: np.array([[0.0, 0.0], [4.0, 0.0]])}, [0])
        self.assertEqual(st["s"].tolist(), [2.0])   # (a short edge has one)

    def test_a_line_along_the_street_crosses_and_one_across_it_does_not(self):
        lines = [shapely.LineString(self.P[e]) for e in (0, 1, 2)]
        ia, ib, off, cos = C.crossings(self.st, self.cross, lines, np.zeros(4, dtype=int))
        self.assertEqual(sorted(set(ib.tolist())), [1])           # (not itself, not the street across)
        self.assertTrue(np.allclose(off, -6.0))                   # (north of an eastward edge: to its left)
        self.assertTrue(np.allclose(cos, 1.0))

    def test_a_polygon_s_reach_across_a_station(self):
        ia, ib, a, b = C.intervals(self.st, self.cross, [shapely.box(0, -5, 12, -3)])
        self.assertEqual((ia.tolist(), a.round(6).tolist(), b.round(6).tolist()), ([0], [3.0], [5.0]))

    def test_the_run_under_the_line(self):
        M = np.zeros((3, 161), dtype=np.uint8)
        M[0, 70:95] = 1          # the line (cell 80) on the run
        M[1, 90:100] = 1         # the run 2.5 m to the right: OSM's line drawn beside it
        M[2, 120:130] = 1        # 10 m away: not its carriageway
        lo, hi, on, _, _ = C.reach(M)
        self.assertEqual((lo.tolist(), hi.tolist(), on.tolist()), ([70, 90, -1], [94, 99, -1], [True, False, False]))


class Surface(unittest.TestCase):
    def test_cells_by_place(self):
        import zlib
        side = 8
        road = np.zeros((side, side), dtype=np.uint8)
        walk = np.zeros((side, side), dtype=np.uint8)
        road[0, 0] = 1      # the north-west cell
        walk[7, 7] = 1      # the south-east one
        blob = zlib.compress(np.packbits(road).tobytes() + np.packbits(walk).tobytes())
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.bin")
            with open(path, "wb") as f:
                f.write(blob)
            S = C.Surface({"cell": 4.0, "grid": 0.5, "side": side, "squares": [{"i": 2, "j": -1, "offset": 0, "bytes": len(blob)}]}, path)
            got = S.at(np.array([8.1, 11.9, 9.0, 30.0]), np.array([-0.1, -3.9, -2.0, 0.0]))
            self.assertEqual(got.tolist(), [1, 2, 0, 0])   # (the last: no square there)
            # (a platform the facts give takes the road's cells under it, no sidewalk's)
            meta = {"cell": 4.0, "grid": 0.5, "side": side, "squares": [{"i": 2, "j": -1, "offset": 0, "bytes": len(blob)}]}
            S = C.Surface(meta, path, cut=[shapely.box(8, -4, 12, 0)])
            self.assertEqual(S.at(np.array([[8.1, 11.9]]), np.array([[-0.1, -3.9]])).tolist(), [[0, 2]])

    def test_the_platforms_the_facts_give(self):
        truth = {"stopPlatforms": {"stops": [{"id": "line", "kind": "platform"}, {"id": "area", "kind": "platform"},
                                             {"id": "road", "kind": "street"}, {"id": "gone", "kind": "platform"}]}}
        stops = {"stops": [{"id": "line", "platform": 0}, {"id": "area", "platform": 1}, {"id": "road", "platform": 0}]}
        platforms = {"platforms": [{"p": [[0, 0], [0, 30]], "area": 0}, {"p": [[10, 0], [13, 0], [13, 20], [10, 20]], "area": 1}]}
        line, area = C.given_platforms(truth, stops, platforms)
        self.assertEqual(line.bounds, (-1.5, 0.0, 1.5, 30.0))
        self.assertEqual(area.area, 60.0)


class AsRead(unittest.TestCase):
    """A street divided as its picture was read (tools/street_reading.py)."""
    TWO = [("parking", 0, -6.4, -4.3, "kerb"), ("rails", -1, -4.3, 0.0, "rails"), ("rails", 1, 0.0, 4.2, "rails"), ("cycle", 1, 4.2, 5.6, "kerb")]

    def test_a_station_takes_the_strips_read(self):
        got = C.as_read(self.TWO, -6.0, 6.0, 0)
        self.assertEqual({(s[0], s[1], s[2]) for s in got["strips"]}, {("parking", 0, -1), ("cycle", 1, 0), ("drive", 1, 0), ("drive", -1, 0)})
        self.assertEqual((got["tram"], got["fit"]), (3, {1: 1, -1: 1}))
        self.assertEqual(got["strips"][0][3:5], (-6.0, -4.3))      # (the survey's kerb, 0.4 m from the read one)
        self.assertEqual(C.SOURCES[C.src_of(got["strips"][0][5])], "read")
        self.assertTrue(all(s[5] == "1" for s in got["strips"] if s[0] == "drive"))

    def test_a_track_cars_drive_on_keeps_its_space(self):
        got = C.as_read(self.TWO, -6.0, 6.0, 0, [-1.5, 1.5])
        self.assertTrue(any(s[0] == "tram" and s[3] < -1.5 < s[4] for s in got["strips"]))
        beside = [("drive", 1, 0.0, 3.0, "paint"), ("tram", 0, 3.0, 6.5, "kerb")]
        self.assertEqual(sum(s[0] == "tram" for s in C.as_read(beside, 0.0, 6.5, 1, [4.7])["strips"]), 1)   # (read already)

    def test_lanes_are_numbered_from_the_driver_s_left(self):
        read = [("drive", -1, -6.0, -3.0, "kerb"), ("drive", -1, -3.0, 0.0, "paint"), ("drive", 1, 0.0, 3.0, "paint"), ("bus", 1, 3.0, 6.0, "kerb")]
        got = {(s[0], s[1], s[2]): s[3] for s in C.as_read(read, -6.0, 6.0, 0)["strips"]}
        self.assertEqual(got, {("drive", -1, 1): -6.0, ("drive", -1, 0): -3.0, ("drive", 1, 0): 0.0, ("bus", 1, 1): 3.0})

    def test_a_lane_read_against_osm_s_one_way_is_the_tram_s_where_its_track_lies_in_it(self):
        # (picture 1050: tracks both ways in a one-way street, both read as lanes on the rails: cars have the one of their way)
        both = [("parking", 0, -6.0, -3.3, "kerb"), ("rails", -1, -3.3, 0.2, "rails"), ("rails", 1, 0.2, 3.6, "rails"), ("parking", 0, 3.6, 6.3, "kerb")]
        for lanes in (0, 1, 2):     # (whatever OSM counts)
            got = C.as_read(both, -6.0, 6.3, 1, [-1.5, 1.8], lanes)
            self.assertEqual([s[1:5] for s in got["strips"] if s[0] == "drive"], [(1, 0, 0.2, 3.6)])
            self.assertEqual((got["fit"], sum(s[0] == "parking" for s in got["strips"])), ({1: 1}, 2))
            self.assertTrue(any(s[0] == "tram" and s[3] < -1.5 < s[4] for s in got["strips"]))

    def test_a_lane_read_against_osm_s_one_way_is_a_second_one_along_only_where_osm_counts_it(self):
        two = [("drive", -1, -3.0, 0.0, "cars"), ("drive", 1, 0.0, 3.0, "cars")]
        self.assertEqual(C.as_read(two, -3.0, 3.0, 1, lanes=2)["fit"], {1: 2})
        for lanes in (0, 1, 3):
            self.assertIsInstance(C.as_read(two, -3.0, 3.0, 1, lanes=lanes), str)
        self.assertEqual(C.as_read([("drive", -1, 0.0, 3.0, "cars")], 0.0, 3.0, 1)["fit"], {1: 1})   # (all of them turned: one lane is one)

    def test_where_the_reading_does_not_hold(self):
        self.assertIsInstance(C.as_read([("drive", 1, 0.0, 3.0, "kerb"), ("drive", 1, 3.0, 6.0, "kerb")], 0.0, 6.0, 0), str)   # (one way on a two-way road)
        self.assertIsInstance(C.as_read([("drive", 1, 0.0, 3.0, "cut")], 0.0, 3.0, 1), str)
        self.assertIsInstance(C.as_read([("drive", 1, 0.0, 3.2, "kerb")], 0.0, 1.9, 1), str)     # (no room for it in the share)
        self.assertIsInstance(C.as_read([("tram", 0, 0.0, 7.0, "kerb")], 0.0, 7.0, 1), str)
        self.assertEqual(C.as_read([("drive", 1, 0.0, 3.0, "kerb")], 0.0, 3.0, 0)["fit"], {0: 1})   # (one lane both ways)
        narrow = [("drive", 0, -2.0, 2.4, "guess")]     # (Harantova off Karmelitska: read between the walls, its mouth 8.5 m wide)
        self.assertIsInstance(C.as_read(narrow, -3.1, 5.4, 0, past=True), str)
        self.assertEqual(C.as_read(narrow, -3.1, 5.4, 0)["fit"], {0: 1})               # (beside a row the reader saw that street)
        self.assertEqual(C.as_read(narrow, -2.5, 3.0, 0, past=True)["fit"], {0: 1})    # (no wider there: the same street)
        self.assertEqual(C.as_read(narrow, -3.1, 5.4, 1, past=True)["fit"], {1: 1})

    def test_a_lane_no_street_has_is_refused(self):
        one = lambda *lanes: C.as_read([("drive", 1, a, b, "paint") for a, b in lanes], lanes[0][0], lanes[-1][1], 1)   # noqa: E731
        self.assertIsInstance(one((0.0, 2.1)), str)                    # (under READ_LANE)
        self.assertIsInstance(one((0.0, 3.0), (3.0, 3.9)), str)
        self.assertIsInstance(one((0.0, 7.2)), str)                    # (over READ_WIDE)
        self.assertEqual(one((0.0, 2.3), (2.3, 9.0))["fit"], {1: 2})

    def test_a_guess_deep_shade_and_a_very_wide_lane_have_half_a_voice(self):
        trust = lambda b=3.0, basis="paint", dark=0.0: C.as_read([("drive", 1, 0.0, b, basis)], 0.0, b, 1, dark=dark)["read"]   # noqa: E731
        self.assertEqual((trust(), trust(basis="guess"), trust(dark=0.5), trust(b=6.5)), (1.0, 0.5, 0.5, 0.5))

    def test_between_two_rows_the_edges_run_on(self):
        rows = [[10, [["drive", 1, 0.0, 3.0, "paint"]]], [30, [["drive", 1, 1.0, 4.0, "paint"]]]]
        self.assertEqual(C.between(rows, 20)[0][0][2:4], [0.5, 3.5])
        rows[1][1].append(["cycle", 1, 4.0, 5.5, "paint"])
        rows[1].append(0.7)                                        # (its share in the shade)
        self.assertEqual((len(C.between(rows, 19)[0]), C.between(rows, 19)[1]), (1, 0.0))    # (other strips: the nearer row's)
        self.assertEqual((len(C.between(rows, 21)[0]), C.between(rows, 21)[1]), (2, 0.7))
        self.assertIsNone(C.between(rows, 45))

    def test_a_picture_s_strips_in_the_station_s_frame(self):
        doc = {"pictures": [{"line": [[0, 0], [0, 40]], "rows": [[20, [["drive", 1, 0.0, 3.0, "paint"], ["cycle", 1, 3.0, 4.5, "kerb"]]]]}]}
        r = C.Read(doc)
        self.assertEqual(r.at(1.0, 20.0, 1.0, 0.0, -1.0, 3.5)[0], [("drive", 1, -1.0, 2.0, "paint"), ("cycle", 1, 2.0, 3.5, "kerb")])
        self.assertEqual(r.at(1.0, 20.0, -1.0, 0.0, -3.5, 1.0)[0], [("cycle", -1, -3.5, -2.0, "kerb"), ("drive", -1, -2.0, 1.0, "paint")])
        self.assertIsNone(r.at(1.0, 20.0, 0.0, 1.0, -1.0, 3.5))    # (a street across it)
        self.assertIsNone(r.at(1.0, 20.0, 1.0, 0.0, -1.0, 17.2))   # (the share goes past the picture: 1.0 + 17.2 m)
        self.assertIsNotNone(r.at(1.0, 20.0, 1.0, 0.0, -1.0, 17.0))


class AlongRead(unittest.TestCase):
    """An edge with its stations' readings in (`along_read`): one count of lanes along it."""

    def edge(self, n, width, seen, count=None, told=None, lanes=(1, 0), oneway=1):
        """The edge's n stations of a one-way street `width` m wide, by the rules, with seen: {station: its lanes' edges}."""
        args = [dict(lo=0.0, hi=width, tracks=[], oneway=oneway, lanes=lanes, widest=4.5) for _ in range(n)]
        res = [C.divide(**a) for a in args]
        count = count or res[0]["fit"]
        read = {}
        for q, (edges, *more) in seen.items():
            kind, basis = (*more, "drive", "paint")[:2] if len(more) != 1 else (more[0], "paint")
            strips = [(kind if i and kind == "bus" else "drive", 1, a, b, basis) for i, (a, b) in enumerate(zip(edges, edges[1:]))]
            read[q] = C.as_read(strips, 0.0, width, oneway)
            self.assertIsInstance(read[q], dict)
        out, count, buses, note, _ = C.along_read(list(range(n)), read, res, args, count, told)
        self.assertEqual(set(out), set(range(n)))
        self.assertEqual({tuple(sorted(r["fit"].items())) for r in out.values()}, {tuple(sorted(count.items()))})   # (whatever comes: one count)
        self.assertEqual({sum(s[0] == "drive" for s in r["strips"]) for r in out.values()}, {sum(count.values())})
        return out, count, buses, note
    TWO, ONE = [0.0, 3.2, 6.4], [0.0, 6.4]

    def test_the_count_most_readings_have_is_the_edge_s(self):
        out, count, _, _ = self.edge(9, 6.4, {q: (self.TWO,) for q in (1, 2, 3, 5, 6)})
        self.assertEqual(count, {1: 2})
        self.assertEqual([bool(out[q].get("read")) for q in range(9)], [False, True, True, True, False, True, True, False, False])

    def test_a_lane_read_at_one_or_two_stations_is_no_lane(self):
        out, count, _, note = self.edge(9, 6.4, {**{q: (self.ONE,) for q in range(9)}, 4: (self.TWO,), 5: (self.TWO,)})
        self.assertEqual(count, {1: 1})
        self.assertEqual((note["another count than the edge's"], bool(out[4].get("read"))), (2, False))

    def test_a_few_stations_read_do_not_turn_the_rules_count(self):
        self.assertEqual(self.edge(9, 6.4, {0: (self.TWO,), 1: (self.TWO,)})[1], {1: 1})
        self.assertEqual(self.edge(3, 6.4, {0: (self.TWO,)})[1], {1: 2})

    def test_a_guess_has_half_a_voice(self):
        seen = {0: (self.TWO, "drive", "guess"), 1: (self.TWO, "drive", "guess"), 2: (self.TWO, "drive", "guess"), 3: ([0.0, 6.0],), 4: ([0.0, 6.0],)}
        self.assertEqual(self.edge(5, 6.0, {q: ([min(x, 6.0) for x in v[0]], *v[1:]) for q, v in seen.items()})[1], {1: 1})

    def test_the_rules_stay_where_a_station_not_read_has_no_room(self):
        args = [dict(lo=0.0, hi=w, tracks=[], oneway=1, lanes=(1, 0), widest=4.5) for w in (6.4, 6.4, 3.4)]
        res = [C.divide(**a) for a in args]
        two = C.as_read([("drive", 1, 0.0, 3.2, "paint"), ("drive", 1, 3.2, 6.4, "paint")], 0.0, 6.4, 1)
        out, count, _, note, _ = C.along_read([0, 1, 2], {0: two, 1: two}, res, args, {1: 1})
        self.assertEqual((count, [r["fit"] for r in out.values()]), ({1: 1}, [{1: 1}] * 3))
        self.assertEqual(note["edges whose read count has no room at a station not read: the rules' kept"], 1)

    def test_a_lane_for_both_ways_is_not_forced_on_a_mouth_that_refused_it(self):
        # (the third review's point 3: 8.5, 5.2 and 5.2 m, a lane each way by the rules, 5.2 m read as one lane for both)
        widths = (8.5, 5.2, 5.2)
        args = [dict(lo=-w / 2, hi=w / 2, tracks=[], oneway=0, lanes=(1, 1), widest=4.5) for w in widths]
        res = [C.divide(**a) for a in args]
        self.assertEqual([r["fit"] for r in res], [{1: 1, -1: 1}] * 3)
        one = [("drive", 0, -2.6, 2.6, "kerb")]
        got = [C.as_read(one, a["lo"], a["hi"], 0, past=q == 0) for q, a in enumerate(args)]
        self.assertEqual(got[0], C.WIDER)
        read = {q: r for q, r in enumerate(got) if isinstance(r, dict)}
        final = lambda wider, read=read: C.along_read([0, 1, 2], read, res, args, {1: 1, -1: 1}, None, 3, (), None, 2, wider)   # noqa: E731
        lanes = lambda out: [sorted((s[1], round(s[3], 2), round(s[4], 2)) for s in out[q]["strips"] if s[0] == "drive") for q in range(3)]   # noqa: E731
        out, count, _, note, _ = final({0})
        self.assertEqual(count, {1: 1, -1: 1})
        self.assertEqual(lanes(out), [[(-1, -4.25, 0.0), (1, 0.0, 4.25)]] + [[(-1, -2.6, 0.0), (1, 0.0, 2.6)]] * 2)
        self.assertFalse(any(s[0] == "shoulder" for r in out.values() for s in r["strips"]))
        self.assertEqual(note["edges read as one lane for both ways with a mouth a lane wider: the rules' count kept"], 1)
        # (without the refusal the two that were taken win: one lane of 4.5 m and two shoulders on the mouth)
        out, count, _, _, _ = final(())
        self.assertEqual((count, [w[2] - w[1] for w in lanes(out)[0]]), ({0: 1}, [4.5]))
        # (a junction's own picture of that mouth with one lane for both is an answer of its own)
        out, count, _, _, _ = final({0}, {**read, 0: C.as_read(one, -4.25, 4.25, 0)})
        self.assertEqual(count, {0: 1})

    def test_the_maintainer_s_count_goes_before_every_reading(self):
        # (Ohrada's western arm: three lanes named, and pictures that show one)
        out, count, _, note = self.edge(6, 9.6, {q: ([0.0, 3.2, 9.6],) for q in range(6)}, told={1: 3}, lanes=(3, 0))
        self.assertEqual((count, note["another count than the maintainer's"]), ({1: 3}, 6))
        self.assertFalse(any(r.get("read") for r in out.values()))
        out, count, _, _ = self.edge(6, 9.6, {q: ([0.0, 3.0, 6.0, 9.6],) for q in range(6)}, told={1: 3}, lanes=(3, 0))
        self.assertTrue(count == {1: 3} and all(r["read"] for r in out.values()))      # (one that agrees gives the places)

    def test_the_fact_s_lanes_a_way(self):
        self.assertEqual(C.told_lanes({7: {"turn:lanes:forward": "left|through|right"}, 8: {"surface": "sett"}}), {7: {1: 3}})
        facts = C.load("truth.json")["roadLanes"]["facts"]
        turns = {f["way"] for f in facts if any(k.startswith("turn:lanes") for k in f["tags"])}
        self.assertEqual(set(C.told_lanes()), turns)               # (every count of the maintainer's is one a reading is held to)
        for f in facts:
            self.assertTrue(f["way"] in turns or {"bus:lanes", "busway:right"} & set(f["tags"]), f["id"])   # (and no fact goes unread)

    def test_a_bus_lane_by_the_maintainer_s_word_over_osm_s_tags(self):
        import osm_local
        osm = {"highway": "tertiary", "oneway": "yes", "lanes": "2", "bus:lanes": "|designated", "busway:right": "lane"}
        ways = [{"id": 1, "tags": osm, "geometry": []}, {"id": 2, "tags": osm, "geometry": []}]
        fact = {1: {"bus:lanes": "yes|yes", "busway:right": "no"}}
        with unittest.mock.patch.object(osm_local, "ways", lambda want, **k: [w for w in ways if want(w["tags"])]), \
                unittest.mock.patch.object(osm_local, "relations", lambda want, **k: []):
            self.assertEqual(C.osm_tags(None, facts={})[0], {1: {"bus": {1: [1]}}, 2: {"bus": {1: [1]}}})
            self.assertEqual(C.osm_tags(None, facts=fact)[0], {2: {"bus": {1: [1]}}})
            with unittest.mock.patch.object(C, "lane_facts", lambda: fact):
                self.assertEqual(C.osm_tags(None)[0], {2: {"bus": {1: [1]}}})      # (data/truth.json's, unless told otherwise)

    def test_a_lane_is_a_bus_lane_all_along_or_not_at_all(self):
        self.assertEqual(self.edge(6, 6.4, {**{q: (self.TWO, "bus") for q in range(4)}, 4: (self.TWO,)})[2], {(1, 1)})
        self.assertEqual(self.edge(6, 6.4, {**{q: (self.TWO,) for q in range(4)}, 4: (self.TWO, "bus")})[2], set())

    def test_osm_s_bus_lane_at_the_kerb_is_not_a_second_one_beside_a_read_one(self):
        strips = [("drive", 1, 0, 0.0, 3.0, None), ("drive", 1, 1, 3.0, 6.0, None), ("bus", 1, 2, 6.0, 9.0, None)]
        self.assertEqual([C.bus_lane(s, {1: "kerb"}, {1: 3}, strips)[0] for s in strips], ["drive", "drive", "bus"])


class Pocket(unittest.TestCase):
    """Lanes that begin along an edge before its junction, as the readings show them (`pocket`, `along_read`)."""

    def seen(self, counts, trust=1.0):
        return {q: (k, trust) for q, k in enumerate(counts) if k}

    def test_the_count_grows_once_before_the_junction(self):
        self.assertEqual(C.pocket(self.seen([1, 1, 1, 1, 1, 2, 2, 2, 2]), 1, 9), (5, 1, 2))
        self.assertEqual(C.pocket(self.seen([2, 2, 2, 2, 1, 1, 1, 1, 1]), -1, 9), (5, 1, 2))     # (the other way: from its own start)
        self.assertIsNone(C.pocket(self.seen([2, 2, 2, 2, 1, 1, 1, 1, 1]), 1, 9))                # (fewer lanes at the junction)
        self.assertIsNone(C.pocket(self.seen([1] * 9), 1, 9))

    def test_no_lane_of_one_or_two_stations(self):
        self.assertIsNone(C.pocket(self.seen([1] * 7 + [2] * 2), 1, 9))
        self.assertIsNone(C.pocket(self.seen([1, 1, 1, 2, 2, 1, 1, 1, 1]), 1, 9))
        self.assertEqual(C.pocket(self.seen([1] * 6 + [2] * 3), 1, 9), (6, 1, 2))
        self.assertIsNone(C.pocket(self.seen([1] * 6 + [2, 0, 0]), 1, 9))                        # (nor of one reading)

    def test_the_readings_of_a_side_agree(self):
        self.assertIsNone(C.pocket(self.seen([1, 2, 1, 2, 1, 2, 2, 1, 2, 2]), 1, 10))
        self.assertEqual(C.pocket(self.seen([1, 1, 1, 2, 1, 1, 2, 2, 2, 2]), 1, 10), (6, 1, 2))  # (one of six otherwise)

    def test_a_street_narrower_just_past_the_junction_behind_has_no_lanes_that_begin(self):
        self.assertIsNone(C.pocket(self.seen([1, 1, 2, 2, 2, 2, 2, 2]), 1, 8))
        self.assertIsNone(C.pocket(self.seen([2, 2, 2, 2, 2, 2, 1, 1]), -1, 8))

    def test_the_junction_s_mouth_is_not_asked(self):
        self.assertEqual(C.pocket(self.seen([2] * 8 + [3, 3, 3, 3, 2, 2]), 1, 14), (8, 2, 3))    # (-2423,-7564, arm A)

    def test_the_junction_s_reading_goes_before(self):
        self.assertIsNone(C.pocket(self.seen([1, 1, 1, 1, 1, 2, 2, 2, 2]), 1, 9, asked=1))
        self.assertEqual(C.pocket(self.seen([1, 1, 1, 1, 1, 2, 2, 2, 2]), 1, 9, asked=2), (5, 1, 2))

    def edge(self, lanes, d=1, told=None, leads=(1,), widths=None, bus=()):
        """A one-way street: lanes: per station its lanes' edges as read (None: not read), the road from the first to the last."""
        n = len(lanes)
        side = lambda q: next(lanes[x] for x in sorted(range(n), key=lambda x: abs(x - q)) if lanes[x])   # noqa: E731
        args = [dict(lo=(widths or {}).get(q, side(q))[0], hi=(widths or {}).get(q, side(q))[-1], tracks=[], oneway=d, lanes=(1, 0), widest=4.5) for q in range(n)]
        res = [C.divide(**a) for a in args]
        read = {q: C.as_read([("bus" if (q, i) in bus else "drive", d, a, b, "paint") for i, (a, b) in enumerate(zip(v, v[1:]))], v[0], v[-1], d) for q, v in enumerate(lanes) if v}
        self.assertTrue(all(isinstance(r, dict) for r in read.values()), read)
        return C.along_read(list(range(n)), read, res, args, res[0]["fit"], told, n, leads)

    ONE, LEFT, RIGHT = [0.0, 3.4], [-3.2, 0.0, 3.4], [0.0, 3.4, 6.6]

    def test_a_left_turn_s_lane_begins_and_the_lane_beside_it_runs_on(self):
        out, count, _, note, pockets = self.edge([self.ONE] * 5 + [None] + [self.LEFT] * 4)
        self.assertEqual((count, note["edges where lanes begin before the junction, as read"]), ({1: 1}, 1))
        self.assertEqual([r["fit"][1] for r in map(out.get, range(10))], [1] * 6 + [2] * 4)
        self.assertEqual(pockets, {1: ({6, 7, 8, 9}, 1, 1, 2)})
        # (by the edge's own numbers the lane that runs on is one lane, nowhere a step across, and the turn lane is number 0)
        to = {q: {s[2]: s[3:5] for s in C.numbered(C.numbered(r["strips"], q, pockets), q, pockets, back=True) if s[0] == "drive"} for q, r in out.items()}
        self.assertEqual([to[q][1] for q in range(10)], [(0.0, 3.4)] * 10)
        self.assertEqual([0 in to[q] for q in range(10)], [False] * 6 + [True] * 4)

    def test_a_right_turn_s_lane_and_the_way_against_the_edge(self):
        self.assertEqual(self.edge([self.ONE] * 5 + [self.RIGHT] * 4)[4], {1: ({5, 6, 7, 8}, 0, 1, 2)})
        _, _, _, _, pockets = self.edge([self.LEFT] * 4 + [self.ONE] * 5, d=-1, leads=(-1,))       # (its driver's right is the smaller offset)
        self.assertEqual(pockets, {-1: ({0, 1, 2, 3}, 0, 1, 2)})
        self.assertEqual(self.edge([self.RIGHT] * 4 + [self.ONE] * 5, d=-1, leads=(-1,))[4], {-1: ({0, 1, 2, 3}, 1, 1, 2)})

    def test_only_before_a_junction_and_never_against_the_maintainer(self):
        for more in ({"leads": ()}, {"told": {1: 1}}):
            out, count, _, _, pockets = self.edge([self.ONE] * 5 + [self.RIGHT] * 4, **more)
            self.assertEqual((pockets, {r["fit"][1] for r in out.values()}), ({}, {count[1]}))

    def test_no_room_no_lane(self):
        lanes = [self.ONE] * 5 + [self.RIGHT] * 3 + [None]
        self.assertEqual(self.edge(lanes)[4], {1: ({5, 6, 7, 8}, 0, 1, 2)})
        out, count, _, note, pockets = self.edge(lanes, widths={8: [0.0, 3.4]})
        self.assertEqual((pockets, len({r["fit"][1] for r in out.values()})), ({}, 1))
        self.assertEqual(note["edges with lanes read as beginning before the junction, but no room for them: one count kept"], 1)

    def test_a_bus_lane_is_the_same_lane_past_the_turn_lane_s_beginning(self):
        out, _, buses, _, pockets = self.edge([self.RIGHT] * 5 + [[-3.2, 0.0, 3.4, 6.6]] * 4, bus={(q, 1) for q in range(5)} | {(q, 2) for q in range(5, 9)})
        self.assertEqual((buses, pockets[1][1:]), ({(1, 1)}, (1, 2, 3)))


class NoLine(unittest.TestCase):
    """A road no line parts, read as a lane each way, on a street OSM has one-way (#556)."""
    HALVES = [("drive", -1, -2.9, 0.1, "guess"), ("drive", 1, 0.1, 3.0, "kerb"), ("parking", 0, 3.0, 5.0, "cars")]

    def test_it_is_one_lane_the_way_osm_says(self):
        for way in (1, -1):
            got = C.as_read(self.HALVES, -3.0, 5.0, way, lanes=1)
            self.assertEqual(got["fit"], {way: 1})
            self.assertEqual([(s[0], s[3], s[4]) for s in got["strips"]], [("parking", 3.0, 5.0), ("drive", -3.0, 3.0)])

    def test_a_line_between_them_or_two_lanes_in_osm_leave_it_refused_or_two(self):
        painted = [(*s[:4], "paint") for s in self.HALVES[:2]]
        self.assertEqual(C.as_read(painted, -3.0, 3.0, 1, lanes=1), "a lane read against OSM's one way")
        self.assertEqual(C.as_read(self.HALVES[:2], -3.0, 3.0, 1, lanes=2)["fit"], {1: 2})
        self.assertEqual(C.as_read(self.HALVES[:2], -3.0, 3.0, 0, lanes=1)["fit"], {-1: 1, 1: 1})


class Mouths(unittest.TestCase):
    """A street's readings with its junctions' readings (#1505) at its ends."""
    def lanes(self, n, by=0.0):
        w = 10 / n
        return C.as_read([("drive", 1, -5 + w * i + by * (0 < i), -5 + w * (i + 1) + by * (i + 1 < n), "paint") for i in range(n)], -5.0, 5.0, 1)

    def test_a_short_street_is_all_stop_line(self):
        read, taken, same, more = C.with_mouths({0: self.lanes(2), 1: self.lanes(2)}, {2: self.lanes(3)}, {1: 2}, 3)
        self.assertEqual((sorted(read), taken, same, more), ([2], 1, 0, 0))
        self.assertTrue(read[2]["mouth"])
        read, taken, same, more = C.with_mouths({0: self.lanes(2), 1: self.lanes(2)}, {8: self.lanes(3)}, {1: 2}, 9)
        self.assertEqual((sorted(read), taken, same, more), ([0, 1], 0, 0, 1))

    def test_where_both_agree_the_street_s_stays(self):
        street = {8: self.lanes(2)}
        read, taken, same, _ = C.with_mouths(street, {8: self.lanes(2, by=0.5)}, {1: 2}, 9)
        self.assertEqual((taken, same), (0, 1))
        self.assertIs(read[8], street[8])        # (and no `mouth`: its parking is the street's reader's)
        read, taken, same, _ = C.with_mouths(street, {8: self.lanes(2, by=2.0)}, {1: 2}, 9)
        self.assertEqual((taken, same), (1, 0))

    def test_the_strips_in_the_station_s_frame(self):
        # (north-going street, its line drawn southwards: the junction's "in" runs against it)
        places = [(0.0, 95.0 - 10 * q, -1.0, 0.0) for q in range(10)]
        m = {"at": (0.0, 96.0), "guessed": 0, "lanes": [["drive", "out", (-3.0, 96.0), 3.0, "paint", ""], ["rails", "in", (2.0, 96.0), 3.4, "rails", "none"]]}
        q, strips = C.at_mouth(m, -1, places)
        self.assertEqual((q, [(s[0], s[1], round(s[2], 2), round(s[3], 2)) for s in strips]), (0, [("rails", -1, -3.7, -0.3), ("drive", 1, 1.5, 4.5)]))
        self.assertIsNone(C.at_mouth({**m, "guessed": 1}, -1, places))
        self.assertIsNone(C.at_mouth({**m, "at": (0.0, 120.0)}, -1, places))


class Fewer(unittest.TestCase):
    """What it takes before readings take away a lane that OSM tags (`along_read`)."""

    def count(self, seen, rule, tagged, n=6):
        """The count of a one-way street of n stations: seen {station: (lanes read, trust)}, the rules' lanes, OSM's."""
        lanes = lambda k: [("drive", 1, 10.0 * i / k, 10.0 * (i + 1) / k, "paint") for i in range(k)]   # noqa: E731
        args = [dict(lo=0.0, hi=10.0, tracks=[], oneway=1, lanes=(rule, 0), widest=5.0) for _ in range(n)]
        res = [C.divide(**a) for a in args]
        read = {q: {**C.as_read(lanes(k), 0.0, 10.0, 1), "read": t} for q, (k, t) in seen.items()}
        return C.along_read(list(range(n)), read, res, args, {1: rule}, None, n, (), None, tagged)[1][1]

    def test_one_station_may_add_a_lane_and_not_take_one_away(self):
        self.assertEqual(self.count({0: (3, 1.0)}, 2, 2, n=2), 3)
        self.assertEqual(self.count({0: (2, 1.0)}, 3, 3, n=2), 3)          # (Milady Horákové: one of three stations, two lanes and one built)
        self.assertEqual(self.count({0: (2, 1.0), 1: (2, 1.0)}, 3, 3, n=2), 2)
        self.assertEqual(self.count({0: (2, 1.0)}, 3, 0, n=2), 2)          # (OSM tags none: the rules' count is no evidence)

    def test_a_toss_up_is_the_tag_s(self):
        self.assertEqual(self.count({0: (2, 1.0), 1: (2, 1.0), 2: (2, .5), 3: (3, 1.0), 4: (3, .5)}, 3, 3), 3)        # (2.5 of 4)
        self.assertEqual(self.count({0: (2, 1.0), 1: (2, 1.0), 2: (2, 1.0), 3: (3, 1.0)}, 3, 3), 2)
        self.assertEqual(self.count({0: (2, 1.0), 1: (2, .5), 2: (2, .5), 3: (3, .5), 4: (3, .5), 5: (3, .5), 6: (2, 1.0)}, 3, 3, n=7), 3)   # (Vinohradská
        #                                                    e29109, there one lane against two: just two thirds, and the photo has the two over most of it)
        self.assertEqual(self.count({0: (3, 1.0), 1: (3, 1.0), 2: (3, .5), 3: (2, 1.0), 4: (2, .5)}, 2, 2), 3)        # (one more needs no such majority)


class RunOn(unittest.TestCase):
    """A station not read beside one that was (`run_on`, READ_ON)."""

    A = {"lo": -5.0, "hi": 5.0, "tracks": [0.0]}
    STRIPS = [("parking", 0, -1, -5.0, -3.0, 6), ("drive", 1, 0, -3.0, 0.5, "1"), ("bus", 1, 1, 0.5, 5.0, None)]

    def test_the_strips_move_with_the_road_and_end_at_its_sides(self):
        got = C.run_on(self.STRIPS, self.A, {"lo": -4.6, "hi": 5.6, "tracks": [0.3]})
        self.assertEqual([(s[0], round(s[3], 2), round(s[4], 2)) for s in got], [("parking", -4.6, -2.5), ("drive", -2.5, 1.0), ("drive", 1.0, 5.6)])

    def test_another_road_takes_none(self):
        for b in ({"lo": -4.0, "hi": 5.0, "tracks": [0.0]}, {"lo": -5.0, "hi": 5.0, "tracks": []}, {"lo": -5.0, "hi": 5.0, "tracks": [1.0]}):
            self.assertIsNone(C.run_on(self.STRIPS, self.A, b))

    def test_only_near_a_reading(self):
        n = 9
        args = [dict(lo=0.0, hi=9.0, tracks=[], oneway=1, lanes=(2, 0), widest=5.0) for _ in range(n)]
        res = [C.divide(**a) for a in args]
        read = {0: C.as_read([("parking", 0, 0.0, 2.2, "cars"), ("drive", 1, 2.2, 5.4, "paint"), ("drive", 1, 5.4, 9.0, "paint")], 0.0, 9.0, 1)}
        out, _, _, note, _ = C.along_read(list(range(n)), read, res, args, {1: 2}, None, n)
        self.assertEqual([any(s[0] == "parking" for s in out[q]["strips"]) for q in range(n)], [q <= C.READ_ON for q in range(n)])
        self.assertEqual(note["edges' stations between two read or beside one: its division run on"], C.READ_ON)
        self.assertFalse(any(out[q].get("read") for q in range(1, n)))      # (they are not counted as read)

    def beside(self, park, mouth, own=0.0):
        """Six stations of a 9 m one-way street with parking `own` m wide by the rules, the first read with `park` m of it."""
        args = [dict(lo=0.0, hi=9.0, tracks=[], oneway=1, lanes=(2, 0), widest=5.0, park=((own, 1 if own else None), (0.0, None))) for _ in range(6)]
        res = [C.divide(**a) for a in args]
        mid = (park + 9.0) / 2
        strips = [("parking", 0, 0.0, park, "cars")] * (park > 0) + [("drive", 1, park, mid, "paint"), ("drive", 1, mid, 9.0, "paint")]
        read = {0: {**C.as_read(strips, 0.0, 9.0, 1), **({"mouth": True} if mouth else {})}}
        out, _, _, note, _ = C.along_read(list(range(6)), read, res, args, {1: 2}, None, 6)
        for q in range(4, 6):       # (past READ_ON of the reading: always the rules')
            self.assertEqual(out[q]["strips"], res[q]["strips"])
        own_kept = [out[q]["strips"] == res[q]["strips"] for q in range(1, 4)]
        self.assertEqual(len(set(own_kept)), 1)
        return own_kept[0], note["edges' stations beside a junction's reading with other parking: their own division kept"]

    def test_a_junction_s_reading_takes_no_parking_away_beside_it_and_brings_none(self):
        self.assertEqual(self.beside(0.0, mouth=True, own=2.0), (True, 3))
        self.assertEqual(self.beside(2.2, mouth=True), (True, 3))
        self.assertEqual(self.beside(2.2, mouth=True, own=2.0), (False, 0))    # (as many strips: its lanes run on)
        self.assertEqual(self.beside(0.0, mouth=False, own=2.0), (False, 0))   # (the street's own reader wrote parking down)


class City:
    """A street of 100 m in the build itself: 10 m of road round OSM's line, no tracks, no survey, no parking."""
    cell, sq = 0.5, set()

    def at(self, x, y):
        import numpy as np
        return (np.abs(y) < 5.0).astype("uint8")


class Wired(unittest.TestCase):
    """What `build` hands on, on a synthetic street read with three lanes where the maintainer's fact names two."""

    def inputs(self, counts=(3, 3, 3, 3), **more):
        E = {"a": [0], "b": [1], "way": [77], "length": [100000], "xy": [[0, 0, 100000, 0]], "cls": [0], "oneway": [1], "lanes": [[2, 0]], "level": [0],
             "car": [1], "psv": [0], "bike": [0], "cyc": [[0, 0]], "contra": [0]}
        read = C.Read({"pictures": [{"n": 1, "line": [[0, 0], [100, 0]], "length": 100.0, "readers": 1, "rows":
                                     [[y, [["drive", 1, 10 * i / k - 5, 10 * (i + 1) / k - 5, "paint", "asphalt"] for i in range(k)], 0.0] for y, k in zip((12.0, 36.0, 60.0, 84.0), counts)]}]})
        return {"R": {"edges": E, "classes": ["secondary"], "junctions": []}, "G": {"edges": {"xy": []}}, "surface": City(), "survey": ([], []), "tags": {},
               "osm_areas": [], "tsk": None, "mk": None, "bus_stops": None, "paint": None, "read": read, "told": {}, **more}

    def built(self, **more):
        edges, _, _, extra = C.build(self.inputs(**more), log=lambda *_: None)
        return {s[2] for s in edges[0]["strips"] if s[0] == C.KINDS.index("drive")}, extra["heuristics"]

    def test_the_maintainer_s_count_reaches_the_readings(self):
        lanes, _ = self.built()
        self.assertEqual(lanes, {0, 1, 2})
        lanes, heur = self.built(told={77: {1: 2}})
        self.assertEqual(lanes, {0, 1})
        self.assertGreater(heur["not divided as read: another count than the maintainer's"], 0)

    def test_the_lanes_that_begin_before_a_junction_are_built_only_when_asked_for(self):
        inp = self.inputs(counts=(2, 2, 3, 3))
        E = inp["R"]["edges"]
        for k in E:        # (a second edge on from the first: its end is no dead end)
            E[k] = E[k] + ([1] if k == "a" else [2] if k == "b" else [[100000, 0, 100000, 0]] if k == "xy" else [78] if k == "way" else E[k])
        for on in (False, True):
            edges, _, _, extra = C.build(inp, log=lambda *_: None, turn_lanes=on)
            part = [s for s in edges[0]["strips"] if s[0] == C.KINDS.index("drive") and None in s[3]]
            said = extra["heuristics"].get("edges read with lanes that begin before the junction, not built (--turn-lanes, #1508)", 0)
            self.assertEqual((len(part), said), (1, 0) if on else (0, 1))

    def mouth(self, *lanes, guessed=0, d=1):
        """A junction's reading 4 m before the street's end: lanes (kind, way, from, to) across it, from its right."""
        x = 96.0 if d > 0 else 4.0
        return {(0, d): {"at": (x, 0.0), "guessed": guessed, "lanes": [[k, w, (x, -(a + b) / 2), b - a, "paint", "none"] for k, w, a, b in lanes]}}

    def middles(self, **more):
        edges, _, _, extra = C.build(self.inputs(**more), log=lambda *_: None)
        s = [s for s in edges[0]["strips"] if s[0] == C.KINDS.index("drive")]
        at = lambda v, q: v[q] if len(v) > 1 else v[0]   # noqa: E731
        return [[(at(x[3], q) + at(x[4], q)) / 200 for x in s if at(x[3], q) is not None] for q in range(edges[0]["n"])], extra["heuristics"]

    def test_a_junction_s_reading_goes_before_the_street_s_at_the_stop_line(self):
        self.assertEqual([len(q) for q in self.middles(counts=(2, 2, 2, 2))[0]], [2] * 10)
        got, heur = self.middles(counts=(2, 2, 2, 2), mouths=self.mouth(("drive", "in", -5, -2), ("drive", "in", -2, 5)))
        self.assertEqual(heur["streets' ends taken as the junction's picture was read"], 1)
        self.assertLess(got[9][0], got[4][0] - 0.2)      # (its place at the end, the street's own further back)
        self.assertEqual({len(q) for q in got}, {2})

    def test_a_lane_more_at_the_stop_line_is_not_carried_along_the_street(self):
        got, heur = self.middles(counts=(2, 2, 2, 2), mouths=self.mouth(("drive", "in", -5, -1.7), ("drive", "in", -1.7, 1.7), ("drive", "in", 1.7, 5)))
        self.assertEqual({len(q) for q in got}, {2})
        self.assertEqual(heur["streets' ends with a lane more in the junction's reading than along the street: not built (#1508)"], 1)

    def test_a_junction_s_guess_is_not_taken_and_the_maintainer_goes_before_it(self):
        three = (("drive", "in", -5, -1.7), ("drive", "in", -1.7, 1.7), ("drive", "in", 1.7, 5))
        _, heur = self.middles(counts=(2, 2, 2, 2), mouths=self.mouth(("drive", "in", -5, 5), guessed=1))
        self.assertNotIn("streets' ends taken as the junction's picture was read", heur)
        got, heur = self.middles(counts=(3, 3, 3, 3), told={77: {1: 2}}, mouths=self.mouth(*three))
        self.assertEqual({len(q) for q in got}, {2})

    def test_a_narrow_street_s_one_lane_does_not_reach_its_wide_mouth_through_the_edge_s_count(self):
        class Mouth(City):      # (a two-way street of 5.2 m whose first 20 m are 8.5 m wide)
            def at(self, x, y):
                import numpy as np
                return (np.abs(y) < np.where(x < 20, 4.2, 2.6)).astype("uint8")

        def strips(first):
            inp = self.inputs()
            inp["R"]["edges"].update(oneway=[0], lanes=[[1, 1]])
            row = lambda x: [x, [["drive", 0, -2.6, 2.6, "kerb", "asphalt"]], 0.0]   # noqa: E731
            pic = {"n": 1, "line": [[0, 0], [100, 0]], "length": 100.0, "readers": 1, "rows": [row(x) for x in (first, 36.0, 60.0, 84.0)]}
            edges, _, _, extra = C.build({**inp, "surface": Mouth(), "read": C.Read({"pictures": [pic]})}, log=lambda *_: None)
            at = lambda v, q: v[q] if len(v) > 1 else v[0]   # noqa: E731
            return [sorted((C.KINDS[s[0]], s[1], at(s[3], q), at(s[4], q)) for s in edges[0]["strips"] if at(s[3], q) is not None)
                    for q in range(edges[0]["n"])], extra["heuristics"]
        got, heur = strips(18.0)            # (the mouth's two stations lie before the picture's first row)
        self.assertEqual(heur["not divided as read: " + C.WIDER], 2)
        self.assertEqual(heur["edges read as one lane for both ways with a mouth a lane wider: the rules' count kept"], 1)
        self.assertEqual([[(k, d) for k, d, *_ in q] for q in got], [[("drive", -1), ("drive", 1)]] * 10)
        self.assertTrue(all(b - a > 350 for _, _, a, b in got[0]))
        got, _ = strips(5.0)                # (a reader who saw the mouth and one lane there is believed)
        self.assertEqual({d for q in got for k, d, *_ in q if k == "drive"}, {0})

    def test_a_build_without_the_maintainer_s_facts_stops(self):
        with self.assertRaises(KeyError):
            C.build({k: v for k, v in self.inputs().items() if k != "told"}, log=lambda *_: None)

    def test_a_city_s_division_without_its_sources_is_refused_wherever_it_is_written(self):
        real, C.sources_missing = C.sources_missing, lambda root=None: ["raw/street-reading/readings.json.gz"]
        try:
            for args in ([], ["--out", "x.json"], ["--no-write"]):
                with self.assertRaisesRegex(SystemExit, "readings.json.gz"):
                    C.main(args)
        finally:
            C.sources_missing = real


class Record(unittest.TestCase):
    def test_an_edge_s_strips_by_identity_with_null_where_absent(self):
        a = [("drive", 1, 0, 0.0, 3.0, None), ("parking", 0, 1, 3.0, 5.0, 1 + 10 * 2)]   # (TSK's, angled)
        b = [("drive", 1, 0, 0.0, 3.5, "1")]
        share = {"lim": [0.0, 5.0], "median": []}
        rec = C.edge_record(7, [0, 1], ["s", "o"], [0, 3], [share, None], [a, b])
        self.assertEqual((rec["e"], rec["n"], rec["src"], rec["tram"]), (7, 2, "so", "03"))
        self.assertEqual(rec["kerb"], [[0, None], [500, None]])
        self.assertEqual(rec["strips"], [[0, 1, 0, [0, 0], [300, 350], "-1"], [3, 0, 1, [300, None], [500, None], "1-", "a-"]])

    def test_a_bus_lane_by_osm_s_tags(self):
        strips = [("drive", 1, 0, 0.0, 3.0, None), ("drive", 1, 1, 3.0, 6.0, None), ("drive", -1, 0, -3.0, 0.0, None)]
        kinds = lambda bus: [C.bus_lane(s, bus, {}, strips)[0] for s in strips]   # noqa: E731
        self.assertEqual(kinds({1: "kerb"}), ["drive", "bus", "drive"])
        self.assertEqual(kinds({1: [0]}), ["bus", "drive", "drive"])
        self.assertEqual(kinds({-1: "kerb"}), ["drive", "drive", "drive"])   # (a street's only lane that way stays)
        self.assertEqual(kinds({1: "all", -1: "all"}), ["bus", "bus", "bus"])
        self.assertEqual(C.bus_lane(strips[1], {1: [1]}, {}, strips, {1: [1]})[5], "t")   # (taxis too, by taxi:lanes)
        self.assertIsNone(C.bus_lane(strips[1], {1: [1]}, {}, strips, {1: [0]})[5])

    def test_a_tsk_section_s_orientation_from_its_depth_and_stalls(self):
        self.assertEqual(C.ORIENT[C.orient_tsk(2.2 * 60, 60, 10)], "parallel")       # under 3 m deep
        self.assertEqual(C.ORIENT[C.orient_tsk(5.0 * 25, 25, 10)], "perpendicular")  # from 4.9 m deep
        self.assertEqual(C.ORIENT[C.orient_tsk(4.6 * 72.7, 72.7, 18)], "angled")     # 4.0 m a stall
        self.assertEqual(C.ORIENT[C.orient_tsk(4.0 * 30, 30, 10)], "perpendicular")  # 3 m a stall
        self.assertEqual(C.ORIENT[C.orient_tsk(4.0 * 30, 30, 0)], "angled")          # no count: by the depth
        self.assertEqual((C.src_of(21), C.orient_of(21)), (1, 2))

    def test_the_city_s_file_is_not_built_without_tsk_s_layers_or_the_paint(self):
        with tempfile.TemporaryDirectory() as root:
            miss = C.sources_missing(root)
            self.assertEqual(len(miss), len(C.TSK_PARKING) + 4)
            self.assertIn("raw/PID_GTFS.zip", miss)
            self.assertIn("raw/lane-marks/marks.json.gz", miss)
            for p in miss:
                os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
                open(os.path.join(root, p), "wb").close()
            self.assertEqual(C.sources_missing(root), [])
        with self.assertRaises(SystemExit) as e:
            with unittest.mock.patch.object(C, "sources_missing", lambda: ["raw/lane-marks/marks.json.gz"]):
                C.main([])
        self.assertIn("raw/lane-marks/marks.json.gz", str(e.exception))


class Sample(unittest.TestCase):
    def station(self, **kw):
        return {"src": "s", "tram": 0, "strips": [("drive", 1, 0, 0.0, 3.0, None)], "dropped": 0, "narrow": False,
                "tagged": False, **kw}

    def test_a_station_s_class_is_the_rule_that_decided_most(self):
        self.assertEqual(C.class_of(self.station()), "lanes, untagged")
        self.assertEqual(C.class_of(self.station(tagged=True)), "lanes, tagged")
        self.assertEqual(C.class_of(self.station(narrow=True)), "lanes, do not fit")
        park = [("parking", 0, 1, 3.0, 5.0, 14), ("parking", 0, -1, -2.0, 0.0, 21)]
        self.assertEqual(C.class_of(self.station(strips=park)), "parking, estimate")
        self.assertEqual(C.class_of(self.station(strips=park, tram=3)), "tram shared")
        self.assertEqual(C.class_of(self.station(tram=1)), "tram bed")
        self.assertEqual(C.class_of(self.station(src="o")), "OSM's line")
        self.assertIsNone(C.class_of(self.station(src="x")))
        self.assertTrue(set(C.RULES) >= {C.class_of(self.station(tram=t)) for t in range(4)})

    def test_the_score_per_class(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "set.json")
            cards = [{"id": f"w1@{i},0", "class": "tram shared" if i < 3 else "parking, TSK", "kind": "carriageway"} for i in range(5)]
            with open(path, "w") as f:
                json.dump({"classes": [{"class": "tram shared"}, {"class": "parking, TSK"}], "findings": cards}, f)
            os.mkdir(os.path.join(d, "reviews"))
            items = {str(i): {"kind": "carriageway", "id": f"w1@{i},0", "v": v, "t": i}
                     for i, v in enumerate(["right", "tram kind wrong", "unsure", "right"])}
            items["old"] = {"kind": "carriageway", "id": "w1@0,0", "v": "width off", "t": -1}       # an older answer
            items["other"] = {"kind": "kerb", "id": "w1@4,0", "v": "right", "t": 9}                 # another set's
            with open(os.path.join(d, "reviews", "city.json"), "w") as f:
                json.dump({"items": items}, f)
            got = C.score(os.path.join(d, "reviews"), path)
        self.assertEqual((got["tram shared"]["right"], got["tram shared"]["tram kind wrong"], got["tram shared"]["unsure"]), (1, 1, 1))
        self.assertEqual(got["tram shared"]["right of judged"], 0.5)
        self.assertEqual((got["parking, TSK"]["right"], got["parking, TSK"]["cards"], got["parking, TSK"]["right of judged"]), (1, 2, 1.0))

    def test_a_reading_holds_while_the_division_is_as_read(self):
        a = self.station(strips=[("drive", 1, 0, 0.0, 3.0, None), ("parking", 0, 1, 3.0, 5.0, 21)])
        b = self.station()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "set.json")
            with open(path, "w") as f:
                json.dump({"read": {"a": {"v": "right", "sig": C.signature(a["strips"])},
                                    "b": {"v": "parking wrong", "sig": "drive1:0.0:9.0:"},      # read of another division
                                    "c": {"v": "right", "sig": C.signature(b["strips"])}}}, f)  # no member any more
            self.assertEqual(list(C.readings(path, {"a": a, "b": b})), ["a"])
            self.assertEqual(C.readings(os.path.join(d, "none.json"), {"a": a}), {})

    def test_the_score_counts_the_readings_beside_the_answers(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "set.json")
            with open(path, "w") as f:
                json.dump({"classes": [{"class": "lanes, tagged"}], "findings": [{"id": "x", "class": "lanes, tagged"}],
                           "read": {"y": {"v": "right", "class": "lanes, tagged"}, "z": {"v": "width off", "class": "lanes, tagged"},
                                    "u": {"v": "unsure", "class": "lanes, tagged"}}}, f)
            os.mkdir(os.path.join(d, "reviews"))
            with open(os.path.join(d, "reviews", "city.json"), "w") as f:
                json.dump({"items": {"1": {"kind": "carriageway", "id": "z", "v": "right", "t": 1}}}, f)   # the maintainer's wins
            got = C.score(os.path.join(d, "reviews"), path)["lanes, tagged"]
        self.assertEqual((got["right"], got["read on the orthophoto"], got["right of answered and read"]), (1, {"right": 1, "unsure": 1}, 1.0))

    def test_an_unsure_answer_leaves_the_reading_standing(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "set.json")
            with open(path, "w") as f:
                json.dump({"classes": [{"class": "lanes, tagged"}], "findings": [{"id": "z", "class": "lanes, tagged"}],
                           "read": {"y": {"v": "right", "class": "lanes, tagged"}, "z": {"v": "width off", "class": "lanes, tagged"}}}, f)
            os.mkdir(os.path.join(d, "reviews"))
            with open(os.path.join(d, "reviews", "city.json"), "w") as f:
                json.dump({"items": {"1": {"kind": "carriageway", "id": "z", "v": "unsure", "t": 1}}}, f)
            got = C.score(os.path.join(d, "reviews"), path)["lanes, tagged"]
        self.assertEqual((got["unsure"], got["read on the orthophoto"], got["right of answered and read"]),
                         (1, {"right": 1, "width off": 1}, 0.5))


def mark(off, run=3, presence=0.5):
    return (off, presence, 0.2, run)


class Painted(unittest.TestCase):
    """The lanes' edges on the photo's painted lines (repaint)."""

    def test_a_line_needs_two_stations_and_is_no_rail_and_no_kerb(self):
        marks = [mark(-2.9), mark(0.2, run=1), mark(1.0), mark(1.2, presence=0.9), mark(3.0 + C.RAIL)]
        self.assertEqual(C.paint_lines(marks, -3.0, 6.0, (True, True), [3.0]), [1.2])
        # a faint mark needs a longer line: 15 % at two stations is none, at four it is
        self.assertEqual(C.paint_lines([mark(0.0, run=2, presence=0.15)], -3.0, 6.0, (True, True), []), [])
        self.assertEqual(C.paint_lines([mark(0.0, run=4, presence=0.15)], -3.0, 6.0, (True, True), []), [0.0])
        # (an open limit has no kerb stones: a line beside it counts)
        self.assertEqual(C.paint_lines([mark(-2.8)], -3.0, 6.0, (False, True), []), [-2.8])

    def test_the_centre_line_parts_the_directions_where_it_is_painted(self):
        r = C.divide(-4.0, 4.0, [], 0, [0, 0], 4.5)
        p = C.repaint(r["strips"], [mark(-0.6)], -4.0, 4.0, (True, True), [], 4.5)
        self.assertEqual([(s[1], round(s[3], 2), round(s[4], 2)) for s in sorted(of(p, "drive"), key=lambda s: s[3])],
                         [(-1, -4.0, -0.6), (1, -0.6, 4.0)])   # (0.1 m over the cap is no shoulder: the lane takes it)
        self.assertEqual(p["fit"], {1: 1, -1: 1})
        # a wider street: a lane lies against the line at its cap, the rest is a shoulder at the kerb with no line
        r = C.divide(-7.0, 7.0, [], 0, [0, 0], 4.5)
        p = C.repaint(r["strips"], [mark(1.0)], -7.0, 7.0, (True, True), [], 4.5)
        self.assertEqual([(s[1], round(s[3], 2), round(s[4], 2)) for s in sorted(of(p, "drive"), key=lambda s: s[3])],
                         [(-1, -3.5, 1.0), (1, 1.0, 5.5)])
        self.assertEqual(sorted((s[2], round(s[3], 2), round(s[4], 2)) for s in of(p, "shoulder")), [(-1, -7.0, -3.5), (1, 5.5, 7.0)])

    def test_no_line_on_the_lanes_leaves_the_rules(self):
        r = C.divide(-4.0, 4.0, [], 0, [0, 0], 4.5)
        self.assertIsNone(C.repaint(r["strips"], [], -4.0, 4.0, (True, True), [], 4.5))
        self.assertIsNone(C.repaint(r["strips"], [mark(-3.8), mark(0.0, run=1)], -4.0, 4.0, (True, True), [], 4.5))

    def test_the_painted_lanes_keep_the_rules_count_between_two_lines(self):
        # two lanes one way in 9 m, a line down the middle and edge lines 1 m from the kerbs
        r = C.divide(-4.5, 4.5, [], 1, [2, 0], 4.0)
        p = C.repaint(r["strips"], [mark(-3.5), mark(0.1), mark(3.5)], -4.5, 4.5, (True, True), [], 4.0)
        self.assertEqual([(round(s[3], 2), round(s[4], 2)) for s in sorted(of(p, "drive"), key=lambda s: s[3])],
                         [(-3.5, 0.1), (0.1, 3.5)])
        self.assertEqual([s[2] for s in sorted(of(p, "drive"), key=lambda s: s[3])], [0, 1])
        self.assertEqual(sorted((s[2], round(s[4] - s[3], 2)) for s in of(p, "shoulder")), [(-1, 1.0), (1, 1.0)])

    def test_the_paint_shows_a_lane_the_rules_lack(self):
        # one lane tagged in 10 m; three lines: two gaps with a line on both sides are lanes, the third, between a
        # line and the kerb, is not made one by that line alone
        r = C.divide(-5.0, 5.0, [], 1, [1, 0], 4.0)
        p = C.repaint(r["strips"], [mark(-4.5 + 0.5), mark(-1.0), mark(2.2)], -5.0, 5.0, (True, True), [], 4.0)
        self.assertEqual(p["fit"], {1: 2})
        self.assertEqual([round(s[3], 2) for s in sorted(of(p, "drive"), key=lambda s: s[3])], [-4.0, -1.0])
        self.assertEqual(sorted((round(s[3], 2), round(s[4], 2)) for s in of(p, "shoulder")), [(-5.0, -4.0), (2.2, 5.0)])

    def test_one_line_does_not_change_the_rules_count(self):
        # four lanes one way in 13 m, one line 1.6 m from the left kerb: a strip there, the four lanes beside it
        r = C.divide(0.0, 13.0, [], 1, [4, 0], 4.0)
        p = C.repaint(r["strips"], [mark(1.6)], 0.0, 13.0, (True, True), [], 4.0)
        self.assertEqual(p["fit"], {1: 4})
        self.assertEqual([round(s[3], 2) for s in sorted(of(p, "drive"), key=lambda s: s[3])], [1.6, 4.45, 7.3, 10.15])
        # the paint takes no lane away: 7 m beside a line would hold two lanes of the three tagged: the rules stay
        r = C.divide(0.0, 8.6, [], 1, [3, 0], 4.0)
        self.assertIsNone(C.repaint(r["strips"], [mark(1.6)], 0.0, 8.6, (True, True), [], 4.0))
        # (two arrows in the middle of two lanes read as two lines half a lane from the kerbs)
        r = C.divide(0.0, 6.4, [], 1, [2, 0], 4.0)
        self.assertIsNone(C.repaint(r["strips"], [mark(1.6), mark(4.8)], 0.0, 6.4, (True, True), [], 4.0))

    def test_lines_nearer_than_a_lane_is_wide_leave_the_rules(self):
        r = C.divide(-4.5, 4.5, [], 1, [2, 0], 4.0)
        self.assertIsNone(C.repaint(r["strips"], [mark(-2.0), mark(0.0), mark(2.0)], -4.5, 4.5, (True, True), [], 4.0))

    def test_a_painted_strip_at_the_kerb_is_no_lane(self):
        # one lane each way in 9.6 m, capped, with shoulders; the paint has the centre line and a line 1.6 m from each kerb
        r = C.divide(-4.8, 4.8, [], 0, [1, 1], 3.0)
        p = C.repaint(r["strips"], [mark(-3.2), mark(0.1), mark(3.2)], -4.8, 4.8, (True, True), [], 3.0)
        self.assertEqual(p["fit"], {1: 1, -1: 1})
        self.assertEqual([(s[1], round(s[3], 2), round(s[4], 2)) for s in sorted(of(p, "drive"), key=lambda s: s[3])],
                         [(-1, -3.2, 0.1), (1, 0.1, 3.2)])
        self.assertEqual(sorted((s[2], round(s[4] - s[3], 2)) for s in of(p, "shoulder")), [(-1, 1.6), (1, 1.6)])

    def test_a_parking_strip_s_edge_goes_to_the_line_beside_it(self):
        r = C.divide(-4.0, 5.0, [], 1, [1, 0], 4.5, park=((0.0, None), (2.5, 1)))
        self.assertEqual([(s[3], s[4]) for s in of(r, "parking")], [(2.5, 5.0)])
        p = C.repaint(r["strips"], [mark(3.0)], -4.0, 5.0, (True, True), [], 4.5)
        self.assertEqual([(s[3], s[4], s[5]) for s in of(p, "parking")], [(3.0, 5.0, 1)])
        self.assertEqual([round(s[4], 2) for s in of(p, "drive")], [3.0])

    def test_a_lane_is_cut_back_from_the_tram_s_space_never_into_it(self):
        r = C.divide(-1.75, 6.0, [0.0], 1, [1, 0], 4.5)   # the tram's space to 1.75, a lane beside it
        self.assertEqual(r["tram"], 2)
        cut = C.repaint(r["strips"], [mark(2.2)], -1.75, 6.0, (False, True), [0.0], 4.5)
        self.assertEqual(round(min(s[3] for s in of(cut, "drive")), 2), 2.2)
        self.assertEqual([(s[3], s[4]) for s in of(cut, "tram")], [(-1.75, 1.75)])
        into = C.repaint(r["strips"], [mark(1.3)], -1.75, 6.0, (False, True), [0.0], 4.5)
        self.assertIsNone(into)   # (the only line lies inside the tram's space: nothing for the lane)

    def test_a_lane_on_the_rails_keeps_the_rules(self):
        r = C.divide(-3.0, 3.0, [-1.5, 1.5], 0, [1, 1], 4.0)
        self.assertEqual(r["tram"], 3)
        self.assertIsNone(C.repaint(r["strips"], [mark(0.0)], -3.0, 3.0, (True, True), [-1.5, 1.5], 4.0))

    def test_a_line_down_one_lane_both_ways_makes_it_two(self):
        r = C.divide(-2.4, 2.4, [], 0, [0, 0], 4.5)
        self.assertEqual([s[1] for s in of(r, "drive")], [0])
        p = C.repaint(r["strips"], [mark(0.0)], -2.4, 2.4, (True, True), [], 4.5)
        self.assertEqual(sorted((s[1], round(s[3], 2)) for s in of(p, "drive")), [(-1, -2.4), (1, 0.0)])

    def test_a_line_runs_through_a_station_it_was_not_seen_at(self):
        rows = [[mark(1.0)], [mark(-2.0)], [mark(1.2)], None, [mark(1.2)]]
        self.assertEqual(C.bridge(rows), 1)
        self.assertEqual([round(m[0], 2) for m in rows[1]], [-2.0, 1.1])
        self.assertIsNone(rows[3])

    def test_a_reading_is_found_by_its_way_and_place(self):
        doc = {"ways": {"7": [[1000, 2000, 900, -500, 500, 10, [150, 60, 20, 3, 0]],     # heading north at (10, 20)
                              [1000, 3000, 900, -500, 500, 80, [250, 60, 20, 3, 1]]]}}   # mostly in shade, read there
        P = C.Paint(doc)
        # the same station, the edge running north: its right is east
        self.assertEqual(P.at(7, 10.0, 20.0, 1.0, 0.0), [(1.5, 0.6, 0.2, 3)])
        # the edge drawn 0.5 m to the east of the reading's line, and running south
        self.assertEqual(P.at(7, 10.5, 21.0, 1.0, 0.0), [(1.0, 0.6, 0.2, 3)])
        self.assertEqual(P.at(7, 10.0, 20.0, -1.0, 0.0), [(-1.5, 0.6, 0.2, 3)])
        self.assertEqual(P.at(7, 10.0, 30.0, 1.0, 0.0), [(2.5, 0.6, 0.2, 3)])
        self.assertIsNone(P.at(7, 10.0, 60.0, 1.0, 0.0))   # (no station near)
        self.assertIsNone(P.at(8, 10.0, 20.0, 1.0, 0.0))
        self.assertEqual(P.signs(7, 10.0, 20.0, 1.0, 0.0), ([], []))   # (the file's first format has no arrows)
        P = C.Paint({"ways": {"7": [[1000, 2000, 900, -500, 500, 10, [150, 60, 20, 3, 0], [-175, 320], [-450, -300]]]}})
        self.assertEqual(P.signs(7, 10.0, 20.0, 1.0, 0.0), ([-1.75, 3.2], [(-4.5, -3.0)]))
        self.assertEqual(P.signs(7, 10.5, 20.0, -1.0, 0.0), ([-2.7, 2.25], [(3.5, 5.0)]))   # (the edge the other way)
        self.assertEqual(P.signs(8, 10.0, 20.0, 1.0, 0.0), ([], []))
        self.assertIsNone(P.at(7, 10.0, 20.0, 0.0, 1.0))   # (a road across it)

    def station(self, lo, hi, marks=None, **kw):
        a = dict(lo=lo, hi=hi, tracks=[], oneway=0, lanes=[0, 0], widest=4.5, kerb=(True, True), **kw)
        r = C.divide(**a)
        if marks:
            r = {**r, **C.repaint(r["strips"], marks, lo, hi, (True, True), [], 4.5), "paint": True}
        return a, r

    def lanes(self, r):
        return [(s[1], round(s[3], 2), round(s[4], 2)) for s in sorted(of(r, "drive"), key=lambda s: s[3])]

    def test_a_bay_does_not_move_the_lanes(self):
        both = [self.station(-4.0, 6.0 if q == 3 else 4.0) for q in range(7)]
        args, res = [a for a, _ in both], [r for _, r in both]
        self.assertEqual(self.lanes(res[3]), [(-1, -4.0, 1.0), (1, 1.0, 6.0)])   # (the even share went with the bay)
        self.assertEqual(C.settle(list(range(7)), res, args), (1, 0))
        self.assertEqual(self.lanes(res[3]), [(-1, -4.0, 0.0), (1, 0.0, 4.0)])
        self.assertEqual(self.lanes(res[2]), [(-1, -4.0, 0.0), (1, 0.0, 4.0)])
        # (what the lane left at the bay is a shoulder)
        self.assertEqual([(round(s[3], 2), round(s[4], 2)) for s in of(res[3], "shoulder")], [(4.0, 6.0)])

    def test_a_painted_line_s_place_among_the_lanes_is_told_along_the_edge(self):
        # a centre line at 0.0 along six stations; at two of them a bay moves the left kerb out and the rules' lanes
        # with it, so that the line lies nearer their right edge than their middle
        lo = [-4.0, -4.0, -9.0, -4.0, -9.0, -4.0]
        res = [C.divide(l, 4.0, [], 0, [0, 0], 4.0) for l in lo]
        self.assertEqual(self.lanes(res[2]), [(-1, -6.5, -2.5), (1, -2.5, 1.5)])
        roles, n = C.line_roles(list(range(6)), {q: [0.0] for q in range(6)}, res)
        self.assertEqual(roles, {q: [1] for q in range(6)})   # (the line between the first lane across and the second)
        self.assertEqual(n, {"told": 2, "alone": 0, "outside": 0, "arrows": 0})
        # the station alone puts both lanes left of the line; with the edge's role one lies either side of it
        alone = C.repaint(res[2]["strips"], [mark(0.0)], -9.0, 4.0, (True, True), [], 4.0)
        self.assertEqual(self.lanes(alone), [(-1, -8.0, -4.0), (1, -4.0, 0.0)])
        told = C.repaint(res[2]["strips"], [mark(0.0)], -9.0, 4.0, (True, True), [], 4.0, roles[2])
        self.assertEqual(self.lanes(told), [(-1, -4.0, 0.0), (1, 0.0, 4.0)])

    def test_a_line_is_the_same_line_within_a_metre_of_where_it_was_last_seen(self):
        res = [C.divide(-4.0, 4.0, [], 0, [0, 0], 4.0) for _ in range(12)]
        # one line drifting 0.4 m a station and seen again after a station without it; another 2.5 m aside is its own
        lines = {0: [-3.5], 1: [-3.1], 3: [-2.3, 0.2], 4: [-1.9, 0.5]}
        roles, n = C.line_roles(list(range(5)), lines, res)
        self.assertEqual(roles, {0: [0], 1: [0], 3: [0, 1], 4: [0, 1]})
        self.assertEqual(n["told"], 1)   # (-1.9 alone is nearer the middle: its chain says the left edge)
        # (a line further aside than that is another; so is one seen again after too many stations without it)
        self.assertEqual(C.line_roles([0, 1], {0: [-3.5], 1: [-1.9]}, res[:2])[0], {0: [0], 1: [1]})
        seen = {0: [-3.5], 1: [-3.2], 2: [-2.9], 3: [-2.6]}
        self.assertEqual(C.line_roles(list(range(12)), {**seen, 4 + C.PAINT_GAP: [-1.8]}, res)[0][4 + C.PAINT_GAP], [0])
        self.assertEqual(C.line_roles(list(range(12)), {**seen, 5 + C.PAINT_GAP: [-1.8]}, res)[0][5 + C.PAINT_GAP], [1])

    def test_two_lines_a_lane_apart_are_two_boundaries(self):
        # two lanes by the rules on a road of three, its two lines both nearest the rules' middle: alone each station
        # would lay the lane the rules lack left of them or right by its kerbs; along the edge the surer line keeps
        # the middle and the other takes the edge at every station
        res = [C.divide(lo, 5.5, [], 1, [2, 0], 3.75) for lo in (-5.5, -5.5, -6.5, -5.5)]
        self.assertEqual(self.lanes(res[0]), [(1, -3.75, 0.0), (1, 0.0, 3.75)])
        lines = {q: [-1.7, 1.8] for q in range(4)}
        roles = C.line_roles(list(range(4)), lines, res)[0]
        self.assertEqual(roles, {q: [1, 2] for q in range(4)})
        for q, lo in enumerate((-5.5, -5.5, -6.5, -5.5)):
            p = C.repaint(res[q]["strips"], [mark(-1.7), mark(1.8)], lo, 5.5, (True, True), [], 3.75, roles[q])
            self.assertEqual([(a, b) for _, a, b in self.lanes(p)][1:], [(-1.7, 1.8)])
            self.assertEqual(self.lanes(p)[0][2], -1.7)
            self.assertEqual([(round(s[3], 2), round(s[4], 2)) for s in of(p, "shoulder") if s[3] > 0], [(1.8, 5.5)])
        # across a station the roles do not fall
        self.assertEqual(C.line_roles([0], {0: [-0.3, 0.3]}, res[:1])[0], {0: [1, 1]})

    def test_a_line_seen_at_one_station_alone_is_not_read(self):
        res = [C.divide(-4.0, 4.0, [], 0, [0, 0], 4.0) for _ in range(4)]
        # a line at station 1 only, the stations either side read without it; the centre line beside it stays
        lines = {0: [0.0], 1: [-1.5, 0.0], 2: [0.0], 3: []}
        roles, n = C.line_roles(list(range(4)), lines, res)
        self.assertEqual((roles, n["alone"]), ({0: [1], 1: [None, 1], 2: [1], 3: []}, 1))
        p = C.repaint(res[1]["strips"], [mark(-1.5), mark(0.0)], -4.0, 4.0, (True, True), [], 4.0, roles[1])
        self.assertEqual(self.lanes(p), [(-1, -4.0, 0.0), (1, 0.0, 4.0)])
        self.assertIsNone(C.repaint(res[1]["strips"], [mark(-1.5)], -4.0, 4.0, (True, True), [], 4.0, [None]))
        # at the edge's end, or beside a station not read (under a deck), it may run on: it is read
        roles, n = C.line_roles([0, 1], {0: [-1.5], 1: []}, res[:2])
        self.assertEqual((roles, n["alone"]), ({0: [1], 1: []}, 0))
        roles, n = C.line_roles([0, 1, 2], {0: [], 1: [-1.5]}, res[:3])
        self.assertEqual((roles, n["alone"]), ({0: [], 1: [1]}, 0))

    def test_a_line_far_outside_the_lanes_is_not_their_edge(self):
        # one lane one way in a wide street, a row of parking boxes' far line 3 m right of the lane
        res = [C.divide(-2.0, 9.0, [], 1, [1, 0], 3.75) for _ in range(3)]
        self.assertEqual(self.lanes(res[0]), [(1, 1.62, 5.38)])
        roles, n = C.line_roles([0, 1, 2], {q: [8.4] for q in range(3)}, res)
        self.assertEqual((roles, n["outside"]), ({q: [None] for q in range(3)}, 1))
        # (within half a lane of the rules' edge it is the lane's)
        roles, n = C.line_roles([0, 1, 2], {q: [6.5] for q in range(3)}, res)
        self.assertEqual((roles, n["outside"]), ({q: [1] for q in range(3)}, 0))

    def test_a_long_edge_inside_a_junction_has_a_carriageway_of_its_own(self):
        E = {"a": [1, 1, 1, 3], "b": [2, 2, 4, 4], "length": [24000, 26000, 12000, 12000]}
        node_j = {1: 0, 2: 0, 4: 1}
        # (a short one between two nodes of a junction; a long one; one between two junctions; one with a free end)
        self.assertEqual([C.inner_edge(E, e, node_j) for e in range(4)], [True, False, False, False])

    def test_an_arrow_shows_a_lane_beside_a_line(self):
        self.assertEqual(C.lanes_beside(2.0, [0.4, -2.9, 3.0], -1), 2)   # (an arrow 1.6 m left, another a lane on)
        self.assertEqual(C.lanes_beside(2.0, [0.4, -2.9, 3.0], 1), 0)    # (1 m right is nearer than a lane's middle)
        self.assertEqual(C.lanes_beside(2.0, [3.0, 3.7], 1), 1)          # (past a cycle lane's sign, a lane's arrow)
        self.assertEqual(C.lanes_beside(2.0, [-2.9], -1), 0)             # (no arrow in the lane beside the line)
        # two lanes one way, laid by the kerbs right of where they are painted: the solid edge line at 1.6 lies
        # nearest the rules' divider (0.12), and the two lanes' arrows lie both left of it
        res = [C.divide(-5.5, 5.75, [], 1, [2, 0], 3.75) for _ in range(3)]
        self.assertEqual(self.lanes(res[0]), [(1, -3.62, 0.12), (1, 0.12, 3.88)])
        lines = {q: [1.6] for q in range(3)}
        self.assertEqual(C.line_roles([0, 1, 2], lines, res)[0], {q: [1] for q in range(3)})
        roles, n = C.line_roles([0, 1, 2], lines, res, {1: [-3.7, -0.2]})
        self.assertEqual((roles, n["arrows"]), ({q: [2] for q in range(3)}, 3))
        p = C.repaint(res[1]["strips"], [mark(1.6)], -5.5, 5.75, (True, True), [], 3.75, roles[1])
        self.assertEqual(self.lanes(p), [(1, -5.5, -1.95), (1, -1.95, 1.6)])
        # (arrows for more lanes than the rules have say nothing)
        self.assertEqual(C.line_roles([0, 1, 2], lines, res, {1: [-3.7, -0.2, 3.4]})[0], {q: [1] for q in range(3)})

    def test_a_painted_station_s_lanes_are_carried_along_the_edge(self):
        both = [self.station(-4.0, 4.0, [mark(-0.8)] if q in (1, 4) else None) for q in range(16)]
        args, res = [a for a, _ in both], [r for _, r in both]
        moved, carried = C.settle(list(range(16)), res, args)
        self.assertEqual((moved, carried), (12, 12))   # (stations 0, 2, 3 and 5 to 9: within five of a painted one;
        for q in (0, 2, 3, 5, 9):                      # 10 to 13: eased into their own over four more)
            self.assertEqual(self.lanes(res[q]), [(-1, -4.0, -0.8), (1, -0.8, 4.0)], q)
        self.assertEqual([self.lanes(res[q])[0][2] for q in range(10, 16)], [-0.64, -0.48, -0.32, -0.16, 0.0, 0.0])

    def test_a_lane_stays_between_its_station_s_kerbs(self):
        # the street narrows at one station to where the carried lanes would leave under MIN_LANE: it keeps its own
        both = [self.station(-4.0, 1.2 if q == 2 else 4.0, [mark(-0.8)] if q == 0 else None) for q in range(4)]
        args, res = [a for a, _ in both], [r for _, r in both]
        C.settle(list(range(4)), res, args)
        self.assertEqual(self.lanes(res[1]), [(-1, -4.0, -0.8), (1, -0.8, 4.0)])
        self.assertEqual(self.lanes(res[2]), [(-1, -4.0, -1.4), (1, -1.4, 1.2)])

    def test_carried_lanes_do_not_take_a_parking_strip(self):
        # the painted station has no parking; the next has a strip of 2 m at the right kerb: it keeps its own lanes
        both = [self.station(-4.0, 4.0, [mark(0.5)] if q == 0 else None, **({"park": ((0.0, None), (2.0, 1))} if q else {}))
                for q in range(3)]
        args, res = [a for a, _ in both], [r for _, r in both]
        C.settle(list(range(3)), res, args)
        self.assertEqual([(s[3], s[4]) for s in of(res[1], "parking")], [(2.0, 4.0)])
        self.assertEqual(self.lanes(res[1]), [(-1, -4.0, -1.0), (1, -1.0, 2.0)])

    def test_a_moved_lane_does_not_lie_over_a_parking_strip(self):
        # at station 2 a shoulder lies between the parking strip and the lanes; laid along the edge the left lane
        # moves 0.6 m left, past the shoulder and into the strip: the strip gives way, or the station keeps its own
        both = [self.station(-4.0, 4.0) for _ in range(5)]
        args, res = [a for a, _ in both], [r for _, r in both]
        mine = [("parking", 0, -1, -4.0, -2.6, 11), ("shoulder", 0, 0, -2.6, -2.0, None),
                ("drive", -1, 0, -2.0, 1.0, None), ("drive", 1, 0, 1.0, 4.0, None)]
        res[2] = {**res[2], "strips": mine}
        C.settle(list(range(5)), res, args)
        ss = sorted(res[2]["strips"], key=lambda s: s[3])
        self.assertTrue(all(b[3] >= a[4] - 0.01 for a, b in zip(ss, ss[1:])), ss)
        self.assertEqual([(s[0], round(s[3], 2), round(s[4], 2)) for s in ss if s[0] == "parking"], [("parking", -4.0, -2.6)])

    def test_a_lone_station_s_cycle_lane_beside_a_lane_gives_way_to_the_run(self):
        # only station 2 has a cycle lane: its left lane follows the run's by PAINT_SNAP into it and the 0.8 m left
        # is dropped; keeping the station's own lanes instead made them jump out of the run and back
        both = [self.station(-4.0, 4.0) for _ in range(5)]
        args, res = [a for a, _ in both], [r for _, r in both]
        res[2] = {**res[2], "strips": [("cycle", -1, -1, -4.0, -2.5, None), ("drive", -1, 0, -2.5, 0.75, None),
                                       ("drive", 1, 0, 0.75, 4.0, None)]}
        C.settle(list(range(5)), res, args)
        self.assertEqual(self.lanes(res[2]), [(-1, -3.2, 0.0), (1, 0.0, 4.0)])
        self.assertEqual(of(res[2], "cycle"), [])

    def test_a_parking_strip_ends_at_the_lane_that_moved(self):
        both = [self.station(-4.0, 6.5 if q == 2 else 6.0, park=((0.0, None), (2.0, 1))) for q in range(5)]
        args, res = [a for a, _ in both], [r for _, r in both]
        self.assertEqual([(s[3], s[4]) for s in of(res[2], "parking")], [(4.5, 6.5)])
        C.settle(list(range(5)), res, args)
        self.assertEqual(self.lanes(res[2]), [(-1, -4.0, 0.0), (1, 0.0, 4.0)])
        self.assertEqual([(s[3], s[4]) for s in of(res[2], "parking")], [(4.0, 6.5)])

    def test_a_station_under_a_deck_or_on_the_paint_in_the_sample(self):
        t = {"src": "s", "tram": 0, "strips": [("drive", 1, 0, -2.0, 2.0, None)], "dropped": 0, "narrow": False,
             "tagged": True, "lot": False}
        self.assertEqual(C.class_of({**t, "paint": True}), "lanes, painted")
        self.assertIsNone(C.class_of({**t, "paint": True, "under": True}))
        self.assertIn("lanes, painted", C.RULES)


if __name__ == "__main__":
    unittest.main()
