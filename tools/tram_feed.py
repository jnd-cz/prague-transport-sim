# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trams' timetable package for the page (#985): the pinned PID GTFS (raw/PID_GTFS.zip) cut to its tram routes,
every day type kept, as data/tram.gtfs.zip. The page reads it as its default timetable for the vehicle runs
(src/gtfsRuns.js, src/runCards.js); a zip the player loads goes beside it.

    python -I tools/tram_feed.py                          # raw/PID_GTFS.zip -> data/tram.gtfs.zip
    python -I tools/tram_feed.py --gtfs FEED.zip --out OUT.zip

Kept: the tram routes (route_type 0) and their agencies; their trips and stop times, each line as the source wrote it
and in its order (the order is the operator's vehicle schedules, tools/vehicle_runs.py); the stops they use with their
parent stations; the services they run on (calendar, calendar_dates); their shapes; feed_info. The rest of the feed
(buses, metro, trains, ferries, transfers, pathways) is left out: 52 MB → 6.5 MB on the feed of 2026-10-21.
The zip is written the same way from the same source: fixed entry times, deflate level 9, so its hash follows the
source alone.
"""
import argparse
import csv
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GTFS_ZIP = os.path.join(ROOT, "raw", "PID_GTFS.zip")
OUT = os.path.join(ROOT, "data", "tram.gtfs.zip")
STAMP = (2000, 1, 1, 0, 0, 0)
# the files kept, in this order, each with the column its rows are kept by (None: every row)
FILES = ("feed_info.txt", "agency.txt", "routes.txt", "trips.txt", "stop_times.txt", "stops.txt", "calendar.txt",
         "calendar_dates.txt", "shapes.txt")


def lines(z, name):
    """(header fields, [(fields, the line as written)]) of a CSV entry; a field is parsed only where needed."""
    with z.open(name) as f:
        text = io.TextIOWrapper(f, encoding="utf-8-sig", newline="")
        head = next(csv.reader([text.readline()]))
        for line in text:
            if line.strip():
                yield head, line


def fields(line):
    return line.rstrip("\r\n").split(",") if '"' not in line else next(csv.reader([line]))


def cut(src, dst):
    """Write the trams' part of the GTFS zip `src` to `dst`; returns {file: rows kept}."""
    with zipfile.ZipFile(src) as z:
        names = set(z.namelist())
        out, kept = {}, {}

        def keep(name, test):
            if name not in names:
                return
            rows, head = [], None
            for head, line in lines(z, name):
                if test(dict(zip(head, fields(line)))):
                    rows.append(line if line.endswith("\n") else line + "\n")
            if head is None:  # (an empty file: its header alone)
                with z.open(name) as f:
                    head = next(csv.reader([io.TextIOWrapper(f, encoding="utf-8-sig").readline()]))
            out[name] = ",".join(head) + "\n" + "".join(rows)
            kept[name] = len(rows)

        keep("routes.txt", lambda r: r["route_type"] == "0")
        routes = {r["route_id"]: r for r in csv.DictReader(io.StringIO(out["routes.txt"]))}
        agencies = {r.get("agency_id", "") for r in routes.values()}
        keep("agency.txt", lambda r: r.get("agency_id", "") in agencies or len(agencies) == 1 and "" in agencies)
        trips, services, shapes = set(), set(), set()

        def tram_trip(r):
            if r["route_id"] not in routes:
                return False
            trips.add(r["trip_id"])
            services.add(r["service_id"])
            shapes.add(r.get("shape_id", ""))
            return True

        keep("trips.txt", tram_trip)
        stops = set()

        def tram_stop_time(r):
            if r["trip_id"] not in trips:
                return False
            stops.add(r["stop_id"])
            return True

        keep("stop_times.txt", tram_stop_time)
        parents = set()
        if "stops.txt" in names:
            for head, line in lines(z, "stops.txt"):
                r = dict(zip(head, fields(line)))
                if r["stop_id"] in stops and r.get("parent_station"):
                    parents.add(r["parent_station"])
        keep("stops.txt", lambda r: r["stop_id"] in stops or r["stop_id"] in parents)
        keep("calendar.txt", lambda r: r["service_id"] in services)
        keep("calendar_dates.txt", lambda r: r["service_id"] in services)
        keep("shapes.txt", lambda r: r["shape_id"] in shapes)
        keep("feed_info.txt", lambda r: True)
    with replacing(dst, "wb") as fh:
        with zipfile.ZipFile(fh, "w") as zo:
            for name in FILES:
                if name in out:
                    info = zipfile.ZipInfo(name, date_time=STAMP)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.create_system = 3   # (else the system it was made on: other bytes from Windows, #1618)
                    zo.writestr(info, out[name].encode("utf-8"), compresslevel=9)
    return kept


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gtfs", default=GTFS_ZIP, help="the GTFS zip (default: the pinned raw/PID_GTFS.zip)")
    ap.add_argument("--out", default=OUT, help="the package (default: data/tram.gtfs.zip)")
    a = ap.parse_args(argv)
    kept = cut(a.gtfs, a.out)
    print(", ".join(f"{k} {v}" for k, v in kept.items()))
    print(f"{os.path.getsize(a.gtfs) / 1e6:.1f} MB -> {os.path.getsize(a.out) / 1e6:.1f} MB: {os.path.relpath(a.out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
