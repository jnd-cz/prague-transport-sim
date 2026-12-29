# SPDX-License-Identifier: AGPL-3.0-or-later
"""The openings a track or a street has through a building, cut into its model in the build (#199, #984).

IPR's LOD2 models are closed: a roof with its walls dropped to the street, without the arch a tram or a street passes
through. Until #199 a model with a corner within 2.5 m of a track lost everything under 6.3 m over its whole footprint,
so that 38 of the city's 59 such buildings floated beside a track that never enters them (data 2026-12-28).
Now a building keeps its ground floor, and only the space something passes through is taken out of it
(tools/tile_objects.py calls `Openings.cut` for each building):

- **A track through it** (THROUGH m or more of its axis inside the footprint): the trams' space along it, the half width a
  T3 sweeps there (tools/tile_bridges.py half_width) and SIDE m, from the ground to OVER_WIRE m over the wire
  (data/city.wire.json).
- **A track beside it** whose trams would reach into the model: their space alone, a shallow recess. The model's wall is
  the roof's edge dropped to the street there, the real one stands farther back (#984).
- **A street through it**: OSM's ways of STREETS tagged `tunnel=building_passage`, ROAD_WIDE m wide, as high as their
  `maxheight` and ROAD_OVER m, else ROAD_HIGH. A building opened for a track or a street has its walkers' passages too
  (WALKS, WALK_WIDE by WALK_HIGH m); one with a yard's or a walkers' passage alone stays closed, as it was.

**The lining.** The cut leaves a shell one sees into, so each opening gets its side walls and its ceiling where the model
stands over it. A passage's are pieces of their own, drawn as plain concrete (a building's walls have windows); a
recess's belong to the building. In a hall (HALL m of track or more inside: the depots) each track has its door, and
the lining goes round the tracks together, not between them.

A space ends FLOOR m under the lowest rail or ground in it, so a building over or under a track's level is not touched,
and openings of different heights in one building meet without walls between them.
"""
import math

import numpy as np
import shapely

