# SPDX-License-Identifier: AGPL-3.0-or-later
"""Vehicle runs from a PID GTFS feed (#985): the trams' trips chained into each vehicle's day, its run number and depot.

    python -P -E tools/vehicle_runs.py                       # the pinned feed (raw/PID_GTFS.zip), its first day
    python -P -E tools/vehicle_runs.py --gtfs FEED.zip --date 2026-12-05 --lines 9,17 --json OUT.json
    python -P -E tools/vehicle_runs.py --calibrate           # how well the stitching restores cut runs
    python -P -E tools/vehicle_runs.py --gtfs FEED.zip --date D --layout OTHER.zip --layout X.order.json  # borrow an order

The rule (docs/knowledge.md, PID timetable; measured on #985):
1. **Pieces.** The tram trips active on the date, in `trips.txt` order (the operator's vehicle schedules, grouped by
   line, then day type, then run). A trip that starts before the previous one ended, or an inactive tram trip lying
   between two active ones, starts a new piece. A feed lays out run by run only the day type it was released on: a
   day of another type borrows the order of a feed released on its type (`--layout`: of those given, the one holding
   the most of the day's trips, if more than the feed's own release day and at least HELD of the day's; its pieces
   first, the day's other trips by rule 1 after them; #1201). An order holding less misleads: on the holiday days of
   2026-12 those held 16-50 % and gave more wrong joins than the feed's own pieces on every day measured, an ordinary
   day's holds 97-100 % (#1299). With Wednesday's order, a weekday read from a Sunday feed gets every run number the
   realtime reports, against 1 in 5 (docs/knowledge.md).
2. **Stitching.** A piece's end is closed where the vehicle goes to a depot (the last row's `trip_operation_type` 8),
   its start where it comes from one (7); midday breaks stay inside a piece. (A depot's gate stop does not close a
   piece: several termini are gates, Vozovna Kobylisy, Starý Hloubětín, and a tram turning there goes on.) Open ends
   are joined to open starts of other pieces at the same terminus (within RADIUS), the start MIN_LAYOVER to GAP after
   the end (a `block_id` pair at once), the line free to change: at each departure, among the waiting arrivals, the
   same block, then the same line, then the one that arrived first. Waits up to USUAL are joined first, then what is
   still open up to GAP: on the street 99 % of the layovers are within 45 min, the rest mostly late in the evening
   (122 of 45-60 min, 24 longer; 72 h of realtime, #1299), and a long wait offered at once takes other trams' trips. Weekends need it (every-day trips are stored
   inside the weekday runs), a weekday's feed has never needed it. Every join is logged as inferred. Calibrated by
   cutting a weekday's runs where the service changes (`--calibrate`): 81 % of the cuts rejoined right on the feeds
   of 2026-10-21 and 2026-12-02 (#985).
   **Holes first** (2b, #1299): trips of another service are filed apart also where a run goes on after them. A wait of
   over GAP inside a piece, with no depot trip (op 8, op 7) at its sides, is a hole: an open piece of the same line
   that starts at its terminus MIN_LAYOVER to GAP after the arrival, and ends as long before the next departure at
   that one's terminus, fills it; holes by their arrival, each taking the piece that leaves first. On the night of
   2026-12-24 the every-day night trips fill the holes of the day's own night runs so: 18 of the 25 such pieces were
   seen on the street under the run they belong to, none under another (7 not seen). A feed's own ordinary day has
   none to fill. Its joins are logged as inferred too.
3. **Numbers and depots.** A run's group is its trips' line (9 and 10 share one, `data/truth.json` vehicleRuns); its
   number is its place among the group's runs in file order, mapped onto the observed numbers (with their gaps) when
   the feed has as many runs as were observed (a group may have one list per timetable, a weekday's and a weekend's:
   the one of the feed's count applies, #1200). A run that goes on as a night line (routes.txt `is_night`) is filed
   after the day runs and numbered above them, but in the 70s on some lines in an order the file does not give
   (observed 2026-12-02, #985): it is numbered by order and marked `night`. Its depot is the pull-out's (op 7 or the first stop's gate), else the
   pull-in's, else (no depot in the feed at either end) the depot nearest by track to its first platform for a pull-out,
   else to its last for a pull-in (data/city.depots.json, tools/stop_depots.py; a depot serving only some lines is
   taken only for those); the card's digit is the depot's.
4. **Vehicles.** A run that goes into a depot and out again later (after the morning peak, or any pull-in followed by
   a pull-out) keeps its number, but the tram after the break is the depot's choice, perhaps another (the user, #985):
   the run is cut into vehicle stretches where a trip pulls in (op 8), where one pulls out (op 7), or where two trips
   lie more than GAP apart (an unpublished depot visit: line 4 waits 5.5 h at Radlická, on another tram afterwards).
   Each stretch has its own depots and card digit. (Splitting the 73 breaks of 2026-10-21 into runs of their own would give 9/10
   63 runs against the 53 numbers observed, 17 41 against 34, 22 48 against 41: the number spans the break.)

The core functions take parsed rows and planar metres; `load` reads a zip, `places` converts through tools/geo.py.
"""
import argparse
import collections
import csv
import datetime as dt
import io
import json
import math
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GTFS_ZIP = os.path.join(ROOT, "raw", "PID_GTFS.zip")
TRUTH = os.path.join(ROOT, "data", "truth.json")
TRACK = os.path.join(ROOT, "data", "city.depots.json")  # the depots nearest by track to each platform (tools/stop_depots.py)
GATE = 750.0     # m: a stop this near a depot's stop is where a vehicle leaves or enters the depot (#985 section 4)
RADIUS = 400.0   # m: a terminus's arrival and departure platforms (p99 of the file's own joins: 213 m)
GAP = 3600       # s: the longest layover a stitch bridges
USUAL = 2700     # s: the longest one a stitch takes first (99 % of 19,629 street layovers of 2026-12-06..09, #1299)
MIN_LAYOVER = 180  # s: the shortest a tram turns at a terminus in the file's own runs (3 min, 37 of 6,110; 94 % >= 6 min)
HELD = (4, 5)  # an order is borrowed from this share of the day's trips on (holiday days 16-50 %, ordinary 97-100 %, #1299)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


