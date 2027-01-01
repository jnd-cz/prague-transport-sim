# SPDX-License-Identifier: AGPL-3.0-or-later
"""A lower road or walk drawn on the street, track or deck over it: where, and how much (#1638).

    python -P -E tools/bench/street_over_decks.py [--root DIR] [--at X,Y [--reach M]] [--jobs N] [--list N] [--json OUT]
    python -P -E tools/bench/street_over_decks.py --places [--root DIR]
    python -P -E tools/bench/street_over_decks.py --beside [--root DIR] [--at X,Y [--reach M]] [--jobs N] [--list N] [--json OUT]

The survey has every area of level 1 or more over the ground (data/city.dtm.json, drawn by tools/tile_decks.py), and
the tiles' ground (data/tiles/TILE.ground.bin) one level a place. Every STEP m under those areas, the ground's highest
triangle is a fault where all of these hold:

- it shows a road or a walk (KIND: the survey's class under it, a track's bed is none);
- it stands at an upper surface or over it (LOW under it at the most), so it hides it, and tools/tile_decks.py leaves
  that surface out where the ground "holds" it;
- no upper surface within SAME m of its height is of its own kind (a bridge's outline, `deck`, says nothing: it counts
  only where nothing else is there);
- it stands RAISED m or more over IPR's bare raster: something passes below;
- no level-0 road or walk of the survey stands within SAME m of it: its surface was lifted off its own height. A street
  at grade over a passage of its own level (-1) is the street, though its track is an area of level 1: Milady
  Horákové (-1658, 1093), and Libeňský most (3284, 1350).

Without RAISED the survey's double areas count too: 4,747 m2 of data 2026-12-28a where an area of level 1 lies on the
ground itself and nothing passes under it (#732).
Exit 0: a measure.

--places: whether the street over a passage is whole, at data/truth.json's groundPlaces with `over` lines (from, to,
`why`), on the built tiles, what the page draws: along each line the highest of the ground and the decks' tops
(data/tiles/TILE.objects.bin) stays within STEP_UP m from point to point, and within REACH of the place no more than
HOLES m2 of the survey's streets and tracks of level 1 and above have neither within SAME m of their height. The same
m2 within PLACE m of every passage of data/truth.json's streetsOverPassages. The old
cover (#824) was a stop-gap for a street with such a gap, over Divadelní and at Slánská; #1638 removed it.
tools/test_street_over_decks.py runs it. Exit 1 where one fails.

--beside: the other way round, a street beside a deck that is drawn towards the floor of the passage under it: every
STEP m within BESIDE m of the upper surfaces, what is drawn on a surveyed level-0 street or track (a railway's yard has
rules of its own) SUNK m or more under both the survey's own surface there and IPR's raster. Not where the raster 1, 2 or
3 m further out from the deck is nearer the drawn height: at a wall's foot both climb the wall. And its opposite, humps:
SUNK m or more over the raster at all three. A rule that raises streets should not make more of them. The street
surface is one level a place, and ran down to the floor over some 4 m (tools/ground_mesh.py off_the_floor). What only
the survey has higher is not counted: by many decks its outline takes the deck's own top. What is left has other causes too: 16 m from the decks there are as many m2 a metre out as
the city has anywhere. A measure, exit 0."""
import argparse
import collections
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

STEP = 0.5     # m between the points
LOW = 0.12     # m: tools/tile_decks.py COVERED: the ground this near a deck's top takes its place
SAME = 0.6     # m: an upper surface this near the ground's height is the one the ground shows
RAISED = 1.0   # m over IPR's raster
STEP_UP = 0.5   # m: --places: from one point of a line to the next, LINE m on (a kerb or a median's edge at most)
CRACK = 0.03   # m: beside a line's point (the hairline where a deck meets the ground is no hole)
LINE = 0.25    # m
BESIDE = 4.0   # m: --beside: as far as the street surface runs down to a floor
SUNK = 0.4     # m
HOLES = 3.0    # m2: --places: no more of a place's upper streets without a surface
# --places: gaps that are known faults, {place: (m2, where it is logged)}: the check names them, and fails when one has
# grown, or has closed and is still listed here
KNOWN = {"Na Veselí": (274.5, "the survey's roads 14956 and 14957 with their sidewalks at 257 m: tools/tile_decks.py leaves them out, since the "
                                 "wire as built, 5.34 m over the rails under them, would touch them: #732")}
