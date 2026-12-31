# SPDX-License-Identifier: AGPL-3.0-or-later
"""What every track is laid in by IPR's network scheme (the track standards' pp. 18-19, "the state of the tram network
at 31 December 2025", #1095), read onto our track graph: a candidate for the track styles (#574), not a fact.

    python -P -E tools/ipr_track_scheme.py               # data/city.scheme.json: the runs per edge, the fit
    python -P -E tools/ipr_track_scheme.py --calibrate   # also against our styles, the user's answers and OSM

A step of the rebuild since #1112 (the maintainer, 2026-12-07: the scheme is the styles' baseline where no fact or
source says what the track is laid in): tools/track_styles.py reads the file (`Scheme`), the edges' and the lines'.

The scheme is a CAD drawing of the whole network over two pages, each track a black hairline (its rail) with the
surface's colour drawn beside it, on that track's side (the legend, p. 18: LEGEND); a thin colour is the same surface
with 49E1 (flat-bottom) rails. Its strokes were dumped once with pdf.js (`raw/reference/ipr-katalog/derived/`,
SOURCES.md). The drawing is to scale at the city's size (21.4 m a point, no turn against the city frame), but displaced
locally where it is dense (the centre's two tracks drawn ~50 m apart, lines up to ~100 m off). So the fit is
- a similarity per page from the termini's loops (CONTROL), refined on the rails (`fit_page`);
- then a field of shifts on a GRID m lattice, each a trimmed translation of the surface lines onto our graph within a
  window, coarse to fine (`shift_field`): a track's colours lie either side of it, so the match is unbiased across;
- then every 5 m of every edge takes the nearest colour within REACH m on its own side, away from its parallel twin
  (`classify`).

Calibrated 2026-12-07 (`--calibrate`; the graph 346 km, the scheme names a class on 320 km of it, the rest depots and
yards; 285 km until a thin black was read as open track on 49E1, #1100): of the user's 17
track-surface answers (truth `trackSurfaceReview`: 13 setts, 4 embedded) the scheme's most frequent class there is the
answer at 15. Where OSM tags a surface, the scheme says setts on 80 % of OSM's setts and asphalt on 73 % of OSM's
asphalt; OSM's concrete is the scheme's BKV panels on half its length. On the sections the user marked for the styles
(source `user` or `review`) the scheme's grass is ours on 4.8 of 4.8 km, its asphalt 0.6 of 0.7 (embedded), its panels
1.5 of 2.5, its open track 2.3 of 2.9, and its setts none of 1.8: those marks are older than the setts style (#574),
when a paved track was `embedded` whatever it was laid in. **Against the lidar** (`over_lidar`, a source the scheme
and the marks had no part in; 312 km with a survey's heights): the rails stand a median 0.18 m over the lidar's ground
on the scheme's open track and 0.10 m or more on 78 % of its 60 km; on every paved class and on grass the median is
0.00-0.02 m and 5-15 % reach 0.10 m (docs/research/track-surface-sources.md). A candidate for the styles where they
have none (190 km of the graph) and for review cards where they part, not a fact over the user's marks. The maintainer (#1095): the scheme
exaggerates the junctions' size and the tracks' spacing, but is a very useful source of where each surface lies; the
exact borders are refined later by reviews and orthophoto comparisons.
"""
import argparse
import collections
import json
import math
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DERIVED = os.path.join(ROOT, "raw", "reference", "ipr-katalog", "derived")
OUT = os.path.join(ROOT, "data", "city.scheme.json")
FORMAT = 1
# the legend (p. 18), by colour; a stroke of the thick width is the surface, of the thin width the surface with 49E1
LEGEND = {"#ff0000": "panels_bkv", "#ff007f": "precast", "#bababa": "setts", "#00ffff": "pavers", "#0000ff": "asphalt",
          "#ffff00": "infill_panels", "#00ff00": "grass", "#dd6e00": "concrete", "#ff7f00": "drain_concrete",
          "#8a00b8": "unpaved", "#000000": "open"}
