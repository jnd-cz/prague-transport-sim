# SPDX-License-Identifier: AGPL-3.0-or-later
"""The car paths through the city's junctions held to the survey (#1505): which run over a kerb, an island or a stop's
platform, and which have a shape no car drives. tools/city_lanes.py `build` counts them (`junction paths held to the
survey` of its counts): in all, per kind of fault, per tram line and with places.

`check` looks at every path of a driven lane that lies on the ground where the survey's street surface has the square,
each STEP m along it, at its middle and at a car's two sides (SIDE m either way: half a car less half a cell of
the surface, a wheel on the kerb and no less; at the whole half, 14 of the 42 paths it had of 22 junctions read were such as no
reader saw a fault in, a car passing close by a kerb):
- **a car's middle** over a sidewalk, or over an island or a green (no road cell and no sidewalk; a track's body, within
  BODY m of its axis, is a crossing of the rails and no fault);
- **a car's side** over one, for SIDE_RUN m or more: a corner cut;
- **a stop's platform**: over the outline data/city.platforms.json has, where the survey has no road under it (a stop raised in the
  roadway is driven over);
- **not surveyed**: the surface's squares are 300 m wide and the survey in them only a corridor along the tracks, so a cell with
  neither road nor sidewalk is an island, a green or simply not surveyed. Of a path one of whose ends lies on such a cell with neither
  within REACH m (a bridge's deck is no part of the survey either) such cells are not judged, its sidewalks are; one that runs over
  them for more than UNKNOWN of its length is in neither count;
- **lane's end off the road**: within END m of either end the middle lies on no road cell: the lane's fault, counted apart and
  not among the ones above;
- **shape**: `kink` a bend under KINK_R m of radius; `s-bend` it turns one way and then the other by SWING degrees more than the offset
  of its two ends asks of a smooth line (1.5 times the smaller of their headings off the way between them);
  `detour` longer than DETOUR times what an arc between its two ends' headings would be.
A path has every fault that holds. The surface is a grid of 0.5 m, so a run under RUN m at the middle is not counted.

`near_lines` says which junctions are the tram network's, and whose lines: a route's track within NEAR m of the hull of a
junction's throats and nodes.

    python -P -E tools/junction_paths.py                                # data/city.lanes.json against main's published file
    python -P -E tools/junction_paths.py FILE --against REF|FILE        # another build's file; another commit's manifest or a file
    python -P -E tools/junction_paths.py --places 20 --json reports/paths.json

It draws the file's paths as the page does, so it measures any lanes file, those too whose build did not count them, and both
files by today's survey. **It fails (exit 1) where more paths than before run over a kerb, an island or a platform**, in the city
or at the tram network's junctions, and more of them to a path too (a city that grew by streets as good as the old ones is
no fault); 2 where it could not measure. It is a count: paths mended make up for paths spoiled, and a shape no car drives is
printed and does not fail. Where both files have the same lanes it names the paths that came to a fault, and the worst left, with places.
tools/test_junction_paths.py runs it wherever data/city.lanes.json is not a published one. About four minutes, a core, 3 GB
(and once more in a checkout with a new extract, whose index it writes to raw/osm/index, 400 MB). `origin/main` is as last fetched.
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
STEP = 0.25        # m between the points looked at
HALF = 0.9         # m: half a car's width
SIDE = 0.65        # m from the middle that is looked at as a car's side: HALF less half a cell of the surface
BODY = 2.5         # m from a track's axis: its body
END = 1.0          # m at either end of a path: its lanes' own
RUN = 0.75         # m of the middle over a kerb before it counts (the grid's half cell either side)
SIDE_RUN = 1.0     # m of a side over one
KINK_R = 3.5       # m: no car turns on less (its middle at full lock 4.5 m; the sampling's slack)
SWING = 20.0       # degrees each way of an S
DETOUR = 1.35
REACH = 3.0        # m round a path's end where a road or sidewalk cell shows that the survey is there
UNKNOWN = 0.6      # the share of a path over neither road nor sidewalk from which it is not surveyed
NEAR = 15.0        # m from a junction's hull to a route's track
ROADISH, WALK = 1, 2
OBSTACLES = ("middle over a sidewalk", "middle over an island or green", "side over a sidewalk", "side over an island or green",
             "over a stop's platform")
GRID = 0.5         # m: the street surface's cells, on which a way round is looked for
WANT = 1.6         # m from a kerb a way round keeps where there is room (half a car and 0.7 m)
KEEP = 1.15        # m from a kerb below which its smoothing pushes it off
BLOCKED = 30.0     # times a free metre's cost: a cell off the road (a lane that ends on one still finds its way)
AROUND = 14.0      # m beyond the two ends that are looked at
PIECE = 9.0        # m of a way round between two of its knots
SHAPES = ("kink", "s-bend", "detour")
KINDS = (*OBSTACLES, "lane's end off the road", *SHAPES)


def hull(rec, xy):
    """A junction's hull: its throats' ends and its nodes. xy: the roads file's nodes, mm."""
    pts = [tuple(p) for a in rec["arms"] for p in a["throat"]] + [(xy[2 * n] / 1000, xy[2 * n + 1] / 1000) for n in rec["nodes"]]
    return shapely.MultiPoint(pts).convex_hull


