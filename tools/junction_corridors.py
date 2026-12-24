# SPDX-License-Identifier: AGPL-3.0-or-later
"""The junctions beyond the tram streets that the city's traffic drives (#1505): the set for tools/junction_reading.py's
pictures and readers, on the main streets and bus streets that cross or feed the tram's.

    python -P -E tools/junction_corridors.py --plan                 # reports/junction-reading-corridors/plan.json and its counts
    python -P -E tools/junction_corridors.py --plan --along 1500    # farther along those streets from a tram junction (m)
    python -P -E tools/junction_corridors.py --tiles 2001-2030      # orthophoto tiles their pictures need, here and to fetch
    python -P -E tools/junction_corridors.py --keep A               # the reader's records so far, by place: raw/junction-reading/corridors*.gz
    python -P -E tools/junction_corridors.py --unpack corridors-readers.json.gz   # another machine's records back into --out
    python -P -E tools/junction_reading.py --out reports/junction-reading-corridors --pictures 2001-2030 --fetch

**The set** (`beyond`): the junctions of the lanes' build that `junction_reading.planned` would take but for their distance: over
NEAR m from a route's track, on the ground, with a path a car drives. Of those the ones with three arms or more that are streets
(no service road's or living street's), that lie on a **corridor**: two arms or more of a main street (MAIN) or BUS_TRIPS bus trips
or more a working day past them. A corridor counts as far as `along` m of its own streets from a junction of the tram's set. The
largest first, numbered from FIRST on, so no number is one of the tram set's.

**Works**: a photo shows the paint of its day. A reader names the arms read during road works (`works`), and `junction_reading.under_works`
finds them in the words of the records from before that field. works.json beside the plan ({"3073": {"A": "temporary"}}, by hand from the
readers' notes, a word of WORKS an arm) adds those neither has: --keep marks them the same way, and nothing is built from them.

**Bus trips** are the timetable's (raw/PID_GTFS.zip) on the Wednesday that has the most of them, by the shapes within BESIDE m of the
junction's hull. **An edge is a bus street** where one shape passes both its ends and its middle within BESIDE m.
"""
import argparse
import csv
import heapq
import io
import json
import math
import os
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import city_lanes as cl  # noqa: E402
import junction_paths as jp  # noqa: E402
import junction_reading as jr  # noqa: E402

OUT = os.path.join(ROOT, "reports", "junction-reading-corridors")
KEPT = os.path.join(ROOT, "raw", "junction-reading", "corridors.json.gz")
KEPT_READERS = os.path.join(ROOT, "raw", "junction-reading", "corridors-readers.json.gz")
FIRST = 2001
MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")   # (and their links)
WORKS = {"temporary": "its lanes are those of the works' own paint, not the lasting ones", "closed": "dug up or shut off, its lasting lanes not seen",
         "part": "some of its lanes lie under the works", "lasting": "read by the lasting paint, which the works overrule for now: left as it is"}
BUS_TRIPS = 20       # bus trips a working day, both ways together, from which a street is a bus street
BESIDE = 10.0        # m from a bus shape to the street it runs in
ALONG = 800.0        # m along the corridors from a junction of the tram's set


def is_main(cls):
    return cls.removesuffix("_link") in MAIN


def busiest_wednesday(calendar, exceptions, trips):
    """(day, its services) of the Wednesday with the most trips. calendar, exceptions: the GTFS files' rows; trips: {service: how
    many}. A public holiday has few, so it is not the one."""
    extra = defaultdict(dict)
    for r in exceptions:
        extra[r["date"]][r["service_id"]] = r["exception_type"] == "1"
    on = defaultdict(set)
    for r in calendar:
        a, b = (datetime.strptime(r[k], "%Y%m%d") for k in ("start_date", "end_date"))
        a += timedelta((2 - a.weekday()) % 7)
        while a <= b:
            day = a.strftime("%Y%m%d")
            if r["wednesday"] == "1":
                on[day].add(r["service_id"])
            a += timedelta(7)
    for day, ch in extra.items():
        if datetime.strptime(day, "%Y%m%d").weekday() == 2:
            on[day] = (on[day] | {s for s, add in ch.items() if add}) - {s for s, add in ch.items() if not add}
    best = max(sorted(on), key=lambda d: sum(trips.get(s, 0) for s in on[d]))
    return best, on[best]


def bus_shapes(path):
    """(the day, [(line of the city frame, trips that day, bus lines)]) of the timetable's buses."""
    import geo
    with zipfile.ZipFile(path) as z:
        def rows(name):
            return csv.DictReader(io.TextIOWrapper(z.open(name), "utf-8-sig"))
        bus = {r["route_id"]: r["route_short_name"] for r in rows("routes.txt") if r["route_type"] in ("3", "11")}
        per, trips = Counter(), []
        for r in rows("trips.txt"):
            if r["route_id"] in bus and r["shape_id"]:
                trips.append((r["service_id"], r["shape_id"], bus[r["route_id"]]))
                per[r["service_id"]] += 1
        day, on = busiest_wednesday(rows("calendar.txt"), rows("calendar_dates.txt"), per)
        n, lines, pts = Counter(), defaultdict(set), defaultdict(list)
        for s, shape, line in trips:
            if s in on:
                n[shape] += 1
                lines[shape].add(line)
        for r in rows("shapes.txt"):
            if r["shape_id"] in n:
                pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lat"]), float(r["shape_pt_lon"])))
    out, frame = [], geo.Frame()
    for s in sorted(pts):
        p = np.array(sorted(pts[s]))
        if len(p) > 1:
            out.append((shapely.LineString(np.stack(frame.xy(p[:, 1], p[:, 2]), axis=1)), n[s], lines[s]))
    return day, out