THICK, THIN = (0.807, 0.728), (0.346, 0.312)   # the widths on p. 18 and p. 19 (the pages' drawings differ in scale)
# what a scheme class is in our styles (tools/track_styles.py): pavers have no style of ours yet
STYLE = {"panels_bkv": "panels", "precast": "panels", "infill_panels": "panels", "setts": "setts", "asphalt": "embedded",
         "concrete": "embedded", "drain_concrete": "embedded", "pavers": "pavers", "grass": "grass", "open": "ballast",
         "unpaved": "ballast"}
# the termini's loops on each page (page points, y up), read off the page rendered at 1.6, and our stops of that name
CONTROL = {18: {"Sídliště Řepy": (288.8, 468.8), "Slivenec": (435.6, 226.3), "Sídliště Barrandov": (481.2, 271.9),
                "Radlická": (588.8, 393.1), "Bílá Hora": (378.8, 511.3)},
           19: {"Sídliště Ďáblice": (342.5, 730.6), "Lehovec": (542.5, 568.8), "Spořilov": (289.4, 309.4),
                "Nádraží Hostivař": (478.1, 304.4), "Libuš": (171.9, 101.3), "Sídliště Modřany": (106.2, 95.0),
                "Spojovací": (378.1, 510.6)}}
STEP = 5.0      # m between the graph's samples
REACH = 45.0    # m: the farthest a track's colour is taken from (the centre's are drawn ~25 m off each track)
NEAR = 2.0      # m: a colour this near the axis is on neither side
OPEN_LIFT = 0.10             # m: rails this far over the lidar's ground stand on open track (#591)
LIDAR_MAX = 1.0              # m: farther from the lidar's ground is a deck, or track built after its flight
SURVEYED = ("di", "dtmp")    # the heights' sources that are a survey's (data/city.heights.json `src`)
GRID = 250.0    # m between the shift field's nodes
WINDOWS = ((900.0, (150.0, 100.0, 70.0)), (600.0, (90.0, 60.0, 45.0)), (400.0, (60.0, 45.0, 35.0)))


def strokes(doc, dense=0.2):
    """The scheme's strokes of one page as points every `dense` pt, only those on the page (`doc['size']`, when
    given): (n, 2) page points and their classes: a legend class, its `_49e1` form, or 'rail' (a black hairline: the
    tracks, also the labels' outlines). Each page's drawing holds the whole spread, the part off the page clipped
    from view: kept, it would put the other page's tracks in twice (p. 18: 26,380 of its 41,335 colour points)."""
    pts, lab = [], []
    for q in doc["paths"]:
        c, w = q["c"], q.get("w", 0)
        if c not in LEGEND:
            continue
        if c == "#000000" and w == 0:
            kind = "rail"
        elif any(abs(w - t) < 0.02 for t in THICK):
            kind = LEGEND[c]
        elif any(abs(w - t) < 0.02 for t in THIN):   # (a thin black too: open track on 49E1, Motol, Hostivař, Modřany)
            kind = LEGEND[c] + "_49e1"
        else:
            continue
        for sub in q["p"]:
            for a, b in zip(sub, sub[1:]):
                n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / dense))
                for t in np.arange(n) / n:
                    pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                    lab.append(kind)
    P, L = np.asarray(pts, float).reshape(-1, 2), np.asarray(lab)
    if doc.get("size"):
        w, h = doc["size"]
        on = (P[:, 0] >= 0) & (P[:, 0] <= w) & (P[:, 1] >= 0) & (P[:, 1] <= h)
        P, L = P[on], L[on]
    return P, L


def similarity(src, dst):
    """The scale and shift (no turn) taking src onto dst in least squares: a 2 x 3 matrix."""
    ca, cb = src.mean(0), dst.mean(0)
    sc = float(np.sum((src - ca) * (dst - cb)) / np.sum((src - ca) ** 2))
    return np.array([[sc, 0.0, cb[0] - sc * ca[0]], [0.0, sc, cb[1] - sc * ca[1]]])


def apply(A, X):
    return X @ A[:, :2].T + A[:, 2]


