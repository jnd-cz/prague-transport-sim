# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street's line laid on its carriageway (#556, #1188; the maintainer, 2026-12-13: OSM's line fitted on the road
surface by our lane reading and the road's width, tied to OSM loosely, so that the road network's edges fit together
at each end as the track's do). The division's last stage (tools/carriageway.py `main`): a module, no file of its own.

**A street** is a run of road edges that carry on at their nodes (`streets`): at a node of two edges always (the road
bends there: 768 such nodes split two streets at 30 to 165 degrees, their laid ends 1.85 m apart at the median); at a
junction each edge end pairs with at most one other, the same OSM way within SAME_WAY degrees first, else the
straightest within STRAIGHT, best first (a street crosses a junction; a side street ends at it).
A roundabout's ring is none (`ring`): it keeps OSM's line; a street never comes back to a node of its own.

**Its laid line** (`lay`): every station of the division gives the carriageway's middle between its two kerbs, a point
across OSM's line. Through these a smoothing spline x(t), y(t) over t, the metres along the street on OSM's line
(scipy's make_smoothing_spline, LAM). Weight 1 where the survey read the carriageway (`src` s) and as much where only
OSM's line is (its middle is OSM's line); W_JUNCTION inside a junction. Where the carriageway is far wider than the
street's median (a junction's mouth, a bay, a square) its middle weighs less and OSM's line there the rest. A middle
over NEAR_OSM from OSM's line takes OSM's line (the lanes stay where the division put them, across the line). A
trusted station the line misses by over MISS pulls harder and the line is fitted again (REFIT: a tight bend, which a
stiff line cuts). A street of fewer than MIN_STATIONS stations
keeps OSM's line. The line is OSM's metres' own: a place along an edge (a stop line, a crossing, a lane's end) keeps
its address in metres along OSM's line and lies on the laid line at the same t.

**Per edge** (`apply`): `laid` [m, x, y, dm, dx, dy, ...] cm, the laid line's points with the metres along OSM's line
each is at (the first absolute, then differences; simplified to TOLERANCE), and the station's offsets (its strips' and
kerbs') moved onto it: an offset is then across the laid line, at the station's metres. A lane's two edges are
smoothed along the street (`smooth_lanes`, LANE_LAM): a step in the division's lanes becomes a taper. `street`
[street, sign] the street the edge is part of and whether it runs a to b along it (1) or against it (-1).
"""
import math
from collections import defaultdict

import numpy as np

SAME_WAY = math.radians(45)    # an OSM way's next edge carries a street on within this
STRAIGHT = math.radians(30)    # another way's within this
REACH = 15.0                   # m along the way its heading at a node is read over
W_SURVEY, W_OSM, W_JUNCTION = 1.0, 1.0, 0.02   # a station's weight by its `src` (OSM's line pulls as hard where it is all
# there is: at 0.1 the stiff line cut OSM's bends on unsurveyed service roads by 20 to 40 m, 4,458 stations over NEAR_OSM)
WIDE = 1.0                     # m: a station wider than the street's median by more than this weighs less
WIDE_FALL = 2.0                # m over WIDE its weight falls by e
LAM = 4000.0                   # the spline's stiffness (prototype 2026-12-13: straight through a junction at 4000)
MIN_STATIONS = 5
MISS = 1.0                     # m: a trusted station the line passes further from pulls harder (its weight by the
REFIT = 3                      # square of the miss, at most PULL times its own), refitted up to this many times: a
PULL = 100.0                   # tight bend
STEP = 1.0                     # m along OSM's line the laid line is sampled at before simplifying
TOLERANCE = 0.05               # m: a laid point dropped where the line between its neighbours passes within this
LANE_LAM = 1000.0              # a lane's edges' stiffness along the street (prototype 2026-12-13: 300 wiggles, 4000
# keeps a lane's step for 60 m)
NEAR_OSM = 8.0                 # m: a station's middle further than this from OSM's line: OSM's line is its point (a square,
# a mouth read wide, OSM's line on another carriageway: 374 stations, all surveyed, in runs)


def points(flat):
    """An edge's xy (mm: [x0, y0, dx, dy, ...]) as points (m)."""
    a = np.asarray(flat, dtype=float).reshape(-1, 2) / 1000.0
    return np.cumsum(a, axis=0)