class Trip:
    __slots__ = ("id", "line", "service", "block", "dep", "arr", "first", "last", "op0", "op1", "rows", "active", "night",
                 "release")

    def __init__(self, tid, line, service, block, night=False):
        self.id, self.line, self.service, self.block, self.night = tid, line, service, block, night
        self.dep = self.arr = None
        self.first = self.last = None
        self.op0 = self.op1 = 1
        self.rows = 0
        self.active = False
        self.release = False  # (runs on the feed's first day, its release day, which its file lays out run by run)


def seconds(hms):
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def _rows(z, name):
    with z.open(name) as f:
        yield from csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


def _dicts(z, name):
    r = _rows(z, name)
    head = next(r)
    for row in r:
        yield dict(zip(head, row))


def feed_dates(z):
    """The feed's first and last day (feed_info.txt), or None."""
    try:
        info = next(_dicts(z, "feed_info.txt"))
        return info["feed_start_date"], info["feed_end_date"]
    except (KeyError, StopIteration):
        return None


def first_day(path=GTFS_ZIP):
    """A feed file's first day, its release day, as a date."""
    with zipfile.ZipFile(path) as z:
        return dt.datetime.strptime(feed_dates(z)[0], "%Y%m%d").date()


def active_services(z, date):
    ymd, wd = date.strftime("%Y%m%d"), WEEKDAYS[date.weekday()]
    active = set()
    if "calendar.txt" in z.namelist():
        active = {c["service_id"] for c in _dicts(z, "calendar.txt")
                  if c["start_date"] <= ymd <= c["end_date"] and c[wd] == "1"}
    if "calendar_dates.txt" in z.namelist():
        for c in _dicts(z, "calendar_dates.txt"):
            if c["date"] == ymd:
                (active.add if c["exception_type"] == "1" else active.discard)(c["service_id"])
    return active


