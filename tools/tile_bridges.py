# SPDX-License-Identifier: AGPL-3.0-or-later
"""A bridge model cut for the city's tiles, in the build (#1059, #13, #71): the trams' space taken out of it along
every track, its underside lifted to the clearance, its top brought under the drawn ground where it lies in it.

The page does this at every start along one line's route (src/buildings.js buildLod2: the envelope, the lift, the
tops under the bed, the street and the deck), so a model over another line's track, or far from the route, stays as
Mosty 3D drew it. Here the same rules run once over every track of the city (tools/tile_objects.py calls `Cutter` for
each model, `k` 1), against what the tiles draw: the edges with their top of rail, the wire's height over them
(tools/edge_wire.py, data/city.wire.json) and the tiles' own ground (data/tiles/TILE.ground.bin).

**In turn, for a model's triangles:**
1. **Split**, to COARSE m where a track is within MODEL_NEAR m or the ground lies in the model, then to SPLIT m
   where a track's space or the ground reaches the piece, so that the cuts and the tops follow them (a coarse block's
   top spans a track with triangles whose corners lie outside its space). A piece none of the rules below changes is
   written as it was, unsplit: the city's 183 models are 33 k triangles, and split wherever a track is near they were
   2.6 M.
2. **The underside lifted** where the model leaves less over a track than the clearance (the wire rule's lifted
   points, `lifted` of data/city.wire.json): a corner from LIFT_FROM m over the rails to the height asked for comes up
   to it, or to SLAB_LEFT m under the model's own top there. Where a clearance was measured the model comes up by the
   place's shift as a whole near the tracks, bent to its far ends (`shifted`).
3. **The trams' space clipped out** along the model's own faces: over each track the car body's box (the half width a
   T3 sweeps there and MODEL_SIDE m, from just over the rails to BODY_TOP m) and the collector's (COLLECTOR m a side,
   from there to COLLECTOR_OVER m over the wire); what a straight cut leaves inside goes by its middle.
3a. **Not over a track its structure does not cross** (data/truth.json `measuredClearances`, a place's `notOver`: the
   tracks by their DI records): within the place's reach a piece whose middle lies over one of them, within the trams'
   half width and MODEL_SIDE m of its axis, at any height over its rails less NOT_UNDER m, goes. No source says where a
   structure crosses a track: of the city's 875 model triangles over a track with neither the survey's deck, OSM's
   bridge outline nor an OSM way on a bridge crossing it, all but Královka's 153 lie under real structures (Zahradní
   Město's station, Holešovice's viaduct, Bubenská's bridge, a footbridge at Jižní spojka), so it is a fact per place.
4. **The vehicles' space over a deck's carriageway**: a triangle whose middle stands up to ROAD_CLEAR m over the
   ground's road, parking or cycle surface where the survey has that as a deck (an area of level 1 or more) goes.
5. **The top under the drawn ground**: a corner from MODEL_UNDER m under a street's, a deck's or a track bed's
   surface to REACH m over it comes down to MODEL_UNDER m under it; a triangle all of whose corners did lies under the
   surface and goes (the model's top over a deck: the survey's surface is the deck's, the model's underside stays).
   The page has three rules for this (the bed in the trams' sweep, the survey's street within 40 m of the route, the
   survey's deck); on the tiles the three are one surface, the ground's own, with the decks fitted to it (#1106). The
   tiles' ground holds one level a place, the highest: under a deck there is none.
6. **The exposed rim below the parapet**: PavingEdges projects a low corner just outside a surveyed
   sidewalk or strip of edge paving onto that outline too, including corners on the uncut pieces.
"""
import math

import numpy as np

import wire