def fit_page(control, rails, graph_tree, graph_pts, tols=(200, 120, 80, 50, 30, 20, 15, 12, 12)):
    """A page's similarity: from the control points [(page point, city point)], refined on its rails (trimmed ICP)."""
    A = similarity(np.array([c[0] for c in control], float), np.array([c[1] for c in control], float))
    for tol in tols:
        d, j = graph_tree.query(apply(A, rails))
        m = d < tol
        if m.sum() < 20:
            break
        A = similarity(rails[m], graph_pts[j[m]])
    return A


def shift_field(X, graph_tree, graph_pts, win, tols, grid=GRID):
    """A shift per node of a `grid` m lattice: the trimmed translation (mean) of the points X within `win` m onto the graph,
    smoothed by the median of its 3 x 3 neighbours; a function (x, y) -> shift, bilinear between the nodes."""
    lo, hi = graph_pts.min(0) - 2 * grid, graph_pts.max(0) + 2 * grid
    gx, gy = np.arange(lo[0], hi[0] + grid, grid), np.arange(lo[1], hi[1] + grid, grid)
    F = np.full((len(gy), len(gx), 2), np.nan)
    tx = cKDTree(X)
    for iy, y in enumerate(gy):
        for ix, x in enumerate(gx):
            near = tx.query_ball_point((x, y), win)
            if len(near) < 30:
                continue
            Q, sh, ok = X[near], np.zeros(2), True
            for tol in tols:   # (nearest points pull across a line only: a step takes part of a shift; repeat to settle)
                for _ in range(6):
                    d, j = graph_tree.query(Q + sh)
                    m = d < tol
                    if m.sum() < 20:
                        ok = False
                        break
                    step = np.mean(graph_pts[j[m]] - (Q[m] + sh), axis=0)   # (a median sticks halfway between a track's two sides)
                    sh = sh + step
                    if np.hypot(*step) < 0.5:
                        break
                if not ok:
                    break
            if ok:
                F[iy, ix] = sh
    out = np.zeros_like(F)
    for iy in range(len(gy)):
        for ix in range(len(gx)):
            nb = F[max(0, iy - 1):iy + 2, max(0, ix - 1):ix + 2].reshape(-1, 2)
            nb = nb[~np.isnan(nb[:, 0])]
            if len(nb) >= 2 or (len(nb) == 1 and not np.isnan(F[iy, ix, 0])):
                out[iy, ix] = np.median(nb, axis=0)

    def at(x, y):
        fx = np.clip((np.asarray(x, float) - gx[0]) / grid, 0, len(gx) - 1.001)
        fy = np.clip((np.asarray(y, float) - gy[0]) / grid, 0, len(gy) - 1.001)
        i0, j0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
        u, v = (fx - i0)[..., None], (fy - j0)[..., None]
        return ((1 - u) * (1 - v) * out[j0, i0] + u * (1 - v) * out[j0, i0 + 1] + (1 - u) * v * out[j0 + 1, i0]
                + u * v * out[j0 + 1, i0 + 1])
    return at


def samples(graph, step=STEP):
    """Every `step` m of every edge: points, unit tangents, edge indices and distances along the edge."""
    import track_graph
    P, T, I, S = [], [], [], []
    for i in range(len(graph["edges"]["a"])):
        xy = np.asarray(track_graph.edge_points(graph, i), float)
        seg = np.hypot(*np.diff(xy, axis=0).T)
        s = np.concatenate([[0.0], np.cumsum(seg)])
        if s[-1] <= 0:
            continue
        ss = np.arange(step / 2, s[-1], step) if s[-1] > step else np.array([s[-1] / 2])
        k = np.clip(np.searchsorted(s, ss) - 1, 0, len(seg) - 1)
        P.append(np.column_stack([np.interp(ss, s, xy[:, 0]), np.interp(ss, s, xy[:, 1])]))
        T.append(np.diff(xy, axis=0)[k] / np.maximum(seg[k], 1e-9)[:, None])
        I += [i] * len(ss)
        S += list(ss)
    return np.vstack(P), np.vstack(T), np.array(I), np.array(S)


