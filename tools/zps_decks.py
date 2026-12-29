# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's decks (areas of level 1 and up) checked against the structures that carry them, kept flat over the
openings under them, and how thick they are (#445). Read by tools/dtm.py; numpy and shapely.

Checked heights. The source's boundary lines of a deck are often shared with level 0 (the wall under it, the street
beside it), and a deck's outline took their heights: on the Krejcárek viaduct (line 37) 53 % of the level-1 vertices
within 12 m of the route lie over 2 m under the rails, a tram area runs from 208.19 to 228.41 m; at Divadelní five of
the nine pieces over the underpass sag to its floor at the portals. A vertex counts as a deck height where it is
within TOL of its structure: the Mosty 3D model's top where the model is (tools/mosty3d.py), else the surveyed rails
(DI, DTMP: tools/dtmp_tracks.py) where they stand on a structure (RAISED over IPR) within REACH, else IPR's surface model
(tools/ipr_dsm.py, Surface) where no building and no tree's crown stands over the deck (#1018). Under it by more, the
vertex takes the structure's height plus the offset the deck's own vertices keep from it (the surveyed bed under the
ballast is 0.73 m under the rails on the Krejcárek viaduct). Only on a deck that has vertices on that structure, or
an area that lies inside a model with every vertex under it (Výtoň's railway on Železniční most); any other level-1
area under a structure is another one (a lower deck) and stays, counted. The model reaches EDGE past its faces: the
survey's outlines and its edges part by up to a metre. Then an area's outline that still steps between storeys (a run of
corners on another deck's edge over it, or on the storey below where no structure saw the deck) takes its own storey's
plane there (storeys).

Openings. Over an OSM way that passes under a deck (`tunnel=*`, `covered=yes`, layer -1 or above: not the metro), the
deck's top stays on its plane across the opening: its length from the way, its width from the survey's level-0
street and kerbs under it, where its edges should not sag (maintainer, 2026-11-10).

Thickness. A deck no model gives a body is SLAB thick, less where the way under it carries `maxheight` and SLAB would
leave less: the gap - maxheight - MARGIN (the clearance is OSM's maxheight plus a safety margin; maintainer,
2026-11-10). Divadelní: 5.26 - 4.4 - 0.1 = 0.76 m. Written as the area's `t` where it differs from SLAB.
"""
import math
import re

import numpy as np
import shapely
import shapely.ops
from shapely.ops import unary_union

import ties

# Calibrated where the rails, the model and the survey all exist (the five lines, main 973726c, #445): of the level-1
# vertices within 1.5 m of the rails (1,033) three lie over 2 m under the model's top; of those over 2 m under the
# rails (612) one lies within 2 m of it. Under the rails the survey's vertices gather from -1.0 to +0.5 m and thin out
# to -2.5 m; the sags reach -16 m. The model's top stands up to 1.7 m over the deck (parapets).
TOL = 2.0  # m under the structure: a height taken from the ground or the floor under the deck
REACH = 12.0  # m from a surveyed rail station: the deck that carries the track (the issue's 12 m)
RAISED = 3.0  # m of rail over IPR: the track stands on a structure
OVER = 2.5  # m over the rails: something over the track, not the deck it runs on
# not a deck's surface: a building's roof, a wall's top and foot, steps, and what lies under things (an underpass, a
# tunnel; at level 1 on line 17 by Modřany an underpass area sat 5.5 m under the model's top) or is level (water)
NOT_DECK = {"roof", "wall", "stairs", "underpass", "tunnel", "water"}
# the survey's outlines and Mosty 3D's edges part by up to a metre or so: of the deck vertices left on the ground off a
# model next to its vertices on it (the spikes along Krejcárek's road deck), 223 of 246 on line 37 lie within 1 m of a
# face, 237 within 1.5 m, and all of lines 9 and 17 within 1 m
EDGE = 1.5  # m outside a model's faces: still on it
# between two levels of one area's vertices: steeper is two decks (Libeň's viaducts side by side: 62-1404 % between the
# nearest vertices of two levels), gentler one deck sloping between its ends (Most Legií's road: 2.9 m over 139 m, 2 %;
# two paved areas on line 9: 2 % and 7 %)
GRADE = 0.25
TRUSS = 1.0  # m off a deck's median top: a truss, a pylon or a portal over the deck, not the deck (Výtoň: 210.4 m on 197.5)
SAG = 0.1  # m under the deck's plane over an opening: the target's tolerance at Divadelní
PLANE_REACH = 15.0  # m from the way under: the deck's vertices that give its plane
# m clear over a footway, a cycleway or steps without maxheight (with MARGIN, 2.3 m), the slab whatever it leaves; the
# passages have enough clearance on street view (maintainer, 2026-11-10)
WALK = 2.2
SIDEWALK = 10.0  # m from a street's way under a deck: its sidewalk, not a passage of its own
SLAB, MARGIN, MIN_SLAB = 1.0, 0.1, 0.3  # m: the default deck, the clearance's margin, the thinnest the page draws
STREET = {"road", "sidewalk", "tram", "parking", "cycle", "island", "median", "paved", "platform"}
RAMP_OVER, RAMP_LOW = 4.0, 1.0  # a deck area this far over IPR somewhere and within RAMP_LOW of it elsewhere: a ramp
# IPR's surface model (#1052) as the structure where neither a model nor the rails are (#1018 step 3)
SURFACE_OFFSET = 0.13  # m: the surface model over the terrain and the survey on open street, every line (#1052)
SURFACE_IN = 1.0  # m inside an area from its corner where the surface is read
CROWN = 4.0  # m round a tree of the register: its crown (tools/bench/survey_planes.py CROWN)
SURFACE_TOL = 1.0  # m: a corner within it of the surface lies on it; under it by more, on a level below the deck
SURFACE_STEP = 0.5  # m in a metre along the surface: more is a step (a bridge's edge over a lower deck), less a ramp
# a deck the survey does not draw (invent, #1018): Hlavní nádraží's ramp, line 9 (1095, -325), the bridge over the tram's
# cutting 15 m along the road, the survey's deck 1258 on 12 m of it, the rest drawn as the cutting's floor under it, 6 m
# down; the surface model sees the ramp whole, 205.0 to 202.7 m, smooth
DECK_CLASSES = {"deck", "road", "tram", "paved", "sidewalk", "cycle", "island", "parking"}  # (src/terrain.js DECK)
INVENT_CLEAR = 2.5  # m of the surface over the terrain along a car road: a structure carries the road there
INVENT_JOIN = 0.5   # m: the surface meets the terrain where the road comes onto the structure and leaves it
INVENT_MIN = 3.0    # m of road at least: a structure, not a car or a sign the cover misses
INVENT_STEP = 1.0   # m along the road
INVENT_SMOOTH = 3.0  # m either side along the road the deck's profile averages the surface over (below)
INVENT_REACH = 4.0  # m past the structure the surface may take to meet the terrain: the abutment, its edge smeared over the
# model's 1 m cells (Hlavní nádraží: 0.61 m over it 2 m past the cutting, 0.05 m 4 m past)
STOREY_REACH = 30.0  # m: the corners of an area's own storey that give the plane a run off it takes
# (align: one structure, one surface. A way over a structure's decks gives every deck corner within its reach one
# profile: a tram track its rails, a car road the surface model's lower envelope at the survey's level, #1018)
RING_STEP = 2.0     # m between an outline's points the page reads a deck's inside from (src/terrain.js RING_STEP)
ALIGN_STEP = 1.0    # m between a way's samples
ALIGN_MIN = 6.0     # m of a way on its decks: a structure, not a deck's corner the way grazes
TRAM_MIN = 2.0      # m of a track on a deck within TRAM_JOIN of its rails: its deck, however short (a culvert's slab under
# the track by Modřany, 61 m2: 0.69 m off the rails, the worst left in the city, with no run to lay it; the slab over
# Motolský potok, 2.8 m along the tracks and so three samples, 2 m from first to last: 0.22 m under the rails)
ALIGN_JOIN = 4.0    # m: a way reads the deck within this of the height it came at (src/terrain.js deckAt's tol)
ALIGN_SIDE = 4.0    # m past a way's edge its structure's corners take its profile: the sidewalks, the edge strips
ALIGN_STOREY = 2.5  # m: a corner further off the profile is another storey's, a deck over or under the way
DRIVE_NEAR = 10.0   # m along a run from where it drives a deck: the deck's corners there are its (by Hlavní nádraží the
# link leaving the Magistrála drives the bridge's outline only where it joins it again, and took the outline's corners
# along the split, 2.2 m over it, sinking the Magistrála 5 m)
ALIGN_GAP = 10.0    # m: a hole in a way's decks at most this long, the ground more than INVENT_CLEAR under, is filled
ALIGN_DENSE = 3.0   # m between the corners of an outline's edge along a way (the profile between them)
END_PAST = 4.0      # m a run's reach goes on past its ends: a deck's end askew to its way (ALIGN_SIDE along)
END_SKEW = 10.0     # m past its end at most a run's reach follows the deck it reads there, a bridge's end askew by
# more (DRIVE_NEAR: a corner further along from where the run drives its deck is not the run's)
SKEW_WITNESS = 0.3  # m nearer the surface model the way's level lies there than the deck's outline: the outline is wrong
END_BESIDE = 4      # samples of street before and after a run its level comes from (tools/line_heights.py DECK_BESIDE)
LOW_WIN = 4         # samples either side the surface's lower quarter is taken over: a car's deck under its traffic
KERB = 0.15         # m a sidewalk stands over a carriageway on a deck (src/groundDraw.js KERB)
STICK = 0.5         # m: a way stays on the deck it is on while that deck is within this of where it was (overlapping decks:
# by Hlavní nádraží the Magistrála's bridge outline, sloping down to the link along its edge, took the Magistrála 5 m
# down where it came 4 cm nearer than its carriageway)
DRIVE_SHARE = 0.3   # of the samples of the run driving a deck most: another run driving it less is not its way
DRIVE_OWN = 0.6     # of a run's own samples on a deck: its deck too, however long the others' runs on it (a fork's arm)
DRIVE_ON = 0.3      # m: a deck this near the one a way reads is driven too (the bridge's outline under its carriageway)
CHAIN_TURN = 0.9    # cos of the turn two car roads joined end to end make at most (about 25 degrees)
TRACK_HW = 1.6      # m either side of a track's axis its deck carries: the tram's body
STRIP_HW = 1.8      # m either side of a track's axis its own strip of a deck reaches: the body and 0.2 m (_strips)
RAIL_NEAR = 1.0     # m from a track's axis: the surveyed rails of that track (DI's axes, zps_ground.rail_points)
RAIL_SIDE = 15.0    # m across from a track: a car road this near on its structure lies at its rails (a bridge's width)
RAIL_FLUSH = 0.5    # m: a road's own profile this near the rails is flush with them (further: a raised bed beside it)
RAIL_EASE = 15.0    # m past where the track leaves a road's run the road comes back to its own profile
TRAM_JOIN = 1.0     # m: a track's deck lies within this of its rails (a deck further off is over or under the track:
# Těšnov's tram runs at the street's level, 185.6 m, under the Magistrála's flyover at 191.9 m)
SHORT_RUN = 30.0    # m of a car run at most that takes the survey's line where its deck is drawn even
SHORT_EVEN = 0.1    # m: the survey's corners beside a short run lie this near one line along it
JOIN_NEAR = 3.0     # m from a run's end to another run's line: the two roads meet there (a lane's end on a carriageway)
JOIN_EASE = 15.0    # m back along a run its end's move to the road it meets fades over (RAIL_EASE)
WHOLE_SIDE = 30.0   # m across from a way: the corners of a deck it drives are level with it this far (a carriageway's deck)
WHOLE_FEATURE = 30.0  # m of outline at most that corners a storey off the way span together: a bay, a stairs' head
WHOLE_BESIDE = 15.0  # m across from a way: a deck no way drives, touching one it drives, is laid with it (RAIL_SIDE)
SIDE_CLASSES = {"sidewalk", "cycle", "island"}
# (lift: a structure over a street drawn at the street's height)
STREET_CLASSES = {"road", "tram", "sidewalk", "parking", "cycle", "island"}  # the survey's ground areas of a street
LIFT_CLASSES = {"deck", "rail"}  # a bridge's outline, a railway: the survey's classes of a structure itself
LIFT_SHARE = 0.6    # of an area's inside: on the ground, and the surface model a storey over it
LIFT_STREET = 0.5   # of an area: the survey's own street lies under it
LIFT_STEP = 2.0     # m between the points an area's inside is read at
LIFT_MIN = 20.0     # m2: a smaller area is a sliver, not a structure
# (a made deck's structure across, from the archive's street lines: _across)
LINE_KINDS = {"road", "bridge", "railing", "barrier", "wall", "path"}  # tools/dtmp_lines.py's kinds seen from above
EDGE_KINDS = {"bridge", "railing", "barrier", "wall"}  # a structure's edge: nothing of it lies past one
LINE_REACH = 15.0   # m across from a way its structure's lines are looked for (RAIL_SIDE: a bridge's width)
LINE_ON = 0.6       # m: a line this near the way's profile lies on its structure (a crossfall of 2.5 % over 12 m, a kerb)
LINE_GAP = 8.0      # m between two neighbours of a section at most: bands, lines (a carriageway beside the track)
LINE_KERB = 1.0     # m past the last way's axis: the first line there is the carriageway's kerb, not a rail's edge
LINE_RISE = 0.3     # m: a sidewalk's lines lie this near its kerb's height (the kerb, a crossfall)
LINE_PAIR = 0.6     # m past an edge line: its other face (a parapet's two sides)
LINE_SIDE = 2.0     # m past a road's band edge its kerb line is looked for (OSM's width is a guess)
LINE_ROAD = 1.0     # m: a kerb line this near a road's profile is its carriageway's (TRAM_JOIN)
LINE_MIN = 5        # samples with a kerb line at least: a stretch, not a line the road crosses
LINE_THIN = 0.25    # m: a piece narrower than twice this is no deck
LINE_BRIDGE = 30.0  # m of a sidewalk's gap along the way at most that the sections either side carry it over
LINE_LANE = 2.5     # m wide: a strip beside a track that no car road is mapped on is a carriageway from this
STOREY_ACROSS = 1.0  # m of spread across their line: fewer, and an area's own storey is one side of it, a line
SURFACE_REACH = 30.0  # m: the corners on their structure a low corner walks the surface from, the nearest of them


class Model:
    """The Mosty 3D models' near-horizontal faces (decks, parapet tops, undersides) and their top at points."""

    def __init__(self, bridges=None):
        tris = bridges.tris if bridges is not None and len(bridges.tris) else np.zeros((0, 3, 3))
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]) if len(tris) else np.zeros((0, 3))
        flat = np.abs(n[:, 2]) > 0.7 * np.maximum(np.linalg.norm(n, axis=1), 1e-12) if len(tris) else np.zeros(0, bool)
        self.tris = tris[flat]
        self.owner = np.asarray(bridges.ids)[bridges.owner[flat]] if len(self.tris) else np.zeros(0, int)
        self.tree = shapely.STRtree(shapely.polygons(self.tris[:, :, :2])) if len(self.tris) else None
        self._foot = {}

    def _faces(self, x, y, pi, ti):
        """z of faces ti at points pi (each face's plane at its point nearest to the point: within it, the point itself)."""
        t = self.tris[ti]
        if not len(ti):
            return np.zeros(0)
        q = shapely.get_coordinates(shapely.shortest_line(shapely.polygons(t[:, :, :2]), shapely.points(x[pi], y[pi])))[0::2]
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = (t[:, k].T for k in range(3))
        d = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        ok = np.abs(d) > 1e-9
        d = np.where(ok, d, 1)
        a = ((y1 - y2) * (q[:, 0] - x2) + (x2 - x1) * (q[:, 1] - y2)) / d
        b = ((y2 - y0) * (q[:, 0] - x2) + (x0 - x2) * (q[:, 1] - y2)) / d
        return np.where(ok, a * z0 + b * z1 + (1 - a - b) * z2, -np.inf)

    def top(self, x, y, reach=None, only=None):
        """The highest face over each point and its feature id: (z, id) arrays, NaN and -1 where none. A point within
        `reach` (default EDGE) outside every face takes the highest face that near; `only`: of that feature alone."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        z, fid = np.full(len(x), np.nan), np.full(len(x), -1)
        if self.tree is None or not len(x):
            return z, fid
        reach = EDGE if reach is None else reach
        pts = shapely.points(x, y)
        pi, ti = self.tree.query(pts, predicate="intersects")
        if only is not None:
            pi, ti = pi[self.owner[ti] == only], ti[self.owner[ti] == only]
        if reach > 0:
            miss = np.setdiff1d(np.arange(len(x)), pi)
            if len(miss):
                mi, mt = self.tree.query(shapely.buffer(pts[miss], reach, quad_segs=2), predicate="intersects")
                if only is not None:
                    mi, mt = mi[self.owner[mt] == only], mt[self.owner[mt] == only]
                pi, ti = np.r_[pi, miss[mi]], np.r_[ti, mt]
        if not len(pi):
            return z, fid
        zz = self._faces(x, y, pi, ti)
        o = np.lexsort((zz, pi))  # by point, the highest last
        last = np.r_[pi[o][1:] != pi[o][:-1], True]
        p, k = pi[o][last], o[last]
        good = np.isfinite(zz[k])
        z[p[good]], fid[p[good]] = zz[k][good], self.owner[ti[k][good]]
        return z, fid

    def faces(self, x, y, only=None, band=None):
        """Every face of feature `only` over each point (within EDGE where none is right over it): a list of arrays.
        band (lo, hi): only faces at those heights, so a point beside its deck and over a lower structure finds the
        deck (Modřany, line 17: a sidewalk's edge by the deck at 209 m lies over a structure at 193 m)."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = [np.zeros(0) for _ in x]
        if self.tree is None or not len(x):
            return out
        pts = shapely.points(x, y)

        def at(pi, ti):
            zz = self._faces(x, y, pi, ti)
            k = (zz >= band[0]) & (zz <= band[1]) if band is not None else np.ones(len(pi), bool)
            return pi[k], ti[k], zz[k]

        pi, ti, zz = at(*self.tree.query(pts, predicate="intersects"))
        miss = np.setdiff1d(np.arange(len(x)), pi)
        if len(miss):
            mi, mt = self.tree.query(shapely.buffer(pts[miss], EDGE, quad_segs=2), predicate="intersects")
            mp, mt, mz = at(miss[mi], mt)
            pi, ti, zz = np.r_[pi, mp], np.r_[ti, mt], np.r_[zz, mz]
        if only is not None:
            k = self.owner[ti] == only
            pi, zz = pi[k], zz[k]
        for p, z_ in zip(pi, zz):
            out[p] = np.r_[out[p], z_]
        return out

    def footprint(self, fid):
        """A feature's faces in plan (cached)."""
        if fid not in self._foot:
            self._foot[fid] = unary_union(shapely.polygons(self.tris[self.owner == fid][:, :, :2]).tolist()).buffer(EDGE)
        return self._foot[fid]


def inward(ring, poly, dist):
    """Each corner of a ring ((n, 2)) moved dist m into the polygon along its bisector."""
    P = np.asarray(ring, float)
    e1 = P - np.roll(P, 1, 0)
    e2 = np.roll(P, -1, 0) - P
    for e in (e1, e2):
        e /= np.maximum(ties.hypot(*e.T), 1e-9)[:, None]
    nb = np.column_stack([-e1[:, 1], e1[:, 0]]) + np.column_stack([-e2[:, 1], e2[:, 0]])
    flat = ties.hypot(*nb.T) < 1e-6
    nb[flat] = np.column_stack([-e1[flat, 1], e1[flat, 0]])
    nb /= np.maximum(ties.hypot(*nb.T), 1e-9)[:, None]
    q = P + 0.5 * nb
    nb[~shapely.contains_xy(poly, q[:, 0], q[:, 1])] *= -1
    return P + dist * nb


class Surface:
    """IPR's surface model (tools/ipr_dsm.py, #1052) as a deck's structure where no model and no rails are: its height
    SURFACE_IN m inside the area from each corner along the corner's bisector (a deck's edge smears over the next 1 m
    cell), less SURFACE_OFFSET; none where that point lies under `cover` (the buildings, the trees' crowns: a roof or a
    canopy over the deck is no witness of it) or the model has none. dsm: an IprDsm; frame: geo.Frame; ground: IPR's
    terrain at local points (a corner it lifts lies on it: the storey below, check)."""

    def mask(self, x, y):
        """A city can query its indexed cover locally without merging every building and tree crown."""
        if hasattr(self.cover, "contains_xy"):
            return self.cover.contains_xy(x, y)
        return shapely.contains_xy(self.cover, x, y)

    def __init__(self, dsm, frame, cover=None, ground=None):
        self.dsm, self.F, self.ground = dsm, frame, ground
        self.cover = None if cover is None or cover.is_empty else cover
        if self.cover is not None and not hasattr(self.cover, "contains_xy"):
            shapely.prepare(self.cover)

    def joined(self, areas, w0, w1):
        """Whether the surface runs from corner w0 to corner w1 ((area, ring, vertex), each read SURFACE_IN m inside its
        area) without a step: every metre of the way it rises or falls no more than SURFACE_STEP (points under the
        cover left out, at least half of them read)."""
        p0, p1 = (self._inside(areas, w) for w in (w0, w1))
        if p0 is None or p1 is None:
            return False
        n = max(2, int(np.ceil(ties.hypot(*(p1 - p0)))) + 1)
        t = np.linspace(0.0, 1.0, n)
        q = p0[None] + t[:, None] * (p1 - p0)[None]
        E, N = self.F.to_jtsk(q[:, 0], q[:, 1])
        z = np.asarray(self.dsm.sample(E, N), float)
        if self.cover is not None:
            z[self.mask(q[:, 0], q[:, 1])] = np.nan
        ok = np.isfinite(z)
        if ok.sum() < max(2, n / 2):
            return False
        s = t[ok] * ties.hypot(*(p1 - p0))
        return bool((np.abs(np.diff(z[ok])) <= SURFACE_STEP * np.maximum(np.diff(s), 1.0)).all())

    def _inside(self, areas, w):
        ai, ri, vi = w
        a = areas[ai]
        poly = shapely.Polygon(np.asarray(a["r"], float)[:, :2],
                               [np.asarray(h, float)[:, :2] for h in a.get("h", []) if len(h) >= 3]).buffer(0)
        ring = np.asarray([q[:2] for q in _ring(a, ri)], float)
        if len(ring) < 3 or poly.is_empty:
            return None
        return inward(ring, poly, SURFACE_IN)[vi]

    def points(self, x, y):
        """The surface at points (local), less SURFACE_OFFSET, NaN under the cover or where the model has none."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        E, N = self.F.to_jtsk(x, y)
        z = np.asarray(self.dsm.sample(E, N), float) - SURFACE_OFFSET
        if self.cover is not None and len(x):
            z[self.mask(x, y)] = np.nan
        return z

    def at(self, areas, where):
        """The surface at each (area, ring, vertex) of where, NaN where it gives none."""
        out = np.full(len(where), np.nan)
        by = {}
        for n, (ai, ri, vi) in enumerate(where):
            by.setdefault((ai, ri), []).append((n, vi))
        polys = {}
        for (ai, ri), lst in by.items():
            if ai not in polys:
                a = areas[ai]
                polys[ai] = shapely.Polygon(np.asarray(a["r"], float)[:, :2],
                                            [np.asarray(h, float)[:, :2] for h in a.get("h", []) if len(h) >= 3]).buffer(0)
            ring = np.asarray([q[:2] for q in _ring(areas[ai], ri)], float)
            if len(ring) < 3 or polys[ai].is_empty:
                continue
            q = inward(ring, polys[ai], SURFACE_IN)[[vi for _, vi in lst]]
            E, N = self.F.to_jtsk(q[:, 0], q[:, 1])
            z = np.asarray(self.dsm.sample(E, N), float) - SURFACE_OFFSET
            if self.cover is not None:
                z[self.mask(q[:, 0], q[:, 1])] = np.nan
            out[[n for n, _ in lst]] = z
        return out


class Rails:
    """Surveyed rail stations (zps_ground.rail_points) that stand on a structure: RAISED over IPR."""

    def __init__(self, rails, ground):
        x, y, z = (np.asarray(v, float) for v in rails)
        g = np.asarray(ground(x, y), float) if len(x) else np.zeros(0)
        keep = np.isfinite(g) & (z - g > RAISED)
        self.x, self.y, self.z = x[keep], y[keep], z[keep]
        self.tree = shapely.STRtree(shapely.points(self.x, self.y)) if len(self.x) else None

    def at(self, x, y):
        """Top of rail of the nearest raised station within REACH of each point, NaN where none."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = np.full(len(x), np.nan)
        if self.tree is None or not len(x):
            return out
        pi, si = self.tree.query_nearest(shapely.points(x, y), max_distance=REACH)
        first = np.r_[True, pi[1:] != pi[:-1]]
        out[pi[first]] = self.z[si[first]]
        return out


def _polys(areas, keep):
    return {i: shapely.Polygon(np.asarray(a["r"], float)[:, :2]).buffer(0) for i, a in enumerate(areas)
            if keep(a) and len(a["r"]) >= 3}


def deck_groups(areas):
    """Connected decks: level-1+ areas (not NOT_DECK) whose outlines touch, as {area index: group}."""
    polys = _polys(areas, lambda a: a["l"] >= 1 and a["c"] not in NOT_DECK)
    ids = list(polys)
    parent = {i: i for i in ids}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    if ids:
        tree = shapely.STRtree([polys[i].buffer(0.3) for i in ids])
        for a, b in zip(*tree.query([polys[i] for i in ids], predicate="intersects")):
            parent[root(ids[a])] = root(ids[b])
    return {i: root(i) for i in ids}


def _vertices(areas):
    """(area, ring, vertex) and x, y, z of every deck vertex with a height."""
    where, xyz = [], []
    for ai, a in enumerate(areas):
        if a["l"] < 1 or a["c"] in NOT_DECK:
            continue
        for ri, r in enumerate([a["r"], *a.get("h", [])]):
            for vi, q in enumerate(r):
                if q[2] is not None:
                    where.append((ai, ri, vi))
                    xyz.append(q[:3])
    return where, np.asarray(xyz, float).reshape(-1, 3)


def _ring(a, ri):
    return a["r"] if ri == 0 else a["h"][ri - 1]


def check(areas, model, rails, surface=None):
    """Level-1+ vertices more than TOL under their structure take its height and their deck's offset from it (in place).
    model: Model; rails: Rails. Returns counts by reason, the areas left under a structure no vertex of their deck is on,
    and the vertices a structure checks with its height there (flatten keeps them within TOL of it):
    {"vertices": {"model": n, "rails": n, "inside": n}, "held": n, "heldAreas": [...], "over": n,
    "checked": {(area, ring, vertex): z}}.

    An area that lies inside a model's faces (its footprint, EDGE wide) with every vertex more than TOL under them is on
    that structure with the survey's ground heights, and takes the model's top: Výtoň's railway and its walkway on
    Železniční most's land span, 5 m over the street (maintainer, 2026-11-10: three levels there, the highest the railway
    bridge with its walkway, the middle one our tram tracks, the car road and the sidewalk towards the river, the
    lowest right by the water); the road over the two arches
    on line 22 at 50.0850 N 14.3835 E. Each vertex takes the model's face nearest to its deck's median top (a portal or a
    truss over part of the deck is not the deck), the median where none is within TRUSS."""
    where, xyz = _vertices(areas)
    out = {"vertices": {"model": 0, "rails": 0, "surface": 0, "inside": 0}, "held": 0, "heldAreas": [], "over": 0,
           "checked": set()}
    if not len(where):
        return out
    x, y, z = xyz.T
    mz, mid = model.top(x, y)
    rz = rails.at(x, y)
    on_model = np.isfinite(mz)
    # (the surface model where neither is: the decks Mosty 3D has no model of and no surveyed track runs on, #1018)
    sz = surface.at(areas, where) if surface is not None else np.full(len(z), np.nan)
    # (and over the rails: where the surface stands more than SURFACE_TOL over raised rails within REACH, the corner is on
    # something higher than the track's deck. Hlavní nádraží's ramp by the station, line 9 (1098, -326), runs beside
    # the tram's cutting, the rails 201.83 m, the ramp 203.4-204.4 m: its edge was pinned to the rails, a tent across it)
    with np.errstate(invalid="ignore"):
        over_rails = np.isfinite(sz) & (sz - rz > SURFACE_TOL)
    on_rails = ~on_model & np.isfinite(rz) & (z <= rz + OVER) & ~over_rails
    # (no OVER here: the surface is seen from above, a corner over it by more than SURFACE_TOL stands where it sees
    # nothing, unless a cover is there, and it comes down as a low one goes up)
    on_surface = ~on_model & ~on_rails & np.isfinite(sz)
    ref = np.where(on_model, mz, np.where(on_rails, rz, np.where(on_surface, sz, np.nan)))
    key = [("model", int(f)) if m else ("rails", 0) if r else ("surface", 0) if sf else None
           for m, f, r, sf in zip(on_model, mid, on_rails, on_surface)]
    off = z - ref
    # (the surface model reads a deck within 0.1-0.2 m, #1052; a model's top stands up to 1.7 m over it, parapets)
    tol = np.array([SURFACE_TOL if k is not None and k[0] == "surface" else TOL for k in key])
    agree = np.abs(off) <= tol
    low = off < -tol
    out["over"] = int((off > TOL).sum())
    out["checked"] = {where[n]: float(ref[n]) for n in np.flatnonzero(np.isfinite(ref))}
    group = deck_groups(areas)
    ok, by_area, by_class, by_group = set(), {}, {}, {}
    # (a vertex on a model that also agrees with raised rails within REACH counts for the rails too: with the model's
    # EDGE most of Krejcárek's deck is the model's, and its tram areas past the model's side found no deck on the rails)
    on_rail_too = np.isfinite(rz) & (z <= rz + OVER) & (np.abs(z - rz) <= TOL)
    for (ai, _, _), k, o, g, rt, zr in zip(where, key, off, agree, on_rail_too, z - rz):
        gr, c = group.get(ai, ai), areas[ai]["c"]
        for kk, oo, yes in ((k, o, g), (("rails", 0), zr, rt and k != ("rails", 0))):
            if not yes:
                continue
            ok.add((gr, kk))
            by_area.setdefault((ai, kk), []).append(oo)
            by_class.setdefault((gr, c, kk), []).append(oo)
            by_group.setdefault((gr, kk), []).append(oo)
    # (the surface is everywhere: a lower deck's corner under a higher bridge, or under a roof the cover misses, is
    # more than SURFACE_TOL under it too, and its deck has corners on it where it peeks out. A corner the surface lifts
    # lies where the surface runs on from its area's own corners on their structure (a model's, the rails', the
    # surface's; its deck group's where the area has none within SURFACE_REACH) without a step: walked from the nearest
    # of them, the surface rises or falls no more than SURFACE_STEP in a metre (Surface.joined). Under a higher bridge
    # it climbs the bridge's edge: lifts of 19-27 m without this, a sidewalk under the Chotkova ramp at Klárov, line 22
    # (-1014, 224). A ramp is no plane: Hlavní nádraží's road 1258 by the station, line 9 (1089, -330), is one slope
    # from 209 to 203 m over the tram's cutting (the maintainer's photograph, #1018), its corners on the cutting's floor
    # (197.7 m) and part-way down (201.9 m) the survey's lines under it)
    out["surfaceKept"] = 0
    if surface is not None:
        sf = np.array([k is not None and k[0] == "surface" for k in key])
        # (a corner over the surface too: Hlavní nádraží's road 1258, its corner at 207.14 m among the ramp's 204-205 m,
        # the surface 204.26 m, a peak in the deck)
        high = (off > tol) & sf
        cand = np.flatnonzero((low | high) & sf)
        if len(cand):
            grp = np.array([group.get(w[0], w[0]) for w in where])
            own = np.array([w[0] for w in where])
            base = np.flatnonzero(agree & np.isfinite(ref))
            # (the walk starts where the surface sees the corner it starts from, within SURFACE_TOL of its height: by a
            # bridge's edge the surface reads the quay 1 m inside corners Mosty 3D holds on the deck, and the walk from
            # them ran on the quay: line 17 (-840, -1190), two corners of a notch lowered from 195.5 m to 186.6 m. And a
            # corner comes down only to its area's own level, walked from a corner within TOL of the area's median)
            with np.errstate(invalid="ignore"):
                base = base[np.abs(z[base] - sz[base]) <= SURFACE_TOL]
            med = {ai: float(np.nanmedian(z[own == ai])) for ai in set(own[cand].tolist())}
            keep = np.zeros(len(cand), bool)
            for i, n in enumerate(cand):
                d = ties.hypot(x[base] - x[n], y[base] - y[n])
                level = ~high[n] | (np.abs(z[base] - med[own[n]]) <= TOL)
                m = base[(d <= SURFACE_REACH) & (own[base] == own[n]) & level]
                if not len(m):
                    m = base[(d <= SURFACE_REACH) & (grp[base] == grp[n]) & level]
                if not len(m):
                    continue
                j = m[np.argmin(ties.hypot(x[m] - x[n], y[m] - y[n]))]
                keep[i] = surface.joined(areas, where[n], where[j])
            drop = cand[~keep]
            low[drop] = False
            high[drop] = False
            out["surfaceKept"] = int(len(drop))
    else:
        high = np.zeros(len(z), bool)
    held = {}
    for n in np.flatnonzero(low | high):
        ai, ri, vi = where[n]
        k, gr, rn = key[n], group.get(ai, ai), ref[n]
        if (gr, k) not in ok and k[0] == "model":
            # (where two features meet, a vertex near one's face belongs to the one its deck is on: Libeň's viaducts,
            # side by side at 210.3 and 212.0 m)
            for g2, k2 in ok:
                if g2 == gr and k2[0] == "model":
                    zf = model.top(x[n:n + 1], y[n:n + 1], only=k2[1])[0][0]
                    if np.isfinite(zf) and z[n] < zf - TOL:
                        k, rn = k2, zf
                        break
        if (gr, k) not in ok:
            if low[n]:
                held.setdefault(ai, []).append(k)
            continue
        o = by_area.get((ai, k)) or by_class.get((gr, areas[ai]["c"], k)) or by_group[(gr, k)]
        _ring(areas[ai], ri)[vi][2] = round(float(rn + np.median(o)), 2)
        out["vertices"][k[0]] += 1
    mine = {}
    for n, (ai, _, _) in enumerate(where):
        if ai in held:
            mine.setdefault(ai, []).append(n)
    inside = {}  # (deck, feature): the areas lying inside that feature with every vertex under it
    for ai in list(held):
        ns = mine[ai]
        k = key[ns[0]]
        if k is None or k[0] != "model" or not all(low[n] and key[n] == k for n in ns):
            continue
        poly = shapely.Polygon(np.asarray(areas[ai]["r"], float)[:, :2]).buffer(0)
        if poly.area <= 0 or poly.difference(model.footprint(k[1])).area > 0.1 * poly.area:
            continue
        inside.setdefault((group.get(ai, ai), k[1]), []).append(ai)
    for (gr, f), ais in inside.items():
        # (the deck's level: the median top over all its vertices; each vertex takes its face nearest to it, the median
        # where none is within TRUSS: a portal or a truss over part of the deck, 210.4 m over Výtoň's 197.5 m)
        ns = [n for ai in ais for n in mine[ai]]
        med = float(np.median(ref[ns]))
        fz = model.faces(x[ns], y[ns], only=f)
        for n, zs in zip(ns, fz):
            _, ri, vi = where[n]
            best = zs[np.argmin(np.abs(zs - med))] if len(zs) else med
            _ring(areas[where[n][0]], ri)[vi][2] = round(float(best if abs(best - med) <= TRUSS else med), 2)
        out["vertices"]["inside"] += len(ns)
        for ai in ais:
            del held[ai]
    out["held"] = sum(len(v) for v in held.values())
    for ai, ks in held.items():
        r = np.asarray(areas[ai]["r"], float)[:, :2]
        out["heldAreas"].append({"area": ai, "c": areas[ai]["c"], "n": len(ks), "by": ks[0][0],
                                 "x": round(float(r[:, 0].mean()), 1), "y": round(float(r[:, 1].mean()), 1)})
    return out


def _rings(poly):
    """A polygon's outer ring and holes as coordinate lists (without the closing vertex)."""
    return [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(h.coords)[:-1] for h in poly.interiors]


def _steep(lo, hi):
    """Two levels of an area's vertices on structures are two decks when the nearest of them rise more than GRADE
    between them (a step or a gap between structures); otherwise one deck slopes from one to the other."""
    d = ties.hypot(lo[:, None, 0] - hi[None, :, 0], lo[:, None, 1] - hi[None, :, 1])
    i, j = np.unravel_index(np.argmin(d), d.shape)
    return hi[j, 2] - lo[i, 2] > GRADE * d[i, j]


def split(areas, model, checked=None):
    """A deck area whose vertices on structures stand at levels more than TOL apart and more than GRADE steep between
    them lies over several decks: one piece
    per level, cut along the model's faces at that level (EDGE wide), each piece's vertices on its deck's faces with the
    offset the area's own vertices keep from them; the parts beyond every structure keep their survey heights, the
    slivers between the decks go (in place: the area keeps its index for its first piece, the others are appended).
    Libeň's railway (line 37): the survey's railway areas span three viaducts side by side at 205.7, 210 and 212 m and
    sloped 7 m across the gaps between them (maintainer, 2026-11-10: several different viaducts, each
    straight across its spans). checked: check's record, kept true for the pieces.
    Returns {"areas": n split, "pieces": n}."""
    out = {"areas": 0, "pieces": 0}
    if model.tree is None:
        return out
    centroid_z = (model.tris[:, :, 2]).mean(axis=1)
    for ai in range(len(areas)):
        a = areas[ai]
        if a["l"] < 1 or a["c"] in NOT_DECK or len(a["r"]) < 3:
            continue
        r = np.array([[q[0], q[1], np.nan if q[2] is None else q[2]] for q in a["r"]], float)
        mz = model.top(r[:, 0], r[:, 1])[0]
        on = np.isfinite(mz) & np.isfinite(r[:, 2])
        if on.sum() < 2:
            continue
        p = r[on][np.argsort(r[on, 2], kind="stable")]
        zs = p[:, 2]
        cuts = np.array([c for c in np.flatnonzero(np.diff(zs) > TOL) if _steep(p[:c + 1], p[c + 1:])], int)
        if not len(cuts):
            continue
        poly = shapely.Polygon(r[:, :2], [np.asarray(h)[:, :2] for h in a.get("h", []) if len(h) >= 3]).buffer(0)
        near = model.tree.query(poly.buffer(EDGE))
        levels = sorted(np.split(zs, cuts + 1), key=len, reverse=True)
        taken, pieces = shapely.Polygon(), []
        for lv in levels:
            lo, hi, zc = lv.min() - TOL, lv.max() + TOL, float(np.median(lv))
            band = [t for t in near if lo <= centroid_z[t] <= hi]
            if not band:
                continue
            region = unary_union(shapely.polygons(model.tris[band][:, :, :2]).tolist()).buffer(EDGE, join_style="mitre")
            part = poly.intersection(region).difference(taken)
            taken = taken.union(part)
            # (the level's offset from its faces: the area's own vertices at this level)
            own = on & (r[:, 2] >= lv.min()) & (r[:, 2] <= lv.max())
            # (against the level's highest face, a slab's top, as check measures: Libeň's railway areas lie about 1 m
            # under the top, nearer the slab's underside, and the nearest face flipped between the two, 1.2 m steps)
            fz = model.faces(r[own, 0], r[own, 1], band=(lo, hi))
            offs = [z - f.max() for z, f in zip(r[own, 2], fz) if len(f)]
            off = float(np.median(offs)) if offs else 0.0
            for g in getattr(part, "geoms", [part]):
                if g.geom_type != "Polygon" or g.area < 1:
                    continue
                g = g.simplify(0.05)
                xy = _rings(g)
                pts = np.concatenate(xy)
                fz = model.faces(pts[:, 0], pts[:, 1], band=(lo, hi))
                z = np.array([f.max() + off if len(f) else np.nan for f in fz])
                # (a vertex past its level's faces, in a corner of the region's mitred edge: the height of the piece's
                # nearest vertex on them, not the level's median: at Libeň one level holds viaducts at 210 and 212 m)
                ok = np.isfinite(z)
                if ok.any() and not ok.all():
                    d = ties.hypot(pts[~ok, None, 0] - pts[None, ok, 0], pts[~ok, None, 1] - pts[None, ok, 1])
                    z[~ok] = z[ok][np.argmin(d, axis=1)]
                z[~np.isfinite(z)] = zc
                rings, k = [], 0
                for ring in xy:
                    rings.append([[round(float(x), 2), round(float(y), 2), round(float(zz), 2)]
                                  for (x, y), zz in zip(ring, z[k:k + len(ring)])])
                    k += len(ring)
                pieces.append((rings, True))
        # (beyond every structure: the parts that hold some of the area's own vertices off them, at the survey's heights)
        off_pts = r[~on & np.isfinite(r[:, 2])]
        rest = poly.difference(taken)
        for g in getattr(rest, "geoms", [rest]):
            if g.geom_type != "Polygon" or g.area < 1 or not len(off_pts):
                continue
            inside = shapely.distance(g, shapely.points(off_pts[:, 0], off_pts[:, 1])) < 0.01
            if not inside.any():
                continue  # (a sliver between the decks)
            src = off_pts[inside]
            rings = []
            for ring in _rings(g.simplify(0.05)):
                d = ties.hypot(ring[:, None, 0] - src[None, :, 0], ring[:, None, 1] - src[None, :, 1])
                z = src[np.argmin(d, axis=1), 2]
                rings.append([[round(float(x), 2), round(float(y), 2), round(float(zz), 2)] for (x, y), zz in zip(ring, z)])
            pieces.append((rings, False))
        if not pieces:
            continue
        base = {k: v for k, v in a.items() if k not in ("r", "h", "k")}
        if checked is not None:
            for key in [k for k in checked if k[0] == ai]:
                del checked[key]
        for n, (rings, on_structure) in enumerate(pieces):
            piece = {**base, "r": rings[0], **({"h": rings[1:]} if len(rings) > 1 else {})}
            idx = ai if n == 0 else len(areas)
            if n == 0:
                areas[ai] = piece
            else:
                areas.append(piece)
            if checked is not None and on_structure:
                for ri, ring in enumerate(rings):
                    for vi, q in enumerate(ring):
                        checked[(idx, ri, vi)] = q[2]
        out["areas"] += 1
        out["pieces"] += len(pieces)
    return out


def _deck_plane(p):
    """z over (x, y) through points p (n x 3, least squares): along their line where they lie on one (spread across it
    under STOREY_ACROSS: one side of an area, a plane's tilt across it unknown), their median for one or two."""
    p = np.asarray(p, float)
    c = p[:, :2].mean(axis=0)
    if len(p) < 2:
        m = float(p[0, 2])
        return lambda x, y: np.full(np.shape(x), m)
    u, s, vt = np.linalg.svd(p[:, :2] - c, full_matrices=False)
    across = s[1] / np.sqrt(len(p)) if len(s) > 1 else 0.0
    if len(p) >= 3 and across >= STOREY_ACROSS:
        A = np.column_stack([np.ones(len(p)), p[:, 0] - c[0], p[:, 1] - c[1]])
        k = np.linalg.lstsq(A, p[:, 2], rcond=None)[0]
        return lambda x, y: k[0] + k[1] * (np.asarray(x) - c[0]) + k[2] * (np.asarray(y) - c[1])
    d = vt[0]
    t = (p[:, :2] - c) @ d
    if np.ptp(t) < 1.0:
        m = float(np.median(p[:, 2]))
        return lambda x, y: np.full(np.shape(x), m)
    k = np.polyfit(t, p[:, 2], 1)
    return lambda x, y: k[1] + k[0] * ((np.asarray(x) - c[0]) * d[0] + (np.asarray(y) - c[1]) * d[1])


def storeys(areas, ground, checked=None, surface=None):
    """A deck area whose outline steps between storeys takes the plane of its own storey there (in place).

    Two neighbouring corners of a ring more than TOL apart and steeper than GRADE between them are a step (a deck's edge
    over the storey below, or another deck's edge over this one); the steps cut the rings into runs. Runs within TOL
    of one plane are one storey, the longest along the outline first; the longest storey is the area's, and the other
    runs' corners take its plane, fitted to its corners within STOREY_REACH of them. Hlavní nádraží, line 9 (1080, -337):
    the ramp by the station (road 1258, maintainer #1018: a smooth ramp to the junction, a one-lane connector under the
    Magistrála's bridges) has 15 corners on the ramp at 203.8-205.2 m and two at 208.2-208.5 m, the Magistrála deck's
    edge it passes under, 3 m up within 2-3 m.

    A run stays (held) where the move cannot be: down to the storey below (the longest storey on the ground, every
    corner within TOL of it, and another higher); more than TOL under IPR's ground (where a deck meets the street, its
    longest storey a level below: Národní divadlo's bridgehead, line 9 (-620, -598), a sidewalk's two corners on the
    street at 193.3 m, six by the quay at 188-189 m); and where the surface (Surface, read at the corners, the median
    over a run) says otherwise: over it by more than SURFACE_TOL, nothing standing there seen from above (Výtoň, line 17
    (-770, -2163): rail areas on the 197.5 m deck would have gone up to the truss's 207-210 m, the surface 197-205 m);
    or within SURFACE_TOL of the run's own heights where it is off the longest storey's by more, the run's storey the
    deck it sees. Beside or under another deck the surface sees that one over the run and the area's own storey where it
    is open, and neither refusal holds (Hlavní nádraží's ramp: 207.6-209.4 m over the two corners, the ramp's own
    within 1 m; Libeň's rail areas, line 37, their edge on the next viaduct's 210 m).
    checked: check's record, the moved corners leave it (no structure holds them).
    Returns {"areas": n, "vertices": n, "held": runs, "found": the areas on two storeys or more, "heldAreas":
    [{"area", "c", "why", "x", "y"} per area with a run held, why the first held run's reason: "on the ground", "under
    the ground", "over the surface", "the surface's storey"]}."""
    out = {"areas": 0, "vertices": 0, "held": 0, "found": 0, "heldAreas": []}
    for ai, a in enumerate(areas):
        if a["l"] < 1 or a["c"] in NOT_DECK or len(a["r"]) < 3:
            continue
        rings = [a["r"]] + list(a.get("h", []))
        if any(q[2] is None for ring in rings for q in ring):
            continue
        runs, pts, wts, ids = [], [], [], []
        for ri, ring in enumerate(rings):
            if len(ring) < 3:
                continue
            p = np.asarray(ring, float)
            n = len(p)
            d = ties.hypot(*(np.roll(p[:, :2], -1, 0) - p[:, :2]).T)  # (segment i: from corner i to i+1)
            dz = np.abs(np.roll(p[:, 2], -1) - p[:, 2])
            st = np.flatnonzero((dz > TOL) & (dz > GRADE * d))
            base = len(pts)
            pts.extend(p.tolist())
            wts.extend(((d + np.roll(d, 1)) / 2).tolist())
            ids.extend((ri, vi) for vi in range(n))
            if len(st) < 2:
                runs.append([base + i for i in range(n)])
                continue
            for s0, s1 in zip(st, np.roll(st, -1)):
                runs.append([base + (k % n) for k in range(s0 + 1, s1 + 1 + (n if s1 <= s0 else 0))])
        if len(runs) < 2:
            continue
        P, W = np.asarray(pts, float), np.asarray(wts, float)
        g = np.asarray(ground(P[:, 0], P[:, 1]), float)
        # (the storeys: runs joined to the longest left while within TOL of its plane)
        left = sorted(range(len(runs)), key=lambda i: -W[runs[i]].sum())
        levels = []
        while left:
            mine = [left.pop(0)]
            plane = _deck_plane(P[runs[mine[0]]])
            for i in list(left):
                r = runs[i]
                if np.all(np.abs(P[r, 2] - plane(P[r, 0], P[r, 1])) <= TOL):
                    mine.append(i)
                    left.remove(i)
                    plane = _deck_plane(P[[k for j in mine for k in runs[j]]])
            levels.append(mine)
        if len(levels) < 2:
            continue
        out["found"] += 1
        levels.sort(key=lambda m: -sum(W[runs[i]].sum() for i in m))
        own = [k for i in levels[0] for k in runs[i]]
        with np.errstate(invalid="ignore"):
            on_ground = bool(np.all(np.abs(P[own, 2] - g[own]) <= TOL))
        rest = [k for m in levels[1:] for i in m for k in runs[i]]
        at = {"area": ai, "c": a["c"], "x": round(float(P[:, 0].mean()), 1), "y": round(float(P[:, 1].mean()), 1)}
        if on_ground and np.any(P[rest, 2] > np.max(P[own, 2]) + TOL):
            out["held"] += sum(len(m) for m in levels[1:])
            out["heldAreas"].append({**at, "why": "on the ground"})
            continue
        sz = surface.at(areas, [(ai, ri, vi) for ri, vi in ids]) if surface is not None else np.full(len(P), np.nan)
        seen = np.isfinite(sz)
        own_off = float(np.median(np.abs(P[own, 2] - sz[own])[seen[own]])) if seen[own].any() else np.nan
        O = P[own]
        moved = 0
        for m in levels[1:]:
            for i in m:
                r = np.asarray(runs[i])
                near = np.min(ties.hypot(O[:, None, 0] - P[None, r, 0], O[:, None, 1] - P[None, r, 1]), axis=1) <= STOREY_REACH
                plane = _deck_plane(O[near] if near.sum() >= 2 else O)
                zr = plane(P[r, 0], P[r, 1])
                with np.errstate(invalid="ignore"):
                    hold = "under the ground" if np.any(zr < g[r] - TOL) else None
                v = seen[r]
                if not hold and v.any():
                    if float(np.median(zr[v] - sz[r][v])) > SURFACE_TOL:
                        hold = "over the surface"
                    elif float(np.median(np.abs(P[r, 2][v] - sz[r][v]))) <= SURFACE_TOL and own_off > SURFACE_TOL:
                        hold = "the surface's storey"
                if hold:
                    out["held"] += 1
                    if not out["heldAreas"] or out["heldAreas"][-1]["area"] != ai:
                        out["heldAreas"].append({**at, "why": hold})
                    continue
                for k, zz in zip(r, zr):
                    ri, vi = ids[k]
                    rings[ri][vi][2] = round(float(zz), 2)
                    if checked is not None:
                        checked.pop((ai, ri, vi), None)
                    moved += 1
        out["areas"] += bool(moved)
        out["vertices"] += moved
    return out


def lift(areas, surface, ground):
    """A structure over a street that the survey draws at the street's height goes up to its own (in place; #1018).
    A level-1 area that lies on the ground (under INVENT_CLEAR over IPR's terrain over LIFT_SHARE of its inside:
    nothing passes under it), with the survey's own street under it (ground areas of STREET_CLASSES under
    LIFT_STREET of it) and the surface model a storey over it (INVENT_CLEAR or more over LIFT_SHARE of its inside),
    is the structure the surface model sees: its corners take the median of the surface there. Bělehradská's railway
    bridge (797, -2273): one outline as `deck` and `rail`, 408 m2, its corners at 201.45-203.37 m, the street's
    201.3 m and the embankment's slopes, the surface model at 206-208 m; the page drew a crumpled deck at the tram's
    own height across both tracks (21 m of track off its deck, 4 tram tilts), and the street's surveyed road,
    level within 5 cm across 7.5 m, lay under it unread (the maintainer's photograph from the cab, #1119).
    Not: a deck with no surveyed street under it (it is the street: Těšnov's tram under the Magistrála), one with
    room under it (a bridge under another), one the surface model does not stand over. Returns {"areas", "m2", "at"}."""
    out = {"areas": 0, "m2": 0.0, "at": []}
    if surface is None:
        return out
    street = [shapely.Polygon([q[:2] for q in a["r"]]) for a in areas
              if a.get("l", 0) == 0 and a["c"] in STREET_CLASSES and len(a["r"]) >= 3]
    street = [p if p.is_valid else p.buffer(0) for p in street]
    if not street:
        return out
    stree = shapely.STRtree(street)
    for a in areas:
        # (the survey's own structure classes alone: the bridge is a `deck` and a `rail` of one outline. Of every
        # level-1 class the rule took 30 more areas in the city, 26 of them `paved` under a roof or an overhang the
        # cover does not mask, up to 37 m up)
        if a.get("l", 0) < 1 or a["c"] not in LIFT_CLASSES or a.get("inv") or len(a["r"]) < 3:
            continue
        poly = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in a.get("h") or [] if len(h) >= 3])
        poly = poly if poly.is_valid else poly.buffer(0)
        if poly.area < LIFT_MIN:
            continue
        x0, y0, x1, y1 = poly.bounds
        gx, gy = np.meshgrid(np.arange(x0 + LIFT_STEP / 2, x1, LIFT_STEP), np.arange(y0 + LIFT_STEP / 2, y1, LIFT_STEP))
        k = shapely.contains_xy(poly, gx.ravel(), gy.ravel())
        x, y = gx.ravel()[k], gy.ravel()[k]
        if len(x) < 6:
            continue
        d = PageDecks._dense([a["r"]] + list(a.get("h") or []))
        d2 = (d[None, :, 0] - x[:, None]) ** 2 + (d[None, :, 1] - y[:, None]) ** 2
        w = 1 / (d2 * d2 + 1e-3)
        z = (w * d[None, :, 2]).sum(axis=1) / w.sum(axis=1)  # (as the page reads a deck: PageDecks.z_at)
        g, s = np.asarray(ground(x, y), float), surface.points(x, y)
        ok = np.isfinite(g) & np.isfinite(s)
        if ok.sum() < 6:
            continue
        over = (s - z >= INVENT_CLEAR) & ok
        if (z - g < INVENT_CLEAR)[ok].mean() < LIFT_SHARE or over.sum() < LIFT_SHARE * ok.sum():
            continue
        under = [street[i] for i in stree.query(poly, predicate="intersects")]
        if not under or poly.intersection(shapely.union_all(under)).area < LIFT_STREET * poly.area:
            continue
        top = round(float(np.median(s[over])), 2)
        for ring in [a["r"]] + list(a.get("h") or []):
            for q in ring:
                q[2] = top
        c = poly.representative_point()
        out["areas"] += 1
        out["m2"] += float(poly.area)
        out["at"].append([round(c.x, 1), round(c.y, 1), a["c"], round(float(np.median(z)), 2), top])
    out["m2"] = round(out["m2"], 1)
    return out


