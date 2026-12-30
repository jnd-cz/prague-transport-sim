# SPDX-License-Identifier: AGPL-3.0-or-later
"""A building's walls on the survey's ground outline, set back under its eaves in the build (#984).

IPR's LOD2 models are roofs with their walls dropped from the roof's edge to the street, so a wall stands as far into
the sidewalk as the cornice over it hangs out. The survey (DTM ZPS, areas) has the building at the ground: `Budova`
(OPL 010000000103). Here each facade that stands over a surveyed street is set back to that outline, from the model's
foot up to BELOW m under its eaves; the roof and the cornice stay as they are (tools/tile_objects.py calls `Walls.push`
for each building, before its foundation is sunk).

**A facade is one plane.** Its distance to the survey's outline is read every STEP m square to it, by the nearest
building behind it. The runs of that distance are fitted with straight pieces: a door's niche or a pilaster under
SMOOTH m wide is passed over, a jog within TOLERANCE m either way belongs to the plane, and a piece is PIECE m long at
least. So the wall under the eaves runs along the one over them, with a corner where the house has one.

**What is not moved**, each counted (`counts`):
- a model with no surveyed building under it, or none of the survey's streets beside it (`no outline`, `no street`);
- a facade whose piece stands more than DEEP m behind the model's (`deep pieces`): that is no cornice, but an arcade, a
  passage or a house the two sources know differently;
- a turret, an oriel or a corner over its entrance (a short side that stands out more than the house's cornice, `bay
  sides`): only its ground floor goes, it stands out from the first floor up as it does over the sidewalk;
- a model that would lose more than MOST of its plan (`mostly outside`);
- a floor the model itself has over the street, a wall of its own standing under it (`overhang pieces`);
- where the survey has the building on level 1 (`UrovenUmisteniObjektuZPS`) or a roof over the street, the building is
  over the street indeed (a passage, an arcade, an upper floor). Its outline there is the building's, so a cornice
  comes back to the upper floor's wall and nothing under that floor is touched (`over a street`).

The parts are cut on the tile files' grid (GRID m), the same grid for a wall's cut and the faces that close it.
"""
import math
import os
from collections import Counter

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRID = 0.05        # m: the tile files' step (data/city.geo.json buildings.q)
BELOW = 0.5        # m under the lowest eaves of a facade its wall is set back to
LOW = 2.0          # m from the model's foot to there at least (the foot lies about 1 m under the ground)
STEP = 0.25        # m along a facade between two readings, at most READS a facade
READS = 160
SMOOTH = 3.0       # m: the readings' running median
TOLERANCE = 0.15   # m either way of a piece's line
PIECE = 2.5        # m: the shortest piece, and the shortest facade that is cut in two
FACADE = 1.0       # m: a shorter side of the plan is no facade
PLANE = 0.1        # m: the plan's corners this near a line are on it
LEAST = 0.15       # m: a wall nearer the survey's outline stays (the sources lie 0.04-0.10 m apart, tools/registration.py)
DEEP = 2.5         # m
HALF = 0.5         # of a piece's readings: they find the building behind the facade
RAY = 6.0          # m behind a facade the outline is looked for
EAVES_JUMP = 1.5   # m: two heights of the roof's edge this far apart are two parts of a house
BAY = 0.6          # m a short side stands out over the house's cornice: a turret, an oriel, a corner over its entrance
BAY_LONG = 6.0     # m: a longer side is a facade
BAY_FOOT = 4.5     # m over the model's foot, about 3.5 over the ground: a bay's underside
LEVELS = 1.0       # m: eaves this near one another take the lowest's height
MOST = 0.5         # of the plan: a model that would lose more is not the survey's building
SPLINTER = 0.6     # m2: what a cut leaves of the house's plan under this goes with it
UPRIGHT = 0.02     # a face whose normal rises less is a wall
FLAT = 0.12        # m: a wall's faces lie this near one plane (the model's corners are rounded to 5 cm)
SNAP = 0.12        # m: a cut's corner this near one of the model's is moved to it
STITCH = 0.75      # m between two ends of walls in the air that a face closes
BAND = 0.12        # m: heights nearer than this are one band there
PROBE = 0.06       # m to either side of a wall: what lies there says whether it goes
NEAR = 0.04        # m: a point this near the plan's edge is on it (GRID's rounding)
STREETS = ("road", "sidewalk", "parking", "cycle", "island", "tram", "platform", "median", "rail", "stairs", "paved")
OPEN = STREETS + ("green",)       # (looked over on the way to the building; alone, no facade is moved for it)
BUILDING = {"010000000103": "building", "010000031503": "roof", "010000031403": "roofed"}   # (the survey's area layers)


