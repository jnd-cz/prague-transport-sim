# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trams' tunnels for the city's tiles: the tube, the floor and the portal faces (#1059, #31; by rule, #1152).

    python -P -E tools/tile_tunnels.py    # the tiles' tunnels layer (data/tiles/TILE.objects.bin), its part of data/tiles.json, the measure

The tiles' ground holds one level a place, the highest: over a tunnel it is the street, the car park or the hill over
it, and under that the tiles have nothing, the rails lie under the ground. Here each tunnel is built once, as a
structure of its own, whatever stands over it:

- **Which** (the decision is per structure and is printed for every one): the stretches of the edges OSM has in a
  tunnel of its own (data/city.structures.json `tunnels` whose `tunnel_kinds` say `tube`; a `hall`, a track under a
  roof or in a building, is its building's). An edge's runs JOIN m or nearer end to end are one stretch (OSM's ways lie
  3-5 m off the tracks underground, drawn with no picture, and the runs break), and stretches that lie beside a longer
  one, BESIDE m or nearer, are its other tracks: one tunnel, built about the longest stretch's line (its axis). A
  tunnel MIN_LEN m or longer is built unless the survey has a deck over it (data/city.dtm.json, level 1 and up, over
  DECK_SHARE of its length): that one is an underpass under a bridge, its floor the ground's and its roof the
  bridge's (#449).
- **Where its tube comes from** (`source`): `surveyed` where the survey has its floor (the underground areas, level
  under 0, over SURVEYED of its length: Vysehrad's road and kerbs, the tram's own area at Barrandov and Trebenicka):
  the width at every ring is the areas' across the axis there, PAST m past them; else `fitted`: SIDE m past the outer tracks.
- **Its shape** (`shape`): `round`, walls to SPRING m over the rails and a half ellipse over the width, no higher than
  RISE m (the Vysehrad tunnel: a stone semicircle springing low; the maintainer's photo, src/structures.js), or
  `square`, a box BOX m clear, lower where the ground over it leaves less (ROOF_UNDER m of slab under the ground, no
  lower than LOW). The rule: round where the ground stands ROCK_OVER m or more over the rails at the middle of its
  length (a tunnel driven through a hill), else square (built in a cut and covered). A fact overrules it:
  data/truth.json `tunnels`, by a point on the tunnel.
- **The floor:** the survey's underground areas, each at the axis's top of rail there: a road or the tram's area
  ROAD_UNDER m under it, so that the rails' heads stand out of it, a footway or a kerb KERB_OVER m over it; and under
  them a strip of the whole width 0.3 m under the rails, the floor of a tunnel with no survey.
- **The portals:** at each end of a square tube a face from the tube up to the ground over it (no lower than 0.6 m
  over the tube's top); its sides are the cutting's walls, the ground's own (tools/ground_mesh.py leaves the mouth open
  in them). A round tube's portal (`portal`) is a headwall of dressed stone HEAD_OUT m out of the rock's face, HEAD_SIDE
  m past the vault's walls and HEAD_OVER m over its crown, the arch ringed by ARCH_RING m of larger stones and the top
  capped by a coping; over it the rock's face up to the hill, and beside it the rock's face up to REACH m either side as
  far as the ground stands over the rails there. Before it the ground lies at the rails' (tools/ground_mesh.py: the
  approach, a cut into the hill), and wing walls stand on the cut's sides (`wing_lines`), from the headwall out as far
  as the ground beside stands WING_FROM m or more over the rails, their tops WING_OVER m over it, no higher than the
  headwall's. Before, the rock's plain face stood at the mouth and the hill's ground closed it (#1145's picture of the
  Vysehrad tunnel's south mouth).
- **An opening** (`opened`): a box's mouth whose cutting ends in a wall round it, a U in plan (Barrandov's four: the
  maintainer, #1152), opens along that wall and not along a line across: inside it the roof, the floor and the walls
  give way to the cutting's, the ground lies at the rails' (the approach), and the portal's face stands on the wall from
  the roof up; across the tube's end beside it the box is closed. The opening's rounded end is the roof's edge over the
  tracks: the box reaches out of OSM's portal under it until its sides leave every track CLEAR m (`clear_from`, `ext`),
  and from there out they are the cutting's walls. The wall is the survey's (level 0, data/city.zps.json
  `lines`) where one crosses the axis's track within OPEN_IN m in or 4 m out of the mouth and closes, with the line across
  its ends, round OPEN_LEAST m² or more; else a fact's (data/truth.json `tunnels`: `opening`, traced from the
  orthophoto); else the mouth is the line across.

`plans()` is what tools/ground_mesh.py reads of a tunnel to make the ground agree with it: its outline, its mouths, its
rails' level and its roof.

