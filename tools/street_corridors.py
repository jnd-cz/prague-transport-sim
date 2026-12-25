# SPDX-License-Identifier: AGPL-3.0-or-later
"""The streets between the read junctions beyond the tram streets (#1541, part of #556): their sections for tools/street_reading.py's
pictures and readers, a sample drawn from them, and the readers and the build held against each other.

    python -P -E tools/street_corridors.py --plan                    # every section: reports/street-reading-corridors/all.json, and the counts
    python -P -E tools/street_corridors.py --draw 100 --seed 1541    # the sample, by street class: plan.json (what street_reading.py reads)
    python -P -E tools/street_corridors.py --tiles                   # the sample's orthophoto tiles by flight, here and to fetch
    python -P -E tools/street_corridors.py --pictures [--fetch]      # NNNN.jpg of April, NNNN.aug.jpg of August, NNNN.long.jpg
    python -P -E tools/street_reading.py --out reports/street-reading-corridors --check FILE
    python -P -E tools/street_corridors.py --table A B C [--judge J] # readers against each other, the build against each, by attribute
    python -P -E tools/street_corridors.py --ends A B C              # the sections' lanes against the junction readings' at the mouths
    python -P -E tools/street_corridors.py --kerbs A B C             # their lanes and the build's against the survey's road
    python -P -E tools/street_corridors.py --unpack                  # the records of the calibration, for the four above
    python -P -E tools/street_corridors.py --build 6123 --of A       # NNNN.build-A.jpg: the build left, the reader right, outlined

**The set** (`between`): the main streets and bus streets of tools/junction_corridors.py (tertiary and up, or BUS_TRIPS bus trips a
working day), up to its `along` metres from a junction of the tram's set, that run from one read junction to another; what ends
nowhere is left out, and so are tunnels, service roads and busways. A street is cut at the read junctions and then into sections as
street_reading.planned cuts the tram streets: up to 50 m, one for a street OSM draws as two ways. A section is left out where half of
it lies within TRACK m of a route's track or within DONE m of a junction of the tram's set: #1497 has read those.

**The sample** (`drawn`): each class of STRATA has its share of the sections, by the seed, so the sample's plain mean is the set's.

**Two flights.** The strips are read on April's picture (leaf-off, the finer one). August's shows the same place in other light, with
other cars, under leaves; it is the newer. What lies in both is lasting. The long view stands in for the neighbouring pictures the tram
streets' readers had: the word BUS stands only every 50 to 150 m, so one section alone cannot tell a bus lane.

**Over an edge** (`strays`): a lane that lies OVER m or more on what the other has as parking, an island or a platform, or past the
road's edge there. It says whether a disagreement would put cars where none can drive. None of this writes anything the build reads.
"""
import argparse
import gzip
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import lane_reading as lr  # noqa: E402
import street_reading as sr  # noqa: E402
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "reports", "street-reading-corridors")
FIRST = 6001         # no number is one of the tram streets' pictures (1-5335)
TRACK = 15.0         # m from a route's track: the tram streets' own pictures show it
DONE = 50.0          # m from a tram junction: its street ends are read (#1497)
STRATA = {"trunk": ("motorway", "trunk"), "primary": ("primary",), "secondary": ("secondary",), "tertiary": ("tertiary",),
          "bus street": ("unclassified", "residential", "living_street", "road")}
FLIGHTS = (("", "leafoff"), (".aug", "summer"))
OVER = 0.5           # m: a lane this far on another's parking or past its road's edge is over it
LONG, LONG_SCALE = 100.0, 10   # m of street shown before and after a section in its long view, px a metre
ON = 1.0             # m of surveyed road under a lane, from which the survey is taken to know its place
KEPT = os.path.join(ROOT, "docs", "research", "street-reading-beyond-2026-12.json.gz")     # the sample, the readers' and the judge's records
MOUTH = 14.0         # m along the street between a mouth's ruler and the row it is held to
NO_CARS = ("parking", "angled", "median", "platform")
ATTRIBUTES = (("lane count", ("lane count",)), ("bus lane", ("bus lane",)), ("cycle lane", ("cycle lane",)),
              ("parking", ("parking missing", "parking extra", "parking angle")), ("width or place", ("width", "place")), ("on the rails", ("on the rails",)))


