# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the signals and the stop points stand, decided in the build instead of at every game start (#22 stage 1):

    python -P -E tools/placement.py --line 17      # the last step after build_line (platforms, osm_signals, the
                                                   # validation of OSM's raw signals): writes data/lineN.json signals[]
                                                   # (signalsRaw: as build_line found them) and data/lineN.built.geojson
                                                   # (with the stop points)

The rules are src/game.js's, moved here whole: `_routeConflicts` (where roads, crossings and OSM's tram signals cross
the route), `_placeSignals` (each signal at its junction's stop line, dropped or on demand) and the platform rule of
`_initSignals` (a signal along a platform goes to its head, or hangs past it and the stop point moves back 3 m before
it). What stays in the game: the bridges (`profile.overBridge`, from the heights), the mounting (pole, span or island
tip, which needs the rendered street) and the stop zone, which depends on the set's length (maintainer, 2026-11-09:
stops are built the same everywhere at their real size from the data, the serving stop is the game's). The game keeps
its own rules as the fallback for data built before this and logs every place where its result differs from the
build's (`game.placementDiffs`).

Every decision carries its `rule` (data/lineN.built.geojson, docs/architecture.md §10.4): junctionEdge, onDemand,
afterJunction, droppedFarSide, inJunction, keptPastCross, keptFar, sameStopLine, tramHead, placedHead, platformHead,
platformHang.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing  # noqa: E402
from step_inputs import there  # noqa: E402
import ties  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STOP_AHEAD = 6.0     # m: without a sign in the data the front stops this far past the GTFS point (src/game.js STOP_AHEAD)
GAP = 20.0           # m between conflicts of one junction (a wide junction has 18 m between its streets' centre lines)
HEAD_AT = 6.0  # m: a stop line the maintainer placed (head_at) this near the track is the head's (#1068)
JUNCTION_GAP = 30.0  # m between the conflicts of the junction a tram has entered at a head (Balabenka's: 24 and 29 m, #1068)


class Route:
    """The route as src/route.js Route keeps it: the build's points as they are (#477), `at` on their segments, `nearest`
    from samples every 4 m refined onto the chords to their neighbours. Along the path the game's s is the same with or
    without the run past the termini, so a position or a heading differs from the game's by nothing."""

    def __init__(self, pts):
        p = np.asarray([q[:2] for q in pts], dtype=float)
        cum = np.concatenate([[0.0], np.cumsum(ties.hypot(*np.diff(p, axis=0).T))])
        L = float(cum[-1])
        self.p = p
        self.s = cum
        self.length = L
        samp = np.arange(0.0, L + 1e-9, 4.0)
        self.samples = np.array([self.at(s)[:2] for s in samp])
        self.sample_s = samp
        self.tree = shapely.STRtree(shapely.points(self.samples))

    def at(self, s):
        """(x, y, hx, hy) at route position s, on the 1 m chords."""
        hi = len(self.s) - 1
        i = 0 if s <= self.s[0] else hi - 1 if s >= self.s[hi] else int(np.searchsorted(self.s, s, side='right')) - 1
        a, b = self.p[i], self.p[i + 1]
        seg = (self.s[i + 1] - self.s[i]) or 1e-9
        t = max(0.0, min(1.0, (s - self.s[i]) / seg))
        dl = ties.length(b[0] - a[0], b[1] - a[1]) or 1e-9
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (b[0] - a[0]) / dl, (b[1] - a[1]) / dl

    def nearest(self, x, y):
        """(s, d): the nearest 4 m sample refined onto the chords to its neighbours (src/route.js nearest); (None, inf)
        beyond the game's reach (its 40 m grid, neighbouring cells)."""
        i = int(self.tree.query_nearest(Point(x, y), all_matches=False)[0])
        return self._refine(x, y, i)

    def nearest_many(self, points, reach):
        """As nearest in input order for points within reach. More distant points may return (None, inf).
        A refinement moves at most one 4 m sample interval, even at a bend or a route end."""
        if not len(points):
            return []
        result = [(None, math.inf)] * len(points)
        pairs = self.tree.query_nearest(shapely.points(points), all_matches=False, max_distance=reach + 4.0)
        for j, i in zip(*pairs):
            x, y = points[j]
            result[j] = self._refine(x, y, int(i))
        return result

    def _refine(self, x, y, i):
        q = self.samples[i]
        d = ties.length(q[0] - x, q[1] - y)
        if abs(math.floor(q[0] / 40) - math.floor(x / 40)) > 1 or abs(math.floor(q[1] / 40) - math.floor(y / 40)) > 1:
            return None, math.inf
        s = float(self.sample_s[i])
        for o in (-1, 1):
            if not 0 <= i + o < len(self.samples):
                continue
            r = self.samples[i + o]
            ex, ey = r[0] - q[0], r[1] - q[1]
            l2 = ex * ex + ey * ey
            if l2 < 1e-9:
                continue
            t = max(0.0, min(1.0, ((x - q[0]) * ex + (y - q[1]) * ey) / l2))
            dd = ties.length(q[0] + ex * t - x, q[1] + ey * t - y)
            if dd < d:
                d, s = dd, float(self.sample_s[i] + (self.sample_s[i + o] - self.sample_s[i]) * t)
        return s, d


def stop_points(stops, length):
    """The front's stop point of each stop before the platform rule: beside its sign, else STOP_AHEAD past the GTFS
    point; never in the route's last 2 m (src/game.js _initStops)."""
    return [min(st['sign'] if st.get('sign') is not None else st['s'] + STOP_AHEAD, length - 2) for st in stops]


def _densify(line, step):
    out = [tuple(line[0][:2])]
    for a, b in zip(line, line[1:]):
        n = math.ceil(ties.length(b[0] - a[0], b[1] - a[1]) / step)
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    return out


def widened(roads, tracks):
    """The roads as the game widens them before it looks for conflicts (src/streets.js widenTramStreets): a road with 60 %
    of its points within 2.6 m of a track carries the track zone too, 3.2 m per track (two where tracks lie 1.6 m to
    both sides of 30 % of its points). Copies; the data's roads stay as they are."""
    segs = [LineString([a[:2], b[:2]]) for t in tracks for a, b in zip(t['p'], t['p'][1:]) if a[:2] != b[:2]]
    tree = shapely.STRtree(segs) if segs else None

    def dist(pts):
        if tree is None or not len(pts):
            return np.full(len(pts), np.inf)
        idx, d = tree.query_nearest(shapely.points(np.asarray(pts)), return_distance=True, all_matches=False)
        out = np.full(len(pts), np.inf)
        out[idx[0]] = d
        return out
    out = []
    for r in roads:
        r = dict(r)
        if not r.get('f') and (r.get('w') or 0) >= 5 and len(r['p']) >= 2:
            pts = _densify(r['p'], 5)
            near = dist(pts) < 2.6
            off = []
            for i, (x, y) in enumerate(pts):
                a, c = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
                hx, hy = c[0] - a[0], c[1] - a[1]
                hl = ties.length(hx, hy) or 1
                off += [(x - hy / hl * 1.6, y + hx / hl * 1.6), (x + hy / hl * 1.6, y - hx / hl * 1.6)]
            d2 = dist(off)
            both = (d2[0::2] < 0.8) & (d2[1::2] < 0.8)
            if near.mean() >= 0.6:
                r['w'] = r['w'] + 3.2 * (2 if both.mean() > 0.3 else 1)
        out.append(r)
    return out


def route_conflicts(R, roads, crossings, osm_tram, stops, targets):
    """[{s, start, car, yard}] by s: where streets, crossings and OSM's tram signals cross the route (src/game.js
    _routeConflicts). `osm_tram`: [(x, y)] or None where the line has no OSM signal data."""
    out = []
    for r in roads:
        if r.get('t'):
            continue
        chain = (r.get('way') or r['p']) if r.get('b') else None
        ends = (chain[0], chain[-1]) if chain else None
        P = r['p']
        for i in range(1, len(P)):
            a, b = P[i - 1], P[i]
            L = ties.length(b[0] - a[0], b[1] - a[1]) or 1e-9
            _, md = R.nearest((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if md > L / 2 + 3:
                continue
            t = 0.0
            while t <= L:
                x, y = a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L
                s, d = R.nearest(x, y)
                t += 1.0
                if d > 1.2:
                    continue
                if ends and min(ties.length(e[0] - x, e[1] - y) for e in ends) > 25:
                    break
                _, _, hx, hy = R.at(s)
                cos = abs(((b[0] - a[0]) * hx + (b[1] - a[1]) * hy) / L)
                if cos < 0.95:
                    out.append({'s': s, 'start': s - (r.get('w') or 3) / 2 / max(0.3, math.sqrt(1 - cos * cos)),
                                'car': bool(not r.get('f') and r.get('c')), 'yard': bool(not r.get('f') and not r.get('c'))})
                break
    return sorted(out + point_conflicts(R, crossings, osm_tram, stops), key=lambda c: c['s'])


def point_conflicts(R, crossings, osm_tram, stops):
    """The conflicts of the crossings (s along the route) and of OSM's tram signals ([(x, y)] or None), the tail of
    `route_conflicts` (tools/city_placement.py takes the streets' part from the edges, the rest from here): a
    crossing along a platform is the platform's own walkway where OSM has signals there and no tram signal near it."""
    tram = [s for s, d in R.nearest_many(osm_tram or (), 4) if d < 4]

    def in_platform(s):
        return osm_tram is not None and any(st.get('p0') is not None and st['p0'] + 2 < s < st['p1'] - 0.5 for st in stops) \
            and not any(abs(t - s) < 5 for t in tram)
    return [{'s': s, 'start': s - 2, 'car': False} for s in crossings if not in_platform(s)] \
        + [{'s': s, 'start': s - 2.5, 'car': False} for s in tram]


# What OSM gives along the track (tools/build_line.py for a line's route, tools/city_placement.py for the city's walks):
# a traffic signal within SIGNAL_REACH m of the route, signals within SIGNAL_GROUP m of each other along it one
# junction, its tram signal SIGNAL_BACK m before the first; a level crossing within LEVEL_REACH m, any other crossing
# within CROSSING_REACH, a crossing within CROSSING_GAP m after one kept the same
SIGNAL_REACH, SIGNAL_GROUP, SIGNAL_BACK, SIGNAL_END = 30.0, 45.0, 6.0, 30.0
LEVEL_REACH, CROSSING_REACH, CROSSING_GAP = 4.0, 8.0, 25.0


def point_kind(tags):
    """(kind, reach in m) of an OSM node along the track: ('signal', SIGNAL_REACH) a traffic signal, ('level', ...) a
    level crossing, ('crossing', ...) a pedestrian or tram crossing; None for anything else."""
    if tags.get('highway') == 'traffic_signals':
        return 'signal', SIGNAL_REACH
    if tags.get('railway') in ('tram_level_crossing', 'level_crossing'):
        return 'level', LEVEL_REACH
    if tags.get('railway') in ('tram_crossing', 'crossing') or tags.get('highway') == 'crossing':
        return 'crossing', CROSSING_REACH
    return None


# Which of OSM's signals stand for a tram signal (#1068). The maintainer's rule (#732): a tram signal stands at a
# platform's end, or at the edge of a junction before the tram enters it; at the junction's far side there is none, in
# any direction (the junction's controller covers the whole junction, with its pedestrian signals). A node of a tram way
# (the tram's own head, railway=signal or a traffic signal there, or a signalled crossing over that track) stands for
# its track alone, within TRAM_REACH m, in the direction tagged (on_tram): the loop's head at Královka and the crossing
# over the loop's track stood for line 22's track beside them too. Mostly the junction's car signals and signalled
# pedestrian crossings stand for the tram's heads. One of those does only where what it guards meets a tram track (GUARD_MEET m;
# any: a junction's heads stand for the tracks through it, the depot's at Motol for line 9's too): its
# road ahead (GUARD_ROAD m in its traffic_signals:direction, straight on through the junctions, turning under
# acos(GUARD_STRAIGHT)), or a crossing at it (the footway through it, or a footway or a street that meets its road
# within GUARD_AT m on, followed GUARD_CROSS m either way: the junction it guards). Not at another level: a way or a tram way on a bridge or in a tunnel. A car signal on a
# carriageway beside the track guards nothing the tram crosses: Plzeňská at Makovského, Bělohorská where the Královka
# loop crosses its lane, Pod Krejcárkem (maintainer, #732).
GUARD_ROAD, GUARD_AT, GUARD_CROSS, GUARD_MEET, GUARD_STRAIGHT, TRAM_REACH = 40.0, 12.0, 30.0, 1.5, 0.8, 1.5
# (and on a route, a road's signal whose crossing of that route's own track lies over GUARD_PASSED m behind it stands at
# that crossing's far side: none for that way, Plzeňská's at Makovského towards Řepy, maintainer #732)
GUARD_PASSED = 15.0
FOOT = ('footway', 'path', 'cycleway', 'pedestrian', 'steps')


def signal_kind(tags, face):
    """raw_signals' kind of an OSM signal (signal_source): 'crossing' a signalled pedestrian crossing, 'tram' the tram's
    own head (on a tram way: on_tram's `face` not None), None a road's signal."""
    if tags.get('highway') == 'crossing' and tags.get('railway') != 'signal':
        return 'crossing'
    return 'tram' if face is not None else None


def signal_source(tags):
    """Whether an OSM node may stand for a tram signal (`guards` decides): a traffic signal, a signalled pedestrian
    crossing, a railway signal."""
    return tags.get('highway') == 'traffic_signals' or tags.get('railway') == 'signal' or (
        tags.get('highway') == 'crossing' and (tags.get('crossing') == 'traffic_signals' or tags.get('crossing:signals') == 'yes'))


def separated(tags):
    """A way at another level than the street: on a bridge, in a tunnel, on another layer (a building's passage is at
    the street's: the tram at Motol under the hospital's wing)."""
    if tags.get('tunnel') == 'building_passage':
        return False
    return tags.get('bridge') not in (None, 'no') or tags.get('tunnel') not in (None, 'no') \
        or tags.get('layer') not in (None, '0')


def _key(p):
    return (round(p[0], 1), round(p[1], 1))


class Ways:
    """OSM's ways near the track by their vertices (`ways` [(tags, [(x, y)])], the roads, footways and tram ways), to
    follow a road from a signal."""

    def __init__(self, ways):
        self.ways = [(t, [tuple(q[:2]) for q in p]) for t, p in ways]
        self.at, self._tram = {}, None
        for i, (_, p) in enumerate(self.ways):
            for j, q in enumerate(p):
                self.at.setdefault(_key(q), []).append((i, j))

    def meets_tram(self, pts):
        """Whether one of the points lies within GUARD_MEET m of a tram way at the street's level, not where one on a
        bridge or in a tunnel passes."""
        street = self._trams()[0]
        pts = self.at_street(pts)
        return bool(pts) and street is not None and len(street.query(shapely.points(pts), predicate='dwithin',
                                                                       distance=GUARD_MEET)[0]) > 0

    def at_street(self, pts):
        """The points not where a tram way on a bridge or in a tunnel passes."""
        sep = self._trams()[1]
        if not pts or sep is None:
            return list(pts)
        out = set(int(i) for i in sep.query(shapely.points(pts), predicate='within')[0])
        return [q for k, q in enumerate(pts) if k not in out]

    def _trams(self):
        if self._tram is None:
            street, sep = [], []
            for t, p in self.ways:
                if t.get('railway') in ('tram', 'light_rail') and len(p) > 1:
                    (sep if separated(t) else street).append(LineString(p))
            self._tram = (shapely.STRtree(street) if street else None,
                          shapely.STRtree([g.buffer(GUARD_MEET + 1) for g in sep]) if sep else None)
        return self._tram

    def trace(self, i, j, d, length, keep):
        """Along way i from its vertex j in direction d (+1, -1) for `length` m, on through its end into the way that
        goes straightest on (one `keep(tags)` takes): [(x, y, metres from the start, vertex: bool, tags)]."""
        p = self.ways[i][1]
        out, run, seen = [(*p[j], 0.0, True, self.ways[i][0])], 0.0, {i}
        while run < length:
            p, t = self.ways[i][1], self.ways[i][0]
            k = j + d
            if 0 <= k < len(p):
                a, b = p[j], p[k]
                L = ties.length(b[0] - a[0], b[1] - a[1])
                if run + L >= length:
                    u = (length - run) / (L or 1)
                    out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, length, False, t))
                    break
                run += L
                out.append((*b, run, True, t))
                j = k
                continue
            if len(p) < 2:
                break
            hx, hy = p[j][0] - p[j - d][0], p[j][1] - p[j - d][1]
            hl = ties.length(hx, hy) or 1
            best = None
            for i2, j2 in self.at.get(_key(p[j]), ()):
                q = self.ways[i2][1]
                if i2 in seen or not keep(self.ways[i2][0]):
                    continue
                for d2 in (1, -1):
                    if 0 <= j2 + d2 < len(q):
                        vx, vy = q[j2 + d2][0] - q[j2][0], q[j2 + d2][1] - q[j2][1]
                        c = (vx * hx + vy * hy) / (hl * (ties.length(vx, vy) or 1))
                        if c > GUARD_STRAIGHT and (best is None or c > best[0]):
                            best = (c, i2, j2, d2)
            if best is None:
                break
            _, i, j, d = best
            seen.add(i)
        return out


def _foot(t):
    return t.get('highway') in FOOT and t.get('footway') != 'sidewalk'


def on_tram(x, y, tags, ways):
    """For an OSM signal at (x, y) on a tram way (signal_source): the way it faces, (dx, dy) along the track or (0, 0)
    both ways; None off the tram ways."""
    for i, j in ways.at.get(_key((x, y)), []):
        t, p = ways.ways[i]
        if t.get('railway') not in ('tram', 'light_rail') or len(p) < 2:
            continue
        dr = tags.get('railway:signal:direction') or tags.get('traffic_signals:direction')
        if dr not in ('forward', 'backward'):
            return (0.0, 0.0)
        a, b = p[max(0, j - 1)], p[min(len(p) - 1, j + 1)]
        L = ties.length(b[0] - a[0], b[1] - a[1]) or 1
        k = 1 if dr == 'forward' else -1
        return ((b[0] - a[0]) / L * k, (b[1] - a[1]) / L * k)
    return None


def passed(s, met):
    """Whether a road's signal at s on a route guards only a crossing of the route's track it has passed: `met` the s of
    the points where what it guards meets that track (none: it guards another track, kept)."""
    return bool(met) and max(met) < s - GUARD_PASSED


def guards(x, y, tags, ways):
    """What an OSM signal at (x, y) off the tram ways (signal_source, on_tram) guards: the points [(x, y)] every metre
    or less of its road ahead and of the crossings at it, at the street's level (none: it guards nothing, a railway
    signal off the tram ways)."""
    at = ways.at.get(_key((x, y)), [])
    hw = tags.get('highway')
    if hw not in ('traffic_signals', 'crossing'):
        return []
    lines = []
    cross_at = set()
    for i, j in at:
        t = ways.ways[i][0]
        if 'highway' not in t:
            continue
        if _foot(t):
            # the crossing it is (a signalled crossing, a pedestrians' signal)
            lines += [ways.trace(i, j, d, GUARD_CROSS, _foot) for d in (1, -1)]
            continue
        if hw == 'crossing':
            continue
        dr = tags.get('traffic_signals:direction')
        for d in ((1,) if dr == 'forward' else (-1,) if dr == 'backward' else (1, -1)):
            tr = ways.trace(i, j, d, GUARD_ROAD, lambda t2: 'highway' in t2 and not _foot(t2))
            lines.append(tr)
            cross_at |= {_key(q[:2]) for q in tr if q[3] and q[2] <= GUARD_AT}
    own = {i for i, _ in at}
    for k in cross_at:
        for i, j in ways.at.get(k, ()):
            t = ways.ways[i][0]
            if i in own or 'highway' not in t or t.get('footway') == 'sidewalk':
                continue
            keep = _foot if _foot(t) else (lambda t2: 'highway' in t2 and not _foot(t2))
            lines += [ways.trace(i, j, d, GUARD_CROSS, keep) for d in (1, -1)]
    pts = []
    for tr in lines:
        for a, b in zip(tr, tr[1:]):
            if separated(b[4]):
                continue
            n = max(1, math.ceil(b[2] - a[2]))
            pts += [(a[0] + (b[0] - a[0]) * u / n, a[1] + (b[1] - a[1]) * u / n) for u in range(n + 1)]
    return pts


def raw_signals(found, length, keep=()):
    """The tram signals before OSM's traffic signals: `found` [(s, id)] or [(s, id, kind)] along the route, those within
    SIGNAL_GROUP of the one before one junction: [{s, cross, ids}], s SIGNAL_BACK m before its first, `cross` the middle
    of the junction's; none within SIGNAL_END m of the route's ends. Kinds (#1068): 'crossing', a signalled crossing,
    stands for one only where no other signal stands within SIGNAL_GROUP m (Bertramka's, maintainer #732): near one it
    is that junction's pedestrian signal, under its controller, and does not chain the junction into the next
    (Balabenka's crossings joined the platform's head and Českomoravská's into one). 'tram', the tram's own head on its
    track, with the group's last signal over GAP m past it, is where the junction's tram signal stands: its `cross` (the
    loop's head at Královka, Myslbekova's car signals 44 m on took line 22's head to their junction's edge; Erbenova's
    car signal 17 m past its head leaves it as it was). `keep`: the ids the maintainer's word keeps as heads
    (head_facts): their group is never dropped inside a junction. 'placed': a head whose stop line the maintainer placed
    (head_at, its s there): its group's stands there (place_signals' placedHead)."""
    kind = {q[1]: (q[2] if len(q) > 2 else None) for q in found}
    strong = sorted(q[0] for q in found if kind[q[1]] != 'crossing')
    found = [q[:2] for q in found if kind[q[1]] != 'crossing' or not any(abs(t - q[0]) < SIGNAL_GROUP for t in strong)]
    groups = []
    for s, i in sorted(found, key=lambda q: q[0]):
        if groups and s - groups[-1][-1][0] < SIGNAL_GROUP:
            groups[-1].append((s, i))
        else:
            groups.append([(s, i)])
    out = []
    for g in groups:
        placed = [s for s, i in g if kind[i] == 'placed']
        head = bool(placed) or kind[g[0][1]] == 'tram'    # (a head on the track stands where it is: place_signals' tramHead)
        s0 = placed[0] if placed else g[0][0] - (0 if head else SIGNAL_BACK)
        if s0 < SIGNAL_END or s0 > length - SIGNAL_END:
            continue
        own = placed or [s for s, i in g if kind[i] == 'tram']
        far = own and g[-1][0] - own[0] > GAP
        out.append({'s': s0, 'cross': own[0] if far else (g[0][0] + g[-1][0]) / 2, 'ids': [i for _, i in g],
                    **({'own': True} if head else {}), **({'placed': True} if placed else {}),
                    **({'keep': True} if placed or any(i in keep for _, i in g) else {})})
    return out


def merged_crossings(found):
    """The crossings along the route ([s]), one where several lie within CROSSING_GAP m after the first."""
    out = []
    for s in sorted(found):
        if out and s - out[-1] < CROSSING_GAP:
            continue
        out.append(s)
    return out


ROAD_WIDTH = {'motorway': 16, 'trunk': 14, 'primary': 12, 'secondary': 10, 'tertiary': 8, 'primary_link': 7,
              'secondary_link': 7, 'tertiary_link': 6, 'trunk_link': 7, 'residential': 6.5, 'unclassified': 6,
              'living_street': 5, 'service': 4, 'pedestrian': 6, 'footway': 2.5}
CAR_ROADS = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'motorway_link',
             'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link')


