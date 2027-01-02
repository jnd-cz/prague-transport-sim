# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tracks' frame, one for the whole net: whose bed a place is and where on that track, (d, s) m across and along (#1407).

    python -P -E tools/track_frame.py             # writes data/city.trackframe.json, a step of the rebuild after edge_beds
    python -P -E tools/track_frame.py --check     # nothing written: the runs, and how much of the net follows a longer one

The bed's pattern (setts, a panel's joints, sleepers) follows the track, so each vertex of a bed needs its place in the
track's frame. The rule is the prototype's (src/trackSurface.js TrackFrame, which it replaces once every tile holds the
result; docs/decisions/2026-12-23-track-surface.md):

- **Runs.** The edges are joined at the nodes, each with the one that goes on straightest (their ways read AHEAD m from the
  node, the cosine under -STRAIGHT). A run that comes to lie beside what it has been over is parted there. The longest is run 0.
- **s** runs on through a run's nodes. Where a longer run lies within BESIDE m and goes the same way or the opposite
  (cosine over ALONG), the track takes the nearest such run's s where the two beds meet, moved by whole periods of its own
  rows. Where it runs the other way both d and s are turned, so (d, s) is always (x, y) turned and never mirrored. Between two such stretches the
  correction changes evenly, by at most SLEW m a metre.
- **Whose a place is** (Frame.near): within HOLD m of a longer run's line that run's, else the nearest track's.
- **In a junction's area** (Frame.field): the rows between a track's rails are its own, between two tracks the longer run's,
  past the outer track that track's; and the two rails nearest to a place (Frame.rails), along which the page lays a course of stones.

Edges and runs that tie go by where they lie (tools/ties.py), never by their number: the same net in another order has
the same frame. `order="file"` takes the numbers, as the page's prototype does: only to compare the two.

