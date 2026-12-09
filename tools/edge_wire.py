# SPDX-License-Identifier: AGPL-3.0-or-later
"""The contact wire's height over every edge of the city's track graph, from the build (#1059, #71): lower under a
structure, back up at 1 in 250, the bridge models' undersides lifted to the posted or legal clearance.

    python -P -E tools/edge_wire.py        # writes data/city.wire.json

The page derives this at every start along one line's route (src/buildings.js bridgeWire, src/wire.js), from the bridge
models near its tracks. Here the same rule (tools/wire.py, held to the page's by tools/test_wire_build.py) runs once over
every track of the city: what the tiles' overhead line hangs at, where a bridge model's underside comes up, and how
high the trams' space in a model reaches (the tiles' bridge models, the next step of #1059).

**From** the bridge models (Mosty 3D: data/city.geo.json and data/city.bld.bin, `k` 1), the graph's edges with their top
of rail (data/city.graph.json, data/city.heights.json), the clearances posted near the tracks
(data/city.structures.json `headroom`, tools/headroom.py) and those measured over the rails (data/truth.json
`measuredClearances`: the model there comes up as a whole until its underside is at the height measured,
tools/wire.py Ceilings.lift).

**The file:** `normal` (the wire's height where nothing is over it, src/models.js CONTACT_WIRE), `step` and `unit`;
`h`, by edge number, the wire's height over the rail head every `step` m from the edge's first node, for the edges
where it is anywhere lower than normal (the others have none: normal all along); `drops`, `lifts` and `impossible`,
the places as the page logs them ({x, y, under or from/to, wire, reach}); `lifted`, the models' lifted points [x, y, the
rail under it, the height asked for] in `unit`, one a square metre, for the tools that lift the models' corners;
a sixth value, the whole model's `shift` there in `unit` where a clearance was measured (0 elsewhere: tools/wire.py
Ceilings.lift); `low`, the low points the rule found along the tracks [x, y, the rail, the wire over it] in `unit`, and `roofs`, the
tracks' points [x, y] every `step` m where a structure stands in a span's or a pole's way (ROOF): a line's page makes
the same wire from these two and reads no bridge model for it (src/wire.js wireFromFile, #1145: on line 17 the same
within 1 mm at 20,060 points along the route and beside it, on line 9 at all but one of 28,540); `along`, the edges'
points where the wire is lower than normal [x, y, the rail, the wire over it] (x, y in m, the rest in `unit`), every
`step` m: what a page asks on a track it reads there, its own track's wire, the neighbours' brought to one height
(`share`); the low points answer only beside the tracks.
"""
import json
import math
import os
import sys
import time

import numpy as np

ROOF = (3.6, 7.2, 3.0)   # m over the rails from, to, and round a track's point: src/catenary.js's test for a span or a pole's top

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import wire  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.wire.json")
NORMAL = 5.34        # m: the contact wire over the top of rail (src/models.js CONTACT_WIRE)
TRACK_STEP = 1.5     # m: a track's points for the rule are this far apart at most (src/world.js: densify(t.p, 1.5))
SHARE_NEAR, SHARE_LEVEL = 4.5, 1.0   # m: tracks this near in plan, their rails this near in height, share the wire's height (`share`)
SHARE_ANGLE, SHARE_CROSS = 20.0, 0.5    # degrees, m: side by side, or where they cross (`abreast`)
SHARE_ROUNDS = 20    # (across a section: three tracks side by side and a junction's node hold in a few)


def densify(pts, z, step=TRACK_STEP):
    """A track's points and heights with a point every `step` m at most (linear between the points given)."""
    out, zs = [list(pts[0])], [z[0]]
    for i in range(1, len(pts)):
        (ax, ay), (bx, by) = pts[i - 1], pts[i]
        n = max(1, math.ceil(math.hypot(bx - ax, by - ay) / step))
        for k in range(1, n + 1):
            out.append([ax + (bx - ax) * k / n, ay + (by - ay) * k / n])
            zs.append(z[i - 1] + (z[i] - z[i - 1]) * k / n)
    return out, zs