def route_tracks(routes):
    """{track edge: the timetable's lines that run on it} (data/city.routes.json)."""
    out = defaultdict(set)
    for r in routes["routes"]:
        for e, *_ in r["edges"]:
            out[e].add(r["route"])
    return out


def in_tunnel(S, e, length):
    """Whether OSM has the track edge in a tunnel from end to end (data/city.structures.json)."""
    left = sorted((max(0.0, a), min(length, b)) for a, b in S["tunnels"][e])
    at = 0.0
    for a, b in left:
        if a > at + 2.0:
            return False
        at = max(at, b)
    return bool(left) and at >= length - 2.0


def near_lines(junctions, xy, routes, tracks, structures=None, far=60.0):
    """Per junction (its hull, m to the nearest route's track or None beyond `far`, the lines within NEAR m). tracks: {track
    edge: points}."""
    on = route_tracks(routes)
    ids = [e for e in sorted(on) if not (structures and in_tunnel(structures, e, float(np.hypot(*np.diff(tracks[e], axis=0).T).sum())))]
    lines = np.asarray([shapely.LineString(tracks[e]) for e in ids], dtype=object)
    tree = shapely.STRtree(lines)
    out = []
    for rec in junctions:
        h = hull(rec, xy)
        hits = [(float(lines[i].distance(h)), ids[i]) for i in tree.query(h, predicate="dwithin", distance=far).tolist()]
        out.append((h, min((d for d, _ in hits), default=None),
                    sorted({r for d, e in hits if d <= NEAR for r in on[e]}, key=lambda s: (len(s), s))))
    return out


def outlines(platforms):
    """The stops' platforms OSM draws as areas (data/city.platforms.json), as polygons."""
    out = [shapely.Polygon(p["p"]).buffer(0) for p in (platforms or {}).get("platforms", ()) if p.get("area") and len(p["p"]) > 2]
    return [g for g in out if not g.is_empty]


def runs(mask):
    """The longest run of True in a mask."""
    if not mask.any():
        return 0
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return int((np.flatnonzero(d < 0) - np.flatnonzero(d > 0)).max())


def evenly(q, step=STEP):
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    n = max(2, int(math.ceil(cum[-1] / step)) + 1)
    s = np.linspace(0, cum[-1], n)
    return np.stack([np.interp(s, cum, q[:, 0]), np.interp(s, cum, q[:, 1])], axis=1), float(cum[-1])


def swings(q):
    """How much a path turns in all, left and right added (rad), its headings read over a metre."""
    q, _ = evenly(np.asarray(q, float))
    k = max(1, int(round(1.0 / STEP)))
    v = q[k:] - q[:-k]
    return float(np.abs(np.diff(np.unwrap(np.arctan2(v[:, 1], v[:, 0])))).sum()) if len(v) > 1 else 0.0


