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

    def __init__(self, line, walls=()):
        self.route = Route(line['path'], line.get('pathExt'))
        cv = line['curvature']
        self.curv, self.unit = cv['path'], cv['unit']
        n = math.ceil(self.route.length / 5) + 1
        self.radii = [_f32(self._radius(i * 5)) for i in range(n)]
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
        self.bridges = line.get('spans') or []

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

    def supports(self):
        """[(s, side, (wall, lat, x, y))]: the anchors each span hangs from, in the page's order."""
        out = []
        for s in self.stations():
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