def frame(p, n):
    """n stations along points p, at (k + 0.5) / n of its length: (x, y, nx, ny, s), the normal right of a to b
    (tools/carriageway.py `stations`, tools/city_lanes.py station_frame: the same places)."""
    d = np.diff(p, axis=0)
    ln = np.hypot(d[:, 0], d[:, 1])
    cum = np.concatenate([[0], np.cumsum(ln)])
    s = (np.arange(n) + 0.5) * cum[-1] / n
    k = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(ln) - 1)
    safe = np.where(ln[k] > 0, ln[k], 1)
    t = (s - cum[k]) / safe
    return p[k, 0] + d[k, 0] * t, p[k, 1] + d[k, 1] * t, d[k, 1] / safe, -d[k, 0] / safe, s


def heading_off(P, E, at, e, end, reach=None):
    """The unit heading leaving a node into edge e at its end `end` (0: a, 1: b), to the point `reach` m (REACH) along
    the way: an edge shorter than that goes on into the next one where its far node joins two edges only (a jog of OSM's
    line a few metres long does not turn the street)."""
    reach = REACH if reach is None else reach
    q, cur, fwd = [], e, end == 0
    for _ in range(8):
        p = P[cur] if fwd else P[cur][::-1]
        q.append(p if not q else p[1:])
        node = E["b"][cur] if fwd else E["a"][cur]
        pts = np.concatenate(q)
        if float(np.hypot(*np.diff(pts, axis=0).T).sum()) >= reach:
            break
        nxt = [x for x in at.get(node, ()) if x[0] != cur]
        if len(nxt) != 1:
            break
        cur, fwd = nxt[0][0], nxt[0][1] == 0
    pts = np.concatenate(q)
    d = np.diff(pts, axis=0)
    cum = np.concatenate([[0], np.cumsum(np.hypot(d[:, 0], d[:, 1]))])
    s_ = min(reach, float(cum[-1]))
    v = np.array([np.interp(s_, cum, pts[:, 0]), np.interp(s_, cum, pts[:, 1])]) - pts[0]
    return v / (np.hypot(*v) or 1.0)


def streets(E, P, edges, ring=()):
    """The streets of `edges` (with points P): [[(edge, sign), ...]], sign 1 where the street runs a to b."""
    at = defaultdict(list)
    for e in edges:
        if e in ring or E["a"][e] == E["b"][e]:
            continue
        at[E["a"][e]].append((e, 0))
        at[E["b"][e]].append((e, 1))
    way = E.get("way")
    pair = {}
    for ends in at.values():
        if len(ends) < 2:
            continue
        hd = [heading_off(P, E, at, e, end) for e, end in ends]
        cand = []
        for i in range(len(ends)):
            for j in range(i + 1, len(ends)):
                if ends[i][0] == ends[j][0]:
                    continue
                ang = math.acos(max(-1.0, min(1.0, float(-hd[i] @ hd[j]))))
                same = way is not None and way[ends[i][0]] == way[ends[j][0]]
                if len(ends) == 2 or ang < (SAME_WAY if same else STRAIGHT):
                    cand.append((ang - (1.0 if same else 0.0), ends[i], ends[j]))
        for _, a, b in sorted(cand):
            if a not in pair and b not in pair:
                pair[a], pair[b] = b, a
    seen, out = set(), []
    for e, _ in sorted({x for v in at.values() for x in v}):
        if e in seen:
            continue
        cur, end = e, 0     # (back to the street's start: entering cur at its end `end`)
        while (cur, end) in pair:
            nxt = pair[(cur, end)]
            if nxt[0] == e:
                break
            cur, end = nxt[0], 1 - nxt[1]
        chain, nodes = [], set()
        while cur not in seen:
            a, b = E["a"][cur], E["b"][cur]
            first, last = (a, b) if end == 0 else (b, a)
            if not chain:
                nodes.add(first)
            if last in nodes:     # (a street never comes back to a node of its own: a loop ends there)
                break
            seen.add(cur)
            nodes.add(last)
            chain.append((cur, 1 if end == 0 else -1))
            far = (cur, 1 - end)
            if far not in pair:
                break
            cur, end = pair[far][0], pair[far][1]
        if chain:
            out.append(chain)
    return out


