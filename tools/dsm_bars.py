# SPDX-License-Identifier: AGPL-3.0-or-later
"""The surface model's long thin things standing high: the railway's portals across a yard, the traffic lights' arms
over a road, gantries (#277).

What stands narrower than TOP m (dsm_spikes.top_hat) at least TH m over its surroundings and HMIN m over the terrain
(over a bus, a tram and its pantograph), joined into pieces of touching cells; a piece LMIN m long or more and WMAX wide
or less, HMAX high at most and standing FREE over what is 2-3 m beside it (not a roof's edge, not a crown's branch), is
a bar, its ends and height kept. A bar is told by what it crosses and what stands at its ends:
- `portal`: across a railway (OSM's railway=rail, light_rail) at CROSS degrees or more, passing over its axis:
  a beam carried on two masts, the overhead line hung from it (north of Hlavní nádraží: 30-38 m, 8 m high);
- `arm`: an end within NEAR of a traffic light the archive has (raw/dtmpoints/city.json 605250, tools/features.py
  `signal`): the light's mast and its arm over the road (16 of 23 looked at, 2026-12-06; most arms have no light of the
  archive's at their ends: they are among the bars);
- `bracket`: passing over a tram track's axis (data/city.graph.json): a pole's arm over the track or the hangers of a
  span across the street, 5.3-7.2 m high (p10-p90). Of 190 such bars in the city (2026-12-06) 60 start at a support the
  archive, the map service or the maintainer has, 1 at a lamp, and 71 of the other 129 have a support on their line
  across the street (15 when moved 12 m along it): a bracket seen from its far end;
- `bar`: the rest (a wall's top, a canopy's edge, a sign gantry, a tree's branch).
Within REACH of a tram track or RAIL_REACH of a railway.

    python -P -E tools/dsm_bars.py                       # -> reports/dsm-bars.json
    python -P -E tools/dsm_bars.py --box=x0,y0,x1,y1     # the tracks in a box of the city frame only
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
import dsm_spikes as D  # noqa: E402
from geo import ORIGIN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "dsm-bars.json")
TH = 1.5          # m over its surroundings (the top-hat)
HMIN = 4.0        # m over the terrain
LMIN = 6.0        # m long
WMAX = 2.5        # m wide (its cells over its length)
REACH = 25.0      # m from a tram track: a junction's traffic lights stand across the road
RAIL_REACH = 15.0
NEAR = 3.0        # m: a bar's end from a traffic light, its centre from the railway it crosses
CROSS = 45.0      # degrees between a portal and the railway under it
OVER = 1.0        # m: a bar passes over a railway's axis where a point of it lies this near one
FREE = 2.0        # m: a bar stands this much over the 90th percentile of what is 2-3 m beside it (not a roof's edge)
HMAX = 11.0       # m over the terrain at most (portals 8 m, the lights' arms 6, gantries 6-8; a roof's edge higher)
PAD = 24          # cells round a tile: a bar is kept by the tile its centre lies in (portals up to 48 m)
SIGNAL = 605250


def rail_lines(frame):
    """OSM's railway tracks (rail, light rail) as polylines of the city frame."""
    import osm_local
    out = []
    for w in osm_local.ways(lambda t: t.get("railway") in ("rail", "light_rail")):
        xs, ys = frame.xy([p["lat"] for p in w["geometry"]], [p["lon"] for p in w["geometry"]])
        out.append([(float(x), float(y)) for x, y in zip(xs, ys)])
    return out


def distance(cells, i0, j0, w, h):
    """Each cell's distance (m) to the nearest of `cells` (column, row) in the block from column i0, row j0."""
    far = np.ones((h, w), bool)
    for i, j in cells:
        if i0 <= i < i0 + w and j0 <= j < j0 + h:
            far[j - j0, i - i0] = False
    return ndimage.distance_transform_edt(far) if not far.all() else np.full((h, w), np.inf)


