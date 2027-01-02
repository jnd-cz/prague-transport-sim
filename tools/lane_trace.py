# SPDX-License-Identifier: AGPL-3.0-or-later
"""A trial of lanes made as the space between continuous lines (#1681): the survey's kerb and the paint traced along
the street from the orthophoto, where tools/carriageway.py has a cut every 10 m and straight lines between the cuts.

    python -P -E tools/lane_trace.py --readings DIR/raw/street-reading/readings.json.gz --places FILE.json --out OUT
    python -P -E tools/lane_ribbons.py --places OUT/places.json --lanes trial=OUT/lanes.json --build today=.   # to look at it

Writes OUT/lanes.json (per place the lanes and paths as tools/lane_ribbons.py reads them), OUT/places.json (the places
with the region they are counted in) and OUT/trace.json (what was seen of each line). Nothing of the build reads them.

**What it starts from**: the streets as read from their pictures (tools/street_reading.py of #1497). A reader gave per picture
of up to 50 m two to five cuts across (`rows`: the strips, kerb to kerb) and every painted line (`lines`: type, from where
to where, straight between its bends, read by eye off a ruler). The division takes the cuts alone. Here the cuts say which strips
there are and the lines say where paint is to be looked for; their shape comes from the photo and the survey.

A place: {"slug", "name", "pictures": [the readings' ids in the order they follow each other up the street, "~id" for one
that runs the other way, "id@from:to" for a part], "turns": [[x, y, x, y], ...]} (a turn from the traced lane nearest the first point to the one
nearest the second; where it begins and ends is found up to 4 and 8 m from them).

1. **The frame**: metres `y` along the pictures' lines, one after another, and `x` to the right of them. The photo is
   straightened in it, DY by DX m.
2. **The paint** (`trace`): a line the reader gave is followed inside REACH m either side of what was read: in every BIN m
   the brightness over what lies beside it within a line's width (`paint_over`), the best way through them that moves
   across little (STIFF), then a smooth curve by how well each bin shows it (`smooth`), which carries a dashed line
   over its gaps. A line seen in under SEEN of its bins is not taken.
3. **The kerb**: where the cut across crosses the rim of the survey's road areas, next to where the reader has it.
4. **The edges of the strips** (`edges`): per cut the reader's place, and along the street the nearest of: the kerb
   (first beside an island, a platform or the sidewalk), a traced line, the tram's space beside the rails (TRAM_HALF),
   else the reader's place, each within NEAR m; smoothed again across the changes from one to another. An edge belongs to
   the two strips beside it, so no lane lies over another, and none reaches over the kerb.
   A kerb that leaves the lane at a side street's mouth widens it by no more than SPREAD; a painted or kerbed island the
   reader marked in the lane is gone round (`clear_of`).
5. **A lane that begins or ends** does so where its line does: its edge runs out to the next one over TAPER m before.
6. **A turn** (`turn`): between two traced lanes, a car's way (CAR) with the least change of its bend that keeps KEEP m
   from every kerb, and from the way of the turn beside it: of all the ways the room allows the one a driver takes.
"""
import argparse
import gzip
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lane_ribbons as lr  # noqa: E402

DY, DX = 0.1, 0.05     # m: the straightened photo's cells along and across
ACROSS = 20.0          # m either side of the frame's line
BIN = 0.5              # m along: one look at a line, and a ribbon's points
LINE = 0.5             # m: what is wider than this across is no line (the widest is 0.25 m; the photo's blur adds)
REACH = 0.7            # m either side of the reader's line the paint is looked for (read to some 0.3 m, bends to 0.5 m)
STIFF = 1.2            # the cost of a step of DX across from one bin to the next, in full sightings, times the step squared
PULL = 0.15            # the cost at REACH off the reader's line
SEEN = 0.3             # a line seen in a smaller share of its bins is not taken (a dashed one of 3 m in 9 is seen in 0.35)
LAM_PAINT = 30.0       # the smoothness of a traced line: a bin's weight against (second difference)^2, in bins
LAM_EDGE = 60.0        # and of a strip's edge across the changes of what gives it
NEAR = 0.9             # m: a kerb, a line or the tram's space this near the reader's place is the edge he means
NEAR_SIDE = 1.6        # m: and at the street's sides, where the survey's kerb goes before a reader's (a roof leans over it)
JUMP = 0.5             # m across from one bin to the next: the same kerb
MOUTH = 200            # bins a kerb is followed
TRAM_HALF = 1.75       # m: a track's space either side of its axis (data/truth.json carriageway.tramHalf)
SPREAD = 0.2           # m across a metre along: how fast a lane widens where the kerb leaves it, and goes round an island
TAPER = 12.0           # m over which a lane that begins opens
ASLANT = 1.5           # m along: a stop line's box longer than this is a line aslant
LAST = 16.0            # m from the frame's end: a stop line there is its junction's
BEGIN = 2.3            # m: and from which width on it is a lane
WEAK = 0.03            # the weight of the reader's own place beside a seen edge's 1
CAR = (4.5, 1.8)       # m
KEEP = 0.4             # m between a turning car and a kerb
LANES = {"drive": "drive", "rails": "drive", "bus": "bus", "cycle": "cycle", "parking": "parking", "angled": "parking"}
RAISED = ("median", "platform", "out")


def smooth(v, w, lam):
    """The smoothest line through the values `v` by their weights `w` (zero: nothing known there): least squares with
    `lam` times the squared second differences."""
    from scipy.linalg import solveh_banded
    n = len(v)
    w = np.maximum(np.asarray(w, dtype=float), 1e-6)
    if n < 3:
        return np.asarray(v, dtype=float)
    d = np.zeros((3, n))    # (the upper bands of D'D for second differences)
    for c, k in ((1.0, 0), (-2.0, 1), (1.0, 2)):
        d[2, k:n - 2 + k] += c * c
    d[1, 1:n - 1] += -2.0
    d[1, 2:n] += -2.0
    d[0, 2:n] += 1.0
    d *= lam
    d[2] += w
    return solveh_banded(d, w * np.asarray(v, dtype=float))


