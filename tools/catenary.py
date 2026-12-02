# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the overhead line's supports stand, by the game's rule, in the build (#14): its poles and wall rosettes as the
feature layer's records (tools/features.py), which src/catenary.js draws.

    python -P -E tools/catenary.py 17          # the line's supports: counts, and the first few

The rule (it was src/catenary.js's, run at each page load; docs/knowledge.md, "Catenary poles"): a span every 12, 18,
25 or 32 m by the curve's radius; on each side the anchor is the first place beyond the tracks and the carriageway (a
pole 0.45 m past it), a facade there or just behind the sidewalk (a wall rosette), a retaining wall's foot, or a bridge's
parapet at 8.4 m. A far anchor across a wide street with a close one on the other side gives way to a bracket arm from
the close pole; a single anchor over 9 m out carries nothing. The arithmetic is the page's, in the same order
(tools/route.py Route), so that a support stands where the page stood it.

Each record: `kind` `catenary_pole` or `wall_rosette`, `x`, `y`, `mount` (`ground`, `wall`), `source` `rule:placement`,
and the span it carries: `span` (its route position, m), `side` (+1 left of the line's direction, -1 right) and `lat`
(m off the route). Its `id` is the kind and its place to 0.1 m in S-JTSK: the rule has no source identity. A support
that carries further spans (two spans anchored at one place, as line 9's route over the city graph has at three) is one
record, the others in `also` [[span, side, lat], ...].

The city's (#973, `city_records`): the same rule along every track of the graph, not a line's route. The edges are
joined into runs through the nodes (`runs`: on into the edge that turns least, no more than TURN degrees), the longest
edges first, and each run is a route of its own. A station beside one that a run before it carries (within BESIDE m
across its heading and ALONG m along it: the other track of a pair, the first metres of a turnout's leg) hangs from
that one's supports and gets none. A record names its `edge` and the `span` along it (m from the edge's start), its
`side` by the edge's direction, and `also` holds [[edge, span, side, lat], ...]. No wall rosettes on retaining walls:
the city has no walls yet.
"""
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -I leaves it out)
from geo import ORIGIN, ROOT  # noqa: E402
from route import Route  # noqa: E402

BRIDGE_LAT = 8.4  # m: on a bridge the pole stands on the parapet
TURN = 30.0  # degrees: a run of the city's edges goes on through a node into the edge that turns least, no more than this
BESIDE, ALONG = 6.5, 16.0  # m across and along a station's heading: one a run before it carries there carries this one too
TRACK_CLEAR = 2.3  # m from a track centre line: not a place for a pole
FACADE_REACH = 5.5  # m past the kerb a facade carries the span on a rosette (at most 16 m off the route)


def _round(v):
    """JavaScript's Math.round (halves up), not Python's (halves to even)."""
    return math.floor(v + 0.5)


def _f32(v):
    return struct.unpack('f', struct.pack('f', v))[0]


def densify(line, max_len=4.0):
    """src/worldMesh.js densify: a point at least every max_len m."""
    out = [tuple(line[0][:2])]
    for a, b in zip(line, line[1:]):
        n = math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / max_len)
        for k in range(1, n + 1):
            out.append((a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n))
    return out


class Segments:
    """src/worldMesh.js SegmentIndex: segments in cells, the distance to the nearest one's edge within the cells around."""

    def __init__(self, cell=10):
        self.cell, self.map = cell, {}

    def add(self, a, b, w=0.0):
        c, hw = self.cell, w / 2
        seg = (a[0], a[1], b[0], b[1], hw)
        for i in range(math.floor((min(a[0], b[0]) - hw) / c), math.floor((max(a[0], b[0]) + hw) / c) + 1):
            for j in range(math.floor((min(a[1], b[1]) - hw) / c), math.floor((max(a[1], b[1]) + hw) / c) + 1):
                self.map.setdefault((i, j), []).append(seg)

    def add_line(self, line, w=0.0):
        for a, b in zip(line, line[1:]):
            self.add(a, b, w)

    def dist(self, x, y):
        c = self.cell
        ci, cj = math.floor(x / c), math.floor(y / c)
        best = math.inf
        for i in (ci - 1, ci, ci + 1):
            for j in (cj - 1, cj, cj + 1):
                for ax, ay, bx, by, hw in self.map.get((i, j), ()):
                    dx, dy = bx - ax, by - ay
                    l2 = dx * dx + dy * dy or 1e-9
                    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
                    best = min(best, math.hypot(ax + dx * t - x, ay + dy * t - y) - hw)
        return best


def _in_ring(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi, xj, yj = ring[i][0], ring[i][1], ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < ((xj - xi) * (y - yi)) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


class Footprints:
    """src/worldMesh.js FootprintIndex: whether a point lies inside one of the rings."""

    def __init__(self, rings, cell=25):
        self.cell, self.map = cell, {}
        for ring in rings:
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
            e = (ring, min(xs), min(ys), max(xs), max(ys))
            for i in range(math.floor(e[1] / cell), math.floor(e[3] / cell) + 1):
                for j in range(math.floor(e[2] / cell), math.floor(e[4] / cell) + 1):
                    self.map.setdefault((i, j), []).append(e)

    def inside(self, x, y):
        for ring, x0, y0, x1, y1 in self.map.get((math.floor(x / self.cell), math.floor(y / self.cell)), ()):
            if x0 <= x <= x1 and y0 <= y <= y1 and _in_ring(x, y, ring):
                return True
        return False


def widen_tram_streets(roads, tracks):
    """src/streets.js widenTramStreets: the width of each road the tracks run down, as the page widens it (a copy)."""
    idx = Segments(10)
    for t in tracks:
        idx.add_line(t['p'])
    out = []
    for r in roads:
        w = r['w']
        if not r.get('f') and r['w'] >= 5 and len(r['p']) >= 2:
            pts = densify(r['p'], 5)
            n = near = both = 0
            for i, (x, y) in enumerate(pts):
                n += 1
                if idx.dist(x, y) < 2.6:
                    near += 1
                a, c = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
                hx, hy = c[0] - a[0], c[1] - a[1]
                hl = math.hypot(hx, hy) or 1
                ox, oy = (-hy / hl) * 1.6, (hx / hl) * 1.6
                if idx.dist(x + ox, y + oy) < 0.8 and idx.dist(x - ox, y - oy) < 0.8:
                    both += 1
            if near / n >= 0.6:
                w += 3.2 * (2 if both / n > 0.3 else 1)
        out.append(w)
    return out


class Rule:
    """The supports' rule over a line's data: data/lineN.json (path, pathExt, tracks, roads, buildings, spans,
    curvature) and data/lineN.geo.json's walls."""

    def __init__(self, line, walls=(), place=None):
        self.route = Route(line['path'], line.get('pathExt'))
        cv = line['curvature']
        self.curv, self.unit = cv['path'], cv['unit']
        n = math.ceil(self.route.length / 5) + 1
        self.radii = [_f32(self._radius(i * 5)) for i in range(n)]
        self.bridges = line.get('spans') or []
        if place is not None:  # (a run of the city's: the tracks, streets, houses and walls are the city's, read once)
            self.tracks, self.roads, self.houses, self.walls = place.tracks, place.roads, place.houses, place.walls
            return
        self.tracks = Segments(10)
        for t in line['tracks']:
            self.tracks.add_line(t.get('smooth') or densify(t['p'], 1.5))
        self.roads = Segments(12)
        for r, w in zip(line['roads'], widen_tram_streets(line['roads'], line['tracks'])):
            if not r.get('f') and not r.get('b'):
                self.roads.add_line(r['p'], w - 0.6)
        self.houses = Footprints([b['p'] for b in line.get('buildings', [])])
        self.walls = Segments(10)
        for w in walls:
            self.walls.add_line(w['p'], 0.8)

    def _radius(self, s):
        k = self.curv[max(0, min(len(self.curv) - 1, _round(s)))]
        return 1 / (k * self.unit) if k else 1e6

    def radius_at(self, s):
        return self.radii[max(0, min(len(self.radii) - 1, _round(s / 5)))]

    def on_bridge(self, s):
        return any(s > a - 4 and s < b + 4 for a, b in self.bridges)

    def offset(self, s, lateral):
        """src/route.js offset: the point lateral m to the left (+) of the route at s."""
        x, y, _, _ = self.route.at(s)
        hx, hy = self.route.heading(s, 3)
        return x - hy * lateral, y + hx * lateral

    def track_dist(self, x, y):
        return self.tracks.dist(x, y)

    def anchor(self, s, side):
        """(wall, lat, x, y) on one side (+1 left, -1 right) of route position s, or None."""
        def at(lat, wall=False):
            x, y = self.offset(s, side * lat)
            return wall, lat, x, y
        if self.on_bridge(s):
            return at(BRIDGE_LAT)
        lat = 2.4
        while lat <= 22:
            x, y = self.offset(s, side * lat)
            if self.houses.inside(x, y):
                return (True, lat - 0.1, x, y) if lat <= 16 else None  # (the rosette's point is where the facade was met)
            if self.walls.dist(x, y) < 0:
                return at(lat - 0.5) if self.track_dist(x, y) > 2.2 else None
            if not (self.track_dist(x, y) < TRACK_CLEAR or self.roads.dist(x, y) < 0):
                k, top = lat + 0.8, min(lat + FACADE_REACH, 16)
                while k <= top:
                    wx, wy = self.offset(s, side * k)
                    if self.houses.inside(wx, wy):
                        return True, k - 0.1, wx, wy
                    k += 0.4
                return at(lat + 0.45)
            lat += 0.4
        return None

    def stations(self):
        s, out = 8, []
        while s <= self.route.length:
            R = self.radius_at(s)
            out.append(s)
            s += 12 if R < 50 else 18 if R < 100 else 25 if R < 200 else 32
        return out

    def tracks_lat(self, s):
        out, lat = [0.0], -6.0
        while lat <= 6:
            if abs(lat) >= 2:
                x, y = self.offset(s, lat)
                if self.track_dist(x, y) < 0.15 and not any(abs(v - lat) < 1.5 for v in out):
                    out.append(lat)
            lat += 0.25
        return out

    def supports(self, keep=None):
        """[(s, side, (wall, lat, x, y))]: the anchors each span hangs from, in the page's order; only the stations
        keep(s) passes, where given."""
        out = []
        for s in self.stations():
            if keep and not keep(s):
                continue
            L, R = self.anchor(s, 1), self.anchor(s, -1)
            if not L and not R:
                continue
            if L and R:
                tl = self.tracks_lat(s)
                fl, fr = L[1] - max(tl), R[1] - (-min(tl))
                if fl > 9 and fr < 5 and not R[0]:
                    L = None
                elif fr > 9 and fl < 5 and not L[0]:
                    R = None
            if not (L and R) and (L or R)[1] > 9:
                continue  # (too far for a bracket arm)
            for side, a in ((1, L), (-1, R)):
                if a:
                    out.append((s, side, a))
        return out


def records(line, walls=()):
    """The supports as the feature layer's records."""
    out, at = [], {}
    for s, side, (wall, lat, x, y) in Rule(line, walls).supports():
        kind = 'wall_rosette' if wall else 'catenary_pole'
        e, n = round(x + ORIGIN[0], 1), round(y + ORIGIN[1], 1)
        fid = f'{kind}:rule:{e},{n}'
        if fid in at:   # (one support at one place: it carries this span too)
            at[fid].setdefault('also', []).append([round(s, 2), side, round(lat, 3)])
            continue
        at[fid] = {'id': fid, 'kind': kind, 'x': round(x, 3), 'y': round(y, 3), 'mount': 'wall' if wall else 'ground',
                   'source': 'rule:placement', 'span': round(s, 2), 'side': side, 'lat': round(lat, 3)}
        out.append(at[fid])
    return out


def _leaving(pts, reach=3.0):
    """The unit direction of a point list leaving its first point: the chord to the point `reach` m along it."""
    left = reach
    for a, b in zip(pts, pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if d >= left:
            q = (a[0] + (b[0] - a[0]) * left / d, a[1] + (b[1] - a[1]) * left / d)
            break
        left -= d
    else:
        q = pts[-1]
    dx, dy = q[0] - pts[0][0], q[1] - pts[0][1]
    ln = math.hypot(dx, dy) or 1.0
    return dx / ln, dy / ln


def runs(a, b, pts, turn=TURN):
    """The graph's edges as runs: [[(edge, reversed), ...]], every edge in one, from the longest edge not yet in a
    run. At a node the edges go on in pairs, the pair that turns least first, none turning more than `turn` degrees: a
    turnout's stem goes on into its straighter leg, and the other leg starts or ends a run of its own. a, b: the edges'
    nodes; pts: their points from a to b."""
    at = {}
    for e in range(len(a)):
        for n in {a[e], b[e]}:
            at.setdefault(n, []).append(e)
    length = [sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(ps, ps[1:])) for ps in pts]
    limit = math.cos(math.radians(turn))
    used, out, on = set(), [], {}

    def away(e, node):
        return _leaving(pts[e] if a[e] == node else pts[e][::-1])

    for node, es in sorted(at.items()):
        pairs = []
        for i, e in enumerate(es):
            for n in es[i + 1:]:
                if a[e] != b[e] and a[n] != b[n]:
                    (hx, hy), (nx, ny) = away(e, node), away(n, node)
                    c = -(hx * nx + hy * ny)
                    if c >= limit:
                        pairs.append((-c, e, n))
        for _, e, n in sorted(pairs):
            if (e, node) not in on and (n, node) not in on:
                on[e, node], on[n, node] = n, e
    for e0 in sorted(range(len(a)), key=lambda e: (-length[e], e)):
        if e0 in used:
            continue
        used.add(e0)
        run = [(e0, False)]
        if a[e0] != b[e0]:
            for fwd in (True, False):
                e, node = e0, b[e0] if fwd else a[e0]
                while True:
                    n = on.get((e, node))
                    if n is None or n in used:  # (the track ends or turns off here, or the run has come round)
                        break
                    used.add(n)
                    leaves = a[n] == node  # (the edge's own direction leaves this node)
                    if fwd:
                        run.append((n, not leaves))
                    else:
                        run.insert(0, (n, leaves))
                    e, node = n, b[n] if leaves else a[n]
        out.append(run)
    return out


def city_records(graph, curvature, roads, buildings=(), spans=(), walls=()):
    """The supports round every track of the city's graph, as the feature layer's records (the module's text).
    graph: data/city.graph.json; curvature: data/city.curvature.json; roads: the city's (tools/city_osm.py), buildings
    [{p: ring}], spans: the bridges per edge, [[from, to]] m along it (data/city.structures.json's `bridges`)."""
    import track_graph
    a, b = graph['edges']['a'], graph['edges']['b']
    pts = [[(x, y) for x, y, *_ in track_graph.edge_points(graph, e)] for e in range(len(a))]
    curv, unit, step = curvature['curvature'], 1.0 / curvature['K'], curvature['step']
    place = Rule({'path': pts[0], 'curvature': {'path': [0], 'unit': unit}, 'tracks': [{'p': p} for p in pts],
                  'roads': roads, 'buildings': buildings}, walls)
    carried, cell = {}, 2 * ALONG
    out, at = [], {}
    made = sorted(runs(a, b, pts), key=lambda r: (-sum(graph['edges']['length'][e] for e, _ in r), r[0][0]))
    for ri, run in enumerate(made):
        path, cv, bridges, starts = [], [], [], []
        for e, rev in run:
            ps = pts[e][::-1] if rev else pts[e]
            ln = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(ps, ps[1:]))
            s0 = starts[-1][0] + starts[-1][1] if starts else 0.0
            starts.append((s0, ln, e, rev))
            path += ps[1:] if path else ps
            k = [curv[e][min(len(curv[e]) - 1, _round(i * 1.0 / step))] for i in range(math.ceil(ln))] if curv[e] else [0] * math.ceil(ln)
            cv += k[::-1] if rev else k
            for u, v in (spans[e] if spans else ()):
                bridges.append((s0 + ln - v, s0 + ln - u) if rev else (s0 + u, s0 + v))
        rule = Rule({'path': path, 'curvature': {'path': cv or [0], 'unit': unit}, 'spans': bridges}, place=place)

        def free(s, rule=rule, ri=ri):
            x, y, _, _ = rule.route.at(s)
            hx, hy = rule.route.heading(s, 3)
            ci, cj = math.floor(x / cell), math.floor(y / cell)
            for i in (ci - 1, ci, ci + 1):
                for j in (cj - 1, cj, cj + 1):
                    for qx, qy, qr in carried.get((i, j), ()):
                        dx, dy = qx - x, qy - y
                        if qr != ri and abs(dx * hx + dy * hy) <= ALONG and abs(dy * hx - dx * hy) <= BESIDE:
                            return False
            return True

        for s, side, (wall, lat, x, y) in rule.supports(free):
            cx, cy, _, _ = rule.route.at(s)
            key = (math.floor(cx / cell), math.floor(cy / cell))
            if (cx, cy, ri) not in carried.get(key, ()):
                carried.setdefault(key, []).append((cx, cy, ri))
            s0, ln, e, rev = next(t for t in reversed(starts) if t[0] <= s)
            pos, sd = (s0 + ln - s, -side) if rev else (s - s0, side)
            kind = 'wall_rosette' if wall else 'catenary_pole'
            fid = f'{kind}:rule:{round(x + ORIGIN[0], 1)},{round(y + ORIGIN[1], 1)}'
            if fid in at:   # (one support at one place: it carries this span too)
                at[fid].setdefault('also', []).append([e, round(pos, 2), sd, round(lat, 3)])
                continue
            at[fid] = {'id': fid, 'kind': kind, 'x': round(x, 3), 'y': round(y, 3), 'mount': 'wall' if wall else 'ground',
                       'source': 'rule:placement', 'edge': e, 'span': round(pos, 2), 'side': sd, 'lat': round(lat, 3)}
            out.append(at[fid])
    return out


def main(argv=None):
    line_id = (argv or sys.argv[1:] or ['17'])[0]
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    line = json.load(open(os.path.join(ROOT, 'data', f'line{line_id}.json'), encoding='utf-8'))
    gp = os.path.join(ROOT, 'data', f'line{line_id}.geo.json')
    walls = json.load(open(gp, encoding='utf-8')).get('walls', []) if os.path.exists(gp) else []
    recs = records(line, walls)
    print(f"line {line_id}: {sum(o['kind'] == 'catenary_pole' for o in recs)} poles, {sum(o['kind'] == 'wall_rosette' for o in recs)} rosettes "
          f"over {len({o['span'] for o in recs})} spans")
    for o in recs[:4]:
        print(o)


if __name__ == '__main__':
    main()