def _deck_z(corners, x, y):
    """A deck's height inside its outline as the page reads it (src/terrain.js DtmSurface ringZ: its corners by inverse
    distance to the fourth power)."""
    w = 1 / (((corners[:, 0] - x) ** 2 + (corners[:, 1] - y) ** 2) ** 2 + 1e-3)
    return float((w * corners[:, 2]).sum() / w.sum())


def _cut_outline(cs, was, line, s, z):
    """A ring of a deck cut along a road's band: the corners it had keep their heights (was: (x, y) to cm), the new ones
    on the band's edge, and every 3 m along an edge between two of them, the road's profile z at s along line."""
    cs = np.asarray(cs)[:-1, :2]
    key = lambda q: (round(float(q[0]), 2), round(float(q[1]), 2))  # noqa: E731
    pts = []
    for p0, p1 in zip(cs, np.roll(cs, -1, axis=0)):
        n = max(1, int(np.ceil(ties.hypot(*(p1 - p0)) / 3.0))) if key(p0) not in was and key(p1) not in was else 1
        pts.extend(p0 + (p1 - p0) * t for t in np.arange(n) / n)
    out = []
    for q in pts:
        k = key(q)
        zq = was.get(k)
        out.append([k[0], k[1], zq if zq is not None else round(float(np.interp(line.project(shapely.Point(q)) + s[0], s, z)), 2)])
    return out


