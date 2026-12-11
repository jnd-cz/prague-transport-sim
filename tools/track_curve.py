# SPDX-License-Identifier: AGPL-3.0-or-later
"""The drawn track in plan as smooth curves through the surveyed points, continuous in direction at every node (#204).

    python -P -E tools/track_curve.py --line 17     # fit the DI edges line 17's routes run on, print what moved and what was left

The track graph's edges (tools/di_network.py `Drawn`) are polylines through DI's points, or the orthophoto's
(data/truth.json photoTracks), or OSM's where DI has no track (fill). They are joined into through tracks: at every node the
straightest pair of edges continues (a switch's diverging edge, a track's end and a crossing track end or pass
there). Each through track, longest first, is fitted with a curve that bends as little as it can (a penalised
spline in plan, bending energy on 1 m samples) while it stays within TOL of every surveyed point (FILL_TOL of fill):
the points' weights grow only where the curve misses (Lawson's reweighting). A node a longer track already fixed
keeps its position (a track through a node is fitted before one ending there), and its direction where this track
continues that one (a diverging track leaves tangent to
the through track: data/truth.json trackGeometry `switch-start`, most switches are tangential). Where the curve
bends too tight, read at two scales (`tight_at`: 18 m over 5 m as tools/lint.js reads it, data/truth.json
`min-radius-network`; KINK_RADIUS over 2 m for a bend squeezed into a metre), the tolerance of the points around it
grows by GROW up to the mean coordinate error of their records' accuracy class (data/truth.json `sourceAccuracy`: 0.14 m
for DI's class 3). Where it still bends too tight the curve stiffens there and its points may move past their
class, at most to HOLD_LIMIT, and each such place is listed with how far its points moved (the cost). A point the
curve still misses by more than TOL + REPORT is listed, and so is a curve left tight.

A Gaussian (the client's old smoothing, src/route.js) cuts inside a curve: 0.2 m on an 18 m curve with the 6 m
window (#20); a curve held to the points does not.
"""
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def geometry_fact(fact_id, truth=None):
    """A value of data/truth.json trackGeometry, read where it is used instead of copied (#224)."""
    import json
    truth = truth or json.loads((Path(__file__).resolve().parent.parent / 'data' / 'truth.json').read_text(encoding='utf-8'))
    return next(f['value'] for f in truth['trackGeometry']['facts'] if f['id'] == fact_id)


TOL = 0.02        # m: the curve within this of every surveyed point (DI, the archive)
FILL_TOL = 0.3     # m: of OSM's nodes where neither has the track
PHOTO_TOL = 0.05   # m: of track centres measured on the orthophoto (Podolská vodárna: 1.6-2.7 cm rms about a smooth
                   # curve; held within TOL the curve followed that scatter, 10 m over 2 m)
SURVEYED = ('di', 'dtmp', 'ortho')   # sources whose points the curve keeps within TOL (ortho: data/truth.json photoTracks)
UNCLASSED = '3'    # the accuracy class of surveyed records that state none (the archive): the DTM's own minimum
                   # (data/truth.json `sourceAccuracy`, the decree's § 3 odst. 7)
FILL_LIMIT = 0.5   # m: a fill point's tolerance grows at most to this (OSM against DI: p90 0.45 m at line 17's nodes)
SIGMAS = 1.0       # a point moves at most this many mean errors of its class (the decree states the mean error, no
                   # limit; 2 on line 17: 6 bends over 10° inside tracks instead of 11, 32 joins over 1° instead of 39)
GROW = 1.5         # the factor the tolerance grows by per round
MIN_RADIUS = float(geometry_fact('min-radius-network'))  # m, 18: the radius a curve is held to over BEND_LONG (`min-radius-network`:
                   # maintainer: no track curves under 18 m; `min-radius-passenger` says 20, but at
                   # 20 the fit moved DI's points up to 14 cm in curves DI draws at 18-20 m, all over the city)
KINK_RADIUS = 15.0 # m: the radius over BEND: a shorter window sees a bend squeezed into a metre, a longer one averages it
                   # out; a sagitta of 3.3 cm, so that most of the scatter within TOL stays below it
NETWORK_RADIUS = MIN_RADIUS  # m: under this the curve stiffens and its points may move past their class (HOLD_LIMIT)
HOLD_LIMIT = 0.5   # m: past its class's error a point moves at most this far to hold NETWORK_RADIUS
STIFFEN, STIFF_MAX = 1.5, 1.5 ** 12  # the bending weight's factor per round where the curve bends under it, and its
                                     # most (x4 at once took a 15° corner to 49 m, its points 0.49 m off; x1.5: 18.2 m, 9 cm)
SLACK = 0.995      # a curve held at MIN_RADIUS reads a few millimetres under it
BEND = 1.0         # m either side of a sample for the short radius (a 5 m window reads a 10° bend squeezed into a
                   # metre as 29 m)
BEND_LONG = 2.5    # m either side for the long radius (as tools/lint.js trackRadius; over 2 m a scatter of 2 cm alone
                   # reads as 25 m)
NEAR = 10.0        # m around a place bending too tight whose points' tolerance grows
CORNER = 0.5       # degrees: the sample a heading holds may turn this much more than the next CORNER_REACH of the curve
                   # (at 1° a branch leaving at 42 m off a through track at 120 m kept a 1.53° vertex, line 22 by
                   # 4400.9, -2364.8; at 0.5° the five lines' isolated corners fall a further third, every point in its class)
                   # bends at its rate; beyond it the turn is a corner and the points near it ease off within their class
                   # (line 9 s 15958, a trailing switch past Flora: 4.5° in its first metre, then 0.3°). A limit on the
                   # radius there instead (27 m, #477) forbade a switch curving at 18-20 m from its blade, as at Národní
                   # divadlo, and squeezed the turn into a 13 m bend further on
CORNER_REACH = 2.0 # m
BEHIND = BEND_LONG + 1.0  # m of the track fitted before that the windows near a held end read on into
REPORT = 0.01      # m: a surveyed point the final curve misses by more than TOL + this is listed
STEP = 1.0         # m between the curve's samples
LAMBDA = 300.0     # bending weight: a smoothing length of (LAMBDA / point density)^(1/4), 5 m at a point per 2 m
FILL_WEIGHT = 0.1  # a fill point's starting weight against a surveyed one's 1
FIX = 1e6          # the weight that holds a fixed position or direction
GHOST_MIN = 0.3    # m: of the track behind a held end, the points this far apart and from the end are the curve's samples
PAIR = 45.0        # degrees: two edges at a junction continue each other within this; at a two-edge node, PAIR_TWO
PAIR_TWO = 60.0
START = 6.0        # degrees: a track ending at a node leaves tangent to the track through it it starts within this of
                   # (113 ends on line 17: 96 within 4°, 9 at 8-40°); beyond, at its own angle (`switch-start`: some
                   # designs start abruptly), listed by tools/lint.js trackJoins
LOOK = 3.0         # m along an edge for its direction at a node
PAIR_LOOK = 10.0   # m along an edge, on through the next nodes straightest first, for which edges continue each other:
                   # over LOOK a tangential switch's branch is still 9 cm off (Strossmayerovo náměstí, its eastern
                   # track: the turn read 0.1° straighter than the straight, which DI bends 0.9° there, and the
                   # straight was fitted as the branch, swinging ±8 cm); over 10 m the turn is 1.04 m off
CROSS = 10.0       # degrees: two tracks passing one node at more than this cross there (else they touch)
MERGE = 0.5        # m: nodes joined by a shorter edge are one
CLEAR = 0.5        # m from an end node held by a track fitted before: no data points
GAP_MAX = 1.0      # m: a gap between a track's records at a node up to this lets its points near the node move by it
GAP_REACH = 5.0    # m around such a node
OFF = 0.2          # m: a node off a track through it by more than this, where three edges meet, keeps its place and
                   # the track passes at its own point (Národní divadlo 0.34 m); a switch this near its track joins it
                   # exactly (Čechův most 2 cm: the route broke there). DI's branches start up to 0.18 m apart at a
                   # fork: at 0.1 m Strossmayerovo náměstí's crossover branches began 0.15-0.17 m beside their
                   # through tracks, which broke 1.2-1.3° there
SLIDE_MAX = 6.0    # m: a switch's node moves at most this far back along its through track (`Network` slide: at 18 m a
                   # branch leaving 18° off, the most DI draws, is tangent 2.9 m before the corner), and at most half
                   # the way to the through track's next node
