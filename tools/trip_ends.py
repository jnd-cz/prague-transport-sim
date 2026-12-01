# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where each line's trips start and end in the pinned timetable (raw/PID_GTFS.zip, #715, #940): the first and last stop
with their platforms and the depot markers (PID's trip_operation_type on the stop times: 7 a pull-out, 8 a pull-in, 9 and
10 off the route), counted per pair; and, for one stop, its trips by hour with their service days and dates.

    python -P -E -X utf8 tools/trip_ends.py 9,17,22            # each line's (from, to, markers): trips
    python -P -E -X utf8 tools/trip_ends.py 9 --stop "Hotel Golf"   # line 9's trips starting or ending there, by hour

It answers what a timetable does at a terminus: which platform a line arrives at and leaves from, which trips run into
or out of a depot (marked or not), and when a variant runs (Hotel Golf's starts all day only on a diversion's weekend).
"""
import argparse
import csv
import io
import os
import sys
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def trip_ends(rows):
    """{trip: (first (seq, time, stop), last (seq, time, stop), markers)} from stop-time rows (trip, seq, time, stop,
    trip_operation_type); a marker other than '' and '1' is kept."""
    first, last, ops = {}, {}, defaultdict(set)
    for t, seq, tm, stop, op in rows:
        if t not in first or seq < first[t][0]:
            first[t] = (seq, tm, stop)
        if t not in last or seq > last[t][0]:
            last[t] = (seq, tm, stop)
        if op not in ("", "1", None):
            ops[t].add(op)
    return {t: (first[t], last[t], "/".join(sorted(ops[t])) or "-") for t in first}


def days_of(cal):
    """A calendar row's days as MTWTFSS with dots."""
    return "".join("MTWTFSS"[i] if cal.get(d) == "1" else "." for i, d in enumerate(DAYS))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lines", help="the lines, by their short names: 9,17")
    ap.add_argument("--stop", help="only trips starting or ending at this stop name, by hour")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    want = set(a.lines.split(","))
    with zipfile.ZipFile(os.path.join(ROOT, "raw", "PID_GTFS.zip")) as z:
        rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig"))  # noqa: E731
        routes = {r["route_id"]: r["route_short_name"] for r in rd("routes.txt")
                  if r["route_short_name"] in want and r["route_type"] == "0"}
        trips = {r["trip_id"]: r for r in rd("trips.txt") if r["route_id"] in routes}
        stops = {r["stop_id"]: (r["stop_name"], r["platform_code"]) for r in rd("stops.txt")}
        cal = {r["service_id"]: r for r in rd("calendar.txt")}
        extra = defaultdict(lambda: [0, 0])
        for r in rd("calendar_dates.txt"):
            extra[r["service_id"]][int(r["exception_type"]) - 1] += 1
        rows = ((r["trip_id"], int(r["stop_sequence"]), r["departure_time"], r["stop_id"], r.get("trip_operation_type", ""))
                for r in rd("stop_times.txt") if r["trip_id"] in trips)
        ends = trip_ends(rows)
    name = lambda s: f"{stops[s][0]} {stops[s][1]}".strip()  # noqa: E731
    if a.stop:
        by = Counter()
        for t, (f, la, mk) in ends.items():
            if stops[f[2]][0] != a.stop and stops[la[2]][0] != a.stop:
                continue
            c = cal.get(trips[t]["service_id"], {})
            how = f"starts {name(f[2])}" if stops[f[2]][0] == a.stop else f"ends {name(la[2])}"
            by[(routes[trips[t]["route_id"]], how, (f if how.startswith("starts") else la)[1][:2], days_of(c),
                c.get("start_date", "?"), c.get("end_date", "?"), tuple(extra[trips[t]["service_id"]]), mk)] += 1
        print(f"trips starting or ending at {a.stop}: line, how, hour, days, from, to, (dates added, removed), markers: trips")
        for k, n in sorted(by.items()):
            print(" ", k, n)
        return
    per = defaultdict(Counter)
    for t, (f, la, mk) in ends.items():
        per[routes[trips[t]["route_id"]]][(name(f[2]), name(la[2]), mk)] += 1
    for ln in sorted(per, key=lambda x: (len(x), x)):
        print(f"\nline {ln}: {sum(per[ln].values())} trips (from, to, markers: 7 pull-out, 8 pull-in, 9/10 off the route)")
        for (f, t, mk), n in per[ln].most_common():
            print(f"  {n:5}  {f:32} -> {t:32} {mk}")


if __name__ == "__main__":
    main()
