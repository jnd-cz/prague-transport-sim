# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/vehicle_runs.py on a synthetic feed (#985): pieces by file order, stitching, numbers and depots.

    python -P -E tools/test_vehicle_runs.py
"""
import contextlib
import datetime as dt
import io
import math
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vehicle_runs as V  # noqa: E402

MONDAY, SATURDAY = dt.date(2026, 1, 5), dt.date(2026, 1, 10)
# planar places (m): the depot, a terminus with two platforms 50 m apart, another terminus, one far away
XY = {"DEP": (0.0, 0.0), "A1": (1000.0, 0.0), "A2": (1050.0, 0.0), "B1": (5000.0, 0.0), "B2": (5030.0, 0.0),
      "C1": (9000.0, 0.0)}
# (and as latitude, longitude on src/gtfsRuns.js's plane, so the page's module measures the same, test_gtfs_runs_js.py)
_KX = 6371008.8 * math.cos(math.radians(50.08)) * math.pi / 180
_KY = 6371008.8 * math.pi / 180
LATLON = {s: (50.08 + y / _KY, 14.42 + x / _KX) for s, (x, y) in XY.items()}
NAMES = {"DEP": "Depo", "A1": "Alfa", "A2": "Alfa", "B1": "Beta", "B2": "Beta", "C1": "Gama"}
FACTS = {"depots": [{"name": "Depo", "stop": "Depo", "digit": 3}],
         "groups": [{"lines": ["1", "2"]}],
         "observed": [{"group": "1", "runs": {"1": "Depo", "3": "Depo"}}]}


def hms(m):
    return f"{m // 60:02d}:{m % 60:02d}:00"


# (trip, route, service, block, [(stop, minute, op), ...]) in the file's order
TRIPS = [
    # run 1 (weekday): out of the depot, 1 -> 2 through a block pair at Beta, back to 1, into the depot
    ("t1", "R1", "DAY", "", [("DEP", 300, 7), ("A1", 310, 1), ("B1", 340, 1)]),
    ("t2", "R1", "WK", "", [("B2", 350, 1), ("A1", 380, 1)]),
    ("t3", "R2", "WK", "X", [("A2", 390, 1), ("B1", 420, 1)]),
    ("t4", "R1", "DAY", "X", [("B1", 420, 1), ("A1", 450, 1), ("DEP", 460, 8)]),
    # run 2 (weekday): starts and ends at Alfa, no depot in the feed
    ("t5", "R1", "WK", "", [("A2", 360, 1), ("B1", 390, 1)]),
    ("t6", "R1", "WK", "", [("B2", 405, 1), ("A1", 435, 1)]),
    # the weekend's own trips, filed apart; on Saturday t1 and t4 (every day) are left in pieces around them
    ("t7", "R1", "WE", "", [("B2", 350, 1), ("A1", 380, 1)]),
    ("t8", "R1", "WE", "", [("A2", 388, 1), ("B1", 415, 1)]),
    ("b1", "BUS", "WK", "", [("A1", 300, 1), ("C1", 330, 1)]),
]


def make_feed(path, trips=TRIPS):
    rows = {
        "feed_info.txt": ["feed_publisher_name,feed_publisher_url,feed_lang,feed_start_date,feed_end_date",
                          "T,https://example.org,cs,20260105,20260111"],
        "routes.txt": ["route_id,route_short_name,route_type,is_night", "R1,1,0,0", "R2,2,0,0", "R9,90,0,1", "BUS,100,3,0"],
        "calendar.txt": ["service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date",
                         "WK,1,1,1,1,1,0,0,20260105,20260111", "DAY,1,1,1,1,1,1,1,20260105,20260111",
                         "WE,0,0,0,0,0,1,1,20260105,20260111"],
        "calendar_dates.txt": ["service_id,date,exception_type"],
        "stops.txt": ["stop_id,stop_name,stop_lat,stop_lon"] + [f"{s},{NAMES[s]},{lat:.7f},{lon:.7f}"
                                                                for s, (lat, lon) in LATLON.items()],
        "trips.txt": ["route_id,service_id,trip_id,trip_headsign,block_id"],
        "stop_times.txt": ["trip_id,arrival_time,departure_time,stop_id,stop_sequence,trip_operation_type"],
    }
    for tid, route, svc, block, st in trips:
        rows["trips.txt"].append(f'{route},{svc},{tid},"x, y",{block}')
        for k, (stop, m, op) in enumerate(st, start=1):
            rows["stop_times.txt"].append(f"{tid},{hms(m)},{hms(m)},{stop},{k},{op}")
    with zipfile.ZipFile(path, "w") as z:
        for name, lines in rows.items():
            z.writestr(name, "﻿" + "\n".join(lines) + "\n")


class Feed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.zip = os.path.join(cls.tmp.name, "feed.zip")
        make_feed(cls.zip)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def runs(self, date):
        trips, stops, d = V.load(self.zip, date)
        res, pcs, nxt, depots = V.runs(trips, stops, XY, FACTS)
        return trips, stops, res, pcs, nxt, depots

    def test_load_reads_the_trams_their_ends_and_the_feeds_first_day(self):
        trips, stops, date = V.load(self.zip)
        self.assertEqual(date, MONDAY)
        self.assertEqual([t.id for t in trips], ["t1", "t2", "t3", "t4", "t5", "t6", "t7", "t8"])  # (no bus)
        t1 = trips[0]
        self.assertEqual((t1.dep, t1.arr, t1.first, t1.last, t1.op0, t1.op1), (18000, 20400, "DEP", "B1", 7, 1))
        self.assertEqual([t.active for t in trips], [True] * 6 + [False] * 2)
        self.assertEqual(set(stops), set(XY) - {"C1"})

    def test_a_weekday_is_its_file_order(self):
        trips, stops, res, pcs, nxt, depots = self.runs(MONDAY)
        self.assertEqual([[t.id for t in p] for p in pcs], [["t1", "t2", "t3", "t4"], ["t5", "t6"]])
        self.assertEqual(nxt, {})
        self.assertEqual([[t.id for t in r["trips"]] for r in res], [["t1", "t2", "t3", "t4"], ["t5", "t6"]])
        # (one group for 1 and 2; the feed has as many runs as were observed: their numbers, gap and all)
        self.assertEqual([(r["group"], r["number"], r["numberBy"]) for r in res], [("1", 1, "observed"), ("1", 3, "observed")])
        self.assertEqual([(r["depot"], r["digit"], r["how"]) for r in res], [("Depo", 3, "out:op7 in:op8"), (None, None, "none")])
        c = V.checks(trips, res, pcs, depots)
        self.assertEqual((c["blocks"], c["blocksSplit"], c["blocksApart"], c["opOdd"]), (1, 0, 0, {}))
        self.assertEqual(V.leftovers(pcs, nxt, depots), {"starts": 1, "ends": 1})

    def test_a_weekend_is_stitched_back_from_its_pieces(self):
        trips, stops, res, pcs, nxt, depots = self.runs(SATURDAY)
        # the inactive weekday trips cut the every-day ones apart: three pieces
        self.assertEqual([[t.id for t in p] for p in pcs], [["t1"], ["t4"], ["t7", "t8"]])
        self.assertEqual([[t.id for t in r["trips"]] for r in res], [["t1", "t7", "t8", "t4"]])
        r = res[0]
        self.assertEqual(r["stitched"], [("t1", "t7"), ("t8", "t4")])
        self.assertEqual((r["depot"], r["number"], r["numberBy"]), ("Depo", 1, "order"))  # (1 run, 2 observed)

    def test_a_group_takes_the_observed_list_of_its_timetable(self):
        # (#1200: a weekday's list and a weekend's for one group; the one with the feed's count of runs applies)
        facts = {**FACTS, "observed": FACTS["observed"] + [{"group": "1", "timetable": "weekend", "runs": {"5": "Depo"}}]}
        for day, want in ((MONDAY, [(1, "observed"), (3, "observed")]), (SATURDAY, [(5, "observed")])):
            trips, stops, _ = V.load(self.zip, day)
            res = V.runs(trips, stops, XY, facts)[0]
            self.assertEqual([(r["number"], r["numberBy"]) for r in res], want)
        self.assertEqual(V.observed_for(facts, "1", 1)["timetable"], "weekend")
        self.assertNotIn("timetable", V.observed_for(facts, "1", 7))  # (no list fits: the first, which does not apply)
        self.assertIsNone(V.observed_for(facts, "2", 1))

    def test_a_day_borrows_the_order_of_a_feed_released_on_its_type(self):
        # (#1201: the feed is released on a Monday; a Saturday-released feed's order holds all of Saturday's trips)
        sat = ("sat.order.json", [["t1", "t7", "t8", "t4"], ["x9"]])
        trips, stops, _ = V.load(self.zip, SATURDAY)
        self.assertEqual(sorted(t.id for t in trips if t.active and t.release), ["t1", "t4"])
        self.assertEqual(V.choose_layout(trips, [sat]), sat)
        pcs, n = V.borrowed_pieces(trips, sat[1])
        self.assertEqual(([[t.id for t in p] for p in pcs], n), ([["t1", "t7", "t8", "t4"]], 4))
        res = V.runs(trips, stops, XY, FACTS, layout=sat[1])[0]
        self.assertEqual([([t.id for t in r["trips"]], r["stitched"]) for r in res], [(["t1", "t7", "t8", "t4"], [])])
        # Monday keeps its own: its release day holds all 6 of its trips, the Saturday order 2
        trips, *_ = V.load(self.zip, MONDAY)
        self.assertIsNone(V.choose_layout(trips, [sat]))
        # an order holding part of the day: its pieces first, the rest by the file (t5 t6 after t1-t4's pieces)
        pcs, n = V.borrowed_pieces(trips, [["t1", "t2"], ["t3", "t4"]])
        self.assertEqual(([[t.id for t in p] for p in pcs], n), ([["t1", "t2"], ["t3", "t4"], ["t5", "t6"]], 4))
        # an order going back in time is cut there
        pcs, _ = V.borrowed_pieces(trips, [["t2", "t1"]])
        self.assertEqual([[t.id for t in p] for p in pcs][:2], [["t2"], ["t1"]])

    def test_an_order_holding_less_than_four_fifths_of_the_day_is_not_borrowed(self):
        # (#1299: Saturday runs 4 trips, 2 of them on the feed's release day; an order with 3 of them held it before)
        trips, *_ = V.load(self.zip, SATURDAY)
        self.assertIsNone(V.choose_layout(trips, [("part", [["t1", "t7", "t8"]])]))
        self.assertEqual(V.choose_layout(trips, [("part", [["t1", "t7", "t8"]]), ("all", [["t1", "t7"], ["t8", "t4"]])])[0], "all")

    def test_time_going_back_starts_a_piece(self):
        trips, _, _ = V.load(self.zip, MONDAY)
        self.assertEqual([len(p) for p in V.pieces(trips)], [4, 2])  # t5 leaves before t4 arrives

    def test_the_calibration_rejoins_the_cuts_where_the_service_changes(self):
        trips, stops, _ = V.load(self.zip, MONDAY)
        c = V.calibrate(trips, stops, XY, FACTS)
        self.assertEqual((c["pieces"], c["cutPieces"], c["cuts"], c["rejoined"], c["wrongJoins"]), (2, 4, 2, 2, 0))

    def test_the_report_runs(self):
        trips, stops, res, pcs, nxt, depots = self.runs(MONDAY)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            V.report(res, trips, stops, pcs, nxt, depots, FACTS, MONDAY)
        self.assertIn("6 active tram trips in 2 pieces, 0 stitched: 2 runs", out.getvalue())
        self.assertIn("line 1: 2 runs, observed 2 (gaps [2]): 1 depots agree", out.getvalue())


class Vehicles(unittest.TestCase):
    """Rule 4: a run's number spans a depot break; the tram after it is the depot's choice (the user, #985)."""

    def test_a_depot_break_cuts_the_vehicles_not_the_run(self):
        trips = [
            # the morning peak, into the depot; out again in the afternoon, into the depot at night
            ("m1", "R1", "WK", "", [("DEP", 300, 7), ("A1", 310, 1), ("B1", 340, 1)]),
            ("m2", "R1", "WK", "", [("B2", 350, 1), ("A1", 380, 1), ("DEP", 390, 8)]),
            ("p1", "R1", "WK", "", [("DEP", 840, 7), ("A1", 850, 1), ("B1", 880, 1)]),
            ("p2", "R1", "WK", "", [("B2", 890, 1), ("A1", 920, 1), ("DEP", 930, 8)]),
            # a terminus at the depot's gate: 40 min there is a layover, two hours a break
            ("g1", "R2", "WK", "", [("A1", 300, 1), ("DEP", 330, 1)]),
            ("g2", "R2", "WK", "", [("DEP", 370, 1), ("A1", 400, 1)]),
            ("g3", "R2", "WK", "", [("A1", 410, 1), ("DEP", 440, 1)]),
            ("g4", "R2", "WK", "", [("DEP", 560, 1), ("A1", 590, 1)]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "feed.zip")
            make_feed(path, trips)
            t, stops, _ = V.load(path, MONDAY)
            res, *_ = V.runs(t, stops, XY, FACTS)
        self.assertEqual([[x.id for x in r["trips"]] for r in res], [["m1", "m2", "p1", "p2"], ["g1", "g2", "g3", "g4"]])
        self.assertEqual([r["number"] for r in res], [1, 3])  # (one number each, the break inside)
        self.assertEqual([[[x.id for x in v["trips"]] for v in r["vehicles"]] for r in res],
                         [[["m1", "m2"], ["p1", "p2"]], [["g1", "g2", "g3"], ["g4"]]])
        self.assertEqual([v["depot"] for v in res[0]["vehicles"]], ["Depo", "Depo"])

    def test_hours_at_an_open_terminus_are_a_depot_visit_and_a_night_line_is_marked(self):
        trips = [
            # two hours at Beta, no depot near: an unpublished visit to the depot, perhaps another tram after it
            ("o1", "R1", "WK", "", [("A1", 300, 1), ("B1", 330, 1)]),
            ("o2", "R1", "WK", "", [("B2", 460, 1), ("A1", 490, 1)]),
            # on as night line 90 in the evening
            ("o3", "R9", "WK", "", [("A2", 1400, 1), ("C1", 1450, 1)]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "feed.zip")
            make_feed(path, trips)
            t, stops, _ = V.load(path, MONDAY)
            res, *_ = V.runs(t, stops, XY, FACTS)
        self.assertEqual(len(res), 1)
        self.assertEqual([[x.id for x in v["trips"]] for v in res[0]["vehicles"]], [["o1"], ["o2"], ["o3"]])
        self.assertTrue(res[0]["night"])
        self.assertEqual([x.night for x in t], [False, False, True])


class ByTrack(unittest.TestCase):
    """Rule 3's last step: a run with no depot in the feed at either end takes the nearest by track (step 5)."""

    def test_a_run_without_a_depot_takes_the_nearest_allowed_by_track(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "feed.zip")
            make_feed(path)
            trips, stops, _ = V.load(path, MONDAY)
        # run 2 (t5, t6) starts and ends at Alfa, no depot near: the table names a museum first, then Depo
        facts = {**FACTS, "depots": FACTS["depots"] + [{"name": "Museum", "stop": "Beta", "digit": 6, "lines": ["23"]}],
                 "track": {"A2": {"out": [["Museum", 900], ["Depo", 1200]]}, "A1": {"in": [["Depo", 1000]]}}}
        res, *_ = V.runs(trips, stops, XY, facts)
        r = res[1]
        self.assertEqual([t.id for t in r["trips"]], ["t5", "t6"])
        self.assertEqual((r["depot"], r["depotIn"], r["how"], r["digit"]), ("Depo", "Depo", "out:track in:track", 3))
        self.assertEqual(res[0]["how"], "out:op7 in:op8")  # (a run with a depot in the feed keeps it)
        # a line 23 run would take the museum
        d = V.Depots(facts, stops, XY)
        self.assertEqual(d.by_track("A2", "out", {"23"}), "Museum")
        self.assertEqual(d.by_track("A2", "out", {"1", "23"}), "Depo")
        self.assertIsNone(d.by_track("B1", "out", {"1"}))


# (#1299: the night of 2026-12-24 in small: two runs of line 1 with a hole each at Alfa, two pieces of every-day trips
# that fit both; a piece of line 2 that fits by place and time; one that comes back too late; a hole between depot trips)
HOLES = [
    ("n1", "R1", "WK", "", [("B1", 1200, 1), ("A1", 1230, 1)]),
    ("n2", "R1", "WK", "", [("A2", 1500, 1), ("B1", 1530, 1)]),
    ("m1", "R1", "WE", "", [("B1", 1200, 1), ("A1", 1230, 1)]),
    ("p1", "R1", "WK", "", [("B1", 1215, 1), ("A1", 1245, 1)]),
    ("p2", "R1", "WK", "", [("A2", 1515, 1), ("B1", 1545, 1)]),
    ("m2", "R1", "WE", "", [("B1", 1200, 1), ("A1", 1230, 1)]),
    ("g1", "R1", "DAY", "", [("A2", 1275, 1), ("B1", 1305, 1)]),
    ("g2", "R1", "DAY", "", [("B2", 1315, 1), ("A1", 1480, 1)]),
    ("m3", "R1", "WE", "", [("B1", 1200, 1), ("A1", 1230, 1)]),
    ("f1", "R1", "DAY", "", [("A2", 1260, 1), ("B1", 1290, 1)]),
    ("f2", "R1", "DAY", "", [("B2", 1300, 1), ("A1", 1465, 1)]),
    ("m4", "R1", "WE", "", [("B1", 1200, 1), ("A1", 1230, 1)]),
    ("o1", "R2", "DAY", "", [("A2", 1240, 1), ("A1", 1470, 1)]),
    ("m5", "R1", "WE", "", [("B1", 1200, 1), ("A1", 1230, 1)]),
    ("l1", "R1", "DAY", "", [("A2", 1234, 1), ("A1", 1514, 1)]),
    ("m6", "R1", "WE", "", [("B1", 1200, 1), ("A1", 1230, 1)]),
    ("d1", "R1", "WK", "", [("B1", 1200, 1), ("DEP", 1235, 8)]),
    ("d2", "R1", "WK", "", [("DEP", 1495, 7), ("B1", 1530, 1)]),
]


# (the same in a feed, for the page: w1 waits 58 min for w4, w2 20 min for w3)
WAITS = [
    ("w1", "R1", "WE", "", [("C1", 600, 1), ("A1", 660, 1)]), ("x1", "R1", "WK", "", [("C1", 600, 1), ("A1", 660, 1)]),
    ("w2", "R1", "WE", "", [("C1", 630, 1), ("A1", 690, 1)]), ("x2", "R1", "WK", "", [("C1", 600, 1), ("A1", 660, 1)]),
    ("w3", "R1", "WE", "", [("A2", 710, 1), ("C1", 770, 1)]), ("x3", "R1", "WK", "", [("C1", 600, 1), ("A1", 660, 1)]),
    ("w4", "R1", "WE", "", [("A2", 718, 1), ("C1", 780, 1)]),
]


class Holes(unittest.TestCase):
    """Rule 2b (#1299): a piece filed apart fills the hole of the run it belongs to."""

    def test_the_holes_are_filled_first_in_first_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "holes.zip")
            make_feed(path, HOLES)
            trips, stops, _ = V.load(path, MONDAY)
        got = V.runs(trips, stops, XY, FACTS)[0]
        by = {r["trips"][0].id: ([t.id for t in r["trips"]], r["stitched"]) for r in got}
        # n1 arrives first and takes the piece leaving first (f, filed after g); p1 the next
        self.assertEqual(by["n1"], (["n1", "f1", "f2", "n2"], [("n1", "f1"), ("f2", "n2")]))
        self.assertEqual(by["p1"], (["p1", "g1", "g2", "p2"], [("p1", "g1"), ("g2", "p2")]))
        # another line's, a piece back too late for either hole and a break between depot trips stay as they are
        self.assertEqual(by["d1"][0], ["d1", "d2"])
        self.assertEqual((by["o1"][0], by["l1"][0]), (["o1"], ["l1"]))
        self.assertEqual(len(got), 5)
        self.assertEqual([len(r["vehicles"]) for r in got if r["trips"][0].id in ("n1", "p1")], [1, 1])

    def test_a_piece_in_a_hole_may_have_its_own_hole_filled(self):
        def piece(*trips):
            out = []
            for tid, a, dep, b, arr in trips:
                t = V.Trip(tid, "1", "s", "")
                t.first, t.dep, t.last, t.arr, t.active = a, dep * 60, b, arr * 60, True
                out.append(t)
            return out
        pcs, joins = V.fill_holes([piece(("a", "B1", 0, "A1", 30), ("b", "A1", 600, "B1", 630)),
                                   piece(("y", "B1", 160, "B1", 400)),
                                   piece(("c", "A2", 60, "B1", 90), ("d", "B1", 440, "A1", 560))], XY)
        self.assertEqual([[t.id for t in p] for p in pcs], [["a", "c", "d", "b"], ["y"]])   # (y comes 70 min after c)
        pcs, joins = V.fill_holes([piece(("a", "B1", 0, "A1", 30), ("b", "A1", 600, "B1", 630)),
                                   piece(("y", "B1", 150, "B1", 400)),
                                   piece(("c", "A2", 60, "B1", 90), ("d", "B1", 440, "A1", 560))], XY)
        self.assertEqual([[t.id for t in p] for p in pcs], [["a", "c", "y", "d", "b"]])
        self.assertEqual(joins, {"a": "c", "c": "y", "y": "d", "d": "b"})


class Stitch(unittest.TestCase):
    """Rule 2 on hand-made pieces: one open end, candidate starts."""

    def piece(self, tid, line, first, dep, last, arr, op0=1, op1=1, block=""):
        t = V.Trip(tid, line, "S", block)
        t.dep, t.arr, t.first, t.last, t.op0, t.op1, t.active, t.rows = dep, arr, first, last, op0, op1, True, 2
        return [t]

    def stitch(self, pcs):
        return V.stitch(pcs, V.Depots(FACTS, {}, XY), XY)

    def test_the_layover_window_and_the_terminus(self):
        end = self.piece("a", "1", "C1", 0, "A1", 3600)
        for start, ok in ((self.piece("b", "1", "A2", 3600 + 60, "B1", 9000), False),   # 1 min: no tram turns so fast
                          (self.piece("b", "1", "A2", 3600 + 180, "B1", 9000), True),   # 3 min
                          (self.piece("b", "1", "A2", 3600 + 3601, "B1", 9000), False),  # over an hour
                          (self.piece("b", "1", "B1", 3600 + 600, "C1", 9000), False)):  # another terminus
            self.assertEqual(self.stitch([end, start]), {0: 1} if ok else {}, start[0].first)
        block = self.piece("b", "2", "A1", 3600, "B1", 9000, block="X")
        end[0].block = "X"
        self.assertEqual(self.stitch([end, block]), {0: 1})  # (a block pair continues at once)

    def test_closed_pieces_are_not_joined(self):
        self.assertEqual(self.stitch([self.piece("a", "1", "C1", 0, "A1", 3600, op1=8),
                                      self.piece("b", "1", "A1", 4200, "B1", 9000)]), {})
        self.assertEqual(self.stitch([self.piece("a", "1", "C1", 0, "A1", 3600),
                                      self.piece("b", "1", "A1", 4200, "B1", 9000, op0=7)]), {})

    def test_the_same_line_first_then_the_first_to_arrive(self):
        pcs = [self.piece("x2", "2", "C1", 0, "A1", 3000),   # arrived first, but another line
               self.piece("x1", "1", "C1", 0, "A1", 3300),
               self.piece("y1", "1", "C1", 0, "A2", 3400),
               self.piece("d", "1", "A1", 3900, "B1", 9000)]
        self.assertEqual(self.stitch(pcs), {1: 3})

    def test_waits_up_to_45_minutes_are_joined_before_longer_ones(self):
        # (#1299: e1 arrived first and would take s1 after 50 min; e2, 20 min before s1, is the usual wait)
        e1, e2 = self.piece("e1", "1", "C1", 0, "A1", 3600), self.piece("e2", "1", "C1", 0, "A1", 5400)
        s1, s2 = self.piece("s1", "1", "A2", 6600, "B1", 9000), self.piece("s2", "1", "A2", 7100, "B1", 9500)
        self.assertEqual(self.stitch([e1, e2, s1]), {1: 2})
        self.assertEqual(self.stitch([e1, s1]), {0: 1})            # (50 min, with nothing else to take)
        self.assertEqual(self.stitch([e1, e2, s1, s2]), {1: 2, 0: 3})  # (58 min, once s1 is taken)
        self.assertEqual(V.stitch([e1, s1], None, XY, gap=1800), {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