def road(t, line):
    """A road as the build keeps it ({p, w, f, c, z, n, b, t, ln, lf, lb, o}) from an OSM way's tags `t` and its
    points `line` (metres), or None where it is left out (a building passage, an area)."""
    # (road tunnels are kept, flagged "t": the game runs their cars below ground and draws portals)
    if t.get("tunnel") == "building_passage" or t.get("area") == "yes":
        return None
    w = ROAD_WIDTH.get(t.get("highway"), 5)
    if "lanes" in t:
        try:
            w = max(w, int(t["lanes"].split(";")[0]) * 3.2)
        except ValueError:
            pass
    hw = t.get("highway")
    r = {"p": [[round(x, 1), round(y, 1)] for x, y in line], "w": w,
         "f": 1 if hw in ("footway", "pedestrian", "living_street") else 0,
         "c": 1 if hw in CAR_ROADS and t.get("service") is None
         and not any(t.get(k) in ("no", "private", "destination", "delivery")
                     for k in ("access", "vehicle", "motor_vehicle", "motorcar")) else 0}
    if hw == "footway" and t.get("footway") == "crossing" and (
            t.get("crossing") in ("zebra", "marked", "uncontrolled", "traffic_signals", "pedestrian_signals")
            or t.get("crossing:markings") not in (None, "no") or t.get("crossing_ref") == "zebra"):
        r["z"] = 1  # painted pedestrian crossing (zebra)
    if t.get("name"):
        r["n"] = t["name"]  # street name: where a review finding is (src/review.js, #129)
    if t.get("bridge") not in (None, "no"):
        r["b"] = 1
    if t.get("tunnel") == "yes":
        r["t"] = 1
    # lanes as tagged (the game drives one lane per direction unless these say more)
    for tag, k in (("lanes", "ln"), ("lanes:forward", "lf"), ("lanes:backward", "lb")):
        try:
            n = int(str(t.get(tag, "")).split(";")[0])
            if 0 < n < 9:
                r[k] = n
        except ValueError:
            pass
    ow = t.get("oneway")
    if ow in ("yes", "true", "1") or t.get("junction") == "roundabout":
        r["o"] = 1
    elif ow == "-1":
        r["o"] = -1
    return r


