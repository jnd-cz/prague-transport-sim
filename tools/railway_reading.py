# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prague's railways read from the orthophoto (#1619): the platforms, what holds the contact wire along the main tracks and what they lie on, and
the level crossings. The method is the trolleybus routes' (tools/trolleybus_reading.py, #1543) and the bus stops' (#1603). Records only: no build
reads them.

    python -P -E tools/railway_reading.py --plan                       # the pictures and what the sources hold: reports/railway-reading/plan.json
    python -P -E tools/railway_reading.py --draws --batches            # the calibration, the second reader's tenth, every reader's batches
    python -P -E tools/railway_reading.py --tiles [--fetch] [--only 1-90]   # the photo's tiles, both flights, one request at a time
    python -P -E tools/railway_reading.py --sun                        # which way shadows fall, from DPP's poles wherever a tile is here
    python -P -E tools/railway_reading.py --pictures [--only 1-20]     # those not drawn yet whose tiles are all here
    python -P -E tools/railway_reading.py --progress                   # what is fetched, drawn and read; the batches to read next
    python -P -E tools/railway_reading.py --check FILE                 # a reader's file held to the rules
    python -P -E tools/railway_reading.py --ran P001 A 81234           # a reader's run and its tokens, into the journal
    python -P -E tools/railway_reading.py --agree A B [--only 1-20]    # two readers' records of the same pictures, by field
    python -P -E tools/railway_reading.py --judge                      # the readings against what the sources hold
    python -P -E tools/railway_reading.py --gather                     # by place, and every reader's file: raw/railway-reading/
    python -P -E tools/railway_reading.py --same FILE                  # a pack unpacked gives the same readings by place
    python -P -E tools/railway_reading.py --unpack FILE [--blind]      # a pack's files back into --out (--blind: nothing a reader wrote)
    python -P -E tools/railway_reading.py --sample SEED                # what an independent check reads again

What a reader is told: docs/research/railway-reading.md. What was found: docs/research/railway-reading-2026-12.md.

**What is not read**, as the pinned sources have it: where the tracks lie and how high (DI, docs/research/railways.md), the line's class, its tunnels
and bridges (local OSM). A picture's plan says which of OSM's things lie on it (`osm`); its reader is not told.

**Four sets**, each with numbers of its own (`SETS`):
- `platform`: a platform of local OSM's beside a railway track, along its own middle line, in rows of up to PLATFORM_ROW m, both ends and AROUND m past
  them. The parts OSM draws of one platform are one (`platforms`).
- `track`: the main and branch lines in the open as a corridor, ROWS rows of TRACK_STEP m to a picture, parallel tracks once (`corridor`). The rows
  within NEAR_TRAM m of a tram track have the first numbers (`tier` 1), the others follow (`tier` 2).
- `yard`: the sidings, yards, spurs and works' tracks no row of `track` shows, in rows of the same size and asked the same, last.
- `crossing`: a level crossing of a road or a footway with a main or branch line, both flights in one picture.

**Two flights**: April 2026 is the one to go by (sharper, bare trees). NNNN.jpg is April, NNNN.other.jpg August; a crossing's picture has both.
"""
import argparse
import glob
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely
import shapely.ops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import support_reading as SR  # noqa: E402
import trolleybus_reading as TR  # noqa: E402

OUT = os.path.join(ROOT, "reports", "railway-reading")
RAW = os.path.join(ROOT, "raw", "railway-reading")
SETS = {"platform": 1, "track": 1001, "crossing": 3001, "yard": 2001}      # (a set's first number)
LETTER = {"platform": "P", "track": "T", "crossing": "X", "yard": "Y"}    # ... and its batches' letter
SEED = 1619
ROWED = ("track", "yard")                                   # (the sets read in rows of tracks)
CALIBRATION = {"platform": 20, "track": 20, "crossing": 10, "yard": 10}
BATCH = {"platform": 10, "track": 10, "crossing": 12, "yard": 10}        # pictures a reader's batch
READERS = dict.fromkeys("ABSU", "claude-opus-5-6")            # (A reads all, B the calibration and a random tenth; S and U the signals alone, see EARLY)

ROW = (120.0, 34.0, 12)            # a track's row: m wide, m high, px a metre
TRACK_STEP, ROWS = 115.0, 3        # m of the way a row is there for, and rows a picture
ABREAST = 16.0                     # m from a row's middle within which the other tracks draw it to theirs
HELD = 13.0                        # m from a row's middle line within which a track is on it
TAKEN = 0.85                       # share of a piece's samples other rows hold for it to need none
LEAST = 12.0                       # m of a piece no row holds that make one
NEAR_TRAM = 200.0                  # m from a tram track: the first tier (docs/research/railways.md counts what lies within sight of a tram so)
PLATFORM_ROW = (136.0, 30.0, 10.5)
AROUND, OVERLAP = 14.0, 6.0        # m shown past a platform's ends, and m two of its rows share
SHORT = 40.0                       # m: a platform way shorter than this is a ramp or a goods dock
TOGETHER = 1.5                     # m between two parts OSM draws of one platform
BESIDE = 7.0                       # m from a platform to the railway track that makes it one
WALKS = ("footway", "path", "steps", "pedestrian", "cycleway", "service", "corridor", "elevator", "living_street", "residential", "unclassified")
OVER_TRACKS = 9.0                  # m from a crossing's node at which a way that leaves a platform goes over the tracks
ONE_PATH, ONE_WAY = 9.0, 4.0       # m between two places that are one way onto a platform: of paths, of stairs or lifts
SAME_WAY = 10.0                    # m from OSM's place at which a reader's way onto a platform is the same one
CROSSING = (60.0, 36.0, 20)
ONE_PLACE = 16.0                   # m between the tracks' nodes of one crossing

BY = ("april", "august")
BEDS = ("concrete", "wood", "slab", "paved", "?")
STATES = ("used", "unused", "?")
SUPPORTS = ("mast", "portal")
SIGNALS = ("mast", "gantry", "dwarf")
FACES = ("left", "right", "?")
SAME_SIGNAL = 2.0                  # m apart two readers' or two rows' signals are the same one
ALONG, ACROSS = 6.0, 6.0           # m along and across the track from OSM's node, which lies on the track, to the signal's foot: 9 of 10 lie within 2 m along, the last few at 4 to 6
EARLY = 13                         # T001 to T013 and the calibration were read before the signals were asked for (29 December 2026): G batches read those alone
LOOKS = "SU"                       # the letters of the readers who read signals alone: S the first, U a tenth of them again
WIRE = ("yes", "part", "no", "?")
OVER = ("bridge", "roof", "tunnel", "other")
SURFACES = ("paving", "asphalt", "gravel", "grass", "?")
ACCESS = ("stairs", "ramp", "lift", "level", "?")
SIDES = ("track", "none", "?")
WAYS = ("road", "foot", "none", "?")
BARRIERS = ("none", "half", "full", "gate", "?")
DECKS = ("asphalt", "panels", "planks", "gravel", "?")
SAME_MAST = 2.0                    # m apart two readers' supports are the same one (the photo is read at 12 px a metre, not 26)


# ---------------------------------------------------------------------------------------------------------------------
# what local OSM has

def xy(frame, geometry):
    x, y = frame.xy(np.array([p["lat"] for p in geometry]), np.array([p["lon"] for p in geometry]))
    return np.stack([x, y], axis=1)


def is_main(t):
    return t.get("railway") == "rail" and not t.get("service") and t.get("usage") in ("main", "branch")


def walks(frame, shapes):
    """Local OSM's ways for people that touch one of the shapes: [(line, tags, id)] of each."""
    import osm_local
    tree, out = shapely.STRtree([s.buffer(1.0) for s in shapes]), [[] for _ in shapes]
    for w in osm_local.ways(lambda t: t.get("highway") in WALKS, bbox=osm_local.BOX):
        if len(w["geometry"]) > 1:
            line = shapely.LineString(xy(frame, w["geometry"]))
            for i in tree.query(line, predicate="intersects").tolist():
                out[i].append((line, w["tags"], w["id"]))
    return out


class Railway:
    """Local OSM's railway inside the city: `rails` [(line, tags)], `platforms` [(shape, tags, id)], `crossings` [(x, y, tags)], `masts`, `overs`
    [(shape, tags)] of what passes over a railway."""

    def __init__(self):
        import geo
        import osm_local
        import ti_scan
        f = geo.Frame()
        self.frame, self.city = f, ti_scan.prague(f)
        shapely.prepare(self.city)
        self.rails = []
        for w in osm_local.ways(lambda t: t.get("railway") == "rail", bbox=osm_local.BOX):
            line = shapely.LineString(xy(f, w["geometry"])).intersection(self.city)
            self.rails += [(p, w["tags"]) for p in getattr(line, "geoms", [line]) if p.geom_type == "LineString" and p.length > 1.0]
        self.platforms, member = [], {}
        plain = lambda t: "platform" in (t.get("railway"), t.get("public_transport"))   # noqa: E731
        for r in osm_local.relations(plain):
            member.update({m["ref"]: r["tags"] for m in r["members"] if m["type"] == "way" and m["role"] in ("outer", "")})
        got = {w["id"]: w for w in osm_local.ways(plain, bbox=osm_local.BOX)}
        ways = [(w, {**member.get(w["id"], {}), **w["tags"]}) for w in got.values()]
        ways += [(w, member[k]) for k, w in _by_id([k for k in member if k not in got]).items()]
        for w, t in ways:
            c = xy(f, w["geometry"])
            if len(c) > 1:
                shape = shapely.Polygon(c).buffer(0) if len(c) > 3 and np.allclose(c[0], c[-1]) else shapely.LineString(c)
                self.platforms.append((shape, t, w["id"]))
        self.crossings = [(*xy(f, [n])[0], n["tags"]) for n in osm_local.nodes(lambda t: t.get("railway") in ("level_crossing", "crossing"))]
        self.masts = [(*xy(f, [n])[0], n["tags"]) for n in osm_local.nodes(lambda t: t.get("power") in ("catenary_mast", "portal"))]
        self.signals = [{"node": [round(float(c), 2) for c in xy(f, [n])[0]], "id": n["id"], "tags": {k.removeprefix("railway:signal:"): v for k, v in n["tags"].items() if k == "ref" or k.startswith("railway:signal:")}}
                        for n in osm_local.nodes(lambda t: t.get("railway") == "signal")]
        self.lifts = [tuple(xy(f, [n])[0].tolist()) for n in osm_local.nodes(lambda t: t.get("highway") == "elevator")]
        self.overs = [(shapely.LineString(xy(f, w["geometry"])), w["tags"]) for w in osm_local.ways(
            lambda t: t.get("bridge") not in (None, "no") and ("highway" in t or "railway" in t), bbox=osm_local.BOX)]


def _by_id(ids):
    """{id: way} of ways that have no tags of their own (a platform's outline that only its relation names)."""
    import osm_local
    import osmium
    out, want = {}, set(ids)
    if want:
        for o in osmium.FileProcessor(osm_local.PRAHA, osmium.osm.NODE | osmium.osm.WAY).with_locations():
            if o.is_way() and o.id in want:
                g = [{"lat": r.location.lat, "lon": r.location.lon} for r in o.nodes if r.location.valid()]
                if len(g) > 1:
                    out[o.id] = {"id": o.id, "tags": {}, "geometry": g}
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the pictures' plan

def along(line, step=5.0):
    n = max(1, round(line.length / step))
    return shapely.get_coordinates(line.interpolate((np.arange(n) + 0.5) * line.length / n))


def framed(a, b):
    """(middle, heading) of a frame from a to b."""
    d = math.dist(a, b) or 1.0
    return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], [(b[0] - a[0]) / d, (b[1] - a[1]) / d]


