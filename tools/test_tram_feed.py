# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tram_feed.py: the trams' part of a GTFS zip, in the source's order, the same runs as the whole feed (#985).

    python -P -E tools/test_tram_feed.py      (the pinned feed's part needs raw/)
"""
import csv
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_vehicle_runs as T  # noqa: E402
import tram_feed  # noqa: E402
import vehicle_runs as V  # noqa: E402

PINNED = os.path.join(tram_feed.ROOT, "raw", "PID_GTFS.zip")


def rows(path, name):
    with zipfile.ZipFile(path) as z:
        return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")))


def run_trips(path, date, xy=None, facts=None):
    trips, stops, _ = V.load(path, date)
    res, *_ = V.runs(trips, stops, xy if xy is not None else V.places(stops), facts or V.read_facts())
    return [(r["group"], r["number"], r["depot"], [t.id for t in r["trips"]]) for r in res]


class Cut(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src, self.dst = os.path.join(self.tmp.name, "feed.zip"), os.path.join(self.tmp.name, "tram.zip")

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_trams_alone_in_the_sources_order(self):
        T.make_feed(self.src)
        kept = tram_feed.cut(self.src, self.dst)
        self.assertEqual([r["route_id"] for r in rows(self.dst, "routes.txt")], ["R1", "R2", "R9"])
        self.assertEqual([r["trip_id"] for r in rows(self.dst, "trips.txt")], ["t1", "t2", "t3", "t4", "t5", "t6", "t7", "t8"])
        st = rows(self.dst, "stop_times.txt")
        self.assertNotIn("b1", {r["trip_id"] for r in st})
        self.assertEqual(st, [r for r in rows(self.src, "stop_times.txt") if r["trip_id"] != "b1"])
        self.assertEqual({r["stop_id"] for r in rows(self.dst, "stops.txt")}, set(T.XY) - {"C1"})  # (C1: the bus's)
        self.assertEqual(rows(self.dst, "trips.txt")[0]["trip_headsign"], "x, y")  # (a quoted field kept as written)
        self.assertEqual(kept["trips.txt"], 8)
        for date in (T.MONDAY, T.SATURDAY):
            self.assertEqual(run_trips(self.dst, date, T.XY, T.FACTS), run_trips(self.src, date, T.XY, T.FACTS))

    def test_the_same_bytes_from_the_same_source(self):
        T.make_feed(self.src)
        tram_feed.cut(self.src, self.dst)
        again = os.path.join(self.tmp.name, "again.zip")
        tram_feed.cut(self.src, again)
        self.assertEqual(open(self.dst, "rb").read(), open(again, "rb").read())

    def test_the_same_bytes_on_windows(self):
        T.make_feed(self.src)
        tram_feed.cut(self.src, self.dst)
        other = os.path.join(self.tmp.name, "other.zip")
        for system in ("win32", "linux"):    # (zipfile writes the system it runs on into each entry, #1618)
            with mock.patch.object(sys, "platform", system):
                tram_feed.cut(self.src, other)
            self.assertEqual(open(self.dst, "rb").read(), open(other, "rb").read(), system)

    @unittest.skipUnless(os.path.exists(PINNED), "needs raw/PID_GTFS.zip (python -I tools/snapshot.py fetch)")
    def test_the_pinned_feed_gives_the_same_runs(self):
        tram_feed.cut(PINNED, self.dst)
        self.assertLess(os.path.getsize(self.dst), 10e6)
        for date in (dt.date(2026, 10, 21), dt.date(2026, 10, 25)):
            self.assertEqual(run_trips(self.dst, date), run_trips(PINNED, date), str(date))


if __name__ == "__main__":
    unittest.main(verbosity=2)
