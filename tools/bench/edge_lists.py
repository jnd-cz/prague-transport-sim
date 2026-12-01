# SPDX-License-Identifier: AGPL-3.0-or-later
"""A line's lists at `s` read from the city graph's edges along its route (tools/edge_lists.py, #715 step 2) against
the line's own: the posted speeds (`speed.osm`, every 5 m), the curvature (`curvature.path`, the radius within 2 % and
10 % where the line's is under R_MAX m; near a node, within NODE m of a piece's end, counted apart: there the graph reads
on into the straightest pass, the line into its own next edge), and the bridges and tunnels (their ends).

    python -P -E tools/bench/edge_lists.py                         # every line in data/ with its `route`
    python -P -E tools/bench/edge_lists.py --route "reports/el/line{}.route.json"   # the route from another build
"""
import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import edge_lists as E  # noqa: E402

R_MAX, NODE = 1000.0, 8.0


def ends_near(pieces, s):
    return any(abs(s - p[4]) <= NODE or abs(s - p[5]) <= NODE for p in pieces)


def pair_up(a, b):
    """The largest end gap (m) of the stretches a and b paired by overlap, and those of each without a pair."""
    gap, used, alone_a = 0.0, set(), []
    for x in a:
        m = next((j for j, y in enumerate(b) if j not in used and min(x[1], y[1]) > max(x[0], y[0])), None)
        if m is None:
            alone_a.append(x)
            continue
        used.add(m)
        gap = max(gap, abs(x[0] - b[m][0]), abs(x[1] - b[m][1]))
    return gap, alone_a, [y for j, y in enumerate(b) if j not in used]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines")
    ap.add_argument("--route", help="where each line's route is, {} the line (default: the line's own file)")
    ap.add_argument("--list", type=int, default=0, help="the first N differing places of each kind")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    read = lambda p: json.load(open(p, encoding="utf-8"))  # noqa: E731
    g = read(os.path.join(ROOT, "data", "city.graph.json"))
    sp, cv, st = (read(os.path.join(ROOT, "data", f"city.{n}.json")) for n in ("speeds", "curvature", "structures"))
    for x in (sp, cv, st):
        if x["graph"] != g["build"]:
            sys.exit("a city file is of another graph: tools/rebuild.py's city phase first")
    K = cv["K"]
    names = a.lines.split(",") if a.lines else sorted(
        os.path.basename(p)[4:-5] for p in glob.glob(os.path.join(ROOT, "data", "line*.json")) if os.path.basename(p)[4:-5].isdigit())
    print("| line | speeds: same of 5 m samples | curvature under 1 km: within 2 % / 10 % (the rest near a node) | "
          "bridges: end gap, unpaired | tunnels: end gap, unpaired |")
    print("|---|---|---|---|---|")
    for ln in names:
        d = read(os.path.join(ROOT, "data", f"line{ln}.json"))
        r = read(a.route.format(ln)) if a.route else d
        route = r.get("route")
        if not route:
            print(f"| {ln} | no `route` (built before #715 step 2's lists) | | | |")
            continue
        if route["graph"] != g["build"]:
            print(f"| {ln} | its route is of graph {route['graph']} | | | |")
            continue
        if r is not d and r["path"] != d["path"]:
            print(f"| {ln} | the route's build has another path | | | |")
            continue
        pieces = route["path"]
        places = []
        own = d["speed"]["osm"]
        got = E.speeds(pieces, sp["runs"], len(own), d["speed"]["step"])
        same = sum(1 for x, y in zip(own, got) if x == y)
        places += [f"    s {k * d['speed']['step']:.0f}: speed line {x}, edges {y}" for k, (x, y) in enumerate(zip(own, got)) if x != y]
        oc = d["curvature"]["path"]
        gc = E.curvature(pieces, cv["curvature"], len(oc))
        n2 = n10 = n = near = 0
        for s, (x, y) in enumerate(zip(oc, gc)):
            if not x or K / x >= R_MAX:
                continue
            n += 1
            rr, gr = K / x, (K / y if y else float("inf"))
            gap = abs(gr - rr) / rr
            n2 += gap <= 0.02
            n10 += gap <= 0.10
            if gap > 0.10:
                near += ends_near(pieces, s)
                if not ends_near(pieces, s):
                    places.append(f"    s {s}: radius line {rr:.0f} m, edges {gr:.0f} m")
        cells = []
        for key in ("bridges", "tunnels"):
            mine = d.get(key) or []
            theirs = E.intervals(pieces, st[key], min_len=8 if key == "bridges" else 3)
            gap, ao, bo = pair_up(mine, theirs)
            cells.append(f"{gap:.1f} m; line {len(ao)}, edges {len(bo)}")
            places += [f"    {key} line only {x}" for x in ao] + [f"    {key} edges only {y}" for y in bo]
        s2, s10 = (f"{100 * k / n:.1f} %" if n else "-" for k in (n2, n10))
        print(f"| {ln} | {same} of {len(own)} | {s2} / {s10} of {n} m ({near} near a node) | {cells[0]} | {cells[1]} |")
        for x in places[:a.list]:
            print(x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