def load(path, date=None):
    """The feed's tram trips in file order (inactive ones kept, marked), the stops they use, and the date."""
    with zipfile.ZipFile(path) as z:
        if date is None:
            fd = feed_dates(z)
            if not fd:
                raise SystemExit("the feed has no feed_info.txt: give --date")
            date = dt.date(int(fd[0][:4]), int(fd[0][4:6]), int(fd[0][6:]))
        active = active_services(z, date)
        fd = feed_dates(z)
        released = active_services(z, dt.date(int(fd[0][:4]), int(fd[0][4:6]), int(fd[0][6:]))) if fd else set()
        routes = [r for r in _dicts(z, "routes.txt") if r["route_type"] == "0"]
        tram = {r["route_id"]: r["route_short_name"] for r in routes}
        night = {r["route_id"] for r in routes if r.get("is_night") == "1"}
        trips, by_id = [], {}
        for t in _dicts(z, "trips.txt"):
            if t["route_id"] in tram:
                trip = Trip(t["trip_id"], tram[t["route_id"]], t["service_id"], t.get("block_id", ""),
                            t["route_id"] in night)
                trip.active = t["service_id"] in active
                trip.release = t["service_id"] in released
                trips.append(trip)
                by_id[trip.id] = trip
        r = _rows(z, "stop_times.txt")
        head = {h: i for i, h in enumerate(next(r))}
        ti, ai, di, si, qi = (head[k] for k in ("trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"))
        oi = head.get("trip_operation_type")
        seq, tram_stops = {}, set()
        for row in r:
            t = by_id.get(row[ti])
            if t is None:
                continue
            tram_stops.add(row[si])  # (every day's: a depot keeps its place on a day none of its trips run)
            if not t.active:
                continue
            q = int(row[qi])
            op = int(row[oi] or 1) if oi is not None else 1
            if not t.rows or q < seq[t.id][0]:
                t.dep, t.first, t.op0 = seconds(row[di]), row[si], op
            if not t.rows or q > seq[t.id][1]:
                t.arr, t.last, t.op1 = seconds(row[ai]), row[si], op
            lo, hi = seq.get(t.id, (q, q))
            seq[t.id] = (min(lo, q), max(hi, q))
            t.rows += 1
        for t in trips:
            if t.active and not t.rows:
                t.active = False  # (an active trip without stop times cannot be placed)
        stops = {s["stop_id"]: (s["stop_name"], float(s["stop_lat"]), float(s["stop_lon"]))
                 for s in _dicts(z, "stops.txt") if s["stop_id"] in tram_stops and s["stop_lat"]}
    return trips, stops, date


def places(stops):
    """Each stop's planar place in metres of the city frame (tools/geo.py)."""
    import geo
    ids = list(stops)
    x, y = geo.Frame().xy([stops[s][1] for s in ids], [stops[s][2] for s in ids])
    return {s: (float(a), float(b)) for s, a, b in zip(ids, x, y)}


def read_facts(path=TRUTH, track=TRACK):
    """data/truth.json vehicleRuns, with `track` (data/city.depots.json's platforms) where the data has it."""
    with open(path, encoding="utf-8") as f:
        facts = json.load(f)["vehicleRuns"]
    if track and os.path.exists(track):
        with open(track, encoding="utf-8") as f:
            facts = {**facts, "track": json.load(f)["stops"]}
    return facts


class Depots:
    """The depots of `facts` placed at their stops (every stop of that name the feed has), and gates near them."""

    def __init__(self, facts, stops, xy):
        self.digit, self.place = {}, {}
        self.lines = {d["name"]: set(d["lines"]) for d in facts["depots"] if d.get("lines")}
        self.track = facts.get("track") or {}
        for d in facts["depots"]:
            pts = [xy[s] for s, v in stops.items() if v[0] == d["stop"] and s in xy]
            if pts:
                self.place[d["name"]] = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
                self.digit[d["name"]] = d["digit"]
        self.xy = xy

    def gate(self, stop):
        if stop not in self.xy or not self.place:
            return None
        x, y = self.xy[stop]
        d, name = min((math.hypot(x - p[0], y - p[1]), k) for k, p in self.place.items())
        return name if d <= GATE else None

    def by_track(self, stop, way, lines):
        """The depot nearest by track to a platform (`way`: "out" a pull-out to it, "in" a pull-in from it) of those
        serving all of `lines` (a depot with `lines` in the facts serves only them), or None."""
        for name, _ in self.track.get(stop, {}).get(way, ()):
            if name in self.place and (name not in self.lines or set(lines) <= self.lines[name]):
                return name
        return None


