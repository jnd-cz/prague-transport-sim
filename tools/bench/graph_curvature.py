# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's track graph's curvature against the lines' (#715 step 1): at every metre of each line's path, the radius
the edge under it gives (data/city.curvature.json) against the line's own (`curvature.path`, tools/cant.py).

    python -P -E tools/bench/graph_curvature.py              # every line in data/
    python -P -E tools/bench/graph_curvature.py --lines 17 --list 5

Compared where the line's radius is under R_MAX m (a curve the speed limits or the cant read; straighter is the same
straight to them): the share within 2 % and within 10 % of the line's radius, the largest gap, and the samples near a
node (within 8 m: there a line reads its own track on, an edge the one it passes into most nearly straight).
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import track_graph  # noqa: E402

MATCH, ANGLE, R_MAX, NODE = 1.0, 30.0, 1000.0, 8.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines")
    ap.add_argument("--list", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
    cv = json.load(open(os.path.join(ROOT, "data", "city.curvature.json"), encoding="utf-8"))
    if cv["graph"] != g["build"]:
        sys.exit(f"city.curvature.json is of graph {cv['graph']}, city.graph.json is {g['build']}")
    K = cv["K"]
    lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    tree = shapely.STRtree(lines)
    names = args.lines.split(",") if args.lines else sorted(
        os.path.basename(p)[4:-5] for p in glob.glob(os.path.join(ROOT, "data", "line*.json")) if os.path.basename(p)[4:-5].isdigit())
    print(f"| line | metres in curves under {R_MAX:g} m | within 2 % | within 10 % | of the rest, near a node | largest gap |")
    print("|---|---|---|---|---|---|")
    for ln in names:
        d = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
        cl = (d.get("curvature") or {}).get("path") or []
        path = LineString([tuple(q[:2]) for q in d["path"]])
        L = path.length
        s = np.minimum(L, np.arange(len(cl), dtype=float))
        P = shapely.line_interpolate_point(path, s)
        A = shapely.line_interpolate_point(path, np.maximum(0.0, s - 1))
        B = shapely.line_interpolate_point(path, np.minimum(L, s + 1))
        n = w2 = w10 = near = 0
        big, places = (0.0, None), []
        for k, c in enumerate(cl):
            if not c or K / c > R_MAX or s[k] >= L:
                continue
            p = P[k]
            ux, uy = B[k].x - A[k].x, B[k].y - A[k].y
            nn = math.hypot(ux, uy) or 1
            best = None
            for j in tree.query(p.buffer(MATCH)):
                e = lines[int(j)]
                dd = e.distance(p)
                if dd > MATCH:
                    continue
                t = e.project(p)
                q0, q1 = e.interpolate(max(0.0, t - 1)), e.interpolate(min(e.length, t + 1))
                ex, ey = q1.x - q0.x, q1.y - q0.y
                if abs((ux * ex + uy * ey) / (nn * (math.hypot(ex, ey) or 1))) >= math.cos(math.radians(ANGLE)) and (best is None or dd < best[0]):
                    best = (dd, int(j), t, e.length)
            if best is None:
                continue
            n += 1
            _, j, t, el = best
            ce = cv["curvature"][j][min(len(cv["curvature"][j]) - 1, int(round(t)))]
            rl, re = K / c, (K / ce if ce else 1e6)
            gap = abs(re - rl) / rl
            if gap <= 0.02:
                w2 += 1
            if gap <= 0.10:
                w10 += 1
            else:
                near += (t < NODE or el - t < NODE)
                if len(places) < args.list:
                    places.append(f"    line {ln} s {s[k]:.0f} ({p.x:.0f}, {p.y:.0f}): line {rl:.0f} m, edge {j} {re:.0f} m")
            if gap > big[0]:
                big = (gap, f"s {s[k]:.0f}: {rl:.0f} against {re:.0f} m")
        rest = n - w10
        print(f"| {ln} | {n} | {w2 / max(n, 1):.1%} | {w10 / max(n, 1):.1%} | {near} of {rest} | {big[1]} |")
        for x in places:
            print(x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