def paint_over(S):
    """How clearly each cell of the straightened photo S [along, across, 3] is a line's paint, 0 to 1: the least of its
    three colours over what is left of it once all narrower than LINE m is taken off, against the asphalt's own brightness
    (in the shade against the shade's)."""
    from scipy.ndimage import grey_opening, uniform_filter
    W = S.min(axis=2)
    base = grey_opening(W, size=(1, int(round(LINE / DX))))
    rise = W - base
    around = uniform_filter(base, size=(int(2 / DY), int(3 / DX)))
    need = np.where(around >= 60, np.maximum(14.0, 0.2 * around), np.maximum(5.0, 0.25 * around))
    return np.clip(rise / need, 0, 1)


def bins(P):
    """The paint by BIN m along: the mean of each bin's rows, the cells beside each other joined (a line is two to four wide)."""
    from scipy.ndimage import maximum_filter1d
    k = int(round(BIN / DY))
    n = P.shape[0] // k
    return maximum_filter1d(P[:n * k].reshape(n, k, -1).mean(axis=1), 3, axis=1)


def trace(B, x, stiff=STIFF):
    """A line followed through the binned paint B [bin, across] near the places `x` (m, one a bin): (its places, how
    clearly each bin shows it 0 to 1)."""
    n, half = len(x), int(round(REACH / DX))
    off = np.arange(-half, half + 1)
    c = np.round((x + ACROSS) / DX).astype(int)
    see = B[np.arange(n)[:, None], np.clip(c[:, None] + off, 0, B.shape[1] - 1)]
    cost = np.minimum(1, 1 - see) + PULL * (off / half) ** 2
    step = np.arange(-3, 4)
    move = stiff * (step / 3.0) ** 2
    best, back = cost[0].copy(), np.zeros((n, len(off)), dtype=int)
    for k in range(1, n):
        ways = np.full((len(step), len(off)), np.inf)
        for i, s in enumerate(step):
            j = np.arange(len(off)) - s
            ok = (j >= 0) & (j < len(off))
            ways[i, ok] = best[j[ok]] + move[i]
        pick = ways.argmin(axis=0)
        back[k] = np.arange(len(off)) - step[pick]
        best = ways[pick, np.arange(len(off))] + cost[k]
    j = np.zeros(n, dtype=int)
    j[-1] = best.argmin()
    for k in range(n - 1, 0, -1):
        j[k - 1] = back[k, j[k]]
    # (a line is some cells wide and the way keeps to the side of it next to the reader's: its middle is the paint's there)
    near = np.arange(-4, 5)
    w = B[np.arange(n)[:, None], np.clip((c + off[j])[:, None] + near, 0, B.shape[1] - 1)]
    mid = (w * near).sum(axis=1) / np.maximum(w.sum(axis=1), 1e-6)
    return (c + off[j] + mid) * DX - ACROSS, see[np.arange(n), j]


def chained(lines):
    """The reader's lines as polylines [[y, x], ...] with their type: an entry that goes on where another of its colour
    ended is the same line (a reader ends an entry where the line bends or its dashes change)."""
    left = sorted(([ln[0], ln[1], [[ln[2], ln[3]], [ln[4], ln[5]]]] for ln in lines if ln[4] - ln[2] > 1 and ln[0] != "kerb line"), key=lambda r: r[2][0][0])
    out = []
    for kind, colour, q in left:
        on = min((r for r in out if r[1] == colour and abs(r[2][-1][0] - q[0][0]) < 2.5 and abs(r[2][-1][1] - q[0][1]) < 0.5),
                 key=lambda r: abs(r[2][-1][1] - q[0][1]), default=None)
        if on and on[2][-1][0] < q[1][0]:
            on[2] += q[1:] if abs(on[2][-1][0] - q[0][0]) < 0.3 else q
            on[2].sort()
        else:
            out.append([kind, colour, [list(p) for p in q]])
    return out


class Street:
    """Pictures one after another as one frame: its line, its cuts and its painted lines."""

    def __init__(self, pics):
        self.line, self.rows, self.lines, self.stops, self.blocks, self.quality = [], [], [], [], [], [p["quality"] for p in pics]
        y = 0.0
        for k, p in enumerate(pics):
            q = np.asarray(p["line"], dtype=float)
            own = float(np.hypot(*np.diff(q, axis=0).T).sum())
            self.line += q.tolist() if not k else q[1:].tolist()
            lo, hi = (-5.0 if not k else 0.0), (own + 5 if k == len(pics) - 1 else own)
            self.rows += [[r[0] + y, [list(s) for s in r[1]]] for r in p["rows"]]
            self.stops += [[m[2] + y, m[3] + y, m[4], m[5], m[6]] for m, *_ in p["marks"] if m[0] == "stop line" and m[1] != "tram" and m[5] - m[4] > 1.5]
            self.blocks += [[max(m[2], lo) + y, min(m[3], hi) + y, m[4], m[5]] for m, *_ in p["marks"] if m[0] in ("hatching", "island") and m[3] > lo and m[2] < hi]
            for ln in p["lines"]:
                a, xa, b, xb = ln[2:6]
                if min(b, hi) - max(a, lo) < 1:
                    continue
                at = lambda v: xa + (xb - xa) * (v - a) / (b - a)   # noqa: E731, B023
                self.lines.append([ln[0], ln[1], max(a, lo) + y, at(max(a, lo)), min(b, hi) + y, at(min(b, hi)), ln[6]])
            y += own
        self.line, self.length = np.asarray(self.line), y
        self.rows.sort(key=lambda r: r[0])

    def at(self, y, x):
        """The city's points at `y` along and `x` to the right (street_reading.py `frame`)."""
        p = self.line
        cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        y, x = np.asarray(y, dtype=float), np.asarray(x, dtype=float)
        t = np.gradient(p, cum, axis=0)
        t /= np.hypot(t[:, 0], t[:, 1])[:, None]
        c = np.clip(y, 0, cum[-1])
        tx, ty = np.interp(c, cum, t[:, 0]), np.interp(c, cum, t[:, 1])
        n = np.hypot(tx, ty)
        tx, ty, over = tx / n, ty / n, y - c
        return np.interp(c, cum, p[:, 0]) + tx * over + ty * x, np.interp(c, cum, p[:, 1]) + ty * over - tx * x