def place_signals(signals, C, stops, targets):
    """The signals at their junctions (src/game.js _placeSignals): a list of dicts with s, s0, cross, and as decided
    edge, farEdge, demand, drop and the `rule`; and the moves as the game logs them."""
    every = C

    def edge(lo, hi):
        return min(c['start'] for c in C[lo:hi + 1])

    def conflict_of(d, frm):
        # (the first conflict from `frm` on, else the one nearest the signal's own crossing: its index, -1 none near)
        k = next((i for i, c in enumerate(C) if c['s'] > frm - 3), -1)
        best = C[k]['s'] - frm if k >= 0 else math.inf
        if best > 40:
            k, best = -1, math.inf
            for i, c in enumerate(C):
                e = abs(c['s'] - d['cross'])
                if e < best:
                    best, k = e, i
            if best > 30:
                k = -1
        return k

    def junction_end(hi):
        # (the last conflict of the junction a head lets the tram into: on while the next lies within JUNCTION_GAP)
        while hi < len(C) - 1 and C[hi + 1]['s'] - C[hi]['s'] < JUNCTION_GAP:
            hi += 1
        return C[hi]['s']

    def cluster_of(k):
        lo = hi = k
        while lo > 0 and C[lo]['s'] - C[lo - 1]['s'] < GAP:
            lo -= 1
        while hi < len(C) - 1 and C[hi + 1]['s'] - C[hi]['s'] < GAP:
            hi += 1
        return lo, hi
    out = [dict(d) for d in signals]
    moved = []
    ends, plats = {}, set()    # (the last conflict of the junction each signal guards; the signals along a platform)
    for d in out:
        s0 = d['s']
        d['s0'] = s0
        plat = next((i for i, st in enumerate(stops)
                     if d['s'] > (st['p0'] if st.get('p0') is not None else targets[i] - 30) - 1 and d['s'] < targets[i] + 2), None)
        frm = max(d['s'], targets[plat]) if plat is not None else d['s']
        if plat is not None:
            plats.add(id(d))
        # (a road no through traffic takes, `yard`: a driveway or a closed service road, before the signal's own crossing
        # is no part of its junction, nor does it join one to what lies before it. Botanicka zahrada's towards Albertov
        # stood 26 m before its junction, at a walkway beyond a service road, neither of them protected: a player's note
        # fb-20261219-205017, #733. Where nothing else is near, the driveway is its junction as before)
        C = [c for c in every if not (c.get('yard') and c['s'] < d['cross'])]
        k = conflict_of(d, frm)
        if k < 0:
            C = every
            k = conflict_of(d, frm)
        if d.get('own'):
            # (OSM's head on the tram's track, first of its junction's: where it is mapped, #1068)
            d['edge'], d['rule'] = d['s'] + 4, 'placedHead' if d.get('placed') else 'tramHead'
            if k >= 0:
                ends[id(d)] = junction_end(cluster_of(k)[1])
            continue
        if k < 0:
            d['demand'], d['rule'] = True, 'onDemand'
            moved.append(f"{round(s0)} on demand")
            continue
        lo, hi = cluster_of(k)
        own_street = any(c['car'] for c in C[lo:hi + 1])
        behind = [c for c in C if c['car'] and d['s'] - 25 < c['s'] < d['s']]
        if not own_street and behind:
            blo, bhi = cluster_of(C.index(behind[-1]))
            first = edge(blo, bhi)
            if not any(o is not d and first - 30 < o['s'] < first for o in signals):
                ends[id(d)] = junction_end(bhi)
                d['s'], d['edge'] = first - 4, first
                d['cross'] = next(c for c in C[blo:] if c['car'])['s']
                d['rule'] = 'afterJunction'
                moved.append(f"{round(s0)}→{round(d['s'])} (it stood after its junction)")
                continue
            d['drop'], d['rule'] = True, 'droppedFarSide'
            moved.append(f"{round(s0)} dropped (a far-side crossing of the junction before it)")
            continue
        d['edge'] = edge(lo, hi)
        ends[id(d)] = junction_end(hi)
        if plat is None and d.get('cross') is not None and d['edge'] > d['cross'] + 5 and d['cross'] > d['s']:
            moved.append(f"{round(s0)} kept (the first conflict at {round(d['edge'])} lies past its own crossing {round(d['cross'])})")
            d['edge'], d['rule'] = d['cross'], 'keptPastCross'
            continue
        want = d['edge'] - 4
        if want > d['s'] + 25:
            moved.append(f"{round(s0)} kept (its junction edge {round(want - d['s'])} m on)")
            d['farEdge'], d['edge'], d['rule'] = d['edge'], d['s'] + 4, 'keptFar'
            continue
        d['rule'] = 'junctionEdge'
        if abs(want - d['s']) > 1:
            d['s'] = want
            moved.append(f"{round(s0)}→{round(d['s'])}")
    # (a junction is entered once: a signal whose stop line lies before the last conflict of the junction the signal
    # before it lets the tram into stands inside it, where there is none, in any direction: the junction's controller
    # covers it as a whole (maintainer, #732, #1068). A platform's signal stays, for the platform rule)
    prev = None
    for d in sorted([d for d in out if not d.get('drop')], key=lambda d: d['s']):
        if id(d) not in ends:
            continue
        if prev is not None and id(d) not in plats and not d.get('keep') and prev['s'] < d['s'] < ends[id(prev)]:
            d['drop'], d['rule'] = True, 'inJunction'
            moved.append(f"{round(d['s0'])} dropped (inside the junction entered at {round(prev['s'])})")
            continue
        prev = d
    live = sorted([d for d in out if not d.get('drop')], key=lambda d: d['s'])
    for i in range(1, len(live)):
        a, b = live[i - 1], live[i]
        if b['s'] - a['s'] >= 8 or a.get('drop'):
            continue
        later = b if b.get('cross', b['s']) >= a.get('cross', a['s']) else a
        if later.get('placed'):    # (the stop line the maintainer placed stays)
            later = a if later is b else b
        later['drop'], later['rule'] = True, 'sameStopLine'
        moved.append(f"{round(later['s0'])} dropped (at the stop line of {round((a if later is b else b)['s0'])})")
    return out, moved


