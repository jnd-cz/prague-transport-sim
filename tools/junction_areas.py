# SPDX-License-Identifier: AGPL-3.0-or-later
"""A junction as the lanes see it (#1188; the plan in that issue, 2026-12-11): an area with arms, not OSM's nodes.

    python -P -E tools/junction_areas.py --carriageway F [--at x,y,half] [--json OUT]   # the counts (and a place's junctions)

**Why**: OSM maps a junction's inside as nodes and short edges (a carriageway each, the track's busways, the links
across a median). Lanes drawn on them leave stubs in the middle, links missing and paths through a junction made of
several (the maintainer, 2026-12-11, of Spojovací, Ohrada, Balabenka and Kbelská). So:

- **A junction** is the nodes where three or more driven edges meet (`seeds`), those that belong together as one:
  joined by an edge no longer than their two reaches (a node's reach: the widest half carriageway of its edges and
  REACH m), or by an edge across a median (`median_link`: at both its ends it crosses carriageways that run side by
  side, one-way against each other). A roundabout's ring joins nothing: each of its entries is a junction.
- **An arm** is a street reaching the junction as one bundle: the edges leaving it within ARM_ANGLE of one another
  and ARM_APART m side by side (both carriageways, the track's busways).
- **A throat** is the one line across an arm where the junction begins, square to the arm: at the furthest of, per
  edge of the arm, its stop line (the roads file's approach, where OSM has the line or the crossing), the outer
  edge of a crossing near the junction, and where the edge's kerbs clear the crossing streets' (`city_lanes.mouths`).
  Every lane of the arm ends there, entering or leaving.
- **The inside** is every edge and node between the throats: they hold no lane. They say only whether one may drive
  from an arm to another (`city_lanes.junction_paths`).
- **The area** (`area`) is the survey's road surface inside the throats: the road cells within the hull of the
  throats' ends, joined to the junction's nodes, closed at each throat; its islands are its holes.

Two junctions whose throats leave under SPAN m of an edge between them are one (`areas` joins them and looks again).
"""
import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict, deque

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import city_lanes as cl  # noqa: E402

REACH = 4.0         # m beyond the widest half carriageway at a node: its reach (a crossing's depth)
MEDIAN = 45.0       # m: the longest edge across a median
ARM_ANGLE = math.radians(30)
ARM_APART = 30.0    # m side by side: the edges of one arm
ARM_LOOK = (4.0, 22.0)   # m out along an edge: where an arm's direction is read
STOP_MAX = 45.0     # m: a stop line further from the junction than this is another place's
CROSSING_NEAR = 10.0     # m beyond the kerbs' mouth: a crossing this near belongs to the junction
CROSSING_HALF = 2.5      # m: half a crossing along the street
SIDE = 3.0          # m a throat's line runs on beyond its outer edges' kerbs
ROUNDS = 4


def drawn(e, P, E):
    return P[e] if e in P else cl.points(E["xy"][e])


def seeds(R, driven):
    """{node: [(edge, end)]} of the nodes where three or more driven edges end."""
    E, at = R["edges"], defaultdict(list)
    for e in driven:
        if E["a"][e] != E["b"][e]:
            at[E["a"][e]].append((e, 0)), at[E["b"][e]].append((e, 1))
    return {n: v for n, v in at.items() if len(v) >= 3}, at


def away(p, end, lo=0.0, hi=6.0):
    """The direction an edge runs from its end, read between lo and hi m along it."""
    q = p if end == 0 else p[::-1]
    seg = np.diff(q, axis=0)
    cum = np.concatenate([[0], np.cumsum(np.hypot(seg[:, 0], seg[:, 1]))])
    hi = min(hi, float(cum[-1]))
    lo = min(lo, hi / 2)
    v = np.array([np.interp(hi, cum, q[:, 0]) - np.interp(lo, cum, q[:, 0]), np.interp(hi, cum, q[:, 1]) - np.interp(lo, cum, q[:, 1])])
    return v / (np.hypot(*v) or 1)


def median_link(e, R, at, P, ring=()):
    """Whether edge e crosses a median: at both its ends another edge crosses it (within 55 degrees of square), the
    two side by side (within 25 degrees), and driven one way against each other."""
    E = R["edges"]
    if E["length"][e] / 1000 > MEDIAN or e in ring:
        return False
    p = drawn(e, P, E)
    u = away(p, 0)

    def crossing(n, end):
        out = []
        for x, xe in at[n]:
            if x == e or x in ring or not E["oneway"][x]:
                continue
            v = away(drawn(x, P, E), xe)
            if abs(float(v @ away(p, end))) < 0.57:
                # the way it is driven: a to b, so from its a end it leaves, from its b end it arrives
                out.append(v if xe == 0 else -v)
        return out
    a, b = crossing(E["a"][e], 0), crossing(E["b"][e], 1)
    return any(float(x @ y) < -0.9 for x in a for y in b) and u is not None