def pieces(trips):
    """Rule 1: the active trips cut where time goes back or an inactive trip lies between. Lists of Trips."""
    out, cur, broken = [], [], False
    for t in trips:
        if not t.active:
            broken = True
            continue
        if cur and (broken or t.dep < cur[-1].arr):
            out.append(cur)
            cur = []
        broken = False
        cur.append(t)
    if cur:
        out.append(cur)
    return out


def read_layout(path):
    """A run order to borrow (#1201): rule 1's pieces of a feed's release day, as lists of trip ids, from that feed's
    zip or from its order file (tools/timetable.php's <name>.order.json). Returns (name, pieces)."""
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            return os.path.basename(path), json.load(f)["pieces"]
    trips, _, _ = load(path)
    return os.path.basename(path), [[t.id for t in p] for p in pieces(trips)]


def choose_layout(trips, layouts):
    """The order a day borrows (#1201): of `layouts` [(name, pieces)], the one holding the most of the day's active trips,
    if it holds more of them than the feed's own release day runs (whose order the file gives) and at least HELD of the
    day (#1299); else None (the feed's own order). PID's file lays out run by run only the day type a feed is released
    on (#985)."""
    act = {t.id for t in trips if t.active}
    own = sum(1 for t in trips if t.active and t.release)
    best, bn = None, own
    for name, pcs in layouts:
        n = sum(1 for p in pcs for i in p if i in act)
        if n > bn:
            best, bn = (name, pcs), n
    return best if bn * HELD[1] >= len(act) * HELD[0] else None


def borrowed_pieces(trips, order):
    """Rule 1 with a borrowed order (#1201): the order's pieces with the day's active trips in them, cut where time goes
    back; then the day's other active trips as rule 1 cuts them in the feed's file order (a borrowed trip between two
    cuts them). Returns (pieces, how many trips were borrowed)."""
    by_id = {t.id: t for t in trips if t.active}
    out, used = [], set()
    for ids in order:
        cur = []
        for i in ids:
            t = by_id.get(i)
            if t is None or i in used:
                continue
            if cur and t.dep < cur[-1].arr:
                out.append(cur)
                cur = []
            cur.append(t)
            used.add(i)
        if cur:
            out.append(cur)
    cur, broken = [], False
    for t in trips:
        if not t.active or t.id in used:
            broken = True
            continue
        if cur and (broken or t.dep < cur[-1].arr):
            out.append(cur)
            cur = []
        broken = False
        cur.append(t)
    if cur:
        out.append(cur)
    return out, len(used)


def closed_start(piece, depots):
    return piece[0].op0 == 7


def closed_end(piece, depots):
    return piece[-1].op1 == 8


def fill_holes(pcs, xy, radius=RADIUS, gap=GAP, min_layover=MIN_LAYOVER):
    """Rule 2b (#1299): the open pieces that fit a hole inside another piece, put there. Returns (the pieces left, in
    their order; {id of the trip before a join: id of the trip after it}, two for each hole filled)."""
    def near(a, b):
        (ax, ay), (bx, by) = xy.get(a, (-math.inf, -math.inf)), xy.get(b, (math.inf, math.inf))
        return math.hypot(ax - bx, ay - by) <= radius
    free = collections.defaultdict(list)  # line: [(departure, piece)] of the open pieces
    for j, p in enumerate(pcs):
        if p[0].op0 != 7 and p[-1].op1 != 8:
            free[p[0].line].append((p[0].dep, j))
    for v in free.values():
        v.sort()
    holes = sorted((a.arr, i, k) for i, p in enumerate(pcs) for k, (a, b) in enumerate(zip(p, p[1:]))
                   if b.dep - a.arr > gap and a.op1 != 8 and b.op0 != 7)
    put, joins = {}, {}
    for arr, i, k in holes:
        a, b = pcs[i][k], pcs[i][k + 1]
        for x in free[a.line]:
            f = pcs[x[1]]
            if min_layover <= x[0] - arr <= gap and min_layover <= b.dep - f[-1].arr <= gap and \
                    near(a.last, f[0].first) and near(f[-1].last, b.first):
                free[a.line].remove(x)
                put[(i, k)] = x[1]
                joins[a.id], joins[f[-1].id] = f[0].id, b.id
                break
    gone = set(put.values())

    def whole(i):
        return [t for k, u in enumerate(pcs[i]) for t in [u] + (whole(put[(i, k)]) if (i, k) in put else [])]
    return [whole(i) for i in range(len(pcs)) if i not in gone], joins


