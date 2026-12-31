# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prague's trolleybus routes read from the orthophoto (#1543): what holds the trolley wire and where there is none, the
stops, the loops and terminals, and the set of the routes' junctions no other reading has. And the bus routes' stops (#1603), by the stops'
method. Records only: no build reads them.

    python -P -E tools/trolleybus_reading.py --plan                       # the routes, what the tram's reading covers, the pictures: plan.json
    python -P -E tools/trolleybus_reading.py --junctions                  # junctions/plan.json, for tools/junction_reading.py --out
    python -P -E tools/trolleybus_reading.py --tiles [--fetch]            # the photo's tiles the pictures need, here and to ask for
    python -P -E tools/trolleybus_reading.py --sun                        # which way shadows fall, from DPP's trolleybus poles
    python -P -E tools/trolleybus_reading.py --pictures [--only 1-20]     # those not drawn yet
    python -P -E tools/trolleybus_reading.py --draws                      # the calibration's and the second reader's pictures
    python -P -E tools/trolleybus_reading.py --check FILE                 # a reader's file held to the rules
    python -P -E tools/trolleybus_reading.py --agree A B [--only 1-20]    # two readers' records of the same pictures, by field
    python -P -E tools/trolleybus_reading.py --judge                      # the readings against what is known without them
    python -P -E tools/trolleybus_reading.py --gather                     # by place, and every reader's file: raw/trolleybus-reading/
    python -P -E tools/trolleybus_reading.py --unpack FILE [--blind]      # a pack's files back into --out (--blind: nothing a reader wrote)
    python -P -E tools/trolleybus_reading.py --sample SEED                # what an independent check reads again
    python -P -E tools/trolleybus_reading.py --differ A X [--only 1-20]   # ... each field the two have otherwise, by picture, with its place
    python -P -E tools/trolleybus_reading.py --blind-pack FILE A X        # ... the check's sample, answers, differences and verdicts (blind.json) in a pack
    python -P -E tools/trolleybus_reading.py --holds [--fetch]            # the masts of the pictures with a `span`, each on a picture of its own: holds/
    python -P -E tools/trolleybus_reading.py --holds-check FILE           # ... a reader's file of them held to the rules; --gather puts them in
    python -P -E tools/trolleybus_reading.py --holds-pack FILE            # ... the answers and the supports with them in, one file for --unpack

    python -P -E tools/trolleybus_reading.py --bus --plan                 # the bus routes' stops (#1603): reports/bus-stop-reading/plan.json
    python -P -E tools/trolleybus_reading.py --bus --draws --batches      # ... the calibration, the second reader's tenth, every reader's batches
    python -P -E tools/trolleybus_reading.py --bus --tiles --fetch --step 120   # ... tiles of both flights, 120 pictures' at a time
    python -P -E tools/trolleybus_reading.py --bus --await 24             # ... draws as the tiles come, until 24 batches are ready to read
    python -P -E tools/trolleybus_reading.py --bus --progress             # ... what is fetched, drawn and read; the batches to read next
    python -P -E tools/trolleybus_reading.py --bus --ran H001 A 81234     # ... a reader's run and its tokens, into the journal
    python -P -E tools/trolleybus_reading.py --bus --again                # ... the stops to read once more round the timetable's point
    python -P -E tools/trolleybus_reading.py --bus --changed              # ... the stops said to differ between the flights, to look at again for works
    python -P -E tools/trolleybus_reading.py --bus --same FILE            # ... a pack unpacked gives the same readings by place
(--bus: every other step as above, in reports/bus-stop-reading and raw/bus-stop-reading.)

What a reader is told: docs/research/trolleybus-reading.md, docs/research/bus-stop-reading.md. What was found: docs/research/trolleybus-reading-2026-12.md,
docs/research/bus-stop-reading-2026-12.md.

**The routes** are the shapes of the pinned timetable's trolleybus lines (route type 11). Each street is taken once: a piece of STEP m that
earlier pictures show has none of its own.

**Four sets**, each with numbers of its own (`SETS`):
- `wire`: 54 x 44 m of a route, as tools/support_reading.py's pictures of the tram's (its View, its rulers, its shadow), where local OSM has a trolley
  wire over the road (`trolley_wire`) or a piece beside has;
- `strip`: the rest, three rows of ROW m to a picture: is there a wire or a mast after all. Among them CONTROLS pictures of streets that have one
  (`control` in the plan, not said to the reader): what an empty row is worth;
- `stop`: a stop point of the timetable, 84 x 30 m, the travel to the right, April over August. The stop point is not at the middle and not marked;
- `loop`: where trips end, and where OSM has a wire off every trip's way (a loop or a lay-by); north up, a picture of each flight.
Neither a pole of DPP's nor a stop's point nor OSM's word is on a picture: they are what the readings are held to (`judge`).

**Read again**: a stop whose reader had none in the frame or took the one beside (again.json) has a second picture, AGAIN further on, round the
timetable's point; its reader is told where that point is, and its record stands for the first one.

**What the tram's reading covers** (#1511): a piece whose way lies within TRAM m of a tram route's track and on the pictures that reading's readers had
(tram-read.json) is not read again. Those pictures are listed in the plan (`tram`). It says what holds the tram's wire, not whether the trolleybus's hangs there too.

**Two flights**: 7 and 8 April 2026, 12 and 13 August 2026. The wire of LATE lines was finished in June 2026: there August is the photo to read,
April's shows the building site (`late`).

**The bus routes' stops** (`--bus`, #1603): every stop point of the timetable's zones P, 0 and B (Prague) a bus calls at, but those a trolleybus calls
at too, which #1543 read (`held` in the plan). Numbers from BUS_FIRST; a second picture round the timetable's point has BUS_AGAIN more. April above,
August below; the record says which of the two it goes by (`by`) and whether they differ (`changed`). No trolley wire is asked for.
The pictures are read in batches of BATCH (batches.json): K the calibration's, read by every reader; H the rest, read by A or C; S the second
reader's tenth, read by B or D; R the second pictures, read by C; V the pictures a reader said to differ between the flights before `works` was a
word for it, read anew by BUS_OVER, whose record then counts before the first reader's (#1604: August showed works at one such stop, and its
temporary post was taken for the stop's). A reader's letter says its model (BUS_READERS), and so does each record. A batch is read once all its pictures are drawn, and a picture is drawn once every tile under it is here.
Fetches take turns with any other session's on the machine: one lock file in the tiles' cache, held for each request and its pause (`turn`).
"""
import argparse
import contextlib
import csv
import datetime
import glob
import io
import json
import math
import os
import random
import sys
import zipfile
from collections import Counter, defaultdict

import numpy as np
import shapely
import shapely.ops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import support_reading as SR  # noqa: E402

OUT = os.path.join(ROOT, "reports", "trolleybus-reading")
RAW = os.path.join(ROOT, "raw", "trolleybus-reading")
GTFS = os.path.join(ROOT, "raw", "PID_GTFS.zip")
SETS = {"wire": 1, "strip": 1001, "stop": 2001, "loop": 3001}   # (a set's first number)
FIRST_JUNCTION = 5001
AGAIN = 500             # added to a stop's number for its second picture, round the timetable's point
LATE = ("51", "53")     # lines whose wire was finished between the two flights (DPP: with passengers since 26 June 2026)
LETTER = {"wire": "W", "strip": "N", "stop": "H", "loop": "L"}
STEP, WIDE, HIGH = SR.STEP, SR.STEP + 2 * SR.MARGIN, 2 * SR.SIDE
WIRE = 8.0              # m from a shape to a road OSM has a wire over
TRAM = 12.0             # m from a tram route's track within which the tram's reading holds the street
ROW, ROW_HIGH, ROW_SCALE, ROWS = 125.0, 32.0, 11.5, 3
STOP_WIDE, STOP_HIGH, STOP_SCALE, STOP_BACK, STOP_ASIDE = 84.0, 30.0, 17, 8.0, 7.0   # ... and m a stop's point lies past the middle, give or take
LOOP_WIDE, LOOP_HIGH, LOOP_SCALE, LOOP_JOIN = 130.0, 110.0, 11, 90.0
OFF, OFF_LEAST = 25.0, 50.0   # m from every shape a wire of OSM's is a loop's of its own, and m of it that make a picture
BESIDE = 10.0           # m from a shape to a junction's hull
SEED = 1543
CALIBRATION = 20
CONTROLS = 5            # ... times ROWS rows of wired streets among the strips
AT_POLE = SR.SAME       # m: a support read this near a pole of DPP's is that one

BUS_OUT = os.path.join(ROOT, "reports", "bus-stop-reading")
BUS_RAW = os.path.join(ROOT, "raw", "bus-stop-reading")
BUS_ZONES = ("P", "0", "B")   # the timetable's tariff zones that lie in Prague
BUS_FIRST, BUS_AGAIN = 10001, 5000
BUS_SEED = 1603
BUS_ACROSS = 10.0       # m below a picture's middle line the timetable's point may lie: a frame is moved across the street until it does (the point
#                         lies a metre behind the kerb in the middle, so past this the shelter's place falls off the frame's lower edge at 15 m)
BUS_MOVED_FROM = 10470  # the first picture moved so: those before it were with their readers when the first 272 records showed the need
BATCH = 12              # pictures a reader's batch
BUS_READERS = {"A": "claude-fable-5-2", "B": "claude-fable-5-2", "C": "claude-opus-5-6", "D": "claude-opus-5-6", "E": "claude-opus-5-6"}   # a letter is one model's: A and C read
#                         first, B and D second (the maintainer, 28 December 2026: every reader started from that evening on is Opus 5.6)
BUS_OVER = "E"          # the reader of batches V: its record of a picture counts before any other's
BUS_ONCE = 50           # the first batch H from which a stop point at the very place of an earlier one is not read again (the feed has many posts twice, under
#                         a number with P at its end and one without): it takes the other's reading (`same`), but where the second reader has it
BUS_LATER = {"H": 40, "S": 4}   # the first batches read by C and D; those before them were read by A and B, or were with them, when that was said
SUN_REACH = 2000.0      # m from a pole whose shadow was measured within which its way is drawn beside a picture (two such poles 1.2 to 2.5 km
#                         apart differ by 8 degrees in the middle and 12 at 90 %, farther ones by 18 and 26: this reading's own sun.json)
AGAIN_FAR = 25.0        # m from the timetable's point to the read post past which the stop is read once more round the point
AGAIN_EDGE = 3.0        # m from a picture's upper or lower edge within which the timetable's point makes a second picture round it
TWIN_ALONG, TWIN_ASIDE = (8.0, 45.0), 5.0   # m along and across within which another stop point of the timetable is on the same kerb and has a post
#                         of its own (where a line ends, one for those who get off and one further on for those who board: Přední Kopanina)
AGAIN_ON = 30.0         # m further along, or back, a second picture lies where the first shows the stop running past its edge

FORMS = ("loop", "stands", "street", "roundabout", "block", "yard", "?")
STANDS = ("lane", "bay", "island", "buslane", "road", "?")
BUSLANE = ("yes", "no", "?")
BY = ("april", "august")
CHANGED = ("no", "yes", "works", "?")   # (works: one flight shows works under way at the stop, and `by` is the other)
YES = ("yes", "part", "no", "?")
ENDS = ("start", "end", "gap", "branch")
WIRES = ("both", "along", "against", "none", "?")


# ---------------------------------------------------------------------------------------------------------------------
# the routes

def numbered(line):
    """A line's place among others: by its number, those with a letter in their name after them."""
    return (not line.isdigit(), int(line) if line.isdigit() else 0, line)


def timetable(path=GTFS, kinds=("11",), zones=None):
    """({shape: {"line", "trips", "xy"}}, {stop point: {"name", "code", "lines", "xy", "shapes", "end", "types", "calls", "passing"}}) of the lines of
    the timetable's route types `kinds` (11 the trolleybus, 3 the bus). zones: the stop points of these tariff zones alone, and the shapes that
    call at them. `types`: the route types of everything that calls at the point; `calls`: how many calls of `kinds` the feed has there;
    `passing`: whether every line of `kinds` there is substitute transport."""
    import geo
    frame = geo.Frame()
    with zipfile.ZipFile(path) as z:
        def rows(name):
            return csv.DictReader(io.TextIOWrapper(z.open(name), "utf-8-sig"))
        routes = {r["route_id"]: r for r in rows("routes.txt")}
        line = {k: r["route_short_name"] for k, r in routes.items() if r["route_type"] in kinds}
        every = {r["trip_id"]: r for r in rows("trips.txt")}
        trip = {k: r for k, r in every.items() if r["route_id"] in line}
        n, of = Counter(t["shape_id"] for t in trip.values()), {t["shape_id"]: line[t["route_id"]] for t in trip.values()}
        calls, ends, types, many, kept = defaultdict(set), defaultdict(list), defaultdict(set), Counter(), defaultdict(set)
        for r in rows("stop_times.txt"):
            t = every[r["trip_id"]]
            types[r["stop_id"]].add(routes[t["route_id"]]["route_type"])
            if t["route_id"] in line:
                calls[r["stop_id"]].add(t["shape_id"])
                ends[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"]))
                many[r["stop_id"]] += 1
                kept[r["stop_id"]].add(routes[t["route_id"]].get("is_substitute_transport") == "1")
        last = {q for v in ends.values() for q in (min(v)[1], max(v)[1])}
        stops = {r["stop_id"]: r for r in rows("stops.txt") if r["stop_id"] in calls and (zones is None or set(r["zone_id"].split(",")) & set(zones))}
        used, pts = of if zones is None else {s for k in stops for s in calls[k]}, defaultdict(list)
        for r in rows("shapes.txt"):
            if r["shape_id"] in used:
                pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lat"]), float(r["shape_pt_lon"])))
    shapes = {}
    for k in sorted(pts):
        p = np.array(sorted(pts[k]))
        shapes[k] = {"line": of[k], "trips": n[k], "xy": np.stack(frame.xy(p[:, 1], p[:, 2]), axis=1)}
    out = {}
    for k in sorted(stops, key=lambda k: (stops[k]["stop_name"], k)):
        r = stops[k]
        x, y = frame.xy(np.array([float(r["stop_lat"])]), np.array([float(r["stop_lon"])]))
        out[k] = {"name": r["stop_name"], "code": r["platform_code"], "xy": [float(x[0]), float(y[0])], "shapes": sorted(calls[k]),
                  "lines": sorted({of[s] for s in calls[k]}, key=numbered), "end": k in last, "types": sorted(types[k], key=int), "calls": many[k],
                  "passing": kept[k] == {True}}
    return shapes, out


def osm_wire():
    """The roads local OSM has a trolley wire over: one shape to ask."""
    import geo
    import osm_local
    frame, out = geo.Frame(), []
    for w in osm_local.ways(lambda t: any(k.startswith("trolley_wire") for k in t), bbox=osm_local.BOX):
        if any(k.startswith("trolley_wire") and v in ("yes", "forward", "backward") for k, v in w["tags"].items()) and len(w["geometry"]) > 1:
            g = np.array([(p["lat"], p["lon"]) for p in w["geometry"]])
            out.append(shapely.LineString(np.stack(frame.xy(g[:, 0], g[:, 1]), axis=1)))
    return shapely.union_all(out)


def dpp_poles(root=ROOT):
    """DPP's trolleybus poles of the technical map (raw/dtm-ti-wms/scan.json, asked in December 2026), by their numbers: [(x, y, number)]."""
    import catenary
    import geo
    frame, out = geo.Frame(), []
    with open(os.path.join(root, "raw", "dtm-ti-wms", "scan.json"), encoding="utf-8") as f:
        found = json.load(f)["found"]
    for r in found.values():
        got = catenary.ti_support(r)
        if got and got[0] == "trolleybus":
            x, y = (float(v) for v in frame.from_jtsk(r["e"], r["n"]))
            if not any(math.dist((x, y), q[:2]) < 1.0 for q in out):
                out.append((round(x, 2), round(y, 2), got[1]))
    return out


def surveyed(root=ROOT):
    """The tram's supports of every source and the archive's other poles (`support_reading.Known`)."""
    return SR.Known(root)


def against_osm(plan, out=OUT, log=print):
    """The wire as read and as local OSM has it, a place each 5 m of the pictures' middles: {line: {(read, OSM): m}}."""
    wire, read, n = osm_wire().buffer(WIRE), SR.everyone(out), defaultdict(Counter)
    shapely.prepare(wire)
    first = {}
    for name in sorted(read, reverse=True):
        first.update(read[name])
    seen = []
    for p in plan["pictures"]:
        r = first.get(p["n"])
        if p["set"] != "wire" or r is None:
            continue
        v = view_of(p)
        for u in np.arange(4.5, WIDE - 2, 5.0):
            x, y = v.place(u, 0.0)
            what = next((q[2] for q in r["wire"] if q[0] <= u <= q[1]), "?") if r["q"] != "unreadable" else "?"
            n[p["lines"][0]]["?" if what == "?" else "none" if what == "none" else "wire", "OSM wire" if shapely.contains_xy(wire, x, y) else "OSM none"] += 5
            if (what == "none") == bool(shapely.contains_xy(wire, x, y)) and what != "?":
                seen.append(p["n"])
    for k in sorted(n, key=int):
        log(f"{k}: " + ", ".join(f"{a} / {b} {m} m" for (a, b), m in sorted(n[k].items())))
    log(f"pictures where the two differ, by how many places: {dict(Counter(seen).most_common())}")
    return n


# ---------------------------------------------------------------------------------------------------------------------
# the pictures' plan

def view_of(p):
    """A planned picture's frame, or a strip's rows'."""
    if "rows" in p:
        return [SR.View(*r["at"], *r["heading"], ROW, ROW_HIGH, ROW_SCALE) for r in p["rows"]]
    return SR.View(*p["at"], *p["heading"], *p["size"])


def views(p):
    if "view" in p:      # (a mast's, `hold_view`)
        return [p["view"]]
    v = view_of(p)
    return v if isinstance(v, list) else [v]


def outline(v):
    return shapely.Polygon([v.place(u, w) for u, w in ((0, -v.high / 2), (v.wide, -v.high / 2), (v.wide, v.high / 2), (0, v.high / 2))])


def aimed(line, m, half, shift=0.0):
    """(place, heading) of a frame round `m` of a line, along the chord of `half` m either way."""
    m = min(max(m + shift, 0.0), line.length)
    a, b = line.interpolate(max(0.0, m - half)), line.interpolate(min(line.length, m + half))
    r, n = line.interpolate(m), math.hypot(b.x - a.x, b.y - a.y) or 1.0
    return [round(r.x, 2), round(r.y, 2)], [round((b.x - a.x) / n, 5), round((b.y - a.y) / n, 5)]


def pieces(shapes, wired, tram, log=print):
    """The routes cut in STEP m, each street once: [{"line", "a", "b", "geom", "is": wire / strip / tram}]. `tram`: whether a place is held
    by the tram's reading."""
    out, seen = [], None
    order = sorted(shapes, key=lambda k: (shapes[k]["line"] == "275", shapes[k]["line"], -len(shapes[k]["xy"]), k))
    for k in order:
        line = shapely.LineString(shapes[k]["xy"])
        n, mine = max(1, round(line.length / STEP)), []
        for i in range(n):
            a, b = line.length * i / n, line.length * (i + 1) / n
            p = shapely.get_coordinates(line.interpolate(np.linspace(a, b, 26)))
            if seen is not None and shapely.contains_xy(seen, p[:, 0], p[:, 1]).mean() >= SR.SHOWN:
                continue
            held = np.mean([tram(*q) for q in p])
            wire = shapely.contains_xy(wired, p[:, 0], p[:, 1]).mean()
            mine.append({"shape": k, "line": shapes[k]["line"], "i": i, "a": a, "b": b, "geom": shapely.ops.substring(line, a, b),
                         "is": "tram" if held >= 0.8 else "wire" if wire > 0.1 else "strip"})
        # (a wire ends beside its last road, not on it: the piece on either side is looked at as closely)
        near = {q["i"] + d for q in mine if q["is"] == "wire" for d in (-1, 1)}
        for q in mine:
            if q["is"] == "strip" and q["i"] in near:
                q["is"] = "wire"
        out += mine
        # (a street's other carriageway lies on the same picture up to SIDE less a margin from its middle)
        band = line.buffer(SR.SIDE - 10.0, cap_style="flat")
        seen = band if seen is None else seen.union(band)
        shapely.prepare(seen)
    log(json.dumps({w: round(sum(q["b"] - q["a"] for q in out if q["is"] == w) / 1000, 2) for w in ("wire", "strip", "tram")}))
    return out


def stop_frame(s, shapes, rnd, along):
    """(place, heading) of a stop's frame: the way as the shape with the most trips drives there, the point moved off the middle. `along`: the
    shapes' lines with a place each metre, kept from one stop to the next."""
    shape = max(s["shapes"], key=lambda q: shapes[q]["trips"])
    if shape not in along:
        line = shapely.LineString(shapes[shape]["xy"])
        ms = np.arange(0.0, line.length, 1.0)
        along[shape] = (line, ms, shapely.get_coordinates(line.interpolate(ms)))
    line, ms, p = along[shape]
    m = float(ms[int(np.argmin(np.hypot(*(p - s["xy"]).T)))])
    # (at a terminus the shape ends at the stop: the frame's heading is that of its last metres)
    return aimed(line, min(max(m, 12.0), line.length - 12.0), 12.0, shift=rnd.uniform(-STOP_ASIDE, STOP_ASIDE) - STOP_BACK)


def tram_holds(root, out):
    """A question: does the tram's reading (#1511) hold a place, that is, within TRAM m of a tram route's track and on one of its pictures a reader
    read ({"read": {picture: how clear}} in tram-read.json; all it planned without that file: it left half of them unread)."""
    path = os.path.join(out, "tram.json")
    if os.path.exists(path):
        doc = SR.load(path)
    else:
        doc = SR.planned(root)
        SR.save(path, doc)
    import city_placement
    net = city_placement.Net(SR.load(os.path.join(root, "data", "city.graph.json")))
    routes = SR.load(os.path.join(root, "data", "city.routes.json"))["routes"]
    band = shapely.union_all([net.lines[e] for e in sorted({int(q[0]) for r in routes for q in r["edges"]})]).buffer(TRAM)
    shapely.prepare(band)
    cells, path = defaultdict(list), os.path.join(out, "tram-read.json")
    read = {int(n) for n in SR.load(path)["read"]} if os.path.exists(path) else {p["n"] for p in doc["pictures"]}
    for p in doc["pictures"]:
        if p["n"] not in read:
            continue
        v = SR.view_of(p)
        for i in range(-1, 2):
            for j in range(-1, 2):
                cells[math.floor(v.x / 60) + i, math.floor(v.y / 60) + j].append((p["n"], v))
    used = set()

    def ask(x, y):
        if not shapely.contains_xy(band, x, y):
            return False
        for n, v in cells[math.floor(x / 60), math.floor(y / 60)]:
            if v.holds(x, y, 1.0):
                used.add(n)
                return True
        return False
    return ask, used


def planned(root=ROOT, out=OUT, log=print):
    shapes, stops = timetable()
    wire = osm_wire()
    wired = wire.buffer(WIRE)
    shapely.prepare(wired)
    tram, used = tram_holds(root, out)
    got, pictures, poles = pieces(shapes, wired, tram, log), [], dpp_poles(root)
    n = dict(SETS)

    def add(which, **kw):
        pictures.append({"n": n[which], "set": which, **kw})
        n[which] += 1

    def late(lines):
        return bool(set(lines) & set(LATE)) and not set(lines) - set(LATE)
    for q in got:
        if q["is"] == "wire":
            at, h = aimed(q["geom"], q["geom"].length / 2, STEP / 2)
            add("wire", at=at, heading=h, size=[WIDE, HIGH, SR.SCALE], lines=[q["line"]], late=late([q["line"]]))
    # the rest: runs of pieces, cut in rows
    rows, run = [], []
    for q in [q for q in got if q["is"] == "strip"] + [None]:
        if run and (q is None or q["shape"] != run[-1]["shape"] or q["i"] != run[-1]["i"] + 1):
            line = shapely.LineString(shapes[run[0]["shape"]]["xy"])
            a, b = run[0]["a"], run[-1]["b"]
            k = max(1, math.ceil((b - a) / (ROW - 5)))
            for i in range(k):
                at, h = aimed(line, a + (b - a) * (i + 0.5) / k, (b - a) / k / 2)
                rows.append({"at": at, "heading": h, "line": run[0]["line"], "m": round((b - a) / k)})
            run = []
        if q:
            run.append(q)
    for some in ([r for r in rows if r["line"] not in LATE], [r for r in rows if r["line"] in LATE]):
        for i in range(0, len(some), ROWS):
            part = some[i:i + ROWS]
            add("strip", rows=[{k: r[k] for k in ("at", "heading", "m")} for r in part], lines=sorted({r["line"] for r in part}), late=late([r["line"] for r in part]))
    # a pole of DPP's trolleybus on a strip: that place is looked at closely as well
    close = []
    for p in [p for p in pictures if p["set"] == "strip"]:
        for v in view_of(p):
            on = sorted(v.uv(x, y)[0] for x, y, _ in poles if v.holds(x, y))
            while on:
                some = [u for u in on if u <= on[0] + STEP]
                at, on = v.place((some[0] + some[-1]) / 2, 0.0), on[len(some):]
                if all(math.dist(at, q) > STEP / 2 for q in close):
                    close.append(at)
                    add("wire", at=[round(c, 2) for c in at], heading=[round(v.hx, 5), round(v.hy, 5)], size=[WIDE, HIGH, SR.SCALE], lines=p["lines"], late=p["late"], added=True)
    held = {(q["shape"], q["i"]) for q in got if q["is"] == "wire"}
    whole = [q for q in got if q["is"] == "wire" and all((q["shape"], q["i"] + d) in held for d in (-2, -1, 1, 2)) and wired.contains(q["geom"])]
    some = random.Random(SEED + 9).sample(whole, CONTROLS * ROWS)
    for i in range(CONTROLS):
        part = sorted(some[i * ROWS:(i + 1) * ROWS], key=lambda q: q["line"] in LATE)
        for late_ones in (False, True):
            of = [q for q in part if (q["line"] in LATE) == late_ones]
            if of:
                at = [aimed(shapely.LineString(shapes[q["shape"]]["xy"]), (q["a"] + q["b"]) / 2, ROW / 2) for q in of]
                add("strip", rows=[{"at": a, "heading": h, "m": round(ROW)} for a, h in at], lines=sorted({q["line"] for q in of}), late=late_ones, control=True, added=True)
    # the stops, the way as the shape with the most trips drives there; the point is moved off the middle
    rnd, along = random.Random(SEED), {}
    for k, s in stops.items():
        at, h = stop_frame(s, shapes, rnd, along)
        add("stop", at=at, heading=h, size=[STOP_WIDE, STOP_HIGH, STOP_SCALE], lines=s["lines"], late=late(s["lines"]), stop=k, name=s["name"], code=s["code"])
    # those named in again.json ({picture: why}, by hand: no stop in the frame, or its reader took the stop beside): once more round the point itself,
    # which is told to the reader then
    path = os.path.join(out, "again.json")
    for k in sorted(SR.load(path), key=int) if os.path.exists(path) else ():
        p = next(q for q in pictures if q["n"] == int(k))
        x, y = stops[p["stop"]]["xy"]
        pictures.append({**p, "n": p["n"] + AGAIN, "at": [round(x, 2), round(y, 2)], "again": p["n"], "added": True})
    # where trips end: their last points, those near each other one place
    places = []
    for k in sorted(shapes):
        for x, y in (shapes[k]["xy"][0], shapes[k]["xy"][-1]):
            near = [q for q in places if math.dist(np.mean(q["xy"], axis=0), (x, y)) <= LOOP_JOIN]
            q = near[0] if near else None
            if q is None:
                q = {"xy": [], "lines": set()}
                places.append(q)
            q["xy"].append((float(x), float(y)))
            q["lines"].add(shapes[k]["line"])
    for q in places:
        # (the middle of the way driven within 60 m of there, so that the loop and not its last stop is in the middle)
        c = np.mean(q["xy"], axis=0)
        p = np.concatenate([s["xy"][np.hypot(*(s["xy"] - c).T) <= 60.0] for s in shapes.values()] + [np.array([c])])
        mid = (p.min(axis=0) + p.max(axis=0)) / 2
        near = min(stops.values(), key=lambda s: math.dist(s["xy"], c))
        add("loop", at=[round(float(v), 2) for v in mid], heading=[1.0, 0.0], size=[LOOP_WIDE, LOOP_HIGH, LOOP_SCALE], lines=sorted(q["lines"], key=int),
            late=late(q["lines"]), name=near["name"])
    # a loop trips only pass on their way in: the wire local OSM has off every shape and off every picture so far
    roads = shapely.union_all([shapely.LineString(s["xy"]) for s in shapes.values()]).buffer(OFF)
    left = wire.difference(shapely.union_all([roads, *(outline(view_of(p)) for p in pictures if p["set"] in ("wire", "loop"))]))
    while True:
        part = max(shapely.get_parts(left.buffer(LOOP_JOIN / 3)), key=lambda q: left.intersection(q).length, default=None)
        if part is None or left.intersection(part).length < OFF_LEAST:
            break
        c = shapely.get_coordinates(left.intersection(part).centroid)[0]
        near = min(stops.values(), key=lambda s: math.dist(s["xy"], c))
        if math.dist(near["xy"], c) < 500:     # (else it is a wire of no line of ours)
            add("loop", at=[round(float(v), 2) for v in c], heading=[1.0, 0.0], size=[LOOP_WIDE, LOOP_HIGH, LOOP_SCALE], lines=near["lines"], late=late(near["lines"]),
                name=near["name"], added=True)
            left = left.difference(outline(view_of(pictures[-1])))
        else:
            left = left.difference(part)
    log(json.dumps(Counter(p["set"] for p in pictures)))
    km = Counter()
    for q in got:
        km[q["is"]] += (q["b"] - q["a"]) / 1000
        km[q["line"], q["is"]] += (q["b"] - q["a"]) / 1000
    return {"seed": SEED, "km": {k if isinstance(k, str) else " ".join(k): round(v, 2) for k, v in km.items()}, "tram": sorted(used),
            "shapes": {k: {"line": s["line"], "trips": s["trips"], "m": round(shapely.LineString(s["xy"]).length)} for k, s in shapes.items()}, "pictures": pictures}


def junctions(root=ROOT, out=OUT, others=(), log=print):
    """The junctions within BESIDE m of a trolleybus shape that neither the tram's set nor `others` (plans of tools/junction_corridors.py) holds: a
    document of `junction_reading.planned`'s form, the largest first."""
    import junction_paths as jp
    import junction_reading as jr
    import city_lanes as cl
    shapes, _ = timetable()
    lines = np.asarray([shapely.LineString(s["xy"]) for s in shapes.values()], dtype=object)
    tree, of = shapely.STRtree(lines), [s["line"] for s in shapes.values()]
    city = jr.City(None)
    held = {j["id"] for p in others for j in SR.load(p)["junctions"]}
    left = [r for r in city.junctions if not r["fork"] and not r.get("driveway") and jr.level_of(r, city) == 0]
    xy, classes, by_end, con = city.R["nodes"]["xy"], city.R["classes"], city.by_end(), city.doc["connectors"]
    near = jp.near_lines(left, xy, city.routes, city.tracks, city.load("city.structures.json"))
    keep, n = [], Counter()
    for rec, (h, dist, _) in zip(left, near):
        on = tree.query(h, predicate="dwithin", distance=BESIDE).tolist()
        links = {(e, end) for a in rec["arms"] for e, end, _ in a["links"]}
        paths = sum(1 for x in links for k, into in by_end.get(x, ()) if into and cl.KINDS[city.L["kind"][con["a"][k]]] in cl.DRIVEN)
        arms = [{classes[city.E["cls"][e]] for e, _, _ in a["links"]} for a in rec["arms"] if a["links"]]
        if not on or not paths or sum(any(k not in jr.SMALL for k in a) for a in arms) < 3:
            continue
        n["on the routes, three streets or more"] += 1
        c = h.centroid
        name = f"{round(c.x)},{round(c.y)}"
        if dist is not None and dist <= jr.NEAR:
            n["of the tram's set"] += 1
            continue
        if name in held:
            n["of the set beyond the tram's"] += 1
            continue
        x0, y0, x1, y1 = h.bounds
        cls = Counter(k for a in arms for k in a)
        keep.append({"id": name, "node": city.R["nodes"]["id"][rec["nodes"][0]], "at": [round(c.x, 1), round(c.y, 1)], "size": [round(x1 - x0, 1), round(y1 - y0, 1)],
                     "dist": dist and round(dist, 1), "lines": [], "trolleybus": sorted({of[i] for i in on}, key=int), "arms": len(arms), "paths": paths,
                     "service": sum(v for k, v in cls.items() if k in jr.SMALL), "rec": rec["id"]})
    keep.sort(key=lambda r: (-r["arms"] * r["paths"], r["id"]))
    for i, r in enumerate(keep):
        r["n"] = FIRST_JUNCTION + i
    log(f"{json.dumps(n)}; {len(keep)} left, {sum(r['arms'] for r in keep)} arms, {sum(r['paths'] for r in keep)} paths")
    return {"near": jr.NEAR, "lanes": city.doc["build"], "roads": city.R["build"], "data": None, "counts": dict(n), "junctions": keep}


def bus_planned(log=print):
    """The bus routes' stops: one picture for each stop point of BUS_ZONES a bus calls at, as the trolleybus's stops (`stop_frame`), but those a
    trolleybus calls at too (`held`: #1543 has them). `point` is the timetable's own place, `tram` says a tram calls there as well, `passing` that
    only substitute lines do, `calls` how many calls of buses the feed has there."""
    shapes, stops = timetable(kinds=("3",), zones=BUS_ZONES)
    held = sorted(k for k, s in stops.items() if "11" in s["types"])
    rnd, along, pictures = random.Random(BUS_SEED), {}, []
    for k, s in stops.items():
        if k in held:
            continue
        at, h = stop_frame(s, shapes, rnd, along)
        pictures.append({"n": BUS_FIRST + len(pictures), "set": "stop", "bus": True, "at": at, "heading": h, "size": [STOP_WIDE, STOP_HIGH, STOP_SCALE], "lines": s["lines"],
                         "late": False, "stop": k, "name": s["name"], "code": s["code"], "point": [round(v, 2) for v in s["xy"]], "end": s["end"], "calls": s["calls"],
                         **({"tram": True} if "0" in s["types"] else {}), **({"passing": True} if s["passing"] else {})})
    first = set(draws({"seed": BUS_SEED, "pictures": pictures})["stop"]["calibration"])      # (read before the rule as well)
    for p in pictures:
        v = view_of(p).uv(*p["point"])[1]
        if p["n"] >= BUS_MOVED_FROM and p["n"] not in first and v < -BUS_ACROSS:
            d = v + BUS_ACROSS
            p["at"], p["moved"] = [round(p["at"][0] - d * p["heading"][1], 2), round(p["at"][1] + d * p["heading"][0], 2)], round(d, 1)
    at = {}
    for p in pictures:
        q = next((q for q in at.setdefault(tuple(p["point"]), []) if p["heading"][0] * q["heading"][0] + p["heading"][1] * q["heading"][1] > 0.9), None)
        if q:
            p["same"] = q["n"]
        else:
            at[tuple(p["point"])].append(p)
    n = {"stop points with a bus": len(stops), "of them with a trolleybus too, held by #1543": len(held), "left": len(pictures),
         "of them at the place of an earlier one": sum(1 for p in pictures if "same" in p), "of them with a tram too": sum(1 for p in pictures if p.get("tram")), "of them with substitute lines alone": sum(1 for p in pictures if p.get("passing")),
         "frames moved across the street to the timetable's point": sum(1 for p in pictures if "moved" in p)}
    log(json.dumps(n))
    return {"bus": True, "seed": BUS_SEED, "zones": list(BUS_ZONES), "counts": n, "held": {"trolleybus": held}, "pictures": pictures}


def batches(plan, held):
    """Every reader's batches of BATCH pictures: {name: {"reader": letters, "pictures": [numbers]}}. K: the calibration, read by all; H: the others in
    the plan's order, read by A, from BUS_LATER on by C; S: the second reader's tenth, read by B, from there on by D. (R, the second pictures, are added by `again`.)"""
    out = {}

    def cut(letter, ns, readers, width, later=None):
        for i in range(0, len(ns), BATCH):
            k = i // BATCH + 1
            out[f"{letter}{k:0{width}d}"] = {"reader": later if later and k >= BUS_LATER[letter] else readers, "pictures": ns[i:i + BATCH]}
    first = set(held["stop"]["calibration"])
    cut("K", sorted(first), "ABCD", 2)
    ps = [p for p in plan["pictures"] if p["set"] == "stop" and p["n"] not in first and "again" not in p]
    k = BATCH * (BUS_ONCE - 1)
    cut("H", [p["n"] for i, p in enumerate(ps) if i < k or "same" not in p or p["n"] in held["stop"]["second"]], "A", 3, "C")
    cut("S", sorted(held["stop"]["second"]), "B", 3, "D")
    return out


def journal(out, **entry):
    """One more entry of what was done, with its time: journal.json, a list."""
    path = os.path.join(out, "journal.json")
    with turn(os.path.join(out, "journal.lock")):      # (a fetch and a reader's run may end at once)
        doc = SR.load(path) if os.path.exists(path) else []
        doc.append({"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), **entry})
        SR.save(path, doc)


def progress(plan, out=BUS_OUT, log=print):
    """What is fetched, drawn and read, by batch: {"ready": [(batch, reader)] whose pictures are all drawn and whose file is not there or not whole,
    "waiting": [...] with a picture not drawn, "done": [...]} and the journal's sums."""
    path = os.path.join(out, "batches.json")
    got, drawn_ = (SR.load(path) if os.path.exists(path) else {}), {p["n"] for p in plan["pictures"] if os.path.exists(os.path.join(out, f"{p['n']:04d}.jpg"))}
    state = {"ready": [], "waiting": [], "done": []}
    for name, b in got.items():
        for letter in b["reader"]:
            f = os.path.join(out, "read", f"{letter}-{name}.json")
            try:        # (a reader may be writing it this moment)
                have = {r["n"] for r in SR.load(f)["pictures"]} if os.path.exists(f) else set()
            except (ValueError, KeyError, TypeError):
                have = set()
            state["done" if have >= set(b["pictures"]) else "ready" if set(b["pictures"]) <= drawn_ else "waiting"].append((name, letter))
    path = os.path.join(out, "journal.json")
    said = SR.load(path) if os.path.exists(path) else []
    runs = [e for e in said if e.get("what") == "run"]
    try:
        read = SR.everyone(out)
    except (ValueError, KeyError, TypeError):
        read = {}
    log(f"pictures: {len(plan['pictures'])} planned, {len(drawn_)} drawn; read by {', '.join(f'{k} {len(v)}' for k, v in read.items()) or 'none'}")
    log(f"batches: {len(state['done'])} done, {len(state['ready'])} ready, {len(state['waiting'])} waiting for pictures")
    log(f"tiles asked for: {sum(e.get('tiles', 0) for e in said if e.get('what') == 'tiles')}, {sum(e.get('bytes', 0) for e in said if e.get('what') == 'tiles') / 1e9:.2f} GB; "
        f"readers' runs: {len(runs)}, {sum(e.get('tokens', 0) for e in runs) / 1e6:.2f} million tokens")
    log("ready: " + " ".join(f"{letter}-{name}" for name, letter in state["ready"][:40]) + (" ..." if len(state["ready"]) > 40 else ""))
    return state


def awaited(plan, out, n, every=60.0, most=6 * 3600.0, log=print, sleep=None, draw=None):
    """Draws what the tiles here allow, again and again, until `n` batches are ready to read or every picture is drawn (or `most` s are over):
    the state as `progress` gives it. So a reader's turn starts when the fetch has come far enough, with no one asking in between."""
    import time
    sleep, draw, t0 = sleep or time.sleep, draw or pictures, time.monotonic()
    path = os.path.join(out, "batches.json")
    only = {k for b in SR.load(path).values() for k in b["pictures"]} if os.path.exists(path) else None
    while True:
        missing = draw(plan, only, out, log=lambda *_, **__: None)
        state = progress(plan, out, log=lambda *_: None)
        if len(state["ready"]) >= n or not missing or time.monotonic() - t0 > most:
            progress(plan, out, log)
            return state
        sleep(every)


def twins(pictures):
    """{picture: [(m along, its picture)]} of the stop points with another one on the same kerb, the same way, TWIN_ALONG m before or behind."""
    tree, out = shapely.STRtree([shapely.Point(p["point"]) for p in pictures]), {}
    for p in pictures:
        v = view_of(p)
        u, w = v.uv(*p["point"])
        for i in tree.query(shapely.Point(p["point"]).buffer(TWIN_ALONG[1] + TWIN_ASIDE)).tolist():
            q = pictures[i]
            du, dw = (a - b for a, b in zip(v.uv(*q["point"]), (u, w)))
            if TWIN_ALONG[0] <= abs(du) <= TWIN_ALONG[1] and abs(dw) <= TWIN_ASIDE and p["heading"][0] * q["heading"][0] + p["heading"][1] * q["heading"][1] > 0.9:
                out.setdefault(p["n"], []).append((round(float(du), 1), q["n"]))
    return out


def again(plan, out=BUS_OUT, log=print):
    """The stops to read once more, by the first reader's record: {picture: {"why", "at"}}. `at` is the second picture's middle: the timetable's own
    point, or a place AGAIN_ON m along the first picture where that shows the stop running past its edge with no post read. None for a picture under
    a roof or hidden (unreadable) unless the point lies at its edge, nor for one read a second time already."""
    read, why = SR.everyone(out), {}
    first = {}
    for name in sorted(read, reverse=True):
        first.update(read[name])
    beside = twins([p for p in plan["pictures"] if "point" in p and "again" not in p])
    for p in plan["pictures"]:
        r = first.get(p["n"])
        if p["set"] != "stop" or "again" in p or r is None:
            continue
        v, to = view_of(p), None
        if r["q"] == "unreadable" and not ("point" in p and abs(v.uv(*p["point"])[1]) > STOP_HIGH / 2 - AGAIN_EDGE):
            continue
        ends = [q for q in (r["paint"] and r["paint"][:2], r["bay"] and [r["bay"][0], r["bay"][3]]) if q]
        if "point" in p and abs(v.uv(*p["point"])[1]) > STOP_HIGH / 2 - AGAIN_EDGE:
            say = "the timetable's point lies at the frame's edge or outside it"
        elif r["stand"] == "?" and not r["sign"] and not r["paint"] and not r["shelters"]:
            say = "no stop told in the frame"
        elif not r["sign"] and not r["paint"] and not r["shelters"] and not r["bay"]:
            say = "nothing read that marks a stop"
        elif r["sign"] and any(abs(r["sign"][0] - v.uv(*p["point"])[0]) > abs(r["sign"][0] - v.uv(*p["point"])[0] - du) for du, _ in beside.get(p["n"], ())):
            say = "the post read is another stop point's on the same kerb"
        elif not r["sign"] and ends and max(q[1] for q in ends) >= STOP_WIDE - 1.0:
            say, to = "the stop runs past the right edge", v.place(STOP_WIDE / 2 + AGAIN_ON, 0.0)
        elif not r["sign"] and ends and min(q[0] for q in ends) <= 1.0 and max(q[1] for q in ends) < STOP_WIDE / 2:
            say, to = "the stop runs past the left edge", v.place(STOP_WIDE / 2 - AGAIN_ON, 0.0)
        elif r["sign"] and "point" in p and math.dist(v.uv(*p["point"]), r["sign"][:2]) > AGAIN_FAR:
            say = "the post read lies far from the timetable's point"
        else:
            continue
        why[str(p["n"])] = {"why": say, "at": [round(c, 2) for c in (to or p["point"])]}
    log(f"{len(why)} stops to read once more: {dict(Counter(w['why'] for w in why.values()))}")
    return why


def with_again(plan, why, held=None):
    """The plan with a second picture, BUS_AGAIN (AGAIN for a trolleybus's) further on, round the timetable's point for each stop of `why`, and the
    batches R of them for reader C: (plan, batches)."""
    far = BUS_AGAIN if plan.get("bus") else AGAIN
    have, more = {p["n"] for p in plan["pictures"]}, []
    for k in sorted(why, key=int):
        p = next(q for q in plan["pictures"] if q["n"] == int(k))
        if p["n"] + far not in have:
            more.append({**p, "n": p["n"] + far, "at": why[k]["at"], "again": p["n"], "why": why[k]["why"], "added": True})
    plan = {**plan, "pictures": plan["pictures"] + more}
    ns = sorted(p["n"] for p in plan["pictures"] if "again" in p)
    return plan, {f"R{i // BATCH + 1:03d}": {"reader": "C", "pictures": ns[i:i + BATCH]} for i in range(0, len(ns), BATCH)}


def changed_again(plan, out=BUS_OUT, log=print):
    """The batches V for reader BUS_OVER: every picture a reader of batches K, H or S said to differ between the flights (`changed` `yes`), but one
    with a second picture, which stands for it and whose reader had the word `works` already."""
    read = SR.everyone(out)
    twice = {p["again"] for p in plan["pictures"] if "again" in p} | {p["n"] for p in plan["pictures"] if "again" in p}
    ns = sorted({n for k, rs in read.items() if k != BUS_OVER for n, r in rs.items() if r.get("changed") == "yes"} - twice)
    log(f"{len(ns)} pictures said to differ between the flights, to look at again for works")
    return {f"V{i // BATCH + 1:03d}": {"reader": BUS_OVER, "pictures": ns[i:i + BATCH]} for i in range(0, len(ns), BATCH)}


# ---------------------------------------------------------------------------------------------------------------------
# the photo's tiles and the pictures

@contextlib.contextmanager
def turn(path=None):
    """One request of the photo's service at a time among the sessions of a machine: the lock file of the tiles' cache, held for a request and its pause."""
    import lane_marks
    path = path or os.path.join(lane_marks.cache_dir(), "fetch.lock")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a+") as f:
        try:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        except ImportError:      # (Windows)
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        yield

def tiles_of(pictures):
    import lane_marks
    need = {}
    for p in pictures:
        for v in views(p):
            c = [v.place(u, w) for u in (0, v.wide) for w in (-v.high / 2, v.high / 2)]
            x0, x1, y0, y1 = (math.floor(f(q[k] for q in c) / lane_marks.TILE) for k in (0, 1) for f in (min, max))
            need.update({(i, j): 1 for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)})
    return list(need)


def flights_of(p):
    """The flights a picture is drawn from, the one to read first."""
    if p["set"] == "strip":
        return ("summer",) if p["late"] else ("leafoff",)
    return ("summer", "leafoff") if p["late"] else ("leafoff", "summer")


def tiles(pictures, fetch=False, log=print, step=None, said=None, photos=None, lock=None):
    """What the pictures need of each flight; fetch: asked for one by one, each in its turn (`turn`), until all are here or one is not given.
    step: so many pictures at a time, both flights of them before the next ones'. said: called with what each part asked for."""
    import lane_marks
    photos = photos or {f: lane_marks.Photo(f, fetch=False, log=log) for f in ("leafoff", "summer")}
    for a in range(0, len(pictures), step or max(1, len(pictures))):
        part = pictures[a:a + (step or len(pictures))]
        for flight, photo in photos.items():
            need = tiles_of([p for p in part if flight in flights_of(p)])
            lack, size, t0 = [q for q in need if not photo.has(*q)], 0, datetime.datetime.now()
            if step is None or lack:
                log(f"{flight}{'' if step is None else f', pictures {part[0]['n']} to {part[-1]['n']}'}: {len(need)} tiles, {len(lack)} to ask for", flush=True)
            for i, q in enumerate(lack if fetch else ()):
                try:
                    with turn(lock):
                        given = photo.download(*q)
                except lane_marks.Refused as err:
                    log(f"refused: {err}")
                    given = False
                except KeyboardInterrupt:      # (stopped by hand: what was asked for so far is said all the same)
                    if said:
                        said(flight=flight, tiles=i, bytes=size, seconds=round((datetime.datetime.now() - t0).total_seconds()), pictures=[part[0]["n"], part[-1]["n"]], stopped="by hand")
                    raise
                if given:
                    size += os.path.getsize(photo.path(*q))
                if not given or (i + 1) % 100 == 0 or i + 1 == len(lack):
                    log(f"{flight}: {i + given} of {len(lack)}, {size / 1e6:.0f} MB", flush=True)
                if not given or i + 1 == len(lack):
                    if said:
                        said(flight=flight, tiles=i + given, bytes=size, seconds=round((datetime.datetime.now() - t0).total_seconds()), pictures=[part[0]["n"], part[-1]["n"]],
                             **({} if given else {"stopped": list(q)}))
                if not given:
                    log(f"stopped at tile {q}: {len(lack) - i} still lacking")
                    return False
    return True


WORDS = {"leafoff": "APRIL 2026", "summer": "AUGUST 2026"}


class Sun(SR.Shadows):
    """Which way shadows fall at a place, or None farther than `reach` m from every pole whose shadow was measured."""

    def __init__(self, points, reach=SUN_REACH):
        super().__init__(points)
        self.reach = reach

    def way(self, x, y):
        return super().way(x, y) if self.tree.query((x, y))[0] <= self.reach else None


def frame(v, photo, shadows, title, lift=False):
    """A photo in its rulers with a mast's shadow beside it (None without a tile): (image, share in shade). Where the shadows' way is not known
    (`Sun`), the picture says so in the shadow's place."""
    a = v.photo(photo)
    if a is None:
        return None, 0.0
    shaded = float((a.mean(axis=2) < SR.SHADE).mean())
    b = SR.RR.lifted(a) if lift else SR.stretched(a)
    way = shadows.way(v.x, v.y)
    im, d = SR.sheet(v, b, title, 0.0 if way is None else way, SR.FLOWN_BY[photo.flight])
    if way is None:
        x = SR.RULER + v.w + 11
        d.rectangle((x, SR.RULER - 8, im.width, im.height), fill=(20, 20, 20))
        for m in range(-int(v.high / 2), int(v.high / 2) + 1, 5):       # (the right ruler's numbers, which the shadow's words ran into)
            d.text((x + 1, SR.RULER + (v.high / 2 - m) * v.scale), str(m), fill=SR.YELLOW, font=SR.font(15), anchor="lm")
        x += 24
        d.text(((x + im.width) // 2, SR.RULER + 40), "shadows' way\nnot measured\nhere: see the\nlamp posts'\nand trees' own", fill=SR.CYAN, font=SR.font(13), anchor="ma", align="center")
    return im, shaded


def stacked(images):
    from PIL import Image
    im = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), (20, 20, 20))
    y = 0
    for i in images:
        im.paste(i, (0, y))
        y += i.height
    return im


def second_words(p, v):
    """What a bus stop's second picture says above each photo: where the timetable has its point, which its reader goes by, and that the picture lies
    further along where the first one cut the stop at its edge (the point then lies well behind or before the stop)."""
    a, b = v.uv(*p["point"])
    on = {"the stop runs past the right edge": " further on, the first cut the stop at its right edge", "the stop runs past the left edge": " further back, the first cut the stop at its left edge"}
    return f"SECOND PICTURE{on.get(p.get('why'), '')}, the timetable's stop point at u {a:.0f}, v {b:.0f}" + ("" if v.holds(*p["point"]) else " (outside)") + "; u along, v up"


def drawn(p, photos, shadows):
    """{the end of a file's name: image} of a planned picture; None without a tile."""
    first, *rest = flights_of(p)
    say, out = f"{p['n']:04d}   ", {}
    if p["set"] == "strip":
        got = [frame(v, photos[first], shadows[first], f"{say}ROW {'abc'[i]}   {WORDS[first]}; u along the row, v up; metres")[0] for i, v in enumerate(view_of(p))]
        return None if any(g is None for g in got) else {"": stacked(got)}
    v = view_of(p)
    way = "north up; u to the east, v to the north" if p["set"] == "loop" else "the bus drives to the right; u along, v up" if p["set"] == "stop" else "the way runs to the right; u along it, v up"
    if p.get("bus") and "again" in p:
        way = second_words(p, v)
    pair = []
    for f in (first, *rest):
        im, shaded = frame(v, photos[f], shadows[f], f"{say}{WORDS[f]}; {way}; metres")
        if im is None:
            return None
        pair.append(im)
        if shaded >= SR.SHADED and f == first and p["set"] != "loop":
            out[".lift"] = frame(v, photos[f], shadows[f], f"{say}{WORDS[f]}, shade taken out; {way}; metres", True)[0]
    if p["set"] == "stop":
        return {"": stacked(pair), **out}
    return {"": pair[0], ".other": pair[1], **out}


def pictures(plan, only=None, out=OUT, log=print):
    import lane_marks
    photos = {f: lane_marks.Photo(f, fetch=False, log=log) for f in ("leafoff", "summer")}
    shadows = {f: (Sun if plan.get("bus") else SR.Shadows)(SR.load(os.path.join(out, SR.SUN_FILE[f]))["poles"]) for f in photos}
    n, missing = 0, []
    for p in plan["pictures"]:
        base = os.path.join(out, f"{p['n']:04d}")
        if only is not None and p["n"] not in only or os.path.exists(base + ".jpg"):
            continue
        if plan.get("bus") and not all(photos[f].has(*q) for f in photos for q in tiles_of([p])):     # (not tried: a tile is opened to know)
            missing.append(p["n"])
            continue
        got = drawn(p, photos, shadows)
        if got is None:
            missing.append(p["n"])
            continue
        for end, im in sorted(got.items(), reverse=True):      # (the first one last: one with it is whole)
            with SR.replacing(base + end + ".jpg", "wb") as f:
                im.save(f, format="JPEG", quality=88)
        n += 1
        if n % 50 == 0:
            log(f"{n} drawn, up to {p['n']}", flush=True)
    log(f"{n} pictures drawn; without a tile: {missing or 'none'}")
    return missing


def draws(plan):
    """The calibration of each set (up to CALIBRATION pictures, all of a small set) and the second reader's random tenth of the others."""
    out = {}
    for i, which in enumerate(SETS):
        ns = [p["n"] for p in plan["pictures"] if p["set"] == which and not p.get("added")]   # (added after the draw)
        if not ns:
            continue
        rnd = random.Random(plan.get("seed", SEED) + i)
        first = sorted(rnd.sample(ns, min(CALIBRATION, len(ns))))
        left = [n for n in ns if n not in first]
        out[which] = {"calibration": first, "second": sorted(rnd.sample(left, math.ceil(len(left) / 10)))}
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the records

def span(q, most):
    return isinstance(q, list) and len(q) >= 2 and SR.number(*q[:2]) and -0.5 <= q[0] < q[1] <= most + 0.5


def place(q, wide, high):
    return isinstance(q, list) and len(q) >= 2 and SR.number(*q[:2]) and -0.5 <= q[0] <= wide + 0.5 and abs(q[1]) <= high / 2 + 0.5


def wire_problems(r):
    """As the tram's records (`support_reading.problems`), and where the wire is."""
    out = SR.problems(r)
    at = 0.0
    for q in r.get("wire", ()):
        if not span(q, WIDE) or len(q) != 3 or q[2] not in WIRES:
            out.append(f"wire: [u, u, one of {WIRES}], not {q}")
            continue
        if abs(q[0] - at) > 0.75:
            out.append(f"wire: its stretches lie end to end from 0; one begins at {q[0]}")
        at = q[1]
    if r.get("q") != "unreadable" and abs(at - WIDE) > 1.5:
        out.append(f"wire: its stretches end at {at}, the picture at {WIDE:g}")
    for q in r.get("ends", ()):
        if not place(q, WIDE, HIGH) or len(q) != 4 or q[2] not in ENDS or q[3] not in SR.SURE:
            out.append(f"ends: [u, v, one of {ENDS}, sure], not {q}")
    return out


def strip_problems(r, rows):
    out = []
    if set(r.get("rows", {})) != set("abc"[:rows]):
        return [f"rows: one entry for each of {list('abc'[:rows])}"]
    for k, x in r["rows"].items():
        if x.get("q") not in SR.QUALITY or x.get("q") != "clear" and not x.get("why"):
            out.append(f"row {k}: q is one of {SR.QUALITY}; say in `why` what cannot be seen")
        out += [f"row {k}: wire [u, u, sure], not {q}" for q in x.get("wire", ()) if not span(q, ROW) or len(q) != 3 or q[2] not in SR.SURE]
        out += [f"row {k}: masts [u, v, sure], not {q}" for q in x.get("masts", ()) if not place(q, ROW, ROW_HIGH) or len(q) != 3 or q[2] not in SR.SURE]
    return out


def stop_problems(r, bus=False):
    """bus: a bus route's stop (#1603): which flight the record goes by and whether the two differ, and no trolley wire."""
    out = []
    if r.get("q") not in SR.QUALITY or r.get("q") != "clear" and not r.get("why"):
        out.append(f"q is one of {SR.QUALITY}; say in `why` what cannot be seen")
    if r.get("stand") not in STANDS:
        out.append(f"stand is one of {STANDS}")
    if (r.get("stand") == "bay") != (r.get("bay") is not None):
        out.append("bay: [u, u, u, u, sure] with a `bay`, else null")
    b = r.get("bay")
    if b is not None and not (isinstance(b, list) and len(b) == 5 and SR.number(*b[:4]) and list(b[:4]) == sorted(b[:4]) and b[0] >= -0.5 and b[3] <= STOP_WIDE + 0.5 and b[4] in SR.SURE):
        out.append("bay: [taper from, full depth from, full depth to, taper to, sure], growing u")
    k = r.get("kerb")
    if k is not None and not (isinstance(k, list) and len(k) == 2 and SR.number(k[0]) and abs(k[0]) <= STOP_HIGH / 2 and k[1] in SR.SURE):
        out.append("kerb: [v, sure] or null")
    p = r.get("paint")
    if p is not None and not (span(p, STOP_WIDE) and len(p) == 3 and p[2] in SR.SURE):
        out.append("paint: [u, u, sure] or null")
    for s in r.get("shelters", ()):
        if not (isinstance(s, list) and len(s) == 5 and SR.number(*s[:4]) and s[0] < s[2] and s[1] < s[3] and place(s, STOP_WIDE, STOP_HIGH) and place(s[2:], STOP_WIDE, STOP_HIGH) and s[4] in SR.SURE):
            out.append(f"shelters: [u from, v from, u to, v to, sure], not {s}")
    s = r.get("sign")
    if s is not None and not (place(s, STOP_WIDE, STOP_HIGH) and len(s) == 3 and s[2] in SR.SURE):
        out.append("sign: [u, v, sure] or null")
    if not isinstance(r.get("buslane"), list) or len(r["buslane"]) != 2 or set(r["buslane"]) - set(BUSLANE):
        out.append(f"buslane: [before, after], each one of {BUSLANE}")
    if bus:
        if r.get("by") not in BY:
            out.append(f"by is one of {BY}")
        if r.get("changed") not in CHANGED:
            out.append(f"changed is one of {CHANGED}")
        if r.get("changed") in ("yes", "works") and not r.get("note"):
            out.append("changed: say in the note what differs between the two flights, or which of them shows works")
    elif r.get("wire") not in YES:
        out.append(f"wire is one of {YES}")
    return out


def loop_problems(r):
    out, inside = [], lambda q: place(q, LOOP_WIDE, LOOP_HIGH)   # noqa: E731
    if r.get("q") not in SR.QUALITY or r.get("q") != "clear" and not r.get("why"):
        out.append(f"q is one of {SR.QUALITY}; say in `why` what cannot be seen")
    if r.get("form") not in FORMS:
        out.append(f"form is one of {FORMS}")
    if r.get("wire") not in YES:
        out.append(f"wire is one of {YES}")
    for name in ("way", "in", "out"):
        got = r.get(name, [])
        if name == "way" and not (isinstance(got, list) and all(inside(q) and len(q) == 2 for q in got)):
            out.append("way: [[u, v], ...]")
        if name != "way" and got is not None and not (inside(got) and len(got) == 2):
            out.append(f"{name}: [u, v] or null")
    for name in ("stands", "platforms", "shelters"):
        for s in r.get(name, ()):
            if not (isinstance(s, list) and len(s) == 6 and inside(s[:2]) and inside(s[2:4]) and SR.number(s[4]) and 0 < s[4] < 30 and s[5] in SR.SURE):
                out.append(f"{name}: [u, v, u, v of its middle line's ends, m wide, sure], not {s}")
    for s in r.get("masts", ()):
        if not (inside(s) and len(s) == 3 and s[2] in SR.SURE):
            out.append(f"masts: [u, v, sure], not {s}")
    return out


def problems(r, p):
    if p["set"] == "strip":
        return strip_problems(r, len(p["rows"]))
    if p["set"] == "stop":
        return stop_problems(r, bool(p.get("bus")))
    return {"wire": wire_problems, "loop": loop_problems}[p["set"]](r)


def checked(path, plan, log=print, batch=None):
    """batch: the pictures the file is to hold, all of them and no other."""
    by, bad = {p["n"]: p for p in plan["pictures"]}, 0
    doc = SR.load(path)
    named = [r["n"] for r in doc["pictures"]]
    if len(set(named)) != len(named):
        log(f"a picture twice: {[n for n, k in Counter(named).items() if k > 1]}")
        bad += 1
    if batch is not None and set(named) != set(batch):
        log(f"the batch's pictures without a record: {sorted(set(batch) - set(named))}; records of others: {sorted(set(named) - set(batch))}")
        bad += 1
    for r in doc["pictures"]:
        got = problems(r, by[r["n"]]) if r["n"] in by else ["no such picture"]
        bad += bool(got)
        for x in got:
            log(f"{r['n']}: {x}")
    log(f"{len(doc['pictures'])} records, {bad} with something wrong")
    return bad


# ---------------------------------------------------------------------------------------------------------------------
# two readers, and what is known without them

def tally(rows, log=print):
    log("\n".join(f"  {k}: {v if not isinstance(v, tuple) else f'{v[0]} of {v[1]}'}" for k, v in rows.items()))


def agree_wire(a, b, n, off):
    two = SR.pairs([s["at"] for s in SR.stands(a)], [s["at"] for s in SR.stands(b)], SR.SAME)
    A, B = SR.stands(a), SR.stands(b)
    clear = lambda s: 1 <= s["at"][0] <= WIDE - 1 and abs(s["at"][1]) <= HIGH / 2 - 1   # noqa: E731
    for i, j, m in two:
        n["supports both have"] += 1
        off["a support's place"].append(m)
        n["... the same kind", A[i]["k"] == B[j]["k"]] += 1
        if A[i]["k"] == B[j]["k"] == "mast":
            n["... holding the same way", A[i]["hold"] == B[j]["hold"]] += 1
    for side, have in ((A, {i for i, _, _ in two}), (B, {j for _, j, _ in two})):
        for i, s in enumerate(side):
            if i not in have and clear(s):
                n[f"one alone: {s['k']}, {s['sure']}"] += 1

    def at(r, u):
        return next((q[2] for q in r["wire"] if q[0] <= u <= q[1]), "?")
    for u in range(2, int(WIDE), 5):
        x, y = at(a, u), at(b, u)
        if "?" not in (x, y):
            n["wire there or not, a place each 5 m", (x == "none") == (y == "none")] += 1
            if "none" not in (x, y):
                n["... over the same ways", x == y] += 1


def agree_strip(a, b, n, off):
    for k in a["rows"]:
        x, y = a["rows"][k], b["rows"][k]
        if "unreadable" not in (x["q"], y["q"]):
            n["a row has a wire or not", bool(x["wire"]) == bool(y["wire"])] += 1
            n["a row has a mast or not", bool(x["masts"]) == bool(y["masts"])] += 1


def agree_stop(a, b, n, off):
    if "?" not in (a["stand"], b["stand"]):
        n["how the bus stands", a["stand"] == b["stand"]] += 1
        n["a bay or not", (a["stand"] == "bay") == (b["stand"] == "bay")] += 1
        n["an island or not", (a["stand"] == "island") == (b["stand"] == "island")] += 1
    if a["bay"] and b["bay"]:
        off["a bay's four places along"] += [abs(x - y) for x, y in zip(a["bay"][:4], b["bay"][:4])]
    if a["kerb"] and b["kerb"]:
        off["the kerb's place across"].append(abs(a["kerb"][0] - b["kerb"][0]))
    n["stop paint seen or not", bool(a["paint"]) == bool(b["paint"])] += 1
    n["a shelter or none", bool(a["shelters"]) == bool(b["shelters"])] += 1
    n["as many shelters", len(a["shelters"]) == len(b["shelters"])] += 1
    for x, y in zip(sorted(a["shelters"]), sorted(b["shelters"])):
        if len(a["shelters"]) == len(b["shelters"]):
            n["... a shelter's length (1 m)", abs((x[2] - x[0]) - (y[2] - y[0])) <= 1.0] += 1
            off["a shelter's length"].append(abs((x[2] - x[0]) - (y[2] - y[0])))
            off["a shelter's middle"].append(math.dist(((x[0] + x[2]) / 2, (x[1] + x[3]) / 2), ((y[0] + y[2]) / 2, (y[1] + y[3]) / 2)))
    n["the sign seen or not", bool(a["sign"]) == bool(b["sign"])] += 1
    if a["sign"] and b["sign"]:
        m = math.dist(a["sign"][:2], b["sign"][:2])
        n["... the same post (1.5 m)", m <= 1.5] += 1
        off["the sign's place"].append(m)
    for i, w in enumerate(("before", "after")):
        if "?" not in (a["buslane"][i], b["buslane"][i]):
            n[f"a bus lane {w}", a["buslane"][i] == b["buslane"][i]] += 1
    if "?" not in (a.get("wire", "?"), b.get("wire", "?")):
        n["a trolley wire over it", a["wire"] == b["wire"]] += 1
    if "by" in a and "by" in b:
        n["the flight gone by", a["by"] == b["by"]] += 1
        if "?" not in (a["changed"], b["changed"]):
            n["the two flights differ or not", a["changed"] == b["changed"]] += 1


def agree_loop(a, b, n, off):
    n["the form", a["form"] == b["form"]] += 1
    n["the wire", a["wire"] == b["wire"]] += 1
    for name in ("stands", "platforms", "shelters"):
        n[f"as many {name}", len(a[name]) == len(b[name])] += 1
        mid = lambda s: [(s[0] + s[2]) / 2, (s[1] + s[3]) / 2]   # noqa: E731
        got = SR.pairs([mid(s) for s in a[name]], [mid(s) for s in b[name]], 5.0)
        n[f"{name} both have (5 m)"] += len(got)
        n[f"{name} one alone has"] += len(a[name]) + len(b[name]) - 2 * len(got)
        off[f"{name}, their middle"] += [m for _, _, m in got]


def agree(one, two, plan, only=None, log=print):
    """Two readers' records of the same pictures by field; a field with ? of either is left out and counted as not to be told."""
    result = {}
    for which, f in (("wire", agree_wire), ("strip", agree_strip), ("stop", agree_stop), ("loop", agree_loop)):
        n, off = Counter(), defaultdict(list)
        for p in plan["pictures"]:
            if p["set"] != which or p["n"] not in one or p["n"] not in two or only is not None and p["n"] not in only:
                continue
            a, b = one[p["n"]], two[p["n"]]
            n["pictures"] += 1
            if which != "strip":
                n["the same quality", a["q"] == b["q"]] += 1
                if "unreadable" in (a["q"], b["q"]):
                    n["unreadable to one or both"] += 1
                    continue
            f(a, b, n, off)
        if not n["pictures"]:
            continue
        rows = {}
        for k in n:
            if isinstance(k, tuple):
                rows[k[0]] = (n[k[0], True], n[k[0], True] + n[k[0], False])
            else:
                rows[k] = n[k]
        rows.update({f"{k}, m apart (median, 90 %)": SR.shares(v) for k, v in off.items() if v})
        log(f"{which}:")
        tally(rows, log)
        result[which] = rows
    return result


FIELDS = {"how the bus stands": "stand", "a stop told or not": "stand", "stop paint seen or not": "paint", "a shelter or none": "shelters", "as many shelters": "shelters",
          "... a shelter's length (1 m)": "shelters", "the sign seen or not": "sign", "... the same post (1.5 m)": "sign", "a bus lane before": "buslane", "a bus lane after": "buslane",
          "a bus lane before told or not": "buslane", "a bus lane after told or not": "buslane", "a trolley wire over it": "wire", "the flight gone by": "by", "the two flights differ or not": "changed",
          "the form": "form", "the wire": "wire", "as many stands": "stands", "as many platforms": "platforms",
          "wire there or not, a place each 5 m": "wire", "... over the same ways": "wire", "a row has a wire or not": "rows", "a row has a mast or not": "rows"}   # what of a record a difference is about


def differing(one, two, plan, only=None):
    """Each field two readers have otherwise, by picture: [{"n", "set", "name", "at" (the picture's middle), "field", "one", "two"}]. As `agree` counts
    them, and besides what `agree` leaves out: a stop, or a bus lane, that only one of the two could tell, and a picture only one could read. Of the
    wire's supports each that one alone has, and each both have but hold otherwise, with its own place."""
    rows, by = [], {"wire": agree_wire, "strip": agree_strip, "stop": agree_stop, "loop": agree_loop}
    for p in plan["pictures"]:
        a, b, which = one.get(p["n"]), two.get(p["n"]), p["set"]
        if a is None or b is None or only is not None and p["n"] not in only:
            continue
        v = views(p)[0]
        middle = {"n": p["n"], "set": which, "name": p.get("name") or "line " + ", ".join(p["lines"]), "at": [round(c, 1) for c in v.place(v.wide / 2, 0.0)]}

        def put(field, x, y, middle=middle, **more):
            rows.append({**middle, "field": field, "one": x, "two": y, **more})
        if which != "strip" and "unreadable" in (a["q"], b["q"]):
            if a["q"] != b["q"]:
                put("readable or not", a["q"], b["q"])
            continue
        n = Counter()
        by[which](a, b, n, defaultdict(list))
        for k in n:
            if isinstance(k, tuple) and k[1] is False and k[0] in FIELDS:
                put(k[0], a[FIELDS[k[0]]], b[FIELDS[k[0]]])
        if which == "stop":
            if (a["stand"] == "?") != (b["stand"] == "?"):
                put("a stop told or not", a["stand"], b["stand"])
            for i, w in enumerate(("before", "after")):
                if (a["buslane"][i] == "?") != (b["buslane"][i] == "?"):
                    put(f"a bus lane {w} told or not", a["buslane"], b["buslane"])
        if which == "wire":
            A, B = SR.stands(a), SR.stands(b)
            two_ = SR.pairs([s["at"] for s in A], [s["at"] for s in B], SR.SAME)
            for i, j, _ in two_:
                if (A[i]["k"], A[i]["hold"]) != (B[j]["k"], B[j]["hold"]):
                    put("what a support is or holds", [A[i]["k"], A[i]["hold"], A[i]["sure"]], [B[j]["k"], B[j]["hold"], B[j]["sure"]], uv=A[i]["at"])
            for side, have in ((A, {i for i, _, _ in two_}), (B, {j for _, j, _ in two_})):
                for i, s in enumerate(side):
                    if i not in have and 1 <= s["at"][0] <= WIDE - 1 and abs(s["at"][1]) <= HIGH / 2 - 1:
                        said = [s["k"], s["hold"], s["sure"]]
                        put("a support one alone has", *((said, None) if side is A else (None, said)), uv=s["at"])
    return rows


def blind_pack(path, one, two, plan, out=OUT, log=print):
    """What an independent check leaves behind, one file: its answers (every file of the letters `two`, the junctions' too), what they are held to
    (`agree`, `differ`), and blind.json, the check's own notes: seed, sample, runs, and its verdict on each difference. `unpack` puts the files back."""
    letters = lambda x: {n: r for k in reversed(x) for n, r in SR.reader(k, out).items()}      # noqa: E731
    a, b, own = letters(one), letters(two), os.path.join(out, "blind.json")
    doc = {"format": 1, "of": [one, two], "read": {}, "files": {"blind.json": SR.load(own)} if os.path.exists(own) else {}, "agree": agree(a, b, plan, log=lambda *_: None), "differ": differing(a, b, plan)}
    for k in two:
        for f in sorted(glob.glob(os.path.join(out, "read", f"{k}-*.json")) + glob.glob(os.path.join(out, "junctions", "read", f"{k}-*.json"))):
            doc["read"][os.path.relpath(f, out).replace(os.sep, "/")] = SR.load(f)
    size = SR.squeezed(path, doc)
    log(f"{path}: {len(doc['read'])} readers' files, {len(b)} pictures, {len(doc['differ'])} differences, {size} bytes")
    return doc


# ---------------------------------------------------------------------------------------------------------------------
# what each mast holds, read again mast by mast (#1628: `span` was written for an arm at 6 of 20 masts)

HOLD_WIDE, HOLD_HIGH, HOLD_SCALE = 20.0, 34.0, 30       # m along, m across, px a m: the mast and the road's whole width
MAST_HOLDS = ("arm", "both", "span", "arm+span", "none", "?")
MASTS_A_BATCH = 40


def holds_planned(plan, out=OUT, log=print):
    """The masts of every picture where a reader wrote `span`, each once by place, mixed so that a batch says nothing of a street: [{"m", "n", "at"}],
    and their batches. Without the word that is read again: a reader is given this file's numbers alone."""
    kept = [s for s in by_place(plan, out, log=lambda *_: None)["supports"] if s["k"] == "mast"]
    asked = {n for s in kept if "span" in s["hold"] for n in s["pictures"]}
    masts = [{"n": s["pictures"][0], "at": s["at"]} for s in kept if asked & set(s["pictures"])]
    random.Random(SEED).shuffle(masts)
    masts = [{"m": i, **s} for i, s in enumerate(masts, 1)]
    size = math.ceil(len(masts) / max(1, round(len(masts) / MASTS_A_BATCH)))
    log(f"{len(masts)} masts of {len(asked)} pictures")
    return {"masts": masts, "batches": {f"M{i // size + 1:02d}": [s["m"] for s in masts[i:i + size]] for i in range(0, len(masts), size)}}


def hold_view(mast, p):
    """The frame of a mast's picture: turned as its street's, from 5 m behind the mast to over the road; a mast in the road's middle at its middle."""
    v = view_of(p)
    u, w = v.uv(*mast["at"])
    aside = 0.0 if abs(w) < 4 else math.copysign(HOLD_HIGH / 2 - 5, -w)
    return SR.View(*v.place(u, w + aside), v.hx, v.hy, HOLD_WIDE, HOLD_HIGH, HOLD_SCALE)


def mast_sheet(v, mast, shown):
    """The photos [(words, image)] of a mast's frame side by side, a ring round its foot on each."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (len(shown) * (v.w + 6) - 6, v.h + 24), (20, 20, 20))
    d = ImageDraw.Draw(im)
    x, y = (c - SR.RULER for c in v.px(*mast["at"]))
    for i, (words, a) in enumerate(shown):
        left = i * (v.w + 6)
        im.paste(Image.fromarray(a), (left, 24))
        d.text((left + 4, 3), f"M{mast['m']:03d}   {words}", fill=SR.YELLOW, font=SR.font(15))
        d.ellipse((left + x - 24, 24 + y - 24, left + x + 24, 24 + y + 24), outline=(255, 60, 255), width=2)
    return im


def hold_pictures(plan, masts, out=OUT, log=print, photos=None):
    """holds/MNNN.jpg: a mast in a ring on both flights side by side; MNNN.lift.jpg the same with the shade taken out, where either lies in shade."""
    if photos is None:
        import lane_marks
        photos = {f: lane_marks.Photo(f, fetch=False, log=log) for f in ("leafoff", "summer")}
    by, missing = {p["n"]: p for p in plan["pictures"]}, []
    os.makedirs(os.path.join(out, "holds"), exist_ok=True)
    for s in sorted(masts, key=lambda s: s["n"]):      # (street by street: a tile is opened once)
        to = os.path.join(out, "holds", f"M{s['m']:03d}.jpg")
        if os.path.exists(to):
            continue
        p = by[s["n"]]
        v, shown, lifted, shade = hold_view(s, p), [], [], False
        for f in flights_of(p):
            a = v.photo(photos[f])
            if a is None:
                break
            shown.append((WORDS[f], SR.stretched(a)))
            lifted.append((WORDS[f] + ", shade taken out", SR.RR.lifted(a)))
            shade |= float((a.mean(axis=2) < SR.SHADE).mean()) >= SR.SHADED
        else:
            for end, pair in ((".lift", lifted),) * shade + (("", shown),):      # (the first one last: a mast with it is whole)
                with SR.replacing(to[:-4] + end + ".jpg", "wb") as g:
                    mast_sheet(v, s, pair).save(g, format="JPEG", quality=90)
            continue
        missing.append(s["m"])
    log(f"{len(masts) - len(missing)} masts drawn; without a tile: {sorted(missing) or 'none'}")
    return missing


def holds_checked(path, held, log=print):
    """A reader's file of masts held to the rules: its batch's masts, each once, and the brief's words."""
    doc, bad = SR.load(path), 0
    named, due = [r.get("m") for r in doc["masts"]], held["batches"].get(doc.get("batch"), [])
    if sorted(named, key=str) != sorted(due, key=str):
        log(f"without a record: {sorted(set(due) - set(named))}; twice or of another batch: {[m for m, k in Counter(named).items() if k > 1 or m not in due]}")
        bad += 1
    for r in doc["masts"]:
        if r.get("hold") not in MAST_HOLDS or r.get("sure") not in SR.SURE or r.get("hold") in ("none", "?") and not r.get("note"):
            log(f"{r.get('m')}: hold is one of {MAST_HOLDS}, sure one of {SR.SURE}; `none` and `?` have a note")
            bad += 1
    log(f"{len(named)} masts, {bad} with something wrong")
    return bad


def holds_read(out=OUT):
    """{reader: {mast's number: record}} of holds/read/."""
    got = defaultdict(dict)
    for f in sorted(glob.glob(os.path.join(out, "holds", "read", "*-*.json"))):
        got[os.path.basename(f).split("-")[0]].update({r["m"]: r for r in SR.load(f)["masts"]})
    return dict(got)


def held_again(supports, out=OUT, log=print):
    """Puts what the masts were read again to hold into the supports by place: `hold` the word that counts, `first` the one of the picture's reader, `held`
    how sure, `said` every reader's word in turn, the first one's too, where they are not all the same. One reader again: that word counts. More: the word
    most of them all said, the first one too (`held` the surest of its readers again); no such word: `?`."""
    path, n = os.path.join(out, "holds", "plan.json"), Counter()
    if not os.path.exists(path):
        return n
    said = defaultdict(list)
    for _, r in sorted(holds_read(out).items()):
        for m, q in r.items():
            said[m].append(q)
    for s in SR.load(path)["masts"]:
        near = [q for q in supports if q["k"] == "mast" and math.dist(q["at"], s["at"]) <= 0.1]
        if s["m"] in said and near:
            q, again = near[0], said[s["m"]]
            words = [q["hold"], *(r["hold"] for r in again)]
            (word, most), *rest = Counter(words).most_common()
            if len(again) == 1:
                word = again[0]["hold"]
            elif rest and rest[0][1] == most:
                word = "?"
            n[q["hold"], word] += 1
            q.update(first=q["hold"], hold=word, held=min((r["sure"] for r in again if r["hold"] == word), key=SR.SURE.index, default="low"))
            if len(set(words)) > 1:
                q["said"] = words
    log("read again, first and now: " + ", ".join(f"{a} {b} {k}" for (a, b), k in n.most_common()))
    return n


def holds_pack(path, plan, out=OUT, log=print):
    """The masts' answers in one file, for `unpack` beside the reading they belong to: holds/ (its plan, every reader's file, and notes.json, the
    reading's own notes: runs, calibration), and the supports by place as they now stand."""
    doc = {"format": 1, "read": {os.path.relpath(f, out).replace(os.sep, "/"): SR.load(f) for f in sorted(glob.glob(os.path.join(out, "holds", "read", "*.json")))},
           "files": {f"holds/{k}": SR.load(os.path.join(out, "holds", k)) for k in ("plan.json", "notes.json") if os.path.exists(os.path.join(out, "holds", k))},
           "supports": by_place(plan, out, log)["supports"]}
    size = SR.squeezed(path, doc)
    log(f"{path}: {len(doc['read'])} readers' files, {sum('first' in s for s in doc['supports'])} masts read again of {len(doc['supports'])} supports, {size} bytes")
    return doc


def known_shelters():
    """OSM's shelters drawn as areas: [polygon] of the city frame."""
    import geo
    import osm_local
    frame, out = geo.Frame(), []
    for w in osm_local.ways(lambda t: t.get("amenity") == "shelter" or t.get("building") == "roof" and t.get("shelter_type") == "public_transport", bbox=osm_local.BOX):
        g = np.array([(p["lat"], p["lon"]) for p in w["geometry"]])
        if len(g) > 3:
            out.append(shapely.Polygon(np.stack(frame.xy(g[:, 0], g[:, 1]), axis=1)))
    return out


OSM_STOP = 15.0         # m from the timetable's point within which a stop node of OSM's without the timetable's number is that stop's
OSM_LANE = 7.0          # m from a picture's middle line within which a road of OSM's with a bus lane's tag is that street's


def osm_stops():
    """What local OSM says of bus stops without having been shown to a reader: ({the timetable's stop number: shelter yes / no}, [(x, y, yes / no)] of
    the nodes with no such number, the roads with a bus lane's tag as one shape)."""
    import geo
    import osm_local
    frame, by, loose, roads = geo.Frame(), {}, [], []
    for n in osm_local.nodes(lambda t: (t.get("highway") == "bus_stop" or t.get("public_transport") == "platform") and t.get("shelter") in ("yes", "no")):
        if n["tags"].get("ref:PID"):
            by[n["tags"]["ref:PID"]] = n["tags"]["shelter"]
        else:
            x, y = frame.xy(n["lat"], n["lon"])
            loose.append((float(x), float(y), n["tags"]["shelter"]))
    lane = ("busway", "bus:lanes", "psv:lanes", "lanes:bus", "lanes:psv")
    for w in osm_local.ways(lambda t: t.get("highway") and any(k.startswith(lane) and v not in ("no", "none") for k, v in t.items()), bbox=osm_local.BOX):
        g = np.array([(q["lat"], q["lon"]) for q in w["geometry"]])
        if len(g) > 1:
            roads.append(shapely.LineString(np.stack(frame.xy(g[:, 0], g[:, 1]), axis=1)))
    return by, loose, shapely.union_all(roads) if roads else shapely.LineString()


def judge_bus(plan, read, known, n, only=None):
    """A bus stop's records against local OSM: its stop node's shelter tag, and whether a road with a bus lane's tag runs along the picture."""
    by, loose, lanes = known
    for p in plan["pictures"]:
        r = read.get(p["n"])
        if r is None or r["q"] == "unreadable" or r["stand"] == "?" or only is not None and p["n"] not in only:
            continue
        said = by.get(p["stop"])
        if said is None:
            near = sorted((math.dist(p["point"], q[:2]), q[2]) for q in loose if abs(q[0] - p["point"][0]) <= OSM_STOP and abs(q[1] - p["point"][1]) <= OSM_STOP)
            said = near[0][1] if near and near[0][0] <= OSM_STOP else None
        if said is not None:
            n[f"OSM's stop has shelter={said}", "a shelter read" if r["shelters"] else "none read"] += 1
        v = view_of(p)
        axis = shapely.LineString([v.place(0, 0), v.place(v.wide, 0)])
        n["OSM has a bus lane along the picture" if axis.distance(lanes) <= OSM_LANE and axis.buffer(OSM_LANE).intersection(lanes).length >= 20 else "OSM has none",
          "a bus lane read" if "yes" in r["buslane"] or r["stand"] == "buslane" else "none read" if "no" in r["buslane"] else "not told"] += 1


def judge(plan, out=OUT, only=None, names=None, log=print):
    """The readers held to what they were not shown: DPP's trolleybus poles in the technical map, the timetable's stop points, OSM's shelters."""
    wire = any(p["set"] == "wire" for p in plan["pictures"])
    poles, n, off = dpp_poles() if wire else [], Counter(), defaultdict(list)
    stops = {} if all("point" in p for p in plan["pictures"] if p["set"] == "stop") else timetable()[1]
    tree = shapely.STRtree([shapely.Point(p[:2]) for p in poles])
    roofs = known_shelters()
    roof = shapely.STRtree(roofs)
    known = osm_stops() if plan.get("bus") else None
    for name, read in SR.everyone(out).items():
        if names and name not in names:
            continue
        if known:
            judge_bus(plan, read, known, n, only)
        for p in plan["pictures"]:
            r = read.get(p["n"])
            if r is None or only is not None and p["n"] not in only or r.get("q") == "unreadable" or p["set"] == "loop":
                continue
            if p["set"] == "strip":
                for x in r["rows"].values():
                    if x["q"] != "unreadable":
                        what = "a wire read" if x["wire"] else "a mast alone read" if x["masts"] else "nothing read"
                        n["rows of streets with a wire" if p.get("control") else "rows of streets thought to have none", what] += 1
                continue
            v = view_of(p)
            if p["set"] == "wire":
                box = shapely.Point(v.x, v.y).buffer(40)
                pts = [poles[i] for i in tree.query(box).tolist() if v.holds(*poles[i][:2], 1.0)]
                mine = [(v.place(*q), s) for s in SR.stands(r) for q in SR.feet(s)]
                hit = SR.pairs([q[:2] for q in pts], [m[0] for m in mine], AT_POLE)
                n["DPP's trolleybus poles, read"] += len(hit)
                n["DPP's trolleybus poles, not read"] += len(pts) - len(hit)
                off["DPP's poles"] += [m for _, _, m in hit]
                have = {j for _, j, _ in hit}
                for j, (q, s) in enumerate(mine):
                    if v.holds(*q, 1.0):
                        n[f"{s['k']} {s['sure']}", "on a pole of DPP's" if j in have else "on none"] += 1
            else:
                x, y = v.uv(*(p.get("point") or stops[p["stop"]]["xy"]))
                if r["sign"]:
                    m = math.dist((x, y), r["sign"][:2])
                    off["the sign from the timetable's point"].append(m)
                    n["sign " + r["sign"][2], "within 2 m of the timetable's point" if m <= 2 else "within 5 m" if m <= 5 else "farther"] += 1
                else:
                    n["no sign seen"] += 1
                near = [roofs[i] for i in roof.query(shapely.Point(v.x, v.y).buffer(30)).tolist() if v.holds(*shapely.get_coordinates(roofs[i].centroid)[0], 1.0)]
                mids = [v.uv(*shapely.get_coordinates(g.centroid)[0]) for g in near]
                hit = SR.pairs([[(s[0] + s[2]) / 2, (s[1] + s[3]) / 2] for s in r["shelters"]], mids, 3.0)
                n["OSM's shelters, read"] += len(hit)
                n["OSM's shelters, not read"] += len(near) - len(hit)
                n["shelters read that OSM has not as an area"] += len(r["shelters"]) - len(hit)
                for i, j, m in hit:
                    c = shapely.get_coordinates(near[j].minimum_rotated_rectangle)
                    off["a shelter's length against OSM's"].append(abs(max(math.dist(c[0], c[1]), math.dist(c[1], c[2])) - (r["shelters"][i][2] - r["shelters"][i][0])))
    if wire:
        against_osm(plan, out, log)
    tally({k if isinstance(k, str) else ": ".join(k): v for k, v in sorted(n.items(), key=str)}, log)
    tally({f"{k}, m off (median, 90 %)": SR.shares(v) for k, v in off.items() if v}, log)
    return n, off


# ---------------------------------------------------------------------------------------------------------------------
# the readings by place

def located(v, q):
    return [round(x, 2) for x in v.place(*q[:2])]


def box(v, s):
    """A box of a picture as the ends of its middle line and its width."""
    m = (s[1] + s[3]) / 2
    return [*located(v, (s[0], m)), *located(v, (s[2], m)), round(s[3] - s[1], 1), s[4]]


def by_place(plan, out=OUT, log=print):
    """Every reading in the city's frame. A picture's first reader is the first letter's; a support has who else has it, and the ids of the points it stands
    on: `dpp` a trolleybus pole of DPP's, `tram` a support of the tram's sources, `archive` another pole or lamp post of the city's archive."""
    readers, doc = SR.everyone(out), {"supports": [], "wire": [], "ends": [], "loose": [], "nodes": [], "strips": [], "stops": [], "loops": []}
    wire = any(p["set"] == "wire" for p in plan["pictures"])
    poles, rows, n, known = dpp_poles() if wire else [], [], Counter(), surveyed() if wire else None
    instead = {p["again"] for p in plan["pictures"] if "again" in p and any(p["n"] in r for r in readers.values())}
    for p in plan["pictures"]:
        records = [(k, r[p["n"]]) for k, r in readers.items() if p["n"] in r]
        if not records:
            n[p["set"], "not read"] += 1
            continue
        over = [x for x in records if x[0] == BUS_OVER] if p.get("bus") and len(records) > 1 else []     # (a picture looked at again for works)
        records = [x for x in records if x not in over]
        r, v, lines = (over or records)[0][1], view_of(p), {"lines": p["lines"], "picture": p["n"]}
        n[p["set"], "read"] += 1
        if p["set"] == "wire":
            for s, who, of, _ in SR.settled(records):
                row = {"at": located(v, s["at"]), "k": s["k"], "hold": s["hold"], "by": s["by"], "sure": s["sure"], "with": s.get("with", []), "read": [len(who), of],
                       "pictures": [p["n"]], "lines": p["lines"], "edge": min(s["at"][0], WIDE - s["at"][0], HIGH / 2 - abs(s["at"][1]))}
                if s["k"] == "gate":
                    row["to"] = located(v, s["to"])
                if s.get("note"):
                    row["note"] = s["note"]
                rows.append(row)
            doc["wire"] += [{**lines, "from": located(v, (q[0], 0)), "to": located(v, (q[1], 0)), "over": q[2]} for q in r.get("wire", ())]
            doc["ends"] += [{**lines, "at": located(v, q), "what": q[2], "sure": q[3]} for q in r.get("ends", ())]
            doc["loose"] += [{**lines, "ends": [*located(v, q[:2]), *located(v, q[2:])]} for q in r.get("loose", ())]
            doc["nodes"] += [{**lines, "at": located(v, q), "sure": q[2]} for q in r.get("nodes", ())]
        elif p["set"] == "strip" and p.get("control"):
            continue
        elif p["set"] == "strip":
            for k, w in zip("abc", v):
                x = r["rows"][k]
                doc["strips"].append({**lines, "from": located(w, (0, 0)), "to": located(w, (ROW, 0)), "q": x["q"], "wire": [[*located(w, (q[0], 0)), *located(w, (q[1], 0)), q[2]] for q in x["wire"]],
                                      "masts": [[*located(w, q), q[2]] for q in x["masts"]], "note": x.get("note", "")})
        elif p["set"] == "stop" and p["n"] in instead:
            continue
        elif p["set"] == "stop":
            doc["stops"].append({**lines, "stop": p["stop"], "name": p["name"], "code": p["code"], "q": r["q"], "why": r.get("why", ""), "stand": r["stand"], "heading": p["heading"],
                                 "bay": r["bay"] and [*(located(v, (u, r["kerb"][0] if r["kerb"] else -4.0)) for u in r["bay"][:4]), r["bay"][4]],
                                 "kerb": r["kerb"] and [*(located(v, (u, r["kerb"][0])) for u in (0, STOP_WIDE)), r["kerb"][1]],
                                 "paint": r["paint"] and [*(located(v, (u, r["kerb"][0] if r["kerb"] else -4.0)) for u in r["paint"][:2]), r["paint"][2]],
                                 "shelters": [box(v, s) for s in r["shelters"]], "sign": r["sign"] and [*located(v, r["sign"]), r["sign"][2]],
                                 "buslane": r["buslane"], "note": r.get("note", ""),
                                 **({"wire": r["wire"]} if "wire" in r else {}), **{k: r[k] for k in ("by", "changed") if k in r},
                                 **{k: p[k] for k in ("point", "tram", "passing", "again") if k in p}, **second(records),
                                 **({"reader": (over or records)[0][0], "model": BUS_READERS.get((over or records)[0][0], "?")} if p.get("bus") else {}),
                                 **({"first": records[0][0]} if over else {})})
        else:
            doc["loops"].append({**lines, "name": p["name"], "q": r["q"], "why": r.get("why", ""), "form": r["form"], "wire": r["wire"], "way": [located(v, q) for q in r["way"]],
                                 **{k: r[k] and located(v, r[k]) for k in ("in", "out")}, "masts": [[*located(v, q), q[2]] for q in r.get("masts", ())],
                                 **{k: [[*located(v, s[:2]), *located(v, s[2:4]), *s[4:]] for s in r[k]] for k in ("stands", "platforms", "shelters")}, "note": r.get("note", "")})
    # (a stop point at another's place, not read itself, has the other's reading under its own name)
    have = {r.get("again", r["picture"]): r for r in doc["stops"]}
    for p in plan["pictures"]:
        if p.get("same") in have and p["n"] not in have and "again" not in p:
            doc["stops"].append({**{k: v for k, v in have[p["same"]].items() if k not in ("tram", "passing")}, "lines": p["lines"], "stop": p["stop"], "code": p["code"], "name": p["name"],
                                 "same": p["same"], **{k: p[k] for k in ("tram", "passing") if k in p}})
            n[p["set"], "not read"] -= 1
            n[p["set"], "read at another's place"] += 1
    rows.sort(key=lambda q: (SR.SURE.index(q["sure"]), -q["edge"]))
    kept = SR.together(rows)
    for q in kept:
        del q["edge"]
        near = [(math.dist(q["at"], b[:2]), b[2]) for b in poles if math.dist(q["at"], b[:2]) <= AT_POLE]
        if near:
            q["dpp"] = min(near)[1]
        for which, name in (("sup", "tram"), ("other", "archive")):
            on = [m for m in known.near(which, *q["at"], AT_POLE) if m[1][3] != "wall"]
            if on:
                q[name] = on[0][1][2]
    doc["supports"] = sorted(kept, key=lambda q: (q["pictures"][0], q["at"]))
    if wire:
        held_again(doc["supports"], out, log)
    log(json.dumps({" ".join(k): v for k, v in sorted(n.items())}))
    log(f"{len(rows)} supports read, {len(kept)} by place")
    return doc


def second(records):
    """What a stop's second reader has against its first, where there is one: {"read": the letters of all who read it, "agree": {field: whether, or
    m apart}} of the first two."""
    if len(records) < 2:
        return {}
    a, b, who = records[0][1], records[1][1], "".join(k for k, _ in records)
    if "unreadable" in (a["q"], b["q"]):
        return {"read": who, "agree": {"readable": a["q"] == b["q"]}}
    got = {"stand": a["stand"] == b["stand"], "shelters": len(a["shelters"]) == len(b["shelters"]), "buslane": a["buslane"] == b["buslane"]}
    if len(a["shelters"]) == len(b["shelters"]) and a["shelters"]:
        got["shelter m"] = round(max(abs((x[2] - x[0]) - (y[2] - y[0])) for x, y in zip(sorted(a["shelters"]), sorted(b["shelters"]))), 1)
    got["sign"] = round(math.dist(a["sign"][:2], b["sign"][:2]), 1) if a["sign"] and b["sign"] else bool(a["sign"]) == bool(b["sign"])
    return {"read": who, "agree": got}


def readings(plan, out=OUT, log=print):
    return {"format": 1, "flights": SR.FLOWN_BY["leafoff"].isoformat() + ", " + SR.FLOWN_BY["summer"].isoformat(), **by_place(plan, out, log)}


PACKED = ("plan.json", "draws.json", "sun.json", "sun-august.json", "tram-read.json", "again.json", "batches.json", "journal.json")


def gather(plan, out=OUT, raw=RAW, log=print):
    """Every reading by place, and every reader's file with the plan, the draws and the junctions' own, into raw/trolleybus-reading/."""
    doc = readings(plan, out, log)
    a = SR.squeezed(os.path.join(raw, "readings.json.gz"), doc)
    pack = {"read": {}, "files": {k: SR.load(os.path.join(out, k)) for k in PACKED if os.path.exists(os.path.join(out, k))}, "readings": doc}
    # (calibration/: the first round's stops and loops, read by other frames and words than the ones that count; the bus stops' rounds each in a folder)
    for path in sorted(glob.glob(os.path.join(out, "read", "*.json")) + glob.glob(os.path.join(out, "calibration", "read", "*.json")) + glob.glob(os.path.join(out, "calibration", "*", "read", "*.json"))
                       + glob.glob(os.path.join(out, "holds", "read", "*.json")) + glob.glob(os.path.join(out, "holds", "plan.json")) + glob.glob(os.path.join(out, "junctions", "read", "*.json"))
                       + glob.glob(os.path.join(out, "junctions", "[0-9]*.json")) + glob.glob(os.path.join(out, "junctions", "plan.json")) + glob.glob(os.path.join(out, "junctions", "draws.json"))):
        pack["read"][os.path.relpath(path, out).replace(os.sep, "/")] = SR.load(path)
    if glob.glob(os.path.join(out, "junctions", "read", "*.json")):      # (tools/junction_reading.py's own form, first reader before second)
        import junction_reading as jr
        pack["junctions"] = jr.gather(["S", "T"], os.path.join(out, "junctions"), os.path.join(raw, "junctions.json.gz"), log, tracks=jr.network())
    b = SR.squeezed(os.path.join(raw, "readers.json.gz"), pack)
    log(f"{os.path.relpath(raw, ROOT)}: readings.json.gz {a / 1000:.0f} kB, readers.json.gz {b / 1000:.0f} kB")
    return doc


def same(path, log=print):
    """Whether a pack unpacked into an empty folder gives the readings by place it holds: the proof that a pack is whole."""
    import tempfile
    doc = SR.load(path)
    with tempfile.TemporaryDirectory() as tmp:
        unpack(path, tmp, log=lambda *_: None)
        got = readings(SR.load(os.path.join(tmp, "plan.json")), tmp, log=lambda *_: None)
    differ = sorted(k for k in set(got) | set(doc["readings"]) if json.dumps(got.get(k), sort_keys=True) != json.dumps(doc["readings"].get(k), sort_keys=True))
    log(f"{path}: {len(doc['read'])} readers' files unpacked give " + ("the same readings by place" if not differ else f"other readings in {differ}")
        + f" ({', '.join(f'{k} {len(v)}' for k, v in got.items() if isinstance(v, list) and v)})")
    return not differ


BLIND = {"wire": 4, "strip": 4, "stop": 15, "loop": 4}   # pictures of a check's sample: of the wire so many a line
BLIND_BUS = 100         # ... and of the bus routes' stops
BLIND_JUNCTIONS = 8


def sample(plan, held, junctions, seed):
    """What an independent reader reads again before any use: {set: [numbers]}, by a seed of the check's own. `held`: the draws of the calibration
    and the second reader, left out; so are the pictures added later and the control strips. The wire's are drawn line by line. Of the bus routes'
    stops it is the picture whose record counts, so a stop's second picture where it has one, and no stop point that takes another's record."""
    rnd, out = random.Random(seed), {}
    for which, k in BLIND.items():
        if which not in held:
            continue
        k = BLIND_BUS if plan.get("bus") else k
        # (nearly every loop was in the calibration, and all were read again after it by other words: only the second reader's are left out)
        done = {n for name, v in held[which].items() for n in v if which != "loop" or name == "second"}
        left = [p for p in plan["pictures"] if p["set"] == which and p["n"] not in done and not p.get("added") and not (plan.get("bus") and "same" in p)]
        if which == "wire":
            out[which] = sorted(n for line in sorted({p["lines"][0] for p in left}, key=int) for n in rnd.sample([p["n"] for p in left if p["lines"][0] == line], k))
        else:
            out[which] = sorted(rnd.sample([p["n"] for p in left], min(k, len(left))))
    if plan.get("bus"):     # (the picture whose record counts: a stop's second one where it has one; a stop point at another's place has no record of its own)
        counts = {p["again"]: p["n"] for p in plan["pictures"] if "again" in p}
        out["stop"] = sorted(counts.get(n, n) for n in out["stop"])
    if junctions:
        out["junctions"] = sorted(rnd.sample(junctions, min(BLIND_JUNCTIONS, len(junctions))))
    return out


def unpack(path, out=OUT, log=print, blind=False):
    """A pack's files back into `out`. blind: without anything a reader wrote, for a check that must not see it."""
    doc = SR.load(path)
    if blind:
        doc = {**doc, "read": {k: v for k, v in doc["read"].items() if "/read/" not in "/" + k}}
    for name, got in {**doc["read"], **doc["files"]}.items():
        to = os.path.normpath(os.path.join(out, name))
        if not to.startswith(os.path.normpath(out) + os.sep):
            raise SystemExit(f"trolleybus_reading: {name} would lie outside {out}")
        SR.save(to, got)
    log(f"{len(doc['read'])} readers' files into {out}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("plan", "junctions", "tiles", "fetch", "sun", "pictures", "draws", "judge", "gather", "bus", "batches", "progress", "again", "changed", "holds"):
        ap.add_argument(f"--{name}", action="store_true")
    ap.add_argument("--step", type=int, help="--tiles: so many pictures at a time, both flights of them before the next")
    ap.add_argument("--await", dest="wait", type=int, metavar="N", help="--bus: draw as tiles come, until N batches are ready to read")
    ap.add_argument("--ran", nargs=3, metavar=("BATCH", "READER", "TOKENS"), help="--bus: a reader's run into the journal")
    ap.add_argument("--same", metavar="FILE", help="a pack unpacked gives the same readings by place")
    ap.add_argument("--raw", help="--gather: where to (default raw/trolleybus-reading, raw/bus-stop-reading with --bus)")
    ap.add_argument("--other", nargs="*", default=[], help="--junctions: plans whose junctions are read already")
    ap.add_argument("--only", help="these pictures: 12,20-31")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--agree", nargs=2, metavar=("A", "B"), help="two readers, or two groups of them as AC BD: the first letter that has a picture counts")
    ap.add_argument("--differ", nargs=2, metavar=("A", "B"), help="as --agree: each difference, a line of JSON")
    ap.add_argument("--blind-pack", nargs=3, metavar=("FILE", "A", "B"), help="an independent check's answers B, held to A, with its blind.json")
    ap.add_argument("--holds-check", metavar="FILE", help="a reader's file of --holds held to the rules")
    ap.add_argument("--holds-pack", metavar="FILE", help="the masts' answers and the supports with them in, one file")
    ap.add_argument("--readers", help="--judge: these letters alone")
    ap.add_argument("--unpack", metavar="FILE")
    ap.add_argument("--blind", action="store_true", help="--unpack: the plan and the draws alone, nothing a reader wrote")
    ap.add_argument("--sample", type=int, metavar="SEED", help="the pictures and junctions an independent check reads again")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    a.out, a.raw = a.out or (BUS_OUT if a.bus else OUT), a.raw or (BUS_RAW if a.bus else RAW)
    if a.same:
        return 0 if same(a.same) else 1
    os.makedirs(a.out, exist_ok=True)
    path, only = os.path.join(a.out, "plan.json"), SR.ranged(a.only) if a.only else None
    if a.unpack:
        unpack(a.unpack, a.out, blind=a.blind)
    if a.plan:
        SR.save(path, bus_planned() if a.bus else planned(ROOT, a.out))
    if a.junctions:
        SR.save(os.path.join(a.out, "junctions", "plan.json"), junctions(ROOT, a.out, a.other))
    plan = SR.load(path) if os.path.exists(path) else None
    if a.tiles and not tiles([p for p in plan["pictures"] if only is None or p["n"] in only], a.fetch, step=a.step,
                             said=(lambda **kw: journal(a.out, what="tiles", **kw)) if a.fetch and a.bus else None):
        return 1
    if a.sun:
        import lane_marks
        # (the bus routes' stops lie all over the city: the tram's poles of DPP's serve as well, wherever a tile under one is here)
        poles = dpp_poles() + (SR.known_poles(ROOT) if a.bus else [])
        for f, far in (("leafoff", 6.0), ("summer", 4.0)):
            got, to = SR.sun(lane_marks.Photo(f, fetch=False, log=lambda *_: None), poles, far=far), os.path.join(a.out, SR.SUN_FILE[f])
            if a.bus and os.path.exists(to):      # (tiles come by and by: a pole measured before stays, also one of #1543's own file put there)
                have = {(q[0], q[1]) for q in got}
                got += [q for q in SR.load(to)["poles"] if (q[0], q[1]) not in have]
            SR.save(to, {"flight": f, "poles": sorted(got)})
    if a.draws:
        SR.save(os.path.join(a.out, "draws.json"), draws(plan))
    if a.batches:
        SR.save(os.path.join(a.out, "batches.json"), batches(plan, SR.load(os.path.join(a.out, "draws.json"))))
    if a.again:
        why = again(plan, a.out)
        SR.save(os.path.join(a.out, "again.json"), why)
        plan, more = with_again(plan, why)
        SR.save(path, plan)
        SR.save(os.path.join(a.out, "batches.json"), {**{k: v for k, v in SR.load(os.path.join(a.out, "batches.json")).items() if k[0] != "R"}, **more})
    if a.changed:
        path = os.path.join(a.out, "batches.json")
        SR.save(path, {**{k: v for k, v in SR.load(path).items() if k[0] != "V"}, **changed_again(plan, a.out)})
    if a.ran:
        journal(a.out, what="run", batch=a.ran[0], reader=a.ran[1], tokens=int(a.ran[2]), model=BUS_READERS.get(a.ran[1], "?"))
    if a.wait is not None:
        awaited(plan, a.out, a.wait)
    if a.progress:
        progress(plan, a.out)
    if a.pictures and pictures(plan, only, a.out):
        return 1
    if a.check:
        path = os.path.join(a.out, "batches.json")
        batch = SR.load(path).get(os.path.basename(a.check)[2:-5], {}).get("pictures") if os.path.exists(path) else None
        return 1 if checked(a.check, plan, batch=batch) else 0
    if a.agree:
        agree(*({n: r for letter in reversed(x) for n, r in SR.reader(letter, a.out).items()} for x in a.agree), plan, only)
    if a.differ:
        for row in differing(*({n: r for letter in reversed(x) for n, r in SR.reader(letter, a.out).items()} for x in a.differ), plan, only):
            print(json.dumps(row, ensure_ascii=False))
    if a.blind_pack:
        blind_pack(*a.blind_pack, plan, a.out)
    if a.holds:
        held = holds_planned(plan, a.out)
        SR.save(os.path.join(a.out, "holds", "plan.json"), held)
        by = {p["n"]: p for p in plan["pictures"]}      # (a mast's frame reaches a few m past its picture's)
        if a.fetch and not tiles([{"n": s["m"], "set": "mast", "late": by[s["n"]]["late"], "view": hold_view(s, by[s["n"]])} for s in held["masts"]], True):
            return 1
        if hold_pictures(plan, held["masts"], a.out):
            return 1
    if a.holds_check:
        return 1 if holds_checked(a.holds_check, SR.load(os.path.join(a.out, "holds", "plan.json"))) else 0
    if a.holds_pack:
        holds_pack(a.holds_pack, plan, a.out)
    if a.judge:
        judge(plan, a.out, only, a.readers)
    if a.gather:
        gather(plan, a.out, a.raw)
    if a.sample is not None:
        path = os.path.join(a.out, "junctions", "plan.json")
        second = SR.load(os.path.join(a.out, "junctions", "draws.json")) if os.path.exists(os.path.join(a.out, "junctions", "draws.json")) else {}
        done = {n for v in second.values() for n in v}
        left = [j["n"] for j in SR.load(path)["junctions"] if j["n"] not in done] if os.path.exists(path) else []
        print(json.dumps(sample(plan, SR.load(os.path.join(a.out, "draws.json")), left, a.sample)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
