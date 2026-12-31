# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's street surface (#1018): what the street is fitted to, in place of IPR's raster.

The calibration (tools/bench/survey_planes.py, docs/knowledge.md "The survey's planes against the lidar on solid
ground") found the survey's outline within 20 cm of the lidar on 88-90 % of the street cells, but without the road's
crown: a surface through the kerbs lies 4-8 cm under IPR more than 6 m in, and 2-5 cm under the rails. So the street's
level is the survey's and its shape across is the lidar's (the maintainer, #1039):

- **the level**: the membrane through the street's outline (the Laplace equation on IPR's 1 m cells, the outline's
  height at the nearest point of its rings round them), level where the outline is, curving only as it does. Over its
  carriageway areas together: a line between two of them holds no height (one drawn across a street runs straight from
  kerb to kerb, under the crown), unless their own membranes differ across it by more than STEP_CUT (a wall between
  two levels);
- **the crown**: IPR less the membrane on open ground (not within COVER_EDGE of a deck or a level-1 area, not a pit's
  or a ramp's fill, not more than CROWN_PULL off), smoothed (a curvature penalty halving waves of CROWN_WAVE m) over the
  carriageway's cells together, held to 0 on the survey's lines round them (the boundary layer of cells next to none
  of the areas: a kerb, a wall, a verge; not a line between two of them, drawn straight across a street under its
  crown), and towards 0 where there is no open ground (CROWN_HOLD): under a deck, over a passage and across a pit the
  survey's level holds. Held round the street, the crown lifts the inside and cannot carry IPR's own level along it. A
  line is freed where it is the other side's level: IPR EDGE_IN m in is EDGE_FREE or more off it, and IPR as far out
  is nearer it;
- **the lidar** where an area fails: its outline's heights off IPR read VERTEX_IN m inside it by more than AREA_OFF
  as a whole (an area on another level, Kabešova's 1.8 m, #446), more than half of them off, or none. One outline
  vertex off by more than VERTEX_OFF loses its height (a run of vertices on a wall's line, #470): the segments either
  side of it hold no height, the membrane runs free there and the crown is not held to them. And within an area, open
  ground where IPR stands more than CROWN_PULL off the membrane over REGION_CELLS m2 or more takes IPR, blended over
  BLEND m (a ramp's floor under the level its outline carries); not where such a region touches a structure and IPR
  stands over the survey: its ramp up to a deck's end is the error the survey mends (#996). A sidewalk's vertex
  within WALK_REACH m of its kerb more than WALK_OFF + WALK_FALL x its distance off the kerb's height is another
  level's too (a wall's top behind the walk, where IPR cannot read it, under a deck).

Where the track runs, the street's tracks govern its surface as before (street_profile.track_streets: the rails' level
and tilt), and a raised bed's kerb is read from IPR itself (street_profile.raised_bed): the survey's line between a
tram area and the road carries one height (the calibration: a step on 0-0.2 % of it), IPR a raised belt on 19-43 %.

    python -P -E tools/survey_street.py --line 37 [--json PATH]   # the areas' verdicts: which take the lidar and why
"""
import json
import math
import os
import sys

import numpy as np
from scipy import ndimage, sparse
from scipy.sparse.linalg import spsolve

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import shapely  # noqa: E402

import ties  # noqa: E402

CARRIAGEWAY = ("road", "tram", "parking")  # (street_profile's road surface: road and tram areas, the parking areas)
WALKS = ("sidewalk",)  # (street_profile's sidewalk surface: its rings as built stand a kerb over the road's line)
MARGIN = 50.0  # m round a box over which the surface is solved: a membrane's pull along a 20 m street falls to
# e^(-pi 50 / 20), 4e-4, across that; past it an area is cut with no condition (a square and its neighbour agree)
COVER_EDGE = 1.0  # m round a deck or a level-1 area: IPR's 1 m cells smear a structure's edge over the next one
CROWN_PULL = 0.3  # m: IPR further than this off the membrane is no crown (a pit, a hump, an object, a wall's smear)
CROWN_WAVE = 20.0  # m: the crown's smoothing halves IPR's waves of this length. Calibrated on lines 37 / 17 (the bench,
# --crown-wave): the top of rail within 10 cm at 5, 10, 20, 40 m: 71.6 / 65.6, 74.1 / 70.5, 74.6 / 71.4, 64.2 / 67.8 %
# (IPR 67.7 / 63.7, the street as built 71.6 / 68.4); the lint's waves on roads 28 / 114, 30 / 92, 17 / 78, 15 / 89
# (IPR 33 / 285, built 107 / 113): at 40 m the crown flattens and the rails fall towards the membrane's (61.6 / 65.1)
CROWN_HOLD = 0.01  # the crown's pull towards 0 against the data's 1: past a few metres from open ground it fades
STEP_CUT = 0.3  # m between neighbouring cells' membranes: a wall between two areas, the crown not carried across
EDGE_IN = 1.5  # m in from an outline cell where IPR tells whether the line is this side's surface (past the smear)
EDGE_FREE = 0.08  # m: IPR there this far off the membrane, and the line on the other side's: the crown free there
HOLD = 1e4  # the weight holding the crown to 0 on the outline (against the data's 1)
VERTEX_IN = (1.5, 2.0)  # m in from an outline vertex where IPR is read against it (past a kerb's or a wall's smear)
VERTEX_OFF = 0.3  # m: a vertex further than this off IPR inside loses its height
AREA_OFF = 0.3  # m: an area whose vertices' median is further than this off IPR takes the lidar
AREA_VERTICES = 3  # vertices read at the least for an area's verdict
REGION_CELLS = 20  # m2 of open ground IPR stands CROWN_PULL or more off the membrane on: IPR there (not an object)
BLEND = 3.0  # m round such a region over which IPR gives way to the survey's surface
WALK_REACH = 5.0  # m from a sidewalk's kerb: its walkway (street_profile.SW_WALK), flat across; past it, a forecourt
WALK_OFF, WALK_FALL = 0.10, 0.06  # m, and rise per m: a walkway vertex off its kerb's height by more is another level's
# (the norm's crossfall is 0.5-2 %, IPR reads 2.3 %; 6 % leaves room for a street's grade where the nearest kerb
# point lies along it)
GRIDS_KEPT = 4  # boxes' surfaces kept (a square's pilot, its junctions and its sidewalks read one box)


class Ring:
    """A ring's heights along it: a vertex without one takes the ring's, interpolated along it (None: no height)."""

    def __init__(self, pts):
        r = np.array([[q[0], q[1], math.nan if q[2] is None else q[2]] for q in pts], float)
        if len(r) > 1 and (r[0, :2] == r[-1, :2]).all():
            r = r[:-1]
        self.xy = r[:, :2]
        seg = ties.hypot(*(np.roll(self.xy, -1, axis=0) - self.xy).T)
        self.cum = np.concatenate([[0.0], np.cumsum(seg)[:-1]])
        self.L = float(seg.sum())
        ok = np.isfinite(r[:, 2])
        self.ok = ok.any() and self.L > 0 and len(r) >= 3
        # (a segment between two vertices with heights is known; one touching a vertex without is not)
        self.known = ok & np.roll(ok, -1)
        if self.ok:
            self.z = np.interp(self.cum, self.cum[ok], r[ok, 2], period=self.L) if not ok.all() else r[:, 2]
            self.line = shapely.LinearRing(self.xy)

    def at(self, x, y, known=False):
        """The ring's height at its nearest point to each (x, y), and the distance to it (known: and whether that point
        lies on a known segment)."""
        p = shapely.points(x, y)
        t = shapely.line_locate_point(self.line, p)
        z, d = np.interp(t, np.append(self.cum, self.L), np.append(self.z, self.z[0])), shapely.distance(self.line, p)
        if not known:
            return z, d
        seg = np.clip(np.searchsorted(self.cum, t, side="right") - 1, 0, len(self.cum) - 1)
        return z, d, self.known[seg]


def rings_at(rings, x, y, known=False):
    """The nearest ring's height at the points, and the distance to it (known: and whether it is known there)."""
    best_z, best_d = np.full(len(x), np.nan), np.full(len(x), np.inf)
    best_k = np.zeros(len(x), bool)
    for r in rings:
        z, d, k = r.at(x, y, known=True)
        m = d < best_d
        best_z[m], best_d[m], best_k[m] = z[m], d[m], k[m]
    return (best_z, best_d, best_k) if known else (best_z, best_d)


def membrane(inside, rings, cx, cy, beyond=None):
    """The Laplace equation on the cells inside (a grid mask, cell centres cx, cy), each outside neighbour at the
    outline's height nearest to it: the smoothest surface through the outline, on the grid (NaN outside). beyond: cells
    of the area past the grid's cut (a mask like inside): no condition there, the surface runs on as it goes."""
    ny, nx = inside.shape
    idx = np.full(inside.shape, -1, np.int64)
    n = int(inside.sum())
    idx[inside] = np.arange(n)
    rows, cols, b = [], [], np.zeros(n)
    diag = np.zeros(n)
    bx, by, bk = [], [], []
    jj, ii = np.nonzero(inside)
    k = idx[jj, ii]
    for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        j2, i2 = jj + dj, ii + di
        inb = (j2 >= 0) & (j2 < ny) & (i2 >= 0) & (i2 < nx)
        nb = np.full(len(k), -1, np.int64)
        nb[inb] = idx[j2[inb], i2[inb]]
        cut = np.zeros(len(k), bool)
        if beyond is not None:
            cut[inb] = beyond[j2[inb], i2[inb]] & (nb[inb] < 0)
        m = nb >= 0
        rows.append(k[m])
        cols.append(nb[m])
        diag[k[m]] += 1
        d = ~m & ~cut
        diag[k[d]] += 1
        bk.append(k[d])
        bx.append(cx[0, 0] + i2[d] * (cx[0, 1] - cx[0, 0]) if nx > 1 else np.full(d.sum(), cx[0, 0]))
        by.append(cy[0, 0] + j2[d] * (cy[1, 0] - cy[0, 0]) if ny > 1 else np.full(d.sum(), cy[0, 0]))
    bk = np.concatenate(bk)
    bz, _, kn = rings_at(rings, np.concatenate(bx), np.concatenate(by), known=True)
    # (an outline stretch without heights, its vertices off IPR (SurveyStreet.verdict): no condition there. Interpolated
    # along the ring, the hole of a block on Bertramka's hill (line 9, road 4761) gave the kerb below it 213 m for the
    # road's 208.4 m, and the membrane bulged 5 m)
    np.add.at(b, bk[kn], bz[kn])
    np.add.at(diag, bk[~kn], -1.0)
    # (a part of an area with no outline in the grid, cut on every side: held weakly at its rings' mean, not singular)
    eps = 1e-6
    b += eps * float(np.mean(np.concatenate([r.z for r in rings])))
    rows, cols = np.concatenate(rows), np.concatenate(cols)
    A = sparse.csc_matrix((np.concatenate([diag + eps, -np.ones(len(rows))]),
                           (np.concatenate([np.arange(n), rows]), np.concatenate([np.arange(n), cols]))), shape=(n, n))
    out = np.full(inside.shape, np.nan)
    out[inside] = spsolve(A, b) if n > 1 else b / max(diag[0] + eps, 1e-9)
    return out


def street_membrane(act, Ma, aid, rings, gx0, gy0, beyond, open_=None):
    """The membrane over a street's areas together (act: their cells on a grid of 1 m cells, cell (i, j) at (gx0 + i,
    gy0 - j)): neighbours in two areas are joined unless the areas' own membranes (Ma) differ by more than STEP_CUT;
    a neighbour off the areas, or across such a step, holds the cell's own area's outline height nearest it (rings:
    {area: its Rings}, aid: each cell's area); one past the grid's cut in a survey area (beyond, the grid with a cell
    round it) no condition, nor one in open_ (the areas' cells left to another surface). Returns the membrane and the
    cells next to a step between two areas."""
    ny, nx = act.shape
    idx = np.full(act.shape, -1, np.int64)
    n = int(act.sum())
    idx[act] = np.arange(n)
    jj, ii = np.nonzero(act)
    k = idx[jj, ii]
    rows, cols, diag, b = [], [], np.zeros(n), np.zeros(n)
    walled = np.zeros(act.shape, bool)
    hold = []  # (unknown, x, y, area)
    for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        j2, i2 = jj + dj, ii + di
        ing = (j2 >= 0) & (j2 < ny) & (i2 >= 0) & (i2 < nx)
        nb = np.full(len(k), -1, np.int64)
        nb[ing] = idx[j2[ing], i2[ing]]
        joined = nb >= 0
        step = np.zeros(len(k), bool)
        step[joined] = np.abs(Ma[jj[joined], ii[joined]] - Ma[j2[joined], i2[joined]]) > STEP_CUT
        joined &= ~step
        walled[jj[step], ii[step]] = True
        rows.append(k[joined])
        cols.append(nb[joined])
        diag[k[joined]] += 1
        free = ~ing & beyond[j2 + 1, i2 + 1]
        if open_ is not None:
            free[ing] |= open_[j2[ing], i2[ing]]
        held = ~joined & ~free
        diag[k[held]] += 1
        hold.append(np.column_stack([k[held], gx0 + i2[held], gy0 - j2[held], aid[jj[held], ii[held]]]))
    H = np.concatenate(hold)
    for a in np.unique(H[:, 3]).astype(np.int64):
        m = H[:, 3] == a
        z, _, kn = rings_at(rings[a], H[m, 1], H[m, 2], known=True)
        u = H[m, 0].astype(np.int64)
        np.add.at(b, u[kn], z[kn])
        np.add.at(diag, u[~kn], -1.0)  # (no condition where the outline has no height: membrane())
    eps = 1e-6  # (a part with no outline in the grid, cut on every side: held weakly at its areas' mean)
    b += eps * float(np.nanmean(Ma[act]))
    rows, cols = np.concatenate(rows), np.concatenate(cols)
    A = sparse.csc_matrix((np.concatenate([diag + eps, -np.ones(len(rows))]),
                           (np.concatenate([np.arange(n), rows]), np.concatenate([np.arange(n), cols]))), shape=(n, n))
    out = np.full(act.shape, np.nan)
    out[act] = spsolve(A, b) if n > 1 else b / max(diag[0] + eps, 1e-9)
    return out, walled


def bilinear(G, x0, y0, x, y):
    """A grid's value at points (G[j, i] at (x0 + i, y0 - j)), the finite corners' weights renormalised (NaN where they
    weigh under 0.05: a point off the grid's finite cells)."""
    fi, fj = x - x0, y0 - y
    i0, j0 = np.floor(fi).astype(int), np.floor(fj).astype(int)
    tx, ty = fi - i0, fj - j0
    num, den = np.zeros(len(x)), np.zeros(len(x))
    for di, dj, w in ((0, 0, (1 - tx) * (1 - ty)), (1, 0, tx * (1 - ty)), (0, 1, (1 - tx) * ty), (1, 1, tx * ty)):
        i, j = i0 + di, j0 + dj
        ok = (i >= 0) & (i < G.shape[1]) & (j >= 0) & (j < G.shape[0])
        v = np.full(len(x), np.nan)
        v[ok] = G[j[ok], i[ok]]
        f = np.isfinite(v)
        num[f] += w[f] * v[f]
        den[f] += w[f]
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0.05, num / den, np.nan)


def links(act, ref=None, cut=STEP_CUT):
    """The 4-neighbour pairs (a, b) of a grid's active cells (indices into the active cells' order), but those whose ref
    differs by more than cut."""
    idx = np.full(act.shape, -1, np.int64)
    idx[act] = np.arange(int(act.sum()))
    out = []
    for sa, sb in (((slice(None), slice(None, -1)), (slice(None), slice(1, None))),
                   ((slice(None, -1), slice(None)), (slice(1, None), slice(None)))):
        both = act[sa] & act[sb]
        if ref is not None:
            with np.errstate(invalid="ignore"):
                both &= ~(np.abs(ref[sa] - ref[sb]) > cut)
        out.append(np.column_stack([idx[sa][both], idx[sb][both]]))
    return np.concatenate(out) if out else np.zeros((0, 2), np.int64)


def crown(act, data, weight, ref=None, wave=None, hold=None):
    """A smooth field over the active cells: nearest `data` where `weight` > 0 under a curvature penalty halving waves of
    `wave` m (the graph Laplacian squared, free at the cut: a straight slope costs nothing), held towards 0 by `hold`.
    Cells whose ref differs by more than STEP_CUT are not joined. (NaN off the active cells.)"""
    wave = CROWN_WAVE if wave is None else wave
    hold = CROWN_HOLD if hold is None else hold
    n = int(act.sum())
    out = np.full(act.shape, np.nan)
    if n == 0:
        return out
    P = links(act, ref)
    a, b = P[:, 0], P[:, 1]
    deg = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
    Lap = sparse.csr_matrix((np.concatenate([-deg.astype(float), np.ones(2 * len(P))]),
                             (np.concatenate([np.arange(n), a, b]), np.concatenate([np.arange(n), b, a]))), shape=(n, n))
    lam = ties.fourth(wave / (2 * math.pi))
    w = np.where(np.isfinite(data[act]), weight[act], 0.0)
    d = np.where(w > 0, data[act], 0.0)
    A = (sparse.diags(w + hold) + lam * (Lap @ Lap)).tocsc()
    out[act] = spsolve(A, w * d)
    return out


class SurveyStreet:
    """The survey's street surface over a line's (or a square's) carriageway areas (the module's docstring).
    ipr: an IprDtm (its cells, and its pits' and ramps' fills to leave out); frame: geo.Frame; cover: the decks and
    level-1 areas as one geometry (street_profile.street_areas), or None to take them from the survey; covers: a
    covers.Covers, IPR read with it as street_profile reads it (a street over a passage on its cover, not the floor
    the raster shows: without it, line 17's street over an underpass took the floor 1 m down as a region off the
    survey)."""

    def __init__(self, dtm, ipr, frame, cover=None, classes=CARRIAGEWAY, covers=None):
        self.ipr, self.F, self.covers = ipr, frame, covers
        self.areas = [a for a in dtm["areas"] if a["l"] == 0 and a["c"] in classes and len(a["r"]) >= 3]
        self.polys = [with_holes(a) for a in self.areas]
        self.tree = ties.STRtree(self.polys)
        if cover is None:
            cv = [with_holes(a) for a in dtm["areas"] if (a["l"] > 0 or a["c"] == "deck") and len(a["r"]) >= 3]
            cover = shapely.union_all(cv) if cv else None
        self.cover = None if cover is None or cover.is_empty else cover
        if self.cover is not None:
            shapely.prepare(self.cover)
        self.fills = fill_keys(ipr)
        # (the level-1 areas whose street is the ground over a passage (covers.py, #783): under them a street area is
        # the passage's floor)
        self.passages = None
        if covers is not None:
            cv = [with_holes(dtm["areas"][k]) for k in covers.covered(dtm, 1)]
            if cv:
                self.passages = shapely.union_all(cv)
                shapely.prepare(self.passages)
        self.verdicts = {}
        self.grids = {}

    # -- an area's verdict
    def verdict(self, k):
        """Area k's rings (with the heights the check leaves them) and its source: {"rings", "source": "survey" |
        "lidar", "why", "dropped", "vertices", "off"}."""
        if k in self.verdicts:
            return self.verdicts[k]
        a, poly = self.areas[k], self.polys[k]
        rings_in = [a["r"]] + [h for h in a.get("h", []) if len(h) >= 3]
        out = {"source": "survey", "why": "", "dropped": 0, "vertices": 0, "off": None}
        rings, offs = [], []
        for pts in rings_in:
            r = [list(q) for q in pts]
            if len(r) > 1 and r[0][:2] == r[-1][:2]:
                r = r[:-1]
            d = self.vertex_offsets(r, poly)
            offs.append(d)
            rings.append(r)
        allo = np.concatenate(offs) if offs else np.zeros(0)
        good = allo[np.isfinite(allo)]
        out["vertices"] = int(len(good))
        heights = sum(1 for r in rings for q in r if q[2] is not None)
        if heights == 0:
            out.update(source="lidar", why="no heights")
        elif len(good) >= AREA_VERTICES and abs(float(np.median(good))) > AREA_OFF:
            out.update(source="lidar", why="off", off=round(float(np.median(good)), 2))
        else:
            for r, d in zip(rings, offs):
                for q, v in zip(r, d):
                    if np.isfinite(v) and abs(v) > VERTEX_OFF and q[2] is not None:
                        q[2] = None
                        out["dropped"] += 1
            if out["dropped"] * 2 > max(len(good), 1) and len(good) >= AREA_VERTICES:
                out.update(source="lidar", why="most vertices off")
            elif a["c"] == "sidewalk":  # (after the test against IPR, which these do not count in)
                out["dropped"] += off_the_walk(rings, a.get("k") or [])
        R = [Ring(r) for r in rings]
        out["rings"] = [q for q in R if q.ok]
        if out["source"] == "survey" and not R[0].ok:  # (the outer ring without a height left)
            out.update(source="lidar", why="no heights")
        self.verdicts[k] = out
        return out

    def vertex_offsets(self, r, poly):
        """Each vertex's height less IPR inside the area at VERTEX_IN m along its bisector (their median; NaN where those
        points leave the area, lie near a cover, on a fill, or IPR has none)."""
        P = np.array([q[:2] for q in r], float)
        z = np.array([math.nan if q[2] is None else q[2] for q in r], float)
        n = len(P)
        if n < 3:
            return np.full(n, np.nan)
        e1 = P - np.roll(P, 1, axis=0)
        e2 = np.roll(P, -1, axis=0) - P
        for e in (e1, e2):
            e /= np.maximum(ties.hypot(e[:, 0], e[:, 1]), 1e-9)[:, None]
        nb = np.column_stack([-e1[:, 1], e1[:, 0]]) + np.column_stack([-e2[:, 1], e2[:, 0]])
        flat = ties.hypot(nb[:, 0], nb[:, 1]) < 1e-6
        nb[flat] = np.column_stack([-e1[flat, 1], e1[flat, 0]])
        nb /= np.maximum(ties.hypot(nb[:, 0], nb[:, 1]), 1e-9)[:, None]
        q = P + 0.5 * nb
        nb[~shapely.contains_xy(poly, q[:, 0], q[:, 1])] *= -1
        reads = []
        for dist in VERTEX_IN:
            q = P + dist * nb
            v = self.lidar(q[:, 0], q[:, 1])
            v[~shapely.contains_xy(poly, q[:, 0], q[:, 1]) | self.covered(q[:, 0], q[:, 1])] = np.nan
            reads.append(v)
        with np.errstate(invalid="ignore"):
            R = np.array(reads)
            m = np.where(np.isfinite(R).all(0), R.mean(0), np.nan)
        return z - m

    # -- IPR, the covers, the fills
    def lidar(self, x, y):
        """IPR at city points (bilinear), NaN where a corner is a fill."""
        E, N = self.F.to_jtsk(np.asarray(x, float), np.asarray(y, float))
        z = np.asarray(self.ipr.sample(E, N), float)
        if len(self.fills):
            i = np.floor(E - self.ipr.e0).astype(np.int64)
            j = np.floor(self.ipr.n0 - N).astype(np.int64)
            for di, dj in ((0, 0), (1, 0), (0, 1), (1, 1)):
                z[self.filled(i + di, j + dj)] = np.nan
        if self.covers is not None:
            z = np.fmax(z, self.covers.at(np.asarray(x, float), np.asarray(y, float)))
        return z

    def filled(self, i, j):
        """Whether IPR's cells (i, j) are a fill (a pit's or a ramp's), not measured."""
        if not len(self.fills):
            return np.zeros(np.shape(i), bool)
        key = np.asarray(i, np.int64) * 100003 + np.asarray(j, np.int64)
        at = np.clip(np.searchsorted(self.fills, key), 0, len(self.fills) - 1)
        return self.fills[at] == key

    def covered(self, x, y):
        if self.cover is None:
            return np.zeros(len(np.atleast_1d(x)), bool)
        return shapely.dwithin(self.cover, shapely.points(x, y), COVER_EDGE)

    # -- the surface
    def grid(self, box):
        """The surface over a box ((x0, y0), (x1, y1)) and MARGIN round it, on IPR's 1 m cells: {"x0", "y1" (the first
        cell's centre), "z" (NaN off the carriageway areas), "src" (1 survey, 2 an area on the lidar, 3 a region on
        it, 0 none), "crown"}."""
        key = tuple(round(v, 3) for p in box for v in p)
        if key in self.grids:
            return self.grids[key]
        ipr, F = self.ipr, self.F
        (x0, y0), (x1, y1) = box
        x0, y0, x1, y1 = x0 - MARGIN, y0 - MARGIN, x1 + MARGIN, y1 + MARGIN
        E0, N1 = F.to_jtsk(x0, y1)
        E1, N0 = F.to_jtsk(x1, y0)
        i0, i1 = int(math.floor(float(E0) - ipr.e0)), int(math.ceil(float(E1) - ipr.e0))
        j0, j1 = int(math.floor(ipr.n0 - float(N1))), int(math.ceil(ipr.n0 - float(N0)))
        I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        cx, cy = F.from_jtsk(ipr.e0 + I, ipr.n0 - J)
        cx, cy = np.asarray(cx, float), np.asarray(cy, float)
        Ma = np.full(I.shape, np.nan)  # (each area's own membrane, through its own outline)
        src = np.zeros(I.shape, np.int8)
        aid = np.full(I.shape, -1, np.int64)
        ny, nx = I.shape
        beyond = np.zeros((ny + 2, nx + 2), bool)  # (the grid and a cell round it: past the cut, a survey area's)
        gx0, gy0 = float(cx[0, 0]), float(cy[0, 0])  # (1 m cells: cell (i, j) at (gx0 + i, gy0 - j), on or off the grid)
        clip = shapely.box(gx0 - 0.5, gy0 - ny + 0.5, gx0 + nx - 0.5, gy0 + 0.5)
        edges = []  # (row, col, the point EDGE_IN m in) of each outline cell
        for k in self.tree.query(clip, predicate="intersects"):
            k = int(k)
            v = self.verdict(k)
            bx0, by0, bx1, by1 = self.polys[k].bounds
            # (the area's window of the grid, and one cell round it: a neighbour past the grid's cut is the area's)
            ia, ib = max(int(math.floor(bx0 - gx0)) - 1, -1), min(int(math.ceil(bx1 - gx0)) + 1, nx)
            ja, jb = max(int(math.floor(gy0 - by1)) - 1, -1), min(int(math.ceil(gy0 - by0)) + 1, ny)
            if ia >= ib or ja >= jb:
                continue
            ii, jj = np.arange(ia, ib + 1), np.arange(ja, jb + 1)
            PX, PY = np.meshgrid(gx0 + ii, gy0 - jj)
            inpoly = shapely.intersects_xy(self.polys[k], PX, PY)  # (a cell on a line between two areas: theirs, no gap)
            on = ((ii >= 0) & (ii < nx))[None, :] & ((jj >= 0) & (jj < ny))[:, None]
            inside = inpoly & on
            if not inside.any():
                continue
            sl = (slice(ja + 1, jb), slice(ia + 1, ib))  # (the window's inner cells on the grid)
            win = inside[1:-1, 1:-1]
            if v["source"] == "lidar":
                src[sl][win] = 2
                continue
            m = membrane(inside, v["rings"], PX, PY, beyond=inpoly & ~on)[1:-1, 1:-1]
            Ma[sl][win] = m[win]
            src[sl][win] = 1
            aid[sl][win] = k
            beyond[ja + 1:jb + 2, ia + 1:ib + 2] |= inpoly & ~on
            # (the cells on the outline, and the way in from each: the distance to the rings, signed, and its gradient)
            lines = shapely.MultiLineString([np.vstack([r.xy, r.xy[:1]]) for r in v["rings"]])
            D = shapely.distance(lines, shapely.points(PX, PY))
            S = np.where(inpoly, D, -D)
            gy_, gx_ = np.gradient(S)
            # (the area's boundary layer: a cell inside with a neighbour outside the area, past the cut or not)
            out4 = np.zeros(inpoly.shape, bool)
            out4[1:, :] |= ~inpoly[:-1, :]
            out4[:-1, :] |= ~inpoly[1:, :]
            out4[:, 1:] |= ~inpoly[:, :-1]
            out4[:, :-1] |= ~inpoly[:, 1:]
            on_edge = (inside & out4)[1:-1, 1:-1]
            if on_edge.any():
                ux, uy = gx_[1:-1, 1:-1][on_edge], -gy_[1:-1, 1:-1][on_edge]
                u = np.maximum(ties.hypot(ux, uy), 1e-9)
                rj, ri = np.nonzero(on_edge)
                ex, ey = PX[1:-1, 1:-1][on_edge], PY[1:-1, 1:-1][on_edge]
                kn = rings_at(v["rings"], ex, ey, known=True)[2]
                edges.append(np.column_stack([rj + ja + 1, ri + ia + 1, ex + EDGE_IN * ux / u, ey + EDGE_IN * uy / u,
                                              ex - EDGE_IN * ux / u, ey - EDGE_IN * uy / u, kn]))
        # (a street area under a cover over a passage is the passage's floor: the ground there is the street over it
        # (covers.py's covered areas, #783; the user's decision, #824), as the raster read with the covers gives it.
        # Taken as the survey's, Národní divadlo's sidewalk on the floor under the bridgehead, line 9 (-619, -597),
        # fell 4 m from the street's 193.4 m. Left to that raster, with no condition at their edge. Not under a
        # deck, a bridge: there the street below is the ground, Libeň's, Slánská's)
        passage = np.zeros(I.shape, bool)
        if self.passages is not None and (src == 1).any():
            on = src == 1
            passage[on] = shapely.contains_xy(self.passages, cx[on], cy[on])
            src[passage] = 0
        act = src == 1
        # (one membrane over the street's areas together: a line between two of them holds no height, unless their own
        # membranes differ across it by more than STEP_CUT, a wall between two levels. A line drawn across a street
        # runs straight from kerb to kerb under its crown, and each area's membrane through it dipped along it: a
        # trough of 5 cm in a crown of 8 that the crown's 20 m smoothing could not fill, test_split_across)
        M, walled = street_membrane(act, Ma, aid, {k: self.verdict(k)["rings"] for k in np.unique(aid[act])},
                                    gx0, gy0, beyond, passage) if act.any() else (Ma, np.zeros(I.shape, bool))
        z = np.full(I.shape, np.nan)
        cr = np.full(I.shape, np.nan)
        if act.any():
            g = np.full(I.shape, np.nan)
            g[act] = ipr.cells(I[act], J[act])
            g[act & self.filled(I, J)] = np.nan
            if self.covers is not None:  # (IPR as street_profile reads it: a street over a passage on its cover, #783)
                g[act] = np.fmax(g[act], self.covers.at(cx[act], cy[act]))
            d = g - M
            w = np.isfinite(d) & (np.abs(np.where(np.isfinite(d), d, 0.0)) <= CROWN_PULL)
            cov = np.zeros(I.shape, bool)
            if self.cover is not None:
                cov[act] = self.covered(cx[act], cy[act])
                w &= ~cov
            w = w.astype(float)
            # (on open ground IPR more than CROWN_PULL off the membrane over REGION_CELLS m2 or more: the survey's
            # outline is not the surface there, IPR is. A ramp's floor 2.4 m under the sidewalks' level its outline
            # carries, line 22 (-2780, 169), came out flat at that level, its floor's 1.85 m rise gone. Not where such
            # a region touches a structure and IPR stands over the survey: IPR's own ramp up to a deck's end is the
            # error the survey mends (#996). Under the survey, IPR there is the ground: the arm of Divadelní's road
            # into the underpass by Národní divadlo, line 9 (-624, -562), its line on a wall's top, stood 0.9 m over
            # the floor IPR reads)
            off = act & np.isfinite(d) & ~cov & (np.abs(np.where(np.isfinite(d), d, 0.0)) > CROWN_PULL)
            region = np.zeros(I.shape, bool)
            lab, n = ndimage.label(off, np.ones((3, 3)))
            if n:
                big = np.bincount(lab.ravel(), minlength=n + 1) >= REGION_CELLS
                big[0] = False
                up = ndimage.median(np.where(np.isfinite(d), d, 0.0), lab, np.arange(n + 1)) > 0
                near = np.zeros(n + 1, bool)
                near[np.unique(lab[ndimage.binary_dilation(cov) & (lab > 0)])] = True
                big &= ~(near & np.asarray(up, bool))
                region = big[lab]
            # (the crown is 0 on the survey's lines round the street, so the level along it stays theirs: a crown free
            # there carries IPR's own level along at every length the smoothing passes. Not on a line between two of
            # its areas: one drawn across a street runs straight from kerb to kerb, under the crown; held there, the
            # crown left a trough of 0.25 m across the road by Libeň, line 37 (6032, 808). A line that IPR reads
            # EDGE_FREE or more off this side EDGE_IN m in, and nearer the other side's IPR EDGE_IN m out than this
            # side's, is the other side's (a platform's top seen from the road): free there. A level the survey and
            # IPR merely disagree on stays the survey's)
            held = np.zeros(I.shape, bool)
            ours = src > 0
            round_ = np.zeros(I.shape, bool)  # (a cell with a neighbour on the grid that is none of these areas)
            round_[1:, :] |= ~ours[:-1, :]
            round_[:-1, :] |= ~ours[1:, :]
            round_[:, 1:] |= ~ours[:, :-1]
            round_[:, :-1] |= ~ours[:, 1:]
            round_ |= walled
            if edges:
                Eg = np.concatenate(edges)
                Eg = Eg[round_[Eg[:, 0].astype(int), Eg[:, 1].astype(int)]]
            if edges and len(Eg):
                r, c = Eg[:, 0].astype(int), Eg[:, 1].astype(int)
                d_in = bilinear(np.where(w > 0, d, np.nan), gx0, gy0, Eg[:, 2], Eg[:, 3])
                out_z = self.lidar(Eg[:, 4], Eg[:, 5])
                out_z[self.covered(Eg[:, 4], Eg[:, 5])] = np.nan
                with np.errstate(invalid="ignore"):
                    free = (np.abs(d_in) >= EDGE_FREE) & (np.abs(out_z - M[r, c]) < 0.5 * np.abs(d_in))
                keep = ~free & (Eg[:, 6] > 0)  # (and not where the outline has no height: nothing to hold to)
                held[r[keep], c[keep]] = True
            held &= act & ~region
            d = np.where(held, 0.0, d)
            w = np.where(held, HOLD, w)
            cr = crown(act, d, w, ref=M)
            z[act] = M[act] + cr[act]
            if region.any():  # (IPR there, blended into the survey's surface over BLEND m round it: no seam)
                u = np.clip(ndimage.distance_transform_edt(~region) / BLEND, 0.0, 1.0)
                band = act & (u < 1) & np.isfinite(g)
                z[band] = u[band] * z[band] + (1 - u[band]) * g[band]
                src[region] = 3
        # (an area on the lidar is left to the raster as street_profile reads it, with its covers: Target's fallback)
        out = {"x0": float(cx[0, 0]), "y1": float(cy[0, 0]), "z": z, "src": src, "crown": cr, "membrane": M,
               "own": Ma,
               "held": held if act.any() else np.zeros(I.shape, bool)}
        while len(self.grids) >= GRIDS_KEPT:  # (a line's squares one after another: the last few kept, not all)
            self.grids.pop(next(iter(self.grids)))
        self.grids[key] = out
        return out

    def at(self, box, x, y):
        """The surface at city points of a box's grid (NaN off the carriageway areas)."""
        G = self.grid(box)
        return bilinear(G["z"], G["x0"], G["y1"], np.asarray(x, float), np.asarray(y, float))

    def target(self, box, fallback):
        """An IprDtm-like sampler (sample(E, N) in S-JTSK) for a box: the surface on the carriageway areas, `fallback`
        (the raster as street_profile reads it, with its covers) elsewhere."""
        return Target(self, box, fallback)

    def log(self):
        """The verdict of every area: {"areas": n, "lidar": [{"c", "at", "why", "off"}], "dropped": vertices}."""
        out = {"areas": len(self.areas), "lidar": [], "dropped": 0, "vertices": 0}
        for k, a in enumerate(self.areas):
            v = self.verdict(k)
            out["dropped"] += v["dropped"]
            out["vertices"] += v["vertices"]
            if v["source"] == "lidar":
                p = self.polys[k].representative_point()
                out["lidar"].append({"c": a["c"], "at": [round(p.x, 1), round(p.y, 1)], "why": v["why"], "off": v["off"],
                                     "m2": round(self.polys[k].area)})
        return out


class Target:
    """street_profile's lidar for one square: the survey's surface where it has one, the raster elsewhere."""

    def __init__(self, ss, box, fallback):
        self.ss, self.box, self.fallback = ss, box, fallback

    def sample(self, E, N):
        E, N = np.asarray(E, float), np.asarray(N, float)
        shape = E.shape
        x, y = self.ss.F.from_jtsk(E.ravel(), N.ravel())
        z = self.ss.at(self.box, np.asarray(x, float), np.asarray(y, float))
        miss = ~np.isfinite(z)
        if miss.any():
            z[miss] = np.asarray(self.fallback.sample(E.ravel()[miss], N.ravel()[miss]), float)
        return z.reshape(shape)


def off_the_walk(rings, kerbs):
    """A sidewalk is nearly flat across (data/truth.json sidewalk-crossfall, 0.5-2 %): a vertex off its kerb edges
    (kerbs: per ring, 1 for an edge from vertex i to i + 1 that is a kerb) within WALK_REACH m of them, more than
    WALK_OFF + WALK_FALL x its distance off the kerb's height there, is another level's (a wall's top behind the walk)
    and loses its height, in place. Under Libeň's railway deck, line 37 (5944, 697), where IPR cannot read the walk,
    the back of sidewalk 3090 stands 1.1-1.3 m over its kerb 4 m away, an upright wall's top (the user's photographs,
    #1039), and the membrane climbed 30 % across it. Returns how many lost their heights."""
    segs = []
    for r, k in zip(rings, kerbs):
        n = len(r)
        for i, f in enumerate(k[:n]):
            a, b = r[i], r[(i + 1) % n]
            if f and a[2] is not None and b[2] is not None:
                segs.append((a, b))
    if not segs:
        return 0
    lines = [shapely.LineString([a[:2], b[:2]]) for a, b in segs]
    tree = ties.STRtree(lines)
    on_kerb = {(round(q[0], 3), round(q[1], 3)) for a, b in segs for q in (a, b)}
    n = 0
    for r in rings:
        for q in r:
            if q[2] is None or (round(q[0], 3), round(q[1], 3)) in on_kerb:
                continue
            p = shapely.Point(q[0], q[1])
            j = int(tree.nearest(p))
            dist = lines[j].distance(p)
            if dist > WALK_REACH:
                continue
            a, b = segs[j]
            t = lines[j].project(p) / max(lines[j].length, 1e-9)
            zk = a[2] + t * (b[2] - a[2])
            if abs(q[2] - zk) > WALK_OFF + WALK_FALL * dist:
                q[2] = None
                n += 1
    return n


def with_holes(a):
    from shapely.geometry import Polygon
    g = Polygon([p[:2] for p in a["r"]], [[p[:2] for p in h] for h in a.get("h", []) if len(h) >= 3])
    return g if g.is_valid else g.buffer(0)


def fill_keys(ipr):
    """The cells IPR's reader fills (its pits and ramps, tools/ipr_pits.py) as sorted keys i * 100003 + j."""
    f = getattr(ipr, "_fills", None) or {}
    keys = [((tx * ipr.tw + c).astype(np.int64)) * 100003 + (ty * ipr.th + r).astype(np.int64)
            for (tx, ty), (r, c, _) in f.items()]
    return np.unique(np.concatenate(keys)) if keys else np.zeros(0, np.int64)


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    from geo import Frame
    from ipr_dtm import IprDtm
    ln = argv[argv.index("--line") + 1]
    dtm = json.load(open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8"))
    ss = SurveyStreet(dtm, IprDtm(), Frame())
    lg = ss.log()
    by = {}
    for q in lg["lidar"]:
        by[q["why"]] = by.get(q["why"], 0) + 1
    print(f"line {ln}: {lg['areas']} carriageway areas, {len(lg['lidar'])} on the lidar ({by}); "
          f"{lg['dropped']} of {lg['vertices']} vertices read dropped")
    for q in sorted(lg["lidar"], key=lambda q: -q["m2"])[:20]:
        print(f"  {q['c']:8} {q['m2']:7} m2 at ({q['at'][0]}, {q['at'][1]}): {q['why']} {q['off'] if q['off'] is not None else ''}")
    if "--json" in argv:
        with open(argv[argv.index("--json") + 1], "w", encoding="utf-8", newline="\n") as f:
            json.dump(lg, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