def clusters(R, driven, half, P, ring=(), joined=()):
    """{seed node: junction id} by the rules above; joined: pairs of nodes that are one junction whatever else."""
    E = R["edges"]
    S, at = seeds(R, driven)
    up = {n: n for n in S}

    def find(n):
        while up[n] != n:
            up[n] = up[up[n]]
            n = up[n]
        return n

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            up[max(a, b)] = min(a, b)
    reach = {n: max(half.get(x, cl.MOUTH_HALF) for x in v) + REACH for n, v in S.items()}
    for n, v in S.items():
        for e, end in v:
            if e in ring:
                continue
            # the edge's far end, through the nodes where two edges meet
            m, x, xe, far = E["length"][e] / 1000, e, end, None
            for _ in range(8):
                far = E["b"][x] if xe == 0 else E["a"][x]
                if far in S or len(at[far]) != 2:
                    break
                x, xe = next((y, ye) for y, ye in at[far] if y != x)
                m += E["length"][x] / 1000
                if x in ring:
                    break
            if far in S and far != n and x not in ring and (m <= reach[n] + reach[far] or (x == e and median_link(e, R, at, P, ring))):
                union(n, far)
    for a, b in joined:
        if a in up and b in up:
            union(a, b)
    return {n: find(n) for n in S}, at


CHAIN = 90.0        # m: how far out an arm's edge is followed through the nodes where two edges meet
HULL_OUT = 40.0     # m: the furthest a throat is moved out of the other throats' hull
FORK = 0.5          # sine of 30 degrees: a node whose edges all run within this of one line is a fork, no junction


def chain(e, end, R, at, P, node_j):
    """An edge from its junction's end on, through the nodes where two edges meet, up to CHAIN m or the next
    junction: (its points, their m, [(edge, end towards the junction, m at which it starts)], the node it ends at)."""
    E = R["edges"]
    pts, pieces, base, x, xe, far = [], [], 0.0, e, end, None
    for _ in range(12):
        q = drawn(x, P, E) if xe == 0 else drawn(x, P, E)[::-1]
        pts.append(q if not pts else q[1:])
        pieces.append((x, xe, base))
        base += E["length"][x] / 1000
        far = E["b"][x] if xe == 0 else E["a"][x]
        nxt = [y for y in at[far] if y[0] != x]
        if far in node_j or len(nxt) != 1 or base > CHAIN:
            break
        x, xe = nxt[0]
    q = np.concatenate(pts)
    seg = np.diff(q, axis=0)
    return q, np.concatenate([[0], np.cumsum(np.hypot(seg[:, 0], seg[:, 1]))]), pieces, far