PLACE = 40.0   # m: faults this near are one place
KIND = {"road": "road", "parking": "road", "sidewalk": "walk", "cycle": "walk", "paved": "walk", "island": "walk",
        "platform": "walk", "median": "walk", "tram": "track", "rail": "track"}


def wrong(z, cls, lidar, up_z, up_cls):
    """Whether the ground at a point (height z, survey class cls, IPR's raster there) hides one of the upper surfaces
    over it (heights up_z, classes up_cls) with another kind: that surface's class, or None."""
    k = KIND.get(cls)
    if k not in ("road", "walk") or not z - lidar >= RAISED:
        return None
    up = [(u, c) for u, c in zip(up_z, up_cls) if c != "deck"] or list(zip(up_z, up_cls))
    hid = [(u, c) for u, c in up if z >= u - LOW]
    if not hid or any(KIND.get(c) == k and abs(u - z) < SAME for u, c in up):
        return None
    return max(hid)[1]


def places(points, reach=PLACE):
    """Faults [(x, y, ...)] by place: lists, those within `reach` m of one another together, the largest first."""
    if not points:
        return []
    import shapely
    xy = np.asarray([p[:2] for p in points], float)
    zone = shapely.union_all(shapely.buffer(shapely.points(np.unique(np.round(xy / 4) * 4, axis=0)), reach / 2 + 3, quad_segs=2))
    parts = shapely.get_parts(zone)
    pi, gi = shapely.STRtree(parts).query(shapely.points(xy), predicate="within")
    by = collections.defaultdict(list)
    for p, g in zip(pi.tolist(), gi.tolist()):
        by[g].append(points[p])
    return sorted(by.values(), key=len, reverse=True)


_W = {}


def start(root):
    import tile_decks
    import tile_objects
    import wall_lines
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        areas = json.load(f)["areas"]
    _W["decks"] = tile_decks.Decks(areas)
    with open(os.path.join(root, "data", "tiles.json"), encoding="utf-8") as f:
        _W["ground"] = tile_objects.CityGround(json.load(f), root)
    # (the level-0 roads and walks by the same reader, which takes the levels over 0)
    _W["own"] = tile_decks.Decks([dict(a, l=1) for a in areas if a.get("l", 0) == 0 and KIND.get(a.get("c")) in ("road", "walk")])
    _W["lidar"] = wall_lines.ipr_lidar()


def box_of(b):
    """The faults in a box, [(x, y, upper class, drawn class, m over the upper's nearest, m over the lidar)]."""
    import shapely
    D, area = _W["decks"], shapely.box(*b)
    near = [D.polys[j].intersection(area) for j in D.tree.query(area, predicate="intersects").tolist() if D.cls[j] != "roof"]
    near = shapely.union_all([g for g in near if not g.is_empty]) if near else None
    if near is None or near.is_empty:
        return [], 0
    X, Y = (v.ravel() for v in np.meshgrid(np.arange(b[0] + STEP / 2, b[2], STEP), np.arange(b[1] + STEP / 2, b[3], STEP)))
    m = shapely.contains_xy(near, X, Y)
    X, Y = X[m], Y[m]
    if not len(X):
        return [], 0
    pt, z, _, cls = _W["ground"].levels(X, Y)
    o = np.lexsort((z, pt))
    o = o[np.r_[pt[o][1:] != pt[o][:-1], True]] if len(o) else o
    pt, z, cls = pt[o], z[o], cls[o]
    k = np.isin(cls, [c for c, v in KIND.items() if v in ("road", "walk")])
    pt, z, cls = pt[k], z[k], cls[k]
    if not len(pt):
        return [], len(X)
    X_, Y_ = X[pt], Y[pt]
    g = np.asarray(_W["lidar"](X_, Y_), float)
    pi, _, oz = _W["own"].hits(X_, Y_)
    own = np.zeros(len(X_), bool)
    own[pi[np.abs(oz - z[pi]) < SAME]] = True
    pi, di, uz = D.hits(X_, Y_)
    ups = collections.defaultdict(list)
    for p, d, u in zip(pi.tolist(), di.tolist(), uz.tolist()):
        ups[p].append((u, D.cls[d]))
    out = []
    for p, u in ups.items():
        c = None if own[p] else wrong(z[p], str(cls[p]), g[p], *zip(*u))
        if c:
            out.append((float(X_[p]), float(Y_[p]), c, str(cls[p]), float(z[p] - g[p])))
    return out, len(X)


