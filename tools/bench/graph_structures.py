# SPDX-License-Identifier: AGPL-3.0-or-later
"""OSM's structures along the city's track graph against the lines' (#715 step 1): every 2 m of each line's path,
whether the line and the edge under it say bridge, tunnel or neither (`bridges`, `tunnels` against data/city.structures.json),
and each line's clearances against the roads the edges list crossing under them.

    python -P -E tools/bench/graph_structures.py              # every line in data/
    python -P -E tools/bench/graph_structures.py --lines 17 --list 5

Reported per line: samples where the line and the edges agree, where only the line or only the edges have a bridge
(a tunnel); the line's clearances found among the edges' within MATCH_CROSSING m, and those with the same clearance.
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import track_graph  # noqa: E402

MATCH, ANGLE, STEP, MATCH_CROSSING = 1.0, 30.0, 2.0, 4.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines")
    ap.add_argument("--list", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
    st = json.load(open(os.path.join(ROOT, "data", "city.structures.json"), encoding="utf-8"))
    if st["graph"] != g["build"]:
        sys.exit(f"city.structures.json is of graph {st['graph']}, city.graph.json is {g['build']}")
    lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    tree = shapely.STRtree(lines)
    crossings = [(lines[j].interpolate(c[0]), c[1]) for j, cs in enumerate(st["under"]) for c in cs]
    ctree = shapely.STRtree([p for p, _ in crossings]) if crossings else None
    names = args.lines.split(",") if args.lines else sorted(
        os.path.basename(p)[4:-5] for p in glob.glob(os.path.join(ROOT, "data", "line*.json")) if os.path.basename(p)[4:-5].isdigit())
    print("| line | samples | bridge: both, line only, edges only | tunnel: both, line only, edges only | clearances: found, same |")
    print("|---|---|---|---|---|")
    for ln in names:
        d = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
        path = LineString([tuple(q[:2]) for q in d["path"]])
        L = path.length
        n = int(L // STEP) + 1
        s = np.minimum(L, np.arange(n) * STEP)
        P = shapely.line_interpolate_point(path, s)
        A = shapely.line_interpolate_point(path, np.maximum(0.0, s - 1))
        B = shapely.line_interpolate_point(path, np.minimum(L, s + 1))
        within = lambda rs, x: any(a <= x <= b for a, b in rs)  # noqa: E731
        cnt = {k: [0, 0, 0] for k in ("bridges", "tunnels")}
        places = []
        for k in range(n):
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
                    best = (dd, int(j), t)
            for key in ("bridges", "tunnels"):
                on_line = within(d.get(key) or [], float(s[k]))
                on_edge = best is not None and within(st[key][best[1]], best[2])
                if on_line and on_edge:
                    cnt[key][0] += 1
                elif on_line:
                    cnt[key][1] += 1
                elif on_edge:
                    cnt[key][2] += 1
                if on_line != on_edge and len(places) < args.list:
                    places.append(f"    line {ln} s {s[k]:.0f} ({p.x:.0f}, {p.y:.0f}): {key[:-1]} on the {'line' if on_line else 'edges'} only")
        found = same = 0
        for c in d.get("clearances") or []:
            q = Point(c["x"], c["y"])
            hits = [crossings[int(j)] for j in (ctree.query(q.buffer(MATCH_CROSSING)) if ctree else [])]
            if hits:
                found += 1
                same += any(mh == c["mh"] for _, mh in hits)
            elif len(places) < args.list:
                places.append(f"    line {ln} clearance s {c['s']:.0f} ({c['x']:.0f}, {c['y']:.0f}) {c['mh']} {c.get('name') or ''}: no edge crossing")
        b, t = cnt["bridges"], cnt["tunnels"]
        print(f"| {ln} | {n} | {b[0]}, {b[1]}, {b[2]} | {t[0]}, {t[1]}, {t[2]} | {found} of {len(d.get('clearances') or [])}, {same} |")
        for x in places:
            print(x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
