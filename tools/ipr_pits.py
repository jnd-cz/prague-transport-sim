# SPDX-License-Identifier: AGPL-3.0-or-later
"""Narrow deep pits in IPR's 2023 lidar under the survey's streets, filled from their rim (#867), its ramps under a
deck's end, cut down to the street's own level (#996), and its falls before a deck's end, filled up to the deck (#733).

IPR's 1 m raster (tools/ipr_dtm.py) holds pits a few metres across with vertical sides and flat floors, 1-14 m deep,
inside the survey's level-0 roads and sidewalks, where ČÚZK's DMR 5G (the 2009-2013 lidar) has level street: open
excavations or shafts at the time of the 2023 flight, no street the player drives, walks or sees. The scan of
2026-11-26 (#867: the five lines' tiles) found 30 road and sidewalk pits the published ground showed 0.5 m or more
deep; 30 of the 34 roads' and sidewalks' pits 2 m or more deep are absent from DMR 5G. A pit in both lidars is a real
sunken part: of the 133 road, sidewalk and parking pits the rule filled at first (batch E's first build, 2026-11-27,
#757), DMR 5G has 20 too, among them the garage ramp on Na Vápence (3869, -18), 3.0 m deep, built flat (groundPlaces
`na-vapence-garage-ramp`: the road ramp from an underground car park, maintainer, #779).

A **pit** is a connected set of cells at least SKIRT under IPR's grey closing with a disc of radius R cells (the
cells a 9 m disc cannot reach into), DEEP or more at its deepest, no side over LONG_SIDE (longer ones are trenches,
ramps and cuttings, most of those under the streets in both lidars). Its **street cells** are those in a level-0 survey
area of a STREET class; its class, the class most of them are in. It is **filled** when
- at most SHARE of its cells lie in a level-0 KEEP area (stairs, walls: a stair's well, a wall's foot) or in a level -1
  area other than DEEP_UNDER (an underpass, its stairs: a pit over one may be its open well; a tunnel or the metro under
  the street says nothing of it, and a deck or a roof over it stands on the level-0 area's ground);
- ON_STREET or more of its cells are street cells, DEEP or more deep at the deepest of them (a pit beside the street,
  or deep only off it, stays: it matters most on the streets the player's tram, cars and
  walkers use, maintainer, #867);
- its rim (the cells RIM m outside, on its own class and in no pit: a kerb beside it steps, the other side is not its
  level) holds MIN_RIM cells or more and lies on a plane within RIM_ROUGH (p90);
- the survey's own outline heights within SURVEY_NEAR (their plane, survey_level) stand at most SURVEY_OFF under that
  plane and SURVEY_OVER over it (the survey does not put the street down into the pit);
- DMR 5G at the deepest street cell stands within DMR_LEVEL of the plane (for 'paved' areas, whose yards and
  forecourts hold 22 sunken parts in both lidars, maintainer, #867; for every
  street class since batch E, #757: a garage ramp, a light well; without DMR 5G there the pit stays).
Its street cells under the plane take the plane's height; its cells off the survey stay.

A **ramp** is the raster climbing under a deck's end (#996). The lidar sees no ground under a deck where it lands, and
the raster joins the street under it to the ground beyond the deck's end with a slope. At Slánská, line 9
(-8265, -1438), it climbs from the street's 340 m to the approach road's 346.6 m in about 10 m, from 5 m into the
road under the bridge. The survey has the road and its sidewalk at 339.3-340.8 m up to the abutment's foot (its
footing, layer 010000018303, rises from the sidewalk's back edge to the deck's end within 2.3 m), and DMR 5G has the
street level there too. Of the survey's level-0 street outline points on the five lines, the raster stands 1 m or
more over 1.0 % in the open and over 9.5 % under a deck within 2 m of its edge (#996). A ramp is a connected set of
a level-0 street area's cells under a survey deck (an area of level 1 and above but a roof) or within DECK_EDGE of
one, RAMP_OVER or more over the area's own level, RAMP_HIGH or more at the highest. The area's own level is
survey_level of its outline points within SURVEY_NEAR, but those BED_OVER or more over the raster: an outline
climbing into the deck (#761); within their heights. The class's level would mix in the approach road beyond the
footing, the same class on the same level. Each class's connected part of it is **filled** when
- CLEAR_SHARE or more of the street's cells under the ramp's decks lie DECK_CLEAR or more under the deck's own level.
  Otherwise the raster there is the deck's top: a cover over a passage (#873), or a bridge IPR kept;
- its rim (the cells RIM m outside, on its class and on no ramp) holds MIN_RIM cells or more;
- the area's own level at its highest cell stands within RAMP_SURVEY of the height the part takes there.
Its cells, and those between it and its rim, take heights from the rim (from_rim: each the mean of its neighbours,
the rim held, the footing's side free) where the raster stands over them. DMR 5G at the highest cell is logged and
not asked: under a deck it is no measured ground either (at Slánská it climbs from the deck's end and stands 3 m
under the approach road).

A **fall** is the other way round (#733): the raster has no bridges, and it joins the ground the deck spans to the
street beyond its end with a slope that begins up to 9 m out on the street. At Pod Jezerkou (1608, -3558) the street
stands at 205.9 m up to the deck over Botic, by the survey's own street lines, and the raster falls from there to the
brook's 202.5 m; the road and the sidewalks dipped 3.6 m before the deck, the rails beside them held. A fall is a
connected set of a level-0 street's cells FALL_UNDER or more under the level of the area's own outline (outline_level),
FALL_DEEP or more at the deepest, that reaches a deck (within DECK_EDGE of one) and goes no further than FALL_REACH
from it. One that goes further at the first of FALL_UNDER is taken at the next: a sidewalk a little lower than its
outline all along joined Pod Jezerkou's southern fall for 24 m. Only cells whose outline's level lies within FALL_JOIN
of the nearest deck's, and FALL_GRADE a metre from it, are asked: a street that passes under the deck stands a storey
lower, and one beside a ramp behind its wall, by Florenc's Wilsonova (1200, 458), too. It is **filled** when
- its rim (the cells RIM m outside, on a street and under no deck) holds FALL_RIM cells or more, and the raster there
  stands within RAMP_SURVEY of the outline's level (their median): the street is at that level beyond the fall;
- IPR's surface model, which has the bridges, does not see the ground down there too: over the cells filled by
  SEEN_DEEP or more it stands SEEN_LOW or more under the fill at most at half of them. Of the 406 falls the rest of the
  rule found in the city (2026-12-20) it stood so at 19, the sunken car ramps by Hlavní nádraží (1067, -300) among
  them, and within 0.5 m of the fill or over it (cars, trees) at 380 of the others.
Its cells, and those between it and its rim, take heights from the rim and the deck's edge together (from_rim), where
the raster stands under them: the street runs from its own ground to the deck without a dip. The falls are found on
the raster with the pits filled and the ramps cut, and have the last word where a ramp's cut took such a street down.

The fills are one file for the city, data/ipr.fills.json (FILLS): the pits and ramps from every line's survey
(data/line*.dtm.json), the falls from the city's (data/city.dtm.json, where it is built; else the lines'),
read by every reader of IPR (ipr_dtm.IprDtm: tile() and fill()), so the street surface, the city mesh, the walls and
the beds read one ground. It is built after every line's survey and before the heights (tools/rebuild.py); the steps
before it (tools/dtm.py, tools/track_styles.py's open_track) read the raster as it is (IprDtm(fills=None)). Each pit
the rule kept, with the reason, is in the file's `kept`, each ramp in `rampsKept`, each fall in `fallsKept` (a
heuristic logs what it decided).

    python -P -E tools/ipr_pits.py              # data/ipr.fills.json from every line's survey
    python -P -E tools/ipr_pits.py --check      # the pits and ramps it fills left in the raster as the readers see it
(tools/bench/street_pits.py: those left, and those the written ground shows)
"""
import glob
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from ipr_dtm import FILLS  # noqa: E402  (data/ipr.fills.json)
STREET = ("road", "sidewalk", "tram", "platform", "island", "median", "cycle", "parking", "paved")
KEEP = ("stairs", "wall")
DEEP_UNDER = ("tunnel",)  # level -1 classes that say nothing of the street over them (and every level under -1: metro)
R = 4  # cells: the closing disc's radius
SKIRT = 0.3  # m under the closing: the pit's cells
DEEP = 1.0  # m: the pit's depth at its deepest
LONG_SIDE = 16  # cells (m): a longer one is a trench (most under the streets are in both lidars: real)
MARGIN = 12  # cells read round a tile
RIM = (1, 3)  # m outside the pit: the rim
MIN_RIM = 8  # rim cells on the pit's class
RIM_ROUGH = 0.5  # m: the rim's p90 off its plane
SURVEY_OFF, SURVEY_OVER = 0.5, 1.5  # m: the survey's outline heights under the rim's plane, over it, at most
SURVEY_NEAR = 15.0  # m: the outline heights read round the pit
SHARE = 0.25  # the share of a pit's cells in stairs or walls, or under an area below ground, that keeps it
ON_STREET = 0.5  # the share of a pit's cells in street areas, at least: most of it in the street
DMR_LEVEL = 0.5  # m: DMR 5G under the plane at the deepest cell, at most (deeper: the pit is in both lidars)
NO, KEPT, OTHER = 0, 254, 255  # class codes: none, a KEEP area, an area just below ground (an underpass)
# the ramps under a deck's end (#996)
DECK_EDGE = 1.5  # m round a deck: still under its edge (ground_mesh.DECK_EDGE, a wall's hold)
RAMP_OVER = 0.5  # m over the street area's own level: a ramp's cell
RAMP_HIGH = 1.0  # m: a ramp's highest cell over the street's level, at least
BED_OVER = 2.0  # m: an outline point this far over the raster climbs into the deck over it (ground_mesh.BED_OVER, #761)
DECK_CLEAR = 1.0  # m: the raster this far under the deck's level is the ground under the deck, not the deck's top
CLEAR_SHARE = 0.8  # the share of the street's cells under a ramp's decks that lie DECK_CLEAR under them, at least
# (the scan's places, #996: the ramps 0.86-1.0, Slánská 0.91, Jiráskovo náměstí 0.86; the covers and the bridges IPR
# kept 0.0-0.6: Národní divadlo 0.14-0.28, the tram tunnel under Wilsonova 0.58, Přístaviště 0-0.31)
RAMP_SURVEY = 0.5  # m: the area's own level at the ramp's highest cell off its rim's plane, at most
# the falls before a deck's end (#733)
FALL_UNDER, FALL_DEEP = (0.2, 0.4, 0.8), 0.4  # m under the level of the street's outline: a fall's cells (the first of
# these at which it ends within FALL_REACH), its deepest
FALL_REACH = 20.0  # m from the deck: a fall goes no further (one that does is another level, or the survey's error)
FALL_RIM = 3  # cells: its rim, at least (a sidewalk or a paved strip 1-2 m across has no more)
FALL_JOIN, FALL_GRADE = 1.0, 0.08  # m, and m a metre from the deck: its end off the outline's level, at most
SEEN_LOW, SEEN_DEEP = 0.7, 1.0  # m: the surface model this far under a fill sees the ground there; the cells asked
OUTLINE_STEP = 2.0  # m between the points read along an outline (outline_level)