def platform_rule(placed, stops, targets):
    """A signal never stands along a platform (src/game.js _initSignals): it moves to the platform head, or, where the
    crossing follows too closely, hangs past it. No signal moves a stop point (#694: by the D1/2 rules the stop sign is
    the stop point by definition): (placed, before) with `before` the hung signals whose
    stop line lies before their stop's point, [(signal, stop index)] (src/game.js signalsBeforeSign). Changes `placed`
    in place; the signals' `head` is the stop's index."""
    before = []
    for d in placed:
        if d.get('drop') or d.get('placed'):    # (a stop line the maintainer placed stands there)
            continue
        for i, st in enumerate(stops):
            a = (st['p0'] if st.get('p0') is not None else targets[i] - 30) - 1
            b = targets[i] + 2
            if not a < d['s'] < b:
                continue
            if b < d.get('edge', d['cross']) - 1:
                d['s'], d['rule'] = b, 'platformHead'
            else:
                d['hang'], d['head'], d['rule'] = True, i, 'platformHang'
                far = d.get('farEdge', d.get('edge', d['cross']))
                d['s'] = max(d['s'], min(targets[i], far) + 3)
                if d['s'] - 3 < targets[i]:
                    before.append((d, i))
    return placed, before


def place(data, osm_tram):
    """(signals, stop targets, moves, conflicts, route, the hung signals before their stop's point) for a line's data."""
    R = Route(data['path'])
    stops = data['stops']
    targets = stop_points(stops, R.length)
    C = route_conflicts(R, widened(data.get('roads', []), data.get('tracks', [])), data.get('crossings', []), osm_tram, stops, targets)
    placed, moved = place_signals(data.get('signals', []), C, stops, targets)
    placed, before = platform_rule(placed, stops, targets)
    return placed, targets, moved, C, R, before


