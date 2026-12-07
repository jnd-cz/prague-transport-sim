# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a tram driving over the city's track graph reads of each edge and switch, from the build (#715, #32): the way
the trams run on an edge, its curves' radii, and each switch's legs from left to right.

    python -P -E tools/edge_drive.py        # writes data/city.drive.json

The free ride (src/cityDrive.js) summed these in the page at every start and every time its route was made: the
timetable's routes read whole (1 MB) for one edge's direction, a radius a metre of the route from four points of the
graph, a switch's sides from its legs' points.

- `dir`, an edge each: 1 where the timetable's routes take it from its first node on, -1 the other way, by their trips
  (data/city.routes.json); 0 where none takes it, or as many trips each way within BOTH (a single track worked both ways).
- `curve`: `arcs`, an edge each, its curves as pieces [from, to, radius] (m along the edge from its first node; whole
  metres of radius; maintainer, 2026-12-07: a curve is its edge, radius, start and end, not samples at intervals): a
  curve's body, BODY m or more whose radius, read a metre at a time, stays within ARC of its tightest, with the
  stretch its radius runs in and out over (`arcs`). A metre's radius is the turn
  between the edge's directions SPAN / 2 m before and after it, each a chord of CHORD m (src/route.js: the build's
  curvature of a line, over 16 m); straighter than STRAIGHT m is no curve. Within SPAN / 2 m of an end the span is what
  the edge has; what follows over the node is the route's to read.
- `speed`: `v`, an edge each, the stretches [from, to, km/h] of its curves that allow less than the general speed, each
  curve whole at its radius' speed, by the game's rule (src/route.js _designSpeed, with the facts of data/truth.json it names in `facts`: a radius under
  SMALL_RADIUS m at `small-radius-speed`, else what `curve-lateral-acceleration` allows, no lower than that). No cant's
  credit, no posted speed; a switch's and a crossing's speeds are the route's (src/speedRules.js).