def disc(r=R):
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return np.hypot(yy, xx) <= r + 0.01


def pits(a, cls, survey_z=None, dmr=None):
    """The pits of window a (heights, NaN where no ground; rows north to south) and the rule's verdict on each.
    cls: uint8 class codes per cell (1 + STREET's index, NO, KEPT, OTHER). survey_z(j, i): the survey's outline height
    near cell (row j, column i), NaN where it has none (None: not checked). dmr(j, i): DMR 5G there (None: no DMR).
    Returns [{"j", "i", "depth", "top" (the closing there), "street" (the share of its cells in street areas), "class", "rim", "rough", "survey", "dmr", "cells": (rows, cols, heights), "kept", "round"}]:
    "kept" is None for a pit to fill, else why it stays; "round" is a street pit's surroundings, (rows, cols) of the
    cells RIM m outside it that are in no pit, whatever their class (tools/bench/street_pits.py reads the ground there)."""
    from scipy import ndimage
    ok = ~np.isnan(a)
    if not ok.any():
        return []
    hi = float(np.nanmax(a)) + 1
    af = np.where(ok, a, hi)
    cl = ndimage.grey_closing(af, footprint=disc())
    dep = cl - af
    dep[~ok] = 0
    lab, n = ndimage.label(dep >= SKIRT, structure=np.ones((3, 3)))
    out = []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None:
            continue
        m = lab == k
        jj, ii = np.nonzero(m)
        dd = dep[jj, ii]
        if dd.max() < DEEP:
            continue
        side = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start)
        if side > LONG_SIDE:
            continue  # (a trench, a ramp, a cutting: no pit)
        pc = cls[jj, ii]
        st = (pc >= 1) & (pc <= len(STREET))
        d = int(np.argmax(np.where(st, dd, -1.0))) if st.any() else int(np.argmax(dd))
        dj, di = int(jj[d]), int(ii[d])
        p = {"j": dj, "i": di, "depth": round(float(dd[d]), 2), "top": round(float(cl[dj, di]), 2), "class": None, "rim": None, "rough": None,
             "survey": None, "dmr": None, "kept": None, "cells": None, "street": None, "round": None}
        out.append(p)
        if st.any():
            c = int(np.bincount(pc[st]).argmax())  # (the street's class most of its street cells are in)
            p["class"] = STREET[c - 1]
            p["round"] = np.nonzero(ndimage.binary_dilation(m, iterations=RIM[1]) & ~ndimage.binary_dilation(m, iterations=RIM[0])
                                    & ok & (dep < SKIRT))
        if (pc == KEPT).mean() > SHARE:
            p["kept"] = "stairs or a wall"
            continue
        if (pc == OTHER).mean() > SHARE:
            p["kept"] = "under the ground's level"
            continue
        p["street"] = round(float(st.mean()), 2)
        if st.mean() < ON_STREET or dd[d] < DEEP:  # (a pit beside the street: answer 2)
            p["kept"] = "off the street"
            continue
        ring = ndimage.binary_dilation(m, iterations=RIM[1]) & ~ndimage.binary_dilation(m, iterations=RIM[0]) & ok & (cls == c) & (dep < SKIRT)
        rj, ri = np.nonzero(ring)
        if len(rj) < MIN_RIM:
            p["kept"] = "no rim"
            continue
        A = np.c_[ri - di, rj - dj, np.ones(len(ri))]
        coef = np.linalg.lstsq(A, af[rj, ri], rcond=None)[0]
        rough = float(np.percentile(np.abs(af[rj, ri] - A @ coef), 90))
        p["rim"], p["rough"] = round(float(coef[2]), 2), round(rough, 2)
        if rough > RIM_ROUGH:
            p["kept"] = "rim not level"
            continue
        if survey_z is not None:
            z = survey_z(dj, di)
            p["survey"] = None if z != z else round(float(z), 2)
            if z != z or not -SURVEY_OFF <= z - coef[2] <= SURVEY_OVER:
                p["kept"] = "not at the survey's level"
                continue
        z = dmr(dj, di) if dmr else float("nan")
        p["dmr"] = None if z != z else round(float(z), 2)
        if z != z or coef[2] - z > DMR_LEVEL:
            p["kept"] = "in DMR 5G too"
            continue
        plane = coef[0] * (ii - di) + coef[1] * (jj - dj) + coef[2]
        low = (a[jj, ii] < plane) & st  # (the street's cells: those off the survey stay, #867 answer 2)
        p["cells"] = (jj[low], ii[low], plane[low].astype(np.float32))
    return out