def stitch(pcs, depots, xy, radius=RADIUS, gap=GAP, min_layover=MIN_LAYOVER, usual=USUAL):
    """Rule 2: join open piece ends to open piece starts, waits up to `usual` first, then what is left up to `gap`.
    Returns {end piece index: start piece index}."""
    nxt = {}
    for longest in (min(usual, gap), gap):
        nxt |= _stitch(pcs, depots, xy, radius, longest, min_layover, nxt)
    return nxt


def _stitch(pcs, depots, xy, radius, gap, min_layover, done):
    followed = set(done.values())
    arrivals = sorted((p[-1].arr, i) for i, p in enumerate(pcs) if not closed_end(p, depots) and i not in done)
    departures = sorted((p[0].dep, i) for i, p in enumerate(pcs) if not closed_start(p, depots) and i not in followed)
    nxt, waiting, k = {}, [], 0
    for dep, j in departures:
        while k < len(arrivals) and arrivals[k][0] <= dep:
            waiting.append(arrivals[k][1])
            k += 1
        s = pcs[j][0]
        sx, sy = xy.get(s.first, (math.inf, math.inf))
        cands = []
        for i in waiting:
            if i == j:
                continue
            p = pcs[i][-1]
            ex, ey = xy.get(p.last, (-math.inf, -math.inf))
            block = bool(s.block) and p.block == s.block
            if (block or min_layover <= dep - p.arr <= gap) and math.hypot(ex - sx, ey - sy) <= radius:
                cands.append(i)
        if cands:
            i = min(cands, key=lambda i: (pcs[i][-1].block != s.block or not s.block, pcs[i][-1].line != s.line,
                                          pcs[i][-1].arr, i))
            waiting.remove(i)
            nxt[i] = j
    return nxt


def chains(pcs, nxt):
    """The runs: pieces followed through the stitches, as lists of piece indices (in time order)."""
    starts = sorted(set(range(len(pcs))) - set(nxt.values()))
    out = []
    for s in starts:
        c = [s]
        while c[-1] in nxt:
            c.append(nxt[c[-1]])
        out.append(c)
    return out


def group_of(line, facts):
    for g in facts.get("groups", []):
        if line in g["lines"]:
            return g["lines"][0]
    return line


def vehicles(ts, depots, gap=GAP):
    """Rule 4: a run's trips cut at its depot breaks, as lists of trips (one tram each, as far as the feed knows)."""
    out, cur = [], [ts[0]]
    for a, b in zip(ts, ts[1:]):
        if a.op1 == 8 or b.op0 == 7 or b.dep - a.arr > gap:
            out.append(cur)
            cur = []
        cur.append(b)
    out.append(cur)
    return out