def city_tracks(graph, heights):
    """[(edge, {smooth, z}, its points' metres along the edge)] for every edge with heights."""
    import tile_tracks
    import track_graph
    out = []
    for e in range(len(graph["edges"]["a"])):
        z = tile_tracks.heights_of(heights["z"][e])
        pts = track_graph.edge_points(graph, e)
        if z is None or len(pts) < 2:
            continue
        P = tile_tracks.edge_points(pts, z, heights["step"], [], None)
        sm, zs = densify([(p[0], p[1]) for p in P], [p[2] for p in P])
        out.append((e, {"smooth": sm, "z": zs}))
    return out


def indexes(tracks):
    own, near = wire.Segments(10), wire.Segments(4)
    for _, t in tracks:
        sm, zs = t["smooth"], t["z"]
        for i in range(1, len(sm)):
            own.add(sm[i - 1], sm[i], zs[i - 1], zs[i])
            near.add(sm[i - 1], sm[i])
    return own, near


def models_near(models, tracks, reach=wire.REACH + 0.05):
    """The bridge models' triangles any part of which lies within `reach` m of a track in plan: (n, 3, 3)."""
    import shapely
    tris = np.concatenate([P.reshape(-1, 3, 3) for P, k in models if k == 1 and len(P) >= 3]) if any(k == 1 for _, k in models) else np.zeros((0, 3, 3))
    if not len(tris):
        return tris
    tree = shapely.STRtree([shapely.LineString(t["smooth"]) for _, t in tracks])
    polys = shapely.polygons(tris[:, :, :2])
    # (a triangle on edge in plan, a wall, is no polygon with an area: its outline is asked instead)
    rings = shapely.linestrings(np.concatenate([tris[:, :, :2], tris[:, :1, :2]], axis=1))
    hit = np.zeros(len(tris), bool)
    for geoms in (polys, rings):
        hit[np.unique(tree.query(geoms, predicate="dwithin", distance=reach)[0])] = True
    return tris[hit]


def abreast(X, Y, Z, edge, step):
    """The pairs `share` holds together, of points every `step` m along the edges (numpy): (i, j, j1, t), point i
    against the other edge's piece j to j1 at t, the foot of its perpendicular there. A point a few metres ahead on a
    slope stands higher, and taking the lower of those, hop by hop, brought wires down to the least a collector reaches
    along whole streets: side by side the two run within SHARE_ANGLE of each other, their feet within SHARE_NEAR m and
    their rails there within SHARE_LEVEL m; tracks that cross are held where they cross, within SHARE_CROSS m (in a
    junction on a slope the feet on crossing tracks a few metres off stood lower)."""
    from scipy.spatial import cKDTree
    pairs = cKDTree(np.column_stack([X, Y])).query_pairs(SHARE_NEAR + step, output_type="ndarray")
    i, j = np.concatenate([pairs[:, 0], pairs[:, 1]]), np.concatenate([pairs[:, 1], pairs[:, 0]])
    j1 = np.minimum(j + 1, len(X) - 1)
    ok = (edge[i] != edge[j]) & (edge[j1] == edge[j]) & (j1 != j)
    i, j, j1 = i[ok], j[ok], j1[ok]
    dx, dy = X[j1] - X[j], Y[j1] - Y[j]
    t = ((X[i] - X[j]) * dx + (Y[i] - Y[j]) * dy) / np.maximum(dx * dx + dy * dy, 1e-9)
    inside = (t >= -0.02) & (t <= 1.02)      # (a node's point is both edges' end: its foot at 1.0000001 was no foot)
    t = np.clip(t, 0.0, 1.0)
    zf = Z[j] + (Z[j1] - Z[j]) * t
    far = np.hypot(X[j] + dx * t - X[i], Y[j] + dy * t - Y[i])
    i0 = np.where(edge[np.maximum(i - 1, 0)] == edge[i], np.maximum(i - 1, 0), i)
    i1 = np.where(edge[np.minimum(i + 1, len(X) - 1)] == edge[i], np.minimum(i + 1, len(X) - 1), i)
    ax, ay = X[i1] - X[i0], Y[i1] - Y[i0]
    cos = np.abs(ax * dx + ay * dy) / np.maximum(np.hypot(ax, ay) * np.hypot(dx, dy), 1e-9)
    ok = (inside & (far <= SHARE_NEAR) & (np.abs(zf - Z[i]) <= SHARE_LEVEL)
          & ((cos >= math.cos(math.radians(SHARE_ANGLE))) | (far <= SHARE_CROSS)))
    return i[ok], j[ok], j1[ok], t[ok]


