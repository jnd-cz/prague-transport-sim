# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track pattern in a tile's ground: its borders as edges of the triangles, and each triangle's place on its track (#1407).

    python -P -E tools/track_pattern.py e-1478_n-2084 ...            # those tiles' published ground with the pattern, into reports/track-pattern/
    python -P -E tools/track_pattern.py e-1478_n-2084 --out DIR      # into DIR (files as data/tiles/ has them)

The ground's build (tools/city_ground.py build_block) calls cut() on a block's mesh and section() on each tile as it is encoded; the command does the
same to published tiles, for a trial. Decision: docs/decisions/2026-12-23-track-surface.md.

**What is drawn how.** A triangle's kind says which rows of stones, joints or sleepers it shows:

- on a bed with a style of its own, the rows of the track it belongs to (tools/track_frame.py Frame.near); setts laid as a junction's are a layer of their own;
- in a junction's area, on every bed with a style and on the street between them, one field of setts: the rows of Frame.field, and a course of stones along
  each rail that comes within REACH m, two at the most;
- elsewhere nothing: a bed in asphalt is the road's surface (#1409).

**The borders** between kinds are lines (borders(): the areas' outlines, and where whose() changes, found on a LATTICE m grid and by halving) and are cut into the
triangles they cross (cut()). A new corner lies on the triangle it is cut from, so **no height changes**; both triangles at an edge get the corner. A piece thinner than THIN m
goes with its neighbour, so a border that runs along an edge joins it. Where a track bends so that a straight side would leave its frame by more than BEND m, the side is halved.
A side on a tile's border is cut only for what lies at it, so two tiles built in two blocks have the same corners there (halve()).

**The section** at the end of a tile's ground blob (`track` in its layout: {format, kinds, runs, places, bytes}; varints as the rest of the blob, ground_mesh.varints):

1. the kinds: per kind its mode (PLAIN, JUNCTION, AREA), its rows' run, and for AREA its two rails, each 2 x run + 1 for the left rail, + 0 for the right, all + 1 with 0 for none.
   Runs are numbered within the tile. Kind 0, no pattern, is not listed;
2. per class of CLASSES that the tile has, its triangles' kinds in the file's order, as (kind, count);
3. the places: (d, s) in mm of each vertex on each run that a triangle of it needs, in the order the triangles ask for them (walk()), each as the difference from predict(). s is less
   by a multiple of 12 m, a whole number of every layer's repeat.

A reader that does not know the section ignores it. FORMAT is its own: the container's version stays.
"""
import argparse
import json
import math
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import ground_mesh as gm  # noqa: E402
from geo import ORIGIN, TILE  # noqa: E402
import track_frame  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "track-pattern")
FORMAT = 1
PLAIN, JUNCTION, AREA = 1, 2, 3
CLASSES = ("survey", "bed", "wall")                # (the classes with a kind, in the section's order)
STREET = ("road", "parking", "tram", "cycle")      # the survey's draw names of the page's street (src/groundDraw.js DTM_KIND)
PATTERNED = ("grass", "ballast", "panels")         # beds with a layer of their own that is the same in a junction's setts
NONE_, BED, SETTS, ROAD = 0, 1, 2, 3               # a triangle's material: no pattern; PATTERNED; setts; asphalt or street (setts in an area alone)
LATTICE = 0.25     # m: the grid the borders are looked for on (it divides the tile)
BLOCK = 20         # cells a side looked at together
HALVINGS = 8       # of a cell's side: to a mm
SMOOTH = 0.012     # m: a border's line may be simplified by
THIN = 0.03        # m: a piece thinner goes with its neighbour; a new corner this near another is that one
MEET = 10          # mm: two corners inside a triangle this near are one
SLIDE = 6         # mm: a corner on a side may be put this far along it from where the border crosses
BEND = 0.03        # m: a side leaves its track's frame by this at the most
REACH = 0.30       # m from a rail within which its course of stones or its casting is drawn (src/trackSurface.js COURSE, PLATE)
PIECE = 1.0        # m: a triangle with more than two rails in reach is halved down to this
NO_LABEL, IN_AREA = -1, 1 << 40


def materials(cls, draw):
    """Each triangle's material by its class (ground_mesh.CLASS_IDS) and draw name; a wall's is that of what it is drawn as."""
    out = np.zeros(len(cls), np.int8)
    name = np.asarray(draw, object).astype(str)
    beds = {**{s: BED for s in PATTERNED}, "setts": SETTS, "embedded": ROAD}
    for c, table in (("bed", beds), ("survey", {s: ROAD for s in STREET}),
                     ("wall", {**{f"bed:{s}": m for s, m in beds.items()}, **{f"survey:{s}": ROAD for s in STREET}})):
        of = np.asarray(cls) == gm.CLASS_IDS[c]
        for n in np.unique(name[of]).tolist() if of.any() else []:
            if n in table:
                out[of & (name == n)] = table[n]
    return out


class Pattern:
    """The frame and the junctions' areas round a box (x0, y0, x1, y1), and whose a place is by its material."""

    def __init__(self, frame, areas, box):
        self.frame, self.box = frame, box
        self.areas = [shapely.normalize(a) for a in areas if a.intersects(shapely.box(*box))]
        self.areas.sort(key=lambda a: a.bounds)
        self.tree = shapely.STRtree(self.areas)

    @classmethod
    def read(cls, box, root=ROOT):
        """None without data/city.trackframe.json: the tiles then have no pattern, as before #1407."""
        x0, y0, x1, y1 = box
        r = track_frame.FIELD + track_frame.OWN + 1
        frame, areas = track_frame.Frame.read(root, (x0 - r, y0 - r, x1 + r, y1 + r))
        return frame and cls(frame, areas, box)

    def inside(self, x, y):
        out = np.zeros(len(x), bool)
        if len(self.areas) and len(x):
            out[self.tree.query(shapely.points(x, y), predicate="intersects")[0]] = True
        return out

    def whose(self, mat, x, y):
        """The label of places of these materials: IN_AREA + the run of its rows, 2 x its track's run (+ 1 in setts of a junction), or NO_LABEL."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        mat = np.broadcast_to(mat, x.shape)
        out = np.full(len(x), NO_LABEL, np.int64)
        i = np.flatnonzero(mat != NONE_)
        i = i[self.inside(x[i], y[i])]
        f = self.frame.field(x[i], y[i])
        out[i] = np.where(f >= 0, IN_AREA + f, NO_LABEL)
        rest = np.ones(len(x), bool)
        rest[i] = False
        i = np.flatnonzero(rest & ((mat == BED) | (mat == SETTS)))
        own = self.frame.near(x[i], y[i])[1]
        out[i] = np.where((mat[i] == BED) & (own >= 0), own & ~1, own)
        return out


# ---------------------------------------------------------------- the borders
def lattice_lines(of, cells, x0, y0, h=LATTICE):
    """The lines along which of(x, y) (integers) changes, inside the cells [(i, j)] of the grid of h m from (x0, y0): (n, 2, 2) segments whose ends
    meet exactly. A cell is two triangles; where three values meet in one, three segments from its middle."""
    if not len(cells):
        return np.zeros((0, 2, 2))
    W = 1 << 20
    node = lambda i, j: i * W + j  # noqa: E731
    i, j = np.asarray(cells, np.int64).T
    a, b, c, d = node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1)
    T = np.concatenate([np.column_stack([a, b, c]), np.column_stack([a, c, d])])
    nodes, T = np.unique(T, return_inverse=True)
    T = T.reshape(-1, 3)
    P = np.column_stack([x0 + (nodes // W) * h, y0 + (nodes % W) * h])
    v = of(P[:, 0], P[:, 1])
    T = T[(v[T[:, 0]] != v[T[:, 1]]) | (v[T[:, 1]] != v[T[:, 2]])]
    if not len(T):
        return np.zeros((0, 2, 2))
    E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [0, 2]]]), 1)
    E, at = np.unique(E, axis=0, return_inverse=True)
    at = at.reshape(3, -1).T
    cut = np.flatnonzero(v[E[:, 0]] != v[E[:, 1]])
    A, D = P[E[cut, 0]], P[E[cut, 1]] - P[E[cut, 0]]
    lo, hi, first = np.zeros(len(cut)), np.ones(len(cut)), v[E[cut, 0]]
    for _ in range(HALVINGS):
        t = (lo + hi) / 2
        same = of(A[:, 0] + D[:, 0] * t, A[:, 1] + D[:, 1] * t) == first
        lo, hi = np.where(same, t, lo), np.where(same, hi, t)
    X = np.full((len(E), 2), np.nan)
    X[cut] = A + D * ((lo + hi) / 2)[:, None]
    on = ~np.isnan(X[at][:, :, 0])
    two, three = on.sum(1) == 2, on.sum(1) == 3
    k = np.argsort(~on[two], axis=1, kind="stable")[:, :2]
    out = [np.take_along_axis(X[at[two]], k[:, :, None], 1)]
    if three.any():
        q = X[at[three]]
        m = q.mean(1)
        out += [np.stack([q[:, n], m], 1) for n in range(3)]
    return np.concatenate(out)


def joined_lines(segs):
    """Segments whose ends meet, as lines from fork to fork, simplified by SMOOTH m: (n, 2, 2) segments."""
    if not len(segs):
        return np.zeros((0, 2, 2))
    segs = segs[(segs[:, 0] != segs[:, 1]).any(1)]
    flip = (segs[:, 0, 0] > segs[:, 1, 0]) | ((segs[:, 0, 0] == segs[:, 1, 0]) & (segs[:, 0, 1] > segs[:, 1, 1]))
    segs = np.where(flip[:, None, None], segs[:, ::-1], segs)
    segs = segs[np.lexsort((segs[:, 1, 1], segs[:, 1, 0], segs[:, 0, 1], segs[:, 0, 0]))]
    lines = shapely.get_parts(shapely.line_merge(shapely.multilinestrings(shapely.linestrings(segs))))
    return segments_of(shapely.simplify(lines, SMOOTH, preserve_topology=False))


def segments_of(lines):
    xy, k = shapely.get_coordinates(lines, return_index=True)
    on = np.flatnonzero(k[1:] == k[:-1])
    out = np.stack([xy[on], xy[on + 1]], 1) if len(on) else np.zeros((0, 2, 2))
    return out[(out[:, 0] != out[:, 1]).any(1)]


def outline_lines(areas, tile, ox, oy):
    """The areas' outlines, each side cut where it crosses a tile's border (x + ox or y + oy a multiple of tile): at the same point whichever tile asks."""
    segs = segments_of([r for a in areas for r in (a.exterior, *a.interiors)])
    out = []
    for p, q in segs.tolist():
        ts = [0.0, 1.0]
        for k in (0, 1):
            if q[k] != p[k]:
                lo, hi = sorted((p[k], q[k]))
                o = (ox, oy)[k]
                for g in range(math.ceil((lo + o) / tile), math.floor((hi + o) / tile) + 1):
                    ts.append((g * tile - o - p[k]) / (q[k] - p[k]))
        ts = sorted({t for t in ts if 0 <= t <= 1})
        at = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in ts]
        at[0], at[-1] = tuple(p), tuple(q)
        out += [[a, b] for a, b in zip(at, at[1:]) if a != b]
    return np.array(out).reshape(-1, 2, 2)


def borders(pat, V, F, mat, tile=gm.TILE):
    """The segments the triangles of these materials are to be cut along, over the pattern's box, tile by tile."""
    from geo import ORIGIN
    use = np.flatnonzero(mat != NONE_)
    if not len(use):
        return np.zeros((0, 2, 2))
    P = V[F[use]][:, :, :2] / gm.Q
    lo, hi = P.min(1), P.max(1)
    B = BLOCK * LATTICE
    per = round(tile / B)
    # (the blocks of cells each triangle's box reaches, those of the box asked for)
    blocks = {}
    ox, oy = ORIGIN[0] % tile, ORIGIN[1] % tile     # (the tiles' corners in the city's frame: multiples of the tile less the origin)
    x0, y0, x1, y1 = pat.box
    bi0, bj0 = np.floor((np.maximum(lo, (x0, y0)) + (ox, oy)) / B).astype(int).T
    bi1, bj1 = np.floor((np.minimum(hi, (x1, y1)) + (ox, oy)) / B).astype(int).T
    bed = (mat[use] == BED) | (mat[use] == SETTS)
    for a, b, c, d, isbed in zip(bi0.tolist(), bi1.tolist(), bj0.tolist(), bj1.tolist(), bed.tolist()):
        for i in range(a, b + 1):
            for j in range(c, d + 1):
                blocks[(i, j)] = blocks.get((i, j), False) or isbed
    if not blocks:
        return np.zeros((0, 2, 2))
    keys = np.array(sorted(blocks), int).reshape(-1, 2)
    isbed = np.array([blocks[tuple(k)] for k in keys.tolist()])
    cx, cy = (keys[:, 0] + 0.5) * B - ox, (keys[:, 1] + 0.5) * B - oy
    half = B / 2 * math.sqrt(2)
    # the blocks with rows of two runs, or an end of a junction's setts
    fr = pat.frame
    pi, _, _ = fr.by_run(cx, cy, track_frame.OWN + half)
    runs = np.bincount(pi, minlength=len(keys))
    ends = np.zeros(len(keys), bool)
    k, _ = fr.near(cx, cy)
    pj, kj, _, _ = fr.S.pairs(cx, cy, track_frame.OWN + half)
    if len(pj):
        np.logical_or.at(ends, pj, fr.in_junction[fr.S.edge[kj]])
    own = isbed & ((runs > 1) | ends)
    reach = np.zeros(len(keys), bool)
    if pat.areas:
        sq = shapely.box(cx - B / 2, cy - B / 2, cx + B / 2, cy + B / 2)
        reach[pat.tree.query(sq, predicate="intersects")[0]] = True
    out = [outline_lines(pat.areas, tile, ox, oy)] if reach.any() else []
    cell = np.stack(np.meshgrid(np.arange(BLOCK), np.arange(BLOCK), indexing="ij"), -1).reshape(-1, 2)
    who = keys // per
    for t in np.unique(who, axis=0).tolist():
        here = (who == t).all(1)
        tx, ty = t[0] * tile - ox, t[1] * tile - oy
        for blocks_, of in ((here & own, lambda x, y: fr.near(x, y)[1]), (here & reach, fr.field)):
            q = keys[blocks_] - np.array(t) * per
            cells = (q[:, None] * BLOCK + cell[None]).reshape(-1, 2)
            out.append(joined_lines(lattice_lines(of, cells, tx, ty)))
    return np.concatenate(out) if out else np.zeros((0, 2, 2))


# ---------------------------------------------------------------- the cut
class Mesh:
    """A mesh being cut: V (n, 3) mm, F, and from[t], the triangle of the first mesh t is a piece of."""

    def __init__(self, V, F):
        self.V, self.more, self.F, self.of = np.asarray(V, np.int64), [], np.asarray(F, np.int64), np.arange(len(F))

    def add(self, x, y, z):
        """A new vertex at x, y, z mm (rounded): its id."""
        self.more.append((math.floor(x + 0.5), math.floor(y + 0.5), math.floor(z + 0.5)))
        return len(self.V) + len(self.more) - 1

    def on_side(self, v, w, u):
        """A new vertex on the side from v to w, u of its length from v, or up to SLIDE mm along from there: where a whole mm lies nearest to the side. Rounded where it
        falls it would lie up to 0.7 mm beside the side, and a bank of 36 cm on 5 mm, as kerbs and beds have here and there, then stood 23 mm higher or lower at a place."""
        a, b = sorted((self.at(v).tolist(), self.at(w).tolist()))      # (the same from both ends, and in both blocks)
        if a != self.at(v).tolist():
            u = 1 - u
        dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        l2 = dx * dx + dy * dy
        if not l2:
            return self.add(a[0], a[1], a[2] + u * dz)
        k, m = (0, 1) if abs(dx) >= abs(dy) else (1, 0)
        d, best = (dx, dy), None
        mid = a[k] + u * d[k]
        for q in range(math.ceil(mid - SLIDE), math.floor(mid + SLIDE) + 1):
            t = (q - a[k]) / d[k]
            if not 0 < t < 1:
                continue
            c = [0, 0]
            c[k], c[m] = q, math.floor(a[m] + t * d[m] + 0.5)
            off = abs((c[0] - a[0]) * dy - (c[1] - a[1]) * dx) / math.sqrt(l2)
            got = (round(off, 2), abs(q - mid), c)
            if best is None or got < best:
                best = got
        if best is None:
            return self.add(a[0] + u * dx, a[1] + u * dy, a[2] + u * dz)
        x, y = best[2]
        return self.add(x, y, a[2] + ((x - a[0]) * dx + (y - a[1]) * dy) / l2 * dz)

    def at(self, v):
        return self.V[v] if v < len(self.V) else np.array(self.more[v - len(self.V)])

    def settle(self):
        if self.more:
            self.V, self.more = np.vstack([self.V, np.array(self.more, np.int64)]), []

    def replace(self, new):
        """new: {triangle: [(a, b, c), ...]}, its pieces in place of it. Returns each new triangle's index in the mesh before."""
        self.settle()
        was = np.arange(len(self.F))
        if new:
            keep = np.ones(len(self.F), bool)
            keep[list(new)] = False
            was = np.concatenate([np.flatnonzero(keep), np.repeat(list(new), [len(p) for p in new.values()])])
            self.F = np.concatenate([self.F[keep], np.array([t for p in new.values() for t in p], np.int64).reshape(-1, 3)])
            self.of = self.of[was]
        return was


def fan(t, on, at):
    """Triangle t cut by the corners on its sides, on[(low id, high id)] = [ids from the low end], the longest side first: its pieces, wound as it is. at(id): x, y, z."""
    P = {v: at(v).tolist() for v in {*t, *(v for i in range(3) for v in on.get((min(t[i], t[(i + 1) % 3]), max(t[i], t[(i + 1) % 3])), []))}}
    todo, out = [tuple(t)], []
    while todo:
        q = todo.pop()
        cut = [(-math.dist(P[q[i]], P[q[(i + 1) % 3]]), i) for i in range(3) if on.get((min(q[i], q[(i + 1) % 3]), max(q[i], q[(i + 1) % 3])))]
        if not cut:
            out.append(q)
            continue
        i = min(cut)[1]
        a, b, c = q[i], q[(i + 1) % 3], q[(i + 2) % 3]
        v = on[(min(a, b), max(a, b))]
        k = len(v) // 2
        m, key = v[k], (min(a, b), max(a, b))
        on = {**on, (min(key[0], m), max(key[0], m)): (v[:k] if key[0] < m else v[:k][::-1]),
              (min(key[1], m), max(key[1], m)): (v[k + 1:] if m < key[1] else v[k + 1:][::-1])}
        todo += [(a, m, c), (m, b, c)]
    return out


def area2(P):
    return (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1])