def reach(E, use, sources):
    """{node: m along the edges `use` from the nearest of `sources`}."""
    adj = defaultdict(list)
    for e in use:
        w = E["length"][e] / 1000
        adj[E["a"][e]].append((E["b"][e], w))
        adj[E["b"][e]].append((E["a"][e], w))
    D = dict.fromkeys(sources, 0.0)
    heap = [(0.0, k) for k in sorted(D)]
    while heap:
        d, k = heapq.heappop(heap)
        if d > D[k]:
            continue
        for q, w in adj[k]:
            if d + w < D.get(q, math.inf):
                D[q] = d + w
                heapq.heappush(heap, (d + w, q))
    return D


def bus_edges(city, shapes, tree):
    """The edges a bus shape runs along."""
    ids = [e for e in range(len(city.E["a"])) if city.E["car"][e] or city.E["psv"][e]]
    at = []
    for e in ids:
        p = cl.points(city.E["xy"][e])
        at.append((p[0], shapely.get_coordinates(shapely.LineString(p).interpolate(0.5, normalized=True))[0], p[-1]))
    hits = Counter()
    for k in range(3):
        q, s = tree.query(shapely.points([a[k] for a in at]), predicate="dwithin", distance=BESIDE)
        for i, j in zip(q.tolist(), s.tolist()):
            hits[(i, j)] += 1
    trips = Counter()
    for (i, j), k in hits.items():
        if k == 3:
            trips[ids[i]] += shapes[j][1]
    return {e for e, n in trips.items() if n >= BUS_TRIPS}


def beyond(city, day, shapes, along=ALONG, log=print):
    """The set as a document of `junction_reading.planned`'s form."""
    E, xy, classes = city.E, city.R["nodes"]["xy"], city.R["classes"]
    by_end, con = city.by_end(), city.doc["connectors"]
    tree = shapely.STRtree(np.asarray([s[0] for s in shapes], dtype=object))
    left = [r for r in city.junctions if not r["fork"] and not r.get("driveway") and jr.level_of(r, city) == 0]
    # (one within `along` of a tram junction by its streets is no farther than that from its track)
    near = jp.near_lines(left, xy, city.routes, city.tracks, city.load("city.structures.json"), far=along + 100)
    main = {e for e in range(len(E["a"])) if E["car"][e] and is_main(classes[E["cls"][e]])}
    use = main | bus_edges(city, shapes, tree)
    tram = {n for r, (_, d, _) in zip(left, near) if d is not None and d <= jr.NEAR for n in r["nodes"]}
    D = reach(E, use, tram)
    keep, n = [], Counter()
    for rec, (h, dist, _) in zip(left, near):
        if dist is not None and dist <= jr.NEAR:
            continue
        arms = [{classes[E["cls"][e]] for e, _, _ in a["links"]} for a in rec["arms"] if a["links"]]
        links = {(e, end) for a in rec["arms"] for e, end, _ in a["links"]}
        paths = sum(1 for x in links for k, into in by_end.get(x, ()) if into and cl.KINDS[city.L["kind"][con["a"][k]]] in cl.DRIVEN)
        if not paths or sum(any(k not in jr.SMALL for k in a) for a in arms) < 3:
            continue
        n["beyond the tram's, three streets or more"] += 1
        big = sum(any(is_main(k) for k in a) for a in arms)
        ids = tree.query(h, predicate="dwithin", distance=BESIDE).tolist()
        trips = sum(shapes[i][1] for i in ids)
        if big < 2 and trips < BUS_TRIPS:
            continue
        n["on a main street or a bus street"] += 1
        d = min(D.get(k, math.inf) for k in rec["nodes"])
        for m in (100, 200, 300, 500, 800, 1200, 2000):
            n[f"within {m} m along them of a tram junction"] += d <= m
        if d > along:
            continue
        x0, y0, x1, y1 = h.bounds
        c = h.centroid
        cls = Counter(k for a in arms for k in a)
        keep.append({"id": f"{round(c.x)},{round(c.y)}", "node": city.R["nodes"]["id"][rec["nodes"][0]], "at": [round(c.x, 1), round(c.y, 1)],
                     "size": [round(x1 - x0, 1), round(y1 - y0, 1)], "dist": dist and round(dist, 1), "lines": [], "along": round(d), "main": big,
                     "bus trips": trips, "buses": sorted(set().union(*(shapes[i][2] for i in ids))) if ids else [],
                     "arms": len(arms), "paths": paths, "service": sum(v for k, v in cls.items() if k in jr.SMALL), "rec": rec["id"]})
    keep.sort(key=lambda r: (-r["arms"] * r["paths"], r["id"]))
    for i, r in enumerate(keep):
        r["n"] = FIRST + i
    log(json.dumps(dict(n), indent=1))
    log(f"{len(keep)} junctions within {along:g} m, {sum(r['arms'] for r in keep)} arms, {sum(r['paths'] for r in keep)} paths; "
        f"with two main arms {sum(r['main'] > 1 for r in keep)}, with {BUS_TRIPS} bus trips {sum(r['bus trips'] >= BUS_TRIPS for r in keep)} (on {day})")
    return {"near": jr.NEAR, "along": along, "bus day": day, "lanes": city.doc["build"], "roads": city.R["build"], "data": city.data and os.path.basename(city.data),
            "counts": dict(n), "junctions": keep}


