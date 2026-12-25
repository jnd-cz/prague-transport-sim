# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prague's trolleybus routes read from the orthophoto (#1543): what holds the trolley wire and where there is none, the
stops, the loops and terminals, and the set of the routes' junctions no other reading has. Records only: no build reads them.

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

What a reader is told: docs/research/trolleybus-reading.md. What was found: docs/research/trolleybus-reading-2026-12.md.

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
"""
import argparse
import csv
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

FORMS = ("loop", "stands", "street", "roundabout", "block", "yard", "?")
STANDS = ("lane", "bay", "island", "buslane", "road", "?")
BUSLANE = ("yes", "no", "?")
YES = ("yes", "part", "no", "?")
ENDS = ("start", "end", "gap", "branch")
WIRES = ("both", "along", "against", "none", "?")


# ---------------------------------------------------------------------------------------------------------------------
# the routes

def timetable(path=GTFS):
    """({shape: {"line", "trips", "xy"}}, {stop point: {"name", "code", "lines", "xy", "shapes"}}) of the trolleybus lines."""
    import geo
    frame = geo.Frame()
    with zipfile.ZipFile(path) as z:
        def rows(name):
            return csv.DictReader(io.TextIOWrapper(z.open(name), "utf-8-sig"))
        line = {r["route_id"]: r["route_short_name"] for r in rows("routes.txt") if r["route_type"] == "11"}
        trip = {r["trip_id"]: r for r in rows("trips.txt") if r["route_id"] in line}
        n, of, pts = Counter(t["shape_id"] for t in trip.values()), {t["shape_id"]: line[t["route_id"]] for t in trip.values()}, defaultdict(list)
        for r in rows("shapes.txt"):
            if r["shape_id"] in of:
                pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lat"]), float(r["shape_pt_lon"])))
        calls, ends = defaultdict(set), defaultdict(list)
        for r in rows("stop_times.txt"):
            t = trip.get(r["trip_id"])
            if t:
                calls[r["stop_id"]].add(t["shape_id"])
                ends[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"]))
        last = {q for v in ends.values() for q in (min(v)[1], max(v)[1])}
        stops = {r["stop_id"]: r for r in rows("stops.txt") if r["stop_id"] in calls}
    shapes = {}
    for k in sorted(pts):
        p = np.array(sorted(pts[k]))
        shapes[k] = {"line": of[k], "trips": n[k], "xy": np.stack(frame.xy(p[:, 1], p[:, 2]), axis=1)}
    out = {}
    for k in sorted(stops, key=lambda k: (stops[k]["stop_name"], k)):
        r = stops[k]
        x, y = frame.xy(np.array([float(r["stop_lat"])]), np.array([float(r["stop_lon"])]))
        out[k] = {"name": r["stop_name"], "code": r["platform_code"], "xy": [float(x[0]), float(y[0])], "shapes": sorted(calls[k]),
                  "lines": sorted({of[s] for s in calls[k]}, key=int), "end": k in last}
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
    rnd = random.Random(SEED)
    for k, s in stops.items():
        shape = max(s["shapes"], key=lambda q: shapes[q]["trips"])
        line = shapely.LineString(shapes[shape]["xy"])
        ms = np.arange(0.0, line.length, 1.0)
        p = shapely.get_coordinates(line.interpolate(ms))
        m = float(ms[int(np.argmin(np.hypot(*(p - s["xy"]).T)))])
        # (at a terminus the shape ends at the stop: the frame's heading is that of its last metres)
        at, h = aimed(line, min(max(m, 12.0), line.length - 12.0), 12.0, shift=rnd.uniform(-STOP_ASIDE, STOP_ASIDE) - STOP_BACK)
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


# ---------------------------------------------------------------------------------------------------------------------
# the photo's tiles and the pictures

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


def tiles(pictures, fetch=False, log=print):
    """What the pictures need of each flight; fetch: asked for one by one until all are here or one is not given."""
    import lane_marks
    for flight in ("leafoff", "summer"):
        photo = lane_marks.Photo(flight, fetch=False, log=log)
        need = tiles_of([p for p in pictures if flight in flights_of(p)])
        lack, size = [q for q in need if not photo.has(*q)], 0
        log(f"{flight}: {len(need)} tiles, {len(lack)} to ask for", flush=True)
        for i, q in enumerate(lack if fetch else ()):
            try:
                given = photo.download(*q)
            except lane_marks.Refused as err:
                log(f"refused: {err}")
                given = False
            if not given:
                log(f"stopped at tile {q}: {len(lack) - i} still lacking")
                return False
            size += os.path.getsize(photo.path(*q))
            if (i + 1) % 100 == 0 or i + 1 == len(lack):
                log(f"{flight}: {i + 1} of {len(lack)}, {size / 1e6:.0f} MB", flush=True)
    return True


WORDS = {"leafoff": "APRIL 2026", "summer": "AUGUST 2026"}


def frame(v, photo, shadows, title, lift=False):
    """A photo in its rulers with a mast's shadow beside it (None without a tile): (image, share in shade)."""
    a = v.photo(photo)
    if a is None:
        return None, 0.0
    shaded = float((a.mean(axis=2) < SR.SHADE).mean())
    b = SR.RR.lifted(a) if lift else SR.stretched(a)
    return SR.sheet(v, b, title, shadows.way(v.x, v.y), SR.FLOWN_BY[photo.flight])[0], shaded


