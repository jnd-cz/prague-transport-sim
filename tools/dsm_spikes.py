# SPDX-License-Identifier: AGPL-3.0-or-later
"""The surface model's narrow spikes along the tram tracks: where a pole, a mast or a lamp may stand (#277).

IPR's 1 m surface model (tools/ipr_dsm.py) less IPR's terrain (tools/ipr_dtm.py) and its 0.13 m offset (#1052) is the
height of what stands on the ground. A thin pole is mostly lost in the photogrammetry: of the poles the TI map service
places, 17 % of DPP's tram poles, 41 % of Správa železnic's masts and 33 % of the service's lamps have a spike within
2 m, against 1-2 % of points on and beside the tracks with nothing known there (docs/knowledge.md, IPR's surface
model). So a spike is a candidate to confirm on the orthophoto, never a pole by itself.

A spike: a local maximum of the top-hat (what stands narrower than a disc of TOP m: on a deck as on the ground) at
least TH_LOW, within REACH of a track's axis. A pole-like one (pole_like) stands RISE over the 75th percentile of
the heights 2.5-4.5 m round it and LOW over the terrain, AXIS or more from a track's axis (a tram or a bus on it reads
3-6 m), at most FOOT cells within 3 m over half its top-hat (not a crown), and stands alone: at most BUSY_MAX of the
cells 2.5-6 m out 1.5 m over its ring (a row of trees, a crowded square) and OTHERS other spikes there (a tree's twigs).
On the maintainer's 13 pole cards, where every pole was clicked (#277), 13 of the 20 pole-like spikes no other source
explains stand on a clicked pole and 12 of the 213 poles have one; over the city's tracks 55 % of the pole-like spikes
stand on a support, a lamp or a sign of the archive, the map service or OSM (2026-12-06).

    python -P -E tools/dsm_spikes.py                 # every track of data/city.graph.json -> reports/dsm-spikes.json
    python -P -E tools/dsm_spikes.py --box=x0,y0,x1,y1   # the tracks in a box of the city frame only
    python -P -E tools/dsm_spikes.py --all           # every spike with its measures, pole-like or not (calibration)
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from geo import ORIGIN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "dsm-spikes.json")
OFFSET = 0.13     # the surface model over the terrain on open street (docs/knowledge.md, IPR's surface model, #1052)
TOP = 3           # the top-hat's disc, m: a pole or a lamp's head is narrower, a roof, a deck or a crown wider
TH_LOW = 1.0      # the least top-hat a spike is kept with
REACH = 14.0      # from a track's axis: the poles stand 2-9 m out, a span's wall up to 14
RING = (2.5, 4.5)  # the ring a spike's rise is read over, m
BUSY = (2.5, 6.0)  # the annulus a spike's clutter is read in, m
RISE = 2.0        # pole-like: m over the ring's 75th percentile
LOW = 3.0         # m over the terrain
AXIS = 1.5        # m from a track's axis at least
FOOT = 6          # cells within 3 m over half its top-hat at most (a pole's: 1-5, p10-p90 at the service's poles)
BUSY_MAX = 0.10   # share of the annulus standing 1.5 m over the ring at most
OTHERS = 1        # other spikes in the annulus at most
PAD = 8


def track_lines(graph):
    """The tracks of data/city.graph.json as polylines of the city frame."""
    import track_graph
    return [track_graph.edge_points(graph, i) for i in range(len(graph["edges"]["a"]))]


def line_cells(lines, e0, n0, box=None):
    """The DSM cells (column, row) the polylines `lines` (city frame) pass, every 0.5 m; inside `box` (x0, y0, x1, y1) or
    one of a list of them only, where one is given."""
    boxes = [box] if box and not isinstance(box[0], (list, tuple)) else box
    out = set()
    for ps in lines:
        for (x0, y0), (x1, y1) in zip(ps, ps[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.5))
            for k in range(n + 1):
                x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
                if boxes and not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes):
                    continue
                out.add((int(math.floor(x + ORIGIN[0] - e0)), int(math.floor(n0 - (y + ORIGIN[1])))))
    return out


def top_hat(s, g, top=None):
    """The surface `s` less its opening by a disc of `top` m (TOP): what stands narrower than the disc, on the ground or
    on a deck alike (the terrain has the decks taken out: a lamp on the magistrála stands 7 m "over the terrain"). No
    surface reads as the terrain `g`."""
    top = TOP if top is None else top
    S = np.where(np.isnan(s), g, s)
    S = np.where(np.isnan(S), np.nanmin(S) if np.isfinite(S).any() else 0.0, S)
    dy, dx = np.mgrid[-top:top + 1, -top:top + 1]
    return S - ndimage.grey_opening(S, footprint=np.hypot(dx, dy) <= top + 0.01)


def block(dsm, dtm, i0, j0, w, h):
    """(surface, terrain, height over the terrain, cell centres' E, N) of the block of cells from column i0, row j0."""
    ii, jj = np.meshgrid(np.arange(i0, i0 + w), np.arange(j0, j0 + h))
    s = dsm.cells(ii, jj)
    ce, cn = dsm.e0 + ii + 0.5, dsm.n0 - jj - 0.5
    g = dtm.sample(ce.ravel(), cn.ravel()).reshape(s.shape)
    return s, g, s - g - OFFSET, ce, cn


def pole_like(q):
    """Whether a spike (spikes_in's record) is pole-like (the module's text)."""
    return (q["rise"] >= RISE and q["h"] >= LOW and q["track"] >= AXIS and q["foot"] <= FOOT and q["busy"] <= BUSY_MAX
            and q["others"] <= OTHERS)


def spikes_in(dsm, dtm, ti, tj, tracks):
    """The spikes of one 256-cell tile of the surface model near the tracks in it."""
    i0, j0 = ti * dsm.tw - PAD, tj * dsm.th - PAD
    w, h = dsm.tw + 2 * PAD, dsm.th + 2 * PAD
    s, g, hgt, ce, cn = block(dsm, dtm, i0, j0, w, h)
    near = np.ones(s.shape, bool)
    for i, j in tracks:
        if i0 <= i < i0 + w and j0 <= j < j0 + h:
            near[j - j0, i - i0] = False
    dist = ndimage.distance_transform_edt(near)
    th = top_hat(s, g)
    peak = (th >= ndimage.maximum_filter(th, size=3)) & (th >= TH_LOW) & (dist <= REACH) & ~np.isnan(s)
    peak[:PAD, :] = peak[-PAD:, :] = False
    peak[:, :PAD] = peak[:, -PAD:] = False
    out = []
    r = int(math.ceil(RING[1]))
    dy, dx = np.mgrid[-r:r + 1, -r:r + 1]
    rr = np.hypot(dx, dy)
    ring, foot = (rr >= RING[0]) & (rr <= RING[1]), rr <= 3.0
    b = int(BUSY[1])
    by, bx = np.mgrid[-b:b + 1, -b:b + 1]
    br = np.hypot(bx, by)
    annulus = (br >= BUSY[0]) & (br <= BUSY[1])
    for j, i in zip(*np.nonzero(peak)):
        rv = hgt[j - r:j + r + 1, i - r:i + r + 1][ring]
        if np.isnan(rv).mean() > 0.5:
            continue
        v, t = float(hgt[j, i]), float(th[j, i])
        p75, med = float(np.nanpercentile(rv, 75)), float(np.nanmedian(rv))
        fp = int(np.sum(foot & (th[j - r:j + r + 1, i - r:i + r + 1] > 0.5 * t)))
        # the clutter round it: the share of the cells 2.5-6 m out standing 1.5 m over the ring (a crown, a row of trees, a
        # crowded square), and the other spikes there (a tree's twigs)
        bw = hgt[j - b:j + b + 1, i - b:i + b + 1][annulus]
        busy = float(np.nanmean(bw > med + 1.5)) if np.isfinite(bw).any() else 1.0
        others = int(np.sum(peak[j - b:j + b + 1, i - b:i + b + 1][annulus]))
        out.append({"e": round(float(ce[j, i]), 1), "n": round(float(cn[j, i]), 1), "h": round(v, 1),
                    "top": round(t, 1), "rise": round(v - p75, 1), "ring": round(med, 1), "foot": fp,
                    "busy": round(busy, 2), "others": others, "track": round(float(dist[j, i]), 1)})
    return out


def scan(box=None, log=print, every=False):
    """The spikes along the tracks (in `box`, or a list of boxes): the pole-like ones, or `every` one."""
    from ipr_dsm import IprDsm
    from ipr_dtm import IprDtm
    dsm, dtm = IprDsm(), IprDtm()
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as fh:
        graph = json.load(fh)
    cells = line_cells(track_lines(graph), dsm.e0, dsm.n0, box)
    tiles = {}
    for i, j in cells:
        tiles.setdefault((i // dsm.tw, j // dsm.th), []).append((i, j))
    # (a tile's spikes need the tracks in its padded block: those of the neighbouring tiles within PAD too)
    out, t0 = [], time.time()
    for k, (ti, tj) in enumerate(sorted(tiles)):
        tr = [c for a in (-1, 0, 1) for b in (-1, 0, 1) for c in tiles.get((ti + a, tj + b), ())
              if ti * dsm.tw - PAD <= c[0] < (ti + 1) * dsm.tw + PAD and tj * dsm.th - PAD <= c[1] < (tj + 1) * dsm.th + PAD]
        out += [q for q in spikes_in(dsm, dtm, ti, tj, tr) if every or pole_like(q)]
        if len(dsm.tiles) > 64:
            dsm.tiles.clear()
        if len(dtm.tiles) > 64:
            dtm.tiles.clear()
        if k % 50 == 0:
            log(f"{k}/{len(tiles)} tiles, {len(out)} spikes, {time.time() - t0:.0f} s")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--box", help="x0,y0,x1,y1 in the city frame: the tracks inside it only")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--all", action="store_true", help="every spike, pole-like or not, with its measures")
    a = ap.parse_args()
    box = [float(v) for v in a.box.split(",")] if a.box else None
    out = scan(box, log=lambda s: print(s, flush=True), every=a.all)
    from atomic import replacing
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with replacing(a.out, "w", encoding="utf-8") as fh:
        json.dump({"offset": OFFSET, "top": TOP, "rise": RISE, "low": LOW, "axis": AXIS, "foot": FOOT, "busy": BUSY_MAX,
                   "others": OTHERS, "reach": REACH, "box": box, "all": a.all, "spikes": out}, fh)
    print(f"{len(out)} spikes -> {a.out}")


if __name__ == "__main__":
    main()