def tiles(city, doc, only, flights=("leafoff",)):
    """{flight: (tiles here, tiles to fetch)} of the pictures of the junctions `only` (`junction_reading.frame_of` and their arms'
    close-ups)."""
    import lane_marks
    recs, by_end, need = {r["id"]: r for r in city.junctions}, city.by_end(), set()
    for j in doc["junctions"]:
        if j["n"] not in only:
            continue
        leg = jr.legend(city, recs[j["rec"]], by_end)
        c, b = leg["centre"], jr.frame_of(leg)
        spans = [(c[0] + b[0], c[1] + b[1], c[0] + b[2], c[1] + b[3])]
        for a in leg["arms"]:
            o = a["o"] - a["in"] * jr.SET_BACK
            half = a["half"] + 2.5
            p = np.array([o + a["r"] * s * half + a["in"] * m for s in (-1, 1) for m in (-jr.ARM_OUT, jr.ARM_IN)])
            spans.append((*p.min(axis=0), *p.max(axis=0)))
        for x0, y0, x1, y1 in spans:
            need |= {(i, k) for i in range(math.floor(x0 / lane_marks.TILE), math.floor(x1 / lane_marks.TILE) + 1)
                     for k in range(math.floor(y0 / lane_marks.TILE), math.floor(y1 / lane_marks.TILE) + 1)}
    out = {}
    for f in flights:
        photo = lane_marks.Photo(flight=f, fetch=False)
        here = {t for t in need if photo.has(*t)}
        out[f] = (sorted(here), sorted(need - here))
    return out


def works_of(path, doc):
    """{junction: {arm: word}} of works.json ({} without one), each held to the plan's numbers and to WORKS."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        got = {int(n): arms for n, arms in json.load(f).items()}
    known = {j["n"] for j in doc["junctions"]}
    bad = [f"{n} {a} {w}" for n, arms in got.items() for a, w in arms.items() if n not in known or w not in WORKS]
    if bad:
        raise SystemExit(f"junction_corridors: works.json: {bad}")
    return got


def keep(names, out):
    """The readers' records so far into raw/: gathered by place with their works, and every reader's file."""
    with open(os.path.join(out, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    works = works_of(os.path.join(out, "works.json"), plan)
    doc = jr.gather(names, out, KEPT, tracks=jr.network())
    n = {j["id"]: j["n"] for j in plan["junctions"]}
    added = 0
    for j in doc["junctions"]:
        for arm, word in works.get(n[j["id"]], {}).items():
            if word != "lasting" and not j["arms"][arm].get("works"):
                j["arms"][arm]["works"] = 1
                added += 1
    jr.squeezed(KEPT, doc)
    jr.PACKED = tuple(dict.fromkeys((*jr.PACKED, "works.json")))   # (packed and unpacked beside the plan)
    jr.pack(out, KEPT_READERS)
    marked = [j["id"] for j in doc["junctions"] for arm in j["arms"].values() if arm.get("works")]
    print(f"arms under road works: {len(marked)} at {len(set(marked))} junctions, {added} of them by works.json alone")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", help="the folder of the lanes' build looked at (else data/)")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--along", type=float, default=ALONG)
    ap.add_argument("--tiles", metavar="2001-2030")
    ap.add_argument("--keep", nargs="+", metavar="READER", help="the readers' records so far, gathered by place, and every reader's file, into raw/")
    ap.add_argument("--unpack", metavar="GZ", help="a pack of --keep, wherever it lies, written back into --out")
    a = ap.parse_args(argv)
    path = os.path.join(a.out, "plan.json")
    if a.plan:
        day, shapes = bus_shapes(os.path.join(ROOT, "raw", "PID_GTFS.zip"))
        jr.save(path, beyond(jr.City(a.data), day, shapes, a.along))
    if a.tiles:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        for f, (here, lacking) in tiles(jr.City(a.data), doc, jr.ranged(a.tiles), ("leafoff", "summer")).items():
            print(f"{f}: {len(here) + len(lacking)} tiles, {len(here)} here, {len(lacking)} to fetch")
    if a.unpack:
        jr.unpack(a.out, a.unpack)
    if a.keep:
        keep(a.keep, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
