# SPDX-License-Identifier: AGPL-3.0-or-later
"""The openings a track or a street has through a building, cut into its model in the build (#199, #984).

IPR's LOD2 models are closed: a roof with its walls dropped to the street, without the arch a tram or a street passes
through. Until #199 a model with a corner within 2.5 m of a track lost everything under 6.3 m over its whole footprint,
so that 38 of the city's 59 such buildings floated beside a track that never enters them (data 2026-12-28).
Now a building keeps its ground floor, and only the space something passes through is taken out of it
(tools/tile_objects.py calls `Openings.cut` for each building):

- **A track through it** (THROUGH m or more of its axis inside the footprint): the trams' space along it, the half width a
  T3 sweeps there (tools/tile_bridges.py half_width) and SIDE m, from the ground to OVER_WIRE m over the wire
  (data/city.wire.json). The roof over it stays whole where it lies lower than that (a depot's eaves).
- **A track beside it** whose trams would reach into the model: their space alone, a shallow recess. The model's wall is
  the roof's edge dropped to the street there, the real one stands farther back (#984).
- **A street through it**: OSM's ways of STREETS tagged `tunnel=building_passage`, ROAD_WIDE m wide, as high as their
  `maxheight` and ROAD_OVER m, else ROAD_HIGH. A building opened for a track or a street has its walkers' passages too
  (WALKS, WALK_WIDE by WALK_HIGH m); one with a yard's or a walkers' passage alone stays closed, as it was.
- **A passage somebody has looked at**: its arch, its width and its columns are a fact (data/truth.json
  `buildingPassages`), cut by tools/tile_vaults.py in place of the box above. The facts name OSM's passages that are
  indoors too (`closed`): nothing is cut for them.
- **A roof on posts** beside or over a track (OSM's `building=roof`, or a building that is a shelter: the platforms'
  canopies), and a roof the survey has over a staircase (a metro entrance): the model has walls to the ground all round
  it. It keeps its roof, EDGE m deep and at its own height, and stands open under it but for its posts, its stairs' low
  wall and its glass (tools/tile_canopies.py, from the survey's pieces, tools/zps_pieces.py).

- **A model that is no more**: OSM knows no building there and the survey, where it has the place, none either; a track
  through it with its roof under the wire, or its walls in the trams' space. IPR's models lag behind the city: the
  four with a track through them (data 2026-12-28) are bare track on the orthophoto of 2026. It is left out.

**The lining.** The cut leaves a shell one sees into, so each opening gets its side walls and its ceiling where the model
stands over it. A passage's are pieces of their own, drawn as plain concrete (a building's walls have windows); a
recess's belong to the building. In a hall (HALL m of track or more inside: the depots) the doors have one height, DOOR
m over the rails before them, a PIER stands between two tracks' doors where the tracks leave it room, and the lining goes
round the tracks together; its ceiling lies DOOR m over the highest rail inside, or it is the roof where that is lower.

A space ends FLOOR m under the lowest rail or ground in it, so a building over or under a track's level is not touched,
and openings of different heights in one building meet without walls between them.
"""
import json
import math
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_bridges  # noqa: E402
import tile_canopies  # noqa: E402
import tile_vaults  # noqa: E402

