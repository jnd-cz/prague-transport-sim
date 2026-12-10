# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's trees as they are drawn, decided in the build (#31, #715 stage D; the rules of src/trees.js, #649, which a
line's world applies at every load): which of the register's trees stand, where, and each one's crown.

Used by tools/tile_objects.py; no command of its own.

**The rules** (src/trees.js, in its order):
- one plant per CELL m cell;
- a sample along a tree row (kind 4) within ROW_DUP m of a register tree is that tree again; one on a carriageway or a
  parking lot (the survey's class in the tiles' ground) moves to the nearest other ground within ROW_SNAP m, else it
  goes;
- a plant under a roof (a building's or a bridge model's, 1 m over its ground) goes;
- a bush or a container within TRACK_MIN m of a track goes; so does a tree;
- a tree's crown is narrowed, by 15 % a step, until neither its rim nor its half rim is under a roof higher than its
  bottom; one that does not fit at CROWN_MIN m goes;
- a crown that reaches into the trams' band (TRAM_BAND m from a track) starts WIRE_CLEAR m over the rail there, on a
  bare trunk, taller (LIFT_TALL) and wider (LIFT_WIDE).

And one of the build's own (`thin`, the maintainer, 2026-12-10): two trees stand no nearer than APART of the larger
one's crown radius, the register's before a row's before a wood's; bushes and containers stand together as they are.

**A wood's trees** (wood_trees(), #1145): the register covers streets and parks, not woods, and a line's world filled
OSM's woods itself (src/trees.js: a tree per 90 m2 of a wood's ring, 400 a wood at most, at random places of its
box). Here each wood gets the same number, min(WOOD_MOST, area / WOOD_AREA), on a grid of that spacing over the
city's frame, each tree at its cell's own place (by_place): the same trees whichever tile is built and at every build.
A wood's tree keeps WOOD_TRACK m from a track and goes under a roof; its size and crown are the other trees'. Kind 5.

**A tree's size** is by its place, PLACE[0] to PLACE[1] of the unit tree (a hash of its place: the same at every
build), or the height IPR's surface model reads for it where that is more: the highest of the model within CANOPY m
of the trunk over the ground there, where between H_MIN and H_MAX m. A crown's top stands 9.04 m over the ground at
size 1 (src/trees.js: 5.4 k + 1.4 CROWN k), so the rule's trees are 10 to 15 m tall with crowns 3.1 to 4.9 m in radius.

The model alone made the trees too small (maintainer, 2026-12-07, against a street view of Vinohradská by the stop
Vinice: limes about 14 m tall, their crowns touching). It is photogrammetry from aerial images and holds a crown as a
spike: at the 21 trees by that stop it reads 6.5 m at the median within 3 m of the trunk, and its height falls under
half within 0.5 m of the trunk's place; on 6,000 register trees it reads under 3 m for 40 %. So it can raise a tree,
not lower one. The page's rule before was 0.75 to 1.35 (6.8 to 12.2 m).

