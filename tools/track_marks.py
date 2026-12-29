# SPDX-License-Identifier: AGPL-3.0-or-later
"""A mark between two points on the track, as stretches of the city's graph (#715;
docs/decisions/2026-12-01-world-and-service.md, decisions 1-3): what a track style mark or a stretch of the
grassed-track list covers, without a line or a stop's name.

    python -P -E tools/test_track_marks.py

A mark's two ends are points in the city frame. Each names the tracks within REACH m of it: both tracks of a double
track by default (the maintainer, 2026-12-01: a mark holds on both tracks unless it names one), with `reach` ONE m the
one track the point lies on, by one way only: the shortest between the tracks nearest the ends (at a switch two tracks
lie within ONE m, and a way back round a loop is another track's). The mark covers the way between its ends on each of those tracks, the way trams run
there (`way`: over the graph's passes, never against a one-way track), by its `via` points where the way is not the
only one. A way longer than SLACK times the ends' distance apart and MARGIN m more is not the mark's: it left by a
junction and came round. With `turn` False neither is a way that comes back past its own start (a turn round by a
junction or a loop past an end: that track's part is the other direction's way): a maintainer's mark or answered
card, whose points are its ends (tools/track_styles.py; the Hlubočepy viaduct's north-east mark ran on over the
Hlubočepy junction 100 m past its end and back, 2026-12-22; no answered card turned). The grassed-track list keeps
the turns: its points stand for stops, past which six stretches take a terminus loop or junction (Podbaba, Sídliště
Řepy, Vinice and three more, 2.9 km), not read yet.

`stretch` gives the mark as {edge: [[from, to], ...]} in metres from each edge's first node; `on_route` a line's
route positions of it (tools/edge_lists.py `intervals` over the line's `route` pieces), so a line takes the part of
a mark its route shares, where a point 15 m off its path used to drop the mark whole.
"""
from collections import defaultdict
import math

import shapely
from shapely.ops import substring

import edge_lists
from graph_routes import shortest_way

REACH, ONE = 8.0, 1.5      # m from a mark's end: the tracks it names; with ONE the track the point lies on
SLACK, MARGIN = 1.5, 150.0  # a way between the ends: at most SLACK times their distance apart and MARGIN m
MERGE = 0.5                # m: stretches of an edge this near are one


def passes_of(T):
    """{(edge, end): {(edge, end)}} as tools/graph_routes.py reads the graph's passes, from a Tracks' `next`."""
    return {k: set(v) for k, v in T.next.items()}


def near(T, pt, reach=REACH):
    """[(edge, metres along it from its first node)] of the tracks within `reach` of the point."""
    p = shapely.Point(pt[:2])
    return [(e, float(T.lines[e].project(p))) for e in T.near([pt], reach)]


def way(T, passes, a, b, bound):
    """The shortest way a tram runs from (edge, offset) a to b: [[edge, dir, from, to], ...] or None within `bound`."""
    (e, t), (f, u) = a, b
    best = None
    for d in ((T.run[e],) if T.run[e] else (1, -1)):
        if e == f and (u - t) * d >= 0:
            w = (abs(u - t), [[e, d, t, u]])
        else:
            w = min((x for fd in ((T.run[f],) if T.run[f] else (1, -1))
                     for x in [shortest_way(T.length, passes, T.run, e, d, t, f, fd, u, bound)] if x), default=None,
                    key=lambda x: x[0])
        if w and w[0] <= bound and (best is None or w[0] < best[0]):
            best = w
    return best and best[1]


def turns(T, legs, p, reach):
    """Whether a way comes back within `reach` of its start point p after leaving it by twice that: a turn round
    (a way into a branch at the start's switch stays near it and is none)."""
    left = False
    for e, _, t0, t1 in legs:
        n = max(1, int(abs(t1 - t0) / 2))
        for k in range(n + 1):
            q = T.lines[e].interpolate(t0 + (t1 - t0) * k / n)
            d = math.dist((q.x, q.y), p[:2])
            if d > 2 * reach:
                left = True
            elif left and d <= reach:
                return True
    return False


