# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a tram driving over the city's track graph reads of each edge and switch, from the build (#715, #32): the way
the trams run on an edge, its curves' radii, and each switch's legs from left to right.

    python -P -E tools/edge_drive.py        # writes data/city.drive.json

The free ride (src/cityDrive.js) summed these in the page at every start and every time its route was made: the
timetable's routes read whole (1 MB) for one edge's direction, a radius a metre of the route from four points of the
graph, a switch's sides from its legs' points.

- `dir`, an edge each: 1 where the timetable's routes take it from its first node on, -1 the other way, by their trips
  (data/city.routes.json); 0 where none takes it, or as many trips each way within BOTH (a single track worked both ways).
- `curve`: `r`, an edge each, its radius every `step` m (1 m, as a line's curvature) from its first node, in whole metres, 0 for straighter than
  STRAIGHT m: the turn between the edge's directions SPAN / 2 m before and after the point, each a chord of CHORD m
  (src/route.js: the build's curvature of a line, over 16 m). Within SPAN / 2 m of an end the span is what the edge has;
  what follows over the node is the route's to read.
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
STEP = 1.0        # m between an edge's radii (a line's build: its curvature a metre, src/route.js _radius)
SPAN = 16.0       # m the turn is read over
CHORD = 6.0       # m of each direction's chord
STRAIGHT = 3000   # m: a radius from here on is no curve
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
    trunks, legs = switches(graph, lines)
    import sources
    d = directions(n, routes['routes'])
    prov = sources.stamp('edge_drive.py', {'dir': sources.single('tracks', 'dtm-di', sum(1 for v in d if v), 'edges with a way'),
                                           'curve': sources.single('tracks', 'dtm-di', n, 'edges')})
    return {'format': 1, 'graph': graph['build'], 'dir': d, 'curve': {'step': STEP, 'span': SPAN, 'r': r},
            'switches': {'trunk': trunks, 'legs': legs}, 'provenance': prov, 'attribution': sources.attribution(prov)}


def main():
    from atomic import replacing
    out = build()
    with replacing(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    d, R = out['dir'], [v for e in out['curve']['r'] for v in e]
    curved = [v for v in R if v]
    print(f"the edges' driving facts: {sum(1 for v in d if v > 0)} edges run from their first node on, {sum(1 for v in d if v < 0)} the other way, "
          f"{sum(1 for v in d if not v)} without a way; {len(R)} radii, {len(curved)} in a curve (under 25 m: {sum(1 for v in curved if v < 25)}, "
          f"the tightest {min(curved) if curved else 0} m); {len(out['switches']['trunk'])} switches "
          f"({sum(1 for g in out['switches']['legs'] if len(g) > 2)} with three legs or more); wrote {OUT.name} ({OUT.stat().st_size / 1e6:.2f} MB)")


if __name__ == '__main__':
    main()
