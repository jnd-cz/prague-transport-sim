# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's track graph as trams drive it (#988): one drivable network, every switch connected.

    python -P -E tools/graph_drive.py              # the findings, by place
    python -P -E tools/graph_drive.py --json PATH  # and every finding as a record

The graph (data/city.graph.json, tools/track_graph.py) says where a tram may go on from an edge's end: its `passes`;
data/city.speeds.json `dir` the way trams run on an edge (0 both ways). A tram's state is an edge and the end it
leaves by. Driving it as trams drive:

- **forward** over the passes, each edge the way trams run on it;
- **reversing** only where trams do (the maintainer, #937, #940, #988): at a single track's end where a timetable
  route turns ("single": a bidirectional tram; "triangle": backing into the stop, tools/graph_routes.py `turn`), on a
  depot's tracks (OSM's `service=yard`, graph_routes.depot_edges), on the street track in front of a depot (an edge
  that passes onto a depot's track: Vozovna Strašnice reverses there to reach every track inside), and on a siding or
  a spur (OSM's `service=siding`, `spur`: a stub for manipulation, which a tram reverses through to get back).

**Not the trams' track in use** (`not_tram`): an edge of DI's that OSM has as no tram track in use along most of it:
the Petřín funicular (`railway=funicular`: not the tram graph's, to be left out in its build), disused or abandoned
track (`disused`, `abandoned`: kept, as the place decides; Maniny – Palmovka stays in the game; the maintainer, #988),
or nothing at all. They are counted apart, not as findings (#988: 9 of the 22 places off the network on 2026-12-02).

**Point 1, one drivable network**: the strongly connected parts of those states. Every edge should have a state in the
largest; one that has none is a finding, grouped by place, with what is wrong at it where the graph says (an end where
other edges meet and no pass leaves; a one-way edge no pass enters or leaves the way it runs).

**Point 2, every switch connected**: at each node where two or more edge ends meet,
- an end with no pass (`no pass`);
- a pass that turns more than MAX_TURN degrees between the two edges' headings at the node (`sharp`);
- two ends lying straight on, within STRAIGHT degrees, with no pass between them (`straight, no pass`);
- OSM's switches (`railway=switch` nodes on tram ways) with no node of three or more ends within SWITCH_NEAR m
  (`OSM switch, no node`).
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEAD = 4.0          # m from the node over which an edge's heading there is read
MAX_TURN = 40.0     # degrees: a pass turning more is not a tram's (calibrated: see --angles)
STRAIGHT = 8.0      # degrees: two ends lying this straight on are one track through the node
SWITCH_NEAR = 15.0  # m from an OSM switch to a node of the graph where three or more ends meet (1,000 of OSM's 1,017 lie within
# 15 m, 930 within 5: DI's node is where the tracks part, OSM's at the switch's tip; 2026-12-02)
GROUP = 30.0        # m: findings this near each other are one place
REVERSE_TURNS = ("single", "triangle")


class Graph:
    """The graph's edges, ends and passes, and the way trams run on each edge."""

    def __init__(self, g, dirs):
        self.g, self.dirs = g, list(dirs)
        E = g["edges"]
        self.n = len(E["a"])
        self.a, self.b = E["a"], E["b"]
        self.pts = [track_graph.edge_points(g, e) for e in range(self.n)]
        self.len = [sum(math.dist(p, q) for p, q in zip(ps, ps[1:])) for ps in self.pts]
        self.ends = defaultdict(list)       # node -> [(edge, end)]
        for e in range(self.n):
            self.ends[self.a[e]].append((e, 0))
            self.ends[self.b[e]].append((e, 1))
        self.next = defaultdict(list)       # (edge, end) -> [(edge, end)]: arriving by the first, leaving by the second
        P = g["passes"]
        for k in range(0, len(P), 4):
            p, q = (P[k], P[k + 1]), (P[k + 2], P[k + 3])
            self.next[p].append(q)
            self.next[q].append(p)

    def node(self, e, end):
        return self.b[e] if end else self.a[e]

    def runs(self, e, leave):
        """Whether a tram may run edge e leaving by its end `leave` (1: as drawn)."""
        return not self.dirs[e] or self.dirs[e] == (1 if leave == 1 else -1)

    def heading_out(self, e, end):
        """The unit heading leaving the node at edge e's end `end`, into the edge, read over HEAD m."""
        ps = self.pts[e] if end == 0 else self.pts[e][::-1]
        x0, y0 = ps[0]
        acc, k = 0.0, 1
        while k < len(ps) - 1 and acc + math.dist(ps[k - 1], ps[k]) < HEAD:
            acc += math.dist(ps[k - 1], ps[k])
            k += 1
        dx, dy = ps[k][0] - x0, ps[k][1] - y0
        m = math.hypot(dx, dy) or 1e-9
        return dx / m, dy / m

    def turn(self, p, q):
        """Degrees a tram turns passing from edge end p into edge end q at their node (0: straight on)."""
        hx, hy = self.heading_out(*p)
        ix, iy = self.heading_out(*q)
        c = max(-1.0, min(1.0, -(hx * ix + hy * iy)))   # (arriving is the reverse of leaving by p)
        return math.degrees(math.acos(c))


def reversals(G, routes, yard):
    """The states (edge, end) at which a tram may reverse: {(e, end)} (it leaves by `end` and comes back by the other)
    and the edges it may reverse anywhere on. The single tracks' ends where a timetable route turns by reversing, a
    depot's tracks, the street track in front of a depot."""
    stub_states = set()
    for r in routes:
        turns = r.get("turn") or []
        legs = r.get("edges") or []
        if not legs:
            continue
        for k, (first, last) in enumerate(((True, False), (False, True))):
            if len(turns) <= k or turns[k] not in REVERSE_TURNS:
                continue
            e, d = (legs[0][0], legs[0][1]) if first else (legs[-1][0], legs[-1][1])
            for end in (0, 1):   # (the route's end edge, and on from it to the single track's end it reaches)
                todo, seen = [(e, end)], set()
                while todo:
                    s = todo.pop()
                    if s in seen or len(seen) > 20:
                        continue
                    seen.add(s)
                    if len(G.ends[G.node(*s)]) == 1:
                        stub_states.add(s)
                        continue
                    for x, k2 in G.next.get(s, ()):
                        todo.append((x, 1 - k2))
    front = set()
    for e in yard:
        for end in (0, 1):
            for x, _ in G.next.get((e, end), ()):
                if x not in yard:
                    front.add(x)
    return stub_states, set(yard) | front


def drive(G, stub_states, anywhere):
    """The strongly connected parts of the states as trams drive: {state: part}, and the largest part's number."""
    states = [(e, end) for e in range(G.n) for end in (0, 1) if G.runs(e, end)]
    succ = {}
    for s in states:
        e, end = s
        out = [(x, 1 - k) for x, k in G.next.get(s, ()) if G.runs(x, 1 - k)]
        if (s in stub_states or e in anywhere) and G.runs(e, 1 - end):
            out.append((e, 1 - end))
        succ[s] = out
    index, low, onst, st, part = {}, {}, set(), [], {}
    idx = parts = 0
    for v0 in states:
        if v0 in index:
            continue
        work = [(v0, iter(succ[v0]))]
        index[v0] = low[v0] = idx
        idx += 1
        st.append(v0)
        onst.add(v0)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = idx
                    idx += 1
                    st.append(w)
                    onst.add(w)
                    work.append((w, iter(succ[w])))
                    break
                if w in onst:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    while True:
                        w = st.pop()
                        onst.discard(w)
                        part[w] = parts
                        if w == v:
                            break
                    parts += 1
    big = Counter(part.values()).most_common(1)[0][0] if part else None
    return part, big


def switches(G, osm_switches=()):
    """Point 2's findings: [(kind, node or None, (x, y), what)], and every pass's turn in degrees."""
    out, turns = [], []
    for nd, ends in G.ends.items():
        if len(ends) < 2:
            continue
        xy = G.pts[ends[0][0]][-1 if ends[0][1] else 0]
        for p in ends:
            if not G.next.get(p):
                out.append(("no pass", nd, xy, f"edge {p[0]} end {p[1]}: {len(ends)} ends meet, none passes on"))
        seen = set()
        for p in ends:
            for q in G.next.get(p, ()):
                key = tuple(sorted((p, q)))
                if key in seen:
                    continue
                seen.add(key)
                t = G.turn(p, q)
                turns.append(t)
                if t > MAX_TURN:
                    out.append(("sharp", nd, xy, f"edges {p[0]} and {q[0]} pass turning {t:.0f} degrees"))
        for i, p in enumerate(ends):
            for q in ends[i + 1:]:
                if q in G.next.get(p, ()) or p[0] == q[0]:
                    continue
                if G.turn(p, q) <= STRAIGHT:
                    out.append(("straight, no pass", nd, xy, f"edges {p[0]} and {q[0]} lie straight on, no pass"))
    if len(osm_switches):
        from scipy.spatial import cKDTree
        nodes = [(nd, G.pts[ends[0][0]][-1 if ends[0][1] else 0]) for nd, ends in G.ends.items() if len(ends) >= 3]
        tree = cKDTree([xy for _, xy in nodes])
        for x, y in osm_switches:
            if not math.isfinite(tree.query((x, y), distance_upper_bound=SWITCH_NEAR)[0]):
                out.append(("OSM switch, no node", None, (x, y), f"OSM's switch with no node of three or more ends within {SWITCH_NEAR:g} m"))
    return out, turns


def places(items, near=GROUP):
    """Items [(x, y, ...)] grouped where they lie within `near` m of each other: [[item, ...]], the largest first."""
    groups = []
    for it in items:
        hit = [gr for gr in groups if any(math.dist(it[:2], o[:2]) <= near for o in gr)]
        if hit:
            hit[0].append(it)
            for gr in hit[1:]:
                hit[0].extend(gr)
                groups.remove(gr)
        else:
            groups.append([it])
    return sorted(groups, key=len, reverse=True)


def osm_switch_nodes():
    """OSM's switches where three or more directions of track in use (railway=tram) leave the node, city frame. A switch
    node onto a disused or proposed track (railway=disused, proposed) is left out: 12 of 17 nodes without a junction of
    the graph were such (Hybernská, Muzeum, near Flora, Kobylisy; 2026-12-02), track that is no more or not yet."""
    import osm_local
    from geo import Frame
    F = Frame()
    dirs = Counter()
    for w in osm_local.ways(lambda t: t.get("railway") == "tram"):
        ns = w["nodes"]
        for i, n in enumerate(ns):
            dirs[n] += (i > 0) + (i < len(ns) - 1)
    sw = [n for n in osm_local.nodes(lambda t: t.get("railway") == "switch") if dirs[n["id"]] >= 3]
    if not sw:
        return []
    x, y = F.xy([n["lat"] for n in sw], [n["lon"] for n in sw])
    import numpy as np
    return [(float(a), float(b)) for a, b in zip(np.ravel(x), np.ravel(y))]


NOT_TRAM = ("funicular", "disused", "abandoned")
OVERLAP = 0.5      # of an edge's length within 3 m of an OSM way: that way is the edge's


def osm_kinds(G, ways):
    """Per edge, OSM's railway ways along it: [(railway, service)] of the ways over OVERLAP of the shorter one's length
    within 3 m. `ways`: [(line, railway, service)] city frame."""
    import shapely
    tree = shapely.STRtree([w[0] for w in ways])
    out = []
    for e in range(G.n):
        ln = shapely.LineString(G.pts[e])
        zone = ln.buffer(3.0)
        got = []
        for k in tree.query(zone, predicate="intersects"):
            w = ways[int(k)]
            if w[0].intersection(zone).length >= OVERLAP * min(ln.length, w[0].length):
                got.append((w[1], w[2]))
        out.append(got)
    return out


def osm_railways():
    """OSM's railway ways as [(line, railway, service)], city frame."""
    import numpy as np
    import shapely
    import osm_local
    from geo import Frame
    F, out = Frame(), []
    for w in osm_local.ways(lambda t: "railway" in t):
        gm = w["geometry"]
        x, y = F.xy([q["lat"] for q in gm], [q["lon"] for q in gm])
        xs, ys = np.ravel(x), np.ravel(y)
        if len(xs) > 1:
            out.append((shapely.LineString(list(zip(xs, ys))), w["tags"].get("railway"), w["tags"].get("service", "")))
    return out


def not_tram(kinds):
    """The edges OSM has as no tram track in use: only NOT_TRAM ways along them, or none."""
    return {e for e, k in enumerate(kinds) if not any(r == "tram" for r, _ in k)}


def sidings(kinds):
    """The edges OSM has as a tram siding or spur."""
    return {e for e, k in enumerate(kinds) if any(r == "tram" and s in ("siding", "spur") for r, s in k)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--json", help="write every finding as a record")
    ap.add_argument("--angles", action="store_true", help="the passes' turns, by 5 degrees (MAX_TURN's calibration)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import graph_routes
    from geo import Frame

    def load(name):
        with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
            return json.load(f)
    g, sp, rt = load("city.graph.json"), load("city.speeds.json"), load("city.routes.json")
    for name, d in (("city.speeds.json", sp), ("city.routes.json", rt)):
        if d["graph"] != g["build"]:
            sys.exit(f"data/{name} is of graph {d['graph']}, the graph is {g['build']}")
    G = Graph(g, sp["dir"])
    yard = graph_routes.depot_edges(g, graph_routes.osm_yards())
    stubs, anywhere = reversals(G, rt["routes"], yard)
    kinds = osm_kinds(G, osm_railways())
    gone, side = not_tram(kinds), sidings(kinds)
    part, big = drive(G, stubs, anywhere | side)
    main_edges = {e for (e, _), p in part.items() if p == big}
    out_edges = sorted(set(range(G.n)) - main_edges - gone)
    km = sum(G.len) / 1000
    print(f"graph {g['build']}: {G.n} edges, {km:.1f} km; {len(yard)} depot edges, {len(anywhere) - len(yard)} in front of a depot, "
          f"{len(side)} sidings and spurs, {len(stubs)} single tracks' ends where a route reverses")
    left = sorted(gone - main_edges)
    print(f"not the trams' track (OSM: funicular, disused, abandoned or nothing): {len(gone)} edges, {sum(G.len[e] for e in gone):.0f} m; "
          f"{len(left)} of them off the network, {sum(G.len[e] for e in left):.0f} m: "
          + ", ".join(f"{k} {n}" for k, n in Counter(("+".join(sorted({r for r, _ in kinds[e]})) or "nothing") for e in left).most_common()))
    print(f"point 1, one drivable network: {len(main_edges)} edges in the largest part; {len(out_edges)} outside it, "
          f"{sum(G.len[e] for e in out_edges):.0f} m")
    F = Frame()
    found = []
    for e in out_edges:
        mid = G.pts[e][len(G.pts[e]) // 2]
        why = [f"edge {e} end {end}: no pass" for end in (0, 1) if len(G.ends[G.node(e, end)]) >= 2 and not G.next.get((e, end))]
        found.append((mid[0], mid[1], e, why))
    for gr in places(found):
        x = sum(f[0] for f in gr) / len(gr)
        y = sum(f[1] for f in gr) / len(gr)
        la, lo = F.ll(x, y)
        why = [w for f in gr for w in f[3]]
        print(f"   {len(gr):3d} edges, {sum(G.len[f[2]] for f in gr):5.0f} m at {float(la):.5f}, {float(lo):.5f}; one way: "
              f"{dict(Counter(G.dirs[f[2]] for f in gr))}" + (f"; {'; '.join(why)}" if why else ""))
    sw, turns = switches(G, osm_switch_nodes())
    kinds = Counter(k for k, *_ in sw)
    print(f"point 2, every switch connected: {sum(1 for v in G.ends.values() if len(v) >= 3)} nodes of three or more ends, "
          f"{len(turns)} passes; findings: {dict(kinds) or 'none'}")
    for kind in kinds:
        for gr in places([(xy[0], xy[1], nd, what) for k, nd, xy, what in sw if k == kind])[:12]:
            la, lo = F.ll(gr[0][0], gr[0][1])
            print(f"   {kind}: {float(la):.5f}, {float(lo):.5f}: {gr[0][3]}" + (f" (and {len(gr) - 1} more there)" if len(gr) > 1 else ""))
    if a.angles:
        h = Counter(int(t // 5) * 5 for t in turns)
        print("passes by turn:", ", ".join(f"{k}-{k + 5}: {h[k]}" for k in sorted(h)))
    if a.json:
        rec = {"graph": g["build"], "outside": [{"edge": e, "why": w} for _, _, e, w in found],
               "switches": [{"kind": k, "node": nd, "xy": [round(xy[0], 2), round(xy[1], 2)], "what": what} for k, nd, xy, what in sw]}
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