THROUGH = 1.0      # m of a way inside the footprint (INSET m in from its edge): it passes through the building
INSET = 0.3
SIDE = 0.25        # m a side: a passage's walls stand this far outside the trams' space (tile_bridges.half_width)
OVER_WIRE = 0.3    # m over the wire a passage's ceiling lies
FLOOR = 0.5        # m under the lowest rail (ground) of an opening it starts
PAST = 3.0         # m: a street's way that ends this near a wall inside goes through it (OSM ends a passage's up to 2 m short)
REACH = 4.0        # m from a track a model can be reached by the trams' space at all
HALL = 100.0       # m of track inside: a hall, its lining round its tracks together
HALL_GAP = 8.0     # m: gaps up to this between a hall's tracks are inside it
DOOR = 5.0         # m over the rails before a hall: its doors' lintel; over the highest rail inside: its ceiling
PIER = (0.6, 1.0)  # m: a pier between two doors at the most, along the front and into the hall
PIERS = (3.0, 4.5, 9.0)   # m between two tracks at a front: from the first a pier every second track, from the second always
SLIM = 0.2         # m: the narrowest pier, where the tracks lie close
STREETS = ("primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "pedestrian")
WALKS = ("footway", "path", "cycleway")
ROAD_WIDE, ROAD_HIGH, ROAD_OVER = 3.5, 4.0, 0.2
WALK_WIDE, WALK_HIGH = 2.0, 2.6
UPRIGHT = 0.02     # a face whose normal rises less is a wall: cut along its run, not in plan
FLAT = 0.12        # m: a wall's faces lie this near one plane (the model's corners are rounded to 5 cm)
GRID = 0.05        # m: the tile files' step (data/city.geo.json buildings.q)
INTO = 0.2         # m: a wall may end this far inside an opening, a recess's or a hall's INTO_RECESS, where the grid suits it better
INTO_RECESS = 0.1
UNDER = 3.5        # m: a wall reaching less than this under an opening's floor has only its foundation there
TINY = 1e-3        # m2: a piece smaller than this is none
SMOOTH = 0.03      # m: an opening's outline is this near the trams' space
EDGE = 0.3         # m: a canopy's depth under its lowest roof edge
CANOPY_SHARE = 0.5 # of a model's plan: OSM's roofs over it make it a canopy
KNOWN = 0.1        # of a model's plan: OSM's (the survey's) buildings over it make it one they know
SURVEYED = 10.0    # m round a model: with a surveyed walk or building this near, the survey has the place
STAIR = 5.0        # m2: a surveyed staircase of this size under a surveyed roof is a metro entrance's
BY_FACT = 4.0      # m: a walkers' passage this near one was looked at with it, and is no opening of its own
IN_FACT = 1.0      # m past a fact's passage: a way that runs in it is the fact's
CANOPY_OVER = 4.3  # m from a model's sunk foot (tools/tile_objects.py SINK) to the canopy's underside, or it is none
STEP = 2.0         # m: a lining's side is asked for the roof over it this often
FINE = 0.25        # m: and this often where the roof breaks over it
SLIT = 0.5         # m: a gap this narrow in a hall's plan is a wall inside it, not its edge
FRONT = 1.0        # m in from a hall's outer walls: a wall further in is a partition, open up to the ceiling
SLAB = 0.5         # m: a partition is cut in steps this high, each under its roof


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


def looks(root):
    """data/truth.json canopies: the places whose colours somebody has looked at."""
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        return (json.load(f).get("canopies") or {}).get("looks") or []


def canopies(ways, xy):
    """The plans of OSM's roofs on posts and shelters among its building `ways`."""
    out = []
    for w in ways:
        t = w.get("tags", {})
        if t.get("building") != "roof" and not (t.get("building", "no") != "no" and t.get("amenity") == "shelter") or len(w.get("geometry") or []) < 4:
            continue
        x, y = xy([g["lat"] for g in w["geometry"]], [g["lon"] for g in w["geometry"]])
        out.append(shapely.Polygon(np.column_stack([x, y])).buffer(0))
    return out


def carried(line, plan):
    """A street's way with an end up to PAST m short of the wall ahead of it carried on to that wall; None for one with
    no end outside the building then."""
    p = shapely.get_coordinates(line)
    ends, out = [], 0
    for e, d in ((p[0], p[0] - p[1]), (p[-1], p[-1] - p[-2])):
        if plan.contains(shapely.Point(e)):
            ray = shapely.LineString([e, e + d / np.hypot(*d) * PAST])
            wall = ray.intersection(plan.boundary)
            if not wall.is_empty:
                e = e + d / np.hypot(*d) * (shapely.Point(e).distance(wall) + 0.1)
                out += 1
        else:
            out += 1
        ends.append(e)
    return shapely.LineString(np.vstack([ends[0], p, ends[1]])) if out else None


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


def walls_of(T, up, hit):
    """The walls with a face of `hit` in them, each the indices of its faces: faces of `up` (upright) that share an edge
    and lie in one plane but for the model's rounding (FLAT m)."""
    edges, joined = {}, {}
    for i in np.flatnonzero(up):
        c = [tuple(p) for p in T[i].tolist()]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges.setdefault((min(c[a], c[b]), max(c[a], c[b])), []).append(int(i))
    for g in edges.values():
        for i in g:
            joined.setdefault(i, set()).update(g)
    seen, out = set(), []
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n = n[:, :2] / np.maximum(np.linalg.norm(n[:, :2], axis=1), 1e-9)[:, None]
    # (the largest face first: its plane is the surest)
    size = np.ptp(T[:, :, :2], axis=1).max(axis=1)
    for i in sorted(np.flatnonzero(hit).tolist(), key=lambda i: -size[i]):
        if i in seen:
            continue
        wall, ask = [], [i]
        seen.add(i)
        while ask:
            j = ask.pop()
            wall.append(j)
            for k in sorted(joined[j] - seen):
                if n[k] @ n[i] > 0.9 and np.abs((T[k, :, :2] - T[i, 0, :2]) @ n[i]).max() < FLAT:
                    seen.add(k)
                    ask.append(k)
        out.append(sorted(wall))
    return out


def on_grid(o, t, s, into):
    """The point of the tile files' grid (GRID m) nearest a wall's line at s to s + into m along it: (its s, x, y). The
    page lays a wall's windows by each face's own direction, so a corner off the line turns them (#732)."""
    at = o + (s + np.linspace(0.0, into, 1 + int(round(abs(into) / 0.01))))[:, None] * t
    g = np.round(at / GRID) * GRID
    k = int(np.argmin(np.round(np.abs((g - o) @ np.array([-t[1], t[0]])), 4)))
    return float((g[k] - o) @ t), g[k]


def cut_wall(T, region, z0, z1, into):
    """One wall's faces (n, 3, 3) without what lies over `region` between z0 and z1, or None where nothing does. The wall
    is cut as one: all of it over z1 keeps the model's corners, and the parts beside the opening end up to `into` m
    inside it, on the grid."""
    P = T.reshape(-1, 3)
    d = P[:, None, :2] - P[None, :, :2]
    i, j = np.unravel_index(np.argmax((d ** 2).sum(axis=2)), d.shape[:2])
    o, t = P[i, :2], P[j, :2] - P[i, :2]
    long = float(np.hypot(*t))
    if long < TINY:
        return None
    t = t / long
    normal = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]).sum(axis=0)
    s = (P[:, :2] - o) @ t
    faces = shapely.polygons(np.column_stack([s, P[:, 2]]).reshape(-1, 3, 2))
    faces = faces[shapely.area(faces) > 1e-6]
    if not len(faces):
        return None
    face = shapely.union_all(faces)
    corner = {(round(float(a), 6), round(float(z), 6)): p[:2] for a, z, p in zip(s, P[:, 2], P)}
    along = {round(float(a), 6): p[:2] for a, p in zip(s, P)}
    low = float(P[:, 2].min())
    # (under an opening's floor only the sunk foundation is left: not kept)
    foot = low - 1.0 if z0 - low < UNDER else z0
    gone = []
    for g in shapely.get_parts(shapely.LineString([o, o + t * long]).intersection(region)):
        if g.geom_type != "LineString" or g.length < TINY:
            continue
        v = (shapely.get_coordinates(g) - o) @ t
        a, b = float(v.min()), float(v.max())
        if face.intersection(shapely.box(a, z0, b, z1)).area < TINY:
            continue
        room = min(into, (b - a) / 4)
        if a > TINY:
            a, p = on_grid(o, t, a, room)
            along[round(a, 6)] = p
        if b < long - TINY:
            b, p = on_grid(o, t, b, -room)
            along[round(b, 6)] = p
        gone.append(shapely.box(a, foot, b, z1))
    if not gone:
        return None

    def back(q):
        out = []
        for a, z in q.tolist():
            k = round(a, 6)
            p = corner.get((k, round(z, 6)))
            p = along.get(k) if p is None else p
            out.append([*(o + a * t if p is None else p), z])
        return np.array(out)
    over = shapely.box(-1.0, z1, long + 1.0, max(float(P[:, 2].max()), z1) + 1.0)
    out = triangles(face.intersection(over), back, normal)
    out += triangles(face.difference(shapely.union_all([over, *gone])), back, normal)
    return np.array(out).reshape(-1, 3, 3)