# The survey's ground areas (src/terrain.js groundArea) and their rank where they overlap (SURFACE_RANK)
SURFACE_RANK = {'tram': 9, 'road': 8, 'island': 7, 'median': 7, 'platform': 7, 'sidewalk': 6, 'parking': 5, 'cycle': 5, 'paved': 4,
                'stairs': 3, 'green': 2, 'water': 1}
LANE, RAISED = {'road', 'parking'}, {'island', 'median', 'platform', 'sidewalk', 'paved'}


class Survey:
    """The survey's ground areas (data/lineN.dtm.json) by point. Where areas overlap the game takes the one nearest the
    lidar ground, which measures the top of what stands there: an island over the road it was drawn on. Here the smaller
    area, the one drawn over the other (the higher rank took the road under every island: 39 platforms read as Vienna-type
    stops on lines 17 and 22); the game logs where they disagree (#22 stage 2). Each area with its holes (`h`) and a
    self-intersecting ring repaired, as the game triangulates them (src/terrain.js): dropped, the 27,644 m² carriageway
    of Seifertova hid the Vienna-type stop Lipanská on line 9."""

    def __init__(self, areas):
        from shapely.geometry import Polygon
        from shapely.validation import make_valid
        self.polys, self.cls = [], []
        for a in areas:
            if a.get('l') != 0 or a['c'] in ('wall', 'roof', 'deck', 'rail'):
                continue
            rings = a['r'] if a['r'] and isinstance(a['r'][0][0], (list, tuple)) else [a['r'], *(a.get('h') or [])]
            try:
                poly = Polygon([q[:2] for q in rings[0]], [[q[:2] for q in h] for h in rings[1:] if len(h) >= 3])
            except (ValueError, TypeError):
                continue
            if not poly.is_valid:
                parts = [g for g in shapely.get_parts(make_valid(poly)) if g.geom_type in ('Polygon', 'MultiPolygon')]
                poly = shapely.union_all(parts) if parts else poly
            if poly.is_valid and not poly.is_empty:
                self.polys.append(poly)
                self.cls.append(a['c'])
        self.tree = shapely.STRtree(self.polys) if self.polys else None

    def class_at(self, x, y):
        if self.tree is None:
            return None
        hit = [int(i) for i in self.tree.query(Point(x, y), predicate='within')]
        if not hit:
            return None
        return self.cls[min(hit, key=lambda i: (self.polys[i].area, -SURFACE_RANK.get(self.cls[i], 1)))]


