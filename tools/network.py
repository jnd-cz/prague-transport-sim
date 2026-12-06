# SPDX-License-Identifier: AGPL-3.0-or-later
"""The network as a layer the build makes (#658): what each shift's Start built from the survey, built once here.

    python -P -E tools/network.py --lines 37                    # data/line37.network.json (after ground_mesh.py)

The design note (docs/decisions/2026-11-18-network-layer.md): the roads, their lanes, the footways, the doors, the
signals, and what the platforms and stops read of the survey. The page builds none
of it (src/traffic.js, src/platforms.js read the file): its rules were ported here whole and in its order, and before
the page's went its network and this one were the same to the cm on lines 9, 17, 22, 23 and 37 (#667, #668):
- src/streets.js widenTramStreets: a road with tracks along it is 3.2 m wider a track (the page does it at load);
- the vehicle ways split at every node another way shares (the junctions), each piece smoothed (src/route.js
  smoothPolyline: every 3 m, over 6 m);
- cars only on public roads (OSM's `c`) from 5 m wide;
- `_fitRoad`: every 4 m, the survey's carriageway across ±16 m (a tram area or parking at its side trimmed, a median
  kept apart), its kerbs smoothed; `_parallelWays`: a way alongside in the same carriageway takes its own side;
- `_trackLats`: the tracks' lateral positions on the road every 4 m (ours and the opposite direction's);
- `_buildLanes`, `laneOffset`: a lane per direction and OSM lane, beside the kerbs, a median or the tracks' middle;
- the walks, one graph (#683): OSM's footways (cut where they lie on the surveyed carriageway or within TRACK_CLEAR of a
  track), OSM's crossings whole with their kind (signals, zebra, none: osm_crossings, from the local extract), the
  sidewalks the survey shows beside the roads (the tram street's where no OSM footway runs), OSM's other ways to walk
  (osm_walkways: park paths, steps, passages through buildings, underpasses), a crossing at each of OSM's crossing nodes
  with no crossing way (node_crossings), where the survey draws a sidewalk across the tracks (survey_crossings), and
  across each arm of a junction without one (corner_crossings, never across the tram street); `link_walks`: each end joined to the
  walks near it, a walk met in its middle cut there, so walks meet only at their ends (the nodes);
- `_findDoors`: a building's door where its outline comes nearest a walk;
- the signals (src/game.js `_initSignals`, `_initGauntlets`, `_crossRoad`; src/traffic.js `_bindSignals`, `_stopLine`,
  `_bindPedHeads`): the game's signals bound to the lanes ending at their junctions, each lane's stop line (OSM's where
  data/lineN.signals.json has one, else the junction's edge, never on a zebra) and its head; the pedestrian heads at
  OSM's signalled crossings;
- src/platforms.js `buildPlatforms`, `buildStop`: whether the survey draws each OSM platform, and for each of our stops
  at its stop point, the sign for every set (src/game.js `_stopZone`, #694), whether it draws the stand-in platform and
  where its platform's edge holds the shelter.

The survey is read as the page reads it: the ground file's triangles (data/lineN.ground.*, tools/ground_mesh.py), the
highest holding the point and the survey's class under it (src/groundFile.js GroundLookup.survey), the 10 m cells the
survey covers (`covered`), and data/lineN.dtm.json's underground areas (src/terrain.js classUnder). The arithmetic is
the page's, in its order, with Math.hypot as V8 computes it (js_hypot).

The file, data/lineN.network.json, positions in cm, a path's points `p` in mm (flat x, y: path_mm):
- `roads`: each with its points `p`, its OSM tags (`w` with the tracks, `o`, `b`, `t`, `tram`, `ln`, `lf`, `lb`), its
  junctions' keys `ends` (src/traffic.js key()), and where the survey fitted it its kerbs `lo`, `hi` and median `med`
  (from the centre line, + right, every 4 m), and the tracks on it `trk`; on a bridge or in a tunnel its OSM `way`
  (data.roads' index: the chain its height function spans, src/terrain.js way()); where the survey's deck carries a road
  OSM does not tag as a bridge, its stretches `dk`: [xa, ya, za, xb, yb, zb] each, where the road comes onto the deck
  and leaves it with its own surface's heights there (deck_stretches);
- `lanes`: each lane's `road` (its index), `dir`, `sel` (the lane of its direction) and points `p`;
- `walks`: each walk's points `p`, `link` for a join across a gap, `deck` (with its `way`, data.roads' index) on a
  bridge, its `links` at each end ([walk, s]: every other walk's end at that node, s 0 or its length), and on a crossing
  `x`: its kind `k` (signals, zebra, none), `src` (osm, corner), `trk` (1 where it crosses the tracks) and `r` (the
  roads whose centre line it crosses, their indexes): where the pedestrian heads stand (#1035); `under` on an
  underpass (walked unseen); `plat` on a platform or traffic island by the tracks (walked beside the tram); `ramp` on a footbridge's steps or path ([x, y, way] cm at each end: the deck it meets,
  data.roads' index, or null for the ground: its height between them);
- `doors`: [walk, s, x, y, ix, iy]: the point on the walk and the one 1.5 m inside the building;
- `lights`: each lane bound to a signal: its `lane`, the `sig` (data.signals' index), `kind` ('along' the tram street or
  'cross'), its `head`, the stop line `back` m before the lane's end and where it came from (`src`: osm, edge, short);
- `heads`: each car signal head's `p` and `face` (mrad); `lightSigs`: the signals with lanes, in order;
- `pedCross`: each signalled crossing's node `p`, its walking direction `c` (×10⁴), `sig`, `along` and `heads`;
  `pedHeads`: their heads' `p` and `face`;
- `overBridge`: the signals (data.signals' indexes) over a bridge, on the road under it: the game leaves them out;
  `overBridgeCrossings`: the pedestrian crossings (data.crossings' indexes) there: no jaywalker waits at them;
- `platforms`: each placed OSM platform's index `i` in data.platforms, its `name` and whether the survey draws it
  (`surveyed`: no strip of the page's);
- `stops`: each of our stops (data.stops): `stand`, whether its stand-in platform is drawn, and `outer`, the shelter's
  outer edge (cm right of the track) where our OSM platform stands, else null; the heights it stands on (heights(), cm):
  a Vienna-type stop's sign `zs` and shelter `zh` on the sidewalk, a stand-in platform's outer kerb `zo`.

No heights: what Start places stands on the drawn ground, the page reading it at load while every tile's lookup is held
(src/main.js settleNetwork), or once its tile's lookup comes (ground.later). The ground file is not yet the settled
surface: the page fits the road tunnels' mouths into it and blends the track's profile beside the route (measured
against the page, the file's heights stood up to 7.8 m off at a head by the Blanka tunnel's mouth, 2.8 m at a bridge's
abutment beside the route).
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

VERSION = 5  # (2: the heights Start stands things on, #682; 3: our stops' one record each, with their heights, #694;
# 4: the crossings over a bridge, #823; 5: the footways one graph, OSM's crossings with their kinds, #683)

# the survey's decks that carry a road OSM does not tag as a bridge (#1018): Hlavní nádraží's ramp by the station, line 9
# (1085, -335), OSM's primary_link 121249695 over the tram's cutting, its cars 7.5 m down on the cutting's floor under the
# deck (tools/bench/lanes.js drive). src/terrain.js DtmSurface's DECK: the level-1+ classes cars and walkers stand on
DECK = {"deck", "road", "tram", "paved", "sidewalk", "cycle", "island", "parking"}
DECK_STEP = 2.0   # m along a road
FIT_LEVEL = 1.0   # m off the survey's height at a road's centre: a carriageway beside it on another level is not its own
DECK_CLEAR = 0.3  # m over the road's own surface: the deck, not the street drawn under it, is what the road drives on
# where the road comes onto it at its level (DECK_JOIN). 2.5 m (a structure over a storey) missed Hlavní nádraží's
# sister ramp, line 9 (1066, -308): its deck 0.6-1.3 m over a parking area that sags under the lidar, the deck within
# 0.1-0.4 m of it; a street under a deck never comes onto it at its edge, the join tells them apart
DECK_JOIN = 1.0   # m: the deck meets the road's surface where the road comes onto it; a street under a bridge stays a
# storey under it, the deck's slab and the clearance (4.2 m and more for cars). At Hlavní nádraží 0.13 m where the ramp
# comes onto the bridge, 0.84 m where it leaves the invented deck (zps_decks.invent); with 2 m, two roads on line 9 took
# a deck 1.9 m over them at a junction as theirs
DECK_MIN = 2.0    # m of road on the deck at least: a road's last sample under a bridge's edge is no stretch
DECK_REACH = 6.0  # m past the deck's end the road's surface may take to meet it (an abutment the survey draws in the
# cutting's slope beside it)


# ---------------------------------------------------------------- the page's arithmetic
def js_hypot(a, b):
    """Math.hypot(a, b) as V8 computes it (src/builtins/math.tq): both scaled by the larger, the squares summed (Kahan,
    which for two adds nothing), sqrt times the larger. np.hypot (C's hypot) differs from it in the last bit."""
    a, b = np.abs(np.asarray(a, float)), np.abs(np.asarray(b, float))
    m = np.maximum(a, b)
    with np.errstate(invalid="ignore", divide="ignore"):
        n1, n2 = a / m, b / m
        out = np.sqrt(n1 * n1 + n2 * n2) * m
    return np.where(m == 0, 0.0, out)


def hyp(a, b):
    """js_hypot of two floats."""
    a, b = abs(a), abs(b)
    m = a if a > b else b
    if m == 0:
        return 0.0
    n1, n2 = a / m, b / m
    return math.sqrt(n1 * n1 + n2 * n2) * m


def js_round(v):
    """Math.round: halves toward +infinity."""
    return math.floor(v + 0.5)


def cm(v):
    return js_round(v * 100)


def mm(v):
    return js_round(v * 1000)


def path_mm(path):
    """A path's points in mm, flat x, y. (In cm a straight lane zigzagged up to 5 mm and the cars' curve speeds,
    src/traffic.js curveSpeeds, read it as curves: on line 22 the lane points cars take under 50 km/h went from 9161 to
    17206, and the seeded runs' trams came later; in mm 9261, none slower by over 1 m/s.)"""
    return [mm(v) for v in path.p.ravel().tolist()]


def smooth_polyline(pts, step=1.0, radius=6.0):
    """src/route.js smoothPolyline with a constant radius: resampled every `step` m of arc length, then a Gaussian
    window (shrinking at the ends, so they stay put). Returns the points (n, 2)."""
    p = np.asarray(pts, float)[:, :2]
    cum = [0.0]
    for i in range(1, len(p)):
        cum.append(cum[-1] + hyp(p[i, 0] - p[i - 1, 0], p[i, 1] - p[i - 1, 1]))
    cum = np.asarray(cum)
    L = float(cum[-1])
    n = max(2, js_round(L / step) + 1)
    s = L * np.arange(n) / (n - 1)
    # (the page walks j along: the last segment whose end lies before s, at most the last)
    j = np.minimum(len(p) - 2, np.searchsorted(cum[1:], s, side="left"))
    seg = cum[j + 1] - cum[j]
    seg = np.where(seg == 0, 1e-9, seg)
    t = np.clip((s - cum[j]) / seg, 0, 1)
    xs = p[j, 0] + (p[j + 1, 0] - p[j, 0]) * t
    ys = p[j, 1] + (p[j + 1, 1] - p[j, 1]) * t
    unit = L / (n - 1) or 1
    k = max(1, js_round(radius / unit)) if radius > 0 else 0
    if not k:
        return np.column_stack([xs, ys])
    w = [math.exp(-0.5 * (d / (k / 2)) * (d / (k / 2))) for d in range(k + 1)]
    i = np.arange(n)
    r = np.minimum(np.minimum(k, i), n - 1 - i)
    sx, sy, sw = np.zeros(n), np.zeros(n), np.zeros(n)
    for d in range(-k, k + 1):
        on = abs(d) <= r
        q = np.clip(i + d, 0, n - 1)
        ww = w[abs(d)]
        sx += np.where(on, xs[q] * ww, 0.0)
        sy += np.where(on, ys[q] * ww, 0.0)
        sw += np.where(on, ww, 0.0)
    return np.column_stack([sx / sw, sy / sw])


class Path:
    """src/traffic.js Path: a polyline with arc length lookups."""

    def __init__(self, pts):
        self.p = np.asarray(pts, float)[:, :2]
        s = [0.0]
        for i in range(1, len(self.p)):
            s.append(s[-1] + hyp(self.p[i, 0] - self.p[i - 1, 0], self.p[i, 1] - self.p[i - 1, 1]))
        self.s = np.asarray(s)
        self.length = float(self.s[-1])

    def at(self, s):
        """(x, y, hx, hy) arrays at the arc lengths s (an array)."""
        s = np.clip(np.asarray(s, float), 0, self.length)
        lo = np.clip(np.searchsorted(self.s, s, side="right") - 1, 0, len(self.s) - 2)
        hi = lo + 1
        a, b = self.p[lo], self.p[hi]
        seg = self.s[hi] - self.s[lo]
        seg = np.where(seg == 0, 1e-9, seg)
        t = (s - self.s[lo]) / seg
        dx, dy = b[:, 0] - a[:, 0], b[:, 1] - a[:, 1]
        ln = js_hypot(dx, dy)
        ln = np.where(ln == 0, 1.0, ln)
        return a[:, 0] + dx * t, a[:, 1] + dy * t, dx / ln, dy / ln

    def at1(self, s):
        """at() of one arc length: (x, y, hx, hy) floats."""
        return tuple(float(v[0]) for v in self.at(np.array([s], float)))


class Route:
    """src/route.js Route: the build's points as they are with the run past both termini (`ext`), s from the path's
    start; samples every 4 m in 40 m cells for `nearest`."""

    def __init__(self, pts, ext=None):
        before, after = (ext or {}).get("before") or [], (ext or {}).get("after") or []
        al = [[float(q[0]), float(q[1])] for q in [*before, *pts, *after]]
        s = [0.0]
        for i in range(1, len(al)):
            s.append(s[-1] + hyp(al[i][0] - al[i - 1][0], al[i][1] - al[i - 1][1]))
        s0 = s[len(before)]
        L = 0.0
        for i in range(1, len(pts)):
            L += hyp(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
        self.pts, self.s, self.length = al, [v - s0 for v in s], L
        self.samples, self.grid = [], {}
        v = 0.0
        while v <= self.length:
            x, y, _, _ = self.at(v)
            q = (x, y, v, len(self.samples))
            self.samples.append(q)
            self.grid.setdefault(self.key(x, y), []).append(q)
            v += 4

    @staticmethod
    def key(x, y):
        return math.floor(x / 40) * 100003 + math.floor(y / 40)

    def _index(self, s):
        S, hi = self.s, len(self.s) - 1
        if s <= S[0]:
            return 0
        if s >= S[hi]:
            return hi - 1
        lo = 0
        while hi - lo > 1:
            mid = (lo + hi) >> 1
            if S[mid] <= s:
                lo = mid
            else:
                hi = mid
        return lo

    def at(self, s):
        i = self._index(s)
        a, b = self.pts[i], self.pts[i + 1]
        seg = (self.s[i + 1] - self.s[i]) or 1e-9
        t = max(0.0, min(1.0, (s - self.s[i]) / seg))
        dl = hyp(b[0] - a[0], b[1] - a[1]) or 1e-9
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (b[0] - a[0]) / dl, (b[1] - a[1]) / dl

    def heading(self, s, span=6):
        """heading(): the chord between s - span and s + span, (hx, hy)."""
        a, b = self.at(s - span), self.at(s + span)
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = hyp(dx, dy) or 1
        return dx / ln, dy / ln

    def nearest_on_heading(self, x, y, hx, hy, min_align=0.5):
        """nearestOnHeading(): the nearest point whose heading is within acos(min_align) of (hx, hy): (d, s) or None."""
        near = self.nearest(x, y)
        if near:
            h = self.heading(near[1], 3)
            if h[0] * hx + h[1] * hy > min_align:
                return near
        cx, cy = math.floor(x / 40), math.floor(y / 40)
        out = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in self.grid.get((cx + dx) * 100003 + cy + dy, ()):
                    if q[3] + 1 >= len(self.samples):
                        continue
                    r = self.samples[q[3] + 1]
                    ex, ey = r[0] - q[0], r[1] - q[1]
                    l2 = ex * ex + ey * ey
                    if l2 < 1e-9 or (ex * hx + ey * hy) / math.sqrt(l2) <= min_align:
                        continue
                    t = max(0.0, min(1.0, ((x - q[0]) * ex + (y - q[1]) * ey) / l2))
                    d = hyp(q[0] + ex * t - x, q[1] + ey * t - y)
                    if out is None or d < out[0]:
                        out = (d, q[2] + (r[2] - q[2]) * t)
        return out

    def nearest(self, x, y):
        """(d, s) of the nearest point within ~40 m, or None: the nearest sample refined onto its neighbours' chords."""
        cx, cy = math.floor(x / 40), math.floor(y / 40)
        best, bd = None, math.inf
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in self.grid.get((cx + dx) * 100003 + (cy + dy), ()):
                    ex, ey = q[0] - x, q[1] - y
                    d = ex * ex + ey * ey
                    if d < bd:
                        bd, best = d, q
        if best is None:
            return None
        od, os_ = math.sqrt(bd), best[2]
        for o in (-1, 1):
            k = best[3] + o
            if k < 0 or k >= len(self.samples):
                continue
            r = self.samples[k]
            ex, ey = r[0] - best[0], r[1] - best[1]
            l2 = ex * ex + ey * ey
            if l2 < 1e-9:
                continue
            t = max(0.0, min(1.0, ((x - best[0]) * ex + (y - best[1]) * ey) / l2))
            d = hyp(best[0] + ex * t - x, best[1] + ey * t - y)
            if d < od:
                od, os_ = d, best[2] + (r[2] - best[2]) * t
        return od, os_


# ---------------------------------------------------------------- the survey, as the page reads it
def read_varints(buf, n, off):
    """n LEB128 varints from buf[off:]: (uint64 array, the offset after them). ground_mesh.read_varints at numpy speed."""
    if n == 0:
        return np.zeros(0, np.uint64), off
    b = np.frombuffer(buf, np.uint8, offset=off)
    ends = np.flatnonzero(b < 0x80)[:n]
    if len(ends) < n:
        raise ValueError("the ground file ends inside its varints")
    m = int(ends[-1]) + 1
    starts = np.concatenate([[0], ends[:-1] + 1])
    pos = np.arange(m)
    idx = np.repeat(np.arange(n), np.diff(np.concatenate([starts, [m]])))
    shift = (7 * (pos - starts[idx])).astype(np.uint64)
    v = (b[:m] & 0x7F).astype(np.uint64) << shift
    return np.add.reduceat(v, starts), off + m


def unzigzag(u):
    return ((u >> np.uint64(1)).astype(np.int64)) ^ -((u & np.uint64(1)).astype(np.int64))


def decode_tile(blob, layout):
    """One tile of the ground file as src/groundWorker.js decodeOne reads it: vertices (n, 3) in m, the triangles per
    class (in the layout's order) and per class with them the survey's class names under its triangles."""
    n, q = layout["vertices"], layout["unit"]
    u, off = read_varints(blob, 3 * n, 0)
    R = np.cumsum(unzigzag(u).reshape(n, 3), axis=0).astype(float)
    V = np.column_stack([layout["x0"] + R[:, 0] * q, layout["y1"] - R[:, 1] * q, layout["base"] + R[:, 2] * q])
    tris = {}
    for c, m in layout["classes"].items():
        u, off = read_varints(blob, 3 * m, off)
        d = unzigzag(u).reshape(m, 3)
        first = np.cumsum(d[:, 0])
        tris[c] = np.column_stack([first, first + d[:, 1], first + d[:, 2]])
    for c, runs in (layout.get("drawRuns") or {}).items():
        _, off = read_varints(blob, 2 * runs, off)
    area = {}
    for c, runs in (layout.get("areaRuns") or {}).items():
        u, off = read_varints(blob, 2 * runs, off)
        rl = u.astype(np.int64).reshape(runs, 2)
        area[c] = np.repeat(np.asarray(layout["area"][c], dtype=object)[rl[:, 0]], rl[:, 1])
    return V, tris, area


COVER_CELL = 10  # m (src/groundWorker.js: src/terrain.js TriIndex's cover)
LOOKUP_CELL = 16  # m (src/groundFile.js: a tile's lookup grid)
GRID = 2.0  # m: this lookup's own grid of candidates (the answer is the page's: every triangle holding the point)


class TerrainGrid:
    """src/terrain.js Terrain: the line's coarse terrain grid (data.terrain: int16 in base64, rows going south), heights
    on the two triangles of each cell as the page draws them; what answers past the ground file's tiles."""

    def __init__(self, t):
        import base64
        raw = np.frombuffer(base64.b64decode(t["data"]), "<i2").astype(float)
        self.h = (t["base"] + raw * t["scale"]).astype(np.float32).astype(float)
        self.x0, self.y0, self.dx, self.dy, self.nx, self.ny = t["x0"], t["y0"], t["dx"], t["dy"], t["nx"], t["ny"]

    def height(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        fx, fy = (x - self.x0) / self.dx, (y - self.y0) / self.dy
        ix, iy = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64)
        tx, ty = fx - ix, fy - iy

        def cell(i, j):
            return self.h[np.clip(j, 0, self.ny - 1) * self.nx + np.clip(i, 0, self.nx - 1)]

        a, b, c, d = cell(ix, iy), cell(ix + 1, iy), cell(ix, iy + 1), cell(ix + 1, iy + 1)
        return np.where(tx + ty <= 1, a + (b - a) * tx + (c - a) * ty, d + (c - d) * (1 - tx) + (b - d) * (1 - ty))


class Survey:
    """The page's survey reads: classAt (GroundLookup.survey's class), covered and classUnder, for arrays of points."""

    def __init__(self, ln, terrain=None, file=None):
        """`file`: the ground file as (layout, blob) in memory (tools/ground_mesh.py reads the ground it is building)."""
        if file:
            self.layout, self.blob = file
        else:
            with open(os.path.join(ROOT, "data", f"line{ln}.ground.json"), encoding="utf-8") as f:
                self.layout = json.load(f)
            with open(os.path.join(ROOT, "data", f"line{ln}.ground.bin"), "rb") as f:
                self.blob = f.read()
        self.T = self.layout["tile"]
        self.E0, self.N0 = self.layout["origin"]
        self.tiles = {(t["e"], t["n"]): t for t in self.layout["tiles"]}
        self.names = [""]  # the survey's classes (0: none)
        self.ids = {"": 0}
        self.kinds = []  # the file's classes ('terrain', 'survey', 'bed', 'plot'): GroundLookup.kinds
        self.cache = {}
        with open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8") as f:
            dtm = json.load(f)
        self.under = [(a["c"], np.asarray(a["r"], float)[:, :2]) for a in dtm["areas"] if a["l"] < 0 and len(a.get("r") or ()) > 2]
        self.grid = TerrainGrid(terrain) if terrain else None

    def _tile(self, key):
        if key in self.cache:
            return self.cache[key]
        t = self.tiles[key]
        V, tris, area = decode_tile(self.blob[t["offset"]:t["offset"] + t["bytes"]], t["layout"])
        x0, y0 = t["e"] * self.T - self.E0, t["n"] * self.T - self.N0
        vx, vy = V[:, 0], V[:, 1]
        TV, TA, TK = [], [], []
        for c, F in tris.items():
            if c == "wall":
                continue
            a, b, d = F[:, 0], F[:, 1], F[:, 2]
            up = (((vx[a] == vx[b]) & (vy[a] == vy[b])) | ((vx[b] == vx[d]) & (vy[b] == vy[d])) |
                  ((vx[a] == vx[d]) & (vy[a] == vy[d])))
            names = area.get(c)
            ids = (np.array([self._id(s) for s in names], np.int32) if names is not None else np.zeros(len(F), np.int32))
            if c not in self.kinds:
                self.kinds.append(c)
            TV.append(F[~up])
            TA.append(ids[~up])
            TK.append(np.full(int((~up).sum()), self.kinds.index(c), np.int8))
        TV = np.vstack(TV) if TV else np.zeros((0, 3), np.int64)
        TA = np.concatenate(TA) if TA else np.zeros(0, np.int32)
        TK = np.concatenate(TK) if TK else np.zeros(0, np.int8)
        # (the 10 m cells the survey's triangles touch, from their corners as decoded)
        cover = set()
        sv = TV[TA > 0]
        if len(sv):
            X, Y = vx[sv], vy[sv]
            i0, i1 = np.floor(X.min(1) / COVER_CELL).astype(np.int64), np.floor(X.max(1) / COVER_CELL).astype(np.int64)
            j0, j1 = np.floor(Y.min(1) / COVER_CELL).astype(np.int64), np.floor(Y.max(1) / COVER_CELL).astype(np.int64)
            for a0, a1, b0, b1 in set(zip(i0.tolist(), i1.tolist(), j0.tolist(), j1.tolist())):
                for i in range(a0, a1 + 1):
                    for j in range(b0, b1 + 1):
                        cover.add(i * 100003 + j)
        # (the page's lookup: 32-bit corners from the tile's corner, heights 32-bit)
        lx = (vx - x0).astype(np.float32).astype(float)
        ly = (vy - y0).astype(np.float32).astype(float)
        lz = V[:, 2].astype(np.float32).astype(float)
        # candidates: each triangle in the GRID cells its box touches (a hair wider: the page's tolerance)
        P = lx[TV], ly[TV]
        side = int(math.ceil(self.T / GRID)) + 1
        gi0 = np.clip(np.floor((P[0].min(1) - 1e-4) / GRID).astype(np.int64), 0, side - 1)
        gi1 = np.clip(np.floor((P[0].max(1) + 1e-4) / GRID).astype(np.int64), 0, side - 1)
        gj0 = np.clip(np.floor((P[1].min(1) - 1e-4) / GRID).astype(np.int64), 0, side - 1)
        gj1 = np.clip(np.floor((P[1].max(1) + 1e-4) / GRID).astype(np.int64), 0, side - 1)
        wi, wj = gi1 - gi0 + 1, gj1 - gj0 + 1
        cnt = wi * wj
        tri = np.repeat(np.arange(len(TV)), cnt)
        k = np.arange(len(tri)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        cell = (gj0[tri] + k // wi[tri]) * side + gi0[tri] + k % wi[tri]
        order = np.argsort(cell, kind="stable")
        start = np.searchsorted(cell[order], np.arange(side * side + 1))
        out = {"x0": x0, "y0": y0, "lx": lx, "ly": ly, "lz": lz, "TV": TV, "TA": TA, "TK": TK, "cover": cover,
               "side": side, "start": start, "tris": tri[order]}
        self.cache[key] = out
        return out

    def _id(self, s):
        if s not in self.ids:
            self.ids[s] = len(self.names)
            self.names.append(s)
        return self.ids[s]

    def _keys(self, x, y):
        return (np.floor((x + self.E0) / self.T).astype(np.int64), np.floor((y + self.N0) / self.T).astype(np.int64))

    def survey(self, x, y):
        """(class id per point, 0 where the ground is not the survey's or there is none; its height, NaN off the
        ground): GroundLookup.survey, the highest triangle holding the point (the first of equals)."""
        return self.hit(x, y)[:2]

    def hit(self, x, y):
        """survey()'s two and the file's class of that triangle (an index into self.kinds, -1 off the ground):
        GroundLookup.height is the height, .kind the class, .bedOffSurvey a 'bed' with no survey class."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        cid, zz, kk = np.zeros(len(x), np.int32), np.full(len(x), np.nan), np.full(len(x), -1, np.int8)
        ke, kn = self._keys(x, y)
        for e, n in set(zip(ke.tolist(), kn.tolist())):
            if (e, n) not in self.tiles:
                continue
            m = np.flatnonzero((ke == e) & (kn == n))
            g = self._tile((e, n))
            px, py = x[m] - g["x0"], y[m] - g["y0"]
            gi, gj = np.floor(px / GRID).astype(np.int64), np.floor(py / GRID).astype(np.int64)
            ok = (gi >= 0) & (gj >= 0) & (gi < g["side"]) & (gj < g["side"])
            ok &= (np.floor(px / LOOKUP_CELL) < math.floor(self.T / LOOKUP_CELL) + 1) & (np.floor(py / LOOKUP_CELL) < math.floor(self.T / LOOKUP_CELL) + 1)
            c = np.where(ok, gj * g["side"] + gi, 0)
            a, b = g["start"][c], g["start"][c + 1]
            cnt = np.where(ok, b - a, 0)
            pt = np.repeat(np.arange(len(m)), cnt)
            t = g["tris"][np.repeat(a, cnt) + np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)]
            V = g["TV"][t]
            lx, ly, lz = g["lx"], g["ly"], g["lz"]
            ax, ay, bx, by, cx, cy = lx[V[:, 0]], ly[V[:, 0]], lx[V[:, 1]], ly[V[:, 1]], lx[V[:, 2]], ly[V[:, 2]]
            qx, qy = px[pt], py[pt]
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            with np.errstate(invalid="ignore", divide="ignore"):
                w0 = ((by - cy) * (qx - cx) + (cx - bx) * (qy - cy)) / d
                w1 = ((cy - ay) * (qx - cx) + (ax - cx) * (qy - cy)) / d
            w2 = 1 - w0 - w1
            eps = -1e-7
            hit = (d != 0) & (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
            z = w0 * lz[V[:, 0]] + w1 * lz[V[:, 1]] + w2 * lz[V[:, 2]]
            pt, t, z = pt[hit], t[hit], z[hit]
            if not len(pt):
                continue  # (none of the tile's points on a triangle: OSM's paths reach past the ground's edge, #683)
            o = np.lexsort((t, -z, pt))
            pt, t, z = pt[o], t[o], z[o]
            first = np.r_[True, pt[1:] != pt[:-1]]
            cid[m[pt[first]]] = g["TA"][t[first]]
            zz[m[pt[first]]] = z[first]
            kk[m[pt[first]]] = g["TK"][t[first]]
        return cid, zz, kk

    def class_at(self, x, y):
        """dtm.classAt: the survey's class names per point (None off the survey)."""
        cid, _ = self.survey(x, y)
        return np.asarray([self.names[i] or None for i in range(len(self.names))], dtype=object)[cid]

    def covered(self, x, y):
        """dtm.covered: whether the survey is about the point's 10 m cell (the tile's own cells)."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = np.zeros(len(x), bool)
        ke, kn = self._keys(x, y)
        cell = np.floor(x / COVER_CELL).astype(np.int64) * 100003 + np.floor(y / COVER_CELL).astype(np.int64)
        for e, n in set(zip(ke.tolist(), kn.tolist())):
            if (e, n) not in self.tiles:
                continue
            m = np.flatnonzero((ke == e) & (kn == n))
            cv = self._tile((e, n))["cover"]
            out[m] = [c in cv for c in cell[m].tolist()]
        return out

    def class_under(self, x, y):
        """dtm.classUnder: the first underground area holding the point (even-odd), its class; else None."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = np.full(len(x), None, dtype=object)
        left = np.ones(len(x), bool)
        for c, r in self.under:
            inside = np.zeros(len(x), bool)
            xj, yj = r[-1]
            for xi, yi in r:
                with np.errstate(invalid="ignore", divide="ignore"):
                    cross = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi) + xi)
                inside ^= cross
                xj, yj = xi, yi
            hit = inside & left
            out[hit] = c
            left &= ~hit
        return out


# ---------------------------------------------------------------- the line, as the page loads it
def load_line(ln):
    """The line data as the page loads it (src/lineFiles.js): data/lineN.json, OSM's traffic signals where the line has them
    (data/lineN.signals.json as `osmSignals`), the tram streets widened."""
    with open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8") as f:
        data = json.load(f)
    p = os.path.join(ROOT, "data", f"line{ln}.signals.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            data["osmSignals"] = json.load(f)
    widen_tram_streets(data)
    return data


def densify(line, max_len=4.0):
    out = [line[0]]
    for i in range(1, len(line)):
        a, b = line[i - 1], line[i]
        n = math.ceil(hyp(b[0] - a[0], b[1] - a[1]) / max_len)
        for k in range(1, n + 1):
            out.append([a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n])
    return out


class SegmentIndex:
    """src/worldMesh.js SegmentIndex (no widths): distance to the nearest segment, up to about a cell."""

    def __init__(self, cell=10):
        self.cell, self.map = cell, {}

    def add_line(self, line):
        c = self.cell
        for i in range(1, len(line)):
            a, b = line[i - 1], line[i]
            seg = (a[0], a[1], b[0], b[1])
            for ii in range(math.floor(min(a[0], b[0]) / c), math.floor(max(a[0], b[0]) / c) + 1):
                for jj in range(math.floor(min(a[1], b[1]) / c), math.floor(max(a[1], b[1]) / c) + 1):
                    self.map.setdefault((ii, jj), []).append(seg)

    def dist(self, x, y):
        c = self.cell
        ci, cj = math.floor(x / c), math.floor(y / c)
        best = math.inf
        for i in range(ci - 1, ci + 2):
            for j in range(cj - 1, cj + 2):
                for ax, ay, bx, by in self.map.get((i, j), ()):
                    dx, dy = bx - ax, by - ay
                    l2 = (dx * dx + dy * dy) or 1e-9
                    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
                    best = min(best, hyp(ax + dx * t - x, ay + dy * t - y))
        return best


def widen_tram_streets(data):
    """src/streets.js widenTramStreets: a road with a track along most of it (within 2.6 m of 60 % of its points every
    5 m) is a tram street, 3.2 m wider a track (tracks on both sides of the centre at 30 % of them: two)."""
    idx = SegmentIndex(10)
    for t in data["tracks"]:
        idx.add_line(t["p"])
    for r in data["roads"]:
        if r.get("f") or r["w"] < 5 or len(r["p"]) < 2:
            continue
        n = near = both = 0
        pts = densify(r["p"], 5)
        for i, (x, y) in enumerate(pts):
            n += 1
            if idx.dist(x, y) < 2.6:
                near += 1
            a, c = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
            hx, hy = c[0] - a[0], c[1] - a[1]
            hl = hyp(hx, hy) or 1
            ox, oy = (-hy / hl) * 1.6, (hx / hl) * 1.6
            if idx.dist(x + ox, y + oy) < 0.8 and idx.dist(x - ox, y - oy) < 0.8:
                both += 1
        if near / n < 0.6:
            continue
        r["tram"] = 2 if both / n > 0.3 else 1
        r["w"] += 3.2 * r["tram"]


# ---------------------------------------------------------------- the roads
def pieces(data):
    """The vehicle ways split at every node another vehicle way shares (src/traffic.js: real junctions); footways
    whole. Each piece a dict of its way's tags with its own `p`."""
    uses = {}
    for r in data["roads"]:
        if r.get("f") or len(r["p"]) < 2:
            continue
        for k in {(p[0], p[1]) for p in r["p"]}:
            uses[k] = uses.get(k, 0) + 1
    out = []
    for k, r in enumerate(data["roads"]):
        if len(r["p"]) < 2:
            continue
        if r.get("f"):
            out.append({**r, "src": k})
            continue
        cur = [r["p"][0]]
        for i in range(1, len(r["p"])):
            cur.append(r["p"][i])
            if i < len(r["p"]) - 1 and uses.get((r["p"][i][0], r["p"][i][1]), 0) > 1:
                out.append({**r, "p": cur, "src": k})
                cur = [r["p"][i]]
        out.append({**r, "p": cur, "src": k})
    return out


def jkey(p):
    """src/traffic.js key(): a junction's key."""
    return f"{js_round(p[0])},{js_round(p[1])}"


class Decks:
    """The survey's level-1+ areas cars and walkers stand on (DECK), read at points as the page reads a deck inside its
    outline: its corners' heights by inverse distance to the fourth power (src/terrain.js DtmSurface ringZ; the page
    interpolates its 5 m mesh between them, the corners' own heights at the outline), the highest area holding a point
    (deckAt without a reference). Enough to tell a deck that carries a road from one over it; the page reads its own."""

    def __init__(self, ln, areas=None):
        import shapely
        if areas is None:
            with open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8") as f:
                areas = json.load(f)["areas"]
        self.polys, self.corners = [], []
        for a in areas:
            if a["l"] < 1 or a["c"] not in DECK or len(a.get("r") or ()) < 3:
                continue
            rings = [a["r"]] + [h for h in a.get("h", []) if len(h) >= 3]
            if any(q[2] is None for r in rings for q in r):
                continue
            poly = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in rings[1:]]).buffer(0)
            if poly.is_empty:
                continue
            self.polys.append(poly)
            self.corners.append(np.asarray([q for r in rings for q in r], float))
        self.tree = shapely.STRtree(self.polys) if self.polys else None

    def at(self, x, y, ref=None):
        """The highest deck's height at each point, NaN where none holds it; with ref (a height per point), the deck
        nearest it (overlapping decks: Hlavní nádraží's sister ramp has two 0.2-0.5 m apart, the lower on the lidar)."""
        import shapely
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = np.full(len(x), np.nan)
        if self.tree is None or not len(x):
            return out
        pi, ai = self.tree.query(shapely.points(x, y), predicate="within")
        for i, j in zip(pi.tolist(), ai.tolist()):
            c = self.corners[j]
            w = 1 / (((c[:, 0] - x[i]) ** 2 + (c[:, 1] - y[i]) ** 2) ** 2 + 1e-3)
            z = float((w * c[:, 2]).sum() / w.sum())
            if ref is None or not np.isfinite(ref[i]):
                if not z <= out[i]:
                    out[i] = z
            elif not abs(z - ref[i]) >= abs(out[i] - ref[i]):
                out[i] = z
        return out


def _reaches(road, e):
    """Whether road runs on over a structure at its end node e (deck_stretches): a bridge, or a stretch of its own the
    deck carries on past that end."""
    ends = road.get("ends") or ()
    if e is None or e not in ends:
        return False
    if road["b"]:
        return True
    st = road["dk"] or ()
    return bool(st) and bool((ends[0] == e and st[0][6]) or (ends[1] == e and st[-1][7]))


# ---------------------------------------------------------------- OSM's crossings (#683)
KINDS = ("signals", "zebra", "none")  # a crossing's kinds, the strongest first
MATCH = 0.3  # m: a line footway whose ends lie this near a crossing way's is that crossing
NODE = 1.0  # m: walk ends this near are one node; an end this near another walk's middle cuts it there
TRACK_CLEAR = 2.8  # m: walks keep this far from a track's centre line (src/traffic.js TRACK_CLEAR)
LIFT_NEAR = 15.0  # m: a place this near our track on a bridge (in a tunnel) is beside that track's bridged part
PLATFORM_END = 1.0  # m: a platform's walk along its middle ends this far in from its ends
PLATFORM_NEAR = 3.0  # m: a footway ending this near a platform's line or outline ends at it
SHARED = 0.1  # m: a walk's end this near an underpass's node is the stairs down to it (OSM's shared node)
TRK = 1.0  # m: a crossing passing this near a track's centre line crosses the tracks
ISLAND = 30.0  # m: a piece of the footway network with less footway than this is dropped
STUB = 4.0  # m: a dead-end walk shorter than this, or a walk from a node back to it, is dropped (_cut, #683)
RING = 10.0  # m: a ring of three walks or links shorter than this round loses its longest (_cut, #1075)
COVER = 5.0  # m: a tram street's sidewalk this near an OSM footway is that footway's
NODE_FREE = 10.0  # m: a crossing node or survey crossing with a crossing walk this near has its crossing
NODE_ON = 4.0  # m: a crossing node this near a road's (a track's) centre line lies on it
NODE_REACH = 15.0  # m: a crossing over the tracks ends at the first walk this far out past TRACK_CLEAR
SURVEY_RUN = (2, 25)  # m: a run of sidewalk under a track's centre line this long is a crossing over it
ENTRANCE_REACH = 15.0  # m: a metro entrance is a door on the nearest walk this near
END_KERB = 3.0  # m: a walk ending this far beyond a road's kerb, heading into it, ends at the road
CUT_CROSS = 25.0  # m: a footway's part on the carriageway this short, between two parts off it, is a crossing
SHIFT = 4.0  # m: a footway drawn on the carriageway moves onto the survey's sidewalk this near across it
SHIFT_SHARE = 0.8  # of its points with a sidewalk that near, or it is cut there (a footway across a road)
WALK_REACH = 30.0  # m: OSM's other ways to walk this near the line's roads are taken (osm_walkways)
CORNER_FREE = 30.0  # m: an arm crossed by an OSM crossing this near its junction gets no corner crossing
CORNER_BACK = 3.0  # m: a corner crossing lies this far past the widest other arm's kerb
CORNER_OUT = 8.0  # m: a corner crossing's end is the first walk this far out from the kerb


def seg_dist(x, y, ax, ay, bx, by):
    """The distance from (x, y) to the segment a-b."""
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
    return hyp(ax + dx * t - x, ay + dy * t - y)


def crosses(ax, ay, bx, by, cx, cy, dx, dy):
    """Whether the segments a-b and c-d cross (touching counts)."""
    def side(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    d1, d2 = side(cx, cy, dx, dy, ax, ay), side(cx, cy, dx, dy, bx, by)
    d3, d4 = side(ax, ay, bx, by, cx, cy), side(ax, ay, bx, by, dx, dy)
    return d1 * d2 <= 0 and d3 * d4 <= 0 and (d1, d2, d3, d4) != (0, 0, 0, 0)


def crossing_kind(t):
    """A crossing's kind from OSM's tags on its way or a node of it: 'signals' (a light), 'zebra' (marked: the walker
    has the way) or 'none'. (Prague's crossing=uncontrolled is a zebra: marked, without a light.)"""
    c, m = t.get("crossing"), t.get("crossing:markings")
    if c in ("traffic_signals", "pedestrian_signals") or t.get("crossing:signals") == "yes":
        return "signals"
    if m == "no" or c in ("unmarked", "informal", "no"):
        return "none"
    if c in ("zebra", "marked", "uncontrolled") or m is not None or t.get("crossing_ref") == "zebra":
        return "zebra"
    return "none"


def osm_crossings(data):
    """OSM's crossing ways (footway=crossing) round the line's footways, from the local extract: [((x0, y0), (x1, y1),
    kind)], the kind the strongest of the way's and its crossing nodes' (crossing_kind). Empty without the extract."""
    import osm_local
    from geo import Frame
    ends = [p for r in data["roads"] if r.get("f") and len(r["p"]) > 1 for p in (r["p"][0], r["p"][-1])]
    if not ends or not osm_local.available():
        return []
    F = Frame()
    ways = osm_local.ways(lambda t: t.get("footway") == "crossing", bbox=F.bbox(ends, 5))
    want = {n for w in ways for n in w["nodes"]}
    nodes = {n["id"]: n["tags"] for n in osm_local.nodes(lambda t: t.get("highway") == "crossing") if n["id"] in want}
    out = []
    for w in ways:
        g = w["geometry"]
        x, y = F.xy([g[0]["lat"], g[-1]["lat"]], [g[0]["lon"], g[-1]["lon"]])
        kinds = [crossing_kind(w["tags"])] + [crossing_kind(nodes[n]) for n in w["nodes"] if n in nodes]
        out.append(((float(x[0]), float(y[0])), (float(x[1]), float(y[1])), min(kinds, key=KINDS.index)))
    return out


def osm_crossing_nodes(data):
    """OSM's crossing nodes round the line's roads (highway=crossing on a road, railway=tram_crossing or crossing on a
    track), from the local extract: [(x, y, kind, on_track)]. Many are mapped without a crossing way, the sidewalks
    being the road's tags (#683: on line 17, 398 of the 1600 in the line's reach have no crossing way within 12 m)."""
    import osm_local
    from geo import Frame
    pts = [p for r in data["roads"] if len(r["p"]) > 1 for p in r["p"]]
    if not pts or not osm_local.available():
        return []
    F = Frame()
    s, w, n, e = F.bbox(pts, 5)
    nodes = [q for q in osm_local.nodes(lambda t: t.get("highway") == "crossing"
                                        or t.get("railway") in ("tram_crossing", "crossing"))
             if s <= q["lat"] <= n and w <= q["lon"] <= e]
    if not nodes:
        return []
    x, y = F.xy([q["lat"] for q in nodes], [q["lon"] for q in nodes])
    return [(float(a), float(b), crossing_kind(q["tags"]), q["tags"].get("railway") is not None)
            for q, a, b in zip(nodes, x, y)]


def mark_crossings(data, found):
    """Each footway of the line's whose ends are a crossing way's (within MATCH m, either way round) gets its kind as
    `x`. Returns how many."""
    idx = {}
    for a, b, k in found:
        for q in (a, b):
            idx.setdefault((math.floor(q[0]), math.floor(q[1])), []).append((a, b, k))

    def near(p, q):
        return hyp(p[0] - q[0], p[1] - q[1]) < MATCH

    n = 0
    for r in data["roads"]:
        if not r.get("f") or len(r["p"]) < 2:
            continue
        p, q = r["p"][0], r["p"][-1]
        cands = [c for i in (-1, 0, 1) for j in (-1, 0, 1) for c in idx.get((math.floor(p[0]) + i, math.floor(p[1]) + j), ())]
        for a, b, k in cands:
            if (near(a, p) and near(b, q)) or (near(a, q) and near(b, p)):
                r["x"] = k
                n += 1
                break
    return n


def walkable(t):
    """Whether OSM's way with tags t is a way to walk the line's roads leave out (#683): a path, steps, a corridor, a
    cycleway or track open to walkers, a passage through a building (whatever its highway), an underpass (a footway,
    path, steps or corridor in a tunnel: walked unseen); on a bridge too (a footbridge's steps, its ramp: `lift`, its
    height from the decks it meets, src/traffic.js); not closed to walkers. (A footway on a bridge is the line's.)"""
    hw = t.get("highway")
    if hw is None or t.get("tunnel") == "culvert":
        return False
    if t.get("tunnel") == "yes" and hw not in ("footway", "path", "steps", "corridor", "pedestrian"):
        return False
    foot = t.get("foot")
    if foot == "no" or (t.get("access") in ("no", "private") and foot not in ("yes", "designated", "permissive")):
        return False
    if t.get("tunnel") == "building_passage" and hw not in ("motorway", "trunk", "primary", "secondary"):
        return True
    if hw in ("path", "steps", "corridor", "bridleway"):
        return True
    return hw in ("cycleway", "track") and foot in ("yes", "designated", "permissive")


def osm_walkways(data, reach=WALK_REACH):
    """OSM's ways to walk the line's roads leave out (walkable: park paths, steps, passages), within `reach` m of the
    line's roads, from the local extract: [{p, f: 1, c: 0, w, kind}], each whole; none whose ends are a line footway's.
    Empty without the extract."""
    import osm_local
    from geo import Frame
    pts = [p for r in data["roads"] if len(r["p"]) > 1 for p in r["p"]]
    if not pts or not osm_local.available():
        return []
    near, ends = set(), set()
    for r in data["roads"]:  # (along each road every 10 m: a bridge's road has its corners 250 m apart, #683)
        for x, y in densify(r["p"], 10.0) if len(r["p"]) > 1 else ():
            near.add((math.floor(x / reach), math.floor(y / reach)))
    for r in data["roads"]:
        if r.get("f") and len(r["p"]) > 1:
            ends.add(frozenset((round(q[0]), round(q[1])) for q in (r["p"][0], r["p"][-1])))
    F = Frame()
    out = []
    for w in osm_local.ways(walkable, bbox=F.bbox(pts, reach)):
        g = w["geometry"]
        x, y = F.xy([q["lat"] for q in g], [q["lon"] for q in g])
        p = [[round(float(a), 1), round(float(b), 1)] for a, b in zip(x, y)]
        if not any((math.floor(a / reach) + i, math.floor(b / reach) + j) in near
                   for a, b in p for i in (-1, 0, 1) for j in (-1, 0, 1)):
            continue
        if frozenset((round(q[0]), round(q[1])) for q in (p[0], p[-1])) in ends:
            continue  # (the line has it, end to end: a footway through a building)
        t = w["tags"]
        rec = {"p": p, "f": 1, "c": 0, "w": 2, "kind": "passage" if t.get("tunnel") == "building_passage" else t["highway"]}
        if t.get("tunnel") == "yes":
            rec["t"] = 1  # (an underpass: walked unseen)
        if t.get("bridge") not in (None, "no"):
            rec["lift"] = 1  # (on a bridge: its height from the decks at its ends, else the ground)
        out.append(rec)
    return out


def osm_entrances(data):
    """OSM's metro entrances (railway=subway_entrance) round the line's roads, from the local extract: [(x, y)]: doors
    where walkers come up from the metro and go down into it (#683)."""
    import osm_local
    from geo import Frame
    pts = [p for r in data["roads"] if len(r["p"]) > 1 for p in r["p"]]
    if not pts or not osm_local.available():
        return []
    F = Frame()
    s, w, n, e = F.bbox(pts, 5)
    nodes = [q for q in osm_local.nodes(lambda t: t.get("railway") == "subway_entrance")
             if s <= q["lat"] <= n and w <= q["lon"] <= e]
    if not nodes:
        return []
    x, y = F.xy([q["lat"] for q in nodes], [q["lon"] for q in nodes])
    return [(float(a), float(b)) for a, b in zip(x, y)]


def sub_path(path, a, b):
    """The points of `path` from arc length a to b (a < b): the ends at a and b, the points between."""
    x0, y0, _, _ = path.at1(a)
    x1, y1, _, _ = path.at1(b)
    inner = [[float(x), float(y)] for (x, y), s in zip(path.p.tolist(), path.s.tolist()) if a + 1e-6 < s < b - 1e-6]
    return Path([[x0, y0], *inner, [x1, y1]])


def project(path, x, y, near):
    """The nearest point of `path` to (x, y) on its segments within 2 m of arc length `near`: (s, d, px, py)."""
    best = None
    i0 = min(max(0, int(np.searchsorted(path.s, near - 2, side="right")) - 1), max(0, len(path.s) - 2))
    i1 = min(len(path.s) - 1, int(np.searchsorted(path.s, near + 2, side="left")) + 1)
    for i in range(i0, max(i0 + 1, i1)):
        if i + 1 >= len(path.s):
            break
        ax, ay = path.p[i]
        bx, by = path.p[i + 1]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
        px, py = float(ax + dx * t), float(ay + dy * t)
        d = hyp(px - x, py - y)
        if best is None or d < best[1]:
            best = (float(path.s[i] + (path.s[i + 1] - path.s[i]) * t), d, px, py)
    return best


class Network:
    """The page's traffic network (src/traffic.js Traffic's constructor) built from the line data: the roads and their
    lanes, the footways (OSM's, and the sidewalks beside the roads) linked into one network, and the doors on them."""

    def __init__(self, data, survey, route, back):
        self.survey, self.route, self.back = survey, route, back
        self.lifted = [tuple(b) for b in (data.get("bridges") or []) + (data.get("tunnels") or [])]
        self.pieces = pieces(data)
        self._platforms = {}  # (OSM's platform outlines by 20 m cell: on_platform)
        self._plat_segs = {}  # (every platform's line or outline, by 20 m cell: near_platform)
        self.platform_list = data.get("platforms") or []
        for pl in self.platform_list:
            pts = [(q[0], q[1]) for q in pl.get("p") or ()]
            for a, b in zip(pts, pts[1:] + (pts[:1] if pl.get("area") else [])):
                for i in range(math.floor(min(a[0], b[0]) / 20), math.floor(max(a[0], b[0]) / 20) + 1):
                    for j in range(math.floor(min(a[1], b[1]) / 20), math.floor(max(a[1], b[1]) / 20) + 1):
                        self._plat_segs.setdefault((i, j), []).append((*a, *b))
        for pl in data.get("platforms") or ():
            ring = [(q[0], q[1]) for q in pl.get("p") or ()]
            if pl.get("area") and len(ring) > 2:
                xs, ys = [q[0] for q in ring], [q[1] for q in ring]
                for i in range(math.floor(min(xs) / 20), math.floor(max(xs) / 20) + 1):
                    for j in range(math.floor(min(ys) / 20), math.floor(max(ys) / 20) + 1):
                        self._platforms.setdefault((i, j), []).append(ring)
        # centre lines of all vehicle ways in 20 m cells (_parallelWays), in the page's order
        self.way_idx = {}
        for pi, r in enumerate(self.pieces):
            if r.get("f") or not r.get("c") or len(r["p"]) < 2:
                continue
            for i in range(1, len(r["p"])):
                a, b = r["p"][i - 1], r["p"][i]
                sg = (a[0], a[1], b[0], b[1], pi, bool(r.get("b")), bool(r.get("t")))
                for ix in range(math.floor(min(a[0], b[0]) / 20), math.floor(max(a[0], b[0]) / 20) + 1):
                    for iy in range(math.floor(min(a[1], b[1]) / 20), math.floor(max(a[1], b[1]) / 20) + 1):
                        self.way_idx.setdefault(ix * 100003 + iy, []).append(sg)
        self.roads, foot, self.closed, self.over_tracks = [], [], [], []
        for pi, r in enumerate(self.pieces):
            if len(r["p"]) < 2:
                continue
            if not r.get("f") and (not r.get("c") or r["w"] < 5):
                # (cars only on public vehicle roads; the page smooths them first, to no effect.) A street closed to cars
                # from 6 m wide still has its sidewalks (#683: Trojská by Hercovka, line 17, the tram in it)
                if r["w"] >= 6 and not r.get("b") and not r.get("t"):
                    p = Path(smooth_polyline(r["p"], 3, 6) if len(r["p"]) > 2 else r["p"])
                    self.closed.append({"piece": pi, "src": r["src"], "path": p, "w": r["w"], "fitLo": None,
                                        "fitHi": None, "fitMed": None, "b": 0, "t": 0, "along": self.along(p)})
                continue
            # (an underpass as OSM draws it: the stairs down to it meet it at its nodes)
            path = Path(smooth_polyline(r["p"], 3, 6) if len(r["p"]) > 2 and not (r.get("f") and r.get("t")) else r["p"])
            if path.length < (1 if r.get("f") else 2):
                continue
            if r.get("f"):
                foot.append((pi, path, r))  # (an underpass's `t`: walked unseen, #683)
                continue
            road = {"piece": pi, "src": r["src"], "path": path, "w": r["w"], "o": r.get("o") or 0, "tram": r.get("tram"),
                    "b": r.get("b") or 0, "t": r.get("t") or 0, "ln": r.get("ln"), "lf": r.get("lf"), "lb": r.get("lb"),
                    "ends": [jkey(r["p"][0]), jkey(r["p"][-1])], "fitLo": None, "fitHi": None, "fitMed": None,
                    "along": self.along(path)}
            self.roads.append(road)
        # OSM's other ways to walk (osm_walkways, data["walkways"]: park paths, steps, passages), after the roads' pieces
        for k, r in enumerate(data.get("walkways") or ()):
            path = Path(smooth_polyline(r["p"], 3, 6) if len(r["p"]) > 2 and not r.get("t") else r["p"])
            if path.length >= 1:
                foot.append((len(self.pieces) + k, path, {**r, "src": None}))
        self.fit()
        for road in self.roads:
            self.track_lats(road)
        self.walks = self.build_walks(foot)
        self.node_crossings(data.get("crossingNodes") or ())
        self.survey_crossings()
        self.end_crossings()
        self.corners = self.corner_crossings()
        self.lanes = []
        for k, road in enumerate(self.roads):
            self.build_lanes(k, road)
        self.link_walks()
        self.crossed()
        self.find_doors(data.get("buildings") or [], data.get("entrances") or ())

    # ------------------------------------------------------------ the tracks
    def walk_track_dist(self, x, y):
        """track_dist for the walks: the tracks on the tram's bridges and in its tunnels left out (data.bridges, tunnels:
        s along our route; the opposite track's by our route's s beside it). A walk under the tram's bridge goes on under
        it (#683: at Krejcárek, line 37, the footways under the viaduct were cut, and then crossed it as a level crossing)."""
        q = self.route.nearest(x, y) if self.route else None
        if q and q[0] < LIFT_NEAR and any(a <= q[1] <= b for a, b in self.lifted):
            return math.inf
        return self.track_dist(x, y)

    def track_dist(self, x, y):
        """trackDist(): the distance to the nearest track centre, ours or the opposite direction's."""
        q = self.route.nearest(x, y) if self.route else None
        d = q[0] if q else math.inf
        if self.back:
            q = self.back.nearest(x, y)
            d = min(d, q[0] if q else math.inf)
        return d

    def on_platform(self, x, y):
        """Whether (x, y) lies on one of OSM's platforms (data.platforms with an outline): walked beside the tram (#683:
        the footways onto Malovanka's island platforms were cut away with the tracks' clearance, and the platforms with
        them)."""
        for ring in self._platforms.get((math.floor(x / 20), math.floor(y / 20)), ()):
            c = False
            for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
                if (ay > y) != (by > y) and x < ax + (bx - ax) * (y - ay) / (by - ay):
                    c = not c
            if c:
                return True
        return False

    def near_platform(self, x, y, R):
        """Whether (x, y) lies on one of OSM's platforms or within R m of its line or outline."""
        if self.on_platform(x, y):
            return True
        i, j = math.floor(x / 20), math.floor(y / 20)
        return any(seg_dist(x, y, *sg) <= R for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1)
                   for sg in self._plat_segs.get((a, b), ()))

    def platform_walks(self):
        """A walk along each of OSM's platforms (#683: the platforms were no walks, and one reached only along itself,
        Želivského O on line 9, was cut off): along its line where OSM draws a line, along its long middle where it
        draws an area (the outline's points projected onto its main axis, PLATFORM_END m in from each end)."""
        out = []
        for pl in self.platform_list:
            pts = np.array([q[:2] for q in pl.get("p") or ()], float)
            if len(pts) < 2:
                continue
            if not pl.get("area"):
                P = Path(pts)
            else:
                c = pts.mean(0)
                _, _, vt = np.linalg.svd(pts - c)
                ax = vt[0]
                t = (pts - c) @ ax
                lo, hi = t.min() + PLATFORM_END, t.max() - PLATFORM_END
                if hi - lo < 2:
                    continue
                P = Path([c + ax * lo, c + ax * hi])
            if P.length > 1:
                out.append({"path": P, "deck": False, "way": None, "link": False, "platform": True})
        return out

    def off_tracks(self, path):
        """The parts of `path` kept off the tracks (#683): its points every 1 m, without those within TRACK_CLEAR m of a
        track's centre line, in runs over 1 m. (Before, a walk with a fifth of its points within 4 m of a track was
        dropped whole: on line 17 the only footway beside the tram's own track for 70 m, and with it the way on.)"""
        if not self.route:
            return [path]
        X, Y, _, _ = path.at(np.append(np.arange(math.floor(path.length) + 1, dtype=float), path.length))
        near = [self.walk_track_dist(x, y) < TRACK_CLEAR and not self.on_platform(x, y) for x, y in zip(X.tolist(), Y.tolist())]
        # (on the survey's platform, traffic island or sidewalk: by the tram, walked. #683: OSM's sidewalks along Trojská
        # at Hercovka, line 17, 2-2.8 m from the tracks in the street, on the survey's sidewalk, were cut away)
        if any(near) and self.survey is not None:
            on = np.isin(self.survey.class_at(X, Y), ["platform", "island", "sidewalk", "paved"]).tolist()
            near = [n and not o for n, o in zip(near, on)]
        if not any(near):
            return [path]
        runs, cur, gap = [], [], None
        for x, y, n in zip(X.tolist(), Y.tolist(), near):
            if n:
                if len(cur) > 1:
                    runs.append(cur)
                if gap is None and cur:
                    gap = [cur[-1]]
                if gap is not None:
                    gap.append([x, y])
                cur = []
            else:
                if gap is not None:
                    # (between two parts kept, a short part over the tracks: a crossing over them, #683: the sidewalks
                    # and the path beside a road's level crossing of the tram at Krejcárek, line 37)
                    gap.append([x, y])
                    G = Path(gap)
                    if G.length <= CUT_CROSS and any(self.walk_track_dist(gx, gy) < TRK for gx, gy in gap):
                        self.over_tracks.append(G)
                    gap = None
                if not cur or hyp(x - cur[-1][0], y - cur[-1][1]) > 1e-6:
                    cur.append([x, y])
        if len(cur) > 1:
            runs.append(cur)
        return [p for p in (Path(r) for r in runs) if p.length > 1]

    def along(self, path):
        """The street the tram runs in: over 40 % of its points every 10 m within 7 m of our track (no sidewalks of its
        own: the tram street's footways cover them)."""
        if not self.route:
            return False
        X, Y, _, _ = path.at(np.arange(math.ceil(path.length / 10)) * 10.0)
        near = 0
        for x, y in zip(X.tolist(), Y.tolist()):
            q = self.route.nearest(x, y)
            near += bool(q) and q[0] < 7
        return near / len(X) > 0.4

    # (the samples every 4 m of each road and the 65 points across ±16 m, read in one go)
    def fit(self):
        S = self.survey
        jobs, xs, ys = [], [], []
        L_ = np.arange(65) * 0.5 - 16
        for road in self.roads:
            if road["b"]:
                continue
            L = road["path"].length
            n = math.floor(L / 4) + 1
            x, y, hx, hy = road["path"].at(np.minimum(L, np.arange(n) * 4.0))
            on = np.ones(n, bool) if road["t"] else S.covered(x, y)
            jobs.append((road, n, x, y, hx, hy, on, len(xs)))
            i = np.flatnonzero(on)
            xs.append((x[i, None] + hy[i, None] * L_).ravel())
            ys.append((y[i, None] - hx[i, None] * L_).ravel())
        if not jobs:
            return
        X, Y = np.concatenate(xs), np.concatenate(ys)
        # (a road tunnel: the underground survey of its floor)
        tun = np.concatenate([np.full(len(xs[j[7]]), bool(j[0]["t"])) for j in jobs])
        names = np.full(len(X), None, dtype=object)
        zs = np.full(len(X), np.nan)  # (the survey's height across: a carriageway at another level is another road's)
        if (~tun).any():
            names[~tun] = S.class_at(X[~tun], Y[~tun])
            zs[~tun] = S.survey(X[~tun], Y[~tun])[1]
        if tun.any():
            names[tun] = S.class_under(X[tun], Y[tun])
        k0 = 0
        for road, n, x, y, hx, hy, on, _ in jobs:
            m = int(on.sum()) * 65
            self._fit_one(road, n, x, y, hx, hy, on, names[k0:k0 + m].reshape(-1, 65), zs[k0:k0 + m].reshape(-1, 65))
            k0 += m

    def _fit_one(self, road, n, x, y, hx, hy, on, names, zs=None):
        code = {"road": 1, "tram": 2, "parking": 3, "median": 0 if road["o"] else 4}
        lo, hi, med = [None] * n, [None] * n, [None] * n
        anyfit = False
        rows = iter(names.tolist())
        levels = iter(zs if zs is not None else [None] * len(names))
        for i in range(n):
            if not on[i]:
                continue
            row = [code.get(c, 0) for c in next(rows)]
            # (a carriageway more than FIT_LEVEL off the survey's height at the road's centre is another road's, on
            # another level: Hlavní nádraží's ramp up onto the Magistrála, line 9 (1068, -305), took the road in the
            # tram's cutting 3 m under it, joined by a parking strip, and its lanes ran there, 5 m off it, rolling 150 %)
            zr = next(levels)
            if zr is not None and np.isfinite(zr[32]):
                row = [c if not (abs(z - zr[32]) > FIT_LEVEL) else 0 for c, z in zip(row, zr)]
            k, d = 32, 0
            while d <= 16 and not row[k]:
                k = 32 + d if row[32 + d] else 32 - d if row[32 - d] else 32
                d += 1
            if not row[k]:
                continue
            a = b = k
            while a > 0 and (row[a - 1] or (a > 1 and row[a - 2])):
                a -= 1
            while b < 64 and (row[b + 1] or (b < 63 and row[b + 2])):
                b += 1
            while a < b and row[a] != 1:
                a += 1
            while b > a and row[b] != 1:
                b -= 1
            if row[a] != 1:
                continue
            m0 = m1 = -1
            j = a
            while j <= b:
                if row[j] != 4:
                    j += 1
                    continue
                e = j
                while e < b and row[e + 1] == 4:
                    e += 1
                if m0 < 0 or abs((j + e) / 2 - 32) < abs((m0 + m1) / 2 - 32):
                    m0, m1 = j, e
                j = e + 1
            width = (b - a) * 0.5 + 0.5 - ((m1 - m0 + 1) * 0.5 if m0 >= 0 else 0)
            if width > max(road["w"] * 2.2, road["w"] + 9) or a == 0 or b == 64:
                continue
            lo[i] = a * 0.5 - 16.25
            hi[i] = b * 0.5 - 15.75
            if m0 >= 0:
                med[i] = [m0 * 0.5 - 16.25, m1 * 0.5 - 15.75]
            for o in self._parallel_ways(road, float(x[i]), float(y[i]), float(hx[i]), float(hy[i])):
                if 1 < o < hi[i]:
                    hi[i] = max(o / 2, lo[i] + 2.5)
                if lo[i] < o < -1:
                    lo[i] = min(o / 2, hi[i] - 2.5)
            anyfit = True
        if not anyfit:
            return

        def fill(arr, dflt):
            out = []
            for i, v in enumerate(arr):
                if v is not None:
                    out.append(v)
                    continue
                best, bd = dflt, 4
                for d in range(1, 4):
                    if i - d >= 0 and arr[i - d] is not None and d < bd:
                        best, bd = dflt + (arr[i - d] - dflt) * (1 - d / 4), d
                    if i + d < len(arr) and arr[i + d] is not None and d < bd:
                        best, bd = dflt + (arr[i + d] - dflt) * (1 - d / 4), d
                out.append(best)
            return out

        def smooth(arr):
            out = []
            for i in range(len(arr)):
                s = m = 0
                for d in range(-5, 6):
                    if 0 <= i + d < len(arr):
                        w = 6 - abs(d)
                        s += arr[i + d] * w
                        m += w
                out.append(s / m)
            return out

        def limit(arr):
            for i in range(1, len(arr)):
                arr[i] = max(arr[i - 1] - 0.4, min(arr[i - 1] + 0.4, arr[i]))
            for i in range(len(arr) - 2, -1, -1):
                arr[i] = max(arr[i + 1] - 0.4, min(arr[i + 1] + 0.4, arr[i]))
            return arr

        road["fitLo"] = limit(smooth(fill(lo, -road["w"] / 2)))
        road["fitHi"] = limit(smooth(fill(hi, road["w"] / 2)))
        if any(med):
            mid = [(v + road["fitHi"][i]) / 2 for i, v in enumerate(road["fitLo"])]
            road["fitMed"] = [limit([m[0] if m else mid[i] for i, m in enumerate(med)]),
                              limit([m[1] if m else mid[i] for i, m in enumerate(med)])]

    def _parallel_ways(self, road, px, py, phx, phy):
        out, seen = [], set()
        cx, cy = math.floor(px / 20), math.floor(py / 20)
        b, t = bool(road["b"]), bool(road["t"])
        for i in range(cx - 1, cx + 2):
            for j in range(cy - 1, cy + 2):
                for sg in self.way_idx.get(i * 100003 + j, ()):
                    if sg[4] == road["piece"] or sg[5] != b or sg[6] != t or sg in seen:
                        continue
                    seen.add(sg)
                    dx, dy = sg[2] - sg[0], sg[3] - sg[1]
                    ln = hyp(dx, dy) or 1
                    if abs((dx * phx + dy * phy) / ln) < 0.82:
                        continue
                    nx, ny = phy, -phx
                    den = dx * ny - dy * nx
                    if abs(den) < 1e-9:
                        continue
                    u = ((px - sg[0]) * ny - (py - sg[1]) * nx) / den
                    if u < 0 or u > 1:
                        continue
                    qx, qy = sg[0] + dx * u, sg[1] + dy * u
                    off = (qx - px) * nx + (qy - py) * ny
                    if abs(off) < 12:
                        out.append(off)
        return out

    def track_lats(self, road):
        """_trackLats: every 4 m, the lateral offsets (+ right) of the tracks running along the road."""
        path = road["path"]
        L = path.length
        n = math.floor(L / 4) + 1
        X, Y, HX, HY = path.at(np.minimum(L, np.arange(n) * 4.0))
        out, anyt = [], False
        for x, y, hx, hy in zip(X.tolist(), Y.tolist(), HX.tolist(), HY.tolist()):
            lats = []
            for rt in (self.route, self.back):
                if not rt:
                    continue
                q = rt.nearest(x, y)
                if not q or q[0] > road["w"] / 2 + 6:
                    continue
                h = rt.at(q[1])
                if abs(h[2] * hx + h[3] * hy) < 0.85:
                    continue
                lats.append((h[0] - x) * hy - (h[1] - y) * hx)
            out.append(lats)
            anyt = anyt or bool(lats)
        road["trk"] = out if anyt else None

    # ------------------------------------------------------------ lanes
    @staticmethod
    def kerbs(r, s):
        """kerbs(): the two kerb lines at s (m from the centre line, + right): fitted, else the OSM width."""
        if r["fitLo"] is None:
            return -r["w"] / 2, r["w"] / 2
        lo, hi = r["fitLo"], r["fitHi"]
        f = max(0, min(len(lo) - 1, s / 4))
        i = math.floor(f)
        j, u = min(len(lo) - 1, i + 1), f - i
        return lo[i] * (1 - u) + lo[j] * u, hi[i] * (1 - u) + hi[j] * u

    @staticmethod
    def tracks_at(r, s):
        if r["trk"] is None:
            return []
        return r["trk"][max(0, min(len(r["trk"]) - 1, js_round(s / 4)))] or []

    @staticmethod
    def lanes_of(r, d):
        """lanesOf(): lanes in a direction as OSM tags them, else one (half of `lanes` from 4 on a two-way road)."""
        if r["o"]:
            return r["ln"] or 1
        own = r["lf"] if d > 0 else r["lb"]
        if own:
            return own
        return math.floor(r["ln"] / 2) if (r["ln"] or 0) >= 4 else 1

    def lane_offset(self, r, s, d, k=0):
        """laneOffset(): a car's lateral position (+ right of its direction) on lane k of its direction at s."""
        lo, hi = self.kerbs(r, s)
        tk = [t for t in self.tracks_at(r, s) if lo - 0.5 < t < hi + 0.5]
        if d < 0:
            lo, hi = -hi, -lo
            tk = [-t for t in tk]
        n = self.lanes_of(r, d)
        if r["o"]:
            div = lo
        elif r["fitMed"] is not None:
            mL, mR = r["fitMed"]
            f = max(0, min(len(mL) - 1, s / 4))
            i = math.floor(f)
            j, u = min(len(mL) - 1, i + 1), f - i
            div = max(lo, min(hi, -(mL[i] * (1 - u) + mL[j] * u) if d < 0 else mR[i] * (1 - u) + mR[j] * u))
        elif len(tk) >= 2:
            div = (min(tk) + max(tk)) / 2
        else:
            div = (lo + hi) / 2
        band = max(0.1, hi - div)
        step = max(2.6, min(3.25, (band - 1.7) / (n - 0.5))) if n > 1 else 0
        own = [t for t in tk if t > div]
        if band < 3.2 and own:
            return min(own)
        right = hi - min(1.7, band / 2)
        return max(right - k * step, div + min(1.1, band / 2))

    def build_lanes(self, k, r):
        """_buildLanes(): a lane per direction (and per OSM lane) at laneOffset every ~2 m, trimmed 5 m back from both
        junctions, smoothed."""
        L = r["path"].length
        trim = min(5, L * 0.2)
        for d in ([r["o"]] if r["o"] else [1, -1]):
            for sel in range(self.lanes_of(r, d)):
                n = max(2, math.ceil((L - 2 * trim) / 2))
                u = trim + ((L - 2 * trim) * np.arange(n + 1)) / n
                sr = u if d > 0 else L - u
                X, Y, HX, HY = r["path"].at(sr)
                pts = []
                for x, y, hx, hy, s_ in zip(X.tolist(), Y.tolist(), HX.tolist(), HY.tolist(), sr.tolist()):
                    hx, hy = hx * d, hy * d
                    off = self.lane_offset(r, s_, d, sel)
                    pts.append([x + hy * off, y - hx * off])
                path = Path(smooth_polyline(pts, 1, 6) if len(pts) > 3 else pts)
                self.lanes.append({"road": k, "dir": d, "sel": sel, "trim": trim, "path": path,
                                   "from": r["ends"][0 if d > 0 else 1], "to": r["ends"][1 if d > 0 else 0]})

    # ------------------------------------------------------------ footways
    def build_walks(self, foot):
        """The constructor's walks, in its order (by the ways' pieces): each OSM footway over 1 m and away from the
        tracks (the short ones join a crossing to the sidewalks; link_walks drops what stays an island under ISLAND m),
        cut where it lies on the surveyed carriageway for more than 6 m; and beside each road from 6 m wide (not
        the tram street, not on a bridge or in a tunnel) a sidewalk each side, 1 m into the first sidewalk, paving or
        cycle way within 8 m out from the kerb where the survey is about, else 1.5 m beyond the kerb. OSM's crossings
        (a footway with its kind `x`, mark_crossings) whole, wherever they lie: on the carriageway, across the tracks."""
        S, out = self.survey, []
        # footways: the survey's class every 2 m (a footway on a bridge, a crossing: whole)
        reads = [(pi, path, r, path.at(np.arange(math.floor(path.length / 2) + 1) * 2.0))
                 for pi, path, r in foot if S is not None and not r.get("b") and not r.get("x") and not r.get("t")
                 and not r.get("lift")]
        cls = (S.class_at(np.concatenate([q[3][0] for q in reads]), np.concatenate([q[3][1] for q in reads]))
               if reads else [])
        on_all, k0, runs_of, across = np.isin(cls, ["road", "parking", "tram"]), 0, {}, []
        for pi, path, r, (X, Y, HX, HY) in reads:
            on = on_all[k0:k0 + len(X)].tolist()
            k0 += len(X)
            keep, cur, i, shifted = [], [], 0, False
            while i < len(on):
                j = i
                while j < len(on) and on[j]:
                    j += 1
                if j - i > 3:
                    moved = self._onto_sidewalk(X[i:j], Y[i:j], HX[i:j], HY[i:j])
                    if moved is not None:  # (drawn beside the sidewalk it is: onto it, #683)
                        cur += moved
                        shifted = True
                        i = j
                        continue
                    if cur and j < len(on) and (j - i + 1) * 2.0 <= CUT_CROSS:
                        # (between two parts of the footway: where it runs across a road, a crossing, #683)
                        across.append((pi, r, [cur[-1]] + [[float(X[k]), float(Y[k])] for k in range(i, j + 1)]))
                    elif (j - i) * 2.0 <= CUT_CROSS and (j == len(on) or i == 0):
                        # (across the road onto a platform at its end: a crossing to it, Želivského O, line 9)
                        e = path.p[-1] if j == len(on) else path.p[0]
                        if self.near_platform(float(e[0]), float(e[1]), PLATFORM_NEAR):
                            run = [[float(X[k]), float(Y[k])] for k in range(i, j)]
                            pts = (([cur[-1]] if cur else []) + run + [[float(e[0]), float(e[1])]] if j == len(on)
                                   else [[float(e[0]), float(e[1])]] + run + ([[float(X[j]), float(Y[j])]] if j < len(on) else []))
                            if len(pts) > 1:
                                across.append((pi, r, pts))
                    if len(cur) > 1:
                        keep.append(cur)
                    cur, i = [], j
                    continue
                for k in range(i, min(max(j, i + 1), len(on))):
                    cur.append([float(X[k]), float(Y[k])])
                i = max(j, i + 1)
            # (its own end, past the last 2 m sample: before, up to 2 m short of the walk it meets, #683)
            ex, ey = float(path.p[-1][0]), float(path.p[-1][1])
            if cur and not on[-1] and hyp(ex - cur[-1][0], ey - cur[-1][1]) > 1e-6:
                cur.append([ex, ey])
            if len(cur) > 1:
                keep.append(cur)
            # (a run moved onto the sidewalk in 0.5 m steps: smoothed)
            runs_of[pi] = [Path(smooth_polyline(pts, 1, 4) if shifted and len(pts) > 2 else pts) for pts in keep]
        for pi, r, pts in across:
            P = Path(pts)
            if P.length > 1 and all(self.walk_track_dist(x, y) >= TRK for x, y in pts):
                out.append((pi, 0, {"path": P, "deck": False, "way": r["src"], "link": False, "x": {"k": "none", "src": "cut"}}))
        decks = {}  # (the line's footways on a bridge, every 1 m by 2 m cell: a ramp's end meeting one takes its height)
        for pi, path, r in foot:
            if r.get("b") and r["src"] is not None:
                X, Y, _, _ = path.at(np.append(np.arange(math.floor(path.length) + 1, dtype=float), path.length))
                for x, y in zip(X.tolist(), Y.tolist()):
                    decks.setdefault((math.floor(x / 2), math.floor(y / 2)), []).append((x, y, r["src"]))
        for pi, path, r in foot:
            if r.get("x"):
                out.append((pi, 0, {"path": path, "deck": bool(r.get("b")), "way": r["src"], "link": False,
                                    "x": {"k": r["x"], "src": "osm"}}))
                continue
            if r.get("t"):  # (an underpass, whole: under the tracks and the roads; walked unseen, src/traffic.js)
                out.append((pi, 0, {"path": path, "deck": False, "way": r["src"], "link": False, "under": True}))
                continue
            if r.get("b") or r.get("lift"):  # (on a bridge: over the tracks and the roads, whole)
                out.append((pi, 0, {"path": path, "deck": bool(r.get("b")), "way": r["src"], "link": False,
                                    **({"ramp": self._ramp(path, decks)} if r.get("lift") else {})}))
                continue
            for wp in (q for run in runs_of.get(pi, [path]) for q in self.off_tracks(run)):
                out.append((pi, 0, {"path": wp, "deck": False, "way": r["src"], "link": False}))
        # sidewalks: every 3 m, whether the survey is about, and its classes 0.5-8 m out from each kerb. The tram street's
        # only where no OSM footway runs within COVER m (#683: before, none, as OSM's footways were taken to cover them;
        # where OSM maps no sidewalk along it, nothing joined the blocks on either side: line 17 fell into nine pieces)
        osm = {}
        for _, _, w in out:
            if not w.get("x"):
                X, Y, _, _ = w["path"].at(np.arange(math.floor(w["path"].length / 2) + 1) * 2.0)
                for x, y in zip(X.tolist(), Y.tolist()):
                    osm.setdefault((math.floor(x / COVER), math.floor(y / COVER)), []).append((x, y))

        def covered(x, y):
            i, j = math.floor(x / COVER), math.floor(y / COVER)
            return any(hyp(px - x, py - y) < COVER for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1)
                       for px, py in osm.get((a, b), ()))

        side_roads = [r for r in self.roads if r["w"] >= 6 and not r["b"] and not r["t"]] + self.closed
        D = np.arange(1, 17) * 0.5
        for road in side_roads:
            L = road["path"].length
            s = np.arange(math.floor(L / 3) + 1) * 3.0
            X, Y, HX, HY = road["path"].at(np.minimum(s, L))
            cov = S.covered(X, Y) if S is not None else np.zeros(len(X), bool)
            kb = [self.kerbs(road, v) for v in s.tolist()]
            for order, side in enumerate((1, -1)):
                kerb = np.array([k[1] if side > 0 else k[0] for k in kb])
                off = kerb + side * 1.5
                c = np.flatnonzero(cov)
                if len(c):
                    o = kerb[c, None] + side * D
                    names = S.class_at((X[c, None] + HY[c, None] * o).ravel(), (Y[c, None] - HX[c, None] * o).ravel())
                    walk = np.isin(names, ["sidewalk", "paved", "cycle"]).reshape(len(c), len(D))
                    first = walk.argmax(1)
                    off[c] = np.where(walk.any(1), o[np.arange(len(c)), first] + side * 1.0, np.nan)
                runs, cur = [], []
                for x, y, hx, hy, v in zip(X.tolist(), Y.tolist(), HX.tolist(), HY.tolist(), off.tolist()):
                    if road["along"] and not math.isnan(v) and covered(x + hy * v, y - hx * v):
                        v = math.nan
                    if math.isnan(v):
                        if len(cur) > 2:
                            runs.append(cur)
                        cur = []
                        continue
                    cur.append([x + hy * v, y - hx * v])
                if len(cur) > 2:
                    runs.append(cur)
                for pts in runs:
                    for wp in self.off_tracks(Path(smooth_polyline(pts, 1, 4))):
                        if wp.length > 15:
                            out.append((road["piece"], 1 + order, {"path": wp, "deck": False, "way": road["src"], "link": False}))
        for G in self.over_tracks:  # (off_tracks: the short parts over the tracks between two parts kept)
            out.append((10 ** 9, 0, {"path": G, "deck": False, "way": None, "link": False, "x": {"k": "none", "src": "cut"}}))
        out += [(10 ** 9 + 1, 0, w) for w in self.platform_walks()]
        out.sort(key=lambda e: (e[0], e[1]))  # (stable: each piece's own runs in order)
        return [w for _, _, w in out]

    @staticmethod
    def _ramp(path, decks):
        """A walk on a bridge that is not a deck of the line's (a footbridge's steps): at each end the deck way it meets
        (data.roads' index, within 1.5 m) or None for the ground: [[x, y, way], [x, y, way]] (its height between them,
        evenly along the line from one end to the other, src/traffic.js)."""
        out = []
        for x, y in (path.p[0].tolist(), path.p[-1].tolist()):
            best = min(((hyp(qx - x, qy - y), k) for a in (-1, 0, 1) for b in (-1, 0, 1)
                        for qx, qy, k in decks.get((math.floor(x / 2) + a, math.floor(y / 2) + b), ())), default=None)
            out.append([x, y, best[1] if best and best[0] < 1.5 else None])
        return out

    def _onto_sidewalk(self, X, Y, HX, HY):
        """A footway's run on the surveyed carriageway (its points every 2 m, X, Y, and headings) moved onto the
        survey's sidewalk beside it: each point to the nearest walking class (sidewalk, paved, cycle) within SHIFT m
        across it, the run kept where SHIFT_SHARE of its points have one (the others moved as their neighbours); None
        where it has none: a footway across a road, cut there. (#683: OSM's footway along Trojská, line 17, lay on the
        survey's road for 140 m, 1-3 m off the sidewalk beside it, and was cut there; nothing else ran on.)"""
        S = self.survey
        D = np.concatenate([[d, -d] for d in np.arange(0.5, SHIFT + 0.01, 0.5)])
        o = np.broadcast_to(D, (len(X), len(D)))
        names = S.class_at((X[:, None] + HY[:, None] * o).ravel(), (Y[:, None] - HX[:, None] * o).ravel())
        ok = np.isin(names, ["sidewalk", "paved", "cycle"]).reshape(len(X), len(D))
        has = ok.any(1)
        if has.mean() < SHIFT_SHARE:
            return None
        off = np.where(has, D[ok.argmax(1)], np.nan)
        idx = np.flatnonzero(has)
        off = np.interp(np.arange(len(X)), idx, off[idx])  # (a point without one: as its neighbours)
        return [[float(x + hy * v), float(y - hx * v)] for x, y, hx, hy, v in zip(X, Y, HX, HY, off)]

    def corner_crossings(self):
        """At a junction (three ways or more for cars meeting), across each arm without an OSM crossing near it (one
        crossing its centre line within CORNER_FREE m of the junction), a crossing of kind 'none' (#683): CORNER_BACK m
        past the widest other arm's kerb, straight across from the first walk beyond one kerb to the first beyond the
        other (each within CORNER_OUT m out), never across the tracks, nor the tram street. (Before, a block's
        sidewalks met at its corners within 3 m and closed a ring round it, and nothing led across the street.) Returns
        how many."""
        probe = self._prober()
        if probe is None:
            return 0
        segs = {}
        for w in self.walks:
            if w.get("x"):
                P = w["path"].p
                for i in range(1, len(P)):
                    for c in {(math.floor(P[i - 1][0] / 10), math.floor(P[i - 1][1] / 10)),
                              (math.floor(P[i][0] / 10), math.floor(P[i][1] / 10))}:
                        segs.setdefault(c, []).append((*P[i - 1], *P[i]))
        arms = {}
        for k, r in enumerate(self.roads):
            for e in (0, 1):
                arms.setdefault(r["ends"][e], []).append((k, e))
        added = 0
        for at in arms.values():
            if len(at) < 3:
                continue
            for k, e in at:
                r = self.roads[k]
                L = r["path"].length
                if r["along"] or r["b"] or r["t"] or L < 8 or self._crossed_near(segs, r["path"], e):
                    continue
                widest = max(max(abs(v) for v in self.kerbs(self.roads[j], f * self.roads[j]["path"].length))
                             for j, f in at if j != k)
                d = min(widest + CORNER_BACK, L / 2)
                s = L - d if e else d
                x, y, hx, hy = r["path"].at1(s)
                ends = probe(x, y, hx, hy, *self.kerbs(r, s), CORNER_OUT)
                if ends is None or not self._off_tracks_line(*ends):
                    continue
                self.walks.append({"path": Path(list(ends)), "deck": False, "way": r["src"], "link": False,
                                   "x": {"k": "none", "src": "corner"}})
                added += 1
        return added

    def _prober(self):
        """A probe across a way: probe(x, y, hx, hy, lo, hi, reach) gives the first walk's point beyond each side of the
        way through (x, y) heading (hx, hy): out along the normal from lo (left, negative) and from hi (right), each within
        `reach` m on, a walk passing within 0.5 m (its nearest point); ((ax, ay), (bx, by)) or None where a side has none.
        The walks probed: the footways and sidewalks, not the crossings nor the underpasses. None without walks."""
        from scipy.spatial import cKDTree
        pts, own = [], []
        for wi, w in enumerate(self.walks):
            if w.get("x") or w.get("under"):
                continue
            X, Y, _, _ = w["path"].at(np.arange(math.floor(w["path"].length) + 1, dtype=float))
            pts += list(zip(X.tolist(), Y.tolist()))
            own += [(wi, float(s)) for s in range(len(X))]
        if not pts:
            return None
        tree = cKDTree(np.array(pts))

        def probe(x, y, hx, hy, lo, hi, reach):
            ends = []
            for kerb, side in ((lo, -1), (hi, 1)):
                hit = None
                for t in np.arange(0, reach + 0.01, 0.5):
                    v = kerb + side * t
                    px, py = x + hy * v, y - hx * v
                    near = [project(self.walks[own[i][0]]["path"], px, py, own[i][1])
                            for i in tree.query_ball_point((px, py), 1.5)]
                    best = min(near, key=lambda q: q[1], default=None)
                    if best and best[1] < 0.5:
                        hit = tuple(best[2:])
                        break
                if hit is None:
                    return None
                ends.append(hit)
            return tuple(ends)
        return probe

    def _off_tracks_line(self, a, b):
        """Whether the straight way a-b keeps TRACK_CLEAR m from the tracks."""
        n = max(1, math.ceil(hyp(b[0] - a[0], b[1] - a[1])))
        return all(self.walk_track_dist(a[0] + (b[0] - a[0]) * u / n, a[1] + (b[1] - a[1]) * u / n) >= TRACK_CLEAR
                   for u in range(n + 1))

    def _crossing_near(self, x, y, R):
        """Whether a crossing walk passes within R m (at most 10) of (x, y): the crossings' segments by 10 m cell, kept
        as crossings are added (_add_crossing)."""
        if getattr(self, "_xgrid", None) is None:
            self._xgrid = {}
            for w in self.walks:
                if w.get("x"):
                    self._index_crossing(w)
        i, j = math.floor(x / 10), math.floor(y / 10)
        return any(seg_dist(x, y, *sg) < R for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1)
                   for sg in self._xgrid.get((a, b), ()))

    def _index_crossing(self, w):
        P = w["path"].p.tolist()
        for (ax, ay), (bx, by) in zip(P, P[1:]):
            for cx in range(math.floor(min(ax, bx) / 10), math.floor(max(ax, bx) / 10) + 1):
                for cy in range(math.floor(min(ay, by) / 10), math.floor(max(ay, by) / 10) + 1):
                    self._xgrid.setdefault((cx, cy), []).append((ax, ay, bx, by))

    def _add_crossing(self, w):
        self.walks.append(w)
        if getattr(self, "_xgrid", None) is not None:
            self._index_crossing(w)

    def node_crossings(self, nodes):
        """OSM's crossing nodes with no crossing way near them (osm_crossing_nodes; none within NODE_FREE m of a crossing
        walk): a crossing across the road the node lies on (within NODE_ON m of its centre line), from the first walk
        beyond one kerb to the first beyond the other (each within CORNER_OUT m out), or across the track a tram
        crossing's node lies on (from TRACK_CLEAR each side, NODE_REACH m out), with the node's kind (#683: many crossings
        are mapped as a node on the road, the sidewalks as the road's tags). Over the tracks too: they are OSM's
        crossings. Returns how many."""
        probe = self._prober()
        if probe is None or not nodes:
            return 0
        idx = {}
        for k, r in enumerate(self.roads):
            P = r["path"]
            for i in range(1, len(P.p)):
                (ax, ay), (bx, by) = P.p[i - 1], P.p[i]
                for cx in range(math.floor(min(ax, bx) / 10), math.floor(max(ax, bx) / 10) + 1):
                    for cy in range(math.floor(min(ay, by) / 10), math.floor(max(ay, by) / 10) + 1):
                        idx.setdefault((cx, cy), []).append((k, float(P.s[i - 1])))
        added = 0
        for x, y, kind, on_track in nodes:
            if self._crossing_near(x, y, NODE_FREE):
                continue
            at = None
            if on_track:
                for rt in (self.route, self.back):
                    q = rt.nearest(x, y) if rt else None
                    if q and q[0] < NODE_ON and (at is None or q[0] < at[0]):
                        hx, hy = rt.heading(q[1], 3)
                        at = (q[0], x, y, hx, hy, -TRACK_CLEAR, TRACK_CLEAR, NODE_REACH, None)
            else:
                cx, cy = math.floor(x / 10), math.floor(y / 10)
                for k, s0 in (c for i in (-1, 0, 1) for j in (-1, 0, 1) for c in idx.get((cx + i, cy + j), ())):
                    r = self.roads[k]
                    s, d, px, py = project(r["path"], x, y, s0)
                    if d < NODE_ON and (at is None or d < at[0]):
                        _, _, hx, hy = r["path"].at1(s)
                        at = (d, px, py, hx, hy, *self.kerbs(r, s), CORNER_OUT, r["src"])
            if at is None:
                continue
            _, px, py, hx, hy, lo, hi, reach, way = at
            ends = probe(px, py, hx, hy, lo, hi, reach)
            if ends is None:
                continue
            self._add_crossing({"path": Path(list(ends)), "deck": False, "way": way, "link": False,
                                "x": {"k": kind, "src": "node"}})
            added += 1
        return added

    def end_crossings(self):
        """Where a walk ends heading into a road for cars (its end within END_KERB m beyond the kerb, its last metres
        towards the road) and a walk lies across the road from it: a crossing of kind 'none' straight across, from the
        first walk beyond each kerb (within CORNER_OUT m), never across the tram street nor within NODE_FREE m of another
        crossing (#683: a sidewalk ending at a side street where the road bends, no junction of three, line 9 at 50.0665
        N 14.3202 E). Returns how many."""
        probe = self._prober()
        if probe is None:
            return 0
        idx = {}
        for k, r in enumerate(self.roads):
            if r["along"] or r["b"] or r["t"]:
                continue
            P = r["path"]
            for i in range(1, len(P.p)):
                (ax, ay), (bx, by) = P.p[i - 1], P.p[i]
                for cx in range(math.floor(min(ax, bx) / 10), math.floor(max(ax, bx) / 10) + 1):
                    for cy in range(math.floor(min(ay, by) / 10), math.floor(max(ay, by) / 10) + 1):
                        idx.setdefault((cx, cy), []).append((k, float(P.s[i - 1])))
        added = 0
        for w in list(self.walks):
            if w["link"] or w.get("x") or w.get("under") or w["deck"] or w["path"].length < 3:
                continue
            L = w["path"].length
            for e in (0, 1):
                ex, ey, hx, hy = w["path"].at1(L if e else 0.0)
                ox, oy = (hx, hy) if e else (-hx, -hy)  # (out of the walk at its end)
                best = None
                cx, cy = math.floor(ex / 10), math.floor(ey / 10)
                for k, s0 in (c for i in (-1, 0, 1) for j in (-1, 0, 1) for c in idx.get((cx + i, cy + j), ())):
                    r = self.roads[k]
                    s, d, px, py = project(r["path"], ex, ey, s0)
                    lo, hi = self.kerbs(r, s)
                    if d <= max(-lo, hi) + END_KERB and (best is None or d < best[0]):
                        best = (d, r, s, px, py)
                if best is None:
                    continue
                d, r, s, px, py = best
                if d > 1e-6 and ((px - ex) * ox + (py - ey) * oy) / d < 0.5:
                    continue  # (its end does not head into the road)
                if self._crossing_near(px, py, NODE_FREE):
                    continue
                _, _, rx, ry = r["path"].at1(s)
                # (from the centre line out: its end may lie past the kerb line, on the carriageway, line 9 at Řepy)
                lo, hi = self.kerbs(r, s)
                ends = probe(px, py, rx, ry, -0.5, 0.5, max(-lo, hi) + CORNER_OUT)
                if (ends is None or min(hyp(q[0] - ex, q[1] - ey) for q in ends) > 3 or hyp(ends[1][0] - ends[0][0], ends[1][1] - ends[0][1]) < 2
                        or not self._off_tracks_line(*ends)):
                    continue
                self._add_crossing({"path": Path(list(ends)), "deck": False, "way": r["src"], "link": False,
                                    "x": {"k": "none", "src": "end"}})
                added += 1
        return added

    def survey_crossings(self):
        """Where the survey draws a sidewalk or paved area across a track (its class under the track's centre line for
        SURVEY_RUN m: #146's crossings over the track, some with no OSM way) and no crossing walk lies within NODE_FREE
        m: a crossing of kind 'none' across the track there, from the first walk beyond TRACK_CLEAR each side (NODE_REACH
        m out). Returns how many."""
        S = self.survey
        if S is None or not hasattr(S, "class_at"):
            return 0
        probe = self._prober()
        if probe is None:
            return 0
        added = 0
        for rt in (self.route, self.back):
            if rt is None:
                continue
            s = np.arange(0, rt.length, 1.0)
            if not len(s):
                continue
            P = np.array([rt.at(v)[:2] for v in s.tolist()])
            on = np.isin(S.class_at(P[:, 0], P[:, 1]), ["sidewalk", "paved", "island"]).tolist()
            i = 0
            while i < len(on):
                if not on[i]:
                    i += 1
                    continue
                j = i
                while j < len(on) and on[j]:
                    j += 1
                if SURVEY_RUN[0] <= j - i <= SURVEY_RUN[1]:
                    m = float(s[(i + j - 1) // 2])
                    x, y, _, _ = rt.at(m)
                    hx, hy = rt.heading(m, 3)
                    if not self._crossing_near(x, y, NODE_FREE):
                        ends = probe(x, y, hx, hy, -TRACK_CLEAR, TRACK_CLEAR, NODE_REACH)
                        if ends is not None:
                            self._add_crossing({"path": Path(list(ends)), "deck": False, "way": None, "link": False,
                                                "x": {"k": "none", "src": "survey"}})
                            added += 1
                i = j
        return added

    @staticmethod
    def _crossed_near(segs, path, e):
        """Whether an OSM crossing (`segs`, by 10 m cell) crosses `path`'s centre line within CORNER_FREE m of its end e."""
        L = path.length
        P = sub_path(path, max(0.0, L - CORNER_FREE), L).p if e else sub_path(path, 0.0, min(L, CORNER_FREE)).p
        for i in range(1, len(P)):
            (ax, ay), (bx, by) = P[i - 1], P[i]
            for cx in range(math.floor(min(ax, bx) / 10) - 1, math.floor(max(ax, bx) / 10) + 2):
                for cy in range(math.floor(min(ay, by) / 10) - 1, math.floor(max(ay, by) / 10) + 2):
                    for sx, sy, tx, ty in segs.get((cx, cy), ()):
                        if crosses(ax, ay, bx, by, sx, sy, tx, ty):
                            return True
        return False

    def link_walks(self):
        """The footway graph (#683): walks meet only at their ends, the nodes. Each walk's end reaches the walks passing
        near it: up to the four nearest within 3 m (else the nearest within 15 m), each at its nearest point, which is
        that walk's end where within NODE m of it, else a cut of that walk there. One within NODE m is the end's own node;
        one further is linked by a link walk where the straight way there keeps clear of the tracks (2.8 m), each pair of
        places once. The walks are then cut at their places, and each end lists every other end at its node: a walker
        passing along a walk takes a way joining it as one arriving at its end does."""
        C, grid = 5, {}
        base = list(self.walks)
        for wi, w in enumerate(base):
            X, Y, _, _ = w["path"].at(np.arange(math.floor(w["path"].length) + 1, dtype=float))
            for s, (x, y) in enumerate(zip(X.tolist(), Y.tolist())):
                grid.setdefault(math.floor(x / C) * 100003 + math.floor(y / C), []).append((wi, s, x, y))

        def around(me, x, y, R):
            best, n, ci, cj = {}, math.ceil(R / C), math.floor(x / C), math.floor(y / C)
            for i in range(ci - n, ci + n + 1):
                for j in range(cj - n, cj + n + 1):
                    for w, s, px, py in grid.get(i * 100003 + j, ()):
                        if w == me:
                            continue
                        d = hyp(px - x, py - y)
                        if d <= R and (w not in best or d < best[w][2]):
                            best[w] = (w, s, d, px, py)
            return sorted(best.values(), key=lambda c: c[2])

        def clear(x0, y0, x1, y1):
            # (2.8 m from the tracks; a link from a place nearer them, a crossing's end at an island, no nearer than it)
            lim = min(2.8, self.walk_track_dist(x0, y0) - 0.2, self.walk_track_dist(x1, y1) - 0.2)
            L = hyp(x1 - x0, y1 - y0)
            t = 0
            while t <= L:
                u = t / (L or 1)
                if self.walk_track_dist(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u) < max(lim, TRK):
                    return False
                t += 1
            return True

        cuts = [[] for _ in base]  # each walk's places cut
        joins, links, seen = [], [], set()  # (a place, a place): one node; link walks (a place, a place, points)
        touched = set()  # (walk, end): the ends that join or link to something

        def reach(wi, e, cands):
            w = base[wi]
            s0 = w["path"].length if e else 0.0
            px, py, _, _ = w["path"].at1(s0)
            for cw, cs, _, _, _ in cands:
                P = base[cw]["path"]
                cs, d, cx, cy = project(P, px, py, cs)
                if base[cw].get("under") and NODE <= cs <= P.length - NODE and d > SHARED:
                    # (an underpass meets the streets at its ends, and the stairs down to it at the nodes OSM shares
                    # with it: Lehovec's platforms, line 37; none passing over it joins it)
                    continue
                if cs < NODE or cs > P.length - NODE:
                    cs = 0.0 if cs < NODE else P.length
                    cx, cy, _, _ = P.at1(cs)
                    end = (cw, int(cs > 0))
                else:
                    end = None
                if d > NODE:
                    key = tuple(sorted(((wi, round(s0, 1)), (cw, round(cs, 1)))))
                    if key in seen or not clear(px, py, cx, cy):
                        continue
                    seen.add(key)
                    links.append(((wi, s0), (cw, cs), [[px, py], [cx, cy]]))
                else:
                    joins.append(((wi, s0), (cw, cs)))
                if end is None:
                    cuts[cw].append(cs)
                else:
                    touched.add(end)
                touched.add((wi, e))

        for wi, w in enumerate(base):
            for e in (0, 1):
                px, py, _, _ = w["path"].at1(w["path"].length if e else 0.0)
                reach(wi, e, around(wi, px, py, 3)[:4] or around(wi, px, py, 15)[:1])
        # (an end that touched nothing, its walks within 3 m its own neighbours' (a sidewalk's end by the corner it
        # turns): the nearest walk on within 15 m. Before, the ring of a block's sidewalks met within 3 m and never
        # reached across a side street: line 9 at 50.0665 N 14.3202 E, two dead ends 6.6 m apart, #683)
        for wi, w in enumerate(base):
            for e in (0, 1):
                if (wi, e) not in touched:
                    px, py, _, _ = w["path"].at1(w["path"].length if e else 0.0)
                    reach(wi, e, [c for c in around(wi, px, py, 15) if c[2] > 3][:1])
        # (a piece apart from the largest: each end of it reaches the nearest walk of another piece within 15 m, the
        # smallest pieces first. #683: a platform's walk and the footway beside it touched each other within 3 m, so
        # neither reached the crossing 12 m on, Balabenka C, line 37)
        part = list(range(len(base)))

        def root(i):
            while part[i] != i:
                part[i] = part[part[i]]
                i = part[i]
            return i

        for (a, _), (c, _), *_ in joins + links:
            part[root(a)] = root(c)
        size = {}
        for wi, w in enumerate(base):
            size[root(wi)] = size.get(root(wi), 0.0) + w["path"].length
        big = max(size, key=size.get) if size else None
        for wi in sorted(range(len(base)), key=lambda k: size[root(k)]):
            if root(wi) == root(big):
                continue
            w = base[wi]
            for e in (0, 1):
                px, py, _, _ = w["path"].at1(w["path"].length if e else 0.0)
                other = [c for c in around(wi, px, py, 15) if root(c[0]) != root(wi)][:1]
                n = len(links) + len(joins)
                reach(wi, e, other)
                if len(links) + len(joins) > n:
                    part[root(wi)] = root(other[0][0])
        self.walks = self._cut(base, cuts, joins, links)

    def _cut(self, base, cuts, joins, links):
        """The walks cut at their places (those within NODE m of another or of an end are one), the link walks after
        them; each end's `links` every other end at its node ([walk, s])."""
        bounds = []
        for wi, w in enumerate(base):
            L, keep = w["path"].length, []
            for c in sorted(cuts[wi]):
                if c - (keep[-1] if keep else 0.0) >= NODE and L - c >= NODE:
                    keep.append(c)
            bounds.append([0.0, *keep, L])
        pid, up = {}, []

        def point(wi, s):
            b = bounds[wi]
            k = min(range(len(b)), key=lambda i: abs(b[i] - s))
            if (wi, k) not in pid:
                pid[(wi, k)] = len(up)
                up.append(len(up))
            return pid[(wi, k)]

        def find(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i

        def union(a, b):
            up[find(a)] = find(b)

        out, ends = [], []
        for wi, w in enumerate(base):
            b = bounds[wi]
            for k in range(len(b) - 1):
                path = w["path"] if len(b) == 2 else sub_path(w["path"], b[k], b[k + 1])
                out.append({**w, "path": path})
                ends.append((point(wi, b[k]), point(wi, b[k + 1])))
        for a, c in joins:
            union(point(*a), point(*c))
        for a, c, pts in links:
            out.append({"path": Path(pts), "deck": False, "way": None, "link": True})
            p0, p1 = len(up), len(up) + 1
            up += [p0, p1]
            union(p0, point(*a))
            union(p1, point(*c))
            ends.append((p0, p1))
        # (a piece of the network under ISLAND m of footway: dropped, the walks after it renumbered)
        part = {}

        def whole(i):
            i = find(i)
            while part.get(i, i) != i:
                i = part[i]
            return i

        for p0, p1 in ends:
            a, c = whole(p0), whole(p1)
            if a != c:
                part[a] = c
        size = {}
        for j, (p0, _) in enumerate(ends):
            if not out[j]["link"]:
                size[whole(p0)] = size.get(whole(p0), 0.0) + out[j]["path"].length
        keep = [j for j, (p0, _) in enumerate(ends) if size.get(whole(p0), 0.0) >= ISLAND]
        # (a link walk between two places of one node, or a second between the same two nodes: dropped. #683: at a
        # corner on line 23 two links 1.5 m long joined the same ends twice, and walkers flicked across them)
        # Nor a link between two nodes a walk joins already (line 17: a 1.5 m link beside the walk it doubled, a ring
        # walkers circled until they left), nor a walk under STUB m from a node back to it (line 9: one of no length).
        pairs, kept = set(), []
        for j in keep:
            a, c = find(ends[j][0]), find(ends[j][1])
            if not out[j]["link"]:
                if a == c and out[j]["path"].length < STUB:
                    continue
                pairs.add((min(a, c), max(a, c)))
        for j in keep:
            if out[j]["link"]:
                a, c = find(ends[j][0]), find(ends[j][1])
                if a == c or (min(a, c), max(a, c)) in pairs:
                    continue
                pairs.add((min(a, c), max(a, c)))
            elif find(ends[j][0]) == find(ends[j][1]) and out[j]["path"].length < STUB:
                continue
            kept.append(j)
        # (a dead end under STUB m: a walker on it only turns back, twice within TURN_ROOM, and leaves; line 17 s 15000,
        # a 3 m stub of a footway joined in its middle, 10 walkers of five runs left there. Taken off until none is left.
        # Nor a link with a dead end, whatever its length: it joins nothing. Line 17 at (418, 621): a 3 m walk cut in two,
        # each half doubled by a link; with those gone, a 4.7 m link to the node stayed with its other end on nothing.)
        # (and a ring of three walks or links under RING m round loses its longest, a crossing's or a stair's kept: walkers
        # went round it on the spot, and cars stood over them. Line 17 at (-187, 579): a 3.4 m walk from a crossing's end
        # whose other end links to two nodes beside it, 1.7 and 2.4 m off, 4 of 5 seeds with a walker held in a car there for
        # up to 110 s once the tangles 400 m on were gone; line 23 at (808, -116): a 4.7 m walk, each end linked to one node.)
        def rings_cut(kept):
            fixed = lambda j: bool(out[j].get("x") or out[j].get("under"))  # noqa: E731
            by = {}
            for j in kept:
                u, v = find(ends[j][0]), find(ends[j][1])
                if u != v:
                    by.setdefault(u, []).append((v, j))
                    by.setdefault(v, []).append((u, j))
            cut, kept_for = set(), set()
            for j in sorted(kept, key=lambda j: -out[j]["path"].length):
                u, v = find(ends[j][0]), find(ends[j][1])
                if u == v or fixed(j) or j in kept_for or out[j]["path"].length >= RING:
                    continue
                vs = {}
                for w, k in by.get(v, []):
                    if k != j and k not in cut:
                        vs.setdefault(w, []).append(k)
                ring = None
                for w, k in by.get(u, []):
                    if ring or k == j or k in cut or w == v or w not in vs:
                        continue
                    for m in vs[w]:
                        L = [out[i]["path"].length for i in (j, k, m)]
                        if m != k and sum(L) < RING and L[0] >= max(L[1:]):
                            ring = (k, m)
                            break
                if ring:  # (the longest of a ring, a crossing's or a stair's not; its two others kept this pass, so nothing parts)
                    cut.add(j)
                    kept_for.update(ring)
            return cut

        while True:
            deg = {}
            for j in kept:
                for p in ends[j]:
                    deg[find(p)] = deg.get(find(p), 0) + 1
            drop = {j for j in kept if (out[j]["path"].length < STUB or out[j]["link"]) and not out[j].get("under")
                    and (deg[find(ends[j][0])] == 1) != (deg[find(ends[j][1])] == 1)}
            if not drop:
                drop = rings_cut(kept)
                if not drop:
                    break
            kept = [j for j in kept if j not in drop]
        keep = kept
        out, ends = [out[j] for j in keep], [ends[j] for j in keep]
        at = {}
        for j, (p0, p1) in enumerate(ends):
            at.setdefault(find(p0), []).append((j, 0))
            at.setdefault(find(p1), []).append((j, 1))
        # (the ends at a node moved to one point, their middle: ends joined within NODE m met up to 1 m apart, and a
        # walker hopped across, #683, the user at Balabenka; a crossing's end or a stair's on its node stays put)
        for members in at.values():
            if len(members) < 2:
                continue
            fixed = [out[j]["path"].p[-1 if e else 0] for j, e in members if out[j].get("x") or out[j].get("under")]
            pts = fixed or [out[j]["path"].p[-1 if e else 0] for j, e in members]
            mx, my = float(np.mean([q[0] for q in pts])), float(np.mean([q[1] for q in pts]))
            for j, e in members:
                P = out[j]["path"].p.copy()
                if hyp(P[-1 if e else 0][0] - mx, P[-1 if e else 0][1] - my) > 1e-6:
                    P[-1 if e else 0] = (mx, my)
                    out[j]["path"] = Path(P)
        for w in out:  # (no point twice in a row: a segment of no length gives a walker no heading)
            P = w["path"].p
            k = [0] + [i for i in range(1, len(P)) if hyp(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]) > 1e-3]
            if len(k) < len(P):
                w["path"] = Path(P[k] if len(k) > 1 else P[[0, -1]])
        for j, w in enumerate(out):
            w["links"] = [[(k, out[k]["path"].length if f else 0.0) for k, f in at[find(p)] if (k, f) != (j, e)]
                          for e, p in enumerate(ends[j])]
        return out

    def crossed(self):
        """What each crossing crosses (`x`): `trk` where it passes within TRK m of a track's centre line, `r` the roads
        (their indexes) whose centre line it crosses: where #1035 places its pedestrian heads."""
        idx = {}
        for k, r in enumerate(self.roads):
            P = r["path"].p
            for i in range(1, len(P)):
                (ax, ay), (bx, by) = P[i - 1], P[i]
                for cx in range(math.floor(min(ax, bx) / 10), math.floor(max(ax, bx) / 10) + 1):
                    for cy in range(math.floor(min(ay, by) / 10), math.floor(max(ay, by) / 10) + 1):
                        idx.setdefault((cx, cy), []).append((k, ax, ay, bx, by))
        for w in self.walks:
            if not w.get("x"):
                # (a walk by the tracks: kept on a platform or island, off_tracks; its walkers do not turn back there)
                if not (w["link"] or w.get("under") or w["deck"]) and self.route:
                    X, Y, _, _ = w["path"].at(np.arange(math.floor(w["path"].length) + 1, dtype=float))
                    if any(self.track_dist(x, y) < TRACK_CLEAR for x, y in zip(X.tolist(), Y.tolist())):
                        w["plat"] = True
                continue
            P = w["path"]
            X, Y, _, _ = P.at(np.arange(math.floor(P.length) + 1, dtype=float))
            w["x"] = {**w["x"], "trk": any(self.walk_track_dist(x, y) < TRK for x, y in zip(X.tolist(), Y.tolist())),
                      "r": sorted({k for i in range(1, len(P.p)) for k in self._roads_across(idx, P.p[i - 1], P.p[i])})}

    @staticmethod
    def _roads_across(idx, a, b):
        """The roads (indexes) whose centre line's segments in `idx` the segment a-b crosses."""
        out = set()
        for cx in range(math.floor(min(a[0], b[0]) / 10), math.floor(max(a[0], b[0]) / 10) + 1):
            for cy in range(math.floor(min(a[1], b[1]) / 10), math.floor(max(a[1], b[1]) / 10) + 1):
                for k, ax, ay, bx, by in idx.get((cx, cy), ()):
                    if k not in out and crosses(a[0], a[1], b[0], b[1], ax, ay, bx, by):
                        out.add(k)
        return out

    def deck_stretches(self, decks):
        """Each road OSM does not tag as a bridge or a tunnel takes `dk`, the stretches where the survey's deck carries it:
        every DECK_STEP m, a deck stands more than DECK_CLEAR over the road's own surface (the ground file's survey, as
        the page's ground.surface; else the terrain's), and where the road comes onto it and leaves it (the samples
        nearest within DECK_REACH) the deck meets that surface within DECK_JOIN, at one end at least: the road runs on,
        not under (a street under a bridge stays a storey down at both). A stretch the road neither comes onto nor
        leaves (the deck all along it) has no evidence and stays on the ground. Each stretch: [xa, ya, za, xb, yb, zb],
        the road's surface where it comes onto the deck and where it leaves it, else the deck's own at that end (the span
        the page reads the deck near, and stands on where the deck has none, src/traffic.js). Returns the number of
        roads carried."""
        n = 0
        for road in self.roads:
            road["dk"] = None
            if road["b"] or road["t"]:
                continue
            L = road["path"].length
            s = np.r_[np.arange(0, L, DECK_STEP), L]
            x, y = road["path"].at(s)[:2]
            zd = decks.at(x, y)
            if not np.isfinite(zd).any():
                continue
            _, zg = self.survey.survey(x, y)
            off = ~np.isfinite(zg)
            if off.any() and self.survey.grid:
                zg[off] = self.survey.grid.height(x[off], y[off]) + 0.12
            # (of overlapping decks the one nearest the road's own level: the highest gave a stretch's end on the upper
            # of two 0.5 m apart, and the page's cars, reading the deck nearest the span, jumped between them, 21 %)
            zd = decks.at(x, y, ref=zg)
            # (a stretch runs on while a deck is over the road, clear of its surface or at its level: where the street is
            # built up to the deck's edge beneath it, a run broke in two, and the cars past the first fell into the
            # cutting at the second, Hlavní nádraží's ramp on its place's street, 2026-12-06)
            with np.errstate(invalid="ignore"):
                clear = zd - zg > DECK_CLEAR
                on = clear | (np.abs(zd - zg) <= DECK_JOIN)
            out = []
            i = 0
            while i < len(s):
                if not on[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < len(s) and on[j + 1]:
                    j += 1
                c = np.flatnonzero(clear[i:j + 1])
                if not len(c) or s[i + c[-1]] - s[i + c[0]] < DECK_MIN:
                    i = j + 1
                    continue
                # (where the road comes onto the deck and leaves it: the nearest sample within DECK_REACH whose
                # surface meets the deck's end within DECK_JOIN; one of the two at least)
                a = next((k for k in range(i - 1, -1, -1) if s[i] - s[k] <= DECK_REACH and np.isfinite(zg[k])
                          and abs(zd[i] - zg[k]) <= DECK_JOIN), None)
                b = next((k for k in range(j + 1, len(s)) if s[k] - s[j] <= DECK_REACH and np.isfinite(zg[k])
                          and abs(zd[j] - zg[k]) <= DECK_JOIN), None)
                # (an end the road does not come onto the deck at is the road's own end, the deck running on past it:
                # mid-road, the deck's edge stands over the road)
                if (a is not None or i == 0) and (b is not None or j == len(s) - 1) and (a is not None or b is not None):
                    pa, za = (a, float(zg[a])) if a is not None else (i, float(zd[i]))
                    pb, zb = (b, float(zg[b])) if b is not None else (j, float(zd[j]))
                    out.append([float(x[pa]), float(y[pa]), za, float(x[pb]), float(y[pb]), zb, a is None, b is None])
                i = j + 1
            if out:
                road["dk"] = out
        # (past a road's end without a join the deck carries the road on only where a road meeting it there runs on over
        # a structure: a bridge, or a stretch of its own at that node. Kartouzská by Anděl, line 9 (-1761, -1420): the
        # viaduct's deck comes down to the street along it, 4.4 m over it at its end, where it goes on at the street's
        # level; the cars climbed 22 % onto it)
        at = {}
        for road in self.roads:
            for e in road.get("ends") or ():
                at.setdefault(e, []).append(road)
        changed = True
        while changed:
            changed = False
            for road in self.roads:
                if not road["dk"]:
                    continue
                keep = []
                for q in road["dk"]:
                    ok = True
                    for k, open_ in ((0, q[6]), (1, q[7])):
                        if open_:
                            e = (road.get("ends") or (None, None))[k]
                            ok &= any(o is not road and _reaches(o, e) for o in at.get(e, ()))
                    if ok:
                        keep.append(q)
                if len(keep) != len(road["dk"]):
                    road["dk"] = keep or None
                    changed = True
        for road in self.roads:
            if road["dk"]:
                road["dk"] = [q[:6] for q in road["dk"]]
                n += 1
        return n

    def find_doors(self, buildings, entrances=()):
        """_findDoors(): a building's door where its outline (every 3 m) comes nearest a footway point (every 2 m) within
        8 m: on that walk, 1.5 m into the building towards its middle."""
        from scipy.spatial import cKDTree
        pts, C = [], 5
        for wi, w in enumerate(self.walks):
            if w["link"] or w.get("under"):
                continue
            X, Y, _, _ = w["path"].at(np.arange(math.floor(w["path"].length / 2) + 1) * 2.0)
            pts += [(wi, s * 2, x, y) for s, (x, y) in enumerate(zip(X.tolist(), Y.tolist()))]
        self.doors = []
        if not pts:
            return
        P = np.array([(p[2], p[3]) for p in pts])
        tree = cKDTree(P)
        for b in buildings:
            ring = b.get("p")
            if not ring or len(ring) < 3:
                continue
            cx = cy = 0
            for q in ring:
                cx += q[0]
                cy += q[1]
            cx /= len(ring)
            cy /= len(ring)
            fs = []
            for i in range(len(ring)):
                a, c = ring[i], ring[(i + 1) % len(ring)]
                L = hyp(c[0] - a[0], c[1] - a[1])
                t = 0
                while t <= L:
                    fs.append((a[0] + (c[0] - a[0]) * (t / (L or 1)), a[1] + (c[1] - a[1]) * (t / (L or 1))))
                    t += 3
            best = None
            for k, near in enumerate(tree.query_ball_point(fs, 8.001)):
                fx, fy = fs[k]
                for m in near:
                    d = hyp(P[m, 0] - fx, P[m, 1] - fy)
                    if d > 8:
                        continue
                    # (the page's order: the outline's points, then the 5 m cells x, y, then the points in a cell)
                    key = (d, k, math.floor(P[m, 0] / C), math.floor(P[m, 1] / C), m)
                    if best is None or key < best[0]:
                        best = (key, m, fx, fy)
            if best is None:
                continue
            (_, m, fx, fy) = best
            wi, s, x, y = pts[m]
            to_c = hyp(cx - fx, cy - fy) or 1
            self.doors.append({"walk": wi, "s": s, "x": x, "y": y, "ix": fx + ((cx - fx) / to_c) * 1.5,
                               "iy": fy + ((cy - fy) / to_c) * 1.5})
        # (#683) a metro entrance: a door on the nearest walk within ENTRANCE_REACH m, from the entrance's point
        for ex, ey in entrances:
            d, m = tree.query((ex, ey))
            if d <= ENTRANCE_REACH:
                wi, s, x, y = pts[m]
                self.doors.append({"walk": wi, "s": s, "x": x, "y": y, "ix": ex, "iy": ey, "metro": True})


# ---------------------------------------------------------------- the signals
def resample_heights(arr, step, n, at):
    """src/heights.js resampleHeights: `arr` every `step` m read every `at` m, n samples, 32-bit (NaN without one)."""
    out, L = np.empty(n, np.float32), len(arr)
    for i in range(n):
        k = (i * at) / step
        i0 = min(math.floor(k), L - 1)
        f = k - i0
        a, b = arr[i0], arr[min(i0 + 1, L - 1)]
        out[i] = np.nan if a is None else a if f < 1e-6 or i0 + 1 >= L else np.nan if b is None else a + (b - a) * f
    return out


class Profile:
    """src/terrain.js Profile, what the signals read of it: the top of rail every 2 m and the spans on bridges."""

    def __init__(self, route, data):
        self.step, self.route = 2, route
        self.n = math.ceil(route.length / self.step) + 1
        h = data["heights"]
        self.z = [float(v) for v in resample_heights(h["path"], h["step"], self.n, self.step)]
        self.bridges = data.get("spans") or []

    def height(self, s):
        f = max(0, min(self.n - 1.001, s / self.step))
        i = math.floor(f)
        t = f - i
        return self.z[i] * (1 - t) + self.z[i + 1] * t


class Signals:
    """The junctions' car signals as the page binds them (src/game.js _initSignals, _initGauntlets, _crossRoad;
    src/traffic.js _bindSignals, _stopLine): the game's signals (the build's placement, without those dropped, those over
    a bridge on the road under it, and those an interlaced track's signal replaces), each with a crossing road bound to
    the lanes ending at its junction: the stop line, the kind of approach and a head 4 m past the line."""

    def __init__(self, data, survey, route, back, net):
        self.data, self.survey, self.route, self.back, self.net = data, survey, route, back, net
        self.profile = Profile(route, data)
        self.signals = self.live()
        self.bind()

    def over_bridge(self, s):
        """profile.overBridge(): well inside a span and over 3 m above the ground under it (the road underneath's):
        dtm.heightAt, else the ground's (the highest triangle there), past the tiles the terrain grid."""
        if not any(a + 8 < s < b - 8 for a, b in self.profile.bridges):
            return False
        x, y, _, _ = self.route.at(s)
        _, z = self.survey.survey([x], [y])
        zg = float(z[0]) if not np.isnan(z[0]) or self.survey.grid is None else float(self.survey.grid.height([x], [y])[0])
        return self.profile.height(s) - zg > 3

    def live(self):
        built = self.data.get("signals") or []
        if not any("rule" in d for d in built):
            raise ValueError("the signals have no placement (tools/placement.py): the network binds the build's")
        sigs = [{**d, "i": k} for k, d in enumerate(built) if not d.get("drop") and not self.over_bridge(d["cross"])]
        sigs.sort(key=lambda d: d["s"])
        sigs = self.gauntlets(sigs)
        for sig in sigs:
            sig["xroad"] = None if sig.get("gauntlet") else self.cross_road(sig["cross"])
        return sigs

    def gauntlets(self, sigs):
        """_initGauntlets(): where the opposite track shares ours over 25 m (interlaced track), the signals in it and
        30 m before it go, and its own signal comes (never bound to lanes)."""
        back = self.back
        if not back:
            return sigs
        segs, cur, s = [], None, 0
        while s < self.route.length:
            x, y, hx, hy = self.route.at(s)
            n = back.nearest_on_heading(x, y, -hx, -hy)
            if n and n[0] < 1.8:
                if not cur or n[1] > cur[2] or cur[2] - n[1] > 15:
                    cur = [s, s, n[1]]
                    segs.append(cur)
                else:
                    cur[1], cur[2] = s, n[1]
            else:
                cur = None
            s += 3
        for a, b, _ in segs:
            if b - a < 25:
                continue
            s0, s1 = a - 6, b + 6
            pa, pb = self.route.at(s0), self.route.at(s1)
            enter = back.nearest_on_heading(pb[0], pb[1], -pb[2], -pb[3])
            ext = back.nearest_on_heading(pa[0], pa[1], -pa[2], -pa[3])
            if not enter or not ext or enter[1] >= ext[1]:
                continue
            sigs = [x for x in sigs if not (s0 - 30 < x["s"] < s1)]
            sigs.append({"s": s0 - 4, "cross": s0, "gauntlet": True})
        sigs.sort(key=lambda d: d["s"])
        return sigs

    def cross_road(self, s_cross):
        """_crossRoad(): whether a car road crosses the route at the crossing (within 15 m along it, at over ~37°), with
        15 m of it each side to queue on (its way followed on through OSM's splits); True or None."""
        R, roads = self.route, self.data["roads"]
        px, py, _, _ = R.at(s_cross)
        hx, hy = R.heading(s_cross, 6)

        def side(p):
            return hx * (p[1] - py) - hy * (p[0] - px)

        best = None
        for ri, r in enumerate(roads):
            if not r.get("c") or r["w"] < 5 or r.get("b") or r.get("f"):
                continue
            P = r["p"]
            for i in range(1, len(P)):
                a, b = P[i - 1], P[i]
                if min(hyp(a[0] - px, a[1] - py), hyp(b[0] - px, b[1] - py)) > 80:
                    continue
                fa, fb = side(a), side(b)
                if fa * fb >= 0:
                    continue
                t = fa / (fa - fb)
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                along = abs((x - px) * hx + (y - py) * hy)
                ln = hyp(b[0] - a[0], b[1] - a[1]) or 1
                cos = abs(((b[0] - a[0]) * hx + (b[1] - a[1]) * hy) / ln)
                if along > 15 or cos > 0.8:
                    continue
                if best is None or along < best[4]:
                    best = (ri, i, x, y, along)
        if best is None:
            return None
        ri, i = best[0], best[1]
        X0 = [best[2], best[3]]

        def walk(pts):
            out, acc, prev, used = [], 0, X0, {ri}
            while acc < 45:
                for q in pts:
                    acc += hyp(q[0] - prev[0], q[1] - prev[1])
                    out.append(q)
                    prev = q
                    if acc >= 45:
                        break
                if acc >= 45 or len(out) < 1:
                    break
                end = out[-1]
                before = out[-2] if len(out) > 1 else X0
                dx, dy = end[0] - before[0], end[1] - before[1]
                dl = hyp(dx, dy) or 1
                nxt = None
                for oi, o in enumerate(roads):
                    if oi in used or o.get("f") or len(o["p"]) < 2:
                        continue
                    for first, rest in ((o["p"][0], o["p"][1:]), (o["p"][-1], o["p"][:-1][::-1])):
                        if hyp(first[0] - end[0], first[1] - end[1]) > 1 or not rest:
                            continue
                        ex, ey = rest[0][0] - end[0], rest[0][1] - end[1]
                        el = hyp(ex, ey) or 1
                        if (dx * ex + dy * ey) / (dl * el) > 0.7:
                            nxt = (oi, rest)
                            break
                    if nxt:
                        break
                if not nxt:
                    break
                used.add(nxt[0])
                pts = nxt[1]
            return out

        P = roads[ri]["p"]
        bk, fw = walk(P[:i][::-1]), walk(P[i:])
        if len(bk) < 1 or len(fw) < 1:
            return None
        line = [*bk[::-1], X0, *fw]
        cum = [0.0]
        for k in range(1, len(line)):
            cum.append(cum[-1] + hyp(line[k][0] - line[k - 1][0], line[k][1] - line[k - 1][1]))
        sx, length = cum[len(bk)], cum[-1]
        return None if sx < 15 or length - sx < 15 else True

    # ------------------------------------------------------------ the binding
    def bind(self):
        net = self.net
        jpos = {}
        for road in net.roads:
            p = net.pieces[road["piece"]]["p"]
            jpos[road["ends"][0]] = p[0]
            jpos[road["ends"][1]] = p[-1]
        self.jpos = jpos
        lanes_to = {}
        for k, ln in enumerate(net.lanes):
            ln["id"] = k
            lanes_to.setdefault(ln["to"], []).append(ln)
        self.zebras = [r["p"] for r in self.data["roads"] if r.get("z")]
        self.road_pts = [(k, np.asarray(r["path"].p)) for k, r in enumerate(net.roads) if not r["t"] and not r["b"]]
        self.osm_stops = (self.data.get("osmSignals") or {}).get("stop") or []
        self.heads, self.lights, self.light_sigs = [], [], []
        bound = set()
        for sig in self.signals:
            if not sig.get("xroad") or sig.get("gauntlet") or sig.get("demand"):
                continue
            Px, Py, _, _ = self.route.at(sig["cross"])
            hx, hy = self.route.heading(sig["cross"], 6)
            near = None  # (the roads within 35 m of the crossing: _stopLineAt's streets crossing ours)
            n = 0
            for key, pos in jpos.items():
                far = hyp(pos[0] - Px, pos[1] - Py)
                if far > 50:
                    continue
                for lane in lanes_to.get(key, ()):
                    if lane["id"] in bound:
                        continue
                    if far > 25 and self.osm_stop(lane, Px, Py) is None:
                        continue  # (one 25-50 m off only where OSM has its stop line: the bridge end at Palackého náměstí)
                    if near is None:
                        near = [k for k, P in self.road_pts if (js_hypot(P[:, 0] - Px, P[:, 1] - Py) < 35).any()]
                    sx, sy, _, _ = lane["path"].at1(0)
                    if hyp(sx - Px, sy - Py) < 25:
                        continue
                    L = lane["path"].length
                    _, _, ehx, ehy = lane["path"].at1(L)
                    kind = "along" if abs(ehx * hx + ehy * hy) > 0.7 else "cross"
                    back, src = self.stop_line(lane, kind, Px, Py, near)
                    ex, ey, ehx, ehy = lane["path"].at1(min(L, L - back + 4))
                    x, y, face = ex + ehy * 2.2, ey - ehx * 2.2, math.atan2(-ehx, ehy)
                    head = next((i for i, o in enumerate(self.heads)
                                 if hyp(o[0] - x, y - o[1]) < 4 and math.cos(o[2] - face) > 0.9), -1)
                    if head < 0:
                        head = len(self.heads)
                        self.heads.append((x, y, face))
                    bound.add(lane["id"])
                    self.lights.append({"lane": lane["id"], "sig": sig["i"], "kind": kind, "head": head, "back": back, "src": src})
                    n += 1
            if n:
                self.light_sigs.append(sig["i"])
        self.bind_peds()
        # (the signals over a bridge on the road under it: the game leaves them out)
        self.over = [k for k, d in enumerate(self.data.get("signals") or []) if not d.get("drop") and self.over_bridge(d["cross"])]
        # (the pedestrian crossings over a bridge, on the road under it: no jaywalker there, src/game.js _initObstacles.
        # Asked at Start, the ground under the span was past the window: line 17's Čechův most and Modřany, #823)
        self.over_crossings = [k for k, s in enumerate(self.data.get("crossings") or []) if self.over_bridge(s)]

    def bind_peds(self):
        """_bindPedHeads(): at each OSM signalled crossing (data.osmSignals.peds) of one of the game's signals (its
        crossing or stop point within 45 m), a head on each kerb of the car road it lies on (its half width + 0.6 m out,
        not on the rails), facing across; `along` when the crossing walks along the tram street."""
        nodes = (self.data.get("osmSignals") or {}).get("peds") or []
        self.ped_cross, self.ped_heads = [], []
        if not nodes:
            return
        sigs = [s for s in self.signals if not s.get("gauntlet")]  # (every other one has its cycle)
        A, D, L2, R = [], [], [], []
        for k, r in enumerate(self.net.roads):
            P = r["path"].p
            dx, dy = np.diff(P[:, 0]), np.diff(P[:, 1])
            l2 = dx * dx + dy * dy
            A.append(P[:-1])
            D.append(np.column_stack([dx, dy]))
            L2.append(np.where(l2 == 0, 1e-9, l2))
            R.append(np.full(len(dx), k))
        A, D, L2, R = np.vstack(A), np.vstack(D), np.concatenate(L2), np.concatenate(R)
        for o in nodes:
            ox, oy = o["x"], o["y"]
            if any(hyp(c["x"] - ox, c["y"] - oy) < 3 for c in self.ped_cross):
                continue
            sig, best = None, 45
            for s in sigs:
                for sp in (s["cross"], s["s"]):
                    qx, qy, _, _ = self.route.at(sp)
                    d = hyp(qx - ox, qy - oy)
                    if d < best:
                        best, sig = d, s
            if sig is None:
                continue
            # (the street it crosses: the nearest car road within 6 m)
            t = np.clip(((ox - A[:, 0]) * D[:, 0] + (oy - A[:, 1]) * D[:, 1]) / L2, 0, 1)
            d = js_hypot(A[:, 0] + D[:, 0] * t - ox, A[:, 1] + D[:, 1] * t - oy)
            k = int(np.argmin(d))
            if not d[k] < 6:
                continue
            road = self.net.roads[R[k]]
            ln = math.sqrt(float(L2[k]))
            rh = (float(D[k, 0]) / ln, float(D[k, 1]) / ln)
            cx, cy, half = -rh[1], rh[0], road["w"] / 2 + 0.6
            hx, hy = self.route.heading(sig["cross"], 6)
            along = bool(abs(cx * hx + cy * hy) > 0.6)
            ids = []
            for side in (1, -1):
                x, y = ox + cx * half * side, oy + cy * half * side
                if self.net.track_dist(x, y) < 1.8:
                    continue
                fx, fy = -cx * side, -cy * side
                ids.append(len(self.ped_heads))
                self.ped_heads.append((x, y, math.atan2(fx, -fy)))
            if ids:
                self.ped_cross.append({"x": ox, "y": oy, "cx": cx, "cy": cy, "sig": sig.get("i"), "along": along, "heads": ids})

    def osm_stop(self, lane, Px, Py):
        """_stopLineAt()'s OSM stop line: an OSM signal node within 70 m of the crossing (not on the junction's own node)
        within 4.5 m of the lane's last 40 m, serving its direction: `back` (m before the lane's end), or None."""
        path = lane["path"]
        L = path.length
        if L < 12 or not self.osm_stops:
            return None
        max_back = max(0, min(40, L - 3))
        J = self.jpos.get(lane["to"])
        best = None
        qs = None
        for o in self.osm_stops:
            if hyp(o["x"] - Px, o["y"] - Py) > 70 or (J and hyp(o["x"] - J[0], o["y"] - J[1]) < 6):
                continue
            if qs is None:
                qs = [(b, *path.at1(L - b)) for b in np.arange(math.floor(max_back / 0.5) + 1) * 0.5]
            for b, qx, qy, qhx, qhy in qs:
                d = hyp(o["x"] - qx, o["y"] - qy)
                if d < 4.5 and (o.get("both") or o["hx"] * qhx + o["hy"] * qhy > 0.7) and (best is None or d < best[0]):
                    best = (d, float(b))
        return None if best is None else best[1]

    def stop_line(self, lane, kind, Px, Py, near):
        """_stopLine(): the stop line `back` m before the lane's end (_stopLineAt), moved back to 2 m before a zebra
        under or ahead of a waiting car's front: (back, src)."""
        back, src = self.stop_line_at(lane, kind, Px, Py, near)
        if src == "short":
            return back, src
        path = lane["path"]
        L = path.length
        ex, ey, ehx, ehy = path.at1(L)
        pts = [*path.p.tolist(), [ex + ehx * 4, ey + ehy * 4]]
        stop, acc = L - back, 0
        for i in range(1, len(pts)):
            a, b = pts[i - 1], pts[i]
            sl = hyp(b[0] - a[0], b[1] - a[1])
            if acc + sl > stop - 6:
                for z in self.zebras:
                    for j in range(1, len(z)):
                        c, d = z[j - 1], z[j]
                        rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
                        den = rx * sy - ry * sx
                        if abs(den) < 1e-9:
                            continue
                        t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
                        u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den
                        if 0 <= t <= 1 and 0 <= u <= 1 and acc + t * sl > stop - 2.5:
                            stop = min(stop, acc + t * sl - 2)
            acc += sl
        return min(L - 1, max(back, L - stop)), src

    def stop_line_at(self, lane, kind, Px, Py, near):
        """_stopLineAt(): back from the lane's end (at most 40 m) to where the line is clear of the streets crossing it
        (their half width + 1.5 m) and, crossing the tram street away from the rails, 4.5 m clear of the tracks."""
        path = lane["path"]
        L = path.length
        max_back = max(0, min(40, L - 3))
        if L < 12:
            return L, "short"
        b = self.osm_stop(lane, Px, Py)
        if b is not None:
            return b, "osm"
        _, _, ehx, ehy = path.at1(L)
        cross = [self.net.roads[k] for k in near if k != lane["road"]]
        segs = []
        for r in cross:
            P = r["path"].p
            dx, dy = np.diff(P[:, 0]), np.diff(P[:, 1])
            l2 = dx * dx + dy * dy
            l2 = np.where(l2 == 0, 1e-9, l2)
            segs.append((r, P[:-1], dx, dy, l2))

        def dist_to(sg, x, y):
            r, A, dx, dy, l2 = sg
            t = np.clip(((x - A[:, 0]) * dx + (y - A[:, 1]) * dy) / l2, 0, 1)
            d = js_hypot(A[:, 0] + dx * t - x, A[:, 1] + dy * t - y)
            k = int(np.argmin(d))
            cos = abs((dx[k] * ehx + dy[k] * ehy) / math.sqrt(l2[k]))
            return float(d[k]) if cos < 0.7 else math.inf

        b = 0
        while b <= max_back:
            qx, qy, qhx, qhy = path.at1(L - b)
            q = self.route.nearest(qx, qy)
            h = q and self.route.at(q[1])
            along_rails = bool(h) and abs(qhx * h[2] + qhy * h[3]) > 0.8
            if not (kind == "cross" and not along_rails and self.net.track_dist(qx, qy) < 4.5) and \
                    not any(dist_to(sg, qx, qy) < sg[0]["w"] / 2 + 1.5 for sg in segs):
                return b, "edge"
            b += 0.5
        return max_back, "edge"


# ---------------------------------------------------------------- the platforms and our stops
STAND_LEN = 30  # m: a stand-in platform's length, ending 1 m before the stop point (src/platforms.js buildStop)
SHELTER_BACK = 12  # m: our shelter's middle behind the stop point (src/platforms.js buildStop)


SURVEYED = {"platform", "island", "sidewalk"}  # (where the survey draws the platform: no strip of the page's)


class Stops:
    """What src/platforms.js reads of the survey (buildPlatforms, buildStop): whether the survey draws each OSM platform
    off the doors' kerb (its middle a platform, island or sidewalk), and for each of our stops, at its stop point (its
    sign for every set, src/game.js _stopZone, #694), whether the survey draws its stand-in platform and how far out the
    shelter stands (no further than the surveyed platform's edge)."""

    def __init__(self, data, survey, route, back):
        self.data, self.survey, self.route, self.back = data, survey, route, back
        self.platforms = []  # (the page's game.platforms: each placed OSM platform, then the ones both paths share)
        also = []
        for i, pl in enumerate(data.get("platforms") or []):
            if "path" not in pl:
                raise ValueError("the platforms have no placement (tools/placement.py, #419)")
            rt = (back if pl["path"] == "back" else route) if pl["path"] else None
            if not rt:
                continue
            s0, s1, side, far = pl["s0"], pl["s1"], pl["side"], pl.get("far")
            inner = 1.5
            outer = (min(inner + 6, max(inner + 2, far)) if pl.get("area") else
                     inner + (pl.get("w") or max(2.4, min(3.5, far + 1 - inner if pl.get("gtfs") else 2 * far - 2 * inner))))
            plat = {"i": i, "rt": rt, "back": rt is not route, "s0": s0, "s1": s1, "side": side, "inner": inner,
                    "outer": outer, "name": pl.get("name"), "stop": pl.get("stop"), "twin": bool(pl.get("twin")),
                    "ours": {"s0": pl["ours"][0], "s1": pl["ours"][1]} if pl.get("ours") else None}
            self.platforms.append(plat)
            if pl.get("also"):
                also.append((plat, pl["also"]))
            if side < 0 and "vienna" not in pl:
                raise ValueError(f"platform {pl.get('name')}: no stop type from the build (tools/placement.py vienna)")
            plat["kerb"] = pl["vienna"] if side < 0 else None
            if plat["kerb"] is not None:
                plat.update(inner=plat["kerb"], outer=plat["kerb"] + 2, surveyed=True)
                continue
            mx, my = self.offset(rt, (s0 + s1) / 2, side * (inner + outer) / 2)
            plat["surveyed"] = self.class_at(mx, my) in SURVEYED
        for plat, lst in also:
            for a in lst:
                art = back if a["path"] == "back" else route
                if art:
                    self.platforms.append({**plat, "rt": art, "back": art is not route, "s0": a["s0"], "s1": a["s1"],
                                           "side": a["side"], "ours": None, "shared": True})
        self.stops = [self.stop(i, s) for i, s in enumerate(data["stops"])]

    @staticmethod
    def offset(rt, s, lateral):
        """Route.offset(): the point `lateral` m left of the route at s (its heading the chord over ±3 m)."""
        x, y, _, _ = rt.at(s)
        hx, hy = rt.heading(s, 3)
        return x - hy * lateral, y + hx * lateral

    def class_at(self, x, y):
        return self.survey.class_at(np.array([x]), np.array([y]))[0]

    def stop(self, i, st):
        """buildStop()'s survey reads: {"target": the stop point, "stand": whether the survey draws the stand-in
        platform (none of ours there, no Vienna type), "outer": the shelter's outer edge (m right of the track) where our
        OSM platform stands, else None, "kerb": a Vienna-type stop's kerb offset, else None}. One for every set: the stop
        point is the sign (src/game.js _initStops, #694; before it each set had its own, 9.5 m apart at Královka)."""
        target = min(st["sign"] if st.get("sign") is not None else st["s"] + 6, self.route.length - 2)
        osm = next((p for p in self.platforms if not p["back"] and p["side"] < 0 and p["s0"] < target - 8
                    and p["s1"] > target - 20), None) or \
            next((p for p in self.platforms if p["back"] and p["ours"] and p["ours"]["s0"] < target - 8
                  and p["ours"]["s1"] > target - 20), None)
        kerb = osm["kerb"] if osm else st["vienna"]
        ax, ay = self.offset(self.route, target - STAND_LEN / 2 - 1, -2.8)
        outer = osm["outer"] if osm else None
        if osm:
            lat, last = osm["inner"] + 0.5, None
            while lat <= osm["outer"] + 0.01:
                ox, oy = self.offset(self.route, target - SHELTER_BACK, -lat)
                if self.class_at(ox, oy) == "platform":
                    last = lat
                elif last is not None:
                    break
                lat += 0.25
            if last is not None:
                outer = min(outer, last + 0.25)
        return {"target": target, "stand": not osm and kerb is None and self.class_at(ax, ay) not in SURVEYED,
                "outer": outer, "kerb": kerb}


# ---------------------------------------------------------------- the heights
def sections(s0, s1):
    """src/platforms.js sections: a strip's cross-sections along its track, about every 2 m."""
    n = max(2, math.ceil((s1 - s0) / 2))
    return [s0 + (s1 - s0) * k / n for k in range(n + 1)]


def heights(g, data, sg, st):
    """The heights Start stands things on (#682), from the ground file as the page reads it (tools/ground_at.py), so
    that Start reads no ground: {"ways": [[a way of each bridge's and road tunnel's chain (data.roads' index), the
    heights at the chain's two ends]], "heads", "pedHeads": each head's street surface, "platforms": {i: zo, zs, zh},
    "stops": [{zo, zs, zh}]}. The platforms' as src/platforms.js settlePlatforms read them until #682: the street's surface
    at the outer kerb of each cross-section of a strip the survey does not draw (zo), under a Vienna-type platform's sign
    on the opposite path (zs) and the track's height under an opposite platform's shelter (zh). Our stops' as buildStop
    read them once their tile came until #694 (stop_heights)."""
    ends, done, ways = g.way_ends(), set(), []
    for k in sorted(ends):
        c = g.way_of[k]
        if c not in done:
            done.add(c)
            ways.append([k, *ends[k]])
    out = {"ways": ways}
    for key, hs in (("heads", sg.heads), ("pedHeads", sg.ped_heads)):
        out[key] = g.surface_many([cm(x) / 100 for x, _, _ in hs], [cm(y) / 100 for _, y, _ in hs])
    plats = {}
    for p in st.platforms:
        if p.get("shared"):
            continue
        pl, rt, z = data["platforms"][p["i"]], p["rt"], {}
        if p["kerb"] is None and not p["surveyed"]:
            pts = [Stops.offset(rt, s, p["side"] * p["outer"]) for s in sections(p["s0"], p["s1"])]
            z["zo"] = g.surface_many([q[0] for q in pts], [q[1] for q in pts])
        if p["kerb"] is not None and p["back"] and not pl.get("ours") and not pl.get("twin"):
            at = rt.nearest(pl["stop"][0], pl["stop"][1])[1] if pl.get("stop") else p["s1"] - 0.5
            z["zs"] = g.surface(*Stops.offset(rt, at, p["side"] * (p["kerb"] + 0.8)))
        if pl.get("shelter") and p["back"] and not pl.get("ours"):
            z["zh"] = g.track_at(*Stops.offset(rt, (p["s0"] + p["s1"]) / 2, p["side"] * (p["outer"] - 0.6)))
        if z:
            plats[p["i"]] = z
    out["platforms"] = plats
    out["stops"] = [stop_heights(g, data["stops"][i], s, st.route) for i, s in enumerate(st.stops)]
    return out


def stop_heights(g, d, s, route):
    """One of our stops' heights (src/platforms.js buildStop): {zs, zh} where it is Vienna-type, on the sidewalk's
    surface (the sign at its pole, data.stops' sign and signOff, else half a metre past the stop point 0.6 m past the
    kerb; the shelter 12 m behind the stop point, 2.4 m past the kerb), {zo} where the stand-in platform is drawn (the
    street's surface at its outer kerb, 4.1 m right, from 31 to 1 m before the stop point)."""
    z, t = {}, s["target"]
    if s["kerb"] is not None:
        at, off = (d["sign"], d["signOff"]) if d.get("signOff") is not None else (t + 0.5, -(s["kerb"] + 0.6))
        z["zs"] = g.surface(*Stops.offset(route, at, off))
        z["zh"] = g.surface(*Stops.offset(route, t - SHELTER_BACK, -(s["kerb"] + 2.4)))
    if s["stand"]:
        pts = [Stops.offset(route, q, -4.1) for q in sections(t - STAND_LEN - 1, t - 1)]
        z["zo"] = g.surface_many([q[0] for q in pts], [q[1] for q in pts])
    return z


# ---------------------------------------------------------------- the file
def platform_record(p, z=None):
    """A placed OSM platform: its index `i` in data.platforms, `name`, whether the survey draws it and the heights it
    stands on (heights(), cm)."""
    out = {"i": p["i"], "name": p["name"], "surveyed": p["surveyed"]}
    for k, v in (z or {}).items():
        out[k] = [cm(a) for a in v] if isinstance(v, list) else cm(v)
    return out


def stop_record(s, z):
    """One of our stops: `stand`, `outer` (cm or null) and the heights it stands on (stop_heights(), cm)."""
    out = {"stand": s["stand"], "outer": None if s["outer"] is None else cm(s["outer"])}
    for k, v in z.items():
        out[k] = [cm(a) for a in v] if isinstance(v, list) else cm(v)
    return out


def walk_record(w):
    """A walk as the file keeps it: its points (mm), whether it is a link (a crossing or a join) or on a bridge's deck
    (with its way, data.roads' index: the deck's height, src/terrain.js way()), its links at each end ([walk, s cm])."""
    out = {"p": path_mm(w["path"])}
    if w["link"]:
        out["link"] = 1
    if w["deck"]:
        out["deck"] = 1
        out["way"] = w["way"]
    if w.get("under"):
        out["under"] = 1
    if w.get("plat"):
        out["plat"] = 1
    if w.get("ramp"):
        out["ramp"] = [[cm(x), cm(y), k] for x, y, k in w["ramp"]]
    out["links"] = [[[k, cm(s)] for k, s in e] for e in w["links"]]
    if w.get("x"):
        x = w["x"]
        out["x"] = {"k": x["k"], "src": x["src"], "trk": int(bool(x.get("trk"))), "r": x.get("r", [])}
    return out


def door_record(d):
    """A door: [its walk, s, the point on the walk, the point 1.5 m inside the building] (cm); a metro entrance's with
    1 after them, its point the entrance's."""
    out = [d["walk"], cm(d["s"]), cm(d["x"]), cm(d["y"]), cm(d["ix"]), cm(d["iy"])]
    return out + [1] if d.get("metro") else out


def lane_record(ln):
    """A lane as the file keeps it: its road (the index), direction, lane and points (mm)."""
    return {"road": ln["road"], "dir": ln["dir"], "sel": ln["sel"], "p": path_mm(ln["path"])}


def road_record(r):
    """A road as the file keeps it (its points in mm, the rest in cm)."""
    out = {"p": path_mm(r["path"]), "w": r["w"], "ends": r["ends"]}
    for k in ("o", "b", "t"):
        if r[k]:
            out[k] = r[k]
    if r["b"] or r["t"]:
        out["way"] = r["src"]  # (data.roads' index: the chain its height function spans, src/terrain.js way())
    if r.get("dk"):
        out["dk"] = [[cm(v) for v in st] for st in r["dk"]]
    for k in ("tram", "ln", "lf", "lb"):
        if r[k] is not None:
            out[k] = r[k]
    if r["fitLo"] is not None:
        out["lo"] = [cm(v) for v in r["fitLo"]]
        out["hi"] = [cm(v) for v in r["fitHi"]]
    if r["fitMed"] is not None:
        out["med"] = [[cm(v) for v in a] for a in r["fitMed"]]
    if r["trk"] is not None:
        out["trk"] = [[cm(v) for v in a] for a in r["trk"]]
    return out


def build(ln, log=print):
    t0 = time.time()
    data = load_line(ln)
    marked = mark_crossings(data, osm_crossings(data))
    data["walkways"] = osm_walkways(data)
    data["crossingNodes"] = osm_crossing_nodes(data)
    data["entrances"] = osm_entrances(data)
    survey = Survey(ln, data.get("terrain"))
    route = Route(data["path"], data.get("pathExt"))
    back = Route(data["pathBack"]) if len(data.get("pathBack") or ()) > 1 else None
    net = Network(data, survey, route, back)
    sg = Signals(data, survey, route, back, net)
    st = Stops(data, survey, route, back)
    import ground_at
    z = heights(ground_at.Ground(ln, data, survey=survey), data, sg, st)
    carried = net.deck_stretches(Decks(ln))
    recs = [road_record(r) for r in net.roads]
    fitted = sum(1 for r in net.roads if r["fitLo"] is not None)
    links = sum(1 for w in net.walks if w["link"])
    log(f"line {ln}: {len(recs)} roads ({fitted} fitted to the survey, {sum(1 for r in net.roads if r['fitMed'])} with a "
        f"median, {sum(1 for r in net.roads if r['trk'])} with tracks), {len(net.lanes)} lanes, {len(net.walks)} walks "
        f"({links} links, {sum(1 for w in net.walks if w.get('x'))} crossings of {marked} OSM crossing ways; {len(data['walkways'])} OSM paths, steps and passages), {len(net.doors)} doors, {len(sg.lights)} lanes bound to {len(sg.light_sigs)} signals with "
        f"{len(sg.heads)} heads, {carried} roads on a deck OSM tags no bridge, {time.time() - t0:.1f} s")
    return {"line": str(ln), "version": VERSION, "roads": recs, "lanes": [lane_record(x) for x in net.lanes],
            "walks": [walk_record(w) for w in net.walks], "doors": [door_record(d) for d in net.doors],
            "ways": [[k, cm(a), cm(b)] for k, a, b in z["ways"]],
            "lights": [{**x, "back": cm(x["back"])} for x in sg.lights],
            "heads": [{"p": [cm(x), cm(y)], "z": cm(h), "face": js_round(f * 1000)} for (x, y, f), h in zip(sg.heads, z["heads"])],
            "lightSigs": [{"sig": i} for i in sg.light_sigs],
            "pedCross": [{"p": [cm(c["x"]), cm(c["y"])], "c": [js_round(c["cx"] * 1e4), js_round(c["cy"] * 1e4)],
                          "sig": c["sig"], "along": c["along"], "heads": c["heads"]} for c in sg.ped_cross],
            "pedHeads": [{"p": [cm(x), cm(y)], "z": cm(h), "face": js_round(f * 1000)}
                         for (x, y, f), h in zip(sg.ped_heads, z["pedHeads"])],
            "overBridge": sg.over,
            "overBridgeCrossings": sg.over_crossings,
            "platforms": [platform_record(p, z["platforms"].get(p["i"])) for p in st.platforms if not p.get("shared")],
            "stops": [stop_record(s, h) for s, h in zip(st.stops, z["stops"])],
            "fitted": fitted}


def write(ln, net):
    import sources
    from atomic import replacing
    n, fitted = len(net["roads"]), net.pop("fitted")
    net["provenance"] = sources.stamp("network.py", {
        "roads": sources.entry("streets", [fitted, 0, n - fitted],
                               "roads: OSM's ways split at their junctions; kerbs fitted to the survey where it has them"),
        "lanes": sources.single("streets", "osm", len(net["lanes"]), "lanes: each road's, beside its kerbs and tracks"),
        "walks": sources.single("streets", "osm", len(net["walks"]),
                                "walks: OSM's footways, the sidewalks the survey shows beside the roads, their links"),
        "doors": sources.single("buildings", "osm", len(net["doors"]), "doors: where a building comes nearest a walk"),
        "lights": sources.entry("signals", [sum(x["src"] == "osm" for x in net["lights"]),
                                            sum(x["src"] != "osm" for x in net["lights"])],
                                "lanes bound to a signal: OSM's stop line, else the junction's edge"),
        "pedHeads": sources.single("signals", "osm", len(net["pedHeads"]), "pedestrian heads at OSM's signalled crossings"),
        "platforms": sources.single("stops", "osm", len(net["platforms"]), "OSM's platforms the survey draws"),
        "stops": sources.single("stops", "osm", len(net["stops"]), "our stops' stand-in platforms and shelters by the survey")})
    net["attribution"] = sources.attribution(net["provenance"])
    p = os.path.join(ROOT, "data", f"line{ln}.network.json")
    with replacing(p, "w", encoding="utf-8") as f:
        json.dump(net, f, separators=(",", ":"), ensure_ascii=False)
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default="9,17,22,23,37")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    for ln in [s.strip() for s in a.lines.split(",") if s.strip()]:
        net = build(ln)
        if not a.no_write:
            print(write(ln, net))
    return 0


if __name__ == "__main__":
    sys.exit(main())
