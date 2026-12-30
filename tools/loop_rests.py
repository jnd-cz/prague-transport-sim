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
`interval` (medians, s) and `turns` (its keys); `overflow`: the tracks a fact lets it take where its own is full. A
fact's track the timetable's platform does not lead to keeps its `off` record in the turn, with the `stop` its trams end
at instead of the timetable's (Vozovna Pankrác's 18 on the outer track, at D and not B, the maintainer, #1608).

The maintainer's review of the termini (#1161, 2026-12-09): a platform track's first waiting tram stands behind its
platform (`stop` keeps the stop; its car clear of the switch before it; one tram's length behind a street stop with
none; at the stop where its trams arrive on its track too near the stop for one to wait behind the one at it, #1229),
the queue pulling up onto it, `pull` m at most, where it runs out of room; a dead end (`stub`, Libuš) lets the
last in leave first. `off` ({turn: {track index: {miss, alight?, board?}}}, spares): the place's other tracks a turn's
trams may take where their own would hold them, another line's, the opposite loop's or one of none's, each with the
timetable's platforms it misses and the stop or platform where its passengers get off (`alight`) and on (`board`)
instead (spares()). Crossings OSM lacks come from loopTracks (`crossings`: Vozovna Pankrác's zebra).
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
SLACK, EXTRA, CAP, MOST = 1.8, 100.0, 2000.0, 24   # the ways round: up to SLACK x the shortest + EXTRA m, CAP m, MOST of them
BACK = 400.0     # m: the ways round start this far before the arriving route's end and end FORWARD m past the departing
FORWARD = 150.0  # one's first stop: a track may leave the arriving way before its platform, or join the departing one past
                 # its own (Nádraží Hostivař's third track, past both its first stops; the maintainer, #1161)
NEAR = 250.0     # m: a loop's tracks lie this near the stops the line turns between (22-154 m at the 14 loops of 2026-11-30;
                 # line 5's way round from Nádraží Holešovice, which has no loop, runs through Výstaviště's 862 m on)
SIDE = 28.0      # m: a loop's tracks run side by side, each one's points this near each other track on average (6-19 m at
                 # the 14 loops of 2026-11-30, Slivenec's outer 23-29 m off the others; 29 m round Vozovna Motol's hall,
                 # 272 m by other streets)
CLEAR = 15.0     # m: a waiting tram's front at least this far before the switch where its track meets another, and the
                 # track behind it from at least this far past the one where it left: loop tracks 3 m apart on curves of
                 # 25-50 m radius part 2.9 m (a T3 is 2.5 m wide) 12-17 m from the switch (x = sqrt(2 R y)); not measured
                 # on the ground. Where the graph's tracks part later, as far as they do (PART, #1272)
# A waiting tram's front stands where two T3s pass clear, its track and every other one's (#1272: Sídliště Ďáblice's
# fronts 15 m before their switch stood 2.13-2.21 m from the next track and held the trams on it; 39 of 86 under 2.3 m,
# the page's src/cityTrams.js FOUL), and its room begins where it is so clear of the one it left. Clear is each T3's
# half width (1.25 m) and what its body sweeps on its curve toward the other track: its ends swing out SWING / R on
# the curve's outside, its middle between the bogies bulges INNER / R on the inside (the user, #1272: on a smaller
# radius it needs more room; a railway's switch shows the spot, its námezník, a tram network seldom does), and
# BETWEEN m between the two. On straight track PART m between the centre lines.
# BETWEEN is calibrated on the loops (the user, #1272: every loop is built for trams side by side): where the 60 side-
# by-side resting tracks run parallel, their spacing (the graph's, within 0.2 m of the surveyed DTMP tram axes) less
# two bodies and their sweeps leaves 0.13 m at the least (Radošovická, 3.73 m apart on a 21 m curve), 0.32 m at Starý
# Hloubětín, 0.37 m at Kubánské náměstí, 1.33 m the median; 0.5 m on straight track 3.0 m apart. 0.25 m a side (the
# clearance to a fixed obstacle, src/tram.js tramClearance) left those two loops' inner tracks no point to stand at.
# (The body's ends are taken square: a T3's are rounded, so two trams have somewhat more than BETWEEN.)
BETWEEN = 0.1                      # m between two trams' swept outlines
HALF = 1.25 + BETWEEN / 2          # m: half a T3 (2.5 m) and half the room between two
SWING = (7.0 ** 2 - 3.2 ** 2) / 2  # m²: a 14 m body on bogies 6.4 m apart: its ends out by SWING / R (src/tram.js)
INNER = 6.4 ** 2 / 8               # m²: its middle in by the bogies' chord's sagitta, INNER / R
R_LEAST = 15.0                     # m: the least radius counted (src/tram.js tramClearance)
CURVE_SPAN = 5.0                   # m each way of a point its curve is read over (the circle through three points)
PART = 2 * HALF                    # m: the centre lines apart on straight track
PART_LOOK = 60.0  # m from a switch the parting is looked for (a 1:6 switch's legs part 3 m some 18 m on)
SINGLE, DOUBLE = 15.2, 30.4   # m: a T3 over its couplers (src/tram.js), and a pair
QUEUE_GAP = 3.0  # m between two trams waiting one behind the other
DAY = (7 * 3600, 19 * 3600)   # s: the hours a line's interval is measured over
NAMES = {1: ["the track"], 2: ["outer", "inner"], 3: ["outer", "middle", "inner"]}
MARGIN = 1.5     # m: a waiting tram stands this far clear of a crossing's edge (the maintainer, #1161: not over a road)
FOOT_HALF = 2.0  # m: a footway's crossing half as wide (a zebra 3-4 m)
LANE = 3.25      # m: a lane, for a road's half width where it crosses (at least 3 m)
CROSS_NEAR = 5.0  # m: a crossing truth.json gives crosses the tracks this near its point
SHORTEST = 40.0  # m: a resting track's stretch at least this long (a crossover's legs 10-20 m)
PLATFORM = "platform"
REAR_NEAR = 5.0  # m: a platform reaching this near a stop point is the stop's
BESIDE = 8.0     # m: a platform this near a track along all its length lies beside it
MOVE_BACK = 3.0  # m: a front moved back less than this from the stop stays at the stop
PULL_SHORT = 5.0  # m: where its track runs out of room the first waiting tram pulls up onto its platform, but not
                  # completely to the stop sign (the maintainer, #1161); how far short is not given: a guess
BEHIND = 1.0     # m: a tram waiting for its platform stands this far behind it (the maintainer, #1161: behind the
                 # platform's end, onto it when it is time to leave)
ORDER = ["first", "second", "third"]
SIDES = set(ORDER)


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


def cut_route(edges, back):
    """A route's pieces [[edge, dir, from, to], ...] from `back` m before its end on (all of it where shorter)."""
    out, acc = [], 0.0
    for e, d, f, t in reversed(edges):
        L = abs(t - f)
        if acc + L >= back:
            out.append((e, d, t - d * (back - acc), t))
            return out[::-1]
        out.append((e, d, f, t))
        acc += L
    return out[::-1]


def from_stop(route):
    """A route's pieces from its first stop on (its first piece cut there): a route may start before its first stop,
    round a loop from the platform it arrived at (Nádraží Hostivař's 22 and 26)."""
    if not route.get("stops"):
        return [tuple(x) for x in route["edges"]]
    s, acc = route["stops"][0][1], 0.0
    for i, (e, d, f, t) in enumerate(route["edges"]):
        L = abs(t - f)
        if acc + L >= s - 1e-6:
            return [(e, d, f + d * (s - acc), t)] + [tuple(x) for x in route["edges"][i + 1:]]
        acc += L
    return [tuple(x) for x in route["edges"][-1:]]


def sides(picks, ways, lines, dirs, turn_ways=None):
    """{edge: name} for tracks side by side at one place (`picks`, an edge of each), outer to inner by where they lie
    across the way round: the inner on the side the loop turns to (the ways' turn summed), the outer on the other. (By
    the distance from the tracks' own middle, two tracks side by side swapped where the inner one was the longer, #1161.)"""
    turn = sum(turn_of(w, lines, dirs) for w in (turn_ways or ways))
    ref = lines[picks[0]]
    sign = 1 if dirs.get(picks[0], 1) > 0 else -1

    def left(e):
        m = lines[e].interpolate(0.5, normalized=True)
        d = ref.project(m)
        a, b = ref.interpolate(max(0.0, d - 1.0)), ref.interpolate(min(ref.length, d + 1.0))
        hx, hy = (b.x - a.x) * sign, (b.y - a.y) * sign
        q = ref.interpolate(d)
        return hx * (m.y - q.y) - hy * (m.x - q.x)
    order = sorted(picks, key=lambda e: left(e) * (1 if turn >= 0 else -1))
    names = NAMES.get(len(order)) or [f"track {i + 1}" for i in range(len(order))]
    return dict(zip(order, names))


def covers(sigs, every, most=2000):
    """The exact covers of `every` (a frozenset of ways) by `sigs` (frozensets, the ways each track is run by), each a
    list of sigs, at most `most` of them."""
    out = []

    def go(left, got):
        if len(out) >= most:
            return
        if not left:
            out.append(list(got))
            return
        i = min(left)
        for sg in sigs:
            if i in sg and sg <= left:
                go(left - sg, got + [sg])
    go(frozenset(every), [])
    return out


def past(pieces, m):
    """A route's pieces from `m` m on (its last piece's end where shorter)."""
    acc = 0.0
    for i, (e, d, f, t) in enumerate(pieces):
        L = abs(t - f)
        if acc + L > m:
            return [(e, d, f + d * (m - acc), t)] + list(pieces[i + 1:])
        acc += L
    e, d, f, t = pieces[-1]
    return [(e, d, t, t)]


def tracks_of(ways, lines, dirs=None, arrive=(), turn_ways=None):
    """{edge: name}: the tracks the ways round part over, each a stretch of edges that the same ways run (some, not all)
    and none of `arrive` (the edges of the arriving routes' stops: a platform the trams arrive at is no resting track), at
    least SHORTEST m long (a crossover's leg is none), one edge each (the stretch's longest). Tracks whose ways together are all of them, none in two, are one place side by side, named by
    sides(); where the ways part over two places one after the other (Nádraží Podbaba's two pairs, the maintainer,
    #1161), each place's names lead with its order along the ways ("first outer", "second inner"; by the compass, the
    names read south and north for Podbaba's pairs, which lie west and east of each other). `dirs`: {edge: the way it is run};
    `turn_ways`: the ways the loop's turn is summed over (from the arrival stop on: an approach's curves are not the
    loop's), else `ways`."""
    if len(ways) < 2:
        return {}
    dirs = dirs or {}
    every = frozenset(range(len(ways)))
    sig = {}
    for i, w in enumerate(ways):
        for e in w:
            sig.setdefault(e, set()).add(i)
    sig = {e: frozenset(v) for e, v in sig.items()}
    stretches = {}   # (signature -> the stretch's edges, from a way that runs it)
    for w in ways:
        j = 0
        while j < len(w):
            k = j
            while k + 1 < len(w) and sig[w[k + 1]] == sig[w[j]]:
                k += 1
            st = w[j:k + 1]
            if sig[w[j]] != every and not set(st) & set(arrive) and sum(lines[e].length for e in st) >= SHORTEST:
                stretches.setdefault(sig[w[j]], st)
            j = k + 1
    picks = {sg: max(st, key=lambda e: lines[e].length) for sg, st in stretches.items()}
    if len(picks) < 2:
        return {}
    every = frozenset().union(*picks)   # (the ways with a track of their own: one straight on to the platform has none)
    # (places: tracks whose ways part all the ways between them, none in two: of the ways' exact covers, the one of
    # the most tracks, then the longest; again over the tracks left, for a place farther on)
    left_, places = dict(picks), []
    while len(left_) >= 2:
        best = None
        for c in covers(sorted(left_, key=lambda x: (len(x), sorted(x))), every):
            score = (len(c), sum(lines[picks[g]].length for g in c))
            if len(c) >= 2 and (best is None or score > best[0]):
                best = (score, c)
        if best is None:
            break
        places.append([picks[g] for g in best[1]])
        for g in best[1]:
            left_.pop(g)
    if not places:
        return {}
    if len(places) == 1:
        return sides(places[0], ways, lines, dirs, turn_ways)
    out = {}
    at = lambda e: min(w.index(e) for w in ways if e in w)  # noqa: E731
    for n, pl in enumerate(sorted(places, key=lambda pl: min(at(e) for e in pl))):   # (in the order a tram comes to them)
        for e, name in sides(pl, ways, lines, dirs, turn_ways).items():
            out[e] = f"{ORDER[n] if n < len(ORDER) else f'place {n + 1}'} {name}"
    return out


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


def heading(lines, e, d, q):
    """The unit heading (x, y) a tram runs edge e the way d (1 along its points, -1 against) at the point nearest q."""
    ln = lines[e]
    t = ln.project(q)
    a, b = ln.interpolate(max(0.0, t - 2.0)), ln.interpolate(min(ln.length, t + 2.0))
    dx, dy = (b.x - a.x) * d, (b.y - a.y) * d
    m = math.hypot(dx, dy) or 1.0
    return dx / m, dy / m


def loop_tracks(lengths, passes, oneway, lines, pairs, plat=frozenset()):
    """{k: [(edge, dir, name, behind, stretch, off)]} for each pair k of `pairs` ([(route a, route b)], the turns onto
    one first stop): the tracks its trams may rest on between a's end and b's first stop, found over the ways round of
    all the pairs (lines arriving on tracks of their own, Sídliště Petřiny's 1 on the outer and 2 on the inner, have a
    track each), or none; and beside them the tracks off the timetable's platforms, found over the ways from BACK m
    before a's end to FORWARD m past b's first stop. Each the last edge of its stretch (the edges next to the named one
    on its way that the same ways run, and no other), the way it is run, the track's name, the metres of the stretch
    before that edge, the stretch [(edge, dir)] and `off`: None, or the platforms a tram resting there misses, "arrival"
    (its way leaves a's before a's last stop), "departure" (it joins b's past b's first stop) or both. A track off the
    platforms is one only where a platform (`plat`: the edges platforms lie along) lies on a way through it between a's
    and b's routes, and where it runs the way the nearest track found runs: a track with no platform, or one run against
    the loop, is no place for a tram in service (Spořilov's middle track, Starý Hloubětín's inner one: the maintainer,
    #1161)."""
    from shapely.geometry import Point
    dirs, ways, whose = {}, [], []
    xways, xwhose, rems, deps, own = [], [], [], [], []
    for k, (a, b) in enumerate(pairs):
        fs = from_stop(b)
        for w in ways_round(lengths, passes, oneway, a["edges"], fs, dirs):
            ways.append(w)
            whose.append(k)
        rem, on = cut_route(a["edges"], BACK), past(fs, FORWARD)
        rems.append(rem)
        own.append({e for e, *_ in a["edges"]} | {e for e, *_ in b["edges"]})
        deps.append(None if fs[0][0] == on[0][0] else fs[0][0])   # (the first stop's edge, unless the ways end on it)
        for w in ways_round(lengths, passes, oneway, [rem[0][:3] + (rem[0][2],)], on, dirs):
            xways.append(w)
            xwhose.append(k)
    ends = [Point(end_of(lines, a, 1)) for a, _ in pairs] + [Point(end_of(lines, b, 0)) for _, b in pairs]
    mid = lambda x: lines[x].interpolate(0.5, normalized=True)  # noqa: E731
    # (near the stops: a way round through a loop farther on is another terminus's; side by side with another of them:
    # a way round by a track off the others is not one; none, ways round by other streets, junction legs or a depot's
    # hall)
    named = tracks_of(ways, lines, dirs)
    near = [x for x in named if min(mid(x).distance(p) for p in ends) <= NEAR]
    kept = [x for x in near if any(y != x and side_by_side((x, y), lines) <= SIDE for y in near)]
    if len(kept) < 2:
        named, kept = {}, []
    elif len(kept) < len(named):   # (named again over the ways that pass them)
        again = tracks_of([w for w in ways if set(w) & set(kept)], lines, dirs)
        named = {x: again.get(x, named[x]) for x in kept}
        heads = {n.split(" ")[0] for n in named.values()}
        if len(heads) == 1 and heads <= SIDES:   # (one place left: no side to tell it by)
            named = {x: n.split(" ", 1)[1] for x, n in named.items()}
    # (the tracks off the platforms: over the longer ways, near, beside a track found above or the arriving or departing
    # route's last or first stretch, run by none of the ways above, at least SHORTEST m; Nádraží Hostivař's third track)
    inner = {e for w in ways for e in w}
    xnamed = tracks_of(xways, lines, dirs)
    base = set(named) or set(xnamed)   # (beside platforms only: beside another of the longer ways' tracks)
    def served(x):   # (a platform on a way through x, off the arriving and departing routes)
        return any(plat & (set(w) - own[xwhose[i]]) for i, w in enumerate(xways) if x in w)

    def along(x):   # (run the way the nearest track beside it runs)
        y = min((y for y in base if y != x), key=lambda y: lines[y].distance(mid(x)), default=None)
        if y is None:
            return True
        q = mid(x)
        (ax, ay), (bx, by) = heading(lines, x, dirs.get(x, 1), q), heading(lines, y, dirs.get(y, 1), q)
        return ax * bx + ay * by > 0
    extra = [x for x in xnamed if x not in inner and min(mid(x).distance(p) for p in ends) <= NEAR
             and any(y != x and side_by_side((x, y), lines) <= SIDE for y in base) and served(x) and along(x)]
    if extra and not named:   # (beside platforms only: named among all the longer ways' tracks)
        named = {x: xnamed[x] for x in extra}
    elif extra:
        # (each to the place of the track it runs beside; a place's names given again over all its tracks)
        place_of = {x: (n.split(" ")[0] if n.split(" ")[0] in SIDES else "") for x, n in named.items()}
        for x in extra:
            near_t = min(named, key=lambda y: side_by_side((x, y), lines)) if named else None
            place_of[x] = place_of.get(near_t, "") if near_t is not None else ""
        for pl in sorted(set(place_of.values())):
            es = [x for x, q in place_of.items() if q == pl]
            if not any(x in extra for x in es):
                continue
            for x, n in sides(es, xways, lines, dirs, [w for w in ways] or xways).items():
                named[x] = f"{pl} {n}" if pl else n
    if not named:
        return {}
    # (the track a tram stands on: the named edge's stretch, between the switches where its ways part from the others
    # and meet them again; an edge between is the stretch's where the same ways run it: a crossover's leg is not)
    out = {}
    for x, name in named.items():
        ws, wh = (ways, whose) if x in inner else (xways, xwhose)
        sig = lambda e, ws=ws: frozenset(i for i, w in enumerate(ws) if e in w)  # noqa: E731
        w = next(w for w in ws if x in w)
        lo = hi = w.index(x)
        while lo > 0 and sig(w[lo - 1]) == sig(x):
            lo -= 1
        while hi + 1 < len(w) and sig(w[hi + 1]) == sig(x):
            hi += 1
        for k in sorted({wh[i] for i, v in enumerate(ws) if x in v}):
            off = None
            if x not in inner:   # (the platforms its ways through x all miss)
                wk = [v for i, v in enumerate(ws) if x in v and wh[i] == k]
                off = " and ".join(n for n, e in (("arrival", rems[k][-1][0]), ("departure", deps[k]))
                                   if e is not None and not any(e in v for v in wk)) or None
                if off is None:
                    continue   # (one of this pair's ways above runs it: not off)
            out.setdefault(k, []).append((w[hi], dirs[w[hi]], name, sum(lengths[e] for e in w[lo:hi]),
                                          [(e, dirs[e]) for e in w[lo:hi + 1]], off))
    return out


def track_room(lengths, x, d, head=None, behind=0.0, out=CLEAR, into=CLEAR):
    """A loop track's front and room (m): `out` (CLEAR, or where the track has parted from the others: parting) before
    its last edge's far end the way it runs, or the departing route's first stop where that lies on it (head: its
    offset), and from `into` past its stretch's start (`behind`: the metres of the stretch before the last edge)."""
    L, out, into = lengths[x], max(CLEAR, out), max(CLEAR, into)
    if d > 0:
        front = L - out if head is None else min(L - out, head)
        return max(0.0, front), max(0.0, front + behind - into)
    front = out if head is None else max(out, head)
    return min(L, front), max(0.0, L - front + behind - into)


def stretch_line(lines, stretch):
    """A stretch [(edge, dir)] as one line the way it is run"""
    from shapely.geometry import LineString
    pts = []
    for e, d in stretch:
        cs = list(lines[e].coords)[:: 1 if d > 0 else -1]
        pts += cs if not pts else cs[1:]
    return LineString(pts)


def curve(line, s):
    """(radius, centre (x, y)) of a line's curve at s, by the circle through the points CURVE_SPAN m either way;
    (inf, None) where it runs straight"""
    L = line.length
    (ax, ay), (bx, by), (cx, cy) = ((q.x, q.y) for q in (line.interpolate(min(L, max(0.0, x))) for x in (s - CURVE_SPAN, s, s + CURVE_SPAN)))
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-6:
        return math.inf, None
    a2, b2, c2 = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    ux = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d
    uy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d
    return math.hypot(bx - ux, by - uy), (ux, uy)


def half_toward(line, s, p, q):
    """m from a track's centre line at s (point p) to the edge of what a T3 there sweeps toward point q: HALF, and on a
    curve its ends' swing where q lies outside it or its middle's bulge where q lies inside"""
    R, c = curve(line, s)
    if c is None:
        return HALF
    inside = math.hypot(q[0] - c[0], q[1] - c[1]) < math.hypot(p[0] - c[0], p[1] - c[1])
    return HALF + (INNER if inside else SWING) / max(R_LEAST, R)


def clear_of(line, s, other):
    """(distance, the most two T3s there need) between a track at s and another track's line where nearest"""
    p = line.interpolate(s)
    t = other.project(p)
    q = other.interpolate(t)
    d = p.distance(q)
    return d, half_toward(line, s, (p.x, p.y), (q.x, q.y)) + half_toward(other, t, (q.x, q.y), (p.x, p.y))


UNPARTED = []   # (the stretches' ends parting found no swept clearance on: [(its last edge, at_end, m)], main() lists them)


def parting(lines, stretch, at_end, step=0.5):
    """m from the stretch's end (at_end) or start to where two T3s pass clear (clear_of) between it and every other
    track (the lines not in it, within PART_LOOK m of that end). Where they never do so near (two tracks side by side
    closer than they sweep: none on the graph of 2026-12-13), where the centre lines are PART apart, listed in UNPARTED;
    PART_LOOK where not even that"""
    from shapely.geometry import Point
    line, own = stretch_line(lines, stretch), {e for e, _ in stretch}
    L = line.length
    end = Point(line.coords[-1] if at_end else line.coords[0])
    far = PART + 2 * SWING / R_LEAST   # (beyond this from a track nothing on it can be in the way)
    others = [x for i, x in enumerate(lines) if i not in own and x.distance(end) < PART_LOOK + far]
    x, flat = 0.0, None
    while x < min(PART_LOOK, L):
        s = L - x if at_end else x
        p = line.interpolate(s)
        near = [o for o in others if o.distance(p) < far]
        if all(clear_of(line, s, o)[0] >= clear_of(line, s, o)[1] for o in near):
            return x
        if flat is None and all(o.distance(p) >= PART for o in near):
            flat = x
        x += step
    UNPARTED.append((stretch[-1][0], at_end, flat if flat is not None else min(PART_LOOK, L)))
    return flat if flat is not None else min(PART_LOOK, L)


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
    Depo Hostivař's trams wait short of the road, the maintainer, #1161), and from where the track has parted from the
    others at both ends (`q["_part"]`: parting's m before its end and past its start, #1272), on back over the stretch's
    edges before its last where that one is shorter."""
    st = q["_stretch"]
    out, into = (max(CLEAR, x) for x in q.get("_part") or (CLEAR, CLEAR))
    hi = s_of(st, lengths, q["edge"], q["front"])
    if hi is None:
        return
    hi = min(hi, sum(lengths[e] for e, _ in st) - out)
    span = free_span(blocks_along(st, lengths, cross), into, hi, DOUBLE)
    if span is None:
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


def platform_rear(stop, e, d, off, plats, lines, bound=None, car=None):
    """Where along edge e a stop's platform begins, for a tram running it the way d towards its stop point `off`: the
    placement's rear end (`p0`) where it gives one; else the platform data/city.stops.json binds the stop to (`bound`,
    its points) measured along e where it lies beside it (Čechovo náměstí's D, drawn by the edge beside; Sídliště
    Řepy's C, its stop past the platform's end); else the rear of the platform OSM draws along e whose front end lies
    nearest the stop, within REAR_NEAR m (Vozovna Kobylisy's B: 33-65 m along its track, beside one of 21-169 m); else,
    a street stop with no platform (Vysočanská's A), a tram's length (`car`) behind the stop, where it stands at it (the
    maintainer, #1161: they stand further back); None where none of these is given."""
    from shapely.geometry import Point
    if stop and stop.get("p0") and stop["p0"][0] == e:
        return stop["p0"][1]
    if bound:
        pts = [Point(x, y) for x, y in bound]
        if max(lines[e].distance(q) for q in pts) <= BESIDE:
            ts = [lines[e].project(q) for q in pts]
            rear = min(ts) if d > 0 else max(ts)
            if (off - rear) * d > 0:
                return rear
    best = None
    for q in plats.get(e, ()):
        ts = [lines[e].project(Point(x, y)) for x, y in q["p"]]
        lo, hi = min(ts), max(ts)
        head, rear = (hi, lo) if d > 0 else (lo, hi)
        if abs(head - off) <= REAR_NEAR and (best is None or abs(head - off) < best[0]):
            best = (abs(head - off), rear)
    if best:
        return best[1]
    return None if car is None else off - d * car


def spares(place, routes, lengths, passes, oneway, lines, placed, plats):
    """place["off"]: {turn: {track index: {miss, alight?, board?}}}, the place's tracks off a turn's own that its trams may
    take where they would be held (the maintainer, #1161: another line's track of the terminus, Vozovna Pankrác's two;
    the opposite loop, Ústřední dílny DP's; a track of no line's, Nádraží Hostivař's third), found over the ways from
    BACK m before the arriving route's end to FORWARD m past the departing one's first stop: `miss`, the timetable's
    platforms the tram misses ("arrival", "departure" or both); `alight`, where it lets its passengers off instead,
    [edge, dir, offset]: the first stop or platform after its way leaves the arriving route, up to the track's front;
    `board`, where it takes them on: the last one from the front on before its way joins the departing route. A track
    with no such stop or platform where one is missed is none. A track no line rests on (loop_tracks' spares) stays one
    only where it has them too."""
    from shapely.geometry import Point
    stops_on = collections.defaultdict(list)   # (edge -> [(offset, dir)]: the placement's stop points, OSM's platform heads)
    for q in placed.values():
        stops_on[q["point"][0]].append((q["point"][1], q["dir"], q["id"]))
    heads, every = {}, [[Point(x, y) for x, y in q["p"]] for qs in plats.values() for q in qs]

    # (the platforms beside e, their points along it all within BESIDE m of it, not the edge city.platforms.json binds
    # each to: one edge of an island's two, or none of its own, #1229: Nádraží Hostivař's inner track, 2.5 m beside one
    # bound to an edge 28.5 m off, the platform its spare boarded at bound to it 32.8 m off before the batch of
    # 2026-12-11; an area's outline is beside along its one side, Královka's by edge 308)
    def platform_heads(e, d):
        if (e, d) not in heads:
            hs, n = [], lengths[e]
            for pts in every:
                ts = [lines[e].project(q) for q in pts]
                along = [q for q, t in zip(pts, ts) if 0.5 < t < n - 0.5]
                if not along or max(lines[e].distance(q) for q in along) > BESIDE:
                    continue
                hs.append(max(ts) if d > 0 else min(ts))
            heads[(e, d)] = hs
        return heads[(e, d)]
    found = {}
    for by in place["pairs"].values():
        for (x, y), key in by.items():
            a, b = routes[x], routes[y]
            rem, fs = cut_route(a["edges"], BACK), from_stop(b)
            on, dirs = past(fs, FORWARD), {}
            ws = ways_round(lengths, passes, oneway, [rem[0][:3] + (rem[0][2],)], on, dirs)
            a_set, b_set = {e for e, *_ in rem}, {e for e, *_ in fs}
            for i, q in enumerate(place["tracks"]):
                if i in place["turns"].get(key, ()) or i in found.get(key, {}):
                    continue
                for w in ws:
                    if q["edge"] not in w or dirs.get(q["edge"]) != q["dir"]:
                        continue
                    miss = [n for n, ok in (("arrival", rem[-1][0] in w), ("departure", fs[0][0] in w or fs[0][0] == on[0][0]))
                            if not ok]
                    if not miss:
                        continue
                    # (the way's metres: s of each edge's start the way it runs, the first from where the way starts)
                    s0, acc = [], 0.0
                    for j, e in enumerate(w):
                        s0.append(acc)
                        if j == 0:
                            acc += (lengths[e] - rem[0][2]) if dirs[e] > 0 else rem[0][2]
                        else:
                            acc += lengths[e]
                    def at(j, off, s0=s0, w=w, rem=rem, dirs=dirs):
                        if j == 0:
                            return (off - rem[0][2]) * dirs[w[0]]
                        return s0[j] + (off if dirs[w[j]] > 0 else lengths[w[j]] - off)
                    jx = w.index(q["edge"])
                    s_front = at(jx, q["front"])
                    jd = next((j for j, e in enumerate(w) if e not in a_set), len(w))
                    jj = next((j for j in range(jx, len(w)) if w[j] in b_set), len(w))
                    stops, heads_ = [], []   # (the timetable's stop points first, OSM's platform heads where none)
                    for j, e in enumerate(w):
                        d = dirs[e]
                        for off, sd, sid in stops_on.get(e, ()):
                            if sd == d:
                                stops.append((at(j, off), [e, d, round(off, 2)], sid))
                        for off in platform_heads(e, d):
                            if 0.5 < off < lengths[e] - 0.5:   # (not one cut off at an edge's end)
                                heads_.append((at(j, off), [e, d, round(off, 2)], None))
                    rec = {"miss": " and ".join(miss)}

                    def pick(lo, hi, last, stops=stops, heads_=heads_):
                        for pts in (stops, heads_):
                            got = sorted((p for p in pts if lo - 1e-6 <= p[0] < hi), key=lambda p: p[0])
                            if got:
                                return (got[-1] if last else got[0])[1:]
                        return None, None
                    # (off: from where its way leaves the arriving route, through the track's room to where its front
                    # may stand, CLEAR before the switch past it; on: from the back of its room to where the way joins
                    # the departing route; a platform along the room serves both)
                    if "arrival" in miss:
                        rec["alight"], rec["_stop"] = pick(s0[jd] if jd < len(w) else s_front - q["room"], s_front + CLEAR + 1.0, False)
                        if rec["alight"] is None:
                            continue
                    if "departure" in miss:
                        rec["board"], _ = pick(s_front - q["room"] - 1.0, s0[jj] if jj < len(w) else float("inf"), True)
                        if rec["board"] is None:
                            continue
                    found.setdefault(key, {})[i] = rec
                    break
    place["off"] = found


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
    """{line: [track index]} data/truth.json loopTracks gives at a place (its departure name, its arrival name), and the
    same of the tracks its lines take where their own is full (`overflow`, #1608): of each
    of a fact's points, the nearest track within REST_NEAR (loop tracks lie 3.5-5 m apart: one point names one)."""
    from shapely.geometry import Point
    out, over = {}, {}
    for p in truth.get("loopTracks", {}).get("places", []):
        if p["terminus"] != place["name"] or p.get("arrive", p["terminus"]) != place.get("arrive", place["name"]):
            continue
        regular = {str(v) for t in p.get("tracks", ()) for v in t.get("lines", ())}
        for t in p.get("tracks", ()):
            pts = [Point(*map(float, frame.xy(la, lo))) for la, lo in t.get("at", ())]
            loop = list(range(len(tracks)))   # (a platform too: Královka's 23 rests on its inner track, its platform)
            near = lambda j, q: min(lines[x].distance(q) for x, _ in tracks[j].get("_stretch") or [(tracks[j]["edge"], 0)])  # noqa: E731
            hit = sorted({i for q in pts for i in [min(loop, key=lambda j: near(j, q), default=None)]
                          if i is not None and near(i, q) <= R.REST_NEAR})
            if not hit:
                continue
            for ln in [str(v) for v in t.get("lines", ())] + [str(v["line"]) for v in t.get("diverted", ()) if str(v["line"]) not in regular]:
                out[ln] = hit
            for ln in map(str, t.get("overflow", ())):
                over.setdefault(ln, []).extend(hit)
    return out, over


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
        for t in p.get("tracks", ()):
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
    plats = {}
    for q in json.load(open(os.path.join(root, "data", "city.platforms.json"), encoding="utf-8"))["platforms"]:
        plats.setdefault(q["edge"], []).append(q)
    placed = {q["id"]: q for q in json.load(open(os.path.join(root, "data", "city.placement.json"), encoding="utf-8"))["stops"]}
    allplats = json.load(open(os.path.join(root, "data", "city.platforms.json"), encoding="utf-8"))["platforms"]
    bound = {q["id"]: allplats[q["platform"]]["p"] for q in json.load(open(os.path.join(root, "data", "city.stops.json"),
                                                                            encoding="utf-8"))["stops"]
             if q.get("platform") is not None}
    # (crossings OSM lacks, the maintainer's: Vozovna Pankrác's zebra at its loop's west end, #1161)
    for q in truth.get("loopTracks", {}).get("places", []):
        for c in q.get("crossings", ()):
            from shapely.geometry import Point
            pt = Point(*map(float, frame.xy(*c["at"])))
            for e in range(len(lines)):
                if lines[e].distance(pt) <= CROSS_NEAR:
                    cross[e].append((lines[e].project(pt), (FOOT_HALF if c.get("kind") == "footway" else LANE) + MARGIN))

    places, cars = {}, {}   # (cars: the longest car of each turn, by its stops)
    for t in turns:   # (the places, their turns by their stops and their shapes, and the waits)
        a, b = routes.get(t["a"]), routes.get(t["b"])
        if a is None or b is None:
            continue
        sa, sb = a["stops"][-1][0], b["stops"][0][0]
        pk = (names.get(sb, sb), names.get(sa, sa))
        place = places.setdefault(pk, {"name": pk[0], **({"arrive": pk[1]} if pk[1] != pk[0] else {}),
                                       "tracks": [], "turns": {}, "off": {}, "waits": collections.defaultdict(list),
                                       "keys": collections.defaultdict(set), "pairs": collections.defaultdict(dict)})
        place["keys"][t["line"]].add(f"{sa}>{sb}")
        place["pairs"][sb][(t["a"], t["b"])] = f"{sa}>{sb}"
        place["waits"][t["line"]].append((t["arr"], t["dep"], SINGLE if t["single"] else DOUBLE))
        k2 = f"{sa}>{sb}"
        cars[k2] = max(cars.get(k2, 0.0), SINGLE if t["single"] else DOUBLE)
    for place in places.values():   # (the tracks, over the ways round onto each first stop)
        for sb, by in place["pairs"].items():
            pairs = list(by)
            found = loop_tracks(lengths, passes, oneway, lines, [(routes[x], routes[y]) for x, y in pairs], frozenset(plats))
            for k, (x, y) in enumerate(pairs):
                b, idx = routes[y], place["turns"].setdefault(by[(x, y)], [])
                head = b["edges"][0]
                # (no track side by side, or only ones off the timetable's platforms: the departing route's first stop)
                trs = found.get(k) or []
                if not any(len(tr) < 6 or tr[5] is None for tr in trs):
                    trs = trs + [(head[0], head[1], PLATFORM, round(head[2], 2))]
                firsts = {from_stop(routes[v])[0][:2] for bb in place["pairs"].values() for _, v in bb}
                trs = [tr for tr in trs if not (len(tr) > 5 and tr[5] is not None and (tr[0], tr[1]) in firsts)]
                for tr in trs:
                    e, d, name = tr[0], tr[1], tr[2]
                    part = None   # (a side-by-side track's parting from the others, #1272)
                    i = next((j for j, q in enumerate(place["tracks"]) if q["edge"] == e and q["dir"] == d
                              and (name != PLATFORM or abs(q.get("stop", q["front"]) - tr[3]) <= 5.0)), None)
                    if i is None:
                        if name == PLATFORM:
                            front, room = tr[3], platform_room(lengths, passes, e, d, tr[3])
                            length = room
                            # (behind its platform where the trams arrive elsewhere: they move onto it to leave)
                            za = routes[x]["edges"][-1]
                            car = max(cars.get(k2, SINGLE) for k2 in by.values())
                            rear = platform_rear(placed.get(sb), e, d, tr[3], plats, lines, bound.get(sb), car)
                            # (the trams arriving at it already, either way: a stub's, Libuš's, they leave the way they came)
                            arrived_on = za[0] == e and rear is not None and (za[3] - rear) * d > -REAR_NEAR
                            if rear is not None and not arrived_on and 0 < (tr[3] - rear) * d < room:
                                # (no farther back than its longest car standing clear of the switch it comes over, where
                                # its edge begins at one: Vozovna Kobylisy's 17 stands 18 m short of its stop, its
                                # platform's rear 41 m; Bílá Hora's 22 at its stop, its platform 6 m past a switch)
                                want = rear - d * BEHIND
                                if len(passes.get((e, 0 if d > 0 else 1), ())) != 1:
                                    lim = CLEAR + car if d > 0 else lengths[e] - CLEAR - car
                                    want = max(want, lim) if d > 0 else min(want, lim)
                                # (where the trams arrive on the track itself, short of its stop, the room ends where they
                                # arrive; where it holds no tram waiting behind the one at the stop, the first waits at the
                                # stop: one behind its platform would stand where the next arrives, once the one before it
                                # has pulled up to the stop, #1229: Ústřední dílny DP's 11 arrives 54.5 m short of its stop)
                                if za[0] == e and za[1] == d and (tr[3] - za[3]) * d > 0:
                                    room = min(room, abs(tr[3] - za[3]))
                                    if room < 2 * car + QUEUE_GAP:
                                        want = tr[3]
                                if (tr[3] - want) * d >= MOVE_BACK:
                                    stop_at = tr[3]
                                    front = want
                                    room -= abs(stop_at - front)
                        else:
                            # (its front and room's start where its track has parted from the others, #1272)
                            part = (parting(lines, tr[4], True), parting(lines, tr[4], False))
                            front, room = track_room(lengths, e, d, head[2] if head[0] == e and head[1] == d else None, tr[3], *part)
                            length = tr[3] + lengths[e]
                            if len(tr) > 5 and tr[5] is not None and room < SINGLE:
                                continue   # (off the platforms and too short for a car)
                        place["tracks"].append({"edge": e, "dir": d, "front": round(front, 2), "room": round(room, 1),
                                                **({"stop": round(tr[3], 2), "pull": round(max(0.0, abs(tr[3] - front) - PULL_SHORT), 1)}
                                                   if name == PLATFORM and abs(front - tr[3]) > 0.5 else {}),
                                                # (a dead end behind it: the last in leaves first, Libuš, the maintainer,
                                                # #1161: the tram held longer stays back, the one overtaking it at the stop)
                                                **({"stub": True} if name == PLATFORM and not passes.get((e, 0 if d > 0 else 1)) else {}),
                                                "length": round(length, 1), "name": name,
                                                **({"_stretch": tr[4], "_part": part} if len(tr) > 4 else {})})
                        i = len(place["tracks"]) - 1
                    elif name == PLATFORM and "stop" not in place["tracks"][i] and (tr[3] - place["tracks"][i]["front"]) * d < 0:
                        place["tracks"][i]["front"] = tr[3]   # (the rearmost of the first stops on one edge: none behind it)
                    q, z = place["tracks"][i], routes[x]["edges"][-1]
                    if name != PLATFORM and z[0] == e and z[1] == d and (z[3] - q["front"]) * d > 0:
                        # (a track the trams arrive on, their stop past where its front would be: none waits behind
                        # where it arrived, Vozovna Pankrác's B; the room shrinks by as much)
                        q["room"] = round(max(0.0, q["room"] - abs(z[3] - q["front"])), 1)
                        q["front"] = round(z[3], 2)
                        q["_part"] = None   # (where they arrive, not where the track parts)
                    if len(tr) > 5 and tr[5] is not None:
                        # (reached only off a platform of the timetable's: the trams would arrive or depart at another,
                        # as they may at a loop of three tracks, the maintainer, #1161; kept apart, with what it misses)
                        place["off"].setdefault(by[(x, y)], {}).setdefault(i, tr[5])
                    elif i not in idx:
                        idx.append(i)
        spares(place, routes, lengths, passes, oneway, lines, placed, plats)
        for q in place["tracks"]:   # (clear of the crossings over each side-by-side track, #1161)
            if "_stretch" in q:
                clear_of_crossings(q, lengths, cross)
        single_tracks(place, routes, lengths, passes, oneway, lines, frame, truth, cross)

    out, calib = [], []
    for pk, place in sorted(places.items()):
        tracks = place["tracks"]
        fact, over = facts_at(place, tracks, lines, frame, truth)
        for ln, idx in fact.items():   # (a spare the facts give a line: one of its turns' tracks, its `off` record kept:
            for key in place["keys"].get(ln, ()):   # its trams end at that track's platform, `stop`, #1608)
                for i in idx:
                    rec = place["off"].get(key, {}).get(i)
                    if rec and i not in place["turns"][key]:
                        place["turns"][key].append(i)
                        if rec.get("_stop"):
                            rec["stop"] = rec["_stop"]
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
            more = [j for j in over.get(ln, ()) if own and j in cands[ln] and j not in own]
            per[ln] = {"track": i, **({"tracks": own} if len(own) > 1 else {}), **({"overflow": more} if more else {}), "by": by, **s, "turns": sorted(place["keys"][ln])}
            if ln in fact:
                calib.append((place["name"], ln, " or ".join(tracks[j]["name"] for j in fact[ln]),
                              tracks[rule_all[ln]]["name"] if ln in rule_all else None))
        out.append({"name": place["name"], **({"arrive": place["arrive"]} if "arrive" in place else {}),
                    "tracks": [{k: v for k, v in q.items() if not k.startswith("_")} for q in tracks], "turns": {k: sorted(v) for k, v in sorted(place["turns"].items())},
                    **({"off": {k: {str(i): {n: x for n, x in m.items() if n != "_stop"} for i, m in sorted(v.items())
                                    if i not in place["turns"].get(k, ()) or "stop" in m}
                                for k, v in sorted(place["off"].items()) if v}} if any(place["off"].values()) else {}), "lines": per})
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
    if UNPARTED:
        print("where two T3s on side-by-side tracks never pass clear by the graph (the front where the tracks are "
              f"{PART} m apart):", ", ".join(f"edge {e} {'end' if a else 'start'} {x:.1f} m" for e, a, x in UNPARTED))
    print("calibration (the recorded facts against the rule alone):")
    for name, ln, f, r in calib:
        print(f"  {name} line {ln}: fact {f}, rule {r or '-'}{'  ok' if f == r else ''}")
    print(f"{os.path.getsize(a.out) / 1e3:.0f} kB: {os.path.relpath(a.out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