def offset(R, s, lateral):
    """The point `lateral` m left of the route at s (src/route.js offset: the heading over 3 m either way)."""
    x, y, _, _ = R.at(s)
    ax, ay, _, _ = R.at(s - 3)
    bx, by, _, _ = R.at(s + 3)
    l = ties.length(bx - ax, by - ay) or 1
    return x - (by - ay) / l * lateral, y + (bx - ax) / l * lateral


def vienna(R, survey, s0, s1):
    """A Vienna-type stop (src/game.js _vienna): boarding from the sidewalk across the car lane, cars stop behind the
    open doors. Right of the track along the stop (2.2-3.4 m) the survey has mostly car lane, not an island or a raised
    edge. The kerb's offset (m right of the track: the first sidewalk out to 12 m), or None."""
    lane = raised = 0
    kerb, nk = 0.0, 0
    s = s0 + 3
    while s < s1 - 2:
        for off in (2.2, 2.8, 3.4):
            c = survey.class_at(*offset(R, s, -off))
            lane += c in LANE
            raised += c in RAISED
        off = 3.4
        while off <= 12 + 1e-9:
            if survey.class_at(*offset(R, s, -off)) in RAISED:
                kerb += off
                nk += 1
                break
            off += 0.4
        s += 4
    if lane + raised < 3 or lane / (lane + raised) <= 0.5:
        return None
    return kerb / nk if nk else 6.0


def side_of(pl, rt, proj):
    """-1 where the platform lies right of the route (the doors' side), +1 left (src/game.js _buildPlatforms)."""
    lat = 0.0
    for (x, y), (s, _) in zip((q[:2] for q in pl['p']), proj):
        qx, qy, hx, hy = rt.at(s)
        lat += hx * (y - qy) - hy * (x - qx)
    return 1 if lat > 0 else -1


TIE = 0.001  # (m: two paths this close to a platform run over the same track, `assign`)
NEAR = 12.0  # m: a platform is drawn along a path this near it on average (`place_platform`)