def with_side(F, keys):
    """The triangles that have one of the sides `keys` [(low, high)]: {triangle: ...} by index, ascending."""
    if not keys:
        return []
    W = int(F.max()) + 1
    K = np.array(sorted(keys), np.int64)
    K = K[:, 0] * W + K[:, 1]
    hit = np.zeros(len(F), bool)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = np.minimum(F[:, i], F[:, j]), np.maximum(F[:, i], F[:, j])
        q = a * W + b
        k = np.minimum(np.searchsorted(K, q), len(K) - 1)
        hit |= K[k] == q
    return np.flatnonzero(hit).tolist()


def pieces_of(P, lines):
    """The faces lines cut the triangle P (3 x 2, m) into: [polygon]."""
    ring = shapely.linestrings(np.stack([P, np.roll(P, -1, 0)], 1))
    # (noded on a grid of 0.01 mm: a line that lies along a side to the last bits does not node otherwise)
    net = shapely.get_parts(shapely.union_all(np.concatenate([ring, lines]), grid_size=1e-5))
    faces = shapely.get_parts(shapely.polygonize(net))
    return faces[shapely.contains_properly(shapely.buffer(shapely.polygons(P), 1e-4), faces)]


def cut_along(M, pat, mat, segs, log):
    """The triangles of M with a material cut along the segments; a label per triangle (Pattern.whose)."""
    V, F = M.V, M.F
    P = V[F][:, :, :2] / gm.Q
    a, b = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) > 1e-9
    use = np.flatnonzero((mat != NONE_) & flat)
    x0, y0, x1, y1 = pat.box
    use = use[(P[use].max(1) >= (x0, y0)).all(1) & (P[use].min(1) <= (x1, y1)).all(1)]
    hits = {}
    if len(segs) and len(use):
        lines = shapely.linestrings(segs)
        t, s = shapely.STRtree(lines).query(shapely.polygons(P[use]), predicate="intersects")
        o = np.lexsort((s, t))
        for a, b in zip(use[t[o]].tolist(), s[o].tolist()):
            hits.setdefault(a, []).append(b)
    faces, whose = [], []
    for t, s in hits.items():
        q = pieces_of(P[t], lines[s])
        if len(q) > 1:
            faces += list(q)
            whose += [t] * len(q)
    faces, whose = np.array(faces, object), np.array(whose, int)
    chords = {}        # triangle: [[(x, y), (x, y)]] m, the borders in it
    if len(faces):
        c = shapely.get_coordinates(shapely.point_on_surface(faces))
        lab = pat.whose(mat[whose], c[:, 0], c[:, 1])
        thin = 2 * shapely.area(faces) / shapely.length(faces) < THIN
        cut = np.flatnonzero(np.r_[True, np.diff(whose) != 0, True])
        for a, b in zip(cut[:-1].tolist(), cut[1:].tolist()):
            q = borders_in(faces[a:b], lab[a:b].tolist(), thin[a:b].tolist())
            if q:
                chords[int(whose[a])] = q
    # the corners on the triangles' sides, both triangles' together
    sidewise, inner = {}, {}
    for t, q in chords.items():
        ids = F[t].tolist()
        for seg in q:
            for x, y in seg:
                if (t, x, y) in inner:
                    continue
                inner[(t, x, y)] = None
                for k in range(3):
                    v, w = ids[k], ids[(k + 1) % 3]
                    if v > w:
                        v, w = w, v
                    A, B = V[v, :2] / gm.Q, V[w, :2] / gm.Q
                    d = B - A
                    l2 = float(d @ d)
                    u = ((x - A[0]) * d[0] + (y - A[1]) * d[1]) / l2
                    if abs((x - A[0]) * d[1] - (y - A[1]) * d[0]) < 2e-5 * math.sqrt(l2) and -1e-6 < u < 1 + 1e-6:
                        sidewise.setdefault((v, w), []).append((u * math.sqrt(l2), t, x, y))
                        break
    on = {}
    for (v, w), at in sorted(sidewise.items()):
        L = math.sqrt(float(((V[w, :2] - V[v, :2]) / gm.Q) @ ((V[w, :2] - V[v, :2]) / gm.Q)))
        at.sort()
        k = 0
        while k < len(at):
            j = k
            while j + 1 < len(at) and at[j + 1][0] - at[k][0] < THIN:
                j += 1
            u = at[(k + j) // 2][0]
            if u < THIN and u <= L / 2:
                i = v
            elif L - u < THIN:
                i = w
            else:
                i = M.on_side(v, w, u / L)
                on.setdefault((v, w), []).append(i)
            for _, t, x, y in at[k:j + 1]:
                inner[(t, x, y)] = i
            k = j + 1
    new, failed = {}, 0
    for t in sorted(set(chords) | set(with_side(F, on))):
        ids = F[t].tolist()
        got = None
        if t in chords:
            got = around(M, t, ids, chords[t], inner, on)
            failed += got is None
        new[t] = got or fan(ids, on, M.at)
    if failed:
        log(f"  track pattern: {failed} triangles left whole, their pieces did not close")
    n = len(M.F)
    was = M.replace(new)
    log(f"  track pattern: {len(chords)} triangles cut along {len(segs)} pieces of border, {len(M.F) - n} more")
    return was


def borders_in(faces, lab, thin):
    """The sides between faces of one triangle whose labels differ, a thin face taking the label of the one it shares most with: [[(x, y), (x, y)]]"""
    if len(set(lab)) == 1:
        return []
    side = {}
    for f, g in enumerate(faces):
        for r in (g.exterior, *g.interiors):
            c = [tuple(p) for p in shapely.get_coordinates(r).tolist()]
            for a, b in zip(c, c[1:]):
                side.setdefault((a, b) if a < b else (b, a), []).append(f)
    two = [(k, v) for k, v in side.items() if len(v) == 2]
    left = [f for f in range(len(faces)) if thin[f]]
    while left and len(left) < len(faces):     # (the thinnest chains from their thick ends)
        share = {}
        for (a, b), (f, g) in two:
            for i, j in ((f, g), (g, f)):
                if i in left and j not in left:
                    share[(i, j)] = share.get((i, j), 0.0) + math.dist(a, b)
        if not share:
            break
        (i, j), _ = min(share.items(), key=lambda q: (-round(q[1], 6), q[0]))
        lab[i] = lab[j]
        left.remove(i)
    return [k for k, (f, g) in two if lab[f] != lab[g]] if not (left and len(left) == len(faces)) else []


def around(M, t, ids, chords, inner, on):
    """Triangle t with the borders in it as sides: its pieces, or None where they do not close."""
    plane = M.V[ids].astype(float)
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = plane.tolist()
    det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
    near = [(v, *M.at(v)[:2].tolist()) for v in sorted({*ids, *(inner[(t, *p)] for q in chords for p in q if inner[(t, *p)] is not None)})]
    for q in chords:
        for x, y in q:
            if inner[(t, x, y)] is None:
                x_, y_ = x * gm.Q, y * gm.Q
                same = [(math.hypot(a - x_, b - y_), v) for v, a, b in near if abs(a - x_) < MEET and abs(b - y_) < MEET]
                if same:     # (the outline's end by a side, two lines' ends: one corner)
                    inner[(t, x, y)] = min(same)[1]
                    continue
                u, v = ((x_ - ax) * (cy - ay) - (cx - ax) * (y_ - ay)) / det, ((bx - ax) * (y_ - ay) - (x_ - ax) * (by - ay)) / det
                i = inner[(t, x, y)] = M.add(x_, y_, az + u * (bz - az) + v * (cz - az))
                near.append((i, *M.at(i)[:2].tolist()))
    ring = []
    for k in range(3):
        v, w = ids[k], ids[(k + 1) % 3]
        ring += [v, *(on.get((v, w), []) if v < w else on.get((w, v), [])[::-1])]
    pairs = {(min(v, w), max(v, w)) for v, w in zip(ring, ring[1:] + ring[:1])}
    for a, b in chords:
        v, w = inner[(t, *a)], inner[(t, *b)]
        if v != w:
            pairs.add((min(v, w), max(v, w)))
    xy = {v: tuple(M.at(v)[:2].tolist()) for p in pairs for v in p}
    back = {p: v for v, p in xy.items()}
    if len(back) != len(xy):
        return None
    faces = shapely.get_parts(shapely.polygonize(shapely.linestrings([[xy[v], xy[w]] for v, w in sorted(pairs)])))
    want, up = area2(plane[:, :2]), 1 if det > 0 else -1
    out, got = [], 0.0
    for f in faces:
        n = shapely.get_num_coordinates(f) - 1 - len(f.interiors)
        for q in shapely.get_parts(shapely.constrained_delaunay_triangles(f)) if n > 3 or f.interiors else [f]:
            c = shapely.get_coordinates(q)[:3].tolist()
            v = [back.get(tuple(p)) for p in c]
            s = area2(c)
            if None in v or not s:
                return None
            got += abs(s)
            out.append(tuple(v) if (s > 0) == (up > 0) else (v[0], v[2], v[1]))
        if len(f.interiors) and not out:
            return None
    # (nothing lost, no corner left on a side: a face of n corners and h holes has n + 2 h - 2 triangles)
    count = sum(shapely.get_num_coordinates(f) - 1 - len(f.interiors) + 2 * len(f.interiors) - 2 for f in faces)
    # (a corner is rounded to a mm: 1.5 mm off along the outline at the most; the areas here are twice the triangles')
    round_ = sum(math.dist(plane[k, :2], plane[k - 1, :2]) for k in range(3))
    if count != len(out) or abs(got - abs(want)) > 3 * round_:
        return None
    return out


def on_border(V, E):
    """Which of the sides E (n, 2) lie on a border between two tiles."""
    a, b = V[E[:, 0], :2], V[E[:, 1], :2]
    side = np.round(np.array(ORIGIN) * gm.Q).astype(np.int64)
    return ((a == b) & ((a + side) % round(TILE * gm.Q) == 0)).any(1)


def halve(M, keys, own):
    """The sides [(low, high)] halved, in every triangle that has them, and with one of a triangle's sides its longest, so no piece is much thinner than the triangle was.
    It goes on so through the triangles with a pattern (own) alone, and never to a side on a tile's border: the tile over the border may be built in another block,
    which does not see how far off this began. Returns each new triangle's index before."""
    F, V = M.F, M.V
    E = np.sort(np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1), 2)
    L = ((V[E[:, :, 0]] - V[E[:, :, 1]]) ** 2).sum(2)
    k = np.lexsort((E[:, :, 1], E[:, :, 0], -L), axis=1)[:, 0] if len(F) else np.zeros(0, int)     # (of two as long the same one in both triangles)
    longest = E[np.arange(len(F)), k]
    todo, done = set(keys), set()
    while todo:
        done |= todo
        t = np.array(with_side(F, todo), int)
        e = longest[t[own[t]]]
        todo = {tuple(e) for e in e[~on_border(V, e)].tolist()} - done
    on = {}
    for v, w in sorted(done):
        on[(v, w)] = [M.on_side(v, w, 0.5)]
    return M.replace({t: fan(F[t].tolist(), on, M.at) for t in with_side(F, done)})