def arms_of(ns, node_j, R, at, P, half, M, stops, crossings, ring=()):
    """The arms of the junction of seed nodes ns: [{links, axis, origin, t, side}], a link (its chain's pieces, m along
    the chain to the throat, the node the chain ends at); and the junction's inside edges (between two of its nodes)."""
    E, j = R["edges"], node_j[ns[0]]
    links, inside = [], set()
    for n in ns:
        for e, end in at[n]:
            far = E["b"][e] if end == 0 else E["a"][e]
            if node_j.get(far) == j and e not in ring:
                inside.add(e)
            elif E["a"][e] != E["b"][e]:
                links.append((e, end))
    if not links:
        return [], inside
    fork = False
    if len(ns) == 1:
        u = [away(drawn(e, P, E), end) for e, end in links]
        fork = all(abs(float(a[0] * b[1] - a[1] * b[0])) < FORK for a in u for b in u)
        # (one-way edges parting or merging, none crossing another: one in or one out, the others within 75 degrees
        # of its line)
        if not fork and all(E["oneway"][e] for e, _ in links):
            ins = [i for i, (e, end) in enumerate(links) if end == 1]
            outs = [i for i, (e, end) in enumerate(links) if end == 0]
            if len(ins) == 1 or len(outs) == 1:
                one, rest = (ins[0], outs) if len(ins) == 1 else (outs[0], ins)
                fork = bool(rest) and all(float(u[one] @ u[i]) < -math.cos(math.radians(75)) for i in rest)
    # (an edge that comes back to the junction through nodes where two edges meet is inside, with them)
    kept, chains = [], []
    for e, end in links:
        c = chain(e, end, R, at, P, node_j)
        if node_j.get(c[3]) == j and e not in ring:
            inside.update(x for x, _, _ in c[2])
        else:
            kept.append((e, end))
            chains.append(c)
    links = kept
    if not links:
        return [], inside
    info = []
    for (e, end), (q, cum, pieces, far) in zip(links, chains):
        lo, hi = min(ARM_LOOK[0], cum[-1] / 4), min(ARM_LOOK[1], float(cum[-1]))
        v = np.array([np.interp(hi, cum, q[:, 0]) - np.interp(lo, cum, q[:, 0]), np.interp(hi, cum, q[:, 1]) - np.interp(lo, cum, q[:, 1])])
        info.append((v / (np.hypot(*v) or 1), q[0], q, cum, pieces, far))
    # (an edge joins an arm only if it runs with every edge of it: by pairs a street's edges would chain round a
    # square into one arm, Palackého náměstí)
    def together(i, k):
        (u, a), (v, b) = info[i][:2], info[k][:2]
        if float(u @ v) <= math.cos(ARM_ANGLE) or links[i][0] in ring or links[k][0] in ring:
            return False
        side = abs(float((b - a)[0] * u[1] - (b - a)[1] * u[0]))
        return side < ARM_APART and abs(float((b - a) @ u)) < 2 * ARM_APART
    groups = defaultdict(list)
    for i in sorted(range(len(links)), key=lambda i: math.atan2(info[i][0][1], info[i][0][0])):
        g = next((g for g, idx in groups.items() if all(together(i, k) for k in idx)), None)
        groups[len(groups) if g is None else g].append(i)
    arms, ringed = [], any(e in ring for e, _ in links)
    for idx in groups.values():
        axis = np.sum([info[i][0] for i in idx], axis=0)
        axis /= np.hypot(*axis) or 1
        origin = np.mean([info[i][1] for i in idx], axis=0)
        marked, kerbs, beyond, lat = [], [], [], []
        for i in idx:
            e, end = links[i]
            _, _, q, cum, pieces, _ = info[i]
            h = half.get((e, end), cl.MOUTH_HALF)
            side = float((q[0] - origin)[0] * axis[1] - (q[0] - origin)[1] * axis[0])   # to the right of the axis
            lat += [side - h, side + h]
            if e in ring or fork:
                kerbs.append(0.0)
                continue
            mouth = min(M.get((e, end), 0.0), float(cum[-1]))
            if ringed:     # (a roundabout's entry: its lanes end at the ring's edge, past the crossing)
                kerbs.append(float((np.array([np.interp(mouth, cum, q[:, 0]), np.interp(mouth, cum, q[:, 1])]) - origin) @ axis))
                continue
            where = lambda t, q=q, cum=cum, origin=origin, axis=axis: float(   # noqa: E731
                (np.array([np.interp(t, cum, q[:, 0]), np.interp(t, cum, q[:, 1])]) - origin) @ axis)
            kerbs.append(where(mouth))
            # (the stop line of the direction driving in, and the crossings near the junction, along the chain)
            for x, xe, base in pieces:
                s = stops.get((x, xe))
                if s is not None and base + s <= STOP_MAX:
                    marked.append(where(base + s))
                for c in crossings.get((x, xe), ()):
                    if base + c <= float(cum[-1]):
                        w = where(min(base + c + CROSSING_HALF, float(cum[-1])))
                        (marked if base + c <= mouth + CROSSING_NEAR else beyond).append(w)
        tau = max(marked) if marked else float(np.median(kerbs))
        arms.append({"idx": idx, "axis": axis, "origin": origin, "t": tau, "side": (min(lat) - SIDE, max(lat) + SIDE),
                     "fork": fork, "beyond": sorted(beyond), "still": any(links[i][0] in ring for i in idx) or fork})
    # (a throat inside the hull of the other arms' throats is in the junction's middle: out to the hull's edge, and to
    # the crossing just beyond it)
    if len(arms) >= 3:
        for arm in arms:
            if arm["still"]:
                continue
            others = [p for o in arms if o is not arm for p in throat_line(o, 0.0)]   # (kerb to kerb)
            hull = shapely.MultiPoint([tuple(p) for p in others]).convex_hull
            moved = 0.0
            while moved < HULL_OUT and hull.contains(shapely.Point(*(arm["origin"] + arm["axis"] * arm["t"]))):
                arm["t"] += 1.0
                moved += 1.0
            if moved:
                near = [w for w in arm["beyond"] if arm["t"] - CROSSING_HALF <= w <= arm["t"] + CROSSING_NEAR]
                if near:
                    arm["t"] = max(near)
    for arm in arms:
        out, tau, axis, origin = [], arm["t"], arm["axis"], arm["origin"]
        for i in arm.pop("idx"):
            e, end = links[i]
            _, _, q, cum, pieces, far = info[i]
            # where the chain crosses the throat's line, going out (its end if it never does)
            d = (q - origin) @ axis
            k = next((m for m in range(1, len(q)) if d[m] >= tau > d[m - 1]), None)
            if e in ring or fork:
                t = 0.0
            elif k is None:
                t = float(cum[-1]) if d[-1] < tau else 0.0
            else:
                t = float(cum[k - 1] + (tau - d[k - 1]) / (d[k] - d[k - 1]) * (cum[k] - cum[k - 1]))
            out.append((pieces, round(t, 2), far, t >= cum[-1] - 0.01))
        arm["links"] = out
    return arms, inside