def sharpest(q):
    """The least radius a path turns on (m), its headings read over a metre (as `shape_faults`); inf where it is straight or short."""
    q, _ = evenly(np.asarray(q, float))
    k = max(1, int(round(1.0 / STEP)))
    if len(q) < 3 * k + 2:
        return math.inf
    v = q[k:] - q[:-k]
    h = np.unwrap(np.arctan2(v[:, 1], v[:, 0]))
    turned = float(np.abs(h[k:] - h[:-k]).max())
    return 1.0 / turned if turned > 1e-6 else math.inf


def shape_faults(q, length):
    """Which of SHAPES a path's points (each STEP m) show."""
    out = set()
    k = max(1, int(round(1.0 / STEP)))       # (headings over a metre: a cubic's own points are finer than its bend)
    if len(q) < 3 * k + 2 or length < 3.0:
        return out
    v = q[k:] - q[:-k]
    h = np.unwrap(np.arctan2(v[:, 1], v[:, 0]))
    turned = h[k:] - h[:-k]
    if np.abs(turned).max() / 1.0 > 1.0 / KINK_R:
        out.add("kink")
    # (the most it turns left and then right, or right and then left)
    back = max(float((np.maximum.accumulate(h) - h).max()), 0.0), max(float((h - np.minimum.accumulate(h)).max()), 0.0)
    d = q[-1] - q[0]
    chord = float(np.hypot(*d))
    # (two ends that lie aside of each other need an S: their headings to the same side of the way between them)
    off = [(float(x) - math.atan2(d[1], d[0]) + math.pi) % (2 * math.pi) - math.pi for x in (h[0], h[-1])]
    need = 1.5 * min(abs(off[0]), abs(off[1])) if off[0] * off[1] > 0 else 0.0
    if min(back) > math.radians(SWING) + need:
        out.add("s-bend")
    ang = abs(float(h[-1] - h[0]))
    arc = chord * (ang / 2 / math.sin(ang / 2) if 0.05 < ang < 3.0 else 1.0)
    if ang < 2.6 and chord > 3.0 and length > DETOUR * arc:
        out.add("detour")
    return out