def runs(trips, stops, xy, facts, radius=RADIUS, gap=GAP, layout=None):
    """Rules 1-3: a list of runs (dicts), each with its group, number, depot and trips, in file order (`layout`: the
    pieces of an order to borrow, choose_layout, #1201)."""
    depots = Depots(facts, stops, xy)
    pcs = borrowed_pieces(trips, layout)[0] if layout else pieces(trips)
    pcs, filled = fill_holes(pcs, xy)
    nxt = stitch(pcs, depots, xy, radius, gap)
    out = []
    for c in chains(pcs, nxt):
        ts = [t for i in c for t in pcs[i]]
        joined = {pcs[a][-1].id for a in c[:-1]}
        groups = collections.Counter(group_of(t.line, facts) for t in ts)
        top = max(groups.values())
        group = next(group_of(t.line, facts) for t in ts if groups[group_of(t.line, facts)] == top)
        # (its place in the file: the largest piece's, the one filed under its own day type)
        place = max(c, key=lambda i: (len(pcs[i]), -i))
        out_d, in_d = depots.gate(ts[0].first), depots.gate(ts[-1].last)
        how = ("out:" + ("op7" if ts[0].op0 == 7 else "gate") if out_d else "") + \
              (" in:" + ("op8" if ts[-1].op1 == 8 else "gate") if in_d else "")
        lines = {t.line for t in ts}
        out_t = in_t = None
        if not (out_d or in_d):  # (no depot in the feed at either end: the nearest by track, step 5)
            out_t, in_t = depots.by_track(ts[0].first, "out", lines), depots.by_track(ts[-1].last, "in", lines)
            how = ("out:track" if out_t else "") + (" in:track" if in_t else "")
        depot = out_d or in_d or out_t or in_t
        vs = []
        for v in vehicles(ts, depots, gap):
            vo, vi = depots.gate(v[0].first), depots.gate(v[-1].last)
            vd = vo or vi or depot or depots.by_track(v[0].first, "out", lines) or depots.by_track(v[-1].last, "in", lines)
            vs.append({"trips": v, "depot": vd, "depotIn": vi or vo})
        out.append({"group": group, "place": place, "pieces": len(c), "trips": ts, "vehicles": vs, "depot": depot,
                    "depotIn": in_d or out_d or in_t or out_t, "how": how.strip() or "none",
                    "stitched": [(a.id, b.id) for a, b in zip(ts, ts[1:]) if a.id in joined or a.id in filled]})
    out.sort(key=lambda r: r["place"])
    seq = collections.Counter()
    for r in out:
        seq[r["group"]] += 1
        r["order"] = seq[r["group"]]
    for r in out:
        o = observed_for(facts, r["group"], seq[r["group"]])
        nums = sorted(int(n) for n in o["runs"]) if o and len(o["runs"]) == seq[r["group"]] else None
        r["number"] = nums[r["order"] - 1] if nums else r["order"]
        r["numberBy"] = "observed" if nums else "order"
        r["night"] = any(t.night for t in r["trips"]) and not all(t.night for t in r["trips"])
        r["digit"] = depots.digit.get(r["depot"])
        for v in r["vehicles"]:
            v["digit"] = depots.digit.get(v["depot"])
    return out, pcs, nxt, depots


# ------------------------------------------------------------------ checks and the report
def checks(trips, result, pcs, depots):
    """The rule's independent checks: block_id pairs inside one run on adjacent trips; op 7/8 only at a run's ends or a
    midday break; every active trip in one run."""
    run_of, pos = {}, {}
    for k, r in enumerate(result):
        for i, t in enumerate(r["trips"]):
            run_of[t.id], pos[t.id] = k, i
    blocks = collections.defaultdict(list)
    for t in trips:
        if t.active and t.block:
            blocks[t.block].append(t.id)
    split = sum(len({run_of[x] for x in v}) > 1 for v in blocks.values())
    apart = sum(len({run_of[x] for x in v}) == 1 and max(pos[x] for x in v) - min(pos[x] for x in v) != len(v) - 1
                for v in blocks.values())
    odd = collections.Counter()
    for r in result:
        ts = r["trips"]
        for i, t in enumerate(ts):
            if t.op0 == 7 and i > 0 and not (ts[i - 1].op1 == 8 or depots.gate(ts[i - 1].last)):
                odd["op 7 inside a run, not after a depot"] += 1
            if t.op1 == 8 and i < len(ts) - 1 and not (ts[i + 1].op0 == 7 or depots.gate(ts[i + 1].first)):
                odd["op 8 inside a run, not before a depot"] += 1
    n_active = sum(t.active for t in trips)
    placed = sum(len(r["trips"]) for r in result)
    return {"blocks": len(blocks), "blocksSplit": split, "blocksApart": apart, "opOdd": dict(odd),
            "trips": n_active, "placed": placed}


