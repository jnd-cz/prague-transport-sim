# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cross level of street track on every edge of the city's graph (#715 step 4;
docs/decisions/2026-11-29-city-data-model.md §2): a line's `crossLevel` along its route, once for each track.

    python -P -E tools/edge_cross_level.py              # data/city.crosslevel.json
    python -P -E tools/edge_cross_level.py --check      # against each built line's `crossLevel`, read along its route
    python -P -E tools/edge_cross_level.py --check --written --list 6   # the written file's, each line's 6 largest
    python -P -E tools/edge_cross_level.py --written    # the written file's values as read, joined again

The rule is tools/cross_level.py's, unchanged (`build`: where paved double track tilts with its street, from IPR's
plane across both tracks, the survey's and the two tracks' own tops of rail, at junctions and in curves, anchored
where a surveyed track crosses). Each edge is given to it as a line of its own, continued both ways
(tools/edge_styles.py `as_line`: its switches and crossings), with
- its top of rail and curvature from the graph's files (data/city.heights.json, data/city.curvature.json),
- the track beside it: another track ACROSS m off and parallel, the one that goes on where several are (`beside`,
  `opposite`), with its own top of rail (a line's `backOff` and `backZ`, which tools/line_heights.py takes from the
  line's opposite route),
- its styles and spans (data/city.styles.json, data/city.decks.json), the tracks crossing it with their heights,
- IPR's terrain, the city's survey and the maintainer's answers.
Kept: the edge's own stretch, every STEP m from its first node (the last sample at its end), in 0.01 mm, + = the left
rail lower as the edge is drawn (a route running it the other way reads the other sign).

**One value where edges meet** (`join`). Read edge by edge, two edges a tram passes between gave their shared node
two values at 214 of the graph's 2,799 passes (over 2 mm; 85 over 10 mm, the largest 63): a tilted junction's track
and a leg leaving it that has no track beside it (level by the rule), a stretch that met the rule's limit on one
edge's path and not on the next one's. The rails would roll at once there. So the edges a tram passes between at a
node take one value there, the median of theirs (two tilted and a level leg: the tilt; one tilted into two level
ones: level), and each edge keeps within the rule's ramp from it (CANT_MAX per 30 m, tools/cross_level.py `anchor`):
the leg leaves with the junction's tilt and comes level over some metres. Tracks that only cross at a node share
nothing: one's cross level is the other's grade. `asRead` keeps each edge's values before that.

**One surface where tracks lie together** (`surface`; the maintainer, #971: a depot can tilt, but the common area of many
tracks side by side is a smooth plane without bumps). The rule reads a track against the one track beside it, so in a
depot's throat or a wide junction each track had its own answer: one leg tilted 30-42 mm between neighbours at 0 and
19 (Vozovna Pankrác). Where TRACKS and more tracks lie side by side over SPREAD m, on paved or unmarked track off the
spans, a track's cross level is the fall across it of one plane through the rails' own tops within REACH m (nearer
ones counting more, SIGMA; only tracks within a yard's fall of this one, STEP0 + FALL x the distance: not another
terrace), level under FLANK. Only where the tracks side by side read apart by over BUMP as the rule has them: where
they agree, the rule's own reading stays (calibrated on DI's crossings, anchored at them, answered in review). The
plane is the tracks' own heights: it is as good as they are (Vozovna Střešovice's
yard, where DI's heights lie level across a ground that falls half a metre, #971).

