# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cant on every edge of the city's graph (#715 step 4, stage C): a line's `cant` along its route, once for each
track.

    python -P -E tools/edge_cant.py              # data/city.cant.json
    python -P -E tools/edge_cant.py --check      # against each built line's `cant`, read along its route
    python -P -E tools/edge_cant.py --check --lines 37 --list 6

The rule is tools/cant.py's, unchanged (`cant`: on dedicated track only, 60 % of the balanced cant at the speed the
curve allows, level 25 m around a platform and 150 m from a route's ends, ramps of CANT_MAX per 30 m). Each edge is
given to it as a line of its own, continued both ways (tools/edge_styles.py `as_line`), with
- the posted speeds from the graph's runs (data/city.speeds.json) and the dedicated track by the line's own test
  (tools/osm_speeds.py `dedicated`: no vehicle road along it, in stretches of 60 m and more) against the city's roads;
- the platforms beside the path (data/city.platforms.json);
- **the routes' ends:** a line is level within LEVEL_ENDS of its route's two ends, where trams turn. The graph has no
  route, so it takes every route of the pinned timetable (data/city.routes.json): the track within LEVEL_ENDS along a
  route from either end of it is level, on every edge that stretch runs. An edge's own path ending (the track ends
  within 150 m) is level as a line's end is.
Kept: the edge's own stretch, every STEP m from its first node (the last sample at its end), in 0.01 mm, + = the left
rail lower as the edge is drawn.