**A tile's file** (tools/tile_file.py), beside its ground's, in the tile the tunnel's middle lies in: the header holds
the origin `o`, `runs` [[vertices, r, g, b, inside]] (a run's colour in 0..255; inside 1: the tube and the floor,
dry and lit from both sides; 0: the portal's face, in the weather) and `tunnels`, what each is; the payload Float32
x, y, z per vertex from `o`, three a triangle.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_file  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = "tunnels"
MIN_LEN = 12.0      # m: a shorter stretch in a tunnel is an underpass
JOIN = 6.0          # m: an edge's runs this near end to end are one stretch
BESIDE = 8.0        # m: a stretch this near a longer one's line, over half its length, is the same tunnel's other track
DECK_SHARE = 0.5    # of its length under a surveyed deck: an underpass under a bridge, not built here
SURVEYED = 0.6      # of its length over the survey's underground areas: they are its floor and its width
ACROSS = 15.0       # m either side of the axis the survey's floor is looked for
ROCK_OVER = 12.0    # m of ground over the rails at the middle of its length: driven through a hill, round
STEP = 2.0          # m along the axis between the tube's rings
SPRING, RISE = 2.5, 5.0
BOX, LOW = 5.8, 4.1  # m over the rails: a square tube's clear height (the contact wire's 5.34 m, src/models.js
                     # CONTACT_WIRE, and its hangers), and the least where the ground leaves less: the wire hangs
                     # under the roof there (tools/edge_wire.py reads `roof`; tools/wire.py's least, 3.9 + 0.15 m)
ROOF_UNDER = 0.4    # m of slab between a square tube's roof and the ground over it
MOUTH = 10.0        # m from an end: there the tube is no narrower than at its middle
SEAM, PAST = 0.5, 0.3  # m: the floor's areas this near across the axis are one floor; the walls stand this far past it
CLEAR = 1.7         # m from the axis track's line to a wall, at the least
SIDE = 2.2          # m past the outer track where the survey has no floor
REACH = 10.0        # m either side of a round tube the rock's face is drawn, where the ground stands over the rails
FACE_FROM = 1.0     # m over the rails: lower ground beside the portal is no rock face
WALL_IN = 0.5       # m inside a wall: where the ground over the tube is read beside it
INWARD = 0.75       # m into the tunnel from a portal: where the ground over it is read
OUTSIDE, RAILS_UNDER = 30.0, 0.5  # m: the check's reach out of a portal; ground this far over the rails there buries them
ENVELOPE = 1.6      # m either side of the axis's track: the tram's width, where the check reads the ground
APPROACH = 10.0     # m out of a portal: the ground of the tube's width there lies at the rails' (tools/ground_mesh.py)
ROAD_UNDER, KERB_OVER = 0.02, 0.16
FACT_NEAR = 20.0    # m from a tunnel's axis: a fact's point this near is of it
OPEN_IN, OPEN_OUT = 8.0, 12.0  # m into a mouth and out of it: where a wall round its opening is read
OPEN_LEAST = 10.0   # m²: a wall closing round less is no opening (a headwall's line across the mouth)
OPEN_NEAR = 6.0     # m from a mouth's ring: a fact's opening this near is that mouth's
DAYLIGHT, SHADES, DARK = 12.0, 10, 0.2   # m: the day falls to 1/e this far in; in steps of a tenth, no darker than DARK
VAULT, STONE = (0x5d, 0x5a, 0x52), (0x8b, 0x84, 0x75)
BOXED, HEADWALL = (0x6c, 0x6a, 0x65), (0x9a, 0x97, 0x90)
FLOOR = {"road": (0x55, 0x56, 0x5a), "other": (0xa3, 0x9d, 0x90)}
HEAD_SIDE = 1.5     # m past the vault's walls the headwall reaches either side
HEAD_OVER = 1.2     # m from the vault's crown to the headwall's top, under its coping
HEAD_OUT = 0.4      # m the headwall stands out of the rock's face
ARCH_RING = 0.6     # m: the arch's ring of stones round the opening
COPE, COPE_OVER = 0.2, 0.1  # m: the coping's height, and how far it overhangs the wall under it
WING_PAD = 0.5      # m past the tube's width: the cut before a mouth (Plan.approaches) and its wing walls' faces
VAULT_WALL = WING_PAD  # m: a round tube's walls, the ground over them as over the vault (Plan.outline): the ground's step
                       # to the hill beside stands behind the vault's wall, not in it (the green band, docs/knowledge.md)
WING_T = 0.5        # m: a wing wall's thickness, into the hill
WING_STEP = 1.0     # m along a wing wall between its posts
WING_FROM = 0.5     # m over the rails: lower ground beside the cut needs no wall (tools/ground_mesh.py TUNNEL_OVER)
WING_OVER = 0.3     # m: a wing wall's top over the ground it holds back
ASHLAR, ARCH, COPING = (0x98, 0x8f, 0x7c), (0xae, 0xa4, 0x8b), (0x74, 0x6f, 0x66)  # (a sandstone a shade over the rock's)


class Axis:
    """A tunnel's line with its top of rail: points every STEP m at most."""

    def __init__(self, pts, z):
        P, Z = [tuple(pts[0])], [z[0]]
        for i in range(1, len(pts)):
            (ax, ay), (bx, by) = pts[i - 1], pts[i]
            n = max(1, math.ceil(math.hypot(bx - ax, by - ay) / STEP))
            for k in range(1, n + 1):
                P.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
                Z.append(z[i - 1] + (z[i] - z[i - 1]) * k / n)
        self.p, self.z = np.asarray(P), np.asarray(Z)
        d = np.gradient(self.p, axis=0)
        self.h = d / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]      # (unit headings)

    def at(self, i, lat, dz, along=0.0):
        """The point lat m to the left of ring i, dz m over its rails, `along` m on along its heading."""
        return (self.p[i, 0] - self.h[i, 1] * lat + self.h[i, 0] * along,
                self.p[i, 1] + self.h[i, 0] * lat + self.h[i, 1] * along, self.z[i] + dz)

    def nearest(self, x, y):
        """(the ring nearest a point, the point's distance from it, its offset to the left)."""
        d = np.hypot(self.p[:, 0] - x, self.p[:, 1] - y)
        i = int(d.argmin())
        return i, float(d[i]), float(self.h[i, 0] * (y - self.p[i, 1]) - self.h[i, 1] * (x - self.p[i, 0]))


def stretch(pts, z, a, b):
    """An edge's points and heights between a and b m along it (the ends interpolated)."""
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    s = sorted({a, b, *[m for m in acc if a < m < b]})
    X, Y, Z = (np.interp(s, acc, [p[k] for p in pts]) for k in (0, 1)), None, np.interp(s, acc, z)
    X, Y = X
    return list(zip(X.tolist(), Y.tolist())), Z.tolist()


def joined(runs, kinds=None):
    """An edge's tube runs as stretches [[a, b]]: runs JOIN m or nearer end to end are one."""
    out = []
    for k, (a, b) in enumerate(runs):
        if kinds is not None and kinds[k] != "tube":
            continue
        if out and a - out[-1][1] <= JOIN:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def groups(stretches):
    """The stretches in tunnels: [[stretch]], each tunnel's longest first. A stretch is (edge, a, b, points, heights);
    one lying BESIDE m or nearer a longer one's line over half its own points is that tunnel's other track."""
    import shapely
    order = sorted(range(len(stretches)), key=lambda i: stretches[i][1] - stretches[i][2])
    out, lines = [], []
    for i in order:
        pts = Axis(stretches[i][3], stretches[i][4]).p
        g = next((k for k, ln in enumerate(lines)
                  if float((shapely.distance(ln, shapely.points(pts)) <= BESIDE).mean()) > 0.5), None)
        if g is None:
            out.append([i])
            lines.append(shapely.LineString(stretches[i][3]))
        else:
            out[g].append(i)
    return [[stretches[i] for i in g] for g in out]


def _polys(areas):
    import shapely
    out = []
    for a in areas:
        p = shapely.Polygon([(q[0], q[1]) for q in a["r"]])
        p = p if p.is_valid else p.buffer(0)
        out.append(p)
    return out


def _median(v, w=2):
    """A running median over w rings either side."""
    return np.array([np.median(v[max(0, i - w):i + w + 1]) for i in range(len(v))])