def part(p, lo, hi):
    """A picture from `lo` to `hi` m along it alone."""
    q = np.asarray(p["line"], dtype=float)
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    lo, hi = max(lo, 0.0), min(hi, float(cum[-1]))
    s = np.concatenate([[lo], cum[(cum > lo + 0.5) & (cum < hi - 0.5)], [hi]])
    return {**p, "line": np.stack([np.interp(s, cum, q[:, 0]), np.interp(s, cum, q[:, 1])], axis=1).tolist(),
            "rows": [[r[0] - lo, r[1]] for r in p["rows"] if lo <= r[0] <= hi], "marks": [[[*m[0][:2], m[0][2] - lo, m[0][3] - lo, *m[0][4:]], *m[1:]] for m in p["marks"]],
            "lines": [[ln[0], ln[1], ln[2] - lo, ln[3], ln[4] - lo, ln[5], ln[6]] for ln in p["lines"]]}


def flipped(p):
    """A picture as read from its other end."""
    n = float(np.hypot(*np.diff(np.asarray(p["line"], dtype=float), axis=0).T).sum())
    row = lambda r: [n - r[0], [[s[0], -s[1], -s[3], -s[2], *s[4:]] for s in r[1]][::-1]]   # noqa: E731
    return {**p, "line": p["line"][::-1], "rows": [row(r) for r in p["rows"]],
            "marks": [[[*m[0][:2], n - m[0][3], n - m[0][2], -m[0][5], -m[0][4], -m[0][6], *m[0][7:]], *m[1:]] for m in p["marks"]],
            "lines": [[ln[0], ln[1], n - ln[4], -ln[5], n - ln[2], -ln[3], ln[6]] for ln in p["lines"]]}


