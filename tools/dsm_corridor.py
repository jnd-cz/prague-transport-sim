# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands over the tram tracks in IPR's surface model, measured from the rails: the overhead line's supports by
kind and size, on the street, on a dedicated track and on a bridge's deck alike (#277).

The baseline is the top of rail where the track is (data/city.heights.json: DI's and the archive's, every 2 m), not the
terrain (it has the decks taken out) nor the surface's own smoothing: a cell's height is the surface model less its
0.13 m offset (#1052) less the rail at the nearest track point within REACH. On a viaduct the deck's top reads about 0,
and what stands on it reads its own height, as on the ground.

What stands over a track (a piece of touching cells LOW-HIGH m over the rail and TH m over its surroundings, the
dsm_spikes top-hat, passing within OVER m of a track's axis) is a support's beam or arm; by how far it reaches past the
tracks on each side:
- `portal`: past every track under it by PAST m on both sides, and no other track within BEYOND past its ends: a
  frame or an arch over the tracks, its legs at its ends, `past` m out from the outer tracks' axes (Barrandov's line:
  8-11 m long, 6.9 m over the rail, its top level for about 6 m, off centre: 1.2-2.9 m past one track, 3.4-5.5 m past
  the other, the axes 3.0 m apart; a half circle and a frame are hard to tell apart in 1 m cells: `w90` and `w50`,
  the top's length at 90 % and 50 % of its height, say how round it is), its beam WIRE m or more over the rail;
- `span`: as a portal, lower: a span across the street at the wire's height, its ends on poles or walls the model does
  not see (of 69 in a first pass, 49 have a known support on their line across the street, 7 when moved 12 m along
  it);
- `bracket`: past the tracks on one side, or on both but not over every track there: a pole's arm, the pole at its
  longer end (of 550 at the wire's height in a first pass, 252 have a known support on their line, 52 when moved);
Over the tracks alone (past them on neither side) is a tram's roof, a pantograph or a branch: left out.
Each with its length, its height over the rail (median, the highest), the tracks it crosses, its ends, the bed of the
track under it (data/city.styles.json: `embedded` in a street, `grass`, ...) and whether a bridge carries it. A
piece must stand FREE over what is 2-3 m beside it (a road's deck over the track has its edge there). Where the city's
heights have no rail (Libeňský most), the rail is read from the surface along the axis (Rails.fill). Thin
poles and arms are not in the model: Krejcárek's viaduct, its poles with arms over both tracks every 25 m on the
orthophoto, reads flat.

    python -P -E tools/dsm_corridor.py --box=x0,y0,x1,y1       # -> reports/dsm-corridor.json
    python -P -E tools/dsm_corridor.py --bridges                # every bridge's track (data/city.structures.json)
    python -P -E tools/dsm_corridor.py --all                    # every track
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import dsm_spikes as D  # noqa: E402
from geo import ORIGIN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "dsm-corridor.json")
OFFSET = D.OFFSET
REACH = 12.0      # m from a track's axis: the corridor read
LOW, HIGH = 4.0, 9.0   # m over the rail: a beam or an arm (the wire hangs at 5.5-6 m)
TH = 1.0          # m over its surroundings (the top-hat)
OVER = 1.0        # m: a piece passes over a track where a cell of it lies this near an axis
PAST = 1.0        # m past the outermost track it crosses: a leg's side (a bracket's tip ends nearer)
BEYOND = 4.0      # m past its end: another track there is not under it (an arm over one track of two)
WIRE = 6.3        # m over the rail: a piece across the tracks lower than this is a span at the wire's height
WMAX = 2.5        # m wide (its cells over its length) at most: a footbridge or a road over the track is wider
LMAX = 25.0       # m long at most
FREE = 2.0        # m over the 90th percentile of what is 2-3 m beside it
PAD = 16


def rail_points(graph, heights, step=0.5):
    """(E, N, z, edge, s) arrays of every track's axis every `step` m, z the top of rail (heights' 2 m stations)."""
    import track_graph
    st = heights["step"]
    out = []
    for e in range(len(graph["edges"]["a"])):
        ps = track_graph.edge_points(graph, e)
        z = np.asarray(heights["z"][e], float) / 1000.0
        if not len(z):
            continue
        s0 = 0.0
        for (x0, y0), (x1, y1) in zip(ps, ps[1:]):
            ln = math.hypot(x1 - x0, y1 - y0)
            for f in np.arange(0.0, ln, step):
                s = s0 + f
                zz = float(np.interp(s / st, np.arange(len(z)), z))
                out.append((x0 + (x1 - x0) * f / ln + ORIGIN[0], y0 + (y1 - y0) * f / ln + ORIGIN[1], zz, e, s))
            s0 += ln
    a = np.array(out, float)
    return a[:, 0], a[:, 1], a[:, 2], a[:, 3].astype(int), a[:, 4]


class Rails:
    def __init__(self, root=ROOT):
        with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as fh:
            self.graph = json.load(fh)
        with open(os.path.join(root, "data", "city.heights.json"), encoding="utf-8") as fh:
            h = json.load(fh)
        if h["graph"] != self.graph["build"]:
            raise SystemExit(f"data/city.heights.json is of graph {h['graph']}, the graph is {self.graph['build']}")
        self.E, self.N, self.Z, self.edge, self.s = rail_points(self.graph, h)
        self.tree = cKDTree(np.column_stack([self.E, self.N]))
        with open(os.path.join(root, "data", "city.styles.json"), encoding="utf-8") as fh:
            self.styles = json.load(fh)["styles"]
        with open(os.path.join(root, "data", "city.structures.json"), encoding="utf-8") as fh:
            self.bridges = json.load(fh)["bridges"]

    def fill(self, dsm, window=20, q=30):
        """The top of rail where data/city.heights.json has none (Libeňský most: 345 of its 807 stations a track,
        2026-12-06): the surface model along the axis, the `q`th percentile of `window` points (0.5 m) each way less its
        offset (a tram or a pole on the track stands over it)."""
        miss = np.flatnonzero(np.isnan(self.Z))
        if not len(miss):
            return 0
        for e in np.unique(self.edge[miss]):
            idx = np.flatnonzero(self.edge == e)
            v = dsm.sample(self.E[idx], self.N[idx]) - OFFSET
            for k in np.flatnonzero(np.isnan(self.Z[idx])):
                w = v[max(0, k - window):k + window + 1]
                if np.isfinite(w).any():
                    self.Z[idx[k]] = float(np.nanpercentile(w, q))
        return len(miss)

    def bed(self, e, s):
        """(the track's bed at s m along edge e: data/city.styles.json's, `embedded` in a street, `grass`, ...;
        whether a bridge of data/city.structures.json carries it there)."""
        b = next((r[2] for r in self.styles[e] if r[0] <= s <= r[1]), "open")
        return b, any(a <= s <= c for a, c in self.bridges[e])


def rel_block(dsm, dtm, rails, i0, j0, w, h):
    """(height over the nearest rail, top-hat, distance to the nearest axis, cell E, cell N) of a block of cells."""
    s, g, _, ce, cn = D.block(dsm, dtm, i0, j0, w, h)
    d, k = rails.tree.query(np.column_stack([ce.ravel(), cn.ravel()]), distance_upper_bound=REACH)
    d = d.reshape(s.shape)
    z = np.where(np.isfinite(d.ravel()), rails.Z[np.minimum(k, len(rails.Z) - 1)], np.nan).reshape(s.shape)
    return s - z - OFFSET, D.top_hat(s, g), d, ce, cn


def profile(rel, ce, cn, a, b, ext=3.0):
    """Heights over the rail along the line a-b and `ext` m past each end, every 0.5 m: (t from a, height)."""
    L = float(np.hypot(*(b - a)))
    u = (b - a) / max(L, 1e-9)
    ts = np.arange(-ext, L + ext + 0.01, 0.5)
    pts = a + np.outer(ts, u)
    e0, n0 = ce[0, 0] - 0.5, cn[0, 0] + 0.5
    i = np.floor(pts[:, 0] - e0).astype(int)
    j = np.floor(n0 - pts[:, 1]).astype(int)
    ok = (i >= 0) & (i < rel.shape[1]) & (j >= 0) & (j < rel.shape[0])
    v = np.full(len(ts), np.nan)
    v[ok] = rel[j[ok], i[ok]]
    return ts, v, L


def widths(ts, v, L):
    """(the top's length at 90 % and at 50 % of its height over the rail) along a piece: a frame's are near equal, an
    arch's top is shorter than its middle (at 1 m cells the two are hard to tell apart: Barrandov's half circles read
    6 and 9 m)."""
    inside = np.where((ts >= -1.0) & (ts <= L + 1.0), v, np.nan)
    if not np.isfinite(inside).any():
        return 0.0, 0.0
    top = float(np.nanmax(inside))
    return float(np.sum(inside >= 0.9 * top) * 0.5), float(np.sum(inside >= 0.5 * top) * 0.5)


def pieces(rel, th, dist, ce, cn, rails, keep):
    """The pieces over a track in a block (module text); `keep(i, j)`: whether a piece whose middle is at that cell is
    this block's."""
    m = (rel >= LOW) & (rel <= HIGH) & (th >= TH)
    lab, _ = ndimage.label(np.nan_to_num(m), structure=np.ones((3, 3)))
    out = []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None:
            continue
        cells = np.argwhere(lab[sl] == k) + [sl[0].start, sl[1].start]
        if len(cells) < 3 or np.nanmin(dist[cells[:, 0], cells[:, 1]]) > OVER:
            continue
        xy = np.column_stack([ce[cells[:, 0], cells[:, 1]], cn[cells[:, 0], cells[:, 1]]])
        c = xy.mean(0)
        if not keep(int(round(cells[:, 0].mean())), int(round(cells[:, 1].mean()))):
            continue
        ax = np.linalg.svd(xy - c, full_matrices=False)[2][0] if len(cells) > 1 else np.array([1.0, 0.0])
        t = (xy - c) @ ax
        a, b = c + ax * (t.min() - 0.5), c + ax * (t.max() + 0.5)
        # the tracks it crosses: the axes' points within OVER of the line between its ends
        L = float(np.hypot(*(b - a)))
        if len(cells) / L > WMAX or L > LMAX:
            continue
        # what is 2-3 m beside it stands FREE lower: a deck's edge over the track, a roof's or a crown's is no support
        y0, y1, x0, x1 = max(0, sl[0].start - 3), sl[0].stop + 3, max(0, sl[1].start - 3), sl[1].stop + 3
        own = lab[y0:y1, x0:x1] == k
        ring = ndimage.binary_dilation(own, iterations=3) & ~ndimage.binary_dilation(own, iterations=1)
        side = rel[y0:y1, x0:x1][ring]
        hs = rel[cells[:, 0], cells[:, 1]]
        if np.isfinite(side).any() and float(np.nanmedian(hs)) - float(np.nanpercentile(side, 90)) < FREE:
            continue
        crossed, tpos, at, beyond = set(), [], None, False
        for q in rails.tree.query_ball_point(c, L / 2 + BEYOND + 1):
            p = np.array([rails.E[q], rails.N[q]])
            tt = float((p - a) @ ax)
            if abs(float((p - a) @ np.array([-ax[1], ax[0]]))) > OVER:
                continue
            if -0.5 <= tt <= L + 0.5:
                crossed.add(int(rails.edge[q]))
                tpos.append(tt)
                at = at or (int(rails.edge[q]), float(rails.s[q]))
            elif -BEYOND <= tt <= L + BEYOND:
                beyond = True
        if not tpos:
            continue
        lo, hi = min(tpos), max(tpos)
        left, right = lo >= PAST, L - hi >= PAST
        if not (left or right):
            continue        # (over the tracks alone: a tram's roof, a pantograph, a branch; 17 of 189 on a support's line
                            # across the street, 38 when moved 12 m along it, 2026-12-06)
        if left and right and not beyond:
            kind = "portal" if float(np.nanmedian(hs)) >= WIRE else "span"
        else:
            kind = "bracket"
        ts, v, _ = profile(rel, ce, cn, a, b)
        rec = {"a": [round(float(a[0]), 1), round(float(a[1]), 1)], "b": [round(float(b[0]), 1), round(float(b[1]), 1)],
               "kind": kind, "len": round(L, 1), "h": round(float(np.nanmedian(hs)), 1),
               "top": round(float(np.nanmax(hs)), 1), "tracks": len(crossed), "edges": sorted(crossed),
               "across": round(hi - lo, 1), "past": [round(lo, 1), round(L - hi, 1)], "at": [at[0], round(at[1], 1)]}
        w90, w50 = widths(ts, v, L)
        bed, bridge = rails.bed(*at)
        rec.update({"w90": w90, "w50": w50, "bed": bed, "bridge": bridge})
        out.append(rec)
    return out


def scan(boxes, log=print, rails=None):
    """The pieces over a track in the boxes [(x0, y0, x1, y1)] of the city frame, or along every track (boxes None)."""
    from ipr_dsm import IprDsm
    from ipr_dtm import IprDtm
    dsm, dtm = IprDsm(), IprDtm()
    rails = rails or Rails()
    log(f"{rails.fill(dsm)} rail points with no height in data/city.heights.json read from the surface")
    tiles = set()
    if boxes is None:
        for de in (-REACH, 0.0, REACH):
            for dn in (-REACH, 0.0, REACH):
                i = np.floor(rails.E + de - dsm.e0).astype(int) // dsm.tw
                j = np.floor(dsm.n0 - rails.N - dn).astype(int) // dsm.th
                tiles |= set(zip(i.tolist(), j.tolist()))
        boxes = [(-1e9, -1e9, 1e9, 1e9)]
    for x0, y0, x1, y1 in boxes:
        if x0 < -1e8:
            break
        ia, ib = int(math.floor(x0 + ORIGIN[0] - dsm.e0)) // dsm.tw, int(math.floor(x1 + ORIGIN[0] - dsm.e0)) // dsm.tw
        ja, jb = int(math.floor(dsm.n0 - y1 - ORIGIN[1])) // dsm.th, int(math.floor(dsm.n0 - y0 - ORIGIN[1])) // dsm.th
        tiles |= {(i, j) for i in range(ia, ib + 1) for j in range(ja, jb + 1)}
    out, t0 = [], time.time()
    for k, (ti, tj) in enumerate(sorted(tiles)):
        i0, j0 = ti * dsm.tw - PAD, tj * dsm.th - PAD
        rel, th, dist, ce, cn = rel_block(dsm, dtm, rails, i0, j0, dsm.tw + 2 * PAD, dsm.th + 2 * PAD)

        def keep(j, i, ce=ce, cn=cn):
            x, y = ce[j, i] - ORIGIN[0], cn[j, i] - ORIGIN[1]
            return (PAD <= i < PAD + dsm.tw and PAD <= j < PAD + dsm.th
                    and any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes))
        out += pieces(rel, th, dist, ce, cn, rails, keep)
        if len(dsm.tiles) > 64:
            dsm.tiles.clear()
        if len(dtm.tiles) > 64:
            dtm.tiles.clear()
        if k % 50 == 0:
            log(f"{k}/{len(tiles)} tiles, {len(out)} pieces, {time.time() - t0:.0f} s")
    return out


def bridge_boxes(root=ROOT, rails=None, margin=5.0):
    """[(name, box)]: each bridge's track (data/city.structures.json `bridges`, m along each edge) as a box."""
    rails = rails or Rails(root)
    with open(os.path.join(root, "data", "city.structures.json"), encoding="utf-8") as fh:
        st = json.load(fh)
    out = []
    for e, spans in enumerate(st["bridges"]):
        for a, b in spans:
            m = (rails.edge == e) & (rails.s >= a) & (rails.s <= b)
            if m.sum() < 2:
                continue
            x, y = rails.E[m] - ORIGIN[0], rails.N[m] - ORIGIN[1]
            out.append((f"edge {e} {a:.0f}-{b:.0f} m", (float(x.min() - margin), float(y.min() - margin),
                                                         float(x.max() + margin), float(y.max() + margin))))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--box", help="x0,y0,x1,y1 in the city frame")
    ap.add_argument("--bridges", action="store_true", help="every bridge's track")
    ap.add_argument("--all", action="store_true", help="every track")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    rails = Rails()
    if a.bridges:
        named = bridge_boxes(rails=rails)
        boxes = [b for _, b in named]
    elif a.all:
        boxes = None
    else:
        boxes = [[float(v) for v in a.box.split(",")]]
    out = scan(boxes, log=lambda s: print(s, flush=True), rails=rails)
    from atomic import replacing
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with replacing(a.out, "w", encoding="utf-8") as fh:
        json.dump({"low": LOW, "high": HIGH, "th": TH, "boxes": boxes, "pieces": out}, fh)
    kinds = {}
    for q in out:
        k = q["kind"]
        kinds[k] = kinds.get(k, 0) + 1
    print(f"{len(out)} pieces ({', '.join(f'{n} {k}' for k, n in sorted(kinds.items()))}) -> {a.out}")


if __name__ == "__main__":
    main()
