# SPDX-License-Identifier: AGPL-3.0-or-later
"""Import the Prague Digital Technical Map (DTM, open part: ZPS) along a built line.

DTM Praha open data, "Základní prostorová situace" per city district (městská část), GeoPackage,
CC BY 4.0, data base © IPR Praha / Hlavní město Praha: https://geoportalpraha.cz (DTM kraje - ZPS
Sada 2 = areas, ZPS Sada 3 = 3D boundary lines). Areas are 2D; every vertex gets its height from the
3D boundary lines at the same position (they share vertices), else from the nearest boundary point.
Track-axis import is separate (#20): public DI JVF acquisition and archived DTMP height assessment
are documented in docs/decisions/2026-10-27-track-source.md. This tool imports ZPS surfaces only.

Usage:  python tools/dtm.py --line 22 raw/dtm/<district OPL dir> raw/dtm/<district KR dir> ...
        (pass the unzipped *_ZPS_OPL.gpkg and *_ZPS_KR.gpkg folders of every district on the line)
        python -P -E tools/dtm.py --city     # round every track of the city's graph, once: data/city.dtm.json (#715)
Writes data/lineN.dtm.json: {"attribution", "areas": [{"c": class, "l": level, "r": [[x,y,z]...], "h": [holes],
"k": kerb edges (raised areas)}], "shelters": [shelter footprints filled in the platforms], "footings": [{"l", "r"}:
the footings at a deck, an abutment's foot (at_decks, #996)]}; kerbs: tools/kerbs.py; shelters: tools/zps_shelters.py
"""
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402
import sources  # noqa: E402
import gpkg  # noqa: E402
from dtm_packages import DTM, select_packages  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


CITY = "city"  # the city in a line's place (build's LINE): data/city.dtm.json (#715 step 4)
FOOTING = "footing"  # (the footings' layer, zps_layers.FOOTING: kept apart, not an area)
OWN_REACH = 20.0     # m along an outline to its next corner up at the deck (deck_ends)
PIT, DECK_AT = 1.5, 1.0    # m: a corner this far under that one, the deck's height this near it
PIT_GAP = 10.0       # m along an outline between two corners up at the deck, those between them not on the deck's line
STEEP = 1.0          # m down a m along an outline: corners up at the deck that fall off so at both ends stay (steep_runs)
SEEN_PIT = 0.5       # m: so far under the deck is enough where the surface model is nearer the deck's height (meet_decks)
ON_SIDE, BY_SIDE = 0.05, 1.5  # m: a street's corner this near a deck's side is on it; this near, beside it (meet_decks)
SHARED = 0.5         # m: two streets' corners at one point this near in height are one kerb (meet_decks)
LAND_REACH, LAND_STEP, LAND_CLEAR = 14.0, 2.0, 2.0   # m: the bare ground read round a corner at a deck's end (landing):
# this far from it, every so far, and this far off every deck (nearer, the raster still falls into what the deck spans)
LAND_AT, LAND_GRADE, LAND_POINTS = 0.3, 0.08, 2   # m, and m a m: how near the deck's height it comes, at how many points
STREAM_UNDER, STREAM_CLEAR, STREAM_JOIN = 0.9, 1.0, 2.0  # a stream's piece under a deck (streams_under): the share of it
# there, m under the deck it may stand, and m to the next piece of the stream
FOOTING_REACH = 6.5  # m round a deck: a footing this near is kept (wall_lines.END_IN 5 m in from a deck's end, DECK_EDGE 1.5 out)
BOUNDARY_CELL = 5  # m, candidates checks this cell and its eight neighbours