def throat_line(arm, beyond=SIDE):
    """An arm's throat as its two end points (m): across the arm at its line, from `beyond` m left of its leftmost
    kerb to as much right of its rightmost."""
    o, u = arm["origin"] + arm["axis"] * arm["t"], arm["axis"]
    r = np.array([u[1], -u[0]])
    return o + r * (arm["side"][0] + SIDE - beyond), o + r * (arm["side"][1] - SIDE + beyond)


def stops_and_crossings(R, P):
    """Per edge end (edge, end at the junction): the m from that end of the stop line the roads file has for the
    direction driving to it (OSM's line or a crossing: `src`), and of each crossing on the edge."""
    E, stops, crossings = R["edges"], {}, defaultdict(list)
    for a in R["approaches"]:
        e, d = a.get("stopEdge", (a["edge"], a["dir"]))
        if a.get("src") not in ("osm", "zebra"):
            continue
        length = E["length"][e] / 1000
        stops[(e, 1 if d > 0 else 0)] = length - a["stop"] / 1000 if d > 0 else a["stop"] / 1000
    for x in R["crossings"]:
        if isinstance(x.get("road"), list) and "foot" in x:
            e, s = x["road"][0], x["road"][1] / 1000
            crossings[(e, 0)].append(s)
            crossings[(e, 1)].append(E["length"][e] / 1000 - s)
    return stops, crossings


def areas(C, R, P, ring=(), log=None):
    """The junctions of the division C: (inside, node_g, cut, junctions, counts).
      inside   the edges that hold no lane (between a junction's nodes, or wholly before a throat)
      node_g   {node: junction} of every node inside a junction
      cut      {(edge, end): m} where the edge's lanes end before that end
      junctions [{id, nodes, arms: [{links: [(edge, end, m)], throat: (point, point)}], fork}]"""
    E = R["edges"]
    driven = set(P)
    half = cl.half_widths(C, R, P)
    M = cl.mouths(C, R, P, ring)
    stops, crossings = stops_and_crossings(R, P)
    joined, n = set(), Counter()
    for _ in range(ROUNDS):
        node_j, at = clusters(R, driven, half, P, ring, joined)
        members = defaultdict(list)
        for nd, j in node_j.items():
            members[j].append(nd)
        inside, cut, node_g, out, again = set(), {}, dict(node_j), [], set()
        for j, ns in members.items():
            arms, ins = arms_of(ns, node_j, R, at, P, half, M, stops, crossings, ring)
            inside |= ins
            for x in ins:
                node_g[E["a"][x]] = node_g[E["b"][x]] = j
            rec = {"id": j, "nodes": ns, "arms": [], "fork": bool(arms and arms[0]["fork"])}
            for arm in arms:
                links = []
                for pieces, t, far, whole in arm["links"]:
                    # (the pieces wholly before the throat are inside; the lanes end on the piece the throat is on)
                    k = max(i for i, (_, _, base) in enumerate(pieces) if base <= t + 1e-6)
                    if whole and far in node_j and node_j[far] != j:
                        again.add((ns[0], far))      # (the throat lies beyond the next junction: the two are one)
                    if whole and far not in node_j:
                        k = len(pieces)              # (a dead end or a long chain: all of it inside)
                    for x, xe, _ in pieces[:k]:
                        if x not in ring:
                            inside.add(x)
                            node_g[E["b"][x] if xe == 0 else E["a"][x]] = j
                    if k < len(pieces):
                        x, xe, base = pieces[k]
                        left = round(min(max(t - base, 0.0), E["length"][x] / 1000), 2)
                        cut[(x, xe)] = max(cut.get((x, xe), 0.0), left)
                        links.append((x, xe, left))
                rec["arms"].append({"links": links, "throat": throat_line(arm)})
            out.append(rec)
        # two junctions whose throats leave an edge under SPAN m of lane are one
        for (e, end), t in cut.items():
            if e in ring or e in inside:
                continue
            if t + cut.get((e, 1 - end), 0.0) > E["length"][e] / 1000 - cl.SPAN:
                a, b = node_g.get(E["a"][e]), node_g.get(E["b"][e])
                if a is not None and b is not None and a != b and a in members and b in members:
                    again.add((members[a][0], members[b][0]))
        again -= joined
        n["rounds"] += 1
        if not again:
            break
        joined |= again
    for key in list(cut):
        if key[0] in inside:
            del cut[key]
    for r in out:
        for arm in r["arms"]:
            arm["links"] = [x for x in arm["links"] if x[0] not in inside]
    n.update({"junctions": len(out), "of several nodes": sum(len(r["nodes"]) > 1 for r in out), "forks": sum(r["fork"] for r in out),
              "arms": sum(len(r["arms"]) for r in out), "arms of several edges": sum(len(a["links"]) > 1 for r in out for a in r["arms"]),
              "edges inside": len(inside), "junctions joined for the lane left between them": len(joined)})
    return inside, node_g, cut, out, dict(n)


