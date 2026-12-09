# SPDX-License-Identifier: AGPL-3.0-or-later
"""The heights of the ways on bridges as the tiles' bridge models carry them (#1145, #13): where a page draws a
street or a footway over a bridge that the survey has no deck for, it stands on the model's deck, not on the line
between the way's ends.

    python -P -E tools/bridge_ways.py        # writes data/city.bridgeways.json, after the tiles' objects

A line's page found these heights itself, at every start, from the Mosty 3D models it read (src/terrain.js `way`:
`model.deckAt`). With the tiles' objects (`?objects=tiles`) it reads no model, and a way on a bridge the survey has no
deck for took the line between its ends: 18 / 125 / 93 / 37 / 5 points 6 m apart on lines 9 / 17 / 22 / 23 / 37 stood
over 0.3 m off the line's own world, nearly all of them footbridges.

**From** the city's roads and footways round its tracks (tools/city_osm.py city_roads: OSM's ways within ROAD_REACH m
of a track, as a line's `roads`), chained as the page chains them (tools/ground_at.py chain_ways: a bridge's pieces
end to end, an end open where an ordinary road comes within 4.5 m), the tiles' ground (data/tiles/TILE.ground.bin) and
the tiles' bridge models as they are drawn, cut and lifted (data/tiles/TILE.buildings.bin, class "bridge",
tools/tile_objects.py).

**The rule** (src/terrain.js `way`, `bridgeModel` deckAt): the span runs straight between the ground at the chain's
two ends (an end cut off mid-river takes the other's); every STEP m along the chain the deck is the lowest of the
models' level faces from 3 m under the span to 15 m over it and 1.5 m or more over the ground there.

**The file:** `step`, `points` [x, y, z, ...] (m, the city frame) where a model carries the way: every level face of the
models there 1.5 m or more over the ground (the deck, a railing's top, an arch), lowest first. A page takes its way's
own points (those within 1 m of its line) and of them within 1.5 m the lowest face in its window (src/terrain.js
builtWays), as the models' rule takes it at the point: a footbridge at 190 m a metre beside a deck at 197 m (line 17,
Troja) finds its own.
Where no model answers there is no point: the survey's deck or the span between the ends answers there.
"""
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import tile_file  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "city.bridgeways.json")
STEP = 2.0          # m between a chain's points
UNDER, OVER, FLOOR = 3.0, 15.0, 1.5   # m: the deck from this far under the span to this far over it, this far over the ground
LEVEL = 0.8         # a face whose normal is this near upright is a deck's (src/terrain.js bridgeModel)
CELL = 10.0


