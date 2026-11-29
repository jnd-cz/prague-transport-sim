# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's routes over the city's track graph (data/city.routes.json, #715 step 2) checked two ways:

    python -P -E tools/bench/graph_routes.py                 # every route; the lines in data/ against theirs
    python -P -E tools/bench/graph_routes.py --list 5

1. **Covered:** per line, its shapes by their status (tools/graph_routes.py: covered; no track, where DI has none
   under the shape; no connection, where its next edge does not continue the last through a pass), and the places
   without a connection with the shapes through them.
2. **Against the lines** (data/lineN.json): the line's path every 2 m against the route of its number lying nearest it
   (the mean distance over the path), how far it lies (p50, p99, largest), its length against the route's, and its
   stops by name against the route's (GTFS stop names) along it: how many found, and how far apart their s are.
"""
import argparse
import csv
import glob
import io
import json
import os
import sys
import zipfile
from collections import defaultdict

import numpy as np
import shapely
from shapely.geometry import LineString
from shapely.ops import substring

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import track_graph  # noqa: E402

def polyline(lines, edges):
    pts = []
    for e, d, t0, t1 in edges:
        a, b = sorted((t0, t1))
        seg = substring(lines[e], a, b)
        c = list(seg.coords) if seg.geom_type == "LineString" else [seg.coords[0]]
        if t0 > t1:
            c = c[::-1]
        for q in c:
            if not pts or (abs(pts[-1][0] - q[0]) + abs(pts[-1][1] - q[1])) > 1e-3:
                pts.append(q)
    return pts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
    rs = json.load(open(os.path.join(ROOT, "data", "city.routes.json"), encoding="utf-8"))
    if rs["graph"] != g["build"]:
        sys.exit(f"city.routes.json is of graph {rs['graph']}, city.graph.json is {g['build']}")
    lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    per = defaultdict(lambda: [0, 0, 0, 0])
    cuts = defaultdict(list)
    for r in rs["routes"]:
        x = per[r["route"]]
        x[0] += 1
        st = r["status"]
        x[1 if st == "covered" else 2 if st.startswith("no track") else 3] += 1
        if st.startswith("no connection"):
            cuts[st[len("no connection at "):]].append(r["shape"])
    names = sorted(per, key=lambda k: k.zfill(3))
    print("| line | shapes | covered | no track | no connection |")
    print("|---|---|---|---|---|")
    for k in names:
        x = per[k]
        print(f"| {k} | {x[0]} | {x[1]} | {x[2]} | {x[3]} |")
    tot = [sum(per[k][i] for k in names) for i in range(4)]
    print(f"| all | {tot[0]} | {tot[1]} | {tot[2]} | {tot[3]} |")
    for place, shapes in sorted(cuts.items(), key=lambda kv: -len(kv[1]))[:args.list or len(cuts)]:
        print(f"    no connection at {place}: {len(shapes)} shapes ({', '.join(sorted(shapes)[:6])}{', ...' if len(shapes) > 6 else ''})")
    # 2. the lines against their routes
    z = zipfile.ZipFile(os.path.join(ROOT, "raw", "PID_GTFS.zip"))
    stop_name = {r["stop_id"]: r["stop_name"] for r in csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), encoding="utf-8-sig"))}
    print()
    print("| line | the route nearest | path from the route: p50, p99, largest m | length: line, route km | stops found, s apart p50 / largest m |")
    print("|---|---|---|---|---|")
    for path_file in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json"))):
        ln = os.path.basename(path_file)[4:-5]
        if not ln.isdigit():
            continue
        d = json.load(open(path_file, encoding="utf-8"))
        path = LineString([tuple(q[:2]) for q in d["path"]])
        n = int(path.length // 2) + 1
        P = shapely.line_interpolate_point(path, np.minimum(path.length, np.arange(n) * 2.0))
        best = None
        for r in rs["routes"]:
            if r["route"] != ln or len(r["edges"]) < 1:
                continue
            rl = LineString(polyline(lines, r["edges"]))
            dist = shapely.distance(P, rl)
            m = float(np.mean(dist))
            if best is None or m < best[0]:
                best = (m, r, rl, dist)
        if best is None:
            print(f"| {ln} | none | | | |")
            continue
        _, r, rl, dist = best
        q = np.sort(dist)
        line_stops = [(s["name"], s["s"]) for s in d["stops"]]
        route_stops = [(stop_name.get(sid), s) for sid, s, _ in r["stops"] if s is not None]
        gaps, found, j = [], 0, 0
        for name, s in line_stops:
            for k in range(j, len(route_stops)):
                if route_stops[k][0] == name:
                    found += 1
                    gaps.append(abs(route_stops[k][1] - s))
                    j = k + 1
                    break
        gaps.sort()
        print(f"| {ln} | {r['shape']} ({r['trips']} trips, {r['status']}) | {q[len(q) // 2]:.2f}, {q[int(.99 * (len(q) - 1))]:.2f}, {q[-1]:.1f} | "
              f"{path.length / 1000:.2f}, {rl.length / 1000:.2f} | {found} of {len(line_stops)}, "
              f"{(gaps[len(gaps) // 2] if gaps else 0):.1f} / {(gaps[-1] if gaps else 0):.1f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
