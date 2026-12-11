# SPDX-License-Identifier: AGPL-3.0-or-later
"""The carriageway's division (tools/carriageway.py, #556): one station's strips from plain numbers, a kerb along an
edge, the stations and what crosses them, an edge's record, the sample's classes and the score.
python -P -E tools/test_carriageway.py. No data needed."""
import json
import os
import sys
import tempfile
import unittest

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

    def test_a_lone_narrow_station_keeps_its_lane_beside_the_rails(self):
        wide = dict(lo=-7.0, hi=7.0, tracks=[-1.5, 1.5], oneway=0, lanes=[1, 1], widest=3.75)
        tight = dict(wide, hi=5.5)   # 2.25 m beside the space: the lane would go onto the rails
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


if __name__ == "__main__":
    unittest.main()
