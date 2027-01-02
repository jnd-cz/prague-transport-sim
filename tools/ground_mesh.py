# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ground triangulated, welded and encoded: one mesh file per line (#508, #276 step 4).

    python -P -E tools/ground_mesh.py --line 37          # data/line37.ground.bin and .json, the report
    python -P -E tools/ground_mesh.py --lines 9,17,22,23,37
    (--mesh DIR: a city mesh folder other than the current inputs', for trials; --no-write: the report only)

From the partition (tools/ground_partition.py partition(): survey, bed, plot and terrain, nothing under anything else):

1. **Faces.** Per TILE m square of the box, every class's outline, the cut terrain triangles' remains, the beds' outline
   on the ground, the rails (each drawn track's, at the bed's rows: tools/bed_surface.py) and the square's own border are
   noded and polygonized into faces, so two faces meeting along an edge share every vertex on it (no T-junction). The
   terrain's triangles that nothing crosses stay as they are. Each face takes the class at its inner point.
2. **Triangles.** Each face by shapely's constrained Delaunay (its edges kept: kerbs, bed edges, footprints, rails),
   every triangle wound counter-clockwise seen from above and every step's wall facing down the step (face_up()).
3. **Heights.** Each face's vertices by its class:
   - inside the beds' outline (but a raised area: a platform, a sidewalk, an island): the bed surface, the lowest bed
     there (bed_surface.Beds.surface: the rails at top of rail - lift -+ the cant's tilt, as the page lays the bed);
   - survey: the generated street surface (data/lineN.streets.*, #512) on roads, tram areas and sidewalks; elsewhere
     the survey area's own surface (its outline's heights, triangulated);
   - plot: the city mesh's (#632);
   - water (OSM's, and the survey's in it; the file's terrain class drawn as water): the level its banks give past its
     weirs (ground_partition.WaterLevels, #632), its faces cut to WATER_LATTICE; the survey's outside OSM's: one level,
     its outline's WATER_LEVEL quantile (a stream OSM has as a line only, #733);
   - terrain: the city mesh triangle's plane.
4. **The weld.** At a vertex the faces share, one height by priority, not averaged: the bed, then the survey (by rank),
   then the water, then the terrain. A face keeps its own height (a step: two vertices at one point) where it differs
   from the weld's by more than STEP for its pair: a kerb (a raised area beside a street or a bed), a building plot, a
   wall between the survey and the terrain, the water below a quay or a bed and at a weir; the terrain comes down to the
   water. Every step's edge gets its vertical faces, so every edge is used by two triangles.
5. **The file.** data/lineN.ground.bin: vertices in mm (x, y from the box's corner, z over its base) along a Hilbert
   curve, as zigzag varint differences; per class, its triangles' indexes as differences (encode()). lineN.ground.json: the
   layout, the counts, the provenance. Decoded by decode() (and by the page, #509).
   The file is written only when it decodes to the mesh built (round_trip: its vertices, each class's triangles with
   their names); else the build fails (#702).
6. **The network.** data/lineN.network.json (tools/network.py, #658): it reads the survey from this file, so it is built
   again after it, every time; --no-network leaves it to tools/rebuild.py, which runs it as a step of its own (#702).

The report (reports/ground-mesh/lineN.json): triangles per class against what the page draws today, the error against
IPR's 1 m raster by distance band (with --error only: minutes a line, #704), the fallback levels, the steps by pair, the file's size raw, gzip and brotli, the
rails' check (the mesh under each rail within RAIL_TOL of the bed's row), the edge check, the build time.
"""
import collections
import gzip
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import shapely
import shapely.ops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from geo import ORIGIN, TILE, on_grid, tile_box, tile_index, tile_name  # noqa: E402 (the squares the faces are built in: the world's tiles, #30)
import ties  # noqa: E402 (of candidates as near, the first by where they lie, not by an STRtree's order, #812)
Q = 1000  # vertices per m: positions and heights in mm
CLASS_IDS = {"terrain": 0, "survey": 1, "bed": 2, "plot": 3, "wall": 4}
RAISED = {"sidewalk", "island", "median", "platform"}  # (src/world.js RAISED: they keep their height over a bed)
from kerbs import LOWERS as LOWERED  # noqa: E402 (the raised classes a lowered kerb is in: platforms keep their step)
CARRIAGEWAY = {"road", "tram", "parking"}  # (the classes a lowered kerb stands over: tools/bench/surfaces.js ROAD)
# (the classes the generated street surface covers, #512; the parking areas in the road's fill, but a car park mostly
# under a deck: street_profile.parking_area, #800. Where it has none, an area keeps the lidar or its outline)
STREETS_ROAD, STREETS_WALK = {"road", "tram", "parking"}, {"sidewalk"}
# m: a face's height differing from the weld's by more than this at a shared vertex stays a step (to measure: the
# report counts every pair's differences)
# (a step's pairs: the water stands level, a wall up to what stands over it (a quay's survey, a bed: "water") and down
# at a weir ("weir"); the terrain or a plot round it comes down to it ("bank"), #632)
STEP = {"kerb": 0.03, "plot": 0.01, "wall": 0.5, "weir": 0.01, "water": 0.01, "bank": math.inf}
BORDER_NEAR = 0.002  # m: vertices this near a square's border are put onto it in both squares (tile_faces)
CROSS_EXT = 0.3  # m: a row's line across the bed reaches this far past its edges, to the beds' outline
EDGE_APART = 0.05  # m: a bed's edge nearer the beds' outline or another bed's edge is not a line of its own (bed_edges)
BED_REACH = 0.5  # m: a corner in the beds' outline this far past a row's edge takes the edge's height (bed_surface)
PLACE_NEAR = 10.0  # m: the rail points around a named place (heads_check)
BORDER_TOL = 0.002  # m: an edge this near the border of the line's ground lies on it (edge_check; the grid's 0.71 mm)
RAIL_CLEAR = 0.05  # m: a rail's head either side of its line (src/world.js draws it 0.1 m wide): no kerb or plot within it
SURVEY_LATTICE = 5.0  # m: a street's or a lidar ground's faces cut to this inside (main's DtmSurface split to 5 m)
WATER_LEVEL = 0.1  # a survey water area's level outside OSM's water: this quantile of its outline's heights
WATER_LATTICE = 25.0  # m: the water's faces cut to this (the page's lookup bins triangles in 16 m cells by their box; it
# divides TILE, so its lines meet a tile's border)
WATER_PRIO = 2.95  # the water's weld priority: under the survey's (2.x) and the beds' (1), over the terrain's (3)
YIELD = 0.001  # at a corner shared with a survey area of its rank on its own outline, one that is not yields: laid on the
# lidar (`g`), or survey water at OSM's level (under the ranks' 0.01). The surveyed edge holds, as alpha-4 drew both from
# their outlines: 98% of line 9's and line 37's corners whose equal-rank heights parted by over 20 cm were a paved area on
# the lidar beside one on its outline, p50 0.5 m; the water keeps its level and a wall stands up to the quay (STEP's
# "water"): line 17's Vltava edge took the middle of the two, 187.33 m between 184.68 and 189.97, #664
TIE_STEP = 0.1  # m: equal-rank survey corners more than this off the middle of their range are a step (weld)
LIDAR_APART = 0.5  # m: a lidar corner that yielded keeps the lidar's height, a step, where its area's own outline stands
# more than this off the surveyed edge it yielded to (as STEP's wall). Line 37's 4,438 such corners: own outline within
# 2 cm of the edge at 2,848 (one edge surveyed twice), over 0.5 m at 394 (two levels: (4430, 1469) 199.65 against 205.43)
WATER_BEND = 2e-3  # m: two segments of a cut within this of a corner alike are the two at its bend (off_cuts)
WATER_NUDGE = 3.0  # m: a water corner on a cut is seen from this far off it, on its triangle's side (off_cuts: past the
# cut's cells on WaterLevels' raster; seen from inside a triangle 2 m along it, it lay in them and read both sides)
BRIDGE_NEAR = 12.0  # m: around a bridge's track the survey keeps its own level (src/groundDraw.js flushDtm's 12 m)
LAYERS = ("draw", "area")  # the file's names per triangle, in this order after the triangles (encode)
CROSS_NEAR = 4.0  # m: a raised area's corner this near a track's axis running through it lies flush with the rails (crossings)
SLIVER_BAND = 1e-6  # m²: a band piece smaller is float noise along a piece's edge
RAIL_NEAR = 0.0008  # m: the bed corner a rail point reads (snap-rounding to the mm grid moves a vertex by up to 0.71 mm;
# where two tracks' rails lie within a mm or two, at a join or a switch, the nearer track's corner is another rail)
RAIL_TOL = 0.001  # m: the mesh under a rail against the bed's row (#508's done-when)
BANDS = ((0, 10), (10, 120), (120, 500), (500, math.inf))
LATTICE = 4  # m: the error's samples, every LATTICE-th cell of IPR's 1 m raster


# ---------------------------------------------------------------- heights
STAIRS_FLAT = 0.2  # m: a stairs area whose outline's points all lie this near one plane is one flight


def flight(a):
    """The plane of a stairs area that is one flight: (x0, y0, (gx, gy, z0)), z = z0 + gx (x - x0) + gy (y - y0); None
    where its outline's points do not lie within STAIRS_FLAT of a plane (a turn, a landing, a side wall's top in the
    outline: 49-67 % of a line's stairs rising over 0.5 m). The outline's heights triangulated gave a warped sheet:
    Krejcárek's eight steps (survey area 1339, line 37 (3927, 329)) strayed 0.39 m from their straight line, #447."""
    P = np.array([q for q in a["r"] if q[2] is not None], float)
    if len(P) < 3:
        return None
    x0, y0 = P[:, 0].mean(), P[:, 1].mean()
    A = np.column_stack([P[:, 0] - x0, P[:, 1] - y0, np.ones(len(P))])
    coef, _, rank, _ = np.linalg.lstsq(A, P[:, 2], rcond=None)
    if rank < 3 or np.abs(A @ coef - P[:, 2]).max() > STAIRS_FLAT:
        return None
    return x0, y0, coef


class FlightProfile:
    """A flight's surface down its fall line: heights z at distances t (rising) along the unit direction u from
    (cx, cy), level across it, constant past its ends. As IPR has it (StairsHeights.level_flight), or on the survey's
    steps (StairsHeights.stepped)."""

    def __init__(self, cx, cy, u, t, z):
        self.cx, self.cy, self.u, self.t, self.z = cx, cy, u, np.asarray(t, float), np.asarray(z, float)

    def at(self, x, y):
        s = (np.asarray(x, float) - self.cx) * self.u[0] + (np.asarray(y, float) - self.cy) * self.u[1]
        return np.interp(s, self.t, self.z)


def flight_at(f, x, y):
    """Heights of points on a flight: flight()'s plane (x0, y0, (gx, gy, z0)), or a FlightProfile."""
    if isinstance(f, FlightProfile):
        return f.at(x, y)
    x0, y0, (gx, gy, z0) = f
    return z0 + gx * (np.asarray(x, float) - x0) + gy * (np.asarray(y, float) - y0)


def on_plane(ring, f):
    """A ring's points [[x, y, z]] on a flight (flight_at)."""
    if not len(ring):
        return []
    P = np.asarray([q[:2] for q in ring], float)
    return [[q[0], q[1], float(z)] for q, z in zip(ring, flight_at(f, P[:, 0], P[:, 1]))]


def rising(v, w=None):
    """The least-squares non-decreasing fit of a sequence (pool adjacent violators), weights w."""
    v = np.asarray(v, float)
    w = np.ones(len(v)) if w is None else np.asarray(w, float)
    blocks = []   # [mean, weight, count]
    for x, k in zip(v, w):
        blocks.append([x, k, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            m2, w2, n2 = blocks.pop()
            m1, w1, n1 = blocks.pop()
            blocks.append([(m1 * w1 + m2 * w2) / (w1 + w2), w1 + w2, n1 + n2])
    return np.concatenate([np.full(n, m) for m, _, n in blocks]) if blocks else v


def profile_lines(f, g):
    """Lines across a stairs area g at its FlightProfile's knots where the slope changes (a landing's edges, the flight's
    ends; None when none crosses it). The mesh takes only the stairs' outline, so its faces spanned a landing from one
    flight to the next: line 9's 5615 rose 0.55 and 0.38 m across its two level landings (#653)."""
    t, z = f.t, f.z
    if len(t) < 2:
        return None
    s = np.diff(z) / np.maximum(np.diff(t), 1e-9)
    keep = np.r_[True, np.abs(np.diff(s)) > 1e-4, True]
    x0, y0, x1, y1 = g.bounds
    L = np.hypot(x1 - x0, y1 - y0) + 1.0
    nx, ny = -f.u[1], f.u[0]
    segs = [((f.cx + f.u[0] * v - nx * L, f.cy + f.u[1] * v - ny * L), (f.cx + f.u[0] * v + nx * L, f.cy + f.u[1] * v + ny * L))
            for v in t[keep].tolist()]
    return shapely.intersection(shapely.MultiLineString(segs), free(g))


def stairs_flight(a, stairs):
    """A stairs area's flight and the area as its surface takes it: (a, f, level). f is the lidar's flight for stairs at
    one level (StairsHeights.level_flight; level True), else flight()'s plane of its outline, or of its outline on the
    stairs' heights (StairsHeights.outline; the area then on them); on the survey's steps where it has them
    (StairsHeights.stepped). None where none."""
    own = a
    f = stairs.level_flight(a) if stairs is not None and a.get("l", 0) == 0 else None
    level = f is not None
    if f is None:
        f = flight(a)
        if f is None and stairs is not None:
            r = stairs.outline(a)
            if r is not None:
                a = {**a, "r": r}
                f = flight(a)
    if stairs is not None and own.get("l", 0) == 0:
        f = stairs.stepped(own, f)   # (on the survey's steps, where it has them)
    return a, f, level


RISER = 1.0  # m: an outline rising this much between two points RISER_RUN apart or nearer climbs a wall
RISER_RUN = 1.0  # m


def climbs(a):
    """Whether a survey area's outline climbs a wall: two points next to each other on it RISER_RUN apart or nearer and
    RISER or more apart in height. Such an area lies on two levels and its outline's heights, triangulated, are no
    surface: the sidewalk at the Modřany viaduct's abutment (line 17, area 7214) is the street's sidewalk under the bridge
    at 198.2 m, the strip on the ramp at 203-204 m and the abutment's shelf at 201.7 m in one outline, which steps
    198.48 -> 200.80 m in 0.49 m; under the bridge it rose 3.4 m in 12 m to the abutment, where IPR's raster and the
    street surface are level to 0.1 m (#761)."""
    for r in [a["r"]] + a.get("h", []):
        P = np.array([[q[0], q[1], np.nan if q[2] is None else q[2]] for q in r], float)
        if len(P) < 2:
            continue
        Q2 = np.roll(P, -1, 0)
        run = np.hypot(Q2[:, 0] - P[:, 0], Q2[:, 1] - P[:, 1])
        with np.errstate(invalid="ignore"):
            if ((run <= RISER_RUN) & (np.abs(Q2[:, 2] - P[:, 2]) >= RISER)).any():
                return True
    return False


STAIRS_OFF = 0.75    # m: an outline point this far off the lidar inside the stairs carries another height (StairsHeights)
STAIRS_INSET = 0.5   # m: how far inside the stairs the lidar is read for an outline point
STAIRS_ON = 0.05     # m: an outline edge whose middle lies this near a survey line lies on it
STAIRS_EDGES = {"Hranice_budovy": "other", "Hranice_stavby": "other", "Zeď": "other", "Hranice_zdi": "other",
                "Hranice_schodiště": "stairs",   # (the survey's line kinds a stairs outline shares: another feature's, its own)
                "Vnitřní_členění_budov_a_staveb": "step"}   # (and its steps' edges inside it: zps_source.STEPS, stepped)
STEP_IN = 0.2      # m: a step line within this of a stairs area's outline lies in it (zps_source.STEPS_IN)
STEP_ACROSS = 0.6  # of the longest step line in the stairs: a line this long crosses the flight, a step's edge
STEP_MIN = 0.8     # m: and at least this long (the short lines are the cheeks' and the landings' pieces)
STEP_TURN = 15.0   # degrees: a step line turned more than this from the longest is another flight's
STEPS_LEAST = 3    # step lines: fewer say nothing of the flight
STEP_LANDING = 2.0  # times the flight's step (the median spacing): a gap this wide or wider is a landing
STEP_RISE = 0.3    # m: a flight rising less than this between its first and last step line is left as it is
STEP_SAME = 0.1    # m down the fall line: step lines nearer than this are one edge (no tread is so short)
# (a stepped flight holds against a height it was not made from, steps_hold. On the five lines 978 stairs areas have
# step lines; of the 794 IPR sees uncovered, the even-rise profile lay within 0.5 m of IPR (90th percentile) on 525,
# over 1 m off on 136 (flights in several directions in one area, lines that are no steps): where the stairs had a plane
# before, the profile was nearer IPR on 18 of 369 and farther on 51; 0.3 m kept 393. Of the 184 under a cover or
# unseen, 139 lie within 0.5 m of their outline's points. Kept: 664; every place's stairs among them, 5615, the
# underpasses' 7667, 7675, 7676, 7678, 7786 (0.48) and the covered 7666 (0.16 off its outline); not 1962 (2.3), #653)
STEP_OFF = 0.5     # m: the 90th percentile of |dz| a stepped flight keeps to
STEP_COVER = 1.0   # m: IPR this far over the flight (its median) reads a cover, and the outline judges
# (a stairs outline at one level over a flight IPR sees: StairsHeights.level_flight, #653; tools/stairs_levels_review.py
# picked the maintainer's cards by the same numbers)
LEVEL_NEAR = 0.5   # m: an outline point this near the outline's median lies at its level
LEVEL_ONE = 0.8    # of the outline's points at its level: the outline lies at one level
LEVEL_FALL = 1.5   # m: IPR's plane inside falling this much across the stairs is a flight
LEVEL_RMS = 0.35   # m: IPR inside lies this near its plane (a flight, not a landing beside a drop)
LEVEL_INSET, LEVEL_GRID = 0.3, 0.5   # m in from the outline where IPR is read, and how often
LEVEL_APART = 0.15   # m: a stairs corner on its own flight this far off another corner at its point stands apart (a kerb)
LEVEL_LONG = 6.0   # m down the fall line inside: a flight this long can hold a landing IPR shows
LEVEL_WIDE = 2.0   # m across: a narrower flight's landing the 1 m raster does not resolve (maintainer, 2026-11-23)
LEVEL_BIN = 0.5    # m down the fall line between IPR's medians of a long flight
LEVEL_TOL = 0.1    # m: a long flight's profile down its fall line kept to its knees within this (a plain flight: a line)
FLIGHT_APART = 2   # the weld's group of the stairs' corners on their own flight (weld's `apart`; 1: the walls')


def flight_apart(cx, cy, zc, own):
    """Which of the corners `own` (indices: the stairs' on their own flight) stand apart: another corner at its point,
    not one of them, lies LEVEL_APART or more off it. A bool per corner."""
    out = np.zeros(len(cx), bool)
    if not len(own):
        return out
    key = np.round(cx * Q).astype(np.int64) * 10_000_000_000 + np.round(cy * Q).astype(np.int64)
    _, inv = np.unique(key, return_inverse=True)
    mine = np.zeros(len(cx), bool)
    mine[own] = True
    lo, hi = np.full(inv.max() + 1, np.inf), np.full(inv.max() + 1, -np.inf)
    o = np.flatnonzero(~mine & np.isfinite(zc))
    np.minimum.at(lo, inv[o], zc[o])
    np.maximum.at(hi, inv[o], zc[o])
    li, hi_ = lo[inv[own]], hi[inv[own]]
    with np.errstate(invalid="ignore"):
        off = np.isfinite(li) & (np.maximum(np.abs(zc[own] - li), np.abs(zc[own] - hi_)) >= LEVEL_APART)
    out[own[off]] = True
    return out


def width(g):
    """Twice the depth of a polygon's deepest inside point, every 0.25 m (0 where 0.25 m in is outside)."""
    w = 0.0
    while w < 20 and not g.buffer(-(w / 2 + 0.25) + 1e-6).is_empty:
        w += 0.5
    return w


def survey_edges(ln, box=None, root=ROOT):
    """The survey's lines of line ln at level 0 a stairs outline can lie on ([(kind, (n, 3))], kind 'other' or 'stairs',
    STAIRS_EDGES), those reaching a box (x0, y0, x1, y1) where one is given."""
    import place_files
    path = place_files.data(root, ln, "zps.json")
    if not os.path.exists(path):
        return []
    # (the city's file by box, tools/boxed.py: parsed whole it is 0.26 GB and 1.5 s of every build's process, #715)
    by_box = box is not None and str(ln) == place_files.CITY
    key = (path, os.path.getmtime(path), tuple(box) if by_box else None)
    if survey_edges.kept[0] != key:
        import boxed
        d = boxed.load(path, "lines", boxed.line_box, box if by_box else None)
        out = []
        for r in d["lines"]:
            k = STAIRS_EDGES.get(d["kinds"][r[0]])
            if k is None or r[1] != 0:
                continue
            p = np.array([[np.nan if v is None else v for v in r[i:i + 3]] for i in range(3, len(r), 3)], float)
            if len(p) >= 2:
                out.append((k, p))
        survey_edges.kept = (key, out)
    if box is None:
        return survey_edges.kept[1]
    x0, y0, x1, y1 = box
    return [(k, p) for k, p in survey_edges.kept[1]
            if p[:, 0].max() >= x0 and p[:, 0].min() <= x1 and p[:, 1].max() >= y0 and p[:, 1].min() <= y1]


survey_edges.kept = (None, [])


class StairsHeights:
    """The stairs' own heights on a stairs area's outline (#447). A stairs outline that is not one flight (flight()) carries
    heights that are not the stairs': where it shares an edge with a building or a structure, that one's foot (line 9
    area 5662: the building side level at 224 m beside a flight rising 222.8 -> 227.4 m); where it jumps RISER within
    RISER_RUN, a wall's top or another level between two jumps (line 9 area 5615: the foot's edge at 242.3 m, the top's
    height, tipped the foot up). Triangulated, they fold: 1,223 m² of the five lines' stairs steeper than 1:1, 947 m² of
    it on stairs with such edges or jumps (2026-11-22).

    An outline point on another feature's edge (a building's, a structure's or a wall's line, not the stairs' own
    boundary, STAIRS_EDGES: either edge, so a corner where the stairs meet a building is judged), or on an outline with
    two jumps or more, that stands STAIRS_OFF or more off the lidar STAIRS_INSET inside the area takes its height from
    the outline's kept points on either side of its run, by where it lies along the line from one to the other: steps
    are level across a flight, and a side along a wall rises with the flight. The lidar only picks which of the survey's
    heights are the stairs'. A point under a level-1 survey
    area (a deck, a bridge) is not judged: the raster reads the deck there (the stairs under the bridge on line 17 at
    (1418, 2497) and (1457, 2503); the National Theatre's under Národní, line 9 (-620, -565)). A point on the stairs' own
    boundary keeps its height: the 1 m raster does not see a narrow flight (maintainer, 2026-11-23).

    Judged on the maintainer's 24 answers (data/truth.json stairsReview): one flight 5615 34 -> 0 m² steeper than 1:1 (one
    plane now), 5662 11.5 -> 0, 5663 22 -> 0, 582 11 -> 0, 439 27 -> 0; flights that turn 1998 20 -> 3.3, 1022 12 -> 0;
    no stairs, line 37 (4001, 1412), 10 -> 0 (the sidewalk's level). The lines' stairs: 1,223 -> 621 m² (199 areas
    better, 13 worse by 0.5 m², 16 m² in all: a side on a wall's line partly past STAIRS_OFF moves and the rest keeps
    its noses, a shelf where they meet, line 22 area 518; both sides on the side walls' tops, line 9 area 5653). The
    nearest kept point's height left 709 m² (183 / 25: shelves along walls, line 17 area 1063). STAIRS_OFF 1.0 left
    745 m² (154 / 24): a building's foot 0.9 m under a flight 2 m wide kept its height and the flight leant across
    (groundPlaces stairs-beside-a-building); 0.5 left 694 m² but 41 worse. Moving nothing where the lidar is off most
    of the outline left 914 m²: it kept the folds of 1998, 1022, 582, 439 and line 37's."""

    def __init__(self, D, lines, lidar, seen=None, roofs=None):
        self.lidar = lidar
        self.seen = seen if seen is not None else lidar   # (the raster level_flight reads: covers over passages cut out)
        self.roofs = roofs   # (IPR's LOD2 buildings in plan, an STRtree: street_profile.lod2_plan; level_flight)
        steps = [p for k, p in lines if k == "step"]
        lines = [(k, p) for k, p in lines if k != "step"]
        # (a step's edge is an open line across the flight. The survey's internal division also draws closed rings in a
        # stairs area: the city's 25 closed lines of that kind are pillars 0.65 x 1.65 m (stairs 64591 under a roof by
        # street-over-an-underpass, line 17 (-1476, -8990), seven of them), squares and oblongs of 1.7-8.4 m, and
        # 2-point lines of 0-5 cm. As a step, a pillar's ring was the longest line, its two ends one point: the
        # flight's direction was 0/0 and every step line fell out, #715. Left out, as a line of no length)
        self.steps = [g for g in (shapely.LineString(p[:, :2]) for p in steps if len(p) >= 2) if not g.is_closed and g.length > 0]
        self.step_tree = shapely.STRtree(self.steps) if self.steps else None
        self.stepped_areas = 0   # (stepped(): the build's log)
        self.step_kept = {}   # (stepped()'s answer, by the area)
        self.kind = [k for k, p in lines for _ in range(len(p) - 1)]
        segs = [shapely.LineString(p[j:j + 2, :2]) for _, p in lines for j in range(len(p) - 1)]
        self.tree = shapely.STRtree(segs) if segs else None
        up = [shapely.Polygon([q[:2] for q in a["r"]]) for a in D["areas"] if a.get("l", 0) >= 1 and len(a["r"]) >= 3]
        up = [g if g.is_valid else shapely.make_valid(g) for g in up]
        self.up = shapely.STRtree(up) if up else None
        self.areas = self.points = self.levels = 0  # (what it changed: the build's log)
        self.kept = {}  # (an area's answer, by the area: the stairs' sides ask before the surface does, stairs_sides)
        self.planes = {}  # (level_flight's answer, by the area)

    def stepped(self, a, f):
        """A level-0 stairs area's flight on the survey's steps (zps_source.STEPS): where STEPS_LEAST or more step lines
        cross it (STEP_ACROSS of the longest, STEP_MIN, within STEP_TURN of its direction), a FlightProfile rising evenly
        from step line to step line, each flight at its own grade, and level across a landing (a gap of STEP_LANDING
        steps or more) up to its last step. The step lines have no heights of their own (height class 5): the heights
        at the first and last of them are the flight f's (flight_at: IPR's for stairs at one level, level_flight; the
        outline's plane), or without f the outline's points within two steps of each. f itself (or None) where the steps
        say nothing. The 1 m raster smears a landing: line 9's stairs 5615 (#447's reversed ramp) has landings of
        1.9 m between flights of 16, 8 and 8 steps (the maintainer, from IPR's Atlas, 2026-11-30); IPR showed them as
        2.5 m at a sixth of the grade. By Modřanská rokle the covered stairs 7666 (line 17 (-639, -8978)) have 30
        steps and a landing of 1.1 m where IPR reads the cover, level at 264 m."""
        k = id(a)
        if k not in self.step_kept:   # (the stairs' sides ask before the surface does, as outline())
            p = self._stepped(a, f)
            self.step_kept[k] = (a, p if isinstance(p, FlightProfile) else None)
            self.stepped_areas += isinstance(p, FlightProfile)
        p = self.step_kept[k][1]
        return p if p is not None else f

    def _stepped(self, a, f):
        if self.step_tree is None or a.get("l", 0) != 0 or len(a.get("r") or []) < 3 or any(q[2] is None for q in a["r"]):
            return f
        g = shapely.Polygon([q[:2] for q in a["r"]])
        g = g if g.is_valid else shapely.make_valid(g)
        k = self.step_tree.query(g.buffer(STEP_IN), predicate="contains")
        # (in the lines' own order, not the tree's: a flight's step lines are as long as each other, `top` below is the
        # first of the longest, and its direction turns the profile (a landing is level up to the next flight in the
        # way the lines are counted). The tree's order follows every step line of the build: stairs 7578 at
        # (686, -1047) came out sloping in its tile's build and level, 37 cm off, in a box 1,000 m wider to the west
        # and the north, with 1,722 step lines in place of 647, #715)
        ls = [self.steps[j] for j in sorted(k.tolist())]
        if len(ls) < STEPS_LEAST:
            return f
        top = max(ls, key=lambda s: s.length)
        d = np.subtract(top.coords[-1], top.coords[0])
        d = d / np.hypot(*d)

        def turn(s):
            e = np.subtract(s.coords[-1], s.coords[0])
            return np.degrees(np.arccos(min(1.0, abs(float(e @ d)) / max(np.hypot(*e), 1e-9))))
        ls = [s for s in ls if s.length >= max(STEP_MIN, STEP_ACROSS * top.length) and turn(s) <= STEP_TURN]
        if len(ls) < STEPS_LEAST:
            return f
        u = np.array([-d[1], d[0]])
        c = np.array(g.centroid.coords[0])
        mids = np.array([s.interpolate(0.5, normalized=True).coords[0] for s in ls])
        t = (mids - c) @ u
        o = np.argsort(t, kind="stable")
        t, mids, ls = t[o], mids[o], [ls[j] for j in o]
        # (lines within STEP_SAME of each other down the fall line are one step's edge drawn twice: Dobeška's stairs
        # 1962, line 17 (-1206, -4797), has five pairs 0.02-0.04 m apart)
        first = np.r_[True, np.diff(t) >= STEP_SAME]
        grp = np.cumsum(first) - 1
        t = np.array([t[grp == j].mean() for j in range(grp[-1] + 1)])
        mids = np.array([mids[grp == j].mean(0) for j in range(grp[-1] + 1)])
        ls = [ls[j] for j in np.flatnonzero(first)]
        if len(t) < STEPS_LEAST:
            return f
        if f is None:   # (IPR's flight where it falls along the steps: 7667 and 7678 by line 17's underpasses)
            lp = self.lidar_plane(g)
            if lp is not None and abs(float(np.dot(np.array(lp[2][:2]) / np.hypot(*lp[2][:2]), u))) >= np.cos(np.radians(STEP_TURN)):
                f = lp
        if f is not None:
            z0, z1 = (float(v) for v in flight_at(f, mids[[0, -1], 0], mids[[0, -1], 1]))
        else:
            gaps = np.diff(t)
            step = float(np.median(gaps))
            P = np.array([q[:3] for q in a["r"]], float)
            ends = []
            for j in (0, -1):
                near = shapely.distance(ls[j], shapely.points(P[:, :2])) <= 2 * step
                ends.append(float(np.median(P[near, 2])) if near.any() else np.nan)
            z0, z1 = ends
        if not (np.isfinite(z0) and np.isfinite(z1)) or abs(z1 - z0) < STEP_RISE:
            return f
        gaps = np.diff(t)
        step = float(np.median(gaps))
        rise = (z1 - z0) / (len(t) - 1)
        T, Z = [t[0]], [z0]
        for j in range(1, len(t)):
            if gaps[j - 1] >= STEP_LANDING * step:   # (level from the last step to a step before the next flight)
                T.append(t[j] - step)
                Z.append(Z[-1])
            T.append(t[j])
            Z.append(z0 + rise * j)
        if f is not None:
            # (past the first and last step line, f's own heights down the axis: the lower 13 m of 1962 has no step
            # lines, and level at its first line's 229.2 m it stood 2.6 m over its foot)
            # (the far end first: with both ends past their lines, the far one went in at the place counted before the
            # near one was put in, one short of the end, and the profile ran back on itself. Stairs 7578 at (686, -1047),
            # six step lines of which the two longest are drawn opposite ways, lay 0.15-0.47 m under their outline's top
            # edge one way round and within 0.2 m the other, #715)
            s = (np.array([q[:2] for q in a["r"]], float) - c) @ u
            lo, hi = float(s.min()), float(s.max())
            if hi > T[-1] + STEP_IN:
                q = c + u * hi
                T.append(hi)
                Z.append(float(flight_at(f, q[:1], q[1:])[0]))
            if lo < T[0] - STEP_IN:
                q = c + u * lo
                T.insert(0, lo)
                Z.insert(0, float(flight_at(f, q[:1], q[1:])[0]))
        p = FlightProfile(float(c[0]), float(c[1]), (float(u[0]), float(u[1])), T, Z)
        return p if self.steps_hold(a, g, p) else f

    def level_flight(self, a):
        """The lidar's plane of a stairs area whose outline lies at one level (LEVEL_ONE of its points within LEVEL_NEAR
        of their median) where IPR inside it (LEVEL_INSET in, every LEVEL_GRID) falls LEVEL_FALL or more as one plane
        (within LEVEL_RMS): (x0, y0, (gx, gy, z0)) as flight()'s, or None. Such an outline carries the level of what
        the stairs meet, at their top or their foot: by the ramp down to an underpass at line 17 (-407, -9170), stairs
        7675 at 280.5-280.7 m on 58 of 60 points over IPR's flight 280.7 -> 276.9 m, drawn flat with a 3 m drop at its
        foot. Not under a level-1 survey area or an IPR LOD2 building, where the raster reads what is over them.
        Judged on the maintainer's 13 answers (data/truth.json stairsLevelsReview, tools/stairs_levels_review.py,
        #653): 10 run as IPR has them, 4 of them 1-1.5 m across (the raster sees such a flight), 3 unsure (private
        grounds), none at the survey's level or under a roof. The five lines' flights at one level: 39 under 2 m
        across, 359 m², 33 wider, 879 m² (batch G, 2026-11-29)."""
        k = id(a)
        if k not in self.planes:
            self.planes[k] = (a, self._level_flight(a))
        return self.planes[k][1]

    def lidar_inside(self, g):
        """IPR inside a stairs area's polygon g, LEVEL_INSET in, every LEVEL_GRID: (x, y, z), or None under a level-1
        survey area or an IPR LOD2 building, or with fewer than 4 points (the covers over passages cut out: seen)."""
        inner = g.buffer(-LEVEL_INSET)
        if inner.is_empty:
            return None
        p = g.representative_point()
        for t in (self.up, self.roofs):
            if t is not None and len(t.query(p, predicate="within")):
                return None
        x0, y0, x1, y1 = inner.bounds
        X, Y = np.meshgrid(np.arange(x0, x1 + 1e-6, LEVEL_GRID), np.arange(y0, y1 + 1e-6, LEVEL_GRID))
        m = shapely.contains_xy(inner, X, Y)
        x, y = X[m], Y[m]
        z = np.asarray(self.seen(x, y), float)
        ok = np.isfinite(z)
        return (x[ok], y[ok], z[ok]) if ok.sum() >= 4 else None

    def steps_hold(self, a, g, p):
        """Whether a stepped flight p holds against a height it was not made from: where IPR sees the stairs (lidar_inside,
        its median under STEP_COVER over p), IPR's within STEP_OFF of p at the 90th percentile; where it reads a cover
        or sees nothing, the outline's points (the survey's own heights) within STEP_OFF of p."""
        s = self.lidar_inside(g)
        if s is not None:
            d = s[2] - np.asarray(flight_at(p, s[0], s[1]), float)
            if np.median(d) < STEP_COVER:
                return bool(np.percentile(np.abs(d), 90) <= STEP_OFF)
        R = np.array([q[:3] for q in a["r"]], float)
        return bool(np.percentile(np.abs(R[:, 2] - flight_at(p, R[:, 0], R[:, 1])), 90) <= STEP_OFF)

    def lidar_fit(self, g):
        """IPR inside a stairs area's polygon g (LEVEL_INSET in, every LEVEL_GRID) and its plane where it falls as a
        flight (LEVEL_FALL or more, within LEVEL_RMS), not under a level-1 survey area or an IPR LOD2 building:
        (cx, cy, coef, x, y, z), or None."""
        s = self.lidar_inside(g)
        if s is None:
            return None
        x, y, z = s
        cx, cy = float(x.mean()), float(y.mean())
        A = np.column_stack([x - cx, y - cy, np.ones(len(x))])
        coef, _, rank, _ = np.linalg.lstsq(A, z, rcond=None)
        fit = A @ coef
        if rank < 3 or np.ptp(fit) < LEVEL_FALL or np.sqrt(np.mean((z - fit) ** 2)) > LEVEL_RMS:
            return None
        return cx, cy, coef, x, y, z

    def lidar_plane(self, g):
        """IPR's plane inside a stairs area where it falls as a flight (lidar_fit): (cx, cy, coef) as flight()'s, or None."""
        lf = self.lidar_fit(g)
        return None if lf is None else lf[:3]

    def _level_flight(self, a):
        if len(a.get("r") or []) < 3 or any(q[2] is None for q in a["r"]):
            return None
        rz = np.array([q[2] for q in a["r"]], float)
        if (np.abs(rz - np.median(rz)) <= LEVEL_NEAR).mean() < LEVEL_ONE:
            return None
        g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
        g = g if g.is_valid else shapely.make_valid(g)
        lf = self.lidar_fit(g)
        if lf is None:
            return None
        cx, cy, coef, x, y, z = lf
        self.levels += 1
        # (a long and wide flight down its fall line as IPR has it: two flights and the landing between them, as by
        # line 17's ramp, stairs 7675, 1.5 m level at 278.8 m between 280.7 and 276.9 m, which the plane cut through by
        # 0.3 m. IPR's median every LEVEL_BIN across it, held to fall one way; a shorter or narrower one is its plane)
        grad = np.hypot(coef[0], coef[1])
        u = (coef[0] / grad, coef[1] / grad)
        t = (x - cx) * u[0] + (y - cy) * u[1]
        if np.ptp(t) < LEVEL_LONG or width(g) < LEVEL_WIDE:
            return cx, cy, coef
        k = np.floor((t - t.min()) / LEVEL_BIN).astype(int)
        n = np.bincount(k)
        has = n > 0
        tm = (np.bincount(k, t) / np.maximum(n, 1))[has]
        zm = rising(np.array([np.median(z[k == j]) for j in np.flatnonzero(has)]), n[has])
        # (its knees alone, within LEVEL_TOL: the raster's waves along a plain flight are no landing, line 9's stairs
        # 2030 one line; the raster shows a landing 1.5 m long as 2.5 m at a sixth of the flight's grade)
        p = shapely.get_coordinates(shapely.LineString(np.column_stack([tm, zm])).simplify(LEVEL_TOL)) if len(tm) > 1 \
            else np.column_stack([tm, zm])
        return FlightProfile(cx, cy, u, p[:, 0], p[:, 1])

    def outline(self, a):
        """The area's outline [[x, y, z]] with the points that are not the stairs' at the stairs' heights; None where
        none moves."""
        k = id(a)
        if k not in self.kept:
            self.kept[k] = (a, self._outline(a))
        return self.kept[k][1]

    def _outline(self, a):
        if any(q[2] is None for q in a["r"]) or len(a["r"]) < 3:
            return None
        P = np.array([q[:3] for q in a["r"]], float)
        Q = np.roll(P, -1, 0)
        run = np.hypot(Q[:, 0] - P[:, 0], Q[:, 1] - P[:, 1])
        jumps = int(((run <= RISER_RUN) & (np.abs(Q[:, 2] - P[:, 2]) >= RISER)).sum())
        on = collections.defaultdict(set)   # (the lines each edge, from its point to the next, lies on)
        if self.tree is not None:
            pi, si = self.tree.query(shapely.points((P[:, :2] + Q[:, :2]) / 2), predicate="dwithin", distance=STAIRS_ON)
            for p, s in zip(pi, si):
                on[int(p)].add(self.kind[s])
        other = np.array([on[k] == {"other"} for k in range(len(P))], bool)
        judged = (other | np.roll(other, 1)) | (jumps >= 2)
        if not judged.any():
            return None
        g = shapely.Polygon(P[:, :2])
        g = g if g.is_valid else shapely.make_valid(g)
        inner = g.buffer(-STAIRS_INSET)
        pts = shapely.points(P[:, :2])
        probe = P[:, :2] if inner.is_empty else \
            np.array([shapely.get_coordinates(shapely.ops.nearest_points(inner, p)[0])[0] for p in pts])
        zl = np.asarray(self.lidar(probe[:, 0], probe[:, 1]), float)
        if not np.isfinite(zl).all():
            return None
        if self.up is not None:
            pi, _ = self.up.query(pts, predicate="covered_by")
            judged[np.unique(pi)] = False
        moved = judged & (np.abs(P[:, 2] - zl) >= STAIRS_OFF)
        if not moved.any() or moved.all():
            return None
        # (between the kept points on either side of a run, by where a point lies along the line from one to the other:
        # the nearest kept point's height made shelves of a flight's side along a wall, line 17 area 1063: 222.1 -> 225.2
        # m over 8 m became 222.0, 225.3, 225.6; the length round the outline counted a flight's foot and top edges too)
        n = len(P)
        o = (np.flatnonzero(~moved)[0] + np.arange(n + 1)) % n   # (the ring from a kept point round to it)
        kp = np.flatnonzero(~moved[o])
        j = np.flatnonzero(moved[o])
        A, B = P[o[kp[np.searchsorted(kp, j) - 1]]], P[o[kp[np.searchsorted(kp, j)]]]
        d = B[:, :2] - A[:, :2]
        t = np.clip(((P[o[j], :2] - A[:, :2]) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        P[o[j], 2] = A[:, 2] + (B[:, 2] - A[:, 2]) * t
        self.areas += 1
        self.points += int(moved.sum())
        return P.tolist()


STAIRS_MEET = 0.3  # m: a stairs side's point whose ground this far out lies in a stairs area is where flights meet


def stairs_sides(ln, D, stairs, box=None, root=ROOT):
    """The survey's level-0 stairs' sides as wall lines (wall_lines.stretches `stairs`, #447): ([(n, 3)] runs of their
    outlines at the stairs' own heights, [per run the side the stairs lie on, "l" or "r"]). A stretch stands where the
    ground beside a side, read off IPR's raster as at any wall line, stands STEP or more over or under the stairs there:
    a flight on a bank with a wall under its side, or sunk between walls below the ground round it. The survey's other
    areas beside it share the side's points and heights, and a lawn or a yard on the lidar rose to the side or fell from
    it as a slope: by the Belvedere (line 22 (-1051, 823), groundPlaces stairs-belvedere-wall) the flight's side was
    pulled up 2.6 m to the raster's smear of a 5 m wall. The build keeps the stairs' corners on a stretch apart from the
    ground beside, which the stretch holds at its level (hold_at_walls; a street keeps the survey's heights).
    A side's own height is the stairs' (flight(), StairsHeights), never the raster read inside a flight: at a flight's
    top the raster 2.5-4 m inside lay a metre and more under the landing beside it, and every top and foot stepped.
    Left out: an outline's run on another feature's line (a building's, a structure's, a wall's: STAIRS_EDGES), within
    wall_lines.PAIR of a wall line the walls know (the survey's, its wall areas' and strips' outlines, Geoportál's: that
    wall stands already), where the ground beside lies in a stairs area (STAIRS_MEET: flights meeting), where the
    stairs stand STAIRS_OFF or more over the raster inside them (in the air, a structure: line 23 (-2255, 641), 3 m
    over it; sunk under it, the 1 m raster does not see into a narrow areaway, line 22 (4557, -2643)), and runs under
    wall_lines.MIN_LEN. With wall_lines.STAIRS_SEEN, 140-1,030 m of stairs side a line stand as a face, 2026-11-24
    (tools/stairs_review.py --table)."""
    import wall_lines
    areas = D.get("areas") or []
    ids = []
    for i, a in enumerate(areas):
        if a.get("c") != "stairs" or a.get("l", 0) != 0 or len(a.get("r") or []) < 3 or any(q[2] is None for q in a["r"]):
            continue
        if box is not None:
            x, y = [q[0] for q in a["r"]], [q[1] for q in a["r"]]
            if max(x) < box[0] or min(x) > box[2] or max(y) < box[1] or min(y) > box[3]:
                continue
        ids.append(i)
    if not ids:
        return [], []
    known = wall_lines.source_lines(ln, root, box) + wall_lines.wall_outlines(ln, root, box, strips=True)
    known += wall_lines.geoportal_lines(ln, root, box, known)[0]
    near = shapely.STRtree([shapely.LineString(np.asarray(q, float)[:, :2]) for q in known]) if known else None
    oth = [p for k, p in survey_edges(ln, box, root) if k == "other"]
    otree = shapely.STRtree([shapely.LineString(p[:, :2]) for p in oth]) if oth else None
    polys = []
    for a in areas:
        if a.get("c") == "stairs" and a.get("l", 0) == 0 and len(a.get("r") or []) >= 3:
            g = shapely.Polygon([q[:2] for q in a["r"]])
            polys.append(g if g.is_valid else shapely.make_valid(g))
    ptree = shapely.STRtree(polys)
    lines, sides = [], []
    for i in ids:
        a = areas[i]
        f = stairs.level_flight(a) if stairs is not None else None
        f = f if f is not None else flight(a)
        r = stairs.outline(a) if stairs is not None and f is None else None
        # (on the survey's steps where it has them, as the surface: SurveySurface)
        s = stairs.stepped(a, f if f is not None or r is None else flight({**a, "r": r})) if stairs is not None else None
        if isinstance(s, FlightProfile):
            P = np.array(on_plane(a["r"], s), float)
        elif f is not None:
            P = np.array(on_plane(a["r"], f), float)
        else:
            P = np.array(r if r is not None else [q[:3] for q in a["r"]], float)
        P = np.vstack([P, P[:1]])
        x, y = P[:, 0], P[:, 1]
        side = "l" if float((x[:-1] * y[1:] - x[1:] * y[:-1]).sum()) > 0 else "r"  # (anticlockwise: the stairs to the left)
        S = wall_lines.sample(P)
        if len(S) < 2:
            continue
        keep = np.ones(len(S), bool)
        pts = shapely.points(S[:, 0], S[:, 1])
        for tree, dist in ((otree, 2 * STAIRS_ON), (near, wall_lines.PAIR)):
            if tree is not None:
                qi, _ = tree.query(pts, predicate="dwithin", distance=dist)
                keep[np.unique(qi)] = False
        sgn = -1.0 if side == "l" else 1.0   # (out of the stairs: the normal is to the left)
        qi, _ = ptree.query(shapely.points(S[:, 0] + sgn * S[:, 3] * STAIRS_MEET, S[:, 1] + sgn * S[:, 4] * STAIRS_MEET),
                            predicate="within")
        keep[np.unique(qi)] = False
        if stairs is not None:  # (not over the lidar's ground there, as StairsHeights reads it: in the air)
            g = shapely.Polygon(P[:, :2])
            inset = min(STAIRS_INSET, g.area / max(g.length, 1e-9))   # (half a narrow strip's width)
            zl = np.asarray(stairs.lidar(S[:, 0] - sgn * S[:, 3] * inset, S[:, 1] - sgn * S[:, 4] * inset), float)
            with np.errstate(invalid="ignore"):
                keep &= ~(S[:, 2] - zl >= STAIRS_OFF)
        d = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(S[:, 0]), np.diff(S[:, 1])))])
        edge = np.flatnonzero(np.diff(np.concatenate([[False], keep, [False]]).astype(int)))
        for s0, s1 in zip(edge[::2], edge[1::2] - 1):
            if d[s1] - d[s0] >= wall_lines.MIN_LEN:
                lines.append(S[s0:s1 + 1, :3].copy())
                sides.append(side)
    return lines, sides


TERRACE = 1.0  # m: a lidar-ground area's outline this far over the lidar (its points' median) beside a wall as high


def over_lidar(a, lidar):
    """How far a survey area's outline stands over the lidar: the median over its points with a height (NaN without)."""
    r = np.array([q[:3] for q in a["r"] if q[2] is not None], float)
    if not len(r):
        return np.nan
    d = r[:, 2] - np.asarray(lidar(r[:, 0], r[:, 1]), float)
    d = d[np.isfinite(d)]
    return float(np.median(d)) if len(d) else np.nan


PIT = 50.0  # m2: a green area up to this size inside a sidewalk is a tree pit or a small bed
PIT_NEAR = 0.2  # m: its outline's points lie this near a raised area or inside one


def pits(D, ids):
    """Which of the survey areas `ids` are a tree pit or a small bed in a sidewalk: {id}. A green area at level 0, up
    to PIT m2, whose every outline point lies in a raised area (RAISED) or within PIT_NEAR of one. On the lidar it
    stood 5-10 cm off the sidewalk's street surface round it, a kerb's step at its outline (STEP), and bumped inside:
    a green slab with dark sides in the sidewalk (line 22 (-772, 534.5), area 1973, 30 m2: -0.09 to +0.3 m). The maintainer
    chose flush on pictures of alpha-4, which drew them so, against main (#696). The five lines have 82-528
    such areas up to 5 m2 and 127-290 more up to PIT; a larger one is a lawn (106-167 a line of 50-200 m2)."""
    ids = [i for i in ids if D["areas"][i].get("c") == "green" and D["areas"][i].get("l", 0) == 0 and len(D["areas"][i]["r"]) >= 3]
    if not ids:
        return set()
    small = []
    for i in ids:
        a = D["areas"][i]
        g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
        if (g if g.is_valid else g.buffer(0)).area <= PIT:
            small.append(i)
    if not small:
        return set()
    walk = []
    for a in D["areas"]:
        if a.get("c") in RAISED and a.get("l", 0) == 0 and len(a["r"]) >= 3:
            g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
            walk.append(g if g.is_valid else g.buffer(0))
    if not walk:
        return set()
    tree = shapely.STRtree(walk)
    out = set()
    for i in small:
        pts = shapely.points([q[:2] for q in D["areas"][i]["r"]])
        pi, _ = tree.query(pts, predicate="dwithin", distance=PIT_NEAR)
        if len(np.unique(pi)) == len(pts):
            out.add(i)
    return out


def bare_holes(D, ids):
    """The small holes of the raised survey areas `ids` that no other area fills: [polygons]. The survey leaves a
    shelter's or a kiosk's footprint out of the sidewalk it stands on (line 37, Krejcárek's platform, area 284: a hole
    of 5.7 m2 at (3907.3, 318.2)). The ground filled it with the terrain on the lidar, 0.1-0.2 m over the platform
    round it with step walls: a slab on the platform (#776). A hole up to PIT m2 at least half
    bare is the raised area's own ground."""
    out = []
    polys, own = [], []
    for i, a in enumerate(D["areas"]):
        if a.get("l", 0) != 0 or len(a.get("r") or []) < 3:
            continue
        g = shapely.Polygon([q[:2] for q in a["r"]])
        polys.append(g if g.is_valid else g.buffer(0))
        own.append(i)
    if not polys:
        return out
    tree = shapely.STRtree(polys)
    for i in ids:
        a = D["areas"][i]
        if a.get("c") not in RAISED or a.get("l", 0) != 0:
            continue
        for h in a.get("h", []):
            if len(h) < 3:
                continue
            g = shapely.Polygon([q[:2] for q in h])
            g = g if g.is_valid else g.buffer(0)
            if g.is_empty or g.area > PIT:
                continue
            inside = [polys[k] for k in tree.query(g, predicate="intersects").tolist() if own[k] != i]
            bare = g.difference(shapely.union_all(inside)) if inside else g
            if bare.area >= 0.5 * g.area:
                out.append(bare)
    return out


PLATFORM_BAND = 4.0  # m from the track's axis: a platform's edge 1.35 m from it (data/truth.json platform-edge-offset)
# and its free width behind the edge (CSN 73 6425-1, 7.3.5: 2.20 m, 2.50 recommended)
PLATFORM_FADE = 1.5  # m past the band, and from either end inward: the plane gives way to the street surface
PLATFORM_NEAR = 0.5  # m: a corner farther from the platform's plane is something else (a ramp, a wall's top)
PLATFORM_CROSS = 0.02  # the steepest crossfall a platform takes (the norm's 6.2.2.3: 0.5-2 %)
PLATFORM_MIN = 20  # corners in a platform's band for it to have a plane
PLATFORM_TOP = 90  # the percentile of the fitted corners' heights over the rail top the plane lies at: their top, not
# their middle (a platform is built up over the road and the bed beside it: under the middle of its corners it lost
# its kerb where the road climbs against the rails along the stop)
PLATFORM_WIDE = 8.0  # m from the axis: how far the plane holds in an area the survey has as a platform (their back edges:
# a median 4.1-5.1 m from the axis a line, the farthest 6.3 m, Pražský hrad A; past it, a square classed platform)
PLATFORM_SPREAD = 1.0  # m: fitted corners closer together than this across the platform tell no crossfall


def platform_planes(L, x, y, z, ok, log=None, wide=None):
    """Heights z of corners (x, y) with those `ok` (a raised area's, on its street surface) in a stop's platform laid on
    the platform's plane: (z, the corners moved). A platform stands a steady height over the top of rail along the
    track, with one crossfall; the sidewalk's street surface follows IPR's raster and the survey's points instead, and
    at Krejcárek (line 37 s 2904-2974) stood +0.01 to +0.41 m over the rail top 0.6 m behind the edge, up to 0.16 m
    apart from one metre to the next, with a mound of 0.3 m by the shelter (#776: the maintainer's photo shows
    level asphalt). 98 of the five lines' 149 platforms were over 5 cm off a line along.
    - A platform is one of L["platforms"] along the route or the back path, not a Vienna-type one (boarding from the
      sidewalk across a lane: that sidewalk follows its street).
    - Its band: between its ends along its path, on its side, up to PLATFORM_BAND from the path's axis.
    - Its plane: over the rail top beside each corner, the height at the axis and one crossfall, fitted to the band's
      own corners (the survey's and the raster's reading); the crossfall held to PLATFORM_CROSS. No one height holds
      for every stop: it varies between stops and stop styles (maintainer). The plane lies at the
      top of the corners it fits (PLATFORM_TOP), not at their middle: at their middle Motol's platform B (line 9
      s 25524-25592, an island between the track and Plzeňská) came 0.08 m down at the road's kerb, flush with the
      road, and ground batch B's surfaces check counted new flat kerbs at 23 / 21 / 13 / 5 / 12 platforms. On the
      street surface's cells: 287 / 177 / 201 / 64 / 73 kerb cells under 5 cm before any plane (lines 9, 17, 22, 23,
      37), 1,151 / 1,218 / 680 / 157 / 599 with the middle, 226 / 171 / 31 / 14 / 63 with the top; the platforms'
      edges stand a median 0.11 m over the rail top either way.
    - A corner within PLATFORM_NEAR of the plane takes it; past the band and towards the platform's ends it fades to
      the corner's own height over PLATFORM_FADE. A platform with under PLATFORM_MIN corners, or under half of them
      near its plane, is left.
    - In an area the survey has as a platform (`wide`: its corners) the plane holds right across, up to PLATFORM_WIDE:
      the whole area is the platform, and its corners are its outline's alone, their own heights the survey's few
      points. Hlušičkova's platforms (line 9 s 1334-1402 and s 27076-27144: 68 m, 12 and 14 outline points, the back
      edge 5.5 m from the axis, where the band had faded out) kept the plane at the track and their back edge at
      +0.02 to +0.23 m over the rail top, 0.16 m to 0.05 m under the road's kerb from one point to the next (maintainer,
      2026-11-21, on ground batch B: clean from the track side, bumpy from the road side); IPR has them level
      across, +0.21 and +0.22 m at 0.7 m and 2 m behind the edge.
    - Fitted corners all at one distance from the axis (such a platform's edge alone, PLATFORM_SPREAD) tell no
      crossfall: none is taken.
    - A tile's slice of the city has no route (tools/city_tile.py `platforms`, #715 step 4): each of its platforms
      carries its own track's path and top of rail (`rail`), its ends and side along that."""
    z = np.array(z, float)
    moved = np.zeros(len(z), bool)
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.asarray(ok, bool) & np.isfinite(z)
    wide = np.zeros(len(z), bool) if wide is None else np.asarray(wide, bool)
    h_ = L.get("heights") or {}
    for pf in L.get("platforms") or []:
        own = pf.get("rail")
        if own:
            if pf.get("vienna") is not None:
                continue
            path = np.asarray(own["p"], float)[:, :2]
            zr, zstep = np.array([np.nan if v is None else v for v in own["zs"]], float), float(own["step"])
        else:
            key = {"route": "path", "back": "pathBack"}.get(pf.get("path"))
            if key is None or pf.get("vienna") is not None or key not in L or key not in h_:
                continue
            path = np.asarray(L[key], float)[:, :2]
            zr, zstep = np.asarray(h_[key], float), float(h_["step"])
        if len(path) < 2:
            continue
        line = shapely.LineString(path)
        s0, s1, side = float(pf["s0"]), float(pf["s1"]), float(pf["side"])
        if s1 - s0 < 2 * PLATFORM_FADE:
            continue
        part = shapely.ops.substring(line, max(s0, 0.0), min(s1, line.length))
        bx0, by0, bx1, by1 = part.bounds
        reach = PLATFORM_WIDE + PLATFORM_FADE
        k = np.flatnonzero(ok & (x >= bx0 - reach) & (x <= bx1 + reach) & (y >= by0 - reach) & (y <= by1 + reach))
        if len(k) < PLATFORM_MIN:
            continue
        pts = shapely.points(x[k], y[k])
        s = shapely.line_locate_point(line, pts)
        A = shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(s - 0.5, 0.0)))
        B = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(s + 0.5, line.length)))
        t = B - A
        left = t[:, 0] * (y[k] - A[:, 1]) - t[:, 1] * (x[k] - A[:, 0])
        d = shapely.distance(line, pts)
        reach = np.where(wide[k], PLATFORM_WIDE, PLATFORM_BAND) + PLATFORM_FADE
        on = (s >= s0) & (s <= s1) & (left * side > 0) & (d <= reach)
        k, s, d, reach = k[on], s[on], d[on], reach[on]
        rail = np.interp(s, np.arange(len(zr)) * zstep, zr)
        if not np.isfinite(rail).all():   # (a slice's track without heights there)
            f = np.isfinite(rail)
            k, s, d, reach, rail = k[f], s[f], d[f], reach[f], rail[f]
        core = d <= PLATFORM_BAND
        if core.sum() < PLATFORM_MIN:
            continue
        h = z[k] - rail
        use = core.copy()
        a = b = 0.0
        for _ in range(3):  # (the fit of the corners near it: a ramp's foot or a wall's top in the band is none of it)
            if use.sum() < PLATFORM_MIN:
                break
            b = float(np.clip(np.polyfit(d[use], h[use], 1)[0], -PLATFORM_CROSS, PLATFORM_CROSS)) if np.ptp(d[use]) >= PLATFORM_SPREAD else 0.0
            a = float(np.median(h[use] - b * d[use]))
            use = core & (np.abs(h - (a + b * d)) <= 0.15)
        if use.sum() >= PLATFORM_MIN:
            a = float(np.percentile(h[use] - b * d[use], PLATFORM_TOP))
        near = np.abs(h - (a + b * d)) <= PLATFORM_NEAR
        if use.sum() < PLATFORM_MIN or (core & near).sum() < 0.5 * core.sum():
            continue
        w = np.clip((reach - d) / PLATFORM_FADE, 0, 1) * np.clip(np.minimum(s - s0, s1 - s) / PLATFORM_FADE, 0, 1)
        z[k[near]] += (w * (rail + a + b * d - z[k]))[near]
        moved[k[near & (w > 0)]] = True
        if log:
            log(f"  platform {pf.get('name')} {pf.get('code') or ''}: {a:+.2f} m over the rail top at the axis, crossfall {b * 100:+.1f} %, "
                f"{int(near.sum())} corners")
    return z, moved


def terraces(D, ids, lidar):
    """Which of the lidar-ground areas `ids` are terraces: {id}. A lawn or a yard on the lidar (`g`) has surveyed heights
    on its outline only and lies on the lidar inside (#444). On a raised courtyard the lidar's ground is the ground
    round it: line 37 (7590, 743), six beds whose outlines stand 2.1-3.7 m over IPR's raster inside walls as high; laid
    on the lidar they were pits and their walls blades (#663). A terrace is a level-0 `g` area whose outline stands
    TERRACE or more over the lidar and that touches a wall (wall_like) whose outline does too: it keeps its own
    outline's surface. lidar(x, y): IPR's raster in the line's frame."""
    ids = [i for i in ids if D["areas"][i].get("g") and D["areas"][i].get("l", 0) == 0 and len(D["areas"][i]["r"]) >= 3]
    if not ids:
        return set()
    high = [i for i in ids if (over_lidar(D["areas"][i], lidar) or 0) >= TERRACE]  # (NaN: not over)
    if not high:
        return set()
    walls = []
    for a in D["areas"]:
        if a.get("l", 0) != 0 or len(a["r"]) < 3 or not wall_like(a):
            continue
        walls.append(a)
    if not walls:
        return set()
    polys = shapely.polygons([shapely.LinearRing([q[:2] for q in a["r"]]) for a in walls])
    tree = shapely.STRtree(polys)
    over = {}
    out = set()
    for i in high:
        g = shapely.Polygon([q[:2] for q in D["areas"][i]["r"]])
        for k in tree.query(g, predicate="dwithin", distance=0.05).tolist():
            if k not in over:
                over[k] = over_lidar(walls[k], lidar)
            if over[k] >= TERRACE:
                out.add(i)
                break
    return out


TERRACE_SHARE = 0.25  # of a footpath's outline points TERRACE over the lidar: it runs onto the terrace it touches


def beside(D, ids, raised, lidar):
    """Which of the areas `ids` touch one of the areas `raised` and stand on it: {id}, those with TERRACE_SHARE of their
    outline's points TERRACE or more over the lidar. A footpath between a raised courtyard's beds (line 37, sidewalk
    2962: 30 % of its points) has their heights in its outline; on the street surface, which reads the lidar, it ran
    in a trench 2-3 m under them (#663). A street's sidewalk along a terrace's foot touches it too and stays on the
    street surface: 2-3 a line, up to 2.3 ha, none of their points over."""
    if not raised or not ids:
        return set()
    R = sorted(raised)
    tree = shapely.STRtree(shapely.polygons([shapely.LinearRing([q[:2] for q in D["areas"][i]["r"]]) for i in R]))
    out = set()
    for i in ids:
        r = D["areas"][i]["r"]
        if len(r) < 3 or not len(tree.query(shapely.Polygon([q[:2] for q in r]), predicate="dwithin", distance=0.05)):
            continue
        P = np.array([q[:3] for q in r if q[2] is not None], float)
        if len(P):
            d = P[:, 2] - np.asarray(lidar(P[:, 0], P[:, 1]), float)
            if np.isfinite(d).any() and (d[np.isfinite(d)] >= TERRACE).mean() >= TERRACE_SHARE:
                out.add(i)
    return out


BEND = ("median", "island", "parking", "cycle")  # (survey classes whose long edges follow the lidar's shape: bent, #638)
BEND_LONG = 10.0  # m: an outline edge between two surveyed points this long or longer is bent
BEND_STEP = 2.5  # m between the points laid along it
BEND_MOST = 0.5  # m: the lidar off its own chord along the edge; further is no vertical curve (a wall's foot, a bank)
BEND_JUMP = 0.15  # m between two neighbouring points' offsets: more is a step the edge crosses, no curve
BEND_LEAST = 0.08  # m: an edge whose curve leaves the chord by less stays straight (the lidar's noise at a kerb: 0.05 m)


def bent(ring, lidar):
    """A survey ring ([[x, y, z], ...]) with its long edges following the lidar's shape: (the ring, the edges bent).
    The survey has an area's heights at its outline's points only, and a kerb along a street may run 10-60 m between
    two of them. Triangulated, such an edge is a chord, while the street beside it (the generated surface, the beds)
    follows the lidar over a crest or through a dip: Mariánské hradby, lines 22 and 23 (-1040, 920), the median between
    the two tracks, area 509, its south edge 27.6 m from 243.92 to 242.35 m over the hill's crest: the chord 0.25 m
    under the lidar's curve at 9 m, the median 0.17-0.22 m under the upper track's bed beside it for 28 m (13 sunk
    kerb samples, ground batch E, #757).
    An edge of BEND_LONG or more between two surveyed points gets a point every BEND_STEP at the chord's height plus a
    curve: the lidar's offsets from its own chord (read at the edge's two ends and every BEND_STEP between), fitted by
    t (1 - t) (a + b t) along the edge, a crest, a dip or one of each, nothing at the ends. The surveyed heights stay,
    the lidar gives the shape between them, and what it reads at a kerb (its top and foot in one cell, 0.05 m of noise
    along a kerb) cancels in the difference and in the fit. Not where the lidar leaves its chord by over BEND_MOST or
    two neighbouring offsets differ by over BEND_JUMP (the edge runs along a wall's foot or crosses a step: no curve),
    nor where the curve leaves the chord by under BEND_LEAST (half the five lines' long edges, by a median 0.05 m: the
    noise)."""
    out, n = [], 0
    for p, q in zip(ring, list(ring[1:]) + list(ring[:1])):
        out.append(p)
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < BEND_LONG or p[2] is None or q[2] is None:
            continue
        k = int(math.ceil(L / BEND_STEP))
        t = np.arange(k + 1) / k
        g = np.asarray(lidar(p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])), float)
        if not np.isfinite(g).all():
            continue
        sag = g - (g[0] + t * (g[-1] - g[0]))
        if np.abs(sag).max() > BEND_MOST or np.abs(np.diff(sag)).max() > BEND_JUMP:
            continue
        w = t * (1 - t)
        B = np.column_stack([w, w * t])
        sag = B @ np.linalg.lstsq(B, sag, rcond=None)[0]
        if np.abs(sag).max() < BEND_LEAST:
            continue
        n += 1
        out += [[p[0] + u * (q[0] - p[0]), p[1] + u * (q[1] - p[1]), p[2] + u * (q[2] - p[2]) + s]
                for u, s in zip(t[1:-1].tolist(), sag[1:-1].tolist())]
    return out, n


class SurveySurface:
    """Each survey area's own surface: its outline's heights, triangulated (the page's DtmSurface); a stairs area that is
    one flight, its plane (flight()); one that is not, on the stairs' own heights where `stairs` (StairsHeights) is given.
    lidar(x, y): the BEND classes' long edges follow its shape between their surveyed points (bent; `bends` counts them)."""

    def __init__(self, D, areas, stairs=None, lidar=None):
        self.tris, self.area, self.flights, self.bends = [], [], {}, 0
        self.levels = {}   # (the stairs on the lidar's flight, level_flight: their survey outline, [[x, y, z]])
        for i in sorted(set(areas)):
            a = D["areas"][i]
            if lidar is not None and a["c"] in BEND and a.get("l", 0) == 0:
                r, nb = bent(a["r"], lidar)
                hs = [bent(h, lidar) for h in a.get("h", [])]
                if nb or any(m for _, m in hs):
                    a = {**a, "r": r, "h": [h for h, _ in hs]}
                    self.bends += nb + sum(m for _, m in hs)
            if a["c"] == "stairs":
                own = a
                a, f, level = stairs_flight(a, stairs)
                if level or isinstance(f, FlightProfile):
                    # (its outline on the flight too, so its triangles are the flight's; its own kept for its corners
                    # that stand apart from the ground beside, LEVEL_APART)
                    self.levels[i] = [q[:3] for q in own["r"]]
                    a = {**a, "r": on_plane(a["r"], f), "h": [on_plane(h, f) for h in a.get("h", [])]}
                if f is not None:
                    self.flights[i] = f
            if any(q[2] is None for q in a["r"]):
                continue
            g = shapely.Polygon([tuple(q) for q in a["r"]],
                                [[tuple(q) for q in h] for h in a.get("h", []) if len(h) >= 3 and all(p[2] is not None for p in h)])
            if not g.is_valid:
                g = shapely.make_valid(g)
            # Each triangle is a closed four-point ring. Keep its three corners in GEOS order.
            xyz = shapely.get_coordinates(shapely.constrained_delaunay_triangles(g), include_z=True)
            tris = xyz.reshape(-1, 4, 3)[:, :3]
            tris = tris[np.isfinite(tris).all(axis=(1, 2))]
            if len(tris):
                self.tris.append(tris)
                self.area.extend([i] * len(tris))
        self.tris = np.concatenate(self.tris) if self.tris else np.empty((0, 3, 3))
        self.area = np.asarray(self.area, int)
        self.polys = shapely.polygons(self.tris[:, [0, 1, 2, 0], :2]) if len(self.tris) else None
        self.tree = shapely.STRtree(self.polys) if len(self.tris) else None
        self.missed = 0  # (points given the nearest triangle's surface: at()'s count, for the build's log)

    def at(self, area, x, y):
        """Heights of points of one area (NaN where none of its triangles holds them)."""
        out = np.full(len(x), np.nan)
        if area in self.flights:
            return flight_at(self.flights[area], x, y)
        if self.tree is None or not len(x):
            return out
        pi, ti = self.tree.query(shapely.points(x, y), predicate="intersects")
        ok = self.area[ti] == area
        pi, ti = pi[ok], ti[ok]
        z = plane(self.tris[ti], x[pi], y[pi])
        out[pi] = z
        miss = np.flatnonzero(np.isnan(out))
        if len(miss):
            # (on the outline, a hair outside every triangle: the area's nearest triangle's surface at its nearest point
            # to it. The nearest vertex's height, as it was, is another place's on a long edge: the median between
            # Bělohorská's tracks (line 22, area 3968: 2.7 m across, its north edge 44 m between two points at 300.35
            # and 298.20 m) had the edge's lattice points at 300.35, 299.50, 299.25, 297.95 and 297.95 m, the first
            # 1.2 m over the street and the last two 0.6-0.8 m under it, #548)
            # Triangles were appended in area order. Avoid scanning the whole block for each outline.
            k = np.arange(self.area.searchsorted(area), self.area.searchsorted(area, side="right"))
            if len(k):
                pts = shapely.points(x[miss], y[miss])
                qi, j = ties.nearest(shapely.STRtree(self.polys[k]), ties.by_place(self.polys[k]), pts)
                near = shapely.get_coordinates(shapely.shortest_line(pts[qi], self.polys[k[j]]))[1::2]
                out[miss[qi]] = plane(self.tris[k[j]], near[:, 0], near[:, 1])
                self.missed += len(qi)
        return out

    def low(self, area, x, y):
        """The lowest corner of the triangles of one area that hold each point or touch it: of the survey's own points
        round it (NaN where none does)."""
        out = np.full(len(x), np.inf)
        if self.tree is not None and len(x):
            pi, ti = self.tree.query(shapely.points(x, y), predicate="dwithin", distance=0.02)
            ok = self.area[ti] == area
            np.minimum.at(out, pi[ok], self.tris[ti[ok]][:, :, 2].min(axis=1))
        return np.where(np.isfinite(out), out, np.nan)


def off_cuts(px, py, tx, ty, cuts, step=None):
    """Where points on the cuts (weirs, dams, lock gates) are seen from: `step` m (WATER_NUDGE) off the cut's segment
    nearest each, square to it, on the side of (tx, ty) (the point's triangle's centre). At a cut's bend, where two
    segments are as near (to WATER_BEND), the one nearer the triangle's centre says the side: from the other's line drawn
    on past the bend the centre may lie across. With OSM's nodes on the ground's own 1 mm (#1618) every bend is such a
    tie, and the water below Šítkov weir (line 17, -993, -1087) took the level over it, 1.5 m up on 239 m2."""
    step = WATER_NUDGE if step is None else step
    S = []
    for part in shapely.get_parts(cuts):
        if part.geom_type == "LineString":
            c = shapely.get_coordinates(part)
            S += list(zip(c[:-1], c[1:]))
    if not S:
        return px, py
    S = np.asarray(S, float)
    lines, pts = shapely.linestrings(S), shapely.points(px, py)
    tree = shapely.STRtree(lines)
    (qi, _), d = tree.query_nearest(pts, all_matches=False, return_distance=True)
    near = np.zeros(len(px))
    near[qi] = d
    qi, j = tree.query(pts, predicate="dwithin", distance=near + WATER_BEND)
    o = np.lexsort((ties.segments(S[:, 0], S[:, 1])[j], np.round(shapely.distance(shapely.points(tx, ty)[qi], lines[j]), 6), qi))
    seg = np.empty(len(px), int)
    seg[qi[o][::-1]] = j[o][::-1]  # (the first of each point's stays)
    t = S[seg, 1] - S[seg, 0]
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-12)[:, None]
    nrm = np.column_stack([-t[:, 1], t[:, 0]])
    s = np.sign((np.column_stack([tx - px, ty - py]) * nrm).sum(1))
    s[s == 0] = 1.0
    return px + s * nrm[:, 0] * step, py + s * nrm[:, 1] * step


def lowered_kerbs(D):
    """tools/kerbs.py's lowered stretches (#303) in the survey's provenance: ((n, 3) x, y, height over the road; the
    stretch's width; its ramps' grade). A stretch at a kerb=raised node (no height) is none."""
    k = ((((D.get("provenance") or {}).get("lists") or {}).get("areas") or {}).get("checks") or {}).get("kerbs") or {}
    lo = k.get("lowered") or {}
    rule = lo.get("rule") or {}
    st = [(s["x"], s["y"], s["h"]) for s in lo.get("stretches") or [] if s.get("h") is not None and s.get("c") in LOWERED]
    return np.array(st, float).reshape(-1, 3), float(rule.get("width", 4.0)), float(rule.get("ramp", 0.125))


def lowered_heights(px, py, z, zroad, low, width, ramp):
    """Kerb corners' heights at the lowered stretches `low` ((n, 3): x, y, height over the road): within width / 2 of a
    stretch the road's plus its height, rising at `ramp` along the kerb back to the plain kerb (z, as it was), the
    lowest a stretch gives (tools/kerbs.py lowered_stretches' rule)."""
    from scipy.spatial import cKDTree
    out = np.asarray(z, float).copy()
    if not len(low) or not len(px):
        return out
    reach = width / 2 + 0.5 / ramp  # (no kerb rises 0.5 m)
    tree = cKDTree(low[:, :2])
    for i, near in enumerate(tree.query_ball_point(np.column_stack([px, py]), reach)):
        for k in near:
            d = math.hypot(px[i] - low[k, 0], py[i] - low[k, 1])
            out[i] = min(out[i], zroad[i] + low[k, 2] + max(0.0, d - width / 2) * ramp)
    return out


def free(g):
    """g with no grid of its own, its vertices where they are. A piece is on the mm grid (ground_partition.on_grid)
    and GEOS keeps that grid with it: a line cut by such a piece comes out with points the cut adds along it, and
    where they fall goes by the whole piece, its far parts too. Of 1,477 lines 12 m long cut by an area 1.2 km long,
    33 came out another way once the area was cut by a box 100 m from the nearest of them, up to 4 cm apart; without
    the grid, and on the µm (on_um), none (tools/test_ground_mesh.py). A piece reaching past the build's box is cut by
    it, so a row across the beds or a lattice line could end by the box (#715)."""
    return shapely.set_precision(g, 0.0)


def on_um(g):
    """g with its coordinates on the µm. A lattice line ends where it crosses a piece's outline, and that point goes to
    the mm when the faces are noded (tile_faces). GEOS cuts a line as long as the piece's bounds, and a piece reaching
    past the build's box is cut by it: the crossing's last bits went by the box, and one half a mm between two grid
    points went to either. Of the lines' 558 tiles five had such a vertex 1 mm apart from 200 m round the tile and
    from a ring of tiles (e-1486_n-2081: (453.256, 75.0) or (453.257, 75.0) from the tile's corner, #715). On the µm
    first the bits are gone, as the pieces' own are (ground_partition.on_grid)."""
    return shapely.transform(g, lambda c: np.round(c, 6))


def lattice(g, step=None):
    """Lines every `step` m (SURVEY_LATTICE) in x and in y on the tiles' grid (S-JTSK, geo.on_grid), inside g (None when
    none crosses it), their ends on the µm (on_um)."""
    step = step or SURVEY_LATTICE
    g = free(g)
    x0, y0, x1, y1 = g.bounds
    xs = np.arange(on_grid(x0, step, 0), x1, step)
    ys = np.arange(on_grid(y0, step, 1), y1, step)
    segs = [((x, y0 - 1), (x, y1 + 1)) for x in xs.tolist()] + [((x0 - 1, y), (x1 + 1, y)) for y in ys.tolist()]
    if not segs:
        return None
    return on_um(shapely.intersection(shapely.multilinestrings(segs), g))


LATTICE_FINE = 1.0  # m: a lattice cell its surface bends in is cut to this
LATTICE_BEND = 0.50  # m: a surface this far off the plane through its lattice cell bends in it (a road's crown over a
# 5 m cell is 3 cm off; a wall the survey has no area for crosses a cell by metres)


def bends(g, at, step=None, fine=LATTICE_FINE, tol=LATTICE_BEND):
    """Lines every `fine` m, on the tiles' grid, inside the lattice cells of g in which the surface at(x, y) leaves the
    plane through its samples there by more than tol (None when none does). The mesh reads a surface at its corners
    only: a wall between level grounds that the survey has no area for (Rašínovo nábřeží, line 17 (-743, -1421): the
    sidewalk level to the quay wall's top, 8 m over the lower quay) crossed a 5 m cell as one straight slope from the
    kerb down, #697."""
    step = step or SURVEY_LATTICE
    g = free(g)
    x0, y0, x1, y1 = g.bounds
    gx, gy = on_grid(x0, step, 0) - step, on_grid(y0, step, 1) - step
    nx, ny = int(math.ceil((x1 - gx) / step)), int(math.ceil((y1 - gy) / step))
    if nx < 1 or ny < 1:
        return None
    h = fine / 2
    m = int(round(step / h))
    # (samples at the cells' insides: half a sample in from their edges, so each belongs to one cell)
    X, Y = np.meshgrid(gx + (np.arange(nx * m) + 0.5) * h, gy + (np.arange(ny * m) + 0.5) * h)
    shapely.prepare(g)
    ok = shapely.contains_xy(g, X.ravel(), Y.ravel())
    if not ok.any():
        return None
    Z = np.full(X.size, np.nan)
    Z[ok] = at(X.ravel()[ok], Y.ravel()[ok])
    Z = Z.reshape(ny, m, nx, m).transpose(0, 2, 1, 3).reshape(ny, nx, m * m)
    Xc = X.reshape(ny, m, nx, m).transpose(0, 2, 1, 3).reshape(ny, nx, m * m)
    Yc = Y.reshape(ny, m, nx, m).transpose(0, 2, 1, 3).reshape(ny, nx, m * m)
    segs = []
    for j, i in zip(*np.nonzero(np.isfinite(Z).sum(2) >= 4)):
        z = Z[j, i]
        f = np.isfinite(z)
        A = np.column_stack([Xc[j, i][f], Yc[j, i][f], np.ones(int(f.sum()))])
        coef = np.linalg.lstsq(A, z[f], rcond=None)[0]
        if np.abs(A @ coef - z[f]).max() <= tol:
            continue
        cx, cy = gx + i * step, gy + j * step
        for k in range(1, int(round(step / fine))):
            segs.append(((cx + k * fine, cy), (cx + k * fine, cy + step)))
            segs.append(((cx, cy + k * fine), (cx + step, cy + k * fine)))
    if not segs:
        return None
    return on_um(shapely.intersection(shapely.multilinestrings(segs), g))


BED_OVER = 2.0  # m: a survey area this far under the bed over it in plan is under a structure, not on the bed (#761; the
# troughs beside a bed, #548, are under 1 m)
WALL_HOLD = 1.5  # m: a corner this near a wall's line stands at the level of its side (IPR's raster smears a step this
# far, street_profile.SW_KERB_SMEAR; the street surface and the city mesh carry the smear)


ABUT_AHEAD = (2.5, 3.0, 3.5, 4.0)  # m past a bed's end: where the lidar is read for the ground a deck leaves (wall_lines.FIT)
ABUT_BACK = 4.0  # m back from a bed's end: the abutment's face is looked for this far under an overhanging bed
ABUT_STEP = 0.25  # m between the lidar's readings back from the end
ABUT_SNAP = 1.5  # m along the track: a wing wall's point this near the face is the face's end (the raster's smear)
ABUT_WING = 8.0  # m: an abutment's line reaches this far either side of the track for a surveyed wing wall
ABUT_JOIN = 6.0  # m: bed ends this near each other are one abutment (a double track's two)


def paths_of(L):
    """The paths the route's rules read, [(line, track or None)]: a line's route; for a tile's slice of the city, which
    has no route (tools/city_tile.py, #715 step 4), every track by its own points, its spans and tunnels runs along it
    and its heights its own."""
    p = L.get("path") or []
    if len(p) > 1:
        return [(shapely.LineString(np.asarray(p, float)[:, :2]), None)]
    return [(shapely.LineString(np.asarray(t["p"], float)[:, :2]), t) for t in L.get("tracks") or [] if len(t.get("p") or []) > 1]


def runs_of(L, key):
    """A line's runs along its route ([(a, b)]: `spans` (else `bridges`), `tunnels`), or a slice's along each track
    ([(a, b, k)], k the track's place in paths_of)."""
    if len(L.get("path") or []) > 1:
        v = L.get(key) or (L.get("bridges") if key == "spans" else None) or []
        return [(float(r[0]), float(r[1])) for r in v]
    return [(float(r[0]), float(r[1]), k) for k, (_, t) in enumerate(paths_of(L)) for r in t.get(key) or []]


def _run(r):
    """(a, b, k) of a run of runs_of: a line's is on its route, path 0."""
    return (r[0], r[1], r[2] if len(r) > 2 else 0)


def span_decks(L):
    """The line's bridges in plan: its route's spans and the tracks marked as a bridge's, BRIDGE_NEAR either side (one
    polygon; None where it has none). A slice's: each track's own spans."""
    paths = paths_of(L)
    spans = [shapely.ops.substring(paths[k][0], a, b) for a, b, k in map(_run, runs_of(L, "spans")) if k < len(paths)]
    spans += [shapely.LineString([p[:2] for p in t["p"]]) for t in L.get("tracks") or [] if t.get("b") and len(t.get("p") or []) > 1]
    if not spans:
        return None
    return shapely.union_all(shapely.buffer(np.asarray(spans, dtype=object), BRIDGE_NEAR, cap_style="flat"))


TUNNEL_ROCK = 8.0  # m: the lidar this far over the rails on average along a tunnel of the route: through rock (src/terrain.js rockTunnels)
TUNNEL_OUT = 0.5  # m: the page's hole in the terrain begins this far before the tunnel (src/world.js inTunnel)
TUNNEL_ACROSS = 8.5  # m either side of the route: the vault's half width (src/world.js TUN_W)
TUNNEL_OVER = 0.5  # m: a survey corner in a rock tunnel's corridor this far over the rails stands on the hill, not the floor


def rail_top(L, s, k=0):
    """The top of rail at distances s along the route (data/lineN.json heights: every `step` m), or along a slice's
    track k (paths_of: its `zs` every `step` m, NaN where it has none)."""
    if len(L.get("path") or []) > 1:
        h = L["heights"]
        z = np.asarray(h["path"], float)
        return np.interp(np.asarray(s, float), np.arange(len(z)) * float(h["step"]), z)
    t = paths_of(L)[k][1]
    z = np.array([np.nan if v is None else v for v in t["zs"]], float)
    return np.interp(np.asarray(s, float), np.arange(len(z)) * float(t.get("step") or (L.get("heights") or {}).get("step") or 2.0), z)


def rock_tunnels(L, lidar):
    """The route's tunnels through rock, as the page judges them (src/terrain.js rockTunnels, there on the 10 m terrain
    grid): [(a, b)] of L["tunnels"] with the lidar TUNNEL_ROCK or more over the rails on average, every 4 m along. A
    slice's: [(a, b, k)] of each track's tunnels."""
    paths = paths_of(L)
    if not paths or (paths[0][1] is None and "heights" not in L):
        return []
    out = []
    for r in runs_of(L, "tunnels"):
        a, b, k = _run(r)
        if k >= len(paths):
            continue
        ss = np.arange(float(a), float(b) + 1e-9, 4.0)
        pts = shapely.get_coordinates(shapely.line_interpolate_point(paths[k][0], ss))
        over = np.asarray(lidar(pts[:, 0], pts[:, 1]), float) - rail_top(L, ss, k)
        with np.errstate(invalid="ignore"):
            if len(ss) and np.isfinite(over).any() and np.nanmean(over) > TUNNEL_ROCK:
                out.append(tuple(r))
    return out


def in_the_rock(L, rock, x, y):
    """(Which points lie in a rock tunnel's corridor: within TUNNEL_ACROSS of the route between TUNNEL_OUT before its
    start and after its end; the top of rail beside each, NaN for the others)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    inside, rail = np.zeros(len(x), bool), np.full(len(x), np.nan)
    if not rock or not len(x):
        return inside, rail
    paths = paths_of(L)
    for r in rock:
        a, b, kk = _run(r)
        route = paths[kk][0]
        part = shapely.ops.substring(route, max(a - TUNNEL_OUT, 0.0), min(b + TUNNEL_OUT, route.length))
        x0, y0, x1, y1 = part.bounds
        k = np.flatnonzero((x >= x0 - TUNNEL_ACROSS) & (x <= x1 + TUNNEL_ACROSS) & (y >= y0 - TUNNEL_ACROSS) & (y <= y1 + TUNNEL_ACROSS))
        if not len(k):
            continue
        pts = shapely.points(x[k], y[k])
        s_ = shapely.line_locate_point(route, pts)
        ok = (shapely.distance(route, pts) < TUNNEL_ACROSS) & (s_ > a - TUNNEL_OUT) & (s_ < b + TUNNEL_OUT)
        inside[k[ok]] = True
        rail[k[ok]] = rail_top(L, s_[ok], kk)
    return inside, rail


PORTAL_REACH = 15.0  # m past a rock tunnel's corridor, along the route and across it: a portal's wing walls


def portal_masonry(L, rock, inside, rail, x, y, z, area, is_wall):
    """in_the_rock's (inside, rail) with a portal's own masonry added: every corner, within PORTAL_REACH of a rock
    tunnel's corridor, of a wall-like survey area (is_wall(its id), `area` per corner) that stands TUNNEL_OVER or more
    over the rails at a corner inside the corridor. The survey has the Vyšehrad tunnel's north gate as one strip
    0.64 m across (line 17, area 1237): the arch's line across the road and track, and the wing wall along the
    sidewalk as a sliver from the pier, 197.22 m at s 11424.8, to a point on the ground 12 m on (193.15 m). Stood up
    as a wall its top fell with that line: seen from inside the tunnel a grey cone 4 m tall by the road. A gate is no
    ground, and nothing draws the portal's masonry yet: the whole strip lies at the rails' level (#771)."""
    x, y, z = np.asarray(x, float), np.asarray(y, float), np.asarray(z, float)
    area = np.asarray(area)
    with np.errstate(invalid="ignore"):
        high = inside & (z - rail >= TUNNEL_OVER)
    ids = [a for a in np.unique(area[high]).tolist() if is_wall(a)]
    more = np.isin(area, ids) & ~inside
    if not more.any():
        return inside, rail
    k = np.flatnonzero(more)
    paths = paths_of(L)
    pts = shapely.points(x[k], y[k])
    inside, rail = inside.copy(), rail.copy()
    for kk in sorted({_run(r)[2] for r in rock}):   # (a line: its route alone)
        route = paths[kk][0]
        s_ = shapely.line_locate_point(route, pts)
        near = shapely.distance(route, pts) < TUNNEL_ACROSS + PORTAL_REACH
        by = np.zeros(len(k), bool)
        for r in rock:
            a, b, k2 = _run(r)
            if k2 == kk:
                by |= (s_ > a - TUNNEL_OUT - PORTAL_REACH) & (s_ < b + TUNNEL_OUT + PORTAL_REACH)
        sel = near & by & ~inside[k]
        inside[k[sel]] = True
        rail[k[sel]] = rail_top(L, s_[sel], kk)
    return inside, rail


def off_the_hill(z, rail):
    """(Heights z of survey corners in a rock tunnel's corridor with those TUNNEL_OVER or more over the rails beside
    them set to the rails' level, which ones). The lidar there is the hill over the tunnel, and the street surface and a
    wall's outline at the mouth rise with it: in the Vyšehrad tunnel's south mouth (line 17 s 11388.8, 1.9 m beside the
    axis) the survey's road stood 4.3 m over the track, a dark spike in the portal; the page leaves out only the terrain
    there (src/groundDraw.js attachGround), #771."""
    z, rail = np.asarray(z, float), np.asarray(rail, float)
    with np.errstate(invalid="ignore"):
        high = z - rail >= TUNNEL_OVER
    return np.where(high, rail, z), high


def tubes_of(L):
    """A slice's tunnels the ground agrees with (its `tubes`: tools/city_tile.py tubes, tools/tile_tunnels.py, #1152):
    a `square` tube built in a cut and covered under the street, and a `round` one driven through a hill (the Vysehrad
    tunnel). The ground over one is the street's or the hill's, never its floor's nor a track's bed
    (ground_partition.bed_pieces); before each mouth it lies at the rails'; and the mouth stands open in the step between
    the two (tube_ground, the mouths' faces left out of the steps' walls). Before, a round one kept only the rock
    tunnel's rules, which read a corridor and not a tube, and the hill's raster closed its mouths: 3.8 m of the Vysehrad
    tunnel's track had ground under its vault (tile_tunnels.measure). Its survey corners round it keep those rules too
    (off_tubes)."""
    return list(L.get("tubes") or [])


TUBE_NEAR = 3.0  # m: a tunnel run whose middle lies this near a tube's outline is that tube's


def off_tubes(L, runs, tubes):
    """The tunnel runs (runs_of) that are no tube's: a tube's ground is tube_ground's, not the rock tunnel's nor the
    covered tram area's. Under Barrandov's roundabout (the city's edges 229, 230, 94 m with the lidar 8.5-11 m over the
    rails) the rock tunnel's rule laid the street's corners at the rails' level 8.5 m either side: a trench where the
    roundabout is (4,573 corners of tile e-1493_n-2097). A `round` tube's runs stay the rock tunnel's: its corridor's
    survey corners at the rails' level (the road up to the mouths, the north gate's strip: portal_masonry), and
    tube_ground then sets the ground over the tube and before its mouths."""
    tubes = [p for p in tubes if p.shape == "square"]
    if not tubes or not runs:
        return runs
    paths = paths_of(L)
    area = shapely.union_all([p.outline() for p in tubes]).buffer(TUBE_NEAR)
    out = []
    for r in runs:
        a, b, k = _run(r)
        mid = paths[k][0].interpolate((a + b) / 2) if k < len(paths) else None
        if mid is None or not area.contains(mid):
            out.append(r)
    return out


BESIDE_REACH = 10.0  # m either side of a round tube: beside it, between its mouths, the ground is the hill's


def beside_tubes(tubes):
    """The ground beside the `round` tubes between their two mouths' planes, BESIDE_REACH m either side, less the tubes'
    outlines: inside the hill (one polygon, or None). A survey area there is no street at the rails' level, whatever the
    rock tunnel's corridor says: the grass strip by the Vysehrad tunnel's south mouth (area 6894) reaches 2 m past it into
    the hill, and laid at the rails' level its step to the hill over the vault stood in the vault's east wall, a green
    band inside the mouth. Its faces keep the heights they had (in_rock leaves them, by their middles)."""
    out = []
    for p in tubes:
        if p.shape != "round":
            continue
        n = len(p.A.p)
        ring = [p.A.at(i, float(p.hi[i]) + BESIDE_REACH, 0)[:2] for i in range(n)] + \
               [p.A.at(i, float(p.lo[i]) - BESIDE_REACH, 0)[:2] for i in reversed(range(n))]
        q = shapely.Polygon(ring)
        q = q if q.is_valid else q.buffer(0)
        out.append(q.difference(p.outline()))
    return shapely.union_all(out) if out else None


MOUTH_ON = 0.005  # m: a corner this near a tube's mouth line is on it


def tube_ground(tubes, cx, cy, zc, hill=None):
    """(The corners' heights with the tubes' ground, the corners raised, the corners lowered, which corners over a tube
    lie on a mouth's line.) Those stand apart from the ground before the mouth in the weld, as a wall's top from its foot
    (weld's `apart`): welded with it, a corner shared by the tram's area either side of the line took one side's height,
    and its faces stood in the mouth from the rails to the roof's slab (Barrandov's east tunnel's east mouth: 18 such
    faces of the tram's area, and the bed's corners at the middle of the two, 3.1 m). A face whose middle lies in
    a tube's outline stands over the tube: a corner of it lower than the tube's roof and its slab (the tube's `top` at the
    ring nearest, tile_tunnels.ROOF_UNDER over it) lies there; the survey's and the lidar's ground slope down into a
    mouth over the last metres (Barrandov's west tunnel, edge 229: 0.6 m over the rails at s 644, 7.1 m at s 650). A face
    in the ground before a mouth (Plan.approaches: the tube's width, tile_tunnels.APPROACH m out) lies at the rails'
    level where it stood TUNNEL_OVER or more over them: OSM's portal, which the orthophoto bears out within 2 m at both
    ends of that tunnel, is not the survey's step (s 797.8 against 803.5 at its east end), and the rails ran 6 m under the
    ground between them. Before a `round` tube's mouth (a cut into the hill, its sides held by the portal's wing walls,
    tile_tunnels.wing_lines) the corners of the ground before it on its sides and beside the mouth stand apart too: the
    hill beside steps at the wall, and does not slope down across it to the rails. Over a round tube and beside it
    between its mouths (beside_tubes) the ground is no lower than the hill's (hill(xs, ys): IPR's raster): a survey area
    that reaches past a mouth into the hill keeps its own low heights, and by the Vysehrad tunnel's south mouth the grass
    strip's (area 6894, 2 m in) stood in a slot 13 m deep in the hill, its step painted green inside the vault. Corners in
    threes, a face's."""
    import tile_tunnels
    mx, my = cx.reshape(-1, 3).mean(1), cy.reshape(-1, 3).mean(1)
    z = np.array(zc, float)
    inside = [np.repeat(shapely.contains_xy(p.outline(), mx, my), 3) for p in tubes]
    in_any = np.logical_or.reduce(inside) if inside else np.zeros(len(z), bool)
    n_up = n_down = 0
    apart = np.zeros(len(z), bool)
    for p, c in zip(tubes, inside):
        k = np.flatnonzero(c)
        if len(k):
            rail, i = p.rail(cx[k], cy[k])
            need = rail + p.top[i] + tile_tunnels.ROOF_UNDER
            if p.shape == "round" and hill is not None:
                h = np.asarray(hill(cx[k], cy[k]), float)
                need = np.where(np.isfinite(h), np.maximum(need, h), need)
            low = ~(z[k] >= need)
            z[k[low]] = need[low]
            n_up += int(low.sum())
            mouths = shapely.union_all([shapely.LineString(q) for q in p.mouths()])
            apart[k] = shapely.distance(mouths, shapely.points(cx[k], cy[k])) <= MOUTH_ON
        sides = shapely.union_all([shapely.LineString(q) for q in tile_tunnels.wing_lines(p)]) if p.shape == "round" else None
        for ap in p.approaches():
            k = np.flatnonzero(np.repeat(shapely.contains_xy(ap, mx, my), 3) & ~in_any)
            if len(k):
                rail, _ = p.rail(cx[k], cy[k])
                high = z[k] - rail >= TUNNEL_OVER
                z[k[high]] = rail[high]
                n_down += int(high.sum())
                if sides is not None:
                    apart[k] |= shapely.distance(sides, shapely.points(cx[k], cy[k])) <= MOUTH_ON
    side = beside_tubes(tubes) if hill is not None else None
    if side is not None:
        k = np.flatnonzero(np.repeat(shapely.contains_xy(side, mx, my), 3) & ~in_any)
        if len(k):
            h = np.asarray(hill(cx[k], cy[k]), float)
            low = np.isfinite(h) & ~(z[k] >= h)
            z[k[low]] = h[low]
            n_up += int(low.sum())
    return z, n_up, n_down, apart


def bed_ends(tracks, outline, box=None):
    """Where a drawn track's line leaves the beds' outline on the ground: (n, 4) of (x, y, the track's unit direction
    out of the outline)."""
    ends = []
    if outline.is_empty:
        return np.zeros((0, 4))
    ring = outline.boundary
    shapely.prepare(outline)
    for tr in tracks:
        tr = np.asarray(tr, float)[:, :2]
        if len(tr) < 2:
            continue
        line = shapely.LineString(tr)
        if box is not None and not line.intersects(shapely.box(*box)):
            continue
        for h in shapely.get_parts(shapely.intersection(line, ring)).tolist():
            if h.geom_type != "Point" or (box is not None and not shapely.box(*box).contains(h)):
                continue
            d = line.project(h)
            a, b = line.interpolate(max(d - 0.5, 0)), line.interpolate(min(d + 0.5, line.length))
            t = np.array([b.x - a.x, b.y - a.y])
            n = np.hypot(*t)
            if n < 1e-6:
                continue
            t /= n
            for sgn in (1.0, -1.0):  # (the direction that leaves the outline)
                if not shapely.contains_xy(outline, h.x + sgn * t[0] * 0.6, h.y + sgn * t[1] * 0.6) and \
                        shapely.contains_xy(outline, h.x - sgn * t[0] * 0.6, h.y - sgn * t[1] * 0.6):
                    ends.append((h.x, h.y, sgn * t[0], sgn * t[1]))
    return np.array(ends, float).reshape(-1, 4)


def abutments(tracks, outline, bed_at, lidar, wall_lines_, box=None, log=None, decks=None):
    """The lines across a structure where a track's bed ends high over the ground: [(2, 3) arrays, z NaN], for the wall
    lines (wall_lines.of_lines reads their two sides). The survey has an abutment's wing walls along the ramp as wall
    lines and stops where the deck lands: at the Modřany viaduct (line 17 (-2393, -9247)) the ramp's side strips fell
    4.5 m in their last metre, the lidar's smear of the abutment's face (#763).
    - A bed's end (bed_ends) is an abutment's where the bed there stands BED_OVER or more over the lidar ABUT_AHEAD
      past it, on one of the line's bridges (`decks`, span_decks). Off them the lidar is no witness: where the beds
      stop for 7.5 m over an underpass the line has no span for (line 17 s 3088, (-1456, -9105)) the survey's tram
      area runs on at level 0, and two abutments' lines there pulled it down to the underpass's floor, a trench
      across the track at each (the rails 3.49 m over the first surface).
    - The face: the bed reaches a deck's end (#594) and overhangs the abutment (Modřany: by 1.3 m). Back from the end
      the lidar rises from the ground the deck leaves to the ramp's top within ABUT_BACK; the face is where it crosses
      the middle of the two. Where it does not rise as a wall's smear does, by wall_lines.SLOPE over a metre (an
      embankment's cone under the deck's end: Krejcárek, line 37 (3954, 380), 0.6 m a metre before and behind the
      bed's end; read as a face it made a wall of 0.8-2 m across the cone, 13 m² of steep faces), the face is the
      bed's end.
    - Ends within ABUT_JOIN are one abutment: its line through the faces' middle, square to the track.
    - Either way the line ends at a surveyed wall line's point within ABUT_SNAP of it along the track and ABUT_WING to
      the side that stands wall_lines.STEP or more over the ground the deck leaves (the wing wall's corner: at
      Modřany the survey's lines turn there by 0.5 m and run on along the street at its level), the nearest to the
      track; else at the first wall line across it; else at the beds' outline.
    tracks: [(n, 2)], outline: the beds' outline, bed_at(x, y) the bed's surface, lidar(x, y), wall_lines_: the survey's
    wall lines [(m, 3)] (wall_lines.source_lines)."""
    import wall_lines
    E = bed_ends(tracks, outline, box)
    if not len(E):
        return []
    ring = outline.boundary
    zb = np.asarray(bed_at(E[:, 0] - E[:, 2] * 0.3, E[:, 1] - E[:, 3] * 0.3), float)
    zg = np.nanmedian(np.stack([np.asarray(lidar(E[:, 0] + E[:, 2] * o, E[:, 1] + E[:, 3] * o), float) for o in ABUT_AHEAD]), 0)
    with np.errstate(invalid="ignore"):
        keep = np.isfinite(zb) & np.isfinite(zg) & (zb - zg >= BED_OVER)
    if decks is not None:
        keep &= shapely.contains_xy(decks, E[:, 0] + E[:, 2], E[:, 1] + E[:, 3])
    E, zg = E[keep], zg[keep]
    if not len(E):
        return []
    # (the face: back from the end, where the lidar crosses the middle between the ground ahead and its top behind)
    back = np.arange(ABUT_STEP, ABUT_BACK + 1e-9, ABUT_STEP)
    Zb = np.stack([np.asarray(lidar(E[:, 0] - E[:, 2] * o, E[:, 1] - E[:, 3] * o), float) for o in back], 1)
    face = np.zeros(len(E))
    for k in range(len(E)):
        if not np.isfinite(Zb[k]).any():
            continue
        top = np.nanmax(Zb[k])
        n1 = int(round(1.0 / ABUT_STEP))  # (a face: the raster rises as a smeared wall does, not as a bank)
        with np.errstate(invalid="ignore"):
            if top - zg[k] < wall_lines.STEP or not (Zb[k, n1:] - Zb[k, :-n1] >= wall_lines.SLOPE).any():
                continue
        over = np.flatnonzero(Zb[k] >= (top + zg[k]) / 2)
        i = int(over[0])
        if i == 0:
            face[k] = back[0] / 2
        else:  # (between the two readings either side of the middle)
            z0, z1 = Zb[k, i - 1], Zb[k, i]
            u = ((top + zg[k]) / 2 - z0) / (z1 - z0) if np.isfinite(z0) and z1 > z0 else 1.0
            face[k] = back[i - 1] + u * ABUT_STEP
    Fp = E[:, :2] - E[:, 2:4] * face[:, None]
    # (ends near each other: one abutment)
    left = list(range(len(E)))
    groups = []
    while left:
        g = [left.pop(0)]
        grew = True
        while grew:
            grew = False
            for k in left[:]:
                if min(np.hypot(E[k, 0] - E[j, 0], E[k, 1] - E[j, 1]) for j in g) <= ABUT_JOIN and \
                        E[k, 2] * E[g[0], 2] + E[k, 3] * E[g[0], 3] > 0.7:
                    g.append(k)
                    left.remove(k)
                    grew = True
        groups.append(g)
    src = [np.asarray(q, float) for q in wall_lines_ or []]
    A, B = wall_lines.segments(src)
    W = np.concatenate(src) if src else np.zeros((0, 3))
    out = []
    for g in groups:
        t = E[g, 2:4].mean(0)
        t /= max(np.hypot(*t), 1e-9)
        nrm = np.array([-t[1], t[0]])
        c = Fp[g].mean(0)
        off = (Fp[g] - c) @ nrm
        low = float(np.median(zg[g]))
        al, la = (W[:, :2] - c) @ t, (W[:, :2] - c) @ nrm
        with np.errstate(invalid="ignore"):
            wing = (np.abs(al) <= ABUT_SNAP) & ~(W[:, 2] < low + wall_lines.STEP)
        ends2, how = [], []
        for sgn, far in ((1.0, off.max()), (-1.0, off.min())):
            p0 = c + nrm * far  # (the outermost face's point on this side)
            m = wing & (sgn * (la - far) > 0.05) & (sgn * (la - far) <= ABUT_WING)
            if m.any():
                k = np.flatnonzero(m)[np.argmin(sgn * (la[m] - far))]
                ends2.append(W[k, :2].copy())
                how.append("wing")
                continue
            P, Q = p0[None, :] + sgn * nrm[None, :] * 0.05, p0[None, :] + sgn * nrm[None, :] * ABUT_WING
            tt, seg, _ = wall_lines._cross(P, Q, A[:, :2], B[:, :2])
            if seg[0] >= 0:
                reach = 0.05 + tt[0] * (ABUT_WING - 0.05)
                how.append("wall")
            else:  # (no wing wall: to the outline's edge, found a little behind the face: at a bed's end the face lies along it)
                pb = p0 - t * 0.3
                x = shapely.intersection(shapely.LineString([pb + sgn * nrm * 0.05, pb + sgn * nrm * ABUT_WING]), ring)
                ds = [float(np.hypot(q.x - pb[0], q.y - pb[1])) for q in shapely.get_parts(x).tolist() if q.geom_type == "Point"]
                reach = min(ds) if ds else 0.0
                how.append("outline")
            ends2.append(p0 + sgn * nrm * reach)
        if np.hypot(*(ends2[0] - ends2[1])) >= 1.0:
            out.append(np.array([[ends2[0][0], ends2[0][1], np.nan], [ends2[1][0], ends2[1][1], np.nan]]))
            if log:
                log(f"  abutment at ({c[0]:.1f}, {c[1]:.1f}): {len(g)} bed ends {np.round(face[g], 2).tolist()} m over the face, "
                    f"the ground {low:.2f}, ends at {how[0]} ({ends2[0][0]:.1f}, {ends2[0][1]:.1f}) and {how[1]} ({ends2[1][0]:.1f}, {ends2[1][1]:.1f})")
    return out


WALL_JOIN = 0.5  # m: a stretch's end this near another stretch is no free end: the walls meet there (a turn, an abutment's corner)


def off_the_deck(z, zl, outline=None):
    """(Heights z of street corners under a deck with those BED_OVER or more over the lidar zl set to it, which ones).
    The street surface follows the tracks onto a deck, so a level-0 street under the deck read the deck's level: the
    road under the Modřany viaduct, line 17 (-2428, -9241), area 7120: 205.3 m where the lidar has 197.6 m, a slab in
    the viaduct 1.04 m over the deck's underside (#761). The deck is a span of ours or any of the survey's areas of
    level 1 and above but a roof (#824). Inside the deck's edge the surface is between the two levels: where the survey's
    own heights (outline(k) of the corners k) are nearer the lidar than z, DECK_MEETS over the lidar is enough. U Kina's
    road under Modřany's road bridge, (-2497, -9066), read 193.0 m for 191.8 m in both, a lip across it (#1638)."""
    z, zl = np.asarray(z, float), np.asarray(zl, float)
    with np.errstate(invalid="ignore"):
        low = z - zl >= BED_OVER
        k = np.flatnonzero(~low & (z - zl >= DECK_MEETS)) if outline is not None else np.zeros(0, int)
        if len(k):
            zs = np.asarray(outline(k), float)
            low[k] = np.abs(zl[k] - zs) < np.abs(z[k] - zs)
    return np.where(low, zl, z), low


DECK_MEETS = 0.5  # m: the ground this near a deck's level comes to it (yard_at_deck)
LAND_IN = 3.0  # m in from a deck's edge: a street's outline runs on under the deck this far (lands_inside)
OFF_EDGE = 0.3  # m out from a deck's edge: whether a street's area lies off the deck there (lands_inside)
FLOOR_REACH = 4.0  # m from a deck: the street surface's fill runs down to a passage's floor over this (off_the_floor)
FLOOR_PIT = 2.0    # m out from a deck's edge that the raster's cells can have the passage's floor in them (off_the_floor)
FLOOR_CLEAR = 2.5  # m out from a deck's edge: IPR's 1 m raster is past the passage's cells there (off_the_floor)
FLOOR_SAME = 0.3  # m between the survey and the lidar out there: the street's own level, no wall's top (off_the_floor)
DECK_EDGE = 1.5  # m round a deck that is not ours: still under its edge (under_decks; a wall's hold, wall_lines.HOLD)


def deck_area(D, box):
    """Survey D's areas of level 1 and above but a roof that reach a box (shapely) and DECK_EDGE round it, as one
    prepared geometry; None without one."""
    up = []
    for a in D["areas"]:
        if a.get("l", 0) >= 1 and a.get("c") != "roof" and len(a.get("r") or []) >= 3:
            g = shapely.Polygon([q[:2] for q in a["r"]])
            g = g if g.is_valid else shapely.make_valid(g)
            if g.intersects(box.buffer(DECK_EDGE)):
                up.append(g)
    if not up:
        return None
    g = shapely.union_all(up)
    shapely.prepare(g)
    return g


def out_from(deck, x, y, tx, ty):
    """Of corners (x, y) of triangles centred at (tx, ty), those whose triangle lies off a deck (a geometry or None):
    (which, the unit vector out from the deck at each, the deck's nearest point to it)."""
    x, y, tx, ty = (np.asarray(v, float) for v in (x, y, tx, ty))
    if deck is None or not len(x):
        return np.zeros(0, int), np.zeros((0, 2)), np.zeros((0, 2))
    shapely.prepare(deck)
    k = np.flatnonzero(~shapely.contains_xy(deck, tx, ty))
    d = np.maximum(np.hypot(tx[k] - x[k], ty[k] - y[k]), 1e-9)
    qx, qy = x[k] + (tx[k] - x[k]) / d * np.minimum(d, 0.1), y[k] + (ty[k] - y[k]) / d * np.minimum(d, 0.1)
    at = shapely.get_coordinates(shapely.shortest_line(deck, shapely.points(qx, qy))).reshape(-1, 2, 2)[:, 0]
    n = np.column_stack([qx, qy]) - at
    size = np.hypot(n[:, 0], n[:, 1])
    ok = size > 1e-6
    return k[ok], n[ok] / size[ok][:, None], at[ok]


def yard_at_deck(D, deck, x, y, tx, ty, z, lidar):
    """Heights z of a paved area's corners (x, y) on the lidar, of triangles centred at (tx, ty), with those at the edge
    of a deck the area comes to at the raster's height DECK_EDGE further out: (z, which ones). Right at the edge the
    raster's cells are half the brook's under the deck, and the square by Divadlo pod Palmovkou, (3871, 1656), came to
    its deck 2 m down (#733). Only where the raster out there is within DECK_MEETS of the deck's own level."""
    z = np.array(z, float)
    up = np.zeros(len(z), bool)
    if deck is None or not len(z):
        return z, up
    s = np.flatnonzero(shapely.dwithin(deck, shapely.points(x, y), DECK_EDGE))
    k, n, at = out_from(deck, x[s], y[s], tx[s], ty[s])
    if not len(k):
        return z, up
    s = s[k]
    sides = [(p, q) for a in D["areas"] if a.get("l", 0) >= 1 and a.get("c") != "roof"
             for p, q in zip(a["r"], [*a["r"][1:], a["r"][0]])
             if p[2] is not None and q[2] is not None and p[:2] != q[:2]]
    lines = shapely.linestrings([[p[:2], q[:2]] for p, q in sides])
    i = shapely.STRtree(lines).nearest(shapely.points(at))
    t = shapely.line_locate_point(lines[i], shapely.points(at), normalized=True)
    ends = np.array([[sides[j][0][2], sides[j][1][2]] for j in i.tolist()], float)
    level = ends[:, 0] + (ends[:, 1] - ends[:, 0]) * t
    zl = np.asarray(lidar(x[s] + DECK_EDGE * n[:, 0], y[s] + DECK_EDGE * n[:, 1]), float)
    with np.errstate(invalid="ignore"):
        ok = (zl > z[s]) & (np.abs(zl - level) <= DECK_MEETS)
    z[s[ok]], up[s[ok]] = zl[ok], True
    return z, up


def off_the_tops(D, areas, deck, lidar):
    """The level-0 streets among the survey's `areas` whose outline takes a deck's top at a point by the deck: {area: a
    copy of it with those points on the other street's height there}. Such a point stands BED_OVER or more over the same
    point (1 cm) of another level-0 street, and the lidar is nearer to that one. U Kina's road has (-2495.6, -9064.9) at
    191.7 and 191.9 m in two areas and at 196.6 m, the road bridge's top, in the strip under the bridge's edge (#1638)."""
    if deck is None:
        return {}
    at = {}
    near = deck.buffer(DECK_EDGE)
    shapely.prepare(near)
    kinds = STREETS_ROAD | STREETS_WALK
    for a in sorted(set(areas)):
        A = D["areas"][a]
        if A["c"] in kinds and A.get("l", 0) == 0 and all(q[2] is not None for q in A["r"]):
            r = np.array([q[:3] for q in A["r"]], float)
            for i in np.flatnonzero(shapely.contains_xy(near, r[:, 0], r[:, 1])).tolist():
                at.setdefault((round(r[i, 0], 2), round(r[i, 1], 2)), []).append((a, i, r[i, 2]))
    out = {}
    for (x, y), have in at.items():
        low = min(z for _, _, z in have)
        up = [(a, i, z) for a, i, z in have if z - low >= BED_OVER]
        if up:
            zl = float(np.asarray(lidar(np.array([x]), np.array([y])))[0])
            for a, i, z in up:
                if abs(zl - low) < abs(zl - z):
                    A = out.setdefault(a, {**D["areas"][a], "r": [list(q) for q in D["areas"][a]["r"]]})
                    A["r"][i][2] = low
    return out


def deck_edges(deck):
    """The edges (n, 2, 2) of a deck (deck_area's geometry or None): off_the_edge."""
    rings = [] if deck is None else [shapely.get_coordinates(r) for r in shapely.get_parts(shapely.boundary(deck))]
    e = [np.stack([c[:-1], c[1:]], 1) for c in rings if len(c) > 1]
    e = np.concatenate(e) if e else np.zeros((0, 2, 2))
    return e[np.hypot(*(e[:, 1] - e[:, 0]).T) > 1e-6]


def off_the_edge(edges, x, y, tx, ty, z, own, outline, lidar):
    """Heights z of a street's corners (x, y), each in a triangle centred at (tx, ty), with those by a deck's edge (edges:
    deck_edges) that stand DECK_MEETS or more off the street's surface on their own side set to it (own_side), where that
    is nearer their area's surveyed heights (outline(k) of the corners k, NaN: left): (z, which ones). Where a passage
    runs under a street the two end on one line, the deck's edge, metres apart in height, and a corner there reads the
    street surface between the cells of both. By the stairs at line 37's east end, (9265.5, 958.1), the sidewalk of
    239.7 m ended at 237.2 m, halfway down to the passage's 235.4 m (#1638). A street that only slopes at a deck's edge
    keeps its corners. The survey is asked because the raster can be wrong out there: before Divadelní's passage,
    (-625, -601), the lidar has 193.2 m over a road surveyed at 187.9 m, and its corners at the deck rose to that and
    closed the passage. A surface SMEAR_TRUST or more off the lidar out there is read only within DECK_MEETS of the
    survey: beside the Modřany viaduct, line 17 (-2430, -9244.5), it follows the tracks onto the deck, and the road
    under it, surveyed at 197.7 m, rose to 199.0 m; by the stairs above the lidar is the one that is wrong, its well
    spread over the sidewalk. And a corner off_the_deck would lower takes the lidar at itself instead where the survey is nearer
    that: at (-2430, -9245) the surface has 201.5 m, 198.2 m out there, the lidar and the survey 197.7 m."""
    def trusted(px, py):
        q = np.asarray(own(px, py), float)
        with np.errstate(invalid="ignore"):
            return np.where(np.abs(q - np.asarray(lidar(px, py), float)) < SMEAR_TRUST, q, np.nan)
    z = np.asarray(z, float)
    zo, held = own_side(edges, x, y, tx, ty, z, own)
    sure = own_side(edges, x, y, tx, ty, z, trusted)[1]
    held &= np.abs(zo - z) >= DECK_MEETS
    k = np.flatnonzero(held)
    if len(k):
        zs = np.asarray(outline(k), float)
        zl = np.asarray(lidar(np.asarray(x, float)[k], np.asarray(y, float)[k]), float)
        with np.errstate(invalid="ignore"):
            zo[k[~sure[k] & ~(np.abs(zo[k] - zs) < DECK_MEETS)]] = np.nan
            down = (z[k] - zl >= BED_OVER) & (np.abs(zl - zs) < np.abs(zo[k] - zs))
            zo[k[down]] = zl[down]
            held[k] = np.abs(zo[k] - zs) < np.abs(z[k] - zs)
    return np.where(held, zo, z), held


def off_the_floor(deck, x, y, tx, ty, z, own, lidar):
    """Heights z of street corners (x, y), of triangles centred at (tx, ty), with those within FLOOR_REACH of a deck that
    lie under both the survey's own height (own: at the corners) and the lidar raised to the lower of the two: (z, which
    ones). The street surface is one level a place, and its fill runs the street down to the floor of a passage beside
    it over some 4 m: beside Divadelní's passage, line 9 (-618, -600), the sidewalk of 193.3 m lay at 191.0 m, and
    Legerova, (517, -1151), a metre under both. A triangle under the deck is off_the_deck's: by the
    railway's edge over (1291, -226) the walk's outline runs up its wall, from 200.4 to 204.8 m, and the raster too. Before
    a passage one of the two has the floor, and the corner stays: the survey alone is not enough, since by many decks an
    outline takes the deck's own top. Within 1-2 m of the edge the raster's own cells are half the floor's, so the lidar is
    also asked FLOOR_CLEAR out from it: the road by the same passage, (-627, -600), surveyed at 193.0 m, has 191.1 m at
    itself and 193.2 m from a metre out on. What it has there counts where it is the survey's height within FLOOR_SAME, a
    metre further out too: it can be a wall's top or, by (-3477, -5365), its face. And none is raised where the lidar a
    step on, out from the deck or into the triangle, is nearer the height it has, or has nothing. The triangles that meet at one corner
    decide together, of neighbouring areas too where the survey has them within FLOOR_SAME (a kerb), and one across the
    deck's edge goes with them: raised by one and left by the next, the street would tear there."""
    x, y, tx, ty, own = (np.asarray(v, float) for v in (x, y, tx, ty, own))
    z = np.array(z, float)
    up = np.zeros(len(z), bool)
    if deck is None or not len(z):
        return z, up
    k = np.flatnonzero(np.isfinite(z) & shapely.dwithin(deck, shapely.points(x, y), FLOOR_REACH))
    if not len(k):
        return z, up
    zl = np.array(lidar(x[k], y[k]), float)
    i, n, at = out_from(deck, x[k], y[k], tx[k], ty[k])
    if len(i):
        near = np.hypot(x[k[i]] - at[:, 0], y[k[i]] - at[:, 1]) < FLOOR_CLEAR
        i, at, n = i[near], at[near], n[near]
        far, on = (np.asarray(lidar(*(at + d * n).T), float) for d in (FLOOR_CLEAR, FLOOR_CLEAR + 1))
        with np.errstate(invalid="ignore"):
            level = (np.abs(far - own[k[i]]) <= FLOOR_SAME) & (np.abs(on - own[k[i]]) <= FLOOR_SAME)
        zl[i[level]] = np.fmax(zl[i[level]], far[level])
    # (one corner of the street, however many triangles meet there, a road's and its sidewalk's a kerb apart too: what
    # holds for one of them holds for all, or the street would tear at it; a surveyed step there is two corners)
    qx, qy = np.round(x[k], 3), np.round(y[k], 3)
    o = np.lexsort((own[k], qy, qx))
    with np.errstate(invalid="ignore"):
        new = (np.diff(qx[o]) != 0) | (np.diff(qy[o]) != 0) | ~(np.diff(own[k[o]]) <= FLOOR_SAME + 1e-6)
    same = np.empty(len(k), int)
    same[o] = np.r_[0, np.cumsum(new)]
    most = np.full(len(k), -np.inf)
    off = ~shapely.contains_xy(deck, tx[k], ty[k])
    np.maximum.at(most, same[off], np.where(np.isnan(zl), -np.inf, zl)[off])
    to = np.minimum(own[k], most[same])
    # (at a wall's foot both climb the wall, and the raster a step on has the street: the lane by the same passage,
    # (-624, -646), 189.1 m, where the outline has 190.9 m and the wall's own cells 192.9 m)
    i, n, _ = out_from(deck, x[k], y[k], tx[k], ty[k])
    c = np.column_stack([tx[k[i]] - x[k[i]], ty[k[i]] - y[k[i]]])
    c /= np.maximum(np.hypot(*c.T), 1e-9)[:, None]
    # (back towards the passage only where that is still off its floor's cells: the far kerb of the low walk across the
    # underpass's mouth by line 17, (-2490, -7875), has the street's height in the outline, 192.7 m, and the walk's in all
    # of its triangle, 190.5 m)
    into = [((c * n).sum(axis=1) >= 0)
            | ~shapely.dwithin(deck, shapely.points(x[k[i]] + far * c[:, 0], y[k[i]] + far * c[:, 1]), FLOOR_PIT) for far in (1.0, 2.0)]
    # (a corner in under the deck has no way out from it, and stays; one outside takes a triangle across the edge along)
    out = np.zeros(len(k), bool)
    out[i] = True
    # (asked against the lowest of a corner's heights: a sidewalk that is right already is as near the lidar as can be, and
    # a centimetre's fall from there would keep its road down)
    lowest = np.full(len(k), np.inf)
    np.minimum.at(lowest, same, z[k])
    street = np.zeros(len(k), bool)
    for way, far, of in ((n, 1.0, slice(None)), (n, 2.0, slice(None)), (n, 3.0, slice(None)), (c, 1.0, into[0]), (c, 2.0, into[1])):
        j = i[of]
        on = np.asarray(lidar(x[k[j]] + far * way[of, 0], y[k[j]] + far * way[of, 1]), float)
        with np.errstate(invalid="ignore"):
            street[j] |= ~(on >= (lowest[same[j]] + to[j]) / 2)      # (nor is one raised where the raster has nothing)
    street = (np.bincount(same, street) > 0)[same] | (np.bincount(same, out) == 0)[same]
    with np.errstate(invalid="ignore"):
        ok = (to - z[k] >= SMEAR_MIN) & ~street
    z[k[ok]], up[k[ok]] = to[ok], True
    return z, up


def lands(deck, x, y, tx, ty, z, lidar):
    """Which corners (x, y) at a deck's edge, of triangles centred at (tx, ty), belong to a street that comes to the
    deck at its height z: the triangle lies off the deck, and the lidar DECK_EDGE further out from the deck than the
    corner, or twice that, is less than BED_OVER under z. The street is solid ground up to the deck there, its
    abutment's face upright under the deck's end, as photographs of the bridge by Pod Jezerkou show it (2025-09): laid
    on the lidar, whose raster falls into the brook the deck spans, the road and its sidewalks dipped 3.6 m before it
    (#733). Where the street passes under the deck, at Slánská's, the lidar out there is the low street's too."""
    x, y, z = (np.asarray(v, float) for v in (x, y, z))
    out = np.zeros(len(x), bool)
    k, n, _ = out_from(deck, x, y, tx, ty)
    for far in (DECK_EDGE, 2 * DECK_EDGE):
        zl = np.asarray(lidar(x[k] + far * n[:, 0], y[k] + far * n[:, 1]), float)
        with np.errstate(invalid="ignore"):
            out[k] |= z[k] - zl < BED_OVER
    return out


def lands_inside(D, deck, x, y, area, z, lidar, lowest):
    """Which corners (x, y) under a deck, of survey areas `area` (indexes), belong to a street that comes to the deck at
    its height z and whose outline runs on under it: at a side of the deck within LAND_IN m, the corner's own area lies
    off the deck there too, and the lidar DECK_EDGE out from the edge, or twice that, is less than BED_OVER under z.
    Every side within reach is asked: by a deck's end the nearest is the passage's open mouth.
    The survey's deck over a passage is wider than the passage: Modřanská's road by Generála Šišky, line 17 (-2470,
    -8569), ends 1.5 m in under the deck, at the passage's wall. On the passage's floor, 194.5 m, those corners drew
    the road down from 197.5 m before the deck, a pit 1.3 m deep in its lane (#1638). A street that passes under the
    deck is off it only where the lidar has the low street's own level. And where the lowest of
    the area's own surveyed points round the corner (lowest(k) of the corners k: SurveySurface.low, NaN: says nothing) is
    nearer the lidar there than z, the street is the low one and z the deck's: the road under Wilsonova by Hlavní
    nádraží, (1099.6, -323.1), surveyed at 197.7 m, rose from 198.4 to 202.5 m, and the one under Libeňský most, (3425.7,
    1333.4), from 189.0 to 192.0 m, since the embankment beside the bridge is within reach of both. The height between
    those points says nothing: at (1090, -324.5) the first has 197.8 and 203.3 m 12 m apart, the foot and the top of the
    embankment's face, and 200.5 m between them."""
    x, y, z = (np.asarray(v, float) for v in (x, y, z))
    area = np.asarray(area, int)
    out = np.zeros(len(x), bool)
    if deck is None or not len(x):
        return out
    k = np.flatnonzero(shapely.contains_xy(deck, x, y))
    sides = []
    for c in (shapely.get_coordinates(r) for r in shapely.get_parts(shapely.boundary(deck))):
        sides += [c[i:i + 2] for i in range(len(c) - 1)]
    sides = shapely.linestrings(np.array(sides))
    i, j = shapely.STRtree(sides).query(shapely.points(x[k], y[k]), predicate="dwithin", distance=LAND_IN)
    k = k[i]
    if not len(k):
        return out
    at = shapely.get_coordinates(shapely.shortest_line(shapely.points(x[k], y[k]), sides[j])).reshape(-1, 2, 2)[:, 1]
    n = at - np.column_stack([x[k], y[k]])
    size = np.hypot(n[:, 0], n[:, 1])
    ok = size > 1e-6
    k, at, n = k[ok], at[ok], n[ok] / size[ok][:, None]
    off = at + OFF_EDGE * n
    mine = ~shapely.contains_xy(deck, off[:, 0], off[:, 1])
    for a in np.unique(area[k]).tolist():
        i = np.flatnonzero(area[k] == a)
        q = D["areas"][a]
        g = shapely.Polygon([v[:2] for v in q["r"]], [[v[:2] for v in h] for h in q.get("h", []) if len(h) >= 3])
        mine[i] &= shapely.contains_xy(g if g.is_valid else shapely.make_valid(g), off[i, 0], off[i, 1])
    for far in (DECK_EDGE, 2 * DECK_EDGE):
        zl = np.asarray(lidar(at[:, 0] + far * n[:, 0], at[:, 1] + far * n[:, 1]), float)
        with np.errstate(invalid="ignore"):
            out[k[mine & (z[k] - zl < BED_OVER)]] = True
    k = np.flatnonzero(out)
    if len(k):
        zs, zl = np.asarray(lowest(k), float), np.asarray(lidar(x[k], y[k]), float)
        with np.errstate(invalid="ignore"):
            out[k[np.abs(zs - zl) < np.abs(zs - z[k])]] = False
    return out


def under_decks(D, box, x, y):
    """Which points (x, y) in a box (shapely) lie under one of survey D's areas of level 1 and above but a roof, or
    within DECK_EDGE of one: the deck of a bridge, ours or not (off_the_deck). A level-0 street's outline climbs into
    such a deck as it does into ours: Slánská's road under the road bridge, line 9 (-8260, -1375), area 8529, from
    337.3 to 349.6 m, a hump of faces 2-6 m tall (#824). The street surface reads the deck's level up to its edge,
    where the parapet's wall line held the ground at its low side until a parapet over open ground made no stretch
    (wall_lines.over_open_ground): at the Slánská deck's south-west corner, (-8276.9, -1440.7), the street stood 3.8 m
    over the raster 0.5 m outside the deck. And at a passage's portal, where the street surface runs smoothly from the
    street over it down to the floor: Národní divadlo, line 9 (-623.0, -570.9), 190.9 m over the floor's 188.25
    without the edge.
    A point on a level-0 stairs' outline is under the edge of none: the raster there reads the stairs' well, and the
    edge took the rim of the stairs down to the underpass beside a cover, line 37 (9264.8, 957.8), the sidewalk at
    239.4 m, down to the well, 236.0 m: a notch 3.4 m deep (#653). The stairs' rules hold such a corner."""
    g = deck_area(D, box)
    if g is None:
        return np.zeros(np.shape(x), bool)
    edge = g.buffer(DECK_EDGE)
    shapely.prepare(edge)
    out = shapely.contains_xy(g, x, y)
    near = ~out & shapely.contains_xy(edge, x, y)
    if near.any():
        rims = [shapely.LineString([q[:2] for q in a["r"]] + [a["r"][0][:2]]) for a in D["areas"]
                if a.get("c") == "stairs" and a.get("l", 0) == 0 and len(a.get("r") or []) >= 3]
        rims = [r for r in rims if r.intersects(edge)]
        if rims:
            k = np.flatnonzero(near)
            near[k] = ~shapely.dwithin(shapely.union_all(rims), shapely.points(np.asarray(x)[k], np.asarray(y)[k]), WALL_ON)
    return out | near


def hold_at_walls(cx, cy, tx, ty, z, eligible, walls, deck=None, street=None):
    """Heights z of corners (cx, cy) with each eligible one within WALL_HOLD of a wall stretch (wall_lines.stretches)
    set to the ground of the side of the wall its triangle's centre (tx, ty) lies on: that side's level at the nearest
    point of the line plus its slope over the corner's distance from it. A corner on the line itself so takes the top
    in a face above the wall and the foot in one below it: two heights at one point, the weld's step, an upright face
    (#697). A corner past a stretch's free end is left; of the stretches near it a corner takes the nearest it is not
    past. An end within WALL_JOIN of another stretch is not free (walls meeting at a corner: the wedge outside it is
    past both, and stood as leaning faces between a wing wall's end and the abutment's line, #763).
    deck: corners that are a deck's own surface (a survey area kept at its own level on a span). A stretch across a
    structure (an abutment's line, `across`) does not hold them: on a short bridge the survey has the track's area at
    level 0 right across the deck, and pulled down to the ground the deck leaves it was a trench across the track
    1.5 m wide at either abutment (line 17 s 3088, (-1456, -9105): the rails 3.49 m over the first surface, #763).
    A stretch along a strip's outline (`out`: the side that is not the strip, wall_lines.strip_lines) gives a corner
    that side's level also where its triangle's centre lies on the strip's side past the stretch's end: the wedge
    outside the strip's corner, never the strip's own (#771). Beside the stretch a corner on the strip's side is the
    ground behind the strip and stands at the strip's level, as at any wall line: behind the top of the cutting's wall
    north of Ohrada (line 37 (3396, 4), a strip 0.3 m across) the ground between the road and the strip (#770).
    A side that is a slot (`sl`, `sr`, wall_lines.levels: the strip between the stretch's line and the next wall line,
    under the ground on both sides of the pair: a stairwell's two walls half a metre apart) holds nothing past the
    stretch's end: the slot ends there (a strip's own outline, `out`, has its wedge's rule above; between a terrace's
    foot line and top line the strip is level with the lower ground, and holding on past the end keeps the wall's
    end upright: Chotkova's, line 23 (-880.5, 719.1)). An end another stretch's end lies within WALL_JOIN of is none: the wall runs
    on there, cut at a turn (the low wall under the park by Krejcárek, line 37 (3916.0, 301.7): left at the joint, its
    corners stood as teeth of 0.7-0.9 m). A footpath passing the
    end of a cellar stairs' walls by line 23 (-2329.4, 571.3), one line surveyed at 271.18 m and the other at
    272.93 m, took the slot's 271.18 m in the wedge past the end, a trench 1.3 m deep and 0.5 m across in the path
    and the lawn (the lidar has 272.6 m; the end joins the top line, so it is no free end, #770).
    It does not hold a street's corners (`street`): a street has its own surface up to the strip, and line 9 alone has
    7.4 km of such stretches (1,014 of them, 637 under 5 m: parapets, edgings, low walls) whose raster levels would
    run through its sidewalks; the lidar's ground and the terrain have none and climbed the strip (#770). Nor does a
    stairs' side (`stairs`, stairs_sides): a street beside stairs keeps the survey's heights, as the stairs do.
    Returns (z, the corners held)."""
    held = np.zeros(len(cx), bool)
    if not walls or not eligible.any():
        return z, held
    A, B, ZL, ZR, GL, GR, END, ACROSS, OUT, TIP, SL, SR, SID, LAST, STAIRS = ([] for _ in range(15))
    wl = np.array([shapely.LineString(np.asarray(w["p"], float)[:, :2]) for w in walls], object)
    wtree = shapely.STRtree(wl)
    free = np.ones((len(walls), 2), bool)
    for e in (0, 1):
        ei, oi = wtree.query(shapely.points([w["p"][-e] for w in walls]), predicate="dwithin", distance=WALL_JOIN)
        free[ei[ei != oi], e] = False
    # (an end another stretch runs on from: its end within WALL_JOIN of one of another's)
    ends = np.array([w["p"][k][:2] for w in walls for k in (0, -1)], float)
    ai, bi = shapely.STRtree(shapely.points(ends)).query(shapely.points(ends), predicate="dwithin", distance=WALL_JOIN)
    runs_on = np.zeros(len(ends), bool)
    runs_on[ai[ai // 2 != bi // 2]] = True
    runs_on = runs_on.reshape(-1, 2)
    for w in walls:
        p = w["p"]
        n = len(p) - 1
        A.append(p[:-1])
        B.append(p[1:])
        for out, k in ((ZL, "zl"), (ZR, "zr"), (GL, "gl"), (GR, "gr")):
            v = w.get(k)
            v = np.zeros(n + 1) if v is None else np.asarray(v, float)
            out.append(np.column_stack([v[:-1], v[1:]]))
        for out, k in ((SL, "sl"), (SR, "sr")):
            v = w.get(k)
            v = np.zeros(n + 1, bool) if v is None else np.asarray(v, bool)
            out.append(v[:-1] | v[1:])
        SID.append(np.full(n, len(SID)))
        ACROSS.append(np.full(n, bool(w.get("across"))))
        OUT.append(np.full(n, {"l": 1, "r": -1}.get(w.get("out"), 0)))
        STAIRS.append(np.full(n, bool(w.get("stairs"))))
        e = np.zeros((n, 2), bool)  # (a segment's end that is its stretch's free end)
        e[0, 0], e[-1, 1] = free[len(END)]
        END.append(e)
        e = np.zeros((n, 2), bool)  # (a segment's end that is its stretch's end, free or not)
        e[0, 0] = e[-1, 1] = True
        TIP.append(e)
        e = np.zeros((n, 2), bool)  # (a segment's end that is its stretch's end with no stretch running on from it)
        e[0, 0], e[-1, 1] = ~runs_on[len(LAST)]
        LAST.append(e)
    A, B, ZL, ZR, GL, GR, END, ACROSS, OUT, TIP, SL, SR, SID, LAST, STAIRS = (
        np.concatenate(v) for v in (A, B, ZL, ZR, GL, GR, END, ACROSS, OUT, TIP, SL, SR, SID, LAST, STAIRS))
    tree = shapely.STRtree(shapely.linestrings(np.stack([A, B], 1)))
    idx = np.flatnonzero(eligible)
    pi, si = tree.query(shapely.points(cx[idx], cy[idx]), predicate="dwithin", distance=WALL_HOLD)
    if deck is not None and len(pi):
        keep = ~(ACROSS[si] & np.asarray(deck, bool)[idx[pi]])
        pi, si = pi[keep], si[keep]
    if street is not None and len(pi):
        keep = ~(((OUT[si] != 0) | STAIRS[si]) & np.asarray(street, bool)[idx[pi]])
        pi, si = pi[keep], si[keep]
    if not len(pi):
        return z, held
    P = np.column_stack([cx[idx[pi]], cy[idx[pi]]])
    v = B[si] - A[si]
    raw = ((P - A[si]) * v).sum(1) / np.maximum((v * v).sum(1), 1e-12)
    t = np.clip(raw, 0, 1)
    d = np.hypot(*(P - A[si] - t[:, None] * v).T)
    past = ((raw < -1e-9) & END[si, 0]) | ((raw > 1 + 1e-9) & END[si, 1])
    # (of segments as near (to 1 µm: a corner beyond the point where two meet is as far from both, and the float noise
    # of reaching one's end at t = 1 chose), one whose stretch starts there last: at a turn wall_lines reads the first
    # point of the piece after it along the wall before it, and lets the piece before end on the point beside it. Then
    # the one whose line runs nearest the corner's triangle (ties.across), then the first by where they lie and their
    # levels: they went by the tree's order, which the box's extent moves, #812. Two stretches laid over one wall in
    # opposite directions, 0.343 m from a corner by lattice-cell (line 23 (-742.1, 903.0)), took 228.78 or 228.81 m.
    # At a stairwell's turn by street-over-an-underpass, line 17 (-1446.58, -9111.23), the piece after starts at
    # 216.76 m on the floor's side for 210.50 along it; a corner 0.77 m past both, (-1446.62, -9112.0), took that by
    # its line, 216.20 m, the piece before's end 211.56 by the tree's order)
    rk = ties.segments(A, B, ZL[:, 0], ZL[:, 1], ZR[:, 0], ZR[:, 1], GL[:, 0], GR[:, 0], OUT)[si]
    along = ties.across(tx[idx[pi]], ty[idx[pi]], A[si], B[si])
    dq = np.round(d, 6)
    starts = (raw < 1e-9) & TIP[si, 0]
    # (whether a corner lies past a stretch's end is its nearest segment of that stretch's to say: 1 m beyond the end it
    # is still within WALL_HOLD of the stretch's second segment, which has no end to be past)
    o = np.lexsort((rk, along, dq, SID[si], pi))
    lead = np.concatenate([[True], (pi[o][1:] != pi[o][:-1]) | (SID[si[o]][1:] != SID[si[o]][:-1])])
    near = o[lead][np.cumsum(lead) - 1]
    gtip = np.empty(len(pi), bool)
    gtip[o] = ((raw[near] < -1e-9) & LAST[si[near], 0]) | ((raw[near] > 1 + 1e-9) & LAST[si[near], 1])
    order = np.lexsort((rk, along, starts, dq, past, pi))  # (per corner the nearest segment it is not past first)
    first = np.concatenate([[True], pi[order][1:] != pi[order][:-1]])
    k = order[first]
    # (a corner at or beyond its segment's end, at a bend or where two stretches meet: its triangle lies on one of the
    # walls there, and that one's side is the triangle's. Of the segments as near the corner (within WALL_JOIN of its
    # nearest) it takes the nearest to the triangle's centre that the centre is not beyond: read against the other's
    # line run on past its end, a triangle in the corner outside an abutment stood on the ramp's top, #763)
    C = np.column_stack([tx[idx[pi]], ty[idx[pi]]])
    rawc = ((C - A[si]) * v).sum(1) / np.maximum((v * v).sum(1), 1e-12)
    dc = np.hypot(*(C - A[si] - np.clip(rawc, 0, 1)[:, None] * v).T)
    dmin = np.full(len(idx), np.inf)
    np.minimum.at(dmin, pi, np.where(past, np.inf, d))
    order2 = np.lexsort((rk, along, (rawc < 1e-9) & TIP[si, 0], np.round(dc, 6), (rawc < -1e-9) | (rawc > 1 + 1e-9),
                         d > dmin[pi] + WALL_JOIN, past, pi))
    k2 = order2[np.concatenate([[True], pi[order2][1:] != pi[order2][:-1]])]
    k = np.where(((raw[k] < 1e-9) | (raw[k] > 1 - 1e-9)) & ~past[k], k2, k)
    c, s, t, d, raw, gtip = idx[pi[k]], si[k], t[k], d[k], raw[k], gtip[k]
    v = B[s] - A[s]
    left = v[:, 0] * (ty[c] - A[s, 1]) - v[:, 1] * (tx[c] - A[s, 0]) > 0
    rc = ((tx[c] - A[s, 0]) * v[:, 0] + (ty[c] - A[s, 1]) * v[:, 1]) / np.maximum((v * v).sum(1), 1e-12)
    left = np.where((OUT[s] != 0) & (((rc < 0) & TIP[s, 0]) | ((rc > 1) & TIP[s, 1])), OUT[s] > 0, left)

    def along(Q):
        return Q[s, 0] + (Q[s, 1] - Q[s, 0]) * t
    level = np.where(left, along(ZL) + along(GL) * d, along(ZR) + along(GR) * d)
    past = ((raw < -1e-9) & END[s, 0]) | ((raw > 1 + 1e-9) & END[s, 1])
    # (the strip to the next wall line ends with the stretch: past its end, by the triangle's centre or the corner)
    tip = gtip | ((np.minimum(rc, raw) < -1e-9) & LAST[s, 0]) | ((np.maximum(rc, raw) > 1 + 1e-9) & LAST[s, 1])
    ok = np.isfinite(level) & ~past & ~(tip & (OUT[s] == 0) & np.where(left, SL[s], SR[s]))
    z = z.copy()
    z[c[ok]] = level[ok]
    held[c[ok]] = True
    return z, held


def city_at(G, px, py):
    """The city mesh's height at points under the classes above the terrain (ground_partition's "under" triangles):
    its triangle's plane, NaN where none holds a point."""
    return city_sampler(G)(px, py)


def city_sampler(G):
    """city_at for many calls: the triangles' tree built once."""
    U = np.asarray(G["under"], int)
    if not len(U):
        return lambda px, py: np.full(len(px), np.nan)
    x, y, z, T = G["x"], G["y"], G["z"], G["T"][U]
    tri = np.stack([np.column_stack([x[T[:, k]], y[T[:, k]], z[T[:, k]]]) for k in range(3)], 1)
    tree = shapely.STRtree(shapely.polygons(tri[:, [0, 1, 2, 0], :2]))

    def at(px, py):
        out = np.full(len(px), np.nan)
        if len(px):
            pi, ti = tree.query(shapely.points(px, py), predicate="intersects")
            out[pi] = plane(tri[ti], px[pi], py[pi])
        return out
    return at


MEET = ("paved",)  # (survey classes whose plane meets the raised areas at their edge: meet_raised, #638)
MEET_STEP = 0.3  # m: a step to a raised area up to this is closed; a larger one stands (a terrace, a yard over a cellar)
MEET_FADE = 3.0  # m: the shift fades to none this far in from the edge
MEET_NEAR = 8  # edge corners weighed for each corner


def meet_raised(sc, x, y, zs):
    """The MEET classes' corners (a paved yard, a forecourt) shifted to meet the raised areas (RAISED: a sidewalk, an
    island) where they share a corner: at each such corner the step to the raised one's height when within MEET_STEP,
    pinned (no shift) where a corner is shared with any other survey class; every MEET corner within MEET_FADE of those edge
    corners takes their inverse-distance-weighted shift, faded linearly to none at MEET_FADE. All MEET corners together,
    so two yards sharing an edge shift alike. Returns (zs, per corner the shift, NaN where none applied).
    The edge is weighed per point, not per corner: a point holds a corner of each face round it (12 at one by
    lattice-cell, line 23 (-787.3, 559.0), 1 mm apart), and the MEET_NEAR nearest corners were copies of that one point,
    which of them by the KD tree's order: the shift moved with what else the box held, and one point crowded out the
    other edge points within MEET_FADE (#812). A point's raised height is its raised corners' mean, its step the mean of
    its MEET corners' steps; of points as near a corner, the first by place."""
    import itertools

    from scipy.spatial import cKDTree
    shift = np.full(len(zs), np.nan)
    own = np.flatnonzero(np.isin(sc, MEET) & np.isfinite(zs))
    if not len(own):
        return zs, shift
    key = np.round(x * Q).astype(np.int64) * 10_000_000_000 + np.round(y * Q).astype(np.int64)
    oth = np.flatnonzero(~np.isin(sc, MEET) & np.isfinite(zs))
    ko = np.unique(key[oth])
    if not len(ko):
        return zs, shift
    up = oth[np.isin(sc[oth], list(RAISED))]
    ku, iu = np.unique(key[up], return_inverse=True)
    zu = np.bincount(iu, weights=zs[up], minlength=len(ku)) / np.maximum(np.bincount(iu, minlength=len(ku)), 1)
    j = np.clip(np.searchsorted(ko, key[own]), 0, len(ko) - 1)
    edge = own[ko[j] == key[own]]
    if not len(edge):
        return zs, shift
    dl = np.zeros(len(edge))
    if len(ku):
        ju = np.clip(np.searchsorted(ku, key[edge]), 0, len(ku) - 1)
        at = ku[ju] == key[edge]
        dl[at] = zu[ju[at]] - zs[edge[at]]
    dl[np.abs(dl) > MEET_STEP] = 0.0
    ex, ey, ie = mm_points(x[edge], y[edge])  # (a point's copies lie a float's noise apart: its grid point, #865)
    dp = np.bincount(ie, weights=dl, minlength=len(ex)) / np.bincount(ie, minlength=len(ex))
    if not (dp != 0).any():
        return zs, shift
    P = np.column_stack([x[own], y[own]])
    nb = cKDTree(np.column_stack([ex, ey])).query_ball_point(P, r=MEET_FADE)
    cnt = np.fromiter(map(len, nb), int, len(nb))
    row = np.repeat(np.arange(len(own)), cnt)
    col = np.fromiter(itertools.chain.from_iterable(nb), int, int(cnt.sum()))
    d = np.hypot(P[row, 0] - ex[col], P[row, 1] - ey[col])
    k = d < MEET_FADE
    row, col, d = row[k], col[k], d[k]
    o = np.lexsort((col, d, row))  # (per corner its nearest points first; of points as near, the first by place: mm_points' order)
    row, col, d = row[o], col[o], d[o]
    start = np.r_[0, np.flatnonzero(row[1:] != row[:-1]) + 1] if len(row) else np.zeros(0, int)
    k = (np.arange(len(row)) - np.repeat(start, np.diff(np.r_[start, len(row)]))) < MEET_NEAR
    row, col, d = row[k], col[k], d[k]
    w = 1.0 / np.maximum(d, 1e-3) ** 2
    num = np.bincount(row, weights=w * dp[col], minlength=len(own))
    den = np.bincount(row, weights=w, minlength=len(own))
    dmin = np.full(len(own), np.inf)
    np.minimum.at(dmin, row, d)
    has = den > 0
    s = np.zeros(len(own))
    s[has] = num[has] / den[has] * np.clip(1 - dmin[has] / MEET_FADE, 0, 1)
    zs = zs.copy()
    zs[own] += s
    shift[own[has]] = s[has]
    return zs, shift


def meet_lidar(x, y, zc, zf, lidar, area, held=None):
    """The lidar corners' heights zc with what the weld moved at their areas' edges faded into the areas: (heights, how
    many corners moved by over 5 mm). zf: the welded heights; lidar: the corners laid on the lidar (a lawn, a yard);
    area: each one's survey area (-1 none); held: corners a wall line holds, left as they are.
    - An edge corner is a lidar corner at a point it shares with a corner that is not one (a bed, a street, a sidewalk,
      the terrain). Its shift is what the weld moved it by, none where that is over MEET_STEP (two levels: the weld's
      own business) or where it kept its height (a pin).
    - Every lidar corner within MEET_FADE of its own area's edge corners takes their inverse-distance-weighted shift,
      faded linearly to none at MEET_FADE, as meet_raised fades a yard's. An edge corner takes its own.
    Without it the weld moved the edge corner alone. Královka's loop, line 23: the lawn's corner on its border with the
    tram's area at (-2889.000, 144.046) welded to 298.916 m, its lattice corner (-2889.000, 144.000), 4.6 cm inside,
    on the lidar at 298.986: two slivers at 57-67 degrees, 7 cm tall there, 3.7 and 4.7 m long along the lattice's
    lines, whose back sides the page drew as dotted dark lines, seen only from a shallow angle (#770)."""
    from scipy.spatial import cKDTree
    ok = lidar & np.isfinite(zc) & np.isfinite(zf) & (area >= 0)
    if held is not None:
        ok &= ~held
    own = np.flatnonzero(ok)
    if not len(own):
        return zc, 0
    key = np.round(x * Q).astype(np.int64) * 10_000_000_000 + np.round(y * Q).astype(np.int64)
    edge = own[np.isin(key[own], np.unique(key[~lidar & np.isfinite(zc)]))]
    if not len(edge):
        return zc, 0
    dl = zf[edge] - zc[edge]
    dl[np.abs(dl) > MEET_STEP] = 0.0
    if not (dl != 0).any():
        return zc, 0
    apart = 100.0 * MEET_FADE  # (a third coordinate: another area's corners are out of reach)
    # (the MEET_NEAR nearest and every one as near as the last of them: of edge corners as near, the tree hands over
    # some in an order that moves with every corner in it. A lattice corner on a lawn south of Braník (e-1482_n-2094,
    # (1903, -3851)) had seven edge corners 1.339 m off, four of them to be shifted 0.23 m up and three 0.45 m down,
    # and took four of the seven by the box: 211.773 m from 200 m round the tile, 211.742 from the ring, #715)
    k = min(MEET_NEAR * 4, len(edge))
    d, i = cKDTree(np.column_stack([x[edge], y[edge], area[edge] * apart])).query(
        np.column_stack([x[own], y[own], area[own] * apart]), k=k, distance_upper_bound=MEET_FADE)
    d, i = d.reshape(len(own), -1), i.reshape(len(own), -1)
    if k > MEET_NEAR:
        d[d > d[:, MEET_NEAR - 1:MEET_NEAR] + 1e-9] = np.inf
    near = np.isfinite(d)
    w = np.where(near, 1.0 / np.maximum(d, 1e-3) ** 2, 0.0)
    dv = np.where(near, dl[np.minimum(i, len(edge) - 1)], 0.0)
    has = near.any(1)
    sh = np.zeros(len(own))
    # (summed in one order, by value: the same sum whatever order the tree gave them in)
    sh[has] = np.sort(w[has] * dv[has], 1).sum(1) / np.sort(w[has], 1).sum(1) * np.clip(1 - d[has, 0] / MEET_FADE, 0, 1)
    out = zc.copy()
    out[own] += sh
    return out, int((np.abs(sh) > 0.005).sum())


WALL_LATTICE = 1.0  # m: a survey wall's faces cut to this, their corners between its sides (across_outline, #653)
WALL_SNAP = 0.3  # m: a street corner on a wall's or stairs' outline this near its height there takes it (#653)
WALL_ON = 0.01  # m: a corner this near the outline lies on it (the faces are noded on it)
WALL_CLASSES = ("wall", "stairs")


def wall_areas(D):
    """The level-0 survey areas a street meets as a wall, their indexes: the walls and stairs, and the paved strips
    that are a wall's face in plan (wall_like: off the lidar, a wall's thickness across, the foot's line one side and
    the top's the other). The survey has many a retaining wall as such a strip and no wall area: along the ramps
    beside the platform of Nádraží Braník, line 17 (-2040, -6262), `paved` 2605 is 0.18 m across with one side at
    197.43 m and the other at 194.84 m. Line 17 has 5.8 km of sidewalk edges on such strips beside 10.9 km on walls and
    stairs, and what held a sidewalk at a wall (street_profile.sidewalks, snap_to_walls, #653) knew the walls and
    stairs alone: the platform above that wall lay on IPR's smear of it, 196.35 m at its edge, a trench 1.1 m deep
    along the wall's top (the maintainer's notes, #786)."""
    return [i for i, a in enumerate(D["areas"]) if a.get("l", 0) == 0 and len(a.get("r") or []) >= 3
            and (a["c"] in WALL_CLASSES or (a["c"] == "paved" and wall_like(a)))]


def outline_edges(D, ids):
    """The outline edges of survey areas `ids` in plan: (n, 2, 2)."""
    segs = []
    for i in ids:
        a = D["areas"][i]
        for r in [a["r"]] + a.get("h", []):
            for k in range(len(r)):
                p, q = r[k], r[(k + 1) % len(r)]
                if (p[0], p[1]) != (q[0], q[1]):
                    segs.append([p[:2], q[:2]])
    return np.asarray(segs, float).reshape(-1, 2, 2)


WALL_SIDE = 0.75  # m: a sidewalk's corner this near a wall's outline reads the street surface this far out from it on
# its own side (the surface's cells are 0.5 m: a reading 0.75 m out lies between four cells of that side)
WALL_TURN = 30.0  # degrees: an outline turns at a vertex where another edge goes on more than this another way (turning)


def turning(a, b):
    """Per edge a -> b ((n, 2+)), whether the outline turns at its start and at its end: another edge meets it there
    whose line goes on more than WALL_TURN another way. Not at a straight run's vertex, a line's open end, or where an
    edge lies over it (the ends matched on the mm grid)."""
    n = len(a)
    if not n:
        return np.zeros(0, bool), np.zeros(0, bool)
    P = np.concatenate([a[:, :2], b[:, :2]])
    U = np.concatenate([b[:, :2] - a[:, :2], a[:, :2] - b[:, :2]])  # (each end's edge, away from that end)
    U = U / np.maximum(np.hypot(U[:, 0], U[:, 1]), 1e-12)[:, None]
    g = np.unique(np.round(P * Q).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    o = np.argsort(g, kind="stable")
    start = np.r_[0, np.flatnonzero(g[o][1:] != g[o][:-1]) + 1]
    size = np.diff(np.r_[start, len(o)])
    s = np.repeat(size, size)  # (per end, in o's order, the ends at its point: every pair of them)
    left = np.repeat(np.arange(len(o)), s)
    right = np.repeat(np.repeat(start, size), s) + np.arange(len(left)) - np.repeat(np.cumsum(s) - s, s)
    k = left != right
    li, ri = o[left[k]], o[right[k]]
    dot = (U[li] * U[ri]).sum(1)  # (-1: the line goes straight on; 1: the other edge lies over this one)
    turn = np.zeros(2 * n, bool)
    turn[li[(dot > -math.cos(math.radians(WALL_TURN))) & (dot < 0.999)]] = True
    return turn[:n], turn[n:]


def out_of(a, b, t, x, y, tx, ty, ta, tb):
    """Per corner (x, y) in a triangle with centre (tx, ty) and an outline edge a -> b ((n, 2+)) it is near, its nearest
    point on the edge at parameter t (clamped): (fx, fy, ux, uy), that point and the unit direction out from it to the
    corner's side. Square to the edge, on its triangle's side; where the point is the edge's end (within WALL_ON), the
    outline turns there (ta, tb: at a, at b; turning) and the corner is off the outline, from that end towards the
    corner: past a wall's corner the side is the wedge between its two edges, and each edge's square read the other's
    face or what lies beyond it. Both edges then give one point out, and the tie between them is gone. Under Letná's
    wall, line 17 (-176.28, 582.61), a sidewalk's corner 0.72 m past the vertex two edges share read square to one of
    them the sidewalk on the wall's top, 193.13 m for 186.30, and the other's square or the corner's own direction its
    own sidewalk (#812).
    Past a line's open end or a straight run's vertex there is no second face, and the point out from the end towards
    a corner nearly in the line's way ran along the line: in a gap between two pieces of a thin wall at
    yard-at-a-sidewalk (line 23 (-2382.0, 276.16)) into the next piece's smear, moved out of it to the low side, 285.5 m
    for 288.0 on the corner's side; behind a corner on a line's end at belohorska-median (line 22 (-2804.67, 200.35))
    through another wall, unseen, and the road's corner kept 293.74 m in ground at 296.6. There it is square.
    A corner on the outline reads square to its edge: towards its triangle's centre, a triangle along the wall, the
    point out lay beside the outline, among the cells of both sides. At modranska-skola-ramp (line 17 (-2482, -8420))
    the sidewalk at the wall's foot stood in teeth of 7 cm, 24 m more of wall over 0.3 m than the written file's 372."""
    e = b[:, :2] - a[:, :2]
    L = np.maximum(np.hypot(e[:, 0], e[:, 1]), 1e-12)
    fx, fy = a[:, 0] + e[:, 0] * t, a[:, 1] + e[:, 1] * t
    nx, ny = -e[:, 1] / L, e[:, 0] / L
    side = np.where((tx - fx) * nx + (ty - fy) * ny >= 0, 1.0, -1.0)
    ux, uy = side * nx, side * ny
    first = t * L <= WALL_ON
    at_a, at_b = first & ta, ~first & ((1 - t) * L <= WALL_ON) & tb
    vx, vy = np.where(at_a, a[:, 0], b[:, 0]), np.where(at_a, a[:, 1], b[:, 1])
    r = np.hypot(x - vx, y - vy)
    end = (at_a | at_b) & (np.hypot(x - fx, y - fy) > WALL_ON) & (r > 1e-9)
    rr = np.maximum(r, 1e-12)
    return (np.where(end, vx, fx), np.where(end, vy, fy), np.where(end, (x - vx) / rr, ux), np.where(end, (y - vy) / rr, uy))


def own_side(walls, x, y, tx, ty, z, own):
    """Heights z of a sidewalk's corners (x, y), each in a triangle with centre (tx, ty), with those within WALL_SIDE
    of a wall's outline (walls: outline_edges of wall_areas, and street_profile.strip_edges)
    set to the sidewalk's surface WALL_SIDE out from the
    outline on their side (own(px, py)), where that is SMEAR_MIN or more off their height: (z, which ones). The street
    surface holds a sidewalk's cells along a wall at the wall's level on their side (street_profile.sidewalks), but a
    corner on the wall's outline reads it between cells, and across a wall thinner than a cell the cells of the
    sidewalk on the other side are among them: at Nádraží Braník, line 17 (-2038, -6260), the platform at 197.4 m and
    the ramp at 194.8 m lie 0.18 m apart, and the platform's corners along the wall's top read 195.8-196.5 m, teeth
    under the wall's top (#786). Of the edges near a corner it takes the nearest whose point out its triangle's centre
    sees without a wall between (off_the_smear)."""
    z = np.array(z, float)
    held = np.zeros(len(z), bool)
    s = np.flatnonzero(np.isfinite(z))
    if not len(walls) or not len(s):
        return z, held
    a, b = walls[:, 0], walls[:, 1]
    tree = shapely.STRtree(shapely.linestrings(walls))
    pi, si = tree.query(shapely.points(x[s], y[s]), predicate="dwithin", distance=WALL_SIDE - 0.01)
    if not len(pi):
        return z, held
    e = b[si] - a[si]
    l2 = np.maximum((e ** 2).sum(1), 1e-12)
    t = np.clip(((x[s][pi] - a[si, 0]) * e[:, 0] + (y[s][pi] - a[si, 1]) * e[:, 1]) / l2, 0, 1)
    c = s[pi]
    ta, tb = turning(a, b)
    fx, fy, ux, uy = out_of(a[si], b[si], t, x[c], y[c], tx[c], ty[c], ta[si], tb[si])  # (the corner's side of the edge)
    d = np.hypot(x[c] - fx, y[c] - fy)
    qx, qy = fx + ux * WALL_SIDE, fy + uy * WALL_SIDE
    sees = np.ones(len(c), bool)
    li, _ = tree.query(shapely.linestrings(np.stack([np.column_stack([tx[c], ty[c]]), np.column_stack([qx, qy])], 1)),
                       predicate="intersects")
    sees[np.unique(li)] = False
    # (of edges as near, the one whose line runs nearest the corner's triangle, then the first by where they lie
    # (ties.py), not by the tree's order: a corner by the vertex two edges share read one side's surface or the other's
    # by it, at lattice-cell (line 23 (-805.44, 964.86)) 230.21 or 230.37 m, #812. Past a shared vertex both edges
    # read one point out (out_of); the tie left is a corner as near two edges' insides.)
    o = np.lexsort((ties.segments(a, b)[si], ties.across(tx[c], ty[c], a[si], b[si]), d, ~sees, pi))  # (per corner, its nearest edge with a clear point out)
    o = o[np.r_[True, pi[o][1:] != pi[o][:-1]]]
    o = o[sees[o]]
    c, qx, qy = c[o], qx[o], qy[o]
    zq = np.asarray(own(qx, qy), float)
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(zq) & (np.abs(zq - z[c]) >= SMEAR_MIN)
    z[c[ok]] = zq[ok]
    held[c[ok]] = True
    return z, held


def _sides(ring_segs, x, y):
    """Per point inside a survey area: (z1, d1, z2, d2), the outline's height at the nearest point on it and its distance,
    and the same of the nearest point on its other side (the direction from the point turned past 90 degrees; d2 inf
    where there is none). ring_segs: (n, 2, 3) the outline's edges."""
    a, b = ring_segs[:, 0], ring_segs[:, 1]
    e = b[:, :2] - a[:, :2]
    l2 = np.maximum((e ** 2).sum(1), 1e-12)
    z1, d1, z2, d2 = (np.full(len(x), np.nan) for _ in range(4))
    for k in range(0, len(x), 2000):
        px, py = x[k:k + 2000, None], y[k:k + 2000, None]
        t = np.clip(((px - a[:, 0]) * e[:, 0] + (py - a[:, 1]) * e[:, 1]) / l2, 0, 1)
        qx, qy = a[:, 0] + e[:, 0] * t, a[:, 1] + e[:, 1] * t
        qz = a[:, 2] + (b[:, 2] - a[:, 2]) * t
        d = np.hypot(qx - px, qy - py)
        r = np.arange(len(px))
        j = d.argmin(1)
        ux, uy = qx[r, j] - px[:, 0], qy[r, j] - py[:, 0]
        back = (qx - px) * ux[:, None] + (qy - py) * uy[:, None] < 0
        d2m = np.where(back, d, np.inf)
        j2 = d2m.argmin(1)
        z1[k:k + 2000], d1[k:k + 2000], z2[k:k + 2000], d2[k:k + 2000] = qz[r, j], d[r, j], qz[r, j2], d2m[r, j2]
    return z1, d1, z2, d2


def across_outline(ring_segs, x, y):
    """Heights of points inside a survey area between its sides: the outline's height at the nearest point on it, and at
    the nearest point on its other side (the direction from the point turned past 90 degrees), weighted by the other's
    distance. On the outline, its height. A battered wall's strip, 0.9 m across and 35 m long with 3 and 4 outline points
    along its foot and its top (line 37 (3915, 316), area 1444), triangulated on its outline alone folded into a W 2 m
    tall (#653); between its sides it runs straight across. ring_segs: (n, 2, 3) the outline's edges."""
    z1, d1, z2, d2 = _sides(ring_segs, x, y)
    with np.errstate(invalid="ignore"):  # (no other side: inf, its own height taken)
        return np.where(np.isfinite(d2) & (d1 > 1e-6), (z1 * d2 + z2 * d1) / np.maximum(d1 + d2, 1e-12), z1)


WALL_FACE = 0.7  # m: a survey wall area whose two sides part by this or more stands upright (wall_lines.STEP: a wall)
WALL_WIDE = 2.5  # m: across more than this it is no wall's thickness: a bastion's or an earthwork's battered face (95 % of
# lines 23's and 37's wall areas are under 2.1 m across, twice their area over their outline's length)
WALL_IN = 0.02  # m: a wall's corner is seen from this far inside its own triangle (on the outline it has no other side)


def wall_width(a):
    """How far across a survey area is: twice its area over its outline's length (a strip's width)."""
    g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
    return 2 * g.area / g.length if g.length > 0 else 0.0


SIDES_STEP = 2.0  # m between the points the outline is looked across from
SIDES_SHARE = 0.5  # of the outline's length with its other side WALL_FACE or more off it: the strip is a wall's face


def two_sided(a):
    """Whether a survey area is a wall's face in plan, its foot's line one side of it and its top's the other: from
    SIDES_SHARE or more of its outline the other side across it, within WALL_WIDE, stands WALL_FACE or more higher or
    lower. Under Letná (line 17 (26..317, 806), paved area 4166: 0.44 m across and 290 m long, a wall of 2-3.5 m along
    the road) the top's line steps 0.6 m at a time and the two lines join gradually at the ends: no two neighbouring
    points climb a wall (climbs), and its outline's triangles stood as teeth 10 m wide (#765)."""
    segs = ring_segments(a)
    if not len(segs):
        return False
    g = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h", []) if len(h) >= 3])
    if not g.is_valid or g.is_empty:
        return False
    e = segs[:, 1, :2] - segs[:, 0, :2]
    L = np.hypot(e[:, 0], e[:, 1])
    xs, ys, ws = [], [], []
    for (p, _), v, l in zip(segs, e, L):
        k = max(1, int(math.ceil(l / SIDES_STEP)))
        t = (np.arange(k) + 0.5) / k
        n = np.array([-v[1], v[0]]) / max(l, 1e-9)
        for sgn in (1.0, -1.0):
            xs.append(p[0] + v[0] * t + sgn * n[0] * WALL_IN)
            ys.append(p[1] + v[1] * t + sgn * n[1] * WALL_IN)
            ws.append(np.full(k, l / k))
    x, y, w = np.concatenate(xs), np.concatenate(ys), np.concatenate(ws)
    inside = shapely.contains_xy(g, x, y)
    if not inside.any():
        return False
    z1, d1, z2, d2 = _sides(segs, x[inside], y[inside])
    with np.errstate(invalid="ignore"):
        face = np.isfinite(d2) & (np.abs(z1 - z2) >= WALL_FACE) & (d1 + d2 <= WALL_WIDE)
    return float(w[inside][face].sum()) >= SIDES_SHARE * float(L.sum())


def wall_like(a):
    """Whether a survey area takes a wall's heights (wall_face): a wall; or a paved strip off the lidar, a wall's
    thickness across (WALL_WIDE), whose outline climbs a wall (climbs()) or has a wall's foot and top as its two sides
    (two_sided()). 46-128 paved areas a line are such strips
    under 1 m across, 6-35 more up to 2.5 m (parapets and low walls along paths: line 17 area 4189 at (1194, 2409),
    line 23 area 956 at (-1117, 806)): their foot's side and their top's triangulated to a leaning sheet, 0.03-0.17 ha
    a line steeper than 1:1 (#697)."""
    if a["c"] == "wall":
        return True
    return a["c"] == "paved" and not a.get("g") and wall_width(a) <= WALL_WIDE and (climbs(a) or two_sided(a))


def wall_face(ring_segs, x, y, tx, ty):
    """Heights of a survey wall area's corners (x, y), each in a triangle with centre (tx, ty), and which of them were
    lifted off the outline: (z, lifted). Where the area's two sides there part by WALL_FACE or more it is a retaining
    wall: its top is level at the higher side's height right across, and a corner on the lower side's outline stands at
    the top too (`lifted`: the weld keeps it apart from the ground at its foot, an upright face). Below WALL_FACE, and
    where it is over WALL_WIDE across there (and for a whole area that wide, wall_width: the build), as across_outline:
    the bastion at Strahov (line 23, area 860: 16.5 m up over 5 m across, 3.7 m as a whole) is a battered face, and level
    across at its top it moved 4,000 corners by up to 16.5 m. Chotkova's road wall (line 23, area 842: its foot's side at 205.3 m, 1.7 m from its top's at 208.5)
    leaned as a ramp between its sides where a stone wall stands with a footpath on its top (the maintainer's
    photo, #697)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    vx, vy = np.asarray(tx, float) - x, np.asarray(ty, float) - y
    n = np.maximum(np.hypot(vx, vy), 1e-9)
    step = np.minimum(WALL_IN, n / 2)
    z1, d1, z2, d2 = _sides(ring_segs, x + vx / n * step, y + vy / n * step)
    _, d0, _, _ = _sides(ring_segs, x, y)
    with np.errstate(invalid="ignore"):
        between = np.where(np.isfinite(d2) & (d0 > 1e-6), (z1 * d2 + z2 * d1) / np.maximum(d1 + d2, 1e-12), z1)
        face = np.isfinite(d2) & (np.abs(z1 - z2) >= WALL_FACE) & (d1 + d2 <= WALL_WIDE)
        z = np.where(face, np.fmax(z1, z2), between)
        lifted = face & (d0 <= WALL_ON) & (z2 > z1)
    return z, lifted


LOW_WALL = 0.1  # m: a wall's corner this far over the ground at its point stands apart from it (a kerb's step is STEP)


def standing(cx, cy, z, wall, street):
    """Which wall corners (`wall`, of all corners (cx, cy) with heights z) stand LOW_WALL or more over the lowest
    street corner (`street`: one on a street's own surface) at their point: the weld keeps them apart from the street
    there, an upright side. Not from the lidar's ground or the terrain: at a wall those read the raster's smear, and
    welded to the wall's top they are right; kept apart, the bank behind the wall under Letná (line 17 (91, 805.84))
    stood 1.4 m under the wall's top in a trench (#776). A wall under WALL_FACE
    took its heights between its two sides and was welded with whatever it shared a point with: the quay's low wall at
    line 17 (-755.8, -1827), area 1086 (0.18 m across, its outline 0.5 m over the ground at the median), lay as a flat
    strip. The maintainer chose upright, by the survey's own heights, on pictures of alpha-4, which drew such walls as
    low boxes, against main (#696)."""
    out = np.zeros(len(cx), bool)
    wall = np.asarray(wall, bool)
    z = np.asarray(z, float)
    if not wall.any():
        return out
    key = np.round(np.asarray(cx) * Q).astype(np.int64) * 10_000_000_000 + np.round(np.asarray(cy) * Q).astype(np.int64)
    oth = np.flatnonzero(~wall & np.asarray(street, bool) & np.isfinite(z))
    if not len(oth):
        return out
    ko, inv = np.unique(key[oth], return_inverse=True)
    low = np.full(len(ko), np.inf)
    np.minimum.at(low, inv, z[oth])
    w = np.flatnonzero(wall & np.isfinite(z))
    j = np.clip(np.searchsorted(ko, key[w]), 0, len(ko) - 1)
    hit = ko[j] == key[w]
    out[w[hit]] = z[w[hit]] - low[j[hit]] >= LOW_WALL
    return out


THIN_WALL = 1.0  # m: a survey wall area this far across or less is a wall's thickness in plan (wall_lines.STRIP)
ROAD_GRADE = 0.2  # rise over run: a road's own grade towards a wall is held to this (a garage ramp's 14-17 %); a
# steeper reading is another wall's smear, and the surface runs level instead
SMEAR_MIN = 0.05  # m: a road's corner by a wall this near its surface carried on from past the smear is left as it is
SMEAR_TRUST = 1.0  # m: the road's surface out there this far off IPR is not the ground's (a deck's level over it)


def thin_walls(D, most=THIN_WALL):
    """The outline edges of the survey's level-0 wall areas up to `most` across (wall_width): (n, 2, 2)."""
    segs = []
    for a in D["areas"]:
        if a.get("c") != "wall" or a.get("l", 0) != 0 or len(a["r"]) < 3 or wall_width(a) > most:
            continue
        for r in [a["r"]] + a.get("h", []):
            for i in range(len(r)):
                p, q = r[i], r[(i + 1) % len(r)]
                if (p[0], p[1]) != (q[0], q[1]):
                    segs.append([p[:2], q[:2]])
    return np.asarray(segs, float).reshape(-1, 2, 2)


STAIRS_EDGE_STEP = 1.0  # m between the samples along a stairs edge where the ground's step across it is read


def stairs_edges(D, lidar):
    """The outline edges of the survey's level-0 stairs areas sunk under the ground beside them, a stair well's rim
    (n, 2, 2): IPR STAIRS_INSET inside wall_lines.STEP or more under IPR WALL_HOLD outside, at a sample every
    STAIRS_EDGE_STEP along the edge. There IPR's 1 m raster smears the well over a road's last metre and a half as it
    smears a wall's face: beside the well of stairs 7778, line 17 (-1665.6, -9080.4), the stairs' side surveyed at the
    road's 212.1 m and the steps 3.5 m under it 0.5 m inside, the road's surface fell from 211.24 m 0.5 m out to
    209.57 m at the rim (#653). The road keeps its own surface from past the smear there (off_the_smear, steep=False:
    a road steeper than ROAD_GRADE out there is left). Read at every stairs edge, roads on slopes beside flights moved:
    at a flight's foot on line 9 (-2813.07, -1401.87) a corner between the foot and a side took the road's level 1.5 m
    out across both, 222.47 m where IPR reads 222.95 m (groundPlaces stairs-beside-a-building); a parking area on a
    bank beside a flight, line 22 (1857.9, -2311.0), 1.86 m; a bank falling 2.7 m in 3 m beside a flight on line 9
    (-3701.7, -1332.0), 1.7 m."""
    import wall_lines
    segs, pts, nrm, own = [], [], [], []
    for a in D["areas"]:
        if a.get("c") != "stairs" or a.get("l", 0) != 0 or len(a.get("r") or []) < 3:
            continue
        g = shapely.Polygon([q[:2] for q in a["r"]])
        g = g if g.is_valid else shapely.make_valid(g)
        r = a["r"]
        for k in range(len(r)):
            p, q = np.array(r[k][:2], float), np.array(r[(k + 1) % len(r)][:2], float)
            e = q - p
            L = float(np.hypot(*e))
            if L <= 0:
                continue
            n = np.array([-e[1], e[0]]) / L
            if not g.contains(shapely.Point(*((p + q) / 2 + n * 0.05))):
                n = -n   # (n into the stairs)
            m = max(1, int(round(L / STAIRS_EDGE_STEP)))
            t = (np.arange(m) + 0.5) / m
            pts.append(p + e * t[:, None])
            nrm.append(np.repeat(n[None], len(t), 0))
            own += [len(segs)] * len(t)
            segs.append([p, q])
    if not segs:
        return np.zeros((0, 2, 2))
    P, N = np.concatenate(pts), np.concatenate(nrm)
    zi = np.asarray(lidar(*(P + N * STAIRS_INSET).T), float)
    zo = np.asarray(lidar(*(P - N * WALL_HOLD).T), float)
    with np.errstate(invalid="ignore"):
        step = zo - zi >= wall_lines.STEP
    keep = np.unique(np.asarray(own)[step])
    return np.asarray(segs, float)[keep].reshape(-1, 2, 2)


def kerb_walls(D, road_at, lidar):
    """The survey's sidewalks' kerb edges that are a wall's top (street_profile.wall_tops: their own height stands
    over the road beyond them, road_at(x, y) its surface, and is the ground's inside the sidewalk, lidar(x, y)), as
    edges (n, 2, 2): the survey has no wall area along such
    an edge, and the road at its foot carries the raster's smear of the wall as at any wall's (off_the_smear). The
    garage ramp's side along the sidewalk on Na Vápence, line 37 (3868, -19): the ramp's edge 258.84-259.35 m where
    the ramp lies at 257.9 m, a spike in the corner by the door (#779)."""
    import street_profile
    segs = []
    edges, walk = street_profile.kerb_edges(D)
    for q, _, own, wall_ok, n in edges:   # (across each point's own edge, as street_profile.sidewalks reads it)
        if not wall_ok:   # (an edge too short for a wall's: street_profile.WALL_EDGE_MIN)
            continue
        top, e = street_profile.wall_tops(q, n, own, road_at(*(q - n * 0.5).T), lidar(*(q + n * street_profile.SW_KERB_SMEAR).T),
                                          street_profile.runs_in(walk, q, n, street_profile.SW_KERB_SMEAR + 0.5),
                                          np.column_stack([lidar(*(q + n * v).T) for v in street_profile.KERB_NEAR]))
        if top.any():
            segs.append(e[:, :, :2])
    return np.concatenate(segs) if segs else np.zeros((0, 2, 2))


def off_the_smear(walls, x, y, tx, ty, z, own, lidar=None, steep=True):
    """Heights z of a road's corners (x, y), each in a triangle with centre (tx, ty), with those within WALL_HOLD of a
    wall's outline (walls: thin_walls up to WALL_WIDE across, kerb_walls; stairs_edges) set to the road's own surface WALL_HOLD out
    from the outline on their side (own(px, py), NaN where the road has none there: the corner is left), run on to the
    corner at the surface's grade between there and twice as far out (up to ROAD_GRADE; level where it has no surface
    that far, or a steeper one),
    where that is SMEAR_MIN or more off its height: (z, which ones). (Whether the raster steps across the wall is not
    asked: read past the wall's end beside another wall, it showed none.) Where the surface out there lies SMEAR_TRUST
    or more off IPR (lidar(px, py)) the corner is left: the street surface follows the tracks onto a deck, and by the
    Modřany viaduct's abutment, line 17 (-2385, -9250), a road's corner beside the ramp's wall read the deck's level
    1.5 m out, 5.2 m over it. In a corner of two walls the point out from one lies in the other's
    smear: it is moved out to WALL_HOLD from that one too, and the surface runs level from there. Of the edges near a
    corner it takes the nearest whose point out its triangle's centre sees without a wall between: at a wall's end
    the short edge across it points through the wall (the road behind the door's wall, at the wall's end, read the
    pit: 259.38 m for 260.9).
    The generated road surface follows IPR, whose 1 m raster spreads a wall's face over 1-1.5 m, and nothing held it:
    at the foot of the wall over the garage ramp's door on Na Vápence, line 37 (3871, -18), wall area 1419 (0.26 m
    across, its top alone surveyed), the ramp rose from 258.00 m 1 m before the wall to 258.76 m at it, a toothed
    foot, and the road behind the wall fell from 260.91 to 259.32 m towards it (#779). The raster smears a wall's face
    so whatever the wall's thickness in plan: on batch E's ground 144 road corners on a wall's outline stood 0.3-2.3 m
    over their road 0.5 m in at walls 1-2.5 m across (lines 17, 22 and 23), and 2 at walls up to 1 m, which this read
    alone. Under Vyšehrad's rock, line 17 (-594.7, -2879.0), the road along wall 1997 (1.12 m across) rose from 187.2 m
    0.5 m out to 188.43 m at the foot (#653). Past WALL_WIDE an area is a battered face, not a wall's thickness. A
    sidewalk's edge on a wall is held by the street surface itself (street_profile.sidewalks, #653).
    steep=False leaves a corner whose surface out there is steeper than ROAD_GRADE (or not there) instead of running
    level from it (stairs_edges)."""
    z = np.array(z, float)
    held = np.zeros(len(z), bool)
    s = np.flatnonzero(np.isfinite(z))
    if not len(walls) or not len(s):
        return z, held
    a, b = walls[:, 0], walls[:, 1]
    tree = shapely.STRtree(shapely.linestrings(walls))
    pi, si = tree.query(shapely.points(x[s], y[s]), predicate="dwithin", distance=WALL_HOLD)
    if not len(pi):
        return z, held
    e = b[si] - a[si]
    l2 = np.maximum((e ** 2).sum(1), 1e-12)
    t = np.clip(((x[s][pi] - a[si, 0]) * e[:, 0] + (y[s][pi] - a[si, 1]) * e[:, 1]) / l2, 0, 1)
    c = s[pi]
    ta, tb = turning(a, b)
    fx, fy, ux, uy = out_of(a[si], b[si], t, x[c], y[c], tx[c], ty[c], ta[si], tb[si])  # (the corner's side of the edge)
    d = np.hypot(x[c] - fx, y[c] - fy)
    qx, qy = fx + ux * WALL_HOLD, fy + uy * WALL_HOLD
    moved = np.zeros(len(c), bool)
    rk = ties.segments(a, b)  # (of edges as near, the first by where they lie, not by the tree's order: #812)
    for _ in range(2):
        (k, j), dj = ties.nearest(tree, rk, shapely.points(qx, qy), max_distance=WALL_HOLD - 0.05, return_distance=True)
        k, j, dj = k[dj > 1e-6], j[dj > 1e-6], dj[dj > 1e-6]
        if not len(k):
            break
        ej = b[j] - a[j]
        tj = np.clip(((qx[k] - a[j, 0]) * ej[:, 0] + (qy[k] - a[j, 1]) * ej[:, 1]) / np.maximum((ej ** 2).sum(1), 1e-12), 0, 1)
        gx, gy = a[j, 0] + ej[:, 0] * tj, a[j, 1] + ej[:, 1] * tj
        qx[k], qy[k] = gx + (qx[k] - gx) / dj * WALL_HOLD, gy + (qy[k] - gy) / dj * WALL_HOLD
        moved[k] = True
    sees = np.ones(len(c), bool)
    li, _ = tree.query(shapely.linestrings(np.stack([np.column_stack([tx[c], ty[c]]), np.column_stack([qx, qy])], 1)),
                       predicate="intersects")
    sees[np.unique(li)] = False
    # (of edges as near, the one whose line runs nearest the corner's triangle, then by place: own_side's tie, #812)
    o = np.lexsort((rk[si], ties.across(tx[c], ty[c], a[si], b[si]), d, ~sees, pi))  # (per corner, its nearest edge with a clear point out)
    o = o[np.r_[True, pi[o][1:] != pi[o][:-1]]]
    o = o[sees[o]]
    c, fx, fy, ux, uy, d, qx, qy, moved = (v[o] for v in (c, fx, fy, ux, uy, d, qx, qy, moved))
    zq = np.asarray(own(qx, qy), float)
    with np.errstate(invalid="ignore"):
        g0 = (zq - np.asarray(own(fx + ux * 2 * WALL_HOLD, fy + uy * 2 * WALL_HOLD), float)) / WALL_HOLD
        g = np.where((np.abs(g0) <= ROAD_GRADE) & ~moved, g0, 0.0)
    zn = zq + g * (WALL_HOLD - d)
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(zn) & (np.abs(zn - z[c]) >= SMEAR_MIN)
        if lidar is not None:
            ok &= np.abs(zq - np.asarray(lidar(qx, qy), float)) < SMEAR_TRUST
        if not steep:
            ok &= np.abs(g0) <= ROAD_GRADE
    z[c[ok]] = zn[ok]
    held[c[ok]] = True
    return z, held


def ring_segments(a):
    """A survey area's outline edges with heights at both ends: (n, 2, 3)."""
    segs = []
    for r in [a["r"]] + a.get("h", []):
        for i in range(len(r)):
            p, q = r[i], r[(i + 1) % len(r)]
            if p[2] is not None and q[2] is not None and (p[0], p[1]) != (q[0], q[1]):
                segs.append([p[:3], q[:3]])
    return np.asarray(segs, float).reshape(-1, 2, 3)


def snap_to_walls(D, x, y, z, street, walls=None):
    """Heights `z` of points (x, y) with each `street` one on a level-0 survey wall's or stairs' outline (wall_areas:
    a paved strip that is a wall's face too, as a wall, #786) set to the
    outline's height there (along the edge it lies on, between its ends), the nearest within WALL_SNAP of its own. The
    street surface reads IPR, whose 1 m raster spreads a wall's face over 1-2 m; outranking the wall in the weld, it set
    the wall's top along Krejcárek's ramp (line 37 (3929, 331)) to its own heights, a fringe of 3 cm steps (#653). A wall
    holds its top and its foot at one place: of the two, the one within WALL_SNAP; past it is a level the street surface
    does not meet, and its step stays."""
    z = np.array(z, float)
    a, b, reach = [], [], []
    for ar in (D["areas"][i] for i in (wall_areas(D) if walls is None else walls)):
        for r in [ar["r"]] + ar.get("h", []):
            for i in range(len(r)):
                p, q = r[i], r[(i + 1) % len(r)]
                if p[2] is not None and q[2] is not None:
                    a.append(p[:3])
                    b.append(q[:3])
                    # (a wall's top LOW_WALL or more over the street is a low wall standing, not the street's edge: by
                    # the cheek walls at Krejcárek's ramp, line 37 s 2963-2978, the platform climbed to their tops, #776)
                    reach.append(WALL_SNAP if ar["c"] == "stairs" else LOW_WALL)
    s = np.flatnonzero(street & np.isfinite(z))
    if not a or not len(s):
        return z
    a, b = np.asarray(a, float), np.asarray(b, float)
    tree = shapely.STRtree(shapely.linestrings(np.stack([a[:, :2], b[:, :2]], 1)))
    pi, si = tree.query(shapely.points(x[s], y[s]), predicate="dwithin", distance=WALL_ON)
    if not len(pi):
        return z
    e = b[si, :2] - a[si, :2]
    t = np.clip(((x[s][pi] - a[si, 0]) * e[:, 0] + (y[s][pi] - a[si, 1]) * e[:, 1]) / np.maximum((e ** 2).sum(1), 1e-12), 0, 1)
    zw = a[si, 2] + (b[si, 2] - a[si, 2]) * t
    up = zw - z[s][pi]
    d = np.abs(up)
    lim = np.asarray(reach, float)[si]
    # (per point, its nearest height first; of heights as near, the first segment by where it lies: ties.py, #812)
    o = np.lexsort((ties.segments(a, b, a[:, 2], b[:, 2], np.asarray(reach, float))[si], d, pi))
    pi, zw, up, lim = pi[o], zw[o], up[o], lim[o]
    first = np.r_[True, pi[1:] != pi[:-1]]
    pi, zw, up, lim = pi[first], zw[first], up[first], lim[first]
    near = (up >= -WALL_SNAP) & (up <= lim)  # (down to a wall's foot as before; up only to what is no wall standing)
    z[s[pi[near]]] = zw[near]
    return z


def plane(tri, x, y):
    """Heights on the planes of triangles (n, 3, 3) at (x, y), barycentric."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    d = np.where(np.abs(d) < 1e-12, 1e-12, d)
    w0 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / d
    w1 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / d
    return w0 * a[:, 2] + w1 * b[:, 2] + (1 - w0 - w1) * c[:, 2]


STREETS = {}  # {line: {(i, j): (x0, y1, road, sidewalk)}}: street squares built in this process, read in place of the
# file's (ground_place.py --streets, street_profile.rebuilt)


class Streets:
    """The generated street surface (data/lineN.streets.*, #512): road and sidewalk heights on its grid, bilinear, the
    nearest cell of the class within NEAR cells where a point lies on the class's edge. The squares of STREETS[ln] take
    the place of the file's."""
    NEAR = 2

    def __init__(self, ln, within=None):
        import street_profile
        try:
            self.sq, self.meta = street_profile.read_streets(ln, ROOT, within)
        except OSError:
            self.sq, self.meta = {}, None
        if STREETS.get(str(ln)):
            self.sq = {**self.sq, **STREETS[str(ln)]}
            self.meta = self.meta or {"cell": 300.0, "grid": street_profile.SW_CELL,
                                      "side": int(round(300.0 / street_profile.SW_CELL))}

    def at(self, kind, x, y):
        out = np.full(len(x), np.nan)
        if not self.meta:
            return out
        cell, g, n = self.meta["cell"], self.meta["grid"], self.meta["side"]
        k = 2 if kind == "road" else 3
        i = np.floor(x / cell).astype(int)
        j = np.floor(y / cell).astype(int)
        for key in set(zip(i.tolist(), j.tolist())):
            if key not in self.sq:
                continue
            m = (i == key[0]) & (j == key[1])
            x0, y1 = self.sq[key][0], self.sq[key][1]
            Z = self.sq[key][k]
            c = (x[m] - x0) / g - 0.5
            r = (y1 - y[m]) / g - 0.5
            c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
            fc, fr = c - c0, r - r0

            def cellz(rr, cc, Z=Z):
                ok = (rr >= 0) & (rr < n) & (cc >= 0) & (cc < n)
                v = np.full(len(rr), np.nan)
                v[ok] = Z[rr[ok], cc[ok]]
                return v
            a, b = cellz(r0, c0), cellz(r0, c0 + 1)
            cc_, d = cellz(r0 + 1, c0), cellz(r0 + 1, c0 + 1)
            z = (a * (1 - fc) + b * fc) * (1 - fr) + (cc_ * (1 - fc) + d * fc) * fr
            bad = np.isnan(z)
            if bad.any():  # (an edge: the nearest cell of the class)
                rr, cc = np.round(r[bad]).astype(int), np.round(c[bad]).astype(int)
                best = np.full(bad.sum(), np.nan)
                bd = np.full(bad.sum(), np.inf)
                for dr in range(-self.NEAR, self.NEAR + 1):
                    for dc in range(-self.NEAR, self.NEAR + 1):
                        v = cellz(rr + dr, cc + dc)
                        dd = (rr + dr - r[bad]) ** 2 + (cc + dc - c[bad]) ** 2
                        better = np.isfinite(v) & (dd < bd)
                        best[better], bd[better] = v[better], dd[better]
                z[bad] = best
            out[m] = z
        return out


# ---------------------------------------------------------------- faces
def rail_lines(beds, outline):
    """The rails of every drawn track and its rows' lines across the bed (edge to edge, CROSS_EXT m past each edge), inside
    the beds' outline on the ground: the rails and the rows close cells as the page's bed quads do. (A rail alone would
    end inside the outline at a track's join or end, and polygonize drops what closes no face: on line 37, 6,307 rail
    points had no vertex within 1.25 m.) And where the bed's style may change inside the outline (#676): a line across
    the bed where a track's style changes (bed_surface.Beds.style_runs), and every bed's edges inside the outline (at a
    fork, a switch, between paired tracks), so each face lies in one style (Beds.style_at)."""
    out = []
    outline = free(outline)   # (and so the rows, the rails and the beds' edges end where they cross it)
    runs = beds.style_runs()
    for k, rows in enumerate(beds.rows):
        if len(rows) < 2:
            continue
        for j in (1, 2):
            out.append(shapely.LineString([(x + nx * off[j], y + ny * off[j]) for x, y, nx, ny, off, _ in rows]))
        for x, y, nx, ny, off, _ in rows:
            out.append(across(x, y, nx, ny, off))
        acc = beds.acc(k)
        for a in runs[k][0][1:].tolist():
            r = min(max(int(np.searchsorted(acc, a, "right")) - 1, 0), len(rows) - 2)
            v = (a - acc[r]) / ((acc[r + 1] - acc[r]) or 1)
            A, B = rows[r], rows[r + 1]
            out.append(across(*[A[q] * (1 - v) + B[q] * v for q in range(4)], [p * (1 - v) + q * v for p, q in zip(A[4], B[4])]))
    out += bed_edges(beds, outline)
    if not out:
        return []
    clipped = on_um(clip_lines(np.array(out, dtype=object), outline))
    return [g for g in shapely.get_parts(clipped) if g.geom_type == "LineString" and g.length > 1e-3]


CLIP_CELL, CLIP_SHORT = 200.0, 25.0  # m: the cells an area is cut into for its short lines; a line this long at most is one


def clip_lines(lines, area, cell=None, short=None):
    """shapely.intersection(lines, area) for many lines and one large area: a line no longer than `short` (CLIP_SHORT,
    either way of its box) against the area within the `cell` (CLIP_CELL) its box's centre lies in and `short` round
    it, a longer one against the whole. GEOS reads the whole area for every line: the beds' rows, 5 m long, against
    the beds' outline of the whole box took the square of what the box holds, 22 s for 3 x 3 tiles and 293 s for
    6 x 6 (#715). A line lies half of `short` or more inside its cell's piece, so what it meets there is the area's
    own outline: the same points, within a crossing's last bits (on the µm the same, on_um). The area with no grid
    of its own (free): with one, GEOS adds points along a line by the whole area, and a cell's piece gives others."""
    cell, short = cell or CLIP_CELL, short or CLIP_SHORT
    lines = np.asarray(lines, dtype=object)
    out = np.empty(len(lines), dtype=object)
    if not len(lines):
        return out
    b = shapely.bounds(lines)
    few = ((b[:, 2] - b[:, 0]) <= short) & ((b[:, 3] - b[:, 1]) <= short) & np.isfinite(b).all(1)
    if (~few).any():
        out[~few] = shapely.intersection(lines[~few], area)
    if not few.any():
        return out
    ix = np.floor((b[:, 0] + b[:, 2]) / 2 / cell).astype(np.int64)
    iy = np.floor((b[:, 1] + b[:, 3]) / 2 / cell).astype(np.int64)
    at = {}
    for k in np.nonzero(few)[0].tolist():
        at.setdefault((int(ix[k]), int(iy[k])), []).append(k)

    def cut(g, i0, j0, i1, j1):
        """g (the area within cells i0..i1, j0..j1 and `short` round them) down to each wanted cell's piece."""
        want = [c for c in at if i0 <= c[0] <= i1 and j0 <= c[1] <= j1]
        if not want or g.is_empty:
            for c in want:
                out[at[c]] = shapely.intersection(lines[at[c]], g)
            return
        if i0 == i1 and j0 == j1:
            out[at[(i0, j0)]] = shapely.intersection(lines[at[(i0, j0)]], g)
            return
        if i1 - i0 >= j1 - j0:
            m = (i0 + i1) // 2
            halves = ((i0, j0, m, j1), (m + 1, j0, i1, j1))
        else:
            m = (j0 + j1) // 2
            halves = ((i0, j0, i1, m), (i0, m + 1, i1, j1))
        for h in halves:
            if any(h[0] <= c[0] <= h[2] and h[1] <= c[1] <= h[3] for c in want):
                cut(g.intersection(shapely.box(h[0] * cell - short, h[1] * cell - short, (h[2] + 1) * cell + short, (h[3] + 1) * cell + short)), *h)
    cs = list(at)
    cut(area, min(c[0] for c in cs), min(c[1] for c in cs), max(c[0] for c in cs), max(c[1] for c in cs))
    return out


def across(x, y, nx, ny, off):
    """A bed's line across at a row: edge to edge through its rails, CROSS_EXT m past each edge."""
    a, b = off[0] - CROSS_EXT, off[3] + CROSS_EXT
    return shapely.LineString([(x + nx * a, y + ny * a), (x + nx * off[1], y + ny * off[1]),
                               (x + nx * off[2], y + ny * off[2]), (x + nx * b, y + ny * b)])


def bed_edges(beds, outline):
    """Every ground bed's two edges where they lie inside the beds' outline, more than EDGE_APART m from the outline's
    boundary and from an earlier track's edge (one line where two lie on each other, as paired tracks' edges at the
    middle of the strip between them: two lines mm apart would leave slivers), each piece's ends joined to the nearest
    point of what it was cut back from (the outline, the other edge), so it closes faces."""
    if outline.is_empty:
        return []
    edges, owner = [], []
    for k, rows in enumerate(beds.rows):
        if len(rows) < 2 or beds.tracks[k].get("b"):
            continue
        for j in (0, 3):
            edges.append(shapely.LineString([(x + nx * off[j], y + ny * off[j]) for x, y, nx, ny, off, _ in rows]))
            owner.append(k)
    if not edges:
        return []
    bound = list(chunks([outline.boundary]))
    ref = np.array(bound + edges, dtype=object)
    ref_owner = np.array([-1] * len(bound) + owner)
    tree = shapely.STRtree(ref)
    out = []
    for e, k in zip(edges, owner):
        inside = e.intersection(outline)
        if inside.is_empty:
            continue
        near = tree.query(inside, predicate="dwithin", distance=EDGE_APART)
        near = near[ref_owner[near] < k]  # (the outline, and the edges of earlier tracks; a track's own other edge is apart)
        if len(near):
            # (the outline as it lies round the edge, whatever chunks hold it: chunked, the outline's ring is cut every
            # 64 points from where it starts, and that goes by the box. A chunk came within EDGE_APART of a bed's edge
            # or not by where it ended, and the edge's end joined an outline vertex 9 cm on in a 6 x 6 block's box and
            # not in the 5 x 5's: (-2164.208, 1080.736) by tile e-1490_n-2084, a vertex in one build only, #715)
            win = inside.buffer(4 * EDGE_APART)
            ring = tree.query(win, predicate="intersects")
            ring = ring[ref_owner[ring] < 0]
            near_g = np.array([shapely.intersection(ref[i], win) for i in ring.tolist()] +
                              [ref[i] for i in near.tolist() if ref_owner[i] >= 0], dtype=object)
            near_g = near_g[~shapely.is_empty(near_g)]
            inside, others = cut_back(inside, near_g) if len(near_g) else (inside, None)
        else:
            others = None
        for g in shapely.get_parts(inside):
            if g.geom_type != "LineString" or g.length < EDGE_APART:
                continue
            c = shapely.get_coordinates(g)
            if others is not None:  # (each end that was cut back joined to what cut it)
                ends = []
                for p in (c[0], c[-1]):
                    q = shapely.ops.nearest_points(shapely.Point(p), others)[1]
                    ends.append((q.x, q.y) if q.distance(shapely.Point(p)) < 2 * EDGE_APART else None)
                c = np.vstack(([ends[0]] if ends[0] else []) + [c] + ([ends[1]] if ends[1] else [])) if any(ends) else c
            out.append(shapely.LineString(c))
    return out


def by_key(keys, mask):
    """[(key, the indexes where `mask` holds and keys is that key, ascending)], the keys ascending: what a mask per key
    picks, found once. A mask over every corner for each area took the square of what the box holds: the heights of a
    6 x 6 block 932 s, 7 times a 3 x 3's for 3 times the area (#715)."""
    idx = np.flatnonzero(mask)
    if not len(idx):
        return []
    o = np.argsort(keys[idx], kind="stable")
    idx, ks = idx[o], keys[idx][o]
    cut = np.flatnonzero(ks[1:] != ks[:-1]) + 1
    return [(k.item(), g) for k, g in zip(ks[np.concatenate([[0], cut])], np.split(idx, cut))]


def mm_points(x, y):
    """The distinct points of (x, y) on the mm grid: (their x, their y, each input's index into them), sorted by the
    grid and taken from it. A point's copies (a corner of each face round it) lie a float's noise apart, and the first
    of them by the order they came in, which the box sets, read the water's level, the rail or a meeting edge's
    distances there; at a half mm that turns a height either way (#812's on_grid, #865)."""
    X, Y = np.round(x * Q).astype(np.int64), np.round(y * Q).astype(np.int64)
    _, first, inv = np.unique(X * 10_000_000_000 + Y, return_index=True, return_inverse=True)
    return X[first] / Q, Y[first] / Q, inv.ravel()


def lowest_at(keys, z):
    """Per distinct key (a point on the mm grid), the lowest of its heights: (the sorted keys, their heights), whatever
    the order they come in."""
    o = np.lexsort((z, keys))
    k, first = np.unique(keys[o], return_index=True)
    return k, z[o][first]


def cut_back(line, others):
    """A line less what lies within EDGE_APART of other lines, and those lines as one geometry: (the rest, the others).
    The others merged where only two meet: the union leaves a node where a ring starts, and the buffer's coarse caps
    there cut differently from its join; rasinovo-quay's small outline ring started at a corner 5 cm off a bed's edge in
    the larger box, and the edge's end moved 0.25 mm, #812."""
    others = shapely.line_merge(shapely.union_all(others))
    return line.difference(others.buffer(EDGE_APART, quad_segs=2)), others


def chunks(lines, most=64):
    """The lines as LineStrings of at most `most` vertices: a ring around a big piece (the beds' outline, a survey area)
    has a box as big as the piece, and every square's query found it."""
    parts = shapely.get_parts(np.asarray(lines, dtype=object))
    polygons = shapely.get_type_id(parts) == shapely.GeometryType.POLYGON
    parts[polygons] = shapely.boundary(parts[polygons])
    parts = shapely.get_parts(parts)
    parts = parts[shapely.get_num_coordinates(parts) >= 2]
    if not len(parts):
        return parts
    # Most parts are short lattice lines. Rebuild them together from xy to drop any precision model,
    # keeping the original order for noding. Only long lines need overlapping slices.
    size = shapely.get_num_coordinates(parts)
    count = 1 + (size - 2) // (most - 1)
    start = np.cumsum(count) - count
    out = np.empty(count.sum(), object)
    short = size <= most
    if short.any():
        xy, index = shapely.get_coordinates(parts[short], return_index=True)
        out[start[short]] = shapely.linestrings(xy, indices=index)
    for k in np.flatnonzero(~short):
        c = shapely.get_coordinates(parts[k])
        for j, i in enumerate(range(0, len(c) - 1, most - 1)):
            out[start[k] + j] = shapely.LineString(c[i:i + most])
    return out


def tile_faces(rect, lines_tree, lines, kept_tree, kept_tris):
    """The faces of one square: its lines (and its border) noded and polygonized, those inside a terrain triangle kept
    whole left out (that triangle is the mesh there)."""
    R = shapely.box(*rect)
    idx = lines_tree.query(R, predicate="intersects")
    parts = [shapely.clip_by_rect(lines[i], *rect) for i in idx.tolist()]
    parts = [g for g in parts if not g.is_empty]
    # (in an order by place, not the tree's: noded on the grid, the union's grouping goes by its inputs' order, and with
    # the box's lines the tree hands them over in another. A crossing computed another way rounded to the next mm:
    # street-over-an-underpass had a street's point 0.6 cm apart in the two boxes, line 9 (-1488, -1526) 4 triangles, #812)
    if parts:
        parts = [parts[i] for i in np.argsort(ties.by_place(parts), kind="stable")]
    # (the border with every point a line meets it at, and every vertex within BORDER_NEAR of it put onto it, from the
    # lines of both squares beside it: snap-rounding nodes a line ending a hair from the border onto it, in the square
    # it lies in only; both borders must hold the same points, or they differ: a T-junction)
    border = R.boundary
    near = lines_tree.query(R.buffer(BORDER_NEAR, join_style="mitre"), predicate="intersects")
    near = near[shapely.dwithin(lines[near], border, BORDER_NEAR)] if len(near) else near
    hits = np.zeros((0, 2))
    if len(near):
        cut = shapely.get_coordinates(shapely.intersection(border, lines[near]))
        v = shapely.get_coordinates(lines[near])
        close = v[shapely.dwithin(shapely.points(v), border, BORDER_NEAR)]
        onto = shapely.get_coordinates(shapely.line_interpolate_point(border, shapely.line_locate_point(border, shapely.points(close)))) if len(close) else np.zeros((0, 2))
        hits = np.vstack([cut.reshape(-1, 2), onto.reshape(-1, 2)])
    if len(hits):
        ring = shapely.get_coordinates(border)[:-1]
        t = np.concatenate([shapely.line_locate_point(border, shapely.points(ring)), shapely.line_locate_point(border, shapely.points(hits))])
        pts = np.vstack([ring, hits])
        t[:len(ring)][0] = 0.0
        o = np.argsort(t, kind="stable")
        pts = pts[o]
        keep = np.concatenate([[True], np.hypot(*np.diff(pts, axis=0).T) > 1e-9])
        border = shapely.LineString(np.vstack([pts[keep], pts[:1]]))
    # (noded on the mm grid, snap-rounded: every face's vertex on the grid the file keeps, so no two vertices a hair
    # apart make slivers that collapse to zero-area triangles when rounded, line 37 had three edges used four times)
    # (not through the µm as the pieces are, ground_partition.on_grid: a segment passing a hot pixel's edge within a µm
    # snapped through it or not by that rounding, and 388 of a square's 14,355 faces came out another way, #812)
    noded = shapely.union_all([border] + parts, grid_size=1 / Q) if parts else shapely.set_precision(border, 1 / Q)
    faces = np.asarray(shapely.get_parts(shapely.polygonize(shapely.get_parts(noded))))
    if not len(faces):
        return faces
    faces = faces[shapely.area(faces) > 0]
    if kept_tree is not None and len(faces):
        pi, _ = kept_tree.query(shapely.point_on_surface(faces), predicate="intersects")
        drop = np.zeros(len(faces), bool)
        drop[pi] = True
        faces = faces[~drop]
    # Noding can rotate a ring when a distant line enters the tile. Co-circular corners then take the other
    # Delaunay diagonal, moving the surface between them on a slope (#738). Give each ring one start and winding.
    return shapely.normalize(faces)


BELT_SIDE = 0.75  # m from their shared edge the tram belt's and the road's street surface are read, each on its own
# side: past the cells the step runs through (the surface's cells are 0.5 m, read between their centres)


def belt_kerbs(x, y, tx, ty, z, road, tram, surface, step):
    """Heights z of corners (x, y), each in a triangle with centre (tx, ty), with the road's corners (`road`) at a
    raised tram belt's edge on the road's own level: (z, the road corners that keep it: a kerb). The street build
    leaves a kerb in its surface where the tram's belt stands over the road beside it (street_profile.raised_bed,
    bed_kerb), but at the edge the two areas share a point, the tram's area ranks first there and the road's corner
    took its height: the road ramped up to the belt over its last face, up to 5 m, or stepped by chance where a
    lattice line fell near (Vinohradská from Olšanské hřbitovy to Flora, line 9 (3333, -1478): 269.36 to 269.53 m over
    2 m; seen mostly on corridors with a kerb, #606).
    - At a point the road's and the tram's (`tram`) corners share, each side's surface is read BELT_SIDE from the
      point towards its triangle's centre, no farther than the centre: the lowest of the road's readings and the
      highest of the tram's (a reading short of BELT_SIDE lies in the step's cells, between the two).
    - Where the tram's side stands more than `step` over the road's (data/truth.json raised-belt: over it the belt's
      edge is a kerb), the road's corners there take the road's reading and keep it in the weld; the tram's corners
      take the tram's.
    `surface(x, y)`: the street surface's road level."""
    z = np.array(z, float)
    kerb = np.zeros(len(z), bool)
    road, tram = np.asarray(road, bool), np.asarray(tram, bool)
    if not road.any() or not tram.any():
        return z, kerb
    key = np.round(np.asarray(x, float) * Q).astype(np.int64) * 10_000_000_000 + np.round(np.asarray(y, float) * Q).astype(np.int64)
    both = np.intersect1d(key[road], key[tram])
    k = np.flatnonzero((road | tram) & np.isin(key, both))
    if not len(k):
        return z, kerb
    vx, vy = np.asarray(tx, float)[k] - x[k], np.asarray(ty, float)[k] - y[k]
    n = np.maximum(np.hypot(vx, vy), 1e-9)
    r = np.minimum(BELT_SIDE, n) / n
    own = np.asarray(surface(x[k] + vx * r, y[k] + vy * r), float)
    uk, inv = np.unique(key[k], return_inverse=True)
    lo, hi = np.full(len(uk), np.inf), np.full(len(uk), -np.inf)
    rd = road[k] & np.isfinite(own)
    tm = tram[k] & np.isfinite(own)
    np.minimum.at(lo, inv[rd], own[rd])
    np.maximum.at(hi, inv[tm], own[tm])
    up = (np.isfinite(lo) & np.isfinite(hi) & (hi - lo > step))[inv]
    z[k[up & road[k]]] = lo[inv][up & road[k]]
    z[k[up & tram[k]]] = hi[inv][up & tram[k]]
    kerb[k[up & road[k]]] = True
    return z, kerb


# ---------------------------------------------------------------- the build
def survey_ranks(sc, on_lidar):
    """The survey's corners' weld priority and kind, by their area's class (RANK). Its water is level, in OSM's water or
    outside it, so it is the weld's "pool": it keeps its level and a wall stands up to the bank. Outside OSM's it was
    "survey" and took its bank's height at a shared corner: the Botic under Pod Jezerkou's bridge, 202.5 m, climbed 3.5 m
    to the sidewalks' corners at the bridge's ends as soon as those stood at the deck (tools/dtm.py deck_ends, #733)."""
    from track_styles import RANK
    wet = sc == "water"
    prio = 2.0 + np.array([(10 - RANK.get(c, 1)) / 100 for c in sc]) + np.where(on_lidar | wet, YIELD, 0.0)
    return prio, np.where(np.isin(sc, list(RAISED)), "raised", np.where(wet, "pool", "survey"))


def weld(cx, cy, zc, prio, kind, label=None, zown=None, held=None, apart=None, kerbs=None):
    """The corners' heights welded at each point: (each corner's height, the steps kept by pair, the points). A point takes
    its top-priority corners' height, whatever their order (#664: it took the first top corner's, the order of the
    partition's pieces; drawing the survey's walls reordered them and moved line 22's corner at (-1114, -537), shared by
    roads #16 and #23 by a bridge's track, 193.49 and 193.32 m, by 0.17 m):
    - top corners within 2 TIE_STEP of each other: the middle of their range;
    - the survey's top corners farther apart: a step the survey recorded, each corner takes the nearer end of the range;
      and so the top corners a surveyed wall line holds at its two sides' levels (`held`, hold_at_walls), whatever their
      class: the terrain's two sides of a wall took the middle, and the wall stood as two ramps (#697);
    - a corner below the top keeps its own height where it differs by more than its pair's STEP (a kerb, a wall, the
      water); the pair is judged against the lowest top corner's kind;
    - a lidar corner (`label` "lidar") that yielded to its rank (YIELD) keeps its own where its area's outline there
      (`zown`) stands over LIDAR_APART off; one a wall line holds (`held`), where its held height does: the paved
      ground at the foot of the cutting's wall north of Ohrada (line 37 (3389.13, -10.60)) is one area with the ground
      behind the wall's top, its outline there at 248.44 m, and its corner on the wall's line, held at the foot's
      244.59 m, took the top strip's 248.03 m: a spike on the ledge every 2 m of wall (#770). Of any rank: the lawn
      beside the wing wall at the Vyšehrad tunnel's north mouth (line 17 (-724.65, -2546.51), a paved strip 0.86 m
      across climbing to 197.88 m), held at 193.68 m, climbed the wall to its top, a cone 4 m tall by the road (#771).
    - corners `apart` (a group number, 0 for none: 1 a wall area's, lifted to its top on its foot's outline, wall_face;
      FLIGHT_APART a stairs' on its own flight, flight_apart) are welded with their group only, and the others at their
      point without them: the wall's face stands on the ground at its foot.
    - a road's corner at a raised tram belt's edge (`kerbs`, belt_kerbs) keeps its own as at any kerb.
    - a lidar corner under a raised top corner (a lawn or a yard on the lidar at a sidewalk's or a platform's edge) is
      no kerb: within MEET_STEP of it it takes the edge's height, and its face rises to the lawn's own ground from
      there. As a kerb it kept every difference over 3 cm upright: within 45 m of Královka's loop (line 23 (-2890,
      140)) 234 m of such faces of 3-30 cm between grass and sidewalk, the lidar having the same difference a metre
      either side (12 of 13 faces within 5 cm) and no way to tell a kerb from a bank; the only raised areas with a kerb
      over the track are the stop platforms, the others (the green patches) rise in a smoother slope (maintainer,
      #770). A larger difference stands (a terrace; a sidewalk off the lidar).
    `label`: what gave each corner its height (default `kind`), for the report and the lidar's rule."""
    key = np.round(cx * Q).astype(np.int64) * 10_000_000_000 + np.round(cy * Q).astype(np.int64)
    if apart is not None:
        key = key * (FLIGHT_APART + 1) + np.asarray(apart, np.int64)
    uk, inv = np.unique(key, return_inverse=True)
    top_p = np.full(len(uk), np.inf)
    np.minimum.at(top_p, inv, prio)
    is_top = prio == top_p[inv]
    tops = np.flatnonzero(is_top)
    lo, hi = np.full(len(uk), np.inf), np.full(len(uk), -np.inf)
    np.minimum.at(lo, inv[tops], zc[tops])
    np.maximum.at(hi, inv[tops], zc[tops])
    with np.errstate(invalid="ignore"):  # (a point whose top corners have no height: NaN, as before)
        top_z = np.where(np.isfinite(lo) & np.isfinite(hi), (lo + hi) / 2, np.nan)
    # (each point's lowest top corner, by height then kind: whatever the corners' order)
    o = tops[np.lexsort((kind[tops], zc[tops], inv[tops]))]
    first = np.full(len(uk), -1)
    first[inv[o[::-1]]] = o[::-1]
    top_kind = kind[first]
    # (a point whose top corners are all the survey's and part by more than 2 TIE_STEP is a step the survey recorded:
    # every corner there takes the nearer end of their range, the top ones their own, as alpha-4 drew each area from its
    # outline; line 37's parking areas #3121 and #3130 share (6459.6, 827.4) at 203.19 and 202.06 m)
    not_sv = np.zeros(len(uk), bool)
    other = ~np.isin(kind[tops], ("survey", "raised"))
    if held is not None:
        other &= ~held[tops]
    not_sv[inv[tops[other]]] = True
    split = ~not_sv & (hi - lo > 2 * TIE_STEP)
    target = top_z[inv]
    s = split[inv]
    target[s] = np.where(np.abs(zc[s] - lo[inv[s]]) <= np.abs(zc[s] - hi[inv[s]]), lo[inv[s]], hi[inv[s]])
    dz = zc - target
    pk, pt = kind == "pool", top_kind[inv] == "pool"
    pair = np.where(pk & pt, "weir", np.where(pk, "water", np.where(pt, "bank", np.where(kind == "plot", "plot",
                    np.where((kind == "raised") != (top_kind[inv] == "raised"), "kerb",
                             np.where((kind == "terrain") != (top_kind[inv] == "terrain"), "wall", ""))))))
    if kerbs is not None:
        pair = np.where(kerbs & (pair == ""), "kerb", pair)
    # (a lawn or a yard on the lidar at a raised area's edge is no carriageway at a kerb: within MEET_STEP it meets
    # the edge and rises to its own ground over its first faces, #770)
    label = kind if label is None else label
    with np.errstate(invalid="ignore"):
        met = (label == "lidar") & (pair == "kerb") & (top_kind[inv] == "raised") & (np.abs(dz) <= MEET_STEP)
    pair = np.where(met, "", pair)
    lim = np.array([STEP.get(p, np.inf) for p in pair]) if len(pair) else np.zeros(0)
    # (a weir's two sides share the water's priority: both are top, each keeps its own level more than STEP off the
    # middle; welded to the first's, the second's triangles sloped 1.5 m up to the weir at Šítkovský)
    step = (~is_top | (pair == "weir")) & (np.abs(dz) > lim)
    # (a corner on the lidar that yielded to a surveyed one of its rank keeps the lidar's height where its own outline
    # stands more than LIDAR_APART off that one's: two levels, not one edge)
    rank = np.round(prio, 2) == np.round(top_p[inv], 2)
    apart = np.zeros(len(zc), bool)
    if zown is not None:
        with np.errstate(invalid="ignore"):
            apart = (label == "lidar") & ~is_top & rank & (np.abs(zown - target) > LIDAR_APART)
            if held is not None:  # (whatever the rank of what it yielded to: a lawn at a paved strip's foot)
                apart |= (label == "lidar") & ~is_top & held & (np.abs(zc - target) > LIDAR_APART)
    step |= apart
    zf = np.where(step, zc, target)
    steps = {p: {"corners": int((step & (pair == p)).sum()),
                 "|dz| at shared corners, p50 / p90 / p99 / max m": [round(float(np.percentile(np.abs(dz[(pair == p) & ~is_top]), q)), 3)
                                                                     for q in (50, 90, 99, 100)] if ((pair == p) & ~is_top).any() else None}
             for p in STEP}
    # (the points whose top corners differ, by the pair of what gave their heights: the middle up to 2 TIE_STEP, a step
    # over it)
    names, code = np.unique(label.astype(str), return_inverse=True)
    c_lo, c_hi = np.full(len(uk), len(names)), np.full(len(uk), -1)
    np.minimum.at(c_lo, inv[tops], code[tops])
    np.maximum.at(c_hi, inv[tops], code[tops])
    rng = hi - lo
    ties = {}
    for c in (1, 5, 20):
        w = np.flatnonzero(rng > c / 100)
        pairs = collections.Counter(str(names[a]) if a == b else f"{names[a]}/{names[b]}" for a, b in zip(c_lo[w], c_hi[w]))
        ties[f"over {c} cm"] = dict(sorted(pairs.items()))
    ties["max m"] = round(float(np.nanmax(rng[np.isfinite(rng)])), 3) if np.isfinite(rng).any() else 0.0
    ties["survey steps"] = int(split.sum())
    ties["lidar apart"] = int(apart.sum())
    ties["lidar corners met a raised edge"] = {f"over {c} cm": int((np.abs(dz[met]) > c / 100).sum()) for c in (3, 10, 20)}
    # (the corners that yielded to one of their rank, YIELD: by how far each moved, a step kept for the water and where
    # apart)
    for lb in ("lidar", "pool"):
        gone = (label == lb) & ~is_top & rank & np.isfinite(dz)
        ties[f"{lb} corners yielded"] = {f"over {c} cm": int((np.abs(dz[gone]) > c / 100).sum()) for c in (1, 5, 20)}
    steps["ties"] = ties
    return zf, steps, len(uk)


def build(ln, mesh=None, threads=8, log=print, within=None):
    """The ground of line ln; within: of a box (x0, y0, x1, y1) of it only (a place's, tools/ground_place.py, #757), and
    then also each corner's point, height and what gave it ("corners")."""
    import bed_surface
    import ground_partition as gp
    from city_terrain import peak_gb
    log0 = log

    def log(msg):  # (each step with the peak memory so far: lines 22 and 17 hold 9 M terrain triangles, 21 GB)
        log0(f"{msg} (peak {peak_gb():.1f} GB)")
    t0 = time.time()
    pieces, prep, _ = gp.partition(ln, mesh, threads, geometry=True, within=within)
    G = pieces["_"]
    L, D, box = G["L"], G["D"], G["box"]
    x, y, z, T = G["x"], G["y"], G["z"], G["T"]
    t_part = time.time() - t0
    log(f"line {ln}: partition in {t_part:.0f} s")
    t1 = time.time()
    beds = bed_surface.Beds(L)
    outline = G["beds outline"]
    rails = rail_lines(beds, outline)
    log(f"  beds: {sum(len(r) for r in beds.rows)} rows, {len(rails)} rail and row pieces on the ground, {time.time() - t1:.0f} s")
    t1 = time.time()
    bx0, by0, bx1, by1 = box.bounds

    # the lines that make the faces, and what each face can be
    tri_xy = np.stack([np.column_stack([x[T[:, k]], y[T[:, k]]]) for k in range(3)], 1)
    kept = np.asarray(G["kept"], int)
    tb = np.stack([tri_xy[kept, :, 0].min(1), tri_xy[kept, :, 1].min(1), tri_xy[kept, :, 0].max(1), tri_xy[kept, :, 1].max(1)], 1)
    ti, tj = tile_index(tb[:, [0, 2]], tb[:, [1, 3]])
    whole = (ti[:, 0] == ti[:, 1]) & (tj[:, 0] == tj[:, 1])  # (inside one square: no square's border crosses it)
    # (the terrain's triangles in a tube's outline or before its mouths are faces like the rest, cut by those lines and
    # with corners the tube's rule moves: kept whole, the city mesh's slope into a mouth stood in it as shards, #1152)
    tubes = tubes_of(L)
    if tubes and len(kept):
        area = shapely.union_all([g for p in tubes for g in (p.outline(), *p.approaches())])
        whole &= ~shapely.intersects(area, shapely.polygons(tri_xy[kept]))
    lines, owners = [], []  # (owners: what the face inside a line's polygon is: (class, id))
    streets = Streets(ln, within)
    under_at = city_sampler(G)
    n_bent = 0
    # (the walls the survey has as lines, where the ground steps across them: their lines among the faces' lines, so
    # corners lie on them, #697)
    import wall_lines
    # (and across a structure where a bed ends high over the ground: the abutment the survey's wing walls stop at, #763)
    # (a street over a passage is the ground there, not the passage's floor the raster shows: covers, #783)
    import covers
    lidar_raw = wall_lines.ipr_lidar()
    cover = covers.Covers(D, lidar_raw, box.bounds, covers.tunnel_ways(box.bounds))
    lidar_w = cover.over(lidar_raw)
    log(f"  {len(cover.places)} covers over passages, the raster cut out under {sum(q['cut m2'] for q in cover.places):.0f} m2")
    abut = abutments([np.asarray(t["p"], float)[:, :2] for t in L.get("tracks") or [] if len(t.get("p") or []) > 1], outline,
                     lambda px, py: beds.surface_at(px, py, BED_REACH), lidar_w,
                     wall_lines.source_lines(ln, box=box.bounds), box.bounds, log, span_decks(L) or shapely.Polygon())
    # (the stairs' own heights, and their sides where the ground beside steps: wall lines too, #447)
    import street_profile
    # (the roofs are asked about a point inside a survey area: of the city's, those over the build's areas alone)
    import place_files
    over = None
    if str(ln) == place_files.CITY and D.get("areas"):
        r = np.array([q[:2] for a in D["areas"] for q in a["r"]], float)
        over = (r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max())
    stairs = StairsHeights(D, survey_edges(ln, box.bounds), lidar_raw, lidar_w, street_profile.lod2_plan(ln, ROOT, over))
    sides = stairs_sides(ln, D, stairs, box.bounds)
    walls = wall_stretches = wall_lines.stretches(ln, box=box.bounds, lidar=lidar_w, extra=abut, stairs=sides)
    log(f"  {len(abut)} abutment lines, {len(walls)} wall stretches ({sum(bool(w.get('stairs')) for w in walls)} on "
        f"{len(sides[0])} stairs sides)")
    for w in walls:
        g = shapely.LineString(w["p"]).intersection(box)
        if not g.is_empty:
            lines.append(g)
    by_walls = shapely.union_all([shapely.LineString(w["p"]).buffer(SURVEY_LATTICE) for w in walls]) if walls else None
    for k, q in enumerate(pieces["survey"]):
        lines.append(q["g"].boundary)
        owners.append(("survey", k, q["g"]))
        # (a street or a ground on the lidar has a surface between its outline's points: lattice lines inside it, so its
        # faces are cut to SURVEY_LATTICE m and their corners lie on that surface, #632; and finer where the surface
        # bends inside a cell, #697)
        on_lidar_ = bool((D.get("areas") or [{}] * (q["area"] + 1))[q["area"]].get("g"))
        if q["c"] in STREETS_ROAD | STREETS_WALK or on_lidar_:
            g = lattice(q["g"])
            if g is not None and not g.is_empty:
                lines.append(g)
            if on_lidar_:
                # (the lidar's ground is cut finer only by a wall: between Chotkova's terraces the fine cells carry the
                # levels the walls hold; on an open bank they drew the raster's bumps, a paved bank creased where it was
                # smooth, line 37 s 2348 (3397, 3), and the seams of 10 cm rose 441 -> 536 on that line, #770)
                g = bends(q["g"], under_at) if by_walls is not None and by_walls.intersects(q["g"]) else None
                if g is not None and not g.is_empty:
                    g = on_um(g.intersection(free(by_walls)))
            else:
                kd = "road" if q["c"] in STREETS_ROAD else "sidewalk"
                g = bends(q["g"], lambda px, py, kd=kd: streets.at(kd, px, py))
            if g is not None and not g.is_empty:
                lines.append(g)
                n_bent += 1
        elif q["c"] == "water":
            g = lattice(q["g"], WATER_LATTICE)
            if g is not None and not g.is_empty:
                lines.append(g)
        elif q["c"] == "wall":  # (a wall's face, its corners between its two sides: across_outline, #653)
            g = lattice(q["g"], WALL_LATTICE)
            if g is not None and not g.is_empty:
                lines.append(g)
        elif q["c"] == "stairs":  # (a flight's landings and ends across it: profile_lines, #653)
            f = stairs_flight(D["areas"][q["area"]], stairs)[1]
            g = profile_lines(f, q["g"]) if isinstance(f, FlightProfile) else None
            if g is not None and not g.is_empty:
                lines.append(on_um(g))
    for k, q in enumerate(pieces["bed"]):
        lines.append(q["g"].boundary)
        owners.append(("bed", k, q["g"]))
    for k, q in enumerate(pieces["plot"]):
        lines.append(q["g"].boundary)
        owners.append(("plot", k, q["g"]))
    # (OSM's water, level between lattice lines: its faces' corners on the level its banks give, WaterLevels; and its
    # weirs, dams and lock gates across it and the survey's water: the level steps there, #632)
    for k, q in enumerate(pieces["water"]):
        lines.append(q["g"].boundary)
        owners.append(("water", k, q["g"]))
        g = lattice(q["g"], WATER_LATTICE)
        if g is not None and not g.is_empty:
            lines.append(g)
    wet = G["water"].intersection(box) if not G["water"].is_empty else shapely.Polygon()
    cuts = shapely.intersection(shapely.union_all(G["cuts"]), wet) if G["cuts"] and not wet.is_empty else None
    if cuts is not None and not cuts.is_empty:
        lines.append(cuts)
    for parent, g in G["remains"]:
        lines.append(g.boundary)
        owners.append(("terrain", int(parent), g))
    for t in kept[~whole].tolist():
        g = shapely.Polygon(tri_xy[t])
        lines.append(g.boundary)
        owners.append(("terrain", t, g))
    if not outline.is_empty:
        lines.append(outline.boundary)
    # (the line's border too: where it passes within cm of a terrain triangle's corner, the partition drops that cut
    # triangle's remains as a sliver, and only the border closes the face there; lines 23, 9, 22, 17 had 6-52 open edges)
    lines.append(box.boundary)
    lines += rails
    # (a tube's outline and the ground before its mouths: faces end on them, so the ground steps at the portal's line)
    for p in tubes:
        for g in (p.outline(), *p.approaches()):
            g = g.boundary.intersection(box)
            if not g.is_empty:
                lines.append(on_um(g))
    # (and the ground beside a round tube between its mouths, the hill's: a survey face ends on the mouth's plane)
    g = beside_tubes(tubes)
    if g is not None and not (g := g.boundary.intersection(box)).is_empty:
        lines.append(on_um(g))
    # (a raised area beside a track or a plot that reaches a rail: within RAIL_CLEAR of it at the bed's height, its kerb
    # or wall RAIL_CLEAR past the rail; its edge in the lines. Anything crossing the track stands at most level with
    # the rail head: maintainer, 2026-11-16, data/truth.json groundRules)
    across = crossings(pieces["survey"], beds)
    band = rail_band(beds, outline, [q["g"] if across[k] is None else q["g"].difference(across[k].buffer(CROSS_NEAR))
                                     for k, q in enumerate(pieces["survey"]) if q["c"] in RAISED] +
                     [q["g"] for q in pieces["plot"]])
    if not band.is_empty:
        lines.append(band.boundary)
    lines = chunks(lines)
    lines_tree = shapely.STRtree(lines)
    # (a whole triangle that a line touches, within float noise, is noded with the lines: a piece's vertex on its edge
    # would be a T-junction, line 37 had one)
    cand = kept[whole]
    polys = shapely.polygons(np.concatenate([tri_xy[cand], tri_xy[cand][:, :1]], 1))
    touch = np.zeros(len(cand), bool)
    ti_, _ = lines_tree.query(polys, predicate="dwithin", distance=1e-6)
    touch[ti_] = True
    kept_whole = cand[~touch]
    # The query already built every candidate polygon. Keep the same triangle and owner order.
    if touch.any():
        more = polys[touch]
        lines = np.concatenate([lines, shapely.boundary(more)])
        owners.extend(("terrain", t, g) for t, g in zip(cand[touch].tolist(), more))
        del more
    lines_tree = shapely.STRtree(lines)
    own_geoms = np.asarray([o[2] for o in owners], dtype=object)
    own_tree = shapely.STRtree(own_geoms)
    kept_polys = polys[~touch] if len(kept_whole) else None
    kept_tree = shapely.STRtree(kept_polys) if kept_polys is not None else None

    log(f"  {len(lines):,} lines, {int(touch.sum()):,} whole triangles noded with them, {n_bent} street and lidar pieces "
        f"cut finer where their surface bends, {time.time() - t1:.0f} s")
    (e0, e1), (n0, n1) = tile_index([bx0, bx1], [by0, by1])
    rects = [(max(bx0, b[0]), max(by0, b[1]), min(bx1, b[2]), min(by1, b[3]))
             for b in (tile_box(e, n) for e in range(int(e0), int(e1) + 1) for n in range(int(n0), int(n1) + 1))]
    rects = [r for r in rects if r[2] > r[0] and r[3] > r[1]]  # (a box ending on the grid: no square past its edge, #757)
    t1 = time.time()
    with ThreadPoolExecutor(threads) as ex:
        faces = list(ex.map(lambda r, a=(lines_tree, lines, kept_tree, kept_polys): tile_faces(r, *a), rects))
    faces = np.concatenate([f for f in faces if len(f)]) if any(len(f) for f in faces) else np.zeros(0, object)
    log(f"  {len(faces):,} faces in {len(rects)} squares, {time.time() - t1:.0f} s")

    # each face's owner: the piece holding its inner point (the smallest, where a remains polygon lies on its triangle)
    t1 = time.time()
    inner = shapely.point_on_surface(faces)
    # (a square reaching past the line's ground, ground_partition.line_area: its faces there are no one's)
    shapely.prepare(box)
    keep = shapely.contains_xy(box, *shapely.get_coordinates(inner).T)
    faces, inner = faces[keep], inner[keep]
    fi, oi = own_tree.query(inner, predicate="intersects")
    owner = np.full(len(faces), -1)
    # (smallest last: it wins; of pieces as small, and of the nearest pieces to a sliver, which touches two at 0 m, the
    # first by where they lie, not by the tree's order: ties.py, #812)
    own_rank = ties.by_place(own_geoms)
    order = np.lexsort((-own_rank[oi], -shapely.area(own_geoms[oi])))
    owner[fi[order]] = oi[order]
    lost = owner < 0
    if lost.any():  # (slivers between the pieces, under SLIVER: the nearest piece's class)
        li, lo = ties.nearest(own_tree, own_rank, inner[lost])
        owner[np.flatnonzero(lost)[li]] = lo
    n_lost, a_lost = int(lost.sum()), float(shapely.area(faces[lost]).sum())
    lost = owner < 0
    shapely.prepare(outline)
    in_bed = shapely.contains_xy(outline, *shapely.get_coordinates(inner).T) if not outline.is_empty else np.zeros(len(faces), bool)
    shapely.prepare(band)
    in_band = shapely.contains_xy(band, *shapely.get_coordinates(inner).T) if not band.is_empty else np.zeros(len(faces), bool)
    log(f"  owners: {n_lost} faces in no piece ({a_lost:.3f} m²) took the nearest's, {time.time() - t1:.0f} s")
    faces, owner, in_bed, in_band = faces[~lost], owner[~lost], in_bed[~lost], in_band[~lost]

    # triangles of the faces
    t1 = time.time()
    tris, tf = shapely.get_parts(shapely.constrained_delaunay_triangles(faces), return_index=True)
    fc = shapely.get_coordinates(tris).reshape(-1, 4, 2)[:, :3]
    log(f"  {len(fc):,} face triangles, {time.time() - t1:.0f} s")
    # (the faces, their triangles, the lines and their trees are done with: from here the corners' arrays and the pieces.
    # Held to the build's end they were what grew a block's memory past its corners', #715)
    n_faces = len(faces)
    owners = [o[:2] for o in owners]
    del tris, faces, inner, lines, lines_tree, own_tree, own_geoms, kept_polys, kept_tree, polys, tri_xy

    # per triangle corner: its class, its own height, its weld priority
    fcls = np.array([owners[o][0] for o in owner])
    tcls = fcls[tf]
    t_in_bed = in_bed[tf]
    cx, cy = fc[:, :, 0].ravel(), fc[:, :, 1].ravel()
    corner_face = np.repeat(tf, 3)
    corner_cls = np.repeat(tcls, 3)
    zc = np.full(len(cx), np.nan)
    prio = np.full(len(cx), 9.0)
    kind = np.full(len(cx), "", dtype=object)
    surface = SurveySurface(D, [pieces["survey"][owners[o][1]]["area"] for o in owner if owners[o][0] == "survey"], stairs, lidar_raw)
    log(f"  stairs: {stairs.areas} on their own heights ({stairs.points} outline points moved, StairsHeights), "
        f"{stairs.levels} at one level on the lidar's flight (level_flight), {stairs.stepped_areas} on the survey's "
        f"steps (stepped); "
        f"{surface.bends} long outline edges follow the lidar's shape (bent)")
    # terrain: the parent triangle's plane
    m = corner_cls == "terrain"
    par = np.array([owners[o][1] for o in owner])[corner_face[m]]
    tri3 = np.stack([np.column_stack([x[T[par, k]], y[T[par, k]], z[T[par, k]]]) for k in range(3)], 1)
    zc[m], prio[m], kind[m] = np.fmax(plane(tri3, cx[m], cy[m]), cover.at(cx[m], cy[m])), 3.0, "terrain"
    # the water: its level at each corner, a corner on a cut seen from inside its own triangle (the level steps there)
    from geo import Frame
    from ipr_dtm import IprDtm
    levels = gp.WaterLevels(G["water"], G["cuts"], IprDtm(), Frame(), extent=box.buffer(gp.WATER_FAR)) if not wet.is_empty else None

    def water_level(ci):
        out = np.full(len(ci), np.nan)
        if levels is None or not len(ci):
            return out
        vx, vy = cx[ci].copy(), cy[ci].copy()
        if cuts is not None and not cuts.is_empty:
            on = shapely.dwithin(shapely.points(vx, vy), cuts, 1e-3)
            if on.any():
                cen = fc[ci[on] // 3].mean(1)
                vx[on], vy[on] = off_cuts(vx[on], vy[on], cen[:, 0], cen[:, 1], cuts)
        ux, uy, back = mm_points(vx, vy)
        return levels.at(ux, uy)[back]
    m = np.flatnonzero(corner_cls == "water")
    zc[m], prio[m], kind[m] = water_level(m), WATER_PRIO, "pool"
    # plots: the ground under a building's footprint, the city mesh's (a flat pad at the median ground round it stood on walls
    # up to 2 m on a slope, a grey slab where no building of the 3D city model stands on the footprint: a shed, a garden hut;
    # the model's buildings carry their own walls down to their own base, #632); the pad's height where the mesh has none
    m = corner_cls == "plot"
    zp = np.array([pieces["plot"][owners[o][1]]["z"] for o in owner[corner_face[m]]], float)
    zg = under_at(cx[m], cy[m])
    zc[m] = np.fmax(np.where(np.isfinite(zg), zg, zp), cover.at(cx[m], cy[m]))
    prio[m], kind[m] = 4.0, "plot"
    # survey
    m = np.flatnonzero(corner_cls == "survey")
    sv = [pieces["survey"][owners[o][1]] for o in owner[corner_face[m]]]
    sc = np.array([q["c"] for q in sv])
    sa = np.array([q["area"] for q in sv])
    zs = np.full(len(m), np.nan)
    # (on a bridge, within BRIDGE_NEAR of the route's span or of a bridge's track, the street below keeps the survey's own
    # level, as the page's flushDtm left it (profile.onBridge: the route's spans, src/terrain.js Profile.bridges): the
    # street surface follows the tracks onto the deck, and a level-0 tram area running up a ramp onto a viaduct stood at
    # its deck, line 37 s 3464-3484, area 2091; that viaduct's tracks carry no `b`)
    on_span = np.zeros(len(m), bool)
    deck = span_decks(L)
    if deck is not None:
        shapely.prepare(deck)
        on_span = shapely.contains_xy(deck, cx[m], cy[m])
    # (but an area whose outline climbs a wall: on two levels, its own outline is no surface, climbs(), #761)
    two_levels = {a: climbs(D["areas"][a]) for a in np.unique(sa[on_span]).tolist()}
    under_span = on_span & np.array([two_levels.get(a, False) for a in sa.tolist()], bool)
    on_span &= ~under_span
    # (and a level-0 street under a deck that is not ours, under_decks, #824)
    under_deck = np.isin(sc, list(STREETS_ROAD | STREETS_WALK)) & ~on_span & under_decks(D, box, cx[m], cy[m])
    # (a terrace keeps its own outline's surface, and so does a footpath that touches one, #663)
    lidar_ = lidar_w
    raised = terraces(D, np.unique(sa).tolist(), lidar_)
    on_terrace = np.isin(sa, sorted(raised | beside(D, np.unique(sa[np.isin(sc, list(STREETS_WALK))]).tolist(), raised, lidar_)))
    for kd, cls in (("road", STREETS_ROAD), ("sidewalk", STREETS_WALK)):
        mm = np.isin(sc, list(cls)) & ~on_span & ~on_terrace
        if mm.any():
            zs[mm] = streets.at(kd, cx[m][mm], cy[m][mm])
    # (a road beside a wall or a stair well keeps its own surface from where the raster's smear ends: off_the_smear, #779, #653)
    tw = np.concatenate([thin_walls(D, WALL_WIDE), kerb_walls(D, lambda px, py: streets.at("road", px, py), lidar_)])
    wells = stairs_edges(D, lidar_)
    mm = np.isin(sc, list(STREETS_ROAD)) & ~on_span & ~on_terrace
    n_smear = 0
    if len(tw) and mm.any():
        c3 = fc[m[mm] // 3].mean(1)
        zs[mm], off = off_the_smear(tw, cx[m][mm], cy[m][mm], c3[:, 0], c3[:, 1], zs[mm],
                                    lambda px, py: streets.at("road", px, py), lidar_)
        n_smear = int(off.sum())
    if len(wells) and mm.any():   # (and beside a stair well: stairs_edges)
        c3 = fc[m[mm] // 3].mean(1)
        zs[mm], off = off_the_smear(wells, cx[m][mm], cy[m][mm], c3[:, 0], c3[:, 1], zs[mm],
                                    lambda px, py: streets.at("road", px, py), lidar_, steep=False)
        n_smear += int(off.sum())
    # (a sidewalk's corner by a wall reads the street surface on its own side of it: own_side, #786)
    # (and of a paved strip the ground steps across: street_profile.strip_edges)
    import street_profile
    wall_ids = wall_areas(D)
    bx = box.bounds
    we = np.concatenate([outline_edges(D, wall_ids),
                         street_profile.strip_edges(ln, street_profile.kerb_edges(D)[1], ((bx[0], bx[1]), (bx[2], bx[3])), lidar_)[0][:, :, :2]])
    mm = np.isin(sc, list(STREETS_WALK)) & ~on_span & ~on_terrace
    n_side = 0
    if len(we) and mm.any():
        c3 = fc[m[mm] // 3].mean(1)
        zs[mm], sided = own_side(we, cx[m][mm], cy[m][mm], c3[:, 0], c3[:, 1], zs[mm], lambda px, py: streets.at("sidewalk", px, py))
        n_side = int(sided.sum())
    # (a street's corner at a deck's edge reads the street surface on its own side of it too: off_the_edge, #1638)
    deck_up = deck_area(D, box)
    at_deck = deck_edges(deck_up)
    n_edge = 0

    def surveyed(k, tops=()):
        """The survey's own height at the corners k (of m): their area's outline, triangulated (tops: off_the_tops)."""
        out = np.full(len(k), np.nan)
        for a in np.unique(sa[k]).tolist():
            of = sa[k] == a
            own = SurveySurface({"areas": {a: tops[a]}}, [a]) if a in tops else surface
            out[of] = own.at(a, cx[m][k[of]], cy[m][k[of]])
        return out

    def lowest(k):
        """The lowest of the survey's own points round the corners k (of m)."""
        out = np.full(len(k), np.nan)
        for a in np.unique(sa[k]).tolist():
            of = sa[k] == a
            out[of] = surface.low(a, cx[m][k[of]], cy[m][k[of]])
        return out
    for kd, cls in (("road", STREETS_ROAD), ("sidewalk", STREETS_WALK)):
        mm = np.isin(sc, list(cls)) & ~on_span & ~on_terrace
        if len(at_deck) and mm.any():
            c3 = fc[m[mm] // 3].mean(1)
            corners = np.flatnonzero(mm)
            zs[mm], sided = off_the_edge(at_deck, cx[m][mm], cy[m][mm], c3[:, 0], c3[:, 1], zs[mm],
                                         lambda px, py, kd=kd: streets.at(kd, px, py), lambda k, at=corners: surveyed(at[k]), lidar_)
            n_edge += int(sided.sum())
    # (a tree pit or a small bed in a sidewalk lies flush with it, on the sidewalk's street surface: pits, #696)
    in_pit = np.isnan(zs) & ~on_terrace & ~on_span & np.isin(sa, sorted(pits(D, np.unique(sa).tolist())))
    if in_pit.any():
        zs[in_pit] = streets.at("sidewalk", cx[m][in_pit], cy[m][in_pit])
    # (such an area's part under the deck lies on the lidar, not on the deck's level the street surface has there:
    # off_the_deck, #761)
    # (but not a street that comes to the deck at its height: lands, #733)
    n_under = n_lands = 0
    k = np.flatnonzero(under_deck & ~under_span & np.isfinite(zs))
    if len(k):
        c3 = fc[m[k] // 3].mean(1)
        up = (lands(deck_up, cx[m][k], cy[m][k], c3[:, 0], c3[:, 1], zs[k], lidar_)
              | lands_inside(D, deck_up, cx[m][k], cy[m][k], sa[k], zs[k], lidar_, lambda q: lowest(k[q])))
        under_deck[k[up]] = False
        n_lands = int(up.sum())
    if (under_span | under_deck).any():
        k = np.flatnonzero((under_span | under_deck) & np.isfinite(zs))
        # (the survey is asked for the floor alone, a triangle under the deck: the street beside the deck keeps its height)
        tops = off_the_tops(D, np.unique(sa).tolist(), deck_up, lidar_)
        c3 = fc[m[k] // 3].mean(1)
        floor = under_deck[k] & (shapely.contains_xy(deck_up, c3[:, 0], c3[:, 1]) if deck_up is not None else False)
        zs[k], low = off_the_deck(zs[k], lidar_(cx[m][k], cy[m][k]),
                                  lambda q: np.where(floor[q], surveyed(k[q], tops), np.nan))
        n_under = int(low.sum())
    # (and a street beside a passage lies on what the survey and the lidar both have there: off_the_floor, #1638)
    n_floor = 0
    k = np.flatnonzero((np.isin(sc, list(STREETS_ROAD | STREETS_WALK)) | in_pit) & ~on_span & ~on_terrace & np.isfinite(zs))
    if deck_up is not None and len(k):   # (a pit in a sidewalk goes with it)
        k = k[shapely.dwithin(deck_up, shapely.points(cx[m][k], cy[m][k]), FLOOR_REACH)]
    if deck_up is not None and len(k):
        c3 = fc[m[k] // 3].mean(1)
        zs[k], up = off_the_floor(deck_up, cx[m][k], cy[m][k], c3[:, 0], c3[:, 1], zs[k], surveyed(k), lidar_)
        n_floor = int(up.sum())
    # (a lawn, a yard, a railway yard on the lidar ground (`g`, tools/zps_inside.py) has surveyed heights on its outline
    # only, and the page laid it on the lidar inside (src/terrain.js DtmSurface, #444): here the city mesh's, its outline
    # too, so it meets the terrain beside it. Its outline on a slope stood up to 5.5 m under the terrain, a wall, and a
    # hillside of them terraced: line 37 s 3472, area 2705)
    need = np.isnan(zs)
    on_lidar = need & np.array([bool(D["areas"][a].get("g")) for a in sa.tolist()], bool)
    on_lidar &= ~on_terrace
    n_cover = 0
    if on_lidar.any():
        zg = under_at(cx[m][on_lidar], cy[m][on_lidar])
        zo = cover.at(cx[m][on_lidar], cy[m][on_lidar])
        with np.errstate(invalid="ignore"):
            n_cover = int((zo > zg).sum())
        zs[on_lidar] = np.fmax(zg, zo)
        k = np.flatnonzero(on_lidar & (sc == "paved") & np.isfinite(zs))   # (a square at a deck's end, #733)
        if len(k):
            c3 = fc[m[k] // 3].mean(1)
            zs[k], up = yard_at_deck(D, deck_up, cx[m][k], cy[m][k], c3[:, 0], c3[:, 1], zs[k], lidar_)
            n_lands += int(up.sum())
    need = np.isnan(zs)
    lifted = np.zeros(len(m), bool)
    is_wall = np.zeros(len(m), bool)
    cxm, cym = cx[m], cy[m]
    for a, mm in by_key(sa, need):
        segs = ring_segments(D["areas"][a]) if wall_like(D["areas"][a]) else None
        if segs is not None and len(segs) and wall_width(D["areas"][a]) > WALL_WIDE:  # (a battered face, #653)
            zs[mm] = across_outline(segs, cxm[mm], cym[mm])
        elif segs is not None and len(segs):  # (a wall: between its sides, #653; upright where they part, #697)
            c3 = fc[m[mm] // 3].mean(1)
            zs[mm], lifted[mm] = wall_face(segs, cxm[mm], cym[mm], c3[:, 0], c3[:, 1])
            is_wall[mm] = True
        elif D["areas"][a]["c"] == "paved" and wall_width(D["areas"][a]) <= THIN_WALL and len(ring_segments(D["areas"][a])):
            # (a paved strip, a parapet's or a wall's top in plan: between its two sides, each side's corners at that
            # side's own heights. Triangulated, a strip 0.2 m across and 194 m long with 15 points a side gave corners
            # on one side the other side's height: the wall under Modřanská škola's platform, line 17 (-2479.7, -8445),
            # area 7924, its inner side at 198.69 m and 198.31 m by turns, a toothed ledge, #786)
            zs[mm] = across_outline(ring_segments(D["areas"][a]), cxm[mm], cym[mm])
        else:
            zs[mm] = surface.at(a, cxm[mm], cym[mm])
    # (a paved yard meets a sidewalk on their shared edge: on its outline's plane, which ran between far points, line 23
    # s 557 (-2564.4, 434.0) stood 0.33 m under the sidewalk there, its nearest surveyed point 4 m off, a step with its
    # wall. Its plane shifts to the sidewalk's at the edge, faded over 3 m inward; per corner (the street surface, the
    # lidar, the plane, whichever reached) it seamed inside the yards wherever two met, #638)
    # (pinned also at the terrain's, the plots' and the beds' corners, line 9 seamed more inside the yards: 859 seams over
    # 10 cm against 847 unpinned, main 836)
    zs, meet = meet_raised(sc, cx[m], cy[m], zs)
    # (a river or a pond is level: in OSM's water, at the level its banks give (WaterLevels, as OSM's water above: two of
    # line 17's survey water areas span a weir, Helmovský and Troja's, their own level 3.4-3.9 m under the water above it,
    # #632); elsewhere, as the page laid it (src/terrain.js DtmSurface), at its outline's WATER_LEVEL quantile: its
    # outline's heights are its banks' tops; triangulated between them it ran in steps along line 17's Vltava)
    wet = sc == "water"
    in_osm = np.zeros(len(m), bool)
    if wet.any() and levels is not None:
        shapely.prepare(G["water"])
        cen = fc[m[wet] // 3].mean(1)
        in_osm[np.flatnonzero(wet)] = shapely.contains_xy(G["water"], cen[:, 0], cen[:, 1])
        zs[in_osm] = water_level(m[in_osm])
    for a, mm in by_key(sa, wet & ~in_osm):
        zr = [q[2] for q in D["areas"][a]["r"] if q[2] is not None]
        if zr:
            zs[mm] = sorted(zr)[int(len(zr) * WATER_LEVEL)]
    # (a lowered kerb at a crossing (tools/kerbs.py's stretches, #303): a raised area's corner on the kerb, shared with the
    # carriageway, stands the stretch's height over the road beside it, ramped back to the plain kerb along it. The
    # street surface is a smooth fit 1 m in from the kerbs and carries none: line 37's 352 sites stood 9 cm over the road
    # (median), 3 cm on main's layers, #630)
    low, low_w, low_ramp = lowered_kerbs(D)
    if len(low):
        road = np.isin(sc, list(CARRIAGEWAY)) & np.isfinite(zs)
        kr = np.round(cx[m][road] * Q).astype(np.int64) * 10_000_000_000 + np.round(cy[m][road] * Q).astype(np.int64)
        # (of the road's corners at a point, the lowest: two road areas meet there at another height, and the first by
        # the corners' order, which the box sets, was 225.809 or 225.826 m at sidewalk-under-a-road-wall (1890.79,
        # -2067.04), and the platform's plane over it moved, #812)
        ko, rz = lowest_at(kr, zs[road])
        up = np.flatnonzero(np.isin(sc, list(LOWERED)) & np.isfinite(zs))
        ku = np.round(cx[m][up] * Q).astype(np.int64) * 10_000_000_000 + np.round(cy[m][up] * Q).astype(np.int64)
        j = np.clip(np.searchsorted(ko, ku), 0, max(len(ko) - 1, 0))
        on = (ko[j] == ku) if len(ko) else np.zeros(len(up), bool)
        up, j = up[on], j[on]
        zs[up] = lowered_heights(cx[m][up], cy[m][up], zs[up], rz[j], low, low_w, low_ramp)
    # (a street corner shared with a survey wall or stairs takes its height within WALL_SNAP, #653)
    zs = snap_to_walls(D, cx[m], cy[m], zs, np.isin(sc, list(STREETS_ROAD | STREETS_WALK)) & ~on_span, wall_ids)
    # (in a rock tunnel's corridor the survey's corners lie at the rails' level, not on the hill over it: off_the_hill, #771)
    rock = off_tubes(L, rock_tunnels(L, lidar_), tubes)
    in_rock, rail_z = in_the_rock(L, rock, cx[m], cy[m])
    in_rock, rail_z = portal_masonry(L, rock, in_rock, rail_z, cx[m], cy[m], zs, sa, lambda a: wall_like(D["areas"][a]))
    hill_side = beside_tubes(tubes)  # (beside a round tube, between its mouths: the hill's, #1152)
    if hill_side is not None:
        mid3 = fc[m // 3].mean(1)
        in_rock &= ~shapely.contains_xy(hill_side, mid3[:, 0], mid3[:, 1])
    zs, on_hill = off_the_hill(zs, np.where(in_rock, rail_z, np.nan))
    lifted &= ~on_hill  # (no face stands there: it welds with the ground beside it)
    # (in any tunnel of the route the tram's own area lies at the rails' level: under a cover the raster has the
    # cover, and the street surface the tram's area takes read it. By Hlavní nádraží, line 9 s 11840-11860, the upper
    # street crosses the track on a cover: the tram's area stood at 201-204.4 m over rails at 197.4 m, the ground
    # closed over the track. The base ground is the tunnel's floor; its cover is a slab to come, a deck laid over the
    # base ground as over a stream bed or an underpass floor (#449). The lines' other tunnels off the rock have the
    # raster at the rails, #788)
    in_tun, rail_t = in_the_rock(L, off_tubes(L, runs_of(L, "tunnels"), tubes), cx[m], cy[m])
    in_tun &= (sc == "tram") & ~in_rock
    if hill_side is not None:
        in_tun &= ~shapely.contains_xy(hill_side, mid3[:, 0], mid3[:, 1])
    zs, on_floor = off_the_hill(zs, np.where(in_tun, rail_t, np.nan))
    zc[m] = zs
    # (a shelter's footprint in a sidewalk, a hole no area fills, is the sidewalk's own ground: bare_holes, #776)
    c_hole = np.zeros(len(cx), bool)
    holes = bare_holes(D, np.unique(sa).tolist())
    if holes:
        tt = np.flatnonzero(tcls == "terrain")
        cen_t = fc[tt].mean(1)
        hit, _ = shapely.STRtree(holes).query(shapely.points(cen_t[:, 0], cen_t[:, 1]), predicate="intersects")
        idx = (np.unique(tt[hit])[:, None] * 3 + np.arange(3)).ravel()
        zt = streets.at("sidewalk", cx[idx], cy[idx]) if len(idx) else np.zeros(0)
        idx = idx[np.isfinite(zt)]
        zc[idx] = zt[np.isfinite(zt)]
        c_hole[idx] = True
    # (a stop's platform is a plane over the rail top: platform_planes, #776)
    c_plat = c_hole.copy()
    # (and a bed laid flush with the platform's sidewalk, in_pit: the grassy patch behind Krejcárek's shelter stayed 5 cm
    # under the platform when its plane rose to the top of its corners)
    c_plat[m] = (np.isin(sc, list(RAISED)) | in_pit) & ~on_span & ~on_terrace & ~in_rock & np.isfinite(zs)
    c_wide = np.zeros(len(cx), bool)
    c_wide[m] = sc == "platform"
    zc, on_plat = platform_planes(L, cx, cy, zc, c_plat, wide=c_wide)
    # (a wall the survey has as a line: the street, the lidar ground and the terrain beside it stand at its side's level
    # up to it, #697; a street under a bridge too, which keeps the survey's own outline (on_span): the sidewalk along
    # the Modřany ramp's wall, line 17 (-2385, -9250), has the wall's heights in its outline and rose 2 m against it)
    elig = corner_cls == "terrain"
    elig[m] = (np.isin(sc, list(STREETS_ROAD | STREETS_WALK)) | on_lidar) & ~in_rock & ~on_floor
    cen = fc.mean(1)
    on_deck = np.zeros(len(cx), bool)
    on_deck[m] = on_span
    is_street = np.zeros(len(cx), bool)
    is_street[m] = np.isin(sc, list(STREETS_ROAD | STREETS_WALK))
    z_own = zc
    zc, at_wall = hold_at_walls(cx, cy, np.repeat(cen[:, 0], 3), np.repeat(cen[:, 1], 3), zc, elig, walls, on_deck, is_street)
    # (nor does a wall under a deck's end pull down the street that comes to the deck at its height, lands: past the
    # corner of Pod Jezerkou's deck, (1601.6, -3557.8), its sidewalk took the brook's 202.0 m, a hole 2 m deep, #733)
    if deck_up is not None:
        k = np.flatnonzero(at_wall & is_street & (z_own - zc >= BED_OVER))
        if len(k):
            k = k[shapely.dwithin(deck_up, shapely.points(cx[k], cy[k]), DECK_EDGE + WALL_HOLD)]
        if len(k):
            k = k[lands(deck_up, cx[k], cy[k], cen[k // 3, 0], cen[k // 3, 1], z_own[k], lidar_)]
            zc = zc.copy()
            zc[k], at_wall[k] = z_own[k], False
            n_lands += len(k)
    # (a road's corner at a raised tram belt's edge keeps the road's level: belt_kerbs, #606)
    import street_profile
    c_road, c_tram = np.zeros(len(cx), bool), np.zeros(len(cx), bool)
    on_street = ~on_span & ~in_rock & ~at_wall[m]
    c_road[m], c_tram[m] = (sc == "road") & on_street, (sc == "tram") & on_street
    zc, belt = belt_kerbs(cx, cy, np.repeat(cen[:, 0], 3), np.repeat(cen[:, 1], 3), zc, c_road, c_tram,
                          lambda px, py: streets.at("road", px, py), street_profile.RAISED_BED)
    prio[m], kind[m] = survey_ranks(sc, on_lidar)
    # (the weld's report: what gave a survey corner its height)
    sv_m = m
    sv_label = np.where(on_lidar, "lidar", np.where(np.isin(sc, list(STREETS_ROAD | STREETS_WALK)) & ~on_span, "street",
                                                    kind[m]))
    # (a lidar corner shared with a survey area off the lidar: its own outline's height there, for the weld's
    # LIDAR_APART)
    zown = np.full(len(cx), np.nan)
    if on_lidar.any():
        k = np.round(cx[m] * Q).astype(np.int64) * 10_000_000_000 + np.round(cy[m] * Q).astype(np.int64)
        shared = on_lidar & np.isin(k, k[~on_lidar])
        for a, mm in by_key(sa, shared):
            zown[m[mm]] = surface.at(a, cxm[mm], cym[mm])
    # (a raised area across a track, its axis in it, is a crossing: within the beds' outline it lies flush with the rails,
    # its kerb at the outline's edge. #512's sidewalk stood 8-21 cm over the rails at line 37's stops; the 11 raised
    # areas over line 37's rails all cross a track. One beside a track keeps its height, as on the page: world.js RAISED,
    # but not over a rail: within RAIL_CLEAR of one (the band) it lies at the bed's height, as a plot does there)
    # (across where a track's axis crosses the piece within CROSS_NEAR of the corner, not anywhere in the piece: a
    # sidewalk south of Hlubočepy's loop (survey area 176, by tile e-1491_n-2102) crossed the tracks 350 m on, past
    # the box of 200 m round the tile and inside the ring's, and its strip beside the track's bed lay at the bed's
    # 194.05 m from the ring and at its own 194.24 from 200 m, #715)
    c_across = np.zeros(len(cx), bool)
    if len(m):
        pk = np.array([owners[o][1] for o in owner[corner_face[m]]])
        for k in np.unique(pk).tolist():
            if across[k] is not None:
                mm = np.flatnonzero(pk == k)
                c_across[m[mm]] = shapely.dwithin(across[k], shapely.points(cx[m[mm]], cy[m[mm]]), CROSS_NEAR)
    c_band = np.repeat(in_band[tf], 3)
    # the beds' outline: the bed surface (not a raised area, unless it crosses the track); and a corner on a rail on the
    # ground whatever face holds it, at the rail's height, or the bed's under it where another bed lies lower (where two
    # tracks join, the beds' outline, sampled along `p`, and the drawn rows part by mm: 29-95 rail points a line were
    # 2-54 mm off)
    zr, zl = on_rails(cx, cy, beds, outline)
    on_rail = np.isfinite(zr)
    m = np.flatnonzero(((np.repeat(t_in_bed, 3) | on_rail) & ((kind != "raised") | c_across) & (corner_cls != "plot")) | c_band)
    zb = beds.surface_at(cx[m], cy[m], BED_REACH)
    zb = np.where(on_rail[m], np.where(zl[m] < zr[m] - RAIL_TOL, zl[m], zr[m]), zb)
    # (a survey area more than BED_OVER under the bed lies under the track's structure, not on its bed: it keeps its
    # level. The bed reaches a deck's end (#594), and at the Modřany viaduct's abutment, line 17 s 4062-4064, that end
    # stands 1.5 m past the abutment's face over the street's sidewalk (survey area 7214, 198.2 m): as a crossing the
    # sidewalk took the rails' 204.8 m there and rose against the wall in two peaks, #761)
    under_bed = (corner_cls[m] == "survey") & np.isfinite(zc[m]) & (zc[m] < zb - BED_OVER)
    ok = np.isfinite(zb) & ~under_bed
    zc[m[ok]], prio[m[ok]], kind[m[ok]] = zb[ok], 1.0, "bed"
    nan = np.isnan(zc)
    no_height = {str(c): int(n) for c, n in zip(*np.unique(np.where(kind[nan] == "", corner_cls[nan], kind[nan]), return_counts=True))}
    log(f"  heights: {int(nan.sum())} corners without one {no_height}, {len(walls)} wall stretches hold "
        f"{int(at_wall.sum()):,} corners, {n_under:,} street corners under a deck on the lidar, {n_floor:,} beside one off its floor, {n_lands:,} at a deck's end at its height, {n_cover:,} lidar corners on a cover, {n_smear:,} road corners beside a wall off its smear, {n_side:,} sidewalk corners by a wall read on their side, {n_edge:,} street corners at a deck's edge read on theirs, {int(on_hill.sum()):,} in a rock tunnel at the rails' level, {int(on_floor.sum()):,} of the tram's area in a covered tunnel, {int(belt.sum()):,} road corners at a raised tram belt's kerb, {surface.missed:,} survey corners off their area's triangles on the nearest one's surface, {time.time() - t1:.0f} s")
    if nan.any():  # (a survey area without heights: the lidar's)
        zc[nan] = lidar_w(cx[nan], cy[nan])

    # (the ground over a tube and before its mouths, #1152)
    tube_apart = np.zeros(len(cx), bool)
    if tubes:
        zc, n_up, n_down, tube_apart = tube_ground(tubes, cx, cy, zc, lidar_w)
        log(f"  {len(tubes)} tunnels: {n_up:,} corners over a tube raised to its roof's slab, {n_down:,} before a mouth "
            f"laid at the rails' level, {int(tube_apart.sum()):,} over a tube on a mouth's line")

    # the weld
    t1 = time.time()
    label = kind.copy()
    keep = kind[sv_m] != "bed"
    label[sv_m[keep]] = sv_label[keep]
    c_lift = np.zeros(len(cx), bool)
    c_lift[sv_m] = lifted
    # (a low wall stands: its corner over the ground at its point is the wall's own, #696)
    c_wall = np.zeros(len(cx), bool)
    c_wall[sv_m] = is_wall & ~on_hill
    c_lift |= standing(cx, cy, zc, c_wall, is_street)
    c_lift |= tube_apart
    # (a stairs' corner on its side's stretch stands apart from the ground beside, which the stretch holds at its own
    # level: an upright face between them, #447. Welded, a road's corner pulled the side down to it, and a lawn's
    # corner rose to the side)
    side_lines = [shapely.LineString(w["p"]) for w in wall_stretches if w.get("stairs")]
    n_sides = 0
    if side_lines:
        st_c = np.flatnonzero(sc == "stairs")
        if len(st_c):
            qi, _ = shapely.STRtree(side_lines).query(shapely.points(cx[sv_m[st_c]], cy[sv_m[st_c]]), predicate="dwithin",
                                                      distance=WALL_ON)
            on_side = sv_m[st_c[np.unique(qi)]]
            c_lift[on_side] = True
            n_sides = len(on_side)
    # (and a stairs' corner on its own flight (the lidar's for stairs at one level, level_flight; the survey's steps,
    # stepped; #653) stands apart where another corner at its point is LEVEL_APART or more off it: the ground beside keeps
    # its own level, an upright face between them (flight_apart). Welded, the strips beside line 17's stairs 7675 by the
    # ramp, drawn as the walls' faces, held its sides at the top's 280.6 m over the flight's 277-280 m. In a group of
    # their own in the weld (FLIGHT_APART): line 17's stairs 7676 into the Sídliště Modřany underpass, on its steps at
    # 277.2 m at its foot, shared its sides' corners with the paved strips beside, which stand apart at the street's
    # 280.1 m, and welded among them it took theirs, 3 m over its foot)
    c_flight = flight_apart(cx, cy, zc, sv_m[np.isin(sa, list(surface.levels))])
    log(f"  {n_sides:,} stairs corners on their sides' stretches stand apart, {int(c_flight.sum()):,} of stairs on their "
        f"own flight")
    groups = np.where((kind != "bed") | tube_apart, np.where(c_flight, FLIGHT_APART, c_lift.astype(np.int64)), 0)
    zf, steps, n_points = weld(cx, cy, zc, prio, kind, label, zown, at_wall & (kind != "bed"), groups, belt & (kind != "bed"))
    # (what the weld moved at a lawn's or a lidar yard's edge fades into it: meet_lidar, #770; then the weld again)
    c_area = np.full(len(cx), -1, np.int64)
    c_area[sv_m] = sa
    zc, n_faded = meet_lidar(cx, cy, zc, zf, label == "lidar", c_area, at_wall)
    if n_faded:
        met = steps["ties"]["lidar corners met a raised edge"]
        zf, steps, n_points = weld(cx, cy, zc, prio, kind, label, zown, at_wall & (kind != "bed"), groups,
                                   belt & (kind != "bed"))
        steps["ties"]["lidar corners met a raised edge"] = met  # (the first weld's: the second finds them met)
    steps["ties"]["lidar corners faded to their edge"] = n_faded
    # vertex ids: (x, y, z in mm)
    zq = np.round(zf * Q).astype(np.int64)
    vkey = np.stack([np.round(cx * Q).astype(np.int64), np.round(cy * Q).astype(np.int64), zq], 1)
    V, vid = np.unique(vkey, axis=0, return_inverse=True)
    F = vid.reshape(-1, 3)
    # (what the page draws each triangle as, #509: inside the beds' outline at the bed's height the bed, by its track
    # style, as the page draws its bed over the survey there; the survey by its area's class (src/groundDraw.js DTM_COLORS,
    # a median under grass green, #555); else the class)
    tcls = np.where((kind.reshape(-1, 3) == "bed").all(1) & (tcls != "plot"), "bed", tcls)
    draw = np.full(len(tcls), "", dtype=object)
    sv = np.flatnonzero(tcls == "survey")
    if len(sv):
        areas = D.get("areas") or []

        def colour(q):
            a = areas[q["area"]] if q["area"] < len(areas) else {}
            return "green" if q["c"] == "median" and a.get("s") == "green" else q["c"]
        draw[sv] = [colour(pieces["survey"][owners[o][1]]) for o in owner[tf[sv]].tolist()]
    bd = np.flatnonzero(tcls == "bed")
    if len(bd):
        cen = fc[bd].mean(1)
        draw[bd] = beds.style_at(cen[:, 0], cen[:, 1])
    tr = np.flatnonzero((tcls == "terrain") | (tcls == "plot"))  # (a plot is ground: drawn by its land cover, #632)
    if len(tr):
        cen = fc[tr].mean(1)
        draw[tr] = land_cover(L, cen[:, 0], cen[:, 1], G["water"])
    n_water = int((tcls == "water").sum())
    draw[tcls == "water"] = "water"
    tcls = np.where(tcls == "water", "terrain", tcls)  # (the file's terrain class, drawn as water)
    # (the survey's class under each triangle, a bed's on the survey too: what the page's lookup answers to traffic, kerbs,
    # stops and walkers, as the survey's own triangles did, #509; "" off the survey)
    area = np.full(len(tcls), "", dtype=object)
    sf = np.flatnonzero(fcls[tf] == "survey")
    if len(sf):
        area[sf] = [pieces["survey"][owners[o][1]]["c"] for o in owner[tf[sf]].tolist()]
    fcls_id = np.array([CLASS_IDS[c] for c in tcls])
    log(f"  weld: {n_points:,} points, {len(V):,} vertices, steps {[(p, s['corners']) for p, s in steps.items() if p != 'ties']}, ties over 1 cm {steps['ties']['over 1 cm']}, survey steps {steps['ties']['survey steps']}, yielded over 5 cm: lidar {steps['ties']['lidar corners yielded']['over 5 cm']}, pool {steps['ties']['pool corners yielded']['over 5 cm']}, lidar corners over 3 cm off a raised edge met {steps['ties']['lidar corners met a raised edge']['over 3 cm']:,}, faded to their edge {n_faded:,}, "
        f"{time.time() - t1:.0f} s")

    # the kept terrain triangles, as they are
    KT = T[kept_whole]
    kv = np.stack([np.round(x * Q), np.round(y * Q), np.round(z * Q)], 1).astype(np.int64)
    used = np.unique(KT)
    allv = np.vstack([V, kv[used]])
    V2, inv2 = np.unique(allv, axis=0, return_inverse=True)
    F = inv2[:len(V)][F]
    remap = np.full(len(x), -1)
    remap[used] = inv2[len(V):]
    KF = remap[KT]
    F = np.vstack([F, KF])
    fcls_id = np.concatenate([fcls_id, np.zeros(len(KF), int)])
    draw = np.concatenate([draw, land_cover(L, x[KT].mean(1), y[KT].mean(1), G["water"]) if len(KT) else np.zeros(0, dtype=object)])
    area = np.concatenate([area, np.full(len(KF), "", dtype=object)])
    V = V2
    V, F, n_border = weld_tile_borders(V, F)
    if n_border:
        log(f"  {n_border} vertices on a tile's border moved or welded to their neighbour along it")
    F = face_up(V, F)

    # the steps' walls: an edge whose two sides hold different vertices at an end; each drawn as the face above it
    t1 = time.time()
    walls, up = step_walls(V, F, above=True)
    # (a tube's mouth stands open: no step's wall across it, the tunnel's own portal closes it over the tube, #1152)
    if tubes and len(walls):
        shut = ~on_lines(V, walls, [np.asarray(q, float) for p in tubes for q in p.mouths()])
        walls, up = walls[shut], up[shut]
    names = {i: c for c, i in CLASS_IDS.items()}
    wall_draw = np.array([f"{names[int(fcls_id[u])]}:{draw[u]}" if draw[u] else names[int(fcls_id[u])] for u in up.tolist()],
                         dtype=object)
    # (the face a surveyed wall line makes is a wall's, whatever lies above it: under a lawn it was painted grass, #697)
    if len(walls) and wall_stretches:
        wall_draw[on_lines(V, walls, [w["p"] for w in wall_stretches])] = "survey:wall"
    F = np.vstack([F, walls]) if len(walls) else F
    fcls_id = np.concatenate([fcls_id, np.full(len(walls), CLASS_IDS["wall"])])
    draw = np.concatenate([draw, wall_draw]) if len(walls) else draw
    area = np.concatenate([area, np.full(len(walls), "", dtype=object)]) if len(walls) else area
    # (no degenerate triangles)
    good = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    F, fcls_id, draw, area = F[good], fcls_id[good], draw[good], area[good]
    log(f"  {len(walls):,} wall triangles, {time.time() - t1:.0f} s")

    rep = {"line": ln, "partition": {k: prep[k] for k in ("box", "box_km2", "classes", "cover", "terrain", "bed window") if k in prep},
           "faces": n_faces, "vertices": int(len(V)), "triangles": int(len(F)),
           "triangles per class": {c: int((fcls_id == i).sum()) for c, i in CLASS_IDS.items()},
           "water triangles (the terrain's, OSM's water)": n_water, "water": prep.get("water"),
           "steps": steps, "corners without a height (IPR's)": no_height, "seconds": {"partition": round(t_part, 1)},
           "yards met to the raised areas (meet_raised)": {
               "corners shifted": int((np.abs(np.nan_to_num(meet)) > 0.005).sum()),
               "by over 5 / 10 / 20 cm": [int((np.abs(np.nan_to_num(meet)) > c / 100).sum()) for c in (5, 10, 20)]}}
    t1 = time.time()
    rep["edges"] = edge_check(V, F, box)
    log(f"  edges checked, {time.time() - t1:.0f} s")
    t1 = time.time()
    rep["rails"] = rail_check(cx, cy, zf, kind, beds, outline)
    rep["rails"]["ground over the top of rail"] = heads_check(V, F, fcls_id, beds, outline, rail_places(ln, L))
    rep["rails"]["raised areas across a track (laid flush within the beds' outline)"] = sum(c is not None for c in across)
    log(f"  rails checked, {time.time() - t1:.0f} s")
    rep["page today"] = page_counts(L, D)
    rep["seconds"]["mesh"] = round(time.time() - t0 - t_part, 1)
    rep["draw classes"] = {c: dict(zip(*np.unique(draw[fcls_id == i].astype(str), return_counts=True)))
                           for c, i in CLASS_IDS.items() if (fcls_id == i).any()}
    rep["draw classes"] = {c: {k or "-": int(v) for k, v in d.items()} for c, d in rep["draw classes"].items()}
    rep["survey classes"] = {c: {k or "-": int(v) for k, v in zip(*np.unique(area[fcls_id == i].astype(str), return_counts=True))}
                             for c, i in CLASS_IDS.items() if (area[fcls_id == i] != "").any()}
    out = {"V": V, "F": F, "cls": fcls_id, "draw": draw, "area": area, "box": box, "L": L, "rep": rep}
    if within is not None:
        out["corners"] = {"x": cx, "y": cy, "z": zf, "label": label}
    return out


def on_lines(V, W, lines, tol=None):
    """Which triangles W (vertex ids of V, mm) have every corner within tol (WALL_ON) of the polylines `lines` ([(n, 2)]) in
    plan: the step faces standing on a line."""
    tol = WALL_ON if tol is None else tol
    tree = shapely.STRtree([shapely.LineString(p) for p in lines if len(p) > 1])
    P = V[W].astype(float) / Q
    pts = shapely.points(P[:, :, 0].ravel(), P[:, :, 1].ravel())
    pi, _ = tree.query(pts, predicate="dwithin", distance=tol)
    on = np.zeros(len(pts), bool)
    on[pi] = True
    return on.reshape(-1, 3).all(1)


def xy_ids(V):
    """Each vertex's point in the plane as an id (vertices at one point, a step's two, share it)."""
    return np.unique(V[:, :2], axis=0, return_inverse=True)[1].ravel()


def face_up(V, F):
    """The triangles wound counter-clockwise seen from above (an upright one as it is). The page averages a corner's
    normal over the triangles of its draw class beside it (src/groundWorker.js): the constrained Delaunay's faces
    (clockwise) beside the city mesh's triangles kept whole (counter-clockwise) cancelled there, and drew a dark seam a
    triangle wide round every piece of the terrain (#632)."""
    P = V[F][:, :, :2].astype(np.float64)
    s = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])
    F = F.copy()
    F[s < 0] = F[s < 0][:, [0, 2, 1]]
    return F


def step_walls(V, F, above=False):
    """Vertical faces along every edge where the two triangles beside it hold different vertices at the same point, each
    facing away from the higher triangle (seen from below the step; face_up's reason). With `above`: also each wall's
    triangle on the higher side (its draw class is the wall's)."""
    k = xy_ids(V)
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    tri = np.tile(np.arange(len(F)), 3)
    ka, kb = k[e[:, 0]], k[e[:, 1]]
    lo, hi = np.minimum(ka, kb), np.maximum(ka, kb)
    flip = ka > kb
    a = np.where(flip, e[:, 1], e[:, 0])
    b = np.where(flip, e[:, 0], e[:, 1])
    # (an edge's two sides in the order of their vertices, which is their positions' (V sorted, np.unique), not the order
    # of their triangles: that follows the faces' noding, which a line added anywhere in the tile changes, and the wall's
    # quad took the other split: 1,896 of the middle tile's 172,748 triangles between line 23's lattice-cell built with one
    # ring of tiles and with two, #738)
    order = np.lexsort((b, a, hi, lo))
    lo, hi, a, b, tri = lo[order], hi[order], a[order], b[order], tri[order]
    same = (lo[1:] == lo[:-1]) & (hi[1:] == hi[:-1])
    i = np.flatnonzero(same)
    a1, b1, a2, b2 = a[i], b[i], a[i + 1], b[i + 1]
    up = np.where(V[a1, 2] + V[b1, 2] >= V[a2, 2] + V[b2, 2], tri[i], tri[i + 1])
    out, side = [], []
    for p, q, r, s, u in zip(a1.tolist(), b1.tolist(), a2.tolist(), b2.tolist(), up.tolist()):
        if p == r and q == s:
            continue
        if p != r:
            out.append((p, q, r) if q == s else (p, q, s))
            side.append(u)
        if q != s:
            out.append((p, s, r) if p != r else (p, s, q))
            side.append(u)
    walls = np.asarray(out, int).reshape(-1, 3)
    side = np.asarray(side, int)
    if len(walls):
        W = V[walls].astype(np.float64)
        n = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
        away = W[:, :, :2].mean(1) - V[F[side]][:, :, :2].astype(np.float64).mean(1)
        back = (n[:, :2] * away).sum(1) < 0
        walls[back] = walls[back][:, [0, 2, 1]]
    return (walls, side) if above else walls


def edge_check(V, F, box):
    """Every edge in the plane used by two triangles, or on the border of the line's ground (`box`: a box or the
    corridor's polygon, ground_partition.line_area; the walls left out: they stand on the steps' edges): the edges used
    once, inside it."""
    flat = F[~is_wall(V, F)]
    k = xy_ids(V)
    first = np.zeros(k.max() + 1, int)
    first[k] = np.arange(len(k))
    e = np.vstack([flat[:, [0, 1]], flat[:, [1, 2]], flat[:, [2, 0]]])
    a, b = k[e[:, 0]], k[e[:, 1]]
    pairs = np.stack([np.minimum(a, b), np.maximum(a, b)], 1)
    u, cnt = np.unique(pairs, axis=0, return_counts=True)
    ax, ay = V[first[u[:, 0]], 0], V[first[u[:, 0]], 1]
    bxx, byy = V[first[u[:, 1]], 0], V[first[u[:, 1]], 1]
    once = cnt == 1
    if once.any():  # (an edge on the border: both ends and its middle within BORDER_TOL of it, the points on the 1 mm grid)
        i = np.flatnonzero(once)
        line = box.boundary
        d = np.maximum.reduce([shapely.distance(line, shapely.points(px / Q, py / Q)) for px, py in
                               ((ax[i], ay[i]), (bxx[i], byy[i]), ((ax[i] + bxx[i]) / 2, (ay[i] + byy[i]) / 2))])
        once[i[d <= BORDER_TOL]] = False
    more = cnt > 2
    out = {"edges": int(len(u)), "used once inside the box": int(once.sum()), "used more than twice": int(more.sum())}
    for name, m in (("first used once", once), ("first used more than twice", more)):
        if m.any():
            out[name] = [[[int(ax[i]) / Q, int(ay[i]) / Q], [int(bxx[i]) / Q, int(byy[i]) / Q], int(cnt[i])] for i in np.flatnonzero(m)[:5]]
    return out


BORDER_WELD = 1   # mm: vertices on a tile's border this near along it are at one place, and one if as near in height (weld_tile_borders)


def weld_tile_borders(V, F, tol=BORDER_WELD):
    """(V with the vertices on one of the world's tiles' borders within `tol` mm of each other along it at one place,
    F with those of them at one height within `tol` taking one index, how many vertices moved or took another's
    index). V in mm. The faces are built tile by tile, and a line crossing a tile's border is cut there in each of
    the two tiles: since the cut is made without the mm grid (free, #1010) the crossing is a float in each, and one
    exactly half a mm between two grid points went to either side: (-954.2025, 1024.0) on lines 22 and 23 was -954.203
    in one tile and both -954.202 and -954.203 in the other, a sliver 1 mm long and a crack (test_ground_mesh, batch
    I: 27 edges on four lines, 0 in batch H). Welded, the sliver has two corners on one vertex and goes with the
    degenerate triangles; the neighbours meet. A step's top and foot on the border move together, each keeping its
    height: welding the foot alone to its neighbour took it from under its top, a crack in plan (batch J, #1065: 6
    on line 9, a plot 88 mm under a survey area at (-1194, -314.92))."""
    T = int(round(TILE * Q))
    o = (int(round(ORIGIN[0] * Q)), int(round(ORIGIN[1] * Q)))
    V = np.array(V, np.int64)
    remap = np.arange(len(V))
    n = 0
    for across in (0, 1):   # (borders of constant x, then of constant y; `along` the other coordinate)
        along = 1 - across
        idx = np.flatnonzero((V[:, across] + o[across]) % T == 0)
        if len(idx) < 2:
            continue
        idx = idx[np.lexsort((V[idx, 2], V[idx, along], V[idx, across]))]
        group, first = [], None   # (the vertices of one place on this border line: within tol along of its first)
        for v in idx.tolist() + [None]:
            if v is not None and first is not None and V[v, across] == V[first, across] and V[v, along] - V[first, along] <= tol:
                group.append(v)
                continue
            for k, w in enumerate(group):   # (the place's vertices at its first's place; one index a height)
                if V[w, along] != V[first, along]:
                    V[w, along] = V[first, along]
                    n += 1
                hit = next((u for u in group[:k] if abs(int(V[w, 2] - V[u, 2])) <= tol and remap[u] != remap[w]), None)
                if hit is not None:
                    remap[w] = remap[hit]
                    n += 1
            group, first = [v], v
    return V, remap[F], n


def is_wall(V, F):
    """Triangles standing upright: two corners on one point."""
    xy = V[F][:, :, :2]
    return ((xy[:, 0] == xy[:, 1]).all(1) | (xy[:, 1] == xy[:, 2]).all(1) | (xy[:, 0] == xy[:, 2]).all(1))


def mesh_at(V, F, px, py):
    """The mesh's height at points (the upright walls left out): NaN off it; the highest where triangles overlap."""
    flat = F[~is_wall(V, F)]
    P = V[flat].astype(float) / Q
    tree = shapely.STRtree(shapely.polygons(np.concatenate([P[:, :, :2], P[:, :1, :2]], 1)))
    pi, ti = tree.query(shapely.points(px, py), predicate="intersects")
    out = np.full(len(px), np.nan)
    if len(pi):
        zz = plane(P[ti], px[pi], py[pi])
        np.fmax.at(out, pi, zz)
    return out


def axes(beds):
    """The axes of the tracks on the ground (not a bridge's: the bridge carries it, the page lays nothing under it)."""
    return [shapely.LineString([r[:2] for r in rows]) for k, rows in enumerate(beds.rows)
            if len(rows) > 1 and not beds.tracks[k].get("b")]


def rail_hits(lines, pts):
    """Point and rail indexes within RAIL_NEAR. Index short segments so a long diagonal track's box
    doesn't send every ground corner in a block through a distance test against the entire track."""
    xy, parent = shapely.get_coordinates(lines, return_index=True)
    starts = np.flatnonzero(parent[:-1] == parent[1:])
    a, b = xy[starts], xy[starts + 1]
    pad = RAIL_NEAR + 1e-8   # round the candidate boxes outwards, then apply the original distance test
    boxes = shapely.box(*(np.minimum(a, b) - pad).T, *(np.maximum(a, b) + pad).T)
    pi, segment = shapely.STRtree(boxes).query(pts)
    # A vertex can hit both adjacent segments. Project once against the original 3D rail, including
    # its original choice of foot at bends and on tracks that come back beside themselves.
    pi, li = np.divmod(np.unique(pi * len(lines) + parent[starts[segment]]), len(lines))
    near = shapely.dwithin(pts[pi], lines[li], RAIL_NEAR)
    return pi[near], li[near]


def on_rails(cx, cy, beds, outline):
    """Per point on a rail of a track on the ground (within RAIL_NEAR, off bridges): (the rail's height there, between
    its rows as the page draws the bed's edge, the lowest where rails meet; the lowest bed's surface at that rail point),
    NaN off them. Both are taken at the point's foot on the rail, and the beds' outline there decides "on the ground".
    (The faces' points lie on a 1 mm grid: at a joint of two tracks one 0.5 mm off the rail fell between their quads,
    and the bed surface carried out from the nearest gave 6 mm over the rail, line 37 s ~4000; one 0.1 mm off line 17's
    rail lay across another bed's edge, 6.4 mm lower; one 0.17 mm off line 37's lay outside the outline)"""
    lines = np.array([shapely.LineString([(x + nx * off[j], y + ny * off[j], z[j]) for x, y, nx, ny, off, z in rows])
                      for k, rows in enumerate(beds.rows) if len(rows) > 1 and not beds.tracks[k].get("b")
                      for j in (1, 2)], dtype=object)
    zr, zl = np.full(len(cx), np.nan), np.full(len(cx), np.nan)
    if not len(lines) or outline.is_empty:
        return zr, zl
    ux, uy, inv = mm_points(cx, cy)
    pts = shapely.points(ux, uy)
    pi, li = rail_hits(lines, pts)
    if not len(pi):
        return zr, zl
    foot = shapely.line_interpolate_point(lines[li], shapely.line_locate_point(lines[li], pts[pi]))
    fc = shapely.get_coordinates(foot, include_z=True)
    shapely.prepare(outline)
    keep = shapely.dwithin(outline, shapely.points(fc[:, 0], fc[:, 1]), 1e-6)
    pi, fc = pi[keep], fc[keep]
    z, low = np.full(len(ux), np.nan), np.full(len(ux), np.nan)
    if len(pi):
        np.fmin.at(z, pi, fc[:, 2])
        np.fmin.at(low, pi, beds.surface_at(fc[:, 0], fc[:, 1]))
    return z[inv], low[inv]


def rail_band(beds, outline, pieces):
    """Where the given pieces (raised areas beside a track, plots) come within RAIL_CLEAR of a rail on the ground: one
    polygon. (Line 17 s 17128, #507: a stop's island classed sidewalk lies along the outer rail, 9.5 cm over it; line 9's
    depot hall, a plot, 13.6 cm over its tracks' ends at the door)"""
    lines = [shapely.LineString([(x + nx * off[j], y + ny * off[j]) for x, y, nx, ny, off, _ in rows])
             for k, rows in enumerate(beds.rows) if len(rows) > 1 and not beds.tracks[k].get("b") for j in (1, 2)]
    if not lines or outline.is_empty or not pieces:
        return shapely.Polygon()
    on = [g for g in shapely.get_parts(shapely.intersection(np.array(lines, dtype=object), outline))
          if g.geom_type == "LineString" and not g.is_empty]
    if not on:
        return shapely.Polygon()
    buf = shapely.buffer(np.array(on, dtype=object), RAIL_CLEAR)
    tree = shapely.STRtree(buf)
    parts = []
    for g in pieces:
        hit = tree.query(g, predicate="intersects")
        if len(hit):
            parts += [p for p in shapely.get_parts(shapely.intersection(g, shapely.union_all(buf[hit])))
                      if p.geom_type == "Polygon" and p.area > SLIVER_BAND]
    return shapely.union_all(parts) if parts else shapely.Polygon()


def land_cover(L, x, y, water=None):
    """Per point: the terrain's draw class as the page colours its terrain (src/world.js buildTerrain: OSM's green, wood
    and water in the line data): "grass", "wood", "water" or "" (bare ground). (The page marks its 10 m cells in the
    data's order, water last; here grass, then wood, then water.) `water`: OSM's water with its islands
    (ground_partition.osm_water) in place of the line data's, which keeps outer rings only: its islands lay in it, #632."""
    out = np.full(len(x), "", dtype=object)

    def union(rings):
        polys = [shapely.Polygon([p[:2] for p in r]) for r in rings if len(r) >= 3]
        polys = [p if p.is_valid else shapely.make_valid(p) for p in polys]
        return shapely.union_all(polys) if polys else None
    green = L.get("green") or []
    for name, rings in (("grass", [g["p"] for g in green if g.get("t") != "wood"]),
                        ("wood", [g["p"] for g in green if g.get("t") == "wood"]), ("water", L.get("water") or [])):
        u = water if name == "water" and water is not None else union(rings)
        if u is not None and not u.is_empty:
            shapely.prepare(u)
            out[shapely.contains_xy(u, x, y)] = name
    return out


def crossing_pieces(survey, beds):
    """Per survey piece: a raised one with a track's axis in it (a crossing over the track)."""
    return np.array([c is not None for c in crossings(survey, beds)], bool)


def crossings(survey, beds):
    """Per survey piece: where the tracks' axes run through a raised one (lines; None where none does). The crossing
    is the piece within CROSS_NEAR of them, not the whole piece."""
    out = [None] * len(survey)
    ax = axes(beds)
    ri = [k for k, q in enumerate(survey) if q["c"] in RAISED]
    if ax and ri:
        tree = shapely.STRtree(ax)
        hit, ai = tree.query(np.asarray([survey[k]["g"] for k in ri], dtype=object), predicate="intersects")
        for j in np.unique(hit).tolist():
            k = ri[j]
            x = shapely.intersection(shapely.union_all([ax[a] for a in ai[hit == j]]), survey[k]["g"])
            out[k] = x if not x.is_empty else None
    return out


def heads_check(V, F, cls, beds, outline, named=()):
    """The written ground against the top of rail (a rail's row z + lift + BED_BELOW) at every rail point on the ground
    off bridges: the highest triangle there over it by more than RAIL_TOL buries the rail head (#508's done-when; the
    page's lint, tools/lint.js buriedRails). The places: per track and 20 m along it, the worst. `named`: (name, x, y)
    each, the rail points within PLACE_NEAR m of it on their own (#165's and #166's, ground_partition.RAIL_PLACES)."""
    import bed_surface
    pts, top, where = [], [], []
    for k, rows in enumerate(beds.rows):
        if beds.tracks[k].get("b"):
            continue
        for i, (x, y, nx, ny, off, z) in enumerate(rows):
            for j in (1, 2):
                pts.append((x + nx * off[j], y + ny * off[j]))
                top.append(z[j] + beds.lift[k][i] + bed_surface.BED_BELOW)
                where.append((k, i))
    if not pts:
        return {}
    pts, top, where = np.asarray(pts), np.asarray(top), np.asarray(where)
    on = shapely.contains_xy(outline, pts[:, 0], pts[:, 1]) if not outline.is_empty else np.zeros(len(pts), bool)
    pts, top, where = pts[on], top[on], where[on]
    from scipy.spatial import cKDTree
    # (only the triangles near a rail: line 17 holds 10.8 M)
    P = V[F].astype(float) / Q
    cen = P[:, :, :2].mean(1)
    rad = np.linalg.norm(P[:, :, :2] - cen[:, None], axis=2).max(1)
    d, _ = cKDTree(pts).query(cen, distance_upper_bound=float(rad.max()) + 0.01)
    near = d <= rad + 0.01
    z = mesh_at(V, F[near], pts[:, 0], pts[:, 1])
    over = z - top
    bad = np.flatnonzero(over > RAIL_TOL + 0.5 / Q)
    names = {i: c for c, i in CLASS_IDS.items()}
    # (the class of the highest triangle at each point over the rail)
    sub = F[near]
    kinds = {}
    if len(bad):
        Pn = V[sub].astype(float) / Q
        tree = shapely.STRtree(shapely.polygons(np.concatenate([Pn[:, :, :2], Pn[:, :1, :2]], 1)))
        pi, ti = tree.query(shapely.points(pts[bad, 0], pts[bad, 1]), predicate="intersects")
        zz = plane(Pn[ti], pts[bad[pi], 0], pts[bad[pi], 1])
        best = {}
        for a, t, h in zip(pi.tolist(), ti.tolist(), zz.tolist()):
            if a not in best or h > best[a][0]:
                best[a] = (h, names[int(cls[near][t])])
        kinds = {a: c for a, (h, c) in best.items()}
    places = {}
    for n, i in enumerate(bad.tolist()):
        k, r = where[i]
        key = (int(k), int(r * 1.5 // 20))  # (rows every ~1.5 m)
        if key not in places or over[i] > places[key][2]:
            places[key] = (round(float(pts[i, 0]), 2), round(float(pts[i, 1]), 2), float(over[i]), kinds.get(n, ""))
    worst = sorted(places.values(), key=lambda v: -v[2])
    by = {}
    for n in range(len(bad)):
        by[kinds.get(n, "")] = by.get(kinds.get(n, ""), 0) + 1
    out = {"rail points": int(len(pts)), "under the ground": int(len(bad)), "by the class over them": by,
           "places (track, 20 m)": len(places),
           "worst places: x, y, cm over, class": [[x, y, round(o * 100, 1), c] for x, y, o, c in worst[:12]]}
    for name, px, py in named:
        m = np.hypot(pts[:, 0] - px, pts[:, 1] - py) <= PLACE_NEAR
        o = over[m]
        out[name] = {"rail points": int(m.sum()), "under the ground": int((o > RAIL_TOL + 0.5 / Q).sum()),
                     "highest over the top of rail, mm": round(float(np.nanmax(o)) * 1000, 1) if np.isfinite(o).any() else None}
    return out


def rail_places(ln, L):
    """#165's and #166's places on this line (ground_partition.RAIL_PLACES): (name, x, y) on the route; none on a
    tile's slice of the city (no route)."""
    import ground_partition as gp
    from route import Route
    if len(L.get("path") or []) < 2:
        return []
    rt = Route(L["path"])
    return [(f"line {ln} s {s}", *rt.at(s)[:2]) for line, s, _ in gp.RAIL_PLACES if line == ln]


def rail_check(cx, cy, zf, kind, beds, outline):
    """The ground under every rail point of every bed row on the ground (the welded height of the bed's corner there)
    against the row's height (#508: within RAIL_TOL). Where two beds overlap (a switch, a crossing) the ground takes the
    lower one: those points are counted apart. A bridge's track is left out: the bridge carries it."""
    pts, want, n_bridge = [], [], 0
    for k, rows in enumerate(beds.rows):
        if beds.tracks[k].get("b"):
            n_bridge += 2 * len(rows)
            continue
        for x, y, nx, ny, off, z in rows:
            for j in (1, 2):
                pts.append((x + nx * off[j], y + ny * off[j]))
                want.append(z[j])
    if not pts:
        return {}
    pts, want = np.asarray(pts), np.asarray(want)
    on = shapely.contains_xy(outline, pts[:, 0], pts[:, 1]) if not outline.is_empty else np.zeros(len(pts), bool)
    pts, want = pts[on], want[on]
    from scipy.spatial import cKDTree
    on_bed = kind == "bed"
    pk = np.round(pts[:, 0] * Q).astype(np.int64) * 10_000_000_000 + np.round(pts[:, 1] * Q).astype(np.int64)
    got = np.full(len(pts), np.nan)
    if on_bed.any():  # (the bed's corner at the rail point; where tracks join, their rails lie a mm or two apart)
        dd, ii = cKDTree(np.column_stack([cx[on_bed], cy[on_bed]])).query(pts, distance_upper_bound=RAIL_NEAR)
        ok = np.isfinite(dd)
        got[ok] = zf[on_bed][ii[ok]]
    lowest = beds.surface_at(pts[:, 0], pts[:, 1])
    d = got - want
    under = np.isfinite(lowest) & (lowest < want - RAIL_TOL)  # (another bed lower there)
    own = ~under & np.isfinite(d)
    return {"rail points on the ground": int(len(pts)), "on bridges, left out": n_bridge,
            "within the tolerance": int((np.abs(d[own]) <= RAIL_TOL + 0.5 / Q).sum()),
            "off by more": int((np.abs(d[own]) > RAIL_TOL + 0.5 / Q).sum()),
            "worst, mm": round(float(np.abs(d[own]).max()) * 1000, 2) if own.any() else None,
            "first off": [[round(float(pts[i, 0]), 3), round(float(pts[i, 1]), 3), round(float(d[i]) * 1000, 1)]
                          for i in np.flatnonzero(own & (np.abs(np.nan_to_num(d)) > RAIL_TOL + 0.5 / Q))[:6]],
            "where another bed lies lower (the ground takes it)": int(under.sum()),
            "no bed corner within RAIL_NEAR (left out)": missing_kinds(cx, cy, kind, pk[np.isnan(d)]),
            "the nearest corner to those, mm p50 / p90 / max": nearest_mm(cx, cy, pts[np.isnan(d)])}


def nearest_mm(cx, cy, pts):
    from scipy.spatial import cKDTree
    if not len(pts):
        return None
    dd, _ = cKDTree(np.column_stack([cx, cy])).query(pts)
    return [round(float(np.percentile(dd, q)) * 1000, 1) for q in (50, 90, 100)]


def missing_kinds(cx, cy, kind, keys):
    """What holds the rail points that no bed corner holds: the kinds of the corners there, or none (not a vertex)."""
    ka = np.round(cx * Q).astype(np.int64) * 10_000_000_000 + np.round(cy * Q).astype(np.int64)
    by = {}
    for k, kd in zip(ka.tolist(), kind.tolist()):
        by.setdefault(k, set()).add(kd)
    out = {}
    for k in keys.tolist():
        name = "+".join(sorted(by[k])) if k in by else "not a vertex"
        e = out.setdefault(name, {"points": 0, "first": []})
        e["points"] += 1
        if len(e["first"]) < 4:
            xk = (k + 5_000_000_000) // 10_000_000_000
            e["first"].append([xk / Q, (k - xk * 10_000_000_000) / Q])
    return out


def page_counts(L, D):
    """The triangles the page drew for the ground before the ground file (#509): the 10 m grid and the survey's ground
    areas (the fine blocks, tools/fine_terrain.py, went with #510). A tile's slice of the city has no grid."""
    T = L.get("terrain")
    out = {"10 m grid": 2 * (T["nx"] - 1) * (T["ny"] - 1)} if T else {}
    from track_styles import ground_area
    n = 0
    for a in D.get("areas", []):
        if ground_area(a) and len(a["r"]) >= 3:
            n += len(a["r"]) - 2 + sum(len(h) for h in a.get("h", []))
    out["survey (outline triangulation, about)"] = n
    return out


# ---------------------------------------------------------------- the file
def zigzag(v):
    v = np.asarray(v, np.int64)
    return ((v << 1) ^ (v >> 63)).astype(np.uint64)


def varints(u):
    """Unsigned integers as LEB128 bytes."""
    u = np.asarray(u, np.uint64)
    out = bytearray()
    for v in u.tolist():
        while v >= 0x80:
            out.append((v & 0x7F) | 0x80)
            v >>= 7
        out.append(v)
    return bytes(out)


def read_varints(buf, n, off=0):
    out = np.empty(n, np.uint64)
    for i in range(n):
        v, sh = 0, 0
        while True:
            b = buf[off]
            off += 1
            v |= (b & 0x7F) << sh
            if b < 0x80:
                break
            sh += 7
        out[i] = v
    return out, off


def unzigzag(u):
    u = np.asarray(u, np.uint64)
    return ((u >> np.uint64(1)).astype(np.int64)) ^ -((u & np.uint64(1)).astype(np.int64))


def hilbert(x, y, order=20):
    """The index of cells (x, y) along a Hilbert curve over 2^order cells a side."""
    x, y = np.asarray(x, np.int64).copy(), np.asarray(y, np.int64).copy()
    d = np.zeros(len(x), np.int64)
    s = 1 << (order - 1)
    while s > 0:
        rx = ((x & s) > 0).astype(np.int64)
        ry = ((y & s) > 0).astype(np.int64)
        d += s * s * ((3 * rx) ^ ry)
        m = ry == 0
        flip = m & (rx == 1)
        x[flip], y[flip] = s - 1 - x[flip], s - 1 - y[flip]
        x[m], y[m] = y[m].copy(), x[m].copy()
        s >>= 1
    return d


def encode(V, F, cls, box, draw=None, area=None):
    """(bytes, layout): the vertices along a Hilbert curve over the box's 1 m cells, as differences of x, y, z in mm from
    the box's north-west corner and its base; per class its triangles, each turned to start at its lowest index (its
    winding kept), sorted by it and then by the other two: that index's difference to the previous one's and the other
    two as differences to it.
    (Line 37, 2.45 M triangles: by rows 12.0 MB gzip, along the curve 8.7 MB, brotli 7.3 MB.)
    Per triangle names, "" for none, after all the triangles: `draw` (what the page draws it as) and then `area` (the
    survey's class under it, what the page's lookup answers), each per class with names in the same order as runs (index
    into layout[layer][class], run length; their counts in layout[layer + "Runs"]), #509."""
    x0, y1 = round(box.bounds[0] * Q), round(box.bounds[3] * Q)
    base = int(V[:, 2].min())
    rel = np.stack([V[:, 0] - x0, y1 - V[:, 1], V[:, 2] - base], 1)
    order = np.argsort(hilbert(rel[:, 0] // Q, rel[:, 1] // Q), kind="stable")
    rank = np.empty(len(order), np.int64)
    rank[order] = np.arange(len(order))
    R = rel[order]
    d = np.diff(np.vstack([[0, 0, 0], R]), axis=0)
    parts = [varints(zigzag(d.ravel()))]
    layout = {"unit": 1 / Q, "x0": x0 / Q, "y1": y1 / Q, "base": base / Q, "vertices": int(len(V)), "classes": {}}
    runs = {name: {} for name in LAYERS}
    for c, i in CLASS_IDS.items():
        m = cls == i
        t = rank[F[m]]
        r = t.argmin(1) if len(t) else np.zeros(0, int)
        k = np.arange(len(t))
        t = np.stack([t[k, r], t[k, (r + 1) % 3], t[k, (r + 2) % 3]], 1) if len(t) else t.reshape(0, 3)
        # (by all three corners: those that share their lowest came in the order the triangulation gave them, the machine's:
        # of the 682 ground tiles that differed between Windows and Linux 470 held the same triangles in another order, #1618)
        o = np.lexsort((t[:, 2], t[:, 1], t[:, 0]))
        t = t[o]
        first = t[:, 0]
        dd = np.column_stack([np.diff(np.concatenate([[0], first])), t[:, 1] - first, t[:, 2] - first])
        parts.append(varints(zigzag(dd.ravel())))
        layout["classes"][c] = int(len(t))
        for name, per in (("draw", draw), ("area", area)):
            if per is None or not len(t):
                continue
            d = np.asarray(per, dtype=object)[m][o].astype(str)
            if (d != "").any():
                names, ids = np.unique(d, return_inverse=True)
                cut = np.flatnonzero(np.diff(ids)) + 1
                starts = np.concatenate([[0], cut])
                lens = np.diff(np.concatenate([starts, [len(ids)]]))
                runs[name][c] = (names.tolist(), np.column_stack([ids[starts], lens]).ravel())
    for name in LAYERS:
        if not runs[name]:
            continue
        layout[name], layout[name + "Runs"] = {}, {}
        for c, (names, rl) in runs[name].items():
            parts.append(varints(rl.astype(np.int64)))
            layout[name][c], layout[name + "Runs"][c] = names, int(len(rl) // 2)
    blob = b"".join(parts)
    layout["sections"] = [len(p) for p in parts]
    return blob, layout


def encode_tiles(V, F, cls, draw=None, area=None):
    """(bytes, layout): the mesh as the world's tiles (geo.TILE m squares on the S-JTSK grid, #30), one after another, each
    encoded on its own (encode(): its own vertices, those on its border repeated in its neighbour), so the page decodes
    the tiles it needs. A triangle goes to the tile holding its centre: the faces are built square by square on the same
    grid, so it lies in it. The layout: per tile its name, index, byte range and own layout; the totals; and per class
    every draw and area name a tile uses (the page's styles, src/groundDraw.js groundStyles)."""
    cen = V[F].mean(1) / Q
    e, n = tile_index(cen[:, 0], cen[:, 1])
    keys, inv = np.unique(np.column_stack([e, n]), axis=0, return_inverse=True)
    inv = inv.ravel()
    order = np.argsort(inv, kind="stable")
    cut = np.searchsorted(inv[order], np.arange(len(keys) + 1))
    per = {name: (None if v is None else np.asarray(v, dtype=object)) for name, v in (("draw", draw), ("area", area))}
    parts, tiles, off, names = [], [], 0, {name: {} for name in LAYERS}
    for k, (te, tn) in enumerate(keys.tolist()):
        m = order[cut[k]:cut[k + 1]]
        used, fl = np.unique(F[m], return_inverse=True)
        b, lay = encode(V[used], fl.reshape(-1, 3), cls[m], shapely.box(*tile_box(te, tn)),
                        None if per["draw"] is None else per["draw"][m], None if per["area"] is None else per["area"][m])
        tiles.append({"name": tile_name(te, tn), "e": te, "n": tn, "offset": off, "bytes": len(b), "layout": lay})
        for name in LAYERS:
            for c, v in (lay.get(name) or {}).items():
                names[name].setdefault(c, set()).update(v)
        parts.append(b)
        off += len(b)
    from geo import ORIGIN
    layout = {"tile": TILE, "origin": list(ORIGIN), "unit": 1 / Q, "vertices": int(sum(t["layout"]["vertices"] for t in tiles)),
              "triangles": int(len(F)), "classes": {c: int((cls == i).sum()) for c, i in CLASS_IDS.items()}, "tiles": tiles}
    for name in LAYERS:
        if names[name]:
            layout[name] = {c: sorted(v) for c, v in names[name].items()}
    return b"".join(parts), layout


def decode(blob, layout, draw=False, area=False):
    """(V (n, 3) float m, {class: (m, 3) indexes}); with `draw` also {class: per triangle its draw class's name}, with
    `area` also {class: per triangle the survey's class under it}. A tiled file (encode_tiles) as one mesh: its tiles
    decoded and the vertices they share on their borders welded (the same mm position)."""
    if "tiles" not in layout:
        return decode_one(blob, layout, draw, area)
    Vs, by, names, nv = [], {}, {"draw": {}, "area": {}}, 0
    for t in layout["tiles"]:
        got = decode_one(blob[t["offset"]:t["offset"] + t["bytes"]], t["layout"], draw, area)
        Vs.append(got[0])
        for c, f in got[1].items():
            by.setdefault(c, []).append(f + nv)
        k = 2
        for name, want in (("draw", draw), ("area", area)):
            if want:
                # (a tile names a class's triangles only where one has a name: the others' are "")
                for c, f in got[1].items():
                    v = got[k].get(c)
                    names[name].setdefault(c, []).append((v, len(f)))
                k += 1
        nv += len(got[0])
    V = np.vstack(Vs) if Vs else np.zeros((0, 3))
    keys, inv = np.unique(np.round(V * Q).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    V = keys / Q  # (a border vertex's copies from two tiles: the grid's point, not the first tile's, #865)
    out = {c: inv[np.vstack(f)] if f else np.zeros((0, 3), np.int64) for c, f in by.items()}
    extra = ()
    for name, want in (("draw", draw), ("area", area)):
        if want:
            extra += ({c: np.concatenate([np.full(m, "", dtype=object) if a is None else a for a, m in v])
                       for c, v in names[name].items() if any(a is not None for a, _ in v)},)
    return (V, out) + extra


def decode_one(blob, layout, draw=False, area=False):
    """decode() of one encode() blob (a tile, or a whole file before #30)."""
    n = layout["vertices"]
    u, off = read_varints(blob, 3 * n)
    R = np.cumsum(unzigzag(u).reshape(n, 3), axis=0)
    q = layout["unit"]
    V = np.column_stack([layout["x0"] + R[:, 0] * q, layout["y1"] - R[:, 1] * q, layout["base"] + R[:, 2] * q])
    out = {}
    for c, m in layout["classes"].items():
        u, off = read_varints(blob, 3 * m, off)
        d = unzigzag(u).reshape(m, 3)
        first = np.cumsum(d[:, 0])
        out[c] = np.column_stack([first, first + d[:, 1], first + d[:, 2]])
    if not (draw or area):
        return V, out
    names = {}
    for name in LAYERS:
        names[name] = {}
        for c, n in (layout.get(name + "Runs") or {}).items():
            u, off = read_varints(blob, 2 * n, off)
            rl = np.asarray(u, np.int64).reshape(n, 2)
            names[name][c] = np.repeat(np.asarray(layout[name][c], dtype=object)[rl[:, 0]], rl[:, 1])
    return (V, out) + ((names["draw"],) if draw else ()) + ((names["area"],) if area else ())


# ---------------------------------------------------------------- the road tunnels' mouths
MOUTH_FIT = {"road", "parking", "paved", "sidewalk", "cycle", "island", "median", "tram"}  # (src/structures.js until #682)
MOUTH_OVER, MOUTH_ON, MOUTH_NEAR = 0.3, 0.05, 5  # m, m, mm


def fit_mouths(ln, built, log=print):
    """The survey's street areas round a road tunnel's mouth often take the portal's crown into their outline (a road
    area at the Letenský tunel ran 191-206 m: a grey ramp across the opening). In each mouth's footprint (3 m out of it
    to its depth inward, its width + 1.5 m to each side: tools/ground_at.py Ground.mouths), a vertex of a street triangle
    (MOUTH_FIT, as the page's lookup holds it: not a wall, not upright) more than MOUTH_OVER over the tunnel road comes
    down to MOUTH_ON over it, and every vertex at one of those points (within MOUTH_NEAR in plan and height: a lawn, a
    bed or a step's wall sharing the corner) with it. The page did this at load until #682 (src/structures.js mouthFix);
    the tunnel road's height comes from the ground as it was before (its portals: the lowest ground out of the mouth).
    Changes built["V"]; returns the counts."""
    import ground_at
    import network
    L, V, F, cls, area = built["L"], built["V"], built["F"], built["cls"], built["area"]
    if not any(r.get("t") and r.get("c") and not r.get("z") for r in L.get("roads") or []):
        return {"mouths": 0}
    L = {**L, "roads": [dict(r) for r in L["roads"]]}
    network.widen_tram_streets(L)  # (the roads as the page has them: a tram street is wider, src/streets.js)
    blob, layout = encode_tiles(V, F, cls, built.get("draw"), area)
    mouths = ground_at.Ground(ln, L, file=(layout, blob)).mouths()
    if not mouths:
        return {"mouths": 0}
    x, y, z = V[:, 0] / Q, V[:, 1] / Q, V[:, 2] / Q
    # (the lookup's triangles: no walls, none upright)
    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    flat = ~(((x[a] == x[b]) & (y[a] == y[b])) | ((x[b] == x[c]) & (y[b] == y[c])) | ((x[a] == x[c]) & (y[a] == y[c])))
    street = (cls != CLASS_IDS["wall"]) & flat & np.isin(area.astype(str), sorted(MOUTH_FIT))
    cand = np.zeros(len(V), bool)
    cand[F[street].ravel()] = True
    near = np.zeros(len(V), bool)
    for m in mouths:
        r = m["D"] + m["w"] + 5
        near |= (np.abs(x - m["p"][0]) <= r) & (np.abs(y - m["p"][1]) <= r)
    moved = {}  # vertex -> its new height (m)
    for v in np.flatnonzero(cand & near).tolist():
        for m in mouths:
            d = (x[v] - m["p"][0]) * m["hx"] + (y[v] - m["p"][1]) * m["hy"]
            lat = (x[v] - m["p"][0]) * m["nx"] + (y[v] - m["p"][1]) * m["ny"]
            if d < -3 or d > m["D"] or abs(lat) > m["w"] + 1.5:
                continue
            zt = m["zAt"](d) + MOUTH_ON
            if float(np.float32(z[v])) > zt + MOUTH_OVER:
                moved[v] = zt
                break
    if not moved:
        return {"mouths": len(mouths), "points": 0, "vertices": 0}
    # every vertex at a moved point follows it (the page: each drawn vertex within MOUTH_NEAR of a moved one)
    P = V[list(moved)]
    to = np.array(list(moved.values()))
    from scipy.spatial import cKDTree
    tree = cKDTree(P.astype(float))
    idx = np.flatnonzero(near)
    hits = tree.query_ball_point(V[idx].astype(float), MOUTH_NEAR * math.sqrt(3) + 1e-6)
    n = 0
    for v, hs in zip(idx.tolist(), hits):
        if v in moved:
            V[v, 2] = int(round(moved[v] * Q))
            n += 1
            continue
        for h in sorted(hs):
            if (np.abs(V[v] - P[h]) <= MOUTH_NEAR).all():
                V[v, 2] = int(round(to[h] * Q))
                n += 1
                break
    walls = weld_coincident(built)
    log(f"  tunnel mouths: {len(mouths)}, {len(moved)} street points brought down, {n} vertices with them, {walls} "
        f"step walls between two of them gone")
    return {"mouths": len(mouths), "points": len(moved), "vertices": n, "walls gone": walls}


def weld_coincident(built):
    """Vertices at one position (mm) as one, and the triangles that loses (a step's wall between two vertices both brought
    down onto the tunnel road: fit_mouths) dropped with their names. The file holds each position once, as decode() reads
    it. Returns the triangles dropped."""
    V, F = built["V"], built["F"]
    u, inv = np.unique(V, axis=0, return_inverse=True)
    if len(u) == len(V):
        return 0
    F2 = inv.ravel()[F]
    good = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    built["V"], built["F"] = u, F2[good]
    for k in ("cls", "draw", "area"):
        if built.get(k) is not None:
            built[k] = built[k][good]
    return int((~good).sum())


def _first_rotation(t):
    """Each triangle (row of three vertex ids) turned to start at the corner that makes it least (its winding kept): two
    triangles are the same when their rows are equal whichever corner each was written from."""
    rots = [t, t[:, [1, 2, 0]], t[:, [2, 0, 1]]]
    best = rots[0]
    for r in rots[1:]:
        d = r != best
        k = np.argmax(d, 1)
        i = np.arange(len(t))
        less = d.any(1) & (r[i, k] < best[i, k])
        best = np.where(less[:, None], r, best)
    return best


def round_trip(built, blob, layout):
    """None when the file decodes to the built mesh, else the first difference: the same vertices (mm; the file holds
    each position once, decode() welds the tiles' borders) and per class the same triangles, each by its corners'
    positions in its winding, with the same draw and area names. Until #702 the report compared two counts and failed
    nothing: it read False for lines 17 and 22 in one of 2026-11-18's report sets, and a wrong triangle with the right
    counts read True. Counted, a vertex no triangle uses (the file leaves it out) or two at one position (the file holds
    it once) differ while the triangles are the same."""
    Vd, by, draw_d, area_d = decode(blob, layout, draw=True, area=True)
    Pd = np.round(Vd * Q).astype(np.int64)
    V, F, cls = np.asarray(built["V"], np.int64), np.asarray(built["F"]), np.asarray(built["cls"])
    used = np.unique(F)
    ub, ib = np.unique(V[used], axis=0, return_inverse=True)
    ud, idd = np.unique(Pd, axis=0, return_inverse=True)  # (decode() holds each position once: ud is Pd, sorted)
    if ub.shape != ud.shape or not (ub == ud).all():
        bad = len(ub) if ub.shape != ud.shape else int(np.flatnonzero((ub != ud).any(1))[0])
        return (f"vertices: {len(ud)} decoded, {len(ub)} built" if ub.shape != ud.shape else
                f"vertices: the {bad}th position decoded as {ud[bad].tolist()} mm, built {ub[bad].tolist()}")
    ids = np.full(len(V), -1, np.int64)
    ids[used] = ib.ravel()
    idd = idd.ravel()
    names = {"draw": built.get("draw"), "area": built.get("area")}
    for c, i in CLASS_IDS.items():
        m = cls == i
        tb, td = ids[F[m]], idd[by.get(c, np.zeros((0, 3), np.int64))]
        if len(tb) != len(td):
            return f"{c}: {len(td)} triangles decoded, {len(tb)} built"
        if not len(tb):
            continue
        tb, td = _first_rotation(tb), _first_rotation(td)
        keys_b, keys_d = [], []
        for name, dec in (("draw", draw_d), ("area", area_d)):
            nb = np.asarray(names[name], dtype=object)[m].astype(str) if names[name] is not None else np.full(len(tb), "")
            nd = np.asarray(dec[c], dtype=object).astype(str) if c in dec else np.full(len(td), "")
            keys_b.append(nb)
            keys_d.append(nd)
        ob = np.lexsort((*keys_b[::-1], tb[:, 2], tb[:, 1], tb[:, 0]))
        od = np.lexsort((*keys_d[::-1], td[:, 2], td[:, 1], td[:, 0]))
        diff = (tb[ob] != td[od]).any(1)
        for nb, nd in zip(keys_b, keys_d):
            diff |= nb[ob] != nd[od]
        if diff.any():
            k = int(np.flatnonzero(diff)[0])
            pos = lambda t: ud[t].tolist()  # noqa: E731
            return (f"{c}: a triangle decoded as {pos(td[od][k])} mm ({keys_d[0][od][k]!r}, {keys_d[1][od][k]!r}), "
                    f"built {pos(tb[ob][k])} ({keys_b[0][ob][k]!r}, {keys_b[1][ob][k]!r}); {int(diff.sum())} differ")
    return None


def write(ln, built, rep):
    import sources
    from atomic import replacing
    blob, layout = encode_tiles(built["V"], built["F"], built["cls"], built.get("draw"), built.get("area"))
    # (nothing written that does not decode to what was built: the build fails, #702)
    t0 = time.time()
    bad = round_trip(built, blob, layout)
    if bad:
        raise SystemExit(f"line {ln}: the ground file does not decode to the built mesh: {bad}")
    t_trip = time.time() - t0
    layout["provenance"] = sources.stamp("ground_mesh.py", {
        "ground": sources.single("terrain", "ipr-dtm", int(len(built["F"])), "triangles: the city mesh (IPR), the survey, "
                                 "the beds, the building plots, welded")})
    layout["attribution"] = sources.attribution(layout["provenance"])
    p = os.path.join(ROOT, "data", f"line{ln}.ground.bin")
    with replacing(p, "wb") as fh:
        fh.write(blob)
    with replacing(os.path.join(ROOT, "data", f"line{ln}.ground.json"), "w", encoding="utf-8") as fh:
        json.dump(layout, fh, separators=(",", ":"), ensure_ascii=False)
    size = {"raw MB": round(len(blob) / 1e6, 2), "gzip MB": round(len(gzip.compress(blob, 9)) / 1e6, 2)}
    try:
        import brotli
        size["brotli MB"] = round(len(brotli.compress(blob, quality=11)) / 1e6, 2)
    except ImportError:
        pass
    size["round trip"] = f"decodes to the built mesh ({t_trip:.1f} s): its vertices, and each class's triangles with their names"
    rep["file"] = size


# ---------------------------------------------------------------- the error against the raster
def raster_error(built, ln):
    """The mesh against IPR's 1 m raster at every LATTICE-th cell in the box, by distance from DI's tracks: mean and
    p99 of |error| (cm), all the ground and the terrain class alone."""
    import di_network
    from geo import Frame
    from ipr_dtm import IprDtm
    from scipy.spatial import cKDTree
    V, F, cls, box = built["V"], built["F"], built["cls"], built["box"]
    x0, y0, x1, y1 = box.bounds
    gx, gy = np.meshgrid(np.arange(math.ceil(x0) + 0.5, x1, LATTICE), np.arange(math.ceil(y0) + 0.5, y1, LATTICE))
    px, py = gx.ravel(), gy.ravel()
    F_ = Frame()
    zi = np.asarray(IprDtm().sample(px + F_.E0, py + F_.N0), float)
    zm = mesh_at(V, F, px, py)
    zt = mesh_at(V, F[cls == CLASS_IDS["terrain"]], px, py)
    net = di_network.load_network()
    segs = []
    for e in net.edges.values():
        c = np.asarray(e["line"].coords)[:, :2]
        for a, b in zip(c, c[1:]):
            n = max(1, int(math.hypot(*(b - a)) / 1.0))
            segs.append(a + (b - a) * np.linspace(0, 1, n + 1)[:, None])
    d, _ = cKDTree(np.vstack(segs)).query(np.column_stack([px, py]), distance_upper_bound=5000)
    out = {}
    for name, zz in (("all ground", zm), ("terrain class", zt)):
        e = np.abs(zz - zi) * 100
        ok = np.isfinite(e)
        out[name] = {}
        for a, b in BANDS:
            m = ok & (d >= a) & (d < b)
            out[name][f"{a}-{b if b < math.inf else ''} m"] = (
                {"cells": int(m.sum()), "mean cm": round(float(e[m].mean()), 2), "p99 cm": round(float(np.percentile(e[m], 99)), 1)}
                if m.any() else None)
    out["lattice m"] = LATTICE
    out["fallback levels"] = "IPR on every cell the box's city mesh holds (the city mesh's report: DMR 5G and the 10 m grid fill none)"
    return out


COLORS = {"terrain": (130, 175, 110), "survey": (150, 150, 158), "bed": (150, 90, 60), "plot": (210, 120, 120)}


def picture(ln, window, path, px=5, mesh=None):
    """The written ground seen from above at a window (x0, y0, x1, y1): each triangle its class's colour, shaded by its
    slope (light from the north-west), the steps' walls as red lines. mesh: (V in m, {class: triangles}) drawn in place
    of the line's written file (a place's build, tools/ground_place.py)."""
    from PIL import Image, ImageDraw
    if mesh is not None:
        V, by = mesh
    else:
        layout = json.load(open(os.path.join(ROOT, "data", f"line{ln}.ground.json"), encoding="utf-8"))
        with open(os.path.join(ROOT, "data", f"line{ln}.ground.bin"), "rb") as f:
            V, by = decode(f.read(), layout)
    x0, y0, x1, y1 = window
    n = int((x1 - x0) * px)
    im = Image.new("RGB", (n, n), (255, 255, 255))
    d = ImageDraw.Draw(im)
    light = np.array([-1.0, 1.0, 1.5])
    light /= np.linalg.norm(light)
    for c in ("terrain", "plot", "survey", "bed"):
        t = by[c]
        P = V[t]
        inside = ((P[:, :, 0] >= x0 - 5).any(1) & (P[:, :, 0] <= x1 + 5).any(1) & (P[:, :, 1] >= y0 - 5).any(1) &
                  (P[:, :, 1] <= y1 + 5).any(1))
        P = P[inside]
        nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        nrm *= np.sign(nrm[:, 2:3] + 1e-12)
        shade = 0.55 + 0.45 * np.clip((nrm / (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12)) @ light, 0, 1)
        for tri, sh in zip(P, shade):
            d.polygon([((a - x0) * px, (y1 - b) * px) for a, b, _ in tri], fill=tuple(int(v * sh) for v in COLORS[c]))
    W = V[by["wall"]]
    for tri in W:
        xy = np.unique(np.round(tri[:, :2], 3), axis=0)
        if len(xy) == 2 and (x0 <= xy[:, 0]).all() and (xy[:, 0] <= x1).all() and (y0 <= xy[:, 1]).all() and (xy[:, 1] <= y1).all():
            d.line([((a - x0) * px, (y1 - b) * px) for a, b in xy], fill=(220, 30, 30), width=1)
    im.save(path)


NOT_MEASURED = "not measured (tools/ground_mesh.py --error)"
PEAK_GB = 21  # a line's build at its peak: lines 22 and 17 hold 9 M terrain triangles (its turn among the heavy jobs, and
# tools/rebuild.py's)


def error_report(built, ln, measure):
    """The report's `error`: raster_error where it was asked for, else NOT_MEASURED. It reads the whole box's raster
    and looks every LATTICE-th cell up in the mesh twice: in ground batch B's build 105 / 495 / 375 / 38 / 58 s (lines
    9, 17, 22, 23, 37), 18 of the 95 minutes, for a figure no check and no file reads (#704)."""
    return raster_error(built, ln) if measure else NOT_MEASURED


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line")
    ap.add_argument("--lines")
    ap.add_argument("--mesh")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--error", action="store_true",
                    help="also measure the mesh against IPR's raster for the report (raster_error: 0.6-8 minutes a line; a "
                         "checkpoint's run, or a change of the terrain's thinning)")
    ap.add_argument("--min-free", type=float, default=4.0, help="GB: the run stops itself when free memory falls under it")
    ap.add_argument("--no-network", action="store_true",
                    help="the ground alone: tools/rebuild.py builds the network as a step of its own after it (#702)")
    a = ap.parse_args(argv)
    lines = a.lines.split(",") if a.lines else [a.line]
    rep_dir = os.path.join(ROOT, "reports", "ground-mesh")
    import threading
    import sysinfo

    def guard():  # (the machine is shared: this run ends itself rather than push it into swapping, as city_terrain.py)
        while True:
            if (sysinfo.available_gb() or 99) < a.min_free:
                print(f"free memory under {a.min_free} GB: stopped", flush=True)
                os._exit(3)
            time.sleep(2)
    threading.Thread(target=guard, daemon=True).start()
    os.makedirs(rep_dir, exist_ok=True)
    from baseline_store import HeavyJob
    # (a build: beside counts and other builds while its peak and its threads fit, #728)
    with HeavyJob("ground_mesh", share={"gb": PEAK_GB, "cores": a.threads}):
        for ln in lines:
            built = build(ln, a.mesh, a.threads)
            rep = built["rep"]
            t1 = time.time()
            rep["tunnel mouths"] = fit_mouths(ln, built)
            rep["seconds"]["mouths"] = round(time.time() - t1, 1)
            t1 = time.time()
            rep["error"] = error_report(built, ln, a.error)
            if a.error:
                rep["seconds"]["error"] = round(time.time() - t1, 1)
            if not a.no_write:
                write(ln, built, rep)
            if not (a.no_write or a.no_network):
                # (the network reads the survey from this file: built after it, every time, #658)
                import network
                rep["network"] = network.write(ln, network.build(ln, log=lambda m: print(m, flush=True)))
            if not a.no_write:
                import ground_partition as gp
                wins = {k: w for k, (l2, w) in gp.place_windows({ln: built["L"]}).items() if l2 == ln}
                bw = rep["partition"].get("bed window")
                if bw:
                    wins["bed"] = bw
                for name, w in wins.items():
                    pth = os.path.join(rep_dir, f"{name}-line{ln}.png")
                    picture(ln, w, pth)
                    rep.setdefault("pictures", []).append(os.path.relpath(pth, ROOT).replace(os.sep, "/"))
            with open(os.path.join(rep_dir, f"line{ln}.json"), "w", encoding="utf-8") as f:
                json.dump(rep, f, indent=1, ensure_ascii=False)
            print(json.dumps({k: v for k, v in rep.items() if k != "partition"}, indent=1, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
