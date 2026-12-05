# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's decks (level-1 areas) against IPR's surface model (#1018 step 3): which outline corners lie on the deck,
which on the storey below, which under something over the deck, and what the deck's plane would give them.

    python -P -E tools/bench/deck_planes.py [--lines 9,17,22,23,37] [--top 8] [--json reports/deck-planes.json]

Over the areas as built (data/lineN.dtm.json: tools/zps_decks.py's checks against Mosty 3D and the rails applied), every
level-1 corner of a deck area (zps_decks: not NOT_DECK) is read on IPR's surface model (tools/ipr_dsm.py) INWARD m inside
its area along the corner's bisector, less the model's OFFSET over the terrain and the survey on open street (#1052):
- **on the deck:** within ON_DECK of the surface;
- the **deck's plane** at a corner: a plane fitted (least squares) through the on-deck corners of its deck group
  (zps_decks.deck_groups) within PLANE_REACH of it, at least PLANE_MIN of them, robust (the worst off by more than
  ON_DECK dropped and the plane fitted again);
- **on the storey below:** more than zps_decks.TOL under its plane where the surface agrees with the plane (within
  ON_DECK): the deck is open to the sky there and lies at the plane;
- **under cover:** more than TOL under its plane where the surface stands over the plane by more than ON_DECK: a tree
  or a roof over the deck, the surface no witness of it;
- the rest: no plane (too few on-deck corners near), or within TOL of it.

Per line: the decks' areas and corners by class, the areas with a corner on the storey below (the issue's two-storey
areas), how far those corners lie under their plane, and the places to look at, largest first.
"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import shapely  # noqa: E402

import zps_decks as zd  # noqa: E402
from geo import Frame  # noqa: E402

OFFSET = 0.13  # m: the surface model over the terrain and the survey on open street, every line (#1052)
INWARD = 1.0  # m inside an area from its corner where the surface is read (its edge smears over the next cell)
ON_DECK = 0.5  # m: a corner this near the surface lies on the deck; a surface this near the plane agrees with it
PLANE_REACH = 30.0  # m: the on-deck corners round a corner that give its deck's plane
PLANE_MIN = 3


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def inward(P, poly):
    """Each corner of ring P moved INWARD m into the polygon along its bisector."""
    e1 = P - np.roll(P, 1, 0)
    e2 = np.roll(P, -1, 0) - P
    for e in (e1, e2):
        e /= np.maximum(np.hypot(*e.T), 1e-9)[:, None]
    nb = np.column_stack([-e1[:, 1], e1[:, 0]]) + np.column_stack([-e2[:, 1], e2[:, 0]])
    flat = np.hypot(*nb.T) < 1e-6
    nb[flat] = np.column_stack([-e1[flat, 1], e1[flat, 0]])
    nb /= np.maximum(np.hypot(*nb.T), 1e-9)[:, None]
    q = P + 0.5 * nb
    nb[~shapely.contains_xy(poly, q[:, 0], q[:, 1])] *= -1
    return P + INWARD * nb


def plane_at(px, py, X, Y, Z):
    """The least-squares plane through (X, Y, Z) at (px, py), robust: the worst off by over ON_DECK dropped once."""
    keep = np.ones(len(X), bool)
    for _ in range(2):
        if keep.sum() < PLANE_MIN:
            return np.nan
        A = np.column_stack([X[keep] - px, Y[keep] - py, np.ones(keep.sum())])
        c, *_ = np.linalg.lstsq(A, Z[keep], rcond=None)
        res = np.abs(A @ c - Z[keep])
        if res.max() <= ON_DECK:
            return float(c[2])
        idx = np.flatnonzero(keep)
        keep[idx[np.argmax(res)]] = False
    return float(c[2])


def run_line(ln, dsm, F, top):
    D = json.load(open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8"))
    areas = D["areas"]
    group = zd.deck_groups(areas)
    rows = []  # (area, vertex, x, y, z, surface)
    for ai, a in enumerate(areas):
        if a["l"] < 1 or a["c"] in zd.NOT_DECK or len(a["r"]) < 3:
            continue
        r = np.array([[q[0], q[1], np.nan if q[2] is None else q[2]] for q in a["r"]], float)
        if len(r) > 1 and (r[0, :2] == r[-1, :2]).all():
            r = r[:-1]
        poly = shapely.Polygon(r[:, :2]).buffer(0)
        if poly.is_empty:
            continue
        q = inward(r[:, :2].copy(), poly)
        E, N = F.to_jtsk(q[:, 0], q[:, 1])
        s = np.asarray(dsm.sample(E, N), float) - OFFSET
        for vi in range(len(r)):
            rows.append((ai, vi, r[vi, 0], r[vi, 1], r[vi, 2], s[vi]))
    R = np.array([x[2:] for x in rows], float).reshape(-1, 4)
    ai_ = np.array([x[0] for x in rows], int)
    gr = np.array([group.get(a, a) for a in ai_], int)
    x, y, z, s = R.T
    with np.errstate(invalid="ignore"):
        on = np.abs(z - s) <= ON_DECK
    plane = np.full(len(z), np.nan)
    tree = {}
    for g in np.unique(gr):
        m = np.flatnonzero((gr == g) & on & np.isfinite(z))
        if len(m) >= PLANE_MIN:
            tree[g] = (m, shapely.STRtree(shapely.points(x[m], y[m])))
    for n in range(len(z)):
        if on[n] or not np.isfinite(z[n]) or gr[n] not in tree:
            continue
        m, t = tree[gr[n]]
        near = t.query(shapely.Point(x[n], y[n]).buffer(PLANE_REACH))
        if len(near) >= PLANE_MIN:
            k = m[near]
            plane[n] = plane_at(x[n], y[n], x[k], y[k], z[k])
    with np.errstate(invalid="ignore"):
        under = plane - z > zd.TOL
        agrees = np.abs(s - plane) <= ON_DECK
        below = under & agrees
        covered = under & (s - plane > ON_DECK)
    out = {"areas": int(len(np.unique(ai_))), "corners": int(len(z)), "on deck": int(on.sum()),
           "below": int(below.sum()), "covered": int(covered.sum()), "no plane": int((~on & np.isnan(plane)).sum())}
    two = {}
    for n in np.flatnonzero(below):
        two.setdefault(int(ai_[n]), []).append(float(plane[n] - z[n]))
    out["two-storey areas"] = len(two)
    out["below by"] = ([round(float(np.percentile(np.concatenate(list(two.values())), p)), 2) for p in (10, 50, 90)]
                       if two else [])
    by_class = {}
    for a in two:
        by_class[areas[a]["c"]] = by_class.get(areas[a]["c"], 0) + 1
    out["by class"] = by_class
    places = []
    for a, v in sorted(two.items(), key=lambda kv: -len(kv[1]))[:top]:
        rr = np.asarray(areas[a]["r"], float)
        places.append({"area": a, "c": areas[a]["c"], "corners": len(v), "of": len(rr), "under m": round(max(v), 2),
                       "at": [round(float(rr[:, 0].mean()), 1), round(float(rr[:, 1].mean()), 1)]})
    out["places"] = places
    print(f"line {ln}: {out['areas']} deck areas, {out['corners']} corners: on the deck {out['on deck']}, on the storey "
          f"below {out['below']}, under cover {out['covered']}, no plane {out['no plane']}; two-storey areas "
          f"{out['two-storey areas']} {by_class}; under their plane by (p10 / median / p90) {out['below by']} m", flush=True)
    for p in places:
        print(f"   area {p['area']:5} {p['c']:9} {p['corners']:3} of {p['of']:3} corners below, up to {p['under m']} m, "
              f"at ({p['at'][0]}, {p['at'][1]})")
    return out


def main():
    from ipr_dsm import IprDsm
    F, dsm = Frame(), IprDsm()
    top = int(arg("--top", "8"))
    out = {ln: run_line(ln, dsm, F, top) for ln in arg("--lines", "9,17,22,23,37").split(",")}
    path = arg("--json", os.path.join(ROOT, "reports", "deck-planes.json"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print("written", path)


if __name__ == "__main__":
    main()