def share(E, step):
    """The wires of tracks side by side and of a junction's at one height where either is lowered (the maintainer,
    2026-12-08, #1059: neighbouring tracks and the junction at Výtoň come to a common height, as a junction's rails do):
    `E` {edge: [xs, ys, rails, the wire over them]} (numpy, every `step` m along the edge), the wire lowered in place.
    Each track's own rule (tools/wire.py `over`) lowers a track beside a low point by its height above sea level only
    within BESIDE m of it, and climbs back over its own rail: neighbours' wires stood up to 0.39 m apart at batch N's
    lowered places. Here the points `abreast` of each other, one of them lowered by the structures' rule, take the lower
    of their wires above sea level, no lower than WIRE_MIN over their own rail, across the section until it holds (three
    tracks side by side, a junction's ends at a node); then along an edge the wire climbs back from there at WIRE_GRADE,
    as from any low point; and across once more. Returns (the points lowered, the largest drop, the most two such points stood apart
    before, after)."""
    keys = [e for e in E if len(E[e][0])]
    if not keys:
        return 0, 0.0, 0.0, 0.0
    at = np.cumsum([0] + [len(E[e][0]) for e in keys])
    X, Y, Z, V = (np.concatenate([E[e][k] for e in keys]) for k in range(4))
    edge = np.repeat(np.arange(len(keys)), np.diff(at))
    i, j, j1, t = abreast(X, Y, Z, edge, step)
    V0, floor, climb = V.copy(), Z + wire.WIRE_MIN, step * wire.WIRE_GRADE
    # (only where the structures' rule lowered one of the two: with every point a share lowered taking part, the rails'
    # differences along double tracks lowered 316 km of the city's track by up to 1.44 m)
    ok = (V0[i] < NORMAL - 0.005) | (V0[j] < NORMAL - 0.005) | (V0[j1] < NORMAL - 0.005)
    i, j, j1, t = i[ok], j[ok], j1[ok], t[ok]

    def apart(V):
        A = Z + V
        d = np.abs(A[i] - (A[j] + (A[j1] - A[j]) * t))
        # (a pair one of which stands on the least a collector reaches is as near as the rails let it)
        d = np.where((V[i] <= wire.WIRE_MIN + 0.001) | (np.minimum(V[j], V[j1]) <= wire.WIRE_MIN + 0.001), 0.0, d)
        return float(d.max()) if len(d) else 0.0
    before = apart(V0)
    # (across a section only, until it holds; along an edge only the climb back, once: the two taken round and round
    # together, a loop of edges (a junction, a double track's crossovers) came down by the few centimetres its edges'
    # rails differ at a shared node, or a double track's by its cant's change, each lap, and junctions on a slope to the
    # least a collector reaches: 1.35 m in six laps)
    def across(V):
        """Across a section until it holds: [the points that came down], the wire."""
        A = Z + V
        moved = np.zeros(len(A), bool)
        for _ in range(SHARE_ROUNDS):
            to = A.copy()
            np.minimum.at(to, i, A[j] + (A[j1] - A[j]) * t)
            to = np.minimum(A, np.maximum(to, floor))
            down = to < A - 0.0005
            if not down.any():
                break
            moved |= down
            A = to
        return moved, A - Z
    moved, V = across(V)
    for k in np.unique(edge[moved]).tolist():     # (the edge's wire back up at WIRE_GRADE from what came down)
        v = V[at[k]:at[k + 1]]
        for a in range(1, len(v)):
            v[a] = min(v[a], v[a - 1] + climb)
        for a in range(len(v) - 2, -1, -1):
            v[a] = min(v[a], v[a + 1] + climb)
    _, V = across(V)     # (what the climb brought down, its neighbours with it; once more round, a loop came down a lap)
    for k, e in enumerate(keys):
        E[e][3] = V[at[k]:at[k + 1]]
    drop = V0 - V
    return int((drop > 0.0005).sum()), float(drop.max()) if len(drop) else 0.0, before, apart(V)