def invent(areas, roads, surface, ground):
    """Decks the survey does not draw where a car road runs on a structure (in place: appended to areas, level 1,
    class road, `inv` 1). Along each car road OSM tags no bridge or tunnel (data.roads: `c`, 5 m wide or more), every
    INVENT_STEP m: where the surface model (Surface.points: under no building, roof or tree's crown) stands more than
    INVENT_CLEAR over IPR's terrain and over what the survey draws there at level 0 for INVENT_MIN m or more, runs on
    without a step (SURFACE_STEP a metre) and meets
    the terrain within INVENT_JOIN where the road comes onto it and leaves it, a structure carries the road: a bridge
    or a ramp's span. (A street under a bridge does not come onto it: the surface steps up to the bridge over it.) Where
    the survey's own deck (DECK_CLASSES, level 1+) is not there, the road's width over the run takes a deck at the
    surface model's heights along it, shifted by an offset blended straight from where the road comes onto it to where
    it leaves (the survey deck's offset from the surface there, else the street's); the survey deck's corners over the
    road within SURFACE_TOL of that profile take it too. Returns {"areas": n, "m2": area, "roads": n, "moved": the
    survey decks' corners}."""
    out = {"areas": 0, "m2": 0.0, "roads": 0, "moved": 0, "cut": 0}
    if surface is None:
        return out
    decks, corners, deck_src, flat, flat_c = [], [], [], [], []
    for a in areas:
        if a["l"] < 0 or len(a["r"]) < 3 or any(q[2] is None for q in a["r"]):
            continue
        if a["l"] >= 1 and a["c"] not in DECK_CLASSES:
            continue
        poly = shapely.Polygon(np.asarray(a["r"], float)[:, :2]).buffer(0)
        if poly.is_empty:
            continue
        (decks if a["l"] >= 1 else flat).append(poly)
        if a["l"] >= 1:
            deck_src.append(a)
        (corners if a["l"] >= 1 else flat_c).append(np.asarray(a["r"], float))
    tree = shapely.STRtree(decks) if decks else None
    cut = set()
    ground0 = shapely.STRtree(flat) if flat else None
    new = []
    for r in roads:
        if not r.get("c") or r.get("b") or r.get("t") or r.get("f") or (r.get("w") or 0) < 5 or len(r["p"]) < 2:
            continue
        P = np.asarray(r["p"], float)[:, :2]
        cum = np.r_[0, np.cumsum(ties.hypot(*np.diff(P, axis=0).T))]
        if cum[-1] < INVENT_MIN:
            continue
        s = np.r_[np.arange(0, cum[-1], INVENT_STEP), cum[-1]]
        x, y = np.interp(s, cum, P[:, 0]), np.interp(s, cum, P[:, 1])
        sd = surface.points(x, y)
        tg = np.asarray(ground(x, y), float)
        # A run must clear both profiles. Skip the survey lookup if even the terrain alone rules it out.
        with np.errstate(invalid="ignore"):
            high = sd - tg > INVENT_CLEAR
        possible = np.flatnonzero(high)
        if not len(possible) or s[possible[-1]] - s[possible[0]] < INVENT_MIN:
            continue
        # (what the survey draws under the road at level 0, else the terrain: a culvert or a ditch under a street the
        # survey draws across at the street's level wants no deck; Hlavní nádraží's draws the cutting's floor)
        z0 = tg.copy()
        if ground0 is not None:
            for k, d in zip(*ground0.query(shapely.points(x, y), predicate="within")):
                z0[k] = _deck_z(flat_c[d], x[k], y[k])
        with np.errstate(invalid="ignore"):
            lifted = high & (sd - z0 > INVENT_CLEAR)
        # (the deck's profile: the surface averaged over INVENT_SMOOTH either side, its 1 m cells seeing joints, kerbs and
        # cars: along the ramp's centre line it fell 4.5 % for 2 m, then 10 %, and the cars drove 12.5 %)
        fin = np.isfinite(sd)
        w = np.ones(min(2 * int(round(INVENT_SMOOTH / INVENT_STEP)) + 1, len(s) - 1 + len(s) % 2))  # (odd, no longer than s)
        with np.errstate(invalid="ignore", divide="ignore"):
            sm = np.convolve(np.where(fin, sd, 0), w, "same") / np.convolve(fin.astype(float), w, "same")
        i, made = 0, False
        while i < len(s):
            if not lifted[i]:
                i += 1
                continue
            i0 = i
            while i + 1 < len(s) and lifted[i + 1]:
                i += 1
            j, i = i, i + 1
            if s[j] - s[i0] < INVENT_MIN:
                continue
            # (where the road comes onto it and leaves it: the nearest sample within INVENT_REACH where the surface meets
            # the terrain within INVENT_JOIN)
            with np.errstate(invalid="ignore"):
                meets = np.abs(sd - tg) <= INVENT_JOIN
            a = next((k for k in range(i0 - 1, -1, -1) if s[i0] - s[k] <= INVENT_REACH + INVENT_STEP and meets[k]), None)
            b = next((k for k in range(j + 1, len(s)) if s[k] - s[j] <= INVENT_REACH + INVENT_STEP and meets[k]), None)
            if a is None or b is None:
                continue
            seg = sd[a:b + 1]
            with np.errstate(invalid="ignore"):
                if not (np.isfinite(seg).all() and (np.abs(np.diff(seg)) <= SURFACE_STEP * np.maximum(np.diff(s[a:b + 1]), 1.0)).all()):
                    continue
            # (the survey's deck along it: its height less the surface's where a sample lies on it, within TOL; at the
            # ends, on the ground, none unless a deck is there)
            ss, zs = s[a:b + 1], sm[a:b + 1]
            off = np.full(len(ss), np.nan)
            if tree is not None:
                for k, d in zip(*tree.query(shapely.points(x[a:b + 1], y[a:b + 1]), predicate="within")):
                    o = _deck_z(corners[d], x[a + k], y[a + k]) - zs[k]
                    if abs(o) <= TOL and (np.isnan(off[k]) or abs(o) < abs(off[k])):
                        off[k] = o
            # (where the road comes onto it from the street and leaves it for the street, what the street keeps from the
            # surface: the survey's level 0 where it lies on the terrain within INVENT_JOIN, else the terrain, which meets
            # the surface there within INVENT_JOIN: the deck meets the street at both ends. Blended to the surface itself
            # over the 12 m to its far end, the ramp's invented deck fell at 15 %; held at the survey deck's offset all
            # along, it ended 0.6 m over the street, which fell 18 % back to it; taking the level 0 drawn there (the
            # connector's, sagging 2.9 m under the ramp's end into the cutting) it fell 22 %)
            for e in (0, len(ss) - 1):
                if np.isnan(off[e]):
                    k = a + e
                    st = z0[k] if np.isfinite(z0[k]) and abs(z0[k] - tg[k]) <= INVENT_JOIN else tg[k]
                    d = st - zs[e]
                    off[e] = float(np.clip(d, -INVENT_JOIN, INVENT_JOIN)) if np.isfinite(d) else 0.0
            # (the survey's deck along the road and the one invented beside it are one deck, the surface's profile
            # shifted by an offset blended straight from its abutment, INVENT_REACH before where the road comes onto
            # it, to where it leaves: the survey's deck at Hlavní nádraží's ramp runs 0.45 m over the surface model to
            # 2 m before the street, which keeps 0.1 m; the cars fell 17 % there, on the surface's 7-9 %; blended from
            # where the road comes on, 12.2 %, the survey's street before it 0.35 m over the surface)
            e0 = int(np.searchsorted(s, s[a] - INVENT_REACH))
            e1 = int(np.searchsorted(s, s[b] + INVENT_REACH, side="right")) - 1
            knots, ends = [s[e0], ss[-1]], [off[0], off[-1]]
            off = np.interp(ss, knots, ends)
            line = shapely.LineString(np.column_stack([x[a:b + 1], y[a:b + 1]]))
            # (over the structure and its abutments: from half a step past where the road comes onto it to half a step
            # before where it leaves it; the approaches lie on the ground and are drawn there)
            band = shapely.ops.substring(line, INVENT_STEP / 2, s[b] - ss[0] - INVENT_STEP / 2).buffer(
                r["w"] / 2, cap_style="flat")
            if tree is not None:
                # (where the survey draws the whole road's deck, nothing: at Národní by the theatre its deck went)
                near = tree.query(band)
                if len(near):
                    left = band.difference(shapely.union_all([decks[k] for k in near]))
                    if not any(g.geom_type == "Polygon" and g.area >= 4 for g in getattr(left, "geoms", [left])):
                        continue
                # (the survey deck's corners over the road from INVENT_REACH before where it comes on to INVENT_REACH
                # after it leaves, within SURFACE_TOL of the profile: this deck, not one over or under it; the profile
                # past where it leaves at its offset. Moved within the run alone, the ramp's deck kept 0.5 m over the
                # surface on its abutment and fell 0.15 m in 4 m to the run's 0.35 m)
                se, ze = s[e0:e1 + 1], sm[e0:e1 + 1]
                ze = ze + np.interp(se, knots, ends)
                fin = np.isfinite(ze)
                line_e = shapely.LineString(np.column_stack([x[e0:e1 + 1], y[e0:e1 + 1]]))
                reach = line_e.buffer(r["w"] / 2, cap_style="flat")
                for d in tree.query(reach):
                    for ring in [deck_src[d]["r"]] + list(deck_src[d].get("h") or []):
                        for q in ring:
                            if q[2] is None or not reach.covers(shapely.Point(q[0], q[1])):
                                continue
                            zz = float(np.interp(line_e.project(shapely.Point(q[0], q[1])) + se[0], se[fin], ze[fin]))
                            if abs(q[2] - zz) <= SURFACE_TOL and round(zz, 2) != q[2]:
                                q[2] = round(zz, 2)
                                out["moved"] += 1
                # (a survey road deck on the profile gives up the road's band to the deck along it, its outline cut
                # along the band's edges at the profile's heights: the page reads a deck inside from its outline, and
                # the ramp's survey deck reaches 6 m past the road to the connector under the Magistrála, which held
                # the lane 0.15-0.2 m off the profile between its corners, 12-13 % on the surface's 8 %)
                keep = []
                for d in tree.query(band):
                    src, part = deck_src[d], decks[d].intersection(band)
                    if src["c"] != "road" or d in cut or part.area < 1:
                        keep.append(d)
                        continue
                    c = part.representative_point()
                    zz = float(np.interp(line_e.project(c) + se[0], se[fin], ze[fin]))
                    if abs(_deck_z(np.asarray(src["r"], float), c.x, c.y) - zz) > SURFACE_TOL:
                        keep.append(d)
                        continue
                    rest = decks[d].difference(band)
                    pieces = sorted((p for p in getattr(rest, "geoms", [rest]) if p.geom_type == "Polygon" and p.area >= 1),
                                    key=lambda p: -p.area)
                    if not pieces:
                        keep.append(d)
                        continue
                    was = {(round(q[0], 2), round(q[1], 2)): q[2] for ring in [src["r"]] + list(src.get("h") or []) for q in ring}
                    for pi, p in enumerate(pieces):
                        tgt = src if pi == 0 else {k: v for k, v in src.items() if k not in ("r", "h")}
                        tgt["r"] = _cut_outline(p.exterior.coords, was, line_e, se[fin], ze[fin])
                        tgt.pop("h", None)
                        if p.interiors:
                            tgt["h"] = [_cut_outline(h.coords, was, line_e, se[fin], ze[fin]) for h in p.interiors]
                        if pi:
                            new.append(tgt)
                    cut.add(d)
                    out["cut"] += 1
                if keep:
                    band = band.difference(shapely.union_all([decks[k] for k in keep]))
            for g in getattr(band, "geoms", [band]):
                if g.geom_type != "Polygon" or g.area < 4:
                    continue
                g = g.simplify(0.05)
                ring = np.asarray(g.exterior.coords)[:-1]
                # (every 3 m along the outline, each corner at the surface's profile where it lies across the road)
                pts = []
                for p0, p1 in zip(ring, np.roll(ring, -1, axis=0)):
                    n = max(1, int(np.ceil(ties.hypot(*(p1 - p0)) / 3.0)))
                    pts.extend(p0 + (p1 - p0) * t for t in np.arange(n) / n)
                pts = np.asarray(pts)
                at = np.asarray([line.project(shapely.Point(q)) for q in pts]) + ss[0]
                z = np.interp(at, ss, zs + off)
                new.append({"c": "road", "l": 1, "inv": 1,
                            "r": [[round(float(q[0]), 2), round(float(q[1]), 2), round(float(zz), 2)] for q, zz in zip(pts, z)]})
                out["areas"] += 1
                out["m2"] += float(g.area)
                made = True
        out["roads"] += made
    areas.extend(new)
    out["m2"] = round(out["m2"], 1)
    return out