class Plan:
    """A tunnel in plan: its axis, its width at every ring (lo, hi about the axis), where that comes from, its floor."""

    def __init__(self, group, A, lo, hi, source, floor):
        self.group, self.A, self.lo, self.hi, self.source, self.floor = group, A, np.asarray(lo, float), np.asarray(hi, float), source, floor
        self.edges = sorted({s[0] for s in group})
        self.m = float(np.hypot(*np.diff(A.p, axis=0).T).sum())
        self.shape, self.shape_from, self.top, self.name, self.over = "square", "rule", np.full(len(A.p), BOX), None, math.nan
        # (the axis's track OUTSIDE m before and after the tunnel, (points, heights) each: where the check looks)
        self.before, self.after = (group[0][5], group[0][6]) if len(group[0]) > 6 else (None, None)
        # (each mouth's opening, a polygon, and where it comes from: `opened`)
        self.openings, self.opening_from = [None, None], [None, None]
        self.ext = [0.0, 0.0]   # (m each end reaches out of OSM's portal under an opening's rounded end)

    @property
    def middle(self):
        return self.A.p[len(self.A.p) // 2]

    def whole(self, wall=0.0):
        """The tube's outline in plan (a polygon), its openings in it; `wall` m wider either side."""
        import shapely
        A, n = self.A, len(self.A.p)
        ring = [A.at(i, self.hi[i] + wall, 0)[:2] for i in range(n)] + [A.at(i, self.lo[i] - wall, 0)[:2] for i in reversed(range(n))]
        p = shapely.Polygon(ring)
        return p if p.is_valid else p.buffer(0)

    def open_area(self):
        """Its openings as one geometry, or None."""
        import shapely
        q = [o for o in self.openings if o is not None]
        return shapely.union_all(q) if q else None

    @property
    def wall(self):
        """m of masonry either side of the tube that the ground stands on: a round tube's vault (VAULT_WALL), a box's none
        (its sides are the cutting's walls, or the street's ground right over them)."""
        return VAULT_WALL if self.shape == "round" else 0.0

    def outline(self):
        """The tube's outline in plan (a polygon) with its walls, less its openings: where it has a roof."""
        o, q = self.whole(self.wall), self.open_area()
        return o if q is None else o.difference(q)

    def mouths(self):
        """Its two mouths: the lines the portal's face stands on, [((x, y), ...)]: the line across the tube, or the part of
        an opening's edge that lies in the tube."""
        import shapely
        out = []
        for k, i in enumerate((0, len(self.A.p) - 1)):
            q = self.openings[k]
            if q is None:
                out.append((self.A.at(i, self.lo[i] - self.wall, 0)[:2], self.A.at(i, self.hi[i] + self.wall, 0)[:2]))
                continue
            edge = shapely.line_merge(q.boundary.intersection(self.whole().buffer(1e-6)))
            out += [tuple(g.coords) for g in shapely.get_parts(edge) if g.geom_type == "LineString" and g.length > 0.01]
        return out

    def approaches(self, pad=WING_PAD):
        """The ground before each mouth (polygons): its opening, or the tube's width APPROACH m long."""
        import shapely
        out = []
        for k, (i, sign) in enumerate(((0, -1.0), (len(self.A.p) - 1, 1.0))):
            if self.openings[k] is not None:
                out.append(self.openings[k])
                continue
            lo, hi = self.lo[i] - pad, self.hi[i] + pad
            out.append(shapely.Polygon([self.A.at(i, lo, 0)[:2], self.A.at(i, hi, 0)[:2],
                                        self.A.at(i, hi, 0, sign * APPROACH)[:2], self.A.at(i, lo, 0, sign * APPROACH)[:2]]))
        return out

    def rail(self, x, y):
        """The top of rail at the rings nearest points (arrays)."""
        from scipy.spatial import cKDTree
        _, i = cKDTree(self.A.p).query(np.column_stack([np.asarray(x, float), np.asarray(y, float)]))
        return self.A.z[i], i

    def what(self):
        return {"edges": self.edges, "at": [round(float(v), 1) for v in self.middle], "m": round(self.m, 1),
                "width": round(float(np.median(self.hi - self.lo)), 1), "shape": self.shape, "shape_from": self.shape_from,
                "source": self.source, "clear": round(float(np.median(self.top)), 1),
                **({"over": round(self.over, 1)} if math.isfinite(self.over) else {}), **({"name": self.name} if self.name else {}),
                **({"openings": self.opening_from} if any(self.opening_from) else {})}


def plan(group, under=(), under_polys=None):
    """A tunnel's plan from its stretches (the longest first) and the survey's underground areas."""
    import shapely
    A = Axis(group[0][3], group[0][4])
    n = len(A.p)
    polys = _polys(under) if under_polys is None else under_polys
    line = shapely.LineString(A.p)
    # (the floor: the underground areas the axis runs over, and those side by side with them, a walkway beside the
    # tram's area, a kerb and a footway beside a road)
    cand = [k for k, p in enumerate(polys) if p.distance(line) <= ACROSS]
    near = [k for k in cand if polys[k].distance(line) <= 1.0]
    grown = bool(near)
    while grown:
        U = shapely.union_all([polys[k] for k in near])
        more = [k for k in cand if k not in near and polys[k].distance(U) <= SEAM]
        near, grown = near + more, bool(more)
    lo, hi = np.full(n, np.nan), np.full(n, np.nan)
    if near:
        U = shapely.union_all([polys[k] for k in near])
        for i in range(n):
            cut = shapely.LineString([A.at(i, -ACROSS, 0)[:2], A.at(i, ACROSS, 0)[:2]])
            spans = []
            for part in shapely.get_parts(cut.intersection(U)):
                if part.geom_type != "LineString" or part.is_empty:
                    continue
                lats = [(x - A.p[i, 0]) * -A.h[i, 1] + (y - A.p[i, 1]) * A.h[i, 0] for x, y in part.coords]
                spans.append([min(lats), max(lats)])
            # (the floor's areas side by side, a road, a kerb and a footway, are one floor: a seam of SEAM m between
            # two of them is the survey's drawing, not a wall)
            one = []
            for a, b in sorted(spans):
                if one and a - one[-1][1] <= SEAM:
                    one[-1][1] = max(one[-1][1], b)
                else:
                    one.append([a, b])
            for a, b in one:
                if a <= 0.0 <= b:
                    lo[i], hi[i] = a - PAST, b + PAST
    ok = np.isfinite(lo)
    if ok.mean() >= SURVEYED:
        k = np.flatnonzero(ok)
        lo, hi = np.interp(np.arange(n), k, lo[k]), np.interp(np.arange(n), k, hi[k])
        lo, hi = np.minimum(_median(lo), -CLEAR), np.maximum(_median(hi), CLEAR)
        # (at its ends the survey's floor is drawn round or askew, and narrows over the last metres: 6 m of the 11.4 at
        # Barrandov's east tunnel's first ring, 3.7 of 8.7 at Vysehrad's, its other track outside it. A mouth is as wide
        # as the tube: within MOUTH m of an end no narrower than the tube at its middle)
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(A.p, axis=0).T))])
        end = np.minimum(s, s[-1] - s) <= MOUTH
        lo[end], hi[end] = np.minimum(lo[end], np.median(lo)), np.maximum(hi[end], np.median(hi))
        return Plan(group, A, lo, hi, "surveyed", [under[k] for k in near])
    lats = [A.nearest(x, y)[2] for s in group for x, y in s[3]]
    return Plan(group, A, np.full(n, min(lats) - SIDE), np.full(n, max(lats) + SIDE), "fitted", [])


def under_deck(A, deck_polys):
    """The share of a tunnel's rings the survey has a deck over."""
    import shapely
    if not deck_polys:
        return 0.0
    tree = shapely.STRtree(deck_polys)
    return float(np.mean([len(tree.query(p, predicate="intersects")) > 0 for p in shapely.points(A.p)]))


def covers(p, ground):
    """The ground over the rails at every ring of a plan, on the axis and WALL_IN m inside each wall: (3, rings), NaN off
    the ground."""
    A, n = p.A, len(p.A.p)
    rows = []
    for lat in (None, p.lo + WALL_IN, p.hi - WALL_IN):
        q = np.array([A.at(i, 0.0 if lat is None else lat[i], 0)[:2] for i in range(n)])
        rows.append(np.asarray(ground(q[:, 0], q[:, 1]), float) - A.z)
    return np.array(rows)


def cover(p, ground):
    """The ground over the rails at every ring of a plan: the least of the axis's and the two walls' (NaN off it)."""
    c = covers(p, ground)
    with np.errstate(all="ignore"):
        return np.where(np.isfinite(c).any(0), np.nanmin(np.where(np.isfinite(c), c, np.inf), axis=0), np.nan)