THROUGH = 1.0      # m of a way inside the footprint (INSET m in from its edge): it passes through the building
INSET = 0.3
SIDE = 0.25        # m a side: a passage's walls stand this far outside the trams' space (tile_bridges.half_width)
OVER_WIRE = 0.3    # m over the wire a passage's ceiling lies
FLOOR = 0.5        # m under the lowest rail (ground) of an opening it starts
REACH = 4.0        # m from a track a model can be reached by the trams' space at all
HALL = 100.0       # m of track inside: a hall, its lining round its tracks together
HALL_GAP = 4.0     # m: gaps up to this between a hall's tracks are inside it
STREETS = ("primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "pedestrian")
WALKS = ("footway", "path", "cycleway")
ROAD_WIDE, ROAD_HIGH, ROAD_OVER = 3.5, 4.0, 0.2
WALK_WIDE, WALK_HIGH = 2.0, 2.6
UPRIGHT = 0.02     # a face whose normal rises less is a wall: cut along its run, not in plan
TINY = 1e-3        # m2: a piece smaller than this is none
SMOOTH = 0.03      # m: an opening's outline is this near the trams' space
STEP = 2.0         # m: a lining's side is asked for the roof over it this often


def passage_ways(ways, xy):
    """[(the way's line, 'road' | 'walk', its opening's width, its height, OSM's id)] of OSM's `ways` (tools/osm_local.py)
    that pass through a building."""
    out = []
    for w in ways:
        t = w.get("tags", {})
        kind = "road" if t.get("highway") in STREETS else "walk" if t.get("highway") in WALKS else None
        if kind is None or t.get("tunnel") != "building_passage" or t.get("area") == "yes" or len(w.get("geometry") or []) < 2:
            continue
        x, y = xy([g["lat"] for g in w["geometry"]], [g["lon"] for g in w["geometry"]])
        high = WALK_HIGH
        if kind == "road":
            try:
                high = float(t.get("maxheight", "")) + ROAD_OVER
            except ValueError:
                high = ROAD_HIGH
        out.append((shapely.LineString(np.column_stack([x, y])), kind, ROAD_WIDE if kind == "road" else WALK_WIDE, high, w.get("id")))
    return out


def polygons(g):
    """The polygons of any geometry, slivers left out."""
    return [p for p in shapely.get_parts(shapely.get_parts(g)) if p.geom_type == "Polygon" and p.area > TINY]


def footprint(P):
    """A model's plan: its faces from above, joined."""
    F = shapely.polygons(P[:, :2].reshape(-1, 3, 2))
    F = F[shapely.area(F) > 1e-4]
    return shapely.union_all(shapely.buffer(F, 0.01, quad_segs=1)) if len(F) else shapely.Polygon()


def triangles(poly, back, normal):
    """A plane piece's triangles: `poly` in the face's own two coordinates, `back` from them to x, y, z, wound as
    `normal` says."""
    out = []
    for g in polygons(poly):
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
            q = back(shapely.get_coordinates(t)[:3])
            out.append(q if np.cross(q[1] - q[0], q[2] - q[0]) @ normal > 0 else q[::-1])
    return out


def on_plane(tri, n):
    """From x, y to the points of a face's plane."""
    d = n @ tri[0]
    return lambda q: np.column_stack([q, (d - q @ n[:2]) / n[2]])


def between(tri, z0, z1):
    """A triangle's part between two heights, as a polygon's corners (n, 3)."""
    P = [tuple(p) for p in tri]
    for sign, z in ((1, z0), (-1, z1)):
        out = []
        for a, b in zip(P, P[1:] + P[:1]):
            fa, fb = sign * (a[2] - z), sign * (b[2] - z)
            if fa >= 0:
                out.append(a)
            if (fa >= 0) != (fb >= 0):
                u = fa / (fa - fb)
                out.append(tuple(v + (w - v) * u for v, w in zip(a, b)))
        P = out
        if len(P) < 3:
            return np.zeros((0, 3))
    return np.array(P)


def take_out(T, region, z0, z1):
    """Triangles (n, 3, 3) without what of them lies over `region` between z0 and z1: (triangles, how many were cut)."""
    x0, y0, x1, y1 = region.bounds
    lo, hi = T.min(axis=1), T.max(axis=1)
    ask = (lo[:, 0] < x1) & (hi[:, 0] > x0) & (lo[:, 1] < y1) & (hi[:, 1] > y0) & (lo[:, 2] < z1) & (hi[:, 2] > z0)
    out, cuts = [T[~ask]], 0
    for tri in T[ask]:
        n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        size = np.linalg.norm(n)
        if size < 1e-9:
            continue
        n = n / size
        if abs(n[2]) >= UPRIGHT:
            part = between(tri, z0, z1)
            gone = shapely.Polygon(part[:, :2]).buffer(0).intersection(region) if len(part) else shapely.Polygon()
            face, back = shapely.Polygon(tri[:, :2]), on_plane(tri, n)
        else:
            # (a wall: along its run in plan, and its height)
            t = np.array([-n[1], n[0]]) / math.hypot(n[0], n[1])
            o = tri[0, :2]
            s = (tri[:, :2] - o) @ t
            run = shapely.LineString([o + t * s.min(), o + t * s.max()])
            gone = []
            for g in shapely.get_parts(run.intersection(region)):
                if g.geom_type == "LineString" and g.length > TINY:
                    v = (shapely.get_coordinates(g) - o) @ t
                    gone.append(shapely.box(v.min(), z0, v.max(), z1))
            gone = shapely.union_all(gone) if gone else shapely.Polygon()
            face = shapely.Polygon(np.column_stack([s, tri[:, 2]]))
            back = lambda q, o=o, t=t: np.column_stack([o + q[:, :1] * t, q[:, 1]])  # noqa: E731
        if not face.is_valid or gone.is_empty or face.intersection(gone).area < TINY:
            out.append(tri[None])
            continue
        cuts += 1
        left = triangles(face.difference(gone), back, n)
        if left:
            out.append(np.array(left))
    return np.concatenate(out), cuts


class Roof:
    """The height of a model's highest face over a point; -inf outside it."""

    def __init__(self, T):
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        size = np.linalg.norm(n, axis=1)
        flat = np.abs(n[:, 2]) > UPRIGHT * np.maximum(size, 1e-9)
        self.T, self.n = T[flat], n[flat]
        self.tree = shapely.STRtree(shapely.polygons(self.T[:, :, :2]))

    def at(self, xy):
        z = np.full(len(xy), -np.inf)
        p, f = self.tree.query(shapely.points(xy), predicate="intersects")
        n, a = self.n[f], self.T[f, 0]
        np.maximum.at(z, p, a[:, 2] - ((xy[p] - a[:, :2]) * n[:, :2]).sum(axis=1) / n[:, 2])
        return z

    def over(self, z):
        """The plan of the faces over height z."""
        parts = [between(t, z, np.inf) for t in self.T if t[:, 2].max() > z]
        return shapely.union_all([shapely.Polygon(p[:, :2]).buffer(0.01, quad_segs=1) for p in parts if len(p)])


def lining(region, z0, z1, plan, roof):
    """An opening's side walls and ceiling inside a model: the edge of `region` within its `plan`, up to z1 or the roof
    where that is lower, and the region's part under the model at z1. The faces look into the opening."""
    out = []
    inner = plan.buffer(-0.03)
    for ring in polygons(region):
        for r in (ring.exterior, *ring.interiors):
            for g in shapely.get_parts(shapely.segmentize(r, STEP).intersection(inner)):
                q = shapely.get_coordinates(g)
                if g.geom_type != "LineString" or g.length < 0.02:
                    continue
                mid = (q[1:] + q[:-1]) / 2
                top = np.minimum(roof.at(mid), z1)
                for a, b, m, z in zip(q[:-1], q[1:], mid, top):
                    size = math.dist(a, b)
                    if size < TINY or z <= z0:
                        continue
                    n = np.array([-(b - a)[1], (b - a)[0], 0.0]) / size
                    if not region.contains(shapely.Point(m + n[:2] * 0.02)):
                        n = -n
                    wall = np.array([[*a, z0], [*b, z0], [*b, z], [*a, z]])
                    for t in (wall[[0, 1, 2]], wall[[0, 2, 3]]):
                        out.append(t if np.cross(t[1] - t[0], t[2] - t[0]) @ n > 0 else t[::-1])
    under = region.intersection(roof.over(z1)).intersection(plan.buffer(-0.01))   # (footprint() is that much wider)
    out += triangles(under, lambda q: np.column_stack([q, np.full(len(q), z1)]), np.array([0.0, 0.0, -1.0]))
    return np.array(out).reshape(-1, 3, 3)


class Openings:
    """`cut(P)`: a building's corners (n, 3), three a triangle, with its openings: (its corners, the linings' corners,
    what was cut or None). `tracks`: tile_bridges.Tracks of the city; `ways`: passage_ways(); `ground(xs, ys)`: the
    tiles' ground. `log` holds every building cut (the build prints them: a heuristic says what it decided)."""

    def __init__(self, tracks, ways=(), ground=None):
        self.tracks, self.ways, self.ground = tracks, list(ways), ground
        self.edges = list(tracks.E)
        self.tree = shapely.STRtree(tracks.lines())
        self.way_tree = shapely.STRtree([w[0] for w in self.ways])
        self.log = []

    def _strip(self, e, near, side):
        """Edge e's trams' space in plan and `side` m, over its segments that reach `near`; its rails and its wire there:
        (region, [rail heights], [the wire's heights])."""
        E = self.tracks.E[e]
        p = np.asarray(E["p"])
        seg = shapely.linestrings(np.stack([p[:-1], p[1:]], axis=1))
        i = np.flatnonzero(shapely.intersects(seg, near))
        if not len(i):
            return None
        hw = np.maximum(np.asarray(E["hw"])[i], np.asarray(E["hw"])[i + 1]) + side
        ends = np.unique(np.concatenate([i, i + 1]))
        z = np.asarray(E["z"])[ends]
        if side:     # (a passage's walls run straight: the widest of the car's sweep inside, all along)
            region = shapely.line_merge(shapely.union_all(seg[i])).buffer(float(hw.max()), cap_style="square", quad_segs=4)
        else:
            region = shapely.union_all(shapely.buffer(seg[i], hw, quad_segs=4))
        return region.simplify(SMOOTH), z, z + np.asarray(E["wire"])[ends]

    def spaces(self, P):
        """What passes through a model or reaches into it: ([(kind, region, z0, z1, the lining's region)], m of track
        inside)."""
        box = shapely.box(*P[:, :2].min(axis=0), *P[:, :2].max(axis=0))
        near = self.tree.query(box, predicate="dwithin", distance=REACH)
        ways = self.way_tree.query(box, predicate="intersects") if self.ways else []
        if not len(near) and not len(ways):
            return [], 0.0, None
        plan = footprint(P)
        core, reach = plan.buffer(-INSET), plan.buffer(REACH)
        out, inside, through, beside, zs, wires = [], 0.0, [], [], [], []
        for k in sorted(near.tolist()):
            e = self.edges[k]
            line = shapely.LineString(self.tracks.E[e]["p"])
            m = line.intersection(core).length
            got = self._strip(e, plan.buffer(1.0) if m >= THROUGH else reach, SIDE if m >= THROUGH else 0.0)
            if got is None:
                continue
            region, z, wire = got
            if m >= THROUGH:
                inside += m
                through.append(region)
                zs += z.tolist()
                wires += wire.tolist()
            elif region.intersection(plan).area > TINY:
                beside.append((region, z, wire))
        if through:
            # (a track that only grazes a model others run through: its trams' space is part of their opening)
            for region, z, wire in beside:
                through.append(region)
                zs += z.tolist()
                wires += wire.tolist()
            region = shapely.union_all(through).simplify(SMOOTH)
            lined = region.buffer(HALL_GAP / 2, join_style="mitre").buffer(-HALL_GAP / 2, join_style="mitre") if inside >= HALL else region
            out.append(("track", region, min(zs) - FLOOR, max(wires) + OVER_WIRE, lined))
        else:
            out += [("beside", region, float(z.min()) - FLOOR, float(wire.max()) + OVER_WIRE, region) for region, z, wire in beside]
        for want in ("road", "walk"):
            if want == "walk" and not any(o[0] in ("track", "road") for o in out) or inside >= HALL:
                continue
            for k in sorted(int(k) for k in ways):
                line, kind, wide, high, _ = self.ways[k]
                if kind != want or line.intersection(core).length < THROUGH:
                    continue
                q = shapely.get_coordinates(shapely.segmentize(line.intersection(plan.buffer(1.0)), 2.0))
                z = self.ground(q[:, 0], q[:, 1])
                z = z[np.isfinite(z)]
                if len(z):
                    region = line.buffer(wide / 2, cap_style="square", quad_segs=4)
                    out.append((kind, region, float(z.min()) - FLOOR, float(np.median(z)) + high, region))
        return out, inside, plan

    def cut(self, P):
        spaces, inside, plan = self.spaces(P)
        if not spaces:
            return P, np.zeros((0, 3)), None
        T = P.reshape(-1, 3, 3)
        roof = Roof(T)
        own, cuts, kinds, plain = T, 0, [], []
        did = []
        for i, (kind, region, z0, z1, lined) in enumerate(spaces):
            own, n = take_out(own, region, z0, z1)
            if not n:
                continue
            cuts += n
            did.append(i)
            kinds.append(kind)
        for i in did:
            kind, region, z0, z1, lined = spaces[i]
            L = lining(lined, z0, z1, plan, roof)
            for j in did:
                if j != i and len(L):
                    # (a hair inside the other opening: a side both have stays once at least)
                    L, _ = take_out(L, spaces[j][4].buffer(-0.02), spaces[j][2] - 5.0, spaces[j][3] - 0.02)
            if not len(L):
                continue
            if kind == "beside":
                own = np.concatenate([own, L])
            else:
                plain.append(L)
        if not did:
            return P, np.zeros((0, 3)), None
        what = {"x": round(float(P[:, 0].mean()), 1), "y": round(float(P[:, 1].mean()), 1), "kinds": sorted(set(kinds)),
                "inside": round(inside, 1), "cut": cuts}
        self.log.append(what)
        return own.reshape(-1, 3), np.concatenate(plain).reshape(-1, 3) if plain else np.zeros((0, 3)), what
