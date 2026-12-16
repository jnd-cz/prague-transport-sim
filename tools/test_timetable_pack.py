# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/timetable_pack.py (#1210): a GTFS feed packed into the network and timetable files and read back.

    python -P -E tools/test_timetable_pack.py

On synthetic feeds: every day's trips, stop times and stops come back as the feed has them; the network as read;
a stretch two shapes share is stored once; each mode's time unit; the same feed packs to the same bytes and names;
a night's merge keeps the old days before the new feed's first and takes the new feed's from it; the trams' runs come
back as tools/vehicle_runs.py gives them. On the pinned feed (raw/PID_GTFS.zip, when fetched): two days round trip,
their tram runs among them, and the sizes.
"""
import datetime as dt
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vehicle_runs as T  # noqa: E402
import timetable_pack as P  # noqa: E402
import vehicle_runs as V  # noqa: E402

MON = dt.date(2026, 1, 5)
STOPS = {"A": (50.080000, 14.420000), "B": (50.081000, 14.425000), "C": (50.082000, 14.430000),
         "D": (50.079000, 14.431000), "P": (50.080001, 14.420001)}


def feed(path, start="20260105", end="20260111", tram_b_minute=10, extra=()):
    """A small feed: tram 1 A-B-C and back (shape S1, S2), bus 100 A-B-D (shape S3 shares A-B with S1), a metro trip
    with 5 s times; weekday and weekend services. `tram_b_minute`: the first tram's minute at B (a changed trip)."""
    files = {
        "transfers.txt": ["from_stop_id,to_stop_id,transfer_type,min_transfer_time,from_trip_id,to_trip_id,max_waiting_time",
                          "A,B,2,120,,,", "B,C,1,,1_1_260101,100_1_260101,600"],
        "pathways.txt": ["from_stop_id,to_stop_id,is_bidirectional,traversal_time", "A,C,1,25"],
        "feed_info.txt": ["feed_publisher_name,feed_publisher_url,feed_lang,feed_start_date,feed_end_date",
                          f"T,https://example.org,cs,{start},{end}"],
        "agency.txt": ["agency_id,agency_name,agency_url,agency_timezone", "99,Dopravní podnik,https://dpp.cz,Europe/Prague"],
        "routes.txt": ["route_id,agency_id,route_short_name,route_long_name,route_type,route_color,route_text_color,is_night",
                       'R1,99,1,"Alfa - Cé",0,7A0603,FFFFFF,0', "R100,99,100,Bus,3,007DA8,FFFFFF,0",
                       "RA,99,A,Metro,1,00A562,FFFFFF,0"],
        "calendar.txt": ["service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date",
                         f"WK,1,1,1,1,1,0,0,{start},20260131", f"WE,0,0,0,0,0,1,1,{start},20260131"],
        "calendar_dates.txt": ["service_id,date,exception_type", "WK,20260106,2"],
        "stops.txt": ["stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station,wheelchair_boarding,platform_code,"
                      "zone_id,asw_node_id,asw_stop_id"]
        + [f"{s},Stop {s},{la:.6f},{lo:.6f},0,{'P' if s == 'A' else ''},1,{s.lower()},P,{10 + i},1"
           for i, (s, (la, lo)) in enumerate(STOPS.items()) if s != "P"]
        + ["P,Stanice,50.080001,14.420001,1,,0,,P,10,"],
        "shapes.txt": ["shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence,shape_dist_traveled"],
        "trips.txt": ["route_id,service_id,trip_id,trip_headsign,direction_id,block_id,shape_id,wheelchair_accessible,"
                      "bikes_allowed,exceptional"],
        "stop_times.txt": ["trip_id,arrival_time,departure_time,stop_id,stop_sequence,stop_headsign,pickup_type,"
                           "drop_off_type,shape_dist_traveled,trip_operation_type,bikes_allowed"],
    }
    shapes = {"S1": ["A", "B", "C"], "S2": ["C", "B", "A"], "S3": ["A", "B", "D"]}
    km = {}
    for sid, seq in shapes.items():
        d, k = 0.0, 1
        for i, s in enumerate(seq):
            if i:
                (la0, lo0), (la1, lo1) = STOPS[seq[i - 1]], STOPS[s]
                for f in (0.5, 1.0):   # (a point between the stops, then the stop)
                    la, lo = la0 + (la1 - la0) * f, lo0 + (lo1 - lo0) * f
                    d += 0.2
                    files["shapes.txt"].append(f"{sid},{la:.6f},{lo:.6f},{k},{d:.6f}")
                    k += 1
            else:
                files["shapes.txt"].append(f"{sid},{STOPS[s][0]:.6f},{STOPS[s][1]:.6f},{k},0.000000")
                k += 1
            km[(sid, i)] = d

    def trip(route, svc, tid, head, shape, times, op=None, block=""):
        files["trips.txt"].append(f'{route},{svc},{tid},"{head}",0,{block},{shape},1,1,0')
        for i, (s, a, b) in enumerate(times):
            o = (op or {}).get(i, 1)
            hs = "Přes Bé" if (tid == "1_1_260101" and i == 0) else ""
            files["stop_times.txt"].append(f"{tid},{a},{b},{s},{i + 1},{hs},0,{3 if route == 'R100' else 0},"
                                           f"{km[(shape, i)]:.6f},{o},1")
    m = tram_b_minute
    trip("R1", "WK", "1_1_260101", "Cé", "S1", [("A", "06:00:00", "06:00:00"), ("B", f"06:{m:02d}:00", f"06:{m:02d}:00"),
                                                ("C", "06:20:00", "06:20:00")], op={0: 7})
    trip("R1", "WK", "1_2_260101", "Alfa", "S2", [("C", "06:30:00", "06:30:00"), ("B", "06:40:00", "06:41:00"),
                                                  ("A", "06:50:00", "06:50:00")], op={2: 8})
    trip("R1", "WE", "1_3_260101", "Cé", "S1", [("A", "08:00:00", "08:00:00"), ("B", "08:10:00", "08:10:00"),
                                                ("C", "08:20:00", "08:20:00")])
    for k in range(3):   # (three buses on one profile: the same stops and times, shifted)
        h = 7 + k
        trip("R100", "WK", f"100_{k + 1}_260101", "Dé", "S3", [("A", f"{h:02d}:00:00", f"{h:02d}:00:00"),
                                                              ("B", f"{h:02d}:07:00", f"{h:02d}:07:00"),
                                                              ("D", f"{h:02d}:15:00", f"{h:02d}:15:00")])
    trip("RA", "WE", "metro-1", "Cé", "S1", [("A", "09:00:05", "09:00:25"), ("B", "09:01:40", "09:02:00"),
                                             ("C", "09:03:15", "09:03:15")])
    for x in extra:
        trip(*x)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, rows in files.items():
            z.writestr(n, "﻿" + "\n".join(rows) + "\n")