def shaped(p, ground, facts=(), by=None):
    """A plan's shape and its tube's top over the rails at every ring, by the rule or a fact (data/truth.json `tunnels`).
    by: the ground the rule reads where it is not `ground` (IPR's raster, as the tiles' ground and the streets' surface
    read it, so that a tunnel has one shape for all three)."""
    import shapely
    c = cover(p, ground)
    d = c if by is None else cover(p, by)
    mid = d[len(d) // 4:max(len(d) // 4 + 1, len(d) - len(d) // 4)]
    with np.errstate(all="ignore"):
        over = float(np.nanmedian(mid)) if np.isfinite(mid).any() else math.nan
    p.shape, p.shape_from = ("round" if over >= ROCK_OVER else "square"), "rule"
    line = shapely.LineString(p.A.p)
    for f in facts:
        if "at" in f and line.distance(shapely.Point(f["at"])) <= FACT_NEAR:
            p.name = f.get("name") or p.name
            if f.get("shape") in ("round", "square"):
                p.shape, p.shape_from = f["shape"], "fact"
    half = (p.hi - p.lo) / 2
    if p.shape == "round":
        p.top = SPRING + np.minimum(half, RISE)
    else:
        # (the roof stays under the ground that covers the tube: the least of the readings that leave it LOW m. A reading
        # lower is no cover: the slope into a mouth, or the open side of a mouth askew to the track (Trebenicka's south
        # one: 13 m of its east wall stand in the cutting), and the ground there is made to stand over the tube,
        # tools/ground_mesh.py. Taken as the ring's cover, it put the box's 5.8 m under 5.7 m of street.)
        c3 = covers(p, ground)
        ok = np.isfinite(c3) & (c3 - ROOF_UNDER >= LOW)
        room = np.where(ok.any(0), np.where(ok, c3 - ROOF_UNDER, np.inf).min(0), BOX)
        p.top = _median(np.minimum(BOX, room))
        # (a box's roof runs level to its mouths: the lidar's slope into a mouth reads as less and less cover over the
        # last metres, and the roof, and the wire under it, dipped to LOW there: 4.17 m at Barrandov's, under 6-8 m of
        # ground. Within MOUTH m of an end the roof is the one MOUTH m in)
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p.A.p, axis=0).T))])
        if s[-1] > 2 * MOUTH:
            a, b = int(np.searchsorted(s, MOUTH)), int(np.searchsorted(s, s[-1] - MOUTH, side="right")) - 1
            p.top[:a], p.top[b + 1:] = p.top[a], p.top[b]
    p.over = over
    return p


def mouth_frame(p, k):
    """Mouth k's frame: (ring, at(s, lat) -> (x, y)), s m into the tube from the mouth's ring, lat m left of the axis."""
    i, into = (0, 1.0) if k == 0 else (len(p.A.p) - 1, -1.0)
    return i, lambda s, lat: p.A.at(i, lat, 0.0, into * s)[:2]


def wing_lines(p):
    """A round tube's cut before each mouth, its two sides: [((x, y), (x, y))]. The ground steps there
    (tools/ground_mesh.py tube_ground stands the cut's corners apart), the wing walls stand on them. (Its back is the
    mouth's line, as wide as the tube with its walls: VAULT_WALL is WING_PAD.)"""
    out = []
    for i, sign in ((0, -1.0), (len(p.A.p) - 1, 1.0)):
        for lat in (float(p.lo[i]) - WING_PAD, float(p.hi[i]) + WING_PAD):
            out.append((p.A.at(i, lat, 0)[:2], p.A.at(i, lat, 0, sign * APPROACH)[:2]))
    return out


def opened(p, facts=(), walls=None):
    """A box's openings (p.openings): at each mouth the survey's wall round its cutting's end, else a fact's (the module's
    doc). walls(box) -> the survey's wall lines at level 0 reaching the box (x0, y0, x1, y1), [(n, 2 or 3)]."""
    import shapely
    if p.shape != "square":
        return p
    for k in (0, 1):
        i, at = mouth_frame(p, k)
        lo, hi = float(p.lo[i]), float(p.hi[i])
        frame = shapely.Polygon([at(-OPEN_OUT, lo - 3), at(OPEN_IN, lo - 3), at(OPEN_IN, hi + 3), at(-OPEN_OUT, hi + 3)])
        inside = shapely.Point(at(-2.0, 0.0))
        best = None
        lines = [np.asarray(w, float)[:, :2] for w in (walls(frame.bounds) if walls else [])]
        lines = [shapely.LineString(w) for w in lines if len(w) > 1]
        if lines:
            # (the survey's pieces of one wall joined end to end, cut to the frame; the piece that crosses the axis's
            # track by the mouth, closed by the line across its two ends)
            axis = shapely.LineString([at(-4.0, 0.0), at(OPEN_IN, 0.0)])
            merged = shapely.line_merge(shapely.MultiLineString(lines))
            for part in shapely.get_parts(merged.intersection(frame)):
                if part.geom_type != "LineString" or not part.intersects(axis) or len(part.coords) < 3:
                    continue
                q = shapely.Polygon(part.coords)
                q = q if q.is_valid else q.buffer(0)
                if q.area >= OPEN_LEAST and q.contains(inside) and (best is None or q.area > best.area):
                    best = q
        if best is not None:
            p.openings[k], p.opening_from[k] = best, "survey"
        ring = shapely.Point(p.A.p[i])
        for f in facts if best is None else ():
            if len(f.get("opening") or ()) > 2 and shapely.LineString(f["opening"]).distance(ring) <= OPEN_NEAR:
                q = shapely.Polygon(f["opening"])
                q = q if q.is_valid else q.buffer(0)
                if q.area >= OPEN_LEAST and q.contains(inside):
                    p.openings[k], p.opening_from[k] = q, "fact"
        if p.openings[k] is not None:
            # (the box reaches out of OSM's portal under the opening's rounded end as far as that comes within CLEAR m
            # of a track: there it is the roof's edge over the tracks, further out its sides are the cutting's walls)
            d = clear_from(p, k, p.openings[k])
            if d is None:
                p.openings[k], p.opening_from[k] = None, None
            else:
                extend(p, k, d)
    return p


def clear_from(p, k, q):
    """How far out of mouth k's ring (m, 0 or more) the opening q first leaves every track of the tube CLEAR m or more
    to its sides; None if it does not within OPEN_OUT m."""
    import shapely
    i, at = mouth_frame(p, k)
    lo, hi = float(p.lo[i]), float(p.hi[i])
    (hx, hy), (x0, y0) = p.A.h[i], p.A.p[i]

    def lat(x, y):
        return -(x - x0) * hy + (y - y0) * hx
    ring = shapely.LineString([at(0.0, lo - 1.0), at(0.0, hi + 1.0)])
    # (the tracks that reach the mouth: a stretch of the tube's other end is none of its)
    near = [shapely.shortest_line(shapely.LineString(g[3]), ring) for g in p.group if len(g[3]) > 1]
    lats = [lat(*s.coords[0]) for s in near if s.length <= OPEN_IN]
    for j in range(int(OPEN_OUT / 0.5) + 1):
        across = shapely.LineString([at(-0.5 * j, lo - 1.0), at(-0.5 * j, hi + 1.0)])
        span = [lat(*c) for g in shapely.get_parts(q.intersection(across)) for c in g.coords]
        if span and all(min(span) + CLEAR <= v <= max(span) - CLEAR for v in lats):
            return 0.5 * j
    return None