**One value where edges meet** (tools/edge_cross_level.py `join`): two edges a tram passes between take one value at
their node, each within the rule's ramp of it; `asRead` keeps each edge's values before that.
"""
import argparse
import glob
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import cant as C  # noqa: E402
import edge_lists  # noqa: E402
import edge_styles  # noqa: E402
import osm_speeds  # noqa: E402
import sources  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.cant.json")
FORMAT = 1
SLOPE = C.CANT_MAX / 30   # m of cant a metre of track: the rule's ramps


def route_ends(routes, length, reach=C.LEVEL_ENDS):
    """{edge: [[from, to]]}: the stretches within `reach` m along a timetable route from either of its ends, in metres
    from each edge's first node. `routes`: data/city.routes.json's, each with `edges` [[edge, dir, from, to]]."""
    out = {}
    for r in routes:
        legs = r.get("edges") or []
        for seq in (legs, [[e, -d, b, a] for e, d, a, b in reversed(legs)]):
            left = reach
            for e, _, a, b in seq:
                if left <= 0:
                    break
                take = min(abs(b - a), left)
                lo, hi = sorted((a, a + math.copysign(take, b - a)))
                out.setdefault(e, []).append([max(0.0, lo), min(length[e], hi)])
                left -= take
    for e, runs in out.items():   # (merged: many routes end at one loop)
        runs.sort()
        merged = [runs[0][:]]
        for a, b in runs[1:]:
            if a <= merged[-1][1] + 1e-6:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        out[e] = merged
    return out


class City(edge_styles.City):
    """What the rule reads of the city, once (with tools/edge_styles.py's: the tracks, the roads, the platforms)."""

    def __init__(self, root=ROOT):
        super().__init__(root, survey=False)

        def load(name):
            with open(os.path.join(root, "data", name), encoding="utf-8") as f:
                return json.load(f)
        sp, rt = load("city.speeds.json"), load("city.routes.json")
        for name, d in (("city.speeds.json", sp), ("city.routes.json", rt)):
            if d["graph"] != self.build:
                sys.exit(f"data/{name} is of graph {d['graph']}, the graph is {self.build}: build it first")
        self.speeds = sp["runs"]
        ends = route_ends(rt["routes"], self.T.length)
        self.ends = [ends.get(e, []) for e in range(len(self.T.length))]   # (per edge, as the graph's other runs)


def edge_cant(city, e, built=None):
    """Edge e's cant every STEP m from its first node, in 0.01 mm (+ = the left rail lower as the edge is drawn); None
    where it is level throughout. `built`: the paths already worked out, by their edges and directions."""
    from route import Route
    _, pieces, (s0, s1), dr = edge_styles.chain(city.T, e)
    key = tuple((x, d) for x, d, *_ in pieces)
    c = built.get(key) if built is not None else None
    if c is None:
        data, _, _ = edge_styles.as_line(city, e)
        rt = Route(data["path"])
        n5 = math.ceil(rt.length / osm_speeds.STEP) + 1
        roads = [r for r in data["roads"] if not r.get("f") and r.get("c")]
        ded = osm_speeds.dedicated(data["path"], roads)
        ded += ded[-1:] * (n5 - len(ded))   # (the path's last sample, a hair past its end)
        speed = {"step": osm_speeds.STEP, "osm": edge_lists.speeds(pieces, city.speeds, n5, osm_speeds.STEP), "dedicated": ded}
        stops = [(st["p0"] if st.get("p0") is not None else st["s"] - 30, st["p1"] if st.get("p1") is not None else st["s"])
                 for st in data["stops"]]
        # (the routes' ends as stretches the rule keeps level: it levels LEVEL_STOP m round a stop, taken off here)
        stops += [(a + C.LEVEL_STOP, b - C.LEVEL_STOP) for a, b in edge_lists.intervals(pieces, city.ends, 0.0)]
        c = np.asarray(C.cant(rt, speed, stops), float)
        if built is not None:
            built[key] = c
    n = int((s1 - s0) / C.STEP) + 2
    t = np.minimum(np.arange(n) * C.STEP, s1 - s0)
    v = np.interp((s0 + t) if dr > 0 else (s1 - t), np.arange(len(c)) * C.STEP, c) * dr
    out = [int(round(x * 1e5)) for x in v]
    return out if any(out) else None


def check(cants, line, length=None):
    """A built line's cant against the edges' along its route: {samples, same (within 2 mm), canted (the line's 2 mm
    and more), canted_same, edges_only (level in the line, 2 mm and more on the edges), worst: (metres, s)}."""
    from edge_cross_level import level_at
    along = edge_lists.Along(line["route"]["path"])
    mine = line["cant"]["c"]
    r = {"samples": len(mine), "same": 0, "canted": 0, "canted_same": 0, "edges_only": 0, "worst": (0.0, None), "runs": []}
    for k, v in enumerate(mine):
        hit = along.at(k * C.STEP)
        if not hit:
            continue
        a, b = v * line["cant"]["unit"], level_at(cants[hit[0]], hit[1], C.STEP, length and length[hit[0]]) * hit[2]
        d = abs(a - b)
        r["same"] += d <= 0.002
        if abs(a) >= 0.002:
            r["canted"] += 1
            r["canted_same"] += d <= 0.002
        elif abs(b) >= 0.002:
            r["edges_only"] += 1
        if d > r["worst"][0]:
            r["worst"] = (d, k * C.STEP)
        if d > 0.002:
            if r["runs"] and k * C.STEP - r["runs"][-1][1] <= 2 * C.STEP:
                q = r["runs"][-1]
                q[1] = k * C.STEP
                if d > q[2]:
                    q[2:] = [d, a, b]
            else:
                r["runs"].append([k * C.STEP, k * C.STEP, d, a, b])
    r["runs"].sort(key=lambda q: -q[2])
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with each built line's cant along its route; write nothing")
    ap.add_argument("--lines", help="with --check: these lines only, and only the edges their routes run")
    ap.add_argument("--list", type=int, default=0, help="with --check: each line's N largest differing stretches")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import time
    from edge_cross_level import join, steps
    t0 = time.time()
    city = City()
    n = len(city.T.lines)
    lines = {}
    # (the built lines only for --check: the city's build reads none, a rebuild writes them after it, #1208)
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json")) if args.check else (), key=lambda q: (len(q), q)):
        m = re.fullmatch(r"line(\d+)\.json", os.path.basename(p))
        if m and args.check and (not args.lines or m.group(1) in args.lines.split(",")):
            with open(p, encoding="utf-8") as f:
                lines[m.group(1)] = json.load(f)
    todo = range(n)
    P = city.g["passes"]
    if args.check and args.lines:
        todo = {x[0] for L in lines.values() for x in L["route"].get("path") or []}
        todo = sorted(todo | {P[k + j] for k in range(0, len(P), 4) for j in (0, 2) if P[k] in todo or P[k + 2] in todo})
    print(f"the city read in {time.time() - t0:.0f} s; {len(todo)} edges; the timetable's routes end on {sum(1 for v in city.ends if v)} edges "
          f"({sum(b - a for v in city.ends for a, b in v) / 1000:.1f} km of track kept level round them)", flush=True)
    read, built = [None] * n, {}
    for k, e in enumerate(todo):
        read[e] = edge_cant(city, e, built)
        if (k + 1) % 400 == 0:
            print(f"  {k + 1} edges, {time.time() - t0:.0f} s", flush=True)
    length = city.T.length
    cants = join(read, length, P, SLOPE, C.STEP)
    canted = sum(sum(1 for x in v if abs(x) >= 200) for v in cants if v) * C.STEP / 1000
    print(f"the tracks' cant ({city.build}): {sum(1 for v in cants if v)} edges, {canted:.1f} km by 2 mm and more, the most "
          f"{max((abs(x) for v in cants if v for x in v), default=0) / 100:.0f} mm; {time.time() - t0:.0f} s")
    was, now = steps(read, P), steps(cants, P)
    print(f"where a tram passes from one edge onto another ({len(P) // 4} passes) the two differed by over 2 mm at {len(was)} as read"
          + (f" (the largest {was[0][0] * 1000:.0f} mm)" if was else "") + f", at {len(now)} joined")
    if args.check:
        print("| line | samples | within 2 mm | where the line cants 2 mm and more: within 2 mm | level in the line, canted on the edges | "
              "the largest difference |\n|---|---|---|---|---|---|")
        for ln, L in lines.items():
            r = check(cants, L, length)
            print(f"| {ln} | {r['samples']} | {r['same']} ({100 * r['same'] / max(1, r['samples']):.1f} %) | {r['canted_same']} of "
                  f"{r['canted']} | {r['edges_only']} | {r['worst'][0] * 1000:.0f} mm" + (f" at s {r['worst'][1]:.0f}" if r["worst"][1] is not None else "") + " |")
            for s0, s1, d, a, b in r["runs"][:args.list]:
                print(f"   s {s0:.0f}-{s1:.0f}: {d * 1000:.0f} mm (the line {a * 1000:+.0f}, the edges {b * 1000:+.0f})")
        return 0
    doc = {"format": FORMAT, "graph": city.build, "step": C.STEP, "unit": 1e-5, "cant": cants, "asRead": read}
    doc["provenance"] = sources.stamp("edge_cant.py", {"cant": sources.single("tracks", "dtm-di", sum(1 for v in cants if v), "edges")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