def classify(G, Tn, gi, X, L, reach=REACH, near=NEAR):
    """Each sample's class: the nearest scheme colour within `reach` m, more than `near` m off its axis, on the side
    away from its parallel twin (another edge 2-6 m off, running the same way); 'none' where there is none."""
    tg, tx = cKDTree(G), cKDTree(X)
    nrm = np.column_stack([-Tn[:, 1], Tn[:, 0]])
    dd, jj = tg.query(G, k=min(6, len(G)))
    twin = np.zeros(len(G))
    for k in range(1, dd.shape[1]):
        j = jj[:, k]
        other = (gi[j] != gi) & (dd[:, k] > 2.0) & (dd[:, k] < 6.0) & (np.abs(np.sum(Tn[j] * Tn, axis=1)) > 0.95)
        side = np.sign(np.sum((G[j] - G) * nrm, axis=1))
        twin = np.where((twin == 0) & other, side, twin)
    out = []
    for p, nn, ts in zip(G, nrm, twin):
        best = None
        # (in the strokes' order: where two colours' strokes end at one point, both are as near and the first drawn is
        # taken. The index hands its hits over in the order the compiler's sort packed it in, #1618)
        for q in sorted(tx.query_ball_point(p, reach)):
            v = X[q] - p
            lat = float(v @ nn)
            if abs(lat) < near or (ts != 0 and np.sign(lat) == ts):
                continue
            d = math.hypot(v[0], v[1])
            if best is None or d < best[0]:
                best = (d, L[q])
        out.append(str(best[1]) if best else "none")
    return np.array(out)


def runs_of(gi, gs, cls, step=STEP):
    """{edge: [[from, to, class], ...]} from the samples' classes."""
    runs = collections.defaultdict(list)
    for i, s, c in zip(gi, gs, cls):
        r = runs[int(i)]
        a, b = max(0.0, float(s) - step / 2), float(s) + step / 2
        if r and r[-1][2] == c and abs(r[-1][1] - a) < 1e-6:
            r[-1][1] = round(b, 1)
        else:
            r.append([round(a, 1), round(b, 1), str(c)])
    return dict(runs)


def read(graph, stops, log=print):
    """The scheme onto the graph: (runs per edge, the fit's numbers)."""
    by_name = collections.defaultdict(list)
    for s in stops:
        by_name[s["name"]].append(s["q"])
    G, Tn, gi, gs = samples(graph)
    tg = cKDTree(G)
    allX, allL, fit = [], [], {}
    for page in (18, 19):
        with open(os.path.join(DERIVED, f"track-scheme-p{page:03d}.json"), encoding="utf-8") as f:
            P, L = strokes(json.load(f))
        ctrl = [(xy, np.mean(by_name[n], axis=0)) for n, xy in CONTROL[page].items() if by_name.get(n)]
        R = P[L == "rail"]
        A = fit_page(ctrl, R, tg, G)
        d, _ = tg.query(apply(A, R))
        fit[page] = {"scale": round(float(A[0, 0]), 3), "termini": len(ctrl), "rails within 12 m": round(float(np.mean(d < 12)), 3)}
        log(f"p. {page}: {A[0, 0]:.2f} m a point from {len(ctrl)} termini; {np.mean(d < 12):.0%} of the black hairlines within 12 m")
        keep = L != "rail"
        allX.append(apply(A, P[keep]))
        allL.append(L[keep])
    X, L = np.vstack(allX), np.concatenate(allL)
    for win, tols in WINDOWS:
        f = shift_field(X, tg, G, win, tols)
        X = X + f(X[:, 0], X[:, 1])
        d, _ = tg.query(X)
        log(f"shift field, {win:.0f} m windows: {np.mean(d < 30):.0%} of the colours within 30 m of a track")
    fit["colours within 30 m"] = round(float(np.mean(d < 30)), 3)
    cls = classify(G, Tn, gi, X, L)
    return runs_of(gi, gs, cls), fit