MODEL_UNDER = 0.05      # m: a model's top lies this far under the ground's surface
REACH = 1.5             # m over the surface: a corner up to here comes down (src/buildings.js MODEL_REACH, STREET_REACH)
MODEL_NEAR = 40.0       # m from a track: the model's triangles are split this near
MODEL_SIDE = 0.1        # m: the trams' space is this much wider a side than the car sweeps
NOT_UNDER = 0.5         # m under the rails: a piece over a track its structure does not cross goes from here up (3a)
BODY_TOP = wire.WIRE_FROM
COLLECTOR_OVER = 0.1    # m over the wire the collector's box ends
LIFT_FROM = 3.0         # m over the rails: a lower corner is an abutment or a pier's foot, not an underside
# m from a measured place's lifted points: the whole shift (the model over the tracks, a landing between them);
# farther it fades to none at LIFT_REACH, so that a model's far end stays on the ground it met (Královka's footbridge:
# the south end's top on the survey's sidewalk within 0.15 m, the landing's feet on the island 0.25-0.5 m in the ground
# before the 0.5 m shift; lifted whole it stood 0.35-0.5 m over the sidewalk; #1145)
LIFT_WHOLE = 6.0
ROAD_CLEAR = 4.5        # m: the vehicles' space over a deck's carriageway
ROAD_FROM = 0.14        # m over the carriageway it starts (the surface itself stays under the top's rule)
DECK_ROADS = ("road", "parking", "cycle")
STREETS = {"road", "sidewalk", "island", "median", "tram", "parking", "cycle", "platform", "paved", "rail"}
SPLIT = 1.5             # m: a split triangle's longest side
COARSE = 6.0            # m: the first split's, before a piece is asked what reaches it
SWING = (7 ** 2 - (6.4 / 2) ** 2) / 2    # (src/tram.js tramClearance: a 14 m car's ends on bogies 6.4 m apart)
TRACK_NEAR = 5.5        # m: a triangle whose middle is this near a track is held against its boxes
BED_SIDE = 3.0          # m from a track's axis: a model's top in the trams' sweep lies under the bed (src/buildings.js sweep)
BOX_NEAR = 3.5          # m: a point farther from every track is in no box


def half_width(radius):
    """The half width the trams' space takes at a curve of `radius` m (src/buildings.js envelope: the T3's sweep less
    its margin, and MODEL_SIDE)."""
    return 1.25 + SWING / max(15.0, radius) + MODEL_SIDE


class Tracks:
    """The city's tracks for the cut: per edge its points with the top of rail, the wire's height and the trams' half
    width there, and the segments on a 10 m grid."""

    def __init__(self, edges):
        """`edges`: [(e, points [(x, y)], top of rail at them, the wire's height over it at them)]."""
        self.E, self.cells = {}, {}
        for e, pts, z, wh in edges:
            p = np.asarray(pts, float)
            L = np.hypot(*np.diff(p, axis=0).T)
            m = np.r_[0.0, np.cumsum(L)]
            at = lambda s, p=p, m=m: np.column_stack([np.interp(s, m, p[:, 0]), np.interp(s, m, p[:, 1])])  # noqa: E731
            a, c = at(np.maximum(0.0, m - 5.0)), at(np.minimum(m[-1], m + 5.0))
            ab, bc, ca = np.hypot(*(p - a).T), np.hypot(*(c - p).T), np.hypot(*(a - c).T)
            area = np.abs((p[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1])) / 2
            with np.errstate(divide="ignore", invalid="ignore"):
                R = np.where(area > 1e-9, ab * bc * ca / (4 * area), np.inf)
            self.E[e] = {"p": p.tolist(), "z": [float(v) for v in z], "wire": [float(v) for v in wh],
                         "hw": [half_width(float(r)) for r in R]}
            P = self.E[e]["p"]
            for i in range(len(P) - 1):
                (ax, ay), (bx, by) = P[i], P[i + 1]
                for ci in range(wire.cell(min(ax, bx), 10), wire.cell(max(ax, bx), 10) + 1):
                    for cj in range(wire.cell(min(ay, by), 10), wire.cell(max(ay, by), 10) + 1):
                        self.cells.setdefault((ci, cj), []).append((e, i))

    def lines(self):
        import shapely
        return [shapely.LineString(v["p"]) for v in self.E.values()]

    def _on(self, e, i, x, y):
        P = self.E[e]["p"]
        (ax, ay), (bx, by) = P[i], P[i + 1]
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
        return (ax + dx * t - x) ** 2 + (ay + dy * t - y) ** 2, t

    def near(self, x, y, r):
        """The edges within r m of a point, each at its nearest segment: {e: (d, i, t)}."""
        out = {}
        for ci in range(wire.cell(x - r, 10), wire.cell(x + r, 10) + 1):
            for cj in range(wire.cell(y - r, 10), wire.cell(y + r, 10) + 1):
                for e, i in self.cells.get((ci, cj), ()):
                    d2, t = self._on(e, i, x, y)
                    if d2 <= r * r and (e not in out or d2 < out[e][0]):
                        out[e] = (d2, i, t)
        return {e: (math.sqrt(d2), i, t) for e, (d2, i, t) in out.items()}

    def boxes(self, e, x, y, z, hint):
        """A point against edge e's two boxes: how far it lies inside each face (left, right, floor, ceiling of the
        body's, then the collector's), m. `hint`: the segment the triangle's middle is nearest; the point's own is
        looked for round it."""
        E = self.E[e]
        best = None
        for i in range(max(0, hint - 8), min(len(E["p"]) - 1, hint + 9)):
            d2, t = self._on(e, i, x, y)
            if best is None or d2 < best[0]:
                best = (d2, i, t)
        _, i, t = best
        (ax, ay), (bx, by) = E["p"][i], E["p"][i + 1]
        n = math.hypot(bx - ax, by - ay) or 1e-9
        hx, hy = (bx - ax) / n, (by - ay) / n
        qx, qy = ax + (bx - ax) * t, ay + (by - ay) * t
        lat = hx * (y - qy) - hy * (x - qx)
        at = lambda k: E[k][i] + (E[k][i + 1] - E[k][i]) * t  # noqa: E731
        h, hw, wh = z - at("z"), at("hw"), at("wire")
        return [lat + hw, hw - lat, h - 0.02, BODY_TOP - h, lat + wire.COLLECTOR, wire.COLLECTOR - lat, h - BODY_TOP, wh + COLLECTOR_OVER - h]

    def bed(self, x, y, r):
        """The top of rail and the bed top (the rail less its `lift` where the edge has one) of the nearest track within
        r m of a point in plan: (zr, zb), or None."""
        near = self.near(x, y, r) if r > 0 else None
        if not near:
            return None
        e, (_, i, t) = min(near.items(), key=lambda kv: kv[1][0])
        E = self.E[e]
        zr = E["z"][i] + (E["z"][i + 1] - E["z"][i]) * t
        L = E.get("lift")
        return zr, zr - (L[i] + (L[i + 1] - L[i]) * t if L else 0.0)

    def inside(self, x, y, z):
        """Whether a point lies in the trams' space of any track."""
        for e, (_, i, _) in self.near(x, y, BOX_NEAR).items():
            f = self.boxes(e, x, y, z, i)
            if all(v > 0 for v in f[:4]) or all(v > 0 for v in f[4:]):
                return True
        return False