def observed_for(facts, group, n):
    """The group's observed list for this timetable: the one with as many runs as the feed has (a weekday's, a
    weekend's), else the first (which then does not apply). None where the group has none."""
    lists = [o for o in facts.get("observed", []) if o["group"] == group]
    return next((o for o in lists if len(o["runs"]) == n), lists[0] if lists else None)


def compare_observed(result, facts):
    """Per observed group: the depots of the feed's runs (by order, onto the observed numbers) against the observed."""
    out = {}
    for g in dict.fromkeys(o["group"] for o in facts.get("observed", [])):
        mine = [r for r in result if r["group"] == g]
        o = observed_for(facts, g, len(mine))
        nums = sorted(int(n) for n in o["runs"])
        digit = {d["name"]: d["digit"] for d in facts["depots"]}  # (by the card's digit: Ústřední dílny as Žižkov)
        agree = sum(digit.get(o["runs"][str(n)]) == r["digit"] for n, r in zip(nums, mine))
        out[o["group"]] = {"feed": len(mine), "observed": len(nums), "agree": agree,
                           "gaps": [n for n in range(1, nums[-1] + 1) if str(n) not in o["runs"]]}
    return out


def leftovers(pcs, nxt, depots):
    """Runs that start or end at no depot: no op 7/8 and no gate there."""
    firsts = set(range(len(pcs))) - set(nxt.values())
    lasts = set(range(len(pcs))) - set(nxt)
    starts = sum(pcs[j][0].op0 != 7 and depots.gate(pcs[j][0].first) is None for j in firsts)
    ends = sum(pcs[i][-1].op1 != 8 and depots.gate(pcs[i][-1].last) is None for i in lasts)
    return {"starts": starts, "ends": ends}


def calibrate(trips, stops, xy, facts):
    """Cut every run where its trips' service changes (as weekends come in pieces), stitch, and count what comes back."""
    whole, pcs, _, depots = runs(trips, stops, xy, facts)
    truth = {}
    for r in whole:
        for a, b in zip(r["trips"], r["trips"][1:]):
            truth[a.id] = b.id
    cut = []
    for p in pcs:
        cur = [p[0]]
        for t in p[1:]:
            if t.service != cur[-1].service:
                cut.append(cur)
                cur = []
            cur.append(t)
        cut.append(cur)
    cuts = {c[-1].id for c in cut} - {p[-1].id for p in pcs}
    nxt = stitch(cut, depots, xy)
    joined = {cut[a][-1].id: cut[b][0].id for a, b in nxt.items()}
    right = sum(joined.get(a) == truth[a] for a in cuts)
    wrong = sum(1 for a, b in joined.items() if truth.get(a) != b)
    return {"pieces": len(pcs), "cutPieces": len(cut), "cuts": len(cuts), "rejoined": right, "wrongJoins": wrong}


def hm(s):
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}"