def match(a, b):
    """Which strips of the next cut are which of this one's: {index in a: index in b}, in order, of one kind and way, the
    most of them and then the nearest to each other."""
    sig = lambda s: (LANES.get(s[0], s[0]), s[1])   # noqa: E731
    n, m = len(a), len(b)
    best = [[(0.0, ())] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            got = [best[i + 1][j], best[i][j + 1]]
            if sig(a[i]) == sig(b[j]):
                d = abs((a[i][2] + a[i][3]) - (b[j][2] + b[j][3])) / 2
                v, way = best[i + 1][j + 1]
                got.append((v + 10 - d, ((i, j), *way)))
            best[i][j] = max(got, key=lambda g: g[0])
    return dict(best[0][0][1])


def crossings(st, y, road):
    """Where each cut across meets the road's rim: a list of places a cut."""
    import shapely
    ax, ay = st.at(y, np.full(len(y), -ACROSS))
    bx, by = st.at(y, np.full(len(y), ACROSS))
    cut = shapely.linestrings(np.stack([np.stack([ax, ay], axis=1), np.stack([bx, by], axis=1)], axis=1))
    got = shapely.intersection(cut, shapely.boundary(road))
    return [sorted(math.hypot(px - x0, py - y0) - ACROSS for px, py in shapely.get_coordinates(g)) for g, x0, y0 in zip(got, ax, ay)]


def tracks_across(st, y, tracks):
    """Where the tracks' axes cross each cut, a list of places a cut."""
    import shapely
    ax, ay = st.at(y, np.full(len(y), -ACROSS))
    bx, by = st.at(y, np.full(len(y), ACROSS))
    cut = shapely.linestrings(np.stack([np.stack([ax, ay], axis=1), np.stack([bx, by], axis=1)], axis=1))
    out = [[] for _ in y]
    ia, ib = tracks.query(cut, predicate="intersects")
    for i, j in zip(ia.tolist(), ib.tolist()):
        for px, py in shapely.get_coordinates(shapely.intersection(cut[i], tracks.geometries[j])):
            out[i].append(math.hypot(px - ax[i], py - ay[i]) - ACROSS)
    return [sorted(v) for v in out]


def paint(st, photo, y):
    """The traced lines: [{"kind", "colour", "from", "to" (bins), "x" (one a bin of the whole frame, nan outside), "seen", "off"}], all
    that were read, `seen` their share of bins with paint, `off` the median distance from the reader's line."""
    yy = np.arange(y[0] - BIN / 2 + DY / 2, y[-1] + BIN / 2, DY)
    xx = np.arange(-ACROSS, ACROSS + DX / 2, DX)
    Y, X = np.meshgrid(yy, xx, indexing="ij")
    px, py = st.at(Y.ravel(), X.ravel())
    S = photo.at(px.reshape(Y.shape), py.reshape(Y.shape))
    if S is None:
        raise SystemExit("lane_trace: a tile of the photo is not held")
    B, out = bins(paint_over(S)), []
    for kind, colour, q in chained(st.lines):
        q = np.asarray(q)
        k = np.flatnonzero((y >= q[0, 0]) & (y <= q[-1, 0]))
        if len(k) < 4:
            continue
        said = np.interp(y[k], q[:, 0], q[:, 1])
        x, see = trace(B[k], said)
        fine = smooth(x, see, LAM_PAINT)
        full = np.full(len(y), np.nan)
        full[k] = fine
        out.append({"kind": kind, "colour": colour, "from": int(k[0]), "to": int(k[-1]), "x": full, "read": said, "see": see,
                    "seen": float((see > 0.35).mean()), "off": float(np.median(np.abs(fine - said)))})
    return out


def structure(st, y, lines):
    """The cuts as pieces of the street with one set of strips: [(first bin, last bin, strips at each end row)], the change between two
    cuts where a line begins or ends between them, else half way."""
    rows, out, first = st.rows, [], 0
    groups = [[rows[0]]]
    for a, b in zip(rows, rows[1:]):
        if [s[:2] for s in a[1]] == [s[:2] for s in b[1]]:
            groups[-1].append(b)
        else:
            groups.append([b])
    for k, g in enumerate(groups):
        last = len(y) - 1
        if k + 1 < len(groups):
            lo, hi = g[-1][0], groups[k + 1][0][0]
            ends = [y[ln[w]] for ln in lines if ln["seen"] >= SEEN for w in ("from", "to") if lo < y[ln[w]] < hi and 0 < ln[w] < len(y) - 1]
            more = len(groups[k + 1][0][1]) >= len(g[0][1])
            at = (min if more else max)(ends) if ends else (lo + hi) / 2
            last = int(np.clip(np.searchsorted(y, at), first + 1, len(y) - 2))
        out.append((first, last, g))
        first = last
    return out


def followed(kerbs, said, at, near):
    """A kerb along the street, a place a bin (None where there is none): from the cuts (`at`, their bins), where it is the
    rim within `near` m of the reader's place, on to the next bin's nearest within JUMP m. So it is the kerb he saw also where
    a bend carries it away from the straight line between two cuts; at a side street's mouth it is lost and taken up again."""
    out = [None] * len(said)
    for a in at:
        for way in (1, -1):
            v, i = said[a], a
            reach = near
            while 0 <= i < len(said):
                c = min(kerbs[i], key=lambda u: abs(u - v), default=None)   # noqa: B023
                if c is not None and abs(c - v) <= reach:
                    if out[i] is None or abs(c - said[i]) < abs(out[i] - said[i]):
                        out[i] = c
                    v, reach = c, JUMP
                elif i == a or abs(i - a) > MOUTH:
                    break
                i += way
    return out


def edges(st, y, piece, lines, kerbs, tracks):
    """The strips' edges over one piece: (places [edge, bin], what gives them [edge, bin]). The edges keep their order."""
    a, b, rows = piece
    k = np.arange(a, b + 1)
    ry = [r[0] for r in rows]
    strips = rows[0][1]
    X, by = [], []
    for e in range(len(strips) + 1):
        said = np.interp(y[k], ry, [r[1][e][2] if e < len(strips) else r[1][-1][3] for r in rows])
        left, right = (strips[e - 1] if e else ["out"]), (strips[e] if e < len(strips) else ["out"])
        kinds = (left[0], right[0])
        raised = any(v in RAISED for v in kinds)
        cut = (not e and right[4] == "cut") or (e == len(strips) and left[4] == "cut")
        x, w, src = said.copy(), np.full(len(k), WEAK), ["guess"] * len(k)
        rim = [None] * len(k) if cut else followed([kerbs[q] for q in k], said, [int(np.clip(np.searchsorted(y[k], v), 0, len(k) - 1)) for v in ry],
                                                     NEAR_SIDE if e in (0, len(strips)) else NEAR)
        for i, q in enumerate(k):
            near = {"kerb": None if rim[i] is None else (0.0, rim[i])}
            if not (raised and left[0] not in LANES and right[0] not in LANES):
                got = [(abs(ln["x"][q] - said[i]), ln["x"][q]) for ln in lines if ln["seen"] >= SEEN and not np.isnan(ln["x"][q])]
                near["paint"] = min(got) if got else None
            if "tram" in kinds:
                got = [(abs(t + s * TRAM_HALF - said[i]), t + s * TRAM_HALF) for t in tracks[q] for s in (-1, 1)]
                near["rails"] = min(got) if got else None
            for what in ("kerb", "paint", "rails") if raised else ("paint", "kerb", "rails"):
                if near.get(what) and near[what][0] < NEAR:
                    x[i], w[i], src[i] = near[what][1], 1.0, what
                    break
        X.append(smooth(x, w, LAM_EDGE) if (w > WEAK).mean() < 1 or len(set(src)) > 1 else smooth(x, w, 2.0))
        by.append(src)
    X = np.maximum.accumulate(np.asarray(X), axis=0)
    return X, by


def held_in(X, by, kerbs, k):
    """An edge the kerb gives lies on the road's side of it: where smoothing cut a corner over the kerb, back onto it."""
    for e in range(len(X)):
        outer = -1 if e < len(X) / 2 else 1
        for i, q in enumerate(k):
            v = min(kerbs[q], key=lambda c: abs(c - X[e, i]), default=None)
            if by[e][i] == "kerb" and abs(v - X[e, i]) < NEAR and (X[e, i] - v) * outer > 0:
                X[e, i] = v
    return X


def lanes_of(st, y, lines, kerbs, tracks, road):
    """The lanes: [{"kind", "dir", "on", "a" (first bin), "left", "right", "sl", "sr"}], each as long as its strip goes on
    from piece to piece. Over the TAPER m before a change every edge comes over to where the next piece has it: a strip that
    ends closes between the two beside it, one that begins opens there; where one takes another's place (an island
    ends and a lane begins) both stand as they are."""
    st.rows = [r for k, r in enumerate(st.rows) if not k or not past(st, r)] if not past(st, st.rows[0]) else st.rows
    pieces = structure(st, y, lines)
    got = [(p, *edges(st, y, p, lines, kerbs, tracks)) for p in pieces]
    got = [(p, held_in(X, by, kerbs, np.arange(p[0], p[1] + 1)), by) for p, X, by in got]
    lanes, going = [], {}
    for n, ((a, b, rows), X, by) in enumerate(got):
        strips = rows[0][1]
        L, R = X[:-1].copy(), X[1:].copy()
        on = match(rows[-1][1], got[n + 1][0][2][0][1]) if n + 1 < len(got) else {}
        began = {}
        if n + 1 < len(got):
            m, Z = min(int(TAPER / BIN), X.shape[1]), got[n + 1][1]
            t = np.linspace(0, 1, m)
            t = t * t * (3 - 2 * t)
            to = lambda v, z: v.__setitem__(slice(-m, None), v[-m:] + (z - v[-1]) * t)   # noqa: E731, B023
            for i, j in on.items():
                to(L[i], Z[j, 0]), to(R[i], Z[j + 1, 0])
            ends = [(-1, -1), *sorted(on.items()), (len(strips), len(Z) - 1)]
            for (i0, j0), (i1, j1) in zip(ends, ends[1:]):
                old, new = range(i0 + 1, i1), range(j0 + 1, j1)
                lo, hi = Z[j0 + 1, 0], Z[j1, 0]       # (the room between the two that go on, or up to the street's side)
                f = (X[i0 + 1:i1 + 1, -1] - X[i0 + 1, -1]) / max(X[i1, -1] - X[i0 + 1, -1], 0.01)
                for i in old:    # (it closes, or gives its room to what takes its place)
                    to(L[i], lo + f[i - i0 - 1] * (hi - lo)), to(R[i], lo + f[i - i0] * (hi - lo))
                if new and not old:
                    a0 = R[i0, -m:] if i0 >= 0 else X[0, -m:] + (lo - X[0, -1]) * t
                    a1 = L[i1, -m:] if i1 < len(strips) else X[-1, -m:] + (hi - X[-1, -1]) * t
                    f = (Z[j0 + 1:j1 + 1, 0] - lo) / max(hi - lo, 0.01)
                    for j in new:
                        began[j] = (a0 + f[j - j0 - 1] * (a1 - a0), a0 + f[j - j0] * (a1 - a0), b - m + 1)
        now = {}
        for s, strip in enumerate(strips):
            if strip[0] not in LANES or strip[4] == "cut":     # (what goes on beyond the picture's side is not seen whole: no lane)
                continue
            lane = going.get(s)
            if lane is None:
                lane = {"kind": LANES[strip[0]], "dir": strip[1], "a": a, "left": [], "right": [], "sl": [], "sr": [], "on": [], "new": n > 0}
                lanes.append(lane)
            else:   # (the last bin of a piece is the first of the next)
                for f in ("left", "right", "sl", "sr", "on"):
                    lane[f].pop()
            lane["left"] += L[s].tolist()
            lane["right"] += R[s].tolist()
            lane["sl"] += by[s]
            lane["sr"] += by[s + 1]
            lane["on"] += [int(strip[0] == "rails")] * L.shape[1]
            if s in on:
                now[on[s]] = lane
        if n + 1 < len(got):
            for j, (l0, r0, first) in began.items():
                strip = got[n + 1][0][2][0][1][j]
                if strip[0] in LANES and strip[4] != "cut":
                    now[j] = {"kind": LANES[strip[0]], "dir": strip[1], "a": first, "left": l0.tolist(), "right": r0.tolist(), "new": True,
                              "sl": ["guess"] * len(l0), "sr": ["guess"] * len(l0), "on": [0] * len(l0)}
                    lanes.append(now[j])
        going = now
    lanes = [clear_of(opened(on_road(r, st, y, kerbs, road)), st, y, lines) for r in lanes]
    return [r for r in (begun(r, len(y)) for r in (stopped(r, st, y) for r in lanes) if r) if r]


def on_road(r, st, y, kerbs, road):
    """A lane whose middle lies on the road reaches to the road's rim on either side and not past it (in place)."""
    import shapely
    k = np.arange(r["a"], r["a"] + len(r["left"]))
    mid = (np.asarray(r["left"]) + np.asarray(r["right"])) / 2
    ok = shapely.contains_xy(road, *st.at(y[k], mid))
    for i, q in enumerate(k):
        for v in kerbs[q] if ok[i] else ():
            if r["left"][i] < v < mid[i]:
                r["left"][i], r["sl"][i] = v, "kerb"
            elif mid[i] < v < r["right"][i]:
                r["right"][i], r["sr"][i] = v, "kerb"
    return r


def opened(r):
    """An edge the kerb gives goes out no faster than SPREAD (in place): a side street's mouth does not widen the lane."""
    k = np.arange(len(r["left"]))
    for f, by, out in (("left", "sl", -1), ("right", "sr", 1)):
        x = np.asarray(r[f]) * out
        least = (x[None, :] + np.abs(k[:, None] - k[None, :]) * BIN * SPREAD).min(1)
        r[f] = [float(v * out) if src == "kerb" else old for v, src, old in zip(least, r[by], r[f])]
    return r


def clear_of(r, st, y, lines):
    """A lane beside a painted or kerbed island that stands in it (the reader's marks) goes round it (in place): along the line painted
    about it where one was traced, else along its side, coming over by SPREAD before and after. It keeps BEGIN m."""
    if r["kind"] not in ("drive", "bus"):
        return r
    k = np.arange(r["a"], r["a"] + len(r["left"]))
    L, R = np.asarray(r["left"]), np.asarray(r["right"])
    push = {"left": np.zeros(len(k)), "right": np.zeros(len(k))}
    for a, b, x0, x1 in st.blocks:
        i = np.flatnonzero((y[k] >= a) & (y[k] <= b))
        if len(i) < 2:
            continue
        for f, edge, lo, hi, way in (("left", L[i], x0, x1, 1), ("right", -R[i], -x1, -x0, -1)):   # (mirrored: as if on the left)
            near = np.median(edge)
            if not (lo < near + NEAR and near + 0.15 < hi < np.median(R[i] - L[i]) / 2 + near):
                continue
            far = np.full(len(i), hi)
            for ln in lines:
                v = ln["x"][k[i]] * way
                ok = ~np.isnan(v) & (v < hi + 0.3)
                if ln["seen"] >= SEEN and ok.mean() > 0.5 and np.max(v[ok] - edge[ok]) > 0.4 and np.median(v[ok]) > lo - 0.3:
                    far = np.where(ok, v, far)
                    break
            push[f][i] = np.maximum(push[f][i], far - edge)
    gap = np.abs(np.arange(len(k))[:, None] - np.arange(len(k))[None, :]) * BIN * SPREAD
    for f, way in (("left", 1), ("right", -1)):
        if push[f].any():
            room = np.maximum(np.asarray(r["right"]) - np.asarray(r["left"]) - BEGIN, 0)
            by = np.minimum((push[f][None, :] - gap).max(1).clip(0), room)
            r[f] = (np.asarray(r[f]) + way * by).tolist()
            r["s" + f[0]] = ["island" if v > 0 else old for v, old in zip(by, r["s" + f[0]])]
    return r


def past(st, row):
    """Whether a cut lies past the stop line of a lane in it: in the junction, where the lanes are no longer the street's."""
    return any(way == s[1] and abs((a + b) / 2 - (st.length if way == 1 else 0)) <= LAST and (row[0] - (a + b) / 2) * way > 0 and x0 < (s[2] + s[3]) / 2 < x1
               for a, b, x0, x1, way in st.stops for s in row[1] if s[0] in ("drive", "bus", "rails"))


def stopped(r, st, y):
    """A lane whose way ends at a stop line within LAST m of the frame's end, up to it; None where nothing is left."""
    at = np.arange(r["a"], r["a"] + len(r["left"]))
    for s0, s1, x0, x1, way in st.stops:
        m = (s0 + s1) / 2
        end = st.length if r["dir"] == 1 else 0
        if way != r["dir"] or abs(m - end) > LAST:
            continue
        k = int(np.argmin(np.abs(y[at] - m)))
        mid = (r["left"][k] + r["right"][k]) / 2
        if s1 - s0 > ASLANT:       # (a line across lanes that bend: square to them, so each has its own place on it)
            a, b = max(k - 10, 0), min(k + 10, len(at) - 1)
            lean = r["left"][b] + r["right"][b] - r["left"][a] - r["right"][a]
            part = float(np.clip((mid - x0) / (x1 - x0), 0, 1))
            m = s0 + (1 - part if lean > 0 else part) * (s1 - s0)
            k = int(np.argmin(np.abs(y[at] - m)))
        if abs(y[at[k]] - m) < 1 and x0 - 0.3 < mid < x1 + 0.3:
            keep = y[at] <= m if r["dir"] == 1 else y[at] >= m
            if keep.sum() < 4:
                return None
            i = np.flatnonzero(keep)
            return {**r, "a": r["a"] + int(i[0]), **{f: r[f][i[0]:i[-1] + 1] for f in ("left", "right", "sl", "sr", "on")}}
    return r


def begun(r, n):
    """A lane that begins or ends inside the frame, from the bin on where it is BEGIN m wide (parking and cycle strips as
    they are); None where it never is."""
    w = np.asarray(r["right"]) - np.asarray(r["left"])
    ok = np.flatnonzero(w >= (BEGIN if r["kind"] in ("drive", "bus") else 0.6))
    if len(ok) < 4:
        return None
    a, b = ok[0] if r["new"] else 0, (ok[-1] if r["a"] + len(w) < n else len(w) - 1) + 1
    return {**r, "a": r["a"] + int(a), **{k: r[k][a:b] for k in ("left", "right", "sl", "sr", "on")}}


def record(st, y, lane, number, tracks):
    """A lane as tools/lane_ribbons.py reads one; on the rails its driven line is the track's axis."""
    k = np.arange(lane["a"], lane["a"] + len(lane["left"]))
    left, right = np.asarray(lane["left"]), np.asarray(lane["right"])
    mid = (left + right) / 2
    if any(lane["on"]):
        axis = [min(tracks[q], key=lambda t: abs(t - m), default=None) for q, m in zip(k, mid)]
        w = [float(o and t is not None and lo < t < hi) for o, t, lo, hi in zip(lane["on"], axis, left, right)]
        mid = smooth([m if not v else t for m, t, v in zip(mid, axis, w)], np.maximum(w, 0.2), 20.0)
    xy = lambda v: np.round(np.stack(st.at(y[k], v), axis=1), 2).tolist()   # noqa: E731
    return {"ln": number, "edge": None, "kind": lane["kind"], "dir": lane["dir"], "i": 0, "level": 0, "on": lane["on"],
            "mid": xy(mid), "left": xy(left), "right": xy(right), "sl": lane["sl"], "sr": lane["sr"]}


# -- a turn ------------------------------------------------------------------------------------------------------------------

def spline(q, n):
    """`n` points evenly along a cubic through the points q."""
    from scipy.interpolate import CubicSpline
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    c = CubicSpline(cum, q, bc_type="natural")
    fine = c(np.linspace(0, cum[-1], 4 * n))
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(fine, axis=0).T))])
    return np.stack([np.interp(np.linspace(0, s[-1], n), s, fine[:, j]) for j in (0, 1)], axis=1)