def bars_in(dsm, dtm, ti, tj, tram, rail):
    """The bars whose centre lies in one 256-cell tile within REACH of a tram track's cells `tram` or RAIL_REACH of a
    railway's `rail` (column, row: those of the tile and its neighbours)."""
    i0, j0 = ti * dsm.tw - PAD, tj * dsm.th - PAD
    w, h = dsm.tw + 2 * PAD, dsm.th + 2 * PAD
    near = (distance(tram, i0, j0, w, h) <= REACH) | (distance(rail, i0, j0, w, h) <= RAIL_REACH)
    s, g, hgt, ce, cn = D.block(dsm, dtm, i0, j0, w, h)
    th = D.top_hat(s, g)
    m = (th >= TH) & (np.nan_to_num(hgt, nan=-99.0) >= HMIN)
    lab, _ = ndimage.label(m, structure=np.ones((3, 3)))
    out = []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None:
            continue
        cells = np.argwhere(lab[sl] == k) + [sl[0].start, sl[1].start]
        if len(cells) < LMIN:
            continue
        xy = np.column_stack([ce[cells[:, 0], cells[:, 1]], cn[cells[:, 0], cells[:, 1]]])
        c = xy.mean(0)
        ax = np.linalg.svd(xy - c, full_matrices=False)[2][0]
        t = (xy - c) @ ax
        ln = float(t.max() - t.min() + 1)
        if ln < LMIN or len(cells) / ln > WMAX:
            continue
        ci, cj = int(math.floor(c[0] - dsm.e0)), int(math.floor(dsm.n0 - c[1]))
        if not (ti * dsm.tw <= ci < (ti + 1) * dsm.tw and tj * dsm.th <= cj < (tj + 1) * dsm.th):
            continue
        if not near[cj - j0, ci - i0]:
            continue
        hb = float(np.nanmedian(hgt[cells[:, 0], cells[:, 1]]))
        if hb > HMAX:
            continue
        # what stands beside it, 2-3 m off its cells: a beam over a road or a yard stands free, a roof's edge or a crown's
        # branch does not
        y0, y1, x0, x1 = max(0, sl[0].start - 3), sl[0].stop + 3, max(0, sl[1].start - 3), sl[1].stop + 3
        own = lab[y0:y1, x0:x1] == k
        ring = ndimage.binary_dilation(own, iterations=3) & ~ndimage.binary_dilation(own, iterations=1)
        side = hgt[y0:y1, x0:x1][ring]
        side = float(np.nanpercentile(side, 90)) if np.isfinite(side).any() else hb
        if hb - side < FREE:
            continue
        a, b = c + ax * t.min(), c + ax * t.max()
        out.append({"a": [round(float(a[0]), 1), round(float(a[1]), 1)], "b": [round(float(b[0]), 1), round(float(b[1]), 1)],
                    "len": round(ln, 1), "wid": round(len(cells) / ln, 2),
                    "h": round(hb, 1), "side": round(side, 1),
                    "top": round(float(np.median(th[cells[:, 0], cells[:, 1]])), 1)})
    return out