def take_out(T, region, z0, z1, into=0.0, roofed=False):
    """Triangles (n, 3, 3) without what of them lies over `region` between z0 and z1: (triangles, how many were cut).
    `into`: cut_wall(); `roofed`: only the walls and the floor are cut, no face that starts over the lowest."""
    x0, y0, x1, y1 = region.bounds
    lo, hi = T.min(axis=1), T.max(axis=1)
    ask = (lo[:, 0] < x1) & (hi[:, 0] > x0) & (lo[:, 1] < y1) & (hi[:, 1] > y0) & (lo[:, 2] < z1) & (hi[:, 2] > z0)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    size = np.linalg.norm(n, axis=1)
    n = n / np.maximum(size, 1e-9)[:, None]
    up = (np.abs(n[:, 2]) < UPRIGHT) & (size > 1e-9)
    if roofed:
        ask &= up | (lo[:, 2] < lo[:, 2].min() + 0.5)
    keep, out, cuts = ~(ask & (size < 1e-9)), [], 0
    for i in np.flatnonzero(ask & ~up & keep):
        tri = T[i]
        part = between(tri, z0, z1)
        gone = shapely.Polygon(part[:, :2]).buffer(0).intersection(region) if len(part) else shapely.Polygon()
        face = shapely.Polygon(tri[:, :2])
        if not face.is_valid or gone.is_empty or face.intersection(gone).area < TINY:
            continue
        cuts += 1
        keep[i] = False
        out += triangles(face.difference(gone), on_plane(tri, n[i]), n[i])
    for wall in walls_of(T, up, ask & up):
        left = cut_wall(T[wall], region, z0, z1, into)
        if left is not None:
            cuts += 1
            keep[wall] = False
            out += list(left)
    return np.concatenate([T[keep], np.array(out).reshape(-1, 3, 3)]), cuts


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