def corridor(lines, near=None, other=()):
    """The rows of TRACK_STEP m that show every line once: [{"at", "heading", "m", "line", "tier"}], the longest line first. A piece whose tracks
    other rows show has none; a row is moved across to the middle of the tracks abreast. near: a shape to ask whether a row is of the first tier. other: rows
    that are there already."""
    whole = shapely.ops.linemerge(shapely.union_all(lines))
    whole = sorted(getattr(whole, "geoms", [whole]), key=lambda g: (-g.length, g.coords[0]))
    every = shapely.STRtree(whole)
    out, cells = [], defaultdict(list)

    def hold(v):
        c = [v.place(u, w) for u in (0, v.wide) for w in (-HELD, HELD)]
        for x in range(math.floor(min(q[0] for q in c) / 100), math.floor(max(q[0] for q in c) / 100) + 1):
            for y in range(math.floor(min(q[1] for q in c) / 100), math.floor(max(q[1] for q in c) / 100) + 1):
                cells[x, y].append(v)

    for r in other:
        hold(SR.View(*r["at"], *r["heading"], *ROW))

    def shown(p):
        return any(0.0 <= v.uv(*p)[0] <= v.wide and abs(v.uv(*p)[1]) <= HELD for v in cells[math.floor(p[0] / 100), math.floor(p[1] / 100)])
    for k, line in enumerate(whole):
        n = max(1, math.ceil(line.length / TRACK_STEP - 0.05))
        for i in range(n):
            a, b = line.length * i / n, line.length * (i + 1) / n
            piece = shapely.ops.substring(line, a, b)
            ps = along(piece)
            free = [p for p in ps if not shown(p)]
            if len(free) <= (1 - TAKEN) * len(ps) or len(free) * piece.length / len(ps) < LEAST:
                continue
            at, h = framed(piece.coords[0], piece.coords[-1])
            mid = piece.interpolate(0.5, normalized=True)
            at = [(at[0] + mid.x) / 2, (at[1] + mid.y) / 2]        # (a bend's row lies half way to its outside)
            cut = shapely.LineString([(at[0] - ABREAST * h[1] * s, at[1] + ABREAST * h[0] * s) for s in (-1, 1)])
            off = []
            for q in every.query(cut).tolist():
                got = whole[q].intersection(cut)
                off += [(g.x - at[0]) * -h[1] + (g.y - at[1]) * h[0] for g in getattr(got, "geoms", [got]) if g.geom_type == "Point"]
            if off:
                d = (min(off) + max(off)) / 2
                at = [at[0] - d * h[1], at[1] + d * h[0]]
            out.append({"at": [round(c, 2) for c in at], "heading": [round(c, 5) for c in h], "m": round(piece.length), "line": k, "tier": 1 if near is not None and near.contains(shapely.Point(at)) else 2})
            hold(SR.View(*at, *h, *ROW))
    return out, shown


def middle(shape, step=8.0):
    """A platform's middle line: the middles of its cuts across its longer side (a line is its own)."""
    if shape.geom_type == "LineString":
        return shape
    c = shapely.get_coordinates(shapely.minimum_rotated_rectangle(shape))
    a, b = (c[1] - c[0], c[2] - c[1])
    long = a if np.hypot(*a) >= np.hypot(*b) else b
    size, o = float(np.hypot(*long)), np.mean(c[:4], axis=0)
    h = long / size
    n, pts = max(2, round(size / step)), []
    for s in np.linspace(0.3, size - 0.3, n + 1) - size / 2:
        p = o + h * s
        got = shape.intersection(shapely.LineString([p - 60 * np.array([-h[1], h[0]]), p + 60 * np.array([-h[1], h[0]])]))
        if not got.is_empty:
            q = shapely.get_coordinates(got)
            pts.append((q.min(axis=0) + q.max(axis=0)) / 2 if len(q) < 3 else q.mean(axis=0))
    return shapely.LineString(pts) if len(pts) > 1 else shapely.LineString([o - long / 2, o + long / 2])


