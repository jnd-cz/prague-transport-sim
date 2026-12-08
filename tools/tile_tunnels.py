# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trams' tunnels through rock for the city's tiles: the vault, the floor and the portal faces (#1059, #31).

    python -P -E tools/tile_tunnels.py    # data/tiles/TILE.tunnels.bin, their part of data/tiles.json, the measure

The tiles' ground holds one level a place, the highest: where a track runs through a hill it is the hill, and under it
the tiles have nothing, the rails hang in the open. A line's world builds the tunnel at every start along its route
(src/terrain.js rockTunnels, src/structures.js buildRockTunnels). Here the same is built once for every track of the
city:

- **Which:** a stretch of an edge OSM has in a tunnel (data/city.structures.json `tunnels`) MIN_LEN m or longer, over
  which the tiles' ground stands ROCK_OVER m or more over the rails on average, read every 4 m (the page: the
  terrain's grid over the profile). The other stretches run under a building, a deck or a street, whose own floor
  the ground has.
- **One tunnel for its tracks:** stretches whose middles lie within TOGETHER m of each other are one tunnel, built
  about the longest one's line (its axis).
- **The width:** from the survey's underground areas near it (data/city.dtm.json, level under 0: the Vysehrad tunnel's
  road, footway and kerb), 0.3 m past them; where it has none, from the tunnel's tracks, SIDE m past the outer ones.