def unslit(plan):
    """A hall's plan (its roof's) without the slits its inner walls leave in it."""
    return shapely.union(plan, plan.buffer(SLIT / 2, join_style="mitre").buffer(-SLIT / 2, join_style="mitre"))


def partitions(T, region, z1, high, plan, roof):
    """A hall's walls T without what hangs over its tracks between the doors' lintel z1 and its ceiling `high`: across
    the last tracks of Žižkov's a wall of the model hung 2.6 m over the rails. Its outer walls (FRONT) stay, and what
    stands in the roof itself: a wall is cut SLAB by SLAB, each as far as the roof is over it on both sides."""
    room, cuts = region.intersection(unslit(plan).buffer(-FRONT)), 0
    for z in np.arange(z1, high - 0.05, SLAB):
        top = min(z + SLAB, high)
        under = room.intersection(unslit(roof.over(top)).buffer(-0.3))
        if not under.is_empty:
            T, n = take_out(T, under, z, top, INTO_RECESS, True)
            cuts += n
    return T, cuts


def sides(q, roof, z0, z1):
    """The upright pieces along the line q (n, 2) from z0 up to z1 or the roof where that is lower: (a, b, the top at a,
    at b). Under a sloping roof the top slopes with it, in pieces of FINE where it breaks."""
    def tops(a, b, at):
        return np.clip(roof.at(a + np.asarray(at)[:, None] * (b - a)), z0, z1)
    out = []
    for a, b in zip(q[:-1], q[1:]):
        size = math.dist(a, b)
        if size < 1e-9:
            continue
        hair = min(0.01 / size, 0.1)   # (at a roof's own edge both of its sides answer)
        at = np.array([hair, 0.25, 0.5, 0.75, 1 - hair])
        z = tops(a, b, at)
        pieces = [(0.0, 1.0, z[0], z[-1])]
        if np.abs(z - np.interp(at, at[[0, -1]], z[[0, -1]])).max() > 0.02:
            cut = np.linspace(0, 1, math.ceil(size / FINE) + 1)
            pieces = []
            for u, v in zip(cut[:-1], cut[1:]):
                w = tops(a, b, [u + (v - u) * 0.02, (u + v) / 2, v - (v - u) * 0.02])
                pieces.append((u, v, w[0], w[2]) if abs(w[1] - (w[0] + w[2]) / 2) < 0.02 else (u, v, w.min(), w.min()))
        for u, v, za, zb in pieces:
            c, d, last = a + u * (b - a), a + v * (b - a), out[-1] if out else None
            # (a straight side under one height is one piece)
            if last and abs(za - zb) < 1e-3 and abs(last[2] - last[3]) < 1e-3 and abs(last[3] - za) < 1e-3 and math.dist(last[1], c) < 1e-6:
                e, f = last[1] - last[0], d - c
                if e @ f > (1 - 1e-9) * np.hypot(*e) * np.hypot(*f):
                    out[-1] = (last[0], d, last[2], last[3])
                    continue
            out.append((c, d, float(za), float(zb)))
    return out