def split(tris, limit=SPLIT):
    """Triangles halved along their longest side down to `limit` m (ten times at most, as the page)."""
    out, stack = [], [(a, b, c, 0) for a, b, c in tris]
    while stack:
        a, b, c, depth = stack.pop()
        lab, lbc, lca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
        m = max(lab, lbc, lca)
        if m <= limit or depth > 10:
            out.append((a, b, c))
            continue
        mid = lambda p, q: ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2)  # noqa: E731
        if m == lab:
            d = mid(a, b)
            stack += [(d, b, c, depth + 1), (a, d, c, depth + 1)]
        elif m == lbc:
            d = mid(b, c)
            stack += [(a, d, c, depth + 1), (a, b, d, depth + 1)]
        else:
            d = mid(c, a)
            stack += [(d, b, c, depth + 1), (a, b, d, depth + 1)]
    return out


def clip_poly(poly, k, sign):
    """The part of a polygon where sign * its k-th term >= 0 (the terms go along the cut linearly)."""
    res = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        fa, fb = sign * a[k], sign * b[k]
        if fa >= 0:
            res.append(a)
        if (fa >= 0) != (fb >= 0):
            u = fa / (fa - fb)
            res.append([v + (w - v) * u for v, w in zip(a, b)])
    return res


def clip(tri, tracks):
    """A triangle with the trams' space of the tracks near it clipped out: [triangles], and whether it was cut."""
    cx, cy = (tri[0][0] + tri[1][0] + tri[2][0]) / 3, (tri[0][1] + tri[1][1] + tri[2][1]) / 3
    near = tracks.near(cx, cy, TRACK_NEAR)
    if not near:
        return [tri], False
    F = [[], [], []]
    for e, (_, i, _) in near.items():
        for k, p in enumerate(tri):
            F[k] += tracks.boxes(e, p[0], p[1], p[2], i)
    nb = len(F[0]) // 4
    # (a box the triangle lies wholly outside one face of leaves it as it is)
    if not any(not any(all(f[b * 4 + k] <= 0 for f in F) for k in range(4)) for b in range(nb)):
        return [tri], False
    pieces = [[list(p) + F[k] for k, p in enumerate(tri)]]
    for b in range(nb):
        nxt = []
        for rest in pieces:
            if any(all(v[3 + b * 4 + k] <= 0 for v in rest) for k in range(4)):
                nxt.append(rest)
                continue
            for k in range(3 + b * 4, 7 + b * 4):
                if len(rest) < 3:
                    break
                outside = clip_poly(rest, k, -1)
                if len(outside) >= 3:
                    nxt.append(outside)
                rest = clip_poly(rest, k, 1)
        pieces = nxt
    out = []
    for poly in pieces:
        for i in range(2, len(poly)):
            out.append((tuple(poly[0][:3]), tuple(poly[i - 1][:3]), tuple(poly[i][:3])))
    return out, True