def platforms(shapes, rails):
    """The platforms beside a railway track: [{"shape", "line", "tags", "ids"}]. The parts OSM draws of one (its two edges, its ends) are one. A way
    a metro, tram or bus stops at and no train is none."""
    by = shapely.union_all(rails).buffer(BESIDE)
    shapely.prepare(by)
    keep = []
    for s, t, i in shapes:
        other = any(t.get(k) == "yes" for k in ("tram", "bus", "subway", "trolleybus", "funicular")) or t.get("station") == "subway"
        if s.length > 0 and not (other and t.get("train") != "yes"):
            keep.append((s, t, i))
    parts = [s.buffer(TOGETHER / 2, cap_style="flat") if s.geom_type == "LineString" else s.buffer(TOGETHER / 2) for s, _, _ in keep]
    out, whole = [], shapely.union_all(parts) if parts else shapely.Polygon()
    for g in sorted(getattr(whole, "geoms", [whole]), key=lambda g: g.bounds):
        if not by.intersects(g):        # (a part away from the track is a platform's all the same where it touches one beside it)
            continue
        mine = [keep[i] for i, p in enumerate(parts) if g.intersects(p.representative_point())]
        areas = [m[0] for m in mine if m[0].geom_type != "LineString"]
        line = middle(shapely.union_all(areas) if areas else max((m[0] for m in mine), key=lambda q: q.length))
        if line.length < SHORT:
            continue
        tags = {}
        for _, t, _ in mine:
            tags.update({k: v for k, v in t.items() if k in ("name", "ref", "local_ref", "surface", "shelter", "covered", "train", "tactile_paving", "level")})
        out.append({"shape": g, "line": line, "tags": tags, "ids": sorted(m[2] for m in mine)})
    return out


def level_of(tags):
    try:
        return float(str(tags.get("layer", "0")).split(";")[0])
    except ValueError:
        return 0.0


def accesses(shape, ways, lifts, crossings):
    """The ways by which people come onto a platform as local OSM has them: [[x, y, kind, way's id]]. ways: [(line, tags, id)] near it, lifts and
    crossings: [(x, y)]. `stairs` steps that end on it, `lift`, `ramp` a way that comes onto it from below or on a slope, `level` one that leaves it
    within a few metres of a crossing over the tracks, `path` any other. A bridge or a subway that only passes is none; nor is what is being built."""
    zone, out = shape.buffer(1.0), []
    for line, t, i in ways:
        if t.get("highway") not in WALKS or not zone.intersects(line):
            continue
        ends = [shapely.Point(line.coords[k]) for k in (0, -1)]
        on = [zone.contains(e) for e in ends]
        if t["highway"] == "elevator":
            out.append([line.centroid.x, line.centroid.y, "lift", i])
        elif t["highway"] == "steps":
            if any(on):
                e = line.interpolate(0.5, normalized=True) if all(on) else ends[on.index(True)]
                out.append([e.x, e.y, "stairs", i])
        elif any(on) or level_of(t) == 0 and t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no"):
            down = level_of(t) < 0 or t.get("tunnel") not in (None, "no") or t.get("incline") not in (None, "0", "0%", "no")
            cut = line.intersection(zone.boundary)
            for q in (g.centroid for g in getattr(cut, "geoms", [cut]) if not g.is_empty):
                over = any(math.dist((q.x, q.y), c) <= OVER_TRACKS for c in crossings)
                out.append([q.x, q.y, "ramp" if down else "level" if over else "path", i])
    out += [[*q, "lift", 0] for q in lifts if zone.contains(shapely.Point(q))]
    kept, order = [], ("lift", "stairs", "ramp", "level", "path")
    for q in sorted(out, key=lambda q: (order.index(q[2]), q)):
        # (a path across an island platform leaves it at both edges and is one way onto it; two stairs side by side are two)
        if not any(math.dist(q[:2], k[:2]) <= (ONE_PATH if q[2] in ("level", "path") and k[2] in ("level", "path") else ONE_WAY if "path" in (q[2], k[2]) or q[2] == k[2] else 0) for k in kept):
            kept.append(q)
    return sorted([round(q[0], 2), round(q[1], 2), *q[2:]] for q in kept)


def platform_rows(line, shift=0.0):
    """The rows along a platform's middle line, AROUND m past both ends, OVERLAP m shared: [{"at", "heading", "m"}]. shift: m the first is moved."""
    wide = PLATFORM_ROW[0]
    c = shapely.get_coordinates(line)

    def out_to(p, q, m):
        d = math.dist(p, q) or 1.0
        return (p[0] + (p[0] - q[0]) / d * m, p[1] + (p[1] - q[1]) / d * m)
    far = shapely.LineString([out_to(c[0], c[1], 200.0), *c, out_to(c[-1], c[-2], 200.0)])
    need = line.length + 2 * AROUND
    n = max(1, math.ceil((need - OVERLAP) / (wide - OVERLAP)))
    start = 200.0 + line.length / 2 - (n * (wide - OVERLAP) + OVERLAP) / 2 + shift
    rows = []
    for i in range(n):
        a = start + i * (wide - OVERLAP)
        p, q = far.interpolate(a), far.interpolate(a + wide)
        at, h = framed((p.x, p.y), (q.x, q.y))
        mid = far.interpolate(a + wide / 2)
        rows.append({"at": [round((at[0] + mid.x) / 2, 2), round((at[1] + mid.y) / 2, 2)], "heading": [round(v, 5) for v in h], "m": round(wide)})
    return rows


def crossings(nodes, lines):
    """The places where a road or a path crosses main or branch lines on the level: [{"at", "heading", "nodes": tags}]; the nodes of the tracks one
    way crosses one after another are one place."""
    tree, keep = shapely.STRtree(lines), []
    for x, y, t in nodes:
        i = tree.query_nearest(shapely.Point(x, y), max_distance=1.0)
        if len(i):
            keep.append((x, y, t, lines[int(i[0])]))
    left, out = sorted(keep, key=lambda q: q[:2]), []
    while left:
        group = [left.pop(0)]
        while True:
            near = [q for q in left if any(math.dist(q[:2], g[:2]) <= ONE_PLACE for g in group) and q[2]["railway"] == group[0][2]["railway"]]
            if not near:
                break
            group += near
            left = [q for q in left if not any(q is g for g in near)]
        at, line = np.mean([g[:2] for g in group], axis=0), group[0][3]
        m = line.project(shapely.Point(at))
        a, b = line.interpolate(max(0.0, m - 10)), line.interpolate(min(line.length, m + 10))
        _, h = framed((a.x, a.y), (b.x, b.y))
        out.append({"at": [round(float(v), 2) for v in at], "heading": [round(v, 5) for v in h],
                    "osm": {"kind": group[0][2]["railway"], "tracks": len(group), "barrier": sorted({g[2].get("crossing:barrier", "") for g in group} - {""})}})
    for q in out:       # (OSM draws a road's pavement as a crossing of its own: the road's picture shows it)
        near = [i for i, r in enumerate(out) if q["osm"]["kind"] == "crossing" and r["osm"]["kind"] == "level_crossing" and math.dist(q["at"], r["at"]) <= ONE_PLACE]
        if near:
            q["same"] = min(near, key=lambda i: math.dist(q["at"], out[i]["at"]))
    return out