class Places:
    """(d, s) of vertices on runs, each asked of the frame once."""

    def __init__(self, frame):
        self.frame, self.got = frame, {}

    def __call__(self, V, v, r):
        """(n, 2) m of the vertices v (ids) on the runs r."""
        W = 1 << 32
        key = np.asarray(v, np.int64) * W + np.asarray(r, np.int64)
        u = np.unique(key)
        new = np.array([k for k in u.tolist() if k not in self.got], np.int64)
        if len(new):
            p = V[new // W]
            d, s = self.frame.place(p[:, 0] / gm.Q, p[:, 1] / gm.Q, new % W)
            self.got.update(zip(new.tolist(), zip(d.tolist(), s.tolist())))
        return np.array([self.got[k] for k in key.tolist()], float).reshape(-1, 2)


def rails_in_reach(M, place, pat, tris):
    """Per triangle of an area the rails that come within REACH m of it: [[(rail, m from its three corners), ...]], one of two that are one."""
    F, V = M.F[tris], M.V
    P = V[F][:, :, :2] / gm.Q
    c = P.mean(1)
    size = np.sqrt(((P - c[:, None]) ** 2).sum(2)).max(1)
    i, k, d = pat.frame.by_run(c[:, 0], c[:, 1], track_frame.RAILS_NEAR + (float(size.max()) if len(size) else 0))
    keep = d < track_frame.RAIL + REACH + size[i]
    i, r = i[keep], pat.frame.run[k[keep]]
    if not len(i):
        return [[] for _ in tris]
    D = place(V, F[i].ravel(), np.repeat(r, 3))[:, 0].reshape(-1, 3)
    out = [[] for _ in tris]
    for side in (1, 0):
        off = D - (track_frame.RAIL if side else -track_frame.RAIL)
        on = (off.min(1) < REACH) & (off.max(1) > -REACH)
        for a, b, o in zip(i[on].tolist(), r[on].tolist(), off[on].tolist()):
            out[a].append((2 * b + side, o))
    for q in out:
        q.sort()
        n = 0
        while n < len(q):     # (the longer run's is first)
            q[n + 1:] = [w for w in q[n + 1:] if max(abs(abs(a) - abs(b)) for a, b in zip(q[n][1], w[1])) >= track_frame.ONE_RAIL]
            n += 1
    return out


def in_place_order(V, F):
    """The mesh with its corners by x, y, z, each triangle from its least corner and the triangles by their corners: (V, F, each one's index before)."""
    V, inv = np.unique(np.asarray(V, np.int64), axis=0, return_inverse=True)
    F = inv.ravel()[np.asarray(F, np.int64)]
    k = F.argmin(1)
    F = np.take_along_axis(F, (k[:, None] + np.arange(3)) % 3, 1)
    o = np.lexsort((F[:, 2], F[:, 1], F[:, 0]))
    return V, F[o], o


def bent(M, place, pat, t, run):
    """The sides (two vertices each) of triangles t that leave the frame of their run by more than BEND at their middle."""
    if not len(t):
        return np.zeros((0, 2), np.int64)
    E = np.concatenate([M.F[t][:, [0, 1]], M.F[t][:, [1, 2]], M.F[t][:, [2, 0]]])
    E = np.unique(np.column_stack([np.sort(E, 1), np.tile(run, 3)]), axis=0)
    # (over half a metre: a shorter one leaves it by less)
    E = E[((M.V[E[:, 0], :2] - M.V[E[:, 1], :2]) ** 2).sum(1) > (0.5 * gm.Q) ** 2]
    if not len(E):
        return np.zeros((0, 2), np.int64)
    a, b = place(M.V, E[:, 0], E[:, 2]), place(M.V, E[:, 1], E[:, 2])
    m = (M.V[E[:, 0]] + M.V[E[:, 1]]) / 2 / gm.Q
    q = np.column_stack(pat.frame.place(m[:, 0], m[:, 1], E[:, 2]))
    # (across alone: s jumps where two of the line's sides are as near, by more the farther off, and an even course over it is the better)
    return E[np.abs(q - (a + b) / 2)[:, 0] > BEND][:, :2]


def cut(V, F, cls, draw, area, pat, log=print):
    """The mesh with the pattern's borders as sides of its triangles: (V, F, cls, draw, area, kind (n, 4): mode, run, two rails (-1 none); zeros where there is no
    pattern), over the pattern's box. The heights are the mesh's. The corners and triangles are first put in the order of where they lie, so theirs in the mesh changes
    nothing."""
    V, F, o = in_place_order(V, F)
    cls, draw, area = np.asarray(cls)[o], np.asarray(draw, object)[o], np.asarray(area, object)[o]
    M = Mesh(V, F)
    mat0 = materials(cls, draw)
    P = np.asarray(V)[F][:, :, :2] / gm.Q
    x0, y0, x1, y1 = pat.box
    # (all that reach into the box, not those with their middle in it: at a tile's border the two blocks then see the same ones)
    mat0[~((P.max(1) >= (x0, y0)) & (P.min(1) <= (x1, y1))).all(1)] = NONE_
    segs = borders(pat, M.V, M.F, mat0)
    cut_along(M, pat, mat0, segs, log)
    c = M.V[M.F].mean(1)[:, :2] / gm.Q
    lab = pat.whose(mat0[M.of], c[:, 0], c[:, 1])
    place = Places(pat.frame)
    n = len(M.F)
    for _ in range(6):     # (a side that leaves its track's frame, halved)
        t = np.flatnonzero(lab >= 0)
        bad = bent(M, place, pat, t, np.where(lab[t] >= IN_AREA, lab[t] - IN_AREA, lab[t] >> 1))
        if not len(bad):
            break
        lab = lab[halve(M, {tuple(p) for p in bad.tolist()}, lab >= 0)]
    bends = len(M.F) - n
    # the rails of an area's triangles, two at the most
    kind = np.zeros((0, 4), np.int64)
    n = len(M.F)
    for turn in range(8):
        kind = np.zeros((len(M.F), 4), np.int64)
        kind[:, 2:] = -1
        own = (lab >= 0) & (lab < IN_AREA)
        kind[own, 0], kind[own, 1] = np.where(lab[own] & 1, JUNCTION, PLAIN), lab[own] >> 1
        t = np.flatnonzero(lab >= IN_AREA)
        kind[t, 0], kind[t, 1] = AREA, lab[t] - IN_AREA
        near = rails_in_reach(M, place, pat, t) if len(t) else []
        many = [k for k, q in enumerate(near) if len(q) > 2]
        for k, q in zip(t.tolist(), near):
            for i, (r, _) in enumerate(q[:2]):
                kind[k, 2 + i] = r
        # (a rail of another track than the rows': its place is that track's)
        of = np.repeat(t, 2)
        rail = kind[t, 2:].ravel()
        other = (rail >= 0) & (rail >> 1 != kind[of, 1])
        bad = bent(M, place, pat, of[other], rail[other] >> 1)
        bad = {tuple(p) for p in bad[~on_border(M.V, bad)].tolist()} if turn < 7 else set()
        if not many and not bad:
            break
        m = t[many]
        c = M.V[M.F[m]].mean(1)[:, :2] / gm.Q
        kind[m, 2:] = np.sort(pat.frame.rails(c[:, 0], c[:, 1]), 1)
        P = M.V[M.F[m]][:, :, :2] / gm.Q
        L = np.sqrt(((P - np.roll(P, -1, 1)) ** 2).sum(2))
        # (no side on a tile's border: whether it is cut must hang on that side alone, halve())
        L[on_border(M.V, np.stack([M.F[m], np.roll(M.F[m], -1, 1)], 2).reshape(-1, 2)).reshape(-1, 3)] = 0
        e = L.argmax(1)
        far = L.max(1) > PIECE
        if turn == 7 or not (far.any() or bad):
            break
        i = np.arange(len(m))
        S = np.sort(np.column_stack([M.F[m][i, e], M.F[m][i, (e + 1) % 3]]), 1)[far]
        lab = lab[halve(M, bad | {tuple(p) for p in S.tolist()}, lab >= 0)]
    log(f"  track pattern: {bends} triangles more where a track bends, {len(M.F) - n} at crossing rails; {int((kind[:, 0] > 0).sum())} with a pattern")
    # (a sliver under a mm wide, halved: corners that fell together are one, and what has lost its third corner goes)
    V, inv = np.unique(M.V, axis=0, return_inverse=True)
    F = inv.reshape(-1)[M.F]
    k = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])
    of = M.of[k]
    return V, F[k], np.asarray(cls)[of], np.asarray(draw, object)[of], np.asarray(area, object)[of], kind[k]