def ramps(a, cls, deck, level_at, deck_at, dmr=None):
    """The ramps under a deck's end in window a (heights, NaN where no ground; rows north to south) and the rule's
    verdict on each class's part of each (#996). cls: uint8 class codes per cell, as pits'. deck: int codes of the deck
    over each cell (0: none); a cell within DECK_EDGE of one is under it too. level_at(j, i): the street area's own level
    at cell (row j, column i), NaN without one; deck_at(j, i): the deck's level over the cell, NaN where none is over it.
    dmr(j, i): DMR 5G there (logged).
    Returns [{"kind": "ramp", "j", "i" (its highest cell), "class", "high", "clear", "rim", "rough", "survey", "dmr",
    "cells": (rows, cols, heights), "kept", "round": None}]: "kept" is None for a ramp to fill, else why it stays."""
    from scipy import ndimage
    ok = ~np.isnan(a)
    street = (cls >= 1) & (cls <= len(STREET)) & ok
    st = street & (ndimage.distance_transform_edt(deck == 0) <= DECK_EDGE)
    if not st.any():
        return []
    jj, ii = np.nonzero(st)
    over = np.full(a.shape, np.nan)
    over[jj, ii] = a[jj, ii] - np.array([level_at(j, i) for j, i in zip(jj.tolist(), ii.tolist())], float)
    raised = np.nan_to_num(over, nan=-1.0) >= RAMP_OVER
    lab, _ = ndimage.label(raised, structure=np.ones((3, 3)))
    out, top = [], {}
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None:
            continue
        m = lab == k
        rj, ri = np.nonzero(m)
        if over[rj, ri].max() < RAMP_HIGH:
            continue
        # (the deck's top or the ground under it: judged on all the street's cells under the decks over the ramp. Its
        # own cells may be only the ramp's top, where the raster meets the deck's end: Zahradní Město's sidewalk under
        # the railway bridge, line 22 (5514, -3592), 5 m over the street in the last 2 m before the deck's edge)
        ds = np.unique(deck[rj, ri])
        cj, ci = np.nonzero(street & np.isin(deck, ds[ds > 0]))
        step = max(1, len(cj) // 2000)
        cj, ci = cj[::step], ci[::step]
        for j, i in zip(cj.tolist(), ci.tolist()):
            if (j, i) not in top:
                top[(j, i)] = deck_at(j, i)
        dz = np.array([top[(j, i)] for j, i in zip(cj.tolist(), ci.tolist())], float)
        has = np.isfinite(dz)
        clear = float(np.mean(dz[has] - a[cj[has], ci[has]] >= DECK_CLEAR)) if has.any() else 0.0
        for c in np.unique(cls[rj, ri]).tolist():
            part, n_part = ndimage.label(m & (cls == c), structure=np.ones((3, 3)))
            for q in range(1, n_part + 1):
                mc = part == q
                cj, ci = np.nonzero(mc)
                h = over[cj, ci]
                e = int(np.argmax(h))
                dj, di = int(cj[e]), int(ci[e])
                p = {"kind": "ramp", "j": dj, "i": di, "class": STREET[c - 1], "high": round(float(h[e]), 2),
                     "clear": round(clear, 2), "rim": None, "rough": None, "survey": round(float(a[dj, di] - h[e]), 2),
                     "dmr": None, "kept": None, "cells": None, "round": None}
                out.append(p)
                z = dmr(dj, di) if dmr else float("nan")
                p["dmr"] = None if z != z else round(float(z), 2)
                if clear < CLEAR_SHARE:
                    p["kept"] = "the deck's top"
                    continue
                ring = (ndimage.binary_dilation(mc, iterations=RIM[1]) & ~ndimage.binary_dilation(mc, iterations=RIM[0])
                        & ok & (cls == c) & ~raised)
                gj, gi = np.nonzero(ring)
                if len(gj) < MIN_RIM:
                    p["kept"] = "no rim"
                    continue
                A = np.c_[gi - di, gj - dj, np.ones(len(gi))]  # (the rim's plane: logged, how far its street bends)
                p["rough"] = round(float(np.percentile(np.abs(a[gj, gi] - A @ np.linalg.lstsq(A, a[gj, gi], rcond=None)[0]), 90)), 2)
                # (the cells between the part and its rim, the raster's smear of the ramp's foot, take heights too)
                dom = mc | (ndimage.binary_dilation(mc, iterations=RIM[0]) & ok & (cls == c) & ~raised & ~ring)
                fj, fi = np.nonzero(dom)
                zf = from_rim(a, dom, ring)
                at = int(np.flatnonzero((fj == dj) & (fi == di))[0])
                p["rim"] = None if zf[at] != zf[at] else round(float(zf[at]), 2)
                if zf[at] != zf[at] or abs(p["survey"] - zf[at]) > RAMP_SURVEY:
                    p["kept"] = "not at the survey's level"
                    continue
                high = a[fj, fi] > zf + 0.01
                p["cells"] = (fj[high], fi[high], zf[high].astype(np.float32))
    return out


def falls(a, cls, deck, level_at, deck_at, seen=None):
    """The falls before a deck's end in window a (heights, NaN where no ground; rows north to south) and the rule's
    verdict on each (#733). cls, deck: as ramps'. level_at(rows, cols): the street areas' outline levels at cells
    (outline_level), NaN without one; deck_at(rows, cols): the decks' levels at cells they cover; seen(rows, cols): the
    surface model at cells (None: not asked).
    Returns [{"kind": "fall", "j", "i" (its deepest cell), "class", "deep", "reach" (m from the deck), "join" (the
    deck's level less the outline's), "rim" (the raster less the outline's level there), "seen" (the surface model less
    the fill, the median of the cells filled deep), "cells": (rows, cols,
    heights), "kept", "round": None}]: "kept" is None for a fall to fill, else why it stays."""
    from scipy import ndimage
    ok = ~np.isnan(a)
    street = (cls >= 1) & (cls <= len(STREET)) & ok & (deck == 0)
    if not street.any() or not (deck > 0).any():
        return []
    far, (nj, ni) = ndimage.distance_transform_edt(deck == 0, return_indices=True)
    st = street & (far <= FALL_REACH + RIM[1] + 2)
    if not st.any():
        return []
    level, join = np.full(a.shape, np.nan), np.full(a.shape, np.nan)  # (join: the nearest deck's level less the outline's)
    level[st] = level_at(*np.nonzero(st))
    join[st] = deck_at(nj[st], ni[st]) - level[st]
    with np.errstate(invalid="ignore"):
        st &= np.abs(join) <= FALL_JOIN + FALL_GRADE * far
        under = level - a
        low = st & (under >= FALL_UNDER[0])
    out, sets = [], []
    todo = [(0, low)]
    while todo:
        at, mask = todo.pop()
        lab, _ = ndimage.label(mask, structure=np.ones((3, 3)))
        for k, sl in enumerate(ndimage.find_objects(lab), 1):
            m = lab[sl] == k
            if far[sl][m].min() > DECK_EDGE or under[sl][m].max() < FALL_DEEP:
                continue
            if far[sl][m].max() > FALL_REACH and at + 1 < len(FALL_UNDER):
                part = np.zeros(a.shape, bool)
                part[sl] = m & (under[sl] >= FALL_UNDER[at + 1])
                todo.append((at + 1, part))
                continue
            # (its own window: a tile has thousands of such sets, and a city hundreds of tiles)
            w = tuple(slice(max(s.start - RIM[1] - 2, 0), s.stop + RIM[1] + 2) for s in sl)
            m = np.zeros(a[w].shape, bool)
            m[tuple(slice(s.start - v.start, s.stop - v.start) for s, v in zip(sl, w))] = lab[sl] == k
            sets.append((w, m, FALL_UNDER[at]))
    for w, m, least in sets:
        A, dk, fr = a[w], deck[w], far[w]
        with np.errstate(invalid="ignore"):
            deep = st[w] & (under[w] >= least)
        cj, ci = np.nonzero(m)
        e = int(np.argmax(under[w][m]))
        j0, i0 = w[0].start, w[1].start
        c = int(np.bincount(cls[w][m]).argmax())
        p = {"kind": "fall", "j": int(cj[e]) + j0, "i": int(ci[e]) + i0, "class": STREET[c - 1],
             "deep": round(float(under[w][m].max()), 2), "reach": round(float(fr[m].max()), 1), "join": None, "rim": None,
             "seen": None, "dmr": None, "kept": None, "cells": None, "round": None}
        out.append(p)
        if p["reach"] > FALL_REACH:
            p["kept"] = "runs on"
            continue
        # (the deck's cells along it, each at the deck's own level there)
        edge = ndimage.binary_dilation(m, iterations=2) & (dk > 0)
        Z = np.where(edge, np.nan, A)
        ej, ei = np.nonzero(edge)
        Z[ej, ei] = deck_at(ej + j0, ei + i0)
        edge &= np.isfinite(Z)
        lv = level[w]
        p["join"] = round(float(np.median(join[w][m & (fr <= DECK_EDGE)])), 2)
        ring = (ndimage.binary_dilation(m, iterations=RIM[1]) & ~ndimage.binary_dilation(m, iterations=RIM[0])
                & st[w] & ~deep)
        if ring.sum() < FALL_RIM:
            p["kept"] = "no rim"
            continue
        p["rim"] = round(float(np.median((A - lv)[ring])), 2)
        if abs(p["rim"]) > RAMP_SURVEY:
            p["kept"] = "not at the survey's level"
            continue
        dom = m | (ndimage.binary_dilation(m, iterations=RIM[0]) & st[w] & ~deep & ~ring)
        zf = from_rim(Z, dom, ring | edge)
        fj, fi = np.nonzero(dom)
        with np.errstate(invalid="ignore"):
            up = A[fj, fi] < zf - 0.01
        gj, gi, zf, was = fj[up] + j0, fi[up] + i0, zf[up], A[fj, fi][up]
        if seen is not None and len(gj):
            ask = zf - was >= SEEN_DEEP
            ask = ask if ask.any() else np.ones(len(ask), bool)
            s = np.asarray(seen(gj[ask], gi[ask]), float) - zf[ask]
            if np.isfinite(s).any():
                p["seen"] = round(float(np.nanmedian(s)), 2)
                if p["seen"] < -SEEN_LOW:
                    p["kept"] = "seen down there"
                    continue
        p["cells"] = (gj, gi, zf.astype(np.float32))
    return out


def from_rim(a, part, rim):
    """Heights for a ramp part's cells (in np.nonzero(part)'s order) from its rim's: each the mean of its eight
    neighbours in the part or on the rim, the rim's held at the raster's heights and the part's other sides free (the
    footing's, the deck's end: the street goes on at its own level up to them). A plane did not do: a sidewalk along
    an abutment turns the corner up its side, Slánská's 8671 from 341.5 m in the west to 338.4 m in the east, its rim
    0.67 m off a plane (p90). NaN where a cell reaches no rim."""
    from scipy import sparse
    from scipy.sparse.linalg import spsolve
    pj, pi = np.nonzero(part)
    idx = -np.ones(part.shape, np.int64)
    idx[pj, pi] = np.arange(len(pj))
    rows, cols, vals = [], [], []
    deg = np.zeros(len(pj))
    rhs = np.zeros(len(pj))
    H, W = part.shape
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if not dy and not dx:
                continue
            nj, ni = pj + dy, pi + dx
            inside = (nj >= 0) & (nj < H) & (ni >= 0) & (ni < W)
            k = np.flatnonzero(inside)
            nb = idx[nj[k], ni[k]]
            free = nb >= 0
            rows += k[free].tolist()
            cols += nb[free].tolist()
            vals += [-1.0] * int(free.sum())
            on_rim = ~free & rim[nj[k], ni[k]]
            rhs[k[on_rim]] += a[nj[k][on_rim], ni[k][on_rim]]
            deg[k[free | on_rim]] += 1
    # (each connected piece of the part must reach the rim, or its heights are free: NaN)
    from scipy import ndimage
    lab, n = ndimage.label(part, structure=np.ones((3, 3)))
    touch = ndimage.binary_dilation(rim, structure=np.ones((3, 3))) & part
    reach = np.isin(lab[pj, pi], np.unique(lab[touch]))
    out = np.full(len(pj), np.nan)
    if not reach.any():
        return out
    keep = np.flatnonzero(reach)
    pos = -np.ones(len(pj), np.int64)
    pos[keep] = np.arange(len(keep))
    r, c, v = np.asarray(rows, np.int64), np.asarray(cols, np.int64), np.asarray(vals)
    ok = reach[r] & reach[c]
    M = sparse.coo_matrix((v[ok], (pos[r[ok]], pos[c[ok]])), shape=(len(keep), len(keep))).tocsr()
    M = M + sparse.diags(deg[keep])
    out[keep] = spsolve(M.tocsc(), rhs[keep])
    return out


# ---------------------------------------------------------------- the survey
def survey_level(V, x, y):
    """The survey's level at (x, y) from its outline points V [[x, y, z]] round it: their plane where they span one (a
    street on a slope), else their median; NaN without points."""
    if not len(V):
        return float("nan")
    if len(V) >= 4:
        A = np.c_[V[:, 0] - x, V[:, 1] - y, np.ones(len(V))]
        if np.linalg.matrix_rank(A[:, :2] - A[:, :2].mean(0)) == 2:
            return float(np.linalg.lstsq(A, V[:, 2], rcond=None)[0][2])
    return float(np.median(V[:, 2]))


def outline_level(V, x, y, near=SURVEY_NEAR):
    """The street's level at points (x, y) from its outline's points V [[x, y, z]] (outline_points: every OUTLINE_STEP
    m): those within `near` m, weighted by the inverse square of their distance, so the level runs from one kerb's to
    the other's and to the deck's edge at the street's end; NaN without points."""
    x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
    if not len(V):
        return np.full(len(x), np.nan)
    from scipy.spatial import cKDTree
    k = min(48, len(V))
    d, i = cKDTree(V[:, :2]).query(np.column_stack([x, y]), k=k, distance_upper_bound=near)
    d, i = d.reshape(len(x), k), i.reshape(len(x), k)
    has = np.isfinite(d)
    w = np.where(has, 1.0 / (np.where(has, d, 1.0) ** 2 + 0.25), 0.0)
    z = np.where(has, V[np.where(has, i, 0), 2], 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(w.sum(1) > 0, (w * z).sum(1) / w.sum(1), np.nan)


def outline_points(ring, holes=(), step=OUTLINE_STEP):
    """An outline's points with heights, every `step` m along the edges whose two ends have one: (n, 3)."""
    out = []
    for r in (ring, *holes):
        for p, q in zip(r, [*r[1:], r[0]]):
            if p[2] is None:
                continue
            n = 1 if q[2] is None else max(1, int(math.ceil(math.dist(p[:2], q[:2]) / step)))
            q = p if q[2] is None else q
            out += [[p[c] + (q[c] - p[c]) * t / n for c in range(3)] for t in range(n)]
    return np.asarray(out, float).reshape(-1, 3)


def areas(root=ROOT, city=False):
    """Every line's survey areas once (data/line*.dtm.json; an area in several lines' files is read once):
    [(class, level, outer ring [[x, y, z]], holes)] in the city frame. city: the city's (data/city.dtm.json) where it is
    built, else the lines'."""
    seen, out, lines = set(), [], []
    files = sorted(glob.glob(os.path.join(root, "data", "line*.dtm.json")))
    whole = os.path.join(root, "data", "city.dtm.json")
    if city and os.path.exists(whole):
        files = [whole]
    for f in files:
        lines.append("city" if f == whole else os.path.basename(f)[4:-9])
        with open(f, encoding="utf-8") as fh:
            for a in json.load(fh)["areas"]:
                k = (a["c"], a.get("l", 0), tuple(map(tuple, a["r"][:3])), len(a["r"]))
                if k in seen or len(a["r"]) < 3:
                    continue
                seen.add(k)
                out.append((a["c"], a.get("l", 0), a["r"], a.get("h") or []))
    return out, lines


def paint(shape, origin, polys, ids=False):
    """uint8 codes (rows, cols) of cells whose centre lies in the polygons, later ones over earlier: polys is
    [(code, ring, holes)] in the city frame, origin the city coordinates of cell (0, 0)'s centre (Pillow draws).
    ids: int32 codes (an area's index + 1), 0 where none."""
    from PIL import Image, ImageDraw
    h, w = shape
    im = Image.new("I" if ids else "L", (w, h), 0 if ids else NO)
    d = ImageDraw.Draw(im)
    ox, oy = origin
    for code, ring, holes in polys:
        under = im.copy() if holes else None
        d.polygon([(q[0] - ox, oy - q[1]) for q in ring], fill=code)
        for hl in holes:  # (a hole shows what lay under the area)
            mask = Image.new("1", (w, h), 0)
            ImageDraw.Draw(mask).polygon([(q[0] - ox, oy - q[1]) for q in hl], fill=1)
            im.paste(under, (0, 0), mask)
    return np.asarray(im, dtype=np.int32 if ids else np.uint8)


def by_centre(ids, origin, polys, where):
    """paint's ids with the cells of the mask `where` read by their centres: the last of `polys` (as paint's, [(code,
    ring, holes)]) that holds the centre, 0 where none does. Pillow draws a polygon's border whole, a cell too far out:
    beside a deck the ramp's last cell read as the deck's, or as the street's behind its wall, and stayed low (#733)."""
    import shapely
    j, i = np.nonzero(where)
    if not len(j) or not polys:
        return ids
    shapes = [shapely.Polygon([q[:2] for q in r], [[q[:2] for q in h] for h in holes if len(h) > 2]) for _, r, holes in polys]
    shapes = [g if g.is_valid else shapely.make_valid(g) for g in shapes]
    at, k = shapely.STRtree(shapes).query(shapely.points(origin[0] + i, origin[1] - j), predicate="intersects")
    last = np.full(len(j), -1, np.int64)
    np.maximum.at(last, at, k)
    out = ids.copy()
    out[j, i] = np.append([c for c, _, _ in polys], 0)[last]
    return out


def order(c, lv):
    """A survey area's code and its order of painting: streets, then other levels, then stairs and walls over them."""
    if lv == -1 and c not in DEEP_UNDER:
        return OTHER, 1  # (an underpass, its stairs and sidewalks: a pit over one may be its open well)
    if lv != 0:
        return None, None  # (a deck or a roof over the ground, a tunnel under it: the ground is the level-0 area's)
    if c in KEEP:
        return KEPT, 2
    if c in STREET:
        return 1 + STREET.index(c), 0
    return None, None


# ---------------------------------------------------------------- the city
def tiles_of(survey):
    """The 500 m tiles holding a level-0 street area's vertex: {(e, n): [area indices touching the tile and its margin]}."""
    from geo import tile_index
    out = {}
    for k, (c, lv, ring, _) in enumerate(survey):
        if order(c, lv)[0] is None:
            continue
        xy = np.asarray(ring, float)[:, :2]
        (x0, y0), (x1, y1) = xy.min(0) - MARGIN, xy.max(0) + MARGIN
        (e0, e1), (n0, n1) = tile_index([x0, x1], [y0, y1])
        for e in range(int(e0), int(e1) + 1):
            for n in range(int(n0), int(n1) + 1):
                out.setdefault((e, n), []).append(k)
    street = {t for t, ks in out.items() if any(survey[k][0] in STREET and survey[k][1] == 0 for k in ks)}
    return {t: ks for t, ks in out.items() if t in street}


def scan(ipr, survey, dmr=None, log=print):
    """The pits of every tile with a survey street: [(pit, (E, N) of its deepest cell, tile)] with each pit's cells as
    raster columns and rows (i, j) in its "cells"."""
    from geo import Frame, tile_box
    F = Frame()
    found, t0 = [], time.time()
    tiles = tiles_of(survey)
    log(f"{len(tiles)} tiles with survey streets", flush=True)
    for n_t, ((te, tn), ks) in enumerate(sorted(tiles.items())):
        x0, y0, x1, y1 = tile_box(te, tn)
        E0, N1 = x0 + F.E0 - MARGIN, y1 + F.N0 + MARGIN
        i0, j0 = int(math.floor(E0 - ipr.e0)), int(math.floor(ipr.n0 - N1))
        n = int(x1 - x0) + 2 * MARGIN + 1
        J, I = np.mgrid[j0:j0 + n, i0:i0 + n]
        a = ipr.cells(I.ravel(), J.ravel()).reshape(I.shape).astype(np.float64)
        if np.isnan(a).all():
            continue
        origin = (ipr.e0 + i0 - F.E0, ipr.n0 - j0 - F.N0)  # (cell (0, 0)'s centre, city frame)
        polys = sorted(((order(survey[k][0], survey[k][1]), k) for k in ks if order(survey[k][0], survey[k][1])[0] is not None),
                       key=lambda t: (t[0][1], t[1]))
        cls = paint(a.shape, origin, [(o[0], survey[k][2], survey[k][3]) for o, k in polys])
        verts = [np.asarray(survey[k][2] + [q for h in survey[k][3] for q in h], float) for _, k in polys]

        def survey_z(j, i, cls=cls, polys=polys, verts=verts, origin=origin):
            code = int(cls[j, i])
            x, y = origin[0] + i, origin[1] - j
            zs = [V[np.hypot(V[:, 0] - x, V[:, 1] - y) < SURVEY_NEAR] for (o, _), V in zip(polys, verts)
                  if o[0] == code and V.shape[1] >= 3]
            return survey_level(np.vstack(zs) if zs else np.zeros((0, 3)), x, y)

        def dmr_at(j, i, origin=origin):
            return float(dmr(np.array([origin[0] + i + F.E0]), np.array([origin[1] - j + F.N0]))[0]) if dmr else float("nan")

        for p in pits(a, cls, survey_z, dmr_at):
            x, y = origin[0] + p["i"], origin[1] - p["j"]
            if not (x0 <= x < x1 and y0 <= y < y1):
                continue  # (its own tile has it)
            if p["cells"] is not None:
                rr, cc, z = p["cells"]
                p["cells"] = (cc + i0, rr + j0, z)
            if p["round"] is not None:  # (city frame: the cells' centres)
                rr, cc = p["round"]
                p["round"] = (origin[0] + cc, origin[1] - rr)
            p["x"], p["y"] = round(float(x), 1), round(float(y), 1)
            found.append(p)
        if n_t % 50 == 0:
            log(f"{n_t}/{len(tiles)} tiles, {time.time() - t0:.0f} s, {len(found)} pits", flush=True)
    return found


def deck_tiles(survey):
    """The 500 m tiles a deck (an area of level 1 and above but a roof) reaches with DECK_EDGE and MARGIN round it:
    {(e, n): [deck indices]}."""
    from geo import tile_index
    out = {}
    for k, (c, lv, ring, _) in enumerate(survey):
        if lv < 1 or c == "roof":
            continue
        xy = np.asarray([q[:2] for q in ring], float)
        (x0, y0), (x1, y1) = xy.min(0) - MARGIN - DECK_EDGE, xy.max(0) + MARGIN + DECK_EDGE
        (e0, e1), (n0, n1) = tile_index([x0, x1], [y0, y1])
        for e in range(int(e0), int(e1) + 1):
            for n in range(int(n0), int(n1) + 1):
                out.setdefault((e, n), []).append(k)
    return out


def points(ring, holes=()):
    """An area's outline points that have a height: (n, 3)."""
    P = [q[:3] for q in list(ring) + [q for h in holes for q in h] if len(q) >= 3 and q[2] is not None]
    return np.asarray(P, float).reshape(-1, 3)


def ramp_scan(ipr, survey, dmr=None, log=print):
    """The ramps under a deck's end on every tile with a survey street and a deck (#996): each class's part as ramps()
    gives it, with its cells as raster columns and rows (i, j) in its "cells", as scan's pits."""
    from geo import Frame, tile_box
    F = Frame()
    found, t0 = [], time.time()
    streets, decks = tiles_of(survey), deck_tiles(survey)
    tiles = sorted(set(streets) & set(decks))
    log(f"{len(tiles)} tiles with survey streets and decks", flush=True)
    own, top = {}, {}

    def own_points(k):  # (a street's outline points, but those climbing into a deck: BED_OVER over the raster, #761)
        if k not in own:
            V = points(survey[k][2], survey[k][3])
            if len(V):
                with np.errstate(invalid="ignore"):
                    V = V[~(V[:, 2] - ipr.sample(V[:, 0] + F.E0, V[:, 1] + F.N0) >= BED_OVER)]
            own[k] = V
        return own[k]

    def deck_points(k):
        if k not in top:
            top[k] = points(survey[k][2], survey[k][3])
        return top[k]

    for te, tn in tiles:
        ks = streets[(te, tn)]
        x0, y0, x1, y1 = tile_box(te, tn)
        E0, N1 = x0 + F.E0 - MARGIN, y1 + F.N0 + MARGIN
        i0, j0 = int(math.floor(E0 - ipr.e0)), int(math.floor(ipr.n0 - N1))
        n = int(x1 - x0) + 2 * MARGIN + 1
        origin = (ipr.e0 + i0 - F.E0, ipr.n0 - j0 - F.N0)  # (cell (0, 0)'s centre, city frame)
        dids = paint((n, n), origin, [(k + 1, survey[k][2], survey[k][3]) for k in decks[(te, tn)]], ids=True)
        if not dids.any():
            continue
        J, I = np.mgrid[j0:j0 + n, i0:i0 + n]
        a = ipr.cells(I.ravel(), J.ravel()).reshape(I.shape).astype(np.float64)
        if np.isnan(a).all():
            continue
        polys = sorted(((order(survey[k][0], survey[k][1]), k) for k in ks if order(survey[k][0], survey[k][1])[0] is not None),
                       key=lambda t: (t[0][1], t[1]))
        cls = paint(a.shape, origin, [(o[0], survey[k][2], survey[k][3]) for o, k in polys])
        ids = paint(a.shape, origin, [(k + 1, survey[k][2], survey[k][3]) for _, k in polys], ids=True)

        def level_at(j, i, ids=ids, origin=origin):
            k = int(ids[j, i]) - 1
            if k < 0:
                return float("nan")
            V, x, y = own_points(k), origin[0] + i, origin[1] - j
            V = V[np.hypot(V[:, 0] - x, V[:, 1] - y) < SURVEY_NEAR]
            # (within its points' heights: a plane through points nearly on a line ran off to -6 m 20 m from them,
            # a car park under Hlavní nádraží's deck, line 9 (1048, -364))
            return float(np.clip(survey_level(V, x, y), V[:, 2].min(), V[:, 2].max())) if len(V) else float("nan")

        def deck_at(j, i, dids=dids, origin=origin):
            k = int(dids[j, i]) - 1
            if k < 0:
                return float("nan")
            V, x, y = deck_points(k), origin[0] + i, origin[1] - j
            return survey_level(V[np.hypot(V[:, 0] - x, V[:, 1] - y) < SURVEY_NEAR], x, y)

        def dmr_at(j, i, origin=origin):
            return float(dmr(np.array([origin[0] + i + F.E0]), np.array([origin[1] - j + F.N0]))[0]) if dmr else float("nan")

        for p in ramps(a, cls, dids, level_at, deck_at, dmr_at):
            x, y = origin[0] + p["i"], origin[1] - p["j"]
            if not (x0 <= x < x1 and y0 <= y < y1):
                continue  # (its own tile has it)
            if p["cells"] is not None:
                rr, cc, z = p["cells"]
                p["cells"] = (cc + i0, rr + j0, z)
            p["x"], p["y"] = round(float(x), 1), round(float(y), 1)
            found.append(p)
    log(f"{len(tiles)} tiles, {time.time() - t0:.0f} s, {len(found)} ramps' parts", flush=True)
    return found


def fall_scan(ipr, survey, dmr=None, log=print, only=None, surface=None):
    """The falls before a deck's end on every tile with a survey street and a deck (#733), as ramp_scan's ramps. only:
    the tiles (e, n) to scan; surface: IPR's surface model (ipr_dsm.IprDsm), None where it is not there."""
    from geo import Frame, tile_box
    from scipy import ndimage
    from zps_decks import SURFACE_OFFSET  # (the surface model's height over the bare earth on a street)
    F = Frame()
    found, t0 = [], time.time()
    streets, decks = tiles_of(survey), deck_tiles(survey)
    tiles = sorted(t for t in set(streets) & set(decks) if only is None or t in only)
    log(f"{len(tiles)} tiles with survey streets and decks", flush=True)
    own, top = {}, {}
    for te, tn in tiles:
        ks = streets[(te, tn)]
        x0, y0, x1, y1 = tile_box(te, tn)
        E0, N1 = x0 + F.E0 - MARGIN, y1 + F.N0 + MARGIN
        i0, j0 = int(math.floor(E0 - ipr.e0)), int(math.floor(ipr.n0 - N1))
        n = int(x1 - x0) + 2 * MARGIN + 1
        origin = (ipr.e0 + i0 - F.E0, ipr.n0 - j0 - F.N0)  # (cell (0, 0)'s centre, city frame)
        # (a deck made of several areas, its carriageway and sidewalks: the highest painted last)
        mine = sorted(decks[(te, tn)], key=lambda k: survey[k][1])
        tops = [(k + 1, survey[k][2], survey[k][3]) for k in mine]
        dids = paint((n, n), origin, tops, ids=True)
        dids = by_centre(dids, origin, tops, (dids > 0) & ~ndimage.binary_erosion(dids > 0, np.ones((3, 3)), border_value=1))
        if not dids.any():
            continue
        J, I = np.mgrid[j0:j0 + n, i0:i0 + n]
        a = ipr.cells(I.ravel(), J.ravel()).reshape(I.shape).astype(np.float64)
        if np.isnan(a).all():
            continue
        polys = sorted(((order(survey[k][0], survey[k][1]), k) for k in ks if order(survey[k][0], survey[k][1])[0] is not None),
                       key=lambda t: (t[0][1], t[1]))
        lows = [(k + 1, survey[k][2], survey[k][3]) for _, k in polys]
        ids = paint(a.shape, origin, lows, ids=True)
        ids = by_centre(ids, origin, lows, ndimage.binary_dilation(dids > 0, np.ones((3, 3)), iterations=3) & (dids == 0))
        code = np.zeros(len(survey) + 1, np.uint8)
        code[[k + 1 for _, k in polys]] = [o[0] for o, _ in polys]
        cls = code[ids]

        def level_at(j, i, ids=ids, origin=origin):
            out = np.full(len(j), np.nan)
            at = ids[j, i]
            for c in np.unique(at[at > 0]).tolist():
                if c not in own:
                    own[c] = outline_points(survey[c - 1][2], survey[c - 1][3])
                m = at == c
                out[m] = outline_level(own[c], origin[0] + i[m], origin[1] - j[m])
            return out

        def deck_at(j, i, dids=dids, origin=origin):
            out = np.full(len(j), np.nan)
            at = dids[j, i]
            for c in np.unique(at[at > 0]).tolist():
                if c not in top:
                    top[c] = outline_points(survey[c - 1][2], survey[c - 1][3])
                m = at == c
                out[m] = outline_level(top[c], origin[0] + i[m], origin[1] - j[m])
            return out

        def seen(j, i, i0=i0, j0=j0):
            return surface.sample(ipr.e0 + i0 + i, ipr.n0 - j0 - j) - SURFACE_OFFSET

        for p in falls(a, cls, dids, level_at, deck_at, seen if surface is not None else None):
            x, y = origin[0] + p["i"], origin[1] - p["j"]
            if not (x0 <= x < x1 and y0 <= y < y1):
                continue  # (its own tile has it)
            if dmr:
                z = float(dmr(np.array([x + F.E0]), np.array([y + F.N0]))[0])
                p["dmr"] = None if z != z else round(z, 2)
            if p["cells"] is not None:
                rr, cc, z = p["cells"]
                p["cells"] = (cc + i0, rr + j0, z)
            p["x"], p["y"] = round(float(x), 1), round(float(y), 1)
            found.append(p)
    log(f"{len(tiles)} tiles, {time.time() - t0:.0f} s, {len(found)} falls", flush=True)
    return found


FALL_META = ("x", "y", "class", "deep", "reach", "join", "rim", "seen", "dmr")
RAMP_META = ("x", "y", "class", "high", "clear", "rim", "rough", "survey", "dmr")


def write(found, lines, path=FILLS, ramps_found=(), falls_found=()):
    """The fills file: the pits filled with their cells (raster column, row, height), the kept street pits with why;
    the ramps under a deck's end (ramp_scan) likewise, in `ramps` and `rampsKept`, and the falls before one (fall_scan),
    in `falls` and `fallsKept`."""
    from atomic import replacing
    fill = [p for p in found if p["kept"] is None and p["cells"] is not None and len(p["cells"][0])]
    kept = [p for p in found if p["kept"] is not None and p["class"] is not None]
    cut = [p for p in ramps_found if p["kept"] is None and p["cells"] is not None and len(p["cells"][0])]
    stay = [p for p in ramps_found if p["kept"] is not None]
    up = [p for p in falls_found if p["kept"] is None and p["cells"] is not None and len(p["cells"][0])]
    down = [p for p in falls_found if p["kept"] is not None]
    meta = ("x", "y", "class", "depth", "street", "rim", "rough", "survey", "dmr")
    out = {"about": "IPR's pits under the survey's streets, filled from their rim, its ramps under a deck's end, cut to "
                    "the street's own level, and its falls before one, filled up to the deck (tools/ipr_pits.py, #867, "
                    "#996, #733): cells [raster column, row, height in m]",
           "lines": lines,
           "rule": {k: globals()[k] for k in ("R", "SKIRT", "DEEP", "LONG_SIDE", "RIM", "MIN_RIM", "RIM_ROUGH",
                                              "SURVEY_OFF", "SURVEY_OVER", "SURVEY_NEAR", "SHARE", "ON_STREET", "DMR_LEVEL",
                                              "DECK_EDGE", "RAMP_OVER", "RAMP_HIGH", "BED_OVER", "DECK_CLEAR",
                                              "CLEAR_SHARE", "RAMP_SURVEY", "FALL_UNDER", "FALL_DEEP", "FALL_REACH",
                                              "FALL_RIM", "FALL_JOIN", "FALL_GRADE", "SEEN_LOW", "SEEN_DEEP", "OUTLINE_STEP")},
           "filled": [{**{k: p[k] for k in meta},
                       "cells": [[int(i), int(j), round(float(z), 3)] for i, j, z in zip(*p["cells"])]} for p in fill],
           "kept": [{**{k: p[k] for k in meta}, "why": p["kept"]} for p in kept],
           "ramps": [{**{k: p[k] for k in RAMP_META},
                      "cells": [[int(i), int(j), round(float(z), 3)] for i, j, z in zip(*p["cells"])]} for p in cut],
           "rampsKept": [{**{k: p[k] for k in RAMP_META}, "why": p["kept"]} for p in stay],
           "falls": [{**{k: p[k] for k in FALL_META},
                      "cells": [[int(i), int(j), round(float(z), 3)] for i, j, z in zip(*p["cells"])]} for p in up],
           "fallsKept": [{**{k: p[k] for k in FALL_META}, "why": p["kept"]} for p in down]}
    with replacing(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    return fill, kept


APPLIED = ("filled", "ramps", "falls")   # (the records whose cells the raster takes: tools/tile_keys.py keys these)


def load(path=FILLS):
    """{(tile column, tile row): (rows, cols, heights)} of the fills file in a raster of tw x th tiles, as a function
    of (tw, th): the pits' cells, the ramps' and the falls'; {} without the file."""
    if not path or not os.path.exists(path):
        return lambda tw, th: {}
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    cells = [c for key in APPLIED for p in d.get(key) or [] for c in p["cells"]]

    def by_tile(tw, th):
        out = {}
        if not cells:
            return out
        C = np.asarray(cells, np.float64)
        i, j, z = C[:, 0].astype(np.int64), C[:, 1].astype(np.int64), C[:, 2].astype(np.float32)
        for key in set(zip((i // tw).tolist(), (j // th).tolist())):
            m = (i // tw == key[0]) & (j // th == key[1])
            out[key] = (j[m] - key[1] * th, i[m] - key[0] * tw, z[m])
        return out
    return by_tile


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    from collections import Counter
    import dmr5g
    from ipr_dtm import IprDtm
    check = "--check" in argv
    survey, lines = areas()
    ipr = IprDtm(fills=FILLS if check else None)
    T = dmr5g.Tiles(fetch=False)
    found = scan(ipr, survey, T.sample)
    slopes = ramp_scan(ipr, survey, T.sample)
    try:
        from ipr_dsm import IprDsm
        surface = IprDsm()
    except SystemExit as e:
        print(f"the falls are not checked against the surface model: {e}")
        surface = None
    if not check:  # (the falls on the raster with the pits filled and the ramps cut: where a ramp's cut takes a street
        # that comes to the deck at its height down with it, at Wilsonova's end by (1227, 280), the fall has the last word)
        write(found, lines, ramps_found=slopes)
        ipr = IprDtm(fills=FILLS)
    low = fall_scan(ipr, areas(city=True)[0], T.sample, surface=surface)
    if check:  # (the raster as the readers see it: the pits and ramps the rule fills are gone)
        left = [p for p in found if p["kept"] is None]
        by = Counter(p["class"] for p in left)
        print(f"street pits the rule would fill, left in the raster as read: {len(left)} {dict(by)}")
        for p in sorted(left, key=lambda p: -p["depth"])[:20]:
            print(f"  ({p['x']}, {p['y']}) {p['class']} {p['depth']} m")
        with open(FILLS, encoding="utf-8") as fh:  # (a cell a fall filled stands over the ramp's cut by the rule)
            raised = {(c[0], c[1]) for p in json.load(fh).get("falls") or [] for c in p["cells"]}
        up = [p for p in slopes if p["kept"] is None and p["cells"] is not None
              and any((int(i), int(j)) not in raised for i, j in zip(*p["cells"][:2]))]
        print(f"ramps under a deck's end the rule would cut, left in the raster as read: {len(up)}")
        for p in sorted(up, key=lambda p: -p["high"])[:20]:
            print(f"  ({p['x']}, {p['y']}) {p['class']} {p['high']} m over the survey")
        deep = [p for p in low if p["kept"] is None and p["cells"] is not None and len(p["cells"][0])]
        print(f"falls before a deck's end the rule would fill, left in the raster as read: {len(deep)}")
        for p in sorted(deep, key=lambda p: -p["deep"])[:20]:
            print(f"  ({p['x']}, {p['y']}) {p['class']} {p['deep']} m under the survey")
        return 1 if left or up or deep else 0
    fill, kept = write(found, lines, ramps_found=slopes, falls_found=low)
    print(f"lines {', '.join(lines)}: {len(found)} pits; filled {len(fill)} "
          f"({dict(Counter(p['class'] for p in fill))}), {sum(len(p['cells'][0]) for p in fill)} cells")
    print("kept on the streets:", dict(Counter(p["kept"] for p in kept)))
    cut = [p for p in slopes if p["kept"] is None and p["cells"] is not None and len(p["cells"][0])]
    print(f"ramps under a deck's end: {len(slopes)} parts; cut {len(cut)} ({dict(Counter(p['class'] for p in cut))}), "
          f"{sum(len(p['cells'][0]) for p in cut)} cells; kept: {dict(Counter(p['kept'] for p in slopes if p['kept']))}")
    deep = [p for p in low if p["kept"] is None and p["cells"] is not None and len(p["cells"][0])]
    print(f"falls before a deck's end: {len(low)}; filled {len(deep)} ({dict(Counter(p['class'] for p in deep))}), "
          f"{sum(len(p['cells'][0]) for p in deep)} cells; kept: {dict(Counter(p['kept'] for p in low if p['kept']))}")
    print("wrote", os.path.relpath(FILLS, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