def read(*parts):
    with open(os.path.join(*parts), "rb") as f:
        return f.read()


def per_day(tm, i):
    return {t["id"]: {k: v for k, v in t.items() if k != "days"} for t in tm["trips"] if t["days"] >> i & 1}


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def packed(self, src, out="out", created="2026-01-05T00:00:00+01:00", **kw):
        net, tm = P.read_feed(src, kw.get("first"), kw.get("days"))
        names = P.pack(net, tm, self.path(out), created)
        data = [read(self.path(out), n) for n in names]
        net2 = P.decode_network(data[0])
        return net, tm, net2, P.decode_timetable(data[1], net2), names, data

    def test_every_days_trips_and_the_network_come_back(self):
        src = self.path("f.zip")
        feed(src)
        net, tm, net2, tm2, names, _ = self.packed(src)
        self.assertEqual(net2, net)
        self.assertEqual(tm2["transfers"], {"walk": [["A", "B", 120], ["A", "C", 25], ["C", "A", 25]],
                                            "timed": [["B", "C", "1_1_260101", "100_1_260101", 600]]})
        self.assertEqual(tm2["days"], 7)
        for i in range(7):
            self.assertEqual(per_day(tm2, i), per_day(tm, i), f"day {i}")
        self.assertEqual(sorted(per_day(tm2, 0)), ["100_1_260101", "100_2_260101", "100_3_260101", "1_1_260101", "1_2_260101"])
        self.assertEqual(sorted(per_day(tm2, 1)), [])                       # (WK removed on the 6th)
        self.assertEqual(sorted(per_day(tm2, 5)), ["1_3_260101", "metro-1"])  # (Saturday)
        t = per_day(tm2, 0)["1_2_260101"]
        self.assertEqual([(c["stop"], c["arr"], c["dep"], c["op"]) for c in t["calls"]],
                         [("C", 23400, 23400, 1), ("B", 24000, 24060, 1), ("A", 24600, 24600, 8)])
        self.assertEqual(per_day(tm2, 0)["1_1_260101"]["calls"][0]["headsign"], "Přes Bé")
        self.assertEqual(net2["routes"]["R1"]["long"], "Alfa - Cé")
        self.assertEqual((net2["stops"]["A"]["parent"], net2["stops"]["A"]["lat"], net2["stops"]["P"]["aswStop"]),
                         ("P", 5008000, None))
        self.assertRegex(names[0], r"^network-[0-9a-f]{8}\.ttp$")
        self.assertRegex(names[1], r"^timetable-20260105-7-[0-9a-f]{8}\.ttp$")

    def test_shared_stretches_profiles_and_units(self):
        src = self.path("f.zip")
        feed(src)
        _, _, _, tm2, _, data = self.packed(src)
        kind, sec = P.read_file(data[0])
        g = P._cols(sec["segments"], P.COLUMNS[P.NETWORK]["segments"], None)
        # S1 A-B-C, S2 C-B-A, S3 A-B-D: A-B once for S1 and S3, so 5 segments of 3 points
        self.assertEqual(g["points"], [3, 3, 3, 3, 3])
        sh = P.decode_network(data[0])["shapes"]
        self.assertEqual(sh["S1"][0], sh["S3"][0])
        kind, sec = P.read_file(data[1])
        pr = P._cols(sec["profiles"], P.COLUMNS[P.TIMETABLE]["profiles"], None)
        self.assertEqual(len(pr["sequence"]), 5)   # (the three buses share one)
        self.assertEqual(tm2["meta"]["units"], {"0": 60, "1": 5, "3": 60})

    def test_the_same_feed_packs_to_the_same_bytes(self):
        src = self.path("f.zip")
        feed(src)
        a = self.packed(src, "a")
        b = self.packed(src, "b")
        c = self.packed(src, "c", created="2026-01-06T00:00:00+01:00")
        self.assertEqual(a[5], b[5])
        self.assertEqual(a[4], b[4])
        self.assertEqual(c[4][0], a[4][0])       # (the network's name follows its contents alone)
        self.assertNotEqual(c[4][1], a[4][1])    # (the timetable's meta says when it was made)

    def test_a_nights_merge_keeps_the_old_days_and_takes_the_new(self):
        old, new = self.path("old.zip"), self.path("new.zip")
        feed(old)                                                        # 01-05 .. 01-11
        feed(new, start="20260108", end="20260114", tram_b_minute=12,    # 01-08 .. 01-14: the first tram changed
             extra=[("R1", "WK", "1_9_260108", "Cé", "S1", [("A", "10:00:00", "10:00:00"), ("B", "10:10:00", "10:10:00"),
                                                           ("C", "10:20:00", "10:20:00")])])
        onet, otm, *_ = self.packed(old, "o")
        nnet, ntm, *_ = self.packed(new, "n")
        mnet, mtm = P.merge(onet, otm, nnet, ntm, dt.date(2026, 1, 8))
        names = P.pack(mnet, mtm, self.path("m"), "x")
        net2 = P.decode_network(read(self.path("m"), names[0]))
        tm2 = P.decode_timetable(read(self.path("m"), names[1]), net2)
        self.assertEqual((tm2["first"], tm2["days"]), (MON, 10))
        b_minute = lambda i: per_day(tm2, i)["1_1_260101"]["calls"][1]["arr"] // 60 % 60  # noqa: E731
        self.assertEqual(b_minute(0), 10)      # (Monday 01-05: the old feed's)
        self.assertEqual(b_minute(3), 12)      # (Thursday 01-08: the new feed's)
        self.assertNotIn("1_9_260108", per_day(tm2, 2))
        self.assertIn("1_9_260108", per_day(tm2, 3))
        for i in (0, 2):
            self.assertEqual(per_day(tm2, i), per_day(otm, i))
        for i in range(3, 10):
            self.assertEqual(per_day(tm2, i), per_day(ntm, i - 3))
        # (an unchanged trip is one row with its days joined)
        self.assertEqual(sum(1 for t in tm2["trips"] if t["id"] == "100_1_260101"), 1)
        self.assertEqual(sum(1 for t in tm2["trips"] if t["id"] == "1_1_260101"), 2)
        # weeks later the old days leave the window
        mnet, mtm = P.merge(mnet, tm2, nnet, ntm, dt.date(2026, 2, 20))
        self.assertEqual((mtm["first"], mtm["days"]), (dt.date(2026, 1, 8), 7))

    def test_the_trams_runs_come_back_as_vehicle_runs_gives_them(self):
        src = self.path("runs.zip")
        T.make_feed(src)
        keep = V.read_facts, V.places
        V.read_facts, V.places = (lambda *a: T.FACTS), (lambda stops: {s: T.XY[s] for s in stops})
        try:
            net, tm = P.read_feed(src, T.MONDAY, 6)
            P.tram_runs(src, tm, [("sat.order.json", [["t1", "t7", "t8", "t4"]])])
            names = P.pack(net, tm, self.path("r"), "x")
            net2 = P.decode_network(read(self.path("r"), names[0]))
            tm2 = P.decode_timetable(read(self.path("r"), names[1]), net2)
            self.assertEqual(tm2["runs"], [{**c, "runs": [{**r} for r in c["runs"]]} for c in tm["runs"]])
            # Monday-Friday chain alike, Saturday borrows the order: two chainings
            self.assertEqual([c["days"] for c in tm2["runs"]], [0b011111, 0b100000])
            mon = [r["trips"] for r in tm2["runs"][0]["runs"]]
            trips, stops, _ = V.load(src, T.MONDAY)
            self.assertEqual(mon, [tuple(t.id for t in r["trips"]) for r in V.runs(trips, stops, T.XY, T.FACTS)[0]])
            sat = tm2["runs"][1]["runs"]
            self.assertEqual([(r["trips"], r["order"], r["stitches"]) for r in sat],
                             [(("t1", "t7", "t8", "t4"), "sat.order.json", 0)])
            self.assertEqual(sat[0]["stretches"], ((4, "Depo", "Depo", 3),))
        finally:
            V.read_facts, V.places = keep