- **The vault:** walls from 0.3 m under the rails to SPRING m over them and a half ellipse over the whole width, no
  higher than RISE m (the Vysehrad tunnel: a stone semicircle springing low; the maintainer's photo, src/structures.js),
  every STEP m along the axis at the axis's top of rail.
- **The floor:** the survey's underground areas, each at the axis's top of rail there: a road ROAD_UNDER m under it,
  so that the rails' heads stand out of it (the page lays it 0.12 m over the profile, whose rails it draws higher),
  a footway or a kerb KERB_OVER m over it; and under them a strip of the whole width 0.3 m under the rails, the
  floor of a tunnel with no survey and what shows between the survey's areas.
- **The portals:** at each end, a face from the vault up to the ground over it (no lower than 0.6 m over the vault's
  crown), and the rock's face up to REACH m either side as far as the ground stands over the rails there: where the
  hill ends (the river's side at Vysehrad) the face ends with it.

**A tile's file** (tools/tile_file.py), beside its ground's, in the tile the tunnel's middle lies in: the header holds
the origin `o` and `runs` [[vertices, r, g, b, inside]] (a run's colour in 0..255; inside 1: the vault and the floor,
dry and lit from both sides; 0: the portal's stone, in the weather); the payload Float32 x, y, z per vertex from `o`,
three a triangle.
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
ROCK_OVER = 8.0     # m: the ground this far over the rails on average is a hill over them (src/terrain.js rockTunnels)
TOGETHER = 12.0     # m: stretches whose middles lie this near each other are one tunnel
STEP = 2.0          # m along the axis between the vault's rings
SPRING, RISE = 2.5, 5.0
SIDE = 2.2          # m past the outer track where the survey has no floor
REACH = 10.0        # m either side of the vault the rock's face is drawn, where the ground stands over the rails
FACE_FROM = 1.0     # m over the rails: lower ground beside the portal is no rock face
ROAD_UNDER, KERB_OVER = 0.02, 0.16
FLOOR_NEAR = 20.0   # m from the axis: an underground area this near is the tunnel's floor
VAULT, STONE = (0x5d, 0x5a, 0x52), (0x8b, 0x84, 0x75)
FLOOR = {"road": (0x55, 0x56, 0x5a), "other": (0xa3, 0x9d, 0x90)}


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

    def at(self, i, lat, dz):
        """The point lat m to the left of ring i, dz m over its rails."""
        return (self.p[i, 0] - self.h[i, 1] * lat, self.p[i, 1] + self.h[i, 0] * lat, self.z[i] + dz)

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


def rock(pts, z, ground):
    """Whether the ground stands ROCK_OVER m or more over the rails on average, read every 4 m of the stretch."""
    A = Axis(pts, z)
    k = slice(None, None, 2)
    g = ground(A.p[k, 0], A.p[k, 1])
    ok = np.isfinite(g)
    return bool(ok.any()) and float((g[ok] - A.z[k][ok]).mean()) > ROCK_OVER


def groups(stretches):
    """The stretches in tunnels: [[stretch]], each tunnel's longest first. A stretch is (edge, a, b, points, heights)."""
    mid = [s[3][len(s[3]) // 2] for s in stretches]
    out = []
    for i in sorted(range(len(stretches)), key=lambda i: stretches[i][1] - stretches[i][2]):
        g = next((g for g in out if any(math.dist(mid[i], mid[j]) <= TOGETHER for j in g)), None)
        if g is None:
            out.append([i])
        else:
            g.append(i)
    return [[stretches[i] for i in g] for g in out]


def quad(T, a, b, c, d):
    T += [a, b, c, a, c, d]


def tunnel(group, under, ground):
    """A tunnel's triangles as runs [(colour, inside, [points])], and its width (lo, hi) about its axis."""
    A = Axis(group[0][3], group[0][4])
    n = len(A.p)
    lo, hi, floor = math.inf, -math.inf, []
    for u in under:
        near = [A.nearest(x, y) for x, y, *_ in u["r"]]
        if min(d for _, d, _ in near) > FLOOR_NEAR:
            continue
        floor.append((u, near))
        for _, d, lat in near:
            if d <= FLOOR_NEAR:
                lo, hi = min(lo, lat), max(hi, lat)
    if not hi - lo > 4:
        lats = [A.nearest(x, y)[2] for s in group for x, y in s[3]]
        lo, hi, floor = min(lats) - SIDE, max(lats) + SIDE, []
    else:
        lo, hi = lo - 0.3, hi + 0.3
    c0, half = (lo + hi) / 2, (hi - lo) / 2
    rise = min(half, RISE)
    prof = [(lo, -0.3), (lo, SPRING)] + [(c0 + half * math.cos(math.pi - k / 12 * math.pi), SPRING + rise * math.sin(math.pi - k / 12 * math.pi)) for k in range(1, 12)]
    prof += [(hi, SPRING), (hi, -0.3)]
    vault, deck, stone, kerb = [], [], [], []
    for i in range(n - 1):
        for (l0, h0), (l1, h1) in zip(prof, prof[1:]):
            quad(vault, A.at(i, l0, h0), A.at(i + 1, l0, h0), A.at(i + 1, l1, h1), A.at(i, l1, h1))
        # (the strip under the floor: the floor itself where the survey has none)
        h = -ROAD_UNDER if not floor else -0.3
        quad(deck if not floor else vault, A.at(i, lo, h), A.at(i, hi, h), A.at(i + 1, hi, h), A.at(i + 1, lo, h))
    import shapely
    for u, near in floor:
        ring = [(q[0], q[1]) for q in u["r"]]
        poly = shapely.Polygon(ring)
        poly = poly if poly.is_valid else poly.buffer(0)
        if poly.is_empty:
            continue
        road = u["c"] in ("road", "tram")
        lift, dst = (-ROAD_UNDER, deck) if road else (KERB_OVER, kerb)
        for t in shapely.constrained_delaunay_triangles(poly).geoms:
            for x, y in list(t.exterior.coords)[:3]:
                dst.append((x, y, float(A.z[A.nearest(x, y)[0]]) + lift))

    def over(i, lat):
        """The ground's height over the rails at ring i, lat m to the left; -inf off the ground."""
        x, y, z = A.at(i, lat, 0.0)
        g = float(ground(np.array([x]), np.array([y]))[0])
        return g + 0.05 - z if math.isfinite(g) else -math.inf
    crown = SPRING + rise + 0.6
    for i in (0, n - 1):
        for (l0, h0), (l1, h1) in zip(prof, prof[1:]):
            quad(stone, A.at(i, l0, h0), A.at(i, l1, h1), A.at(i, l1, max(over(i, l1), crown)), A.at(i, l0, max(over(i, l0), crown)))
        # (the rock's face beside the vault, outwards as far as the ground stands over the rails)
        for sign, edge in ((-1, lo), (1, hi)):
            lat, was = edge, max(over(i, edge), crown)
            while abs(lat - edge) < REACH - 1e-9:
                l1 = lat + sign * 2
                h1 = over(i, l1)
                if h1 < FACE_FROM:
                    break
                quad(stone, A.at(i, lat, -0.3), A.at(i, l1, -0.3), A.at(i, l1, h1), A.at(i, lat, was))
                lat, was = l1, h1
    runs = [(VAULT, 1, vault), (FLOOR["road"], 1, deck), (FLOOR["other"], 1, kerb), (STONE, 0, stone)]
    return [r for r in runs if r[2]], (lo, hi), A


def tunnels_file(name, graph, tunnels, box):
    """A tile's file from its tunnels' runs."""
    pts = np.asarray([p for runs in tunnels for _, _, P in runs for p in P], float)
    o = [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3), round(float(pts[:, 2].mean()), 2)]
    head = [[len(P), *col, inside] for runs in tunnels for col, inside, P in runs]
    header = {"tile": name, "layer": LAYER, "graph": graph, "o": o, "runs": head}
    return tile_file.pack(header, (pts - np.asarray(o)).astype("<f4").tobytes())


def build(graph, heights, structures, under, ground, T, E0, N0, log=print):
    """{(e, n): [runs]} of the rock tunnels, and what was found: [{edges, m, width, rock}]."""
    import tile_tracks
    import track_graph
    S, found = [], []
    for e, ts in enumerate(structures["tunnels"]):
        z = tile_tracks.heights_of(heights["z"][e]) if ts else None
        if z is None:
            continue
        pts = track_graph.edge_points(graph, e)
        P = tile_tracks.edge_points(pts, z, heights["step"], [], None)
        for a, b in ts:
            if b - a < MIN_LEN:
                continue
            sp, sz = stretch([(p[0], p[1]) for p in P], [p[2] for p in P], a, b)
            S.append((e, a, b, sp, sz, rock(sp, sz, ground)))
    out = {}
    for g in groups([s for s in S if s[5]]):
        runs, (lo, hi), A = tunnel(g, under, ground)
        mid = A.p[len(A.p) // 2]
        key = (math.floor((mid[0] + E0) / T), math.floor((mid[1] + N0) / T))
        out.setdefault(key, []).append(runs)
        found.append({"edges": sorted({s[0] for s in g}), "m": round(g[0][2] - g[0][1], 1), "width": round(hi - lo, 1),
                      "at": [round(float(mid[0]), 1), round(float(mid[1]), 1)], "triangles": sum(len(P) for _, _, P in runs) // 3,
                      "floor": "survey" if any(c in FLOOR.values() and len(P) and c != FLOOR["road"] for c, _, P in runs) else "strip"})
    return out, found, {"stretches": len(S), "rock": sum(1 for s in S if s[5]), "covered": sum(1 for s in S if not s[5])}


def write(out, graph, index, root=ROOT):
    """The tiles' files and their part of data/tiles.json (the other layers' entries kept): [bytes a tile]."""
    from atomic import replacing
    from geo import tile_box
    names = {(t["e"], t["n"]): t["name"] for t in index.get("tiles") or []}
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for t in entries.values():
        t.pop(LAYER, None)
    os.makedirs(os.path.join(root, "data", "tiles"), exist_ok=True)
    keep, sizes = set(), []
    for (e, n), tunnels in sorted(out.items()):
        name = names.get((e, n)) or f"e{e}_n{n}"
        box = tile_box(e, n)
        entry = entries.setdefault(name, {"name": name, "e": e, "n": n, "box": [round(v, 3) for v in box]})
        blob = tunnels_file(name, graph, tunnels, box)
        with replacing(tile_file.path(name, LAYER, root), "wb") as fh:
            fh.write(blob)
        keep.add(tile_file.name_of(name, LAYER))
        entry[LAYER] = {"bytes": len(blob), "digest": tile_file.digest(blob), "count": len(tunnels)}
        sizes.append(len(blob))
    for f in os.listdir(os.path.join(root, "data", "tiles")):    # (a tile with no tunnel now: its old file)
        if f.endswith(f".{LAYER}.bin") and f not in keep:
            os.remove(os.path.join(root, "data", "tiles", f))
    index.setdefault("layers", {})[LAYER] = {}
    import sources
    index["provenance"] = sources.stamp("tile_tunnels.py", prev=index.get("provenance"), lists={
        "tunnels": sources.single("structures", "osm", sum(len(t) for t in out.values()), "tunnels through rock: the vault, the floor, the portals")})
    index["attribution"] = sources.attribution(index["provenance"])
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    with replacing(os.path.join(root, "data", "tiles.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, separators=(",", ":"), ensure_ascii=False)
    return sizes


def main():
    import tile_objects
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.time()

    def read(name):
        with open(os.path.join(ROOT, "data", f"city.{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    graph, heights, structures, dtm = (read(n) for n in ("graph", "heights", "structures", "dtm"))
    for name, d in (("heights", heights), ("structures", structures)):
        if d.get("graph") != graph["build"]:
            sys.exit(f"data/city.{name}.json is of graph {d.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    index = tile_file.load_index()
    if not index:
        sys.exit("no data/tiles.json: the city's ground tiles first (tools/city_ground.py --city --build --publish)")
    if index.get("graph") != graph["build"]:
        sys.exit(f"data/tiles.json is of graph {index.get('graph')}, the graph is {graph['build']}: python -P -E tools/rebuild.py")
    under = [a for a in dtm.get("areas", []) if (a.get("l") or 0) < 0 and len(a.get("r") or []) > 2 and a.get("c") in ("road", "sidewalk", "island", "tram", "paved", "cycle")]
    T, (E0, N0) = index["tile"], index["origin"]
    out, found, counts = build(graph, heights, structures, under, tile_objects.CityGround(index), T, E0, N0)
    sizes = write(out, graph["build"], index)
    print(f"tunnels: {counts['stretches']} stretches of {MIN_LEN:.0f} m or more in a tunnel, {counts['rock']} through rock "
          f"({counts['covered']} under a building, a deck or a street); {len(found)} tunnels over {len(out)} tiles, "
          f"{sum(sizes) / 1e3:.0f} kB; {time.time() - t0:.1f} s")
    for f in found:
        print(f"  at ({f['at'][0]}, {f['at'][1]}): edges {f['edges']}, {f['m']} m, {f['width']} m wide, the floor the {f['floor']}'s, {f['triangles']} triangles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
