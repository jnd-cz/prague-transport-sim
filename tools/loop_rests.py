# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the city's timetable trams rest at the termini between their trips (#1161): data/city.rests.json, read by
src/cityRuns.js.

    python -P -E tools/loop_rests.py   # data/city.{graph,routes,speeds}.json, truth.json, raw/PID_GTFS.zip -> data/city.rests.json

A place is where the pinned feed's vehicles (tools/vehicle_runs.py) turn between two trips, named by the stop they
leave from again (and the one they arrive at, where another). A turn is keyed by the arriving route's last stop and
the departing one's first (GTFS stop IDs, `ARR>DEP`; the routes are data/city.routes.json's by the trips' shapes): the
page finds a turn's place by it on any day's feed.

A turn's tracks: where its ways round (never reversing, up to SLACK times the shortest: tools/graph_routes.py way_on)
part over tracks side by side (SIDE) near the stops (NEAR), the edge each way has to itself (its longest), named by the
side the loop turns to (inner on it, then middle, outer: tracks_of); where they do not (one way round, or ways by other streets), the
departing route's first stop ("platform"). A track: `edge`, `dir` (the way the trams run it), `front` (m along the edge
where the first waiting tram's front stands: CLEAR before the switch where the track meets the others, or the first
stop where that lies on it), `room` (m of the track behind the front, to CLEAR past the switch where it leaves the
others; a platform's: its edge behind it), `length` (m: the stretch between the switches where its ways part from
the others and meet them again; a platform's: its room), `name`. A loop track's front and room stand clear of the roads
and footways that cross it at grade (crossings_of: data/city.roads.json; the maintainer, #1161: Březiněveská's and Depo
Hostivař's trams hold short of the road): its first clear stretch from the front back that holds a pair. A fact may
name a single track of the way round (single_tracks: Bílá labuť's loop, not the street), the clear stretch holding its
point.

Each line's track (the departing trip's line): data/truth.json loopTracks where it names one (a track within
graph_routes.REST_NEAR m of its point; a fact whose points lie on several tracks gives the line all of them, `tracks`,
and the page takes the emptiest first: the user, 2026-12-09, #1161, line 19 at Depo Hostivař), else the maintainer's rule (2026-12-09, #1161): single cars with long intervals
and short stays on the shortest track, frequent lines and long waits on the longest. It is measured as `need`, the
metres of track the line's waiting trams fill on average over its hours there (each turn's wait times its tram's
length: SINGLE m for a single car, data/truth.json singleCars, DOUBLE m for a pair), the place's lines ranked by it
onto its tracks ranked by room, the least on the shortest and the most on the longest, evenly between; a line alone at
a place of several tracks takes the shortest where its most waiting at once fit, else the longest. A default only,
until a review card answers (the maintainer); the log compares it with the recorded facts. `lines`: per line its
`track` (an index into `tracks`; `tracks` where a fact gives it several, `track` the first), `by` (fact, rule, or only: its turns reach one), `need`, `most`, `car` (m), `wait`,
`interval` (medians, s) and `turns` (its keys).
"""
import argparse
import collections
import csv
import io
import json
import math
import os
import statistics
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
from atomic import replacing  # noqa: E402
import graph_routes as R  # noqa: E402
import track_graph  # noqa: E402
import vehicle_runs as VR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.rests.json")
SLACK, EXTRA, CAP, MOST = 1.8, 100.0, 2000.0, 12   # the ways round: up to SLACK x the shortest + EXTRA m, CAP m, MOST of them
NEAR = 250.0     # m: a loop's tracks lie this near the stops the line turns between (22-154 m at the 14 loops of 2026-11-30;
                 # line 5's way round from Nádraží Holešovice, which has no loop, runs through Výstaviště's 862 m on)
SIDE = 22.0      # m: a loop's tracks run side by side, each one's points this near each other track on average (6-19 m at
                 # the 14 loops; 29 m round Vozovna Motol's hall, 272 m by other streets)
CLEAR = 15.0     # m: a waiting tram's front this far before the switch where its track meets another, and the track behind
                 # it from this far past the one where it left: loop tracks 3 m apart on curves of 25-50 m radius part
                 # 2.9 m (a T3 is 2.5 m wide) 12-17 m from the switch (x = sqrt(2 R y)); not measured on the ground
SINGLE, DOUBLE = 15.2, 30.4   # m: a T3 over its couplers (src/tram.js), and a pair
QUEUE_GAP = 3.0  # m between two trams waiting one behind the other
DAY = (7 * 3600, 19 * 3600)   # s: the hours a line's interval is measured over
NAMES = {1: ["the track"], 2: ["outer", "inner"], 3: ["outer", "middle", "inner"]}
MARGIN = 1.5     # m: a waiting tram stands this far clear of a crossing's edge (the maintainer, #1161: not over a road)
FOOT_HALF = 2.0  # m: a footway's crossing half as wide (a zebra 3-4 m)
LANE = 3.25      # m: a lane, for a road's half width where it crosses (at least 3 m)
PLATFORM = "platform"


# ------------------------------------------------------------------ the ways round and their tracks
def ways_round(lengths, passes, oneway, a, b, dirs=None):
    """The ways a tram runs, never reversing, from route a's end onto route b's first edge (its way), each a list of
    edges, up to SLACK times the shortest (graph_routes.way_on) and at most MOST; `dirs` ({edge: the way it is run}) is
    filled where given."""
    s0 = R.way_on(lengths, passes, oneway, a, b)
    if s0 is None:
        return []
    bound = min(CAP, s0 * SLACK + EXTRA)
    e, d, _, t = a[-1]
    f, fd = b[0][0], b[0][1]
    out = []
    if dirs is not None:
        dirs[e] = d

    def walk(x, end, dist, trail):
        if len(out) >= MOST or dist > bound:
            return
        for (y, yend) in sorted(passes.get((x, end), ())):
            yd = 1 if yend == 0 else -1
            if oneway[y] and oneway[y] != yd:
                continue
            if y == f and yd == fd:
                out.append(trail)
                continue
            if y in trail:
                continue
            if dirs is not None:
                dirs.setdefault(y, yd)
            walk(y, 1 - yend, dist + lengths[y], trail + [y])
    walk(e, 1 if d > 0 else 0, (lengths[e] - t) if d > 0 else t, [e])
    return out


def turn_of(way, lines, dirs):
    """The way's turn (rad, + to the left): its headings' changes summed along its edges, each the way it is run."""
    pts = []
    for e in way:
        c = list(lines[e].coords)
        pts.extend(c if dirs.get(e, 1) > 0 else c[::-1])
    total, prev = 0.0, None
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        if (ax, ay) == (bx, by):
            continue
        h = math.atan2(by - ay, bx - ax)
        if prev is not None:
            total += (h - prev + math.pi) % (2 * math.pi) - math.pi
        prev = h
    return total


def tracks_of(ways, lines, dirs=None):
    """{edge: name}: the edges that tell the ways apart (in some, not all), one a way (its longest such edge), named
    outer to inner by where they lie across the way round: the inner on the side the loop turns to (the ways' turn
    summed), the outer on the other. (By the distance from the tracks' own middle, two tracks side by side swapped
    where the inner one was the longer: its points lay farther from the middle, #1161.) `dirs`: {edge: the way it is
    run}, from ways_round; an edge without one is run the way it is drawn."""
    if len(ways) < 2:
        return {}
    dirs = dirs or {}
    common = set.intersection(*(set(w) for w in ways))
    picks, way_of = [], {}
    for w in ways:
        own = [e for e in w if e not in common]
        if own:
            e = max(own, key=lambda e: lines[e].length)
            picks.append(e)
            way_of.setdefault(e, w)
    picks = list(dict.fromkeys(picks))
    if len(picks) < 2:
        return {}
    turn = sum(turn_of(w, lines, dirs) for w in ways)
    # (across the first pick, the way it is run: each pick's middle to the left (+) or the right of it)
    ref = lines[picks[0]]
    sign = 1 if dirs.get(picks[0], 1) > 0 else -1

    def left(e):
        m = lines[e].interpolate(0.5, normalized=True)
        d = ref.project(m)
        a, b = ref.interpolate(max(0.0, d - 1.0)), ref.interpolate(min(ref.length, d + 1.0))
        hx, hy = (b.x - a.x) * sign, (b.y - a.y) * sign
        q = ref.interpolate(d)
        return hx * (m.y - q.y) - hy * (m.x - q.x)
    side = {e: left(e) * (1 if turn >= 0 else -1) for e in picks}   # (+: towards the loop's inside)
    order = sorted(picks, key=lambda e: side[e])
    names = NAMES.get(len(order)) or [f"track {i + 1}" for i in range(len(order))]
    return dict(zip(order, names))


def side_by_side(named, lines):
    """How far apart a loop's tracks run (m): the most, over each track and each other, of the mean distance of its points
    from the other."""
    return max((sum(lines[y].distance(lines[x].interpolate(k / 10, normalized=True)) for k in range(11)) / 11
                for x in named for y in named if x != y), default=0.0)


def end_of(lines, r, i):
    """A route's start (i 0) or end (1) as (x, y)."""
    e, _, t0, t1 = r["edges"][-1] if i else r["edges"][0]
    p = lines[e].interpolate(t1 if i else t0)
    return (p.x, p.y)


def loop_tracks(lengths, passes, oneway, lines, pairs):
    """{k: [(edge, dir, name, behind)]} for each pair k of `pairs` ([(route a, route b)], the turns onto one first stop):
    the tracks side by side its trams may rest on between a's end and b's start, found over the ways round of all the
    pairs (lines arriving on tracks of their own, Sídliště Petřiny's 1 on the outer and 2 on the inner, have a track
    each), or none. Each the last edge of its stretch (the edges next to the named one on its way that the same ways
    run, and no other), the way it is run, the track's name and the metres of the stretch before that edge."""
    from shapely.geometry import Point
    dirs, ways, whose = {}, [], []
    for k, (a, b) in enumerate(pairs):
        for w in ways_round(lengths, passes, oneway, a["edges"], b["edges"], dirs):
            ways.append(w)
            whose.append(k)
    named = tracks_of(ways, lines, dirs)
    ends = [Point(end_of(lines, a, 1)) for a, _ in pairs] + [Point(end_of(lines, b, 0)) for _, b in pairs]
    mid = lambda x: lines[x].interpolate(0.5, normalized=True)  # noqa: E731
    # (near the stops: a way round through a loop farther on is another terminus's; side by side with another of them:
    # a way round by a track off the others is not one, Slivenec's 163 23-29 m off its 164 and 162 (6.9 m apart); none,
    # ways round by other streets, junction legs or a depot's hall)
    near = [x for x in named if min(mid(x).distance(p) for p in ends) <= NEAR]
    kept = [x for x in near if any(y != x and side_by_side((x, y), lines) <= SIDE for y in near)]
    if len(kept) < 2:
        return {}
    if len(kept) < len(named):   # (named again in their order from the loop's middle)
        named = dict(zip(kept, NAMES.get(len(kept)) or [f"track {i + 1}" for i in range(len(kept))]))
    # (the track a tram stands on: the named edge's stretch, between the switches where its ways part from the others
    # and meet them again; an edge between is the stretch's where the same ways run it: a crossover's leg is not)
    sig = lambda e: frozenset(k for k, w in enumerate(ways) if e in w)  # noqa: E731
    out = {}
    for x, name in named.items():
        w = next(w for w in ways if x in w)
        lo = hi = w.index(x)
        while lo > 0 and sig(w[lo - 1]) == sig(x):
            lo -= 1
        while hi + 1 < len(w) and sig(w[hi + 1]) == sig(x):
            hi += 1
        tr = (w[hi], dirs[w[hi]], name, sum(lengths[e] for e in w[lo:hi]), [(e, dirs[e]) for e in w[lo:hi + 1]])
        for k in sorted({whose[i] for i, v in enumerate(ways) if x in v}):
            out.setdefault(k, []).append(tr)
    return out


def track_room(lengths, x, d, head=None, behind=0.0):
    """A loop track's front and room (m): CLEAR before its last edge's far end the way it runs, or the departing route's
    first stop where that lies on it (head: its offset), and from CLEAR past its stretch's start (`behind`: the metres of
    the stretch before the last edge)."""
    L = lengths[x]
    if d > 0:
        front = L - CLEAR if head is None else min(L - CLEAR, head)
        return max(0.0, front), max(0.0, front + behind - CLEAR)
    front = CLEAR if head is None else max(CLEAR, head)
    return min(L, front), max(0.0, L - front + behind - CLEAR)


def crossings_of(roads):
    """{edge: [(m along it, m each way a waiting tram keeps clear)]}: where roads and footways cross the track at grade
    (data/city.roads.json `crossings` on a track: a road's `level`, a footway's `tram`; OSM's shared nodes, so a road over
    a bridge is none, Bílá labuť's flyover), each its half width and MARGIN."""
    out = collections.defaultdict(list)
    lanes = roads["edges"]["lanes"]
    for c in roads["crossings"]:
        if "track" not in c or c["kind"] not in ("level", "tram"):
            continue
        if c["kind"] == "level":
            n = sum(lanes[c["road"]]) if "road" in c else 0
            half = max(3.0, (n or 2) * LANE / 2)
        else:
            half = FOOT_HALF
        out[c["track"][0]].append((c["track"][1] / 1000, half + MARGIN))
    return out


def blocks_along(stretch, lengths, cross, switches=()):
    """[(s0, s1)]: the stretches of a way (`stretch` [(edge, dir)] in the order run, s from its start) a waiting tram
    keeps clear of: the crossings (crossings_of), and CLEAR each way of `switches` (the s of each)."""
    out, s = [], 0.0
    for e, d in stretch:
        L = lengths[e]
        for off, half in cross.get(e, ()):
            x = s + (off if d > 0 else L - off)
            out.append((x - half, x + half))
        s += L
    out += [(x - CLEAR, x + CLEAR) for x in switches]
    return sorted(out)


def free_span(blocks, lo, hi, want, at=None):
    """The clear stretch (s0, s1) of [lo, hi] between `blocks`: the one holding `at`, else the first from hi back that
    holds `want` m, else the longest; None where none is left."""
    free, x = [], lo
    for a, b in blocks:
        if b <= x or a >= hi:
            continue
        if a > x:
            free.append((x, min(a, hi)))
        x = max(x, b)
    if x < hi:
        free.append((x, hi))
    if not free:
        return None
    if at is not None:
        return min(free, key=lambda f: 0.0 if f[0] <= at <= f[1] else min(abs(at - f[0]), abs(at - f[1])))
    for f in reversed(free):
        if f[1] - f[0] >= want:
            return f
    return max(free, key=lambda f: f[1] - f[0])


def place_on(stretch, lengths, s):
    """(edge, dir, m along the edge) of s along a way [(edge, dir)]."""
    for e, d in stretch:
        L = lengths[e]
        if s <= L + 1e-6 or (e, d) == stretch[-1]:
            s = min(max(s, 0.0), L)
            return e, d, (s if d > 0 else L - s)
        s -= L


def s_of(stretch, lengths, e, off):
    """s along a way [(edge, dir)] of the point `off` m along its edge e."""
    s = 0.0
    for x, d in stretch:
        if x == e:
            return s + (off if d > 0 else lengths[x] - off)
        s += lengths[x]
    return None


def clear_of_crossings(q, lengths, cross):
    """A side-by-side track's front and room kept clear of the crossings over its stretch (`q["_stretch"]`): the first
    clear stretch from its front back that holds a pair (DOUBLE), its front at that stretch's end (Březiněveská's and
    Depo Hostivař's trams wait short of the road, the maintainer, #1161)."""
    st = q["_stretch"]
    hi = s_of(st, lengths, q["edge"], q["front"])
    span = free_span(blocks_along(st, lengths, cross), CLEAR, hi, DOUBLE)
    if span is None or hi is None:
        return
    e, d, off = place_on(st, lengths, span[1])
    q.update(edge=e, dir=d, front=round(off, 2), room=round(span[1] - span[0], 1))


def single_track(lengths, passes, oneway, lines, way_pairs, pt, cross, used=None):
    """A resting track on the way round itself (a loop of one track, the facts' Bílá labuť): the clear stretch of the
    shortest way round of `way_pairs` ([(route a, route b)]) holding the point `pt` (shapely), between the crossings
    and CLEAR from its switches to a track a route runs (`used`: their edges; a switch to one none runs, Bílá labuť's
    1442, is stood over). ({edge, dir, front, room, length, _stretch}, [k of the pairs whose way passes it]) or
    None where no way round passes within graph_routes.REST_NEAR of the point."""
    best = None
    for k, (a, b) in enumerate(way_pairs):
        dirs = {}
        ws = ways_round(lengths, passes, oneway, a["edges"], b["edges"], dirs)
        if not ws:
            continue
        w = min(ws, key=lambda w: sum(lengths[e] for e in w))
        hit = min(w, key=lambda e: lines[e].distance(pt))
        if lines[hit].distance(pt) > R.REST_NEAR:
            continue
        if best is None:
            best = (w, dirs, [k])
        elif hit in best[0]:
            best[2].append(k)
    if best is None:
        return None
    w, dirs, ks = best
    st = [(e, dirs.get(e, 1)) for e in w]
    sw, s = [], 0.0   # (the switches along it: where it meets or leaves another track a route runs)
    for (x, dx), (y, dy) in zip(st, st[1:]):
        s += lengths[x]
        other = {z for z, _ in passes.get((x, 1 if dx > 0 else 0), ())} | {z for z, _ in passes.get((y, 0 if dy > 0 else 1), ())}
        if any(z not in (x, y) and (used is None or z in used) for z in other):
            sw.append(s)
    hit = min(w, key=lambda e: lines[e].distance(pt))
    at = s_of(st, lengths, hit, lines[hit].project(pt))
    span = free_span(blocks_along(st, lengths, cross, sw), 0.0, sum(lengths[e] for e in w), DOUBLE, at)
    if span is None:
        return None
    e, d, off = place_on(st, lengths, span[1])
    lo, hi = span
    edges = [(x, dx) for (x, dx) in st if (s_of(st, lengths, x, 0.0 if dx > 0 else lengths[x]) or 0) < hi
             and (s_of(st, lengths, x, lengths[x] if dx > 0 else 0.0) or 0) > lo]
    return ({"edge": e, "dir": d, "front": round(off, 2), "room": round(hi - lo, 1), "length": round(hi - lo, 1),
             "_stretch": edges}, ks)


def platform_room(lengths, passes, e, d, off):
    """A platform's room: its edge behind the stop, and the edge before that where only one leads into it."""
    room = off if d > 0 else lengths[e] - off
    back = passes.get((e, 0 if d > 0 else 1), ())
    if len(back) == 1:
        (y, _), = back
        room += lengths[y]
    return room


# ------------------------------------------------------------------ the feed's turns
def shapes_of(gtfs):
    """{trip ID: shape ID} of the feed's trips."""
    with zipfile.ZipFile(gtfs) as z:
        return {r["trip_id"]: r["shape_id"] for r in csv.DictReader(io.TextIOWrapper(z.open("trips.txt"), encoding="utf-8-sig"))}


def turns_of(gtfs, facts):
    """The pinned feed's turns: [{line (the departing trip's), arr, dep (s), a, b (shape IDs), single (a single car)}]."""
    trips, stops, _ = VR.load(gtfs)
    result, *_ = VR.runs(trips, stops, VR.places(stops), VR.read_facts())
    shape = shapes_of(gtfs)
    single = {str(x) for x in facts.get("lines", ())}
    out = []
    for r in result:
        for v in r["vehicles"]:
            ts = v["trips"]
            for a, b in zip(ts, ts[1:]):
                out.append({"line": b.line, "arr": a.arr, "dep": b.dep, "a": shape.get(a.id), "b": shape.get(b.id),
                            "single": r["night"] or b.line in single, "night": r["night"]})
    return out, {s: v[0] for s, v in stops.items()}


def most_at_once(iv):
    ev = sorted([(a, 1) for a, b in iv] + [(b, -1) for a, b in iv])
    n = m = 0
    for _, k in ev:
        n += k
        m = max(m, n)
    return m


# ------------------------------------------------------------------ the facts and the rule
def facts_at(place, tracks, lines, frame, truth):
    """{line: [track index]} data/truth.json loopTracks gives at a place (its departure name, its arrival name): of each
    of a fact's points, the nearest track within REST_NEAR (loop tracks lie 3.5-5 m apart: one point names one)."""
    from shapely.geometry import Point
    out = {}
    for p in truth.get("loopTracks", {}).get("places", []):
        if p["terminus"] != place["name"] or p.get("arrive", p["terminus"]) != place.get("arrive", place["name"]):
            continue
        regular = {str(v) for t in p["tracks"] for v in t.get("lines", ())}
        for t in p["tracks"]:
            pts = [Point(*map(float, frame.xy(la, lo))) for la, lo in t.get("at", ())]
            loop = [i for i, k in enumerate(tracks) if k["name"] != PLATFORM]
            near = lambda j, q: min(lines[x].distance(q) for x, _ in tracks[j].get("_stretch") or [(tracks[j]["edge"], 0)])  # noqa: E731
            hit = sorted({i for q in pts for i in [min(loop, key=lambda j: near(j, q), default=None)]
                          if i is not None and near(i, q) <= R.REST_NEAR})
            if not hit:
                continue
            for ln in [str(v) for v in t.get("lines", ())] + [str(v["line"]) for v in t.get("diverted", ()) if str(v["line"]) not in regular]:
                out[ln] = hit
    return out


def by_rule(stats, tracks, cands):
    """{line: track index} by the rule (the module's docstring) for the lines of `stats` ({line: {need, most}}) over the
    loop tracks among `cands` ({line: [track index]})."""
    multi = sorted({i for c in cands.values() for i in c if tracks[i]["name"] != PLATFORM}, key=lambda i: (tracks[i]["room"], i))
    out = {}
    if len(multi) < 2:
        return out
    order = sorted(stats, key=lambda ln: (stats[ln]["need"], ln.zfill(3)))
    N, K = len(order), len(multi)
    for n, ln in enumerate(order):
        if N == 1:
            fits = [i for i in multi if stats[ln]["most"] * (stats[ln]["car"] + QUEUE_GAP) <= tracks[i]["room"]]
            want = fits[0] if fits else multi[-1]
        elif N <= K:
            want = multi[round(n * (K - 1) / (N - 1))]
        else:
            want = multi[n * K // N]
        ok = [i for i in cands[ln] if tracks[i]["name"] != PLATFORM]
        if ok:   # (the line's own ways reach the one it wants, or the nearest of those they reach)
            out[ln] = want if want in ok else min(ok, key=lambda i: abs(multi.index(i) - multi.index(want)))
    return out


def single_tracks(place, routes, lengths, passes, oneway, lines, frame, truth, cross):
    """The facts' resting tracks on a single track of the way round (no tracks side by side there: Bílá labuť's loop,
    the maintainer, #1161): each fact track none of the place's tracks lies under made a track of its own, on the turns
    whose ways round pass it."""
    from shapely.geometry import Point
    for p in truth.get("loopTracks", {}).get("places", []):
        if p["terminus"] != place["name"] or p.get("arrive", p["terminus"]) != place.get("arrive", place["name"]):
            continue
        for t in p["tracks"]:
            pts = [Point(*map(float, frame.xy(la, lo))) for la, lo in t.get("at", ())]
            on = [q for q in place["tracks"] if q["name"] != PLATFORM and any(
                min(lines[x].distance(pt) for x, _ in q.get("_stretch") or [(q["edge"], 0)]) <= R.REST_NEAR for pt in pts)]
            if on or not pts:
                continue
            for sb, by in place["pairs"].items():
                pairs = list(by)
                used = {e[0] for r in routes.values() for e in r["edges"]}
                got = single_track(lengths, passes, oneway, lines, [(routes[x], routes[y]) for x, y in pairs], pts[0], cross, used)
                if got is None:
                    continue
                q, ks = got
                q["name"] = t.get("name", "loop")
                place["tracks"].append(q)
                for k in ks:
                    idx = place["turns"].setdefault(by[pairs[k]], [])
                    if len(place["tracks"]) - 1 not in idx:
                        idx.append(len(place["tracks"]) - 1)
                break


# ------------------------------------------------------------------ the places
def build(root=ROOT, gtfs=None):
    from shapely.geometry import LineString
    from geo import Frame
    frame = Frame()
    g = json.load(open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8"))
    rs = json.load(open(os.path.join(root, "data", "city.routes.json"), encoding="utf-8"))
    sp = json.load(open(os.path.join(root, "data", "city.speeds.json"), encoding="utf-8"))
    if rs["graph"] != g["build"] or sp["graph"] != g["build"]:
        sys.exit("data/city.routes.json or city.speeds.json is of another graph: tools/rebuild.py's city phase first")
    truth = json.load(open(os.path.join(root, "data", "truth.json"), encoding="utf-8"))
    lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    lengths = [x.length for x in lines]
    passes, oneway = R.passes_of(g), sp["dir"]
    routes = {r["shape"]: r for r in rs["routes"] if r["status"] == "covered" and r["edges"] and r["stops"]}
    turns, names = turns_of(gtfs or R.GTFS, truth.get("singleCars", {}))
    cross = crossings_of(json.load(open(os.path.join(root, "data", "city.roads.json"), encoding="utf-8")))

    places = {}
    for t in turns:   # (the places, their turns by their stops and their shapes, and the waits)
        a, b = routes.get(t["a"]), routes.get(t["b"])
        if a is None or b is None:
            continue
        sa, sb = a["stops"][-1][0], b["stops"][0][0]
        pk = (names.get(sb, sb), names.get(sa, sa))
        place = places.setdefault(pk, {"name": pk[0], **({"arrive": pk[1]} if pk[1] != pk[0] else {}),
                                       "tracks": [], "turns": {}, "waits": collections.defaultdict(list),
                                       "keys": collections.defaultdict(set), "pairs": collections.defaultdict(dict)})
        place["keys"][t["line"]].add(f"{sa}>{sb}")
        place["pairs"][sb][(t["a"], t["b"])] = f"{sa}>{sb}"
        place["waits"][t["line"]].append((t["arr"], t["dep"], SINGLE if t["single"] else DOUBLE))
    for place in places.values():   # (the tracks, over the ways round onto each first stop)
        for sb, by in place["pairs"].items():
            pairs = list(by)
            found = loop_tracks(lengths, passes, oneway, lines, [(routes[x], routes[y]) for x, y in pairs])
            for k, (x, y) in enumerate(pairs):
                b, idx = routes[y], place["turns"].setdefault(by[(x, y)], [])
                head = b["edges"][0]
                # (no track side by side: the departing route's first stop)
                for tr in found.get(k) or [(head[0], head[1], PLATFORM, round(head[2], 2))]:
                    e, d, name = tr[0], tr[1], tr[2]
                    i = next((j for j, q in enumerate(place["tracks"]) if q["edge"] == e and q["dir"] == d
                              and (name != PLATFORM or abs(q["front"] - tr[3]) <= 5.0)), None)
                    if i is None:
                        if name == PLATFORM:
                            front, room = tr[3], platform_room(lengths, passes, e, d, tr[3])
                            length = room
                        else:
                            front, room = track_room(lengths, e, d, head[2] if head[0] == e and head[1] == d else None, tr[3])
                            length = tr[3] + lengths[e]
                        place["tracks"].append({"edge": e, "dir": d, "front": round(front, 2), "room": round(room, 1),
                                                "length": round(length, 1), "name": name,
                                                **({"_stretch": tr[4]} if len(tr) > 4 else {})})
                        i = len(place["tracks"]) - 1
                    elif name == PLATFORM and (tr[3] - place["tracks"][i]["front"]) * d < 0:
                        place["tracks"][i]["front"] = tr[3]   # (the rearmost of the first stops on one edge: none behind it)
                    q, z = place["tracks"][i], routes[x]["edges"][-1]
                    if name != PLATFORM and z[0] == e and z[1] == d and (z[3] - q["front"]) * d > 0:
                        # (a track the trams arrive on, their stop past where its front would be: none waits behind
                        # where it arrived, Vozovna Pankrác's B; the room shrinks by as much)
                        q["room"] = round(max(0.0, q["room"] - abs(z[3] - q["front"])), 1)
                        q["front"] = round(z[3], 2)
                    if i not in idx:
                        idx.append(i)
        for q in place["tracks"]:   # (clear of the crossings over each side-by-side track, #1161)
            if "_stretch" in q:
                clear_of_crossings(q, lengths, cross)
        single_tracks(place, routes, lengths, passes, oneway, lines, frame, truth, cross)

    out, calib = [], []
    for pk, place in sorted(places.items()):
        tracks = place["tracks"]
        cands = {ln: {i for key in keys for i in place["turns"][key]} for ln, keys in place["keys"].items()}
        stats = {}
        for ln, w in place["waits"].items():
            span = max(b for _, b, _ in w) - min(a for a, _, _ in w)
            deps = sorted(b for _, b, _ in w)
            gaps = [y - x for x, y in zip(deps, deps[1:]) if DAY[0] <= x < DAY[1]]
            stats[ln] = {"need": round(sum((b - a) * c for a, b, c in w) / span, 1) if span > 0 else 0.0,
                         "most": most_at_once([(a, b) for a, b, _ in w]),
                         "car": round(max(c for _, _, c in w), 1),
                         "wait": round(statistics.median(b - a for a, b, _ in w)),
                         "interval": round(statistics.median(gaps)) if gaps else None, "turns": len(w)}
        fact = facts_at(place, tracks, lines, frame, truth)
        rule_all = by_rule(stats, tracks, cands)
        rule = by_rule({ln: s for ln, s in stats.items() if ln not in fact}, tracks, cands)
        per = {}
        for ln, s in sorted(stats.items(), key=lambda kv: kv[0].zfill(3)):
            own = [i for i in fact.get(ln, ()) if i in cands[ln]]
            if own:
                i, by = own[0], "fact"
            elif ln in rule:
                i, by = rule[ln], "rule"
            else:   # (one track for its turns: a platform, or a loop track the line alone reaches)
                i, by = min(cands[ln], key=lambda k: (tracks[k]["name"] == PLATFORM, -tracks[k]["room"], k)), "only"
            per[ln] = {"track": i, **({"tracks": own} if len(own) > 1 else {}), "by": by, **s, "turns": sorted(place["keys"][ln])}
            if ln in fact:
                calib.append((place["name"], ln, " or ".join(tracks[j]["name"] for j in fact[ln]),
                              tracks[rule_all[ln]]["name"] if ln in rule_all else None))
        out.append({"name": place["name"], **({"arrive": place["arrive"]} if "arrive" in place else {}),
                    "tracks": [{k: v for k, v in q.items() if k != "_stretch"} for q in tracks], "turns": {k: sorted(v) for k, v in sorted(place["turns"].items())}, "lines": per})
    return {"format": 1, "graph": g["build"], "approach": truth.get("loopTracks", {}).get("approach", 60),
            "clear": CLEAR, "single": SINGLE, "double": DOUBLE, "places": out}, calib


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    d, calib = build()
    with replacing(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    ps = d["places"]
    multi = [p for p in ps if sum(t["name"] != PLATFORM for t in p["tracks"]) >= 2]
    by = collections.Counter(v["by"] for p in ps for v in p["lines"].values())
    print(f"graph {d['graph']}: {len(ps)} places where the trams turn, {len(multi)} with loop tracks side by side "
          f"({sum(sum(t['name'] != PLATFORM for t in p['tracks']) for p in multi)} tracks); the lines' tracks by "
          + ", ".join(f"{k} {n}" for k, n in sorted(by.items())))
    for p in multi:
        tr = ", ".join(f"{t['name']} {t['length']:.0f} m (room {t['room']:.0f})" for t in p["tracks"] if t["name"] != PLATFORM)
        ls = ", ".join(f"{ln} {' or '.join(p['tracks'][i]['name'] for i in v.get('tracks', [v['track']]))} ({v['by']}, need {v['need']:.0f} m)" for ln, v in
                       sorted(p["lines"].items(), key=lambda kv: kv[0].zfill(3)))
        print(f"  {p['name']}{' < ' + p['arrive'] if 'arrive' in p else ''}: {tr}; {ls}")
    print("calibration (the recorded facts against the rule alone):")
    for name, ln, f, r in calib:
        print(f"  {name} line {ln}: fact {f}, rule {r or '-'}{'  ok' if f == r else ''}")
    print(f"{os.path.getsize(a.out) / 1e3:.0f} kB: {os.path.relpath(a.out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