class Models:
    """The bridge models' level faces by CELL m cell: `deck_at(x, y, span, floor)`, src/terrain.js bridgeModel's."""

    def __init__(self, tris):
        T = np.asarray(tris, float).reshape(-1, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        level = np.abs(n[:, 2]) >= LEVEL * np.linalg.norm(n, axis=1)
        self.T = T[level & (np.linalg.norm(n, axis=1) > 1e-9)]
        self.grid = {}
        lo, hi = np.floor(self.T[:, :, :2].min(axis=1) / CELL).astype(int), np.floor(self.T[:, :, :2].max(axis=1) / CELL).astype(int)
        for k in range(len(self.T)):
            for i in range(lo[k, 0], hi[k, 0] + 1):
                for j in range(lo[k, 1], hi[k, 1] + 1):
                    self.grid.setdefault((i, j), []).append(k)

    def surfaces(self, x, y):
        out = []
        for k in self.grid.get((math.floor(x / CELL), math.floor(y / CELL)), ()):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = self.T[k]
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(d) < 1e-9:
                continue
            w1 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
            w2 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
            w3 = 1 - w1 - w2
            if w1 < -1e-6 or w2 < -1e-6 or w3 < -1e-6:
                continue
            out.append(w1 * az + w2 * bz + w3 * cz)
        return out

    def deck_at(self, x, y, span, floor=-math.inf):
        zs = [z for z in self.surfaces(x, y) if max(span - UNDER, floor) < z < span + OVER]
        return min(zs) if zs else None

    def faces(self, x, y, floor=-math.inf):
        """The level faces' heights at (x, y) over `floor`, lowest first, one within 5 cm of another left out."""
        out = []
        for z in sorted(z for z in self.surfaces(x, y) if z > floor):
            if not out or z - out[-1] > 0.05:
                out.append(z)
        return out


def tile_bridges(index, root=ROOT):
    """Every tile's bridge models' triangles as drawn: (n, 3, 3)."""
    import tile_objects
    out = []
    bridge = tile_objects.CLASSES.index("bridge")
    for t in index.get("tiles") or []:
        if "buildings" not in t:
            continue
        head, payload = tile_file.read(t["name"], "buildings", root)
        Q = np.frombuffer(payload, "<i2").reshape(-1, 3).astype(float) * head["q"] + np.array(head["o"])
        at = 0
        for b, c in zip(head["b"], head["c"]):
            if c == bridge:
                out.append(Q[at:at + b])
            at += b
    return np.concatenate(out).reshape(-1, 3, 3) if out else np.zeros((0, 3, 3))


def chain_points(line, opened, ground, models):
    """A chain's points every STEP m where a model carries it, each with the models' level faces there over the floor:
    [(x, y, [z, ...])]; `ground(xs, ys)` heights."""
    acc = [0.0]
    for i in range(1, len(line)):
        acc.append(acc[-1] + math.dist(line[i - 1][:2], line[i][:2]))
    L = acc[-1] or 1.0
    ha, hb = (float(v) for v in ground(np.array([line[0][0], line[-1][0]]), np.array([line[0][1], line[-1][1]])))
    oa, ob = opened
    if not oa and ob:
        ha = hb
    elif oa and not ob:
        hb = ha
    elif not oa and not ob:
        ha = hb = max(ha, hb)
    s = np.arange(0.0, L + 1e-9, STEP)
    xs = np.interp(s, acc, [p[0] for p in line])
    ys = np.interp(s, acc, [p[1] for p in line])
    zg = ground(xs, ys)
    out = []
    for x, y, si, g in zip(xs.tolist(), ys.tolist(), s.tolist(), np.asarray(zg, float).tolist()):
        span = ha + (hb - ha) * si / L
        floor = g + FLOOR if math.isfinite(g) else -math.inf
        if models.deck_at(x, y, span, floor) is not None:
            out.append((x, y, models.faces(x, y, floor)))
    return out


def build(root=ROOT, log=print):
    import city_osm
    import ground_at
    import sources
    from tile_objects import CityGround
    t0 = time.time()
    index = tile_file.load_index(root)
    if not index:
        sys.exit("no data/tiles.json: the city's tiles first (tools/rebuild.py)")
    models = Models(tile_bridges(index, root))
    graph, roads, _ = city_osm.city_roads(root)
    chains = ground_at.chain_ways(roads, "b")
    log(f"{len(models.T)} level faces of the tiles' bridge models, {len(chains)} chains of ways on bridges ({time.time() - t0:.0f} s)")
    ground = CityGround(index, root)
    pts, carried = [], 0
    for line, opened, _ in chains:
        p = chain_points(line, opened, ground, models)
        carried += bool(p)
        pts += [[round(x, 2), round(y, 2), *(round(z, 2) for z in zs)] for x, y, zs in p]
    prov = sources.stamp("bridge_ways.py", {"points": sources.single("structures", "mosty3d", len(pts), "points")}, root=root)
    out = {"format": 2, "graph": graph, "step": STEP, "points": sorted(pts), "provenance": prov, "attribution": sources.attribution(prov)}
    log(f"{len(pts)} points of {carried} of the {len(chains)} chains on a model's deck ({time.time() - t0:.0f} s)")
    return out


def main():
    import argparse
    from atomic import replacing
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = build()
    with replacing(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {os.path.relpath(OUT, ROOT)}: {os.path.getsize(OUT) / 1024:.0f} kB")


if __name__ == "__main__":
    sys.exit(main())