def check(lines, surface, tracks=None, platforms=(), skip=(), metres=None):
    """Per path the faults that hold, {path: {fault: (x, y)}}, and the paths looked at. lines: the paths' points (None:
    no line); surface: `at(x, y)` and `covers(x, y)`; tracks: the tracks' tree; platforms: polygons; skip: the paths not looked at (off the ground).
    metres: a dict that takes, per path with an obstacle's fault, the m its middle and its two sides run over one, and its longest run."""
    out, seen, pts, owner, where = {}, [], [], [], []
    for c, q in enumerate(lines):
        if q is None or c in skip or len(q) < 2:
            continue
        e, length = evenly(np.asarray(q, float))
        if length < 2 * END + STEP:
            continue
        seen.append(c)
        t = np.gradient(e, axis=0)
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        r = np.stack([t[:, 1], -t[:, 0]], axis=1) * SIDE
        where.append((c, len(e), length, e))
        pts += [e, e + r, e - r]
        owner.append(len(e))
    if not seen:
        return out, seen
    X = np.concatenate(pts)
    cell = np.concatenate([surface.at(X[a:a + 200000, 0], X[a:a + 200000, 1]) for a in range(0, len(X), 200000)])
    known = np.concatenate([covers(surface, X[a:a + 200000]) for a in range(0, len(X), 200000)])
    off = known & ((cell & ROADISH) == 0)
    walk = off & ((cell & WALK) > 0)
    other = np.flatnonzero(off & ~walk)
    if len(other) and tracks is not None:
        near, _ = tracks.query(shapely.points(X[other]), predicate="dwithin", distance=BODY)
        off[other[np.unique(near)]] = False
    island = off & ~walk
    plat = np.zeros(len(X), bool)
    if len(platforms):
        hit, _ = shapely.STRtree(np.asarray(platforms, dtype=object)).query(shapely.points(X), predicate="intersects")
        plat[np.unique(hit)] = True
        plat &= (cell & ROADISH) == 0
    # (is the survey there: a road cell by either end)
    ring = np.asarray([(r * math.cos(t), r * math.sin(t)) for r in (0.0, REACH / 2, REACH) for t in np.arange(8) * math.pi / 4])
    ends_ = np.asarray([e[i] for _, _, _, e in where for i in (0, -1)])
    by = (ends_[:, None] + ring[None]).reshape(-1, 2)
    there = ((surface.at(by[:, 0], by[:, 1]) & (ROADISH | WALK)) > 0).reshape(len(where), 2, len(ring)).any(axis=2).all(axis=1)
    a, looked = 0, []
    for (c, n, length, e), surveyed in zip(where, there):
        m, sides = slice(a, a + n), (slice(a + n, a + 2 * n), slice(a + 2 * n, a + 3 * n))
        a += 3 * n
        if not known[m].all() or island[m].mean() > UNKNOWN:
            continue
        looked.append(c)
        s = np.linspace(0, length, n)
        body = (s > END) & (s < length - END)
        got = {}
        for name, mask in (("a sidewalk", walk), ("an island or green", island))[:2 if surveyed else 1]:
            on = mask[m] & body
            if runs(on) * STEP >= RUN:
                got["middle over " + name] = e[np.flatnonzero(on)[len(np.flatnonzero(on)) // 2]]
            else:
                for side in sides:
                    on = mask[side] & body
                    if runs(on) * STEP >= SIDE_RUN:
                        got["side over " + name] = X[side][np.flatnonzero(on)[len(np.flatnonzero(on)) // 2]]
        on = plat[m] & body
        if runs(on) * STEP >= RUN:
            got["over a stop's platform"] = e[np.flatnonzero(on)[len(np.flatnonzero(on)) // 2]]
        if metres is not None and got:
            over = plat | walk | island if surveyed else plat | walk
            metres[c] = {"middle": STEP * int((over[m] & body).sum()), "side": STEP * sum(int((over[side] & body).sum()) for side in sides),
                         "longest": STEP * max(runs(over[part] & body) for part in (m, *sides))}
        ends = off[m] & ~body
        if ends.any() and surveyed:
            got["lane's end off the road"] = e[np.flatnonzero(ends)[0]]
        for name in shape_faults(e, length):
            got[name] = e[n // 2]
        if got:
            out[c] = {k: (round(float(v[0]), 1), round(float(v[1]), 1)) for k, v in got.items()}
    return out, looked


def covers(surface, q):
    if hasattr(surface, "covers"):
        return surface.covers(q[:, 0], q[:, 1])
    i, j = np.floor(q[:, 0] / surface.cell).astype(int), np.floor(q[:, 1] / surface.cell).astype(int)
    key = i * 100000 + j
    have = np.asarray(sorted(a * 100000 + b for a, b in surface.sq))
    at = np.clip(np.searchsorted(have, key), 0, max(len(have) - 1, 0))
    return have[at] == key if len(have) else np.zeros(len(q), bool)


def tally(faults, seen, junction_of, lines_of, places=40):
    """The counts of `check`: all, those on the tram network, per line, and the tram network's places. junction_of: {path:
    junction}; lines_of: {junction: its lines}."""
    def row(paths):
        n = Counter(k for c in paths for k in faults.get(c, ()))
        return {"paths": len(paths), "with an obstacle's fault": sum(bool(set(faults.get(c, ())) & set(OBSTACLES)) for c in paths),
                "with a shape's fault": sum(bool(set(faults.get(c, ())) & set(SHAPES)) for c in paths), **{k: n[k] for k in KINDS}}
    tram = [c for c in seen if lines_of.get(junction_of.get(c))]
    per = defaultdict(list)
    for c in tram:
        for x in lines_of[junction_of[c]]:
            per[x].append(c)
    spots = defaultdict(list)
    for c in tram:
        for k, (x, y) in faults.get(c, {}).items():
            spots[k].append([c, x, y])
    return {"all junctions": row(seen), "junctions on the tram network": row(tram),
            "per line": {x: row(v) for x, v in sorted(per.items(), key=lambda t: (len(t[0]), t[0]))},
            "places on the tram network, the first of each": {k: v[:places] for k, v in sorted(spots.items())}}


def field(surface, tracks, x0, y0, nx, ny):
    """Per cell of GRID m from (x0, y0) the m to the nearest place no car drives on: off the road, a track's body apart;
    where the survey has no square, everything is free."""
    from scipy.ndimage import distance_transform_edt
    X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) * GRID, y0 + (np.arange(ny) + 0.5) * GRID)
    q = np.stack([X.ravel(), Y.ravel()], axis=1)
    free = (surface.at(q[:, 0], q[:, 1]) & ROADISH) > 0
    free |= ~covers(surface, q)
    if tracks is not None and not free.all():
        # (the cells a track passes, and those within BODY of them: a query a cell of kilometre-long tracks took nine tenths
        # of the time)
        box = shapely.box(x0 - BODY, y0 - BODY, x0 + nx * GRID + BODY, y0 + ny * GRID + BODY)
        m = int(math.ceil(BODY / GRID))
        rail = np.ones((ny + 2 * m, nx + 2 * m), bool)
        for i in tracks.query(box, predicate="intersects").tolist():
            g = shapely.segmentize(shapely.intersection(tracks.geometries[i], box), GRID / 2)
            p = np.floor((shapely.get_coordinates(g) - (x0, y0)) / GRID).astype(int) + m
            p = p[(p >= 0).all(axis=1) & (p[:, 0] < nx + 2 * m) & (p[:, 1] < ny + 2 * m)]
            rail[p[:, 1], p[:, 0]] = False
        if not rail.all():
            free |= (distance_transform_edt(rail)[m:m + ny, m:m + nx] * GRID <= BODY).ravel()
    return distance_transform_edt(np.pad(free.reshape(ny, nx), 1, mode="edge"))[1:-1, 1:-1] * GRID if not free.all() else np.full((ny, nx), 99.0)


def cheapest(D, a, b):
    """The cells of the cheapest way from cell a to cell b (row, column): a metre costs 1 where a car has WANT m of room, more
    nearer to a kerb, BLOCKED times as much off the road."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    ny, nx = D.shape
    cost = np.where(D <= 0, BLOCKED, 1 + 4 * np.clip(WANT - D, 0, None) ** 2)
    ids = np.arange(ny * nx).reshape(ny, nx)
    rows, cols, w = [], [], []
    for di, dk in ((0, 1), (1, 0), (1, 1), (1, -1), (1, 2), (2, 1), (1, -2), (2, -1)):
        ka, kb = max(0, -dk), nx - max(0, dk)
        u, v = ids[:ny - di, ka:kb], ids[di:, ka + dk:kb + dk]
        rows.append(u.ravel()), cols.append(v.ravel())
        w.append(((cost[:ny - di, ka:kb] + cost[di:, ka + dk:kb + dk]) / 2 * GRID * math.hypot(di, dk)).ravel())
    G = coo_matrix((np.concatenate(w), (np.concatenate(rows), np.concatenate(cols))), shape=(ny * nx, ny * nx)).tocsr()
    s, t = int(ids[a]), int(ids[b])
    _, before = dijkstra(G, directed=False, indices=s, return_predecessors=True)
    out = [t]
    while out[-1] != s:
        k = int(before[out[-1]])
        if k < 0:
            return None
        out.append(k)
    k = np.asarray(out[::-1])
    return np.stack([k // nx, k % nx], axis=1)


def road_way(p0, t0, p1, t1, surface, tracks=None, room=2.0):
    """The cheapest way over the road's cells from p0 (heading t0) to p1 (heading t1), `cheapest`, for `way_round`: (its points a
    metre apart, how many m apart, the ground's `field`, its corner), or None where there is none."""
    a, b = p0 + t0 * room, p1 - t1 * room
    lo, hi = np.minimum(p0, p1) - AROUND, np.maximum(p0, p1) + AROUND
    nx, ny = (int(math.ceil(v / GRID)) for v in hi - lo)
    D = field(surface, tracks, lo[0], lo[1], nx, ny)

    def cell(p):
        return min(ny - 1, max(0, int((p[1] - lo[1]) / GRID))), min(nx - 1, max(0, int((p[0] - lo[0]) / GRID)))
    got = cheapest(D, cell(a), cell(b))
    if got is None:
        return None
    mid = lo + (got[:, ::-1] + 0.5) * GRID
    q, length = evenly(np.concatenate([[p0, a], mid[1:-1] if len(mid) > 2 else mid[:0], [b, p1]]), 1.0)
    return (q, length / (len(q) - 1), D, lo) if len(q) >= 6 else None


def way_round(p0, t0, p1, t1, surface, tracks=None, rounds=80, stiff=6.0, over=None):
    """A path from p0 (heading t0) to p1 (heading t1) round what stands between: the cheapest way over the road's cells
    (`road_way`; over: it, where it is known), drawn smooth like a bent rod that keeps KEEP m off the kerbs, as knots [(point,
    handle in, handle out)] PIECE m apart (tools/city_lanes.py `knotted`). stiff: the rod's stiffness, the more the wider its
    bends. None where there is none."""
    over = over or road_way(p0, t0, p1, t1, surface, tracks)
    if over is None:
        return None
    q, h, D, lo = over
    q, n, (ny, nx) = q.copy(), len(q), D.shape
    # (the ends' own points stay on the lanes' headings)
    held = np.zeros(n, bool)
    held[[0, 1, -2, -1]] = True
    q[1], q[-2] = p0 + t0 * h, p1 - t1 * h
    B = np.zeros((n - 2, n))
    i = np.arange(n - 2)
    B[i, i], B[i, i + 1], B[i, i + 2] = 1, -2, 1
    K = B.T @ B * stiff + np.eye(n)
    f = np.flatnonzero(~held)
    inv = np.linalg.inv(K[np.ix_(f, f)])
    fixed = K[np.ix_(f, np.flatnonzero(held))] @ q[held]
    gy, gx = np.gradient(D, GRID)
    for _ in range(rounds):
        r = np.clip(((q[f, 1] - lo[1]) / GRID).astype(int), 0, ny - 1)
        c = np.clip(((q[f, 0] - lo[0]) / GRID).astype(int), 0, nx - 1)
        push = np.clip(KEEP + 0.3 - D[r, c], 0, 1.0)[:, None] * np.stack([gx[r, c], gy[r, c]], axis=1)
        new = inv @ (q[f] + push - fixed)
        still = np.abs(new - q[f]).max() < 0.005
        q[f] = new
        if still:
            break
    q, length = evenly(q, 0.5)
    k = np.round(np.linspace(0, len(q) - 1, max(2, int(round(length / PIECE)) + 1))).astype(int)
    t = np.gradient(q, axis=0)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
    t[0], t[-1] = t0, t1
    s = length / (len(k) - 1) / 3
    return [(q[j], None if m == 0 else t[j] * s, None if m == len(k) - 1 else t[j] * s) for m, j in enumerate(k)]


def drawn(C, R):
    """A lanes file's paths through the junctions (C; R: its roads file): (its pairs, [(1 where a path leaves its lane at its
    edge's b, 1 where it enters the next one there)], the paths' points as the page has them or None: tools/city_lanes.py
    `as_written`)."""
    import city_lanes as cl
    import junction_plan
    L, K = C["lanes"], C["connectors"]
    V = junction_plan.Lanes(C, R)
    pairs, c = list(zip(K["a"], K["b"])), np.asarray(K["c"], dtype=int).reshape(-1, 5)
    ends = [(f & 1, f >> 1 & 1) for f in c[:, 4].tolist()]
    span = {ln: (L["from"][ln] / 100, L["to"][ln] / 100) for ln in {x for p in pairs for x in p}}
    knots, lines = {k[0]: k[1:] for k in K.get("k", ())}, []
    for i, (sh, h) in enumerate(zip(cl.shape(pairs, ends, L, V.P, V.frames, span), c)):
        if sh is None or not h[:4].any():
            lines.append(None)
            continue
        k = np.asarray(knots.get(i, ()), float).reshape(-1, 6)
        mid = [(q[:2] / 100, q[2:4] / 10, q[4:] / 10) for q in k]
        lines.append(cl.as_written(sh[0], sh[2], h, [None, *mid, None] if mid else None))
    return pairs, ends, lines


def measured(C, R, D, ground):
    """A lanes file's paths held to the survey: {"lanes", "pairs", "ends", "lines", "faults", "metres", "tally"}. C, R, D: the
    lanes, the roads and the division they were built on; ground: (surface, the tracks' tree, the platforms' file, the routes,
    the structures, the track graph), today's for every file."""
    import city_lanes as cl
    import junction_areas
    surface, track, platforms, routes, structures, G = ground
    E, L = R["edges"], C["lanes"]
    P = {ed["e"]: cl.laid(ed["laid"]) if ed.get("laid") else cl.points(E["xy"][ed["e"]]) for ed in D["edges"]}
    found = junction_areas.areas(D, R, P, cl.ring_edges(E))[3]
    pairs, ends, lines = drawn(C, R)
    out = {"lanes": L, "pairs": pairs, "ends": ends, "lines": lines, "metres": {}}
    out["tally"], out["faults"] = cl.held_to_survey(found, R, L, pairs, ends, lines, surface, track, platforms, routes, structures, G,
                                                   metres=out["metres"])
    return out


SCOPES = ("all junctions", "junctions on the tram network")


def rose(now, before):
    """What fails: [text] of the SCOPES where more paths than before lie over a kerb, an island or a platform, and more to a path."""
    out, key = [], "with an obstacle's fault"
    for scope in SCOPES:
        a, b = now[scope], before[scope]
        if a[key] > b[key] and a[key] * b["paths"] > b[key] * a["paths"]:
            out.append(f"{scope}: {a[key]:,} of {a['paths']:,} paths over a kerb, an island or a platform, before {b[key]:,} of {b['paths']:,}")
    return out


def moved(now, before):
    """Path by path where both files have the same lanes, else None: {"paths drawn otherwise", "off every kerb and island now",
    "over one now, not before": [path], "a shape no car drives now, not before": {shape: [path]}, "longer by a tenth": [path],
    "ways back drawn otherwise": [path]}."""
    same = all(now["lanes"][k] == before["lanes"][k] for k in ("edge", "dir", "i", "from", "to", "off"))
    if not same or now["pairs"] != before["pairs"] or now["ends"] != before["ends"]:
        return None
    out = {"paths drawn otherwise": 0, "off every kerb and island now": 0, "over one now, not before": [],
           "a shape no car drives now, not before": defaultdict(list), "longer by a tenth": [], "ways back drawn otherwise": []}

    def long(q):
        return float(np.hypot(*np.diff(q, axis=0).T).sum())
    for c, (q, p) in enumerate(zip(now["lines"], before["lines"])):
        if q is None or p is None or q.shape == p.shape and np.array_equal(q, p):
            continue
        out["paths drawn otherwise"] += 1
        a, b = (set(x["faults"].get(c, ())) for x in (now, before))
        out["off every kerb and island now"] += bool(b & set(OBSTACLES)) and not a & set(OBSTACLES)
        if a & set(OBSTACLES) and not b & set(OBSTACLES):
            out["over one now, not before"].append(c)
        for k in sorted((a - b) & set(SHAPES)):
            out["a shape no car drives now, not before"][k].append(c)
        if long(q) > 1.1 * long(p):
            out["longer by a tenth"].append(c)
        u, v = p[1] - p[0], p[-1] - p[-2]
        if float(u @ v) < -math.cos(math.radians(30)) * float(np.hypot(*u) * np.hypot(*v)):
            out["ways back drawn otherwise"].append(c)
    return out


class Unmeasured(Exception):
    """The files a measure needs are not here, or do not belong together."""


def opened(what):
    """(the lanes, their roads, their division) of a lanes file (beside its own roads and division where its folder has them,
    else on data/'s), or of the files a commit's data/MANIFEST.json names, from the store's cache."""
    import data_reference
    names = ("city.lanes.json", "city.roads.json", "city.carriageway.json")
    if os.path.isfile(what):
        by = [os.path.join(os.path.dirname(os.path.abspath(what)), n) for n in names[1:]]
        paths = [what, *(p if os.path.exists(p) else os.path.join(ROOT, "data", n) for p, n in zip(by, names[1:]))]
    else:
        try:
            man = data_reference.manifest(ROOT, what)
            paths = [data_reference.published(ROOT, n, man) for n in names]
            said = data_reference.git(ROOT, "log", "-1", "--format=%h of %cs", what)
        except (OSError, ValueError, KeyError) as e:
            raise Unmeasured(f"nothing to measure against: {e}") from None
        print(f"{what}: {said}, its lanes {man['files'][names[0]]['sha256'][:12]}")
    out = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            out.append(json.load(f))
    if out[0]["roads"] != out[1]["build"]:
        raise Unmeasured(f"{what} is of another road graph than the roads file read with it")
    if out[2].get("roads") != out[1]["build"]:
        raise Unmeasured(f"the division read with {what} is of another road graph")
    return out


def on_the_ground():
    import carriageway
    import city_lanes as cl
    G = cl.load("city.graph.json")
    return (carriageway.Surface(), cl.track_lines(G), cl.load("city.platforms.json"), cl.load("city.routes.json"),
            cl.load("city.structures.json"), G)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", default=os.path.join(ROOT, "data", "city.lanes.json"))
    ap.add_argument("--against", default="origin/main", help="a commit whose published lanes are the measure, or a lanes file (origin/main)")
    ap.add_argument("--places", type=int, default=10, help="how many places of each kind are named")
    ap.add_argument("--json", help="the counts of both, written here")
    a = ap.parse_args(argv)
    try:
        read = [opened(x) for x in (a.file, a.against)]
    except Unmeasured as e:
        print(f"NOT MEASURED: {e}")
        return 2
    ground = on_the_ground()
    now, before = (measured(*x, ground) for x in read)
    n, b = now["tally"], before["tally"]
    for scope in SCOPES:
        print(f"{scope}: before, now")
        for k in n[scope]:
            print(f"  {k:32} {b[scope][k]:7,} {n[scope][k]:7,}")

    def place(c, faults=None):
        x, y = now["lines"][c][len(now["lines"][c]) // 2]
        said = faults or now["faults"].get(c, {})
        at = next((said[k] for k in KINDS if k in said), (round(float(x), 1), round(float(y), 1)))
        return f"path {c} at {at[0]}, {at[1]}" + (f": {', '.join(k for k in KINDS if k in said)}" if said else "")
    diff = moved(now, before)
    if diff is None:
        print("other lanes than before: the paths are not set side by side")
    else:
        for k, v in diff.items():
            if isinstance(v, int):
                print(f"{k}: {v:,}")
                continue
            for name, those in v.items() if isinstance(v, dict) else [("", v)]:
                print(f"{k}{': ' + name if name else ''}: {len(those):,}")
                for c in those[:a.places]:
                    print("  " + place(c))
    print(f"the {a.places} paths longest over a kerb, an island or a platform")
    for c in sorted(now["metres"], key=lambda c: -now["metres"][c]["longest"])[:a.places]:
        print(f"  {now['metres'][c]['longest']:5.1f} m  {place(c)}")
    bad = rose(n, b)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"now": n, "before": b, "rose": bad}, f, ensure_ascii=False, indent=1)
            f.write("\n")
    for text in bad:
        print("FAILED, more paths over a kerb than before: " + text)
    if not bad:
        print("no more paths over a kerb, an island or a platform than before")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