def anchors(chain, rec, P, length):
    """The street's stations: (t along it, the middle's point, its weight, per edge (its stations' t, normal, point))."""
    t0, T, A, O, W, wd, per = 0.0, [], [], [], [], [], {}
    for e, sg in chain:
        r, p, L = rec[e], P[e], length[e]
        n = r["n"]
        x, y, nx, ny, s = frame(p, n)
        kl, kr = (v if len(v) == n else v * n for v in r["kerb"])
        src = r["src"] if len(r["src"]) == n else r["src"][:1] * n
        ts = t0 + (s if sg > 0 else L - s)
        for k in range(n):
            if kl[k] is None or kr[k] is None:
                m, w, width = 0.0, W_OSM, None
            else:
                m = (kl[k] + kr[k]) / 200.0
                w = W_SURVEY if src[k] == "s" else W_JUNCTION if src[k] == "j" else W_OSM
                width = (kr[k] - kl[k]) / 100.0 if src[k] == "s" else None
                if abs(m) > NEAR_OSM:     # (the line keeps OSM's: the lanes stay where the division put them, across it)
                    m, w = 0.0, W_OSM
            T.append(ts[k])
            A.append((x[k] + nx[k] * m, y[k] + ny[k] * m))
            O.append((x[k], y[k]))
            W.append(w)
            wd.append(width)
        per[e] = (ts, np.stack([nx, ny], axis=1), np.stack([x, y], axis=1), s)
        t0 += L
    T, A, O, W = np.asarray(T), np.asarray(A), np.asarray(O), np.asarray(W)
    widths = [v for v in wd if v is not None]
    if widths:   # (a station far wider than the street: its middle weighs less, OSM's line there the rest)
        med = float(np.median(widths))
        over = np.asarray([0.0 if v is None else max(0.0, v - med - WIDE) for v in wd])
        f = np.exp(-(over / WIDE_FALL) ** 2)
        a, b = W * f, W_OSM * (1 - f)
        A = (A * a[:, None] + O * b[:, None]) / (a + b)[:, None]
        W = a + b
    o = np.argsort(T, kind="stable")
    T, A, W = T[o], A[o], W[o]
    keep = np.concatenate([[True], np.diff(T) > 1e-3])
    return T[keep], A[keep], W[keep], per, t0


def lay(chain, rec, P, length, lam=LAM):
    """The street's laid line: (fx, fy over t, per edge as `anchors`, the street's length), or None where too few
    stations."""
    from scipy.interpolate import make_smoothing_spline
    T, A, W, per, total = anchors(chain, rec, P, length)
    if len(T) < MIN_STATIONS:
        return None
    W0 = W
    for _ in range(REFIT):
        fx, fy = make_smoothing_spline(T, A[:, 0], w=W, lam=lam), make_smoothing_spline(T, A[:, 1], w=W, lam=lam)
        r = np.hypot(fx(T) - A[:, 0], fy(T) - A[:, 1])
        miss = (r > MISS) & (W0 >= W_OSM)
        if not miss.any():
            break
        W = np.where(miss, np.minimum(W * (r / MISS) ** 2, W0 * PULL), W)
    return fx, fy, per, total