class OutlineCache:
    """Heights before citywide ground corrections. District borders can share boundary lines."""

    def __init__(self, path, frame, terrain, zgrid, decks=(), surface=None):
        import hashlib
        import city_cache
        import ipr_dtm
        self.store = city_cache.Store(path, ("dtm", "geo", "ipr_dsm", "ipr_dtm", "ipr_pits", "sources", "zps_ground"),
                                      [frame.E0, frame.N0, city_cache.file_hash(terrain),
                                       surface and city_cache.file_hash(surface), ipr_dtm.PILLOW_LZW,
                                       getattr(getattr(ipr_dtm, "Image", None), "__version__", None)])
        # Group 40 x 40 search cells for hashing. Include points from every
        # district and level, including the higher decks that can mask a road.
        blocks = defaultdict(hashlib.sha256)
        for (i, j), points in zgrid.items():
            blocks[i // 40, j // 40].update(repr(points).encode())
        # The decks' outlines from above too, in every block their boxes reach: a corner
        # under a deck of the next district keeps its height (deck_ends).
        size = 40 * BOUNDARY_CELL
        for r in decks:
            body = repr([p[:2] for p in r]).encode()
            xs, ys = [p[0] for p in r], [p[1] for p in r]
            for i in range(int(min(xs) // size), int(max(xs) // size) + 1):
                for j in range(int(min(ys) // size), int(max(ys) // size) + 1):
                    blocks[i, j].update(body)
        self.blocks = {k: v.hexdigest() for k, v in blocks.items()}

    def key(self, batch):
        # A centimetre-rounded exact hit can also be across a cell boundary.
        # Include the adjacent blocks for both exact and nearest-point lookups.
        size = 40 * BOUNDARY_CELL
        touched = {(int(x // size), int(y // size)) for _, _, rings, _ in batch
                   for r in rings for x, y, *_ in r}
        near = {(i + dx, j + dy) for i, j in touched for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        return self.store.key(batch, [(k, self.blocks.get(k)) for k in sorted(near)])


def at_decks(footings, areas, reach=FOOTING_REACH):
    """The level-0 footings (zps_layers.FOOTING, {"l", "r"}) within `reach` of a deck: an area of level 1 and above but
    a roof. Where a deck lands on its abutment the survey has the abutment as such a footing, its outline along the
    street under the deck's end at the street's level and along the deck's end at the deck's: Slánská's road bridge,
    line 9 (-8265, -1440), 339.4-340.8 m and 346.7-346.9 m 2.3 m apart (#996). tools/wall_lines.py deck_lines makes
    its foot a wall line. The others (a gantry's base in a road, #548) stay out."""
    import shapely
    up = [shapely.Polygon([q[:2] for q in a["r"]]) for a in areas
          if a.get("l", 0) >= 1 and a.get("c") != "roof" and len(a.get("r") or []) >= 3]
    up = [g if g.is_valid else shapely.make_valid(g) for g in up]
    if not up or not footings:
        return []
    U = shapely.union_all(up).buffer(reach)
    shapely.prepare(U)
    return [f for f in footings if f["l"] == 0 and len(f["r"]) >= 3 and U.intersects(shapely.Polygon([q[:2] for q in f["r"]]).buffer(0))]
CITY_STEP = 2.0  # m: the city's tracks as points this far apart, as a line's path has them (at 10 m a track crossing a
# corner of a 40 m cell missed it, and 38 areas at the corridor's edge that the lines have)


def landing(p, heights, outline, near_deck, ground):
    """The height, of the deck's `heights` at corner p, that the bare ground of the corner's own `outline` comes up to
    (LAND_AT m, and LAND_GRADE a metre from the corner) at LAND_POINTS points within LAND_REACH m and off the decks
    (`near_deck`: the decks and LAND_CLEAR round them); None where it does not. ground(x, y): the bare earth. The street
    stands at the deck there: its own ground says so past the slope the raster has where the lidar saw no bridge. The
    road over Rokytka by Divadlo pod Palmovkou has all its corners at the abutment's foot, 1.7-3 m down, and so none up
    beside them to go by (#733). A street that passes under the deck never comes up to it."""
    import numpy as np
    import shapely
    q = np.asarray(p, float) + _LAND
    ok = shapely.contains_xy(outline, q[:, 0], q[:, 1]) & ~shapely.contains_xy(near_deck, q[:, 0], q[:, 1])
    if ok.sum() < LAND_POINTS or not heights:
        return None
    g, room = np.asarray(ground(q[ok, 0], q[ok, 1]), float), LAND_AT + LAND_GRADE * np.hypot(*_LAND[ok].T)
    best = None
    for z in heights:
        off = np.abs(g - z)
        with np.errstate(invalid="ignore"):
            n = int((off <= room).sum())
        if n >= LAND_POINTS and (best is None or n > best[0]):
            best = (n, z)
    return None if best is None else best[1]


def _land_grid():
    import numpy as np
    v = np.arange(-LAND_REACH, LAND_REACH + 1e-6, LAND_STEP)
    q = np.array([(x, y) for x in v for y in v])
    return q[np.hypot(*q.T) <= LAND_REACH]


_LAND = _land_grid()


def streams_under(areas):
    """The pieces of a stream under a deck, at the level of the stream they join: {"pieces", "lowered", "joins_none",
    "places": [[x, y, m down]]}, the areas changed in place. The survey cuts the water at a deck's edges, and the piece
    between them (STREAM_UNDER of it under decks) shares its corners with the deck alone: it read the deck's height, and
    the Hostivař brook was drawn across the street and the tracks by Na Groši, 2.5 m over itself (#733). A piece less
    than STREAM_CLEAR under its deck takes the levels of the open pieces that it reaches through the covered ones (each
    STREAM_JOIN m from the next), each by one over the way to it. One that reaches none stays. (The survey draws the
    planters in the deck by Divadlo pod Palmovkou twice, green at the deck's level and water under it: Rokytka's.)"""
    import shapely
    import ties
    def shape(a):
        g = shapely.Polygon([q[:2] for q in a["r"]])
        return g if g.is_valid else shapely.make_valid(g)
    def level(a):
        z = sorted(q[2] for q in a["r"] if q[2] is not None)
        return z[int(len(z) * 0.1)] if z else None
    water = [a for a in areas if a["c"] == "water" and a["l"] == 0 and len(a["r"]) >= 3 and level(a) is not None]
    decks = [a for a in areas if a["l"] >= 1 and a["c"] not in ("roof", "wall") and len(a["r"]) >= 3]
    out = {"pieces": 0, "lowered": 0, "joins_none": 0, "places": []}
    if not water or not decks:
        return out
    W, D = [shape(a) for a in water], [shape(a) for a in decks]
    T, TW = ties.STRtree(D), ties.STRtree(W)
    top = {}   # piece -> the lowest deck over a good part of it; a piece not in it is open
    for i, g in enumerate(W):
        over = [int(k) for k in T.query(g, predicate="intersects")]
        share = {k: D[k].intersection(g).area / g.area for k in over} if g.area else {}
        if share and shapely.union_all([D[k] for k in over]).intersection(g).area >= STREAM_UNDER * g.area:
            z = [sorted(q[2] for q in decks[k]["r"] if q[2] is not None) for k in over if share[k] > 0.3]
            z = [v[len(v) // 2] for v in z if v]
            if z:
                top[i] = min(z)
    out["pieces"] = len(top)
    low = {i for i, z in top.items() if z - level(water[i]) >= STREAM_CLEAR}   # (one at its own level already)
    new = {}
    for i in sorted(set(top) - low):
        way, todo, ends = {i: 0.0}, [i], {}
        while todo:
            todo.sort(key=lambda k: -way[k])
            k = todo.pop()
            for j in (int(v) for v in TW.query(W[k], predicate="dwithin", distance=STREAM_JOIN)):
                d = way[k] + W[k].centroid.distance(W[j].centroid)
                if j == k or d >= way.get(j, math.inf):
                    continue
                way[j] = d
                if j in top and j not in low:
                    todo.append(j)
                else:
                    ends[j] = level(water[j])
        ends = {j: z for j, z in ends.items() if z < level(water[i])}
        if not ends:
            out["joins_none"] += 1
            continue
        f = {j: 1.0 / max(way[j], 0.1) for j in ends}
        new[i] = sum(f[j] * ends[j] for j in ends) / sum(f.values())
    for i, z in new.items():
        a, was = water[i], level(water[i])
        for r in [a["r"]] + (a.get("h") or []):
            for q in r:
                q[2] = round(z, 2)
        out["lowered"] += 1
        c = W[i].centroid
        out["places"].append([round(c.x, 1), round(c.y, 1), round(was - z, 2)])
    return out


def deck_ends(xy, cands, deck, reach=OWN_REACH, under=None, foot=None, land=None):
    """The corners of a ground-level outline that meets a deck's end, up at the deck: [heights] as `cands`, one height a
    corner, `deck` the upper levels' lines' heights at each. Where a bridge lands, the sidewalk beside the road shares its
    corners with the deck over a stream or a street below, and the line of the ground level there is the one at the
    wall's foot: the corner lay 3.5 m under the outline it belongs to, a pit at the bridge's end (Pod Jezerkou over the
    Botic, a player's note fb-20261219-203742, #733; some 600 corners at 170 places of the city). Where the outline,
    within `reach` m either way, comes to a corner over PIT m above it and within DECK_AT of a height the deck's lines
    have there, before one of its own down here, the corner takes that height. A road that runs on under the deck has its
    own corners down there too (Divadelni, #446) and stays, and so does a corner whose side of the outline lies `under`
    the deck, which hides it. A corner whose own ground comes up to the deck goes up whatever lies beside it: `land`, its
    height there (landing). From the corners taken up it goes on to the next ones along the deck: the trams' ground at
    Krejcarek lay at the foot of the 34 m of wall its track climbs to the bridge on, 8 m under the rails. Then the
    corners left down between a corner it took up and the next one up there, at most PIT_GAP m on: the wall's foot a step
    off the deck's line, where the deck has no height of its own (0.9 m beside the same corner at Pod Jezerkou). They go
    up onto the line between the two. A corner at its `foot` stays, and the outline comes down there: the surface model
    sees nothing above it on its side (seen_low). One that would stand alone, over PIT m above the next corner on either
    side, stays too: a peak in the outline, not its edge at the deck."""
    n, out = len(xy), [list(c) for c in cands]
    # (a corner up on the deck's line is at no foot, though the surface model has it at its height too)
    foot = [foot is not None and foot[i] and bool(cands[i]) and not any(abs(v - cands[i][0]) < DECK_AT for v in deck[i])
            for i in range(n)]
    for i in range(n):
        if land is not None and land[i] is not None and cands[i] and not foot[i]:
            out[i] = [land[i]]
    was = None
    while out != was:   # (each turn takes corners up, to one of the deck's heights: it ends)
        was = [list(c) for c in out]
        for i in range(n):
            if not deck[i] or not was[i] or foot[i] or (under is not None and under[i]):
                continue
            for s in (1, -1):
                d, j = 0.0, i
                for _ in range(n - 1):
                    k = (j + s) % n
                    d, j = d + math.dist(xy[j], xy[k]), k
                    if d > reach:
                        break
                    if not was[j]:
                        continue
                    own = was[j][0]
                    z = min(deck[i], key=lambda v: abs(v - own))
                    if own - was[i][0] > PIT and abs(z - own) < DECK_AT:
                        out[i] = [z]
                        break
                    if not deck[j] or foot[j]:
                        break
                if out[i] != was[i]:
                    break
    ends = [list(c) for c in out]
    for i in range(n):
        if ends[i] == cands[i]:
            continue
        top = ends[i][0]
        for s in (1, -1):
            d, j, low = 0.0, i, []
            for _ in range(n - 1):
                k = (j + s) % n
                d, j = d + math.dist(xy[j], xy[k]), k
                if d > PIT_GAP:
                    break
                if not ends[j]:
                    continue
                if top - ends[j][0] > PIT and not foot[j]:
                    low.append((j, d))
                    continue
                if abs(ends[j][0] - top) < DECK_AT:
                    for q, at in low:
                        out[q] = [round(top + (ends[j][0] - top) * at / d, 2)]
                break
    alone = [i for i in range(n) if out[i] != cands[i] and all(out[j] and out[i][0] - out[j][0] > PIT
                                                               for j in (i - 1, (i + 1) % n))]
    for i in alone:
        out[i] = list(cands[i])
    for run in steep_runs(xy, cands, out):
        for i in run:
            out[i] = list(cands[i])
    return out


def steep_runs(xy, cands, out):
    """The runs of corners deck_ends took up whose outline falls off at both ends, over PIT m and steeper than STEEP, to
    its next corners with a height: the side of a strip down beside the deck, under its edge, not the strip's end at the
    deck. Kotorska's walk beside the trams' cutting, 1.5 m wide, had seven corners of its long side 5.4 m up at the road
    over it for 36 m, the rest of it down by the rails (767, -3770, #733)."""
    n = len(out)
    moved = [bool(out[i]) and out[i] != cands[i] for i in range(n)]
    if all(moved) or not any(moved):
        return []
    runs, start = [], next(i for i in range(n) if not moved[i])
    i = start
    for _ in range(n):
        i = (i + 1) % n
        if moved[i] and not moved[i - 1]:
            runs.append([i])
        elif moved[i]:
            runs[-1].append(i)

    def falls(i, s):
        d, j = 0.0, i
        for _ in range(n - 1):
            k = (j + s) % n
            d, j = d + math.dist(xy[j], xy[k]), k
            if out[j]:
                drop = out[i][0] - out[j][0]
                return drop > PIT and drop > STEEP * d
        return False
    return [r for r in runs if falls(r[0], -1) and falls(r[-1], 1)]


STREET = ("road", "sidewalk", "tram", "paved", "parking", "cycle", "island", "median", "platform")


def meet_decks(areas, ground, surface=None):
    """The level-0 streets' corners left down where they share a corner with a deck, up at the deck's height where their
    own ground comes to it (landing, deck_ends): {"corners", "areas"}, the areas changed in place. The same rule as on
    the survey's own heights, once more on the decks as built: at the ramps onto the Wilsonova viaduct by Florenc the
    survey's line along the joint has the heights of the street under it alone, 187 m, and the deck its 192 m from the
    checks of the decks (tools/zps_decks.py). ground(x, y): the bare earth; surface(x, y): the surface model (seen_low).
    With the surface model, where it is nearer the deck's height than the corner's own, so does
    - a corner SEEN_PIT to PIT m down: by Divadlo pod Palmovkou one 1.44 m down sloped 25 m of the square to the deck;
    - one beside a deck, within BY_SIDE m of its side: Krejcárek's road ends 1 m before its bridge's deck, at the joint,
      and had the abutment's foot there, 10-14 m down (3926, 670);
    - one shared, within SHARED m of height, with another street's corner that went up, as much as that one: the strip
      1.5 m wide between that road and its parapet has no ground of its own to go by."""
    import numpy as np
    import shapely
    import ties
    import zps_ground
    def shape(r):
        g = shapely.Polygon([q[:2] for q in r])
        return g if g.is_valid else shapely.make_valid(g)
    up = [a for a in areas if a["l"] >= 1 and a["c"] not in ("roof", "wall") and len(a["r"]) >= 3]
    key = lambda q: (round(q[0], 2), round(q[1], 2))  # noqa: E731
    top = defaultdict(set)
    sides = []
    for a in up:
        for p, q in zip(a["r"], [*a["r"][1:], a["r"][0]]):
            if p[2] is not None:
                top[key(p)].add(p[2])
                if q[2] is not None and p[:2] != q[:2]:
                    sides.append((p, q))
    if not sides:
        return {"corners": 0, "areas": 0}
    # (and at a corner on a deck's side between two of its corners, or beside it: the deck's height at the side's nearest)
    lines = shapely.linestrings([[p[:2], q[:2]] for p, q in sides])
    ends, long = np.array([[p[2], q[2]] for p, q in sides], float), shapely.length(lines)
    tree = ties.STRtree(lines)

    def by_sides(xy):
        """{corner: [(m to a deck's side, the deck's height there), ...]}, the nearest first."""
        at = shapely.points(np.array(xy, float))
        i, k = tree.query(at, predicate="dwithin", distance=BY_SIDE)
        t = shapely.line_locate_point(lines[k], at[i]) / long[k]
        out = defaultdict(list)
        for c, d, z in zip(i.tolist(), shapely.distance(lines[k], at[i]).tolist(), (ends[k, 0] + (ends[k, 1] - ends[k, 0]) * t).tolist()):
            out[c].append((d, round(z, 2)))
        return {c: sorted(v) for c, v in out.items()}
    decks = shapely.union_all([shape(a["r"]) for a in up])
    near_deck = decks.buffer(LAND_CLEAR)
    shapely.prepare(decks)
    shapely.prepare(near_deck)
    rings = []   # (the streets' rings with a corner at a deck: their area, the ring, its corners, the decks' heights there)
    for k, a in enumerate(areas):
        if a["l"] != 0 or a["c"] not in STREET:
            continue
        for r in [a["r"]] + (a.get("h") or []):
            m = len(r) - (len(r) > 1 and r[0][:2] == r[-1][:2])
            by = by_sides([q[:2] for q in r[:m]]) if m >= 3 else {}
            if not by:
                continue
            deck = [top.get(key(q)) or {z for d, z in by.get(i, ()) if d <= ON_SIDE} for i, q in enumerate(r[:m])]
            beside = [by[i][0][1] if i in by and not deck[i] and surface is not None else None for i in range(m)]
            rings.append((k, r, m, deck, beside))
    orig = {id(r): [[] if q[2] is None else [q[2]] for q in r[:m]] for k, r, m, deck, beside in rings}
    went, moved, changed = {}, 0, set()   # went: {a corner that went up: (its height, the new one)}

    def lift(k, r, m, deck, want):
        """One ring's corners up by want(i, its own height, the surface model's beside it): the new height or None."""
        xy = [q[:2] for q in r[:m]]
        cands = [[] if q[2] is None else [q[2]] for q in r[:m]]
        pin = zps_ground.inner_points(np.array(xy, float))[0]
        under = shapely.contains_xy(decks, pin[:, 0], pin[:, 1])
        seen = None if surface is None else np.asarray(surface(pin[:, 0], pin[:, 1]), float)
        land = [None if under[i] or not cands[i] else want(i, cands[i][0], None if seen is None else float(seen[i])) for i in range(m)]
        if not any(z is not None for z in land):
            return 0
        foot = None if seen is None else seen_low(cands, seen)
        n = 0
        for q, was, now in zip(r, cands, deck_ends(xy, cands, deck, under=under, foot=foot, land=land)):
            if now and was and now != was:
                q[2] = round(now[0], 2)
                went.setdefault(key(q), (was[0], q[2]))
                n += 1
        if len(r) > m:
            r[-1][2] = r[0][2]
        if n:
            changed.add(k)
        return n
    nearer = lambda seen, z, own: seen is not None and abs(seen - z) < abs(seen - own)  # noqa: E731
    for k, r, m, deck, beside in rings:
        least = PIT if surface is None else SEEN_PIT
        if not any(q[2] is not None and z - q[2] > least for i, q in enumerate(r[:m]) for z in deck[i] or {beside[i] or -math.inf}):
            continue
        body = shape(r[:m])
        shapely.prepare(body)

        def to_deck(i, own, seen, r=r, deck=deck, beside=beside, body=body):
            zs = sorted(z for z in deck[i] or {beside[i] or -math.inf}
                        if (z - own > PIT and deck[i]) or (z - own > SEEN_PIT and nearer(seen, z, own)))
            return landing(r[i][:2], zs, body, near_deck, ground) if zs else None
        moved += lift(k, r, m, deck, to_deck)
    for _ in range(3 if surface is not None else 0):   # (a strip beside a strip)
        before = moved
        for k, r, m, deck, beside in rings:
            with_it = [went.get(key(q)) if q[2] is not None else None for q in r[:m]]
            if not any(w and abs(q[2] - w[0]) <= SHARED for w, q in zip(with_it, r)):
                continue

            def along(i, own, seen, with_it=with_it):
                w = with_it[i]
                z = round(own + w[1] - w[0], 2) if w and abs(own - w[0]) <= SHARED else None
                return z if z is not None and z - own > SEEN_PIT and nearer(seen, z, own) else None
            moved += lift(k, r, m, deck, along)
        if moved == before:
            break
    # (each pass sees the corners an earlier one took up as up already: the side of a strip under a deck's edge, taken
    # up a few corners a pass, falls off at both ends only against the heights it had, Vltavska's island, (1330, 1168))
    moved, changed = 0, set()
    for k, r, m, deck, beside in rings:
        was, now = orig[id(r)], [[] if q[2] is None else [q[2]] for q in r[:m]]
        for run in steep_runs([q[:2] for q in r[:m]], was, now):
            for i in run:
                r[i][2] = was[i][0]
        if len(r) > m:
            r[-1][2] = r[0][2]
        n = sum(1 for q, w in zip(r[:m], was) if w and q[2] != w[0])
        moved += n
        if n:
            changed.add(k)
    return {"corners": moved, "areas": len(changed)}


def seen_low(cands, surface):
    """Whether the surface model's height beside each corner (tools/ipr_dsm.py, NaN where it has none) is the corner's
    own or under it: it sees a bridge's end and whatever else stands there, so nothing does (the road under Liben's
    bridge, 5 m down)."""
    return [bool(c) and bool(z < c[0] + DECK_AT) for c, z in zip(cands, surface)]


def city_place(root=ROOT):
    """The city in a line's place (#715 step 4): what build() reads of data/lineN.json, for every track of the city's
    graph at once. `path`: the graph's edges as points every CITY_STEP m (the corridor's cells and the OSM boxes are
    taken round them); `green` and `platforms`: the city's (tools/city_osm.py, tools/city_platforms.py); `districts`:
    those the network needs that raw/dtm/ holds, and `missing` those it does not; no `terrain`: where IPR has no
    ground the city reads DMR 5G itself."""
    import glob

    import numpy as np
    import city_osm
    from dtm_di import districts
    from dtm_packages import CORRIDOR, NAME
    import track_graph

    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as fh:
        g = json.load(fh)
    pts = []
    for i in range(len(g["edges"]["a"])):
        p = np.asarray(track_graph.edge_points(g, i), float)[:, :2]
        d = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        s = np.arange(0.0, d[-1] + CITY_STEP, CITY_STEP).clip(max=d[-1])
        pts += np.column_stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])]).round(2).tolist()
    # (the platforms with the timetable's stops bound to them: a shelter is named by its platform's stop,
    # tools/zps_shelters.py; the one thing the survey takes from the timetable)
    import city_platforms
    built, plats = city_platforms.load_joined(root)
    if built != g["build"]:
        sys.exit(f"data/city.platforms.json is of graph {built}, the graph is {g['build']}: tools/city_platforms.py first")
    have = {m.group(1) for p in glob.glob(os.path.join(root, "raw", "dtm", "**", "*"), recursive=True)
            for m in [NAME.search(os.path.basename(p))] if m}
    # (the districts round the graph's tracks, not round the built lines' paths: a rebuild writes data/lineN.json after
    # the city's steps, and their keys held those files, so a second rebuild ran them again, #1208)
    from shapely.geometry import MultiLineString
    tracks = MultiLineString([np.asarray(track_graph.edge_points(g, i), float)[:, :2] for i in range(len(g["edges"]["a"]))])
    import city_tiles
    import geo
    import shapely
    boxes = [geo.tile_box(*c) for c in city_tiles.extra(root)]
    extra = None
    if boxes:
        from city_ground import BLOCK_MARGIN
        extra = shapely.union_all([shapely.box(*b).buffer(BLOCK_MARGIN, join_style="mitre") for b in boxes])
    need = [d["code"] for d in districts((), CORRIDOR, network=True, paths={"graph": tracks}, extra=extra)]
    # (the roads: the decks invented under them and aligned along them, tools/zps_decks.py, as a line's, #1018)
    return {"line": CITY, "graph": g["build"], "path": pts, "green": city_osm.city_green(root), "extra": boxes,
            "roads": city_osm.city_roads(root)[1],
            "platforms": plats, "districts": [c for c in need if c in have],
            "missing": [c for c in need if c not in have]}


def build(LINE, SOURCES=(), root=ROOT, place=None):
    """The survey's areas along line LINE (its data/lineN.json under `root`) from the packages SOURCES (the unzipped
    OPL and KR folders; none: the snapshot's, dtm_packages.select_packages), with their heights, kerbs, decks and
    shelters: written to data/lineN.dtm.json under `root` and returned. The steps in order, each printing what it
    did; a survey layer neither a class nor left out on purpose stops it (zps_layers.classify).
    With `place` (city_place) the city stands in the line's place: the survey round every track of the graph, once,
    written to data/city.dtm.json; it writes no review set (the lines' sets hold their places until the lines go)."""
    # area classes by the DTM object type code at the start of the layer name; a layer neither a class nor left out on
    # purpose stops the build (tools/zps_layers.py, #703)
    import zps_layers  # noqa: E402

    if place is not None:
        line = place
    else:
        with open(os.path.join(root, "data", f"line{LINE}.json"), encoding="utf-8") as fh:
            line = json.load(fh)
    from geo import Frame  # noqa: E402
    F = Frame()  # the city frame: the one conversion (tools/geo.py)

    # lidar ground (DMR 5G grid of the line): a ground-level street corner far below it is a mislabelled
    # underground line (e.g. a floor 20 m under Náměstí Míru tagged as level 0)
    _T = line.get("terrain") or {"data": "", "base": 0.0, "scale": 1.0}  # (the city has no grid: DMR 5G itself, below)
    _raw = __import__("array").array("h", __import__("base64").b64decode(_T["data"]))
    LIDAR = [_T["base"] + v * _T["scale"] for v in _raw]
    n_older = 0  # (the city: how often DMR 5G stood in where IPR has no ground)
    import dmr5g  # noqa: E402
    _dem = dmr5g.Tiles(directory=os.path.join(root, "raw", "dem"))


    def lidar(x, y):
        if not LIDAR:
            nonlocal n_older
            n_older += 1
            import numpy as _np
            v = float(_dem.sample(_np.asarray([x + F.E0]), _np.asarray([y + F.N0]))[0])
            if not math.isfinite(v):
                sys.exit(f"the survey at ({x:.1f}, {y:.1f}): neither IPR nor DMR 5G has ground there")
            return v
        fx, fy = (x - _T["x0"]) / _T["dx"], (y - _T["y0"]) / _T["dy"]
        ix = min(max(int(math.floor(fx)), 0), _T["nx"] - 2)
        iy = min(max(int(math.floor(fy)), 0), _T["ny"] - 2)
        tx, ty = min(max(fx - ix, 0), 1), min(max(fy - iy, 0), 1)
        a, b = LIDAR[iy * _T["nx"] + ix], LIDAR[iy * _T["nx"] + ix + 1]
        c, d = LIDAR[(iy + 1) * _T["nx"] + ix], LIDAR[(iy + 1) * _T["nx"] + ix + 1]
        return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


    def local(x, y):
        # the survey is native S-JTSK: the city frame is a shift of it
        return (x - F.E0, y - F.N0)


    # corridor test on a 40 m grid of route points (ours and the opposite direction)
    cells = set()
    extra = []
    if line.get("extra") and place is not None:
        from city_ground import BLOCK_MARGIN
        for x0, y0, x1, y1 in line["extra"]:
            x0, y0, x1, y1 = x0 - BLOCK_MARGIN, y0 - BLOCK_MARGIN, x1 + BLOCK_MARGIN, y1 + BLOCK_MARGIN
            extra.extend([(x0, y0), (x1, y1)])
            cells.update((i, j) for i in range(math.floor(x0 / 40), math.floor(x1 / 40) + 1)
                         for j in range(math.floor(y0 / 40), math.floor(y1 / 40) + 1))
    rail_cells = set()
    for p in line["path"] + line.get("pathBack", []):
        for dx in (-2, -1, 0, 1, 2):
            for dy in (-2, -1, 0, 1, 2):
                rail_cells.add((int(p[0] // 40) + dx, int(p[1] // 40) + dy))
    cells.update(rail_cells)


    def reaches(loc, grid):
        def inside(q):
            return (int(q[0] // 40), int(q[1] // 40)) in grid
        return any(map(inside, loc[::max(1, len(loc) // 50)])) or any(map(inside, loc))


    def walk(geom):
        t, c = geom
        if t == "Polygon":
            yield c
        elif t == "MultiPolygon":
            for part in c:
                yield from walk(part)


    areas, n_z, n_near, n_none, dropped = [], 0, 0, 0, 0
    # heights: every vertex of the 3D boundary lines of all districts (areas along a district border
    # take heights from the neighbour's lines too), keyed by its S-JTSK position (1 cm)
    zkey = defaultdict(set)  # several heights where lines of two levels share a 2D position (wall top/foot)
    zgrid = defaultdict(list)
    wall_lines = []  # the survey's walls and terrain edges (tools/kerbs.py: an edge along one is not a kerb)
    WALLS = ("Hranice_zdi", "Zeď", "Terénní_hrana")
    packages = (select_packages(root, sources=SOURCES) if SOURCES
                else select_packages(root, districts=line["districts"] if place is not None else DTM[LINE]))
    if place is not None and place.get("missing"):
        print(f"districts the network needs that raw/dtm/ does not hold: {', '.join(place['missing'])}: no survey there")


    def read_lines(keep):
        """The 3D lines' heights (zkey, zgrid) and the walls (wall_lines), of the lines keep() lets through (gpkg.features)."""
        for package in packages:
            started = time.perf_counter()
            kr = package.kr
            print(f"district: {package.district}, month {package.date}")
            for t, info in gpkg.layers(kr).items():
                wall = t.split("#")[-1].split("_", 1)[-1].startswith(WALLS)
                if info["type"] not in ("LINESTRING", "MULTILINESTRING") or ("Hranice" not in t and not wall):
                    continue
                for f in gpkg.features(kr, t, keep=keep):
                    g = f["geom"]
                    if not g:
                        continue
                    parts = [g[1]] if g[0] == "LineString" else [p[1] for p in g[1]]
                    lvl = f.get("UrovenUmisteniObjektuZPS") or 0
                    if wall:
                        wall_lines.extend([local(x, y) for x, y, _ in pts] for pts in parts if len(pts) > 1)
                    if "Hranice" not in t:
                        continue
                    for pts in parts:
                        for x, y, z in pts:
                            if z:
                                zkey[(round(x, 2), round(y, 2))].add((z, lvl))
                                zgrid[(int(x // BOUNDARY_CELL), int(y // BOUNDARY_CELL))].append((x, y, z, lvl))
            if place is not None:
                print(f"  boundary lines of {package.district} in {time.perf_counter() - started:.2f} s")

    def candidates(x, y, level):
        """Possible heights of a polygon vertex: the 3D line vertices at the same position, else
        the boundary points within 2.5 m (the nearest and any within 0.5 m more). Lines of the area's
        own level win: a ground-level street must not take the height of a metro vestibule or a deck
        outline that shares the position in 2D, and a bridge deck must not take the heights of the road
        under it (on the Modřany estakáda that made a slab sloping from the deck down into the
        underpass): only lines of the area's own level are used."""
        strict = True
        nonlocal n_z, n_near, n_none
        zs = zkey.get((round(x, 2), round(y, 2)))
        if zs:
            n_z += 1
            own = {z for z, lv in zs if lv == level}
            if own or not strict:
                return sorted(own or {z for z, _ in zs})
        near = []
        for i in range(int(x // BOUNDARY_CELL) - 1, int(x // BOUNDARY_CELL) + 2):
            for j in range(int(y // BOUNDARY_CELL) - 1, int(y // BOUNDARY_CELL) + 2):
                for px, py, pz, lv in zgrid.get((i, j), ()):
                    d = math.hypot(px - x, py - y)
                    if d < 2.5:
                        near.append((d, pz, lv))
        own = [n for n in near if n[2] == level] or ([] if strict else near)
        if not own:
            n_none += 1
            return []
        n_near += 1
        d0 = min(n[0] for n in own)
        return sorted({n[1] for n in own if n[0] <= d0 + 0.5})

    def ring_heights(cands):
        """One height per vertex: where lines of two levels meet in 2D (the top and the foot of a
        wall), take the candidate that continues from the neighbouring vertex, walking the ring
        from a vertex with a single candidate."""
        n = len(cands)
        out = [None] * n
        start = next((i for i, c in enumerate(cands) if len(c) == 1), None)
        if start is None:
            start = next((i for i, c in enumerate(cands) if c), None)
            if start is None:
                return out
            c = cands[start]
            out[start] = c[len(c) // 2]
        else:
            out[start] = cands[start][0]
        prev = out[start]
        for k in range(1, n):
            i = (start + k) % n
            c = cands[i]
            if c:
                out[i] = min(c, key=lambda z: abs(z - prev))
                prev = out[i]
        return out


    def fill_along(r, zs):
        """Vertices without a height: linear along the ring between the known neighbours."""
        n = len(zs)
        known = [i for i, z in enumerate(zs) if z is not None]
        if not known or len(known) == n:
            return zs
        dist = [0.0]
        for (x0, y0, *_), (x1, y1, *_) in zip(r, r[1:] + r[:1]):
            dist.append(dist[-1] + math.hypot(x1 - x0, y1 - y0))
        total = dist[-1]
        out = list(zs)
        for k, i in enumerate(known):
            j = known[(k + 1) % len(known)]
            gap = (j - i) % n or n
            if gap == 1:
                continue
            span = (dist[j] - dist[i]) % total if total else 0
            for m in range(1, gap):
                v = (i + m) % n
                u = ((dist[v] - dist[i]) % total) / span if span else 0
                out[v] = zs[i] + (zs[j] - zs[i]) * u
        return out


    # surfaces driven or walked on: they never jump a metre between nearby outline points (a kerb is a
    # few cm, a ramp a slope; stairs and walls are their own classes)
    SMOOTH = {"road", "tram", "parking", "cycle", "sidewalk", "island", "median", "platform", "paved"}
    n_spikes = defaultdict(int)
    n_stray = defaultdict(int)
    import numpy as np  # noqa: E402
    from ipr_dtm import IprDtm  # noqa: E402
    import zps_ground  # noqa: E402
    # (the IPR 1 m terrain: the ground level's reference, the spikes' judge, the kerbs' reference below; as it is: the
    # pits' fills are built from this step's areas, tools/ipr_pits.py)
    _ipr = IprDtm(fills=None)
    # (and its surface model, where the snapshot's copy is: what stands at a bridge's end, deck_ends, and the decks below)
    from ipr_dsm import IprDsm  # noqa: E402
    try:
        _dsm = IprDsm()
    except SystemExit:
        _dsm = None


    def terrain(x, y):
        """The bare earth at a survey (S-JTSK) position, or None outside the terrain."""
        v = float(_ipr.sample(x, y))
        return v if math.isfinite(v) else None


    def despike(r, zs, cls):
        """Outline points of a smooth surface more than 1 m off the median of their neighbours (3 each
        side), steeper than 1:5 to the nearest neighbour, and further from the terrain than that median
        take the height along the ring instead. Where an outline follows a retaining wall the source gives
        its vertices the wall's top and foot by turns (beside the tram embankment at Belárie, line 17:
        195.8 / 199.7 / 196.8 / 200.3 m, the terrain ~198.5, #147). On a steady slope the median is the
        point's own height, so hills stay; an outline that really runs on two levels (a riverside walk
        under the street wall, Novoměstská náplavka) keeps the points the terrain confirms."""
        n = len(zs)
        if cls not in SMOOTH or n < 7:
            return zs
        xy = [(x, y) for x, y, *_ in r]
        bad = []
        for i, z in enumerate(zs):
            if z is None:
                continue
            w = sorted(zs[(i + k) % n] for k in (-3, -2, -1, 1, 2, 3) if zs[(i + k) % n] is not None)
            if len(w) < 4:
                continue
            m = (w[len(w) // 2 - 1] + w[len(w) // 2]) / 2
            near = min(math.dist(xy[i], xy[(i - 1) % n]), math.dist(xy[i], xy[(i + 1) % n]))
            if abs(z - m) > max(1.0, 0.2 * near):
                g = terrain(*xy[i])
                if g is not None and abs(m - g) < abs(z - g):
                    bad.append(i)
        if len(bad) > 0.4 * n:
            return zs  # (most of the ring disagrees: no trend to trust)
        # (a single point the survey has wrong, its neighbours on the lidar's ground and no step in it there:
        # zps_ground.stray_points, #548)
        stray = [i for i in zps_ground.stray_points(xy, zs, lambda x, y: _ipr.sample(np.asarray(x, float), np.asarray(y, float))) if i not in bad]
        n_stray[cls] += len(stray)
        bad += stray
        if not bad:
            return zs
        n_spikes[cls] += len(bad) - len(stray)
        out = list(zs)
        for i in bad:
            out[i] = None
        return fill_along(r, out)


    DECK_OVER = 2.0  # m over a ground-level area's own ground: a deck's height on a shared line, not a kerb or a step
    n_deck = n_ends = 0


    def ground_refs(r):
        """IPR's ground 1 m inside the area from each vertex of a ring (S-JTSK), the line's coarse grid where IPR has none.
        Not the coarse grid first: under Divadelní's deck it reads the deck (192.99 m, DMR 5G), which threw out the road
        5 m below it and the area with it (#446)."""
        xy = np.array([q[:2] for q in r], float)
        closed = len(xy) > 1 and (xy[0] == xy[-1]).all()
        body = xy[:-1] if closed else xy
        pin = zps_ground.inner_points(body)[0] if len(body) >= 3 else body
        g = np.asarray(_ipr.sample(pin[:, 0], pin[:, 1]), float)
        out = [float(z) if math.isfinite(z) else lidar(*local(x, y)) for z, (x, y) in zip(g, body)]
        return out + out[:1] if closed else out


    def ring(r, level, cls=None):
        """Local coordinates and heights of a ring, and how many vertices had no surveyed height."""
        loc = [local(x, y) for x, y, *_ in r]
        cands = [candidates(x, y, level) for x, y, *_ in r]
        if level == 0:
            ref = ground_refs(r)
            # (and nothing at ground level stands 8 m above the bare earth: source typos, a corner at
            # 298.9 m for 198.9 m beside the Modřany estakáda, a group of streets ~75 m too high)
            cands = [[z for z in c if g - 5 < z < g + 8] for c, g in zip(cands, ref)]
        if level == 0 and cls not in zps_ground.NOT_GROUND:  # (a wall's or a stair's outline has its top and foot by design)
            # a ground-level outline that shares its lines with a deck carries the deck's heights with them: under Divadelní's
            # deck the road's outline reads 193.2-193.3 m at 11 of its 16 corners, 5.3 m over its floor (IPR 187.95), and the
            # floor's 187.6-187.8 at the rest (#446). A height a line of an upper level has at the same place, over DECK_OVER
            # above the area's own ground, is the deck's; a corner left with none takes that ground.
            nonlocal n_deck
            deck = [{z for z, lv in zkey.get((round(x, 2), round(y, 2)), ()) if lv >= 1} for x, y, *_ in r]
            kept = [[z for z in c if not (z > g + DECK_OVER and z in dz)] for c, g, dz in zip(cands, ref, deck)]
            n_deck += sum(1 for c, k in zip(cands, kept) if c and not k)
            cands = [k if k or not c else [round(g, 2)] for c, k, g in zip(cands, kept, ref)]
            # where lines share the place (a wall's top and foot), the height at the area's own ground
            cands = [[min(c, key=lambda z: abs(z - g))] if len(c) > 1 else c for c, g in zip(cands, ref)]
            nonlocal n_ends
            m = len(r) - (len(r) > 1 and r[0][:2] == r[-1][:2])
            under = foot = land = None
            if decks is not None and m >= 3 and any(deck[:m]):
                pin = zps_ground.inner_points(np.array([p[:2] for p in r[:m]], float))[0]
                under = shapely.contains_xy(decks, pin[:, 0], pin[:, 1])
                foot = None if _dsm is None else seen_low(cands[:m], _dsm.sample(pin[:, 0], pin[:, 1]))
                low = [i for i in range(m) if deck[i] and cands[i] and not under[i] and max(deck[i]) - cands[i][0] > PIT]
                if low:
                    body = shapely.Polygon([p[:2] for p in r[:m]])
                    body = body if body.is_valid else shapely.make_valid(body)
                    shapely.prepare(body)
                    land = [None] * m
                    for i in low:
                        land[i] = landing(r[i][:2], sorted(z for z in deck[i] if z - cands[i][0] > PIT), body, near_deck, _ipr.sample)
            ends = deck_ends([p[:2] for p in r[:m]], cands[:m], deck[:m], under=under, foot=foot, land=land)
            n_ends += sum(1 for a, b in zip(cands, ends) if a != b)
            cands = ends + ends[:len(cands) - m]
        zs = ring_heights(cands)
        missing = sum(1 for z in zs if z is None)
        zs = fill_along(r, zs)
        closed = len(r) > 1 and r[0][:2] == r[-1][:2]
        if closed:
            zs = despike(r[:-1], zs[:-1], cls)
            zs = zs + [zs[0]]
        else:
            zs = despike(r, zs, cls)
        out = []
        for (lx, ly), z in zip(loc, zs):
            out.append([round(lx, 2), round(ly, 2), None if z is None else round(z, 2)])
        if len(out) > 1 and out[0][:2] == out[-1][:2]:
            out.pop()
        return out, missing


    seen_areas, n_copies = set(), 0  # (an area on a district border is in both districts' packages, #316)
    # the corridor's areas first (only those whose box reaches a corridor cell are decoded), then the 3D lines and walls whose
    # boxes reach theirs (a vertex's heights come from lines within 10 m of it, the kerbs' walls lie within 3 m of an
    # outline): the 1.9 million lines of line 17's districts decoded and put in the grids were most of its reading (#517)
    batches = []
    corridor = gpkg.near(cells, 40, (F.E0, F.N0))
    for package in packages:
        started = time.perf_counter()
        found = []
        opl = package.opl
        for t in gpkg.layers(opl):
            try:
                cls = zps_layers.classify(t)
            except ValueError as e:
                sys.exit(f"{package.district}: {e}")
            if not cls and zps_layers.code(t) == zps_layers.FOOTING:
                cls = FOOTING  # (no area of the world: an abutment's foot where it lies at a deck, #996)
            if not cls:
                continue
            for f in gpkg.features(opl, t, keep=corridor):
                if not f["geom"]:
                    continue
                for rings in walk(f["geom"]):
                    outer = rings[0]
                    loc = [local(x, y) for x, y, *_ in outer]
                    if not reaches(loc, cells):
                        continue
                    level = f.get("UrovenUmisteniObjektuZPS") or 0
                    same = (cls, level, tuple((p[0], p[1]) for p in outer))
                    if same in seen_areas:
                        n_copies += 1
                        continue
                    seen_areas.add(same)
                    found.append((cls, level, rings, bool(extra) and not reaches(loc, rail_cells)))
        if found:
            batches.append(found)
        if place is not None:
            print(f"  areas of {package.district} in {time.perf_counter() - started:.2f} s")
    read_lines(gpkg.near_boxes([(min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r))
                                for batch in batches for _, _, rings, _ in batch for r in rings if r], 5))
    import shapely
    # (the decks from above, for the corners of the ground that lie under one: deck_ends)
    deck_rings = [rings[0] for batch in batches for cls, level, rings, _ in batch
                  if level >= 1 and cls not in ("roof", FOOTING) and len(rings[0]) >= 4]
    decks = [shapely.Polygon([p[:2] for p in r]) for r in deck_rings]
    decks = shapely.union_all([g if g.is_valid else shapely.make_valid(g) for g in decks]) if decks else None
    near_deck = None
    if decks is not None:
        near_deck = decks.buffer(LAND_CLEAR)
        shapely.prepare(decks)
        shapely.prepare(near_deck)
    footings = []
    started = time.perf_counter()

    def add_area(cls, level, rings, added):
        nonlocal dropped
        outer = rings[0]
        if cls == FOOTING:  # (its outline's heights as a wall's: its top and its foot by design)
            r0, miss = ring(outer, level, "wall") if level == 0 else ([], 0)
            if r0 and miss / len(r0) <= 0.3:
                footings.append({"l": level, "r": r0})
            return
        r0, miss = ring(outer, level, cls)
        if miss / max(1, len(r0)) > 0.3:
            dropped += 1
            return  # mostly unknown heights: would be a flat sheet at a guessed level
        a = {"c": cls, "l": level, "r": r0}
        if added:
            a["_extra"] = True  # keep through median removal and deck splits, consumed before kerbs
        holes = [ring(h, level, cls)[0] for h in rings[1:] if len(h) > 3]
        if holes:
            a["h"] = holes
        areas.append(a)

    cache = None
    if place is not None and not LIDAR and hasattr(_ipr, "f"):
        import city_cache
        path = city_cache.directory("survey-outlines")
        if path:
            cache = OutlineCache(path, F, _ipr.f.name, zgrid, deck_rings, _dsm and _dsm.f.name)
    totals, spikes, stray = Counter(), Counter(), Counter()
    reused = 0
    for batch in batches:
        key = cache.key(batch) if cache else None
        body = cache.store.get(key) if cache else None
        if body is not None:
            part, feet, counts, ns, nt = json.loads(body)
            areas.extend(part)
            footings.extend(feet)
            reused += 1
        else:
            start, foot, older = len(areas), len(footings), n_older
            n_z = n_near = n_none = dropped = n_deck = n_ends = 0
            n_spikes, n_stray = defaultdict(int), defaultdict(int)
            for entry in batch:
                add_area(*entry)
            ns, nt = n_spikes, n_stray
            counts = dict(exact=n_z, near=n_near, missing=n_none, dropped=dropped, deck=n_deck, ends=n_ends)
            # DMR 5G is a fallback outside IPR. Never cache a district that needed it.
            if cache and older == n_older:
                record = [areas[start:], footings[foot:], counts, ns, nt]
                cache.store.put(key, json.dumps(record, separators=(",", ":")).encode())
        totals.update(counts)
        spikes.update(ns)
        stray.update(nt)
    n_z, n_near, n_none = totals["exact"], totals["near"], totals["missing"]
    dropped, n_deck, n_ends, n_spikes, n_stray = totals["dropped"], totals["deck"], totals["ends"], spikes, stray
    if cache:
        print(f"  reused {reused} of {len(batches)} districts' outline heights")
    del batches, cache
    zgrid.clear()
    zkey.clear()

    if place is not None:
        print(f"heights along the outlines in {time.perf_counter() - started:.2f} s")

    # (a stream's pieces under a deck, on the stream they join: streams_under, #733)
    wet = streams_under(areas)
    print(f"streams under decks: {wet['pieces']} pieces, {wet['lowered']} at their deck's height now at their stream's "
          f"{wet['places']}, {wet['joins_none']} that join none stay")

    # the medians: a tram reservation mapped twice stays tram, the others are grass or paved (tools/zps_medians.py, #555);
    # before anything keys the areas by index
    import zps_medians  # noqa: E402
    print("medians:", zps_medians.sort(areas, line.get("green") or []))

    # the survey's ground level against the lidar: an area steadily off IPR moves where the rails or DMR 5G confirm IPR,
    # stays where they confirm the survey, and waits for the maintainer's review where neither does (tools/zps_ground.py, #446)
    import zps_decks  # noqa: E402
    _truth_path = os.path.join(root, "data", "truth.json")
    _facts = json.load(open(_truth_path, encoding="utf-8")) if os.path.exists(_truth_path) else {}
    _osm_cover, _changing, _buildings, _under_ways = [], [], [], []
    try:
        import osm_local
        if osm_local.available():
            _pts = line["path"] + line.get("pathBack", []) + extra
            buildings = {} if place is not None else None
            _osm_cover = zps_ground.osm_covers(osm_local.ways(zps_ground.is_cover, bbox=F.bbox(_pts, 150)), F, buildings)
            _changing = zps_ground.osm_covers(osm_local.ways(zps_ground.is_changing, bbox=F.bbox(_pts, 150)), F)
            _buildings = zps_ground.osm_covers(osm_local.ways(lambda t: "building" in t, bbox=F.bbox(_pts, 220)), F, buildings)
            del buildings
            _under_ways = osm_local.ways(zps_decks.is_under, bbox=F.bbox(_pts, 150))
    except ImportError:
        pass
    if not _osm_cover:
        print("survey ground: no OSM covers read (no extract, or no pyosmium): only the survey's upper levels cover")
    def _older(E, N):
        try:
            return _dem.sample(E, N)
        except (OSError, ValueError, SystemExit) as e:  # (a tile not in the snapshot: the area goes to review)
            print(f"survey ground: DMR 5G missing ({e})")
            return np.full(len(E), np.nan)


    try:  # (DI's and DTMP's surveyed tracks from raw/: without them the rails decide nothing, and the build says so)
        from dtmp_tracks import archive_data, di_data
        _rails = zps_ground.rail_points(di_data()[1] + archive_data()[2])
    except (ImportError, OSError) as e:
        print(f"survey ground: no surveyed rails ({e}): only DMR 5G decides")
        _rails = zps_ground.rail_points([])
    _ground_states = {}  # each answer's state against what the sources decide without it, by its index (#670)
    _ground_facts = _facts.get("surveyGround", {}).get("places", [])
    ground_verdicts = zps_ground.judge(areas, lambda E, N: _ipr.sample(E, N), _older, zps_ground.cover_union(areas, _osm_cover),
                                       _rails, F, _ground_facts,
                                       zps_ground.cover_union([], _changing), _facts.get("surveyGround", {}).get("heldRule"),
                                       zps_ground.cover_union([], _buildings), _ground_states)
    # stated: the answers on this line's areas; an answer of this line whose point lies in none of them, changed
    ground_facts = [{"id": sources.fact_id("surveyGround", f), "state": _ground_states[k][0], "verdict": f["verdict"],
                     "sources": _ground_states[k][1], "by": _ground_states[k][2]} if k in _ground_states else
                    {"id": sources.fact_id("surveyGround", f), "state": "changed", "verdict": f["verdict"], "sources": None}
                    for k, f in enumerate(_ground_facts)
                    if k in _ground_states or place is not None or str(f.get("line")) == str(LINE)]
    ground_moved = zps_ground.apply(areas, ground_verdicts)
    ground_report = zps_ground.summary(ground_verdicts, ground_moved)
    print("survey ground:", ground_report["areas"], ground_report["m2"], f"{ground_moved} vertices moved")
    _review = zps_ground.review_set(LINE, ground_verdicts)
    _review_path = os.path.join(root, "reports", "review", f"survey-ground-{LINE}.json")
    if place is not None:
        print(f"survey ground: {len((_review or {}).get('findings', []))} areas held for review (no set written for the city)")
    elif _review:
        with replacing(_review_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(_review, fh, ensure_ascii=False, indent=1)
    elif os.path.exists(_review_path):
        os.remove(_review_path)  # (nothing held any more: the set is this build's own)

    # the decks (level 1 and up): heights checked against the structure that carries them, flat over the way under them,
    # and their thickness (tools/zps_decks.py, #445)
    from mosty3d import Bridges  # noqa: E402
    _city_ground = lambda x, y: _ipr.sample(np.asarray(x, float) + F.E0, np.asarray(y, float) + F.N0)  # noqa: E731
    _model = zps_decks.Model(Bridges())
    if _model.tree is None:
        print("decks: no Mosty 3D models (raw/geoportal/mosty3d): only the surveyed rails check the decks")
    _ramps_before = zps_decks.ramps(areas, _city_ground)
    # (IPR's surface model where neither a model nor the rails are, under no building, roof or tree's crown, #1018)
    _surface = None
    if _dsm is None:
        print("decks: no surface model (raw/ipr-dsm): only the models and the rails check the decks")
    else:
        _lifted = [a for a in areas if a["l"] >= 1 and len(a["r"]) >= 3]
        if _lifted:
            _xy = np.array([q[:2] for a in _lifted for q in a["r"]], float)
            _box = (*(_xy.min(0) - zps_decks.CROWN - 5), *(_xy.max(0) + zps_decks.CROWN + 5))
            _roofs = [shapely.Polygon(np.asarray(a["r"], float)[:, :2]).buffer(0) for a in areas
                      if a["c"] == "roof" and len(a["r"]) >= 3]
            _crowns = tree_crowns(root, F, _box)
            mask = list(_buildings) + _roofs + _crowns
            _surface = zps_decks.Surface(_dsm, F, cover=zps_ground.Covers(mask) if place is not None else shapely.union_all(mask),
                                         ground=_city_ground)
            print(f"decks: the surface model under {len(_crowns)} tree crowns, {len(_buildings)} buildings and "
                  f"{len(_roofs)} roofs masked")
    deck_checked = zps_decks.check(areas, _model, zps_decks.Rails(_rails, _city_ground), _surface)
    deck_checked["split"] = zps_decks.split(areas, _model, deck_checked["checked"])
    deck_checked["storeys"] = zps_decks.storeys(areas, _city_ground, deck_checked["checked"], _surface)
    deck_checked["lifted"] = zps_decks.lift(areas, _surface, _city_ground)
    deck_checked["invented"] = zps_decks.invent(areas, line.get("roads") or [], _surface, _city_ground)
    # (the decks are laid to their ways after the rails are solved: tools/deck_fit.py, #1018)
    deck_opens = zps_decks.openings(_under_ways, areas, F)
    deck_flat = zps_decks.flatten(areas, deck_opens, _city_ground, deck_checked["checked"])
    deck_report = zps_decks.summary(deck_checked, deck_flat, zps_decks.ramps(areas, _city_ground),
                                    zps_decks.thickness(areas, _model, deck_flat))
    for _h in deck_report["heldAreas"] + deck_report["storeys"].get("heldAreas", []):
        _h["lat"], _h["lon"] = (round(float(v), 6) for v in F.ll(_h.pop("x"), _h.pop("y")))
    print("decks:", deck_report["vertices"], f"vertices moved; {deck_report['held']} vertices held under a structure their",
          f"deck is not on ({len(deck_report['heldAreas'])} areas); {deck_report['over']} over their structure;",
          f"ramps {_ramps_before} -> {deck_report['ramps']}; decks by thickness {deck_report['decks']};",
          f"split over decks of several levels {deck_report['split']}; runs of an outline on another storey "
          f"{ {k: v for k, v in deck_report['storeys'].items() if k != 'heldAreas'} }; invented where a car road runs on a "
          f"structure the survey does not draw {deck_report['invented']}")
    for _o in deck_report["openings"]:
        print(f"  opening: way {_o['way']} {_o['name'] or ''}: {_o.get('sagging', 0)} vertices on the deck's plane, gap",
              f"{_o.get('gap')} m, maxheight {_o['maxheight']}, deck {_o.get('t')} m ({_o.get('src')}), clearance {_o.get('clearance')} m",
              "(SHORT)" if zps_decks.is_short(_o) else "")

    # the ground level under the decks: in an opening whose floor IPR shows, the streets take IPR's ground; and the classes
    # with heights only on their outline take the lidar inside where they lie on IPR's ground (tools/zps_inside.py, #444)
    import zps_inside  # noqa: E402
    under_report = zps_inside.under_decks(areas, deck_opens, deck_flat, _city_ground)
    inside_report = zps_inside.inside(areas, ground_verdicts, _city_ground, zps_ground.cover_union(areas, _osm_cover))
    print("under decks:", under_report)
    print("lidar inside:", inside_report["classes"], "their sheet fits:", inside_report["fit"], "kept their sheet:",
          inside_report["kept"])

    # the street outlines where the survey alone sets a vertex off and the lidar beside it runs smooth (tools/zps_outline.py,
    # #470); before the kerbs, which read the outline's heights
    import zps_outline  # noqa: E402
    outline_report = zps_outline.correct(
        areas, _city_ground, [i for i, v in ground_verdicts.items() if v.get("verdict") in zps_outline.HELD],
        zps_ground.cover_union(areas, _osm_cover))
    print("street outlines:", outline_report["places"], "places moved", outline_report["vertices"], outline_report["sizes"])

    # (the streets that come to a deck, on the decks as built: meet_decks, #733; before the kerbs, which read the heights)
    met = meet_decks(areas, _city_ground, None if _dsm is None else
                     lambda x, y: _dsm.sample(np.asarray(x, float) + F.E0, np.asarray(y, float) + F.N0))
    print(f"streets at a deck's end: {met['corners']} corners of {met['areas']} areas given the deck's height as built")

    # one kerb line, two heights: the sidewalk or the road edge moves by the step (tools/kerbs.py, #21)
    import kerbs  # noqa: E402
    kerb_structures, kerb_low, kerb_nodes, kerb_crossings = [], [], [], []
    try:  # (OSM's tunnels, bridges and other layers, its crossings and its kerb=* nodes, from the snapshot's extract)
        import osm_local
        import numpy as np
        from shapely.geometry import LineString

        def _structure(t):
            if "highway" not in t and "railway" not in t:
                return False
            try:
                other = float(t.get("layer", 0)) != 0
            except ValueError:
                other = False
            return other or t.get("tunnel", "no") != "no" or t.get("bridge", "no") != "no" or t.get("covered", "no") != "no"

        if osm_local.available():
            pts = line["path"] + line.get("pathBack", []) + extra
            for w in osm_local.ways(_structure, bbox=F.bbox(pts, 100)):
                if len(w["geometry"]) > 1:
                    kerb_structures.append(LineString(np.column_stack(F.xy([g["lat"] for g in w["geometry"]], [g["lon"] for g in w["geometry"]]))))
            for w in osm_local.ways(kerbs.is_crossing, bbox=F.bbox(pts, 100)):
                if len(w["geometry"]) > 1:
                    kerb_crossings.append(LineString(np.column_stack(F.xy([g["lat"] for g in w["geometry"]], [g["lon"] for g in w["geometry"]]))))
            kn = osm_local.nodes(lambda t: "kerb" in t)
            kerb_nodes = [(float(x), float(y), n["tags"]["kerb"]) for n, x, y in zip(kn, *F.xy([n["lat"] for n in kn], [n["lon"] for n in kn]))]
            kerb_low = [k for k in kerb_nodes if k[2] in kerbs.LOW_KERB]
    except ImportError:
        pass
    if not kerb_structures:
        print("kerbs: no OSM structures read (no extract, or no pyosmium): only the survey says what is on another level")
    _truth = os.path.join(root, "data", "truth.json")
    kerb_facts = json.load(open(_truth, encoding="utf-8")).get("kerbFacts", {}).get("places", []) if os.path.exists(_truth) else []
    added_areas = {i for i, a in enumerate(areas) if a.pop("_extra", False)}
    kerb_report = kerbs.apply(areas, lambda x, y: _ipr.sample(x + F.E0, y + F.N0),
                              kerbs.surroundings(areas, kerbs.lines(wall_lines), kerb_structures), kerb_facts, kerb_low,
                              kerb_crossings, kerb_nodes, added_areas=added_areas, terrain_many=_city_ground)
    print("kerbs:", kerb_report["areas"], f"platform steps {kerb_report['platformSteps']}",
          f"{len(kerb_report['review'])} areas where the terrain disagrees",
          f"({sum('osmKerb' in e for e in kerb_report['review'])} with an OSM lowered or flush kerb);",
          "not kerbs:", {k: len(v) for k, v in kerb_report["notKerb"].items()},
          "lowered stretches:", kerb_report["lowered"]["bySource"],
          f"({kerb_report['lowered']['carriagewayEdgesNotFound']} carriageway edges not found);",
          "on decks (#979):", kerb_report["decks"]["areas"],
          f"{kerb_report['decks']['parapetPointsLaid']} parapet points laid to their kerb")

    # the holes shelters leave in the platforms are filled, their footprints kept for the street furniture
    # (tools/zps_shelters.py, #523); after the kerbs, which read a platform's step from the terrain 1 m inside its edge: filled
    # first, three probes over Hloubětín B's shelter tipped its step from the top line to the foot and raised the road 0.235 m
    import zps_shelters  # noqa: E402
    shelter_report = zps_shelters.fill(areas, line.get("platforms", []))
    print("shelters:", shelter_report["filled"], "holes filled", shelter_report["byKind"], shelter_report["kept"],
          "holes kept (an area of their own in them)")

    counts = defaultdict(int)
    for a in areas:
        counts[(a["c"], a["l"])] += 1
    print("areas:", dict(sorted(counts.items())))
    classes = zps_layers.summary(areas)  # (per class, its count and m2: in the report, #703)
    print("classes:", classes)
    print(f"dropped {dropped} areas with >30 % unknown heights, {n_copies} copies of an area")
    print(f"vertex heights: {n_z} exact, {n_near} from a boundary point within 2.5 m, {n_none} missing, "
          f"{n_deck} ground-level corners on a deck's line given the ground, {n_ends} at a deck's end given the deck")
    print(f"spikes along smooth outlines, taken along the ring: {sum(n_spikes.values())} {dict(sorted(n_spikes.items()))}")
    print(f"single points off the lidar's ground where it has no step, taken along the ring: {sum(n_stray.values())} {dict(sorted(n_stray.items()))}")
    footings = at_decks(footings, areas)
    print(f"footings at a deck (an abutment's foot, #996): {len(footings)}")
    out = {"areas": areas, "shelters": shelter_report["shelters"], "footings": footings}
    # the vertex heights within the survey: a 3D line's vertex at the same place, else a boundary point
    # within 2.5 m, else interpolated along the ring; areas with > 30 % unknown are dropped
    vertex = {"exact": n_z, "near": n_near, "missing": n_none, "deckToGround": n_deck, "endToDeck": n_ends, "droppedAreas": dropped,
              "spikes": dict(sorted(n_spikes.items())), "stray": dict(sorted(n_stray.items()))}
    nc = lambda f: sum(1 for a in areas if f(a["c"]))  # noqa: E731
    out["provenance"] = sources.stamp("dtm.py", {
        "areas": sources.entry("streets", [nc(lambda c: c not in ("deck", "wall")), 0, 0],
                               checks={"classes": classes, "vertexHeights": vertex, "kerbs": kerb_report, "surveyGround": ground_report,
                                       "decks": deck_report, "underDecks": under_report, "inside": inside_report,
                                       "outlines": outline_report,
                                       "shelters": {k: v for k, v in shelter_report.items() if k != "shelters"}}),
        "areas[c=deck]": sources.single("structures", "zps", nc(lambda c: c == "deck")),
        "areas[c=wall]": sources.single("walls", "zps", nc(lambda c: c == "wall"))},
        facts={"surveyGround": ground_facts})
    out["attribution"] = sources.attribution(out["provenance"])
    if place is not None:
        out["graph"] = place["graph"]
        print(f"DMR 5G stood in for IPR at {n_older} outline points")
    dst = os.path.join(root, "data", "city.dtm.json" if place is not None else f"line{LINE}.dtm.json")
    with replacing(dst, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {dst} ({os.path.getsize(dst) / 1e6:.2f} MB)")
    return out


def tree_crowns(root, F, box):
    """The tree register's trees (raw/geoportal/cells, the snapshot's cached answers of tools/geoportal.py's TREES as
    lat/lon since #1155, geoportal.VP_KIND's trees) within box (x0, y0, x1, y1, local metres), each a crown of zps_decks.CROWN m
    round its trunk: what stands over a deck where IPR's surface model sees a canopy, not the deck (#1018). Read here:
    tools/geoportal.py runs beside this step, its line file is not there yet."""
    import glob
    import numpy as np
    import shapely
    import zps_decks
    from geoportal import VP_KIND
    trees = {k for k, v in VP_KIND.items() if v == "tree"}
    pts = {}
    for path in glob.glob(os.path.join(root, "raw", "geoportal", "cells", "trees_*.json")):
        with open(path, encoding="utf-8") as fh:
            for ft in json.load(fh).get("features", []):
                if ft.get("attributes", {}).get("kod_vp") not in trees:
                    continue
                g = ft.get("geometry") or {}
                for p in g.get("points") or ([[g["x"], g["y"]]] if "x" in g else []):
                    pts[(round(p[0], 7), round(p[1], 7))] = p  # (a tree in two cells' answers once; lon, lat)
    if not pts:
        return []
    P = np.array(list(pts.values()), float)
    x, y = F.xy(P[:, 1], P[:, 0])
    x, y = np.asarray(x, float), np.asarray(y, float)
    keep = (x >= box[0]) & (x <= box[2]) & (y >= box[1]) & (y <= box[3])
    return list(shapely.buffer(shapely.points(x[keep], y[keep]), zps_decks.CROWN))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    line = argv[argv.index("--line") + 1] if "--line" in argv else "22"
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import heavy
    if "--city" in argv:  # (every track of the city's graph at once, ~5 min, #715 step 4)
        heavy.turn("dtm city")
        build(CITY, place=city_place())
        return
    heavy.turn(f"dtm {line}")  # (a heavy job run alone, ~60 s; under rebuild.py in its turn, #536)
    build(line, [a for a in argv if a not in ("--line", line)])


if __name__ == "__main__":
    main()