SLIDE_STEP = 0.5   # m between the places tried
SLIDE_NEAR = 15.0  # m of the branch from its start that must hold MIN_RADIUS with its points in their class
SLIDE_ON = 8.0     # m of DI's points from their first, whose circle is DI's own curve of the branch (the report's)
DI_CURVE = 100.0   # m: a circle of this radius and more is a straight (its sagitta over SLIDE_ON is 8 cm, DI's scatter 2)
PREFER_RADIUS = 20.0  # m: the radius a switch's branch is given where it holds within SLIDE_PREFER m more (`slide`)
SLIDE_PREFER = 2.0
NODE_OFF = 0.05    # m: a node this far beside the line its through track's own points draw is no point of that track
NODE_SPAN = 12.0   # m: read on the track's two points either side of the node, no further apart than this
OWN_NEAR = 0.10    # m: a track passing this near a node held beside its curve ends its edges on the curve (`end`)
KINK = 0.5         # degrees: the most a tram's way turns at a switch's node beyond its curve's own turn, for the
                   # place to hold (the first place that holds lies at this bound: under 1 degree is the aim)
THIN = 0.003       # m: the written points leave out samples a chord passes within this of
THIN_MAX = 10.0    # m: at most this far apart
KEEP = 2.5         # m from an edge's ends where every sample is kept
ROUNDS = 40        # reweighting rounds per fit
WIDEN = 24         # rounds of widening the tolerance where the curve bends too tight (5 reach DI's class from TOL),
                   # then of stiffening it under NETWORK_RADIUS


def _solve(d0, d1, d2, rhs):
    """A symmetric positive definite pentadiagonal system (diagonal d0, first and second sub-diagonals d1, d2) for
    several right-hand sides, by LDL^T."""
    n = len(d0)
    D, l1, l2 = [0.0] * n, [0.0] * n, [0.0] * n
    for i in range(n):
        di = d0[i]
        if i >= 2:
            l2[i] = d2[i - 2] / D[i - 2]
            di -= l2[i] * l2[i] * D[i - 2]
        if i >= 1:
            l1[i] = (d1[i - 1] - (l2[i] * l1[i - 1] * D[i - 2] if i >= 2 else 0.0)) / D[i - 1]
            di -= l1[i] * l1[i] * D[i - 1]
        D[i] = di
    out = []
    for b in rhs:
        z = list(b)
        for i in range(1, n):
            z[i] -= l1[i] * z[i - 1] + (l2[i] * z[i - 2] if i >= 2 else 0.0)
        for i in range(n):
            z[i] /= D[i]
        for i in range(n - 2, -1, -1):
            z[i] -= l1[i + 1] * z[i + 1] + (l2[i + 2] * z[i + 2] if i + 2 < n else 0.0)
        out.append(z)
    return out


def nearest(px, py, lo, hi, q):
    """The point of the sampled curve (px, py) between samples lo and hi nearest q: (distance, segment, t)."""
    best = (math.inf, max(0, min(lo, len(px) - 2)), 0.0)
    for s in range(max(0, lo), min(len(px) - 1, hi)):
        dx, dy = px[s + 1] - px[s], py[s + 1] - py[s]
        t = max(0.0, min(1.0, ((q[0] - px[s]) * dx + (q[1] - py[s]) * dy) / (dx * dx + dy * dy or 1e-12)))
        d = math.hypot(px[s] + t * dx - q[0], py[s] + t * dy - q[1])
        if d < best[0]:
            best = (d, s, t)
    return best


def misses(px, py, xs, ys, ss, reach=3):
    """nearest(px, py, s - reach, s + reach, (xs[s], ys[s]))[0] for every s of ss, at once: numpy finds each point's
    nearest segment by the squared distance, then math.hypot measures it and any segment that close behind it, in
    nearest's order, so the first strictly nearest wins as there (np.hypot differs from math.hypot in the last bit; one
    call per point was 18 of build_line's 111 s under cProfile, #517)."""
    import numpy as np
    if not len(ss):
        return []
    X, Y = np.asarray(px, float), np.asarray(py, float)
    S = np.asarray(ss)
    seg = S[:, None] + np.arange(-reach, reach)[None, :]
    ok = (seg >= 0) & (seg < len(px) - 1)
    g = np.where(ok, seg, 0)
    qx, qy = np.asarray(xs, float)[S][:, None], np.asarray(ys, float)[S][:, None]
    dx, dy = X[g + 1] - X[g], Y[g + 1] - Y[g]
    den = dx * dx + dy * dy
    t = np.maximum(0.0, np.minimum(1.0, ((qx - X[g]) * dx + (qy - Y[g]) * dy) / np.where(den == 0.0, 1e-12, den)))
    ex, ey = X[g] + t * dx - qx, Y[g] + t * dy - qy
    sq = np.where(ok, ex * ex + ey * ey, np.inf)
    near = ok & (sq <= sq.min(axis=1, keepdims=True) * (1 + 1e-9) + 1e-300)
    out = []
    for row, exr, eyr in zip(near.tolist(), ex.tolist(), ey.tolist()):
        best = math.inf
        for k, on in enumerate(row):
            if on:
                d = math.hypot(exr[k], eyr[k])
                if d < best:
                    best = d
        out.append(best)
    return out


def radii(px, py, half=2.5):
    """The radius at every sample over a 5 m window: the circle through the curve's points `half` either side (as
    tools/lint.js trackRadius measures the drawn track)."""
    n = len(px)
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + math.hypot(px[i] - px[i - 1], py[i] - py[i - 1]))
    out, j0, j1 = [math.inf] * n, 0, 0
    for i in range(n):
        while j0 + 1 <= i and cum[i] - cum[j0 + 1] >= half:
            j0 += 1
        j1 = max(j1, i)
        while j1 < n - 1 and cum[j1] - cum[i] < half:
            j1 += 1
        # (near an end, what the track has on that side, from 0.2 m: a branch starts with its tightest bend)
        if cum[i] - cum[j0] < min(half * 0.99, max(0.2, cum[i])) or cum[j1] - cum[i] < min(half * 0.99, max(0.2, cum[-1] - cum[i])):
            continue
        if cum[i] - cum[j0] < 0.2 or cum[j1] - cum[i] < 0.2:
            continue
        ax, ay, bx, by, cx, cy = px[j0], py[j0], px[i], py[i], px[j1], py[j1]
        area2 = abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax))
        if area2 > 1e-12:
            out[i] = math.hypot(bx - ax, by - ay) * math.hypot(cx - bx, cy - by) * math.hypot(ax - cx, ay - cy) / (2 * area2)
    return out


def tight_at(px, py):
    """The equivalent radius per sample for the limits: the long window's, or the short window's scaled so that
    KINK_RADIUS over BEND reads as NETWORK_RADIUS over BEND_LONG."""
    short, long_ = radii(px, py, BEND), radii(px, py, BEND_LONG)
    f = NETWORK_RADIUS / KINK_RADIUS
    return [min(l, s * f) for s, l in zip(short, long_)]


def corner_excess(px, py, s, inward, onset=False):
    """Degrees by which sample s turns more than the curve after it, inward (+1 or -1) from s, over CORNER_REACH turns at
    that rate per metre: a corner where a held heading meets the points. `onset`: s is the end of the track behind
    (`fit`'s ghost samples), where a curve begins: turning less there than the rate after it is no corner."""
    def turn(i):
        a, b, c = (px[i - 1], py[i - 1]), (px[i], py[i]), (px[i + 1], py[i + 1])
        d = math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0])
        return (d + math.pi) % (2 * math.pi) - math.pi
    if not 0 < s < len(px) - 1:
        return 0.0
    here = turn(s)
    rate, run, i = 0.0, 0.0, s + inward
    while 0 < i < len(px) - 1 and run < CORNER_REACH:
        rate += turn(i)
        run += math.dist((px[i], py[i]), (px[i - inward], py[i - inward]))
        i += inward
    if run <= 0:
        return 0.0
    seg = (math.dist((px[s - 1], py[s - 1]), (px[s], py[s])) + math.dist((px[s], py[s]), (px[s + 1], py[s + 1]))) / 2
    expect = rate / run * seg
    if onset and here * expect >= 0 and abs(here) <= abs(expect):
        return 0.0
    return math.degrees(abs(here - expect)) if here * expect >= 0 or abs(here) > abs(expect) else 0.0

def tight_with(px, py, behind):
    """tight_at with the track beyond each end: behind {0 or n-1: points going outward from that end, nearest first} (the
    track fitted before that this one leaves or continues). Without it the windows near an end reach only the end on one
    side: easing a branch off its switch at Národní divadlo bent it 14.5 m over 5 m 2 m from the node, unseen."""
    n = len(px)
    head = list(reversed(behind.get(0, ())))
    tail = list(behind.get(n - 1, ()))
    if not head and not tail:
        return tight_at(px, py)
    r = tight_at([q[0] for q in head] + list(px) + [q[0] for q in tail], [q[1] for q in head] + list(py) + [q[1] for q in tail])
    return r[len(head):len(head) + n]