def deck_tris(area, axes=None):
    """The constrained Delaunay triangles of a deck's outline: (points inside it, corner numbers three by three), the
    numbers into its ring's corners, then its holes', in the file's order, then the points (the page's `all`,
    src/terrain.js); or None where the outline has none (a ring that touches itself, a corner twice). The page cannot
    make them: its own triangulation drops a corner that lies on a line between its neighbours, and a strip's corners
    every ALIGN_DENSE m along a straight track are those.
    axes ([(line, prof)]: the tracks that drive the deck, each with its rails' profile): the deck is parted along each
    track's axis and gets a point on the rails every ALIGN_DENSE m of it, so its surface holds the rails at the axis
    whatever its corners say (two tracks of one strip 8 cm apart in height: the plane between the strip's two edges
    stood 3 cm over the lower track's rails; a track's own body deck of the survey has no corner at its axis at all).
    A point where an axis crosses the outline takes the outline's height there (no crack to the deck beside it)."""
    rings = [area["r"]] + list(area.get("h") or ())
    at, flat = {}, [q for r in rings for q in r]
    for i, q in enumerate(flat):
        if q[2] is None or at.setdefault((round(q[0], 2), round(q[1], 2)), i) != i:
            return None
    try:
        poly = shapely.Polygon([q[:2] for q in rings[0]], [[q[:2] for q in h] for h in rings[1:] if len(h) >= 3])
        if not poly.is_valid or poly.area <= 0:
            return None
    except (shapely.errors.GEOSException, ValueError):
        return None

    def cut(pieces):
        from shapely.ops import split
        for line, _ in axes:
            c = np.asarray(line.coords, float)[:, :2]
            # (a metre past both ends: a track that ends at the deck's end still parts it)
            e0, e1 = c[0] - c[1], c[-1] - c[-2]
            c = np.vstack([c[0] + e0 / (ties.hypot(*e0) or 1), c, c[-1] + e1 / (ties.hypot(*e1) or 1)])
            ln = shapely.set_precision(shapely.LineString(c).segmentize(ALIGN_DENSE), 0.01)
            pieces = [g for p in pieces for g in split(p, ln).geoms if g.geom_type == "Polygon" and g.area > 0]
        return pieces

    def tris(pieces):
        pts, out, m2 = [], [], 0.0
        edge = poly.boundary
        for g in pieces:
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                k = []
                for q in np.asarray(t.exterior.coords)[:3]:
                    key = (round(float(q[0]), 2), round(float(q[1]), 2))
                    if key not in at:
                        if not axes:
                            return None
                        pt = shapely.Point(key)
                        if edge.distance(pt) <= 0.02:
                            # (on the outline: between the two corners of its edge there)
                            best = None
                            for r in rings:
                                for p0, p1 in zip(r, r[1:] + r[:1]):
                                    e = np.subtract(p1[:2], p0[:2])
                                    u = min(1.0, max(0.0, float(np.dot(np.subtract(key, p0[:2]), e) / (e @ e or 1e-9))))
                                    d = float(ties.hypot(*(np.add(p0[:2], e * u) - key)))
                                    if best is None or d < best[0]:
                                        best = (d, p0[2] + (p1[2] - p0[2]) * u)
                            z = best[1]
                        else:
                            z = min(axes, key=lambda a: a[0].distance(pt))[1](*key)
                        at[key] = len(flat) + len(pts)
                        pts.append([key[0], key[1], round(float(z), 2)])
                    k.append(at[key])
                m2 += t.area
                if len(set(k)) == 3:
                    out.extend(k)
        return (pts, out) if out and abs(m2 - poly.area) <= 1e-3 * max(poly.area, 1.0) else None
    try:
        if axes:
            got = tris(cut([poly]))
            if got is not None:
                return got
            at = {k: i for k, i in at.items() if i < len(flat)}
            axes = None
        return tris([poly])
    except (shapely.errors.GEOSException, ValueError):
        return None


class PageDecks:
    """The level-1+ deck areas as the page reads them (src/terrain.js DtmSurface): a deck class (DECK_CLASSES), every
    corner with a height; inside it the height of its outline's points every RING_STEP m, linear along each edge, by
    inverse distance to the fourth power (ringZ). The page splits its triangles to 5 m and interpolates between those
    points, so this reads it within a few cm where the outline is regular. A deck a track drives (`trk`, _strips) is
    read linear in the triangles of its outline's corners and the points on its tracks' axes (`tri`, `p`, deck_tris:
    the file's, else made here of its corners alone), as the page draws it. `ids`: each deck's index in the areas."""

    def __init__(self, areas):
        self.polys, self.dense, self.level, self.cls, self.ids, self.tin = [], [], [], [], [], []
        for k, a in enumerate(areas):
            if a["l"] < 1 or a["c"] not in DECK_CLASSES or len(a.get("r") or ()) < 3:
                continue
            rings = [a["r"]] + [h for h in a.get("h") or () if len(h) >= 3]
            if any(q[2] is None for r in rings for q in r):
                continue
            poly = shapely.Polygon([q[:2] for q in a["r"]], [[q[:2] for q in h] for h in rings[1:]]).buffer(0)
            if poly.is_empty:
                continue
            self.polys.append(poly)
            self.dense.append(self._dense(rings))
            self.level.append(a["l"])
            self.cls.append(a["c"])
            self.ids.append(k)
            self.tin.append(self._tin(a))
        self.tree = shapely.STRtree(self.polys)  # (empty with no decks: every query finds none)

    @staticmethod
    def _tin(a):
        """A track's deck's triangles: its corners (x, y, z) and their numbers three by three; None for another deck."""
        if not a.get("trk"):
            return None
        pts, tri = (a.get("p") or [], a["tri"]) if a.get("tri") else (deck_tris(a) or (None, None))
        if not tri:
            return None
        return {"v": np.asarray([q for r in [a["r"]] + list(a.get("h") or ()) for q in r] + list(pts), float),
                "i": np.asarray(tri, int).reshape(-1, 3), "tree": None}

    def _lin(self, j, x, y):
        """Deck j's height at (x, y), linear in the triangle of its outline that holds the point (the nearest one a
        hair off its edge)."""
        T = self.tin[j]
        if T["tree"] is None:
            T["tree"] = shapely.STRtree([shapely.Polygon(T["v"][t, :2]) for t in T["i"]])
        p = shapely.Point(x, y)
        k = T["tree"].query(p, predicate="intersects")
        t = T["v"][T["i"][int(k[0]) if len(k) else int(T["tree"].nearest(p))]]
        d = (t[1, 1] - t[2, 1]) * (t[0, 0] - t[2, 0]) + (t[2, 0] - t[1, 0]) * (t[0, 1] - t[2, 1])
        if abs(d) < 1e-12:
            return float(t[:, 2].mean())
        a = ((t[1, 1] - t[2, 1]) * (x - t[2, 0]) + (t[2, 0] - t[1, 0]) * (y - t[2, 1])) / d
        b = ((t[2, 1] - t[0, 1]) * (x - t[2, 0]) + (t[0, 0] - t[2, 0]) * (y - t[2, 1])) / d
        a, b = min(max(a, -0.2), 1.2), min(max(b, -0.2), 1.2)
        return float(a * t[0, 2] + b * t[1, 2] + (1 - a - b) * t[2, 2])

    @staticmethod
    def _dense(rings):
        dense = []
        for r in rings:
            r = np.asarray(r, float)
            for p, q in zip(r, np.roll(r, -1, axis=0)):
                n = max(1, int(np.ceil(ties.hypot(q[0] - p[0], q[1] - p[1]) / RING_STEP)))
                dense.append(p + (q - p) * (np.arange(n)[:, None] / n))
        return np.concatenate(dense)

    def refresh(self, j, area):
        """Deck j's outline points again, its area's corners moved in place (its outline the same)."""
        self.dense[j] = self._dense([area["r"]] + [h for h in area.get("h") or () if len(h) >= 3])
        if self.tin[j] is not None:
            self.tin[j] = self._tin(area)

    def candidates(self, x, y):
        """Per point the decks holding it: [(deck, height)] for each point."""
        out = [[] for _ in range(len(x))]
        if self.tree is None or not len(x):
            return out
        pi, di = self.tree.query(shapely.points(x, y), predicate="within")
        for i, j in zip(pi.tolist(), di.tolist()):
            if self.tin[j] is not None:
                out[i].append((j, self._lin(j, float(x[i]), float(y[i]))))
                continue
            d = self.dense[j]
            d2 = (d[:, 0] - x[i]) ** 2 + (d[:, 1] - y[i]) ** 2
            w = 1 / (d2 * d2 + 1e-3)
            out[i].append((j, float((w * d[:, 2]).sum() / w.sum())))
        return out

    def z_at(self, j, x, y):
        """Deck j's height at (x, y) as the page reads it."""
        if self.tin[j] is not None:
            return self._lin(j, x, y)
        d = self.dense[j]
        d2 = (d[:, 0] - x) ** 2 + (d[:, 1] - y) ** 2
        w = 1 / (d2 * d2 + 1e-3)
        return float((w * d[:, 2]).sum() / w.sum())

    def pick(self, cands, ref, stay=None):
        """The deck a way reads: the one it is on (stay) while within STICK of ref, else the nearest ref within
        ALIGN_JOIN; with no ref, the highest level-1 (then any) deck."""
        if not cands:
            return None, None
        if ref is None:
            return max(cands, key=lambda c: (self.level[c[0]] == 1, c[1]))
        if stay is not None:
            for j, z in cands:
                if j == stay and abs(z - ref) <= STICK:
                    return j, z
        j, z = min(cands, key=lambda c: abs(c[1] - ref))
        return (j, z) if abs(z - ref) <= ALIGN_JOIN else (None, None)

    def follow(self, x, y, ground, raised, surf=None):
        """A way's samples over the decks: the height it drives each at (NaN off a deck) and the deck (-1). Where the
        way is raised (OSM's bridge) it comes onto the deck nearest the surface model there (surf, NaN under a cover),
        else the highest level-1 deck (a link under the Magistrála's outline by Hlavní nádraží, 2 m over it in plan,
        came onto it); elsewhere at the ground's height (a street under a bridge stays under it). ground: heights at the
        samples (NaN unknown)."""
        mid = self.candidates(x, y)
        z, dk, last = np.full(len(x), np.nan), np.full(len(x), -1), None
        for i in range(len(x)):
            if not mid[i]:
                if not (i and np.isfinite(z[i - 1])):
                    last = None  # (a hole's far side reads from the deck before it; off the decks it starts again)
                continue
            # (the level the way comes at: the deck it drove last, else the ground, or where raised the surface model
            # and the highest deck under a cover; a level from the ground that meets no deck is not kept: a ramp's
            # foot on the street under a bridge's outline would hold the way under the deck it comes onto)
            if last is not None:
                ref = last
            elif not raised[i]:
                if not np.isfinite(ground[i]):
                    continue
                ref = ground[i]
            else:
                ref = surf[i] if surf is not None and np.isfinite(surf[i]) else None
            j, zz = self.pick(mid[i], ref, dk[i - 1] if i and last is not None and dk[i - 1] >= 0 else None)
            if j is not None:
                z[i], dk[i], last = zz, j, zz
        return z, dk, mid

    def at_level(self, x, y, level, join=TRAM_JOIN):
        """A way whose height is known at every sample (a track's rails): the deck within `join` of it, NaN where none."""
        mid = self.candidates(x, y)
        z, dk = np.full(len(x), np.nan), np.full(len(x), -1)
        for i in range(len(x)):
            if np.isfinite(level[i]):
                j, zz = self.pick(mid[i], level[i])
                if j is not None and abs(zz - level[i]) <= join:
                    z[i], dk[i] = zz, j
        return z, dk, mid


def _rolling(v, k, f):
    """f over each sample's window of k either side (NaN left out; NaN where the window has none)."""
    out = np.full(len(v), np.nan)
    for i in range(len(v)):
        w = v[max(0, i - k):i + k + 1]
        w = w[np.isfinite(w)]
        if len(w):
            out[i] = f(w)
    return out


def _trend(s, d):
    """A straight line through d along s, fitted again without the points more than 0.3 m off the first fit: what a
    way's decks keep from the surface (the survey's level, steady or blending from one end to the other)."""
    k = np.isfinite(d)
    if k.sum() < 2:
        return np.full(len(s), float(np.nanmedian(d)) if k.any() else 0.0)
    c = np.polyfit(s[k], d[k], 1)
    keep = k & (np.abs(d - np.polyval(c, s)) <= 0.3)
    if keep.sum() >= 2:
        c = np.polyfit(s[keep], d[keep], 1)
    return np.polyval(c, s)


