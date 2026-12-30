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
(scipy's make_smoothing_spline, LAM). A station weighs 1 where the survey read the carriageway (`src` s) and as much
where only OSM's line is (its middle is OSM's line), W_JUNCTION inside a junction, each times its share of SPACING on
a shorter edge. Where the carriageway is far wider than the street's median (a junction's mouth, a bay, a square) its
middle weighs less and OSM's line there the rest. A middle over NEAR_OSM from OSM's line takes OSM's line (the lanes
stay where the division put them, across the line). A trusted station the line misses by over MISS pulls harder and
the line is fitted again (REFIT: a tight bend, which a stiff line cuts). A street's end at a junction's node is
pinned to the node's one place (`junction_pins`: a street running through it, else the ends' mean), so the network's
edges meet there. A street of fewer than MIN_STATIONS stations keeps OSM's line. The line is OSM's metres' own: a
place along an edge (a stop line, a crossing, a lane's end) keeps its address in metres along OSM's line and lies on
the laid line at the same t.

**Per edge** (`apply`): `laid` [m, x, y, dm, dx, dy, ...] cm, the laid line's points with the metres along OSM's line
each is at (the first absolute, then differences; simplified to TOLERANCE), and the station's offsets (its strips' and
kerbs') moved onto it: an offset is then across the laid line, at the station's metres. A lane's two edges are
smoothed along the street where their count stays (`smooth_lanes`, LANE_LAM): a step in the division's lanes becomes a
taper. `street` [street, sign] the street the edge is part of and whether it runs a to b along it (1) or against it
(-1).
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
W_PIN = 1000.0                 # a street's end at a junction's node: the node's one place (`junction_pins`)
MISS = 1.0                     # m: a trusted station the line passes further from pulls harder (its weight by the
REFIT = 3                      # square of the miss, at most PULL times its own), refitted up to this many times: a
PULL = 100.0                   # tight bend
STEP = 1.0                     # m along OSM's line the laid line is sampled at before simplifying
TOLERANCE = 0.05               # m: a laid point dropped where the line between its neighbours passes within this
LANE_OUT = 100.0               # cm: a lane's station whose middle is further than this off the smoothed lane weighs less
SPACING = 10.0                 # m: the division's stations' spacing; a station of a shorter edge stands for less street
LANE_LAM = 1000.0              # a lane's edges' stiffness along the street (prototype 2026-12-13: 300 wiggles, 4000
# keeps a lane's step for 60 m)
W_READ = 10.0                  # a station divided as its picture was read weighs so many times a ruled one (by the rows of a
# reader in no such build, #556: 1, 3, 10, 30 give 33.4, 34.6, 35.1, 35.1 % right; the lightest that gives it all)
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
    """The street's stations: (t along it, the middle's point, its weight, whether the refit may pull it, per edge (its
    stations' t, normal, point), the street's length)."""
    t0, T, A, O, W, SP, wd, per = 0.0, [], [], [], [], [], [], {}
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
            SP.append(min(1.0, L / n / SPACING))   # (a station weighs by the street it stands for)
            wd.append(width)
        per[e] = (ts, np.stack([nx, ny], axis=1), np.stack([x, y], axis=1), s)
        t0 += L
    T, A, O, W, SP = np.asarray(T), np.asarray(A), np.asarray(O), np.asarray(W), np.asarray(SP)
    widths = [v for v in wd if v is not None]
    if widths:   # (a station far wider than the street: its middle weighs less, OSM's line there the rest)
        med = float(np.median(widths))
        over = np.asarray([0.0 if v is None else max(0.0, v - med - WIDE) for v in wd])
        f = np.exp(-(over / WIDE_FALL) ** 2)
        a, b = W * f, W_OSM * (1 - f)
        A = (A * a[:, None] + O * b[:, None]) / (a + b)[:, None]
        W = a + b
    trust = W >= W_OSM - 1e-9      # (the stations the refit may pull harder: not a junction's, not a wide one's)
    W = W * SP
    o = np.argsort(T, kind="stable")
    T, A, W, trust = T[o], A[o], W[o], trust[o]
    keep = np.concatenate([[True], np.diff(T) > 1e-3])
    return T[keep], A[keep], W[keep], trust[keep], per, t0


def lay(chain, rec, P, length, lam=LAM, pins=()):
    """The street's laid line: (fx, fy over t, per edge as `anchors`, the street's length), or None where too few
    stations. pins: (t, x, y) points it passes through (weight W_PIN: its ends at a junction's node)."""
    from scipy.interpolate import make_smoothing_spline
    T, A, W, trust, per, total = anchors(chain, rec, P, length)
    if len(T) < MIN_STATIONS:
        return None
    if pins:
        T = np.concatenate([T, [p[0] for p in pins]])
        A = np.concatenate([A, [p[1:] for p in pins]])
        W = np.concatenate([W, [W_PIN] * len(pins)])
        trust = np.concatenate([trust, [False] * len(pins)])
        o = np.argsort(T, kind="stable")
        T, A, W, trust = T[o], A[o], W[o], trust[o]
        keep = np.concatenate([[True], np.diff(T) > 1e-3])
        T, A, W, trust = T[keep], A[keep], W[keep], trust[keep]
    W0 = W
    for _ in range(REFIT):
        fx, fy = make_smoothing_spline(T, A[:, 0], w=W, lam=lam), make_smoothing_spline(T, A[:, 1], w=W, lam=lam)
        r = np.hypot(fx(T) - A[:, 0], fy(T) - A[:, 1])
        miss = (r > MISS) & trust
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


def smooth_lanes(chain, rec, per, length, kinds, part=None, lam=LANE_LAM, read=None, first=None):
    """The lanes (strips of `kinds`) of a laid street smoothed along it, in place: a lane is the same along a stretch
    of the street (`part`, (edge, direction along the street) -> the stretch: a node where that direction's count of
    lanes changes ends one, or where the lanes against it begin or end, since a lane added or dropped renumbers those
    beside it and a one-way street's lane lies about its line; smoothed together, lane 0 of an
    approach with a turn lane pulled the exit's lanes 2 to 3 m across, and parted at every junction, a driveway's too,
    the kinks went from 3,437 to 5,945) by its kind, its direction there and its number; its two edges, station by
    station on every edge, are smoothed over the street's metres, and stay empty where the division has none. A
    station weighs by `src` and by the street it stands for, as the line's; one over LANE_OUT off the smoothed lane
    weighs less on a second pass (a 1 m edge's lane read 15 m off had pulled the next street's start 5 m across). A
    station with no measure (`src` j, a junction's mouth) beyond the measured ones keeps the lane's place at the last of
    them (the user, 2026-12-13: Blatiny's parking way in, a one-way edge before a two-way aisle, took the aisle's lane
    run on along its slope, 3.2 m right of its line and over the kerb; Ohrada's western arm, the lane against on the
    lane along). A station divided as its picture was read (`read`, edge -> its trust a station, 0 a ruled one's to 1)
    weighs W_READ times as much, one of half trust the root of that (#556): its lane is measured. first: {(edge, direction
    along the street): the number there of the lane that is 0 at its stretch's start} (`numbering`). Returns the number of lanes smoothed."""
    from scipy.interpolate import make_smoothing_spline
    rows = defaultdict(list)
    part, read = part or {}, read or {}
    for e, sg in chain:
        r = rec[e]
        n, ts, own = r["n"], per[e][0], read.get(e)
        src = r["src"] if len(r["src"]) == n else r["src"][:1] * n
        for j, s_ in enumerate(r["strips"]):
            if s_[0] not in kinds:
                continue
            a, b = (v if len(v) == n else v * n for v in (s_[3], s_[4]))
            for k in range(n):
                if a[k] is not None and b[k] is not None:   # (in the street's frame: right of its direction)
                    lo, hi = sorted((a[k] * sg, b[k] * sg))
                    w = (W_JUNCTION if src[k] == "j" else W_SURVEY) * min(1.0, length[e] / n / SPACING)
                    w *= W_READ ** float(own[k] if own else 0)
                    rows[(part.get((e, s_[1] * sg), 0), s_[0], s_[1] * sg, s_[2] - (first or {}).get((e, s_[1] * sg), 0))].append((float(ts[k]), lo, hi, w, e, j, k, src[k] != "j"))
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
        for _ in range(2):   # (a station far off the smoothed lane weighs less the second time: one bad reading)
            f_lo = make_smoothing_spline(t[ok], lo[ok], w=w[ok], lam=lam)   # (cm or m alike: both terms scale as one)
            f_hi = make_smoothing_spline(t[ok], hi[ok], w=w[ok], lam=lam)
            slo, shi = f_lo(t), f_hi(t)
            r = np.abs((lo + hi) - (slo + shi)) / 2
            if not (r > LANE_OUT).any():
                break
            w = np.where(r > LANE_OUT, w * (LANE_OUT / np.maximum(r, 1e-9)) ** 2, w)
        # (a station with no measure beyond the measured ones keeps the lane as it was at the last of them: the
        # spline runs on along its slope there, 3 m across in 20 m)
        seen = np.array([x[7] for x in rr])
        if seen.any() and not seen.all():
            tc = np.clip(t, t[seen].min(), t[seen].max())
            slo, shi = np.where(seen, slo, f_lo(tc)), np.where(seen, shi, f_hi(tc))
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


def numbering(chain, first, part):
    """{(edge, direction along the street): the number there of the lane that is 0 where its stretch begins}: lanes that
    begin on the left along an edge (`first`, {edge: {direction: how many}}, tools/carriageway.py `pocket`) renumber the lanes
    beside them on it and on every edge after it, as its cars go, until the stretch (`part`) ends."""
    out = {}
    for d in (1, -1):
        by, at = 0, None
        for e, sg in chain if d > 0 else chain[::-1]:
            if part.get((e, d)) != at:
                by, at = 0, part.get((e, d))
            by += first.get(e, {}).get(d * sg, 0)
            out[(e, d)] = by
    return out


def count_at(r, sg, d, kinds, last):
    """A division record's lanes of `kinds` running d along the street (its sign sg) at its last station along the
    street (last) or its first."""
    n = r["n"]
    k = (n - 1 if sg > 0 else 0) if last else (0 if sg > 0 else n - 1)
    return sum(1 for s_ in r["strips"] if s_[0] in kinds and s_[1] * sg == d and s_[3][k] is not None)


def apply(edges, E, P, ring=(), lanes=(), log=print, read=None, first=None):
    """Each division record of `edges` laid on its street (see the module): `laid`, `street`, its strips' and kerbs'
    offsets moved onto the laid line, the strips of kinds `lanes` smoothed along the street (`smooth_lanes`, `read` its
    stations divided as read, `first`: `numbering`). Returns the counts."""
    rec = {r["e"]: r for r in edges}
    length = {e: E["length"][e] / 1000.0 for e in rec}
    chains = streets(E, P, list(rec), ring)
    st, moved, far = defaultdict(int), [], 0
    laid = [lay(chain, rec, P, length) for chain in chains]
    for (chain, pins), si in ((x, si) for si, x in enumerate(junction_pins(chains, laid, E, length)) if x[1]):
        laid[si] = lay(chain, rec, P, length, pins=pins)
        st["streets whose ends were pinned to their junction's node"] += 1
    for si, chain in enumerate(chains):
        st["streets"] += 1
        if laid[si] is None:
            st["streets too short to lay (OSM's line kept)"] += 1
            continue
        fx, fy, per, total = laid[si]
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
        if lanes:   # (the street's stretches: a node where a direction's count of lanes changes parts it)
            kset, part, k = set(lanes), {}, defaultdict(int)
            for (e0, s0), (e1, s1) in zip(chain, chain[1:] + [(None, 0)]):
                for d in (1, -1, 0):
                    part[(e0, d)] = k[d]
                    if e1 is None:
                        continue
                    c0, c1 = ([count_at(rec[e], sg, x, kset, last=e is e0) for x in (d, -d)] for e, sg in ((e0, s0), (e1, s1)))
                    # (and where the lanes against it begin or end: a one-way street's lane lies about its line, a
                    # two-way one's right of it)
                    if c0[0] != c1[0] or (d and bool(c0[1]) != bool(c1[1])):
                        k[d] += 1
                        st["stretches parted where a direction's lanes change"] += 1
            st["lanes smoothed along their street"] += smooth_lanes(chain, rec, per, length, kset, part, read=read, first=numbering(chain, first or {}, part))
    if moved:
        st["the laid line across OSM's at a station, m: median, 90th percentile, most"] = [
            round(float(np.percentile(moved, q)), 2) for q in (50, 90, 100)]
    st[f"stations where it is over {NEAR_OSM:g} m off OSM's line"] = far
    log(f"street_lay: {st['streets laid']} of {st['streets']} streets laid, {st['edges laid']} edges")
    return dict(st)


def junction_pins(chains, laid, E, length):
    """Per street, (its chain, the pins of its ends at a junction's node): a node's one place, that of the laid line of
    a street running through it (the mean where several do), else the mean of the laid ends meeting there; a street's
    end is pinned there where another laid street meets the node (the maintainer, 2026-12-13: the network's edges fit
    together at each end as the track's do; a street's free end had stopped 2.6 m short of a fork's node, and the lane
    going on into it began 0.76 m behind its own end)."""
    through, ends, touch = defaultdict(list), defaultdict(list), defaultdict(set)
    bounds = []
    for si, (chain, lz) in enumerate(zip(chains, laid)):
        t, b = 0.0, []
        nodes = []
        for e, sg in chain:
            a_, b_ = (E["a"][e], E["b"][e]) if sg > 0 else (E["b"][e], E["a"][e])
            nodes.append((a_, t))
            t += length[e]
            b.append(t)
        nodes.append((b_, t))
        bounds.append(nodes)
        if lz is None:
            continue
        fx, fy = lz[0], lz[1]
        for j, (n, tt) in enumerate(nodes):
            touch[n].add(si)
            q = (float(fx(tt)), float(fy(tt)))
            (ends if j in (0, len(nodes) - 1) else through)[n].append(q)
    out = []
    for si, (chain, lz) in enumerate(zip(chains, laid)):
        pins = []
        if lz is not None:
            for j in (0, len(bounds[si]) - 1):
                n, tt = bounds[si][j]
                if len(touch[n]) < 2:
                    continue
                q = through[n] or ends[n]
                pins.append((tt, float(np.mean([v[0] for v in q])), float(np.mean([v[1] for v in q]))))
        out.append((chain, pins))
    return out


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