- `switches`: `trunk` (an edge's end faced from: edge * 2 + end, 0 its first node, src/trackGraph.js endKey) and
  `legs`, the ends it leads into from left to right as a tram facing it sees them (by where each leg's line is LOOK m
  on, src/graphRoute.js ALT_LOOK).
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_graph  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'city.drive.json'
BOTH = 0.25       # of the trips: the lesser way's share from which an edge runs both ways
STEP = 1.0        # m between the radii read (a line's build: its curvature a metre, src/route.js _radius)
ARC = 1.5         # a curve's piece holds the radii up to this many times its tightest
BODY = 8          # m: a run of one radius this long is a curve's body
SHORT = 3         # m: a stretch of curve with no body, under this
WOBBLE = 500      # m: and wider than this, is none
SMALL_RADIUS = 25  # m: a curve under it has its own speed (src/speedSigns.js SMALL_RADIUS)
FACTS = {'accel': 'curve-lateral-acceleration', 'small': 'small-radius-speed', 'general': 'max-speed'}
SPAN = 16.0       # m the turn is read over
CHORD = 6.0       # m of each direction's chord
STRAIGHT = 2000   # m: a radius from here on is no curve
LOOK = 14.0       # m along a switch's leg for the side it leads to


class Line:
    """An edge's points with their metres along it."""
    def __init__(self, pts):
        self.p = pts
        self.s = [0.0]
        for i in range(1, len(pts)):
            self.s.append(self.s[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        self.length = self.s[-1]

    def at(self, m):
        m = max(0.0, min(self.length, m))
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.s[mid] <= m:
                lo = mid
            else:
                hi = mid
        a, b = self.p[lo], self.p[hi]
        t = (m - self.s[lo]) / ((self.s[hi] - self.s[lo]) or 1)
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    def along(self, end, d):
        """The point d m into the edge from its end (0: its first node, 1: its last)."""
        return self.at(self.length - d if end else d)

    def heading(self, m, chord=CHORD):
        """(hx, hy, where): the direction of the chord about m and its middle's metres (at an end the chord is the part
        the edge has, its middle further in)."""
        m0, m1 = max(0.0, m - chord / 2), min(self.length, m + chord / 2)
        a, b = self.at(m0), self.at(m1)
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        return ((b[0] - a[0]) / l, (b[1] - a[1]) / l, (m0 + m1) / 2) if l > 1e-6 else None

    def radius(self, m, span=SPAN):
        """The radius at m (m), 0 where straighter than STRAIGHT or the edge is too short to say."""
        a, b = max(0.0, m - span / 2), min(self.length, m + span / 2)
        if b - a < span / 4:
            return 0
        ha, hb = self.heading(a), self.heading(b)
        if not ha or not hb:
            return 0
        turn = abs(math.atan2(ha[0] * hb[1] - ha[1] * hb[0], ha[0] * hb[0] + ha[1] * hb[1]))
        r = (hb[2] - ha[2]) / turn if turn > 1e-6 else math.inf   # (between the two chords' middles)
        return 0 if r >= STRAIGHT else max(1, round(r))


def ends(m0, m1, length):
    """The stretch of the metres m0..m1 read: half a step either side, within the edge."""
    return [round(max(0.0, m0 * STEP - STEP / 2), 1), round(min(length, m1 * STEP + STEP / 2), 1)]


def arcs(r, length):
    """[[from, to, radius]] of an edge's radii a metre each (0: straight): its curves, each with one radius.
    A stretch of curve is cut into runs whose radii stay within ARC of their tightest; a run of BODY m or more is a
    curve's body, and the shorter runs beside it, the radius running in and out (a transition, the reading's noise),
    are that curve's with the body's radius: the nearest body's. A stretch with no body is one curve of its longest
    run's radius; one under SHORT m and wider than WOBBLE m is none (a kink of the drawing)."""
    out, i = [], 0
    while i < len(r):
        if not r[i]:
            i += 1
            continue
        end = i
        while end + 1 < len(r) and r[end + 1]:
            end += 1
        runs, k = [], i
        while k <= end:
            j, lo, hi = k, r[k], r[k]
            while j + 1 <= end and max(hi, r[j + 1]) <= ARC * min(lo, r[j + 1]):
                j += 1
                lo, hi = min(lo, r[j]), max(hi, r[j])
            runs.append((k, j, sorted(r[k:j + 1])[(j - k) // 2]))   # (its radius: the run's median, not its ends')
            k = j + 1
        bodies = [x for x in runs if x[1] - x[0] + 1 >= BODY]
        if not bodies:
            radius = max(runs, key=lambda x: (x[1] - x[0], -x[2]))[2]
            if end - i + 1 >= SHORT or radius <= WOBBLE:
                out.append([*ends(i, end, length), radius])
        else:
            # (each metre to the body nearest to it; a body's own metres are its own)
            first = i
            for n, body in enumerate(bodies):
                last = end if n == len(bodies) - 1 else (body[1] + bodies[n + 1][0]) // 2
                out.append([*ends(first, last, length), body[2]])
                first = last + 1
        i = end + 1
    return out


def curve_speed(radius, facts):
    """km/h a curve of this radius allows (src/route.js _designSpeed without cant or a posted speed)."""
    if not radius:
        return facts['general']
    if radius < SMALL_RADIUS:
        return min(facts['general'], facts['small'])
    return min(facts['general'], max(facts['small'], math.floor(math.sqrt(facts['accel'] * radius) * 3.6)))


def speeds(curves, facts):
    """[[from, to, km/h]]: the curves that allow less than the general speed, each whole at its radius' speed (its
    run in and out with it, as a sign stands for the curve); two that touch at one speed are one stretch."""
    out = []
    for a, b, radius in curves:
        v = curve_speed(radius, facts)
        if v >= facts['general']:
            continue
        if out and out[-1][2] == v and abs(out[-1][1] - a) < 1e-6:
            out[-1][1] = b
        else:
            out.append([a, b, v])
    return out


def speed_facts(truth):
    by = {f['id']: f.get('value') for f in truth['operation']['facts']}
    out = {k: by.get(i) for k, i in FACTS.items()}
    missing = [FACTS[k] for k, v in out.items() if not isinstance(v, (int, float))]
    if missing:
        raise SystemExit(f"data/truth.json operation: no value for the facts {missing}")
    return out


def directions(n, routes, both=BOTH):
    """An edge each: 1, -1 or 0 by the routes' trips over it."""
    w = [[0, 0] for _ in range(n)]
    for r in routes:
        for e in r.get('edges') or ():
            w[e[0]][0 if e[1] > 0 else 1] += r.get('trips') or 1
    out = []
    for f, b in w:
        if not f + b or min(f, b) >= both * (f + b):
            out.append(0)
        else:
            out.append(1 if f > b else -1)
    return out


def switches(graph, lines):
    """([trunk], [legs left to right]) of every edge end that passes to two or more others."""
    P, passes = graph['passes'], {}
    for i in range(0, len(P), 4):
        x, y = P[i] * 2 + P[i + 1], P[i + 2] * 2 + P[i + 3]
        passes.setdefault(x, []).append(y)
        if y != x:
            passes.setdefault(y, []).append(x)
    trunks, legs = [], []
    for k in sorted(passes):
        ys = passes[k]
        if len(ys) < 2:
            continue
        L = lines[k >> 1]
        here, back = L.along(k & 1, 0.0), L.along(k & 1, 3.0)
        d = (here[0] - back[0], here[1] - back[1])

        def side(y, here=here, d=d):
            t = lines[y >> 1].along(y & 1, LOOK)
            return d[0] * (t[1] - here[1]) - d[1] * (t[0] - here[0])
        trunks.append(k)
        legs.append(sorted(ys, key=lambda y, side=side: (-side(y), y)))
    return trunks, legs


def build(root=ROOT):
    graph = json.loads((root / 'data' / 'city.graph.json').read_text(encoding='utf-8'))
    routes = json.loads((root / 'data' / 'city.routes.json').read_text(encoding='utf-8'))
    if routes.get('graph') != graph.get('build'):
        raise SystemExit(f"data/city.routes.json is of graph {routes.get('graph')}, the graph is {graph.get('build')}: python -P -E tools/rebuild.py")
    n = len(graph['edges']['a'])
    lines = [Line(track_graph.edge_points(graph, e)) for e in range(n)]
    r = [[L.radius(i * STEP) for i in range(int(L.length // STEP) + 1)] for L in lines]
    facts = speed_facts(json.loads((root / 'data' / 'truth.json').read_text(encoding='utf-8')))
    trunks, legs = switches(graph, lines)
    import sources
    d = directions(n, routes['routes'])
    prov = sources.stamp('edge_drive.py', {'dir': sources.single('tracks', 'dtm-di', sum(1 for v in d if v), 'edges with a way'),
                                           'curve': sources.single('tracks', 'dtm-di', n, 'edges')})
    curves = [arcs(x, L.length) for x, L in zip(r, lines)]
    return {'format': 1, 'graph': graph['build'], 'dir': d,
            'curve': {'span': SPAN, 'within': ARC, 'arcs': curves},
            'speed': {'facts': {**facts, 'ids': FACTS, 'smallRadius': SMALL_RADIUS}, 'v': [speeds(c, facts) for c in curves]},
            'switches': {'trunk': trunks, 'legs': legs}, 'provenance': prov, 'attribution': sources.attribution(prov)}


def main():
    from atomic import replacing
    out = build()
    with replacing(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    d, A, V = out['dir'], [a for e in out['curve']['arcs'] for a in e], [v for e in out['speed']['v'] for v in e]
    print(f"the edges' driving facts: {sum(1 for v in d if v > 0)} edges run from their first node on, {sum(1 for v in d if v < 0)} the other way, "
          f"{sum(1 for v in d if not v)} without a way; {len(A)} curves over {sum(a[1] - a[0] for a in A) / 1000:.1f} km "
          f"(under {SMALL_RADIUS} m: {sum(1 for a in A if a[2] < SMALL_RADIUS)}, the tightest {min((a[2] for a in A), default=0)} m), "
          f"{len(V)} stretches of a curve's speed over {sum(v[1] - v[0] for v in V) / 1000:.1f} km; {len(out['switches']['trunk'])} switches "
          f"({sum(1 for g in out['switches']['legs'] if len(g) > 2)} with three legs or more); wrote {OUT.name} ({OUT.stat().st_size / 1e6:.2f} MB)")


if __name__ == '__main__':
    main()