def class_errors(truth=None):
    """{accuracy class: mean coordinate error in metres} (data/truth.json `sourceAccuracy`, the decree's table)."""
    import json
    path = truth or Path(__file__).resolve().parent.parent / 'data' / 'truth.json'
    return {k: v['mxy'] * SIGMAS for k, v in json.loads(Path(path).read_text(encoding='utf-8'))['sourceAccuracy']['classes'].items()}


def fit(pts, tol, fixed=None, heading=None, step=STEP, limit=None, behind=None):
    """A smooth curve through polyline `pts` within `tol` of each of its points (None: not data). `fixed`
    {point index: (x, y)} holds positions; `heading` {point index: (ux, uy)} holds the direction the curve leaves
    that (fixed, end) point in, into the polyline; `limit` per point: how far its tolerance may grow where the curve
    would bend tighter than MIN_RADIUS (default: as far as it starts); where it still bends tighter than
    NETWORK_RADIUS the curve stiffens there and its points may move up to HOLD_LIMIT. Returns (samples, each point's sample index, the final tolerance per point,
    the radius per sample over 2 m). `behind` {point index of an end: the points of the track beyond it, going out}: the
    radius windows near that end read on into it. A point's miss is its distance to the curve (the
    samples slide along it)."""
    fixed, heading, behind = fixed or {}, heading or {}, behind or {}
    xs, ys, at = [], [], []
    for i, p in enumerate(pts):
        if i:
            a = pts[i - 1]
            m = max(1, math.ceil(math.dist(a, p) / step))
            for j in range(1, m):
                xs.append(a[0] + (p[0] - a[0]) * j / m)
                ys.append(a[1] + (p[1] - a[1]) * j / m)
        at.append(len(xs))
        xs.append(p[0])
        ys.append(p[1])
    # an end held in heading with the track behind it known: that track's points beyond the end are samples of the curve,
    # held where they are, so the curve leaves the end as that track's continuation and may bend from the end on (#1220).
    # Before, the sample next to the end was put on the heading's line: a branch turning at 18 m from its switch was
    # straight for its first metre and turned 4.7° at that sample (Nový Hloubětín), which read as a break of 2.5° at the
    # switch; Vinice's branch, 6° off a curve, reached its points at 17.9 m from there and stayed at its own angle.
    ghost = {i: [] for i in heading if i in (0, len(pts) - 1) and i in fixed}
    for i in ghost:
        last = fixed[i]
        for q in behind.get(i) or ():
            if math.dist(q, last) >= GHOST_MIN:
                ghost[i].append(tuple(q))
                last = q
    g0 = list(reversed(ghost.get(0, [])))
    g1 = ghost.get(len(pts) - 1, []) if len(pts) > 1 else []
    xs, ys = [q[0] for q in g0] + xs + [q[0] for q in g1], [q[1] for q in g0] + ys + [q[1] for q in g1]
    at = [a + len(g0) for a in at]
    n = len(xs)
    u = [0.0]
    for i in range(1, n):
        u.append(u[-1] + max(1e-6, math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1])))
    tol = list(tol)
    limit = list(limit) if limit is not None else list(tol)
    # held samples: fixed points, the track behind an end, and without it the sample next to a fixed end along its heading
    held = {at[i]: q for i, q in fixed.items()}
    held.update({j: (xs[j], ys[j]) for j in list(range(len(g0))) + list(range(n - len(g1), n))})
    hinges = []   # (sample a heading holds, inward): the curve turns there from the held direction to its points
    for i, (hx, hy) in heading.items():
        s = at[i]
        if ghost.get(i):
            hinges.append((s, 1 if i == 0 else -1, True))
            continue
        nxt = s + 1 if i == 0 else s - 1   # (an end: the first point or the last)
        if not 0 <= nxt < n:
            continue
        h = abs(u[nxt] - u[s])
        p0 = held.get(s, (xs[s], ys[s]))
        held[nxt] = (p0[0] + hx * h, p0[1] + hy * h)
        if 0 < nxt < n - 1:
            hinges.append((nxt, 1 if i == 0 else -1, False))
    beyond = {at[i]: q for i, q in behind.items() if at[i] in (0, n - 1) and q}

    def out(px, py):
        """The curve without the track behind its ends: (samples, each point's sample, the tolerances, the radii)."""
        r = tight_with(px, py, beyond)
        m = n - len(g1)
        return list(zip(px[len(g0):m], py[len(g0):m])), [a - len(g0) for a in at], tol, r[len(g0):m]
    weight = [0.0] * n
    for i, t in enumerate(tol):
        if t is not None and at[i] not in held:
            weight[at[i]] = 1.0 if t <= TOL + 1e-9 else FILL_WEIGHT
    rows = []   # k_i = a p[i-1] + b p[i] + c p[i+1], the curvature vector at sample i, and its length of track
    for i in range(1, n - 1):
        h0, h1 = u[i] - u[i - 1], u[i + 1] - u[i]
        a, c = 2 / ((h0 + h1) * h0), 2 / ((h0 + h1) * h1)
        rows.append((a, -(a + c), c, (h0 + h1) / 2))
    stiff = [1.0] * len(rows)   # the bending weight's factor per sample, raised where the curve bends under 18 m

    def bending():
        d0, d1, d2 = [0.0] * n, [0.0] * max(0, n - 1), [0.0] * max(0, n - 2)
        for j, (a, b, c, l) in enumerate(rows):
            i, w = j + 1, LAMBDA * l * stiff[j]
            d0[i - 1] += w * a * a
            d0[i] += w * b * b
            d0[i + 1] += w * c * c
            d1[i - 1] += w * a * b
            d1[i] += w * b * c
            d2[i - 1] += w * a * c
        return d0, d1, d2
    d0, d1, d2 = bending()
    tx, ty = list(xs), list(ys)
    for s, q in held.items():
        tx[s], ty[s] = q

    def solve():
        w = [weight[i] + (FIX if i in held else 0.0) for i in range(n)]
        if n < 3:
            return tx, ty
        return _solve([d0[i] + w[i] for i in range(n)], d1, d2, [[w[i] * tx[i] for i in range(n)], [w[i] * ty[i] for i in range(n)]])

    data = [i for i, t in enumerate(tol) if t is not None and at[i] not in held]
    px, py = solve()
    if n < 3 or not data:
        return out(px, py)
    for _ in range(WIDEN):
        for _ in range(ROUNDS):
            worst = 1.0
            for i, d in zip(data, misses(px, py, xs, ys, [at[i] for i in data])):
                s = at[i]
                miss = d / tol[i]
                if miss > 1.0:
                    weight[s] *= min(100.0, miss * miss)
                    worst = max(worst, miss)
            if worst < 1.02:
                break
            px, py = solve()
        r = tight_with(px, py, beyond)
        own = range(len(g0), n - len(g1))   # (not the track behind an end: its bends are its own fit's)
        tight = [u[i] for i in own if r[i] < MIN_RADIUS * SLACK]
        tight += [u[s] for s, inward, onset in hinges if corner_excess(px, py, s, inward, onset) > CORNER]
        grow = [i for i in data if tol[i] < limit[i] - 1e-9 and any(abs(u[at[i]] - t) <= NEAR for t in tight)]
        if not grow:
            # every point near a curve under 20 m is at its class: under 18 m the curve stiffens there and its points'
            # tolerance grows on up to HOLD_LIMIT (a wider tolerance alone only lets the curve go: on a 30° corner the
            # bend moved to where the points at their class begin, 15 m)
            under = [u[i] for i in own if r[i] < NETWORK_RADIUS * SLACK]
            zone = [j for j in range(len(rows)) if any(abs(u[j + 1] - t) <= NEAR for t in under)]
            if not zone or max(stiff[j] for j in zone) >= STIFF_MAX:
                break
            for j in zone:
                stiff[j] *= STIFFEN
            for i in data:
                if tol[i] < max(limit[i], HOLD_LIMIT) and any(abs(u[at[i]] - t) <= NEAR for t in under):
                    tol[i] = min(max(limit[i], HOLD_LIMIT), tol[i] * GROW)
                    weight[at[i]] = 1.0
            d0, d1, d2 = bending()
            px, py = solve()
            continue
        for i in grow:
            tol[i] = min(limit[i], tol[i] * GROW)
            weight[at[i]] = 1.0
        px, py = solve()
    return out(px, py)


def crossing_point(px, py, s, qx, qy, r, reach=12):
    """Where curve (px, py) near its sample s crosses curve (qx, qy) near its sample r: ((x, y), (segment of the
    second, t)), or None."""
    best = None
    for i in range(max(0, s - reach), min(len(px) - 1, s + reach)):
        ax, ay, bx, by = px[i], py[i], px[i + 1], py[i + 1]
        for j in range(max(0, r - reach), min(len(qx) - 1, r + reach)):
            cx, cy, dx, dy = qx[j], qy[j], qx[j + 1], qy[j + 1]
            den = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
            if abs(den) < 1e-12:
                continue
            u = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / den
            v = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / den
            if 0 <= u <= 1 and 0 <= v <= 1:
                d = abs(i - s) + abs(j - r)
                if best is None or d < best[0]:
                    best = (d, (ax + u * (bx - ax), ay + u * (by - ay)), (j, v))
    return best and best[1:]


