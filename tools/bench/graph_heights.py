# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's track graph's heights against the lines' (#715 step 1): what the graph's edges give where each line's
path and opposite path lie, every 2 m, against the line's own heights there.

    python -P -E tools/bench/graph_heights.py            # every line in data/
    python -P -E tools/bench/graph_heights.py --lines 17

A line point takes the edges within MATCH of it running within ANGLE of its direction, weighted by how near each is,
as tools/line_heights.py's Lookup takes the chains; an edge's height at a point is read linearly between its samples
every 2 m (data/city.heights.json). Reported per line: the samples compared, the largest and the 99th percentile
difference, how many differ by over 1 mm and 5 mm, and the samples with a line height but no edge within reach.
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

MATCH, ANGLE = 1.0, 30.0  # (tools/line_heights.py)


class Edges:
    def __init__(self, g, h):
        self.lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
        self.z = [np.array([np.nan if v is None else v / 1000 for v in zs], float) for zs in h["z"]]
        self.step = h["step"]
        self.tree = shapely.STRtree(self.lines)

    def z_at(self, i, t):
        zs = self.z[i]
        k = t / self.step
        j = min(max(0, int(k)), len(zs) - 2) if len(zs) > 1 else 0
        if len(zs) == 1:
            return None if np.isnan(zs[0]) else float(zs[0])
        a, b = zs[j], zs[j + 1]
        if np.isnan(a) or np.isnan(b):
            return None if np.isnan(a) and np.isnan(b) else float(b if np.isnan(a) else a)
        u = min(1.0, max(0.0, k - j))
        return float(a + (b - a) * u)

    def along(self, pts, n):
        line = LineString(pts)
        L = line.length
        s = np.minimum(L, np.arange(n) * self.step)
        p = shapely.line_interpolate_point(line, s)
        a = shapely.line_interpolate_point(line, np.maximum(0.0, s - 1))
        b = shapely.line_interpolate_point(line, np.minimum(L, s + 1))
        out = []
        for i in range(n):
            ux, uy = b[i].x - a[i].x, b[i].y - a[i].y
            d = math.hypot(ux, uy) or 1
            ux, uy = ux / d, uy / d
            acc = w_sum = 0.0
            for j in self.tree.query(p[i].buffer(MATCH)):
                e = self.lines[int(j)]
                dd = e.distance(p[i])
                if dd > MATCH:
                    continue
                t = e.project(p[i])
                q0, q1 = e.interpolate(max(0.0, t - 1)), e.interpolate(min(e.length, t + 1))
                ex, ey = q1.x - q0.x, q1.y - q0.y
                el = math.hypot(ex, ey) or 1
                if abs(ux * ex / el + uy * ey / el) < math.cos(math.radians(ANGLE)):
                    continue
                # (a line's last sample sits past its end, read on along the track as line_heights reads it)
                cos = ux * ex / el + uy * ey / el
                over = i * self.step - float(s[i])
                z = self.z_at(int(j), t + (over if cos > 0 else -over))
                if z is None:
                    continue
                w = (1 - dd / MATCH) / (dd + .02) ** 2
                acc, w_sum = acc + w * z, w_sum + w
            out.append(acc / w_sum if w_sum else None)
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines")
    ap.add_argument("--list", type=int, default=0, help="the N largest differences of each line, with their places")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
    h = json.load(open(os.path.join(ROOT, "data", "city.heights.json"), encoding="utf-8"))
    if h["graph"] != g["build"]:
        sys.exit(f"city.heights.json is of graph {h['graph']}, city.graph.json is {g['build']}: rebuild the heights")
    E = Edges(g, h)
    lines = args.lines.split(",") if args.lines else sorted(
        os.path.basename(p)[4:-5] for p in glob.glob(os.path.join(ROOT, "data", "line*.json")) if os.path.basename(p)[4:-5].isdigit())
    print("| line | samples | compared | largest mm | p99 mm | over 1 mm | over 5 mm | no edge |")
    print("|---|---|---|---|---|---|---|---|")
    worst = 0.0
    for ln in lines:
        d = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
        diffs, total, none, places = [], 0, 0, []
        for key in ("path", "pathBack"):
            zs = (d.get("heights") or {}).get(key) or []
            if not zs or len(d.get(key) or []) < 2:
                continue
            pts = [tuple(q[:2]) for q in d[key]]
            got = E.along(pts, len(zs))
            pl = LineString(pts)
            for k, (a, b) in enumerate(zip(zs, got)):
                if a is None:
                    continue
                total += 1
                if b is None:
                    none += 1
                else:
                    diffs.append(abs(a - b) * 1000)
                    if args.list:
                        q = pl.interpolate(min(pl.length, k * E.step))
                        places.append((abs(a - b) * 1000, key, k * E.step, round(q.x, 1), round(q.y, 1), a, b))
        diffs.sort()
        big = diffs[-1] if diffs else 0.0
        worst = max(worst, big)
        p99 = diffs[min(len(diffs) - 1, int(.99 * len(diffs)))] if diffs else 0.0
        print(f"| {ln} | {total} | {len(diffs)} | {big:.1f} | {p99:.1f} | {sum(x > 1 for x in diffs)} | "
              f"{sum(x > 5 for x in diffs)} | {none} |")
        for m, key, s_, x, y, a, b in sorted(places, reverse=True)[:args.list]:
            print(f"    line {ln} {key} s {s_:.0f} ({x}, {y}): line {a:.3f}, edges {b:.3f}, {m:.1f} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