class Lifts:
    """The wire rule's lifted points (data/city.wire.json `lifted`: [x, y, the rail, the height asked for, the height
    it came to, the whole model's shift where a clearance was measured] in `unit`), one a square metre: the nearest within
    LIFT_REACH m, as src/wire.js liftAt. A point is (x, y, rail, asked, shift) in m."""

    def __init__(self, lifted, unit=0.001):
        self.cells = {}
        self.pts = [(p[0], p[1], p[2] * unit, p[3] * unit, (p[5] if len(p) > 5 else 0) * unit) for p in lifted or []]
        for p in self.pts:
            self.cells.setdefault((wire.cell(p[0], wire.LIFT_CELL), wire.cell(p[1], wire.LIFT_CELL)), []).append(p)
        self.box = ((min(p[0] for p in self.pts) - wire.LIFT_REACH, min(p[1] for p in self.pts) - wire.LIFT_REACH,
                     max(p[0] for p in self.pts) + wire.LIFT_REACH, max(p[1] for p in self.pts) + wire.LIFT_REACH) if self.pts else None)

    def at(self, x, y):
        return self.near(x, y)[0]

    def near(self, x, y):
        """The nearest point within LIFT_REACH m and how far it is: (point, d), (None, None) with none."""
        best, bd = None, wire.LIFT_REACH
        R, C = wire.LIFT_REACH, wire.LIFT_CELL
        for ix in range(wire.cell(x - R, C), wire.cell(x + R, C) + 1):
            for iy in range(wire.cell(y - R, C), wire.cell(y + R, C) + 1):
                for p in self.cells.get((ix, iy), ()):
                    d = math.hypot(p[0] - x, p[1] - y)
                    if d <= bd:
                        bd, best = d, p
        return best, (bd if best else None)


def shifted(d):
    """The share of a measured place's shift a model's corner d m from its nearest lifted point takes: whole within
    LIFT_WHOLE m, none from LIFT_REACH m, straight between."""
    return max(0.0, min(1.0, (wire.LIFT_REACH - d) / (wire.LIFT_REACH - LIFT_WHOLE)))


def lift_undersides(tris, lifts):
    """The model's corners between LIFT_FROM m over the rails and the height asked for, near a lifted place, brought
    up to it or to SLAB_LEFT m under the model's own top there; near a place a clearance was measured, every corner up
    by the shift (its underside, its top and its feet: tools/wire.py Ceilings.lift) as far as `shifted` says, the model
    bent between its part over the tracks and its far ends, which stay where they met the ground: (triangles, how many
    corners moved)."""
    if not lifts.pts:
        return tris, 0
    L = [[lifts.near(p[0], p[1]) for p in t] for t in tris]
    L = [[(q, d) if q and (q[4] > 0 or (p[2] >= q[2] + LIFT_FROM and p[2] < q[3])) else (None, None) for p, (q, d) in zip(t, ls)]
         for t, ls in zip(tris, L)]
    if not any(q for ls in L for q, _ in ls):
        return tris, 0
    tops = wire.Ceilings()    # (the model's own points near the lifted places, every 0.3 m)
    for a, b, c in tris:
        if not any(lifts.at(p[0], p[1]) for p in (a, b, c)):
            continue
        n = max(1, math.ceil(max(math.dist(a, b), math.dist(a, c)) / 0.3))
        for i in range(n + 1):
            for j in range(n + 1 - i):
                bu, bv = i / n, j / n
                bw = 1 - bu - bv
                tops.add(bw * a[0] + bu * b[0] + bv * c[0], bw * a[1] + bu * b[1] + bv * c[1], bw * a[2] + bu * b[2] + bv * c[2])
    out, moved = [], 0
    for t, ls in zip(tris, L):
        new = []
        for p, (q, d) in zip(t, ls):
            if q and q[4] > 0:
                if shifted(d) > 0:
                    p = (p[0], p[1], p[2] + q[4] * shifted(d))
                    moved += 1
            elif q:
                top = tops.highest(p[0], p[1], wire.TOP_NEAR)
                z = min(q[3], (top if top is not None else p[2]) - wire.SLAB_LEFT)
                if z > p[2]:
                    p = (p[0], p[1], z)
                    moved += 1
            new.append(p)
        out.append(tuple(new))
    return out, moved


