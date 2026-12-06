# SPDX-License-Identifier: AGPL-3.0-or-later
"""The footway network as one graph (#683): how it holds together, read from data/lineN.network.json's walks.

    python -I tools/walk_graph.py                       # the five lines' table
    python -I tools/walk_graph.py --lines 17 --check    # exit 1 where a line falls short of the rules below
    python -I tools/walk_graph.py --lines 17 --dead     # and its dead ends and rings apart, by place
    python -I tools/walk_graph.py --data ../transport-game/data   # another checkout's files

A walk links to others at its ends (`links`: [walk, s cm]); walks linked are one piece. Per line:
- the footway length (the walks apart from the link walks), the pieces, the largest piece's share of the length, the
  pieces under SMALL m;
- the dead ends: a walk's end with no link (a dead end of the footway, or where the network falls apart);
- the joins into another walk's middle (a link whose s is more than END m from either of its ends: a walker passing
  along that walk never takes it; a graph's walks meet only at their ends);
- the rings apart: the pieces other than the largest whose walks close a ring (as many walks as nodes or more): a
  block's sidewalks round it, a park's paths;
- the platforms unreached: the line's OSM platforms with no walk of the largest piece within REACH m of their outline
  (the user's test, #683: every stop's platform reachable from the footway network);
- the crossings by kind and source (version 5: a walk's `x`).

`--check` holds a line to the rules: the largest piece at least LARGEST of the length, no joins into a walk's middle,
every platform reached.
"""
import argparse
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SMALL = 200.0  # m: a piece this short is an island
END = 0.5  # m: a link this near a walk's end is at its end
LARGEST = 0.9  # the largest piece's share of the footway length the check asks for
REACH = 3.0  # m: a platform with a walk of the largest piece this near its outline is reached (a crossing by its end)
LINE_REACH = 8.0  # m: one OSM draws as a line along the track's edge (its far side unknown: a sidewalk beyond a lane)


def points(p):
    """A walk's points in m (the file's flat x, y in mm)."""
    return [(p[i] / 1000, p[i + 1] / 1000) for i in range(0, len(p), 2)]


def length(p):
    q = points(p)
    return sum(math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]) for i in range(1, len(q)))


def stats(net):
    """The graph's numbers for a network file's dict: {km, pieces, largest, small, dead: [(walk, end, x, y)], middle,
    crossings: {kind/src: n}}."""
    W = net["walks"]
    up = list(range(len(W)))

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    L = [length(w["p"]) for w in W]
    dead, middle = [], 0
    for i, w in enumerate(W):
        for e, links in enumerate(w["links"]):
            if not links and not w.get("link"):
                q = w["p"][-2:] if e else w["p"][:2]
                dead.append((i, e, q[0] / 1000, q[1] / 1000))
            for k, s in links:
                up[find(i)] = find(k)
                if END < s / 100 < L[k] - END:
                    middle += 1
    size = {}
    for i, w in enumerate(W):
        if not w.get("link"):
            r = find(i)
            size[r] = size.get(r, 0.0) + L[i]
    total = sum(size.values())
    # (the nodes: each walk's ends, joined where linked; a link into a walk's middle, its own node. A piece with as many
    # walks as nodes or more holds a ring: apart from the largest, a block's sidewalks round it, an island)
    node, mid = list(range(2 * len(W))), {}

    def root(i):
        while node[i] != i:
            node[i] = node[node[i]]
            i = node[i]
        return i

    for i, w in enumerate(W):
        for e, links in enumerate(w["links"]):
            for k, s in links:
                if s / 100 <= END:
                    j = 2 * k
                elif s / 100 >= L[k] - END:
                    j = 2 * k + 1
                else:
                    j = mid.setdefault((k, s), len(node))
                    if j == len(node):
                        node.append(j)
                node[root(2 * i + e)] = root(j)
    edges, nodes = {}, {}
    for i in range(len(W)):
        r = find(i)
        edges[r] = edges.get(r, 0) + 1
        nodes.setdefault(r, set()).update((root(2 * i), root(2 * i + 1)))
    big = max(size, key=size.get, default=None)
    rings = sorted(((size[r], r) for r in size if r != big and edges[r] >= len(nodes[r])), reverse=True)
    cross = {}
    for w in W:
        if w.get("x"):
            k = f"{w['x']['k']}/{w['x']['src']}"
            cross[k] = cross.get(k, 0) + 1
    at = {}
    for i, w in enumerate(W):
        at.setdefault(find(i), (w["p"][0] / 1000, w["p"][1] / 1000))
    return {"km": total / 1000, "pieces": len(size), "largest": max(size.values(), default=0) / (total or 1),
            "small": sum(1 for v in size.values() if v < SMALL), "dead": dead, "middle": middle, "crossings": cross,
            "rings": [(v, *at[r]) for v, r in rings]}


def seg_dist(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / l2))
    return math.hypot(a[0] + dx * t - x, a[1] + dy * t - y)