def assign(pl, R, RB):
    """The path a platform is drawn along, (route, projections, mean distance, tied) or None: of the two within NEAR m
    those with it on their doors' side (the right), the nearer, else the nearer of the two; the back path where they tie
    within TIE, `tied` the other path's (route, projections) then, else None. Two paths that tie run over the same track
    the same way, and the platform serves both (the maintainer, #419: platforms belong to the track, as the city network
    will place them, docs/architecture.md). On line 9's round trip both run so from Řepy to Motol: nine platforms there
    were 1e-13 m apart, and float noise had given each to one path only. The doors' side settles side by side tracks run
    the same way (#715): at Sídliště Řepy the route ends on line 10's arrival track at B and the back path leaves on line
    9's at L, whose island lies between the two, 0.4 m from the route and 3.4 m from its own track."""
    cands = []
    for rt in [R] + ([RB] if RB else []):
        proj = [rt.nearest(x, y) for x, y in (q[:2] for q in pl['p'])]
        if any(s is None for s, _ in proj):
            continue
        cands.append((rt, proj, sum(q[1] for q in proj) / len(proj)))
    if not cands:
        return None
    if len(cands) == 2 and abs(cands[0][2] - cands[1][2]) <= TIE:
        return (*cands[1], cands[0][:2])   # (the back path draws it, the route is served too)
    doors = [c for c in cands if c[2] <= NEAR and side_of(pl, c[0], c[1]) < 0]
    return (*min(doors or cands, key=lambda c: c[2]), None)


def ours(pl, R):
    """(s0, s1) on the route where it passes the platform on its doors' side within 12 m, whichever path the platform
    is drawn along, else None (src/game.js _buildPlatforms `ours`): on line 9's round trip the back path runs over the
    same tracks the same way and took half our platforms by a hair, each drawn with a second stop sign. Judged by the
    platform's points along the route: line 37 starts at the head of Spojovací's platform, 29 m of it behind the start."""
    proj = [R.nearest(x, y) for x, y in (q[:2] for q in pl['p'])]
    ins = [i for i, (s, _) in enumerate(proj) if s is not None and 0.5 < s < R.length - 0.5]
    if not ins or sum(proj[i][1] for i in ins) / len(ins) > 12 or side_of({'p': [pl['p'][i] for i in ins]}, R, [proj[i] for i in ins]) > 0:
        return None
    if pl.get('gtfs'):
        return proj[0][0] + 1 - 32, proj[0][0] + 1
    return min(proj[i][0] for i in ins), max(proj[i][0] for i in ins)


PLATFORM_KEYS = ('path', 's0', 's1', 'side', 'far', 'ours', 'also')


def place_platform(pl, R, RB):
    """Where the game draws an OSM platform (src/platforms.js reads it, #419): {'path': 'route' or 'back' (the nearer
    of the two, within 12 m on average), 's0', 's1' along it (a platform known only from GTFS: 31 m back from 1 m
    past its stop position, room for a two-car set), 'side' (-1 right, the doors' side), 'far' (its farthest point's
    offset on that side, m), 'ours' ((s0, s1) on the route where a back-path platform is our stop's, else None),
    'also' (where the other path ties: [{'path', 's0', 's1', 'side', 'far'}] along it, the platform not drawn again)},
    or {'path': None} where it is not drawn (farther, shorter than 8 m or longer than 120 m)."""
    best = assign(pl, R, RB)
    if best is None or best[2] > NEAR:
        return {'path': None}
    rt, proj, _, tied = best
    at = along(pl, rt, proj, R)
    if at is None:
        return {'path': None}
    other = along(pl, *tied, R) if tied else None
    return {**at, 'ours': ours(pl, R) if rt is not R else None, 'also': [other] if other else None}


def along(pl, rt, proj, R):
    """{'path', 's0', 's1', 'side', 'far'} of a platform along path `rt` (its points' projections `proj`), or None where
    it is not drawn (shorter than 8 m or longer than 120 m)."""
    s0, s1 = min(q[0] for q in proj), max(q[0] for q in proj)
    if pl.get('gtfs'):
        s1 = proj[0][0] + 1
        s0 = s1 - 32
    if s1 - s0 < 8 or s1 - s0 > 120:
        return None
    side = side_of(pl, rt, proj)
    lats = []
    for (x, y), (s, _) in zip((q[:2] for q in pl['p']), proj):
        qx, qy, hx, hy = rt.at(s)
        lats.append(hx * (y - qy) - hy * (x - qx))
    return {'path': 'route' if rt is R else 'back', 's0': s0, 's1': s1, 'side': side, 'far': max(l * side for l in lats)}


def stop_types(data, survey, targets, R, RB):
    """The stop type of each OSM platform on the doors' side (`kerb` per data.platforms index, src/platforms.js
    buildPlatforms) and of each stop without such a platform over the 30 m before its point (buildStop):
    ({platform index: kerb}, {stop index: kerb}), kerb None for an ordinary stop."""
    plats, mine, theirs = {}, [], []
    for k, pl in enumerate(data.get('platforms') or []):
        at = place_platform(pl, R, RB)
        if at['path'] is None:
            continue
        rt, s0, s1 = R if at['path'] == 'route' else RB, at['s0'], at['s1']
        if at['side'] < 0:
            plats[k] = vienna(rt, survey, s0, s1)
            if rt is R:
                mine.append((s0, s1, k))
        for o in at.get('also') or []:   # (a platform both paths tie on is the route's own too)
            if o['path'] == 'route' and o['side'] < 0:
                mine.append((o['s0'], o['s1'], k))
        if at['ours']:
            theirs.append((*at['ours'], k))
    stops = {}
    for i, t in enumerate(targets):
        # (the route's own platforms first, then those the back path took that the route passes, as the game)
        osm = next((k for s0, s1, k in mine if s0 < t - 8 and s1 > t - 20), None)
        if osm is None:
            osm = next((k for s0, s1, k in theirs if s0 < t - 8 and s1 > t - 20), None)
        stops[i] = plats.get(osm) if osm is not None else vienna(R, survey, t - 31, t - 1)
    return plats, stops