def thin(pts):
    """Points without the samples a chord passes within THIN of, at most THIN_MAX apart; every sample within
    KEEP of either end (where tracks meet, tools/lint.js trackJoins reads the direction over 2 m)."""
    if len(pts) <= 2:
        return list(pts)
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    out, last = [pts[0]], 0
    for i in range(1, len(pts) - 1):
        if cum[i] < KEEP or cum[-1] - cum[i] < KEEP:
            out.append(pts[i])
            last = i
            continue
        a, b = pts[last], pts[i + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dy) or 1e-9
        if l > THIN_MAX or any(abs((pts[j][0] - a[0]) * dy - (pts[j][1] - a[1]) * dx) / l > THIN for j in range(last + 1, i + 1)):
            out.append(pts[i])
            last = i
    out.append(pts[-1])
    return out


class Network:
    """The fitted track graph. pos {node: (x, y)}, pts {(a, b): points from a to b} keyed by their nodes
    (a before b as strings), kind {(a, b): 'di' | 'dtmp' | 'osm'}, `loose` {(node, edge)}: a node off
    the surveyed track its edge runs on (no data point for it: the point nearest all of a node's tracks), `limit`
    {(a, b): metres} how far a surveyed edge's points may move where a curve would bend too tight (the mean coordinate
    error of its records' accuracy class; default the class UNCLASSED). After construction: `pos` and
    `pts` fitted, `report` (counts, the largest misses and the curves left tighter than MIN_RADIUS, with places)."""

    def __init__(self, pos, pts, kind, loose=(), limit=None, continues=None, solid=(), approach=None, placed=()):
        k = lambda a, b: (a, b) if str(a) < str(b) else (b, a)
        # nodes joined by an edge under MERGE are one (a switch's node and a neighbour moved onto one fork; two nodes
        # 4 cm apart at Národní divadlo, each fitted onto another track, would join with a 0.2 m radius)
        root = {n: n for n in pos}

        def find(n):
            while root[n] != n:
                root[n] = root[root[n]]
                n = root[n]
            return n
        # (the node with more edges stays, and the absorbed node's edges start at its point: a switch on its fork,
        # not OSM's next node on its branch 0.21 m off, which bent the straight track 8 cm at Strossmayerovo náměstí)
        degree = defaultdict(int)
        for a, b in pts:
            degree[a] += 1
            degree[b] += 1
        for (a, b), p in pts.items():
            # (never two nodes of `solid`, each exactly on its tracks: three chains crossing within 0.4 m at Palackého
            # náměstí, merged, passed one point 13 cm off)
            if sum(math.dist(x, y) for x, y in zip(p, p[1:])) < MERGE and not (a in solid and b in solid):
                ra, rb = find(a), find(b)
                if ra != rb:
                    keep, gone = (ra, rb) if degree[ra] >= degree[rb] else (rb, ra)
                    root[gone] = keep
                    degree[keep] += degree[gone]
        errors = class_errors()
        members = defaultdict(list)
        for n in pos:
            members[find(n)].append(n)
        adj, edges = defaultdict(set), {}
        for (a, b), p in pts.items():
            ra, rb = find(a), find(b)
            if ra != rb:
                p = [pos[ra] if a != ra else p[0], *p[1:-1], pos[rb] if b != rb else p[-1]]
                key = k(ra, rb)
                src = kind.get((a, b), 'osm')
                lim = (limit or {}).get((a, b)) or errors[UNCLASSED] if src in SURVEYED else FILL_LIMIT
                edges[key] = (list(p) if key == (ra, rb) else list(p[::-1]), src, lim)
                adj[ra].add(rb)
                adj[rb].add(ra)
        loose = {(find(n), k(find(a), find(b))): (loose[(n, (a, b))] if isinstance(loose, dict) else 0.5) for n, (a, b) in loose}
        # `approach` {node: the node its approaching track comes from}: a Y (an interlaced tip, tools/di_network.py
        # splay_ends): no two tracks continue each other there, the approaching one is fitted first and the others leave
        # along it, each easing off to its own side
        appr = {find(n): find(m) for n, m in (approach or {}).items()}

        def along(n, m):
            p = edges[k(n, m)][0]
            return p if k(n, m)[0] == n else p[::-1]

        def direction(n, m):
            p, d, q = along(n, m), 0.0, None
            for a, b in zip(p, p[1:]):
                d += math.dist(a, b)
                q = b
                if d >= LOOK:
                    break
            l = math.dist(p[0], q) or 1.0
            return ((q[0] - p[0][0]) / l, (q[1] - p[0][1]) / l)

        def reach(n, m):
            """The direction from n to the point PAIR_LOOK on along edge n-m, then the straightest edge at each node."""
            pts, prev, cur, seen = list(along(n, m)), n, m, {n, m}
            while sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) < PAIR_LOOK:
                d0 = direction(cur, prev)
                nxt = [x for x in adj[cur] if x not in seen]
                if not nxt:
                    break
                x = max(nxt, key=lambda x: -(d0[0] * direction(cur, x)[0] + d0[1] * direction(cur, x)[1]))
                pts += along(cur, x)[1:]
                prev, cur = cur, x
                seen.add(x)
            d, q = 0.0, pts[-1]
            for a, b in zip(pts, pts[1:]):
                d += math.dist(a, b)
                if d >= PAIR_LOOK:
                    q = b
                    break
            l = math.dist(pts[0], q) or 1.0
            return ((q[0] - pts[0][0]) / l, (q[1] - pts[0][1]) / l)

        # at every node the straightest pairs of edges continue each other
        pair = {}
        for n, ms in adj.items():
            if n in appr:
                continue
            ms = list(ms)
            dirs = {m: reach(n, m) if len(ms) > 2 else direction(n, m) for m in ms}
            limit = PAIR_TWO if len(ms) == 2 else PAIR
            cands = []
            # (`continues` {node: {frozenset((a, b))}}: the edges to a and b continue each other through the node, as the
            # network lets a train pass, tools/di_network.py; other edges meet there at their own angle, #237)
            ok = None
            if continues is not None:
                ok = {frozenset(find(x) for x in pr) for m0 in members[n] for pr in continues.get(m0, ())}
            for i, a in enumerate(ms):
                for b in ms[:i]:
                    dev = math.degrees(math.acos(max(-1.0, min(1.0, -(dirs[a][0] * dirs[b][0] + dirs[a][1] * dirs[b][1])))))
                    if (dev < limit) if ok is None else frozenset((a, b)) in ok:
                        cands.append((dev, a, b))
            for _, a, b in sorted(cands, key=lambda c: c[0]):
                if (n, a) not in pair and (n, b) not in pair:
                    pair[(n, a)], pair[(n, b)] = b, a
        used, chains = set(), []
        for key in edges:
            if key in used:
                continue
            used.add(key)
            seq = list(key)
            for forward in (True, False):
                while True:
                    end, prev = (seq[-1], seq[-2]) if forward else (seq[0], seq[1])
                    nxt = pair.get((end, prev))
                    if nxt is None or k(end, nxt) in used:
                        break
                    used.add(k(end, nxt))
                    if forward:
                        seq.append(nxt)
                    else:
                        seq.insert(0, nxt)
            chains.append(seq)
        length = lambda seq: sum(math.dist(x, y) for a, b in zip(seq, seq[1:]) for x, y in zip(along(a, b), along(a, b)[1:]))
        # a track that comes back into a node it passes through (a turning loop: through its switch, round and back
        # into it) is cut in the middle, so its end is held at the switch like any track ending there (Dvorce: the
        # free end landed 0.21 m off the switch, and the edge jumped to it in a 2.3 m kink)
        cut = []
        for seq in chains:
            if len(seq) > 3 and (seq[0] in seq[1:-1] or seq[-1] in seq[1:-1]):
                half, run, m = length(seq) / 2, 0.0, 1
                for i in range(1, len(seq) - 1):
                    run += length(seq[i - 1:i + 1])
                    if run >= half:
                        m = i
                        break
                cut += [seq[:m + 1], seq[m:]]
            else:
                cut.append(seq)
        chains = cut
        # two switches head to head, their tips at one node (the maintainer on the cards of #1220, 2026-12-11: Vozovna
        # Střešovice, Vozovna Hloubětín, Červený Vrch, as at Dvorce's loop, where a line's build runs its route through
        # as one curve): two tracks pass through the node and a tram may pass from one onto the other. All four ways
        # leave the node in one direction: the shorter track is cut there and both its halves are held tangent to the
        # longer at the node, which stays where it is. (Fitted as two tracks through, they crossed at 1.0-2.5 degrees
        # and a tram changing track turned by that at the node.)
        headed = set()
        if continues is not None:
            hard = {find(n) for n in solid}
            inner = defaultdict(list)
            for c, seq in enumerate(chains):
                for i in range(1, len(seq) - 1):
                    inner[seq[i]].append((c, i))
            split = defaultdict(set)
            for n, lst in inner.items():
                if len(lst) < 2 or n in hard:
                    continue
                pr = {frozenset(find(x) for x in q) for m0 in members[n] for q in continues.get(m0, ())}
                lst.sort(key=lambda ci: -length(chains[ci[0]]))
                c0, i0 = lst[0]
                nb0 = (chains[c0][i0 - 1], chains[c0][i0 + 1])
                for c, i in lst[1:]:
                    if any(frozenset((a, b)) in pr for a in nb0 for b in (chains[c][i - 1], chains[c][i + 1])):
                        split[c].add(i)
                        headed.add(n)
            cut = []
            for c, seq in enumerate(chains):
                last = 0
                for i in sorted(split.get(c, ())):
                    cut.append(seq[last:i + 1])
                    last = i
                cut.append(seq[last:])
            chains = cut
        chains.sort(key=lambda s: -length(s))
        # longest first, but a track passing through a node before a track ending there: the one through it fixes it
        # (Holešovice: a longer track ending at a node 2 m off its own line fixed it, and the track through it bent
        # at 4 m to reach it)
        through = defaultdict(set)
        for c, seq in enumerate(chains):
            for n in seq[1:-1]:
                through[n].add(c)
            for n, m in ((seq[0], seq[1]), (seq[-1], seq[-2])):
                if appr.get(n) == m:   # (the track approaching a Y holds it, as a track through a node does)
                    through[n].add(c)
        order, done, left = [], set(), list(range(len(chains)))
        while left:
            c = next((c for c in left if all(through[n] <= done | {c} for n in (chains[c][0], chains[c][-1]))), left[0])
            order.append(c)
            done.add(c)
            left.remove(c)
        chains = [chains[c] for c in order]

        # node -> {'pos', 'dirs': directions of the tracks through it, 'at': [(track, index in its seq)]}
        node, fitted, found = {}, {}, {}
        slid, unslid = {}, {}   # node -> a switch moved back along its through track (`slide`), or left at DI's angle
        leads = {}   # (track, the index of its end node) -> the through track's points from the node to where it leaves
        fast = {find(n) for n in solid}
        placed = {find(n) for n in placed} | headed

        def passing(n):
            """The pairs of neighbours the network lets a tram pass between through node n (`continues`)."""
            return {frozenset(find(x) for x in pr) for m0 in members[n] for pr in (continues or {}).get(m0, ())}

        def fit_chain(c, seq):
            # the points and their tolerance: a node off its surveyed tracks is no data point (the point nearest
            # all of them: 0.2 m off each at a junction at Národní divadlo, where the tracks run 1.3 m apart); the
            # longer track fixes it, the shorter one passes through. A node on them is (a crossing point stands in
            # for DI's vertex at a 5° bend, Strossmayerovo náměstí)
            pts_c, tol, lim, node_at = [], [], [], []
            for i, (a, b) in enumerate(zip(seq, seq[1:])):
                line, src, l = along(a, b), edges[k(a, b)][1], edges[k(a, b)][2]
                t = PHOTO_TOL if src == 'ortho' else TOL if src in SURVEYED else FILL_TOL
                # (on a track measured on the orthophoto only the measured centres are data: a node there is OSM's
                # projected onto its chords, 0.3 m inside the arc at Podolská vodárna)
                photo = src == 'ortho'
                if i == 0:
                    pts_c.append(line[0])
                    tol.append(None if photo or t == TOL and (a, k(a, b)) in loose else t)
                    lim.append(l)
                    node_at.append(0)
                else:
                    lim[-1] = min(lim[-1], l)   # (a node between two edges: the stricter limit)
                    if t == TOL:
                        tol[-1] = None if tol[-1] is None or (a, k(a, b)) in loose else TOL
                    elif photo:
                        tol[-1] = None
                for q in line[1:-1]:
                    pts_c.append(q)
                    tol.append(t)
                    lim.append(l)
                pts_c.append(line[-1])
                tol.append(None if photo or t == TOL and (b, k(a, b)) in loose else t)
                lim.append(l)
                node_at.append(len(pts_c) - 1)
            # a node this track passes through that lies NODE_OFF and more beside the line its own points draw past it
            # (a parabola through the two before and the two after) is no point of it: DI's node where a branch's
            # record ends on a track is the branch's end, 13 cm beside the through track at Vozovna Žižkov, and the
            # through track, bent to it, turned 6.3 degrees there (#1220)
            import numpy as np
            for j in range(1, len(seq) - 1):
                i0 = node_at[j]
                if tol[i0] is None or i0 < 2 or i0 + 2 >= len(pts_c):
                    continue
                near = [pts_c[i] for i in (i0 - 2, i0 - 1, i0 + 1, i0 + 2)]
                if any(tol[i] is None for i in (i0 - 2, i0 - 1, i0 + 1, i0 + 2)) or math.dist(near[0], near[-1]) > NODE_SPAN:
                    continue
                o, l = near[1], math.dist(near[1], near[2]) or 1.0
                ux, uy = (near[2][0] - o[0]) / l, (near[2][1] - o[1]) / l
                loc = [((q[0] - o[0]) * ux + (q[1] - o[1]) * uy, (q[1] - o[1]) * ux - (q[0] - o[0]) * uy) for q in near + [pts_c[i0]]]
                if any(x1 - x0 < 0.05 for (x0, _), (x1, _) in zip(loc[:4], loc[1:4])):   # (points on one another, or a turn back)
                    continue
                coef = np.polyfit([x for x, _ in loc[:4]], [y for _, y in loc[:4]], 2)
                if abs(loc[4][1] - np.polyval(coef, loc[4][0])) >= NODE_OFF:
                    tol[i0] = None
                    self.nodes_off = getattr(self, 'nodes_off', set()) | {seq[j]}
            # where this track's records meet with a gap at a node (a branch DI starts 0.21 m off the through track's
            # line, Strossmayerovo náměstí), its points within GAP_REACH of it may move by the gap besides their class
            for j, n in enumerate(seq):
                gap = max([loose.get((n, k(n, m)), 0.0) for m in (seq[j - 1] if j else None, seq[j + 1] if j + 1 < len(seq) else None)
                           if m is not None and edges[k(n, m)][1] in SURVEYED] or [0.0])
                if 0.0 < gap <= GAP_MAX:
                    i0 = node_at[j]
                    for i in range(len(pts_c)):
                        if math.dist(pts_c[i], pts_c[i0]) <= GAP_REACH:
                            lim[i] = max(lim[i], min(lim[i], errors[UNCLASSED]) + gap)

            def own(j):
                """This track's direction at its j-th node, from its points LOOK either side."""
                i0 = node_at[j]
                a = next((pts_c[i] for i in range(i0, -1, -1) if math.dist(pts_c[i], pts_c[i0]) >= LOOK), pts_c[0])
                b = next((pts_c[i] for i in range(i0, len(pts_c)) if math.dist(pts_c[i], pts_c[i0]) >= LOOK), pts_c[-1])
                l = math.dist(a, b) or 1.0
                return ((b[0] - a[0]) / l, (b[1] - a[1]) / l)

            def angle(d, dirs):
                return min((math.degrees(math.acos(min(1.0, abs(d[0] * t[0] + d[1] * t[1])))) for t in dirs), default=90.0)
            # nodes fitted before are held, except a crossing (this track passes a node another passes at an angle):
            # it slides to where the two curves cross (the node's position is the point nearest all its tracks,
            # 0.4 m off the long track at Strossmayerovo náměstí, where the crossing track ran through it)
            # (only while the track that fixed it is its only one: a track ending there holds it.) A node off this
            # track's line where it crosses tracks fitted before keeps the node; this track crosses them at its own
            # point (OSM joins two crossings 0.65 m apart in one node at Strossmayerovo náměstí)
            fixed, crossing, private, released = {}, [], [], []

            def refitted(n, j):
                """Whether node n, which this track passes through, is held only by tracks that ended there free and are
                fitted again once this one is (the order rule's deadlock, below): then it is no fixed point of this
                track, which passes by its own points, and the node goes to this track's point. (Held, the through
                track was pinned where the branch fitted before it happened to end: Kotlářka's turned 3.3 degrees at
                that pin, Vozovna Žižkov's 6.3, #1220.)"""
                if not 0 < j < len(seq) - 1 or not node[n]['at'] or node[n].get('off') or n in placed:
                    return False
                o = own(j)
                for (cc, jj), d in zip(node[n]['at'], node[n]['dirs']):
                    if cc == c or jj not in first.get(cc, ()):
                        return False
                    m = chains[cc][1] if jj == 0 else chains[cc][-2]
                    if not (abs(o[0] * d[0] + o[1] * d[1]) >= math.cos(math.radians(START))
                            or any(frozenset((m, seq[x])) in passing(n) for x in (j - 1, j + 1))):
                        return False
                return True
            for j, n in enumerate(seq):
                if n not in node:
                    continue
                inner = 0 < j < len(seq) - 1 and all(0 < jj < len(chains[cc]) - 1 for cc, jj in node[n]['at'])
                crosses = 0 < j < len(seq) - 1 and angle(own(j), node[n]['dirs']) > CROSS
                if inner and crosses and len(node[n]['at']) == 1 and not node[n].get('off'):
                    crossing.append(j)
                elif crosses and tol[node_at[j]] is None and any(0 < jj < len(chains[cc]) - 1 for cc, jj in node[n]['at']):
                    private.append(j)
                elif refitted(n, j):
                    released.append(j)
                else:
                    fixed[node_at[j]] = node[n]['pos']
            # points within CLEAR of an end a track fitted before holds say no more than that node: they stand for
            # its old position (Strossmayerovo náměstí: DI's record end 0.1 m from where the node landed bent the
            # branch 64° in its first 0.1 m)
            for j, inward in ((0, 1), (len(seq) - 1, -1)):
                if seq[j] in node:
                    i, i0 = node_at[j] + inward, node_at[j]
                    while 0 <= i < len(pts_c) and math.dist(pts_c[i], pts_c[i0]) < CLEAR:
                        tol[i] = None
                        i += inward
            def slide(j, d, fixed, heading, behind, quiet=False):
                """Where this track's end at its j-th node, leaving in direction d, is a switch's branch (the network lets
                a tram pass from the one through track's side behind it onto this track): the node moves back along the
                through track to the first place where this track, held tangent there, holds (below), and (the held
                position, the heading, the track behind) is returned; None where it is no such branch or no place can be
                tried. The through track's line stays, its cut moves. `quiet`: a branch within START of the through track,
                tried at the node first like any other and listed only where no place holds. DI ends a branch with a
                straight chord onto the through track, 5-18 degrees off it at 56 nodes of the city (#1220: 41 of them in
                the depots, the Hlubočepy loop's switch 11.5 degrees); held tangent at DI's node the branch turned at
                10-14 m, while the route of a line's build, one curve through such a switch, turned at 18-19 m with its
                points in their class, the stem bent with it (docs/knowledge.md, DI track geometry)."""
                n, i0 = seq[j], node_at[j]
                m = seq[1] if j == 0 else seq[-2]
                if continues is None or not any(m in pr for pr in passing(n)):
                    return None   # (no tram passes onto this track here: it meets the others at its own angle)

                def left(why, reach=0.0):
                    if n not in slid and not (quiet and reach <= 0.0):   # (quiet: only a switch that does not hold)
                        unslid[n] = {'why': why, 'm': round(reach, 1), 'xy': [round(node[n]['pos'][0], 1), round(node[n]['pos'][1], 1)]}
                if n in fast or node[n].get('off'):
                    return left('a crossing, or a node off its track')
                thru = [x for x, (cc, jj) in enumerate(node[n]['at']) if 0 < jj < len(chains[cc]) - 1]
                if len(thru) != 1:
                    return left('other tracks pass here' if thru else 'no track through')
                k0 = thru[0]
                cc, jj = node[n]['at'][k0]
                f, t0 = fitted[cc], node[n]['dirs'][k0]
                fwd = d[0] * t0[0] + d[1] * t0[1] > 0   # (this track leaves the way the through track's samples run)
                stem = chains[cc][jj - 1] if fwd else chains[cc][jj + 1]
                if frozenset((m, stem)) not in passing(n):
                    return left('passes only towards the side it leaves by')
                # the other tracks ending at the node: branches that slid it before (a three-way switch: I. P. Pavlova's
                # second branch, left at 10.7° and bent 0.4 m off its points while the node could move for one only).
                # Each branch leaves the through track at its own place: the node lies at the one furthest back, and
                # the others run on along the through track from it to theirs (`leads`).
                ends = [a for x, a in enumerate(node[n]['at']) if x != k0]
                if node[n].get('stem', stem) != stem:
                    return left('branches leave both ways')
                free = all(a in node[n].get('branches', ()) for a in ends)   # (else the node stays: a track only meets it)
                now = node[n].get('back', 0.0)   # m the node lies back from DI's already
                seg, pos0 = node[n].get('from', (f['cut'][jj][0], node[n]['pos']))
                far = f['cut'][jj - 1 if fwd else jj + 1][0]
                back = [pos0]   # the through track from DI's node towards the stem's node
                for i in (range(seg, far, -1) if fwd else range(seg + 1, far + 1)):
                    q = (f['px'][i], f['py'][i])
                    if math.dist(q, back[-1]) > 1e-6:
                        back.append(q)
                cum = [0.0]
                for a, b in zip(back, back[1:]):
                    cum.append(cum[-1] + math.dist(a, b))
                # (a tip the maintainer placed and two switches' shared one stay; else up to SLIDE_MAX, half a metre
                # short of the stem's own node at most: two forks DI draws 3.0 and 4.8 m apart toe to toe are head to
                # head in the street, Vozovna Žižkov and Vozovna Hloubětín, the maintainer's pins on #1220's cards)
                reach = 0.0 if n in placed else min(SLIDE_MAX, max(cum[-1] / 2, cum[-1] - 0.5)) if free else now
                near = int(SLIDE_NEAR / STEP)
                # DI's own bend where this track's points begin: the circle through the first of them, one SLIDE_ON / 2 on
                # and one SLIDE_ON on (None: it runs straight there, DI_CURVE and more, or has too few points)
                mine = [pts_c[i] for i in (range(len(pts_c)) if j == 0 else range(len(pts_c) - 1, -1, -1)) if i != i0 and tol[i] is not None]
                di_radius = None
                if len(mine) >= 3:
                    q0 = mine[0]
                    q1 = next((q for q in mine if math.dist(q, q0) >= SLIDE_ON / 2), None)
                    q2 = next((q for q in mine if math.dist(q, q0) >= SLIDE_ON), None)
                    area2 = abs((q1[0] - q0[0]) * (q2[1] - q0[1]) - (q1[1] - q0[1]) * (q2[0] - q0[0])) if q1 and q2 else 0.0
                    if area2 > 1e-9:
                        r = math.dist(q0, q1) * math.dist(q1, q2) * math.dist(q2, q0) / (2 * area2)
                        di_radius = r if r < DI_CURVE else None
                # (maintainer, 2026-12-11) the node moves back along the through track until the branch holds: tangent
                # there with no turn over KINK at the node, MIN_RADIUS and more over its first SLIDE_NEAR m and its points
                # in their class; and on to where it holds PREFER_RADIUS, where that is within SLIDE_PREFER m more. (The
                # rails read off the orthophoto at 15 branches leave 0.0-3.8 m before DI's node, median 1.3 m, at
                # 14-70 m, median 20 m: DI's node is about where the branch's line, run back, meets the through track's.)
                ang = lambda a, b: math.atan2(b[1] - a[1], b[0] - a[0])  # noqa: E731
                turn = lambda a, b: (b - a + math.pi) % (2 * math.pi) - math.pi  # noqa: E731
                t, first, pick, best = 0.0, None, None, None
                while t <= reach + 1e-9 and len(back) > 1:
                    s = max(i for i in range(len(back) - 1) if cum[i] <= t + 1e-9)
                    w = (t - cum[s]) / ((cum[s + 1] - cum[s]) or 1.0)
                    p = (back[s][0] + (back[s + 1][0] - back[s][0]) * w, back[s][1] + (back[s + 1][1] - back[s][1]) * w)
                    l = math.dist(back[s], back[s + 1]) or 1.0
                    u = ((back[s][0] - back[s + 1][0]) / l, (back[s][1] - back[s + 1][1]) / l)   # (towards the node: into this track)
                    beyond = [q for q, c in zip(back[s + 1:], cum[s + 1:]) if 0.05 < c - t <= BEHIND]
                    fx, hd, bh = {**fixed, i0: p}, {**heading, i0: u}, {**behind, i0: beyond}
                    # (the end's own point there too: the samples between it and the next point are laid from it)
                    samples, at, tol_out, rad = fit(pts_c[:i0] + [p] + pts_c[i0 + 1:], tol, fx, hd, limit=lim, behind=bh)
                    zone = range(0, min(len(rad), near)) if j == 0 else range(max(0, len(rad) - near), len(rad))
                    least = min((rad[i] for i in zone), default=math.inf)
                    near_end = [i for i in range(len(pts_c)) if i != i0 and tol[i] is not None and at[i] in zone]   # (not DI's node)
                    past = any(tol_out[i] > lim[i] + 1e-9 for i in near_end)
                    # the turn at the node beyond a curve's own: the first chord's against the through track, less half
                    # the next vertex's (a curve of one radius from the node turns half a vertex's turn there)
                    run = samples if j == 0 else samples[::-1]
                    h0, h1 = math.atan2(u[1], u[0]), ang(run[0], run[1])
                    kink = abs(turn(h0, h1) - (turn(h1, ang(run[1], run[2])) / 2 if len(run) > 2 else 0.0))
                    if not past and least >= MIN_RADIUS * SLACK and (best is None or kink < best[0] - 1e-6):
                        best = (kink, (t, p, u, beyond, least))
                    if not past and kink <= math.radians(KINK) and least >= MIN_RADIUS * SLACK:
                        here = (t, p, u, beyond, least)
                        first = first or here
                        if least >= PREFER_RADIUS * SLACK:
                            pick = here
                            break
                    if first is not None and t >= first[0] + SLIDE_PREFER - 1e-9:
                        break
                    t += SLIDE_STEP
                pick = pick or first
                turns = None
                if pick is None:
                    if best is None:
                        return left('no place within reach', reach)
                    # (none holds: the place where it turns least at MIN_RADIUS with its points in their class, and the
                    # switch is listed for the maintainer's tip, tools/fork_review.py)
                    turns, pick = round(math.degrees(best[0]), 1), best[1]
                t, p, u, beyond, least = pick
                def between(a, b):
                    """The through track's points between a and b m back from DI's node, from a's side to b's."""
                    q = [x for x, y in zip(back, cum) if min(a, b) + 1e-3 < y < max(a, b) - 1e-3]
                    return q if a < b else q[::-1]
                slid.setdefault(n, {'m': round(t, 1), 'xy': [round(pos0[0], 1), round(pos0[1], 1)],
                                    'least_radius_m': round(min(999.0, least), 1), 'di_curve_m': di_radius and round(di_radius)})
                if not unslid.get(n, {}).get('why', '').startswith('no place holds'):   # (another branch of this node's)
                    unslid.pop(n, None)
                if turns is not None:
                    unslid[n] = {'why': f'no place holds: it turns {turns} degrees at the least', 'm': round(reach, 1),
                                 'xy': [round(pos0[0], 1), round(pos0[1], 1)]}
                node[n].setdefault('from', (seg, pos0))
                node[n]['stem'] = stem
                node[n].setdefault('branches', set()).add((c, j))
                leads.pop((c, j), None)
                if t > now + 1e-9:   # the node goes back to this branch's place, on the through track's line
                    _, sg, tt = nearest(f['px'], f['py'], min(seg, far) - 1, max(seg, far) + 1, p)
                    f['cut'][jj] = (sg, tt)
                    a, b = (f['px'][sg], f['py'][sg]), (f['px'][min(len(f['px']) - 1, sg + 1)], f['py'][min(len(f['py']) - 1, sg + 1)])
                    l = math.dist(a, b) or 1.0
                    node[n]['dirs'][k0] = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
                    for e in ends:   # (the branches before run on along the through track from it to their places)
                        leads[e] = between(t, now) + [node[n]['pos']] + leads.get(e, [])
                    node[n]['pos'], node[n]['back'] = p, t
                    slid[n]['m'] = round(t, 1)
                elif t < now - 1e-9:   # the node stays further back: this branch runs on along the through track to its place
                    leads[(c, j)] = between(now, t)
                pts_c[i0] = p
                return p, u, beyond
            # a track continuing one fitted before (a diverging track, a track's end at a joint) leaves along the
            # track through the node nearest its own direction (a node of a crossing and a switch at Strossmayerovo
            # náměstí: the first track through it lay 11° off the one the branch leaves)
            heading, behind = {}, {}
            for j, inward in ((0, 1), (len(seq) - 1, -1)):
                n = seq[j]
                if n not in node or not node[n]['dirs'] or (j and seq[0] == seq[-1]) or len(pts_c) < 2 or length(seq) < 2 * STEP:
                    continue
                d = own(j)
                d = (d[0] * inward, d[1] * inward)
                t0 = max(node[n]['dirs'], key=lambda t: abs(d[0] * t[0] + d[1] * t[1]))
                dot = d[0] * t0[0] + d[1] * t0[1]
                # (a track measured on the orthophoto always joins tangent, smoothly at both ends where it can, at the
                # smallest angle (maintainer); its points start metres from the switch)
                photo = edges[k(n, seq[1] if j == 0 else seq[-2])][1] == 'ortho'
                within = abs(dot) >= math.cos(math.radians(START)) or n in placed
                # (a switch's branch within START too: tangent at the node is its first place, and it moves back where
                # that does not hold)
                hit = None if photo else slide(j, d, fixed, heading, behind, quiet=within)
                if hit:
                    fixed[node_at[j]], heading[node_at[j]], behind[node_at[j]] = hit
                elif within or photo:
                    sg = 1 if dot > 0 else -1
                    heading[node_at[j]] = (sg * t0[0], sg * t0[1])
                    # the track it leaves, from the node back against the heading: the curve's windows read on into it
                    cc, jj = node[n]['at'][node[n]['dirs'].index(t0)]
                    f = fitted[cc]
                    seg = f['cut'][jj][0]
                    idx = range(seg, -1, -1) if sg > 0 else range(seg + 1, len(f['px']))
                    back = []
                    for i in idx:
                        q = (f['px'][i], f['py'][i])
                        d = math.dist(q, node[n]['pos'])
                        if d > BEHIND:
                            break
                        if d > 0.05:
                            back.append(q)
                    behind[node_at[j]] = back
            samples, at, tol_out, rad = fit(pts_c, tol, fixed, heading, limit=lim, behind=behind)
            px, py = [q[0] for q in samples], [q[1] for q in samples]
            for j in crossing:
                n = seq[j]
                oc, oj = next((cc, jj) for cc, jj in node[n]['at'] if 0 < jj < len(chains[cc]) - 1)
                other = fitted[oc]
                hit = crossing_point(px, py, at[node_at[j]], other['px'], other['py'], other['cut'][oj][0])
                if hit is None:   # (the curves do not cross near it: hold it after all)
                    fixed[node_at[j]] = node[n]['pos']
                    samples, at, tol_out, rad = fit(pts_c, tol, fixed, heading, limit=lim, behind=behind)
                    px, py = [q[0] for q in samples], [q[1] for q in samples]
                    continue
                q, (s_o, t_o) = hit
                node[n]['pos'] = q
                other['cut'][oj] = (s_o, t_o)
            own_point = {}
            for j in private:
                n = seq[j]
                hit = None
                for oc, oj in node[n]['at']:
                    if 0 < oj < len(chains[oc]) - 1:
                        hit = crossing_point(px, py, at[node_at[j]], fitted[oc]['px'], fitted[oc]['py'], fitted[oc]['cut'][oj][0])
                        if hit:
                            break
                if hit is None:   # (no crossing near it: hold the node after all)
                    fixed[node_at[j]] = node[n]['pos']
                    samples, at, tol_out, rad = fit(pts_c, tol, fixed, heading, limit=lim, behind=behind)
                    px, py = [q[0] for q in samples], [q[1] for q in samples]
                    own_point.clear()
                    continue
                own_point[j] = hit[0]
            # each node where the curve passes nearest its position (the samples slide along the curve); a node
            # fitted before where it is
            cut = []
            for j, n in enumerate(seq):
                s = at[node_at[j]]
                _, seg, t = nearest(px, py, s - 10, s + 10, own_point[j] if j in own_point else
                                    node[n]['pos'] if n in node else pts_c[node_at[j]])
                if cut and (seg, t) < cut[-1]:
                    seg, t = cut[-1]
                if n not in node:
                    q = (px[seg] + t * (px[seg + 1] - px[seg]), py[seg] + t * (py[seg + 1] - py[seg])) if len(px) > 1 else samples[0]
                    gap = max(loose.get((n, k(n, m)), 0.0) for m in (seq[j - 1], seq[j + 1])) if 0 < j < len(seq) - 1 else 0.0
                    if tol[node_at[j]] is None and gap > (0.0 if len(adj[n]) >= 4 else OFF):
                        # (a node off this track's line where it passes through: it stays where it is, the track
                        # crosses at its own point; the long track fixing it would move it off the tracks that do pass
                        # through it. A switch near its track joins it: OFF)
                        node[n] = {'pos': tuple(pts_c[node_at[j]]), 'dirs': [], 'at': [], 'off': True}
                        own_point[j] = q
                    else:
                        node[n] = {'pos': q, 'dirs': [], 'at': []}
                if j in released and len(px) > 1:
                    node[n]['pos'] = (px[seg] + t * (px[seg + 1] - px[seg]), py[seg] + t * (py[seg + 1] - py[seg]))
                    self.released = getattr(self, 'released', 0) + 1
                cut.append((seg, t))
                a, b = samples[max(0, seg - (t == 0.0 and seg > 0))], samples[min(len(samples) - 1, seg + 1)]
                l = math.dist(a, b) or 1.0
                node[n]['dirs'].append(((b[0] - a[0]) / l, (b[1] - a[1]) / l))
                node[n]['at'].append((c, j))
            fitted[c] = {'px': px, 'py': py, 'cut': cut, 'own': own_point}
            misses, tight, held, widened = [], [], [], 0
            for i, p in enumerate(pts_c):
                if tol[i] is None or tol[i] > TOL + 1e-9:
                    continue
                widened += tol_out[i] > tol[i] + 1e-9
                d, seg, t = nearest(px, py, at[i] - 3, at[i] + 3, p)
                if tol_out[i] > lim[i] + 1e-9:   # (moved past its class to hold NETWORK_RADIUS)
                    held.append({'m': round(d, 3), 'class_m': round(lim[i], 3), 'xy': [round(p[0], 1), round(p[1], 1)],
                                 'radius_m': round(min(rad[max(0, at[i] - int(NEAR)):at[i] + int(NEAR) + 1]), 1)})
                if d > TOL + REPORT:
                    misses.append({'m': round(d, 3), 'xy': [round(p[0], 1), round(p[1], 1)], 'widened': tol_out[i] > tol[i] + 1e-9})
            for i, r in enumerate(rad):
                if r < MIN_RADIUS * SLACK:
                    tight.append({'radius_m': round(r, 1), 'xy': [round(px[i], 1), round(py[i], 1)]})
            found[c] = (misses, tight, held, widened)

        first = {}   # chain -> its end nodes no track held when it was fitted
        for c, seq in enumerate(chains):
            first[c] = [j for j in (0, len(seq) - 1) if seq[j] not in node and not (j and seq[0] == seq[-1])]
            fit_chain(c, seq)
        # where the order rule deadlocks (each of two tracks passes through the other's end node, and the longer went
        # first), the end fitted free is refitted with the heading of the track fitted through it after it (line 37 s 3700,
        # a facing switch: the through track passed the branch's end 1.66° off it)
        for c, seq in enumerate(chains):
            again = False
            for j in first[c]:
                n = seq[j]
                mine = [d for (cc, jj), d in zip(node[n]['at'], node[n]['dirs']) if cc == c]
                m = seq[1] if j == 0 else seq[-2]
                for (cc, jj), d in zip(node[n]['at'], node[n]['dirs']):
                    # (or a switch's branch at any angle: `slide` moves its node; Vozovna Hloubětín's fork, fitted
                    # before its through track, stayed at DI's 10.6 degrees)
                    if cc != c and 0 < jj < len(chains[cc]) - 1 and mine and (
                            abs(mine[0][0] * d[0] + mine[0][1] * d[1]) >= math.cos(math.radians(START))
                            or any(frozenset((m, chains[cc][x])) in passing(n) for x in (jj - 1, jj + 1))):
                        again = True
            if again:
                for n in set(seq):
                    keep = [(a, d) for a, d in zip(node[n]['at'], node[n]['dirs']) if a[0] != c]
                    node[n]['at'], node[n]['dirs'] = [a for a, _ in keep], [d for _, d in keep]
                    node[n].get('branches', set()).difference_update({(c, 0), (c, len(seq) - 1)})
                leads.pop((c, 0), None)
                leads.pop((c, len(seq) - 1), None)
                fit_chain(c, seq)
                self.refitted = getattr(self, 'refitted', 0) + 1
        misses = [m for c in found for m in found[c][0]]
        tight = [m for c in found for m in found[c][1]]
        held = [m for c in found for m in found[c][2]]
        widened = sum(found[c][3] for c in found)
        # the edges: each track's samples between its nodes' cuts, ending at the nodes' final positions
        out_pts = {}
        for c, (seq, f) in enumerate(zip(chains, (fitted[c] for c in range(len(chains))))):
            px, py, cut = f['px'], f['py'], f['cut']
            def end(j):
                """Where the track's edges end at its j-th node: its own point there (`own`); the node; or, a track
                passing through a node that lies up to OWN_NEAR beside its curve (a crossing held where DI has it:
                Depo Hostivař's lay 5 cm beside the track, and the edges, stitched to it, turned 3.7 degrees at the
                node, #1220), the curve's point nearest the node."""
                if j in f['own']:
                    return f['own'][j]
                pos = node[seq[j]]['pos']
                if 0 < j < len(seq) - 1:
                    sg, tt = cut[j]
                    i2 = min(len(px) - 1, sg + 1)
                    q = (px[sg] + (px[i2] - px[sg]) * tt, py[sg] + (py[i2] - py[sg]) * tt)
                    if 0.002 < math.dist(q, pos) <= OWN_NEAR:
                        return q
                return pos
            for j, (a, b) in enumerate(zip(seq, seq[1:])):
                p0, p1 = end(j), end(j + 1)
                piece = [p0]
                # (a branch that leaves the through track past its node: along that track first, `leads`)
                head = leads.get((c, 0), []) + [(px[0], py[0])] if j == 0 and (c, 0) in leads else []
                tail = [(px[-1], py[-1])] + leads[(c, len(seq) - 1)][::-1] if j == len(seq) - 2 and (c, len(seq) - 1) in leads else []
                for q in head + [(px[i], py[i]) for i in range(cut[j][0] + 1, cut[j + 1][0] + 1)] + tail:
                    if math.dist(q, piece[-1]) > 1e-3 and math.dist(q, p1) > 1e-3:
                        piece.append(q)
                piece.append(p1)
                out_pts[k(a, b)] = piece if k(a, b) == (a, b) else piece[::-1]
        self.pos = {n: node[find(n)]['pos'] if find(n) in node else p for n, p in pos.items()}
        self.pts = {}
        for (a, b) in pts:
            ra, rb = find(a), find(b)
            if ra == rb:
                self.pts[(a, b)] = [self.pos[a], self.pos[b]]
                continue
            piece = out_pts[k(ra, rb)]
            self.pts[(a, b)] = thin([tuple(q) for q in (piece if k(ra, rb) == (ra, rb) else piece[::-1])])
        self.report = {'through_tracks': len(chains), 'refitted': getattr(self, 'refitted', 0), 'nodes_released': getattr(self, 'released', 0), 'nodes_off_their_through_track': len(getattr(self, 'nodes_off', ())), 'points_widened': widened, 'missed_over_cm': len(misses),
                       'switches_slid': sorted((v for v in slid.values() if v['m'] > 0), key=lambda v: -v['m']),
                       'switches_held_tangent': sum(v['m'] == 0 for v in slid.values()),
                       'switches_left': sorted(unslid.values(), key=lambda v: -v['m']),
                       'missed_unwidened': sum(not m['widened'] for m in misses),
                       'misses': self._places(misses, 'm', -1)[:15],
                       'held_to_network_radius': self._places(held, 'm', -1),
                       'tighter_than_min_radius': self._places(tight, 'radius_m', 1)[:15]}

    @staticmethod
    def _places(items, key, sign):
        """One place per 20 m, the worst first."""
        out = []
        for it in sorted(items, key=lambda x: sign * x[key]):
            if all(math.dist(it['xy'], o['xy']) > 20 for o in out):
                out.append(it)
        return out