def inside(x, y, ring):
    c = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < ax + (bx - ax) * (y - ay) / (by - ay):
            c = not c
    return c


def platforms(net, line, reach=REACH):
    """The line's OSM platforms (data/lineN.json `platforms`, their outlines) none of whose outline lies within `reach`
    m of a walk of the network's largest piece (nor holds one): [(name, code, x, y)]. A platform the walkers cannot
    reach: no passenger can get to it (#683, the user's test)."""
    W = net["walks"]
    up = list(range(len(W)))

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    for i, w in enumerate(W):
        for links in w["links"]:
            for k, _ in links:
                up[find(i)] = find(k)
    size = {}
    for i, w in enumerate(W):
        size[find(i)] = size.get(find(i), 0.0) + length(w["p"])
    big = max(size, key=size.get)
    grid = {}
    for i, w in enumerate(W):
        if find(i) != big:
            continue
        q = points(w["p"])
        if w.get("under"):  # (an underpass reaches only where it comes up: its ends)
            q = [q[0], q[-1]]
            for x, y in q:
                grid.setdefault((math.floor(x / 5), math.floor(y / 5)), []).append((x, y))
            continue
        for a, b in zip(q, q[1:]):
            n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1])))
            for u in range(n + 1):
                x, y = a[0] + (b[0] - a[0]) * u / n, a[1] + (b[1] - a[1]) * u / n
                grid.setdefault((math.floor(x / 5), math.floor(y / 5)), []).append((x, y))
    out = []
    for pl in line.get("platforms") or ():
        ring = [tuple(p[:2]) for p in pl.get("p") or ()]
        if len(ring) < 2:
            continue
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        near = [q for i in range(math.floor((min(xs) - reach) / 5), math.floor((max(xs) + reach) / 5) + 1)
                for j in range(math.floor((min(ys) - reach) / 5), math.floor((max(ys) + reach) / 5) + 1)
                for q in grid.get((i, j), ())]
        edges = list(zip(ring, ring[1:] + (ring[:1] if pl.get("area") else [])))
        r = reach if pl.get("area") else LINE_REACH
        near = [q for i in range(math.floor((min(xs) - r) / 5), math.floor((max(xs) + r) / 5) + 1)
                for j in range(math.floor((min(ys) - r) / 5), math.floor((max(ys) + r) / 5) + 1)
                for q in grid.get((i, j), ())]
        if not any((pl.get("area") and inside(x, y, ring)) or min(seg_dist(x, y, a, b) for a, b in edges) <= r
                   for x, y in near):
            out.append((pl.get("name"), pl.get("code"), sum(xs) / len(xs), sum(ys) / len(ys)))
    return out


def read(ln, data=None):
    with open(os.path.join(data or os.path.join(ROOT, "data"), f"line{ln}.network.json"), encoding="utf-8") as f:
        return json.load(f)


def faults(st):
    out = []
    if st.get("unreached"):
        out.append(f"{len(st['unreached'])} platforms the walkers cannot reach")
    if st["largest"] < LARGEST:
        out.append(f"the largest piece holds {st['largest']:.0%} of the footway length (at least {LARGEST:.0%})")
    if st["middle"]:
        out.append(f"{st['middle']} joins into a walk's middle")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default="9,17,22,23,37")
    ap.add_argument("--check", action="store_true", help="exit 1 where a line falls short of the rules")
    ap.add_argument("--dead", action="store_true", help="list the dead ends and the rings apart by place")
    ap.add_argument("--data", help="the folder of the network files (default: this checkout's data/)")
    a = ap.parse_args(argv)
    print("| line | version | footways | pieces | the largest | pieces under 200 m | rings apart | dead ends "
          "| joins into a middle | platforms unreached | crossings |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    bad = []
    for ln in [s.strip() for s in a.lines.split(",") if s.strip()]:
        net = read(ln, a.data)
        st = stats(net)
        with open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8") as f:
            line = json.load(f)
        st["unreached"] = platforms(net, line)
        cr = ", ".join(f"{k} {v}" for k, v in sorted(st["crossings"].items())) or "-"
        print(f"| {ln} | {net.get('version')} | {st['km']:.1f} km | {st['pieces']} | {st['largest']:.0%} | {st['small']} "
              f"| {len(st['rings'])} | {len(st['dead'])} | {st['middle']} | {len(st['unreached'])} of "
              f"{len(line.get('platforms') or ())} | {cr} |")
        if a.dead:
            for i, e, x, y in st["dead"]:
                print(f"  dead end: walk {i} {'end' if e else 'start'} at {x:.1f},{y:.1f}")
            for v, x, y in st["rings"]:
                print(f"  a ring apart: {v:.0f} m of footway, at {x:.1f},{y:.1f}")
            for name, code, x, y in st["unreached"]:
                print(f"  a platform unreached: {name} {code or ''} at {x:.1f},{y:.1f}")
        bad += [f"line {ln}: {f}" for f in faults(st)]
    if a.check and bad:
        print("\n".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