def _ways(T, passes, a, b, via, reach, turn=True):
    """[(its length and 20 m for each metre its points lie beside it, from b to a?, [[edge, dir, from, to], ...])]: the
    way trams run from each track within `reach` of a point, through the `via` points in order, to the other; with
    `turn` False none that `turns` round past its start."""
    chain, out = [a, *via, b], []
    bound = SLACK * sum(math.dist(p[:2], q[:2]) for p, q in zip(chain, chain[1:])) + MARGIN
    off = lambda c, p: T.lines[c[0]].distance(shapely.Point(p[:2]))  # noqa: E731
    for pts in (chain, chain[::-1]):
        ends = [near(T, p, reach) for p in pts]
        if not all(ends):
            continue
        for start in ends[0]:
            # the way from this track through the nearest of each next point's tracks, leg by leg
            legs, at, total, aside = [], start, 0.0, off(start, pts[0])
            for p, cands in zip(pts[1:], ends[1:]):
                best = None
                for c in cands:
                    w = way(T, passes, at, c, bound - total)
                    if w is not None:
                        n = sum(abs(x[3] - x[2]) for x in w)
                        score = n + (20 * off(c, p) if reach <= ONE else 0.0)
                        if best is None or score < best[0]:
                            best = (score, n, w, c)
                if best is None:
                    legs = None
                    break
                total += best[1]
                aside += off(best[3], p)
                legs.extend(best[2])
                at = best[3]
            if legs and (turn or not turns(T, legs, pts[0], reach)):
                out.append((total + 20 * aside, pts is not chain, legs))
    return out


def stretch(T, passes, a, b, via=(), reach=REACH, turn=True):
    """{edge: [[from, to], ...]}: the mark between points a and b on every track within `reach` of them, each the way
    trams run on it (from a to b on one track of a double track, from b to a on the other), through the `via` points
    in order; with `reach` ONE m the best one of them. `turn` False: no way that turns round past its start onto
    another of its tracks, left out before the best one is taken."""
    out, ways = defaultdict(list), _ways(T, passes, a, b, via, reach, turn)
    for _, _, legs in [min(ways, key=lambda w: w[0])] if ways and reach <= ONE else ways:
        for e, _, t0, t1 in legs:
            if abs(t1 - t0) > 0:
                out[e].append([min(t0, t1), max(t0, t1)])
    return {e: _merged(v) for e, v in out.items()}


def along(T, legs):
    """[(x, y), ...] of a way ([[edge, dir, from, to], ...])."""
    pts = [p[:2] for e, _, t0, t1 in legs if t0 != t1 for p in substring(T.lines[e], t0, t1).coords]
    return [p for p, q in zip(pts, [None, *pts]) if q is None or math.dist(p, q) > 0.01]


def one_track(T, passes, pts):
    """The line of the one track points on it name, in their order ([(x, y), ...]); [] where no way joins two of them."""
    out = []
    for a, b in zip(pts, pts[1:]):
        ways = _ways(T, passes, a, b, (), ONE)
        if not ways:
            return []
        _, back, legs = min(ways, key=lambda w: w[0])
        got = along(T, legs)
        out += [p for p in (got[::-1] if back else got) if not out or math.dist(p, out[-1]) > 0.01]
    return out


def _merged(spans):
    out = []
    for lo, hi in sorted(spans):
        if out and lo - out[-1][1] <= MERGE:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return [[round(lo, 2), round(hi, 2)] for lo, hi in out]


def on_route(pieces, by_edge, min_len=1.0):
    """[[s0, s1], ...]: a line's route positions of a mark (`pieces`: lineN.json `route` path; `by_edge`: stretch())."""
    return edge_lists.intervals(pieces, defaultdict(list, by_edge), min_len)
