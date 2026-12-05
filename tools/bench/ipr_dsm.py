# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR's surface model (tools/ipr_dsm.py, photogrammetric, spring 2026) against what is known, per line (#1052):

- **open street:** the survey's road, tram and parking areas on the ground (level 0), on a STEP grid at least INSET
  inside each, the surface against IPR's terrain raster (lidar 2023, as it is: IprDtm(fills=None)). What stands on
  a street (cars, trees, lamps) lifts the surface: the share far over the terrain says how much.
- **decks:** every area the survey has on a deck (level 1: the deck itself, its road, tram, sidewalks), the same grid,
  the surface against the survey's own height there (linear between the area's outline's points), and against the
  Mosty 3D model's top where it has one (tools/mosty3d.py: photogrammetry of 2001-2008, its top 0-0.5 m over the
  surveyed decks, docs/knowledge.md). The terrain has the ground under the deck there, not the deck.

    python -P -E tools/bench/ipr_dsm.py [--lines 9,17,22,23,37] [--json OUT]

Per line and kind: the points, the peak (the most common difference, 2 cm bins within 1 m), the median and the 10th
and 90th percentiles of the surface less the reference, the share within 0.10 and 0.20 m, and the share over 1 m.
"""
import argparse
import json
import os
import sys

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

STEP = 2.0    # m: the grid the points lie on
INSET = 1.5   # m: the points this far inside an area at least (its edges: kerbs, walls, the deck's parapet)
OPEN = ("road", "tram", "parking")
NEAR = 60.0       # m: the buildings looked at, within this of the line's route (what the tram passes)
STANDS = 2.5      # m: a survey building whose surface stands this much over the terrain (median inside) is there
TALL, SMOOTH = 3.0, 0.2   # m: a cell this far over the terrain whose 3 x 3 cells' spread is under SMOOTH: a roof, not a tree
LEAST = 40        # m2: a patch of such cells outside every survey building and bridge this big: a building the survey lacks


def grid_in(poly, step=STEP, inset=INSET):
    """The STEP grid's points (whole multiples of step) at least `inset` inside `poly`: (n, 2)."""
    inner = poly.buffer(-inset)
    if inner.is_empty:
        return np.zeros((0, 2))
    x0, y0, x1, y1 = inner.bounds
    xs = np.arange(np.ceil(x0 / step) * step, x1, step)
    ys = np.arange(np.ceil(y0 / step) * step, y1, step)
    if not len(xs) or not len(ys):
        return np.zeros((0, 2))
    X, Y = np.meshgrid(xs, ys)
    P = np.column_stack([X.ravel(), Y.ravel()])
    return P[shapely.contains_xy(inner, P[:, 0], P[:, 1])]


def survey_at(ring, P):
    """The survey's height at points P inside an area: linear between its outline's points (NaN where they span no
    triangle)."""
    from scipy.interpolate import LinearNDInterpolator
    R = np.asarray(ring, float)
    if len(R) < 3 or R.shape[1] < 3:
        return np.full(len(P), np.nan)
    try:
        return LinearNDInterpolator(R[:, :2], R[:, 2])(P)
    except Exception:   # (a flat outline: its points in a line)
        return np.full(len(P), np.nan)