def over_lidar(graph, runs, heights, ground, step=STEP):
    """{class: the rails' heights over the lidar's ground (m), every `step` m of the class's runs}: a check of the
    scheme the styles had no part in (#1100). Open track shows its ballast below the rail heads, paved and grass
    track a surface level with them (#591). Only where the height is a survey's (SURVEYED: where it is the lidar's
    own, the difference says nothing), read at the axis and 0.5 m either side (the median), and under LIDAR_MAX (a
    bridge's deck and a line built after the flight are not in the lidar). `heights`: data/city.heights.json;
    `ground(x, y)`: the lidar's ground at points of the city frame."""
    import track_graph
    out = collections.defaultdict(list)
    for i, rs in runs.items():
        i = int(i)
        xy = np.asarray(track_graph.edge_points(graph, i), float)
        z = heights["z"][i]
        if len(xy) < 2 or not z:
            continue
        seg = np.hypot(*np.diff(xy, axis=0).T)
        s = np.concatenate([[0.0], np.cumsum(seg)])
        for a, b, c in rs:
            ss = np.arange(a + step / 2, b, step)
            ss = ss[[any(q[0] - 0.01 <= v <= q[1] + 0.01 and q[2] in SURVEYED for q in heights["src"][i] or []) for v in ss]]
            if not len(ss):
                continue
            k = np.clip(np.searchsorted(s, ss) - 1, 0, len(seg) - 1)
            t = np.diff(xy, axis=0)[k] / np.maximum(seg[k], 1e-9)[:, None]
            x, y = np.interp(ss, s, xy[:, 0]), np.interp(ss, s, xy[:, 1])
            g = np.nanmedian([np.asarray(ground(x - o * t[:, 1], y + o * t[:, 0]), float) for o in (-0.5, 0.0, 0.5)], axis=0)
            d = np.interp(ss, np.arange(len(z)) * heights["step"], np.asarray(z, float) / 1000.0) - g
            out[c.replace("_49e1", "")] += d[np.isfinite(d) & (np.abs(d) < LIDAR_MAX)].tolist()
    return dict(out)