A line's and the edges' differ where (DEVELOPING.md has the numbers):
- the line has no route of its own beside it (another line's track, a loop): the line stays level, the pair tilts;
- the rule's limits are met by a hair: a fall of 0.98 % in the line and 1.02 % on the edge (LEVEL 1 %), a plane's
  residual of 20 mm against 22 (RESID); a line's fitted path lies some centimetres from the graph's edge;
- an edge's path runs through a junction another way than the line's route: a tilted stretch ends some metres on.
"""
import argparse
import glob
import json
import math
import os
import re
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
from cant import CANT_MAX  # noqa: E402
import cross_level as CL  # noqa: E402
import edge_lists  # noqa: E402
import edge_styles  # noqa: E402
import city_cache  # noqa: E402
from line_heights import ACROSS_MAX, ACROSS_MIN, ANGLE  # noqa: E402
import sources  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.crosslevel.json")
FORMAT = 1
NEAR = 30.0   # m round a path: the tracks crossing it and the survey's street areas the rule can read
PAST = 0.25   # m along the path past an edge's end: beyond it the edge is no longer beside the point
SLOPE = CANT_MAX / 30   # m of cross level a metre of track: the rule's ramps (tools/cross_level.py)


class City(edge_styles.City):
    """What the rule reads of the city, once (with tools/edge_styles.py's: the tracks, the crossings, the facts)."""

    def __init__(self, root=ROOT):
        super().__init__(root, survey=False)

        def load(name):
            with open(os.path.join(root, "data", name), encoding="utf-8") as f:
                return json.load(f)
        for name in ("city.heights.json", "city.curvature.json", "city.styles.json", "city.decks.json"):
            if load(name)["graph"] != self.build:
                sys.exit(f"data/{name} is not of graph {self.build}: build it first")
        h = load("city.heights.json")
        self.z, self.step = h["z"], h["step"]
        cu = load("city.curvature.json")
        self.curv, self.curv_k = cu["curvature"], cu["K"]
        self.styles = load("city.styles.json")["styles"]
        self.spans = load("city.decks.json")["spans"]
        self.src = self.g["edges"]["src"]
        self.areas = [a for a in load("city.dtm.json")["areas"] if a.get("l") == 0 and len(a.get("r") or []) >= 3]
        self.area_tree = shapely.STRtree([shapely.Polygon([q[:2] for q in a["r"]]) for a in self.areas])
        from geo import Frame
        from ipr_dtm import IprDtm
        F, ipr = Frame(), IprDtm()
        self.sample = lambda x, y: ipr.sample(x + F.E0, y + F.N0)

    def height(self, e, t):
        z = self.z[e]
        f = min(max(t / self.step, 0.0), len(z) - 1.000001)
        i = int(f)
        a, b = z[i], z[min(i + 1, len(z) - 1)]
        return None if a is None or b is None else (a + (b - a) * (f - i)) / 1000


def beside(city, on, x, y, ux, uy):
    """The tracks beside a point of a path heading (ux, uy): [(offset, top of rail, how parallel)] of the other tracks
    (not of `on`) ACROSS_MIN-ACROSS_MAX m to its side and parallel within ANGLE, left > 0 (tools/line_heights.py
    `across`, which has the line's opposite route for it)."""
    return beside_many(city, on, [(x, y, ux, uy)])[0]


def chords(lines, ts, lengths, radius=1.0):
    """Points and chord vectors at many distances, using the same GEOS interpolation as a single station."""
    def xy(s):
        return shapely.get_coordinates(shapely.line_interpolate_point(lines, s))
    return xy(ts), xy(np.minimum(lengths, ts + radius)) - xy(np.maximum(0.0, ts - radius))


def beside_many(city, on, stations):
    """One spatial query per path. Preserve the edge order at each station for opposite()'s tie breaks."""
    out = [[] for _ in stations]
    if not stations:
        return out
    tree = city.T.tree
    pts = shapely.points([s[:2] for s in stations])
    i, edges = tree.query(pts, predicate="dwithin", distance=ACROSS_MAX)
    keep = np.lexsort((edges, i))
    keep = keep[~np.isin(edges[keep], list(on))]
    if not len(keep):
        return out
    i, edges = i[keep], edges[keep]
    lines = tree.geometries[edges]
    lengths = shapely.length(lines)
    ts = shapely.line_locate_point(lines, pts[i])
    qs, tangents = chords(lines, ts, lengths)
    distances = shapely.distance(pts[i], shapely.points(qs))
    for j, e, t, length, (qx, qy), (dx, dy), dist in zip(i.tolist(), edges.tolist(), ts.tolist(), lengths.tolist(),
                                                          qs.tolist(), tangents.tolist(), distances.tolist()):
        x, y, ux, uy = stations[j]
        lat = (qy - y) * ux - (qx - x) * uy
        cos = abs(ux * dx + uy * dy) / (math.hypot(dx, dy) or 1)
        if not ACROSS_MIN <= abs(lat) <= ACROSS_MAX or dist > ACROSS_MAX or cos < math.cos(math.radians(ANGLE)):
            continue
        # A nearby endpoint behind or ahead of us cannot stand in for the next edge's height.
        if (t <= 1e-6 or t >= length - 1e-6) and abs((qx - x) * ux + (qy - y) * uy) > PAST:
            continue
        z = city.height(e, t)
        if z is not None:
            out[j].append((round(lat, 2), round(z, 3), cos))
    return out


def opposite(cands):
    """The opposite track at each station of a path, of the tracks beside it there (`beside`): (offsets, tops of rail),
    None where none runs beside. Where several do (a turnout's leg runs nearer than the opposite track for some metres
    before it parts, a third track), the one that goes on from the station before: the nearest in offset to the last
    one taken; with none before, the most parallel, then the nearest. A line has its opposite route for this; taken
    station by station the leg's rails stood in for the pair's and set a crossing's tilt by them (line 23 at s 2,660:
    49 mm one way where the line has 38 the other)."""
    off, zs, last = [], [], None
    for c in cands:
        if not c:
            off.append(None)
            zs.append(None)
            last = None
            continue
        pick = min(c, key=(lambda v, last=last: abs(v[0] - last)) if last is not None else (lambda v: (-round(v[2], 2), abs(v[0]))))
        last = pick[0]
        off.append(pick[0])
        zs.append(pick[1])
    return off, zs


def as_line(city, e):
    """(a line's data for edge e's path as tools/cross_level.py reads it, the survey's street areas round it, the
    edge's stretch of its route positions, its direction in the path)."""
    T = city.T
    data, own, dr = edge_styles.as_line(city, e)
    pieces = data["route"]["path"]
    on = {x for x, *_ in pieces}
    rt, _ = T.path(e)
    length = pieces[-1][5]
    along = edge_lists.Along(pieces)
    n = math.ceil(length / city.step) + 1
    zs, stations = [], []
    for k in range(n):
        s = min(k * city.step, length)
        hit = along.at(s)
        zs.append(city.height(hit[0], hit[1]) if hit else None)
        stations.append(rt.at(s))
    off, zb = opposite(beside_many(city, on, stations))
    curv = []
    for k in range(int(length) + 1):
        hit = along.at(min(float(k), length))
        c = city.curv[hit[0]] if hit else []
        curv.append(c[min(int(round(hit[1])), len(c) - 1)] if c else 0)
    styles = []
    for x, d, t0, t1, s0, _ in pieces:
        for a, b, style, _src in city.styles[x]:
            lo, hi = sorted((s0 + abs(a - t0), s0 + abs(b - t0)))
            styles.append({"s0": lo, "s1": hi, "style": style})
    box = shapely.LineString(data["path"]).buffer(NEAR)
    tracks = []
    for k in sorted(T.tree.query(box, predicate="intersects")):
        k = int(k)
        if k not in on and city.src[k] == "di":
            tracks.append({"p": [list(q) for q in T.pts[k]], "src": "di", "zs": [None if v is None else v / 1000 for v in city.z[k]]})
    areas = [city.areas[int(k)] for k in sorted(city.area_tree.query(box, predicate="intersects"))]
    data = {**data, "heights": {"step": city.step, "path": zs, "backOff": off, "backZ": zb},
            "curvature": {"step": 1, "unit": 1 / city.curv_k, "path": curv}, "styles": styles, "tracks": tracks,
            "spans": edge_lists.intervals(pieces, city.spans, 0.0)}
    return data, areas, own, dr


def edge_cross_level(city, e, built=None):
    """Edge e's cross level every STEP m from its first node, in 0.01 mm (+ = the left rail lower, as the edge is drawn);
    None where it is level throughout. `built`: the paths already worked out, by their edges and directions, filled
    here: an edge is read on its path, ten times its length on average, and the graph's 2,404 edges have 1,459 paths."""
    _, pieces, (s0, s1), dr = edge_styles.chain(city.T, e)
    key = tuple((x, d) for x, d, *_ in pieces)
    c = built.get(key) if built is not None else None
    if c is None:
        data, areas, _, _ = as_line(city, e)
        tris = CL.survey_tris(areas)
        survey = (lambda x, y: CL.sample_tris(tris, np.asarray(x, float), np.asarray(y, float))) if len(tris) else None
        c = np.asarray(CL.build(data, city.sample, city.truth, survey)["path"], float)
        if built is not None:
            built[key] = c
    n = int((s1 - s0) / CL.STEP) + 2
    t = np.minimum(np.arange(n) * CL.STEP, s1 - s0)
    v = np.interp((s0 + t) if dr > 0 else (s1 - t), np.arange(len(c)) * CL.STEP, c) * dr
    out = [int(round(x)) for x in v]
    return out if any(out) else None


def path_levels(city, edges):
    built = {}
    return [edge_cross_level(city, e, built) for e in edges]


def path_store(folder, root=ROOT):
    """Keep global geometry and height dependencies conservative. Only the survey and the OSM
    queries depend on optional tile coverage. Key those by the ordered hits on the path."""
    import geo
    import ipr_dtm
    files = [os.path.join(root, "data", "city." + n + ".json") for n in
             ("graph", "speeds", "structures", "platforms", "heights", "curvature", "styles", "decks")]
    files.extend([os.path.join(root, "data", "truth.json"), ipr_dtm.TIF, os.path.join(geo.GRID_DIR, geo.GRID)])
    shared = [city_cache.file_hash(p) for p in files]
    shared += [city_cache.file_hash(ipr_dtm.FILLS) if os.path.exists(ipr_dtm.FILLS) else None,
               geo.pyproj.__version__, geo.pyproj.proj_version_str, ipr_dtm.PILLOW_LZW,
               getattr(getattr(ipr_dtm, "Image", None), "__version__", None)]
    return city_cache.Store(folder, ("edge_cross_level", "cross_level", "edge_styles", "line_heights",
                                     "di_network", "di_tracks", "edge_lists", "track_paths", "track_graph", "route",
                                     "track_profile", "track_beds", "height_answers", "edge_lift", "placement",
                                     "geo", "ipr_dtm", "ipr_pits", "sources", "cant", "platform_match", "track_curve"), shared)


def path_keys(city, groups, store):
    areas, roads, nodes = ([city_cache.digest(row) for row in rows] for rows in
                           (city.areas, city.roads, city.nodes))

    def hits(tree, hashes, box):
        if tree is None:
            return []
        return [hashes[int(k)] for k in sorted(tree.query(box, predicate="intersects"))]

    for edges in groups:
        line = shapely.LineString(edge_styles.chain(city.T, edges[0])[0])
        box = line.buffer(edge_styles.NEAR)
        yield store.key(edges, hits(city.area_tree, areas, line.buffer(NEAR)),
                        hits(city.road_tree, roads, box), hits(city.node_tree, nodes, box))


def fill_levels(city, todo, levels, jobs, start, store=None):
    """Cache only the path values before the common surface and node joins."""
    if store is None:
        edge_styles.fill_paths(city, todo, levels, path_levels, jobs, start)
        return
    groups = edge_styles.path_groups(city.T, todo)
    missing = []
    for edges, key in zip(groups, path_keys(city, groups, store), strict=True):
        body = store.get(key)
        if body is None:
            missing.append((edges, key))
        else:
            for e, v in zip(edges, json.loads(body), strict=True):
                levels[e] = v
    print(f"  cross level: reused {len(groups) - len(missing)} of {len(groups)} paths", flush=True)
    edge_styles.fill_paths(city, [e for edges, _ in missing for e in edges], levels, path_levels, jobs, start)
    for edges, key in missing:
        store.put(key, json.dumps([levels[e] for e in edges], separators=(",", ":")).encode())


def level_at(v, t, step=CL.STEP, length=None):
    """An edge's cross level (0.01 mm, every STEP m, the last sample at its end `length`) at t metres from its first
    node, in metres."""
    if not v:
        return 0.0
    f = max(0.0, min(len(v) - 1.0, t / step))
    i = min(int(f), max(0, len(v) - 2))
    j = min(i + 1, len(v) - 1)
    w = f - i if length is None or j < len(v) - 1 else min(1.0, max(0.0, (t - i * step) / max(1e-9, length - i * step)))
    return (v[i] * (1 - w) + v[j] * w) * 1e-5


def groups(passes):
    """The edge ends a tram passes between at each node: [{(edge, end): side}], side +1 or -1, the two ends of a pass
    on opposite sides (a switch's stem on one, its legs on the other; a crossing's two tracks are two groups). The
    graph's passes, flat: edge, end, edge, end. Ends that pass each to each other (no one way through) make none."""
    link = {}
    for k in range(0, len(passes), 4):
        p, q = tuple(passes[k:k + 2]), tuple(passes[k + 2:k + 4])
        link.setdefault(p, set()).add(q)
        link.setdefault(q, set()).add(p)
    seen, out = set(), []
    for start in sorted(link):
        if start in seen:
            continue
        side, todo, ok = {start: 1}, [start], True
        while todo:
            p = todo.pop()
            for q in sorted(link[p]):
                if q not in side:
                    side[q] = -side[p]
                    todo.append(q)
                elif side[q] == side[p]:
                    ok = False
        seen |= set(side)
        if ok:
            out.append(side)
    return out


def _leaving(v, end):
    """An edge's value at its end as a tram leaving the node along the edge reads it (0.01 mm)."""
    return 0.0 if not v else (float(v[0]) if end == 0 else -float(v[-1]))


def join(levels, length, passes, slope=SLOPE, step=CL.STEP):
    """The edges' cross level with one value at every node for the edges a tram passes between there: the median of
    theirs, each edge kept within the ramp of `slope` from it (the module's text)."""
    d = slope * 1e5
    mids, of = [], {}   # each group's value in its own frame; (edge, end) -> (group, its sign as the edge is drawn)
    for side in groups(passes):
        # (in one frame: a tram running through reads the same value on both sides)
        vals = sorted(sd * _leaving(levels[e], end) for (e, end), sd in side.items())
        m = len(vals)
        mids.append(vals[m // 2] if m % 2 else (vals[m // 2 - 1] + vals[m // 2]) / 2)
        for (e, end), sd in side.items():
            of[(e, end)] = (len(mids) - 1, sd * (1 if end == 0 else -1))
    # an edge too short for the ramp between its two nodes' values: the two give way to each other, half each, until
    # every edge can ramp from one to the other (3.6 m of track between two switches whose values differ by 29 mm)
    short = [e for e in range(len(levels)) if (e, 0) in of and (e, 1) in of]
    for _ in range(50):
        moved = False
        for e in short:
            (g0, f0), (g1, f1) = of[(e, 0)], of[(e, 1)]
            over = abs(f0 * mids[g0] - f1 * mids[g1]) - d * length[e]
            if over > 1 and g0 != g1:
                give = math.copysign(over / 2, f0 * mids[g0] - f1 * mids[g1])
                mids[g0] -= give * f0
                mids[g1] += give * f1
                moved = True
        if not moved:
            break
    target = {k: f * mids[g] for k, (g, f) in of.items()}
    out = []
    for e, v in enumerate(levels):
        g0, g1 = target.get((e, 0)), target.get((e, 1))
        if not v and not g0 and not g1:
            out.append(v)
            continue
        v = list(v) if v else [0] * (int(length[e] / step) + 2)
        for k in range(len(v)):
            t = min(k * step, length[e])
            lo, hi = -math.inf, math.inf
            if g0 is not None:
                lo, hi = max(lo, g0 - d * t), min(hi, g0 + d * t)
            if g1 is not None:
                lo, hi = max(lo, g1 - d * (length[e] - t)), min(hi, g1 + d * (length[e] - t))
            # (should the two nodes' values still lie farther apart than the edge can ramp: half-way)
            v[k] = int(round((lo + hi) / 2 if lo > hi else min(max(v[k], lo), hi)))
        out.append(v if any(v) else None)
    return out


REACH, SIGMA, SPREAD, TRACKS = 12.0, 5.0, 5.0, 3  # m, m, m, tracks: the surface round a point (`surface`)
STEP0, FALL = 0.12, 0.04  # m, and m a metre: a track farther off this one in height is on another surface
APART, ALONG = 1.0, 3.0   # m: tracks this far apart across are two (a switch's legs are one); the tracks counted lie
                          # within this far along
BUMP = 0.010              # m: tracks side by side whose cross levels, as read, lie farther apart than this are a bump


def surface(city, levels, step=CL.STEP):
    """(the edges' cross levels with the samples in a common area replaced by the surface's fall across the track, the
    metres replaced). levels: each edge's as read (None: level); a sample is in a common area where TRACKS and more
    tracks lie side by side over SPREAD m round it, on track the rule holds on (not grass or ballast, not by a span), and
    is replaced where those tracks' readings there lie over BUMP apart."""
    from scipy.spatial import cKDTree
    T = city.T
    px, py, pz, pc, pu, pv = [], [], [], [], [], []
    for e, line in enumerate(T.lines):
        L = T.length[e]
        ts = np.arange(0.0, L + 1e-9, city.step)
        qs, vectors = chords(line, ts, L)
        for t, (x, y), (dx, dy) in zip(ts.tolist(), qs.tolist(), vectors.tolist()):
            z = city.height(e, t)
            if z is not None:
                m = math.hypot(dx, dy) or 1
                px.append(x)
                py.append(y)
                pz.append(z)
                pc.append(level_at(levels[e], t, step, L))
                pu.append(dx / m)
                pv.append(dy / m)
    if not px:
        return list(levels), 0.0
    px, py, pz, pc, pu, pv = (np.array(x) for x in (px, py, pz, pc, pu, pv))
    tree = cKDTree(np.c_[px, py])
    out, metres = [], 0.0
    for e, line in enumerate(T.lines):
        L = T.length[e]
        n = int(L / step) + 2
        ts = np.minimum(np.arange(n) * step, L)
        open_bed = [(a, b) for a, b, st, *_ in (city.styles[e] if city.styles else ()) if st in CL.OPEN_BED]
        spans = [(a - CL.NEAR_SPAN, b + CL.NEAR_SPAN) for a, b in (city.spans[e] if city.spans else ())]
        v = np.array([level_at(levels[e], float(t), step, L) for t in ts])
        got = False
        qs, vectors = chords(line, ts, L)
        for k, (t, (x, y), (dx, dy)) in enumerate(zip(ts, qs.tolist(), vectors.tolist())):
            z0 = city.height(e, float(t))
            if z0 is None or any(a <= t <= b for a, b in open_bed + spans):
                continue
            m = math.hypot(dx, dy) or 1
            dx, dy = dx / m, dy / m
            idx = np.array(tree.query_ball_point((x, y), REACH))
            ox, oy, oz = px[idx] - x, py[idx] - y, pz[idx]
            d = np.hypot(ox, oy)
            keep = np.abs(oz - z0) <= STEP0 + FALL * d
            ox, oy, oz, d, idx = ox[keep], oy[keep], oz[keep], d[keep], idx[keep]
            lat = -ox * dy + oy * dx
            beside = np.abs(ox * dx + oy * dy) <= ALONG
            here = np.sort(lat[beside])
            if len(here) < TRACKS or here[-1] - here[0] < SPREAD or 1 + int((np.diff(here) > APART).sum()) < TRACKS:
                continue
            # (the tracks' readings there, as this edge is drawn: a track drawn the other way reads the other sign)
            as_ours = pc[idx[beside]] * np.sign(pu[idx[beside]] * dx + pv[idx[beside]] * dy)
            if max(as_ours.max(), v[k]) - min(as_ours.min(), v[k]) <= BUMP:
                continue
            w = np.exp(-d * d / (4 * SIGMA ** 2))  # (the square root of the weight: the fit squares it)
            co = np.linalg.lstsq(np.c_[np.ones(len(d)), ox, oy] * w[:, None], oz * w, rcond=None)[0]
            c = float(np.clip(-(-co[1] * dy + co[2] * dx) * CL.GAUGE, -CANT_MAX, CANT_MAX))
            v[k] = c if abs(c) >= CL.FLANK * CL.GAUGE else 0.0
            got = True
            metres += step if k < n - 1 else 0.0
        if got:
            v = CL.ramp(v, SLOPE * step)
            ints = [int(round(x * 1e5)) for x in v]
            out.append(ints if any(ints) else None)
        else:
            out.append(levels[e])
    return out, metres


def steps(levels, passes, limit=0.002):
    """The passes where the two edges' cross level at their node differs by over `limit` m: [(metres, edge, end, edge,
    end)], the largest first."""
    out = []
    for k in range(0, len(passes), 4):
        a, ea, b, eb = passes[k:k + 4]
        d = abs(_leaving(levels[a], ea) + _leaving(levels[b], eb)) * 1e-5
        if d > limit:
            out.append((d, a, ea, b, eb))
    return sorted(out, reverse=True)


def check(levels, line, key="path", length=None):
    """A built line's cross level against the edges' along its route (`key`: path, or pathBack with its route):
    {samples, same: within 2 mm, tilted: those the line tilts 2 mm and more, tilted_same, worst: (metres, s), and, for
    the path, alone: the samples where the line has no opposite route beside it, alone_tilt: of them those an edge
    tilts 2 mm and more, pair_worst}. A line knows one track beside it, its own way back; an edge every track: where
    another line's track runs beside a line's only track the pair tilts and the line stays level."""
    pieces = line["route"][key]
    mine = line["crossLevel"].get(key) or []
    off = line["heights"].get("backOff") if key == "path" else None
    along = edge_lists.Along(pieces)
    r = {"samples": len(mine), "same": 0, "tilted": 0, "tilted_same": 0, "worst": (0.0, None), "alone": 0, "alone_tilt": 0,
         "pair_worst": (0.0, None)}
    for k, v in enumerate(mine):
        hit = along.at(k * CL.STEP)
        if not hit:
            continue
        a, b = v * 1e-5, level_at(levels[hit[0]], hit[1], length=length and length[hit[0]]) * hit[2]
        d = abs(a - b)
        r["same"] += d <= 0.002
        if abs(a) >= 0.002:
            r["tilted"] += 1
            r["tilted_same"] += d <= 0.002
        if d > r["worst"][0]:
            r["worst"] = (d, k * CL.STEP)
        if off is not None and (k >= len(off) or off[k] is None):
            r["alone"] += 1
            r["alone_tilt"] += abs(b) >= 0.002
        elif d > r["pair_worst"][0]:
            r["pair_worst"] = (d, k * CL.STEP)
    return r


def runs(levels, line, key="path", length=None):
    """The stretches of a line's route where its cross level and the edges' differ by over 2 mm, the largest first:
    [(s0, s1, the largest difference in metres, the line's there, the edges' there, the line alone there)]."""
    mine = line["crossLevel"].get(key) or []
    off = line["heights"].get("backOff") if key == "path" else None
    along = edge_lists.Along(line["route"][key])
    out, cur = [], None
    for k, v in enumerate(mine):
        hit = along.at(k * CL.STEP)
        a, b = v * 1e-5, (level_at(levels[hit[0]], hit[1], length=length and length[hit[0]]) * hit[2] if hit else 0.0)
        d = abs(a - b)
        if d <= 0.002:
            cur = None
            continue
        if cur is None:
            cur = [k * CL.STEP, k * CL.STEP, 0.0, a, b, True]
            out.append(cur)
        cur[1] = k * CL.STEP
        cur[5] = cur[5] and off is not None and (k >= len(off) or off[k] is None)
        if d > cur[2]:
            cur[2:5] = d, a, b
    return sorted((tuple(r) for r in out), key=lambda r: -r[2])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--jobs", type=int, default=os.environ.get("TRAM_CITY_JOBS", "1"), help="maximum workers for independent directed paths")
    ap.add_argument("--written", action="store_true", help="the values data/city.crosslevel.json has as read, not worked out again (joined again)")
    ap.add_argument("--list", type=int, default=0, help="with --check: each line's N largest differing stretches")
    ap.add_argument("--check", action="store_true", help="compare with each built line's crossLevel along its route; write nothing")
    ap.add_argument("--lines", help="with --check: these lines only, and only the edges their routes run")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import time
    t0 = time.time()
    city = City()
    n = len(city.T.lines)
    lines = {}
    # (the built lines only for --check: the city's build reads none, a rebuild writes them after it, #1208)
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "line*.json")) if args.check else (), key=lambda q: (len(q), q)):
        m = re.fullmatch(r"line(\d+)\.json", os.path.basename(p))
        if m and (not args.lines or m.group(1) in args.lines.split(",")):
            with open(p, encoding="utf-8") as f:
                lines[m.group(1)] = json.load(f)
    todo = range(n)
    P = city.g["passes"]
    if args.check and args.lines:
        todo = {x[0] for L in lines.values() for key in ("path", "pathBack") for x in L["route"].get(key) or []}
        # (with the edges a tram passes onto from them: a node's value is theirs too)
        todo = sorted(todo | {P[k + j] for k in range(0, len(P), 4) for j in (0, 2) if P[k] in todo or P[k + 2] in todo})
    print(f"the city read in {time.time() - t0:.0f} s; {len(todo)} edges")
    levels = [None] * n
    if args.written:
        with open(OUT, encoding="utf-8") as f:
            doc = json.load(f)
        if doc["graph"] != city.build:
            sys.exit(f"{os.path.relpath(OUT, ROOT)} is of graph {doc['graph']}, the graph is {city.build}: write it first")
        levels, todo = doc.get("asRead") or doc["crossLevel"], ()
    folder = city_cache.directory("cross-level") if not (args.check or args.written) else None
    fill_levels(city, todo, levels, args.jobs, t0, path_store(folder) if folder else None)
    read, length = levels, city.T.length
    levels, common = surface(city, read)
    print(f"one surface where {TRACKS} and more tracks lie together: {common / 1000:.1f} km of track take its fall; {time.time() - t0:.0f} s", flush=True)
    levels = join(levels, length, P)
    tilted = sum(sum(1 for x in v if abs(x) >= 200) for v in levels if v) * CL.STEP / 1000
    print(f"the tracks' cross level ({city.build}): {sum(1 for v in levels if v)} edges tilt, {tilted:.1f} km by 2 mm and more; "
          f"{time.time() - t0:.0f} s")
    was, now = steps(read, P), steps(levels, P)
    print(f"where a tram passes from one edge onto another ({len(P) // 4} passes) the two differed by over 2 mm at {len(was)} as read "
          f"(the largest {was[0][0] * 1000:.0f} mm), at {len(now)} joined" if was else "no pass where the two edges differ")
    for d, a, ea, b, eb in now[:args.list]:
        print(f"   {d * 1000:.0f} mm: edge {a} ({length[a]:.1f} m) end {ea} - edge {b} ({length[b]:.1f} m) end {eb}")
    if args.check:
        print("| line | route | samples | within 2 mm | where the line tilts 2 mm and more: within 2 mm | the largest difference | "
              "the line alone there (no opposite route): samples, of them an edge tilts | the largest where the line has its pair |\n"
              "|---|---|---|---|---|---|---|---|")
        for ln, L in lines.items():
            for key in ("path", "pathBack"):
                if not L["route"].get(key) or not L["crossLevel"].get(key):
                    continue
                r = check(levels, L, key, length)
                at = lambda w: f"{w[0] * 1000:.0f} mm" + (f" at s {w[1]:.0f}" if w[1] is not None else "")  # noqa: E731
                print(f"| {ln} | {'ours' if key == 'path' else 'the other way'} | {r['samples']} | {r['same']} "
                      f"({100 * r['same'] / max(1, r['samples']):.1f} %) | {r['tilted_same']} of {r['tilted']} | {at(r['worst'])} | "
                      + (f"{r['alone']}, {r['alone_tilt']} | {at(r['pair_worst'])} |" if key == "path" else " | |"))
        for ln, L in lines.items() if args.list else ():
            for key in ("path", "pathBack"):
                if not L["route"].get(key) or not L["crossLevel"].get(key):
                    continue
                rs = runs(levels, L, key, length)
                print(f"line {ln} {'ours' if key == 'path' else 'the other way'}: {len(rs)} stretches differ, "
                      f"{sum(r[1] - r[0] + CL.STEP for r in rs):.0f} m")
                for s0, s1, d, a, b, alone in rs[:args.list]:
                    print(f"   s {s0:.0f}-{s1:.0f}: {d * 1000:.0f} mm (the line {a * 1000:+.0f}, the edges {b * 1000:+.0f})"
                          + (", the line alone there" if alone else ""))
        return 0
    doc = {"format": FORMAT, "graph": city.build, "step": CL.STEP, "unit": 1e-5, "crossLevel": levels, "asRead": read}
    doc["provenance"] = sources.stamp("edge_cross_level.py", {"crossLevel": sources.single("terrain", "ipr-dtm", sum(1 for v in levels if v), "edges")})
    doc["attribution"] = sources.attribution(doc["provenance"])
    with replacing(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