# ---------------------------------------------------------------- the section
def walk(tris, kinds):
    """The (triangle, its corner 0-2, run) that need a place, in the file's order; None where it is known. tris: (n, 3) the vertices; kinds: per triangle its runs, the rows'
    first. Yields (a run's three corners, run)."""
    for t, runs in zip(tris, kinds):
        for r in runs:
            yield t, r


def predict(X, Y, D, S, turn, known, new):
    """(d, s) mm expected at the corner `new` from the corners `known` of its triangle that have a place on the run (X, Y: mm in the tile). With two known: turned as
    their side is; with one, as the run's last side was. turn: [cos, sin], kept up to date. All in doubles, sums and products only and one square root, as the page has them."""
    a = known[0]
    if len(known) > 1:
        b = known[1]
        ex, ey, fx, fy = X[b] - X[a], Y[b] - Y[a], S[b] - S[a], D[b] - D[a]
        c, s = ex * fx + ey * fy, ex * fy - ey * fx
        h = math.sqrt(c * c + s * s)
        if h > 0:
            turn[0], turn[1] = c / h, s / h
    ex, ey = X[new] - X[a], Y[new] - Y[a]
    return D[a] + math.floor(turn[1] * ex + turn[0] * ey + 0.5), S[a] + math.floor(turn[0] * ex - turn[1] * ey + 0.5)


