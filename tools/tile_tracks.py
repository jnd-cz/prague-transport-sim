# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tracks cut to its 500 m tiles, each point with its top of rail and the rails' lean from the build (#715
stage D, #31): what the page draws a tile's rails from, so that Start needs only the window's tiles' tracks.

    python -P -E tools/tile_tracks.py    # the tiles' tracks layer (data/tiles/TILE.objects.bin), its part of data/tiles.json, the measure

**From** the city's track graph (data/city.graph.json: every edge's points) and its per-edge files: the top of rail
(data/city.heights.json, every `step` m from the edge's first node), the cross level and the cant (data/city.crosslevel.json,
data/city.cant.json: the rails' lean, + = the left rail lower as the edge is drawn) and the rails' lift over their bed
(data/city.styles.json `lift`).

**What the build now gives, that the page summed per edge at load** (src/cityRails.js over src/cityTracks.js: five
city-wide files read and 2,390 edges' rails made, 838 k triangles, whatever the window shows): at each of an edge's
points its height, the half gauge's rise of its left rail (`tilt`, m: -HALF * lean / RAIL_BASE, the lean held to
LEAN_MAX) and whether the piece's rails stand over their bed (their sides are drawn where the lift is over SIDES_FROM).

**Where a piece goes:** each segment of an edge to the tile its middle lies in; an edge's run of segments in one tile
is a piece, with both its end points (the point on a tile's border is in both tiles' pieces, so the rails meet).

**A tile's file** (tools/tile_file.py), beside its ground's: the header holds the origin `o` [x, y, z] (the tile's
middle, the points' mean height) and `pieces` [[edge, points, sides, m]] (m: metres along the edge of the piece's
first point); the payload Float32 x, y, z, tilt, lift per point of each piece in turn, x, y, z from `o` (lift: m
the rails stand over their bed there), and `wire` after them where the build has the contact wire's height
(data/city.wire.json, tools/edge_wire.py, #1059: m over the rail head there, lower under a structure). The index's
`layers.tracks.fields` names a point's values in their order; the page reads as many. With `layers.tracks.roofs` a
piece's record has a fifth value where a structure stands in a span's or a pole's way over its track: [[from, to], ...]
m along the edge (the wire file's `roofs`, the edge's points every `step` m that src/catenary.js's test hits, each
`step` long): src/tileOverhead.js draws no span there. (The wire's height alone told it from the wire's slow way back
to normal: 262 m round Slánská's bridge, where every span went, #1145.)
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
LAYER = "tracks"
HALF = 0.72          # m: a rail's centre from the track's line (src/world.js GAUGE_HALF)
RAIL_BASE = 1.5      # m: what the lean is measured over (src/route.js rollAt)
LEAN_MAX = 0.1       # m: the cant and the cross level together (tools/cant.py CANT_MAX)
SIDES_FROM = 0.03    # m: rails this far over their bed get their sides (src/world.js)
Z_TOL = 0.002        # m: a rail head off its profile by more than this between two points gets a point there (#1407)
LIFT_TOL = 0.005     # m: the same for the rails' lift over their bed (their sides' foot)


def roof_runs(pts, n, step, roofs):
    """[[from, to]] m along an edge under a structure: its points every `step` m (n of them, as tools/edge_wire.py
    walks them) whose place, to 0.1 m, is one of `roofs` (a set of (x, y)), each `step` m long, the touching ones one."""
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    s = np.minimum(np.arange(n) * step, acc[-1])
    xs, ys = np.interp(s, acc, [p[0] for p in pts]), np.interp(s, acc, [p[1] for p in pts])
    out = []
    for m, x, y in zip(s.tolist(), xs.tolist(), ys.tolist()):
        kx, ky = round(x, 1), round(y, 1)
        if not any((round(kx + dx, 1), round(ky + dy, 1)) in roofs for dx in (-0.1, 0, 0.1) for dy in (-0.1, 0, 0.1)):
            continue
        a, b = max(0.0, m - step / 2), min(acc[-1], m + step / 2)
        if out and a <= out[-1][1] + 1e-6:
            out[-1][1] = b
        else:
            out.append([a, b])
    return [[round(a, 1), round(b, 1)] for a, b in out]


def along(values, step, unit, s):
    """A per-edge list every `step` m, at s m along the edge (linear; 0 where the edge has none)."""
    n = len(values) if values else 0
    if not n:
        return 0.0
    if n < 2:
        return values[0] * unit
    f = max(0.0, min(n - 1.001, s / step))
    i = int(f)
    return (values[i] * (1 - (f - i)) + values[i + 1] * (f - i)) * unit


def heights_of(z):
    """An edge's heights in m with no hole: a sample without one on the line between its neighbours that have one
    (data before #1105; None where the edge has none at all)."""
    if not z or all(v is None for v in z):
        return None
    known = [i for i, v in enumerate(z) if v is not None]
    if len(known) == len(z):
        return [v / 1000 for v in z]
    return [float(v) / 1000 for v in np.interp(range(len(z)), known, [z[i] for i in known])]


def edge_points(pts, z, step, lean, lift):
    """[(x, y, z, tilt, lift, m)] at each of an edge's points, and between two of them wherever the top of rail, the lean
    or the lift (read every `step` m) bends away from the straight line the page draws between them: by more than Z_TOL
    m at a rail head, LIFT_TOL m at the lift. The graph's points follow the track's plan alone, 26 m apart on a straight:
    the rails drawn straight between them lay up to 1.5 m under the bed laid on the profile, 12,008 of 12,052 buried
    rail samples of 729,204 (#1407: Plzeňská by Bertramka, where the road falls). `lean`: [(values, step, unit)],
    `lift`: (values, step, unit)."""
    n = len(z)

    def at(m):
        f = min(n - 1, m / step)
        i0 = min(int(f), n - 1)
        c = sum(along(v, st, u, m) for v, st, u in lean)
        return (z[i0] + (z[min(i0 + 1, n - 1)] - z[i0]) * (f - i0), -HALF * max(-LEAN_MAX, min(LEAN_MAX, c)) / RAIL_BASE,
                along(*lift, m) if lift else 0.0)

    def off(a, b, m, v):
        # (how far the values at m lie off the line between a and b, in Z_TOL's measure: the worse rail head, the lift)
        t = (m - a[0]) / (b[0] - a[0])
        dz, dt, dl = (v[k] - (a[1][k] + (b[1][k] - a[1][k]) * t) for k in range(3))
        return max(abs(dz) + abs(dt), abs(dl) * Z_TOL / LIFT_TOL)

    def between(a, b, inner):
        # (the samples of `inner` [(m, values)] to keep between a and b: the farthest off, then each side of it)
        if not inner:
            return []
        k = max(range(len(inner)), key=lambda i: off(a, b, *inner[i]))
        if off(a, b, *inner[k]) <= Z_TOL:
            return []
        return between(a, inner[k], inner[:k]) + [inner[k]] + between(inner[k], b, inner[k + 1:])

    out, m = [], 0.0
    for i, (x, y) in enumerate(pts):
        if i:
            x0, y0 = pts[i - 1]
            d = math.hypot(x - x0, y - y0)
            if d > 0:
                a, b = (m, at(m)), (m + d, at(m + d))
                inner = [(q, at(q)) for q in (k * step for k in range(math.floor(m / step) + 1, math.ceil((m + d) / step)))
                         if m < q < m + d]
                for q, v in between(a, b, inner):
                    t = (q - m) / d
                    out.append((x0 + (x - x0) * t, y0 + (y - y0) * t, *v, q))
            m += d
        out.append((x, y, *at(m), m))
    return out


def cut(points, T, E0, N0):
    """{(e, n): [(first, last)]}: the runs of an edge's segments by the tile their middle lies in, as point indexes
    (a run's points are first..last inclusive)."""
    out, run = {}, None
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        key = (math.floor(((a[0] + b[0]) / 2 + E0) / T), math.floor(((a[1] + b[1]) / 2 + N0) / T))
        if run and run[0] == key:
            run[2] = i + 1
        else:
            if run:
                out.setdefault(run[0], []).append((run[1], run[2]))
            run = [key, i, i + 1]
    if run:
        out.setdefault(run[0], []).append((run[1], run[2]))
    return out


def tracks_file(name, graph, pieces, box):
    """A tile's file from its pieces [(edge, [(x, y, z, tilt, lift, m)], the stretches under a structure?)], or with the
    wire's height after m."""
    zs = [p[2] for _, P, *_ in pieces for p in P]
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(sum(zs) / len(zs), 2)]
    head, rows = [], []
    for e, P, *under in pieces:
        head.append([e, len(P), int(any(p[4] > SIDES_FROM for p in P)), round(P[0][5], 2), *([under[0]] if under and under[0] else [])])
        rows.extend((p[0] - o[0], p[1] - o[1], p[2] - o[2], p[3], p[4], *p[6:7]) for p in P)
    header = {"tile": name, "layer": LAYER, "graph": graph, "o": o, "pieces": head}
    return tile_file.pack(header, np.asarray(rows, dtype="<f4").tobytes())


def build(graph, heights, crosslevel, cant, styles, T, E0, N0, wire=None):
    """{(e, n): [(edge, points)]} and what was left out. `wire`: data/city.wire.json; with it a point's seventh value
    is the contact wire's height over its rail head, and with its `roofs` a piece is (edge, points, the stretches of the
    edge under a structure that it holds)."""
    import track_graph
    L = styles.get("lift") or {}
    out, skipped, metres = {}, [], 0.0
    roofs = {(round(x, 1), round(y, 1)) for x, y in wire["roofs"]} if wire is not None and "roofs" in wire else None
    for e in range(len(graph["edges"]["a"])):
        z = heights_of(heights["z"][e])
        pts = track_graph.edge_points(graph, e)
        if z is None or len(pts) < 2:
            skipped.append(e)
            continue
        lean = [(d[k][e], d["step"], d["unit"]) for d, k in ((crosslevel, "crossLevel"), (cant, "cant")) if d[k][e]]
        lift = (L["v"][e], L["step"], L["unit"]) if L.get("v") and L["v"][e] else None
        P = edge_points(pts, z, heights["step"], lean, lift)
        if wire is not None:
            h = wire["h"].get(str(e))
            P = [(*p, along(h, wire["step"], wire["unit"], p[5]) if h else wire["normal"]) for p in P]
        metres += P[-1][5]
        under = roof_runs(pts, len(z), wire["step"], roofs) if roofs else []
        for key, runs in cut(P, T, E0, N0).items():
            for a, b in runs:
                if roofs is None:
                    out.setdefault(key, []).append((e, P[a:b + 1]))
                    continue
                m0, m1 = P[a][5], P[b][5]
                out.setdefault(key, []).append((e, P[a:b + 1], [r for r in under if r[1] >= m0 and r[0] <= m1]))
    return out, skipped, metres


def write(out, graph, index, root=ROOT, wire=False, roofs=False):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    keep, sizes = set(), []
    for (e, n), pieces in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = tracks_file(name, graph, pieces, box)
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": len(pieces)}
        sizes.append(len(blob))
    tile_file.prune((LAYER,), keep, root, index.get("tiles") or [])    # (a tile with no track now: its old file)
    index.setdefault("layers", {})[LAYER] = {"half": HALF, "fields": ["x", "y", "z", "tilt", "lift", *(["wire"] if wire else [])], **({"roofs": 1} if roofs else {})}
    import sources
    index["provenance"] = sources.stamp("tile_tracks.py", prev=index.get("provenance"), lists={
        "tracks": sources.single("tracks", "dtm-di", sum(len(p) for p in out.values()), "pieces: the edges' points with "
                                 "their top of rail and lean, cut to the tiles")}, root=root)
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    t0 = time.time()

    def read(name):
        with open(os.path.join(ROOT, "data", f"city.{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    graph, heights, crosslevel, cant, styles = (read(n) for n in ("graph", "heights", "crosslevel", "cant", "styles"))
    for name, d in (("heights", heights), ("crosslevel", crosslevel), ("cant", cant), ("styles", styles)):
        if d.get("graph") != graph["build"]:
            sys.exit(f"data/city.{name}.json is of graph {d.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    if index.get("graph") != graph["build"]:
        sys.exit(f"data/tiles.json is of graph {index.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    T, (E0, N0) = index["tile"], index["origin"]
    # (the wire's height where the build has it, tools/edge_wire.py: a city step after the heights, before the tiles)
    wire = None
    if os.path.exists(os.path.join(ROOT, "data", "city.wire.json")):
        wire = read("wire")
        if wire.get("graph") != graph["build"]:
            sys.exit(f"data/city.wire.json is of graph {wire.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    out, skipped, metres = build(graph, heights, crosslevel, cant, styles, T, E0, N0, wire)
    grounded = {(t["e"], t["n"]) for t in index["tiles"] if t.get("ground")}
    off = sorted(k for k in out if k not in grounded)
    sizes = write(out, graph["build"], index, wire=wire is not None, roofs=wire is not None and "roofs" in wire)
    pieces = sum(len(p) for p in out.values())
    points = sum(len(P) for p in out.values() for _, P, *_ in p)
    cut_m = sum(P[-1][5] - P[0][5] for p in out.values() for _, P, *_ in p)
    print(f"tracks: {len(graph['edges']['a']) - len(skipped)} edges ({metres / 1000:.1f} km) in {pieces} pieces over {len(out)} tiles, "
          f"{points} points; the pieces' metres {cut_m / 1000:.1f} km")
    under = [r for p in out.values() for _, _, *u in p for r in (u[0] if u else [])]
    if under:
        print(f"  {len(under)} stretches of the pieces under a structure, {sum(t - f for f, t in under):.0f} m (a stretch across tiles in each)")
    if skipped:
        print(f"  {len(skipped)} edges without a height left out: {skipped[:10]}")
    if off:
        print(f"  {len(off)} tiles with track and no ground tile: {off[:6]}")
    s = sorted(sizes)
    print(f"  files: {sum(s) / 1e6:.2f} MB in all, a tile {s[len(s) // 2] / 1000:.1f} kB median, {s[-1] / 1000:.1f} kB at most; {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
