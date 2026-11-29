# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's track graph's posted speeds against the lines' (#715 step 1): what the graph's edges give where each line's
path lies, every 5 m, against the line's own `speed.osm`; and the way trams run on the edges against the line's.

    python -P -E tools/bench/graph_speeds.py            # every line in data/
    python -P -E tools/bench/graph_speeds.py --lines 17 --list 5

A line's sample takes the nearest edge within MATCH m running within ANGLE of its direction, and that edge's sample
nearest the point (data/city.speeds.json, every 5 m). Reported per line: the samples, how many give the same speed,
how many differ (the line's own OSM ways are the ones its build fetched; the graph's are the city's), the samples
with no edge within reach, and the samples where the line runs against the edge's one-way direction.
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

MATCH, ANGLE = 1.0, 30.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines")
    ap.add_argument("--list", type=int, default=0, help="the first N differing places of each line")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
    sp = json.load(open(os.path.join(ROOT, "data", "city.speeds.json"), encoding="utf-8"))
    if sp["graph"] != g["build"]:
        sys.exit(f"city.speeds.json is of graph {sp['graph']}, city.graph.json is {g['build']}: rebuild the speeds")
    lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    tree = shapely.STRtree(lines)
    step = sp["step"]
    names = args.lines.split(",") if args.lines else sorted(
        os.path.basename(p)[4:-5] for p in glob.glob(os.path.join(ROOT, "data", "line*.json")) if os.path.basename(p)[4:-5].isdigit())
    print("| line | samples | same | differ | the edges give one, the line none | the line one, the edges none | no edge | against a one-way edge |")
    print("|---|---|---|---|---|---|---|---|")
    for ln in names:
        d = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
        osm = (d.get("speed") or {}).get("osm") or []
        path = LineString([tuple(q[:2]) for q in d["path"]])
        L = path.length
        s = np.minimum(L, np.arange(len(osm)) * (d["speed"]["step"]))
        P = shapely.line_interpolate_point(path, s)
        A = shapely.line_interpolate_point(path, np.maximum(0.0, s - 1))
        B = shapely.line_interpolate_point(path, np.minimum(L, s + 1))
        same = differ = edge_only = line_only = none = against = 0
        places = []
        for k, v in enumerate(osm):
            p = P[k]
            ux, uy = B[k].x - A[k].x, B[k].y - A[k].y
            n = math.hypot(ux, uy) or 1
            ux, uy = ux / n, uy / n
            best = None
            for j in tree.query(p.buffer(MATCH)):
                e = lines[int(j)]
                dd = e.distance(p)
                if dd > MATCH:
                    continue
                t = e.project(p)
                q0, q1 = e.interpolate(max(0.0, t - 1)), e.interpolate(min(e.length, t + 1))
                ex, ey = q1.x - q0.x, q1.y - q0.y
                el = math.hypot(ex, ey) or 1
                cos = (ux * ex + uy * ey) / el
                if abs(cos) >= math.cos(math.radians(ANGLE)) and (best is None or dd < best[0]):
                    best = (dd, int(j), t, cos)
            if best is None:
                none += 1
                continue
            _, j, t, cos = best
            vals = sp["osm"][j]
            w = vals[min(len(vals) - 1, int(round(t / step)))]
            if sp["dir"][j] and sp["dir"][j] * cos < 0:
                against += 1
                if args.list:
                    places.append(f"    line {ln} s {k * step:.0f} ({p.x:.0f}, {p.y:.0f}): against edge {j}'s one-way direction")
            if w == v:
                same += 1
            else:
                if v and w:
                    differ += 1
                elif w:
                    edge_only += 1
                else:
                    line_only += 1
                if len(places) < args.list:
                    places.append(f"    line {ln} s {k * step:.0f} ({p.x:.0f}, {p.y:.0f}): line {v}, edge {j} {w}")
        print(f"| {ln} | {len(osm)} | {same} | {differ} | {edge_only} | {line_only} | {none} | {against} |")
        for x in places:
            print(x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