def _car_chains(cars):
    """The car roads (a line's `roads` records: cars, no tunnel) joined end to end where they continue: at an end two
    of one name share (a link leaving the Magistrála by Hlavní nádraží straight on is not the Magistrála), the
    straightest pair turning less than CHAIN_TURN (OSM splits a road at every change of tag: the
    Magistrála at Těšnov in ways of 40-120 m, each fitted apart, met 0.63 m apart). Returns [(points, half width,
    bridge per point)]."""
    roads = [(np.asarray(r["p"], float)[:, :2], max(float(r.get("w") or 6.0), 3.0) / 2, bool(r.get("b")))
             for r in cars if r.get("c") and not r.get("t") and len(r["p"]) > 1]
    names = [r.get("n") for r in cars if r.get("c") and not r.get("t") and len(r["p"]) > 1]
    key = lambda q: (round(float(q[0]), 1), round(float(q[1]), 1))  # noqa: E731
    at = {}
    for k, (P, _, _) in enumerate(roads):
        at.setdefault(key(P[0]), []).append((k, 0))
        at.setdefault(key(P[-1]), []).append((k, 1))

    def heading(k, end):
        P = roads[k][0]
        v = P[1] - P[0] if end == 0 else P[-2] - P[-1]  # (away from the shared end)
        n = ties.hypot(*v)
        return v / n if n > 1e-9 else v
    link = {}
    for ends in at.values():
        pairs = sorted(((float(heading(a, ea) @ heading(b, eb)), (a, ea), (b, eb))
                        for i, (a, ea) in enumerate(ends) for b, eb in ends[i + 1:] if a != b and names[a] == names[b]))
        used = set()
        for c, u, v in pairs:  # (straight on: the two headings away from the end opposite, cos near -1)
            if c > -CHAIN_TURN or u in used or v in used:
                continue
            link[u], link[v] = v, u
            used |= {u, v}
    out, seen = [], set()
    for k0 in range(len(roads)):
        if k0 in seen:
            continue
        # (back to the chain's first way: from k0's start, through the links)
        k, e = k0, 0
        guard = 0
        while (k, e) in link and guard < len(roads):
            k, e = link[(k, e)]
            e = 1 - e
            guard += 1
            if k == k0:
                break
        start = (k, e)  # (the chain starts at road k's end e)
        pts, hws, fl = [], [], []
        k, e = start
        while k not in seen:
            seen.add(k)
            P, hw, b = roads[k]
            P = P if e == 0 else P[::-1]
            pts.append(P if not pts else P[1:])
            fl.append(np.full(len(pts[-1]), b))
            hws.append(hw)
            nxt = link.get((k, 1 - e))
            if nxt is None:
                break
            k, e = nxt
        out.append((np.vstack(pts), float(np.median(hws)), np.concatenate(fl)))
    return out


def _extrude(s, sd, g, z, a, b):
    """A car run's profile over its structure, samples a..b of its way, extruded from its known ends (the maintainer,
    2026-12-07; as tools/line_heights.py bridges a track's hold on a structure): the surface model's deck there (sd:
    its lower quarter over LOW_WIN samples either side, the deck under its traffic, where it lies within SURFACE_TOL of
    the deck the way reads, z: further off it sees another storey over the deck, or a cover), straight across where it
    does not see the deck, averaged over INVENT_SMOOTH m; shifted by what the street keeps from the surface beside
    each end (the ground g against the surface over the END_BESIDE samples before the run and after it, where they
    lie within INVENT_JOIN of each other: the open street), blended straight from end to end; an end with no street
    beside it (the way's own end, a cover) takes the other end's, none where neither has one. Where the surface sees the
    deck nowhere, the straight line through the deck the way reads (_trend). With the survey's own level all along
    (a straight line through what its decks keep from the surface), Palackého most's west half lay 0.5 m under its rails
    and the surface model, which agree within 8 cm: the survey's three corners at that end lie flat at 197.5 m."""
    lo_all = _rolling(sd, LOW_WIN, lambda w: np.percentile(w, 25))
    ss, lo, zz = s[a:b + 1], lo_all[a:b + 1].copy(), z[a:b + 1]
    with np.errstate(invalid="ignore"):
        sees = np.isfinite(lo) & (np.isnan(zz) | (np.abs(zz - lo) <= SURFACE_TOL))
    if sees.sum() < 2:
        k = np.isfinite(zz)
        if k.sum() < 2:
            return np.full(len(ss), np.nan)
        line = _trend(ss, zz)
        # (no straight ramp, as a road at a track's rails over a crest: the deck it reads, averaged)
        if np.nanmax(np.abs(zz - line)) > RAIL_FLUSH:
            return _rolling(np.interp(ss, ss[k], zz[k]), 2 * int(INVENT_SMOOTH / ALIGN_STEP), np.mean)
        return line
    lo = _rolling(np.interp(ss, ss[sees], lo[sees]), int(INVENT_SMOOTH / ALIGN_STEP), np.mean)
    ends = []
    for i0, i1 in ((max(0, a - END_BESIDE), a), (b + 1, min(len(s), b + 1 + END_BESIDE))):
        with np.errstate(invalid="ignore"):
            d = (g - lo_all)[i0:i1]
            d = d[np.isfinite(d) & (np.abs(d) <= INVENT_JOIN)]
        ends.append(float(np.median(d)) if len(d) else None)
    d0, d1 = (ends[0] if ends[0] is not None else ends[1]), (ends[1] if ends[1] is not None else ends[0])
    if d0 is None:
        d0 = d1 = 0.0
    return lo + np.interp(ss, ss[[0, -1]], [d0, d1])


def _sample(P, step):
    P = np.asarray(P, float)[:, :2]
    cum = np.r_[0, np.cumsum(ties.hypot(*np.diff(P, axis=0).T))]
    s = np.r_[np.arange(0, cum[-1], step), cum[-1]]
    return s, np.interp(s, cum, P[:, 0]), np.interp(s, cum, P[:, 1])


def unfit(areas):
    """The areas as the survey build left them (in place, and returned): the decks the fit made dropped (`inv` 2),
    each area the fit changed back on the survey's rings (`r0`, `h0`; tools/deck_fit.py), a track's deck without its
    mark, its triangles and their points (`trk`, `tri`, `p`)."""
    areas[:] = [a for a in areas if a.get("inv") != 2]
    for a in areas:
        for k in ("trk", "tri", "p"):
            a.pop(k, None)
        if "r0" in a:
            a["r"] = a.pop("r0")
            if "h0" in a:
                a["h"] = a.pop("h0")
            else:
                a.pop("h", None)  # (a hole the cut along a track left in it: _strips)
    return areas


def _cutter(lines, kinds):
    """The archive's street lines of these kinds as a function: (c, n, reach) -> [(offset along n, height, kind)] of
    the lines a section through c, reach m either side, crosses; None with no such line."""
    keep = [ln for ln in lines if ln["kind"] in kinds and len(ln["coords"]) > 1]
    if not keep:
        return None
    lxyz = [np.asarray(ln["coords"], float) for ln in keep]
    lgeom = [shapely.LineString(c[:, :2]) for c in lxyz]
    lcum = [np.r_[0, np.cumsum(ties.hypot(*np.diff(c[:, :2], axis=0).T))] for c in lxyz]
    ltree = shapely.STRtree(lgeom)

    def cut(c, n, reach):
        ray = shapely.LineString([c - reach * n, c + reach * n])
        got = []
        for j in ltree.query(ray, predicate="intersects"):
            g = ray.intersection(lgeom[j])
            for q in [g] if g.geom_type == "Point" else [v for v in getattr(g, "geoms", []) if v.geom_type == "Point"]:
                got.append((float(np.dot([q.x - c[0], q.y - c[1]], n)),
                            float(np.interp(lgeom[j].project(q), lcum[j], lxyz[j][:, 2])), keep[j]["kind"]))
        return got
    return cut


def _lined(runs_all, pd, lines, out, trace=None):
    """A car road with no deck of its own takes the archive's kerbs' height (#1018): where a run's sample reads no
    deck of its storey, the first road line from the axis either side, LINE_KERB m or more from it, within LINE_SIDE m
    past the band's edge and LINE_ROAD m of the profile, give the carriageway's height (their mean); the profile takes
    it, smoothed over 5 m and eased over RAIL_EASE m past the stretch. Such a sample is not laid to a track's rails
    after (align): the lines are the survey's word on whether the carriageway is flush with them. By Nový Hloubětín
    one carriageway's own profile lay within 7 cm of its kerb lines, 0.2-0.33 m under the rails (a raised bed), and
    stood 0.26-0.38 m over them laid to the rails as flush; the other's lay 0.53 m under its lines; the seam of road
    and track read 0.75 m. trace: each laid run's samples, its profile before and what the lines said (`lined`)."""
    cut = _cutter(lines, {"road"})
    if cut is None:
        return
    for r in runs_all:
        if r["kind"] != "car":
            continue
        ss, zp, line, hw = r["ss"], r["zp"], r["line"], r["hw"]
        d = np.full(len(ss), np.nan)
        for i, v in enumerate(ss):
            # (not past the run's ends, where the profile only goes on: the lines there are the street's, and laid to
            # them 60 runs' ends moved by up to 1 m, 21 events more in the city's drive)
            if not r["core"][0] <= v <= r["core"][1]:
                continue
            u = v - ss[0]
            p0 = line.interpolate(u)
            if any(abs(zz - zp[i]) <= ALIGN_STOREY for _, zz in pd.candidates(np.array([p0.x]), np.array([p0.y]))[0]):
                continue
            a, b = line.interpolate(max(0.0, u - 0.5)), line.interpolate(min(line.length, u + 0.5))
            w = math.hypot(b.x - a.x, b.y - a.y)
            if w <= 0:
                continue
            n, c = np.array([-(b.y - a.y) / w, (b.x - a.x) / w]), np.array([p0.x, p0.y])
            near = {}
            for o, z, _ in cut(c, n, hw + LINE_SIDE):
                if abs(o) < LINE_KERB or abs(z - zp[i]) > LINE_ROAD:
                    continue
                # (each side's first line from the axis: the kerb. The band's edge is OSM's guess of the width: by Nový
                # Hloubětín 10 m for a carriageway of 6.1 m, and the line nearest it the sidewalk's far edge, 1.1 m down)
                if (o > 0) not in near or abs(o) < abs(near[o > 0][0]):
                    near[o > 0] = (o, z)
            if near:
                d[i] = float(np.mean([z for _, z in near.values()])) - zp[i]
        k = np.isfinite(d)
        if k.sum() < LINE_MIN:
            continue
        far = np.abs(ss[:, None] - ss[k][None, :]).min(axis=1)
        dd = _rolling(np.interp(ss, ss[k], d[k]), int(INVENT_SMOOTH / ALIGN_STEP), np.mean)
        if trace is not None:
            trace.setdefault("lined", []).append({"from": [round(v, 1) for v in line.coords[0]], "to": [round(v, 1) for v in line.coords[-1]],
                                                  "s": ss.round(1).tolist(), "was": zp.round(2).tolist(),
                                                  "d": [None if not np.isfinite(v) else round(float(v), 2) for v in d]})
        zp += dd * np.clip(1 - far / RAIL_EASE, 0, 1)
        # (past an end the profile goes on as its last sample's: lined where that one is)
        core = np.flatnonzero((ss >= r["core"][0]) & (ss <= r["core"][1]))
        k[:core[0]], k[core[-1] + 1:] = k[core[0]], k[core[-1]]
        r["lined"] = k
        out["lined"] = out.get("lined", 0) + 1


