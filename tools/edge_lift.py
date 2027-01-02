# SPDX-License-Identifier: AGPL-3.0-or-later
"""The rails' height over their bed on every edge of the city's graph, from the edges' styles (#715 step 4): a line's
`lift` (tools/track_styles.py `lift`), as one field over the tracks.

A line's rule: a style's offset (grass, ballast: data/truth.json trackHeights.railAboveDeck), blended in over RAMP m
inside each end of its section, a section shorter than 2 RAMP over half its length. Along one route that is a
function of the route position. On the graph a place is reached by several routes, and each edge read as a line of
its own gave its own answer: where two ballast tracks merge and one of them has a paved crossing 5 m before the switch,
the bed stepped by 110 mm between two edges of one track (46 of the graph's 2,799 passes stepped by over 10 mm).

So the same rule by place: a stretch of track with a lifted bed is a region of the graph (the edges' sections of one
offset, joined through the nodes they meet at), and the lift at a point is the offset blended by its distance along
the tracks to the nearest end of the region, by any track, over RAMP or the region's half-length (the farthest any
of its points lies from an end), whichever is shorter. On plain track that is the line's rule to the millimetre, and
it has one value at every node, so the bed steps nowhere.

Where a region ends:
- where its style does on an edge;
- at a node where the lifted track does not go on: no tram passes there from one lifted edge onto another (ballast
  track running into a paved junction). The bed comes up to the rails inside the lifted edge, as a line's does;
- not at a track's dead end, and not at a node the lifted track runs through while another track there is not lifted
  (a paved leg leaving ballast track at a switch, a paved track crossing it). There the through track keeps its bed,
  and the other track's first RAMP m lie in it: the node's lift tapers along them (`spill`). A leg whose paving ends
  under SLIVER m before the node is such a leg too (`stubs`). Brought up to the rails
  at the node instead, the through track's bed rose by its whole offset at every such switch (six places on lines 9
  and 17); kept on the through track alone, it stepped by the offset along the leg (24 passes).

A line's own lift differs from it where the line's rule dips between two sections of one style that touch (a
review's answer beside the lidar's run: the bed came up to the rails and went down again over 30 m with nothing
there on the ground), and where its route takes such a leg (the line's bed came up before the switch).
"""
import heapq

from track_styles import LIFT_STEP, RAMP, SLIVER

TOUCH = 0.15   # m: a section's end this near an edge's end reaches its node (the sections are written to 0.1 m)
JOIN = 0.05    # m: two sections of one offset this near on an edge are one stretch
INF = float("inf")


def blend(x):
    """A ramp's share of the offset at x of its length (tools/track_styles.py `lift`)."""
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def stretches(secs, length, off, d):
    """An edge's stretches of the offset d: [[from, to], ...] merged, from its sections [[from, to, style, ...], ...]."""
    out = []
    for lo, hi, style, *_ in sorted(secs):
        if off.get(style, 0) != d or hi - lo <= 0:
            continue
        # (a section written to 0.1 m ends a few centimetres short of its edge's end: it reaches it)
        lo, hi = (0.0 if lo <= TOUCH else lo), (length if hi >= length - TOUCH else hi)
        if out and lo <= out[-1][1] + JOIN:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return out


def _find(root, v):
    while root.setdefault(v, v) != v:
        root[v] = root[root[v]]
        v = root[v]
    return v


def _nearest(start, link, reach=INF):
    """{vertex: its distance from the nearest of `start` ({vertex: distance}) over `link` ({vertex: [(vertex, metres)]}),
    up to `reach`}."""
    dist = dict(start)
    heap = [(dv, k, v) for k, (v, dv) in enumerate(dist.items())]
    heapq.heapify(heap)
    count = len(heap)
    while heap:
        dv, _, v = heapq.heappop(heap)
        if dv > dist.get(v, INF):
            continue
        for u, w in link.get(v, ()):
            if dv + w < dist.get(u, INF) and dv + w <= reach:
                dist[u] = dv + w
                count += 1
                heapq.heappush(heap, (dv + w, count, u))
    return dist


def reached(runs, a, b, length):
    """{node: [(edge, stretch, end), ...]}: the lifted stretches that reach each node."""
    at = {}
    for e, rs in enumerate(runs):
        for i, (lo, hi) in enumerate(rs):
            if lo <= TOUCH:
                at.setdefault(a[e], []).append((e, i, 0))
            if hi >= length[e] - TOUCH:
                at.setdefault(b[e], []).append((e, i, 1))
    return at


def goes_on(ends, run_on):
    """Whether a tram passes from one of `ends` ([(edge, end)]) onto another (`run_on`; None: from any onto any)."""
    return len(ends) > 1 and (run_on is None or any(frozenset((p, q)) in run_on for k, p in enumerate(ends) for q in ends[k + 1:]))


def stubs(at, runs, length, run_on):
    """The stretches that are only what a paved leg's section left of the bed at a switch: {(edge, stretch)}, under SLIVER
    m long, at a node the lifted track runs through without them. The leg lies in the through track's bed (`spill`), as
    one paved up to the node does: taken as the bed's end, 1 m from the node, it brought the through track's bed up to
    the rails (#1545: at Motol, line 9 s 3056, and Vozovna Hloubětín, a leg's exact piece ends 1.2-1.4 m before the switch)."""
    out = set()
    for ends in at.values():
        short = {(e, i) for e, i, _ in ends if runs[e][i][1] - runs[e][i][0] < min(SLIVER, length[e] - 2 * TOUCH)}
        if short and goes_on([(e, end) for e, i, end in ends if (e, i) not in short], run_on):
            out |= short
    return out