def stacked(images):
    from PIL import Image
    im = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), (20, 20, 20))
    y = 0
    for i in images:
        im.paste(i, (0, y))
        y += i.height
    return im


def drawn(p, photos, shadows):
    """{the end of a file's name: image} of a planned picture; None without a tile."""
    first, *rest = flights_of(p)
    say, out = f"{p['n']:04d}   ", {}
    if p["set"] == "strip":
        got = [frame(v, photos[first], shadows[first], f"{say}ROW {'abc'[i]}   {WORDS[first]}; u along the row, v up; metres")[0] for i, v in enumerate(view_of(p))]
        return None if any(g is None for g in got) else {"": stacked(got)}
    v = view_of(p)
    way = "north up; u to the east, v to the north" if p["set"] == "loop" else "the bus drives to the right; u along, v up" if p["set"] == "stop" else "the way runs to the right; u along it, v up"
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
    shadows = {f: SR.Shadows(SR.load(os.path.join(out, SR.SUN_FILE[f]))["poles"]) for f in photos}
    n, missing = 0, []
    for p in plan["pictures"]:
        base = os.path.join(out, f"{p['n']:04d}")
        if only is not None and p["n"] not in only or os.path.exists(base + ".jpg"):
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
        rnd = random.Random(SEED + i)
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


def stop_problems(r):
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
    if r.get("wire") not in YES:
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
    return {"wire": wire_problems, "stop": stop_problems, "loop": loop_problems}[p["set"]](r)


def checked(path, plan, log=print):
    by, bad = {p["n"]: p for p in plan["pictures"]}, 0
    doc = SR.load(path)
    named = [r["n"] for r in doc["pictures"]]
    if len(set(named)) != len(named):
        log(f"a picture twice: {[n for n, k in Counter(named).items() if k > 1]}")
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
    if a["bay"] and b["bay"]:
        off["a bay's four places along"] += [abs(x - y) for x, y in zip(a["bay"][:4], b["bay"][:4])]
    if a["kerb"] and b["kerb"]:
        off["the kerb's place across"].append(abs(a["kerb"][0] - b["kerb"][0]))
    n["stop paint seen or not", bool(a["paint"]) == bool(b["paint"])] += 1
    n["as many shelters", len(a["shelters"]) == len(b["shelters"])] += 1
    for x, y in zip(sorted(a["shelters"]), sorted(b["shelters"])):
        if len(a["shelters"]) == len(b["shelters"]):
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
    if "?" not in (a["wire"], b["wire"]):
        n["a trolley wire over it", a["wire"] == b["wire"]] += 1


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