def by_tile(cells, tw, th):
    """{(tile column, tile row): [cells]}."""
    out = {}
    for i, j in cells:
        out.setdefault((i // tw, j // th), []).append((i, j))
    return out


def tell(bars, rails, signals, trams=()):
    """Each bar's `kind` (the module's text): rails [(x, y, dx, dy)] in S-JTSK every metre, signals (n, 2) S-JTSK,
    trams (n, 2) S-JTSK the tram tracks' axes every half metre."""
    from scipy.spatial import cKDTree
    rt = cKDTree(np.array([r[:2] for r in rails])) if rails else None
    tt = cKDTree(np.asarray(trams)) if len(trams) else None
    st = cKDTree(signals) if len(signals) else None
    for q in bars:
        a, b = np.array(q["a"]), np.array(q["b"])
        u = (b - a) / max(1e-9, np.hypot(*(b - a)))
        q["kind"] = "bar"
        if st is not None and min(st.query(a)[0], st.query(b)[0]) <= NEAR:
            q["kind"] = "arm"
        if tt is not None and min(tt.query(a + (b - a) * f)[0] for f in np.linspace(0.0, 1.0, max(2, int(q["len"]) + 1))) <= OVER:
            q["kind"] = "bracket"
        if rt is not None:
            # (the railway it passes over nearest square: a portal over a yard's tracks has its centre between two)
            best = None
            for f in np.linspace(0.0, 1.0, max(2, int(q["len"]) + 1)):
                d, i = rt.query(a + (b - a) * f)
                if d <= OVER:
                    ang = math.degrees(math.acos(min(1.0, abs(u[0] * rails[i][2] + u[1] * rails[i][3]))))
                    best = ang if best is None else max(best, ang)
            if best is not None:
                q["cross"] = round(best)
                if best >= CROSS:
                    q["kind"] = "portal"
    return bars


def scan(box=None, log=print):
    from geo import Frame
    from ipr_dsm import IprDsm
    from ipr_dtm import IprDtm
    F = Frame()
    dsm, dtm = IprDsm(), IprDtm()
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as fh:
        tram = D.track_lines(json.load(fh))
    rail = rail_lines(F)
    tt = by_tile(D.line_cells(tram, dsm.e0, dsm.n0, box), dsm.tw, dsm.th)
    rt = by_tile(D.line_cells(rail, dsm.e0, dsm.n0, box), dsm.tw, dsm.th)
    tiles = sorted(set(tt) | set(rt))

    def around(d, ti, tj):
        return [c for a in (-1, 0, 1) for b in (-1, 0, 1) for c in d.get((ti + a, tj + b), ())]
    out, t0 = [], time.time()
    for k, (ti, tj) in enumerate(tiles):
        out += bars_in(dsm, dtm, ti, tj, around(tt, ti, tj), around(rt, ti, tj))
        if len(dsm.tiles) > 64:
            dsm.tiles.clear()
        if len(dtm.tiles) > 64:
            dtm.tiles.clear()
        if k % 100 == 0:
            log(f"{k}/{len(tiles)} tiles, {len(out)} bars, {time.time() - t0:.0f} s")
    rails = []
    for ps in rail:
        for (x0, y0), (x1, y1) in zip(ps, ps[1:]):
            ln = math.hypot(x1 - x0, y1 - y0)
            if ln <= 0:
                continue
            for s in np.arange(0.0, ln, 1.0):
                rails.append((x0 + (x1 - x0) * s / ln + ORIGIN[0], y0 + (y1 - y0) * s / ln + ORIGIN[1], (x1 - x0) / ln, (y1 - y0) / ln))
    with open(os.path.join(ROOT, "raw", "dtmpoints", "city.json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    ll = [(f["geometry"]["y"], f["geometry"]["x"]) for f in raw["features"]
          if f["attributes"].get("ctmtp_kod") == SIGNAL and "geometry" in f]
    xs, ys = F.xy([p[0] for p in ll], [p[1] for p in ll])
    es, ns = F.to_jtsk(xs, ys)
    trams = [(x0 + (x1 - x0) * f + ORIGIN[0], y0 + (y1 - y0) * f + ORIGIN[1]) for ps in tram for (x0, y0), (x1, y1) in zip(ps, ps[1:])
             for f in np.arange(0.0, 1.0, 0.5 / max(0.5, math.hypot(x1 - x0, y1 - y0)))]
    return tell(out, rails, np.column_stack([np.ravel(es), np.ravel(ns)]), trams)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--box", help="x0,y0,x1,y1 in the city frame: the tracks inside it only")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    box = [float(v) for v in a.box.split(",")] if a.box else None
    out = scan(box, log=lambda s: print(s, flush=True))
    from atomic import replacing
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with replacing(a.out, "w", encoding="utf-8") as fh:
        json.dump({"th": TH, "hmin": HMIN, "lmin": LMIN, "wmax": WMAX, "box": box, "bars": out}, fh)
    kinds = {}
    for q in out:
        kinds[q["kind"]] = kinds.get(q["kind"], 0) + 1
    print(f"{len(out)} bars ({', '.join(f'{n} {k}' for k, n in sorted(kinds.items()))}) -> {a.out}")


if __name__ == "__main__":
    main()
