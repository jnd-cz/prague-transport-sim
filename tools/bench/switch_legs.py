# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city graph's switches: do a switch's two tracks have one height while they share their rails? (#971)

    python -P -E tools/bench/switch_legs.py              # the count, the largest ten with their places
    python -P -E tools/bench/switch_legs.py --list 30
    python -P -E tools/bench/switch_legs.py --max 0.02   # exit 1 where a pair stands farther apart (a check)

A pair of legs: two edges a tram passes onto from one end of a third (data/city.graph.json `passes`). They are
compared every metre from their node for as long as their centres run within SHARE of each other (the first 5-6 m of a
turnout of 50 m radius: the tongues and the closure rails are common to both tracks there), each read between its
samples every 2 m (data/city.heights.json). Reported: the pairs, how many stand over 2, 5 and 10 cm apart, the median
and the 90th percentile of each pair's largest difference.
"""
import argparse
import json
import os
import sys

from shapely.geometry import LineString

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import track_graph  # noqa: E402

SHARE = 0.4   # m between the two centres (tools/line_heights.py SHARE)
REACH = 30.0  # m from the node


def z_at(zs, step, t):
    """An edge's height (m) at t metres from its first node, None where a sample beside it has none."""
    if not zs:
        return None
    f = min(max(t / step, 0.0), len(zs) - 1.000001) if len(zs) > 1 else 0.0
    i = int(f)
    a, b = zs[i], zs[min(i + 1, len(zs) - 1)]
    return None if a is None or b is None else (a + (b - a) * (f - i)) / 1000


def pairs(passes):
    """The pairs of legs: [((edge, end), (edge, end))], the ends two different edges have at one end of a third."""
    by = {}
    for k in range(0, len(passes), 4):
        a, b = (passes[k], passes[k + 1]), (passes[k + 2], passes[k + 3])
        by.setdefault(a, set()).add(b)
        by.setdefault(b, set()).add(a)
    return sorted({(a, b) for o in by.values() for a in o for b in o if a < b and a[0] != b[0]})


def legs(lines, zs, step, passes, share=SHARE):
    """[(largest height difference m, edge, edge, metres they run together, the node's point)] of every pair of legs
    that runs together at all, the largest first."""
    out = []
    for (e1, end1), (e2, _end2) in pairs(passes):
        l1, l2 = lines[e1], lines[e2]
        worst, far = 0.0, 0.0
        d = 1.0
        while d < REACH and d <= l1.length and d <= l2.length:
            t1 = d if end1 == 0 else l1.length - d
            p = l1.interpolate(t1)
            t2 = l2.project(p)
            if p.distance(l2.interpolate(t2)) > share:
                break
            z1, z2 = z_at(zs[e1], step, t1), z_at(zs[e2], step, t2)
            if z1 is not None and z2 is not None:
                worst = max(worst, abs(z1 - z2))
            far = d
            d += 1.0
        if far:
            out.append((worst, e1, e2, far, l1.coords[0 if end1 == 0 else -1]))
    return sorted(out, reverse=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", type=int, default=10)
    ap.add_argument("--max", type=float, help="m: exit 1 where a pair stands farther apart")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
    h = json.load(open(os.path.join(ROOT, "data", "city.heights.json"), encoding="utf-8"))
    if h["graph"] != g["build"]:
        sys.exit(f"city.heights.json is of graph {h['graph']}, city.graph.json is {g['build']}: rebuild the heights")
    lines = [LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    rows = legs(lines, h["z"], h["step"], g["passes"])
    v = sorted(r[0] for r in rows)
    over = lambda m: sum(1 for x in v if x > m)  # noqa: E731
    print(f"{len(rows)} pairs of switch legs (graph {g['build']}): over 2 cm apart {over(.02)}, over 5 cm {over(.05)}, over 10 cm "
          f"{over(.1)}; median {v[len(v) // 2] * 1000:.0f} mm, p90 {v[int(len(v) * .9)] * 1000:.0f} mm, the largest {v[-1] * 1000:.0f} mm")
    if args.list:
        from geo import Frame
        F = Frame()
        for d, e1, e2, far, xy in rows[:args.list]:
            la, lo = F.ll(*xy)
            print(f"   e{e1} / e{e2}: {d * 1000:.0f} mm within {far:.0f} m of the switch, {float(la):.5f},{float(lo):.5f}")
    if args.max is not None and v and v[-1] > args.max:
        sys.exit(1)


if __name__ == "__main__":
    main()