def lining(region, z0, z1, plan, roof, high=None, cover=True):
    """An opening's side walls and ceiling inside a model: the edge of `region` within its `plan`, up to z1 or the roof
    where that is lower, and the region's part under the model at z1. The faces look into the opening. `high`: the room
    behind a hall's doors goes on over their lintel z1 to there; over the doors the building's own wall closes it (a second
    one 4 cm behind it fell into its plane on the GRID, and Pankrác's front showed both in patches); `cover`: with the
    ceiling."""
    if high is not None and high > z1 + TINY:
        plan = unslit(plan)
        return np.concatenate([lining(region, z0, z1, plan, roof, cover=False), lining(region, z1, high, plan, roof)])
    out = []
    inner = plan.buffer(-0.03)
    for ring in polygons(region):
        for r in (ring.exterior, *ring.interiors):
            for g in shapely.get_parts(shapely.segmentize(r, STEP).intersection(inner)):
                q = shapely.get_coordinates(g)
                if g.geom_type != "LineString" or g.length < 0.02:
                    continue
                for a, b, za, zb in sides(q, roof, z0, z1):
                    size = math.dist(a, b)
                    if size < TINY or max(za, zb) <= z0:
                        continue
                    n = np.array([-(b - a)[1], (b - a)[0], 0.0]) / size
                    if not region.contains(shapely.Point((a + b) / 2 + n[:2] * 0.02)):
                        n = -n
                    wall = np.array([[*a, z0], [*b, z0], [*b, zb], [*a, za]])
                    for t in (wall[[0, 1, 2]], wall[[0, 2, 3]]):
                        up = np.cross(t[1] - t[0], t[2] - t[0]) @ n
                        if abs(up) > 1e-9:
                            out.append(t if up > 0 else t[::-1])
    if not cover:
        return np.array(out).reshape(-1, 3, 3)
    under = region.intersection(roof.over(z1)).intersection(plan.buffer(-0.01))   # (footprint() is that much wider)
    out += triangles(under, lambda q: np.column_stack([q, np.full(len(q), z1)]), np.array([0.0, 0.0, -1.0]))
    return np.array(out).reshape(-1, 3, 3)


