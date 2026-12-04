# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's street surface against IPR's lidar on solid ground (#1018): where the survey's planes may carry the street.

    python -P -E tools/bench/survey_planes.py [--lines 9,17,22,23,37] [--top 8] [--json reports/survey-planes.json]
    python -P -E tools/bench/survey_planes.py --line 37 --at=5959,688 [--reach 150]
    python -P -E tools/bench/survey_planes.py --place NAME      (data/truth.json groundPlaces)

The survey's areas as built (data/lineN.dtm.json: tools/zps_ground.py's moves applied) of the street classes (PAVED), at
level 0, read on IPR's 1 m cells inside each area, on solid ground only: no survey area of level 1 or more, OSM building,
bridge or covered way within EDGE m of the cell, no tree's crown (Geoportál's register, CROWN m), no pit or ramp fill
(data/ipr.fills.json; the raster read without them), no construction site. The survey's surface two ways:
- tri: the outline triangulated (constrained Delaunay through the outline's vertices, the holes kept), as the page drew
  an area before #512;
- smooth: the smoothest surface through the outline (a membrane: the Laplace equation on the cells, the outline's height
  at the nearest point of its rings round them), flat where the outline is, curving only as the outline does.
A vertex without a height takes its ring's, interpolated along it.

Per line and class: the offset survey - IPR (median, spread as zps_ground's: the 80th percentile of the distance from the
median), the share of cells within 5, 10 and 20 cm, and the spread by wavelength (smooth - IPR within each area, minus
the area's median, split by box means of BANDS m: shorter than 5 m, 5-21 m, longer than 21 m; the lint's streetWaviness
reads the 5-21 m band), and its median by distance in from the outline (INWARD: a crown the outline misses).

The waves (lint.js streetWaviness): along lines 6-20 m either side of the route, every 1 m, each sample against its 21 m
running mean within one class, over 8 cm counted; here on solid samples only, read the same way on every source: IPR,
tri, smooth and the street as built (data/lineN.streets.*, street_profile.py: road, tram and parking areas on the road
surface, sidewalks on the sidewalk's; the other classes have none). A source with the waves and a smooth one beside it
says where they come from.

The rails: DI's and DTMP's tracks at 1 m stations on solid street cells: each source against the top of rail (median,
p5 / p95, within 10 cm) and its waves along the track (the same 21 m running mean of the source - rail).

The places over PLACE m (smooth - IPR, components of 4 cells or more), by cause: a whole area off (its median), at the
outline where IPR steps (a wall, a kerb or a step the outline has on its other level), at the outline with no step
(an outline vertex off), inside with the lidar higher (a hump, an object the bare earth kept) or lower (a pit, a well).
"""
import json
import math
import os
import sys

import numpy as np
from scipy import ndimage, sparse
from scipy.sparse.linalg import spsolve

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import shapely  # noqa: E402

import ipr_pits  # noqa: E402
import osm_local  # noqa: E402
import zps_ground as zg  # noqa: E402
from dtmp_tracks import archive_data, di_data  # noqa: E402
from geo import Frame  # noqa: E402
from ipr_dtm import IprDtm  # noqa: E402

F = Frame()
PAVED = ("road", "tram", "parking", "sidewalk", "island", "median", "platform", "cycle", "paved")
ROAD = {"road", "tram", "parking"}  # (street_profile.py's road surface; "sidewalk" its sidewalk surface)
EDGE = 1.0  # m round a cover: IPR's 25 cm points resampled cubic to 1 m smear a wall's step over the next cell
CROWN = 4.0  # m: a street tree's crown round its trunk (the bare earth under it is filtered from fewer points)
TREE_KINDS = (0, 1, 4)  # geoportal.trees(): deciduous, coniferous, a tree row's trees (not shrubs, not hedges)
WITHIN = (0.05, 0.10, 0.20)
BANDS = (5, 21)  # m: box means splitting the offset by wavelength
INWARD = (1, 3, 6)  # m in from the outline: the offset's median in each band (a crown the outline misses shows inside)
LATS = (-20, -14, -9, -6, 6, 9, 14, 20)  # m off the route (lint.js streetWaviness)
WIN, WAVE = 21, 0.08  # samples (1 m) in the running mean, m off it counted (lint.js streetWaviness)
RAIL_STEP = 1.0
PLACE, PLACE_CELLS = 0.3, 4  # m off, and the cells a place needs
NEAR_OUTLINE = 1.5  # m: a place this near the outline is at the outline
STEP = 0.5  # of a place's offset: IPR spanning this share round it (2 m) has a step there
SOURCES = ("ipr", "tri", "smooth", "built")
NEAR_TRACK = 6.0  # m: a tram area's edge this near a track is the corridor's edge
ACROSS = (1.0, 3.0)  # m either side of an edge: IPR's step over the first, less the slope out to the second
FLUSH, KERB = 0.03, 0.08  # m: a step under FLUSH is flush, one of KERB or more a kerb


def arg(name, default=None):
    for i, a in enumerate(sys.argv):
        if a == name and i + 1 < len(sys.argv):
            return sys.argv[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


class Ring:
    """A ring's heights along it: a vertex without one takes the ring's, interpolated along it (None: no height)."""

    def __init__(self, pts):
        r = np.array([[q[0], q[1], math.nan if q[2] is None else q[2]] for q in pts], float)
        if len(r) > 1 and (r[0, :2] == r[-1, :2]).all():
            r = r[:-1]
        self.xy = r[:, :2]
        seg = np.hypot(*(np.roll(self.xy, -1, axis=0) - self.xy).T)
        self.cum = np.concatenate([[0.0], np.cumsum(seg)[:-1]])
        self.L = float(seg.sum())
        ok = np.isfinite(r[:, 2])
        self.ok = ok.any() and self.L > 0 and len(r) >= 3
        if self.ok:
            self.z = np.interp(self.cum, self.cum[ok], r[ok, 2], period=self.L) if not ok.all() else r[:, 2]
            self.line = shapely.LinearRing(self.xy)

    def at(self, x, y):
        """The ring's height at its nearest point to each (x, y), and the distance to it."""
        p = shapely.points(x, y)
        t = shapely.line_locate_point(self.line, p)
        return np.interp(t, np.append(self.cum, self.L), np.append(self.z, self.z[0])), shapely.distance(self.line, p)


def rings_at(rings, x, y):
    """The nearest ring's height at the points, and the distance to it."""
    best_z, best_d = np.full(len(x), np.nan), np.full(len(x), np.inf)
    for r in rings:
        z, d = r.at(x, y)
        m = d < best_d
        best_z[m], best_d[m] = z[m], d[m]
    return best_z, best_d


def tri_surface(poly, rings, x, y):
    """The outline triangulated (constrained Delaunay), its height at the points (NaN outside every triangle)."""
    tris = shapely.get_parts(shapely.constrained_delaunay_triangles(poly))
    tris = tris[shapely.area(tris) > 1e-6]
    out = np.full(len(x), np.nan)
    if not len(tris) or not len(x):
        return out
    P = shapely.get_coordinates(tris).reshape(len(tris), 4, 2)[:, :3]
    flat = P.reshape(-1, 2)
    key = {(round(a, 2), round(b, 2)): z for r in rings for (a, b), z in zip(r.xy.tolist(), r.z.tolist())}
    Z = np.array([key.get((round(a, 2), round(b, 2)), math.nan) for a, b in flat.tolist()])
    miss = ~np.isfinite(Z)
    if miss.any():  # (a vertex buffer(0) moved or made)
        Z[miss] = rings_at(rings, flat[miss, 0], flat[miss, 1])[0]
    Z = Z.reshape(-1, 3)
    pi, ti = shapely.STRtree(tris).query(shapely.points(x, y), predicate="intersects")
    pi, first = np.unique(pi, return_index=True)
    ti = ti[first]
    A, B, C = P[ti, 0], P[ti, 1], P[ti, 2]
    v0, v1 = B - A, C - A
    v2 = np.column_stack([x[pi], y[pi]]) - A
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    l1 = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
    l2 = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
    za = Z[ti]
    out[pi] = za[:, 0] + l1 * (za[:, 1] - za[:, 0]) + l2 * (za[:, 2] - za[:, 0])
    return out


def membrane(inside, rings, cx, cy):
    """The Laplace equation on the cells inside (a grid mask, cell centres cx, cy), each outside neighbour at the
    outline's height nearest to it: the smoothest surface through the outline, on the grid (NaN outside)."""
    ny, nx = inside.shape
    idx = np.full(inside.shape, -1, np.int64)
    n = int(inside.sum())
    idx[inside] = np.arange(n)
    rows, cols, b = [np.arange(n)], [np.arange(n)], np.zeros(n)
    diag = np.full(n, 4.0)
    bx, by, bk = [], [], []
    for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        jj, ii = np.nonzero(inside)
        j2, i2 = jj + dj, ii + di
        k = idx[jj, ii]
        inb = (j2 >= 0) & (j2 < ny) & (i2 >= 0) & (i2 < nx)
        nb = np.full(len(k), -1, np.int64)
        nb[inb] = idx[j2[inb], i2[inb]]
        m = nb >= 0
        rows.append(k[m])
        cols.append(nb[m])
        bk.append(k[~m])
        bx.append(cx[0, 0] + i2[~m] * (cx[0, 1] - cx[0, 0]) if nx > 1 else np.full((~m).sum(), cx[0, 0]))
        by.append(cy[0, 0] + j2[~m] * (cy[1, 0] - cy[0, 0]) if ny > 1 else np.full((~m).sum(), cy[0, 0]))
    bk = np.concatenate(bk)
    bz = rings_at(rings, np.concatenate(bx), np.concatenate(by))[0]
    np.add.at(b, bk, bz)
    vals = [diag] + [-np.ones(len(r)) for r in rows[1:]]
    A = sparse.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
    out = np.full(inside.shape, np.nan)
    out[inside] = spsolve(A, b) if n > 1 else b / 4
    return out


def bilinear(G, x0, y0, x, y):
    """A grid's value at points (G[j, i] at (x0 + i, y0 - j)), the finite corners' weights renormalised."""
    fi, fj = x - x0, y0 - y
    i0, j0 = np.floor(fi).astype(int), np.floor(fj).astype(int)
    tx, ty = fi - i0, fj - j0
    num, den = np.zeros(len(x)), np.zeros(len(x))
    for di, dj, w in ((0, 0, (1 - tx) * (1 - ty)), (1, 0, tx * (1 - ty)), (0, 1, (1 - tx) * ty), (1, 1, tx * ty)):
        i, j = i0 + di, j0 + dj
        ok = (i >= 0) & (i < G.shape[1]) & (j >= 0) & (j < G.shape[0])
        v = np.full(len(x), np.nan)
        v[ok] = G[j[ok], i[ok]]
        f = np.isfinite(v)
        num[f] += w[f] * v[f]
        den[f] += w[f]
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0.05, num / den, np.nan)


def box_mean(d, w, size):
    """The mean of d over a size x size box where w (0/1), NaN where the box holds fewer than `size` cells of it (a
    sidewalk 3 m wide fills an eighth of a 21 m box: its mean is the mean along it)."""
    s = ndimage.uniform_filter(np.where(w, d, 0.0), size, mode="constant")
    c = ndimage.uniform_filter(w.astype(float), size, mode="constant")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(c * size * size >= size - 0.5, s / c, np.nan)


class Solid:
    """Whether points lie on solid ground under open sky (the module's docstring)."""

    def __init__(self, areas, pts, ln):
        bb = F.bbox(pts, 300)
        osm = zg.osm_covers(osm_local.ways(over, bbox=bb), F) if osm_local.available() else []
        polys = [shapely.Polygon(np.asarray(a["r"])[:, :2]).buffer(0) for a in areas if a["l"] >= 1 and len(a["r"]) >= 3]
        self.cover = shapely.STRtree([p for p in polys + osm if not p.is_empty])
        ch = zg.osm_covers(osm_local.ways(zg.is_changing, bbox=bb), F) if osm_local.available() else []
        self.changing = shapely.STRtree([p for p in ch if not p.is_empty])
        geo = os.path.join(ROOT, "data", f"line{ln}.geo.json")
        t = json.load(open(geo, encoding="utf-8")).get("trees", []) if os.path.exists(geo) else []
        t = np.array([[a, b] for a, b, k in t if k in TREE_KINDS], float).reshape(-1, 2)
        self.trees = shapely.STRtree(shapely.points(t[:, 0], t[:, 1]))
        fills = []
        if os.path.exists(ipr_pits.FILLS):  # (ipr_pits.load's cells: the pits' and the ramps')
            d = json.load(open(ipr_pits.FILLS, encoding="utf-8"))
            fills = [c[:2] for key in ("filled", "ramps") for p in d.get(key) or [] for c in p["cells"]]
        self.fills = np.unique(np.array([i * 100003 + j for i, j in fills], np.int64))
        self.counts = {"cover": 0, "tree": 0, "fill": 0, "changing": 0}

    def __call__(self, x, y, i=None, j=None, count=False):
        p = shapely.points(x, y)
        bad = np.zeros(len(x), bool)
        for name, tree, dist in (("cover", self.cover, EDGE), ("tree", self.trees, CROWN), ("changing", self.changing, 0.0)):
            k = np.unique(tree.query(p, predicate="dwithin", distance=dist)[0]) if len(tree) else np.zeros(0, int)
            if count:
                self.counts[name] += int((~bad[k]).sum())
            bad[k] = True
        if i is not None and len(self.fills):
            f = np.isin(i * 100003 + j, self.fills)
            if count:
                self.counts["fill"] += int((f & ~bad).sum())
            bad |= f
        return ~bad


def over(t):
    """What stands over the ground (OSM): a building, a bridge, a covered way, a passage through a building; not a tunnel
    under the street (the street over it is solid ground)."""
    return ("building" in t or t.get("man_made") == "bridge"
            or (("highway" in t or "railway" in t or "waterway" in t)
                and (t.get("bridge", "no") != "no" or t.get("covered", "no") != "no" or t.get("tunnel") == "building_passage")))


def route_samples(path):
    """Lines LATS m either side of the route, a sample every 1 m: (lat index, sample index, x, y)."""
    P = np.asarray(path, float)
    seg = np.hypot(*np.diff(P, axis=0).T)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    u = np.arange(0.0, s[-1], 1.0)
    x, y = np.interp(u, s, P[:, 0]), np.interp(u, s, P[:, 1])
    k = np.clip(np.searchsorted(s, u, side="right") - 1, 0, len(seg) - 1)
    d = np.diff(P, axis=0)[k] / np.maximum(seg[k], 1e-9)[:, None]
    out = []
    for li, lat in enumerate(LATS):
        out.append(np.column_stack([np.full(len(u), li), np.arange(len(u)), x - d[:, 1] * lat, y + d[:, 0] * lat]))
    return np.concatenate(out)


def rail_samples(paths):
    """Stations every RAIL_STEP m along the surveyed tracks with heights: (path, station, x, y, top of rail)."""
    out = []
    for pi, p in enumerate(paths):
        c = [q for q in p["coords"] if len(q) > 2 and q[2] is not None and q[2] >= zg.FLOOR]
        if len(c) < 2:
            continue
        C = np.asarray(c, float)
        seg = np.hypot(*np.diff(C[:, :2], axis=0).T)
        if (seg > 50).any():  # (a gap in the heights: the stretch is not interpolated)
            continue
        s = np.concatenate([[0.0], np.cumsum(seg)])
        u = np.arange(0.0, s[-1], RAIL_STEP)
        out.append(np.column_stack([np.full(len(u), pi), np.arange(len(u)), np.interp(u, s, C[:, 0]),
                                    np.interp(u, s, C[:, 1]), np.interp(u, s, C[:, 2])]))
    return np.concatenate(out) if out else np.zeros((0, 5))


def edge_steps(ring, poly, sample):
    """IPR's step across an area's outline every 1 m: the height ACROSS[0] m outside minus ACROSS[0] m inside, less the
    slope from there out to ACROSS[1] m either side (a crossfall's fall over the edge is no kerb). sample(x, y) reads IPR
    in the city's frame. Returns the points on the outline, their outward normals and the steps."""
    t = np.arange(0.5, ring.L, 1.0)
    xy = shapely.get_coordinates(shapely.line_interpolate_point(ring.line, t))
    d = (shapely.get_coordinates(shapely.line_interpolate_point(ring.line, np.minimum(t + 0.25, ring.L)))
         - shapely.get_coordinates(shapely.line_interpolate_point(ring.line, np.maximum(t - 0.25, 0.0))))
    nrm = np.column_stack([d[:, 1], -d[:, 0]]) / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
    flip = shapely.contains_xy(poly, xy[:, 0] + 0.3 * nrm[:, 0], xy[:, 1] + 0.3 * nrm[:, 1])
    nrm[flip] *= -1
    o1, i1, o3, i3 = (sample(*(xy + s * a * nrm).T) for a in ACROSS for s in (1, -1))
    return xy, nrm, (o1 - i1) - ((o3 - o1) + (i1 - i3)) / 2


def tram_edges(areas, T, sample, B=None):
    """Where the tracks run (the class of the level-0 area holding each 1 m station, of those within 15 m of one), and
    each tram area's edge near a track (NEAR_TRACK) by the class across it: IPR's step (edge_steps) and the survey's
    (its ring's height across minus the tram ring's). The survey's line between two areas carries one height, so a class
    pair with no kerb of its own (tram | road) leaves the kerb to IPR."""
    A = [a for a in areas if a["l"] == 0 and len(a["r"]) >= 3]
    polys = [zg.with_holes(a) for a in A]
    tree = shapely.STRtree(polys)
    cls = np.array([a["c"] for a in A], object)
    P = shapely.points(T[:, 2], T[:, 3])
    if B is not None:
        keep = shapely.contains(B, P)
        T, P = T[keep], P[keep]
    pi, ai = tree.query(P, predicate="within")
    held = np.full(len(T), "(none)", object)
    held[pi] = cls[ai]
    q = np.unique(tree.query(P, predicate="dwithin", distance=15.0)[0])
    where = {}
    for v in held[q]:
        where[v] = where.get(v, 0) + 1
    rtree = shapely.STRtree(P)
    edges = {}
    for k, a in enumerate(A):
        if a["c"] != "tram" or (B is not None and not polys[k].intersects(B)):
            continue
        ring = Ring(a["r"])
        if not ring.ok:
            continue
        xy, nrm, st = edge_steps(ring, polys[k], sample)
        pts = shapely.points(xy[:, 0], xy[:, 1])
        trk = np.zeros(len(xy), bool)
        trk[np.unique(rtree.query(pts, predicate="dwithin", distance=NEAR_TRACK)[0])] = True
        if B is not None:
            trk &= shapely.contains(B, pts)
        zt = ring.at(xy[:, 0], xy[:, 1])[0]
        qi, qa = tree.query(shapely.points(xy[:, 0] + 0.3 * nrm[:, 0], xy[:, 1] + 0.3 * nrm[:, 1]), predicate="within")
        seen = np.zeros(len(xy), bool)
        for s, b in zip(qi, qa):
            if b == k or seen[s] or not trk[s] or not np.isfinite(st[s]):
                continue
            seen[s] = True
            zs = np.nan
            rb = Ring(A[b]["r"])
            if rb.ok:
                z, dd = rb.at(xy[s:s + 1, 0], xy[s:s + 1, 1])
                zs = z[0] - zt[s] if dd[0] < 0.3 else np.nan
            edges.setdefault(cls[b], []).append((st[s], zs))
    out = {"where": where, "edges": {}}
    for c, v in edges.items():
        s = np.array([q[0] for q in v])
        z = np.array([q[1] for q in v])
        z = z[np.isfinite(z)]
        out["edges"][c] = {"m": len(s), "flush": round(float(np.mean(np.abs(s) < FLUSH) * 100), 1),
                           "lower": round(float(np.mean(s <= -KERB) * 100), 1),
                           "higher": round(float(np.mean(s >= KERB) * 100), 1), "median": round(float(np.median(s)), 3),
                           "surveyKerb": round(float(np.mean(np.abs(z) >= KERB) * 100), 1) if len(z) else None}
    return out


def waves(z, cls, line, k):
    """lint.js streetWaviness on one source: z, cls per sample, `line` the line's id, k the sample's index along it;
    returns (samples read, over WAVE) per class, over windows where every sample is finite in `z`."""
    out = {}
    order = np.lexsort((k, line))
    z, cls, line, k = z[order], cls[order], line[order], k[order]
    h = WIN // 2
    n = len(z)
    for i in range(h, n - h):
        c = cls[i]
        if c is None or not np.isfinite(z[i]):
            continue
        a, b = i - h, i + h + 1
        if line[a] != line[i] or line[b - 1] != line[i] or k[b - 1] - k[a] != WIN - 1:
            continue
        w = z[a:b]
        if not np.isfinite(w).all() or any(cls[q] != c for q in range(a, b)):
            continue
        o = out.setdefault(c, [0, 0])
        o[0] += 1
        o[1] += int(abs(z[i] - w.mean()) > WAVE)
    return out


def waves_all(Z, cls, line, k):
    """waves() of every source over the same windows: a window counts only where every source has its samples."""
    ok = np.all([np.isfinite(Z[s]) for s in SOURCES if s in Z], axis=0)
    return {s: waves(np.where(ok, Z[s], np.nan), cls, line, k) for s in Z}


def stats(d):
    d = d[np.isfinite(d)]
    if not len(d):
        return None
    med = float(np.median(d))
    return {"n": int(len(d)), "median": round(med, 3), "spread": round(float(np.percentile(np.abs(d - med), 80)), 3),
            "p5": round(float(np.percentile(d, 5)), 3), "p95": round(float(np.percentile(d, 95)), 3),
            **{f"within{int(w * 100)}": round(float((np.abs(d) <= w).mean() * 100), 1) for w in WITHIN}}


def run_line(ln, ipr, rails, box=None, top=8):
    """The bench on one line (box: (x0, y0, x1, y1) to read only there)."""
    line = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
    areas = json.load(open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8"))["areas"]
    pts = line["path"] + line.get("pathBack", [])
    if box:
        pts = [(box[0], box[1]), (box[2], box[3])]
    solid = Solid(areas, pts, ln)
    import street_profile
    try:
        sq, meta = street_profile.read_streets(ln, ROOT)
    except OSError:
        sq, meta = {}, None
    built = Built(sq, meta)

    cand = [k for k, a in enumerate(areas) if a["l"] == 0 and a["c"] in PAVED and len(a["r"]) >= 3]
    polys = [zg.with_holes(areas[k]) for k in cand]
    tree = shapely.STRtree(polys)
    B = shapely.box(*box) if box else None

    def assign(x, y):
        """The candidate area (index into cand) holding each point, -1 for none."""
        p, a = tree.query(shapely.points(x, y), predicate="within")
        out = np.full(len(x), -1)
        out[p] = a
        return out

    R = route_samples(line["path"])
    if B is not None:
        R = R[shapely.contains_xy(B, R[:, 2], R[:, 3])]
    r_area = assign(R[:, 2], R[:, 3])
    r_ok = solid(R[:, 2], R[:, 3])
    rz = {s: np.full(len(R), np.nan) for s in SOURCES}
    near = shapely.contains_xy(B if B is not None else shapely.box(*shapely.MultiPoint(np.asarray(line["path"])).bounds).buffer(200),
                               rails[:, 2], rails[:, 3])
    T = rails[near]
    t_area = assign(T[:, 2], T[:, 3])
    t_ok = solid(T[:, 2], T[:, 3])
    tz = {s: np.full(len(T), np.nan) for s in SOURCES}

    acc = {}  # class: {"tri": [d], "smooth": [d], "bands": [[short, mid, long] squares], "areas": [area medians]}
    places = []
    nareas = 0
    for ci, k in enumerate(cand):
        a, poly = areas[k], polys[ci]
        if B is not None and not poly.intersects(B):
            continue
        rings = [Ring(a["r"])] + [Ring(h) for h in a.get("h", []) if len(h) >= 3]
        rings = [r for r in rings if r.ok]
        if not rings or poly.is_empty:
            continue
        x0, y0, x1, y1 = poly.bounds
        E0, N0 = F.to_jtsk(x0, y1)
        E1, N1 = F.to_jtsk(x1, y0)
        i0, i1 = int(math.floor(E0 - ipr.e0)) - 1, int(math.ceil(E1 - ipr.e0)) + 1
        j0, j1 = int(math.floor(ipr.n0 - N0)) - 1, int(math.ceil(ipr.n0 - N1)) + 1
        I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        cx, cy = F.from_jtsk(ipr.e0 + I, ipr.n0 - J)
        cx, cy = np.asarray(cx, float), np.asarray(cy, float)
        inside = shapely.contains_xy(poly, cx, cy)
        if B is not None:
            inside &= shapely.contains_xy(B, cx, cy)
        if inside.sum() < 1:
            continue
        nareas += 1
        g = np.full(inside.shape, np.nan)
        g[inside] = ipr.cells(I[inside], J[inside])
        ok = inside & np.isfinite(g)
        sol = np.zeros(inside.shape, bool)
        sol[ok] = solid(cx[ok], cy[ok], I[ok], J[ok], count=True)
        sm = membrane(inside, rings, cx, cy)
        tr = np.full(inside.shape, np.nan)
        tr[inside] = tri_surface(poly, rings, cx[inside], cy[inside])
        c = a["c"]
        A = acc.setdefault(c, {"tri": [], "smooth": [], "bands": [], "areas": [], "inward": [], "m2": 0.0})
        A["m2"] += poly.area
        d_sm = np.where(sol, sm - g, np.nan)
        d_tr = np.where(sol, tr - g, np.nan)
        A["tri"].append(d_tr[np.isfinite(d_tr)])
        A["smooth"].append(d_sm[np.isfinite(d_sm)])
        w = np.isfinite(d_sm)
        if w.any():
            dist = np.min([shapely.distance(r.line, shapely.points(cx[w], cy[w])) for r in rings], axis=0)
            A["inward"].append(np.column_stack([np.searchsorted(INWARD, dist), d_sm[w]]))
        if w.sum() >= 4:
            med = float(np.median(d_sm[w]))
            A["areas"].append((med, int(w.sum())))
            r = np.where(w, d_sm - med, 0.0)
            m5, m21 = box_mean(r, w, BANDS[0]), box_mean(r, w, BANDS[1])
            q = w & np.isfinite(m5) & np.isfinite(m21)
            A["bands"].append(np.column_stack([(r - m5)[q], (m5 - m21)[q], m21[q]]))
            places += area_places(a, ci, k, d_sm, w, med, g, cx, cy, rings)
        # the route's and the rails' samples in this area
        for S, Zs, sel in ((R, rz, r_area == ci), (T, tz, t_area == ci)):
            if not sel.any():
                continue
            x, y = S[sel, 2], S[sel, 3]
            e, n = F.to_jtsk(x, y)
            Zs["ipr"][sel] = ipr.sample(e, n)
            Zs["tri"][sel] = tri_surface(poly, rings, x, y)
            Zs["smooth"][sel] = bilinear(sm, cx[0, 0], cy[0, 0], x, y)
            Zs["built"][sel] = built.at("road" if c in ROAD else "sidewalk" if c == "sidewalk" else None, x, y)
    # waves along the route
    cls = np.array([areas[cand[ai]]["c"] if (ai >= 0 and ok) else None for ai, ok in zip(r_area, r_ok)], object)
    for s in SOURCES:
        rz[s] = np.where(r_ok, rz[s], np.nan)
    W = waves_all(rz, cls, R[:, 0], R[:, 1])
    W_nobuilt = waves_all({s: rz[s] for s in SOURCES if s != "built"}, cls, R[:, 0], R[:, 1])
    # the rails
    for s in SOURCES:
        tz[s] = np.where(t_ok & (t_area >= 0), tz[s], np.nan)
    rail = {s: stats(tz[s] - T[:, 4]) for s in SOURCES}
    tcls = np.array(["rail" if (ai >= 0 and ok) else None for ai, ok in zip(t_area, t_ok)], object)
    rail_w = waves_all({s: tz[s] - T[:, 4] for s in SOURCES if s != "built"}, tcls, T[:, 0], T[:, 1])
    rail_wb = waves_all({s: tz[s] - T[:, 4] for s in SOURCES}, tcls, T[:, 0], T[:, 1])
    te = tram_edges(areas, T, lambda x, y: ipr.sample(*F.to_jtsk(x, y)), B)
    return report(ln, acc, places, W, W_nobuilt, rail, rail_w, rail_wb, solid.counts, nareas, top, te)


class Built:
    """The street as built (street_profile.read_streets), bilinear on its 0.5 m grid within one class."""

    def __init__(self, sq, meta):
        self.sq, self.meta = sq, meta

    def at(self, kind, x, y):
        out = np.full(len(x), np.nan)
        if not self.meta or kind is None:
            return out
        cell, g = self.meta["cell"], self.meta["grid"]
        kk = 2 if kind == "road" else 3
        i, j = np.floor(x / cell).astype(int), np.floor(y / cell).astype(int)
        for key in set(zip(i.tolist(), j.tolist())):
            if key not in self.sq:
                continue
            m = (i == key[0]) & (j == key[1])
            x0, y1 = self.sq[key][0], self.sq[key][1]
            # (cell centres half a grid in: the grid's (0, 0) at (x0 + g / 2, y1 - g / 2))
            out[m] = bilinear(self.sq[key][kk], 0.0, 0.0, (x[m] - x0) / g - 0.5, -((y1 - y[m]) / g - 0.5))
        return out


def area_places(a, ci, k, d, w, med, g, cx, cy, rings):
    """The places over PLACE m in one area, each with its cause."""
    out = []
    peak_of = lambda m: np.unravel_index(np.argmax(np.where(m, np.abs(d), -1)), d.shape)  # noqa: E731
    if abs(med) > PLACE:
        j, i = peak_of(w)
        return [{"cause": "area off", "c": a["c"], "area": k, "cells": int(w.sum()), "off": round(med, 2),
                 "x": round(float(cx[j, i]), 1), "y": round(float(cy[j, i]), 1)}]
    big = w & (np.abs(d) > PLACE)
    if not big.any():
        return out
    lab, n = ndimage.label(big, np.ones((3, 3)))
    gmax = ndimage.maximum_filter(np.where(np.isfinite(g), g, -1e9), 5)
    gmin = ndimage.minimum_filter(np.where(np.isfinite(g), g, 1e9), 5)
    for q in range(1, n + 1):
        m = lab == q
        if m.sum() < PLACE_CELLS:
            continue
        j, i = peak_of(m)
        off = float(d[j, i])
        # (by its peak: a hill inside a yard reaches its outline somewhere, and is no outline's error)
        dist = rings_at(rings, cx[j:j + 1, i], cy[j:j + 1, i])[1][0]
        if dist <= NEAR_OUTLINE:
            cause = "outline at a step" if gmax[j, i] - gmin[j, i] >= STEP * abs(off) else "outline off"
        else:
            cause = "inside, lidar higher" if off < 0 else "inside, lidar lower"
        out.append({"cause": cause, "c": a["c"], "area": k, "cells": int(m.sum()), "off": round(off, 2),
                    "x": round(float(cx[j, i]), 1), "y": round(float(cy[j, i]), 1)})
    return out


def report(ln, acc, places, W, Wnb, rail, rail_w, rail_wb, counts, nareas, top, te):
    print(f"\n== line {ln}: {nareas} street areas read; cells left out: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()))
    print(f"  {'class':9} {'m2':>9} {'cells':>8}  {'surface':7} {'median':>7} {'spread':>6} {'p5':>6} {'p95':>6} "
          f"{'<5cm':>5} {'<10cm':>5} {'<20cm':>5}   rms <5 m / 5-21 m / >21 m   areas |med| >0.1 / >0.3 m")
    out = {"classes": {}, "waves": {}, "rails": rail, "railWaves": {}, "places": [], "leftOut": counts}
    order = [c for c in PAVED if c in acc]

    def total(classes):
        return {"m2": sum(acc[c]["m2"] for c in classes),
                **{key: [x for c in classes for x in acc[c][key]] for key in ("tri", "smooth", "bands", "areas", "inward")}}
    groups = {"streets": total([c for c in order if c != "paved"]), "all": total(order)}  # (paved: yards, #638)
    for c in order + list(groups):
        A = acc[c] if c in acc else groups[c]
        row = {"m2": round(A["m2"])}
        for s in ("tri", "smooth"):
            d = np.concatenate(A[s]) if A[s] else np.zeros(0)
            st = stats(d)
            row[s] = st
            if st is None:
                continue
            extra = ""
            if s == "smooth":
                bands = np.concatenate(A["bands"]) if A["bands"] else np.zeros((0, 3))
                rms = np.sqrt((bands ** 2).mean(axis=0)) if len(bands) else np.full(3, np.nan)
                meds = np.array([m for m, _ in A["areas"]])
                row["bandsRms"] = [round(float(v), 3) for v in rms]
                row["areasOff"] = [int((np.abs(meds) > 0.1).sum()), int((np.abs(meds) > 0.3).sum()), len(meds)]
                extra = (f"   {rms[0]:.3f} / {rms[1]:.3f} / {rms[2]:.3f}          "
                         f"{row['areasOff'][0]} / {row['areasOff'][1]} of {row['areasOff'][2]}")
            first = s == "tri"
            print(f"  {c if first else '':9} {format(A['m2'], ',.0f') if first else '':>9} "
                  f"{st['n'] if first else '':>8}  {s:7} {st['median']:+7.3f} {st['spread']:6.3f} {st['p5']:+6.2f} "
                  f"{st['p95']:+6.2f} {st['within5']:5.1f} {st['within10']:5.1f} {st['within20']:5.1f}{extra}")
        if A["inward"]:
            q = np.concatenate(A["inward"])
            edges = (0,) + INWARD
            row["inward"] = {f"{lo}-{hi}" if hi else f"{lo}+": (round(float(np.median(q[q[:, 0] == b, 1])), 3), int((q[:, 0] == b).sum()))
                             for b, (lo, hi) in enumerate(zip(edges, INWARD + (None,))) if (q[:, 0] == b).any()}
            print(f"  {'':9} {'':>9} {'':>8}  {'':7} smooth - IPR by distance in from the outline: "
                  + ", ".join(f"{k} m {v[0]:+.3f}" for k, v in row["inward"].items()))
        out["classes"][c] = row
    print("  waves (lint streetWaviness on solid samples; every source over the same windows), over 8 cm / read:")
    for label, WW in (("with the built street (road, tram, parking, sidewalk)", W), ("every street class (no built)", Wnb)):
        cls = sorted({c for s in WW for c in WW[s]})
        tot = {s: [sum(WW[s][c][0] for c in WW[s]), sum(WW[s][c][1] for c in WW[s])] for s in WW}
        n = max(v[0] for v in tot.values()) if tot else 0
        print(f"    {label}: {n} samples; " + ", ".join(
            f"{s} {tot[s][1]} ({tot[s][1] / max(tot[s][0], 1) * 100:.1f} %)" for s in WW))
        for c in cls:
            print(f"      {c:9} " + ", ".join(f"{s} {WW[s].get(c, [0, 0])[1]}/{WW[s].get(c, [0, 0])[0]}" for s in WW))
        out["waves"][label] = WW
    print("  the rails (source - top of rail on solid street cells): median, p5 / p95, within 10 cm; waves along the track")
    for s in SOURCES:
        st = rail[s]
        if st:
            ww = (rail_wb if s == "built" else rail_w)[s].get("rail", [0, 0])
            print(f"    {s:7} {st['n']:6} stations  {st['median']:+.3f}  {st['p5']:+.2f} / {st['p95']:+.2f}  "
                  f"{st['within10']:5.1f} %   waves {ww[1]}/{ww[0]} ({ww[1] / max(ww[0], 1) * 100:.1f} %)")
    out["railWaves"] = {"sources": rail_w, "withBuilt": rail_wb}
    n = sum(te["where"].values())
    print(f"  the track's 1 m stations within 15 m of a level-0 area ({n}), by the area holding them: " + ", ".join(
        f"{c} {v / n * 100:.1f} %" for c, v in sorted(te["where"].items(), key=lambda kv: -kv[1])[:6]))
    print(f"  a tram area's edge within {NEAR_TRACK:g} m of a track, by the class across (IPR's step out - in, the slope"
          f" taken out; the survey's rings' step):")
    for c, e in sorted(te["edges"].items(), key=lambda kv: -kv[1]["m"]):
        if e["m"] >= 30:
            print(f"    tram | {c:9} {e['m']:6} m  flush {e['flush']:5.1f} %  {c} {KERB * 100:g} cm or more lower"
                  f" {e['lower']:5.1f} %, higher {e['higher']:5.1f} %  median {e['median']:+.3f}  survey's step"
                  f" {e['surveyKerb']} %")
    out["track"] = te
    # the places
    by = {}
    for p in places:
        by.setdefault(p["cause"], []).append(p)
    print(f"  places over {PLACE} m (smooth - IPR, {PLACE_CELLS} cells or more): {len(places)}")
    named = []
    for cause in sorted(by, key=lambda k: -sum(p["cells"] for p in by[k])):
        L = sorted(by[cause], key=lambda p: -p["cells"])
        print(f"    {cause:22} {len(L):5} places, {sum(p['cells'] for p in L):7,} m2; by class: " + ", ".join(
            f"{c} {sum(1 for p in L if p['c'] == c)}" for c in PAVED if any(p["c"] == c for p in L)))
        named += L[:top]
    if named:
        try:
            lat, lon = F.ll(np.array([p["x"] for p in named]), np.array([p["y"] for p in named]))
            for p, la, lo in zip(named, np.atleast_1d(lat), np.atleast_1d(lon)):
                p["lat"], p["lon"] = round(float(la), 6), round(float(lo), 6)
        except SystemExit:
            pass
        for p in named:
            print(f"      {p['cause']:22} {p['c']:9} area {p['area']:5} {p['cells']:6} m2  {p['off']:+6.2f} m  "
                  f"({p['x']}, {p['y']})  {p.get('lat', '')}, {p.get('lon', '')}")
    out["places"] = places
    return out


def main():
    top = int(arg("--top", "8"))
    ipr = IprDtm(fills=None)
    print("reading the surveyed tracks ...", flush=True)
    rails = rail_samples(di_data()[1] + archive_data()[2])
    box, lines = None, arg("--lines", "9,17,22,23,37").split(",")
    name = arg("--place")
    if name:
        import ground_place
        pl = ground_place.places()[name]
        lines, at, reach = [str(pl["line"])], pl["at"], float(pl.get("reach", 150))
        box = (at[0] - reach, at[1] - reach, at[0] + reach, at[1] + reach)
    elif arg("--at"):
        at = [float(v) for v in arg("--at").split(",")]
        reach = float(arg("--reach", "150"))
        lines = [arg("--line")]
        box = (at[0] - reach, at[1] - reach, at[0] + reach, at[1] + reach)
    result = {"box": box}
    for ln in lines:
        result[ln] = run_line(ln, ipr, rails, box, top)
    out = arg("--json", os.path.join(ROOT, "reports", "survey-planes" + (f"-{name or 'at'}" if box else "") + ".json"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("\nwritten", out)


if __name__ == "__main__":
    main()
