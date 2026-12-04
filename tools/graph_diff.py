# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two track graphs compared by place (#934): where the track moved, appeared or went, how far, and the tightest radius
there before and after, without the edges' numbers (a graph numbers its edges anew whenever one is added).

    python -P -E tools/graph_diff.py OLD/city.graph.json data/city.graph.json [--tol 0.01] [--json reports/graph-diff.json]

An edge is the same in both where the other graph has an edge whose points all lie within `tol` of it and whose
points it all lies within `tol` of (their Hausdorff distance). The edges with no such twin, of either graph, are
gathered into places (within PLACE m of each other). Per place: its edges before and after, the most any of their
points lies from the other graph's track (the shift), and the tightest radius over 5 m along them (the circle through
points 2.5 m apart, as tools/lint.js reads a track's radius) before and after. A change meant for one place proves
itself by being the only place listed.
"""
import argparse
import json
import math
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import track_graph  # noqa: E402

PLACE = 50.0   # m: unmatched edges this near each other are one place
STEP = 0.5     # m between the points read along an edge


def lines(g):
    return [shapely.LineString(track_graph.edge_points(g, e)) for e in range(len(g["edges"]["a"]))]


def _pts(line, step=STEP):
    """The line's vertices and its points every `step` m (a vertex alone moved lies between two such points)."""
    n = max(2, int(math.ceil(line.length / step)) + 1)
    return np.concatenate([shapely.points(shapely.get_coordinates(line)),
                           shapely.line_interpolate_point(line, np.linspace(0, line.length, n))])


def unmatched(A, B, tol):
    """The indexes of A's lines with no twin in B (Hausdorff distance within tol)."""
    tree = shapely.STRtree(B)
    out = []
    for i, a in enumerate(A):
        cand = tree.query(a, predicate="dwithin", distance=tol)
        # (densify: each segment read in tenths, so two straight edges bent differently between their vertices differ)
        if not len(cand) or not (shapely.hausdorff_distance(a, np.asarray(B, dtype=object)[cand], densify=0.1) <= tol).any():
            out.append(i)
    return out


def tightest(line, h=2.5, step=STEP):
    """The tightest radius over 2h m along a line (inf on a straight one or one shorter than 2h)."""
    if line.length < 2 * h:
        return math.inf
    ss = np.arange(h, line.length - h + 1e-9, step)
    P0 = shapely.get_coordinates(shapely.line_interpolate_point(line, ss - h))
    P1 = shapely.get_coordinates(shapely.line_interpolate_point(line, ss))
    P2 = shapely.get_coordinates(shapely.line_interpolate_point(line, ss + h))
    a, b, c = (np.linalg.norm(P1 - P0, axis=1), np.linalg.norm(P2 - P1, axis=1), np.linalg.norm(P2 - P0, axis=1))
    cross = np.abs((P1 - P0)[:, 0] * (P2 - P0)[:, 1] - (P1 - P0)[:, 1] * (P2 - P0)[:, 0])
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(cross > 1e-12, a * b * c / (2 * cross), np.inf)
    return float(r.min()) if len(r) else math.inf


def compare(ga, gb, tol=0.01, place=PLACE):
    """{"edges": (count before, after), "same": n, "places": [{at, before: [edges], after: [edges], shift, radius:
    (before, after)}]} of two graphs (their files' dicts)."""
    A, B = lines(ga), lines(gb)
    ua, ub = unmatched(A, B, tol), unmatched(B, A, tol)
    ma = shapely.MultiLineString([A[i] for i in range(len(A))]) if A else None
    mb = shapely.MultiLineString([B[i] for i in range(len(B))]) if B else None
    items = [("before", i, A[i]) for i in ua] + [("after", i, B[i]) for i in ub]
    groups = []
    for it in items:   # (places: unmatched edges within `place` m of each other, joined transitively)
        hit = [g for g in groups if any(it[2].distance(o[2]) <= place for o in g)]
        merged = [it] + [o for g in hit for o in g]
        groups = [g for g in groups if g not in hit] + [merged]
    out = []
    for g in groups:
        before = sorted(i for side, i, _ in g if side == "before")
        after = sorted(i for side, i, _ in g if side == "after")
        shift = 0.0
        for side, i, ln in g:
            other = mb if side == "before" else ma
            if other is not None:
                shift = max(shift, float(shapely.distance(_pts(ln), other).max()))
        c = shapely.MultiLineString([ln for _, _, ln in g]).centroid
        out.append({"at": [round(c.x, 1), round(c.y, 1)], "before": before, "after": after, "shift": round(shift, 3),
                    "radius": [round(min((tightest(A[i]) for i in before), default=math.inf), 1),
                               round(min((tightest(B[i]) for i in after), default=math.inf), 1)]})
    out.sort(key=lambda p: -p["shift"])
    return {"edges": [len(A), len(B)], "same": len(B) - len(ub), "places": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--tol", type=float, default=0.01, help="m: an edge this near another is the same (default 1 cm)")
    ap.add_argument("--json", help="the comparison into this file")
    a = ap.parse_args(argv)
    ga, gb = (json.load(open(p, encoding="utf-8")) for p in (a.before, a.after))
    r = compare(ga, gb, a.tol)
    print(f"edges {r['edges'][0]} -> {r['edges'][1]}, {r['same']} the same within {a.tol * 100:g} cm; "
          f"{len(r['places'])} places where the track differs")
    for p in r["places"]:
        rb, ra = (("-" if math.isinf(v) else f"{v:g} m") for v in p["radius"])
        print(f"  ({p['at'][0]:g}, {p['at'][1]:g}): edges {p['before']} -> {p['after']}, moved {p['shift']:.3f} m at the "
              f"most, tightest radius over 5 m {rb} -> {ra}")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(r, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
