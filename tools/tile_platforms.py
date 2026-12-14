# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stops' platforms the survey does not draw, as raised strips cut to the city's 500 m tiles (#1058, #31).

    python -P -E tools/tile_platforms.py    # the tiles' platforms layer (data/tiles/TILE.objects.bin), its part of data/tiles.json, the measure

A line's world lays such a strip at every start along its own route (src/platforms.js platformStrip). Here the build
lays it once for every stop of the city whose record has a `strip` (data/city.placement.json, tools/stop_platform.py:
its ends along the track, `inner` and `outer` m right of it the way trams run): cross-sections about every STEP m, the
top TOP m over the top of rail there (data/city.heights.json), a kerb face down to KERB_UNDER m under the rail on the
track's side, down to the tiles' ground on the far side and at both ends. A cross-section with a point of the strip
within CLEAR m of another track's line is left out with the pieces beside it (#581: a strip across a loop's tracks).

**Where a strip goes:** to the tile its middle lies in, whole. One whose ends lie on two edges of the graph is left out
and counted (none on graph 5aebb959).

**A tile's file** (tools/tile_file.py), in its objects file: the header holds the origin `o` [x, y, z] (the tile's
middle, the strips' mean height), `strips`, how many, and `runs` [the tops' vertices, the kerbs' vertices]; the payload
Float32 x, y, z of each triangle's corners from `o`, the tops' triangles first, then the kerbs'.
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
LAYER = "platforms"
STEP = 2.0          # m: a cross-section about this often along the strip
TOP = 0.18          # m: the strip's top over the top of rail (src/platforms.js)
KERB_UNDER = 0.06   # m under the top of rail the kerb's face on the track's side goes down to
GROUND_UNDER = 0.05  # m: the far face goes this far into the ground, and stays this far under the top at least
CLEAR = 0.8         # m: no cross-section with a point this near another track's line (src/platforms.js STRIP_CLEAR)


def sections(m0, m1):
    """The metres of a strip's cross-sections from m0 to m1 along its edge."""
    n = max(2, math.ceil(abs(m1 - m0) / STEP))
    return [m0 + (m1 - m0) * k / n for k in range(n + 1)]


def strip(at, heading, rail, d, m0, m1, inner, outer, ground, clear):
    """One strip's triangles: (tops [(3, 3)], kerbs [(3, 3)], the metres left out). `at(m)`, `heading(m)`: the track's
    point and unit heading at m of its edge; `rail(m)`: its top of rail; `d`: +1 where trams run the edge's way;
    `ground(x, y)`: the tiles' ground, NaN off it; `clear(points)`: whether no other track is within CLEAR m of them."""
    def cross(m):
        (x, y), (hx, hy) = at(m), heading(m)
        rx, ry = hy * d, -hx * d                       # (to the right the way trams run)
        off = lambda lat: (x + rx * lat, y + ry * lat)  # noqa: E731
        probe, lat = [], inner + CLEAR
        while lat <= outer + 1e-6:
            probe.append(off(lat))
            lat += 0.5
        if probe and not clear(probe):
            return None
        zt, (ix, iy), (ox, oy) = rail(m), off(inner), off(outer)
        top, zg = zt + TOP, ground(ox, oy)
        zg = zt - KERB_UNDER if not math.isfinite(zg) else min(top - GROUND_UNDER, zg - GROUND_UNDER)
        return {"I": (ix, iy), "O": (ox, oy), "zi": zt - KERB_UNDER, "zg": zg, "top": top}

    tops, kerbs = [], []
    quad = lambda out, a, b, c, e: out.extend(((a, b, c), (a, c, e)))  # noqa: E731
    end = lambda c: quad(kerbs, (*c["I"], c["zi"]), (*c["O"], c["zg"]), (*c["O"], c["top"]), (*c["I"], c["top"]))  # noqa: E731
    S = sections(m0, m1)
    prev, left = None, 0.0
    for k, m in enumerate(S):
        c = cross(m)
        if c is None:
            if prev:
                end(prev)
            if k:
                left += abs(m1 - m0) / (len(S) - 1)
            prev = None
            continue
        if prev:
            p = prev
            quad(tops, (*p["I"], p["top"]), (*c["I"], c["top"]), (*c["O"], c["top"]), (*p["O"], p["top"]))
            quad(kerbs, (*p["I"], p["zi"]), (*c["I"], c["zi"]), (*c["I"], c["top"]), (*p["I"], p["top"]))
            quad(kerbs, (*p["O"], p["zg"]), (*c["O"], c["zg"]), (*c["O"], c["top"]), (*p["O"], p["top"]))
        else:
            end(c)
        prev = c
    if prev:
        end(prev)
    return tops, kerbs, left