def _across(runs_all, filled, pd, lines, ground, out):
    """A made deck's structure across, from the archive's street lines (tools/dtmp_lines.py; #1018). Where a run's own
    band was made (the survey has no deck under the way), every ALIGN_DENSE m along it a section is cut LINE_REACH m
    either side: the archive's seen lines within LINE_ON of the run's profile, and the bands of the runs beside it at
    that level. Outward on each side the carriageway goes on over the bands beside (LINE_GAP between two at most) to
    the first line LINE_KERB past the last way's axis, the kerb; the sidewalk from there over the lines that follow to
    the last, or to the first edge line (EDGE_KINDS) and its other face. The carriageway's part and the sidewalk's,
    less every deck of the storey and what is made already, become decks (`inv` 2; class road, or tram for a strip
    under LINE_LANE wide beside a track with no car road, and sidewalk), their corners at the section's heights: the bands' profiles at
    their edges, each line's own height, straight between. A piece under LINE_THIN wide (two sources' edges of one
    kerb) or less than INVENT_CLEAR over the ground is not made."""
    cut_at = _cutter(lines, LINE_KINDS)
    if cut_at is None or not filled:
        return
    rtree = shapely.STRtree([r["line"] for r in runs_all])

    def points(g):
        return [g] if g.geom_type == "Point" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Point"]

    def polygons(g):
        return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]

    covers = {}
    for f in filled:
        covers.setdefault(f.get("run"), []).append(f["poly"])
    covers = {ri: shapely.union_all(v) for ri, v in covers.items()}
    for ri, r in enumerate(runs_all):
        if ri not in covers:
            continue
        cover = covers[ri]
        line, hw, prof = r["line"], r["hw"], r["prof"]
        secs = []
        for t in np.arange(0.0, line.length + 1e-6, ALIGN_DENSE):
            p0 = line.interpolate(t)
            a, b = line.interpolate(max(0.0, t - 0.5)), line.interpolate(min(line.length, t + 0.5))
            d = math.hypot(b.x - a.x, b.y - a.y)
            if d <= 0 or cover.distance(p0) > 0.05:
                secs.append(None)
                continue
            n, c = np.array([-(b.y - a.y) / d, (b.x - a.x) / d]), np.array([p0.x, p0.y])
            zc = prof(*c)
            ray = shapely.LineString([c - LINE_REACH * n, c + LINE_REACH * n])
            cut, bands = [v for v in cut_at(c, n, LINE_REACH) if abs(v[1] - zc) <= LINE_ON], []
            for k in rtree.query(ray, predicate="intersects"):
                if k != ri:
                    for p in points(ray.intersection(runs_all[k]["line"])):
                        z = runs_all[k]["prof"](p.x, p.y)
                        if abs(z - zc) <= LINE_ON:
                            bands.append((float(np.dot([p.x - c[0], p.y - c[1]], n)), runs_all[k]["hw"], z,
                                          runs_all[k]["kind"] == "car", k in covers and covers[k].distance(p) <= 0.05))
            side = {}
            for sg in (1, -1):
                e, pts, last, car, theirs = hw, [(hw, zc)], 0.0, r["kind"] == "car", None
                for o, h, z, kc, made in sorted(((sg * o, h, z, kc, made) for o, h, z, kc, made in bands if sg * o > 0),
                                                key=lambda v: v[0] - v[1]):
                    if o - h - e > LINE_GAP:
                        break
                    if o + h > e + 0.02:
                        pts += [(max(o - h, e + 0.01), z), (o + h, z)]
                        e, car = o + h, kc
                    last = max(last, o)
                    if made:
                        theirs = o
                # (a side with another run whose own band is made there is that run's from its axis on: one section's
                # heights a side. Each track of Libeňský most made the sidewalk as far as it reached, and the two
                # stood 0.1-0.4 m apart along 22 m of seam at the stairs' heads)
                if theirs is not None:
                    side[sg] = (theirs, theirs, pts)
                    continue
                ls = sorted((sg * o, z, kd) for o, z, kd in cut if sg * o >= last + LINE_KERB)
                # (a kerb line inside the last band, a road's: OSM's width is a guess, and the carriageway ends at the
                # band's edge. Inside a track's band a line is its slab's edge, 1.1 m from the axis on Libeňský most)
                carr = e if car and any(o <= e + 0.05 for o, _, _ in ls) else None
                zk = pts[-1][1]  # (the kerb's height: the band's edge, then the kerb line's own)
                cur, edge = e, False
                for o, z, kd in ls:
                    # (past the kerb a line off its height is no sidewalk's: the treads of the stairs down from
                    # Libeňský most's sidewalk, 0.16 m each, took its edge 0.5 m down and 1 m up where it was carried on)
                    if o <= e + 0.05 or (carr is not None and abs(z - zk) > LINE_RISE):
                        continue
                    if o - cur > (LINE_PAIR if edge else LINE_GAP):
                        break
                    pts.append((o, z))
                    cur = o
                    if carr is None:
                        carr, zk = o, z
                    if edge:
                        break
                    edge = kd in EDGE_KINDS
                side[sg] = (e if carr is None else carr, cur, pts)
            secs.append({"c": c, "n": n, "carr": [side[1][0], side[-1][0]], "out": [side[1][1], side[-1][1]],
                         "o": np.array([-o for o, _ in reversed(side[-1][2])] + [o for o, _ in side[1][2]]),
                         "z": np.array([z for _, z in reversed(side[-1][2])] + [z for _, z in side[1][2]])})
        # (a section alone with its kerb or edge further out than both beside it is a line crossing the structure, not
        # along it: the middle of the three. By Nový Hloubětín one section reached a line 10 m out, a spike of 40 m²)
        for key in ("carr", "out"):
            for sd in (0, 1):
                was = [None if s is None else s[key][sd] for s in secs]
                for i, s in enumerate(secs):
                    if s is not None:
                        nb = [was[k] for k in (i - 1, i + 1) if 0 <= k < len(secs) and was[k] is not None]
                        if nb:
                            s[key][sd] = min(was[i], max(nb)) if len(nb) == 1 else sorted(nb + [was[i]])[1]
        for s in secs:
            if s is not None:
                s["out"] = [max(o, c) for o, c in zip(s["out"], s["carr"])]
        # (a sidewalk with a gap along the way, the archive's edge line off the deck's level there (Libeňský most's east
        # part: its edge drawn 5-7 m down for 10-15 m at a time), goes on at the width and rise of the sections either
        # side, LINE_BRIDGE m at most; at a run's end with one side known, half that)
        for sd in (0, 1):
            walk = [s is not None and s["out"][sd] > s["carr"][sd] + 2 * LINE_THIN for s in secs]
            i = 0
            while i < len(secs):
                if secs[i] is None or walk[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < len(secs) and secs[j + 1] is not None and not walk[j + 1]:
                    j += 1
                ends = [k for k in (i - 1, j + 1) if 0 <= k < len(secs) and secs[k] is not None and walk[k]]
                if ends and (j - i + 1) * ALIGN_DENSE <= LINE_BRIDGE / (3 - len(ends)):
                    sg = 1 if sd == 0 else -1
                    wr = [(secs[k]["out"][sd] - secs[k]["carr"][sd],
                           float(np.interp(sg * secs[k]["out"][sd], secs[k]["o"], secs[k]["z"])
                                 - np.interp(sg * secs[k]["carr"][sd], secs[k]["o"], secs[k]["z"]))) for k in ends]
                    for m in range(i, j + 1):
                        u = (m - i + 1) / (j - i + 2) if len(wr) == 2 else 0.0
                        w, rise = (wr[0][0] + (wr[-1][0] - wr[0][0]) * u, wr[0][1] + (wr[-1][1] - wr[0][1]) * u)
                        s = secs[m]
                        o1 = s["carr"][sd] + w
                        z1 = float(np.interp(sg * s["carr"][sd], s["o"], s["z"])) + rise
                        s["out"][sd] = o1
                        s["o"], s["z"] = (np.r_[s["o"], o1], np.r_[s["z"], z1]) if sd == 0 else (np.r_[-o1, s["o"]], np.r_[z1, s["z"]])
                i = j + 1
        quads = {"carr": [], "out": []}
        for s0, s1 in zip(secs, secs[1:]):
            if s0 is None or s1 is None:
                continue
            for key, acc in quads.items():
                q = shapely.Polygon([s0["c"] + s0["n"] * s0[key][0], s1["c"] + s1["n"] * s1[key][0],
                                     s1["c"] - s1["n"] * s1[key][1], s0["c"] - s0["n"] * s0[key][1]])
                acc.append(q if q.is_valid else q.buffer(0))
        if not quads["out"]:
            continue
        pc, pf = shapely.union_all(quads["carr"]), shapely.union_all(quads["out"])
        own = [pd.polys[j] for j in pd.tree.query(pf)
               if abs(pd.z_at(j, *pd.polys[j].representative_point().coords[0])
                      - prof(*pd.polys[j].representative_point().coords[0])) <= ALIGN_STOREY]
        own += [f["poly"] for f in filled if f["poly"].intersects(pf)]
        taken = shapely.union_all(own)
        have = [i for i, s in enumerate(secs) if s is not None]

        def height(x, y, line=line, secs=secs, have=have):
            t = line.project(shapely.Point(x, y)) / ALIGN_DENSE
            i0 = int(math.floor(t))
            at = [i for i in (i0, i0 + 1) if 0 <= i < len(secs) and secs[i] is not None] or [have[int(np.argmin(np.abs(np.asarray(have) - t)))]]
            zz = [float(np.interp(np.dot([x - secs[i]["c"][0], y - secs[i]["c"][1]], secs[i]["n"]), secs[i]["o"], secs[i]["z"]))
                  for i in at]
            return zz[0] if len(zz) == 1 else zz[0] * (i0 + 1 - t) + zz[1] * (t - i0)

        def ring_of(coords):
            ring, pts = np.asarray(coords)[:-1], []
            for p0, p1 in zip(ring, np.roll(ring, -1, axis=0)):
                m = max(1, int(np.ceil(ties.hypot(*(p1 - p0)) / ALIGN_DENSE)))
                pts.extend(p0 + (p1 - p0) * u for u in np.arange(m) / m)
            return [[round(float(q[0]), 2), round(float(q[1]), 2), round(height(q[0], q[1]), 2)] for q in pts]

        road = r["kind"] == "car" or r.get("roaded")
        for cls, part in (("road", pc), ("sidewalk", pf.difference(pc))):
            rest = part.difference(taken)
            # (opened: what is left of a kerb drawn by two sources, a sliver along the band, is no deck)
            rest = rest.buffer(-LINE_THIN, join_style="mitre").buffer(LINE_THIN, join_style="mitre")
            # (simplified, a piece may touch itself: made whole again, and no ring that crosses itself is written)
            for gp in [g for q in polygons(rest) for g in polygons(q.simplify(0.05).buffer(0))]:
                if gp.area < 2:
                    continue
                q = gp.representative_point()
                gz = float(np.asarray(ground(np.array([q.x]), np.array([q.y])), float)[0])
                if np.isfinite(gz) and prof(q.x, q.y) - gz < INVENT_CLEAR:
                    continue
                # (beside a track with no car road: a strip a lane wide is a carriageway, a narrower one the track's bed)
                c1 = "tram" if cls == "road" and not road and 2 * gp.area / gp.length < LINE_LANE else cls
                f = {"c": c1, "l": 1, "inv": 2, "poly": gp, "r": ring_of(gp.exterior.coords)}
                if not shapely.Polygon([v[:2] for v in f["r"]]).is_valid:
                    continue
                if len(gp.interiors):
                    f["h"] = [ring_of(i.coords) for i in gp.interiors]
                filled.append(f)
                out["across"] = out.get("across", 0) + 1
                out["m2"] += float(gp.area)
            taken = shapely.union_all([taken, part])


def _strips(areas, runs_all, pd, out, trace=None):
    """A track's strip is a deck of its own (in place): each deck a track drives flush with its rails (RAIL_FLUSH,
    after its corners are laid) is cut along the track, STRIP_HW m either side; the strip becomes a deck of the
    area's class and level (`inv` 2, `trk` 1) with a corner on the rails' profile every ALIGN_DENSE m, and what is
    left of the area keeps its corners and takes the same corners along the cut (its other pieces, where the track
    parts it, `inv` 2 too). Tracks whose strips meet share one, each edge on the track beside it. Not a deck the strip
    is 0.9 of: a track's own body; and of two decks one over the other in plan (a carriageway on its bridge's outline)
    the second is cut and gets no strip of its own. A deck's surface is read from its outline alone, so a slab's corners
    on the rails do not put its inside on them: on Svatovítská's slab over the railway every corner lay within 6 cm
    of the rails and the surface along the tracks 12-14 cm off them, the rails buried or standing out of it; over the
    city 290 m of track lay more than 2 cm under its deck and 474 m over it by as much, of 10.5 km on decks."""
    from shapely.ops import substring
    trams = [(ri, r) for ri, r in enumerate(runs_all) if r["kind"] == "tram"]
    by_deck = {}
    for ri, r in trams:
        for jj in r["drives"]:
            by_deck.setdefault(jj, []).append(ri)
    made, done = [], {}
    for jj, rs in sorted(by_deck.items(), key=lambda v: (areas[pd.ids[v[0]]]["c"] in LIFT_CLASSES, v[0])):
        area, poly = areas[pd.ids[jj]], pd.polys[jj]
        bufs = []
        for ri in rs:
            r = runs_all[ri]
            ds = np.asarray(r["drive_s"][jj], float)
            xy = [r["line"].interpolate(v - r["ss"][0]) for v in ds]
            off = [abs(pd.z_at(jj, q.x, q.y) - r["prof"](q.x, q.y)) for q in xy]
            if np.median(off) > RAIL_FLUSH:
                continue
            cut = np.flatnonzero(np.diff(ds) > 2 * ALIGN_STEP + 1e-6) + 1
            parts = []
            for seg in np.split(ds, cut):
                lo, hi = seg[0] - r["ss"][0] - ALIGN_STEP, seg[-1] - r["ss"][0] + ALIGN_STEP
                ln = substring(r["line"], max(lo, 0.0), min(hi, r["line"].length))
                if ln.geom_type == "LineString" and ln.length > 0:
                    parts.append(ln.buffer(STRIP_HW, cap_style="flat", join_style="mitre").simplify(0.02))
            if parts:
                bufs.append((ri, shapely.union_all(parts)))
        if not bufs:
            continue
        # (on a grid of a cm, as the corners are written: a ring rounded after the cut crossed itself, and the page lost it)
        poly = shapely.set_precision(poly, 0.01)
        strip = shapely.set_precision(shapely.union_all([b for _, b in bufs]).intersection(poly), 0.01)
        if strip.area < 2:
            continue
        if strip.area > 0.9 * poly.area:
            area["trk"] = 1  # (the track's own body: read as a strip is, uncut)
            continue
        left = shapely.set_precision(poly.difference(strip), 0.01)
        rest = [g for g in getattr(left, "geoms", [left]) if g.geom_type == "Polygon" and g.area > 0]
        # (a sliver between the strip and the deck's edge goes with the strip; the tracks of one stretch share a strip:
        # cut apart where they close on each other at a switch, a track ran along the seam of the other's)
        for g in [g for g in rest if g.buffer(-LINE_THIN).is_empty]:
            u = strip.union(g.buffer(0.01, join_style="mitre")).buffer(-0.005, join_style="mitre")
            if len(getattr(u, "geoms", [u])) <= len(getattr(strip, "geoms", [strip])):
                strip, rest = u, [q for q in rest if q is not g]
        if not rest:
            area["trk"] = 1
            continue
        # (the strip 2 cm over what is left, at the same heights: no crack along the cut for a way along it to meet)
        over = shapely.set_precision(strip.buffer(0.02, join_style="mitre").intersection(poly), 0.01)
        pieces = [g for g in getattr(over, "geoms", [over]) if g.geom_type == "Polygon" and g.area > 0]
        # (two decks one over the other in plan, a carriageway on its bridge's outline: one strip, the first's)
        before = shapely.union_all([done[ri] for ri, _ in bufs if ri in done])
        twice = strip.difference(before).area < 0.1 * strip.area
        for ri, _ in bufs:
            done[ri] = strip if ri not in done else done[ri].union(strip)
        lines_k = [(runs_all[ri]["line"], runs_all[ri]["prof"]) for ri, _ in bufs]

        def rail(px, py, lines_k=lines_k):
            pt = shapely.Point(px, py)
            d = [ln.distance(pt) for ln, _ in lines_k]
            near = [k for k, v in enumerate(d) if v <= STRIP_HW + 0.05] or [int(np.argmin(d))]
            return float(np.mean([lines_k[k][1](px, py) for k in near]))
        was = {(round(q[0], 2), round(q[1], 2)): q[2] for ring in [area["r"]] + list(area.get("h") or []) for q in ring}
        cut_edge, dense, own = strip.boundary, np.asarray(pd.dense[jj], float), np.asarray(list(was), float)

        def ring_of(coords, keep, cut_edge=cut_edge, dense=dense, own=own):
            c = np.round(np.asarray(coords, float)[:-1, :2], 2)
            c = c[np.r_[True, ties.hypot(*np.diff(c, axis=0).T) > 0.015]]  # (one corner where a cut leaves two a cm apart)
            if len(c) > 1 and ties.hypot(*(c[0] - c[-1])) <= 0.015:
                c = c[:-1]
            keys = [(round(float(q[0]), 2), round(float(q[1]), 2)) for q in c]
            # (a corner of what is left: the area's own where it is one, the rails' on the cut, else the outline's there)
            new = [keep is None or (k not in keep and cut_edge.distance(shapely.Point(k)) <= 0.03) for k in keys]
            ring = []
            for i, q in enumerate(c):
                key = keys[i]
                if new[i]:
                    z = round(rail(*q), 2)
                elif key in keep:
                    z = keep[key]
                else:
                    z = round(float(dense[np.argmin(ties.hypot(dense[:, 0] - q[0], dense[:, 1] - q[1])), 2]), 2)
                ring.append([key[0], key[1], z])
                q1 = c[(i + 1) % len(c)]
                if keep is not None and not (new[i] and new[(i + 1) % len(c)]):
                    # (the area's corners along its own edge, which the cut's geometry drops as lying on a line)
                    e, w = q1 - q, own - q
                    n2 = float(e @ e)
                    if n2 > 0:
                        u = (w @ e) / n2
                        k = (u > 1e-6) & (u < 1 - 1e-6) & (np.abs(w[:, 0] * e[1] - w[:, 1] * e[0]) / math.sqrt(n2) <= 0.006)
                        for m in np.flatnonzero(k)[np.argsort(u[k], kind="stable")]:
                            ring.append([float(own[m, 0]), float(own[m, 1]), keep[(float(own[m, 0]), float(own[m, 1]))]])
                if new[i] and new[(i + 1) % len(c)]:
                    n = int(ties.hypot(*(q1 - q)) // ALIGN_DENSE)
                    for u in np.arange(1, n + 1) / (n + 1):
                        m = q + (q1 - q) * u
                        ring.append([round(float(m[0]), 2), round(float(m[1]), 2), round(rail(*m), 2)])
            return ring

        def deck(g, keep, trk, area=area):
            d = {k: v for k, v in area.items() if k not in ("r", "h", "r0", "h0")}
            d["r"] = ring_of(g.exterior.coords, keep)
            holes = [ring_of(h.coords, keep) for h in g.interiors]
            if holes:
                d["h"] = holes
            if trk:
                d["inv"], d["trk"] = 2, 1
            return d
        rest.sort(key=lambda g: -g.area)
        first = deck(rest[0], was, False)
        area["r"] = first["r"]
        if "h" in first:
            area["h"] = first["h"]
        else:
            area.pop("h", None)
        ids = []
        for g in rest[1:]:
            d = deck(g, was, False)
            d["inv"] = 2
            made.append(d)
        for g in [] if twice else pieces:
            ids.append(len(areas) + len(made))
            made.append(deck(g, None, True))
            out["m2_strips"] = out.get("m2_strips", 0.0) + float(g.area)
        out["strips"] = out.get("strips", 0) + (0 if twice else len(pieces))
        if trace is not None:
            for ri, _ in bufs:
                trace["runs"][ri]["drives"] = sorted(set(trace["runs"][ri]["drives"]) | set(ids))
    areas.extend(made)
    if "m2_strips" in out:
        out["m2_strips"] = round(out["m2_strips"], 1)
    # (every deck a track drives carries its triangles: the page reads and draws it linear between its corners and
    # the points on the rails along each track that drives it, a track within RAIL_FLUSH of the deck's corner nearest)
    lines = [r["line"] for _, r in trams]
    tree = shapely.STRtree(lines) if lines else None
    for a in areas:
        if not a.get("trk"):
            continue
        c = np.asarray(a["r"], float)
        axes = []
        for k in (tree.query(shapely.Polygon(c[:, :2])) if tree is not None and len(c) >= 3 else ()):
            r = trams[int(k)][1]
            part = r["line"].intersection(shapely.Polygon(c[:, :2]).buffer(0))
            if part.is_empty or part.length < 1:
                continue
            m = part.interpolate(0.5, normalized=True) if part.geom_type == "LineString" else part.representative_point()
            n = int(np.argmin(ties.hypot(c[:, 0] - m.x, c[:, 1] - m.y)))
            if abs(c[n, 2] - r["prof"](c[n, 0], c[n, 1])) <= RAIL_FLUSH:
                axes.append((r["line"], r["prof"]))
        got = deck_tris(a, axes)
        if got:
            a["tri"] = got[1]
            if got[0]:
                a["p"] = got[0]
            else:
                a.pop("p", None)
            out["tris"] = out.get("tris", 0) + 1
            out["tri_points"] = out.get("tri_points", 0) + len(got[0])
        else:
            out["tris_none"] = out.get("tris_none", 0) + 1


def align(areas, cars, tracks, surface, rails, ground, trace=None, within=None, lines=None):
    """One structure, one surface (#1018; in place). Along each car road (a line's `roads` records, cars, no tunnel,
    joined end to end where one of a name goes on straight: _car_chains) and each tram track (points along the city
    graph's edge), every ALIGN_STEP m, the way drives its decks as the page reads them (PageDecks: a car road from the
    ground, onto its bridge where the surface model sees it, staying on its deck while it is within STICK; a track at
    its rails, within TRAM_JOIN); each run of ALIGN_MIN m or more on them, holes of up to ALIGN_GAP m over a drop of
    INVENT_CLEAR or more included, takes one profile:
    - a track its rails: its solved heights where the track comes with them ({"p", "z", "step"}: the top of rail the
      trams drive), else the surveyed track axis within RAIL_NEAR m (rails: zps_ground.rail_points), the median a
      sample, interpolated along the track where the survey has none, smoothed over INVENT_SMOOTH m;
    - a car road the surface model's deck shape at the level of the street at its two ends, straight across where the
      model does not see the deck (_extrude).
    A car run beside a track's run on one structure (RAIL_SIDE across, RAIL_FLUSH of its rails) takes the rails' height.
    The runs' profiles first, then every deck corner within a run's half width and ALIGN_SIDE m past it, within
    ALIGN_STOREY m of its profile, takes the profile of the nearest such run across: of the runs driving the corner's
    deck (DRIVE_SHARE as much as the one driving it most, within DRIVE_NEAR m along of where they drive it), of any run
    for a deck none drives (a sidewalk, an edge strip), a track 0.5 m nearer than it is; a sidewalk's, cycle path's or
    island's KERB m over it where the structure carries a carriageway (a car run's, or a track's with a car run flush
    beside it; a deck that carries only track is flat, as the page lays it). An outline's edge between two corners of one run gets a corner every
    ALIGN_DENSE m on its profile. Then each run's band where no deck of its storey is (a hole, a deck narrower than
    the way) becomes a deck at the profile (`inv` 2, class road or tram). trace (a dict): the runs and each corner's
    move. within (a polygon): where the survey file reaches; a track or road with no deck gets one only inside it (a
    line's file holds its corridor alone: given every track of the city, line 9's took 104 decks on other lines'
    bridges). lines (the archive's street lines, tools/dtmp_lines.py `lines`): a made deck's structure across comes
    from them (_across), counted as `across`, and a car road with no deck of its own lies at its kerb lines'
    height (_lined, `lined`). Returns counts."""
    out = {"ways": 0, "runs": 0, "railed": 0, "moved": 0, "added": 0, "filled": 0, "m2": 0.0}
    rx, ry, rz = (np.asarray(v, float) for v in rails) if rails is not None else (np.zeros(0),) * 3
    rtree = shapely.STRtree(shapely.points(rx, ry)) if len(rx) else None
    # (a track: its points, or {"p": points, "z": heights every "step" m along it}: the solved top of rail. The tracks
    # first: a road with no deck of its own beside a track on a structure takes the track's)
    ways = []
    for p in tracks:
        pts, sol = (p["p"], (np.asarray(p["z"], float), float(p["step"]))) if isinstance(p, dict) else (p, None)
        if len(pts) > 1:
            ways.append((pts, TRACK_HW, "tram", sol))
    ways += [(P, hw, "car", fl) for P, hw, fl in _car_chains(cars)]
    beside = None
    pd = PageDecks(areas)
    filled, runs_all = [], []
    for P, hw, kind, bridge in ways:
        s, x, y = _sample(P, ALIGN_STEP)
        if s[-1] < ALIGN_MIN:
            continue
        if kind == "car":
            if beside is None:
                beside = [r for r in runs_all if r["kind"] == "tram"]
                btree = shapely.STRtree([r["line"] for r in beside]) if beside else None
            wl = shapely.LineString(np.column_stack([x, y]))
            if not len(pd.tree.query(wl)) and not (btree is not None and len(btree.query(wl, predicate="dwithin", distance=RAIL_SIDE))):
                continue
        g = np.asarray(ground(x, y), float)
        sd = surface.points(x, y) if surface is not None else np.full(len(s), np.nan)
        zr = None
        if kind == "tram":
            # (the track's level: its solved heights (data/city.heights.json: the heights the trams drive, a stretch the
            # survey has no rails on bridged, tools/line_heights.py), else its surveyed rails, interpolated along it
            # where the survey has none: fitted to those, the decks stood up to 20 % steep on rails climbing 0.4 %)
            zr = np.full(len(s), np.nan)
            if bridge is not None:
                zh, hs = bridge
                zr = np.interp(s, np.minimum(np.arange(len(zh)) * hs, s[-1]), zh)
            elif rtree is not None:
                pi, ri = rtree.query(shapely.points(x, y), predicate="dwithin", distance=RAIL_NEAR)
                for i in np.unique(pi):
                    zr[i] = float(np.median(rz[ri[pi == i]]))
            if np.isfinite(zr).sum() < 2:
                continue
            k = np.isfinite(zr)
            zr = np.interp(s, s[k], zr[k])
            z, dk, mid = pd.at_level(x, y, zr)
            # (a track on a structure with no deck at its rails, INVENT_CLEAR over the ground for INVENT_MIN m or more,
            # drives its rails there: its band becomes its deck (the fill below). 868 m of the city's track: Libeňský
            # most's east part, 290 m, which the surface model has no deck of either; three tram bridges of 25-75 m)
            with np.errstate(invalid="ignore"):
                bare = np.isfinite(g) & (zr - g > INVENT_CLEAR) & ~np.isfinite(z)
            if within is not None:
                bare &= shapely.contains_xy(within, x, y)
            i = 0
            while i < len(s):
                if not bare[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < len(s) and bare[j + 1]:
                    j += 1
                if s[j] - s[i] >= INVENT_MIN:
                    z[i:j + 1] = zr[i:j + 1]
                i = j + 1
        else:
            # (raised where the chain's way there is OSM's bridge: each sample takes its segment's way's flag)
            Pc = np.asarray(P, float)[:, :2]
            cum = np.r_[0, np.cumsum(ties.hypot(*np.diff(Pc, axis=0).T))]
            seg = np.clip(np.searchsorted(cum, s, side="right"), 1, len(cum) - 1)
            up = np.asarray(bridge, bool)[seg]
            z, dk, mid = pd.follow(x, y, g, up, sd)
            # (OSM's bridge with no deck of its storey, beside a track's run on a structure: at the track's rails)
            if btree is not None:
                inside = shapely.contains_xy(within, x, y) if within is not None else np.ones(len(s), bool)
                for i in np.flatnonzero(up & ~np.isfinite(z) & np.isfinite(g) & inside):
                    pt = shapely.Point(x[i], y[i])
                    for ti in btree.query(pt, predicate="dwithin", distance=RAIL_SIDE):
                        tr = beside[ti]
                        u = tr["line"].project(pt)
                        if 0 < u < tr["line"].length:
                            zt = tr["prof"](x[i], y[i])
                            if zt - g[i] > INVENT_CLEAR and not any(abs(v - zt) <= ALIGN_STOREY for _, v in mid[i]):
                                z[i] = zt
                                break
        on = np.isfinite(z)
        if on.sum() * ALIGN_STEP < (TRAM_MIN if kind == "tram" else ALIGN_MIN):
            continue
        # (runs: samples on decks, holes up to ALIGN_GAP over a drop joined in)
        idx = np.flatnonzero(on)
        runs, a0 = [], idx[0]
        for u, v in zip(idx[:-1], idx[1:]):
            if v - u > 1:
                zm = (z[u] + z[v]) / 2
                hole = s[v] - s[u] <= ALIGN_GAP and np.nanmin(np.r_[g[u + 1:v], np.inf]) < zm - INVENT_CLEAR
                if not hole:
                    runs.append((a0, u))
                    a0 = v
        runs.append((a0, idx[-1]))
        out["ways"] += 1
        for a, b in runs:
            if s[b] - s[a] < (TRAM_MIN if kind == "tram" else ALIGN_MIN):
                continue
            ss = s[a:b + 1]
            if zr is not None:
                # (the solved heights are a curve already; the surveyed points are averaged)
                zp = zr[a:b + 1] if bridge is not None else _rolling(zr[a:b + 1], int(INVENT_SMOOTH / ALIGN_STEP), np.mean)
            else:
                zp = _extrude(s, sd, g, z, a, b)
            ok = np.isfinite(zp)
            if ok.sum() < 2:
                continue
            zp = np.interp(ss, ss[ok], zp[ok])
            # (a sample on an outline is not within it, and a deck's end lies askew to its way: the run's line END_PAST
            # past each end, its decks' ends in. One sample past, the end corners of Trojský most's aprons stayed at
            # the survey's 0.3-0.7 m under the run 3 cm outside its reach, 20 % steep for 4 m. The band, where a deck
            # is made, goes one sample past as before)
            # (further where the deck the way reads at its end ends past it beside the way, a bridge's end askew by
            # more: as far as that deck's corners within the reach's width, END_SKEW m at most. Povltavská's bridge
            # over the tracks by Trojská: its end lies 10.5 m askew, the corner at its tip 6.7 m past where the way
            # leaves the deck stayed the survey's 1.87 m under the rest, a tilt of 25 % across the way for 15 m)
            ns = []
            for e, o in ((a, a + 1), (b, b - 1)):
                need, w = END_PAST, math.hypot(x[e] - x[o], y[e] - y[o])
                if w > 0:
                    tx, ty = (x[e] - x[o]) / w, (y[e] - y[o]) / w
                    ref, tol = (zr[e], TRAM_JOIN) if zr is not None else (z[e], DRIVE_ON)
                    for jj, zz in mid[e]:
                        if abs(zz - ref) <= tol:
                            c = np.asarray(pd.dense[jj])[:, :2] - (x[e], y[e])
                            along, side = c[:, 0] * tx + c[:, 1] * ty, np.abs(c[:, 1] * tx - c[:, 0] * ty)
                            # (only a deck that ends there, and only where the surface model stands nearer the
                            # way's level than the outline there does, by SKEW_WITNESS: by Barrandovský most the
                            # survey's corners on a deck's askew end lay within 0.1 m of the surface, and laid to the
                            # way they went down 0.38 m, 10 car tilts more. Povltavská's tip lies 2.2 m under it)
                            k = (side <= hw + ALIGN_SIDE) & (along > 0)
                            if not k.any() or along[k].max() > END_SKEW or surface is None:
                                continue
                            q = np.asarray(pd.dense[jj])[k]
                            sq = np.asarray(surface.points(q[:, 0], q[:, 1]), float)
                            if np.isfinite(sq).any() and np.nanmedian(np.abs(q[:, 2] - sq)) > np.nanmedian(np.abs(ref - sq)) + SKEW_WITNESS:
                                need = max(need, float(along[k].max()) + ALIGN_STEP)
                ns.append(int(round(need / ALIGN_STEP)))
            a1, b1 = max(a - ns[0], 0), min(b + ns[1], len(s) - 1)
            a2, b2 = max(a - 1, 0), min(b + 1, len(s) - 1)
            # (past the run's ends the profile goes on: a track's at its rails, a road's at its grade over the last 3 m)
            if zr is not None:
                ss, zp = s[a1:b1 + 1], zr[a1:b1 + 1].copy()
            else:
                k3 = min(3, len(ss) - 1)
                g0, g1 = (zp[k3] - zp[0]) / (ss[k3] - ss[0]), (zp[-1] - zp[-1 - k3]) / (ss[-1] - ss[-1 - k3])
                zp = np.r_[zp[0] - g0 * (s[a] - s[a1:a]), zp, zp[-1] + g1 * (s[b + 1:b1 + 1] - s[b])]
                ss = s[a1:b1 + 1]
            # (where the way itself ends at the run's end, as OSM's bridge way at the bridge's, straight on at the end's
            # direction and grade)
            xs, ys = np.asarray(x[a1:b1 + 1], float), np.asarray(y[a1:b1 + 1], float)
            for end, miss in ((0, ns[0] - (a - a1)), (-1, ns[1] - (b1 - b))):
                i0, i1, ik = (0, 1, min(3, len(ss) - 1)) if end == 0 else (-1, -2, -1 - min(3, len(ss) - 1))
                d = float(ties.hypot(xs[i0] - xs[i1], ys[i0] - ys[i1]))
                if miss <= 0 or d <= 0:
                    continue
                t = np.arange(1, miss + 1) * ALIGN_STEP
                gr = (zp[i0] - zp[ik]) / abs(ss[i0] - ss[ik])
                ex, ey = xs[i0] + (xs[i0] - xs[i1]) / d * t, ys[i0] + (ys[i0] - ys[i1]) / d * t
                if end == 0:
                    xs, ys = np.r_[ex[::-1], xs], np.r_[ey[::-1], ys]
                    ss, zp = np.r_[(ss[0] - t)[::-1], ss], np.r_[(zp[0] + gr * t)[::-1], zp]
                else:
                    xs, ys = np.r_[xs, ex], np.r_[ys, ey]
                    ss, zp = np.r_[ss, ss[-1] + t], np.r_[zp, zp[-1] + gr * t]
            # (not past an end where the way goes on over another deck of its storey: there the deck's end is a seam,
            # its corners the next deck's too. The link leaving the Magistrála by Hlavní nádraží took the seam's corners
            # 0.3-0.6 m over the Magistrála's own, a step of 0.38 m)
            for end in (0, -1):
                k = ss < s[a] - ALIGN_STEP - 1e-6 if end == 0 else ss > s[b] + ALIGN_STEP + 1e-6
                if k.any() and any(abs(zz - zq) <= ALIGN_STOREY
                                   for cs, zq in zip(pd.candidates(xs[k], ys[k]), zp[k]) for _, zz in cs):
                    xs, ys, ss, zp = xs[~k], ys[~k], ss[~k], zp[~k]
            line = shapely.LineString(np.column_stack([xs, ys]))
            reach = line.buffer(hw + ALIGN_SIDE, cap_style="flat")
            band = shapely.LineString(np.column_stack([x[a2:b2 + 1], y[a2:b2 + 1]])).buffer(hw, cap_style="flat")

            def prof(px, py, line=line, ss=ss, zp=zp):
                return float(np.interp(line.project(shapely.Point(px, py)) + ss[0], ss, zp))
            out["runs"] += 1
            # (the decks the run drives: the one it reads and any other within DRIVE_ON of it, as the bridge's outline
            # under the carriageway, at 3 samples or more. A track drives every deck within TRAM_JOIN of its rails: on
            # Trojský most the survey draws the bridge's outline at the rails and the tram's body in it 0.3-0.6 m under
            # them, 250 m; the track read the outline, the body stayed, and within 30 m of the bridge's end, where the
            # page's surface of a 36 m wide outline is drawn to the end's height, the track stood 0.1-0.3 m off both)
            cnt, at_s, at_i, near_i = {}, {}, {}, {}
            for i in range(a, b + 1):
                if np.isfinite(z[i]):
                    ref, tol = (zr[i], TRAM_JOIN) if zr is not None else (z[i], DRIVE_ON)
                    for jj, zz in mid[i]:
                        if abs(zz - ref) <= tol:
                            cnt[jj] = cnt.get(jj, 0) + 1
                            at_s.setdefault(jj, []).append(s[i])
                            at_i.setdefault(jj, []).append(i)
                        elif abs(zz - ref) <= ALIGN_JOIN:
                            near_i.setdefault(jj, set()).add(i)
            # (a deck the run drives before and after a stretch where it still lies under the run, within what a way
            # reads on (ALIGN_JOIN), is driven along that stretch too: its reading there is off for its corners' sake,
            # which are the ones to lay, each still only within a storey of the profile. The ramp by K Barrandovu's
            # outline has four corners at the height of the bridge over it, 3.5 m up: the page's reading of the outline
            # rose up to 2.5 m towards them, the ramp's way did not count as driving it along 89 m, and that stretch's
            # corners kept the survey's heights, 28 car tilts of up to 46 %)
            for jj, ii in at_i.items():
                fill = [i for u, v in zip(ii[:-1], ii[1:]) if v - u > 1 and all(k in near_i.get(jj, ()) for k in range(u + 1, v))
                        for i in range(u + 1, v)]
                if fill:
                    cnt[jj] += len(fill)
                    at_s[jj] = sorted(at_s[jj] + [s[i] for i in fill])
            if trace is not None:
                trace.setdefault("runs", []).append({"kind": kind, "from": [round(float(x[a]), 1), round(float(y[a]), 1)],
                                                     "to": [round(float(x[b]), 1), round(float(y[b]), 1)],
                                                     "z": [round(float(zp[0]), 2), round(float(zp[-1]), 2)],
                                                     "drives": sorted(pd.ids[jj] for jj, c in cnt.items() if c >= 3)})
            runs_all.append({"line": line, "ss": ss, "zp": zp, "hw": hw, "kind": kind, "reach": reach, "band": band,
                             "core": (float(s[a]), float(s[b])), "n": b - a + 1,
                             "prof": prof, "drives": {jj: c for jj, c in cnt.items() if c >= 3},
                             "drive_s": {jj: np.asarray(v) for jj, v in at_s.items()}})
    # (each corner within a run's reach takes the profile of the run nearest it across, of those whose storey it is
    # on: where ways run side by side at different heights (the Magistrála and its ramps by Hlavní nádraží), the last
    # way's profile took the corners between them, tilts of 30-50 % across the next one)
    if not runs_all:
        return out
    # (a bridge that carries a track is fitted from its rails (the maintainer, 2026-12-07: "combined tram and
    # road/sidewalk bridges can be fitted from the rails"): a car run beside a track's run, within RAIL_SIDE m across
    # and RAIL_FLUSH m of its rails (flush with them, not a carriageway beside a raised bed), takes the rails' height
    # there, eased to its own over RAIL_EASE m past where the track leaves it. With each way on its own profile the
    # road's corners stood 0.2-0.6 m off the rails on Štefánikův and Palackého most, 1,810 m of track off its deck)
    # (two car roads that meet on a structure lie at one height where they meet: a run that ends within JOIN_NEAR m of
    # a longer run of its storey takes that run's height there, eased over JOIN_EASE m back along itself. Each road's
    # profile is its own estimate: where a lane joins Barrandovský most's carriageway its end stood 0.28 m over the
    # carriageway's, a band of corners across the deck that much up; where the link leaves the Magistrála by Hlavní
    # nádraží, a step of 0.2 m)
    cars_r = [r for r in runs_all if r["kind"] == "car"]
    # (a deck is the runs' that drive it at least DRIVE_SHARE as much as the one driving it most: by Hlavní nádraží the
    # Magistrála's run touched its link's deck at the split, and took the link's corners on their shared edge)
    driven = {}
    for ri, r in enumerate(runs_all):
        for jj, c in r["drives"].items():
            driven.setdefault(jj, {})[ri] = c
    # (and the runs' that lie on it along DRIVE_OWN of their own length: an arm of a forked outline is its own way's,
    # however short beside the trunk's. The ramps by Kartouzská are one outline of 8,105 m2, a trunk and two arms: the
    # south arm's way, 50 m against the trunk's 190, did not count, so the arm kept the survey's corners, one of them
    # 1.5 m under the ramp at its seam with the next outline, a deck tilted up to 25 % across, 45 car tilts. Not a run
    # of SHORT_RUN m or less: the 3 and 7 m of the next track edges past Dvorecký most's east end have no profile of
    # their own to speak of, 0.38 m down along 3 m, and the end's corners laid to them put 7 m of track 0.16 m off)
    own = lambda ri, c: c >= DRIVE_OWN * runs_all[ri]["n"] and runs_all[ri]["n"] * ALIGN_STEP > SHORT_RUN  # noqa: E731
    driven = {jj: {ri for ri, c in d.items() if c >= DRIVE_SHARE * max(d.values()) or own(ri, c)} for jj, d in driven.items()}
    # (a short car run whose deck the survey draws even takes the survey's line: over SHORT_RUN m the surface model
    # gives a profile little to go on (a car, a kerb in its cells), and the survey's corners beside the way, where they
    # lie within SHORT_EVEN of one line along it, are the deck. The deck over Divadelní by the National Theatre, 9 m of
    # road: the survey's corners at 193.2-193.3 m, flush with the street; the run's own profile fell 1.37 m along
    # those 9 m, and the corners laid to it stood 0.6 m out of the street (the maintainer, #1119: "it should lie flush
    # with the street, not stick out"), 4 tram tilts)
    for r in cars_r:
        if r["core"][1] - r["core"][0] > SHORT_RUN:
            continue
        us, zs = [], []
        for jj in r["drives"]:
            for q in areas[pd.ids[jj]]["r"]:
                pt = shapely.Point(q[0], q[1])
                u = r["line"].project(pt)
                if 0 < u < r["line"].length and r["line"].distance(pt) <= r["hw"] + ALIGN_SIDE:
                    us.append(u)
                    zs.append(q[2])
        if len(us) < 6:
            continue
        us, zs = np.asarray(us), np.asarray(zs)
        k = np.abs(zs - np.median(zs)) <= ALIGN_JOIN / 4
        if k.sum() < 6 or np.ptp(us[k]) < 0.5 * (r["core"][1] - r["core"][0]):
            continue
        fit = np.polyfit(us[k], zs[k], 1)
        if np.abs(np.polyval(fit, us[k]) - zs[k]).max() <= SHORT_EVEN:
            r["zp"][:] = np.polyval(fit, r["ss"] - r["ss"][0])
            out["surveyed"] = out.get("surveyed", 0) + 1
    if len(cars_r) > 1:
        jtree = shapely.STRtree([r["line"] for r in cars_r])
        size = lambda r: r["core"][1] - r["core"][0]  # noqa: E731
        for r in sorted(cars_r, key=size):
            ss, zp = r["ss"], r["zp"]
            for se in r["core"]:
                i, pe, best = int(np.argmin(np.abs(ss - se))), r["line"].interpolate(se - ss[0]), None
                for k in jtree.query(pe, predicate="dwithin", distance=JOIN_NEAR):
                    o = cars_r[k]
                    if o is r or size(o) < size(r):
                        continue
                    zo, d = o["prof"](pe.x, pe.y), o["line"].distance(pe)
                    if abs(zo - zp[i]) <= ALIGN_STOREY and (best is None or d < best[0]):
                        best = (d, zo)
                if best is not None and abs(best[1] - zp[i]) > 0.02:
                    zp += (best[1] - zp[i]) * np.clip(1 - np.abs(ss - se) / JOIN_EASE, 0, 1)
                    out["joined"] = out.get("joined", 0) + 1
    # (two decks that touch, each its own car road's, meet at one height: the shorter road takes the longer's there,
    # eased over JOIN_EASE m either way along itself. A link's deck beside the Magistrála's by Hlavní nádraží begins
    # 5 m from the Magistrála's axis, past JOIN_NEAR, and the link the other way crosses its seam mid-run: the seams'
    # shared corners stood 0.25 and 0.35 m apart in the two decks, a step, two kinks and a grade of 13-18 % each)
    ri_of = {id(r): ri for ri, r in enumerate(runs_all)}
    for r in sorted(cars_r, key=lambda r: r["core"][1] - r["core"][0]):
        ri = ri_of[id(r)]
        for ja in [j for j, m in driven.items() if ri in m]:
            ring_a = np.asarray([q[:2] for q in areas[pd.ids[ja]]["r"]], float)
            for jb in pd.tree.query(pd.polys[ja].buffer(0.05), predicate="intersects"):
                jb = int(jb)
                if jb == ja or jb not in driven or ri in driven[jb] or areas[pd.ids[jb]]["c"] in SIDE_CLASSES                         or areas[pd.ids[ja]]["c"] in SIDE_CLASSES:
                    continue
                k = shapely.distance(shapely.points(ring_a), pd.polys[jb].boundary) <= 0.05
                if k.sum() < 2:
                    continue
                mid = shapely.Point(ring_a[k].mean(axis=0))
                if not shapely.dwithin(r["reach"], mid, JOIN_NEAR):  # (the seam may lie just before the run's first sample)
                    continue
                best = None
                for oi in driven[jb]:
                    o = runs_all[oi]
                    u = o["line"].project(mid)
                    if o["kind"] != "car" or oi in driven[ja] or o["core"][1] - o["core"][0] <= r["core"][1] - r["core"][0]                             or u <= 0 or u >= o["line"].length:
                        continue
                    d = o["line"].distance(mid)
                    if best is None or d < best[0]:
                        best = (d, o["prof"](mid.x, mid.y))
                if best is None:
                    continue
                se = r["line"].project(mid) + r["ss"][0]
                dz = best[1] - r["prof"](mid.x, mid.y)
                if 0.02 < abs(dz) <= ALIGN_JOIN / 4:
                    r["zp"] += dz * np.clip(1 - np.abs(r["ss"] - se) / JOIN_EASE, 0, 1)
                    out["seamed"] = out.get("seamed", 0) + 1
    if lines:
        _lined(runs_all, pd, lines, out, trace)
    trams = [r for r in runs_all if r["kind"] == "tram"]
    if trams:
        ttree = shapely.STRtree([r["line"] for r in trams])
        for r in runs_all:
            if r["kind"] != "car":
                continue
            ss, zp = r["ss"], r["zp"]
            d = np.full(len(ss), np.nan)
            for i, v in enumerate(ss):
                if "lined" in r and r["lined"][i]:  # (the archive's kerbs say where the carriageway lies: _lined)
                    continue
                pt = r["line"].interpolate(v - ss[0])
                best = None
                for ti in ttree.query(pt, predicate="dwithin", distance=RAIL_SIDE):
                    tr = trams[ti]
                    u = tr["line"].project(pt)
                    if u <= 0 or u >= tr["line"].length:
                        continue
                    zt, dist = tr["prof"](pt.x, pt.y), tr["line"].distance(pt)
                    if abs(zt - zp[i]) <= RAIL_FLUSH and (best is None or dist < best[0]):
                        best = (dist, zt, tr)
                if best is not None:
                    d[i] = best[1] - zp[i]
                    best[2]["roaded"] = True
            k = np.isfinite(d)
            if not k.any():
                continue
            far = np.abs(ss[:, None] - ss[k][None, :]).min(axis=1)
            inc = np.interp(ss, ss[k], d[k]) * np.clip(1 - far / RAIL_EASE, 0, 1)
            if "lined" in r:
                inc[r["lined"]] = 0.0
            zp += inc
            out["railed"] += 1
    rtree2 = shapely.STRtree([r["reach"] for r in runs_all])
    far_of = [ri for ri, r in enumerate(runs_all) if r["kind"] == "tram"]
    ftree = shapely.STRtree([runs_all[ri]["line"].buffer(RAIL_SIDE, cap_style="flat") for ri in far_of]) if far_of else None
    hit = rtree2.query(pd.polys, predicate="intersects")[0].tolist() if pd.polys else []
    # (a deck is level across its way (the maintainer, 2026-12-07, on the pictures of #1119: "there should be little to
    # no tilt (only to let the water drain)"; the outlying heights "come from lamps, parapets, side stairs", and a
    # "sidewalk can be fitted at kerb height from road surface"). So every corner of a deck a way drives takes that
    # way's profile where it lies beside the way, however far across (WHOLE_SIDE) and however far off its own height
    # is; and a deck no way drives that touches a driven one at its level (a sidewalk, an edge strip) is laid with it,
    # WHOLE_BESIDE m across at most. Before, a corner past the way's reach (ALIGN_SIDE) or ALIGN_STOREY off the
    # profile kept the survey's height: the bays at the stairs' heads of Libeňský most's west part, 2.5 m down)
    beside = {}
    for k, runs_k in driven.items():
        for j in pd.tree.query(pd.polys[k].buffer(0.3), predicate="intersects"):
            if j not in driven:
                for ri in runs_k:
                    beside.setdefault(int(j), {}).setdefault(ri, k)
    for j in sorted(set(hit) | set(beside)):
        area = areas[pd.ids[j]]
        mine = driven.get(j)
        zmid = float(np.median([q[2] for q in area["r"]]))
        whole = [(ri, j, WHOLE_SIDE) for ri in mine] if mine is not None else [(ri, k, WHOLE_BESIDE) for ri, k in beside.get(j, {}).items()]
        side_cls = area["c"] in SIDE_CLASSES
        rings = [area["r"]] + list(area.get("h") or [])
        new_rings = []
        for ring in rings:
            def best_at(px, py, pz, j=j, mine=mine, whole=whole, zmid=zmid):
                pt = shapely.Point(px, py)
                best = None
                for ri in rtree2.query(pt, predicate="intersects"):
                    if mine is not None and ri not in mine:
                        continue
                    r = runs_all[ri]
                    sq = r["line"].project(pt) + r["ss"][0]
                    if mine is not None:
                        ds = r["drive_s"][j]
                        k = np.searchsorted(ds, sq)
                        if min(abs(ds[max(k - 1, 0)] - sq), abs(ds[min(k, len(ds) - 1)] - sq)) > DRIVE_NEAR:
                            continue
                    zz = r["prof"](px, py)
                    if abs(pz - zz) > ALIGN_STOREY:
                        continue
                    d = r["line"].distance(pt) - (0.5 if r["kind"] == "tram" else 0.0)
                    if best is None or d < best[0]:
                        best = (d, ri, zz)
                if best is None and mine is not None and ftree is not None:
                    # (a corner no run reaches, on a deck a track drives, within RAIL_SIDE across and flush with its
                    # rails (RAIL_FLUSH): the rails' height. Dvorecký most carries trams and buses and no car road: its
                    # deck widens to 23 m at its east end, the corners 7-10 m from the tracks stayed the survey's
                    # 0.17-0.27 m over the rails, and the page's surface between them buried 25 m of each track)
                    for fi in ftree.query(pt, predicate="intersects"):
                        ri = far_of[fi]
                        if ri not in mine:
                            continue
                        r = runs_all[ri]
                        sq = r["line"].project(pt) + r["ss"][0]
                        ds = r["drive_s"][j]
                        k = np.searchsorted(ds, sq)
                        if min(abs(ds[max(k - 1, 0)] - sq), abs(ds[min(k, len(ds) - 1)] - sq)) > DRIVE_NEAR:
                            continue
                        zz = r["prof"](px, py)
                        if abs(pz - zz) > RAIL_FLUSH:
                            continue
                        d = r["line"].distance(pt)
                        if best is None or d < best[0]:
                            best = (d, ri, zz)
                # (not a corner within another way's reach: it lies where a deck of that way's may run under or over
                # this one in one outline. The Magistrála's bridge outline by Hlavní nádraží runs on under its link,
                # sloping 0-7 m down to it: laid to the Magistrála those corners stood up to 7 m over the link's deck,
                # 50 car tilts on the link; and kept only where they lay within 1 m of the link's profile, every other
                # corner of that edge, 89 tilts of up to 54 %)
                theirs = best is None and whole and any(
                    mine is None or ri not in mine for ri in rtree2.query(pt, predicate="intersects"))
                if best is None and not theirs:
                    for ri, k, side in whole:
                        r = runs_all[ri]
                        u = r["line"].project(pt)
                        if u <= 0 or u >= r["line"].length:
                            continue
                        ds = r["drive_s"][k]
                        sq = u + r["ss"][0]
                        i = np.searchsorted(ds, sq)
                        if min(abs(ds[max(i - 1, 0)] - sq), abs(ds[min(i, len(ds) - 1)] - sq)) > DRIVE_NEAR:
                            continue
                        zz, d = r["prof"](px, py), r["line"].distance(pt)
                        if d > side or (mine is None and abs(zmid - zz) > ALIGN_STOREY):
                            continue
                        # (beside a track a level RAIL_FLUSH to ALIGN_STOREY off its rails is a carriageway beside a
                        # raised bed, not a feature on the deck: it stays, as by Nový Hloubětín, 0.2-0.33 m under them)
                        if r["kind"] == "tram" and RAIL_FLUSH < abs(pz - zz) <= ALIGN_STOREY:
                            continue
                        if best is None or d < best[0]:
                            best = (d, ri, zz, abs(pz - zz) > ALIGN_STOREY)
                return best
            who = [best_at(q[0], q[1], q[2]) for q in ring]
            # (corners a storey off the way that follow one another along more than WHOLE_FEATURE m of the outline are
            # another level drawn in it, a ramp or a street the structure comes down to, not a feature on the deck: they
            # stay. By Hlavní nádraží the Magistrála's outline comes down to its link and the streets under it along
            # 60-150 m; laid to the Magistrála those corners stood up to 7 m over them, 50-89 car tilts)
            off = [b is not None and len(b) > 3 and b[3] for b in who]
            if any(off) and not all(off):
                n, i = len(ring), next(i for i in range(len(ring)) if not off[i])
                seg = [math.hypot(ring[(k + 1) % n][0] - ring[k][0], ring[(k + 1) % n][1] - ring[k][1]) for k in range(n)]
                k = 0
                while k < n:
                    a = (i + k) % n
                    if not off[a]:
                        k += 1
                        continue
                    m = 1
                    while off[(a + m) % n]:
                        m += 1
                    if sum(seg[(a + v) % n] for v in range(m - 1)) > WHOLE_FEATURE:
                        for v in range(m):
                            who[(a + v) % n] = None
                    k += m
            elif all(off):
                who = [None] * len(ring)
            out["whole"] = out.get("whole", 0) + sum(b is not None and len(b) > 3 for b in who)
            laid = [None] * len(ring)
            for i, b in enumerate(who):
                if b is not None:
                    r = runs_all[b[1]]
                    laid[i] = round(b[2] + (KERB if side_cls and (r["kind"] == "car" or r.get("roaded")) else 0.0), 2)
            # (what no way's stretch reaches on such a deck, a short piece of outline between two laid corners, lies
            # straight between them: the corners across a deck's end past where its way ends, the tip of an end askew, a
            # tab on its edge. On Barrandovský most's ramps a tip stood 1.4 m over the deck and a line of corners across
            # it 0.2-0.3 m, where one way ends and the next goes on (the maintainer, #1119: "still has some high
            # features at the edge"). Not more than WHOLE_FEATURE m of outline: that is another part of the structure)
            eased = set()
            if whole and any(v is None for v in laid) and sum(v is not None for v in laid) >= 2:
                n = len(ring)
                seg = [math.hypot(ring[(k + 1) % n][0] - ring[k][0], ring[(k + 1) % n][1] - ring[k][1]) for k in range(n)]
                i0, k = next(i for i in range(n) if laid[i] is not None), 1
                while k < n:
                    a = (i0 + k) % n
                    if laid[a] is not None:
                        k += 1
                        continue
                    m = 1
                    while laid[(a + m) % n] is None:
                        m += 1
                    span = [seg[(a - 1 + v) % n] for v in range(m + 1)]
                    if sum(span) <= WHOLE_FEATURE:
                        z0, z1, at = laid[(a - 1) % n], laid[(a + m) % n], np.cumsum(span) / sum(span)
                        for v in range(m):
                            laid[(a + v) % n] = round(z0 + (z1 - z0) * float(at[v]), 2)
                            eased.add((a + v) % n)
                    k += m
                out["eased"] = out.get("eased", 0) + len(eased)
            nr = []
            for i, q in enumerate(ring):
                b = who[i]
                if laid[i] is not None:
                    nz = laid[i]
                    if nz != q[2]:
                        out["moved"] += 1
                    if trace is not None:
                        trace.setdefault("corners", []).append([pd.ids[j], q[0], q[1], q[2], nz, b[1] if b is not None else -1])
                    q = [q[0], q[1], nz]
                nr.append(q)
                b1 = who[(i + 1) % len(ring)]
                # (not an edge with an end laid from across the whole deck: no way's reach covers it, and corners put
                # along it each took the profile of whichever way lay nearest, a zigzag between the Magistrála's and its
                # link's by Hlavní nádraží, 89 car tilts of up to 54 %)
                if b is not None and b1 is not None and len(b) == 3 and len(b1) == 3:
                    # (the edge between two laid corners takes a corner every ALIGN_DENSE m: its run's profile, and
                    # where its ends are two runs', as where one track's edge ends and the next begins on a bridge,
                    # each the run a corner there would take. Left straight between two runs' corners, 25 m of
                    # Dvorecký most's deck stood 0.15-0.34 m over rails that curve down to its end)
                    q1 = ring[(i + 1) % len(ring)]
                    p0, p1 = np.asarray(ring[i][:2], float), np.asarray(q1[:2], float)
                    n = int(ties.hypot(*(p1 - p0)) // ALIGN_DENSE)
                    for u in np.arange(1, n + 1) / (n + 1):
                        pt = p0 + (p1 - p0) * u
                        bb = b if b[1] == b1[1] else best_at(pt[0], pt[1], ring[i][2] + (q1[2] - ring[i][2]) * u)
                        if bb is None or len(bb) > 3:
                            continue
                        r = runs_all[bb[1]]
                        kerb = KERB if side_cls and (r["kind"] == "car" or r.get("roaded")) else 0.0
                        nr.append([round(float(pt[0]), 2), round(float(pt[1]), 2), round(r["prof"](*pt) + kerb, 2)])
                        out["added"] += 1
            new_rings.append(nr)
        area["r"] = new_rings[0]
        if len(new_rings) > 1:
            area["h"] = new_rings[1:]
        pd.refresh(j, area)
    # (each run's band where no deck of its storey is: a hole, a deck narrower than the way)
    for ri, r in enumerate(runs_all):
        prof, band = r["prof"], r["band"]
        near = pd.tree.query(r["reach"])
        own = [pd.polys[j] for j in near
               if abs(pd.z_at(j, *pd.polys[j].representative_point().coords[0])
                      - prof(*pd.polys[j].representative_point().coords[0])) <= ALIGN_STOREY]
        own += [f["poly"] for f in filled if f["poly"].intersects(band)]
        rest = band.difference(shapely.union_all(own)) if own else band
        for gp in getattr(rest, "geoms", [rest]):
            if gp.geom_type != "Polygon" or gp.area < 2:
                continue
            c = gp.representative_point()
            gz = float(np.asarray(ground(np.array([c.x]), np.array([c.y])), float)[0])
            if np.isfinite(gz) and prof(c.x, c.y) - gz < INVENT_CLEAR:
                continue
            ring = np.asarray(gp.simplify(0.05).exterior.coords)[:-1]
            pts = []
            for p0, p1 in zip(ring, np.roll(ring, -1, axis=0)):
                n = max(1, int(np.ceil(ties.hypot(*(p1 - p0)) / ALIGN_DENSE)))
                pts.extend(p0 + (p1 - p0) * u for u in np.arange(n) / n)
            filled.append({"c": "tram" if r["kind"] == "tram" else "road", "l": 1, "inv": 2, "poly": gp, "run": ri,
                           "r": [[round(float(q[0]), 2), round(float(q[1]), 2), round(prof(*q), 2)] for q in pts]})
            if r["kind"] == "tram":
                filled[-1]["trk"] = 1  # (a track's band where no deck was: its own deck, on its rails)
            out["filled"] += 1
            out["m2"] += float(gp.area)
    if lines:
        _across(runs_all, filled, pd, lines, ground, out)
    for f in filled:
        f.pop("poly")
        f.pop("run", None)
    areas.extend(filled)
    _strips(areas, runs_all, pd, out, trace)
    out["m2"] = round(out["m2"], 1)
    return out


def maxheight(tags):
    """OSM's maxheight in metres, None where it is missing, `default`, `none` or not a number."""
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*(m)?\s*$", str(tags.get("maxheight", "")).replace(",", "."))
    return float(m.group(1)) if m else None


def is_under(t):
    """An OSM way that may pass under a deck at grade: a tunnel or a covered way, layer -1 or above (not the metro's)."""
    if not ("highway" in t or "railway" in t) or t.get("railway") == "subway":
        return False
    if t.get("tunnel", "no") == "no" and t.get("covered", "no") == "no":
        return False
    try:
        return float(str(t.get("layer", "0")).split(";")[0]) >= -1
    except ValueError:
        return True


def openings(ways, areas, frame):
    """The ways under the decks: [{"way", "name", "maxheight", "axis" (the way under the decks), "poly" (the opening:
    the survey's level-0 street areas the way crosses there, else the way 3 m wide), "width" ("survey" or "way"),
    "decks" (area indices over it)}]. ways: osm_local.ways results; frame: tools/geo.Frame."""
    decks = _polys(areas, lambda a: a["l"] >= 1 and a["c"] not in NOT_DECK)
    if not decks:
        return []
    ids = list(decks)
    dtree = shapely.STRtree([decks[i] for i in ids])
    ground = _polys(areas, lambda a: a["l"] == 0 and a["c"] in STREET)
    gids = list(ground)
    gtree = shapely.STRtree([ground[i] for i in gids]) if gids else None
    out = []
    for w in ways:
        g, t = w["geometry"], w["tags"]
        if len(g) < 2 or not is_under(t):
            continue
        ln = shapely.LineString(np.column_stack(frame.xy([q["lat"] for q in g], [q["lon"] for q in g])))
        over = [ids[k] for k in dtree.query(ln, predicate="intersects")]
        if not over:
            continue
        cover = unary_union([decks[i] for i in over]).buffer(1.0)
        axis = ln.intersection(cover)
        if axis.length < 1:
            continue
        crossed = [ground[gids[k]] for k in gtree.query(axis, predicate="intersects")] if gtree is not None else []
        poly = unary_union(crossed).intersection(cover) if crossed else shapely.Polygon()
        width = "survey"
        if poly.area < 1:
            poly, width = axis.buffer(1.5).intersection(cover), "way"
        over = [i for i in over if decks[i].intersection(poly).area > 0.5]
        if over:
            out.append({"way": w["id"], "name": t.get("name"), "maxheight": maxheight(t), "axis": axis, "poly": poly,
                        "width": width, "decks": over, "foot": t.get("highway") in ("footway", "cycleway", "steps", "path", "pedestrian"),
                        "sidewalk": t.get("footway") == "sidewalk"})
    # a street's sidewalk passes under with it: its opening joins the street's beside it, and the deck over it is the
    # street's (maintainer, 2026-11-10, on Divadelní's: no real sidewalk there, only a thin kerb along each side;
    # OSM's footway=sidewalk tunnel there lay under its own three pieces of the deck)
    streets = [o for o in out if not o["foot"]]
    for o in [o for o in out if o["sidewalk"]]:
        near = [s for s in streets if s["axis"].distance(o["axis"]) <= SIDEWALK]
        if near:
            s = min(near, key=lambda s: s["axis"].distance(o["axis"]))
            s["decks"] = sorted(set(s["decks"]) | set(o["decks"]))
            s["poly"] = s["poly"].union(o["poly"])
            out.remove(o)
    return out


def _plane(pts):
    """z = a + b x + c y through points (least squares), the median where they don't span a plane."""
    p = np.asarray(pts, float)
    c = p[:, :2].mean(axis=0)
    A = np.column_stack([np.ones(len(p)), p[:, 0] - c[0], p[:, 1] - c[1]])
    if len(p) >= 3 and np.linalg.matrix_rank(A, tol=0.5) == 3:
        k = np.linalg.lstsq(A, p[:, 2], rcond=None)[0]
        return lambda x, y: k[0] + k[1] * (np.asarray(x) - c[0]) + k[2] * (np.asarray(y) - c[1])
    m = float(np.median(p[:, 2]))
    return lambda x, y: np.full(np.shape(x), m)


def flatten(areas, opens, ground, checked=None):
    """Each opening's decks stay on their plane across it, and are SLAB thick or less by maxheight (in place).
    ground: IPR at city-frame arrays (the floor: on the sections the lidar's floor looks better, sits lower
    and has a smooth, believable curve; maintainer, 2026-11-10); checked: the vertices a structure
    checks and its height there (check's record): the plane lifts none of them over TOL above it (by Hlavní nádraží,
    decks of 195-211 m over the same ways took one plane, which lifted a vertex Mosty 3D holds at 199.5 m to 206.4 m).
    Each area keeps its own plane where it has three of the plane's vertices, else the opening's.
    Returns {"vertices": n, "openings": [...per opening...], "src": {...}}."""
    where, xyz = _vertices(areas)
    out = {"vertices": 0, "openings": [], "src": {}}
    if not len(where):
        return out
    pts = shapely.points(xyz[:, 0], xyz[:, 1])
    cap = np.array([(checked or {}).get(w, np.inf) + TOL for w in where])
    for o in opens:
        ax = np.array([o["axis"].interpolate(f, normalized=True).coords[0]
                       for f in np.linspace(0, 1, max(2, int(o["axis"].length) + 1))])
        floor = np.asarray(ground(ax[:, 0], ax[:, 1]), float)
        if not np.isfinite(floor).any():
            continue
        top_floor = float(np.nanmax(floor))
        clear = (o["maxheight"] + MARGIN + MIN_SLAB) if o["maxheight"] else (WALK + MIN_SLAB) if o["foot"] else 4.0 + MIN_SLAB
        near = shapely.distance(pts, o["axis"]) <= PLANE_REACH
        mine = np.array([where[n][0] in o["decks"] for n in range(len(where))])
        cand = near & mine & (xyz[:, 2] >= top_floor + clear)
        rec = {"way": o["way"], "name": o["name"], "maxheight": o["maxheight"], "width": o["width"], "areas": len(o["decks"])}
        if cand.sum() < 1:
            rec["plane"] = None  # (no vertex of the deck stands clear of the way: nothing to keep it on)
            out["openings"].append(rec)
            continue
        plane = _plane(xyz[cand])
        inside = mine & (shapely.distance(pts, o["poly"]) <= 0.5)
        pz = plane(xyz[:, 0], xyz[:, 1])
        sag = inside & (xyz[:, 2] < pz - SAG) & (pz <= cap)
        for n in np.flatnonzero(sag):
            ai, ri, vi = where[n]
            _ring(areas[ai], ri)[vi][2] = round(float(pz[n]), 2)
            xyz[n, 2] = pz[n]
        # (the gap under the deck's plane, less SAG: the deck is drawn between its corners, and the plane through them ran
        # 3 cm over the drawn top at Divadelní; a gap under WALK is no floor the lidar saw: by Hlavní nádraží it reads the
        # station's forecourt over the tram's tunnel, 1.0 m under the deck)
        gap_min = float(np.nanmin(plane(ax[:, 0], ax[:, 1]) - floor)) - SAG
        t, src = SLAB, "default"
        need = o["maxheight"] or (WALK if o["foot"] else None)  # (a walkway without the tag: the clear height to walk)
        if gap_min < WALK:
            src = "unseen"
        elif need and gap_min - need - MARGIN < SLAB:
            t, src = max(MIN_SLAB, round(gap_min - need - MARGIN, 2)), "maxheight" if o["maxheight"] else "walk"
            for ai in o["decks"]:
                if t < areas[ai].get("t", SLAB):
                    areas[ai]["t"], out["src"][ai] = t, src
        out["vertices"] += int(sag.sum())
        rec.update({"sagging": int(sag.sum()), "gap": round(gap_min, 2), "t": t, "src": src,
                    "clearance": round(gap_min - t, 2)})
        out["openings"].append(rec)
    return out


def ramps(areas, ground):
    """Deck-class areas that stand RAMP_OVER over IPR somewhere and within RAMP_LOW of it (or under it) elsewhere: the
    ramps to the abutments the survey draws as one area with the deck (kept as they are)."""
    n = 0
    for a in areas:
        if a["l"] < 1 or a["c"] != "deck":
            continue
        r = np.array([[q[0], q[1], np.nan if q[2] is None else q[2]] for q in a["r"]], float)
        d = r[:, 2] - np.asarray(ground(r[:, 0], r[:, 1]), float)
        if np.nanmax(d, initial=-np.inf) >= RAMP_OVER and np.nanmin(d, initial=np.inf) <= RAMP_LOW:
            n += 1
    return n


def thickness(areas, model, flat):
    """The decks (deck_groups) by where their thickness comes from: a model under them (its body, W4), maxheight or the
    clear height to walk over the way under them (flatten's record), else the default SLAB."""
    rank = {"model": 0, "maxheight": 1, "walk": 2, "default": 3}
    src = {}
    for ai, g in deck_groups(areas).items():
        r = np.asarray([q[:2] for q in areas[ai]["r"]], float)
        s = "model" if np.isfinite(model.top(r[:, 0], r[:, 1])[0]).any() else flat.get("src", {}).get(ai, "default")
        src[g] = min(src.get(g, "default"), s, key=rank.get)
    out = dict.fromkeys(rank, 0)
    for s in src.values():
        out[s] += 1
    return out


def summary(checked, flat, n_ramps, decks):
    """The build's record (provenance checks.decks)."""
    return {"vertices": {**checked["vertices"], "opening": flat["vertices"]}, "split": checked.get("split", {}),
            "storeys": checked.get("storeys", {}), "lifted": checked.get("lifted", {}),
            "invented": checked.get("invented", {}),
            "held": checked["held"],
            "heldAreas": checked["heldAreas"], "over": checked["over"], "ramps": n_ramps, "decks": decks,
            "openings": [o for o in flat["openings"] if o.get("sagging") or o.get("src", "default") != "default"]}


def is_short(o):
    """An opening whose deck could not leave maxheight (or WALK over a walkway) + MARGIN under it even at MIN_SLAB."""
    need = o.get("maxheight") or (WALK if o.get("src") == "walk" else 0)
    return o.get("src") in ("maxheight", "walk") and o["clearance"] < need + MARGIN - 1e-6