**A record:** a tree [x, y, kind, z, bottom, top, radius] (kind 0 deciduous, 1 conifer, 4 a row's sample, 5 a wood's; bottom and
top of the crown over z, m); a bush or a container [x, y, kind, z, size] (kind 2, 3).
"""
import hashlib
import math
from collections import Counter

import numpy as np

CROWN = 2.6        # m: a crown's radius at size 1 (x 1.1 wide, x 1.4 tall)
TRACK_MIN = 2.2    # m from a track's centre: the T3's half width and about 1 m
TRAM_BAND = 1.6    # m from a track's centre a crown under the wire stays out of
WIRE_CLEAR = 6.5   # m over the rail: a crown in the trams' band keeps its underside above this
LIFT_TALL = 1.6
LIFT_WIDE = 1.2
CROWN_MIN = 0.8    # m: the narrowest crown radius next to a facade
ROW_DUP = 4.0      # m: a row sample this near a register tree is that tree
ROW_SNAP = 5.0     # m: how far a row sample on a carriageway may move off it
CELL = 1.5         # m: one plant per cell
APART = 0.5        # of the larger crown's radius: two trees' trunks stand no nearer (`thin`: 2.1 m at the median crown)
ROOF_CELL = 4.0    # m: the roofs' grid
TOP_AT_1 = 5.4 + 1.4 * CROWN   # m: a crown's top over the ground at size 1
CANOPY = 3.0       # m round the trunk the surface model is read (at half of it too)
PLACE = (1.1, 1.7)  # the sizes a tree takes by its place
H_MIN, H_MAX = 3.0, 35.0       # m: a height the model gives a tree
K_MAX = 3.0        # the largest size a height may give (27 m to the crown's top)
ROADS = ("road", "parking")
WOOD = 5           # the kind of a wood's tree
WOOD_AREA = 90.0   # m2 of a wood to a tree
WOOD_MOST = 400    # trees a wood at most (a large wood stands thinner)
WOOD_TRACK = 6.0   # m from a track's centre a wood's tree keeps


def by_place(x, y, salt=""):
    """0..1, the same for a place at every build (`salt`: another number for the same place)."""
    h = hashlib.blake2b(f"{round(x * 10)},{round(y * 10)}{salt}".encode(), digest_size=4).digest()
    return int.from_bytes(h, "big") / 2 ** 32


def wood_trees(rings):
    """[[x, y, WOOD]]: the trees of OSM's woods (`rings`: each a wood's outline, [[x, y]]), min(WOOD_MOST, area /
    WOOD_AREA) a wood on a grid of that spacing laid over the city's frame, one at its own place in each cell whose
    place lies in the wood. A wood under WOOD_AREA has none."""
    out = []
    for ring in rings:
        P = np.asarray(ring, float)[:, :2]
        if len(P) < 3:
            continue
        x, y = P[:, 0], P[:, 1]
        area = abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2
        n = min(WOOD_MOST, int(area // WOOD_AREA))
        if n < 1:
            continue
        g = math.sqrt(area / n)
        ya, xb, yb = y, np.roll(x, -1), np.roll(y, -1)
        for i in range(math.floor(x.min() / g), math.floor(x.max() / g) + 1):
            for j in range(math.floor(y.min() / g), math.floor(y.max() / g) + 1):
                px, py = (i + by_place(i * g, j * g, "u")) * g, (j + by_place(i * g, j * g, "v")) * g
                # (inside: an odd number of the ring's edges crossed going east)
                cross = ((ya > py) != (yb > py)) & (px < (xb - x) * (py - ya) / np.where(yb == ya, 1.0, yb - ya) + x)
                if int(cross.sum()) % 2:
                    out.append([round(px, 2), round(py, 2), WOOD])
    return out


class Roofs:
    """The roofs over a point (src/buildings.js roofIndex): the triangles of the placed buildings that are not walls,
    in a ROOF_CELL grid; `over(x, y)` the highest over the point, or None."""
    def __init__(self, buildings):
        tris = []
        for P in buildings:
            A, B, C = P[0::3], P[1::3], P[2::3]
            area = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
            m = np.abs(area) >= 0.5     # (walls, upright, and slivers left out)
            if m.any():
                tris.append(np.concatenate([A[m], B[m], C[m]], axis=1))
        self.t = np.concatenate(tris) if tris else np.zeros((0, 9))
        self.grid = {}
        if len(self.t):
            xs, ys = self.t[:, 0::3], self.t[:, 1::3]
            x0, x1 = np.floor(xs.min(1) / ROOF_CELL).astype(int), np.floor(xs.max(1) / ROOF_CELL).astype(int)
            y0, y1 = np.floor(ys.min(1) / ROOF_CELL).astype(int), np.floor(ys.max(1) / ROOF_CELL).astype(int)
            for i, (a, b, c, d) in enumerate(zip(x0.tolist(), x1.tolist(), y0.tolist(), y1.tolist())):
                for ix in range(a, b + 1):
                    for iy in range(c, d + 1):
                        self.grid.setdefault((ix, iy), []).append(i)
            self.grid = {k: np.asarray(v) for k, v in self.grid.items()}

    def over(self, x, y):
        idx = self.grid.get((math.floor(x / ROOF_CELL), math.floor(y / ROOF_CELL)))
        if idx is None:
            return None
        t = self.t[idx]
        d = (t[:, 4] - t[:, 7]) * (t[:, 0] - t[:, 6]) + (t[:, 6] - t[:, 3]) * (t[:, 1] - t[:, 7])
        with np.errstate(invalid="ignore", divide="ignore"):
            w1 = ((t[:, 4] - t[:, 7]) * (x - t[:, 6]) + (t[:, 6] - t[:, 3]) * (y - t[:, 7])) / d
            w2 = ((t[:, 7] - t[:, 1]) * (x - t[:, 6]) + (t[:, 0] - t[:, 6]) * (y - t[:, 7])) / d
        ok = (d != 0) & (w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1)
        if not ok.any():
            return None
        z = w1 * t[:, 2] + w2 * t[:, 5] + (1 - w1 - w2) * t[:, 8]
        return float(z[ok].max())

    def under(self, x, y, z):
        h = self.over(x, y)
        return h is not None and h > z


class Tracks:
    """The city's tracks for the trees: `dist(x, y)` to the nearest (inf past REACH), `rail(x, y)` the top of rail
    there within 10 m, or None: the highest of the tracks within 10 m that lie at the nearest one's level (within SAME
    m of it), so a crown over one track of a pair clears the wire of both (three crowns on line 23 stood 6.3 m over
    the far track of a pair 0.16-0.19 m higher than the near one, #1145). `lines`: shapely lines, an edge each; `z`: an
    edge's heights (m) every `step` m, or None."""
    REACH = 30.0
    SAME = 1.0

    def __init__(self, lines, z=None, step=2.0):
        import shapely
        self.sh, self.lines, self.z, self.step = shapely, lines, z, step
        self.tree = shapely.STRtree(lines)

    def _near(self, x, y, reach):
        p = self.sh.Point(x, y)
        best = None
        for j in self.tree.query(p.buffer(reach)).tolist():
            d = self.lines[j].distance(p)
            if d <= reach and (best is None or d < best[0]):
                best = (d, j, p)
        return best

    def dist(self, x, y):
        n = self._near(x, y, self.REACH)
        return n[0] if n else math.inf

    def _rail(self, j, p):
        zz = self.z[j]
        if not zz:
            return None
        f = min(len(zz) - 1, self.lines[j].project(p) / self.step)
        i = min(int(f), len(zz) - 1)
        a, b = zz[i], zz[min(i + 1, len(zz) - 1)]
        return None if a is None or b is None else a + (b - a) * (f - i)

    def rail(self, x, y):
        n = self._near(x, y, 10.0)
        if not n or self.z is None:
            return None
        z = self._rail(n[1], n[2])
        if z is None:
            return None
        for j in self.tree.query(n[2].buffer(10.0)).tolist():
            if j != n[1] and self.lines[j].distance(n[2]) <= 10.0:
                o = self._rail(j, n[2])
                if o is not None and z < o <= z + self.SAME:
                    z = max(z, o)
        return z


def plant(trees, ground, roofs, tracks, surface=None, canopy=None):
    """The records of the trees that stand, and a count by what became of each.
    `trees`: [[x, y, kind]]; `ground(xs, ys)`: heights (NaN off the tiles); `roofs`: Roofs; `tracks`: Tracks;
    `surface(x, y)`: the survey's class of the ground there ('' none); `canopy(xs, ys, zs)`: the surface model's height
    over the ground round each point (NaN none)."""
    log = Counter()
    on_road = (lambda x, y: surface(x, y) in ROADS) if surface else (lambda x, y: False)
    reg = {}
    for x, y, *k in trees:
        if (k[0] if k else 0) <= 1:
            reg.setdefault((math.floor(x / ROW_DUP), math.floor(y / ROW_DUP)), []).append((x, y))

    def near_reg(x, y):
        i0, j0 = math.floor(x / ROW_DUP), math.floor(y / ROW_DUP)
        return any(math.hypot(a - x, b - y) < ROW_DUP for i in (i0 - 1, i0, i0 + 1) for j in (j0 - 1, j0, j0 + 1)
                   for a, b in reg.get((i, j), ()))

    def off_road(x, y):
        rad = 0.5
        while rad <= ROW_SNAP:
            for a in range(16):
                cx, cy = math.cos(a * math.pi / 8), math.sin(a * math.pi / 8)
                if on_road(x + cx * rad, y + cy * rad):
                    continue
                f = rad if on_road(x + cx * (rad + 1), y + cy * (rad + 1)) else rad + 1
                return x + cx * f, y + cy * f
            rad += 0.5
        return None

    # where each stands, after the rows' rules
    seen, kept = set(), []
    for x, y, *k in trees:
        kind = k[0] if k else 0
        if kind == 4:
            if near_reg(x, y):
                log["row sample of a register tree"] += 1
                continue
            if on_road(x, y):
                o = off_road(x, y)
                if not o:
                    log["row sample on a carriageway"] += 1
                    continue
                x, y = o
                log["row sample moved off a carriageway"] += 1
                if near_reg(x, y):
                    log["row sample of a register tree"] += 1
                    continue
        cell = (round(x / CELL), round(y / CELL))
        if cell in seen:
            log["a second plant in its cell"] += 1
            continue
        seen.add(cell)
        kept.append((x, y, kind))
    if not kept:
        return [], log
    X, Y = np.array([t[0] for t in kept]), np.array([t[1] for t in kept])
    Z = ground(X, Y)
    H = canopy(X, Y, Z) if canopy else np.full(len(kept), np.nan)

    def fit(x, y, bottom, R):
        w = 1.0
        while R * w >= CROWN_MIN:
            if not any(roofs.under(x + math.cos(a * math.pi / 4) * R * w * f, y + math.sin(a * math.pi / 4) * R * w * f, bottom)
                       for f in (1, 0.5) for a in range(8)):
                return w
            w *= 0.85
        return 0.0

    out, said = [], {}   # (said: a tree's place in `out` -> what the log says of it, once it is known to stand: `thin`)
    for (x, y, kind), z, h in zip(kept, Z.tolist(), H.tolist()):
        if not math.isfinite(z):
            log["off the tiles' ground"] += 1
            continue
        if roofs.under(x, y, z + 1):
            log["under a roof"] += 1
            continue
        d = tracks.dist(x, y)
        if kind in (2, 3):
            if d < TRACK_MIN:
                log["a bush on a track"] += 1
                continue
            out.append([round(x, 2), round(y, 2), kind, round(z, 2), round(0.8 + by_place(x, y) * 0.6, 2)])
            log["bushes and containers"] += 1
            continue
        if d < (WOOD_TRACK if kind == WOOD else TRACK_MIN):
            log["a wood's tree by a track" if kind == WOOD else "on a track"] += 1
            continue
        k = PLACE[0] + by_place(x, y) * (PLACE[1] - PLACE[0])
        measured = math.isfinite(h) and H_MIN <= h <= H_MAX and min(K_MAX, h / TOP_AT_1) > k
        if measured:
            k = min(K_MAX, h / TOP_AT_1)
        R, half = CROWN * 1.1 * k, CROWN * 1.4 * k
        b = 5.4 * k - half
        w = fit(x, y, z + b, R)
        keys = []
        if w and d - R * w < TRAM_BAND:
            rail = tracks.rail(x, y)
            rail = z if rail is None else rail
            if rail + WIRE_CLEAR - z > b:
                b, half, R = rail + WIRE_CLEAR - z, half * LIFT_TALL, R * LIFT_WIDE
                w = fit(x, y, z + b, R)
                if w:
                    keys.append("lifted over the wire")
        if not w:
            log["no room at a facade"] += 1
            continue
        if w < 1:
            keys.append("narrowed at a facade")
        keys.append("trees raised to the model's height" if measured else "trees by their place")
        if kind == WOOD:
            keys.append("a wood's trees")
        said[len(out)] = keys
        out.append([round(x, 2), round(y, 2), kind, round(z, 2), round(b, 2), round(b + 2 * half, 2), round(R * w, 2)])
    gone = thin(out, said)
    for i, keys in said.items():
        for key in ([f"{'a wood' if out[i][2] == WOOD else 'a row' if out[i][2] == 4 else 'the register'}'s tree too near another"]
                    if i in gone else keys):
            log[key] += 1
    return [r for i, r in enumerate(out) if i not in gone], log


def thin(recs, trees):
    """The places in `recs` of the trees that stand too near another: of two trees with their trunks nearer than
    APART of the larger one's crown radius, one goes (a larger tree needs more room; bushes and containers stand
    together as they are, the maintainer, 2026-12-10). The register's trees stay before a row's samples and those
    before a wood's, a larger crown before a smaller; `trees`: the places of the trees among `recs`.

    One plant a CELL was the only rule: a grid, so two trees 0.3 m apart on two sides of a cell's line both stood, and
    a wood's trees were put in with no look at the register's or at each other (data 2026-12-09a: 874 pairs of plants
    under 1 m, 5,047 under 2 m; IPR's register itself holds a tree in several records since its new publication, 94,232
    pairs of its tree records on one spot, which the cell rule takes out, and more a few decimetres apart). On that
    data's 102,847 trees (crown radius 4.1 m at the median, 3.3 to 5.1 m for eight in ten): 4,276 go (4.2 %: 3,133 of
    the register's, 12 rows' samples, 1,131 of the woods'), the tree pairs under 2 m fall from 3,335 to 128 and the
    trees with another within 2 m from 6,060 to 251. At 0.4 of the radius 2,536 would go and 795 pairs stay; at 0.6,
    6,325 and 39."""
    rank = {0: 0, 1: 0, 4: 1, WOOD: 2}
    order = sorted(trees, key=lambda i: (rank.get(recs[i][2], 3), -recs[i][6], recs[i][0], recs[i][1]))
    if not order:
        return set()
    cell = APART * max(recs[i][6] for i in order) or 1.0
    grid, gone = {}, set()
    for i in order:
        x, y, r = recs[i][0], recs[i][1], recs[i][6]
        ci, cj = math.floor(x / cell), math.floor(y / cell)
        if any(math.hypot(x - qx, y - qy) < APART * max(r, qr) for a in (ci - 1, ci, ci + 1) for b in (cj - 1, cj, cj + 1)
               for qx, qy, qr in grid.get((a, b), ())):
            gone.add(i)
            continue
        grid.setdefault((ci, cj), []).append((x, y, r))
    return gone