def planned(log=print):
    import city_placement
    net = city_placement.Net(SR.load(os.path.join(ROOT, "data", "city.graph.json")))
    tram = shapely.union_all(list(net.lines)).buffer(NEAR_TRAM)
    shapely.prepare(tram)
    R, rnd, pictures = Railway(), random.Random(SEED), []
    main = [(g, t) for g, t in R.rails if is_main(t) and not t.get("tunnel")]
    halts = platforms([q for q in R.platforms if R.city.intersects(q[0])], [g for g, _ in R.rails])
    near, over = walks(R.frame, [p["shape"] for p in halts]), [c[:2] for c in R.crossings]
    for k, p in enumerate(halts):
        c = p["shape"].centroid
        pictures.append({"n": SETS["platform"] + k, "set": "platform", "late": False, "row": list(PLATFORM_ROW), "rows": platform_rows(p["line"], rnd.uniform(-4, 4)),
                         "osm": {"length": round(p["line"].length, 1), "at": [round(c.x, 1), round(c.y, 1)], "ids": p["ids"], "tags": p["tags"],
                                 "ends": [[round(v, 1) for v in p["line"].coords[i]] for i in (0, -1)], "access": accesses(p["shape"], near[k], R.lifts, over)}})
    rows, shown = corridor([g for g, _ in main], tram)
    n, held = SETS["track"], Counter()
    for g, _ in main:
        ps = along(g)
        held["shown"] += g.length * sum(shown(p) for p in ps) / len(ps)
        held["main"] += g.length
    for tier in (1, 2):
        mine = [r for r in rows if r["tier"] == tier]
        for i in range(0, len(mine), ROWS):
            part = mine[i:i + ROWS]
            pictures.append({"n": n, "set": "track", "late": False, "tier": tier, "row": list(ROW), "rows": [{k: r[k] for k in ("at", "heading", "m")} for r in part]})
            n += 1
    for k, q in enumerate(crossings(R.crossings, [g for g, _ in main])):
        pictures.append({"n": SETS["crossing"] + k, "set": "crossing", "late": False, "at": q["at"], "heading": q["heading"], "size": list(CROSSING), "osm": q["osm"], **({"same": SETS["crossing"] + q["same"]} if "same" in q else {})})
    side = [g for g, t in R.rails if not is_main(t) and not t.get("tunnel")]
    sides, _ = corridor(side, tram, rows)
    sides.sort(key=lambda r: r["tier"])
    for i in range(0, len(sides), ROWS):
        part = sides[i:i + ROWS]
        pictures.append({"n": SETS["yard"] + i // ROWS, "set": "yard", "late": False, "tier": min(r["tier"] for r in part), "row": list(ROW), "rows": [{k: r[k] for k in ("at", "heading", "m")} for r in part]})
    count = {"pictures": dict(Counter(p["set"] for p in pictures)), "rows of track": dict(Counter(str(r["tier"]) for r in rows)), "rows of yard": dict(Counter(str(r["tier"]) for r in sides)), "km of row": {str(t): round(sum(r["m"] for r in rows if r["tier"] == t) / 1000, 1) for t in (1, 2)},
             "km of main and branch track in the open": round(held["main"] / 1000, 1), "km of it on the rows": round(held["shown"] / 1000, 1)}
    log(json.dumps(count))
    beside = shapely.STRtree([g for g, _ in R.rails])
    lit = [q for q in R.signals if R.city.contains(shapely.Point(q["node"])) and len(beside.query(shapely.Point(q["node"]), predicate="dwithin", distance=ONE_PATH))]
    return {"seed": SEED, "counts": count, "signals": lit, "pictures": pictures}


def draws(plan):
    """The calibration of each set and the second reader's random tenth of the others."""
    out = {}
    for i, which in enumerate(SETS):
        ns = [p["n"] for p in plan["pictures"] if p["set"] == which]
        rnd = random.Random(SEED + i)
        first = sorted(rnd.sample(ns, min(CALIBRATION[which], len(ns))))
        left = [n for n in ns if n not in first]
        out[which] = {"calibration": first, "second": sorted(rnd.sample(left, math.ceil(len(left) / 10)))}
    return out


def batches(plan, held):
    """{name: {"reader": letters, "pictures": numbers}}: CP, CT, CX the calibration's, read by both; P, T, X the others in the plan's order, by A; SP,
    ST, SX the second reader's tenth, by B; G the signals alone of the pictures read before those were asked for, by S, and SG a tenth of these, by U.
    A crossing at the place of another (`same`) is not read, but where the calibration had it."""
    out = {}
    for which, letter in LETTER.items():
        first = set(held[which]["calibration"])
        beside = {p["n"] for p in plan["pictures"] if "same" in p}
        rest = [p["n"] for p in plan["pictures"] if p["set"] == which and p["n"] not in first | beside]
        for name, ns, who in (("C" + letter, sorted(first), "AB"), (letter, rest, "A"), ("S" + letter, [n for n in held[which]["second"] if n not in beside], "B")):
            for i in range(0, len(ns), BATCH[which]):
                out[f"{name}{i // BATCH[which] + 1:03d}"] = {"reader": who, "pictures": ns[i:i + BATCH[which]]}
    ns = [n for k, b in out.items() if k[:2] == "CT" or k[0] == "T" and int(k[1:]) <= EARLY for n in b["pictures"]]
    again = sorted(random.Random(SEED + len(LETTER)).sample(ns, math.ceil(len(ns) / 10)))
    for name, them, who in (("G", ns, "S"), ("SG", again, "U")):
        for i in range(0, len(them), BATCH["track"]):
            out[f"{name}{i // BATCH['track'] + 1:03d}"] = {"reader": who, "pictures": them[i:i + BATCH["track"]]}
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

WORD = {"platform": "the platform asked for lies under the middle line; u along the row, v up; metres", "track": "u along the tracks, v up; metres", "yard": "u along the tracks, v up; metres",
        "crossing": "the tracks run from left to right; u along them, v up; metres"}


def drawn(p, photos, shadows):
    """{the end of a file's name: image} of a planned picture; None without a tile."""
    out = {}
    for flight, end in (("leafoff", ""), ("summer", ".other")):
        got = []
        for i, v in enumerate(TR.views(p)):
            row = f"ROW {'abcdef'[i]}   " if "rows" in p else ""
            got.append(TR.frame(v, photos[flight], shadows[flight], f"{p['n']:04d}   {row}{TR.WORDS[flight]}; {WORD[p['set']]}")[0])
        if any(g is None for g in got):
            return None
        out[end] = TR.stacked(got)
    if p["set"] == "crossing":
        return {"": TR.stacked([out[""], out[".other"]])}
    return out


def pictures(plan, only=None, out=OUT, log=print):
    """Draws those not drawn yet whose tiles are all here: [those that lack one]."""
    import lane_marks
    photos = {f: lane_marks.Photo(f, fetch=False, log=log) for f in ("leafoff", "summer")}
    shadows = {f: TR.Sun(SR.load(os.path.join(out, SR.SUN_FILE[f]))["poles"]) for f in photos}
    n, missing = 0, []
    for p in plan["pictures"]:
        base = os.path.join(out, f"{p['n']:04d}")
        if only is not None and p["n"] not in only or os.path.exists(base + ".jpg"):
            continue
        got = drawn(p, photos, shadows) if all(f.has(*q) for f in photos.values() for q in TR.tiles_of([p])) else None
        if got is None:
            missing.append(p["n"])
            continue
        for end, im in sorted(got.items(), reverse=True):      # (the first one last: one with it is whole)
            with SR.replacing(base + end + ".jpg", "wb") as f:
                im.save(f, format="JPEG", quality=88)
        n += 1
    log(f"{n} pictures drawn, {len(missing)} without a tile")
    return missing


# ---------------------------------------------------------------------------------------------------------------------
# the records

def sure(q, k):
    return isinstance(q, list) and len(q) == k and q[-1] in SR.SURE


def clear_enough(r):
    ok = r.get("q") in SR.QUALITY and (r["q"] == "clear" or r.get("why"))
    return [] if ok else [f"q is one of {SR.QUALITY}; say in `why` what cannot be seen"]


def of(r, key, words):
    return [] if r.get(key) in words else [f"{key} is one of {words}"]


def track_problems(r, p):
    names = "abcdef"[:len(p["rows"])]
    if set(r.get("rows", {})) != set(names):
        return [f"rows: one entry for each of {list(names)}"]
    out, (wide, high, _) = [], p["row"]
    for k, x in r["rows"].items():
        bad = clear_enough(x) + of(x, "wire", WIRE) + of(x, "by", BY)
        for q in x.get("tracks", ()):
            if not (sure(q, 4) and SR.number(q[0]) and abs(q[0]) <= high / 2 and q[1] in BEDS and q[2] in STATES):
                bad.append(f"tracks: [v, one of {BEDS}, one of {STATES}, sure], not {q}")
        if x.get("q") != "unreadable" and not x.get("tracks"):
            bad.append("tracks: each track at u 60; if none can be told the row is unreadable")
        for q in x.get("supports", ()):
            size = {"mast": 4, "portal": 6}.get(q[0]) if isinstance(q, list) and q else None
            if not (size and sure(q, size) and feet(q) and all(TR.place(f, wide, high) for f in feet(q))):
                bad.append(f"supports: [\"mast\", u, v, sure] or [\"portal\", u, v, u, v, sure], a portal's foot off the picture null, null, not {q}")
        for q in x.get("over", ()):
            if not (TR.span(q, wide) and len(q) == 3 and q[2] in OVER):
                bad.append(f"over: [u from, u to, one of {OVER}], not {q}")
        if "signals" in x:
            bad += signal_problems(x, wide, high)
        if x.get("wire") == "no" and x.get("supports"):
            bad.append("wire is no, yet there are supports of it")
        out += [f"row {k}: {b}" for b in bad]
    return out


def signal_problems(x, wide, high):
    return [f"signals: [one of {SIGNALS}, u, v, the shadow's m or null, one of {FACES}, sure], not {q}" for q in x["signals"]
            if not (isinstance(q, list) and sure(q, 6) and q[0] in SIGNALS and TR.place(q[1:3], wide, high) and (q[3] is None or SR.number(q[3]) and 0 <= q[3] < 30) and q[4] in FACES)]


def look_problems(r, p):
    """A record of the signals alone."""
    names = "abcdef"[:len(p["rows"])]
    if set(r.get("rows", {})) != set(names) or any("signals" not in x for x in r["rows"].values()):
        return [f"rows: one entry for each of {list(names)}, each with its signals"]
    return [f"row {k}: {b}" for k, x in r["rows"].items() for b in signal_problems(x, *p["row"][:2])]


def platform_problems(r, p):
    out, (wide, high, _), names = clear_enough(r), p["row"], "abcdef"[:len(p["rows"])]
    out += of(r, "surface", SURFACES) + of(r, "by", BY)
    for key in ("from", "to"):
        q = r.get(key)
        if q is not None and not (sure(q, 3) and q[0] in names and SR.number(q[1]) and -0.5 <= q[1] <= wide + 0.5):
            out.append(f"{key}: [row, u, sure] or null")
    if r.get("from") and r.get("to") and not out and (r["from"][0], r["from"][1]) >= (r["to"][0], r["to"][1]):
        out.append("from: the left end, to: the right end")
    w = r.get("edges")
    if w is not None and not (isinstance(w, list) and len(w) == 6 and w[0] in names and SR.number(*w[1:4]) and w[2] < w[3] and max(map(abs, w[2:4])) <= high / 2 and w[4] in SR.SURE and
                              isinstance(w[5], list) and len(w[5]) == 2 and not set(w[5]) - set(SIDES)):
        out.append(f"edges: [row, u, lower v, upper v, sure, [below, above: each one of {SIDES}]] or null")
    for q in r.get("roofs", ()):
        if not (sure(q, 6) and q[0] in names and TR.place(q[1:3], wide, high) and TR.place(q[3:5], wide, high) and q[1] < q[3] and q[2] < q[4]):
            out.append(f"roofs: [row, u from, v from, u to, v to, sure], not {q}")
    for q in r.get("access", ()):
        if not (sure(q, 5) and q[0] in names and TR.place(q[1:3], wide, high) and q[3] in ACCESS):
            out.append(f"access: [row, u, v, one of {ACCESS}, sure], not {q}")
    if r.get("q") != "unreadable" and not (r.get("from") or r.get("to") or r.get("edges")):
        out.append("a platform read has an end or its edges; else it is unreadable, or the note says there is none") if not r.get("note") else None
    return out


def crossing_problems(r, p):
    wide, high, _ = p["size"]
    out = clear_enough(r) + of(r, "way", WAYS) + of(r, "barrier", BARRIERS) + of(r, "deck", DECKS)
    if not isinstance(r.get("tracks"), int) or not 0 <= r["tracks"] <= 20:
        out.append("tracks: how many the way crosses")
    w = r.get("wide")
    if w is not None and not (TR.span(w, wide) and sure(w, 3)):
        out.append("wide: [u from, u to, sure] of the way where it crosses, or null")
    for q in r.get("posts", ()):
        if not (sure(q, 4) and TR.place(q[:2], wide, high) and q[2] in ("barrier", "light", "sign", "?")):
            out.append(f"posts: [u, v, barrier / light / sign / ?, sure], not {q}")
    if r.get("barrier") in ("half", "full") and not any(q[2] == "barrier" for q in r.get("posts", ()) if isinstance(q, list) and len(q) == 4):
        out.append("a barrier has its post in `posts`")
    return out


def problems(r, p):
    return {"track": track_problems, "yard": track_problems, "platform": platform_problems, "crossing": crossing_problems}[p["set"]](r, p)


def checked(path, plan, batch=None, log=print, before=None):
    """How many records of a reader's file are not by the rules. batch: the pictures it is to hold, all of them and no other. before: the pictures read
    before the signals were asked for; every other row must have them."""
    by, bad = {p["n"]: p for p in plan["pictures"]}, 0
    doc = SR.load(path)
    named = [r.get("n") for r in doc["pictures"]]
    if len(set(named)) != len(named):
        log(f"a picture twice: {[n for n, k in Counter(named).items() if k > 1]}")
        bad += 1
    if batch is not None and set(named) != set(batch):
        log(f"the batch's pictures without a record: {sorted(set(batch) - set(named))}; records of others: {sorted(set(named) - set(batch), key=str)}")
        bad += 1
    for r in doc["pictures"]:
        got = ["no such picture"] if r.get("n") not in by else look_problems(r, by[r["n"]]) if doc.get("reader") in tuple(LOOKS) else problems(r, by[r["n"]])
        if before is not None and not got and by[r["n"]]["set"] in ROWED and r["n"] not in before and any("signals" not in x for x in r["rows"].values()):
            got = ["signals: a list in each row, [] where there is none"]
        bad += bool(got)
        for x in got:
            log(f"{r.get('n')}: {x}")
    log(f"{len(named)} records, {bad} with something wrong")
    return bad


# ---------------------------------------------------------------------------------------------------------------------
# two readers

def feet(q):
    """A support's places on its row: its foot, or a portal's two but one that lies off the picture (null, null)."""
    return [f for f in ([q[1:3]] if q[0] == "mast" else [q[1:3], q[3:5]]) if f != [None, None]]


def track_rows(r):
    return {k: x for k, x in r["rows"].items() if x["q"] != "unreadable"}


def agree_track(a, b, n, off):
    for k in a["rows"]:
        x, y = a["rows"][k], b["rows"][k]
        n["the same quality", x["q"] == y["q"]] += 1
        if "unreadable" in (x["q"], y["q"]):
            n["rows unreadable to one or both"] += 1
            continue
        n["as many tracks", len(x["tracks"]) == len(y["tracks"])] += 1
        for i, j, m in SR.pairs([(0.0, q[0]) for q in x["tracks"]], [(0.0, q[0]) for q in y["tracks"]], 2.0):
            off["a track's place across"].append(m)
            p, q = x["tracks"][i], y["tracks"][j]
            if "?" not in (p[1], q[1]):
                n["a track's bed", p[1] == q[1]] += 1
            if "?" not in (p[2], q[2]):
                n["a track in use or not", p[2] == q[2]] += 1
        if "?" not in (x["wire"], y["wire"]):
            n["a wire or none", (x["wire"] == "no") == (y["wire"] == "no")] += 1
        n["as many things over the tracks", len(x["over"]) == len(y["over"])] += 1
        one, two = ([(f, s[0]) for s in r["supports"] for f in feet(s)] for r in (x, y))
        got = SR.pairs([q[0] for q in one], [q[0] for q in two], SAME_MAST)
        for i, j, m in got:
            n["supports' feet both have"] += 1
            off["a support's foot"].append(m)
            n["... the same kind", one[i][1] == two[j][1]] += 1
        have = ({i for i, _, _ in got}, {j for _, j, _ in got})
        for side, r in ((0, x), (1, y)):
            i = 0
            for s in r["supports"]:
                for f in feet(s):
                    if i not in have[side] and 1 <= f[0] <= ROW[0] - 1:
                        n[f"feet one alone has, {s[-1]}"] += 1
                    i += 1


def agree_signals(a, b, n, off):
    for k in a["rows"]:
        one, two = ([q for q in r["rows"][k].get("signals", ())] for r in (a, b))
        got = SR.pairs([q[1:3] for q in one], [q[1:3] for q in two], SAME_SIGNAL)
        for i, j, m in got:
            p, q = one[i], two[j]
            n["signals both have"] += 1
            off["a signal's foot"].append(m)
            n["... a mast, a gantry's or a dwarf alike", p[0] == q[0]] += 1
            if "?" not in (p[4], q[4]):
                n["... facing the same way", p[4] == q[4]] += 1
        for side, them in ((0, one), (1, two)):
            for i, q in enumerate(them):
                if i not in {g[side] for g in got}:
                    n[f"signals one alone has, {q[-1]}"] += 1


def agree_platform(a, b, n, off, p):
    for key in ("from", "to"):
        n[f"the end {key} found or not", bool(a[key]) == bool(b[key])] += 1
        if a[key] and b[key]:
            u, w = (chained(p, r[key]) for r in (a, b))
            off["an end's place along"].append(abs(u - w))
            n["... within 2 m", abs(u - w) <= 2.0] += 1
    if a["edges"] and b["edges"]:
        n["which sides have a track", a["edges"][5] == b["edges"][5]] += 1
        off["how wide"].append(abs((a["edges"][3] - a["edges"][2]) - (b["edges"][3] - b["edges"][2])))
    if "?" not in (a["surface"], b["surface"]):
        n["the surface", a["surface"] == b["surface"]] += 1
    n["a roof or none", bool(a["roofs"]) == bool(b["roofs"])] += 1
    n["as many roofs", len(a["roofs"]) == len(b["roofs"])] += 1
    if a["roofs"] and b["roofs"]:
        off["roofed length in all"].append(abs(sum(q[3] - q[1] for q in a["roofs"]) - sum(q[3] - q[1] for q in b["roofs"])))
    n["as many ways up or down", len(a["access"]) == len(b["access"])] += 1
    for i, j, _ in SR.pairs([(chained(p, q[:2]), q[2]) for q in a["access"]], [(chained(p, q[:2]), q[2]) for q in b["access"]], 6.0):
        n["... the same kind", a["access"][i][3] == b["access"][j][3]] += 1
    if "access" in p["osm"] and a["edges"] and b["edges"]:
        v = dict(zip("abcdef", TR.views(p)))
        one, two = ([located(v[q[0]], q[1:3]) for q in r["access"]] for r in (a, b))
        by = lambda q, them, m: any(math.dist(q[:2], k[:2]) <= m for k in them)   # noqa: E731
        for q in one:
            n["a way both have: OSM has it" if by(q, two, 6.0) else "a way one alone has: OSM has it", by(q, p["osm"]["access"], SAME_WAY)] += 1
        for q in two:
            if not by(q, one, 6.0):
                n["a way one alone has: OSM has it", by(q, p["osm"]["access"], SAME_WAY)] += 1
        for q in p["osm"]["access"]:
            n["OSM's way onto it: read by one or both", by(q, one + two, SAME_WAY)] += 1


def agree_crossing(a, b, n, off):
    for key in ("way", "barrier", "deck"):
        if "?" not in (a[key], b[key]):
            n[key, a[key] == b[key]] += 1
        else:
            n[f"{key}: not to be told by one or both"] += 1
    n["as many tracks", a["tracks"] == b["tracks"]] += 1
    if a["wide"] and b["wide"]:
        off["how wide"].append(abs((a["wide"][1] - a["wide"][0]) - (b["wide"][1] - b["wide"][0])))
    n["posts both have"] += len(SR.pairs([q[:2] for q in a["posts"]], [q[:2] for q in b["posts"]], 1.5))
    n["posts in all, one reader's and the other's"] += len(a["posts"]) + len(b["posts"])


def chained(p, q):
    """m along a platform's rows of a place [row, u]."""
    return "abcdef".index(q[0]) * (PLATFORM_ROW[0] - OVERLAP) + q[1]


def agree(one, two, plan, only=None, log=print):
    """Two readers' records of the same pictures by field, one set after the other; where either says ? the field is left out."""
    result = {}
    for which in SETS:
        n, off = Counter(), defaultdict(list)
        for p in plan["pictures"]:
            if p["set"] != which or p["n"] not in one or p["n"] not in two or only is not None and p["n"] not in only:
                continue
            a, b = one[p["n"]], two[p["n"]]
            n["pictures"] += 1
            if which in ROWED:
                if all("tracks" in x for r in (a, b) for x in r["rows"].values()):
                    agree_track(a, b, n, off)
                if all("signals" in x for r in (a, b) for x in r["rows"].values()):
                    agree_signals(a, b, n, off)
                continue
            n["the same quality", a["q"] == b["q"]] += 1
            if "unreadable" in (a["q"], b["q"]):
                n["unreadable to one or both"] += 1
            elif which == "platform":
                agree_platform(a, b, n, off, p)
            else:
                agree_crossing(a, b, n, off)
        if n["pictures"]:
            rows = {}
            for k in n:
                rows[k[0] if isinstance(k, tuple) else k] = (n[k[0], True], n[k[0], True] + n[k[0], False]) if isinstance(k, tuple) else n[k]
            rows.update({f"{k}, m apart (median, 90 %)": SR.shares(v) for k, v in off.items()})
            log(f"{which}:")
            TR.tally(rows, log)
            result[which] = rows
    return result


# ---------------------------------------------------------------------------------------------------------------------
# by place, and against what the sources hold

def located(v, q):
    return [round(float(c), 2) for c in v.place(*q[:2])]


def cornered(v, q):
    """A box [u, v, u, v] of a row in the city's frame, corner by corner."""
    return [located(v, c) for c in ((q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3]))]


def ways_onto(osm, read):
    """A platform's ways up and down: local OSM's, each with whether the reader has it (`read`), and those the reader alone has. OSM knows the stairs and
    lifts under a roof, and leaves out the service steps at a platform's end that a reader takes for a way (docs/research/railway-reading-2026-12.md).
    The kind of a path OSM says no more of is the reader's."""
    out, left = [], list(read)
    for x, y, kind, i in osm:
        near = min(left, key=lambda q: math.dist(q[:2], (x, y)), default=None)
        if near is not None and math.dist(near[:2], (x, y)) <= SAME_WAY:
            left.remove(near)
            kind = near[2] if kind in ("path", "level") and near[2] != "?" else kind
        else:
            near = None
        out.append({"at": [x, y], "kind": kind, "osm": i, "read": near and [near[2], near[3]]})
    return out, [{"at": q[:2], "kind": q[2], "sure": q[3]} for q in left]


def lights(n, k, got, every):
    """A row's signals by the first reader who was asked for them: [(letter, signals)] of one, or [] where nobody was."""
    for name, r in [*got, *((a, every[a][n]) for a in LOOKS if n in every.get(a, {}))]:
        if "signals" in r["rows"][k]:
            return [(name, r["rows"][k]["signals"])]
    return []


def signals_by_place(seen, osm):
    """Local OSM's signals beside the tracks, each with the foot a reader found (`at`, `k`, `sure`, null where none did), then those a reader alone has.
    OSM's node lies on the track (`node`) and says the kind, the name and the way it faces; only the foot is the photo's. seen: [(picture, row, frame,
    reader, signals)]. A foot two rows show is taken from the one where it lies further from the edge."""
    feet_ = []
    for p, k, v, name, them in seen:
        feet_ += [(min(q[1], v.wide - q[1], v.high / 2 - abs(q[2])), {"picture": p["n"], "row": k, "reader": name, "k": q[0], "at": located(v, q[1:3]), "shadow": q[3], "faces": q[4], "sure": q[5]}, v) for q in them]
    kept = []
    for _, s, v in sorted(feet_, key=lambda q: (-q[0], q[1]["picture"], q[1]["row"], q[1]["at"])):
        if not any(math.dist(s["at"], t["at"]) <= SAME_SIGNAL and (s["picture"], s["row"]) != (t["picture"], t["row"]) for t, _ in kept):
            kept.append((s, v))
    pairs = []
    for j, (s, v) in enumerate(kept):
        a = v.uv(*s["at"])
        for i, q in enumerate(osm):
            if math.dist(q["node"], s["at"]) < ACROSS + ALONG:
                b = v.uv(*q["node"])
                if abs(a[0] - b[0]) <= ALONG and abs(a[1] - b[1]) <= ACROSS:
                    pairs.append((abs(a[0] - b[0]) + abs(a[1] - b[1]) / 5, i, j))
    mine, used = {}, set()
    for _, i, j in sorted(pairs):
        if i not in mine and j not in used:
            mine[i] = j
            used.add(j)
    shown = shapely.STRtree([TR.outline(v) for _, _, v, _, _ in seen])
    out = []
    for i, q in enumerate(osm):
        if i in mine or len(shown.query(shapely.Point(q["node"]), predicate="intersects")):      # (a signal on no row read is left to OSM)
            out.append({**q, **(kept[mine[i]][0] if i in mine else {"at": None})})
    return out + [s for j, (s, _) in enumerate(kept) if j not in used]


def one_support(s, t):
    """Whether two rows' records are of one support: each foot of the one with fewer lies at a foot of the other, whichever comes first."""
    a, b = sorted(([q for q in (x["at"], x.get("to")) if q] for x in (s, t)), key=len)
    return all(min(math.dist(p, q) for q in b) <= SAME_MAST for p in a)


def by_place(plan, out=OUT, log=print):
    """Every reading in the city's frame, the first letter's reader first; `read` says who else read the picture. A support that two rows show is
    kept once, from the row where it stands further from the edge."""
    every = SR.everyone(out)
    readers = {k: r for k, r in every.items() if k not in LOOKS}
    doc, n, feet_, seen = {"platforms": [], "rows": [], "supports": [], "over": [], "crossings": []}, Counter(), [], []
    for p in plan["pictures"]:
        got = [(k, r[p["n"]]) for k, r in readers.items() if p["n"] in r]
        n[p["set"], "read" if got else "not read"] += 1
        if not got:
            if "same" in p:
                doc["crossings"].append({"picture": p["n"], "at": p["at"], "heading": p["heading"], "same": p["same"], "osm": p["osm"]})
            continue
        r, vs = got[0][1], TR.views(p)
        base = {"picture": p["n"], "reader": got[0][0], "model": READERS.get(got[0][0], "?"), **({"read": "".join(k for k, _ in got)} if len(got) > 1 else {})}
        if p["set"] in ROWED:
            seen += [(p, k, v, *lit) for k, v in zip("abcdef", vs) for lit in lights(p["n"], k, got, every)]
            for k, v in zip("abcdef", vs):
                x = r["rows"][k]
                doc["rows"].append({**base, "row": k, "set": p["set"], "tier": p["tier"], "from": located(v, (0, 0)), "to": located(v, (v.wide, 0)), "q": x["q"], "why": x.get("why", ""), "wire": x["wire"],
                                    "by": x["by"], "tracks": [[*located(v, (v.wide / 2, q[0])), *q[1:]] for q in x["tracks"]], "note": x.get("note", "")})
                doc["over"] += [{**base, "row": k, "from": located(v, (q[0], 0)), "to": located(v, (q[1], 0)), "what": q[2]} for q in x["over"]]
                for s in x["supports"]:
                    at = [located(v, f) for f in feet(s)]
                    feet_.append((min(min(f[0], v.wide - f[0], v.high / 2 - abs(f[1])) for f in feet(s)), {**base, "row": k, "k": s[0], "at": at[0], **({"to": at[1]} if len(at) > 1 else {"half": True} if s[0] == "portal" else {}), "sure": s[-1]}))
        elif p["set"] == "platform":
            v = dict(zip("abcdef", vs))
            e = r["edges"]
            there = bool(e or r["from"] or r["to"] or r["q"] == "unreadable")
            onto, alone = ways_onto(p["osm"].get("access", []) if there else [], [[*located(v[q[0]], q[1:3]), *q[3:]] for q in r["access"]])
            doc["platforms"].append({**base, "by": r["by"], "q": r["q"], "why": r.get("why", ""), "name": p["osm"]["tags"].get("name", ""), "ref": p["osm"]["tags"].get("ref") or p["osm"]["tags"].get("local_ref", ""), "osm": p["osm"]["ids"],
                                     "ends": [r[k] and [*located(v[r[k][0]], (r[k][1], 0)), r[k][2]] for k in ("from", "to")], "length": round(chained(p, r["to"]) - chained(p, r["from"]), 1) if r["from"] and r["to"] else None,
                                     "edges": e and {"at": [located(v[e[0]], (e[1], w)) for w in e[2:4]], "wide": round(e[3] - e[2], 1), "sure": e[4], "sides": e[5]}, "surface": r["surface"],
                                     "roofs": [{"box": cornered(v[q[0]], q[1:5]), "sure": q[5]} for q in r["roofs"]], "access": onto, "access_read_alone": alone, "note": r.get("note", "")})
        else:
            v = vs[0]
            doc["crossings"].append({**base, "at": p["at"], "heading": p["heading"], "q": r["q"], "why": r.get("why", ""), "way": r["way"], "tracks": r["tracks"], "barrier": r["barrier"], "deck": r["deck"],
                                     "wide": r["wide"] and round(r["wide"][1] - r["wide"][0], 1), "posts": [[*located(v, q), *q[2:]] for q in r["posts"]], "osm": p["osm"], "note": r.get("note", ""), **({"same": p["same"]} if "same" in p else {})})
    kept = []
    for _, s in sorted(feet_, key=lambda q: (-q[0], q[1]["picture"], q[1]["row"], q[1]["at"])):
        if not any(one_support(s, t) for t in kept if (s["picture"], s["row"]) != (t["picture"], t["row"])):
            kept.append(s)
        else:
            n["supports", "shown by another row"] += 1
    doc["supports"] = sorted(kept, key=lambda s: (s["picture"], s["row"], s["at"]))
    doc["signals"] = signals_by_place(seen, plan.get("signals", ()))
    if os.path.exists(os.path.join(out, "marks.json")):      # (tools/railway_marks.py's: the yellow plates, the fouling point markers)
        doc.update(SR.load(os.path.join(out, "marks.json")))
    log("; ".join(f"{a} {b} {k}" for (a, b), k in sorted(n.items())))
    return doc


def readings(plan, out=OUT, log=print):
    return {"format": 1, "flights": ", ".join(SR.FLOWN_BY[f].isoformat() for f in ("leafoff", "summer")), **by_place(plan, out, log)}


def judge(plan, out=OUT, log=print, railway=None):
    """The readings against what the sources hold and no reader was shown: the platforms' ends, OSM's masts and portals, its bridges over the tracks,
    its barriers; and the wire on the tracks OSM has electrified or not."""
    from scipy.spatial import cKDTree
    R, doc, n, off = railway or Railway(), by_place(plan, out, lambda *_: None), Counter(), defaultdict(list)
    by = {p["n"]: p for p in plan["pictures"]}
    for r in doc["platforms"]:
        o = by[r["picture"]]["osm"]
        if r["length"]:
            off["a platform's length against OSM's"].append(abs(r["length"] - o["length"]))
            n["platforms' length within 5 m of OSM's", abs(r["length"] - o["length"]) <= 5] += 1
        for q in r["access"]:
            n[f"OSM's {q['kind']} onto a platform: read too", bool(q["read"])] += 1
        n["platforms with a way onto them by OSM", bool(r["access"])] += r["edges"] is not None
        n["ways onto a platform the reader alone has"] += len(r["access_read_alone"])
        if o["tags"].get("shelter") in ("yes", "no") and r["q"] == "clear":
            n[f"OSM's shelter {o['tags']['shelter']}: a roof read", bool(r["roofs"])] += 1
    feet_ = np.array([q for s in doc["supports"] for q in (s["at"], s.get("to")) if q]).reshape(-1, 2)
    views = [TR.views(p)[i] for p in plan["pictures"] if p["set"] in ROWED for i in range(len(p["rows"])) if any(r["picture"] == p["n"] and r["row"] == "abcdef"[i] and r["q"] != "unreadable" for r in doc["rows"])] if doc["rows"] else []
    if len(feet_):
        tree = cKDTree(feet_)
        for x, y, t in R.masts:
            v = next((v for v in views if v.holds(x, y, 1.5)), None)
            if v is None or abs(v.uv(x, y)[1]) > HELD + 2:
                continue
            m = tree.query((x, y))[0]
            n[f"OSM's {t['power']} read within {SAME_MAST:g} m", bool(m <= SAME_MAST)] += 1
            if m <= 5:
                off["OSM's mast from the read one"].append(m)
    wired, bare = (shapely.union_all([g for g, t in R.rails if is_main(t) and t.get("electrified") == k]) for k in ("contact_line", "no"))
    for r in doc["rows"]:
        if r["wire"] in ("yes", "no") and r["q"] != "unreadable":
            m = shapely.LineString([r["from"], r["to"]]).centroid
            a, b = (math.inf if g.is_empty else g.distance(m) for g in (wired, bare))
            if min(a, b) <= 8 and abs(a - b) > 20:
                n["a wire where OSM has one, none where it has none", (r["wire"] == "yes") == (a < b)] += 1
    tree = shapely.STRtree([g for g, _ in R.overs])
    for r in doc["rows"]:
        if r["q"] == "unreadable":
            continue
        line = shapely.LineString([r["from"], r["to"]])
        has = any(crosses(R.overs[i][0], line) for i in tree.query(line).tolist())
        read = any(o["picture"] == r["picture"] and o["row"] == r["row"] and o["what"] == "bridge" for o in doc["over"])
        n[f"OSM has {'a' if has else 'no'} bridge over the row: read so", has == read] += 1
    for r in (r for r in doc["crossings"] if "same" not in r):
        has = r["osm"]["barrier"]
        if has and r["barrier"] != "?":
            n["a barrier or none as OSM says", (r["barrier"] == "none") == (has == ["no"])] += 1
        if r["way"] in ("road", "foot"):
            n["road or foot as OSM says", (r["way"] == "road") == (r["osm"]["kind"] == "level_crossing")] += 1
    rows = {k[0] if isinstance(k, tuple) else k: (n[k[0], True], n[k[0], True] + n[k[0], False]) if isinstance(k, tuple) else n[k] for k in n}
    rows.update({f"{k}, m (median, 90 %)": SR.shares(v) for k, v in off.items()})
    TR.tally(rows, log)
    return rows


def crosses(bridge, line):
    """Whether a bridge passes over a row's middle line at 20 degrees or more."""
    got = bridge.intersection(line)
    if got.is_empty:
        return False
    p, (a, b) = got.representative_point(), shapely.get_coordinates(line)
    m = bridge.project(p)
    c, d = bridge.interpolate(max(0.0, m - 3)), bridge.interpolate(min(bridge.length, m + 3))
    turn = abs((math.atan2(d.y - c.y, d.x - c.x) - math.atan2(b[1] - a[1], b[0] - a[0]) + math.pi / 2) % math.pi - math.pi / 2)
    return turn >= math.radians(20)


# ---------------------------------------------------------------------------------------------------------------------
# the pack

PACKED = ("plan.json", "draws.json", "sun.json", "sun-august.json", "batches.json", "journal.json", "marks.json")


def gather(plan, out=OUT, raw=RAW, log=print):
    """Every reading by place, and every reader's file with the plan and the draws, into raw/railway-reading/."""
    doc = readings(plan, out, log)
    pack = {"read": {}, "files": {k: SR.load(os.path.join(out, k)) for k in PACKED if os.path.exists(os.path.join(out, k))}, "readings": doc}
    for path in sorted(glob.glob(os.path.join(out, "read", "*.json")) + glob.glob(os.path.join(out, "calibration", "*", "read", "*.json")) + glob.glob(os.path.join(out, "marks", "read", "*.json"))):
        pack["read"][os.path.relpath(path, out).replace(os.sep, "/")] = SR.load(path)
    a, b = SR.squeezed(os.path.join(raw, "readings.json.gz"), doc), SR.squeezed(os.path.join(raw, "readers.json.gz"), pack)
    log(f"{raw}: readings.json.gz {a / 1000:.0f} kB, readers.json.gz {b / 1000:.0f} kB")
    return doc


def same(path, log=print):
    """Whether a pack unpacked into an empty folder gives the readings by place it holds: the proof that a pack is whole."""
    import tempfile
    doc = SR.load(path)
    with tempfile.TemporaryDirectory() as tmp:
        TR.unpack(path, tmp, log=lambda *_: None)
        got = readings(SR.load(os.path.join(tmp, "plan.json")), tmp, log=lambda *_: None)
    differ = sorted(k for k in set(got) | set(doc["readings"]) if json.dumps(got.get(k), sort_keys=True) != json.dumps(doc["readings"].get(k), sort_keys=True))
    log(f"{path}: {len(doc['read'])} readers' files unpacked give " + ("the same readings by place" if not differ else f"other readings in {differ}"))
    return not differ


BLIND = {"platform": 15, "track": 25, "crossing": 10, "yard": 10}     # pictures of an independent check's sample


def sample(plan, held, read, seed, times=1):
    """What an independent reader reads again before any use: {set: [numbers]}, by a seed of the check's own, of the pictures that were read (`read`)
    and that neither the calibration nor the second reader had; `times` BLIND's numbers."""
    rnd, out = random.Random(seed), {}
    for which, k in BLIND.items():
        done = {n for v in held[which].values() for n in v}
        left = [p["n"] for p in plan["pictures"] if p["set"] == which and p["n"] not in done and p["n"] in read and "same" not in p]
        out[which] = sorted(rnd.sample(left, min(k * times, len(left))))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("plan", "tiles", "fetch", "sun", "pictures", "draws", "batches", "progress", "judge", "gather"):
        ap.add_argument(f"--{name}", action="store_true")
    ap.add_argument("--only", help="these pictures: 12,20-31")
    ap.add_argument("--step", type=int, default=30, help="--tiles: so many pictures at a time, both flights of them before the next")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--ran", nargs=3, metavar=("BATCH", "READER", "TOKENS"), help="a reader's run into the journal")
    ap.add_argument("--agree", nargs=2, metavar=("A", "B"), help="two readers' letters")
    ap.add_argument("--same", metavar="FILE", help="a pack unpacked gives the same readings by place")
    ap.add_argument("--unpack", metavar="FILE")
    ap.add_argument("--blind", action="store_true", help="--unpack: the plan and the draws alone, nothing a reader wrote")
    ap.add_argument("--sample", type=int, metavar="SEED", help="the pictures an independent check reads again")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--raw", default=RAW, help="--gather: where to")
    a = ap.parse_args(argv)
    if a.same:
        return 0 if same(a.same) else 1
    os.makedirs(a.out, exist_ok=True)
    at = lambda name: os.path.join(a.out, name)   # noqa: E731
    only = SR.ranged(a.only) if a.only else None
    if a.unpack:
        TR.unpack(a.unpack, a.out, blind=a.blind)
    if a.plan:
        SR.save(at("plan.json"), planned())
    plan = SR.load(at("plan.json")) if os.path.exists(at("plan.json")) else None
    if plan is None:
        raise SystemExit(f"railway_reading: no plan in {a.out}; --plan makes it")
    if a.draws:
        SR.save(at("draws.json"), draws(plan))
    if a.batches:
        SR.save(at("batches.json"), batches(plan, SR.load(at("draws.json"))))
    if a.tiles and not TR.tiles([p for p in plan["pictures"] if only is None or p["n"] in only], a.fetch, step=a.step,
                                said=(lambda **kw: TR.journal(a.out, what="tiles", **kw)) if a.fetch else None):
        return 1
    if a.sun:
        import lane_marks
        for f, far in (("leafoff", 6.0), ("summer", 4.0)):
            got = SR.sun(lane_marks.Photo(f, fetch=False, log=lambda *_: None), TR.dpp_poles() + SR.known_poles(ROOT), far=far)
            SR.save(at(SR.SUN_FILE[f]), {"flight": f, "poles": sorted(got)})
    if a.ran:
        TR.journal(a.out, what="run", batch=a.ran[0], reader=a.ran[1], tokens=int(a.ran[2]), model=READERS.get(a.ran[1], "?"))
    if a.pictures and pictures(plan, only, a.out):
        return 1
    if a.progress:
        TR.progress(plan, a.out)
    if a.check:
        got = SR.load(at("batches.json")) if os.path.exists(at("batches.json")) else {}
        early = {n for k, b in got.items() if k.rstrip("0123456789") == "G" for n in b["pictures"]}
        return 1 if checked(a.check, plan, got.get(os.path.basename(a.check)[2:-5], {}).get("pictures"), before=early) else 0
    if a.agree:
        agree(SR.reader(a.agree[0], a.out), SR.reader(a.agree[1], a.out), plan, only)
    if a.judge:
        judge(plan, a.out)
    if a.gather:
        gather(plan, a.out, a.raw)
    if a.sample is not None:
        read = {n for r in SR.everyone(a.out).values() for n in r} or {p["n"] for p in plan["pictures"]}
        print(json.dumps(sample(plan, SR.load(at("draws.json")), read, a.sample)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