def kinds_runs(kind):
    """The runs a kind (mode, run, rail, rail) asks places on, the rows' first, each once."""
    out = [kind[1]]
    for r in kind[2:]:
        if r >= 0 and r >> 1 not in out:
            out.append(r >> 1)
    return out


def section(blob, layout, V, F, cls, kind, frame):
    """(bytes, what the layout says of them) for a tile encoded as blob and layout from the mesh V (mm), F, cls with these kinds."""
    Vd, by = gm.decode_one(blob, layout)
    R = np.round(Vd * gm.Q).astype(np.int64)
    used = np.unique(F)
    key = lambda P: [tuple(p) for p in P.tolist()]  # noqa: E731
    ids = {p: i for i, p in enumerate(key(R))}
    if len(ids) != len(R):
        # (two vertices at one place: either serves, the places are the same)
        pass
    to = {v: ids[p] for v, p in zip(used.tolist(), key(np.asarray(V)[used]))}
    same = {i: ids[p] for i, p in enumerate(key(R))}
    of = {}
    for c in CLASSES:
        for t in np.flatnonzero((np.asarray(cls) == gm.CLASS_IDS[c]) & (kind[:, 0] > 0)).tolist():
            of[(c, frozenset(to[v] for v in F[t].tolist()))] = tuple(kind[t].tolist())
    runs, kinds, parts, tris, asks = {}, {}, [], [], []
    for c in CLASSES:
        T = by.get(c)
        if T is None or not len(T):
            continue
        per = []
        for t in T.tolist():
            k = of.get((c, frozenset(same[v] for v in t)))
            if k is None:
                per.append(0)
                continue
            if k not in kinds:
                kinds[k] = len(kinds) + 1
                for r in kinds_runs(k):
                    runs.setdefault(r, len(runs))
            per.append(kinds[k])
            tris.append(t)
            asks.append([runs[r] for r in kinds_runs(k)])
        per = np.array(per)
        first = np.flatnonzero(np.r_[True, np.diff(per) != 0])
        parts.append(np.column_stack([per[first], np.diff(np.r_[first, len(per)])]).ravel())
    head = []
    for mode, r, a, b in kinds:
        head += [mode, runs[r]] + ([(2 * runs[q >> 1] + (q & 1) + 1) if q >= 0 else 0 for q in (a, b)] if mode == AREA else [])
    out = [gm.varints(np.array(head + [n for p in parts for n in p.tolist()], np.int64))]
    need = {}
    for t, rs in zip(tris, asks):
        for r in rs:
            for v in t:
                need.setdefault((r, v), len(need))
    vs, rs = np.array([v for _, v in need], int), np.array([r for r, _ in need], int)
    number = np.array(list(runs), int)
    d, s = frame.place(R[vs, 0] / gm.Q, R[vs, 1] / gm.Q, number[rs]) if len(need) else (np.zeros(0), np.zeros(0))
    if np.isnan(d).any():
        raise SystemExit("track pattern: a place too far from its run")
    whole = round(track_frame.WHOLE * gm.Q)
    base = np.full(len(runs), np.iinfo(np.int64).max)
    dm, sm = np.floor(d * gm.Q + 0.5).astype(np.int64), np.floor(s * gm.Q + 0.5).astype(np.int64)
    np.minimum.at(base, rs, sm)
    sm -= (base // whole * whole)[rs]
    X, Y = (R[:, 0] - round(layout["x0"] * gm.Q)).tolist(), (R[:, 1] - round(layout["y1"] * gm.Q)).tolist()
    rest = []
    D, S, turns = [{} for _ in runs], [{} for _ in runs], [[1.0, 0.0] for _ in runs]
    last = [None] * len(runs)
    want = {k: (a, b) for k, a, b in zip(need, dm.tolist(), sm.tolist())}
    for t, r in walk(tris, asks):
        DR, SR = D[r], S[r]
        known = [v for v in t if v in DR]
        for v in t:
            if v in DR:
                continue
            if known:
                p = predict(X, Y, DR, SR, turns[r], known, v)
            else:
                p = (DR[last[r]], SR[last[r]]) if last[r] is not None else (0, 0)
            a, b = want[(r, v)]
            rest += [a - p[0], b - p[1]]
            DR[v], SR[v] = a, b
            last[r] = v
            known.append(v)
    out.append(gm.varints(gm.zigzag(np.array(rest, np.int64))))
    blob = b"".join(out)
    return blob, {"format": FORMAT, "kinds": len(kinds), "runs": len(runs), "places": len(need), "bytes": len(blob)}


def read(blob, layout):
    """The section of a tile's blob: None without one, else {class: per triangle its kind}, kinds [(mode, run, rail, rail)] with None first, and places {(vertex, run): (d, s) mm}.
    The page's reader is src/trackPattern.js."""
    about = layout.get("track")
    if not about:
        return None
    if about["format"] != FORMAT:
        raise ValueError(f"track pattern of format {about['format']}, this reader reads {FORMAT}")
    Vd, by = gm.decode_one(blob, layout)
    X, Y = np.round((Vd[:, 0] - layout["x0"]) * gm.Q).astype(int).tolist(), np.round((Vd[:, 1] - layout["y1"]) * gm.Q).astype(int).tolist()
    buf, off = blob[len(blob) - about["bytes"]:], 0

    def take(n):
        nonlocal off
        v, off = gm.read_varints(buf, n, off)
        return v.astype(np.int64).tolist()
    kinds = [None]
    for _ in range(about["kinds"]):
        mode, r = take(2)
        a, b = (q - 1 for q in take(2)) if mode == AREA else (-1, -1)
        kinds.append((mode, r, a, b))
    per, tris, asks = {}, [], []
    for c in CLASSES:
        n = layout["classes"].get(c, 0)
        got = []
        while len(got) < n:
            k, m = take(2)
            got += [k] * m
        if n:
            per[c] = got
        for t, k in zip(by[c].tolist() if n else [], got):
            if k:
                tris.append(t)
                asks.append(kinds_runs(kinds[k]))
    rest = gm.unzigzag(np.array(take(2 * about["places"]), np.uint64)).tolist()
    D, S, turns, last, i = [{} for _ in range(about["runs"])], [{} for _ in range(about["runs"])], [[1.0, 0.0] for _ in range(about["runs"])], [None] * about["runs"], 0
    for t, r in walk(tris, asks):
        DR, SR = D[r], S[r]
        known = [v for v in t if v in DR]
        for v in t:
            if v in DR:
                continue
            if known:
                p = predict(X, Y, DR, SR, turns[r], known, v)
            else:
                p = (DR[last[r]], SR[last[r]]) if last[r] is not None else (0, 0)
            DR[v], SR[v] = p[0] + rest[i], p[1] + rest[i + 1]
            i += 2
            last[r] = v
            known.append(v)
    return per, kinds, {(v, r): (D[r][v], S[r][v]) for r in range(about["runs"]) for v in D[r]}


def add(blob, layout, V, F, cls, kind, frame):
    """A tile's blob and layout (ground_mesh.encode) with the section after them."""
    more, about = section(blob, layout, V, F, cls, kind, frame)
    lay = {**layout, "track": about, "sections": [*layout["sections"], len(more)]}
    return blob + more, lay


# ---------------------------------------------------------------- a trial on published tiles
def tile_mesh(name, root=ROOT):
    """(V mm, F, cls, draw, area) of a published tile, or None."""
    import tile_file
    try:
        with open(tile_file.path(name, "ground", root), "rb") as f:
            head, blob = tile_file.unpack(f.read())
    except FileNotFoundError:
        return None
    Vd, by, draw, area = gm.decode_one(blob, head["layout"], draw=True, area=True)
    F, cls, dr, ar = [], [], [], []
    for c, i in gm.CLASS_IDS.items():
        n = len(by.get(c, ()))
        if n:
            F.append(by[c]), cls.append(np.full(n, i))
            dr.append(draw.get(c, np.full(n, "", object))), ar.append(area.get(c, np.full(n, "", object)))
    return np.round(Vd * gm.Q).astype(np.int64), np.vstack(F), np.concatenate(cls), np.concatenate(dr), np.concatenate(ar), head


def with_pattern(name, root=ROOT, log=print):
    """A published tile's ground with the pattern: its file's bytes. The triangles of its neighbours at its border are cut with it, so the two tiles share their corners."""
    import tile_file
    from geo import tile_box, tile_index
    own = tile_mesh(name, root)
    head = own[5]
    e, n = (int(q[1:]) for q in name.split("_"))
    box = tile_box(e, n)
    meshes, at = [own], 0
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            m = (i or j) and tile_mesh(f"e{e + i}_n{n + j}", root)
            if m:
                c = m[0][m[1]].mean(1) / gm.Q
                k = (c[:, 0] > box[0] - 10) & (c[:, 0] < box[2] + 10) & (c[:, 1] > box[1] - 10) & (c[:, 1] < box[3] + 10)
                meshes.append((m[0], m[1][k], m[2][k], m[3][k], m[4][k]))
    F = []
    for m in meshes:
        F.append(m[1] + at)
        at += len(m[0])
    V, inv = np.unique(np.vstack([m[0] for m in meshes]), axis=0, return_inverse=True)
    F = inv.ravel()[np.vstack(F)]
    pat = Pattern.read((box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10), root)
    V, F, cls, draw, area, kind = cut(V, F, *(np.concatenate([m[k] for m in meshes]) for k in (2, 3, 4)), pat, log)
    c = V[F].mean(1) / gm.Q
    te, tn = tile_index(c[:, 0], c[:, 1])
    m = np.flatnonzero((te == e) & (tn == n))
    used, fl = np.unique(F[m], return_inverse=True)
    fl = fl.reshape(-1, 3)
    blob, lay = gm.encode(V[used], fl, cls[m], shapely.box(*box), draw[m], area[m])
    blob, lay = add(blob, lay, V[used], fl, cls[m], kind[m], pat.frame)
    return tile_file.pack({**head, "layout": lay}, blob)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tiles", nargs="+")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import time
    from atomic import replacing
    os.makedirs(a.out, exist_ok=True)
    for name in a.tiles:
        t0 = time.time()
        blob = with_pattern(name)
        with replacing(os.path.join(a.out, f"{name}.ground.bin"), "wb") as f:
            f.write(blob)
        import tile_file
        lay = tile_file.unpack(blob)[0]["layout"]
        print(f"{name}: {len(blob)} bytes, {json.dumps(lay['track'])}, {lay['vertices']} vertices, {sum(lay['classes'].values())} triangles, {time.time() - t0:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
