# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR's surface model (tools/ipr_dsm.py, photogrammetric, spring 2026) against what is known, per line (#1052):

- **open street:** the survey's road, tram and parking areas on the ground (level 0), on a STEP grid at least INSET
  inside each, the surface against IPR's terrain raster (lidar 2023, as it is: IprDtm(fills=None)). What stands on
  a street (cars, trees, lamps) lifts the surface: the share far over the terrain says how much.
- **decks:** every area the survey has on a deck (level 1: the deck itself, its road, tram, sidewalks), the same grid,
  the surface against the survey's own height there (linear between the area's outline's points). The terrain has
  the ground under the deck there, not the deck.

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


def line(ln, dsm, dtm):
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
    dd, dg, n_areas = [], [], 0
    for a in areas:
        if a.get("l", 0) != 1 or len(a["r"]) < 3:
            continue
        P = grid_in(shapely.Polygon([q[:2] for q in a["r"]]))
        if not len(P):
            continue
        n_areas += 1
        z = survey_at(a["r"], P)
        E, N = P[:, 0] + ORIGIN[0], P[:, 1] + ORIGIN[1]
        dd.append(dsm.sample(E, N) - z)
        dg.append(dtm.sample(E, N) - z)
    out["decks: surface - survey"] = stats(np.concatenate(dd) if dd else []) | {"areas": n_areas}
    out["decks: terrain - survey"] = stats(np.concatenate(dg) if dg else [])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default="9,17,22,23,37")
    ap.add_argument("--json")
    a = ap.parse_args()
    from ipr_dsm import IprDsm
    from ipr_dtm import IprDtm
    dsm, dtm = IprDsm(), IprDtm(fills=None)
    res = {}
    for ln in a.lines.split(","):
        res[ln] = line(ln, dsm, dtm)
        for kind, s in res[ln].items():
            print(f"line {ln:>2} {kind:31} " + ", ".join(f"{k} {v}" for k, v in s.items()), flush=True)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