def simplify(m, q, tol=TOLERANCE):
    """Douglas-Peucker on points q (keeping each's m): the indices kept."""
    keep = np.zeros(len(q), dtype=bool)
    keep[[0, -1]] = True
    stack = [(0, len(q) - 1)]
    while stack:
        i, j = stack.pop()
        if j - i < 2:
            continue
        a, b = q[i], q[j]
        v = b - a
        L = np.hypot(*v)
        seg = q[i + 1:j] - a
        d = np.abs(seg[:, 0] * v[1] - seg[:, 1] * v[0]) / L if L > 1e-9 else np.hypot(seg[:, 0], seg[:, 1])
        k = int(np.argmax(d))
        if d[k] > tol:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return np.flatnonzero(keep)


def edge_line(fx, fy, ts_range, sg, L):
    """An edge's laid points sampled every STEP of OSM's metres and simplified: (m along OSM's line a to b, xy)."""
    m = np.concatenate([np.arange(0.0, L, STEP), [L]])
    t = ts_range[0] + (m if sg > 0 else L - m)
    q = np.stack([fx(t), fy(t)], axis=1)
    k = simplify(m, q)
    return m[k], q[k]


def shift(v, d):
    """An offset list (cm, one a station or one for all; None where nothing is) moved by d (m a station)."""
    n = len(d)
    v = v if len(v) == n else v * n
    return [None if x is None else int(round(x - d[k] * 100)) for k, x in enumerate(v)]


def smooth_lanes(chain, rec, per, length, kinds, lam=LANE_LAM):
    """The lanes (strips of `kinds`) of a laid street smoothed along it, in place: a lane is the same along the street
    by its kind, its direction there and its number; its two edges, station by station on every edge, are smoothed over
    the street's metres (weights by `src` as the line's), and stay empty where the division has none. Returns the
    number of lanes smoothed."""
    from scipy.interpolate import make_smoothing_spline
    rows = defaultdict(list)
    for e, sg in chain:
        r = rec[e]
        n, ts = r["n"], per[e][0]
        src = r["src"] if len(r["src"]) == n else r["src"][:1] * n
        for j, s_ in enumerate(r["strips"]):
            if s_[0] not in kinds:
                continue
            a, b = (v if len(v) == n else v * n for v in (s_[3], s_[4]))
            for k in range(n):
                if a[k] is not None and b[k] is not None:   # (in the street's frame: right of its direction)
                    lo, hi = sorted((a[k] * sg, b[k] * sg))
                    w = W_JUNCTION if src[k] == "j" else W_SURVEY
                    rows[(s_[0], s_[1] * sg, s_[2])].append((float(ts[k]), lo, hi, w, e, j, k))
    done = 0
    put = defaultdict(dict)
    for key, rr in rows.items():
        rr.sort()
        t = np.array([x[0] for x in rr])
        ok = np.concatenate([[True], np.diff(t) > 1e-3])
        if ok.sum() < MIN_STATIONS:
            continue
        lo = np.array([x[1] for x in rr], dtype=float)
        hi = np.array([x[2] for x in rr], dtype=float)
        w = np.array([x[3] for x in rr])
        f_lo = make_smoothing_spline(t[ok], lo[ok], w=w[ok], lam=lam)   # (cm or m alike: both terms scale as one)
        f_hi = make_smoothing_spline(t[ok], hi[ok], w=w[ok], lam=lam)
        slo, shi = f_lo(t), f_hi(t)
        for x, u, v in zip(rr, slo, shi):
            put[(x[4], x[5])][x[6]] = (u, v)
        done += 1
    for (e, j), at in put.items():
        r, sg = rec[e], dict(chain)[e]
        s_ = r["strips"][j]
        n = r["n"]
        a, b = (list(v if len(v) == n else v * n) for v in (s_[3], s_[4]))
        for k, (u, v) in at.items():
            # (back to the edge's frame: right of a to b; a the lane's left edge there)
            a[k], b[k] = (int(round(u)), int(round(v))) if sg > 0 else (int(round(-v)), int(round(-u)))
        s_[3], s_[4] = a, b
    return done