def outline(q, car=CAR):
    """Points round a car at each of a way's points, its middle on it and lying along it: [point, place round it, 2]."""
    n = lr.normals(q)
    t = np.stack([-n[:, 1], n[:, 0]], axis=1)
    u = [(a, b) for a in np.linspace(-1, 1, 13) for b in (-1, 1)] + [(-1, 0), (1, 0)]
    return np.stack([q + t * a * car[0] / 2 + n * b * car[1] / 2 for a, b in u], axis=1)


class Room:
    """How far each place lies inside a shape (m; negative outside), by a grid of G m."""
    G = 0.05

    def __init__(self, shape, box):
        import shapely
        from scipy.ndimage import distance_transform_edt
        self.x0, self.y0 = box[:2]
        xs, ys = np.arange(box[0], box[2], self.G), np.arange(box[1], box[3], self.G)
        shapely.prepare(shape)
        X, Y = np.meshgrid(xs, ys)
        m = shapely.contains_xy(shape, X, Y)
        # (from a cell to the nearest one on the other side: the rim lies half a cell before it)
        self.d = np.where(m, distance_transform_edt(m) - 0.5, 0.5 - distance_transform_edt(~m)) * self.G

    def at(self, q):
        from scipy.ndimage import map_coordinates
        q = np.asarray(q)
        p = np.stack([(q[..., 1] - self.y0) / self.G, (q[..., 0] - self.x0) / self.G])
        return map_coordinates(self.d, p.reshape(2, -1), order=1, mode="nearest").reshape(q.shape[:-1])