def under_ground(T, levels, on_deck=None):
    """(n, 3, 3) triangles against the ground: (the triangles with the corners that lie in the ground brought under it,
    which are in the vehicles' space over a deck's carriageway, which had a corner moved, which had all three).
    `levels(xs, ys)`: every ground triangle under each point, as (the point's index, its height, its kind, its survey
    class), arrays; `on_deck(xy)`: whether each point lies in a deck's carriageway of the survey."""
    n = len(T)
    drop, some, whole = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    if not n:
        return T, drop, some, whole
    T = T.copy()
    if on_deck is not None:
        mid = T.mean(axis=1)
        deck = on_deck(mid[:, :2])
        if deck.any():
            pt, z, kind, cls = levels(mid[:, 0], mid[:, 1])
            over = mid[pt, 2] - z
            hit = (kind == "survey") & np.isin(cls, DECK_ROADS) & (over > ROAD_FROM) & (over < ROAD_CLEAR) & deck[pt]
            drop[pt[hit]] = True
    P = T.reshape(-1, 3)
    pt, z, kind, cls = levels(P[:, 0], P[:, 1])
    if len(pt):
        street = (kind == "bed") | ((kind == "survey") & np.isin(cls, list(STREETS)))
        cand = street & (P[pt, 2] > z - MODEL_UNDER) & (P[pt, 2] < z + REACH)
        top = np.full(len(P), -np.inf)
        np.maximum.at(top, pt[cand], z[cand])           # (the highest surface the corner lies in)
        m = np.isfinite(top)
        P[m, 2] = top[m] - MODEL_UNDER
        m = m.reshape(-1, 3)
        some, whole = m.any(axis=1), m.all(axis=1)
    return T, drop, some, whole


class PavingEdges:
    """Mosty 3D often stops a few decimetres outside ZPS, where under_ground has no hit.
    Sink those low rim corners too. Keep the faces to the water and every higher part
    (notably a through arch). Project onto the fitted ring, equally for repeated corners."""
    REACH = 0.45    # m beyond pavement (0.30 m at the north Hlávkův approach)
    ABOVE = 0.75    # m: up to 0.49 over the paving of Čechův most, 0.63 at a Legií pavilion

    def __init__(self, decks):
        import shapely
        rings = [ring for j, cls in enumerate(decks.cls) if cls in ("sidewalk", "paved") for ring in decks.rings[j]]
        self.tree = None
        if rings:
            self.a = np.concatenate(rings)
            self.d = np.concatenate([np.roll(ring, -1, axis=0) for ring in rings]) - self.a
            self.tree = shapely.STRtree(shapely.linestrings(np.stack([self.a, self.a + self.d], axis=1)[:, :, :2]))

    def sink(self, points):
        """Lower the corners in place. Also handles edges of the triangles kept unsplit."""
        import shapely
        if self.tree is None or not len(points):
            return 0
        i, j = self.tree.query(shapely.points(points[:, :2]), predicate="dwithin", distance=self.REACH)
        if not len(i):
            return 0
        a, d = self.a[j], self.d[j]
        v = points[i, :2] - a[:, :2]
        t = np.clip(np.sum(v * d[:, :2], axis=1) / np.maximum(1e-12, np.sum(d[:, :2] ** 2, axis=1)), 0, 1)
        z = a[:, 2] + t * d[:, 2]
        dz = points[i, 2] - z
        hit = (dz > -MODEL_UNDER) & (dz < self.ABOVE)
        np.minimum.at(points[:, 2], i[hit], z[hit] - MODEL_UNDER)
        return len(np.unique(i[hit]))


