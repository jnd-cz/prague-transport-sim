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
it has one value at every node, so the bed steps nowhere. A region ends where its style does on an edge, and at a node
where a track meeting there is not lifted (a paved leg leaving grassed track at a switch, a paved track crossing
it: the bed comes up to the rails at the node for every track there, as a line's rule brings it up before a section's
end; were the through track's bed kept, it would step by the whole offset along the leg: 24 passes). Not at a track's
dead end.

A line's own lift differs from it where the line's rule dips between two sections of one style that touch (a
review's answer beside the lidar's run: the bed came up to the rails and went down again over 30 m with nothing
there on the ground), and at the switches above, where a line running the through track knew nothing of the leg.
"""
import heapq

from track_styles import LIFT_STEP, RAMP

TOUCH = 0.15   # m: a section's end this near an edge's end reaches its node (the sections are written to 0.1 m)
JOIN = 0.05    # m: two sections of one offset this near on an edge are one stretch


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


def field(a, b, length, styles, off, step=LIFT_STEP, ramp=RAMP):
    """The lift of every edge, every `step` m from its first node, in mm (None where an edge is lifted nowhere).
    a, b: each edge's nodes; length: its metres; styles: its sections; off: {style: metres}."""
    n = len(a)
    deg = {}
    for e in range(n):
        for node in (a[e], b[e]):
            deg[node] = deg.get(node, 0) + 1
    out = [None] * n
    for d in sorted({v for v in off.values() if v}):
        runs = [stretches(styles[e], length[e], off, d) for e in range(n)]
        # which stretches reach each node
        at = {}
        for e in range(n):
            for i, (lo, hi) in enumerate(runs[e]):
                if lo <= TOUCH:
                    at.setdefault(a[e], []).append((e, i, 0))
                if hi >= length[e] - TOUCH:
                    at.setdefault(b[e], []).append((e, i, 1))
        # a stretch's end is a vertex: the node's where every track meeting there is lifted, else its own; its distance
        # to the region's nearest end is 0 where the region ends there
        vert, dist = {}, {}
        for e in range(n):
            for i, (lo, hi) in enumerate(runs[e]):
                for end, node in ((0, a[e]), (1, b[e])):
                    reaches = (lo <= TOUCH) if end == 0 else (hi >= length[e] - TOUCH)
                    if reaches and deg[node] > 1 and len(at[node]) == deg[node]:
                        vert[(e, i, end)] = ("n", node)
                    else:
                        vert[(e, i, end)] = ("e", e, i, end)
                        if not reaches or deg[node] > 1:   # (its style ends on the edge, or a track at the node is not lifted)
                            dist[("e", e, i, end)] = 0.0
        link = {}
        for e in range(n):
            for i, (lo, hi) in enumerate(runs[e]):
                u, v = vert[(e, i, 0)], vert[(e, i, 1)]
                link.setdefault(u, []).append((v, hi - lo))
                link.setdefault(v, []).append((u, hi - lo))
        heap = [(0.0, k, v) for k, v in enumerate(dist)]
        heapq.heapify(heap)
        count = len(heap)
        while heap:
            dv, _, v = heapq.heappop(heap)
            if dv > dist.get(v, float("inf")):
                continue
            for u, w in link.get(v, ()):
                if dv + w < dist.get(u, float("inf")):
                    dist[u] = dv + w
                    count += 1
                    heapq.heappush(heap, (dv + w, count, u))
        # the regions (the stretches joined through their vertices) and each one's half-length
        root = {}
        for e in range(n):
            for i in range(len(runs[e])):
                root[_find(root, vert[(e, i, 0)])] = _find(root, vert[(e, i, 1)])
        half = {}
        for e in range(n):
            for i, (lo, hi) in enumerate(runs[e]):
                d0, d1 = (dist.get(vert[(e, i, k)], float("inf")) for k in (0, 1))
                far = (d0 + d1 + hi - lo) / 2 if max(d0, d1) < float("inf") else min(d0, d1) + hi - lo
                r = _find(root, vert[(e, i, 0)])
                half[r] = max(half.get(r, 0.0), far)
        for e in range(n):
            if not runs[e]:
                continue
            v = out[e] or [0] * (int(length[e] / step) + 2)
            for k in range(len(v)):
                t = min(k * step, length[e])
                for i, (lo, hi) in enumerate(runs[e]):
                    if not lo <= t <= hi:
                        continue
                    near = min(dist.get(vert[(e, i, 0)], float("inf")) + t - lo, dist.get(vert[(e, i, 1)], float("inf")) + hi - t)
                    r = min(ramp, half[_find(root, vert[(e, i, 0)])])
                    x = 1.0 if near == float("inf") or r <= 0 else min(1.0, near / r)
                    v[k] = max(v[k], round(d * x * x * (3 - 2 * x) * 1000))
            out[e] = v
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
        if dv >= best.get(node, float("inf")) or dv > reach:
            continue
        best[node] = dv
        for e in by[node]:
            seen.add(e)
            todo.append((dv + length[e], b[e] if a[e] == node else a[e]))
    return sorted(seen)