def sunk(z, own, lidar, on=None):
    """Whether a street drawn at z lies SUNK under both the survey's own surface and the raster. `on` (n, m): the raster
    further out, none of it nearer the drawn height."""
    to = np.minimum(own, lidar)
    return (to - z >= SUNK) & (True if on is None else ~(np.asarray(on) < ((to + z) / 2)[:, None]).any(axis=1))


def hump(z, on):
    """Whether a street drawn at z lies SUNK over the raster everywhere further out (n, m)."""
    return (z[:, None] - on >= SUNK).all(axis=1)


def start_beside(root):
    import shapely
    start(root)
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        A = json.load(f)["areas"]
    ids = [i for i, a in enumerate(A) if a.get("l", 0) == 0 and KIND.get(a.get("c")) and a["c"] != "rail" and len(a["r"]) >= 3
           and all(q[2] is not None for q in a["r"])]
    _W.update(areas=A, ids=ids, boxes=shapely.STRtree([shapely.box(*np.min([q[:2] for q in A[i]["r"]], 0),
                                                                   *np.max([q[:2] for q in A[i]["r"]], 0)) for i in ids]))


def beside_box(b):
    """--beside in a box: [(x, y, the survey's class, the drawn class, m under the lower of the two; None: a hump)], and the points."""
    import shapely
    import ground_mesh
    D, area = _W["decks"], shapely.box(*b)
    up = [D.polys[j] for j in D.tree.query(area.buffer(BESIDE), predicate="intersects").tolist() if D.cls[j] != "roof"]
    if not up:
        return [], 0
    up = shapely.union_all(up)
    ring = up.buffer(BESIDE).difference(up).intersection(area)
    if ring.is_empty:
        return [], 0
    X, Y = (v.ravel() for v in np.meshgrid(np.arange(b[0] + STEP / 2, b[2], STEP), np.arange(b[1] + STEP / 2, b[3], STEP)))
    m = shapely.contains_xy(ring, X, Y)
    X, Y = X[m], Y[m]
    s = ground_mesh.SurveySurface({"areas": _W["areas"]}, [_W["ids"][j] for j in _W["boxes"].query(ring, predicate="intersects").tolist()])
    pt, z, _, cls = _W["ground"].levels(X, Y) if len(X) else ([], [], [], [])
    if not len(pt) or s.tree is None:
        return [], len(X)
    o = np.lexsort((z, pt))
    o = o[np.r_[pt[o][1:] != pt[o][:-1], True]]
    X, Y, z, cls = X[pt[o]], Y[pt[o]], z[o], np.asarray(cls)[o]
    # (of the survey's areas at a point, the one nearest the drawn height)
    pi, ti = s.tree.query(shapely.points(X, Y), predicate="intersects")
    own = ground_mesh.plane(s.tris[ti], X[pi], Y[pi])
    o = np.lexsort((np.abs(own - z[pi]), pi))
    o = o[np.r_[True, pi[o][1:] != pi[o][:-1]]] if len(o) else o
    pi, ti, own = pi[o], ti[o], own[o]
    zl = np.asarray(_W["lidar"](X[pi], Y[pi]), float)
    at = shapely.get_coordinates(shapely.shortest_line(up, shapely.points(X[pi], Y[pi]))).reshape(-1, 2, 2)
    n = (at[:, 1] - at[:, 0]) / np.maximum(np.hypot(*(at[:, 1] - at[:, 0]).T), 1e-9)[:, None]
    on = np.column_stack([np.asarray(_W["lidar"](X[pi] + d * n[:, 0], Y[pi] + d * n[:, 1]), float) for d in (1.0, 2.0, 3.0)])
    low, over = sunk(z[pi], own, zl, on), hump(z[pi], on)
    return [(float(X[p]), float(Y[p]), _W["areas"][s.area[t]]["c"], str(cls[p]), None if h else float(min(u, w) - z[p]))
            for p, t, u, w, h in zip(*(v[low | over] for v in (pi, ti, own, zl, over)))], len(X)