# ---------------------------------------------------------------- the survey
def outlines(root=ROOT):
    """The survey's buildings of every district in raw/dtm/ in the city's frame: [(kind of BUILDING, level, [rings of
    [(x, y)] rounded to 1 cm])]; none where raw/dtm/ has no package."""
    import glob
    import dtm_packages
    import gpkg
    from geo import Frame
    F = Frame()
    have = sorted({m.group(1) for p in glob.glob(os.path.join(root, "raw", "dtm", "*"))
                   for m in [dtm_packages.NAME.search(os.path.basename(p))] if m})
    out = []
    for pk in dtm_packages.select_packages(root, districts=have) if have else ():
        for t in sorted(gpkg.layers(pk.opl)):
            kind = BUILDING.get(t.split("#")[-1][:12])
            if kind is None:
                continue
            for f in gpkg.features(pk.opl, t):
                g = f["geom"]
                for rings in ([g[1]] if g and g[0] == "Polygon" else [p[1] for p in g[1]] if g and g[0] == "MultiPolygon" else ()):
                    out.append((kind, int(f.get("UrovenUmisteniObjektuZPS") or 0),
                                [[(round(q[0] - F.E0, 2), round(q[1] - F.N0, 2)) for q in r] for r in rings if len(r) > 3]))
    return out


def _valid(polys):
    g = np.asarray(polys, object)
    return np.where(shapely.is_valid(g), g, shapely.make_valid(g)) if len(g) else g


def city(root=ROOT, log=print):
    """`Walls` over the survey's buildings and the streets of data/city.dtm.json; None, with a line saying so, where
    raw/dtm/ is not there (every wall stays where the model has it)."""
    import json
    recs = [r for r in outlines(root) if r[1] >= 0 and r[2]]
    if not recs:
        log("no survey in raw/dtm/: every building's walls stay where the model has them")
        return None
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        areas = [a for a in json.load(f)["areas"] if not a.get("l") and a["c"] in OPEN and len(a["r"]) >= 3]
    streets = [(a["c"], shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or [] if len(h) >= 3])) for a in areas]
    log(f"the survey's buildings: {len(recs)} outlines, {len(streets)} areas of open ground")
    return Walls([(shapely.Polygon(r[0], r[1:]), kind != "building" or level > 0) for kind, level, r in recs], streets)


# ---------------------------------------------------------------- geometry
def plan_of(P):
    """A model's plan: its faces from above, joined on the grid."""
    f = shapely.polygons(P[:, :2].reshape(-1, 3, 2))
    f = f[shapely.area(f) > 1e-6]
    return areal(shapely.union_all(f, grid_size=GRID)) if len(f) else shapely.Polygon()


def polygons(g):
    return [p for p in shapely.get_parts(shapely.get_parts(g)) if p.geom_type == "Polygon" and not p.is_empty]


def areal(g):
    """A geometry's polygons alone (a cut on the grid leaves lines and points beside them)."""
    return shapely.union_all(polygons(g)) if g.geom_type not in ("Polygon", "MultiPolygon") else g