def build(stops, net, rail_of, ground, other_tracks, T, E0, N0):
    """{(e, n): [(tops, kerbs)]} of the stops' strips, and the counts. `rail_of(e)`: m -> the top of rail on edge e, or
    None where the edge has no heights; `other_tracks(e, points)`: the least distance from the points to a track's
    line that is not edge e's."""
    out, counts = {}, {"strips": 0, "drawn": 0, "two edges": 0, "no heights": 0, "left out, m": 0.0, "metres": 0.0}
    for st in stops:
        if "strip" not in st:
            continue
        counts["strips"] += 1
        (e0, m0), (e1, m1), inner, outer = st["strip"]
        if e0 != e1:
            counts["two edges"] += 1
            continue
        rail = rail_of(e0)
        if rail is None:
            counts["no heights"] += 1
            continue
        tops, kerbs, left = strip(lambda m, e=e0: net.at(e, m), lambda m, e=e0: net.heading(e, m), rail, st["dir"], m0, m1, inner, outer,
                                  ground, lambda pts, e=e0: other_tracks(e, pts) >= CLEAR)
        counts["left out, m"] += left
        if not tops:
            continue
        counts["drawn"] += 1
        counts["metres"] += abs(m1 - m0) - left
        x, y = net.at(e0, (m0 + m1) / 2)
        out.setdefault((math.floor((x + E0) / T), math.floor((y + N0) / T)), []).append((tops, kerbs))
    return out, counts


def platforms_file(name, graph, strips, box):
    tops = np.array([t for s in strips for t in s[0]], dtype=float).reshape(-1, 3)
    kerbs = np.array([t for s in strips for t in s[1]], dtype=float).reshape(-1, 3)
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(float(tops[:, 2].mean()), 2)]
    header = {"tile": name, "layer": LAYER, "graph": graph, "o": o, "strips": len(strips), "runs": [len(tops), len(kerbs)]}
    return tile_file.pack(header, (np.concatenate([tops, kerbs]) - np.asarray(o)).astype("<f4").tobytes())


def write(out, graph, index, root=ROOT):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    keep, sizes = set(), []
    for (e, n), strips in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = platforms_file(name, graph, strips, box)
        tile_file.put(name, LAYER, blob, root)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": len(strips)}
        sizes.append(len(blob))
    tile_file.prune((LAYER,), keep, root, index.get("tiles") or [])    # (a tile with no strip now: its old file)
    index.setdefault("layers", {})[LAYER] = {"top": TOP}
    import sources
    index["provenance"] = sources.stamp("tile_platforms.py", prev=index.get("provenance"), lists={
        "platforms": sources.single("stops", "osm", sum(len(s) for s in out.values()),
                                    "strips of the stops' platforms the survey does not draw, between OSM's ends along the track")})
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    tile_file.pack_objects(index, root)   # (the tiles' objects files, of every layer: #1149)
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def main():
    import shapely
    import city_placement as cp
    import tile_objects
    import tile_tracks
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--placement", default=cp.OUT)
    a = ap.parse_args()
    t0 = time.time()
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    rd = lambda n: json.load(open(os.path.join(ROOT, "data", n), encoding="utf-8"))  # noqa: E731
    graph, heights = rd("city.graph.json"), rd("city.heights.json")
    plc = json.load(open(a.placement, encoding="utf-8"))
    for name, d in (("data/tiles.json", index), ("data/city.heights.json", heights), (os.path.relpath(a.placement, ROOT), plc)):
        if d.get("graph") != graph["build"]:
            sys.exit(f"{name} is of graph {d.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    if not any("band" in s for s in plc["stops"]):
        sys.exit(f"{os.path.relpath(a.placement, ROOT)} has no stop's platform fields (#1058): tools/city_placement.py first")
    net = cp.Net(graph)

    def rail_of(e):
        z = tile_tracks.heights_of(heights["z"][e])
        return None if z is None else (lambda m: tile_tracks.along(z, heights["step"], 1.0, m))

    def other_tracks(e, pts):
        best = math.inf
        for x, y in pts:
            p = shapely.Point(x, y)
            for j in net.tree.query(p, predicate="dwithin", distance=CLEAR).tolist():
                if j != e:
                    best = min(best, float(net.lines[j].distance(p)))
        return best
    ground = tile_objects.CityGround(index)
    T, (E0, N0) = index["tile"], index["origin"]
    out, c = build(plc["stops"], net, rail_of, lambda x, y: float(ground(np.array([x]), np.array([y]))[0]), other_tracks, T, E0, N0)
    sizes = write(out, graph["build"], index)
    print(f"platforms: {c['strips']} stops with a platform the survey does not draw; {c['drawn']} strips over {len(out)} tiles, "
          f"{c['metres']:.0f} m ({c['left out, m']:.0f} m left out over other tracks; {c['two edges']} on two edges and "
          f"{c['no heights']} on an edge with no heights left out)")
    if sizes:
        print(f"  files: {sum(sizes) / 1e3:.1f} kB in all, {max(sizes) / 1e3:.1f} kB at most; {time.time() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