class Drawn:
    """What the page draws at a point: the tiles' ground and their decks' triangles."""

    def __init__(self, root):
        import shapely
        import tile_objects
        with open(os.path.join(root, "data", "tiles.json"), encoding="utf-8") as f:
            self.index = json.load(f)
        self.root, self.ground, self.tiles, self.shapely = root, tile_objects.CityGround(self.index, root), {}, shapely

    def _decks(self, t):
        import tile_decks
        import tile_file
        if t["name"] not in self.tiles:
            got = None
            if tile_decks.LAYER in t:
                h, b = tile_file.read(t["name"], tile_decks.LAYER, self.root)
                P = np.frombuffer(b, "<f4").reshape(-1, 3, 3).astype(float) + np.asarray(h["o"], float)
                flat = self.shapely.polygons(P[:, :, :2])
                P, flat = P[self.shapely.area(flat) > 1e-6], flat[self.shapely.area(flat) > 1e-6]
                got = P, self.shapely.STRtree(flat)
            self.tiles[t["name"]] = got
        return self.tiles[t["name"]]

    def heights(self, x, y):
        """[[height, ...] per point] of every surface drawn there."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = [[] for _ in x]
        pt, z, *_ = self.ground.levels(x, y)
        for p, h in zip(pt.tolist(), z.tolist()):
            out[p].append(h)
        for t in self.index["tiles"]:
            b = t["box"]
            # (a triangle lies in its middle's tile, and may reach over the border)
            k = np.flatnonzero((x > b[0] - 5) & (x < b[2] + 5) & (y > b[1] - 5) & (y < b[3] + 5))
            got = self._decks(t) if len(k) else None
            if got is None:
                continue
            P, tree = got
            pi, ti = tree.query(self.shapely.points(x[k], y[k]), predicate="intersects")
            a, u, v = P[ti, 0], P[ti, 1] - P[ti, 0], P[ti, 2] - P[ti, 0]
            dx, dy = x[k][pi] - a[:, 0], y[k][pi] - a[:, 1]
            d = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
            z = a[:, 2] + (dx * v[:, 1] - dy * v[:, 0]) / d * u[:, 2] + (dy * u[:, 0] - dx * u[:, 1]) / d * v[:, 2]
            for p, h in zip(k[pi].tolist(), z.tolist()):
                out[p].append(h)
        return out


def whole(place, drawn, decks):
    """(the lines' largest steps {name: m}, the m2 of upper street with nothing drawn at its height, the m2 of upper street
    looked at) of a place."""
    steps = {}
    for q in place["over"]:
        a, b = np.asarray(q["from"], float), np.asarray(q["to"], float)
        n = max(2, int(np.hypot(*(b - a)) / LINE) + 1)
        P = a + np.linspace(0, 1, n)[:, None] * (b - a)
        near = [drawn.heights(P[:, 0] + dx, P[:, 1] + dy) for dx, dy in ((0, 0), (CRACK, CRACK), (-CRACK, -CRACK), (CRACK, -CRACK), (-CRACK, CRACK))]
        top = [max((z for h in at for z in h), default=float("nan")) for at in zip(*near)]
        step = np.abs(np.diff(top))
        steps[q["name"]] = float(np.max(step)) if np.isfinite(step).all() else float("inf")
    (cx, cy), r = place["at"], place["reach"]
    X, Y = (v.ravel() for v in np.meshgrid(np.arange(cx - r, cx + r, STEP), np.arange(cy - r, cy + r, STEP)))
    k = np.hypot(X - cx, Y - cy) <= r
    X, Y = X[k], Y[k]
    pi, di, z = decks.hits(X, Y)
    up = np.array([KIND.get(decks.cls[d]) is not None for d in di.tolist()], bool)
    pi, z = pi[up], z[up]
    have = drawn.heights(X, Y)
    hole = {p for p, h in zip(pi.tolist(), z.tolist()) if not any(abs(v - h) <= SAME for v in have[p])}
    return steps, len(hole) * STEP * STEP, len(set(pi.tolist())) * STEP * STEP


def check_places(root=ROOT, log=print):
    """--places: the faults, as text."""
    import tile_decks
    with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
        T = json.load(f)
    P = {k: v for k, v in T.get("groundPlaces", {}).items() if isinstance(v, dict) and v.get("over")}
    S = T.get("streetsOverPassages", {}).get("places", {})
    if not P or not S:
        return ["data/truth.json has no `over` lines in groundPlaces or no streetsOverPassages: nothing was checked"]
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as f:
        decks = tile_decks.Decks(json.load(f)["areas"])
    drawn, bad = Drawn(root), []
    for k, v in P.items():
        steps, m2, _ = whole(v, drawn, decks)
        log(f"  {k}: " + ", ".join(f"{n}: largest step {m:.2f} m" for n, m in steps.items()) + f"; {m2:g} m2 of upper street with no surface")
        bad += [f"{k}, {n}: a step of {m:.2f} m (limit {STEP_UP})" for n, m in steps.items() if not m <= STEP_UP]
        if m2 > HOLES:
            bad.append(f"{k}: {m2:g} m2 of the street over the passage with no surface (limit {HOLES:g})")
    for k, v in S.items():
        _, m2, seen = whole({"at": v["at"], "reach": PLACE, "over": []}, drawn, decks)
        known, where = KNOWN.get(k, (0, ""))
        log(f"  {k}: {m2:g} of {seen:g} m2 of upper street with no surface" + (f", a known fault ({where})" if known else ""))
        if not seen:
            bad.append(f"{k}: no upper street within {PLACE:g} m: nothing was checked")
        elif m2 > known + HOLES:
            bad.append(f"{k}: {m2:g} m2 of the street over the passage with no surface (limit {known + HOLES:g})")
        elif m2 < known - HOLES:
            bad.append(f"{k}: {m2:g} m2 with no surface, {known:g} in KNOWN: take it out or down there")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=ROOT, help="the checkout whose data/ is measured")
    ap.add_argument("--at", help="X,Y: this place alone")
    ap.add_argument("--reach", type=float, default=60.0, help="--at: m round it")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--list", type=int, default=20)
    ap.add_argument("--json")
    ap.add_argument("--places", action="store_true", help="the street over the passages of data/truth.json: whole or not")
    ap.add_argument("--beside", action="store_true", help="a street beside a deck drawn towards the floor under it")
    a = ap.parse_args(argv)
    if a.places:
        bad = check_places(a.root)
        print("\n".join(bad) or "the street over each passage is whole")
        return int(bool(bad))
    from multiprocessing import get_context
    with open(os.path.join(a.root, "data", "tiles.json"), encoding="utf-8") as f:
        boxes = [t["box"] for t in json.load(f)["tiles"] if "ground" in t]
    if a.at:
        x, y = (float(v) for v in a.at.split(","))
        r = a.reach
        boxes = [[max(b[0], x - r), max(b[1], y - r), min(b[2], x + r), min(b[3], y + r)] for b in boxes]
        boxes = [b for b in boxes if b[0] < b[2] and b[1] < b[3]]
    with get_context("spawn").Pool(min(a.jobs, len(boxes)), start_beside if a.beside else start, (a.root,)) as pool:
        got = pool.map(beside_box if a.beside else box_of, boxes, chunksize=4)
    bad, n = [p for g, _ in got for p in g], sum(k for _, k in got)
    m2 = STEP * STEP
    humps = [p for p in bad if a.beside and p[4] is None]
    bad = [p for p in bad if p[4] is not None]
    rows = []
    for q in places(bad):
        xy = np.asarray([p[:2] for p in q])
        rows.append({"at": np.round(xy.mean(0)).astype(int).tolist(), "m2": len(q) * m2,
                     "under both m" if a.beside else "over the lidar m": round(float(np.median([p[4] for p in q])), 1),
                     "surveyed <- drawn" if a.beside else "hidden <- drawn": {f"{u} <- {d}": k * m2 for (u, d), k in
                                         collections.Counter((p[2], p[3]) for p in q).most_common(4)}})
    what = (f"within {BESIDE:g} m of the survey's upper surfaces; streets sunk beside them" if a.beside else
            "under the survey's upper surfaces; a lower road or walk drawn on them")
    print(f"{n * m2:,.0f} m2 {what}: {len(bad) * m2:,.0f} m2 "
          f"at {len(rows)} places, {sum(r['m2'] >= 5 for r in rows)} of 5 m2 or more")
    for r in rows[:a.list]:
        print(f"  {r['at']}: {r['m2']:.0f} m2, " + (f"{r['under both m']} m under the survey and the lidar, {r['surveyed <- drawn']}" if a.beside else
              f"{r['over the lidar m']} m over the lidar, {r['hidden <- drawn']}"))
    if a.beside:
        at = [(len(q) * m2, np.round(np.mean([p[:2] for p in q], 0)).astype(int).tolist()) for q in places(humps)]
        print(f"humps, {SUNK} m or more over the raster 1-3 m further out: {len(humps) * m2:,.0f} m2 at {len(at)} places, the largest "
              + ", ".join(f"{xy} {n:.0f} m2" for n, xy in at[:8]))
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"m2": len(bad) * m2, "humps m2": len(humps) * m2, "places": rows}, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