def stats(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if not len(d):
        return {"points": 0}
    a = np.abs(d)
    # (the peak: the most common difference in 2 cm bins within 1 m, what the bare street or deck says, under the
    # cars, trees and lamps that lift the median)
    h, edges = np.histogram(d, bins=100, range=(-1.0, 1.0))
    peak = float(edges[int(np.argmax(h))] + 0.01) if h.any() else float("nan")
    return {"points": int(len(d)), "peak m": round(peak, 2), "median m": round(float(np.median(d)), 3),
            "p10 m": round(float(np.percentile(d, 10)), 3), "p90 m": round(float(np.percentile(d, 90)), 3),
            "within 0.10 m %": round(100 * float((a <= 0.10).mean()), 1),
            "within 0.20 m %": round(100 * float((a <= 0.20).mean()), 1),
            "over 1 m %": round(100 * float((d > 1.0).mean()), 1)}


def lod2(ln, corridor):
    """IPR's LOD2 buildings of a line (data/lineN.geo.json `buildings`, data/lineN.bld.bin; the bridges left out) that
    reach into `corridor`: [(footprint, triangles (n, 3, 3))], in the city frame."""
    from shapely.ops import unary_union
    geo = json.load(open(os.path.join(ROOT, "data", f"line{ln}.geo.json"), encoding="utf-8"))["buildings"]
    raw = open(os.path.join(ROOT, "data", geo["file"]), "rb").read()
    out = []
    for ch in geo["chunks"]:
        v = np.frombuffer(raw, dtype="<i2", count=ch["n"] * 3, offset=ch["v"] * 6).reshape(-1, 3) * geo["q"] + ch["o"]
        start = 0
        for bi, cnt in enumerate(ch["b"]):
            t = v[start:start + cnt].reshape(-1, 3, 3)
            start += cnt
            if ch.get("k", [0] * len(ch["b"]))[bi] != 0:
                continue
            polys = shapely.polygons(t[:, :, :2])
            ok = shapely.area(polys) > 1e-3
            if not ok.any():
                continue
            foot = unary_union(polys[ok]).buffer(0.05).buffer(-0.05)
            if foot.area >= 25 and foot.intersects(corridor):
                out.append((foot, t[ok]))
    return out


def top_at(tris, P):
    """The highest of `tris` (n, 3, 3) over points P (m, 2): NaN where none is."""
    out = np.full(len(P), -np.inf)
    for (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) in tris:
        d = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(d) < 1e-9:
            continue
        a = ((y1 - y2) * (P[:, 0] - x2) + (x2 - x1) * (P[:, 1] - y2)) / d
        b = ((y2 - y0) * (P[:, 0] - x2) + (x0 - x2) * (P[:, 1] - y2)) / d
        inside = (a >= -1e-6) & (b >= -1e-6) & (a + b <= 1 + 1e-6)
        out[inside] = np.maximum(out[inside], (a * z0 + b * z1 + (1 - a - b) * z2)[inside])
    out[~np.isfinite(out)] = np.nan
    return out


def buildings(ln, dsm, dtm, bridges=None, near=NEAR):
    """The surface's age against IPR's LOD2 buildings within `near` of the line's route: the buildings whose surface
    does not stand STANDS over the terrain (gone, or built over since), the surface's roofs against the models' (the
    difference at every point), and the surface's roofs (TALL, SMOOTH) of LEAST or more outside every building,
    bridge and street area (built since the models)."""
    from scipy import ndimage
    from geo import ORIGIN
    L = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
    route = shapely.LineString([p[:2] for p in L["path"]])
    corridor = route.buffer(near)
    blds = lod2(ln, corridor)
    polys = [f for f, _ in blds]
    low, standing, roof = [], 0, []
    for p, tris in blds:
        P = grid_in(p, STEP, 1.0)
        if not len(P):
            continue
        E, N = P[:, 0] + ORIGIN[0], P[:, 1] + ORIGIN[1]
        s = dsm.sample(E, N)
        dz = np.nanmedian(s - dtm.sample(E, N))
        roof.append(s - top_at(tris, P))
        if dz >= STANDS:
            standing += 1
        elif np.isfinite(dz):
            c = p.representative_point()
            low.append((round(p.area), round(float(dz), 2), round(c.x), round(c.y)))
    # (the surface's roofs outside them: the corridor's cells, a window of the file's tiles at a time)
    areas = json.load(open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8"))["areas"]
    streets = [shapely.Polygon([q[:2] for q in a["r"]]) for a in areas if a["c"] in OPEN + ("sidewalk",) and len(a["r"]) >= 3]
    known = shapely.union_all([shapely.make_valid(g) for g in streets] + [p.buffer(1.5) for p in polys]
                              + [f for f in (bridges.footprints if bridges is not None else [])
                                 if f.intersects(corridor)]).intersection(corridor)
    free = corridor.difference(known)
    shapely.prepare(free)
    x0, y0, x1, y1 = corridor.bounds
    W = 256
    new = []
    for wx in np.arange(np.floor(x0), x1, W):
        for wy in np.arange(np.floor(y0), y1, W):
            if not free.intersects(shapely.box(wx, wy, wx + W, wy + W)):
                continue
            xs, ys = wx + 0.5 + np.arange(W), wy + 0.5 + np.arange(W)
            X, Y = np.meshgrid(xs, ys)
            E, N = X + ORIGIN[0], Y + ORIGIN[1]
            i = np.round(E - dsm.e0).astype(np.int64)
            j = np.round(dsm.n0 - N).astype(np.int64)
            s = dsm.cells(i, j).astype(float)
            g = dtm.sample(E.ravel(), N.ravel()).reshape(E.shape)
            m1, m2 = ndimage.uniform_filter(np.nan_to_num(s), 3), ndimage.uniform_filter(np.nan_to_num(s) ** 2, 3)
            spread = np.sqrt(np.maximum(m2 - m1 * m1, 0))
            mask = (s - g > TALL) & (spread < SMOOTH) & shapely.contains_xy(free, X, Y)
            lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
            if not n:
                continue
            size = np.bincount(lab.ravel())[1:]
            for k in np.flatnonzero(size >= LEAST):
                yy, xx = np.nonzero(lab == k + 1)
                new.append((int(size[k]), round(float(np.median((s - g)[yy, xx])), 1), round(float(xs[xx].mean())),
                            round(float(ys[yy].mean()))))
    low.sort(reverse=True)
    new.sort(reverse=True)
    return {"LOD2 buildings": len(polys), "standing": standing, "low": len(low), "low, largest (m2, m, x, y)": low[:8],
            "roofs: surface - LOD2": stats(np.concatenate(roof) if roof else []),
            "roofs no model has": len(new), "their m2": int(sum(n[0] for n in new)),
            "roofs, largest (m2, m, x, y)": new[:8]}


def line(ln, dsm, dtm, bridges=None):
    from geo import ORIGIN
    areas = json.load(open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8"))["areas"]
    out = {}
    P, Z = [], []
    for a in areas:
        if a["c"] in OPEN and a.get("l", 0) == 0 and len(a["r"]) >= 3:
            p = grid_in(shapely.Polygon([q[:2] for q in a["r"]]))
            if len(p):
                P.append(p)
                Z.append(survey_at(a["r"], p))
    P = np.vstack(P) if P else np.zeros((0, 2))
    Z = np.concatenate(Z) if Z else np.zeros(0)
    E, N = P[:, 0] + ORIGIN[0], P[:, 1] + ORIGIN[1]
    s, g = dsm.sample(E, N), dtm.sample(E, N)
    out["open street: surface - terrain"] = stats(s - g)
    out["open street: surface - survey"] = stats(s - Z)
    out["open street: terrain - survey"] = stats(g - Z)
    dd, dg, dm, mz, n_areas = [], [], [], [], 0
    for a in areas:
        if a.get("l", 0) != 1 or len(a["r"]) < 3:
            continue
        P = grid_in(shapely.Polygon([q[:2] for q in a["r"]]))
        if not len(P):
            continue
        n_areas += 1
        z = survey_at(a["r"], P)
        E, N = P[:, 0] + ORIGIN[0], P[:, 1] + ORIGIN[1]
        s = dsm.sample(E, N)
        dd.append(s - z)
        dg.append(dtm.sample(E, N) - z)
        if bridges is not None:   # (the model's top at each point, where it has one)
            m = np.array([bridges.top(float(x), float(y))[0] for x, y in P], dtype=float)
            dm.append(s - m)
            mz.append(m - z)
    dd = np.concatenate(dd) if dd else np.zeros(0)
    out["decks: surface - survey"] = stats(dd) | {"areas": n_areas}
    out["decks: terrain - survey"] = stats(np.concatenate(dg) if dg else [])
    if bridges is not None:
        mz = np.concatenate(mz) if mz else np.zeros(0)
        out["decks: surface - Mosty 3D"] = stats(np.concatenate(dm) if dm else []) | {
            "of the deck points %": round(100 * float(np.isfinite(mz).mean()), 1) if len(mz) else 0.0}
        out["decks: Mosty 3D - survey"] = stats(mz)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default="9,17,22,23,37")
    ap.add_argument("--json")
    a = ap.parse_args()
    from ipr_dsm import IprDsm
    from ipr_dtm import IprDtm
    from mosty3d import Bridges
    dsm, dtm, bridges = IprDsm(), IprDtm(fills=None), Bridges()
    res = {}
    for ln in a.lines.split(","):
        res[ln] = line(ln, dsm, dtm, bridges)
        res[ln]["buildings"] = buildings(ln, dsm, dtm, bridges)
        for kind, s in res[ln].items():
            print(f"line {ln:>2} {kind:31} " + ", ".join(f"{k} {v}" for k, v in s.items()), flush=True)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
