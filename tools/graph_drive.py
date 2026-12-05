# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's track graph as trams drive it (#988): one drivable network, every switch connected.

    python -P -E tools/graph_drive.py              # the findings, by place
    python -P -E tools/graph_drive.py --json PATH  # and every finding as a record
    python -P -E tools/graph_drive.py --way "Sídliště Řepy" "Vozovna Motol"   # a way as trams drive, into a depot's
                                                   # halls where the second stop has one near (#985's vehicle runs)

The graph (data/city.graph.json, tools/track_graph.py) says where a tram may go on from an edge's end: its `passes`;
data/city.speeds.json `dir` the way trams run on an edge (0 both ways). A tram's state is an edge and the end it
leaves by. Driving it as trams drive:

- **forward** over the passes, each edge the way trams run on it;
- **reversing** only where trams do (the maintainer, #937, #940, #988): at a single track's end where a timetable
  route turns ("single": a bidirectional tram; "triangle": backing into the stop, tools/graph_routes.py `turn`), on a
  depot's tracks (OSM's `service=yard`, graph_routes.depot_edges), on the street track in front of a depot (an edge
  that passes onto a depot's track: Vozovna Strašnice reverses there to reach every track inside), on a siding or
  a spur (OSM's `service=siding`, `spur`: a stub for manipulation, which a tram reverses through to get back), and at
  any dead end (`dead_ends`: Hlavní nádraží's two dead-end tracks by their platforms are used by bidirectional trams,
  the maintainer, #988, 2026-12-04);
- **backing over a depot's one-way track, or the one-way track in front of a depot, a siding, a spur, a dead end or
  a crossover**, against the way trams run on it, onto that track and nowhere else (`moves`, `back`): Vozovna
  Vokovice's fan of 22 edges opens onto the depot's way out, which OSM tags one-way, and its halls are dead ends
  beyond: a tram that has left by it backs into the fan (the maintainer's rule above, as at Motol and Strašnice;
  2026-12-04, 709 m). The same in front of Sídliště Řepy's spur and Vysočanská's dead end (the maintainer, #988,
  2026-12-04: "backing allowed too");
- **a crossover both ways** (`crossovers`: OSM's `service=crossover`, and a link the graph shows as one, `left_kind`),
  whatever one-way its tags say, taken by reversing on the street track next to it where it leads only away from it
  (the maintainer, #988, 2026-12-04: drivable): Holyně's pair of crossovers, each half tagged one-way into the
  middle, and the link at Muzeum.

**What is left outside** is told apart by what the graph shows at it (`left_kind`): `isolated` (no pass at either
end: a piece of the source joined to nothing), `crossover` (a link between two tracks whose both ends pass only
onto track that runs away from it, or only onto track that runs towards it: driven by reversing on the street, as
a bidirectional tram turns), `behind a one-way track` (a siding, a spur or a dead end whose way in or out is a
backing move over a one-way street track: Sídliště Řepy's spur), else `other`. A piece of several edges that pass
only onto each other is `isolated` too (12 m of depot track across another at Vozovna Vokovice).

**Not the trams' track in use** (`not_tram`, `not_in_use`): an edge the maintainer keeps as track not in use (data/truth.json
trackSources.notInUse: Smíchov's link, #934), or one of DI's that OSM has as no tram track in use along most of it:
the Petřín funicular (`railway=funicular`: not the tram graph's, to be left out in its build), disused or abandoned
track (`disused`, `abandoned`: kept, as the place decides; Maniny – Palmovka stays in the game; the maintainer, #988),
or nothing at all. They are counted apart, not as findings (#988: 9 of the 22 places off the network on 2026-12-02).

**Point 1, one drivable network**: the strongly connected parts of those states. Every edge should have a state in the
largest; one that has none is a finding, grouped by place, with what is wrong at it where the graph says (an end where
other edges meet and no pass leaves; a one-way edge no pass enters or leaves the way it runs).

**Point 3, depot runs** (`depots`, `depot_runs`, `way`): a depot is a group of depot track joined by passes, its halls'
tracks those with an end where no other edge meets. Every timetable route that starts with a pull-out or ends with a
pull-in (tools/graph_routes.py `turn` "depot") should have a way from a hall onto its first edge, or from its last edge
into a hall, driving as above (a reversal counts REVERSE_M m in the length).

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


REVERSE_M = 50.0   # m a reversal counts as in a way's length (a stop, the driver to the rear controls, slowly back)


def dead_ends(G):
    """The states at a dead end: (edge, the end it leaves by) where no other edge meets that end. A tram may reverse
    there (the module's text)."""
    return {(e, end) for e in range(G.n) for end in (0, 1) if len(G.ends[G.node(e, end)]) == 1}


def front_of(G, edges):
    """The edges outside `edges` that pass onto one of them: the street track in front of them."""
    out = set()
    for e in edges:
        for end in (0, 1):
            out.update(x for x, _ in G.next.get((e, end), ()) if x not in edges)
    return out


def crossovers(kinds):
    """The edges along OSM's crossovers (`service=crossover`, of any railway)."""
    return {e for e, k in enumerate(kinds) if any(sv == "crossover" for _, sv in k)}


def moves(G, s, stub_states, anywhere, back=None):
    """Where a tram goes on from state s (an edge and the end it leaves by): [(the next state, whether it reversed)].
    Forward over the passes onto edges it may run; a reversal on its own edge where trams reverse (`stub_states`,
    `anywhere`). back: (the edges in front of a depot, a siding, a spur, a dead end or a crossover, with the depots'
    edges; the edges backed onto: the depots', the sidings, spurs, dead ends and crossovers): on one of the first a
    tram may also reverse against the way trams run on it, and backing so it passes onto the second alone; it comes
    onto one against its way by a reversal on it or from one of the second."""
    e, end = s
    front, yard = back or ((), ())
    out = []
    if not G.runs(e, end):   # (backing over a one-way edge in front of a depot)
        out += [((x, 1 - k), False) for x, k in G.next.get(s, ()) if x in yard and G.runs(x, 1 - k)]
        out.append(((e, 1 - end), True))
        return out
    out += [((x, 1 - k), False) for x, k in G.next.get(s, ()) if G.runs(x, 1 - k)]
    if e in yard:   # (backing out of depot track onto such an edge against its way: to reverse there and go on)
        out += [((x, 1 - k), False) for x, k in G.next.get(s, ()) if not G.runs(x, 1 - k) and x in front]
    if (s in stub_states or e in anywhere) and G.runs(e, 1 - end):
        out.append(((e, 1 - end), True))
    elif e in front:
        out.append(((e, 1 - end), True))
    return out


def way(G, starts, goal, stub_states, anywhere, bound=20000.0, back=None):
    """The shortest way as trams drive (moves(): forward over the passes, reversing where trams may), from any of
    `starts` [(edge, end it leaves by)] to a state for which goal((edge, end)) holds: (metres, reversals, [(edge, end),
    ...]) or None within `bound` m. A start's own edge is not counted; each edge entered counts its length, each
    reversal REVERSE_M."""
    import heapq
    heap = [(0.0, 0, s, None) for s in starts if G.runs(*s)]
    heapq.heapify(heap)
    prev, done = {}, set()
    while heap:
        dist, rev, s, before = heapq.heappop(heap)
        if s in done or dist > bound:
            continue
        done.add(s)
        prev[s] = before
        if goal(s):
            path = [s]
            while prev[path[-1]] is not None:
                path.append(prev[path[-1]])
            return dist, rev, path[::-1]
        for t, turned in moves(G, s, stub_states, anywhere, back):
            if t not in done:
                heapq.heappush(heap, (dist + G.len[t[0]] + (REVERSE_M if turned else 0.0), rev + int(turned), t, s))
    return None


def depots(G, yard):
    """The depots: groups of depot track joined by passes, [{edges}], and per group its halls' tracks (depot edges with
    an end where no other edge meets: where a tram is put away)."""
    groups, seen = [], set()
    for e0 in sorted(yard):
        if e0 in seen:
            continue
        grp, todo = set(), [e0]
        while todo:
            e = todo.pop()
            if e in grp:
                continue
            grp.add(e)
            for end in (0, 1):
                for x, _ in G.next.get((e, end), ()):
                    if x in yard and x not in grp:
                        todo.append(x)
        seen |= grp
        halls = {e for e in grp if any(len(G.ends[G.node(e, end)]) == 1 for end in (0, 1))}
        groups.append((grp, halls))
    return groups


def depot_runs(G, routes, groups, stub_states, anywhere, back=None):
    """Point 3: per timetable route whose start is a pull-out or whose end is a pull-in (graph_routes `turn` "depot"), the
    way from the nearest depot's halls onto its first edge, or from its last edge into a hall: [(route, which, depot
    number, metres, reversals or None)]."""
    hall_of = {e: k for k, (_, halls) in enumerate(groups) for e in halls}
    out = []
    for r in routes:
        legs, turns = r.get("edges") or [], r.get("turn") or []
        if not legs:
            continue
        if turns[:1] == ["depot"]:
            e, d = legs[0][0], legs[0][1]
            target = (e, 1 if d > 0 else 0)
            starts = [(h, end) for h in hall_of for end in (0, 1) if len(G.ends[G.node(h, end)]) > 1]   # (leaving the hall)
            w = way(G, starts, lambda s, t=target: s == t, stub_states, anywhere, back=back)
            out.append((r["route"], r["shape"], "pull-out", hall_of.get(w[2][0][0]) if w else None, w[0] if w else None, w[1] if w else None))
        if turns[1:2] == ["depot"]:
            e, d = legs[-1][0], legs[-1][1]
            start = [(e, 1 if d > 0 else 0)]
            w = way(G, start, lambda s: s[0] in hall_of and len(G.ends[G.node(*s)]) == 1, stub_states, anywhere, back=back)
            out.append((r["route"], r["shape"], "pull-in", hall_of.get(w[2][-1][0]) if w else None, w[0] if w else None, w[1] if w else None))
    return out


def drive(G, stub_states, anywhere, back=None):
    """The strongly connected parts of the states as trams drive (moves()): {state: part}, and the largest part's
    number. With `back` the states include backing over a depot's one-way edges and those in front of it."""
    front, yard = back or ((), ())
    states = [(e, end) for e in range(G.n) for end in (0, 1) if G.runs(e, end) or e in front]
    succ = {s: [t for t, _ in moves(G, s, stub_states, anywhere, back)] for s in states}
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


def joined(G, e, among):
    """The edges of `among` joined to e by passes through edges of `among`, e with them."""
    seen, todo = set(), [e]
    while todo:
        x = todo.pop()
        if x in seen:
            continue
        seen.add(x)
        todo += [y for end in (0, 1) for y, _ in G.next.get((x, end), ()) if y in among and y not in seen]
    return seen


def left_kind(G, e, main_edges, stubby, left=()):
    """What the graph shows at an edge outside the drivable network (the module's text): `isolated`, `crossover`,
    `behind a one-way track` or `other`. stubby: the sidings, spurs and depot track (where a tram may reverse); left:
    the edges outside (a piece of several edges joined to nothing but itself is isolated)."""
    ends = [G.next.get((e, end), []) for end in (0, 1)]
    piece = joined(G, e, set(left) | {e})
    if not any(y in main_edges for x in piece for end in (0, 1) for y, _ in G.next.get((x, end), ())):
        return "isolated"

    def flows(x, k):
        """+1 where trams on edge x run away from its end k, -1 towards it, 0 both ways."""
        return 0 if not G.dirs[x] else (1 if G.runs(x, 1 - k) else -1)
    met = [[flows(x, k) for x, k in nx if x in main_edges] for nx in ends]
    if all(met) and all(len(nx) == len(m) for nx, m in zip(ends, met)):
        a, b = set(met[0]), set(met[1])
        if a == b and len(a) == 1 and 0 not in a:
            return "crossover"
    dead = [len(G.ends[G.node(e, end)]) == 1 for end in (0, 1)]
    if e in stubby or any(dead):
        return "behind a one-way track"
    return "other"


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


def not_in_use(g, truth=None):
    """The edges the maintainer keeps as track not in use (data/truth.json trackSources.notInUse, by DI's record IDs:
    rails lying there, joined to nothing; Smíchov's link, #934): every record of the edge named."""
    import di_tracks
    named = di_tracks.maintainer_records("notInUse", truth)
    return {e for e, rs in enumerate(g["edges"]["records"]) if rs and all(str(r) in named for r in rs)}


def sidings(kinds):
    """The edges OSM has as a tram siding or spur."""
    return {e for e, k in enumerate(kinds) if any(r == "tram" and s in ("siding", "spur") for r, s in k)}


def print_way(G, g, groups, stub_states, anywhere, frm, to, back=None):
    """--way: the way as trams drive from the tracks at one stop to another's (a depot's halls near it)."""
    import numpy as np
    import shapely
    import place_picture
    from geo import Frame
    F = Frame()
    lines = [shapely.LineString(p) for p in G.pts]
    tree = shapely.STRtree(lines)

    def near(name, r):
        st, _ = place_picture.gtfs_stops(name)
        if not st:
            sys.exit(f"no GTFS stop named {name}")
        x, y = F.xy([q["lat"] for q in st], [q["lon"] for q in st])
        pts = shapely.points(np.ravel(x), np.ravel(y))
        return {int(i) for i in tree.query(pts, predicate="dwithin", distance=r)[1]}
    a, b = near(frm, 40.0), near(to, 300.0)
    halls = {e for grp, h in groups if grp & b for e in h}
    starts = [(e, end) for e in a for end in (0, 1)]
    if halls:
        goal, what = (lambda s: s[0] in halls and len(G.ends[G.node(*s)]) == 1), f"into the halls of the depot at {to} ({len(halls)} tracks)"
    else:
        tgt = near(to, 40.0)
        goal, what = (lambda s: s[0] in tgt), f"onto the tracks at {to}"
    w = way(G, starts, goal, stub_states, anywhere, back=back)
    if w is None:
        print(f"no way from {frm} {what}, as trams drive")
        return 1
    rev = [w[2][k][0] for k in range(1, len(w[2])) if w[2][k][0] == w[2][k - 1][0]]
    print(f"from {frm} {what}: {w[0]:.0f} m, {w[1]} reversal{'s' if w[1] != 1 else ''}" + (f" (on edge {', '.join(map(str, rev))})" if rev else ""))
    print("   edges (edge, the end it is left by):", w[2])
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--json", help="write every finding as a record")
    ap.add_argument("--angles", action="store_true", help="the passes' turns, by 5 degrees (MAX_TURN's calibration)")
    ap.add_argument("--way", nargs=2, metavar=("FROM", "TO"), help="GTFS stop names: the way from the first's tracks to "
                    "the second's, into the halls of a depot within 300 m of it where there is one")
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
    gone, side = not_tram(kinds) | not_in_use(g), sidings(kinds)
    ends = dead_ends(G)
    dead = {e for e, _ in ends}

    def run(cross):
        for e in cross:   # (a crossover both ways)
            G.dirs[e] = 0
        onto = set(yard) | side | dead | cross
        back = (set(anywhere) | front_of(G, side | dead | cross), onto)
        part, big = drive(G, stubs | ends, anywhere | side, back)
        return back, part, big, {e for (e, _), p in part.items() if p == big}
    cross = crossovers(kinds)
    back, part, big, main_edges = run(cross)
    # (and the links the graph shows as a crossover, among the edges left out: their neighbours are in the network now)
    rest = sorted(set(range(G.n)) - main_edges - gone)
    more = {e for e in rest if left_kind(G, e, main_edges, set(), rest) == "crossover"}
    if more:
        cross |= more
        back, part, big, main_edges = run(cross)
    stubs = stubs | ends
    out_edges = sorted(set(range(G.n)) - main_edges - gone)
    km = sum(G.len) / 1000
    print(f"graph {g['build']}: {G.n} edges, {km:.1f} km; {len(yard)} depot edges, {len(anywhere) - len(yard)} in front of a depot, "
          f"{len(side)} sidings and spurs, {len(dead)} dead ends, {len(cross)} crossovers ({len(more)} of them by the graph alone), "
          f"{len(stubs)} states a tram may reverse at")
    left = sorted(gone - main_edges)
    print(f"not the trams' track (OSM: funicular, disused, abandoned or nothing): {len(gone)} edges, {sum(G.len[e] for e in gone):.0f} m; "
          f"{len(left)} of them off the network, {sum(G.len[e] for e in left):.0f} m: "
          + ", ".join(f"{k} {n}" for k, n in Counter(("+".join(sorted({r for r, _ in kinds[e]})) or "nothing") for e in left).most_common()))
    print(f"point 1, one drivable network: {len(main_edges)} edges in the largest part; {len(out_edges)} outside it, "
          f"{sum(G.len[e] for e in out_edges):.0f} m")
    F = Frame()
    found = []
    stubby = side | set(yard)
    kind_of = {e: left_kind(G, e, main_edges, stubby, out_edges) for e in out_edges}
    for e in out_edges:
        mid = G.pts[e][len(G.pts[e]) // 2]
        why = [f"edge {e} end {end}: no pass" for end in (0, 1) if len(G.ends[G.node(e, end)]) >= 2 and not G.next.get((e, end))]
        found.append((mid[0], mid[1], e, why))
    print("   by what the graph shows: " + ", ".join(f"{k} {n} edges ({sum(G.len[e] for e in out_edges if kind_of[e] == k):.0f} m)"
                                                    for k, n in Counter(kind_of.values()).most_common()))
    for gr in places(found):
        x = sum(f[0] for f in gr) / len(gr)
        y = sum(f[1] for f in gr) / len(gr)
        la, lo = F.ll(x, y)
        why = [w for f in gr for w in f[3]]
        print(f"   {len(gr):3d} edges, {sum(G.len[f[2]] for f in gr):5.0f} m at {float(la):.5f}, {float(lo):.5f}: "
              f"{', '.join(f'{k} {n}' for k, n in Counter(kind_of[f[2]] for f in gr).most_common())}; one way: "
              f"{dict(Counter(G.dirs[f[2]] for f in gr))}" + (f"; {'; '.join(why)}" if why else ""))
    groups = depots(G, yard)
    if a.way:
        return print_way(G, g, groups, stubs, anywhere | side, *a.way, back=back)
    runs = depot_runs(G, rt["routes"], groups, stubs, anywhere | side, back)
    ok = [r for r in runs if r[4] is not None]
    print(f"point 3, depot runs: {len(groups)} depots ({sum(len(h) for _, h in groups)} hall tracks); of {len(runs)} pull-outs and pull-ins "
          f"of the timetable's routes, {len(ok)} have a way to or from a hall, {sum(1 for r in ok if r[5])} of them reversing "
          f"(at most {max((r[5] for r in ok), default=0)} times); the longest {max((r[4] for r in ok), default=0):.0f} m")
    for r in [r for r in runs if r[4] is None][:12]:
        print(f"   no way: line {r[0]} ({r[1]}) {r[2]}")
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
        rec = {"graph": g["build"], "outside": [{"edge": e, "kind": kind_of[e], "why": w} for _, _, e, w in found],
               "switches": [{"kind": k, "node": nd, "xy": [round(xy[0], 2), round(xy[1], 2)], "what": what} for k, nd, xy, what in sw]}
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