def turn(before, after, road, mine, keep=KEEP, knots=9):
    """A car's way from the line `before` (driven to its end) over to the line `after`: its first and last points lie on
    them with their headings, the `knots` between are free. Least: how its bend changes along it and, far heavier, every part of the
    car nearer the rim of `road` than `keep`, or outside `mine` (the ground that is this turn's: its two lanes and the
    junction). Returns the points every BIN m and what the way costs."""
    from scipy.optimize import least_squares
    a, b = np.asarray(before), np.asarray(after)
    ua, ub = (a[-1] - a[-4]) / np.hypot(*(a[-1] - a[-4])), (b[3] - b[0]) / np.hypot(*(b[3] - b[0]))
    d = float(np.hypot(*(b[0] - a[-1])))
    t = np.linspace(0, 1, knots + 2)[1:-1, None]
    P = [a[-1], a[-1] + ua * d * 0.45, b[0] - ub * d * 0.45, b[0]]
    q0 = (1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3]
    head, tail = np.stack([a[-1] - ua * 2, a[-1]]), np.stack([b[0], b[0] + ub * 2])
    n = max(20, int(d * 1.2 / BIN))

    def way(v):
        return spline(np.concatenate([head, v.reshape(-1, 2), tail]), n)

    def cost(v):
        q = way(v)
        ds = np.hypot(*np.diff(q, axis=0).T).mean()
        h = np.unwrap(np.arctan2(*np.diff(q, axis=0).T[::-1]))
        k = np.diff(h) / ds
        body = outline(q)
        even = np.diff(np.hypot(*np.diff(np.concatenate([a[-1:], v.reshape(-1, 2), b[:1]]), axis=0).T))
        return np.concatenate([np.diff(k) / ds * 40 * math.sqrt(ds), k * 6 * math.sqrt(ds), even * 2,
                               np.minimum(road.at(body) - keep, 0).ravel() * 15, np.minimum(mine.at(body), 0).ravel() * 10])
    got = least_squares(cost, q0.ravel(), method="trf", max_nfev=40)
    return way(got.x), float(got.cost)