def extend(p, k, d):
    """Mouth k's end of the tube d m further out, on its last ring's heading, width and roof, its rails on its grade."""
    if d <= 0:
        return
    A = p.A
    i, j = (0, 1) if k == 0 else (len(A.p) - 1, len(A.p) - 2)
    out = A.p[i] - A.p[j]
    L = float(np.hypot(*out)) or 1.0
    u, grade = out / L, (A.z[i] - A.z[j]) / L
    m = max(1, math.ceil(d / STEP))
    far = [d * t / m for t in range(1, m + 1)]
    P, Z = np.array([A.p[i] + u * t for t in far]), np.array([A.z[i] + grade * t for t in far])
    H = np.repeat(A.h[i][None, :], m, axis=0)
    ends = (np.full(m, p.lo[i]), np.full(m, p.hi[i]), np.full(m, p.top[i]))
    if k == 0:
        A.p, A.z, A.h = np.vstack([P[::-1], A.p]), np.concatenate([Z[::-1], A.z]), np.vstack([H, A.h])
        p.lo, p.hi, p.top = (np.concatenate([e, v]) for e, v in zip(ends, (p.lo, p.hi, p.top)))
    else:
        A.p, A.z, A.h = np.vstack([A.p, P]), np.concatenate([A.z, Z]), np.vstack([A.h, H])
        p.lo, p.hi, p.top = (np.concatenate([v, e]) for e, v in zip(ends, (p.lo, p.hi, p.top)))
    p.ext[k] = d


def plans(graph, heights, structures, under=(), decks=(), log=None):
    """([Plan] of the city's tunnels, [what was decided of every tube stretch's structure])."""
    import tile_tracks
    import track_graph
    S = []
    kinds = structures.get("tunnel_kinds")
    for e, ts in enumerate(structures["tunnels"]):
        runs = joined(ts, kinds[e] if kinds else None)
        z = tile_tracks.heights_of(heights["z"][e]) if runs else None
        if z is None:
            continue
        P = tile_tracks.edge_points(track_graph.edge_points(graph, e), z, heights["step"], [], None)
        xy, zz = [(p[0], p[1]) for p in P], [p[2] for p in P]
        end = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(xy, xy[1:]))
        for a, b in runs:
            sp, sz = stretch(xy, zz, a, b)
            out_a = stretch(xy, zz, max(0.0, a - OUTSIDE), a) if a > 0.5 else None
            out_b = stretch(xy, zz, b, min(end, b + OUTSIDE)) if end - b > 0.5 else None
            S.append((e, a, b, sp, sz, out_a, out_b))
    up, dp = _polys(under), _polys(decks)
    out, said = [], []
    for g in groups(S):
        p = plan(g, under, up)
        d = {"edges": p.edges, "at": [round(float(v), 1) for v in p.middle], "m": round(p.m, 1)}
        share = under_deck(p.A, dp)
        if p.m < MIN_LEN:
            d.update({"is": "underpass", "why": f"{p.m:.0f} m, under {MIN_LEN:.0f}"})
        elif share >= DECK_SHARE:
            d.update({"is": "underpass", "why": f"the survey has a deck over {100 * share:.0f} % of it: a bridge's"})
        else:
            d.update({"is": "tunnel", "why": f"a tube of its own, a deck over {100 * share:.0f} %", "source": p.source})
            out.append(p)
        said.append(d)
        if log:
            log(f"  at ({d['at'][0]}, {d['at'][1]}), edges {d['edges']}, {d['m']} m: {d['is']} ({d['why']})")
    return out, said


def measure(p, ground):
    """Where the ground and a tunnel disagree (#1152), read across the tram's width (ENVELOPE either side of the axis's
    track): {inside: m of the axis with ground under the tube's top, the mouths' INWARD m apart; outside: m of that
    track within OUTSIDE m of a portal with ground RAILS_UNDER m or more over the rails}. Both 0 where one can drive
    through."""
    A, n = p.A, len(p.A.p)

    def over(B, pick):
        """The ground over the rails across the tram's width at B's rings: the lowest (min) or the highest of it."""
        rows = []
        for lat in (-ENVELOPE, 0.0, ENVELOPE):
            q = np.array([B.at(i, lat, 0)[:2] for i in range(len(B.p))])
            rows.append(np.asarray(ground(q[:, 0], q[:, 1]), float) - B.z)
        with np.errstate(all="ignore"):
            return pick(np.array(rows), axis=0)
    d = np.hypot(*np.diff(A.p, axis=0).T)
    s = np.concatenate([[0.0], np.cumsum(d)])
    g = over(A, np.nanmin)
    k = (s >= INWARD) & (s <= s[-1] - INWARD) & np.isfinite(g) & (g < p.top - 0.05)
    gap = p.open_area()
    if gap is not None:
        # (an opening is the cutting's: the ground lies at the rails there)
        import shapely
        k &= ~shapely.contains_xy(gap.buffer(INWARD), A.p[:, 0], A.p[:, 1])
    step = np.gradient(s) if n > 1 else np.zeros(n)
    out = 0.0
    for part in (p.before, p.after):
        if not part:
            continue
        B = Axis(*part)
        o = over(B, np.nanmax)
        sb = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(B.p, axis=0).T))])
        # (the last INWARD m by the portal are the step's own; under an opening's end the box reaches further out, `ext`)
        keep = (sb <= sb[-1] - INWARD - p.ext[0]) if part is p.before else (sb >= INWARD + p.ext[1])
        out += float(np.gradient(sb)[keep & np.isfinite(o) & (o >= RAILS_UNDER)].sum()) if len(sb) > 1 else 0.0
    return {"inside": round(float(step[k].sum()), 1), "outside": round(out, 1)}


def quad(T, a, b, c, d):
    T += [a, b, c, a, c, d]


def profile(p, i):
    """Ring i's section [(offset to the left, height over the rails)] from the right wall's foot to the left's."""
    lo, hi, top = float(p.lo[i]), float(p.hi[i]), float(p.top[i])
    if p.shape == "square":
        return [(lo, -0.3), (lo, top), (hi, top), (hi, -0.3)]
    c0, half = (lo + hi) / 2, (hi - lo) / 2
    rise = top - SPRING
    arc = [(c0 + half * math.cos(math.pi - k / 12 * math.pi), SPRING + rise * math.sin(math.pi - k / 12 * math.pi)) for k in range(1, 12)]
    return [(lo, -0.3), (lo, SPRING)] + arc + [(hi, SPRING), (hi, -0.3)]


def light(depth):
    """How much of the day reaches `depth` m into a tunnel from its nearer mouth: one of SHADES steps from 1 down to DARK.
    Lit as the street outside, an open mouth read as a grey wall across the track (Barrandov's west tunnel from its
    east cutting); lamps and the dark proper are a step to come."""
    return max(DARK, round(math.exp(-depth / DAYLIGHT) * SHADES) / SHADES)


