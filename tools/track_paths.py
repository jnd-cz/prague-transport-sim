# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track round an edge of the city's graph as a path in the direction trams run (#715;
docs/decisions/2026-12-01-world-and-service.md, decision 7): what a platform lies beside and a stop point stands
along, without a route of a timetable.

    python -P -E tools/test_track_paths.py

An edge of the graph is often shorter than what stands beside it (a platform of 70 m beside the 20 m between two
switches; a stop point up to 45 m past its platform's end), so a thing on the track is measured along the edge
continued both ways: from each end by the pass that goes on the straightest (data/city.graph.json `passes`), REACH m
of track either way. The path runs the way trams run on the edge (data/city.speeds.json `dir`, OSM's one-way tracks);
where the edge has none, the way they run on the nearest edge of the path that has one; where none has, as the
edge is drawn, and the path says so (`known` False: track run both ways, or not tagged).
"""
from collections import defaultdict
import math

import shapely

import track_graph

REACH = 150.0  # m of track continued either way of an edge


class Tracks:
    """The graph's edges with the way trams run on them, and each edge's path (tools/placement.py Route)."""

    def __init__(self, g, run):
        n = len(g["edges"]["a"])
        self.pts = [track_graph.edge_points(g, i) for i in range(n)]
        self.lines = [shapely.LineString(p) for p in self.pts]
        self.length = [ln.length for ln in self.lines]
        self.run = list(run)
        self.tree = shapely.STRtree(self.lines)
        self.next = defaultdict(list)   # (edge, end) -> [(edge, end)]: leaving by that end, entering the other by its
        p = g["passes"]
        for k in range(0, len(p), 4):
            a, b = (p[k], p[k + 1]), (p[k + 2], p[k + 3])
            self.next[a].append(b)
            self.next[b].append(a)
        self._paths = {}

    def _out(self, e, end):
        """The unit heading leaving edge e by its end (0: its a, 1: its b)."""
        q = self.pts[e]
        (x0, y0), (x1, y1) = (q[-2], q[-1]) if end else (q[1], q[0])
        d = math.hypot(x1 - x0, y1 - y0) or 1e-9
        return (x1 - x0) / d, (y1 - y0) / d

    def _on(self, e, end, reach):
        """[(edge, dir)] going on from edge e's end by the straightest pass each time, for `reach` m of track; dir 1:
        the next edge from its a to its b."""
        out, seen, left = [], {e}, reach
        while left > 0:
            hx, hy = self._out(e, end)
            best = None
            for e2, k2 in self.next.get((e, end), ()):
                if e2 in seen:
                    continue
                ix, iy = self._out(e2, k2)        # leaving e2 by k2 is the reverse of entering it there
                turn = -(hx * ix + hy * iy)       # 1: straight on
                if best is None or turn > best[0]:
                    best = (turn, e2, k2)
            if best is None:
                break
            _, e, k2 = best
            end = 1 - k2
            seen.add(e)
            out.append((e, 1 if k2 == 0 else -1))
            left -= self.length[e]
        return out

    def chain(self, e):
        """([(edge, dir)] of the path through edge e in the way trams run, whether that way is known)."""
        fwd, back = self._on(e, 1, REACH), self._on(e, 0, REACH)
        seq = [(x, -d) for x, d in reversed(back)] + [(e, 1)] + fwd
        mid = len(back)
        # the way trams run: the edge's own, else that of the nearest edge of the path that has one
        for k in sorted(range(len(seq)), key=lambda k: abs(k - mid)):
            x, d = seq[k]
            if self.run[x]:
                if self.run[x] != d:
                    seq = [(x, -d) for x, d in reversed(seq)]
                return seq, True
        return seq, False

    def path(self, e):
        """(Route, known) for edge e: the points of its chain in the way trams run."""
        if e not in self._paths:
            from placement import Route
            seq, known = self.chain(e)
            pts = []
            for x, d in seq:
                for q in (self.pts[x] if d > 0 else self.pts[x][::-1]):
                    if not pts or pts[-1] != q:
                        pts.append(q)
            self._paths[e] = (Route(pts), known)
        return self._paths[e]

    def near(self, pts, reach):
        """The edges within `reach` m of any of the points, by number."""
        hit = self.tree.query(shapely.points([q[:2] for q in pts]), predicate="dwithin", distance=reach)[1]
        return sorted(set(int(k) for k in hit))