def build(root=ROOT, log=print):
    """(the file's content, the Wire, the tracks)."""
    import sources
    import tile_objects
    t0 = time.time()

    def read(name):
        with open(os.path.join(root, "data", f"city.{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    graph, heights, geo, structures = (read(n) for n in ("graph", "heights", "geo", "structures"))
    for name, d in (("heights", heights), ("structures", structures)):
        if d.get("graph") != graph["build"]:
            sys.exit(f"data/city.{name}.json is of graph {d.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    with open(os.path.join(root, "data", geo["buildings"]["file"]), "rb") as f:
        models = tile_objects.decode_buildings(geo["buildings"], f.read())
    tracks = city_tracks(graph, heights)
    own, near = indexes(tracks)
    tris = models_near(models, tracks)
    log(f"{sum(1 for _, k in models if k == 1)} bridge models, {len(tris)} of their triangles within {wire.REACH + 0.05:.2f} m of a track ({time.time() - t0:.0f} s)")
    C = wire.Ceilings()
    for a, b, c in tris.tolist():
        wire.scan(C, own, near, tuple(a), tuple(b), tuple(c))
    with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
        measured = (json.load(f).get("measuredClearances") or {}).get("places") or []
    # (and the tunnels' roofs, tools/tile_tunnels.py: in a tube the wire hangs under the roof, lower where the street over
    # a box leaves it less than the wire's height. Under Trebenicka's roundabout, 4.6-5.7 m of street over the rails, the
    # wire at 5.34 m ran over the roof and through the ground, #1152. Read on IPR's raster, as the ground's build reads it.)
    import tile_tunnels
    lidar = tile_tunnels.lidar_or_none() if os.path.exists(os.path.join(root, "data", "city.dtm.json")) else None
    # (the boxes: a vault's wire, Vysehrad's, is left as it is until its real height is known)
    tubes = [p for p in tile_tunnels.city_plans(lidar, root)[0] if p.shape == "square"] if lidar is not None else []
    for p in tubes:
        for a, b, c in tile_tunnels.roof(p):
            wire.scan(C, own, near, a, b, c)
    lifted = C.lift(wire.headroom_at(structures.get("headroom")), wire.measured_at(measured))
    W = wire.make_wire([t for _, t in tracks], C, NORMAL)
    log(f"{C.count} points of the models and of {len(tubes)} tunnels' roofs over a collector, {len(lifted)} lifted; {len(W.low)} low points along the tracks ({time.time() - t0:.0f} s)")
    step, h, lowered = heights["step"], {}, 0.0
    import tile_tracks
    import track_graph
    E = {}
    for e, _ in tracks:
        z = tile_tracks.heights_of(heights["z"][e])
        pts = track_graph.edge_points(graph, e)
        acc = [0.0]
        for i in range(1, len(pts)):
            acc.append(acc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        s = np.minimum(np.arange(len(z)) * step, acc[-1])
        xs, ys = np.interp(s, acc, [p[0] for p in pts]), np.interp(s, acc, [p[1] for p in pts])
        E[e] = [xs, ys, np.asarray(z, float), wire.over_many(W, xs, ys, z)]
    n, worst, before, after = share(E, step)
    log(f"the wires of neighbouring tracks at one height: {n} points lowered, by {worst:.2f} m at most; two side by side "
        f"{before:.2f} m apart at most before, {after:.2f} m now ({time.time() - t0:.0f} s)")
    along = []
    for e, (xs, ys, z, v) in E.items():
        if float(v.min()) < NORMAL - 0.005:
            h[str(e)] = [int(round(x * 1000)) for x in v.tolist()]
            lowered += float((v < NORMAL - 0.005).sum()) * step
            along += [[round(x, 2), round(y, 2), int(round(zr * 1000)), int(round(w * 1000))]
                      for x, y, zr, w in zip(xs.tolist(), ys.tolist(), z.tolist(), v.tolist()) if w < NORMAL - 0.005]
    prov = sources.stamp("edge_wire.py", {"h": sources.single("structures", "mosty3d", len(h), "edges")})
    one = [[round(p["x"], 2), round(p["y"], 2), int(round(p["zr"] * 1000)), int(round(p["to"] * 1000)), int(round(p["z"] * 1000)),
            int(round(p.get("shift", 0) * 1000))] for cellp in W._near.values() for p in cellp]
    # (what a line's page makes the same wire from without the bridge models, #1145: the low points the rule found
    # along the tracks, and where a structure stands in a span's or a pole's way over a track, src/catenary.js)
    low = sorted([round(p["x"], 2), round(p["y"], 2), int(round(p["zr"] * 1000)), int(round(p["h"] * 1000))] for p in W.low)
    roofs = set()
    for e, _ in tracks:
        z = tile_tracks.heights_of(heights["z"][e])
        pts = track_graph.edge_points(graph, e)
        acc = [0.0]
        for i in range(1, len(pts)):
            acc.append(acc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        s = np.minimum(np.arange(len(z)) * step, acc[-1])
        xs, ys = np.interp(s, acc, [p[0] for p in pts]), np.interp(s, acc, [p[1] for p in pts])
        for x, y, zr in zip(xs.tolist(), ys.tolist(), np.asarray(z, float).tolist()):
            if C.lowest(x, y, zr + ROOF[0], zr + ROOF[1], ROOF[2]) is not None:
                roofs.add((round(x, 1), round(y, 1)))
    out = {"format": 1, "graph": graph["build"], "normal": NORMAL, "step": step, "unit": 0.001, "h": h,
           "drops": W.drops, "lifts": W.lifts, "impossible": W.impossible, "lifted": sorted(one),
           "low": low, "along": sorted(along), "roofs": sorted(map(list, roofs)),
           "provenance": prov, "attribution": sources.attribution(prov)}
    log(f"the wire lower than {NORMAL} m on {len(h)} edges, {lowered:.0f} m of track, at {len(W.drops)} places; "
        f"{len(W.lifts)} places with a model's underside lifted; {len(W.impossible)} lower than a collector reaches ({time.time() - t0:.0f} s)")
    return out, W, tracks


def main():
    import argparse
    from atomic import replacing
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out, W, _ = build()
    with replacing(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    for d in sorted(out["drops"], key=lambda d: d["under"]):
        print(f"  ({d['x']}, {d['y']}): a structure {d['under']} m over the rails, the wire {d['wire']} m, back to {NORMAL} m within {d['reach']} m")
    for d in out["lifts"]:
        print(f"  lifted at ({d['x']}, {d['y']}): from {d['from']} to {d['to']} m over the rails (clearance {d['mh']} m, {d['points']} points)")
    for d in out["impossible"]:
        print(f"  lower than a collector reaches at ({d['x']}, {d['y']}): {d['under']} m over the rails; the wire left as it is")
    print(f"wrote {os.path.relpath(OUT, ROOT)}: {os.path.getsize(OUT) / 1024:.0f} kB")


if __name__ == "__main__":
    sys.exit(main())