data/city.trackframe.json: {format, graph, unit, run, dir, ph, junction: per edge its run (run_names(): one number a run, the longer the
lower), 1 or -1 (its s and left as drawn, or turned),
the s of each of its points in `unit` m, and [[from, to] m] of its setts laid as a junction's; areas: the junctions' setts as whole
areas (tools/junction_setts.py, by the styles and the orthophoto's kept readings), [{p: the outline, h: [holes]}]}. The ground's build reads it (tools/track_pattern.py). The page never does.
"""
import argparse
import json
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import ties  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "city.trackframe.json"
OUT = os.path.join(ROOT, "data", NAME)
FORMAT = 1
UNIT = 1e-4      # m: the file's s
HOLE = 0.05      # m2: a gap in a junction's area smaller than this is filled

AHEAD = 8.0      # m from a node at which an edge's way is read: at a switch's tip the two ways are still one
STRAIGHT = 0.8   # two edges go on into each other where their ways' cosine is under minus this
BESIDE = 4.6     # m: a track this near a longer run and going its way takes its s
ALONG = 0.95     # the cosine from which two tracks go one way
ABREAST = 0.5    # m past a longer run's end a point may lie and still be beside it
APART = 2.0      # m: nearer than this a run is not beside itself, but the same track
HOLD = 1.05      # m: this far from its line a longer run's rows go before another track's (its rail and the course beside it)
SLEW = 0.25      # the most a run's s may gain or lose on its length (a curve of 20 m: the outer track is 0.16 longer)
AROUND = 2       # segments each way of the nearest that a place may lie by
RAIL = 0.72      # m: a rail's middle from its track's line
ONE_RAIL = 0.03  # m: two tracks' rails this near are one yet
RAILS_NEAR = 3.0  # m: a track farther than this gives a place no rail
FIELD = 8.0      # m from a track its rows may reach in a junction
SAME_WAY = 0.3   # the cosine from which a farther run lies behind a nearer one, seen from a place in a junction
OWN = 6.0        # m: a bed reaches less than this from its track
# m between a bed's rows (tools/track_textures.py LAYERS; tools/test_track_textures.py holds the page's copy to it)
PERIOD = {"panels": 6.0, "ballast": 4 / 6, "setts": 4 / 22}
PERIOD_JUNCTION, PERIOD_ELSE = 4 / 21, 4.0
WHOLE = 12.0     # m: a whole number of every period, by which s may be moved and nothing drawn changes
JUNCTION = ("junction", "surface")  # the reasons (data/city.styles.json) for which setts are a junction's


def norm(x, y):
    """The length of (x, y): a square root of products, the same to the last bit on every machine (np.hypot is not, #1618)."""
    return np.sqrt(x * x + y * y)


def edge_length(p):
    d = np.diff(p, axis=0)
    return np.concatenate([[0.0], np.cumsum(norm(d[:, 0], d[:, 1]))])


def period(styles, s):
    """m between the bed's rows at s m along an edge of these styles."""
    r = next((q for q in styles if q[0] <= s <= q[1]), None)
    if r is None:
        return PERIOD_ELSE
    if r[2] == "setts" and len(r) > 3 and r[3] in JUNCTION:
        return PERIOD_JUNCTION
    return PERIOD.get(r[2], PERIOD_ELSE)


class Segments:
    """The tracks' segments and which of them lie near a place. edges: [(n, 2) points]; numbers: the edges' numbers."""

    def __init__(self, edges):
        n = [len(p) - 1 for p in edges]
        self.edge = np.repeat(np.arange(len(edges)), n)
        self.first = np.concatenate([[0], np.cumsum(n)])          # (edge e's segments: first[e] to first[e + 1])
        self.seg = np.arange(len(self.edge)) - self.first[self.edge]
        self.a = np.concatenate([p[:-1] for p in edges]) if edges else np.zeros((0, 2))
        self.b = np.concatenate([p[1:] for p in edges]) if edges else np.zeros((0, 2))
        self.v = self.b - self.a
        self.l2 = np.maximum((self.v ** 2).sum(1), 1e-9)
        self.l = np.sqrt(self.l2)
        self.tree = shapely.STRtree(shapely.linestrings(np.stack([self.a, self.b], 1))) if len(self.a) else None
        self.rank = ties.segments(self.a, self.b) if len(self.a) else np.zeros(0, int)

    def pairs(self, x, y, reach):
        """(point, segment, m apart, 0-1 along the segment) of every segment within `reach` m of each point, by point."""
        if self.tree is None or not len(x):
            return np.zeros(0, int), np.zeros(0, int), np.zeros(0), np.zeros(0)
        i, k = self.tree.query(shapely.points(x, y), predicate="dwithin", distance=reach + 1e-6)
        d, t = self.off(k, x[i], y[i])
        keep = d <= reach
        i, k, d, t = i[keep], k[keep], d[keep], t[keep]
        o = np.lexsort((self.rank[k], i))
        return i[o], k[o], d[o], t[o]

    def nearest(self, x, y, reach, least=0.0, tree=None, of=None):
        """pairs() with each point's nearest segments alone (all that tie), and every one within `least` m. tree, of: a tree of some of the segments,
        and their numbers."""
        tree = self.tree if tree is None else tree
        none = np.zeros(0, int), np.zeros(0, int), np.zeros(0), np.zeros(0)
        if tree is None or not len(x):
            return none
        P = shapely.points(x, y)
        (i, _), d = tree.query_nearest(P, max_distance=reach + 1e-6, all_matches=False, return_distance=True)
        if not len(i):
            return none
        # (asked again a little farther: what ties at a node is told by rank, not by the last bit)
        j, k = tree.query(P[i], predicate="dwithin", distance=np.maximum(d, least) + 1e-6)
        i, k = i[j], k if of is None else of[k]
        d, t = self.off(k, x[i], y[i])
        keep = d <= reach
        i, k, d, t = i[keep], k[keep], d[keep], t[keep]
        o = np.lexsort((self.rank[k], i))
        return i[o], k[o], d[o], t[o]

    def off(self, k, x, y):
        t = np.clip(((x - self.a[k, 0]) * self.v[k, 0] + (y - self.a[k, 1]) * self.v[k, 1]) / self.l2[k], 0.0, 1.0)
        # (to the nm: at a node two edges are as near, and the last bit is no reason to take one of them)
        return np.round(norm(self.a[k, 0] + self.v[k, 0] * t - x, self.a[k, 1] + self.v[k, 1] * t - y), 9), t


def joined(E, ends, rank):
    """Each edge's two ends' mates: mate[e][k] = (the edge that goes on from e's end k, its end there) or None."""
    mate = [[None, None] for _ in E]
    at = {}
    for e, nodes in enumerate(ends):
        for k, n in enumerate(nodes):
            if n is not None:
                at.setdefault(n, []).append((e, k))

    def way(e, k):
        p, acc = E[e]["p"], E[e]["acc"]
        if k:
            far = np.flatnonzero(acc[-1] - acc >= AHEAD)
            i, o = (int(far[-1]) if len(far) else 0), len(p) - 1
        else:
            far = np.flatnonzero(acc >= AHEAD)
            i, o = (int(far[0]) if len(far) else len(p) - 1), 0
        d = p[i] - p[o]
        return d / (norm(d[0], d[1]) or 1.0)
    for n in sorted(at, key=str):
        here = sorted(at[n], key=lambda q: (rank[q[0]], q[1]))
        w = [way(*q) for q in here]
        pairs = [(round(float(w[i] @ w[j]), 9), i, j) for i in range(len(here)) for j in range(i) if here[i][0] != here[j][0]]
        for c, i, j in sorted(pairs):
            (e, k), (f, m) = here[i], here[j]
            if c > -STRAIGHT or mate[e][k] or mate[f][m]:
                continue
            mate[e][k], mate[f][m] = (f, m), (e, k)
    return mate


def beside_itself(E, S):
    """Per edge the edges that lie beside it and go its way: a run that has been over one of them is parted."""
    x, y, own, seg = [], [], [], []
    for e, q in enumerate(E):
        i = np.arange(0, len(q["p"]) - 1, 3)
        m = (q["p"][i] + q["p"][i + 1]) / 2
        x.append(m[:, 0]), y.append(m[:, 1]), own.append(np.full(len(i), e)), seg.append(S.first[e] + i)
    x, y, own, seg = (np.concatenate(v) if v else np.zeros(0) for v in (x, y, own, seg))
    i, k, d, t = S.pairs(x, y, BESIDE)
    c = np.abs((S.v[seg[i]] * S.v[k]).sum(1) / (S.l[seg[i]] * S.l[k])) if len(i) else np.zeros(0)
    keep = (d > APART) & (d < BESIDE) & (t > 0) & (t < 1) & (S.edge[k] != own[i]) & (c > ALONG)
    out = [set() for _ in E]
    for e, f in zip(own[i[keep]].tolist(), S.edge[k[keep]].tolist()):
        out[e].add(f)
    return out


def runs_of(E, mate, beside, rank):
    """The edges joined into runs, the longest first: [[(edge, 1 as drawn or -1), ...], ...]"""
    seen, runs = [False] * len(E), []

    def walk(at):   # (out of the edge at[0] by its end at[1])
        run = []
        while at and not seen[at[0]]:
            seen[at[0]] = True
            run.append((at[0], 1 if at[1] else -1))
            on = mate[at[0]][at[1]]
            at = on and (on[0], 1 - on[1])
        return run
    for e in np.argsort(rank, kind="stable").tolist():
        if seen[e]:
            continue
        run, before = walk((e, 1)), mate[e][0]
        if before and not seen[before[0]]:
            run = [(f, -d) for f, d in reversed(walk((before[0], 1 - before[1])))] + run
        part, over = [], set()
        for q in run:   # (parted where it comes to lie beside what it has been over)
            if beside[q[0]] & over:
                runs.append(part)
                part, over = [], set()
            part.append(q)
            over.add(q[0])
        runs.append(part)
    key = [(-round(sum(float(E[e]["acc"][-1]) for e, _ in r), 6), min(rank[e] for e, _ in r)) for r in runs]
    return [runs[i] for i in sorted(range(len(runs)), key=lambda i: key[i])]


def phase(E, S, run, r):
    """The s of a run's points into its edges (`ph`) and their direction (`dir`): its own length and a correction to the longer runs beside it."""
    e_, i_, u_, h_ = [], [], [], []
    u = 0.0
    for e, way in run:
        p, acc = E[e]["p"], E[e]["acc"]
        n = len(p)
        i = np.arange(n) if way > 0 else np.arange(n)[::-1]
        h = p[np.minimum(i + 1, n - 1)] - p[np.maximum(i - 1, 0)]
        h_.append(h * way / np.maximum(norm(h[:, 0], h[:, 1]), 1e-9)[:, None])
        e_.append(np.full(n, e)), i_.append(i), u_.append(u + (acc[i] if way > 0 else acc[-1] - acc[i]))
        u += float(acc[-1])
        E[e]["dir"] = way
    e_, i_, u_, h_ = (np.concatenate(v) for v in (e_, i_, u_, h_))
    n = len(e_)
    q, turn = np.full(n, np.nan), np.zeros(n)
    if r:
        q, turn = beside(E, S, np.array([E[e]["p"][i] for e, i in zip(e_.tolist(), i_.tolist())]), h_, r)
    way = -1 if turn.sum() < 0 else 1
    fix = np.full(n, np.nan)
    c = None
    for k in np.flatnonzero(np.isfinite(q)).tolist():
        # (where the other track's s runs the other way, turned: the rows' borders lie at the same places)
        d = (-q[k] if turn[k] * way < 0 else q[k]) - way * u_[k]
        if c is None:
            c = d
        else:
            P = period(E[e_[k]]["styles"], E[e_[k]]["acc"][i_[k]])
            c = d + P * np.floor((c - d) / P + 0.5)
        fix[k] = c
    # (between two stretches beside a longer run the correction changes evenly, elsewhere it stays)
    known = np.flatnonzero(np.isfinite(fix))
    if len(known):
        fix = np.where(np.isfinite(fix), fix, np.interp(u_, u_[known], fix[known]))
    else:
        fix = np.zeros(n)
    for k in range(1, n):
        m = SLEW * (u_[k] - u_[k - 1])
        fix[k] = max(fix[k - 1] - m, min(fix[k - 1] + m, fix[k]))
    ph = way * u_ + fix
    for e, i, v in zip(e_.tolist(), i_.tolist(), ph.tolist()):
        E[e]["ph"][i] = v
    if way < 0:
        for e, _ in run:
            E[e]["dir"] = -E[e]["dir"]


def beside(E, S, P, h, r):
    """Per point P of run r going the way h: (the nearest longer run's s where the two beds meet square to the track, 1 or -1
    by its direction against h), NaN and 0 where none goes beside it."""
    n = len(P)
    out, turn = np.full(n, np.nan), np.zeros(n)
    i, k, d, t = S.pairs(P[:, 0], P[:, 1], BESIDE)
    run = np.array([q["run"] for q in E])
    keep = run[S.edge[k]] < r
    i, k, d, t = i[keep], k[keep], d[keep], t[keep]
    c = (S.v[k] * h[i]).sum(1) / S.l[k]
    at = S.a[k] + S.v[k] * t[:, None] - P[i]     # (from the point to the other track)
    past = ((t == 0) | (t == 1)) & (np.abs((at * h[i]).sum(1)) > ABREAST)
    keep = (np.abs(c) >= ALONG) & ~past
    i, k, d, c, at = i[keep], k[keep], d[keep], c[keep], at[keep]
    f = ties.firsts(i, S.rank[k], d)
    i, k, d, c, at = i[f], k[f], d[f], c[f], at[f]
    side = np.where(-at[:, 0] * h[i, 1] + at[:, 1] * h[i, 0] > 0, 1.0, -1.0)
    m = side * np.minimum(d / 2, np.maximum(0.0, d - HOLD))
    way = np.array([q["dir"] for q in E])[S.edge[k]]
    out[i] = at_segments(S, k, P[i, 0] - h[i, 1] * m, P[i, 1] + h[i, 0] * m, *flat(E))[2]
    turn[i] = np.where(c * way > 0, 1.0, -1.0)
    return out, turn


def flat(E):
    """The edges' acc and ph per segment, at its start and its end."""
    join = lambda key, a: np.concatenate([q[key][:-1] if a else q[key][1:] for q in E]) if E else np.zeros(0)  # noqa: E731
    return join("acc", True), join("ph", True), join("ph", False)


def at_segments(S, k, x, y, acc0, ph0, ph1):
    """(m off the edge, + left as drawn; m along it as drawn; its s) of points by the segments AROUND the k-th of each. Past an edge's
    end the frame runs straight on."""
    n = len(k)
    best, out = np.full(n, np.inf), [np.zeros(n), np.zeros(n), np.zeros(n)]
    lo, hi = S.first[S.edge[k]], S.first[S.edge[k] + 1] - 1
    for o in range(-AROUND, AROUND + 1):
        j = k + o
        ok = (j >= lo) & (j <= hi)
        j = np.where(ok, j, k)
        vx, vy, ex, ey = S.v[j, 0], S.v[j, 1], x - S.a[j, 0], y - S.a[j, 1]
        t = (ex * vx + ey * vy) / S.l2[j]
        t = np.where((t < 0) & (j > lo), 0.0, t)
        t = np.where((t > 1) & (j < hi), 1.0, t)
        qx, qy = ex - vx * t, ey - vy * t
        d = np.round(norm(qx, qy), 9)
        m = ok & (d < best)
        best = np.where(m, d, best)
        for v, new in zip(out, (np.where(vx * qy - vy * qx >= 0, 1.0, -1.0) * d, acc0[j] + t * S.l[j], ph0[j] + t * (ph1[j] - ph0[j]))):
            v[m] = new[m]
    return out


def build(edges, ends, styles, order=None):
    """The frame of a net: [{p, acc, run, dir, ph, styles}] per edge. edges: each one's points [(x, y)]; ends: its two nodes (None: a
    loose end); styles: its [[from m, to m, style, why], ...]. order="file": ties by the edges' numbers (the module's text)."""
    E = []
    for p, st in zip(edges, styles):
        p = np.asarray(p, float).reshape(-1, 2)
        acc = edge_length(p)
        E.append({"p": p, "acc": acc, "run": -1, "dir": 1, "ph": acc.copy(), "styles": st or []})
    if not E:
        return E
    rank = np.arange(len(E)) if order == "file" else \
        ties.segments(np.array([q["p"][0] for q in E]), np.array([q["p"][-1] for q in E]), np.array([round(float(q["acc"][-1]), 6) for q in E]))
    S = Segments([q["p"] for q in E])
    runs = runs_of(E, joined(E, ends, rank), beside_itself(E, S), rank)
    for r, run in enumerate(runs):
        for e, _ in run:
            E[e]["run"] = r
    for r, run in enumerate(runs):
        phase(E, S, run, r)
    return E


def of_city(graph, styles, order=None):
    g = graph["edges"]
    return build([track_graph.edge_points(graph, e) for e in range(len(g["a"]))], list(zip(g["a"], g["b"])), styles, order)


def junction_parts(styles):
    return [[float(r[0]), float(r[1])] for r in styles if r[2] == "setts" and len(r) > 3 and r[3] in JUNCTION]


def run_names(E):
    """A number for each edge's run, in the runs' order (the longest first) and of the run's own length alone: with their places in that
    order, a track laid anywhere would name every shorter run anew and every tile of the city would be built again (tools/tile_keys.py)."""
    mm = {}
    for q in E:
        mm[q["run"]] = mm.get(q["run"], 0.0) + float(q["acc"][-1])
    name, last, same = {}, None, 0
    for r in sorted(mm):
        whole = int(mm[r] * 1000)
        same = same + 1 if whole == last else 0
        name[r], last = ((1 << 30) - whole) * 1000 + same, whole
    return [name[q["run"]] for q in E]


def document(graph, styles, areas=(), order=None):
    """The file (the module's text)."""
    E = of_city(graph, styles, order)
    ring = lambda r: [[round(float(x), 3), round(float(y), 3)] for x, y in np.asarray(r.coords)[:-1]]  # noqa: E731
    # (to a mm and whole: rounded one by one, outlines touched themselves and holes closed; a hole under HOLE is no hole)
    areas = [q for a in areas for q in shapely.get_parts(shapely.set_precision(a, 0.001)) if q.geom_type == "Polygon" and q.area > 1]
    return {"format": FORMAT, "graph": graph["build"], "unit": UNIT, "run": run_names(E), "dir": [q["dir"] for q in E],
            "ph": [np.round(q["ph"] / UNIT).astype(np.int64).tolist() for q in E],
            "junction": [junction_parts(q["styles"]) for q in E],
            "areas": [{"p": ring(a.exterior), "h": [ring(h) for h in a.interiors if shapely.Polygon(h).area >= HOLE]} for a in areas]}


class Frame:
    """The written frame, asked: whose a place is and where on that track. doc: document(); box (x0, y0, x1, y1): the edges that
    reach it are enough. Every question takes arrays and answers in arrays."""

    def __init__(self, graph, doc, box=None):
        if doc["format"] != FORMAT or doc["graph"] != graph["build"]:
            raise SystemExit(f"data/{NAME} is format {doc['format']} of graph {doc['graph']}, not {FORMAT} of {graph['build']}: tools/track_frame.py first")
        pts = [np.asarray(track_graph.edge_points(graph, e), float) for e in range(len(doc["run"]))]
        if box is not None:
            b = np.array([[*p.min(0), *p.max(0)] for p in pts]).reshape(-1, 4)
            use = np.flatnonzero((b[:, 0] <= box[2]) & (b[:, 2] >= box[0]) & (b[:, 1] <= box[3]) & (b[:, 3] >= box[1])).tolist()
        else:
            use = list(range(len(pts)))
        self.edges = np.array(use, int)     # (its edges' numbers in the graph)
        self.S = S = Segments([pts[e] for e in use])
        E = [{"acc": edge_length(pts[e]), "ph": np.asarray(doc["ph"][e], float) * doc["unit"]} for e in use]
        self.acc0, self.ph0, self.ph1 = flat(E)
        # (numbered 0, 1, ... within the box, in the same order)
        self.run = np.unique(np.array([doc["run"][e] for e in use], np.int64), return_inverse=True)[1].reshape(-1)[S.edge] if use else np.zeros(0, int)
        self.dir = np.array([doc["dir"][e] for e in use], float)[S.edge] if use else np.zeros(0)
        self.trees = {}     # (per run its own segments')
        self.junction = [doc["junction"][e] for e in use]
        self.in_junction = np.array([bool(q) for q in self.junction], bool)

    @classmethod
    def read(cls, root=ROOT, box=None):
        """(the frame, the junctions' areas that reach the box) of the checkout's files; (None, []) without them."""
        try:
            with open(os.path.join(root, "data", NAME), encoding="utf-8") as f:
                doc = json.load(f)
        except FileNotFoundError:
            return None, []
        with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
            graph = json.load(f)
        areas = [shapely.Polygon(a["p"], a["h"]) for a in doc["areas"]]
        return cls(graph, doc, box), [a for a in areas if box is None or a.intersects(shapely.box(*box))]

    def at(self, k, x, y):
        """(m off the segment's edge, m along it, its s): all as at_segments."""
        return at_segments(self.S, k, x, y, self.acc0, self.ph0, self.ph1)

    def near(self, x, y):
        """(each place's segment or -1, own): own = 2 x its run, + 1 in setts laid as a junction's, -1 with no track near."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        seg, own = np.full(len(x), -1), np.full(len(x), -1)
        i, k, d, _ = self.S.nearest(x, y, OWN, HOLD)
        held = np.where(d < HOLD, self.run[k], np.iinfo(int).max)
        f = ties.firsts(i, self.S.rank[k], d, held)
        i, k = i[f], k[f]
        seg[i], own[i] = k, 2 * self.run[k]
        m = np.flatnonzero(self.in_junction[self.S.edge[k]]) if len(k) else np.zeros(0, int)
        if len(m):
            s = self.at(k[m], x[i[m]], y[i[m]])[1]
            own[i[m]] += [any(a <= v <= b for a, b in self.junction[e]) for e, v in zip(self.S.edge[k[m]].tolist(), s.tolist())]
        return seg, own

    def place(self, x, y, run):
        """(d, s) of places on the given run of each: by its nearest edge. NaN where the run is farther than FIELD + OWN."""
        x, y, run = np.asarray(x, float), np.asarray(y, float), np.asarray(run)
        d_, s_ = np.full(len(x), np.nan), np.full(len(x), np.nan)
        for r in np.unique(run).tolist():
            at = np.flatnonzero(run == r)
            i, k, d, _ = self._of(r, x[at], y[at], FIELD + OWN)
            f = ties.firsts(i, self.S.rank[k], d)
            i, k = at[i[f]], k[f]
            off, _, s = self.at(k, x[i], y[i])
            d_[i], s_[i] = off * self.dir[k], s
        return d_, s_

    def _of(self, r, x, y, reach):
        """Segments.nearest among run r's."""
        if r not in self.trees:
            of = np.flatnonzero(self.run == r)
            self.trees[r] = (shapely.STRtree(shapely.linestrings(np.stack([self.S.a[of], self.S.b[of]], 1))), of,
                             (*np.minimum(self.S.a[of], self.S.b[of]).min(0), *np.maximum(self.S.a[of], self.S.b[of]).max(0))) if len(of) else (None, of, None)
        tree, of, _ = self.trees[r]
        return self.S.nearest(x, y, reach, 0.0, tree, of) if tree is not None else (np.zeros(0, int), np.zeros(0, int), np.zeros(0), np.zeros(0))

    def by_run(self, x, y, reach):
        """(point, segment, m apart) of each run's nearest segment to each place, by point and run."""
        out = []
        for r in np.unique(self.run).tolist():
            self._of(r, x[:0], y[:0], reach)
            b = self.trees[r][2]
            at = np.flatnonzero((x >= b[0] - reach) & (x <= b[2] + reach) & (y >= b[1] - reach) & (y <= b[3] + reach))
            if not len(at):
                continue
            i, k, d, _ = self._of(r, x[at], y[at], reach)
            f = ties.firsts(i, self.S.rank[k], d)
            out.append((at[i[f]], k[f], d[f]))
        if not out:
            return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
        i, k, d = (np.concatenate(v) for v in zip(*out))
        o = np.argsort(i, kind="stable")     # (the runs came in their order)
        return i[o], k[o], d[o]

    def field(self, x, y):
        """In a junction's area: whose rows lie at each place, a run or -1."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = np.full(len(x), -1)
        i, k, d = self.by_run(x, y, FIELD)
        if not len(i):
            return out
        near = np.full(len(x), -1)
        f = ties.firsts(i, self.run[k], d)
        near[i[f]] = f
        n = near[i]
        t = self.S.off(k, x[i], y[i])[1]
        wx, wy = self.S.a[k, 0] + self.S.v[k, 0] * t - x[i], self.S.a[k, 1] + self.S.v[k, 1] * t - y[i]
        behind = (np.arange(len(i)) != n) & (wx * wx[n] + wy * wy[n] > SAME_WAY * d * d[n])
        keep = np.where(d[n] < RAIL, d < RAIL, ~behind)
        i, r = i[keep], self.run[k[keep]]
        f = ties.firsts(i, r)
        out[i[f]] = r[f]
        return out

    def rails(self, x, y):
        """The two rails nearest to each place: (n, 2) of 2 x its run + 1 for the left one of its track, + 0 for the right, -1 for none. Two
        tracks' that are still one rail count once, the longer run's."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = np.full((len(x), 2), -1)
        i, k, d = self.by_run(x, y, RAILS_NEAR)
        i, k = i[d < RAILS_NEAR], k[d < RAILS_NEAR]
        off = self.at(k, x[i], y[i])[0] * self.dir[k]
        u = self.S.v[k] / self.S.l[k][:, None] * self.dir[k][:, None]
        rows = []
        for side in (1, -1):
            o = side * RAIL - off
            rows.append(np.column_stack([i, np.round(np.abs(o), 9), self.run[k], np.full(len(k), side), -u[:, 1] * o, u[:, 0] * o]))
        R = np.concatenate(rows)
        R = R[np.lexsort((-R[:, 3], R[:, 2], R[:, 1], R[:, 0]))]
        cut = np.searchsorted(R[:, 0], np.arange(len(x) + 1))
        for p in np.flatnonzero(np.diff(cut)).tolist():
            got = []
            for _, _, r, side, wx, wy in R[cut[p]:cut[p + 1]].tolist():
                same = next((g for g in got if norm(g[2] - wx, g[3] - wy) < ONE_RAIL), None)
                if same is None:
                    got.append([r, side, wx, wy])
                elif r < same[0]:
                    same[:] = [r, side, wx, wy]
                if len(got) == 3:
                    break
            for q, (r, side, _, _) in enumerate(got[:2]):
                out[p, q] = 2 * int(r) + (side > 0)
        return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="write nothing")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import edge_beds
    import junction_setts
    read = lambda n: json.load(open(os.path.join(ROOT, "data", f"city.{n}.json"), encoding="utf-8"))  # noqa: E731
    graph, styles, beds = read("graph"), read("styles"), read("beds")
    for n, f in (("styles", styles), ("beds", beds)):
        if f["graph"] != graph["build"]:
            raise SystemExit(f"data/city.{n}.json is of graph {f['graph']}, the graph is {graph['build']}")
    found = junction_setts.junctions(edge_beds.as_tracks(graph, styles["styles"])["tracks"], beds["bed"], styles["styles"],
                                     junction_setts.streets(read("dtm")), junction_setts.kept_readings()[0])
    areas = junction_setts.areas_of(found)
    doc = document(graph, styles["styles"], areas)
    runs = np.unique(doc["run"], return_counts=True)[1]
    print(f"{len(doc['run'])} edges in {len(runs)} runs, the longest of {runs[0]} edges; {len(areas)} areas of junctions' setts, "
          f"{sum(q.area for q in areas):.0f} m2")
    if not a.check:
        with replacing(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, separators=(",", ":"))
        print(f"data/{NAME} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