def calibrate(graph, runs, log=print):
    """The scheme's classes against our built styles (all, and the user's answered sections), in km."""
    with open(os.path.join(ROOT, "data", "city.styles.json"), encoding="utf-8") as f:
        st = json.load(f)["styles"]
    tab = {"all": collections.Counter(), "answered": collections.Counter()}
    for i, rs in runs.items():
        for a, b, c in rs:
            s = (a + b) / 2
            sty, why = next(((x[2], x[3]) for x in (st[int(i)] or []) if x[0] - 0.01 <= s <= x[1] + 0.01), ("unstyled", "-"))
            k = STYLE.get(c.replace("_49e1", ""), "none")
            tab["all"][(sty, k)] += (b - a) / 1000
            if why in ("user", "review"):
                tab["answered"][(sty, k)] += (b - a) / 1000
    cols = ["panels", "setts", "embedded", "pavers", "grass", "ballast", "none"]
    for name, t in tab.items():
        log(f"\n{name}: ours (rows) x the scheme (columns), km")
        log(f"{'':10s}" + "".join(f"{c:>9s}" for c in cols))
        for r in sorted({r for r, _ in t}):
            log(f"{r:10s}" + "".join(f"{t[(r, c)]:9.1f}" for c in cols))
    # the samples as points with their class, for the answers and OSM
    import track_graph
    import shapely
    from shapely.geometry import Point
    from geo import Frame
    pts, cls = [], []
    for i, rs in runs.items():
        xy = np.asarray(track_graph.edge_points(graph, int(i)), float)
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
        for a, b, c in rs:
            for x in np.arange(a + STEP / 2, b, STEP):
                pts.append((np.interp(x, s, xy[:, 0]), np.interp(x, s, xy[:, 1])))
                cls.append(c.replace("_49e1", ""))
    P, C = np.array(pts), np.array(cls)
    tp, frame = cKDTree(P), Frame()
    with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
        answers = json.load(f)["trackSurfaceReview"]["answers"]
    agree = collections.Counter()
    log("\nthe user's track-surface answers: answer -> the scheme's samples within 6 m")
    for ans in answers:
        if ans["answer"] not in ("setts", "embedded", "panels", "grass"):
            continue
        (la0, lo0), (la1, lo1) = ans["between"]
        p0, p1 = (np.array([float(np.ravel(v)[0]) for v in frame.xy(la, lo)]) for la, lo in ((la0, lo0), (la1, lo1)))
        got = collections.Counter()
        for t in np.linspace(0, 1, int(np.hypot(*(p1 - p0)) / 2) + 2):
            for k in tp.query_ball_point(p0 + (p1 - p0) * t, 6.0):
                got[STYLE.get(C[k], "none")] += 1
        top = got.most_common(1)[0][0] if got else "none"
        agree[ans["answer"] == top] += 1
        log(f"  {ans['what']:9s} {ans['answer']:9s} -> {dict(got.most_common(3))}")
    log(f"  the scheme's most frequent class is the answer at {agree[True]} of {sum(agree.values())}")
    import osm_local
    import surface_review
    ways = surface_review.osm_ways(osm_local.PRAHA, frame)
    tree = shapely.STRtree([w[3] for w in ways])
    osm = collections.Counter()
    for p, c in zip(P, C):
        best = None
        for kind, reach in (("tram", 4.0), ("road", 8.0)):
            for k in tree.query(Point(*p).buffer(reach)):
                w = ways[int(k)]
                d = w[3].distance(Point(*p))
                if w[0] == kind and w[1] is not None and d <= reach and (best is None or d < best[0]):
                    best = (d, w[1])
            if best:
                break
        osm[(best[1] if best else "untagged", c)] += STEP / 1000
    cols = ["setts", "asphalt", "panels_bkv", "precast", "infill_panels", "pavers", "grass", "open", "unpaved", "none"]
    log("\nOSM's surface (rows) x the scheme (columns), km")
    log(f"{'':10s}" + "".join(f"{c[:8]:>9s}" for c in cols))
    for r in ("setts", "asphalt", "concrete", "other", "untagged"):
        log(f"{r:10s}" + "".join(f"{osm[(r, c)]:9.1f}" for c in cols))
    from ipr_dtm import IprDtm
    with open(os.path.join(ROOT, "data", "city.heights.json"), encoding="utf-8") as f:
        heights = json.load(f)
    ipr = IprDtm()
    lift = over_lidar(graph, runs, heights, lambda x, y: ipr.sample(x + frame.E0, y + frame.N0))
    log(f"\nthe rails over the lidar's ground by the scheme's class (a survey's heights only): km, the median (m), "
        f"the share at {OPEN_LIFT} m and more")
    for c in sorted(lift, key=lambda c: -len(lift[c])):
        d = np.asarray(lift[c])
        log(f"  {c:15s}{len(d) * STEP / 1000:7.1f}{np.median(d):7.2f}{np.mean(d >= OPEN_LIFT):6.0%}")
    return tab


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--calibrate", action="store_true", help="also against our built styles")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as f:
        graph = json.load(f)
    with open(os.path.join(ROOT, "data", "city.stops.json"), encoding="utf-8") as f:
        stops = json.load(f)["stops"]
    runs, fit = read(graph, stops)
    tot = collections.Counter()
    for rs in runs.values():
        for x0, x1, c in rs:
            tot[c] += (x1 - x0) / 1000
    print("the graph by the scheme's class, km:", {k: round(v, 1) for k, v in tot.most_common()})
    import sources
    doc = {"format": FORMAT, "graph": graph.get("build"), "fit": fit, "classes": STYLE,
           "runs": {str(e): rs for e, rs in sorted(runs.items())}}
    doc["provenance"] = sources.stamp("ipr_track_scheme.py", {"runs": sources.single(
        "trackSurface", "ipr-scheme", sum(1 for rs in runs.values() if any(c != "none" for *_, c in rs)), "edges")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print(f"-> {os.path.relpath(OUT, ROOT)}")
    if a.calibrate:
        calibrate(graph, runs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
