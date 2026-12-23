# SPDX-License-Identifier: AGPL-3.0-or-later
"""The car paths through the city's junctions held to the survey (#1505): which run over a kerb, an island or a stop's
platform, and which have a shape no car drives. tools/city_lanes.py `build` counts them (`junction paths held to the
survey` of its counts): in all, per kind of fault, per tram line and with places.

`check` looks at every path of a driven lane that lies on the ground where the survey's street surface has the square,
each STEP m along it, at its middle and at a car's two sides (HALF m either way):
- **a car's middle** over a sidewalk, or over an island or a green (no road cell and no sidewalk; a track's body, within
  BODY m of its axis, is a crossing of the rails and no fault);
- **a car's side** over one, for SIDE_RUN m or more: a corner cut;
- **a stop's platform**: over the outline data/city.platforms.json has;
- **lane's end off the road**: within END m of either end the middle lies on no road cell: the lane's fault, counted apart and
  not among the ones above;
- **shape**: `kink` a bend under KINK_R m of radius; `s-bend` it turns over SWING degrees one way and as much the other;
  `detour` longer than DETOUR times what an arc between its two ends' headings would be.
A path has every fault that holds. The surface is a grid of 0.5 m, so a run under RUN m at the middle is not counted.

`near_lines` says which junctions are the tram network's, and whose lines: a route's track within NEAR m of the hull of a
junction's throats and nodes. tools/junction_reading.py reads the same set.
"""
import math
from collections import Counter, defaultdict

import numpy as np
import shapely

STEP = 0.25        # m between the points looked at
HALF = 0.9         # m: half a car's width
BODY = 2.5         # m from a track's axis: its body
END = 1.0          # m at either end of a path: its lanes' own
RUN = 0.75         # m of the middle over a kerb before it counts (the grid's half cell either side)
SIDE_RUN = 1.0     # m of a side over one
KINK_R = 3.5       # m: no car turns on less (its middle at full lock 4.5 m; the sampling's slack)
SWING = 20.0       # degrees each way of an S
DETOUR = 1.35
NEAR = 15.0        # m from a junction's hull to a route's track
ROADISH, WALK = 1, 2
OBSTACLES = ("middle over a sidewalk", "middle over an island or green", "side over a sidewalk", "side over an island or green",
             "over a stop's platform")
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
    if min(back) > math.radians(SWING):
        out.add("s-bend")
    chord = float(np.hypot(*(q[-1] - q[0])))
    ang = abs(float(h[-1] - h[0]))
    arc = chord * (ang / 2 / math.sin(ang / 2) if 0.05 < ang < 3.0 else 1.0)
    if ang < 2.6 and chord > 3.0 and length > DETOUR * arc:
        out.add("detour")
    return out


def check(lines, surface, tracks=None, platforms=(), skip=()):
    """Per path the faults that hold, {path: {fault: (x, y)}}, and the paths looked at. lines: the paths' points (None:
    no line); surface: `at(x, y)` and `covers(x, y)`; tracks: the tracks' tree; platforms: polygons; skip: the paths not looked at (off the ground)."""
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
        r = np.stack([t[:, 1], -t[:, 0]], axis=1) * HALF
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
    a, looked = 0, []
    for c, n, length, e in where:
        m, sides = slice(a, a + n), (slice(a + n, a + 2 * n), slice(a + 2 * n, a + 3 * n))
        a += 3 * n
        if not known[m].all():
            continue
        looked.append(c)
        s = np.linspace(0, length, n)
        body = (s > END) & (s < length - END)
        got = {}
        for name, mask in (("a sidewalk", walk), ("an island or green", island)):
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
        ends = off[m] & ~body
        if ends.any():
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