def built_geojson(line, data, placed, targets, C, R, build):
    """data/lineN.built.geojson: what the build decided (docs/architecture.md §10.4), in S-JTSK like the game's export."""
    e0, n0 = data['frame']['origin']
    ll = lambda x, y: [round(e0 + x, 2), round(n0 + y, 2)]  # noqa: E731
    feats = []

    def feat(geom, **p):
        feats.append({'type': 'Feature', 'geometry': geom, 'properties': {'line': line, **p}})
    for st, t in zip(data['stops'], targets):
        x, y, _, _ = R.at(t)
        feat({'type': 'Point', 'coordinates': ll(x, y)}, id=f"tram_stop_point:{line}:{st['name']}", type='tram_stop_point',
             stop=st['name'], s=round(t, 1), rule='sign' if st.get('sign') is not None else 'gtfsAhead')
    for d in placed:
        sid = f"tram_signal:{line}:sig@{round(d['s0'])}"
        x, y, hx, hy = R.at(d['s'])
        props = {'id': sid, 'type': 'tram_signal', 's': round(d['s'], 1), 'stopAt': round(d['s'] - 3, 1), 'rule': d.get('rule')}
        if d.get('drop'):
            props['dropped'] = True
        feat({'type': 'Point', 'coordinates': ll(x, y)}, **props)
        if not d.get('drop'):
            qx, qy, qhx, qhy = R.at(d['s'] - 3)
            feat({'type': 'LineString', 'coordinates': [ll(qx + qhy * 1.6, qy - qhx * 1.6), ll(qx - qhy * 1.6, qy + qhx * 1.6)]},
                 id=f"tram_signal_stop:{line}:sig@{round(d['s0'])}", type='tram_signal_stop', signal=sid, s=round(d['s'] - 3, 1))
    for c in C:
        x, y, _, _ = R.at(c['start'])
        feat({'type': 'Point', 'coordinates': ll(x, y)}, id=f"conflict:{line}:@{round(c['start'])}", type='conflict',
             s=round(c['start'], 1), car=c['car'])
    return {'type': 'FeatureCollection', 'crs': {'type': 'name', 'properties': {'name': 'urn:ogc:def:crs:EPSG::5514'}},
            'properties': {'line': line, 'build': build, 'origin': [e0, n0]}, 'features': feats}


def head_facts(root=ROOT):
    """The maintainer's word on OSM's signals as tram heads (data/truth.json `tramSignals`, tools/signal_review.py):
    {OSM node: [((hx, hy) the way the tram runs there, None: every way; a head: bool; (x, y) its stop line placed or
    None)]}."""
    try:
        with open(Path(root) / 'data' / 'truth.json', encoding='utf-8') as f:
            facts = json.load(f).get('tramSignals', {}).get('facts', [])
    except OSError:
        return {}
    out = {}
    for f in facts:
        out.setdefault(int(f['node']), []).append((tuple(f['toward']) if f.get('toward') else None, bool(f['head']), tuple(f['at']) if f.get('at') else None))
    return out


def head_fact(facts, node, hx, hy):
    """The maintainer's word on OSM node `node` as a head for a tram running (hx, hy): True, False or None."""
    for t, head, _ in facts.get(node, ()):
        if t is None or t[0] * hx + t[1] * hy > 0.5:
            return head
    return None


def head_at(facts, node, hx, hy):
    """Where the maintainer placed the stop line of OSM node `node`'s head for a tram running (hx, hy): (x, y) or None."""
    for t, head, at in facts.get(node, ()):
        if t is None or t[0] * hx + t[1] * hy > 0.5:
            return at if head else None
    return None


def osm_tram_signals(line):
    """OSM's tram signals of the line ([(x, y)]; data/lineN.signals.json, tools/osm_signals.py), or None without them."""
    p = ROOT / 'data' / f'line{line}.signals.json'
    if not p.exists():
        return None
    return [(c['x'], c['y']) for c in json.loads(p.read_text(encoding='utf-8')).get('tram', [])]


SIGNAL_KEYS = ('s', 's0', 'cross', 'edge', 'farEdge', 'demand', 'drop', 'hang', 'head', 'rule')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--line', required=True)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    path = ROOT / 'data' / f'line{a.line}.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    # (the build's own signals, before any placement: rebuilt data has them as build_line wrote them)
    raw = data.get('signalsRaw') or [{'s': d['s0'], 'cross': d['cross']} if 's0' in d else {'s': d['s'], 'cross': d['cross']}
                                     for d in data.get('signals', [])]
    data['signals'] = raw
    placed, targets, moved, C, R, before = place(data, osm_tram_signals(a.line))
    data['signalsRaw'] = raw
    # (unrounded: the game's own rules keep full precision, and a 5 cm shift of signals and stop points reshuffled every
    # seeded drive like a new seed)
    data['signals'] = [{k: v for k, v in d.items() if k in SIGNAL_KEYS} for d in placed]
    # where each platform is drawn (#419: the game reads it, unrounded as the signals), then the stop types from the
    # survey (stage 2): `vienna` the kerb's offset or null, on the platforms judged and on the stops
    RB = Route(data['pathBack']) if len(data.get('pathBack') or []) > 1 else None
    for pl_ in data.get('platforms') or []:
        for k in PLATFORM_KEYS:
            pl_.pop(k, None)
        pl_.update({k: v for k, v in place_platform(pl_, R, RB).items() if v is not None or k == 'path'})
    dtm = ROOT / 'data' / f'line{a.line}.dtm.json'
    for pl_ in data.get('platforms') or []:
        pl_.pop('vienna', None)
    for st in data['stops']:
        st.pop('vienna', None)
    if there(dtm, ROOT):
        survey = Survey(json.loads(dtm.read_text(encoding='utf-8'))['areas'])
        plats, stops = stop_types(data, survey, stop_points(data['stops'], R.length), R, RB)
        for k, kerb in plats.items():
            data['platforms'][k]['vienna'] = kerb
        for i, kerb in stops.items():
            data['stops'][i]['vienna'] = kerb
        print(f"line {a.line}: Vienna-type stops {[data['stops'][i]['name'] for i, k in stops.items() if k is not None]}, "
              f"platforms {[(data['platforms'][k]['name'] + ' ' + (data['platforms'][k].get('code') or '')).strip() for k, kerb in plats.items() if kerb is not None]}")
    with replacing(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    gj = built_geojson(a.line, data, placed, targets, C, R, os.environ.get('BUILD_ID', 'build'))
    with replacing(ROOT / 'data' / f'line{a.line}.built.geojson', 'w', encoding='utf-8') as f:
        json.dump(gj, f, ensure_ascii=False, separators=(',', ':'))
    rules = {}
    for d in placed:
        rules[d.get('rule')] = rules.get(d.get('rule'), 0) + 1
    print(f"line {a.line}: {len(C)} conflicts, {len(placed)} signals {rules}, "
          f"{sum(1 for st, t in zip(data['stops'], targets) if st.get('sign') is None or abs(t - st['sign']) > 0.05)} stop points "
          f"off their sign (no sign, the route's end)")
    for d, i in before:
        print(f"signal hung before its stop's sign (#406): sig@{round(d['s0'])} at {d['s']:.1f}, "
              f"{targets[i] - d['s']:.1f} m before {data['stops'][i]['name']}'s point at {targets[i]:.1f}")
    print(f"signals placed: {', '.join(moved)}")


if __name__ == '__main__':
    main()