def judge(plan, out=OUT, only=None, names=None, log=print):
    """The readers held to what they were not shown: DPP's trolleybus poles in the technical map, the timetable's stop points, OSM's shelters."""
    poles, stops, n, off = dpp_poles(), timetable()[1], Counter(), defaultdict(list)
    tree = shapely.STRtree([shapely.Point(p[:2]) for p in poles])
    roofs = known_shelters()
    roof = shapely.STRtree(roofs)
    for name, read in SR.everyone(out).items():
        if names and name not in names:
            continue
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
                x, y = v.uv(*stops[p["stop"]]["xy"])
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
    poles, rows, n, known = dpp_poles(), [], Counter(), surveyed()
    instead = {p["again"] for p in plan["pictures"] if "again" in p and any(p["n"] in r for r in readers.values())}
    for p in plan["pictures"]:
        records = [(k, r[p["n"]]) for k, r in readers.items() if p["n"] in r]
        if not records:
            n[p["set"], "not read"] += 1
            continue
        r, v, lines = records[0][1], view_of(p), {"lines": p["lines"], "picture": p["n"]}
        n[p["set"], "read"] += 1
        if p["set"] == "wire":
            for s, who, of in SR.settled(records)[0]:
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
                                 "buslane": r["buslane"], "wire": r["wire"], "note": r.get("note", "")})
        else:
            doc["loops"].append({**lines, "name": p["name"], "q": r["q"], "why": r.get("why", ""), "form": r["form"], "wire": r["wire"], "way": [located(v, q) for q in r["way"]],
                                 **{k: r[k] and located(v, r[k]) for k in ("in", "out")}, "masts": [[*located(v, q), q[2]] for q in r.get("masts", ())],
                                 **{k: [[*located(v, s[:2]), *located(v, s[2:4]), *s[4:]] for s in r[k]] for k in ("stands", "platforms", "shelters")}, "note": r.get("note", "")})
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
    log(json.dumps({" ".join(k): v for k, v in sorted(n.items())}))
    log(f"{len(rows)} supports read, {len(kept)} by place")
    return doc


PACKED = ("plan.json", "draws.json", "sun.json", "sun-august.json", "tram-read.json", "again.json")


def gather(plan, out=OUT, raw=RAW, log=print):
    """Every reading by place, and every reader's file with the plan, the draws and the junctions' own, into raw/trolleybus-reading/."""
    doc = {"format": 1, "flights": SR.FLOWN_BY["leafoff"].isoformat() + ", " + SR.FLOWN_BY["summer"].isoformat(), **by_place(plan, out, log)}
    a = SR.squeezed(os.path.join(raw, "readings.json.gz"), doc)
    pack = {"read": {}, "files": {k: SR.load(os.path.join(out, k)) for k in PACKED if os.path.exists(os.path.join(out, k))}, "readings": doc}
    # (calibration/: the first round's stops and loops, read by other frames and words than the ones that count)
    for path in sorted(glob.glob(os.path.join(out, "read", "*.json")) + glob.glob(os.path.join(out, "calibration", "read", "*.json")) + glob.glob(os.path.join(out, "junctions", "read", "*.json"))
                       + glob.glob(os.path.join(out, "junctions", "[0-9]*.json")) + glob.glob(os.path.join(out, "junctions", "plan.json")) + glob.glob(os.path.join(out, "junctions", "draws.json"))):
        pack["read"][os.path.relpath(path, out).replace(os.sep, "/")] = SR.load(path)
    if glob.glob(os.path.join(out, "junctions", "read", "*.json")):      # (tools/junction_reading.py's own form, first reader before second)
        import junction_reading as jr
        pack["junctions"] = jr.gather(["S", "T"], os.path.join(out, "junctions"), os.path.join(raw, "junctions.json.gz"), log, tracks=jr.network())
    b = SR.squeezed(os.path.join(raw, "readers.json.gz"), pack)
    log(f"raw/trolleybus-reading: readings.json.gz {a / 1000:.0f} kB, readers.json.gz {b / 1000:.0f} kB")
    return doc