def report(result, trips, stops, pcs, nxt, depots, facts, date, lines=None):
    print(f"service date {date.isoformat()}")
    c = checks(trips, result, pcs, depots)
    per = collections.Counter(len({t.line for t in r["trips"]}) for r in result)
    how = collections.Counter(r["how"] for r in result)
    print(f"{c['trips']} active tram trips in {len(pcs)} pieces, {len(nxt)} stitched: {len(result)} runs "
          f"(placed {c['placed']}); lines a run: {dict(sorted(per.items()))}")
    print(f"checks: {c['blocks']} block_id pairs, {c['blocksSplit']} split over runs, {c['blocksApart']} not adjacent; "
          f"op 7/8 out of place: {c['opOdd'] or 0}")
    print("depot evidence:", dict(how.most_common()))
    print(f"runs going on as a night line (numbered by order, perhaps 70s in service): {sum(r['night'] for r in result)}")
    nv = collections.Counter(len(r["vehicles"]) for r in result)
    other = sum(v["depot"] != r["vehicles"][0]["depot"] for r in result for v in r["vehicles"][1:])
    print(f"vehicle stretches a run: {dict(sorted(nv.items()))} ({sum(k * n for k, n in nv.items())} stretches; "
          f"{other} after a break from another depot than the run's first)")
    left = leftovers(pcs, nxt, depots)
    print(f"left open: {left['starts']} run starts and {left['ends']} run ends at no depot gate and without op 7/8 "
          f"(an unpublished move, or a stitch rule 2 could not decide)")
    for g, v in compare_observed(result, facts).items():
        if v["feed"] != v["observed"]:
            print(f"line {g}: {v['feed']} runs, observed {v['observed']}: another timetable, numbers by order")
            continue
        print(f"line {g}: {v['feed']} runs, observed {v['observed']} (gaps {v['gaps'] or '-'}): "
              f"{v['agree']} depots agree")
    want = set(lines or [])
    for r in result:
        if want and not ({t.line for t in r["trips"]} & want or r["group"] in want):
            continue
        ts = r["trips"]
        ls = "+".join(f"{l}x{n}" for l, n in collections.Counter(t.line for t in ts).most_common())
        print(f"  {r['group']:>3}/{r['number']:<3} {r['depot'] or '?':<10} {r['digit'] or '-'} {ls:<14} "
              f"{hm(ts[0].dep)} {stops[ts[0].first][0]} -> {hm(ts[-1].arr)} {stops[ts[-1].last][0]}"
              f"{'  (' + r['how'] + ')' if r['how'] != 'out:op7 in:op8' else ''}"
              f"{'  stitched ' + str(len(r['stitched'])) if r['stitched'] else ''}"
              f"{'  vehicles ' + ', '.join(hm(v['trips'][0].dep) + '-' + hm(v['trips'][-1].arr) for v in r['vehicles']) if len(r['vehicles']) > 1 else ''}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gtfs", default=GTFS_ZIP, help="a GTFS zip (default: the pinned raw/PID_GTFS.zip)")
    ap.add_argument("--date", type=dt.date.fromisoformat, help="the service date (default: the feed's first day)")
    ap.add_argument("--lines", help="list these lines' runs, e.g. 9,17")
    ap.add_argument("--json", help="write the runs to this file (outside the checkout or in reports/)")
    ap.add_argument("--calibrate", action="store_true", help="cut runs where the service changes and stitch them back")
    ap.add_argument("--layout", action="append", default=[],
                    help="a feed zip or an .order.json whose run order the day may borrow (#1201; repeatable)")
    a = ap.parse_args(argv)
    trips, stops, date = load(a.gtfs, a.date)
    xy = places(stops)
    facts = read_facts()
    lay = choose_layout(trips, [read_layout(p) for p in a.layout])
    if a.layout:
        act = sum(t.active for t in trips)
        print(f"run order: borrowed from {lay[0]}, {borrowed_pieces(trips, lay[1])[1]} of {act} trips" if lay else
              f"run order: the feed's own ({sum(t.active and t.release for t in trips)} of {act} trips run on its release day)")
    result, pcs, nxt, depots = runs(trips, stops, xy, facts, layout=lay[1] if lay else None)
    report(result, trips, stops, pcs, nxt, depots, facts, date, a.lines.split(",") if a.lines else None)
    if a.calibrate:
        c = calibrate(trips, stops, xy, facts)
        print(f"calibration: {c['pieces']} pieces cut into {c['cutPieces']} where the service changes; of {c['cuts']} "
              f"cuts {c['rejoined']} rejoined right, {c['wrongJoins']} joins wrong")
    if a.json:
        out = {"feed": os.path.basename(a.gtfs), "date": date.isoformat(), "runs": [
            {"group": r["group"], "number": r["number"], "numberBy": r["numberBy"], "night": r["night"], "depot": r["depot"],
             "depotIn": r["depotIn"], "digit": r["digit"], "how": r["how"], "trips": [t.id for t in r["trips"]],
             "vehicles": [{"trips": [t.id for t in v["trips"]], "depot": v["depot"], "depotIn": v["depotIn"],
                           "digit": v["digit"]} for v in r["vehicles"]],
             "stitched": r["stitched"]} for r in result]}
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print(f"wrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main())