def area(rec, surface, cell=0.5):
    """A junction's area on the street surface: (mask, x0, y0, cell), the road cells within the hull of its throats'
    ends and its nodes' places (given as rec['at']), joined to those places, closed at each throat."""
    pts = [p for a in rec["arms"] for p in a["throat"]] + list(rec["at"])
    hull = shapely.MultiPoint([tuple(p) for p in pts]).convex_hull.buffer(1.0)
    x0, y0, x1, y1 = hull.bounds
    nx, ny = int((x1 - x0) / cell) + 2, int((y1 - y0) / cell) + 2
    gx, gy = x0 + (np.arange(nx) + 0.5) * cell, y0 + (np.arange(ny) + 0.5) * cell
    X, Y = np.meshgrid(gx, gy)
    free = ((surface.at(X.ravel(), Y.ravel()) & 1) > 0).reshape(ny, nx) & shapely.contains_xy(hull, X, Y)
    for a in rec["arms"]:
        p, q = a["throat"]
        m = int(np.hypot(*(q - p)) / (cell / 2)) + 1
        for u in np.linspace(0, 1, m):
            c = p + (q - p) * u
            i, k = int((c[1] - y0) / cell), int((c[0] - x0) / cell)
            if 0 <= i < ny and 0 <= k < nx:
                free[i, k] = False
    mask, queue = np.zeros((ny, nx), dtype=bool), deque()
    for p in rec["at"]:
        i, k = int((p[1] - y0) / cell), int((p[0] - x0) / cell)
        # (a node on the track's body or an island: the nearest road cell within 4 m)
        best = None
        for di in range(-8, 9):
            for dk in range(-8, 9):
                a, b = i + di, k + dk
                if 0 <= a < ny and 0 <= b < nx and free[a, b] and (best is None or di * di + dk * dk < best[0]):
                    best = (di * di + dk * dk, a, b)
        if best and not mask[best[1], best[2]]:
            mask[best[1], best[2]] = True
            queue.append(best[1:])
    while queue:
        i, k = queue.popleft()
        for a, b in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
            if 0 <= a < ny and 0 <= b < nx and free[a, b] and not mask[a, b]:
                mask[a, b] = True
                queue.append((a, b))
    return mask, x0, y0, cell


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--carriageway", required=True, help="the division's file")
    ap.add_argument("--at", help="x,y,half: list the junctions with a node in this square")
    ap.add_argument("--json", help="the counts, written here")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.perf_counter()
    with open(a.carriageway, encoding="utf-8") as f:
        C = json.load(f)
    R = cl.load("city.roads.json")
    P = {ed["e"]: cl.points(R["edges"]["xy"][ed["e"]]) for ed in C["edges"]}
    inside, node_g, cut, out, n = areas(C, R, P, cl.ring_edges(R["edges"]))
    n["seconds"] = round(time.perf_counter() - t0, 1)
    if a.at:
        x, y, h = (float(v) for v in a.at.split(","))
        xy = R["nodes"]["xy"]
        for r in out:
            if any(abs(xy[2 * nd] / 1000 - x) < h and abs(xy[2 * nd + 1] / 1000 - y) < h for nd in r["nodes"]):
                print(r["id"], len(r["nodes"]), "nodes;", "arms:", [[(e, end, t) for e, end, t in arm["links"]] for arm in r["arms"]])
    text = json.dumps(n, indent=1, ensure_ascii=False)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