def turns(place, lanes, road, number):
    """The place's turns as paths, the inner one first; each keeps clear of the ones before."""
    import shapely
    out, taken = [], []
    shapes = [lr.ribbon(r) for r in lanes]
    for x0, y0, x1, y1 in place.get("turns", ()):
        pick = [min(range(len(lanes)), key=lambda i: shapes[i].distance(shapely.Point(p)) + 0.01 * abs(
            shapely.LineString(lanes[i]["mid"]).distance(shapely.Point(p))) + 99 * (lanes[i]["kind"] not in ("drive", "bus"))) for p in ((x0, y0), (x1, y1))]
        mids = []
        for i, p, end in zip(pick, ((x0, y0), (x1, y1)), (True, False)):
            q = np.asarray(lanes[i]["mid"])[::lanes[i]["dir"] or 1]
            k = int(np.argmin(np.hypot(*(q - p).T)))
            mids.append(q[:max(k, 4) + 1] if end else q[min(k, len(q) - 5):])
        box = (min(x0, x1) - 30, min(y0, y1) - 30, max(x0, x1) + 30, max(y0, y1) + 30)
        ground = shapely.box(*box).intersection(road)
        for g in taken:
            ground = ground.difference(g)
        others = shapely.union_all([shapes[i] for i in range(len(lanes)) if i not in pick and lanes[i]["kind"] != "parking"] or [shapely.Point()])
        free, mine = Room(ground, box), Room(ground.difference(others), box)
        best = None
        for back in range(0, 5, 2):        # (the lane's own paint leads to its stop line: the turn begins there, hardly before)
            for on in range(0, 9, 4):
                a, b = mids[0][:len(mids[0]) - int(back / BIN)], mids[1][int(on / BIN):]
                if len(a) > 4 and len(b) > 4:
                    w, c = turn(a, b, free, mine)
                    if best is None or c < 0.9 * best[0]:
                        best = (c, w, a, b)
        _, q, *mids = best
        taken.append(lr.swept(q))
        n = lr.normals(q) * lr.CAR_HALF
        xy = lambda v: np.round(v, 2).tolist()   # noqa: E731
        out.append({"list": "connectors", "i": number + len(out), "a": lanes[pick[0]]["ln"], "b": lanes[pick[1]]["ln"], "kind": "drive", "dir": 1, "level": 0,
                    "mid": xy(q), "left": xy(q - n), "right": xy(q + n)})
        for i, m, end in zip(pick, mids, (True, False)):   # (the lane ends where its turn begins)
            cut(lanes[i], m[-1] if end else m[0], end)
            shapes[i] = lr.ribbon(lanes[i])
    return out