def apply(edges, E, P, ring=(), lanes=(), log=print):
    """Each division record of `edges` laid on its street (see the module): `laid`, `street`, its strips' and kerbs'
    offsets moved onto the laid line, the strips of kinds `lanes` smoothed along the street (`smooth_lanes`). Returns
    the counts."""
    rec = {r["e"]: r for r in edges}
    length = {e: E["length"][e] / 1000.0 for e in rec}
    chains = streets(E, P, list(rec), ring)
    st, moved, far = defaultdict(int), [], 0
    for si, chain in enumerate(chains):
        st["streets"] += 1
        laid = lay(chain, rec, P, length)
        if laid is None:
            st["streets too short to lay (OSM's line kept)"] += 1
            continue
        fx, fy, per, total = laid
        st["streets laid"] += 1
        st["edges laid"] += len(chain)
        for e, sg in chain:
            ts, nrm, pts, s = per[e]
            L = length[e]
            t_lo = ts[0] - (s[0] if sg > 0 else L - s[0])    # (the edge's first t along the street)
            q = np.stack([fx(ts), fy(ts)], axis=1)
            d = np.einsum("ij,ij->i", q - pts, nrm)         # (the laid line across OSM's at each station, right of a to b)
            far += int((np.abs(d) > NEAR_OSM).sum())
            moved += np.abs(d).tolist()
            r = rec[e]
            m, xy = edge_line(fx, fy, (t_lo,), sg, L)
            flat = np.round(np.column_stack([m, xy]) * 100).astype(np.int64)
            r["laid"] = np.concatenate([flat[:1], np.diff(flat, axis=0)]).ravel().tolist()
            r["street"] = [si, sg]
            r["kerb"] = [shift(r["kerb"][0], d), shift(r["kerb"][1], d)]
            r["strips"] = [list(s_[:3]) + [shift(s_[3], d), shift(s_[4], d)] + list(s_[5:]) for s_ in r["strips"]]
        if lanes:
            st["lanes smoothed along their street"] += smooth_lanes(chain, rec, per, length, set(lanes))
    if moved:
        st["the laid line across OSM's at a station, m: median, 90th percentile, most"] = [
            round(float(np.percentile(moved, q)), 2) for q in (50, 90, 100)]
    st[f"stations where it is over {NEAR_OSM:g} m off OSM's line"] = far
    log(f"street_lay: {st['streets laid']} of {st['streets']} streets laid, {st['edges laid']} edges")
    return dict(st)


def ring(E):
    """The road edges of a roundabout's ring (OSM `junction` roundabout or circular): they keep OSM's line."""
    import osm_local
    ways = {w["id"] for w in osm_local.ways(lambda t: "highway" in t and t.get("junction") in ("roundabout", "circular"))}
    return {e for e, w in enumerate(E["way"]) if w in ways}


def laid_points(flat):
    """An edge's `laid` (cm) as (m along OSM's line, points (m))."""
    a = np.cumsum(np.asarray(flat, dtype=float).reshape(-1, 3), axis=0) / 100.0
    return a[:, 0], a[:, 1:]


def at(flat, m):
    """The laid line of an edge's `laid` at m (array) along OSM's line: (points, unit normals right of a to b)."""
    mm, q = laid_points(flat)
    m = np.clip(np.asarray(m, dtype=float), mm[0], mm[-1])
    k = np.clip(np.searchsorted(mm, m, side="right") - 1, 0, len(mm) - 2)
    u = (m - mm[k]) / np.where(mm[k + 1] > mm[k], mm[k + 1] - mm[k], 1.0)
    p = q[k] + (q[k + 1] - q[k]) * u[:, None]
    v = q[k + 1] - q[k]
    L = np.hypot(v[:, 0], v[:, 1])
    L = np.where(L > 0, L, 1.0)
    return p, np.stack([v[:, 1] / L, -v[:, 0] / L], axis=1)