def save(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------------------------------------------------
# the set

def stratum(cls):
    return next((k for k, v in STRATA.items() if cls.removesuffix("_link") in v), None)


def between(edges, stops):
    """The edges {id: (a, b, points)} that lead from one node of `stops` to another, or back to it: what ends nowhere falls off, end by end."""
    left = dict(edges)
    while True:
        n = Counter(k for a, b, _ in left.values() for k in (a, b))
        loose = [e for e, (a, b, _) in left.items() if any(n[k] == 1 and k not in stops for k in (a, b))]
        if not loose:
            return left
        for e in loose:
            del left[e]


def cut_at(edges, stops):
    """The edges with an end of its own at each of `stops`, so that no chain runs on through a read junction."""
    return {e: ((a, e, 0) if a in stops else a, (b, e, 1) if b in stops else b, p) for e, (a, b, p) in edges.items()}


def plan(log=print):
    import city_lanes as cl
    import junction_corridors as jc
    import junction_paths as jp
    import junction_reading as jr
    city = jr.City()
    E, xy, classes = city.E, city.R["nodes"]["xy"], city.R["classes"]
    day, shapes = jc.bus_shapes(os.path.join(ROOT, "raw", "PID_GTFS.zip"))
    with gzip.open(jc.KEPT_READERS, "rt", encoding="utf-8") as f:     # (the set as it was read, #1524)
        junctions = json.load(f)["files"]["plan.json"]
    if (junctions["lanes"], junctions["roads"]) != (city.doc["build"], city.R["build"]):
        raise SystemExit("street_corridors: the junctions were read on another build of the roads or lanes than data/ has")
    of = {r["id"]: r for r in city.junctions}
    level = [r for r in city.junctions if not r["fork"] and not r.get("driveway") and jr.level_of(r, city) == 0]
    near = jp.near_lines(level, xy, city.routes, city.tracks, city.load("city.structures.json"), far=jc.ALONG + 100)
    tram = [(r, h) for r, (h, d, _) in zip(level, near) if d is not None and d <= jr.NEAR]
    read = {n: j["n"] for j in junctions["junctions"] for n in of[j["rec"]]["nodes"]}
    at_tram = {n for r, _ in tram for n in r["nodes"]}
    stops = set(read) | at_tram
    tree = shapely.STRtree(np.asarray([s[0] for s in shapes], dtype=object))
    main = {e for e in range(len(E["a"])) if E["car"][e] and jc.is_main(classes[E["cls"][e]])}
    use = main | jc.bus_edges(city, shapes, tree)      # (some minutes)
    D = jc.reach(E, use, at_tram)
    inner = {frozenset(r["nodes"]) for r in of.values()}
    inside = {n: i for i, s in enumerate(inner) for n in s}
    P = {e: cl.points(E["xy"][e]) for e in sorted(use) if stratum(classes[E["cls"][e]]) and E["car"][e] and E["level"][e] >= 0
         and min(D.get(E["a"][e], math.inf), D.get(E["b"][e], math.inf)) <= jc.ALONG
         and not (E["a"][e] in stops and inside.get(E["a"][e]) == inside.get(E["b"][e]) is not None)}
    edges = between({e: (E["a"][e], E["b"][e], p) for e, p in P.items()}, stops)
    log(f"{len(P)} edges of main and bus streets within {jc.ALONG:g} m, {len(edges)} between read junctions, "
        f"{sum(E['length'][e] for e in edges) / 1e6:.1f} km as OSM draws them")
    pics = sr.planned(cut_at(edges, stops))
    used = sorted({p[0] for r in city.routes["routes"] for p in r["edges"]})
    tracks = shapely.STRtree(np.asarray([shapely.LineString(city.tracks[k]) for k in used], dtype=object))
    halls = shapely.STRtree(np.asarray([h for _, h in tram], dtype=object))
    ids = sorted(edges)
    lines = np.asarray([shapely.LineString(edges[e][2]) for e in ids], dtype=object)
    streets = shapely.STRtree(lines)
    out, n = [], Counter()
    for p in pics:
        pts = shapely.points(np.asarray(p["line"]))
        beside = np.zeros(len(pts), bool)
        for t, r in ((tracks, TRACK), (halls, DONE)):
            beside[t.query(pts, predicate="dwithin", distance=r)[0]] = True
        if beside.mean() >= 0.5:
            n["read by #1497"] += 1
            continue
        mid = np.asarray(p["line"][len(p["line"]) // 2])
        e = ids[min(streets.query(shapely.Point(mid), predicate="dwithin", distance=3.0).tolist(), key=lambda i: shapely.distance(lines[i], shapely.Point(mid)))]
        ends = [min((read[k] for k in (E["a"][e], E["b"][e]) if k in read and math.dist(p["line"][i], np.asarray(edges[e][2])[0 if k == E["a"][e] else -1]) < 1), default=0)
                for i in (0, -1)]
        x, y = mid
        rec = {"n": FIRST + len(out), "length": p["length"], "line": p["line"], "id": f"{round(x)},{round(y)}", "edge": e, "class": stratum(classes[E["cls"][e]]),
               "osm": classes[E["cls"][e]], "ends": ends}
        out.append(rec)
        n[rec["class"]] += 1
    km = Counter()
    for p in out:
        km[p["class"]] += p["length"] / 1000
    log(f"{len(out)} sections, {sum(km.values()):.1f} km of street; left out as read with the tram streets {n['read by #1497']}")
    for k in STRATA:
        log(f"  {k}: {n[k]} sections, {km[k]:.1f} km")
    return {"flight": "leafoff", "roads": city.R["build"], "lanes": city.doc["build"], "bus day": day, "pictures": out}


def shares(counts, n):
    """n parted among the strata by their counts: whole numbers, the largest remainders first."""
    total = sum(counts.values())
    want = {k: n * v / total for k, v in counts.items()}
    out = {k: int(v) for k, v in want.items()}
    for k in sorted(want, key=lambda k: (out[k] - want[k], k))[:n - sum(out.values())]:
        out[k] += 1
    return out


def drawn(doc, n, seed):
    """The sample's sections: each stratum's share, by the seed."""
    of = defaultdict(list)
    for p in doc["pictures"]:
        of[p["class"]].append(p["n"])
    rng, take = random.Random(seed), set()
    for k, m in sorted(shares({k: len(v) for k, v in of.items()}, n).items()):
        take |= set(rng.sample(sorted(of[k]), m))
    return {**doc, "draw": {"n": n, "seed": seed, "of": len(doc["pictures"])}, "pictures": [p for p in doc["pictures"] if p["n"] in take]}


# ---------------------------------------------------------------------------------------------------------------------
# the pictures

def tiles(doc, pics=None):
    """The tiles (i, j) the pictures of the document need; pics: with the long views, of these sections' streets."""
    from lane_marks import TILE
    need = set()
    for p in doc["pictures"]:
        r, c = np.meshgrid(np.arange(-sr.MARGIN - 0.1, p["length"] + sr.MARGIN + 0.2, 1.0), np.linspace(-sr.HALF - 0.1, sr.HALF + 0.1, 30))
        x, y = sr.frame(p["line"], r, c)
        need |= set(zip(np.floor(x / TILE).astype(int).ravel().tolist(), np.floor(y / TILE).astype(int).ravel().tolist()))
        if pics is not None:
            line, before = onward(pics, p)
            r, c = np.meshgrid(np.arange(before - LONG - 1, before + p["length"] + LONG + 1, 1.0), np.linspace(-sr.HALF - 0.1, sr.HALF + 0.1, 30))
            x, y = sr.frame(line, r, c)
            need |= set(zip(np.floor(x / TILE).astype(int).ravel().tolist(), np.floor(y / TILE).astype(int).ravel().tolist()))
    return need


def of_classes(doc, classes):
    """The sections of some strata, in the order they follow each other along the streets (their numbers'); `new` where a street begins."""
    pics, last = [], None
    for p in doc["pictures"]:
        if p["class"] in classes:
            pics.append({**p, "new": last is None or math.dist(p["line"][0], last) > 1.0})
            last = p["line"][-1]
    return {**doc, "pictures": pics}


def onward(pics, p, far=LONG):
    """The section's street from `far` m before it to `far` m after it, along the sections of `pics` that go on from its ends (straight on where
    none does): (points, how many m of it lie before the section)."""
    ends = [(np.asarray(q["line"], float), q["n"]) for q in pics]

    def on(line):
        used, got = {p["n"]}, np.asarray(line, float)
        whole = lambda a: float(np.hypot(*np.diff(a, axis=0).T).sum())   # noqa: E731
        start = whole(got)
        while whole(got) - start < far:
            nxt = next(((n, q) for a, n in ends if n not in used for q in (a, a[::-1]) if math.dist(q[0], got[-1]) < 1.0 and sr.bend(got, q) <= sr.TURN_ON), None)
            if nxt is None:
                u = got[-1] - got[-3]
                return np.concatenate([got, [got[-1] + u / math.hypot(*u) * (far - (whole(got) - start) + 1)]])
            used.add(nxt[0])
            got = np.concatenate([got, nxt[1][1:]])
        return got
    line = np.asarray(p["line"], float)
    after, before = on(line)[len(line):], on(line[::-1])[len(line):]
    return np.concatenate([before[::-1], line, after]), float(np.hypot(*np.diff(np.concatenate([before[::-1], line[:1]]), axis=0).T).sum())


def long_view(photo, pics, p):
    """The street over LONG m before and after the section in three columns, the first left, up the street: for what recurs along it (the word BUS).
    Two pairs of yellow ticks: the section. None where a tile is missing."""
    from PIL import Image, ImageDraw
    line, before = onward(pics, p)
    y0, part, w = before - LONG, (2 * LONG + p["length"]) / 3, int(2 * sr.HALF * LONG_SCALE)
    h, cols = int(part * LONG_SCALE), []
    for k in range(3):
        c, r = np.meshgrid((np.arange(w) + 0.5) / LONG_SCALE - sr.HALF, y0 + (k + 1) * part - (np.arange(h) + 0.5) / LONG_SCALE)
        got = photo.at(*sr.frame(line, r, c))
        if got is None:
            return None
        im = Image.fromarray(lr.lifted(np.clip(got, 0, 255).astype(np.uint8)))
        d = ImageDraw.Draw(im)
        for m in (before, before + p["length"]):
            y = h - (m - y0 - k * part) * LONG_SCALE
            for x in ((0, 22), (w - 22, w)):
                d.line((x[0], y, x[1], y), fill=sr.YELLOW, width=4)
        cols.append(im)
    out = Image.new("RGB", (3 * w + 20, h), (20, 20, 20))
    for k, im in enumerate(cols):
        out.paste(im, (k * (w + 10), 0))
    return out


def longs(doc, whole, fetch=False, out=OUT, log=print):
    """NNNN.long.jpg of the sections, April's."""
    import lane_marks
    photo, missing = lane_marks.Photo(fetch=fetch, log=log), []
    for p in doc["pictures"]:
        at = os.path.join(out, f"{p['n']:04d}.long.jpg")
        if not os.path.exists(at):
            im = long_view(photo, whole["pictures"], p)
            if im is None:
                missing.append(p["n"])
            else:
                im.save(at, quality=88)
    log(f"long views in {out}; tiles fetched {photo.asked}" + (f"; a tile missing at {missing} (--fetch)" if missing else ""))


def pictures(doc, only=None, fetch=False, out=OUT, log=print, shade=False):
    """NNNN.jpg and NNNN.aug.jpg (and their .lift) of the sections, one frame and one ruler; one drawn already is left. shade: August's only
    where April's has a .lift, a fifth of it dark."""
    import lane_marks
    photos = {name: lane_marks.Photo(flight=f, fetch=fetch, log=log) for name, f in FLIGHTS}
    done, missing = 0, []
    for p in doc["pictures"]:
        for name, photo in photos.items():
            at = os.path.join(out, f"{p['n']:04d}{name}.jpg")
            if (only and p["n"] not in only) or os.path.exists(at) or (shade and name and not os.path.exists(os.path.join(out, f"{p['n']:04d}.lift.jpg"))):
                continue
            got = sr.draw(photo, p)
            if got is None:
                missing.append(f"{p['n']}{name}")
                continue
            if got[1] is not None:
                got[1].save(at[:-4] + ".lift.jpg", quality=90)
            got[0].save(at, quality=90)
            done += 1
    log(f"{done} pictures in {out}; tiles fetched " + ", ".join(f"{p.asked} {p.flight}" for p in photos.values())
        + (f"; a tile missing at {missing} (--fetch)" if missing else ""))
    return missing


def outlined(doc, n, who, net, out=OUT, y=None):
    """NNNN.build-WHO.jpg: April's picture twice, the build's strips outlined on the left and the reader's on the right."""
    from PIL import Image, ImageDraw
    import lane_marks
    p = next(p for p in doc["pictures"] if p["n"] == n)
    rows = sorted(sr.against(net, doc, {n: sr.reader(who, out)[n]}), key=lambda r: r[1])
    photo = lane_marks.Photo(fetch=False)
    sides = []
    for k in (5, 4):
        got = sr.draw(photo, p)
        im = got[1] or got[0]
        d, f = ImageDraw.Draw(im), lr.font(15)
        X, Y = lambda m: sr.RULER + (m + sr.HALF) * sr.SCALE, lambda m: sr.RULER + (p["length"] + sr.MARGIN - m) * sr.SCALE   # noqa: E731
        for i, r in enumerate(rows):
            lo = (rows[i - 1][1] + r[1]) / 2 + 0.6 if i else max(r[1] - 9, 0)
            hi = (rows[i + 1][1] + r[1]) / 2 - 0.6 if i + 1 < len(rows) else min(r[1] + 9, p["length"])
            for j, s in enumerate(x for x in r[k] if x[3] > -sr.HALF and x[2] < sr.HALF):
                col = lr.COLOURS[s[0]]
                a, b = max(s[2], -sr.HALF), min(s[3], sr.HALF)
                if (b - a) * sr.SCALE < 8 or hi - lo < 0.5:
                    continue
                d.rectangle((X(a) + 2, Y(hi), X(b) - 2, Y(lo)), outline=col, width=3)
                name = {"drive": "lane", "rails": "on rails"}.get(s[0], s[0]) + {1: " ^", -1: " v", 0: ""}[s[1]]
                d.text(((X(a) + X(b)) / 2, Y(r[1]) + (0 if j % 2 else -34)), f"{name}\n{s[3] - s[2]:.1f}", fill=col, font=f, anchor="ma", align="center",
                       stroke_width=2, stroke_fill=(0, 0, 0))
        sides.append(im)
    w, h = sides[0].size
    both = Image.new("RGB", (2 * w + 10, h), (20, 20, 20))
    both.paste(sides[0], (0, 0))
    both.paste(sides[1], (w + 10, 0))
    path = os.path.join(out, f"{n:04d}.build-{who}.jpg")
    both.save(path, quality=88)
    return path


# ---------------------------------------------------------------------------------------------------------------------
# who agrees with whom

def tally(rows):
    """Rows as `against` and `between_readers` give them, by attribute: {"rows", "right", "same lanes", attribute: rows that agree in it}. What
    cannot be compared because the lanes differ (width, place) counts as not agreeing only in the count."""
    n = Counter(rows=len(rows))
    for r in rows:
        bad = set(lr.faults_of(r[3]))
        n["right"] += not bad
        for name, faults in ATTRIBUTES:
            n[name] += not bad & set(faults)
        n["same lanes"] += "lane count" not in bad
        n["lanes, bus, cycle and parking"] += not bad - {"width", "place"}
    return n


def strays(mine, other):
    """The car lanes of `other`'s strips (kind, way, from, to) that lie OVER m or more on what `mine` has as no road for cars, by what lies there."""
    n, lo, hi = Counter(), *lr.span_of(mine)
    cut = {s[2] for s in mine if s[2] <= -sr.HALF + 0.05} | {s[3] for s in mine if s[3] >= sr.HALF - 0.05}
    for s in lr.lanes_of(lr.within(other, (lo, hi))):
        n["lanes"] += 1
        on = Counter()
        for m in mine:
            if m[0] in NO_CARS:
                on["parked cars" if m[0] in ("parking", "angled") else "an island"] += max(0.0, min(s[3], m[3]) - max(s[2], m[2]))
        on["the kerb"] = (0.0 if lo in cut else max(0.0, lo - s[2])) + (0.0 if hi in cut else max(0.0, s[3] - hi))
        hit = [k for k, v in on.items() if v >= OVER - 1e-9]
        n.update(hit)
        n["any"] += bool(hit)
    return n


def in_works(doc, readers):
    """The sections two readers or more call road works or temporary marking: out of the table, as #1497 leaves its own out."""
    n = Counter(k for r in readers.values() for k, x in r.items() if x.get("works"))
    return {k for k, v in n.items() if v >= 2}


def table(doc, readers, net, judge=None, log=print):
    """The readers {name: records} against each other, both ways round, and the build against each."""
    out_of = in_works(doc, readers)
    keep = lambda r: {k: v for k, v in r.items() if k not in out_of}   # noqa: E731
    who = {n: keep(r) for n, r in readers.items()}
    pairs = [(a, b) for a in who for b in who if a != b]
    sets = {"a reader against a reader": [x for a, b in pairs for x in sr.between_readers(doc, who[a], who[b])],
            "today's build against a reader": [x for a in who for x in sr.against(net, doc, who[a])]}
    for a in who:
        sets[f"today's build against {a}"] = sr.against(net, doc, who[a])
    for a, b in pairs:
        if a < b:
            sets[f"{b} against {a}"] = sr.between_readers(doc, who[a], who[b])
    if judge is not None:
        judge = keep(judge)
        sets["today's build against the judge"] = sr.against(net, doc, judge)
        for a in who:
            sets[f"{a} against the judge"] = sr.between_readers(doc, judge, who[a])
    cls = {p["n"]: p["class"] for p in doc["pictures"]}
    log(f"road works, left out: {sorted(out_of) or 'none'}")
    names = ["right", "lanes, bus, cycle and parking", *(k for k, _ in ATTRIBUTES)]
    log("| | rows | " + " | ".join(names) + " | lanes over a kerb, an island or parked cars |")
    log("|---" * (len(names) + 3) + "|")
    got = {}
    for name, rows in sets.items():
        n, s = tally(rows), Counter()
        for r in rows:
            s.update(strays(r[4], r[5]))
        got[name] = {"tally": dict(n), "strays": dict(s), "by class": {k: dict(tally([r for r in rows if cls[r[0]] == k])) for k in STRATA}}
        cells = [f"{n[k] / max(1, (n['same lanes'] if k == 'width or place' else n['rows'])) * 100:.0f} %" for k in names]
        if n["rows"]:
            cells[-2] = f"{(n['width or place'] - (n['rows'] - n['same lanes'])) / max(1, n['same lanes']) * 100:.0f} %"
        log(f"| {name} | {n['rows']} | " + " | ".join(cells) + f" | {s['any']} of {s['lanes']} (parked cars {s['parked cars']}, an island {s['an island']}, the kerb {s['the kerb']}) |")
    log("(width or place: of the rows with the same lanes)")
    log("\nby class, right in every respect:")
    for name in ("a reader against a reader", "today's build against a reader"):
        log(f"  {name}: " + ", ".join(f"{k} {v.get('right', 0)} of {v.get('rows', 0)}" for k, v in got[name]["by class"].items()))
    return got


def off_the_road(road, step=0.1):
    """m of a lane's width that lie on no surveyed road; None where under ON m of road lie beneath it: there the survey has a gap, not a kerb.
    road: whether the survey has road at offsets `step` m apart from the strip's left edge."""
    on = float(np.count_nonzero(road)) * step
    return None if on < ON else len(road) * step - on


def past_the_survey(doc, rows, surface, log=print, name=""):
    """The car lanes of `rows` (as `against` gives them: the strips under test last) that lie OVER m or more off the survey's road (`off_the_road`): a
    check no reader has a hand in. {"lanes", "over", "not surveyed", "sections"}."""
    import junction_paths as jp
    line, n, where = {p["n"]: p["line"] for p in doc["pictures"]}, Counter(), set()
    for r in rows:
        for s in lr.lanes_of(lr.within(r[5], lr.span_of(r[4]))):
            if s[2] < -sr.HALF or s[3] > sr.HALF:
                continue
            o, y = np.arange(s[2] + 0.05, s[3], 0.1), r[1] + np.arange(-1.0, 1.01, 0.5)
            q = sr.frame(line[r[0]], np.repeat(y, len(o)), np.tile(o, len(y)))
            m = off_the_road(((surface.at(*q) & jp.ROADISH) > 0).reshape(len(y), len(o)).mean(axis=0) > 0.5)     # (at most of the five heights)
            if m is None:
                n["not surveyed"] += 1
                continue
            n["lanes"] += 1
            if m >= OVER - 1e-9:
                n["over"] += 1
                where.add(r[0])
    log(f"{name}: {n['over']} of {n['lanes']} lanes lie {OVER:g} m or more off the surveyed road, in {len(where)} sections {sorted(where)}; not surveyed {n['not surveyed']}")
    return {**n, "sections": sorted(where)}


# ---------------------------------------------------------------------------------------------------------------------
# the ends

def ends(doc, readers, log=print):
    """Each mouth the junction readings hand over within a section's picture, against the row nearest it: the lanes of a car or a bus each way,
    and their middles. {reader: Counter}."""
    import city_lanes as cl
    import junction_paths as jp
    E = cl_edges()
    mouths = jp.street_ends(cl.junctions_read(), E)
    out = {}
    for who, read in readers.items():
        n, off, named = Counter(), [], []
        for p in doc["pictures"]:
            r = read.get(p["n"])
            if not r or r["quality"] == "unreadable" or r.get("works"):
                continue
            line = np.asarray(p["line"])
            for (e, into), m in mouths.items():
                y, x, t = place(line, m["at"])
                if abs(x) > 9 or not -sr.MARGIN <= y <= p["length"] + sr.MARGIN:
                    continue
                pts = np.asarray(cl.points(E["xy"][e]))
                way = (pts[-1] - pts[-2]) if into > 0 else (pts[0] - pts[1])
                cos = float(way @ t) / (math.hypot(*way) or 1)
                if abs(cos) < math.cos(math.radians(30)):
                    continue
                n["mouths in a picture"] += 1
                if m["guessed"]:
                    n["left out: a lane there was a guess"] += 1
                    continue
                row = min(r["rows"], key=lambda q: abs(q[0] - y), default=None)
                if row is None or abs(row[0] - y) > MOUTH:
                    n[f"left out: no row within {MOUTH:g} m"] += 1
                    continue
                up = 1 if cos > 0 else -1
                theirs = sorted((place(line, s[2])[1], {"in": up, "out": -up, "both": 0}.get(s[1], 0), s[0]) for s in m["lanes"] if s[0] in sr.DRIVEN)
                mine = sorted(((s[2] + s[3]) / 2, s[1], s[0]) for s in row[1] if s[0] in sr.DRIVEN)
                if not E["oneway"][e] or len({w for _, w, _ in theirs}) > 1:
                    pass
                elif theirs and any(w == theirs[0][1] for _, w, _ in mine):    # (one carriageway of two: its own way's lanes)
                    mine = [s for s in mine if s[1] == theirs[0][1]]
                n["held against each other"] += 1
                if Counter(w for _, w, _ in mine) == Counter(w for _, w, _ in theirs):
                    n["the same lanes each way"] += 1
                    d = [abs(a[0] - b[0]) for a, b in zip(mine, theirs)]
                    off += d
                    n["and every middle within 0.5 m"] += max(d) <= 0.5
                    n["and every middle within 1 m"] += max(d) <= 1.0
                else:
                    n["another count or way"] += 1
                    n["  of them the street has fewer"] += len(mine) < len(theirs)
                    n["  of them the street has more"] += len(mine) > len(theirs)
                    named.append(f"{p['n']} y{row[0]} {m['id']} {m['arm']}: street {[(w, k) for _, w, k in mine]}, junction {[(w, k) for _, w, k in theirs]}")
        out[who] = n
        log(f"{who}: " + "; ".join(f"{k.strip()} {v}" for k, v in n.items()) + (f"; middles apart, median {np.median(off):.2f} m" if off else ""))
        for t in named:
            log("   " + t)
    return out


def cl_edges():
    return lr.load("city.roads.json")["edges"]


def place(line, at):
    """(m along the picture's line, m to its right, the line's way there) of a point of the city; past its ends straight on."""
    p, q = np.asarray(line, float), np.asarray(at, float)
    d = np.diff(p, axis=0)
    ln = np.hypot(d[:, 0], d[:, 1])
    cum = np.concatenate([[0], np.cumsum(ln)])
    t = ((q - p[:-1]) * d).sum(axis=1) / ln
    c = np.clip(t, 0, ln)
    k = int(np.argmin(np.hypot(*(p[:-1] + d * (c / ln)[:, None] - q).T)))
    u = d[k] / ln[k]
    y = t[k] if (k == 0 and t[k] < 0) or (k == len(d) - 1 and t[k] > ln[k]) else c[k]
    v = q - (p[k] + u * y)
    return float(cum[k] + y), float(v[0] * u[1] - v[1] * u[0]), u


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--draw", type=int, metavar="N")
    ap.add_argument("--seed", type=int, default=1541)
    ap.add_argument("--keep", action="store_true", help="the sample and every record of it into docs/research/")
    ap.add_argument("--unpack", action="store_true", help="and back into --out")
    ap.add_argument("--pack", default=KEPT, help="with --keep and --unpack: the file")
    ap.add_argument("--tiles", action="store_true")
    ap.add_argument("--pictures", nargs="?", const="", metavar="N,N-M")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--classes", nargs="+", choices=list(STRATA), help="every section of these classes, by street, as plan.json (in an --out of its own)")
    ap.add_argument("--shade", action="store_true", help="with --pictures: April's alone, August's where April is dark, no long views")
    ap.add_argument("--table", nargs="+", metavar="READER")
    ap.add_argument("--judge", metavar="READER")
    ap.add_argument("--root", default=ROOT, help="with --table and --build: the checkout whose data/ is judged")
    ap.add_argument("--json", help="with --table: the figures, written here")
    ap.add_argument("--ends", nargs="+", metavar="READER")
    ap.add_argument("--kerbs", nargs="+", metavar="READER", help="their lanes and the build's against the surveyed road")
    ap.add_argument("--build", metavar="N,N-M")
    ap.add_argument("--of", metavar="READER")
    a = ap.parse_args(argv)
    whole, sample = os.path.join(a.out, "all.json"), os.path.join(a.out, "plan.json")
    if a.plan:
        save(whole, plan())
    if a.classes:
        doc = of_classes(read_json(os.path.join(OUT, "all.json")), a.classes)
        save(sample, doc)
        print(f"{len(doc['pictures'])} sections of {', '.join(a.classes)}, {sum(p['new'] for p in doc['pictures'])} stretches of street")
    if a.draw:
        doc = drawn(read_json(whole), a.draw, a.seed)
        save(sample, doc)
        print(f"{len(doc['pictures'])} of {doc['draw']['of']}: {dict(Counter(p['class'] for p in doc['pictures']))}, "
              f"{sum(p['length'] for p in doc['pictures']) / 1000:.2f} km, {sum(any(p['ends']) for p in doc['pictures'])} at a junction of #1524")
    if a.keep:
        sr.pack(a.out, a.pack)
    if a.unpack:
        sr.unpack(a.out, a.pack)
    if not (a.tiles or a.pictures is not None or a.table or a.ends or a.kerbs or a.build):
        return 0
    doc = read_json(sample)
    if a.tiles:
        import lane_marks
        for name, f in FLIGHTS:
            need = tiles(doc, None if name else read_json(whole)["pictures"])     # (the long views are April's)
            photo = lane_marks.Photo(flight=f, fetch=False)
            here = sum(photo.has(*t) for t in need)
            print(f"{f}: {len(need)} tiles, {here} here, {len(need) - here} to fetch")
    if a.pictures is not None:
        os.makedirs(a.out, exist_ok=True)
        pictures(doc, sr.ranged(a.pictures) if a.pictures else None, a.fetch, a.out, shade=a.shade)
        if not a.pictures and not a.shade:
            longs(doc, read_json(whole), a.fetch, a.out)
    if a.table:
        got = table(doc, {n: sr.reader(n, a.out) for n in a.table}, lr.Network(a.root), sr.reader(a.judge, a.out) if a.judge else None)
        if a.json:
            save(a.json, got)
    if a.ends:
        ends(doc, {n: sr.reader(n, a.out) for n in a.ends})
    if a.kerbs:
        import carriageway
        read = {n: sr.reader(n, a.out) for n in a.kerbs}
        out_of, surface = in_works(doc, read), carriageway.Surface()
        read = {n: {k: v for k, v in r.items() if k not in out_of} for n, r in read.items()}
        for n, r in read.items():
            past_the_survey(doc, sr.between_readers(doc, r, r), surface, name=n)
        past_the_survey(doc, sr.against(lr.Network(a.root), doc, read[a.kerbs[0]]), surface, name=f"the build at {a.kerbs[0]}'s rows")
    if a.build:
        net = lr.Network(a.root)
        for n in sorted(sr.ranged(a.build)):
            print(outlined(doc, n, a.of, net, a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