@unittest.skipUnless(os.path.exists(V.GTFS_ZIP), "needs raw/PID_GTFS.zip (python -I tools/snapshot.py fetch)")
class Pinned(unittest.TestCase):
    def test_two_days_of_the_pinned_feed(self):
        with tempfile.TemporaryDirectory() as tmp:
            net, tm = P.read_feed(V.GTFS_ZIP, dt.date(2026, 10, 21), 4)
            P.tram_runs(V.GTFS_ZIP, tm)
            names = P.pack(net, tm, tmp, "x")
            sizes = [os.path.getsize(os.path.join(tmp, n)) for n in names]
            net2 = P.decode_network(read(tmp, names[0]))
            tm2 = P.decode_timetable(read(tmp, names[1]), net2)
        print(f"  the pinned feed, 2026-10-21 and 3 days on, every mode: network {sizes[0] / 1e6:.2f} MB, "
              f"timetable {sizes[1] / 1e6:.2f} MB; {len(tm['trips'])} trips, {len(tm['runs'])} tram chainings")
        self.assertEqual(net2, net)
        for i in (0, 3):
            self.assertEqual(per_day(tm2, i), per_day(tm, i))
        self.assertEqual(tm2["runs"], tm["runs"])
        self.assertEqual(sum(len(c["runs"]) for c in tm2["runs"] if c["days"] & 1), 482)  # (the weekday's runs)


if __name__ == "__main__":
    unittest.main()
