# SPDX-License-Identifier: AGPL-3.0-or-later
"""A line's lists at `s` read from the city graph's edges (#715 step 2, the city data model's §7): the route's pieces
over the graph with their `s` along the line's drawn path (data/lineN.json `route`, written by tools/build_line.py:
[[graph edge, dir, from, to, s0, s1], ...], metres along the graph's edge from its first node and along the path), and
the graph's attributes read along them:

- `speeds`: the posted speeds (data/city.speeds.json `runs`) every `step` m, as the line's `speed.osm`;
- `curvature`: K / radius at every metre (data/city.curvature.json), as the line's `curvature.path`;
- `intervals`: an edge's stretches (city.structures.json `bridges`, `tunnels`) as the line's [[s0, s1], ...].

Within a piece `s` and the edge's metres run in proportion: the line's drawn path is the fitted curve of the same
edges, a hair longer or shorter than the graph's drawing. tools/bench/edge_lists.py compares each with the line's own.
"""
import bisect


class Along:
    """A route's pieces in order of `s`, to find where an `s` lies on the graph."""

    def __init__(self, pieces):
        self.pieces = [p for p in pieces if p[5] > p[4]]
        self.starts = [p[4] for p in self.pieces]

    def at(self, s):
        """(graph edge, metres along it from its first node, dir) at route position s, or None off the pieces."""
        if not self.pieces:
            return None
        k = max(0, bisect.bisect_right(self.starts, s) - 1)
        e, d, t0, t1, s0, s1 = self.pieces[k]
        if s < s0 - 1e-6 or s > s1 + 1e-6:
            return None
        u = (s - s0) / (s1 - s0)
        return e, t0 + (t1 - t0) * u, d


def run_value(runs, t):
    """The value of the run [from, to, value] holding t (the last whose `from` is at or before t)."""
    v = 0
    for f, to, x in runs:
        if f <= t + 1e-9:
            v = x
        else:
            break
    return v


def speeds(pieces, runs_by_edge, n, step=5.0):
    """km/h at s = k * step for k in range(n) (0: untagged or off the graph), from each edge's runs."""
    a = Along(pieces)
    out = []
    for k in range(n):
        hit = a.at(k * step)
        if hit is None and k:   # (the path's last sample, a hair past the last piece's end)
            hit = a.at(min(k * step, a.pieces[-1][5]) if a.pieces else 0.0)
        out.append(run_value(runs_by_edge[hit[0]], hit[1]) if hit else 0)
    return out


def curvature(pieces, curv_by_edge, n):
    """K / radius at every metre s in range(n), from each edge's values every metre from its first node (unsigned: a
    route the other way along an edge reads the same)."""
    a = Along(pieces)
    out = []
    for s in range(n):
        hit = a.at(float(s))
        if hit is None and a.pieces:
            hit = a.at(min(float(s), a.pieces[-1][5]))
        if hit is None:
            out.append(0)
            continue
        vals = curv_by_edge[hit[0]]
        if not vals:
            out.append(0)
            continue
        # (between the edge's metres, interpolated: at a curve's entry the radius changes up to a tenth a metre, and the
        # nearest metre's value was 2-7 % off the line's there)
        t = min(max(hit[1], 0.0), len(vals) - 1.0)
        i = min(int(t), len(vals) - 2) if len(vals) > 1 else 0
        w = t - i if len(vals) > 1 else 0.0
        out.append(round(vals[i] * (1 - w) + vals[min(i + 1, len(vals) - 1)] * w))
    return out


JOIN = 2.5  # m: two stretches this near are one (the graph reads its structures every metre, and where two OSM ways of
           # one tunnel meet at a node a sample or two reads neither: line 17's tunnel at s 9,646 came in two, 2 m apart)


def intervals(pieces, by_edge, min_len=0.0):
    """[[s0, s1], ...] where the route runs an edge's stretch [[from, to], ...] (metres from its first node), joined
    where they meet (within JOIN m), those longer than min_len."""
    spans = []
    for e, d, t0, t1, s0, s1 in pieces:
        lo, hi = min(t0, t1), max(t0, t1)
        for f, to in ((x[0], x[1]) for x in by_edge[e]):
            a, b = max(f, lo), min(to, hi)
            if b <= a:
                continue
            # (the stretch's ends as route positions, in the piece's direction)
            ua, ub = (a - t0) / ((t1 - t0) or 1e-9), (b - t0) / ((t1 - t0) or 1e-9)
            spans.append(sorted((s0 + (s1 - s0) * ua, s0 + (s1 - s0) * ub)))
    out = []
    for sa, sb in sorted(spans):   # (a piece against its edge gives its stretches in falling s: joined in order)
        if out and sa - out[-1][1] <= JOIN:
            out[-1][1] = max(out[-1][1], sb)
        else:
            out.append([sa, sb])
    return [[round(a, 1), round(b, 1)] for a, b in out if b - a > min_len]