def field(a, b, length, styles, off, passes=None, step=LIFT_STEP, ramp=RAMP):
    """The lift of every edge, every `step` m from its first node (the last sample at its end), in mm; None where an
    edge is lifted nowhere. a, b: each edge's nodes; length: its metres; styles: its sections; off: {style: metres};
    passes: the graph's, flat (edge, end, edge, end: where a tram runs from one edge onto another), or None: between
    any two edges at a node."""
    n = len(a)
    deg, by = {}, {}
    for e in range(n):
        for node in (a[e], b[e]):
            deg[node] = deg.get(node, 0) + 1
        by.setdefault(a[e], []).append((b[e], length[e]))
        by.setdefault(b[e], []).append((a[e], length[e]))
    run_on = None
    if passes is not None:
        run_on = {frozenset((tuple(passes[k:k + 2]), tuple(passes[k + 2:k + 4]))) for k in range(0, len(passes), 4)}
    out = [None] * n

    def put(e, k, mm):
        if out[e] is None:
            out[e] = [0] * (int(length[e] / step) + 2)
        out[e][k] = max(out[e][k], mm)

    for d in sorted({v for v in off.values() if v}):
        runs = [stretches(styles[e], length[e], off, d) for e in range(n)]
        at = reached(runs, a, b, length)
        for e, i in sorted(stubs(at, runs, length, run_on), reverse=True):
            del runs[e][i]
        # the stretches that reach each node, and the nodes the lifted track runs through
        at = reached(runs, a, b, length)
        through = {node for node, ends in at.items() if len(ends) >= 2 and (
            len(ends) == deg[node] or goes_on([(e, end) for e, _, end in ends], run_on))}
        # a stretch's end is a vertex: the node's where the lifted track runs through it, else its own; its distance to
        # the region's nearest end is 0 where the region ends there
        vert, ends_at = {}, {}
        for e in range(n):
            for i, (lo, hi) in enumerate(runs[e]):
                for end, node in ((0, a[e]), (1, b[e])):
                    reaches = (lo <= TOUCH) if end == 0 else (hi >= length[e] - TOUCH)
                    if reaches and node in through:
                        vert[(e, i, end)] = ("n", node)
                    else:
                        vert[(e, i, end)] = ("e", e, i, end)
                        if not reaches or deg[node] > 1:   # (its style ends on the edge, or the lifted track does not go on)
                            ends_at[("e", e, i, end)] = 0.0
        link = {}
        for e in range(n):
            for i, (lo, hi) in enumerate(runs[e]):
                u, v = vert[(e, i, 0)], vert[(e, i, 1)]
                link.setdefault(u, []).append((v, hi - lo))
                link.setdefault(v, []).append((u, hi - lo))
        dist = _nearest(ends_at, link)
        # the regions (the stretches joined through their vertices) and each one's half-length
        root = {}
        for e in range(n):
            for i in range(len(runs[e])):
                root[_find(root, vert[(e, i, 0)])] = _find(root, vert[(e, i, 1)])
        half = {}
        for e in range(n):
            for i, (lo, hi) in enumerate(runs[e]):
                d0, d1 = (dist.get(vert[(e, i, k)], INF) for k in (0, 1))
                far = (d0 + d1 + hi - lo) / 2 if max(d0, d1) < INF else min(d0, d1) + hi - lo
                r = _find(root, vert[(e, i, 0)])
                half[r] = max(half.get(r, 0.0), far)

        def share(v, more=0.0, dist=dist, half=half, root=root):
            """The offset's share at `more` m from the vertex v, on from the region's nearest end."""
            near, r = dist.get(v, INF) + more, min(ramp, half[_find(root, v)])
            return 1.0 if near == INF or r <= 0 else min(1.0, near / r)
        for e in range(n):
            for k in range(int(length[e] / step) + 2 if runs[e] else 0):
                t = min(k * step, length[e])
                for i, (lo, hi) in enumerate(runs[e]):
                    if lo <= t <= hi:
                        put(e, k, round(d * blend(min(share(vert[(e, i, 0)], t - lo), share(vert[(e, i, 1)], hi - t))) * 1000))
        # `spill`: a node the lifted track runs through beside a track that is not lifted: its lift tapers along
        # every track from it, over `ramp` m
        for node in sorted(through):
            if len(at[node]) == deg[node]:
                continue
            top = d * blend(share(("n", node)))
            if top <= 0:
                continue
            reach = _nearest({node: 0.0}, by, ramp)
            for e in range(n):
                da, db = reach.get(a[e], INF), reach.get(b[e], INF)
                if min(da, db) >= ramp:
                    continue
                for k in range(int(length[e] / step) + 2):
                    t = min(k * step, length[e])
                    away = min(da + t, db + length[e] - t)
                    if away < ramp:
                        put(e, k, round(top * blend(1 - away / ramp) * 1000))
    return [v if v and any(v) else None for v in out]


def around(a, b, length, edges, reach=2 * RAMP):
    """`edges` and every edge within `reach` m of one of them along the tracks: what a part of the graph's field reads."""
    by = {}
    for e in range(len(a)):
        for node in (a[e], b[e]):
            by.setdefault(node, []).append(e)
    seen = set(edges)
    best = {}
    todo = [(0.0, node) for e in seen for node in (a[e], b[e])]
    while todo:
        dv, node = todo.pop()
        if dv >= best.get(node, INF) or dv > reach:
            continue
        best[node] = dv
        for e in by[node]:
            seen.add(e)
            todo.append((dv + length[e], b[e] if a[e] == node else a[e]))
    return sorted(seen)