def cut(lane, at, end):
    """Ends a lane (begins it, where not `end`) at the point, as its cars drive."""
    q = np.asarray(lane["mid"])
    k = int(np.argmin(np.hypot(*(q - at).T)))
    keep = slice(0, k + 1) if end == (lane["dir"] >= 0) else slice(k, None)
    for f in ("mid", "left", "right", "sl", "sr", "on"):
        lane[f] = lane[f][keep]


def named(name, pics):
    """A picture by a place's word for it: its id, `id@from:to` for a part of it (m), `~` before it for its other way round."""
    key, _, span = name.lstrip("~").partition("@")
    p = pics[key]
    if span:
        p = part(p, *map(float, span.split(":")))
    return flipped(p) if name.startswith("~") else p


def build(place, pics, sv, photo):
    """A place's lanes: (its record, the place with its region, what was seen of each line)."""
    groups = place["pictures"] if isinstance(place["pictures"][0], list) else [place["pictures"]]
    lanes, seen, rings = [], [], []
    for ids in groups:
        st = Street([named(i, pics) for i in ids])
        y = np.arange(0, st.length + BIN / 2, BIN)
        near = st.at(y, np.zeros(len(y)))
        box = (float(near[0].min()) - 60, float(near[1].min()) - 60, float(near[0].max()) + 60, float(near[1].max()) + 60)
        road, _ = sv.road(box)
        kerbs, tracks = crossings(st, y, road), tracks_across(st, y, sv.tracks)
        lines = paint(st, photo, y)
        for r in lanes_of(st, y, lines, kerbs, tracks, road):
            lanes.append(record(st, y, r, len(lanes), tracks))
        seen += [{"kind": r["kind"], "colour": r["colour"], "m": round((r["to"] - r["from"]) * BIN, 1), "seen": round(r["seen"], 2),
                  "off m": round(r["off"], 2), "most off m": round(float(np.nanmax(np.abs(r["x"][r["from"]:r["to"] + 1] - r["read"]))), 2)} for r in lines]
        lo = max((r[1][0][3] for r in st.rows if r[1][0][4] == "cut"), default=min(r[1][0][2] for r in st.rows) - 2)
        hi = min((r[1][-1][2] for r in st.rows if r[1][-1][4] == "cut"), default=max(r[1][-1][3] for r in st.rows) + 2)
        rings.append([*zip(*st.at(y, np.full(len(y), lo))), *list(zip(*st.at(y, np.full(len(y), hi))))[::-1]])
    import shapely
    region = shapely.union_all([shapely.Polygon(r).buffer(0) for r in rings])
    x0, y0, x1, y1 = region.bounds
    place = {"at": [round((x0 + x1) / 2, 1), round((y0 + y1) / 2, 1)], "half": round(max(x1 - x0, y1 - y0) / 2 + 3, 1), **place}
    place["region"] = np.round(np.asarray((region if region.geom_type == "Polygon" else region.convex_hull).exterior.coords), 2).tolist()
    (cx, cy), far = place["at"], place["half"] + 40
    paths = turns(place, lanes, sv.road((cx - far, cy - far, cx + far, cy + far))[0], 0)
    return {"build": "kerb and traced paint", "lanes": lanes, "paths": paths}, place, seen


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--readings", required=True, help="raw/street-reading/readings.json.gz of #1497's branch")
    ap.add_argument("--places", required=True)
    ap.add_argument("--only")
    ap.add_argument("--flight", default="leafoff")
    ap.add_argument("--out", default=os.path.join(ROOT, "reports", "lane-trace"))
    a = ap.parse_args(argv)
    import lane_marks
    with gzip.open(a.readings, "rt", encoding="utf-8") as f:
        pics = {p["id"]: p for p in json.load(f)["pictures"]}
    with open(a.places, encoding="utf-8") as f:
        places = [p for p in json.load(f) if not a.only or p["slug"] in a.only.split(",")]
    sv, photo = lr.survey(), lane_marks.Photo(a.flight, fetch=False)
    lanes, out, seen = {}, [], {}
    for p in places:
        lanes[p["slug"]], where, seen[p["slug"]] = build(p, pics, sv, photo)
        out.append(where)
        s = seen[p["slug"]]
        print(f"lane_trace: {p['slug']}: {len(lanes[p['slug']]['lanes'])} lanes, {len(lanes[p['slug']]['paths'])} turns; {sum(r['seen'] >= SEEN for r in s)} of {len(s)} "
              f"read lines traced, {np.median([r['off m'] for r in s] or [0]):.2f} m from where they were read (median)")
    os.makedirs(a.out, exist_ok=True)
    for name, doc in (("lanes", lanes), ("places", out), ("trace", seen)):
        with open(os.path.join(a.out, f"{name}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