class Cutter:
    """`cut(P)`: a bridge model's corners (n, 3), three a triangle, as the tiles draw it. `counts` sums what was done."""

    def __init__(self, tracks, lifts, levels, on_deck=None, not_over=(), paving=None):
        """`not_over`: [(x, y, reach, {edge, ...})], the tracks a place's structure does not cross (3a)."""
        import shapely
        self.tracks, self.lifts, self.levels, self.on_deck, self.not_over = tracks, lifts, levels, on_deck, list(not_over)
        self.paving = paving
        self.tree = shapely.STRtree(tracks.lines())
        self.counts = {"models": 0, "triangles in": 0, "pieces asked": 0, "pieces changed": 0, "underside corners lifted": 0, "clipped": 0,
                       "in the trams' space": 0, "over a track not crossed": 0, "corners under the bed": 0, "over a deck's carriageway": 0, "corners under the ground": 0, "wholly under the ground": 0,
                       "corners under the paving edge": 0, "triangles out": 0}

    def _not_over(self, x, y, z):
        """Whether a point lies over a track a place's structure does not cross, within the trams' half width there and
        MODEL_SIDE m, over its rails less NOT_UNDER m (3a)."""
        for px, py, reach, edges in self.not_over:
            if math.hypot(x - px, y - py) > reach:
                continue
            for e, (d, i, t) in self.tracks.near(x, y, 3.0).items():
                if e not in edges:
                    continue
                E = self.tracks.E[e]
                k = min(i + 1, len(E["z"]) - 1)
                hw = E["hw"][i] + (E["hw"][k] - E["hw"][i]) * t
                zr = E["z"][i] + (E["z"][k] - E["z"][i]) * t
                if d <= hw + MODEL_SIDE and z > zr - NOT_UNDER:
                    return True
        return False

    def _within(self, geoms, r):
        hit = np.zeros(len(geoms), bool)
        hit[np.unique(self.tree.query(geoms, predicate="dwithin", distance=r)[0])] = True
        return hit

    def _reached(self, T, track, band):
        """Which triangles a track comes within `track` m of in plan, or have the ground's street surface within `band`
        m under a corner, a side's middle or their own."""
        import shapely
        if not len(T):
            return np.zeros(0, bool)
        near = self._within(shapely.polygons(T[:, :, :2]), track) | self._within(shapely.linestrings(np.concatenate([T[:, :, :2], T[:, :1, :2]], axis=1)), track)
        probe = np.concatenate([T, (T + np.roll(T, 1, axis=1)) / 2, T.mean(axis=1, keepdims=True)], axis=1).reshape(-1, 3)
        pt, z, kind, cls = self.levels(probe[:, 0], probe[:, 1])
        if len(pt):
            street = (kind == "bed") | ((kind == "survey") & np.isin(cls, list(STREETS)))
            touch = np.zeros(len(probe), bool)
            touch[pt[street & (probe[pt, 2] > z - MODEL_UNDER) & (probe[pt, 2] < z + band)]] = True
            near |= touch.reshape(-1, 7).any(axis=1)
        return near

    def cut(self, P):
        C = self.counts
        T = np.asarray(P, float).reshape(-1, 3, 3)
        C["models"] += 1
        C["triangles in"] += len(T)
        # 1. the pieces a track or the ground may reach: first coarsely, then each piece asked again
        first = self._reached(T, MODEL_NEAR, ROAD_CLEAR)
        out = [T[~first]]
        coarse = np.asarray(split([tuple(map(tuple, t)) for t in T[first].tolist()], COARSE), float).reshape(-1, 3, 3)
        asked = self._reached(coarse, TRACK_NEAR, ROAD_CLEAR)
        if self.lifts.box is not None and len(coarse):
            x0, y0, x1, y1 = self.lifts.box
            asked |= ((coarse[:, :, 0].max(axis=1) >= x0) & (coarse[:, :, 0].min(axis=1) <= x1) & (coarse[:, :, 1].max(axis=1) >= y0)
                      & (coarse[:, :, 1].min(axis=1) <= y1) & np.array([any(self.lifts.at(x, y) for x, y, _ in t) for t in coarse.tolist()], bool))
        out.append(coarse[~asked])
        parents = [tuple(map(tuple, t)) for t in coarse[asked].tolist()]
        C["pieces asked"] += len(parents)
        kids, pid = [], []
        for i, par in enumerate(parents):
            ks = split([par])
            kids += ks
            pid += [i] * len(ks)
        changed = np.zeros(len(parents), bool)
        # 2. the underside lifted to the clearance
        if self.lifts.pts and kids:
            new, moved = lift_undersides(kids, self.lifts)
            C["underside corners lifted"] += moved
            for j, (a, b) in enumerate(zip(kids, new)):
                if a != b:
                    changed[pid[j]] = True
            kids = new
        # 3. the trams' space clipped out, and what the straight cuts left inside it
        if kids:
            import shapely
            by = self._within(shapely.points(np.asarray(kids, float).mean(axis=1)[:, :2]), TRACK_NEAR + SPLIT)
            kept, kpid = [], []
            for j, t in enumerate(kids):
                if not by[j]:
                    kept.append(t)
                    kpid.append(pid[j])
                    continue
                parts, was = clip(t, self.tracks)
                if was:
                    C["clipped"] += 1
                    changed[pid[j]] = True
                for q in parts:
                    if self.tracks.inside((q[0][0] + q[1][0] + q[2][0]) / 3, (q[0][1] + q[1][1] + q[2][1]) / 3, (q[0][2] + q[1][2] + q[2][2]) / 3):
                        C["in the trams' space"] += 1
                        changed[pid[j]] = True
                    else:
                        kept.append(q)
                        kpid.append(pid[j])
            kids, pid = kept, kpid
        # 3a. not over a track the place's structure does not cross (a fact: data/truth.json `notOver`)
        if kids and self.not_over:
            kept, kpid = [], []
            for j, t in enumerate(kids):
                if self._not_over(*np.asarray(t, float).mean(axis=0)):
                    C["over a track not crossed"] += 1
                    changed[pid[j]] = True
                else:
                    kept.append(t)
                    kpid.append(pid[j])
            kids, pid = kept, kpid
        # 3b. under the trams' space the model lies under the bed (the page's rule, src/buildings.js `under`): on a
        # bridge the tiles' ground is the ground under it, the bed the tracks' own, and the model's top stood 0.06-0.09 m
        # over the bed on line 37's bridge, s 3042-3466, where the line's page took it 1.15 m down (#1145)
        if kids:
            moved = 0
            new = []
            for j, t in enumerate(kids):
                q = []
                for x, y, z in t:
                    b = self.tracks.bed(x, y, BED_SIDE)
                    if b is not None and b[1] - MODEL_UNDER < z < b[0] + REACH:
                        z = b[1] - MODEL_UNDER
                        moved += 1
                        changed[pid[j]] = True
                    q.append((x, y, z))
                new.append(tuple(q))
            kids = new
            C["corners under the bed"] += moved
        # 4, 5. the vehicles' space over a deck's carriageway; the top under the drawn ground
        if kids:
            K, drop, some, whole = under_ground(np.asarray(kids, float).reshape(-1, 3, 3), self.levels, self.on_deck)
            pid = np.asarray(pid)
            C["over a deck's carriageway"] += int(drop.sum())
            C["corners under the ground"] += int(some.sum())
            C["wholly under the ground"] += int((whole & ~drop).sum())
            changed[pid[drop | some]] = True
            # (a piece no rule changed is written as it was; of the others, what is left of them)
            out.append(np.asarray([parents[i] for i in np.flatnonzero(~changed)], float).reshape(-1, 3, 3))
            out.append(K[changed[pid] & ~drop & ~whole])
        C["pieces changed"] += int(changed.sum())
        out = np.concatenate(out)
        if self.paving is not None:
            C["corners under the paving edge"] += self.paving.sink(out.reshape(-1, 3))
        # (a piece the cuts or the ground left with no area is none)
        a, b, c = out[:, 0], out[:, 1], out[:, 2]
        out = out[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-6]
        C["triangles out"] += len(out)
        return out.reshape(-1, 3)