BLIND = {"wire": 4, "strip": 4, "stop": 15, "loop": 4}   # pictures of a check's sample: of the wire so many a line
BLIND_JUNCTIONS = 8


def sample(plan, held, junctions, seed):
    """What an independent reader reads again before any use: {set: [numbers]}, by a seed of the check's own. `held`: the draws of the calibration
    and the second reader, left out; so are the pictures added later and the control strips. The wire's are drawn line by line."""
    rnd, out = random.Random(seed), {}
    for which, k in BLIND.items():
        # (nearly every loop was in the calibration, and all were read again after it by other words: only the second reader's are left out)
        done = {n for name, v in held[which].items() for n in v if which != "loop" or name == "second"}
        left = [p for p in plan["pictures"] if p["set"] == which and p["n"] not in done and not p.get("added")]
        if which == "wire":
            out[which] = sorted(n for line in sorted({p["lines"][0] for p in left}, key=int) for n in rnd.sample([p["n"] for p in left if p["lines"][0] == line], k))
        else:
            out[which] = sorted(rnd.sample([p["n"] for p in left], min(k, len(left))))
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
    for name in ("plan", "junctions", "tiles", "fetch", "sun", "pictures", "draws", "judge", "gather"):
        ap.add_argument(f"--{name}", action="store_true")
    ap.add_argument("--other", nargs="*", default=[], help="--junctions: plans whose junctions are read already")
    ap.add_argument("--only", help="these pictures: 12,20-31")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--agree", nargs=2, metavar=("A", "B"))
    ap.add_argument("--readers", help="--judge: these letters alone")
    ap.add_argument("--unpack", metavar="FILE")
    ap.add_argument("--blind", action="store_true", help="--unpack: the plan and the draws alone, nothing a reader wrote")
    ap.add_argument("--sample", type=int, metavar="SEED", help="the pictures and junctions an independent check reads again")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    path, only = os.path.join(a.out, "plan.json"), SR.ranged(a.only) if a.only else None
    if a.unpack:
        unpack(a.unpack, a.out, blind=a.blind)
    if a.plan:
        SR.save(path, planned(ROOT, a.out))
    if a.junctions:
        SR.save(os.path.join(a.out, "junctions", "plan.json"), junctions(ROOT, a.out, a.other))
    plan = SR.load(path) if os.path.exists(path) else None
    if a.tiles and not tiles([p for p in plan["pictures"] if only is None or p["n"] in only], a.fetch):
        return 1
    if a.sun:
        import lane_marks
        for f, far in (("leafoff", 6.0), ("summer", 4.0)):
            SR.save(os.path.join(a.out, SR.SUN_FILE[f]), {"flight": f, "poles": SR.sun(lane_marks.Photo(f, fetch=False), dpp_poles(), far=far)})
    if a.draws:
        SR.save(os.path.join(a.out, "draws.json"), draws(plan))
    if a.pictures and pictures(plan, only, a.out):
        return 1
    if a.check:
        return 1 if checked(a.check, plan) else 0
    if a.agree:
        agree(*(SR.reader(x, a.out) for x in a.agree), plan, only)
    if a.judge:
        judge(plan, a.out, only, a.readers)
    if a.gather:
        gather(plan, a.out)
    if a.sample is not None:
        path = os.path.join(a.out, "junctions", "plan.json")
        second = SR.load(os.path.join(a.out, "junctions", "draws.json")) if os.path.exists(os.path.join(a.out, "junctions", "draws.json")) else {}
        done = {n for v in second.values() for n in v}
        left = [j["n"] for j in SR.load(path)["junctions"] if j["n"] not in done] if os.path.exists(path) else []
        print(json.dumps(sample(plan, SR.load(os.path.join(a.out, "draws.json")), left, a.sample)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