def normals(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return n, np.linalg.norm(n, axis=1)


def to_corners(R, plan):
    """The region R with each corner within SNAP of one of the model's moved to the nearest of them, and no side of its
    own shorter than that (the corner on the plan's edge stays, the one within the house goes)."""
    points = np.unique(shapely.get_coordinates(plan), axis=0)
    tree, edge, out = shapely.STRtree(shapely.points(points)), plan.boundary, []

    def moved(ring):
        c = shapely.get_coordinates(ring)[:-1]
        rank = (shapely.distance(shapely.points(c), edge) < NEAR).astype(int)
        i, j = tree.query_nearest(shapely.points(c), max_distance=SNAP, all_matches=False)
        c[i], rank[i] = points[j], 2
        k = 0
        while k < len(c) and len(c) > 2:
            j = (k + 1) % len(c)
            d = np.hypot(*(c[j] - c[k]))
            if d < 1e-6 or d < SNAP and min(rank[j], rank[k]) < 2:
                gone = j if rank[j] <= rank[k] else k
                c, rank = np.delete(c, gone, axis=0), np.delete(rank, gone)
                k = max(0, k - 1)
            else:
                k += 1
        return c if len(c) > 2 else None
    for g in polygons(R):
        rings = [moved(r) for r in (g.exterior, *g.interiors)]
        if rings[0] is not None:
            out.append(shapely.make_valid(shapely.Polygon(rings[0], [r for r in rings[1:] if r is not None])))
    return shapely.union_all([q for g in out for q in polygons(g)])


class Stands:
    """The model's walls as lines in plan with their heights: what a facade stands on."""

    def __init__(self, T):
        n, size = normals(T)
        T = T[(np.abs(n[:, 2]) < UPRIGHT * np.maximum(size, 1e-9)) & (size > 1e-9)]
        i, j = np.array([0, 1, 2]), np.array([1, 2, 0])
        far = np.argmax(((T[:, i, :2] - T[:, j, :2]) ** 2).sum(axis=2), axis=1)
        k = np.arange(len(T))
        self.a, self.b = T[k, i[far], :2], T[k, j[far], :2]
        self.lo, self.hi = T[:, :, 2].min(axis=1), T[:, :, 2].max(axis=1)

    def overhang(self, f, s0, s1):
        """Whether facade f stands between s0 and s1 on a floor of the model's with a wall of its own under it."""
        u = np.stack([(q - f.a) @ f.t for q in (self.a, self.b)])
        v = np.stack([(q - f.a) @ f.n for q in (self.a, self.b)])
        over = np.minimum(u.max(axis=0), s1) - np.maximum(u.min(axis=0), s0)
        along = over > 0.5 * (s1 - s0)
        own = (over > PLANE) & (np.abs(v).max(axis=0) < PLANE)    # (every piece of it: one may stand on the street)
        if not own.any():
            return False
        foot = self.lo[own].min()
        under = along & (v.min(axis=0) > PLANE) & (v.max(axis=0) < RAY) & (np.ptp(v, axis=0) < 0.2 * (s1 - s0))
        return bool((under & (np.abs(self.hi - foot) < 2 * GRID) & (self.lo < foot - LOW)).any())


class Roof:
    """The height of a model's highest face over a point; NaN outside it."""

    def __init__(self, T):
        n, size = normals(T)
        flat = np.abs(n[:, 2]) > UPRIGHT * np.maximum(size, 1e-9)
        self.T, self.n = T[flat], n[flat]
        self.tree = shapely.STRtree(shapely.polygons(self.T[:, :, :2]))

    def at(self, xy):
        z = np.full(len(xy), -np.inf)
        p, f = self.tree.query(shapely.points(xy), predicate="intersects")
        a, n = self.T[f, 0], self.n[f]
        np.maximum.at(z, p, a[:, 2] - ((xy[p] - a[:, :2]) * n[:, :2]).sum(axis=1) / n[:, 2])
        return np.where(np.isfinite(z), z, np.nan)


def running_median(v, k):
    """The median of the k readings round each (k odd; the ends repeat)."""
    k = min(k, 2 * len(v) - 1) | 1
    if k < 3:
        return v
    w = np.pad(v, k // 2, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(w, k), axis=1)


def pieces(s, d, least):
    """The straight pieces of readings d at s: [(i, j, a, b)], d = a + b s for the readings i..j-1. A run is one piece
    where a line comes within TOLERANCE of all of it, else it is cut where two lines fit best, no part under `least`
    readings."""
    out, ask = [], [(0, len(s))]
    while ask:
        i, j = ask.pop()
        x, y = s[i:j], d[i:j]
        n = j - i
        mid = float(np.median(y))
        if np.abs(y - mid).max() <= TOLERANCE:
            out.append((i, j, mid, 0.0))
            continue
        b, a = np.polyfit(x, y, 1) if n > 2 else (0.0, mid)
        if np.abs(a + b * x - y).max() <= TOLERANCE:
            out.append((i, j, float(a), float(b)))
            continue
        if n < 2 * least:
            out.append((i, j, mid, 0.0))
            continue
        # (the squared error of a line through the first k readings and through the others, by running sums)
        x0 = x - x.mean()
        S = np.concatenate([np.zeros((1, 5)), np.cumsum(np.column_stack([x0, y, x0 * x0, x0 * y, y * y]), axis=0)])
        k = np.arange(least, n - least + 1)

        def err(q, m):
            vx, vy, vxy = q[:, 2] - q[:, 0] ** 2 / m, q[:, 4] - q[:, 1] ** 2 / m, q[:, 3] - q[:, 0] * q[:, 1] / m
            return vy - vxy ** 2 / np.maximum(vx, 1e-9)
        cut = i + int(k[np.argmin(err(S[k], k) + err(S[-1] - S[k], n - k))])
        ask += [(cut, j), (i, cut)]
    return sorted(out)


class Facade:
    """One side of the plan from a to b, the house on its left: `t` along it, `n` into the house. `runs`: its pieces
    set back, [(s0, s1, depth at s0, at s1, the height it goes up to)]."""

    def __init__(self, a, b):
        self.a, self.long = a, float(np.hypot(*(b - a)))
        self.t = (b - a) / max(self.long, 1e-9)
        self.n = np.array([-self.t[1], self.t[0]])
        self.runs, self.bay = [], False

    def depth(self, end):
        """How deep its piece at its start (0) or its end (1) is set back."""
        for s0, s1, d0, d1, _ in self.runs:
            if (s0 if end == 0 else self.long - s1) < 1e-6:
                return d0 if end == 0 else d1
        return 0.0


def walls_of(T, up):
    """The model's walls, each the indices of its faces: upright faces that share an edge and lie in one plane but for
    the model's rounding (FLAT m)."""
    edges = {}
    for i in np.flatnonzero(up).tolist():
        c = [tuple(p) for p in T[i].tolist()]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges.setdefault((min(c[a], c[b]), max(c[a], c[b])), []).append(i)
    joined = {}
    for g in edges.values():
        for i in g:
            joined.setdefault(i, set()).update(g)
    n, _ = normals(T)
    n = n[:, :2] / np.maximum(np.linalg.norm(n[:, :2], axis=1), 1e-9)[:, None]
    size = np.ptp(T[:, :, :2], axis=1).max(axis=1)
    seen, out = set(), []
    for i in sorted(joined, key=lambda i: (-size[i], i)):    # (the longest face first: its plane is the surest)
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


def triangles(poly, back, normal):
    """A plane piece's triangles: `poly` in the plane's own two coordinates, `back` from them to x, y, z, wound as
    `normal` says."""
    out = []
    for g in polygons(poly):
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
            q = back(shapely.get_coordinates(t)[:3])
            c = np.cross(q[1] - q[0], q[2] - q[0])
            if np.linalg.norm(c) > 1e-6:
                out.append(q if c @ normal > 0 else q[::-1])
    return out


def cut_wall(W, layers, corners, plan):
    """A wall's faces W (n, 3, 3) without what lies over the regions of `layers` [(region, z0, z1)] of the `plan`: (the
    faces, or None where nothing goes; what stands between a region and the house beside it and stays, [(layer, line in
    plan, from height, to height)]). A cut ends at one of the regions' `corners` (n, 2) or where the wall crosses a
    region's side."""
    P = W.reshape(-1, 3)
    d = P[:, None, :2] - P[None, :, :2]
    i, j = np.unravel_index(np.argmax((d ** 2).sum(axis=2)), d.shape[:2])
    o, t = P[i, :2], P[j, :2] - P[i, :2]
    long = float(np.hypot(*t))
    if long < GRID:
        return None, []
    t = t / long
    side = np.array([-t[1], t[0]]) * PROBE
    normal = normals(W)[0].sum(axis=0)
    s = np.round((P[:, :2] - o) @ t, 6)
    at = {(float(a), float(z)): p[:2] for a, z, p in zip(s, P[:, 2], P)}
    along = {float(a): p[:2] for a, p in zip(s, P)}
    faces = shapely.polygons(np.column_stack([s, P[:, 2]]).reshape(-1, 3, 2))
    face = shapely.union_all(faces[shapely.area(faces) > 1e-6])
    line, gone, stay = shapely.LineString([o, o + t * long]), [], []

    def mark(p):
        v = float((p - o) @ t)
        if -1e-3 < v < long + 1e-3 and all(abs(v - a) > 1e-3 for a in along):
            along[round(v, 6)] = p
    for p in corners[np.abs((corners - o) @ side) < 1.5 * NEAR * PROBE]:
        mark(p)
    for region, _, _ in layers:
        for p in shapely.get_coordinates(line.intersection(region.boundary)):
            if min(abs(float((p - o) @ t) - a) for a in along) > 2 * NEAR:
                mark(np.round(p / GRID) * GRID)
    ends = sorted(along)
    mid = o + np.array([(a + b) / 2 for a, b in zip(ends[:-1], ends[1:])])[:, None] * t
    house = [shapely.contains_xy(plan, *(mid + k * side).T) for k in (1, -1)]
    for k, (region, z0, z1) in enumerate(layers):
        there = [shapely.contains_xy(region, *(mid + k * side).T) for k in (1, -1)]
        # (between the region and more of the house: that wall is the house's)
        between = (there[0] & ~there[1] & house[1]) | (there[1] & ~there[0] & house[0])
        for m in np.flatnonzero(there[0] | there[1]):
            box = shapely.box(ends[m], z0 - 1.0, ends[m + 1], z1)
            part = face.intersection(box)
            if part.area < 1e-4:
                continue
            if between[m]:
                v = (ends[m] + ends[m + 1]) / 2
                for q in shapely.get_parts(face.intersection(shapely.LineString([(v, z0), (v, z1)]))):
                    if q.length > GRID:
                        stay.append((k, shapely.LineString([along[ends[m]], along[ends[m + 1]]]), q.bounds[1], q.bounds[3]))
            else:
                gone.append(box)
    if not gone:
        return None, stay

    def back(q):
        out = []
        for a, z in q.tolist():
            a = round(a, 6)
            p = at.get((a, z))
            p = along.get(a) if p is None else p
            out.append([*(o + a * t if p is None else p), z])
        return np.array(out)
    return np.array(triangles(face.difference(shapely.union_all(gone)), back, normal)).reshape(-1, 3, 3), stay


def loose_ends(T, z):
    """Where a wall ends in the air at height z: the corners of the model's cut there that an odd number of its lines
    meet at, {(x, y) in grid steps}."""
    T = T[(T[:, :, 2].min(axis=1) < z) & (T[:, :, 2].max(axis=1) > z)]
    if not len(T):
        return set()
    a, b = T, np.roll(T, -1, axis=1)
    on = (a[:, :, 2] > z) != (b[:, :, 2] > z)
    u = (z - a[:, :, 2]) / np.where(on, b[:, :, 2] - a[:, :, 2], 1.0)
    p = np.rint((a[:, :, :2] + (b[:, :, :2] - a[:, :, :2]) * u[:, :, None])[on] / GRID).astype(int).reshape(-1, 2, 2)
    p = p[(p[:, 0] != p[:, 1]).any(axis=1)].reshape(-1, 2)
    q, n = np.unique(p, axis=0, return_counts=True)
    return {tuple(v) for v in q[n % 2 == 1].tolist()}


def stitched(was, T, layers, foot):
    """The faces that close what the cut left open in T: two ends in the air that `was` (the model before) had not,
    within STITCH m of each other or on one side of the region. (A corner of the model's and a cut's beside it round to
    two points of the grid.) Each band of heights is closed on its own."""
    out = []
    for k, (R, z0, z1) in enumerate(layers):
        z0 = foot if k == 0 else z0
        x0, y0, x1, y1 = R.buffer(1.0).bounds
        edge = R.boundary.buffer(2 * NEAR)
        by = (T[:, :, 0].min(axis=1) < x1) & (T[:, :, 0].max(axis=1) > x0) & (T[:, :, 1].min(axis=1) < y1) & (T[:, :, 1].max(axis=1) > y0)
        z = np.unique(np.round(T[by][:, :, 2], 2))
        z = [z0, *z[(z > z0 + BAND) & (z < z1 - BAND)].tolist(), z1]
        z = [z[0]] + [b for a, b in zip(z[:-1], z[1:]) if b - a > BAND or b == z1]
        open_ = {}
        for lo, hi in zip(z[:-1], z[1:]):
            mid = (lo + hi) / 2 + 0.003
            p = np.array(sorted(loose_ends(T, mid) - loose_ends(was, mid)), float).reshape(-1, 2) * GRID
            while len(p) > 1:
                d = np.hypot(*(p[1:] - p[0]).T)
                j = int(np.argmin(d)) + 1
                if d[j - 1] <= STITCH or edge.covers(shapely.LineString([p[0], p[j]])):
                    runs = open_.setdefault((*p[0].tolist(), *p[j].tolist()), [])
                    if runs and runs[-1][1] == lo:
                        runs[-1][1] = hi
                    else:
                        runs.append([lo, hi])
                    p = np.delete(p, j, axis=0)
                p = p[1:]
        for (ax, ay, bx, by_), runs in open_.items():
            for lo, hi in runs:
                q = np.array([[ax, ay, lo], [bx, by_, lo], [bx, by_, hi], [ax, ay, hi]])
                out += [q[[0, 1, 2]], q[[0, 2, 3]]]
    return out


def low_corners(P, eaves):
    """The corners of a model's walls under `eaves` (push()): where its walls stand at the street, without the floor
    left under a cornice."""
    T = P.reshape(-1, 3, 3)
    n, size = normals(T)
    q = T[(np.abs(n[:, 2]) < UPRIGHT * np.maximum(size, 1e-9)) & (T[:, :, 2].min(axis=1) < eaves - GRID)].reshape(-1, 3)
    return q[q[:, 2] < eaves - GRID]


# ---------------------------------------------------------------- the rule
class Walls:
    """`push(P)`: a building's corners (n, 3), three a triangle, with its walls on the survey's outline: (its corners,
    the lowest height a wall of it is set back to, or None where it is as it was). `buildings`: [(polygon, whether it is
    over the ground)] of the survey; `streets`: [(class, polygon)] of the ground's level. `counts` says what became of the models, `log` holds each one changed."""

    def __init__(self, buildings, streets):
        self.solid = _valid([g for g, _ in buildings])
        self.over = np.array([bool(o) for _, o in buildings], bool)
        self.tree = shapely.STRtree(self.solid)
        self.ground = _valid([g for _, g in streets])
        self.street = np.array([c in STREETS for c, _ in streets], bool)
        self.gtree = shapely.STRtree(self.ground)
        self.counts, self.log = Counter(), []

    def around(self, P, plan):
        """(the survey's building there, the open ground beside it under the model, the streets of it), or the reason
        why the model stays."""
        hit = np.sort(self.tree.query(plan, predicate="intersects"))
        solid = shapely.union_all(self.solid[hit]) if len(hit) else shapely.Polygon()
        if solid.intersection(plan).area < 0.05 * plan.area or not len(hit):
            return "no outline"
        rest = plan.difference(solid)
        ask = np.sort(self.gtree.query(rest, predicate="intersects"))
        if not self.street[ask].any():
            return "no street"
        ground = areal(shapely.union_all(self.ground[ask]).intersection(plan))
        if self.over[hit].any() and shapely.union_all(self.solid[hit[self.over[hit]]]).intersection(ground).area > 1.0:
            self.counts["over a street"] += 1
        free = areal(ground.difference(solid))
        if free.area < LEAST * PIECE:
            return "on its outline"
        return solid, free, shapely.union_all(self.ground[ask[self.street[ask]]]).intersection(plan)

    def read(self, f, solid, free, street):
        """Facade f's readings: (s, the depth of the open ground to the survey's building behind it, 0 where there is
        none, whether that ground is a street)."""
        k = int(np.clip(math.ceil(f.long / STEP), 3, READS))
        s = (np.arange(k) + 0.5) * f.long / k
        o = f.a + s[:, None] * f.t
        rays = shapely.linestrings(np.stack([o - f.n * NEAR, o + f.n * RAY], axis=1))
        d = np.zeros(k)
        part, i = shapely.get_parts(shapely.intersection(rays, free), return_index=True)
        ok = shapely.get_num_coordinates(part) > 1
        part, i = part[ok], i[ok]
        if len(part):
            xy, w = shapely.get_coordinates(part, return_index=True)
            v = ((xy - o[i[w]]) * f.n).sum(axis=1)
            lo, hi = np.full(len(part), np.inf), np.full(len(part), -np.inf)
            np.minimum.at(lo, w, v)
            np.maximum.at(hi, w, v)
            at = lo < PLANE + NEAR
            np.maximum.at(d, i[at], hi[at])
        end = o + f.n * (d + NEAR)[:, None]
        hit = (d > NEAR) & shapely.contains_xy(solid, end[:, 0], end[:, 1])
        past = np.flatnonzero((d <= NEAR) | hit)
        d = np.where(hit, d, 0.0)
        # (at the facade's ends a ray passes the building's corner where the next side stands back as well)
        if len(past) and (hit[past[0]] or hit[past[-1]]):
            m = int(PIECE / f.long * k) + 1
            if hit[past[0]] and past[0] <= m:
                d[:past[0]] = d[past[0]]
            if hit[past[-1]] and k - 1 - past[-1] <= m:
                d[past[-1] + 1:] = d[past[-1]]
        mid = o + f.n * np.minimum(d / 2, 0.3)[:, None]
        return s, d, (d > 0) & shapely.contains_xy(street, mid[:, 0], mid[:, 1])

    def runs(self, f, s, d, street, roof, stands, foot):
        """The pieces of facade f that are set back (Facade.runs)."""
        step = f.long / len(s)
        k = 2 * int(round(SMOOTH / step / 2)) + 1
        flat = running_median(d, k)
        if flat.max() < LEAST:
            return []
        # (the lowest roof over the strip that goes, at three depths)
        z = np.fmin.reduce([roof.at(f.a + s[:, None] * f.t + f.n * np.maximum(c * flat, 2 * NEAR)[:, None]) for c in (0.0, 0.5, 1.0)])
        z = running_median(np.where(np.isfinite(z), z, np.nanmin(z) if np.isfinite(z).any() else foot), k)
        least = max(2, int(math.ceil(PIECE / step)))
        cuts = [0]
        for i in np.flatnonzero(np.abs(np.diff(z)) > EAVES_JUMP) + 1:
            if i - cuts[-1] >= least and len(s) - i >= least:
                cuts.append(int(i))
        out = []
        for c0, c1 in zip(cuts, cuts[1:] + [len(s)]):
            for i, j, a, b in pieces(s[c0:c1], flat[c0:c1], least):
                i, j = i + c0, j + c0
                s0, s1 = i * step, j * step
                d0, d1 = max(0.0, a + b * s0), max(0.0, a + b * s1)
                if max(d0, d1) < LEAST or not street[i:j].any() or (d[i:j] > 0).mean() < HALF:
                    continue
                if (d0 + d1) / 2 > DEEP:
                    self.counts["deep pieces"] += 1
                    continue
                if stands.overhang(f, s0, s1):
                    self.counts["overhang pieces"] += 1
                    continue
                top = float(z[i:j].min()) - BELOW
                if top - foot < LOW:
                    self.counts["low pieces"] += 1
                    continue
                out.append((s0, s1, d0, d1, top))
        return out

    def at_street(self, f):
        """Whether the ground before the middle of facade f is a street."""
        p = shapely.Point(f.a + f.t * f.long / 2 - f.n * 0.5)
        return bool(self.street[self.gtree.query(p, predicate="intersects")].any())

    def bays(self, facades, foot):
        """A turret or an oriel: a short side that stands out BAY m more than the house's cornice (the median depth of
        its longer sides; none where they are on the outline, one of them at a street) is free of the street under its
        first floor alone."""
        long = [((d0 + d1) / 2, s1 - s0) for f in facades for s0, s1, d0, d1, _ in f.runs if f.long > BAY_LONG]
        if long:
            d, w = np.array(long).T
            order = np.argsort(d)
            cornice = float(d[order][np.searchsorted(np.cumsum(w[order]), w.sum() / 2)])
        elif any(self.at_street(f) for f in facades if f.long > BAY_LONG):
            cornice = 0.0
        else:                                    # (a narrow front between its neighbours)
            return
        for f in facades:
            if f.long <= BAY_LONG and any((d0 + d1) / 2 > cornice + BAY and top > foot + BAY_FOOT + LEVELS for _, _, d0, d1, top in f.runs):
                f.bay = True
                f.runs = [(s0, s1, d0, d1, min(top, foot + BAY_FOOT)) for s0, s1, d0, d1, top in f.runs]
                self.counts["bay sides"] += 1

    @staticmethod
    def region(ring):
        """What the facades of one ring of the plan take from it: [(polygon, height)]."""
        out, n = [], len(ring)
        for k, f in enumerate(ring):
            for s0, s1, d0, d1, top in f.runs:
                grow = [0.0, 0.0]
                for end, there in ((0, s0 < 1e-6), (1, f.long - s1 < 1e-6)):
                    if not there:
                        continue
                    # (the next facade round the corner, over the plan's short sides between)
                    j, short = k + (1 if end else -1), 0.0
                    while ring[j % n].long < FACADE and j % n != k:
                        short += ring[j % n].long
                        j += 1 if end else -1
                    g = ring[j % n]
                    if g.bay and not f.bay:      # (the wall behind a bay is the house's)
                        continue
                    turn = float(f.t[0] * g.t[1] - f.t[1] * g.t[0]) * (1 if end else -1)
                    own, its = (d1 if end else d0), g.depth(1 - end)
                    c = float(f.t @ g.t)
                    if turn < -0.1:      # (a corner into the house: this strip runs on to the other's)
                        grow[end] = short + its / max(0.3, -turn)
                    elif turn > 0.3 and c > 0:   # (a blunt corner: up to the other's wall)
                        grow[end] = short + own * c / turn
                    else:
                        grow[end] = short
                slope = (d1 - d0) / (s1 - s0)
                u0, u1 = s0 - grow[0], s1 + grow[1]
                q = [(u0, -3 * PLANE), (u1, -3 * PLANE), (u1, max(PLANE, d1 + slope * grow[1])), (u0, max(PLANE, d0 - slope * grow[0]))]
                out.append((shapely.Polygon([f.a + u * f.t + v * f.n for u, v in q]), top))
        return out

    def cuts(self, P, plan, found):
        """The parts of the plan that go, lowest height first: [(region on the grid, z0, z1)]."""
        solid, free, street = found
        foot = float(P[:, 2].min())
        T = P.reshape(-1, 3, 3)
        roof, stands, rings, strips = Roof(T), Stands(T), [], []
        for g in polygons(plan):
            g = shapely.orient_polygons(g).simplify(PLANE)
            for r in (g.exterior, *g.interiors):
                c = shapely.get_coordinates(r)
                ring = [Facade(a, b) for a, b in zip(c[:-1], c[1:])]
                for f in ring:
                    if f.long >= FACADE:
                        f.runs = self.runs(f, *self.read(f, solid, free, street), roof, stands, foot)
                rings.append(ring)
        self.bays([f for ring in rings for f in ring], foot)
        for ring in rings:
            strips += self.region(ring)
        if not strips:
            return []
        tops = []
        for top in sorted({t for _, t in strips}):
            if not tops or top > tops[-1] + LEVELS:
                tops.append(top)
        out, z0 = [], foot
        for top in tops:
            R = shapely.union_all([g for g, t in strips if t >= top])
            R = areal(shapely.intersection(R, plan, grid_size=GRID))
            # (what is left of the plan as a splinter goes too; what goes as one stays)
            left = [q for q in polygons(shapely.difference(plan, R, grid_size=GRID)) if q.area < SPLINTER]
            R = shapely.union_all([q for q in polygons(R) if q.area > 0.1] + left, grid_size=GRID)
            # (a corner beside one of the model's is the model's)
            R = to_corners(R, plan)
            top = round(top / GRID) * GRID
            if R.area > MOST * plan.area:
                self.counts["mostly outside"] += 1
                return []
            if not R.is_empty:
                out.append((R, z0, top))
            z0 = top
        return out

    def push(self, P):
        plan = plan_of(P)
        if plan.is_empty:
            return P, None
        found = self.around(P, plan)
        if isinstance(found, str):
            self.counts[found] += 1
            return P, None
        before = self.counts.total()
        layers = self.cuts(P, plan, found)
        if not layers:
            # (on it where nothing was to go; else the reasons counted say why it stays off it)
            self.counts["on its outline" if self.counts.total() == before else "off its outline, left"] += 1
            return P, None
        T = P.reshape(-1, 3, 3)
        out = self.close(T, plan, layers)
        self.counts["set back"] += 1
        self.log.append({"x": round(float(P[:, 0].mean()), 1), "y": round(float(P[:, 1].mean()), 1), "area": layers[0][0].area,
                         "faces": len(out) - len(T)})
        return out.reshape(-1, 3), layers[0][2]

    @staticmethod
    def close(T, plan, layers):
        """The model's triangles without the `layers` under its eaves, closed with the walls set back and the underside
        of what hangs over them."""
        n, size = normals(T)
        up = (np.abs(n[:, 2]) < UPRIGHT * np.maximum(size, 1e-9)) & (size > 1e-9)
        sides = []
        for R, _, _ in layers:      # (each region's sides within the house, the region on their left)
            c = [shapely.get_coordinates(r) for g in polygons(shapely.orient_polygons(R)) for r in (g.exterior, *g.interiors)]
            s = np.concatenate([np.stack([r[:-1], r[1:]], axis=1) for r in c])
            t = s[:, 1] - s[:, 0]
            out = s.mean(axis=1) + PROBE * np.column_stack([t[:, 1], -t[:, 0]]) / np.maximum(np.hypot(*t.T), 1e-9)[:, None]
            sides.append(s[shapely.contains_xy(plan, out[:, 0], out[:, 1])])
        corners = np.unique(np.concatenate([shapely.get_coordinates(R) for R, _, _ in layers]), axis=0)
        x0, y0, x1, y1 = layers[0][0].buffer(NEAR).bounds
        lo, hi = T.min(axis=1), T.max(axis=1)
        near = (lo[:, 0] < x1) & (hi[:, 0] > x0) & (lo[:, 1] < y1) & (hi[:, 1] > y0) & (lo[:, 2] < layers[-1][2])
        keep, new, foot, stay = np.ones(len(T), bool), [], np.inf, [[] for _ in layers]
        for wall in walls_of(T, up):
            if near[wall].any():
                left, stands = cut_wall(T[wall], layers, corners, plan)
                for k, *g in stands:
                    stay[k].append(g)
                if left is not None:
                    keep[wall] = False
                    new += list(left)
                    foot = min(float(lo[wall, 2].min()), foot)
        if not math.isfinite(foot):
            return T
        faces = {}
        for k, (R, z0, z1) in enumerate(layers):
            # (a wall on each side within the house, at the heights where none of the model's stands)
            lines = np.array([g for g, _, _ in stay[k]], object)
            for a, b in sides[k]:
                on = np.flatnonzero(shapely.distance(shapely.points((a + b) / 2), lines) <= NEAR) if len(lines) else ()
                z = foot if k == 0 else z0
                for low, high in sorted(stay[k][i][1:] for i in on) + [[z1, z1]]:
                    if low - z > GRID:
                        faces.setdefault((*a.tolist(), *b.tolist()), []).append((z, low))
                    z = max(z, high)
            over = layers[k + 1][0] if k + 1 < len(layers) else shapely.Polygon()
            under = shapely.difference(R, over, grid_size=GRID)
            new += triangles(under, lambda q, z=z1: np.column_stack([q, np.full(len(q), z)]), np.array([0.0, 0.0, -1.0]))
        for (ax, ay, bx, by), zs in faces.items():
            run = []
            for z0, z1 in zs:      # (a side the layers share is one face)
                if run and abs(run[-1][1] - z0) < 1e-6:
                    run[-1] = (run[-1][0], z1)
                else:
                    run.append((z0, z1))
            for z0, z1 in run:     # (the face looks to the left of a -> b)
                p = np.array([[ax, ay, z0], [bx, by, z0], [bx, by, z1], [ax, ay, z1]])
                new += [p[[1, 0, 3]], p[[1, 3, 2]]]
        out = np.concatenate([T[keep], np.array(new).reshape(-1, 3, 3)])
        more = stitched(T, out, layers, foot)
        return np.concatenate([out, np.array(more)]) if more else out