def main():
    import json
    import time
    import di_network
    from geo import Frame
    line = sys.argv[sys.argv.index('--line') + 1] if '--line' in sys.argv else '17'
    root = Path(__file__).resolve().parent.parent
    data = json.loads((root / 'data' / f'line{line}.json').read_text(encoding='utf-8'))
    frame = Frame()
    t0 = time.time()
    net = di_network.load_network()
    edges = set()
    for key in ('path', 'pathBack'):
        if data.get(key):
            edges |= di_network.Match(net, [tuple(p[:2]) for p in data[key]]).edges
    t1 = time.time()
    drawn = di_network.Drawn(net, edges)
    print(f"network and the line's routes: {t1 - t0:.0f} s, curves {time.time() - t1:.0f} s")
    r = drawn.report
    print({k: v for k, v in r.items() if not isinstance(v, list)})
    for key in ('misses', 'held_to_network_radius', 'tighter_than_min_radius'):
        print(f'{key}:')
        for x in r[key]:
            lat, lon = frame.ll(*x['xy'])
            print(f"  {x.get('m', x.get('radius_m'))}  {float(lat):.5f} N {float(lon):.5f} E  {x['xy']}"
                  + (f"  (class {x['class_m']} m, {x['radius_m']} m over 2 m)" if 'class_m' in x else ''))


if __name__ == '__main__':
    main()