def roof(p, least=3.0):
    """A tube's roof as triangles ((x, y, z) three each): its section's parts `least` m or more over the rails, between
    the rings. What the contact wire hangs under in a tube (tools/edge_wire.py: lower than its 5.34 m where the street
    leaves a box less, so that it stays inside it)."""
    import shapely
    A, out = p.A, []
    prof = [profile(p, i) for i in range(len(A.p))]
    gap = p.open_area()
    for i in range(len(A.p) - 1):
        for k in range(len(prof[i]) - 1):
            (l0, h0), (l1, h1) = prof[i][k], prof[i][k + 1]
            (m0, g0), (m1, g1) = prof[i + 1][k], prof[i + 1][k + 1]
            if min(h0, h1, g0, g1) < least:
                continue
            a, b, c, d = A.at(i, l0, h0), A.at(i + 1, m0, g0), A.at(i + 1, m1, g1), A.at(i, l1, h1)
            # (no roof over an opening: a triangle whose middle lies in one is left out)
            for t in ((a, b, c), (a, c, d)):
                if gap is None or not gap.contains(shapely.Point(sum(v[0] for v in t) / 3, sum(v[1] for v in t) / 3)):
                    out.append(t)
    return out


def tunnel(p, ground):
    """A tunnel's triangles as runs [(colour, inside, [points])]: the inside's darker by its depth from a mouth."""
    import shapely
    A = p.A
    n = len(A.p)
    floor = p.floor
    tube, stone = (VAULT, STONE) if p.shape == "round" else (BOXED, HEADWALL)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(A.p, axis=0).T))])
    lit = {}

    def into(colour, i):
        """The triangles of `colour` between rings i and i + 1, at their depth's light."""
        f = light(min((s[i] + s[i + 1]) / 2, s[-1] - (s[i] + s[i + 1]) / 2))
        return lit.setdefault((tuple(round(c * f) for c in colour), f), [])
    face = []
    parts = {STONE: face}   # (a round tube's portal's parts by colour: portal)
    prof = [profile(p, i) for i in range(n)]
    floors = []
    for u in floor:
        poly = shapely.Polygon([(q[0], q[1]) for q in u["r"]])
        floors.append((poly if poly.is_valid else poly.buffer(0), u["c"] in ("road", "tram")))
    gap = p.open_area()

    def t_of(i, x, y):
        """How far a point lies from ring i to ring i + 1 (0..1)."""
        return min(1.0, max(0.0, ((x - A.p[i, 0]) * A.h[i, 0] + (y - A.p[i, 1]) * A.h[i, 1]) / max(s[i + 1] - s[i], 1e-9)))

    def lay(dst, poly, z):
        """A polygon's triangles into dst, each corner at z(x, y)."""
        for part in shapely.get_parts(poly):
            if part.geom_type != "Polygon" or part.area < 1e-4:
                continue
            for t in shapely.constrained_delaunay_triangles(part).geoms:
                for x, y in list(t.exterior.coords)[:3]:
                    dst.append((x, y, float(z(x, y))))

    def strip(i, l0, l1, m0, m1):
        """The plan of a flat part of the section between rings i and i + 1 (a polygon)."""
        return shapely.Polygon([A.at(i, l0, 0)[:2], A.at(i, l1, 0)[:2], A.at(i + 1, m1, 0)[:2], A.at(i + 1, m0, 0)[:2]])
    for i in range(n - 1):
        cell = shapely.Polygon([A.at(i, p.lo[i] - 0.3, 0)[:2], A.at(i, p.hi[i] + 0.3, 0)[:2],
                                A.at(i + 1, p.hi[i + 1] + 0.3, 0)[:2], A.at(i + 1, p.lo[i + 1] - 0.3, 0)[:2]])
        # (an opening over these rings: the roof and the floor cut round it, a wall in it left to the cutting's)
        cut = gap is not None and gap.intersects(cell)
        for k in range(len(prof[i]) - 1):
            (l0, h0), (l1, h1) = prof[i][k], prof[i][k + 1]
            (m0, g0), (m1, g1) = prof[i + 1][k], prof[i + 1][k + 1]
            if not cut:
                quad(into(tube, i), A.at(i, l0, h0), A.at(i + 1, m0, g0), A.at(i + 1, m1, g1), A.at(i, l1, h1))
            elif abs(l1 - l0) < 1e-6:
                inward = 0.3 if l0 < (p.lo[i] + p.hi[i]) / 2 else -0.3
                mid = shapely.Point(A.at(i, l0 + inward, 0, (s[i + 1] - s[i]) / 2)[:2])
                if not gap.contains(mid):
                    quad(into(tube, i), A.at(i, l0, h0), A.at(i + 1, m0, g0), A.at(i + 1, m1, g1), A.at(i, l1, h1))
            else:
                lay(into(tube, i), strip(i, l0, l1, m0, m1).difference(gap),
                    lambda x, y, i=i, h0=h0, g0=g0: (lambda t: A.z[i] + (A.z[i + 1] - A.z[i]) * t + h0 + (g0 - h0) * t)(t_of(i, x, y)))
        # (the strip under the floor: the floor itself where the survey has none)
        h = -ROAD_UNDER if not floor else -0.3
        dst = into(FLOOR["road"] if not floor else tube, i)
        if not cut:
            quad(dst, A.at(i, p.lo[i], h), A.at(i, p.hi[i], h), A.at(i + 1, p.hi[i + 1], h), A.at(i + 1, p.lo[i + 1], h))
        else:
            lay(dst, strip(i, p.lo[i], p.hi[i], p.lo[i + 1], p.hi[i + 1]).difference(gap),
                lambda x, y, i=i, h=h: A.z[i] + (A.z[i + 1] - A.z[i]) * t_of(i, x, y) + h)
        # (the survey's floor, cut to the stretch between the two rings so that it darkens with the tube)
        for poly, road in floors:
            lift, dst = (-ROAD_UNDER, into(FLOOR["road"], i)) if road else (KERB_OVER, into(FLOOR["other"], i))
            piece = poly.intersection(cell)
            lay(dst, piece.difference(gap) if cut else piece, lambda x, y, i=i, lift=lift: A.z[i] + (A.z[i + 1] - A.z[i]) * t_of(i, x, y) + lift)

    def over(i, lat, sign):
        """The ground's height over the rails just inside the portal at ring i, lat m to the left; -inf off the ground."""
        x, y, z = A.at(i, lat, 0.0, -sign * INWARD)
        g = float(ground(np.array([x]), np.array([y]))[0])
        return g + 0.05 - z if math.isfinite(g) else -math.inf
    whole = p.whole() if gap is not None else None
    for k, (i, sign) in enumerate(((0, -1.0), (n - 1, 1.0))):
        crown = float(p.top[i]) + 0.6
        q = p.openings[k]
        if q is not None:
            # (the face on the opening's edge in the tube, from the roof up to the ground beside it over the roof)
            edge = shapely.line_merge(q.boundary.intersection(whole.buffer(1e-6)))
            for g in shapely.get_parts(edge):
                if g.geom_type != "LineString":
                    continue
                P = np.asarray(g.coords)[:, :2]
                for a, b in zip(P, P[1:]):
                    d = b - a
                    L = float(np.hypot(*d))
                    if L < 1e-3:
                        continue
                    nrm = np.array([-d[1], d[0]]) / L
                    if q.contains(shapely.Point(*((a + b) / 2 + 0.05 * nrm))):
                        nrm = -nrm
                    ends = []
                    for c in (a, b):
                        rail, j = p.rail([c[0]], [c[1]])
                        z0, j = float(rail[0]), int(j[0])
                        o = c + INWARD * nrm
                        gz = float(ground(np.array([o[0]]), np.array([o[1]]))[0])
                        up = max(gz + 0.05 - z0 if math.isfinite(gz) else -math.inf, float(p.top[j]) + 0.6)
                        ends.append((float(c[0]), float(c[1]), z0 + float(p.top[j]), z0 + up))
                    (ax, ay, a0, a1), (bx, by, b0, b1) = ends
                    quad(face, (ax, ay, a0), (bx, by, b0), (bx, by, b1), (ax, ay, a1))
            # (and the box's end across its ring where the opening leaves it, from under the floor up to the ground)
            across = shapely.LineString([A.at(i, p.lo[i], 0, -sign * 0.05)[:2], A.at(i, p.hi[i], 0, -sign * 0.05)[:2]])
            base = np.asarray(A.at(i, 0.0, 0.0, -sign * 0.05)[:2])
            left = np.array([-A.h[i, 1], A.h[i, 0]])
            for g in shapely.get_parts(across.difference(q)):
                if g.geom_type != "LineString" or g.length < 0.05:
                    continue
                l0, l1 = (float((np.asarray(c) - base) @ left) for c in (g.coords[0], g.coords[-1]))
                quad(face, A.at(i, l0, -0.3), A.at(i, l1, -0.3), A.at(i, l1, max(over(i, l1, sign), crown)), A.at(i, l0, max(over(i, l0, sign), crown)))
            continue
        if p.shape != "round":
            for (l0, h0), (l1, h1) in zip(prof[i], prof[i][1:]):
                quad(face, A.at(i, l0, h0), A.at(i, l1, h1), A.at(i, l1, max(over(i, l1, sign), crown)), A.at(i, l0, max(over(i, l0, sign), crown)))
            continue
        top = portal(p, i, sign, prof[i], parts, lambda lat, i=i, sign=sign: over(i, lat, sign), ground)
        # (the rock's face beside the headwall, outwards as far as the ground stands over the rails)
        for side, edge in ((-1, float(p.lo[i]) - HEAD_SIDE), (1, float(p.hi[i]) + HEAD_SIDE)):
            lat, was = edge, max(over(i, edge, sign), top)
            while abs(lat - edge) < REACH - 1e-9:
                l1 = lat + side * 2
                h1 = over(i, l1, sign)
                if h1 < FACE_FROM:
                    break
                quad(face, A.at(i, lat, -0.3), A.at(i, l1, -0.3), A.at(i, l1, h1), A.at(i, lat, was))
                lat, was = l1, h1
    runs = [(c, 1, P) for (c, _), P in sorted(lit.items(), key=lambda q: -q[0][1]) if P] + [(stone, 0, face)]
    runs += [(c, 0, parts.get(c) or []) for c in (ASHLAR, ARCH, COPING)]
    return [r for r in runs if r[2]]