class Openings:
    """`cut(P)`: a building's corners (n, 3), three a triangle, with its openings: (its corners, its other parts
    [(corners, `k`, colour or None)], what was done or None). A part's `k` is tile_canopies' PLAIN or GLASS; a roof on
    posts is all parts, and nothing is left of its building. `tracks`: tile_bridges.Tracks of the city; `ways`:
    passage_ways(); `ground(xs, ys)`: the tiles' ground; `roofs`: canopies(); `known`: the plans of OSM's buildings by
    the tracks (without them no model is taken for one that is no more); `survey`: zps_pieces.Pieces or None; `facts`:
    tile_vaults.facts()' openings, `closed` its ways; `looks`: looks(). `log` holds every building cut (the build prints
    them: a heuristic says what it decided)."""

    def __init__(self, tracks, ways=(), ground=None, roofs=(), known=None, survey=None, facts=(), closed=(), looks=()):
        self.known = None if known is None else shapely.STRtree(list(known))
        self.roofs = shapely.STRtree(list(roofs))
        self.survey, self.facts, self.looks = survey, list(facts), list(looks)
        self.fact_tree = shapely.STRtree([tile_vaults.corridor(f) for f in self.facts])
        lost = {w: closed[w] for w in closed if w not in {q[4] for q in ways}} if closed else {}
        if lost:
            # (OSM split or redrew it: the piece with a new number would be opened again, and nobody would know)
            raise ValueError("data/truth.json buildingPassages closed: not among OSM's passages any more, give its new ways: "
                             + ", ".join(f"{p} (way {w})" for w, p in lost.items()))
        self.tracks, self.ways, self.ground = tracks, [w for w in ways if w[4] not in closed], ground
        self.edges = list(tracks.E)
        self.tree = shapely.STRtree(tracks.lines())
        self.way_tree = shapely.STRtree([w[0] for w in self.ways])
        self.log = []
        self.taken = None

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

    def spaces(self, P, done=None):
        """What passes through a model or reaches into it: ([(kind, region, z0, z1, the lining's region, a hall's ceiling
        or None)], m of track inside, the model's plan). `done`: the plan of the passages that are facts: what runs in
        them needs no other."""
        box = shapely.box(*P[:, :2].min(axis=0), *P[:, :2].max(axis=0))
        near = self.tree.query(box, predicate="dwithin", distance=REACH)
        ways = self.way_tree.query(box, predicate="intersects") if self.ways else []
        if not len(near) and not len(ways):
            return [], 0.0, None
        plan = self.stood_on(P)
        core, reach = plan.buffer(-INSET), plan.buffer(REACH)
        out, inside, through, beside, zs, wires = [], 0.0, [], [], [], []
        for k in sorted(near.tolist()):
            e = self.edges[k]
            line = shapely.LineString(self.tracks.E[e]["p"])
            m = line.intersection(core).length
            if done is not None and m >= THROUGH and line.intersection(core).difference(done).length < THROUGH:
                inside += m     # (a fact's passage is this track's; past its mouths the walls keep clear of the trams)
                got = self._strip(e, reach, 0.0)
                region = got[0].difference(done)
                if region.intersection(plan).area > TINY * 50:
                    beside.append((region, *got[1:]))
                continue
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
            top, high = max(wires) + OVER_WIRE, None
            if inside >= HALL:   # (with the region itself: closing its gaps takes corners off it)
                region = shapely.union(region, region.buffer(HALL_GAP / 2, join_style="mitre").buffer(-HALL_GAP / 2, join_style="mitre"))
                piers, top = self.front(plan, near, top)
                # (none where two tracks draw together at the front: the trams' space goes before)
                swept = shapely.union_all([g[0] for g in (self._strip(self.edges[k], plan.buffer(1.0), 0.0) for k in near.tolist()) if g])
                piers = [p for p in piers if not p.intersects(swept)]
                region = region.difference(shapely.union_all(piers)) if piers else region
                # (the rails climb up to 3.3 m inside Žižkov's hall: a ceiling at the lintel's height lay 1.8 m over them)
                high = max(zs) + DOOR
            out.append(("track", region, min(zs) - FLOOR, top, region, high))
        else:
            out += [("beside", region, float(z.min()) - FLOOR, float(wire.max()) + OVER_WIRE, region, None) for region, z, wire in beside]
        for want in ("road", "walk"):
            if want == "walk" and done is None and not any(o[0] in ("track", "road") for o in out) or inside >= HALL:
                continue
            for k in sorted(int(k) for k in ways):
                line, kind, wide, high, _ = self.ways[k]
                m = line.intersection(core)
                # (a street mostly in a fact's passage is its street, a walk by one its sidewalk)
                if kind != want or m.length < THROUGH or done is not None and (
                        m.intersection(done).length > m.length / 2 or kind == "walk" and m.distance(done) < BY_FACT):
                    continue
                line = carried(line, plan)
                if line is None:
                    continue
                q = shapely.get_coordinates(shapely.segmentize(line.intersection(plan.buffer(1.0)), 2.0))
                z = self.ground(q[:, 0], q[:, 1])
                z = z[np.isfinite(z)]
                if len(z):
                    region = line.buffer(wide / 2, cap_style="square", quad_segs=4)
                    out.append((kind, region, float(z.min()) - FLOOR, float(np.median(z)) + high, region, None))
        return out, inside, plan

    def front(self, plan, near, top):
        """A hall's front: (the piers between its doors, their lintel's height; `top` where no rail crosses it)."""
        edge, cross, rails = plan.boundary, [], []
        for k in near.tolist():
            E = self.tracks.E[self.edges[k]]
            line = shapely.LineString(E["p"])
            at = shapely.get_coordinates(line.intersection(edge))
            cross += list(at)
            along = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(np.asarray(E["p"])[:, :2], axis=0).T))])
            rails += [float(np.interp(line.project(shapely.Point(c)), along, E["z"])) for c in at]
        piers = []
        for ring in polygons(plan):
            for a, b in tile_canopies.sides(ring.exterior):
                long = math.dist(a, b)
                u = (b - a) / long
                n = np.array([-u[1], u[0]])
                at = sorted(float((c - a) @ u) for c in cross if abs((c - a) @ n) < 0.4 and 0 < (c - a) @ u < long)
                # (two tracks' rails in one door, a pier, the next two)
                at = [v for i, v in enumerate(at) if i == 0 or v - at[i - 1] > 1.0]
                since = 0
                for i, gap in enumerate(np.diff(at).tolist()):
                    since += 1
                    wide = min(PIER[0], gap - 2 * tile_bridges.half_width(math.inf) - 0.1)
                    if not PIERS[0] <= gap < PIERS[2] or gap < PIERS[1] and since < 2 or wide < SLIM:
                        continue
                    o, w, d = a + u * (at[i] + at[i + 1]) / 2, u * wide / 2, n * PIER[1] / 2
                    piers.append(shapely.Polygon([o + w + d, o - w + d, o - w - d, o + w - d]))
                    since = 0
        return piers, float(np.median(rails)) + DOOR if rails else top

    def canopy(self, P):
        """(The height a roof on posts by a track, or one over a metro staircase, is open to; its plan), or None for
        every other model."""
        box = shapely.box(*P[:, :2].min(axis=0), *P[:, :2].max(axis=0))
        over = self.roofs.query(box, predicate="intersects") if len(self.tree.query(box, predicate="dwithin", distance=REACH)) else []
        above = self.survey.near("roofs", box) if self.survey is not None else []
        if not len(over) and not above:
            return None
        plan = footprint(P)

        def covers(g):
            return shapely.union_all(g).intersection(plan).area >= CANOPY_SHARE * plan.area
        posts = len(over) and len(self.tree.query(plan, predicate="dwithin", distance=REACH)) and covers(self.roofs.geometries[over])
        if not posts and not (above and covers(above) and
                              sum(s.intersection(plan).area for s in self.survey.near("stairs", plan)) > max(STAIR, 0.05 * plan.area)
                              and P[:, 2].max() - P[:, 2].min() < CANOPY_OVER + 4.0):
            return None
        T = P.reshape(-1, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        # (its roof: the level and pitched faces but the floor's. A model's floor and roof are wound the same way.)
        low = T[:, :, 2].min(axis=1)
        roof = (np.abs(n[:, 2]) > 0.3 * np.maximum(np.linalg.norm(n, axis=1), 1e-9)) & (low > low.min() + 0.5)
        z = float(low[roof].min()) - EDGE if roof.any() else -np.inf
        return (z, plan) if z > float(low.min()) + CANOPY_OVER else None

    def gone(self, P, space, plan):
        """Whether a model with a track through it or its walls in the trams' space stands no more."""
        if self.known is None or space[0] not in ("track", "beside"):
            return False
        over = self.known.geometries[self.known.query(plan, predicate="intersects")]
        if shapely.union_all(over).intersection(plan).area >= KNOWN * plan.area:
            return False
        near = plan.buffer(SURVEYED)
        if self.survey is not None and (self.survey.near("walks", near) or self.survey.near("buildings", near)):
            return self.survey.share("buildings", plan) < KNOWN
        return space[0] == "track" and P[:, 2].max() <= space[3] - OVER_WIRE

    def vaults(self, T, plan):
        """A model's triangles with the passages that are facts cut out of it: (its triangles, the parts, how many walls
        were cut, the passages' plan or None)."""
        parts, cuts, did = [], 0, []
        core = plan.buffer(-INSET)
        for i in sorted(self.fact_tree.query(plan, predicate="intersects").tolist()) if self.facts else ():
            f, way = self.facts[i], self.fact_tree.geometries[i]
            axis = shapely.LineString([f["from"], f["to"]])
            if way.intersection(core).area < THROUGH:
                continue
            a = np.array(f["from"], float)
            u = (np.array(f["to"], float) - a) / axis.length
            rails, heads = [], []
            for k in self.tree.query(axis, predicate="dwithin", distance=f["wide"] / 2).tolist():
                E = self.tracks.E[self.edges[k]]
                q = shapely.LineString(E["p"]).intersection(way)
                if q.length < axis.length / 2:
                    continue
                # (read along the line: a long straight track may have no point of its own in the passage)
                line = shapely.LineString([p[:2] for p in E["p"]])
                along = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(np.array([p[:2] for p in E["p"]], float), axis=0).T))])
                at = [line.project(shapely.Point(c[:2])) for c in shapely.get_coordinates(shapely.segmentize(q, 2.0))]
                z = np.interp(at, along, E["z"])
                rails += z.tolist()
                wire = float((z + np.interp(at, along, E["wire"])).max())
                heads += [(float((c - a) @ np.array([-u[1], u[0]])), wire) for c in shapely.get_coordinates(q)]
            if rails:
                floor = float(np.median(rails))
            else:
                q = shapely.get_coordinates(shapely.segmentize(axis, 2.0))
                z = self.ground(q[:, 0], q[:, 1])
                z = z[np.isfinite(z)]
                if not len(z):
                    continue
                floor = float(np.median(z))
            columns = self.survey.columns(way.intersection(plan)) if f.get("columns") and self.survey is not None else ()
            T, L, n = tile_vaults.cut(T, plan, f, floor, [(o, z - floor + OVER_WIRE / 2) for o, z in heads], columns)
            if n:
                parts.append(L)
                cuts += n
                did.append((f, way))
        return T, parts, cuts, did

    def stood_on(self, P):
        """A model's plan at the street: its footprint, but for what hangs over walls set back."""
        plan = footprint(P)
        return plan if self.taken is None else plan.difference(self.taken.buffer(0.02, join_style="mitre"))

    def _said(self, P, kinds, inside, cuts, **more):
        what = {"x": round(float(P[:, 0].mean()), 1), "y": round(float(P[:, 1].mean()), 1), "kinds": sorted(set(kinds)),
                "inside": round(inside, 1), "cut": cuts, **more}
        self.log.append(what)
        return what

    def look(self, plan):
        """The colours of a roof on posts, where somebody has looked at the place."""
        c = plan.centroid
        return next((k for k in self.looks if math.dist(k["at"], (c.x, c.y)) <= k["reach"]), None)

    def cut(self, P, taken=None):
        """`taken`: the part of the model's plan its walls no longer stand on under the eaves (tools/tile_walls.py)."""
        self.taken = taken
        none = np.zeros((0, 3))
        got = self.canopy(P)
        under, stands = None, []
        if got is not None:
            under, plan = got
            P = P.copy()
            P[:, 2] = np.maximum(P[:, 2], under)
            look = self.look(plan)
            if self.survey is not None:
                i = self.tree.query(plan, predicate="dwithin", distance=60.0)
                stands, what = tile_canopies.stand(plan, under, self.survey, self.ground, shapely.union_all(self.tree.geometries[i]) if len(i) else None, look)

        def done(P, plain, kinds, inside, cuts, **more):
            """What is left of the model and its parts: a roof on posts is drawn as they are, in its own colour."""
            parts = [(np.concatenate(plain).reshape(-1, 3), tile_canopies.PLAIN, None)] if plain else []
            if under is None:
                return P, parts, self._said(P, kinds, inside, cuts, **more)
            if self.survey is not None:
                more["stands"] = what
            colour = (look or tile_canopies.GREY)["roof"]
            return none, [(P, tile_canopies.PLAIN, colour), *parts, *stands], self._said(P, kinds + ["roof"], inside, cuts, **more)
        T, plain, cuts, vaults = P.reshape(-1, 3, 3), [], 0, []
        if under is None and self.facts and len(self.fact_tree.query(shapely.box(*P[:, :2].min(axis=0), *P[:, :2].max(axis=0)))):
            plan = self.stood_on(P)
            T, plain, cuts, vaults = self.vaults(T, plan)
        ways = shapely.union_all([w for _, w in vaults]).buffer(IN_FACT) if vaults else None
        spaces, inside, plan = self.spaces(P, ways)
        kinds, more = ["fact"] * bool(vaults), {"facts": [f["id"] for f, _ in vaults]} if vaults else {}
        if not spaces:
            return (P, [], None) if under is None and not vaults else done(T.reshape(-1, 3), plain, kinds, inside, cuts, **more)
        if not vaults and under is None and self.gone(P, spaces[0], plan):
            return none, [], self._said(P, ["gone"], inside, 0)
        roof = Roof(P.reshape(-1, 3, 3))
        own, did = T, []
        for i, (kind, region, z0, z1, _, high) in enumerate(spaces):
            # (a hall's doors leave the trams no more than their own width: a post INTO inside one stood 1.17 m off the axis)
            own, n = take_out(own, region, z0, z1, INTO_RECESS if kind == "beside" or high is not None else INTO, kind == "track")
            if not n:
                continue
            if high is not None and high > z1:
                own, more_cut = partitions(own, region, z1, high, plan, roof)
                n += more_cut
            cuts += n
            did.append(i)
            kinds.append(kind)
        for i in did:
            kind, region, z0, z1, lined, high = spaces[i]
            if under is not None:
                z0 = max(z0, under)     # (a canopy has nothing under it to line)
            L = lining(lined, z0, z1, plan, roof, high)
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
        if not kinds and under is None:
            return P, [], None
        return done(own.reshape(-1, 3), plain, kinds, inside, cuts, **more)