def portal(p, i, sign, prof, parts, over, ground):
    """A round tube's portal at ring i (sign: -1 at its start, 1 at its end) into parts {colour: [points]}: the headwall
    round the vault's mouth, the arch's ring, the coping, the rock's face over it up to the hill (over(lat): the ground's
    height over the rails just inside the portal) and the wing walls before it. Its top over the rails (the coping's)."""
    import shapely
    A = p.A
    wall, ring_, cope = (parts.setdefault(c, []) for c in (ASHLAR, ARCH, COPING))
    face = parts.setdefault(STONE, [])
    lo, hi = float(p.lo[i]), float(p.hi[i])
    L0, L1, H = lo - HEAD_SIDE, hi + HEAD_SIDE, float(p.top[i]) + HEAD_OVER
    out = sign * HEAD_OUT

    def lay(dst, poly, along):
        """A polygon in the portal's plane ((offset to the left, height over the rails)) `along` m out, its triangles."""
        for part in shapely.get_parts(poly):
            if part.geom_type != "Polygon" or part.area < 1e-4:
                continue
            # (on 0.1 mm again: the arch's outer edge is a buffer's, its corners the C library's sines, #1618)
            part = shapely.transform(part, lambda c: np.round(c, 4))
            for t in shapely.constrained_delaunay_triangles(part).geoms:
                dst += [A.at(i, lt, h, along) for lt, h in list(t.exterior.coords)[:3]]
    # (on 0.1 mm: the arch is the same to both sides of its middle, so which of a square's two diagonals its triangles take
    # hung on the last bit of a cosine, another on another machine: Vysehrad's portal, #1618)
    opening = shapely.Polygon(np.round(prof, 4))
    opening = opening if opening.is_valid else opening.buffer(0)
    rect = shapely.box(*np.round((L0, -0.3, L1, H), 4))
    arch = opening.buffer(ARCH_RING).intersection(rect)
    lay(wall, rect.difference(arch), out)
    lay(ring_, arch.difference(opening), out)
    # (the vault's reveal from the headwall's face back to the rock's, the arch's stones; the headwall's two ends)
    for (l0, h0), (l1, h1) in zip(prof, prof[1:]):
        quad(ring_, A.at(i, l0, h0, out), A.at(i, l1, h1, out), A.at(i, l1, h1, 0.0), A.at(i, l0, h0, 0.0))
    for lt in (L0, L1):
        quad(wall, A.at(i, lt, -0.3, out), A.at(i, lt, H, out), A.at(i, lt, H, 0.0), A.at(i, lt, -0.3, 0.0))
    # (the coping: a slab COPE m high over the headwall's top, overhanging its face and its ends)
    c0, c1, f, top = L0 - COPE_OVER, L1 + COPE_OVER, out + sign * COPE_OVER, H + COPE
    box(cope, A, i, (c0, c1), (f, 0.0), (H, top))
    # (over the coping the rock's face, up to the hill just inside, every metre across)
    n = max(1, math.ceil(c1 - c0))
    lats = [c0 + (c1 - c0) * k / n for k in range(n + 1)]
    ups = [max(over(lt), top) for lt in lats]
    for (la, ua), (lb, ub) in zip(zip(lats, ups), zip(lats[1:], ups[1:])):
        if max(ua, ub) > top + 0.01:
            quad(face, A.at(i, la, top), A.at(i, lb, top), A.at(i, lb, ub), A.at(i, la, ua))
    wings(p, i, sign, H, wall, cope, ground)
    return top


def box(dst, A, i, lats, alongs, heights):
    """A box's faces at ring i (its two offsets across, its two distances along, its two heights), the bottom left out."""
    (a0, a1), (b0, b1), (h0, h1) = lats, alongs, heights

    def P(lt, al, h):
        return A.at(i, lt, h, al)
    quad(dst, P(a0, b0, h1), P(a1, b0, h1), P(a1, b1, h1), P(a0, b1, h1))
    for al in (b0, b1):
        quad(dst, P(a0, al, h0), P(a1, al, h0), P(a1, al, h1), P(a0, al, h1))
    for lt in (a0, a1):
        quad(dst, P(lt, b0, h0), P(lt, b1, h0), P(lt, b1, h1), P(lt, b0, h1))


def wings(p, i, sign, most, wall, cope, ground):
    """The wing walls on the cut's two sides before ring i's mouth (wing_lines), from the headwall's face out as far as
    the ground beside stands WING_FROM m or more over the rails; each post's top WING_OVER m over that ground, no higher
    than `most` (the headwall's, under its coping). Their faces stand a few cm inside the cut, in front of the ground's own step there."""
    A = p.A
    z0 = float(A.z[i])
    n = max(1, math.ceil((APPROACH - HEAD_OUT) / WING_STEP - 1e-9))
    for side, edge in ((-1.0, float(p.lo[i]) - WING_PAD), (1.0, float(p.hi[i]) + WING_PAD)):
        inner, outer, beside = edge - side * 0.03, edge + side * WING_T, edge + side * (WING_T + 0.5)
        posts = []
        for k in range(n + 1):
            al = sign * (HEAD_OUT + (APPROACH - HEAD_OUT) * k / n)
            x, y, _ = A.at(i, beside, 0.0, al)
            g = float(ground(np.array([x]), np.array([y]))[0]) - z0
            if not math.isfinite(g) or g < WING_FROM:
                break
            posts.append((al, min(most, g + WING_OVER)))
        if len(posts) < 2:
            continue
        for (a0, t0), (a1, t1) in zip(posts, posts[1:]):
            quad(wall, A.at(i, inner, -0.3, a0), A.at(i, inner, -0.3, a1), A.at(i, inner, t1, a1), A.at(i, inner, t0, a0))
            quad(cope, A.at(i, inner, t0, a0), A.at(i, inner, t1, a1), A.at(i, outer, t1, a1), A.at(i, outer, t0, a0))
        a, t = posts[-1]
        quad(wall, A.at(i, inner, -0.3, a), A.at(i, outer, -0.3, a), A.at(i, outer, t, a), A.at(i, inner, t, a))


def tunnels_file(name, graph, tunnels, box, what=None):
    """A tile's file from its tunnels' runs."""
    pts = np.asarray([p for runs in tunnels for _, _, P in runs for p in P], float)
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(float(pts[:, 2].mean()), 2)]
    head = [[len(P), *col, inside] for runs in tunnels for col, inside, P in runs]
    header = {"tile": name, "layer": LAYER, "graph": graph, "o": o, "runs": head, **({"tunnels": what} if what else {})}
    return tile_file.pack(header, (pts - np.asarray(o)).astype("<f4").tobytes())


def facts_of(root=ROOT):
    """The maintainer's facts of the tunnels (data/truth.json `tunnels`): [{at: [x, y], name, shape, source}]."""
    path = os.path.join(root, "data", "truth.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return (json.load(fh).get("tunnels") or {}).get("facts") or []


def survey_levels(dtm):
    """(the survey's underground areas that can be a tunnel's floor, its decks' areas) of data/city.dtm.json."""
    ok = [a for a in dtm.get("areas", []) if len(a.get("r") or []) > 2]
    under = [a for a in ok if (a.get("l") or 0) < 0 and a.get("c") in ("road", "sidewalk", "island", "tram", "paved", "cycle")]
    return under, [a for a in ok if (a.get("l") or 0) > 0]


def city_plans(ground, root=ROOT, log=None, dtm=None, by=None):
    """([Plan] of the city's tunnels with their shapes, what was decided), from the city's files and the ground over them
    (ground(xs, ys) -> heights: the tiles' ground, or IPR's raster; `by`: shaped's). dtm: data/city.dtm.json where the
    caller holds it."""
    def read(name):
        with open(os.path.join(root, "data", f"city.{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    graph, heights, structures = (read(n) for n in ("graph", "heights", "structures"))
    if not structures.get("tunnel_kinds"):
        return [], []
    under, decks = survey_levels(dtm or read("dtm"))
    ps, said = plans(graph, heights, structures, under, decks, log)
    facts = facts_of(root)
    walls = survey_walls(root)
    return [opened(shaped(p, ground, facts, by), facts, walls) for p in ps], said


def survey_walls(root=ROOT):
    """The survey's wall lines at level 0 by box (tools/wall_lines.py source_lines, the city's): what `opened` reads."""
    import place_files
    import wall_lines
    return lambda box: wall_lines.source_lines(place_files.CITY, root=root, box=box)


def lidar_or_none():
    """IPR's raster as a ground (tools/wall_lines.py ipr_lidar), None where raw/ has none."""
    try:
        import wall_lines
        return wall_lines.ipr_lidar()
    except (SystemExit, OSError, ImportError):
        return None


def build(ps, ground, T, E0, N0):
    """{(e, n): [(runs, what)]} of the tunnels, each in the tile its middle lies in, and what each is."""
    out, found = {}, []
    for p in ps:
        runs = tunnel(p, ground)
        mid = p.middle
        key = (math.floor((mid[0] + E0) / T), math.floor((mid[1] + N0) / T))
        w = {**p.what(), "triangles": sum(len(P) for _, _, P in runs) // 3,
             "floor": "survey" if p.floor else "strip", "ground": measure(p, ground)}
        out.setdefault(key, []).append((runs, w))
        found.append(w)
    return out, found


def write(out, graph, index, root=ROOT):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    keep, sizes = set(), []
    for (e, n), tunnels in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = tunnels_file(name, graph, [r for r, _ in tunnels], box, [w for _, w in tunnels])
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": len(tunnels)}
        sizes.append(len(blob))
    tile_file.prune((LAYER,), keep, root, index.get("tiles") or [])    # (a tile with no tunnel now: its old file)
    index.setdefault("layers", {})[LAYER] = {}
    import sources
    index["provenance"] = sources.stamp("tile_tunnels.py", prev=index.get("provenance"), lists={
        "tunnels": sources.single("structures", "osm", sum(len(t) for t in out.values()), "tunnels: the tube, the floor, the portals")})
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def main():
    import tile_objects
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry", action="store_true", help="decide and build, write nothing")
    ap.add_argument("--check", action="store_true", help="fail where the ground lies in a tube or over the rails before a mouth")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as f:
        graph = json.load(f)
    for name in ("heights", "structures"):
        with open(os.path.join(ROOT, "data", f"city.{name}.json"), encoding="utf-8") as f:
            got = json.load(f).get("graph")
        if got != graph["build"]:
            sys.exit(f"data/city.{name}.json is of graph {got}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    if index.get("graph") != graph["build"]:
        sys.exit(f"data/tiles.json is of graph {index.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    ground = tile_objects.CityGround(index)
    T, (E0, N0) = index["tile"], index["origin"]
    print("tunnels: every structure OSM has as a tunnel of its own, and what it is")
    ps, said = city_plans(ground, log=print, by=lidar_or_none())
    out, found = build(ps, ground, T, E0, N0)
    sizes = [] if args.dry else write(out, graph["build"], index)
    print(f"tunnels: {len(said)} structures, {len(found)} tunnels built over {len(out)} tiles "
          f"({sum(1 for d in said if d['is'] != 'tunnel')} underpasses left to their bridges), {sum(sizes) / 1e3:.0f} kB; {time.time() - t0:.1f} s")
    for f in found:
        print(f"  {f.get('name') or 'at (%s, %s)' % tuple(f['at'])}: edges {f['edges']}, {f['m']} m, {f['width']} m wide, {f['shape']} (by the {f['shape_from']}), "
              f"{f['clear']} m clear, {f['source']}, the floor the {f['floor']}'s, the ground {('%.1f' % f['over']) if 'over' in f else '?'} m over, "
              f"{'mouths opening by the %s, %s; ' % tuple(o or 'line across' for o in f['openings']) if 'openings' in f else ''}{f['triangles']} triangles; "
              f"ground in the tube {f['ground']['inside']} m, over the rails before a mouth {f['ground']['outside']} m")
    bad = sum(f["ground"]["inside"] + f["ground"]["outside"] for f in found)
    print(f"tunnels and the ground: {bad:.1f} m where they disagree")
    return 1 if args.check and bad > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
