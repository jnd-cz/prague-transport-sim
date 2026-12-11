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
the tiles' bridge models as they are drawn, cut and lifted (the buildings layer of data/tiles/TILE.objects.bin, class "bridge",
tools/tile_objects.py).

**The rule** (src/terrain.js `way`, `bridgeModel` deckAt): the span runs straight between the ground at the chain's
two ends (an end cut off mid-river takes the other's); the deck is the lowest of the models' level faces from 3 m under
the span to 15 m over it and 1.5 m or more over the ground there. The build writes the faces every STEP m along each
chain, the page applies the window with its own chain's span.

**The file:** `step`, `points` [x, y, z, ...] (m, the city frame) where a model stands over the way: every level face
of the models there 1.5 m or more over the ground (the deck, a railing's top, an arch), lowest first. A page takes its way's
own points (those within 1 m of its line) and of them within 1.5 m the lowest face in its window (src/terrain.js
builtWays), as the models' rule takes it at the point: a footbridge at 190 m a metre beside a deck at 197 m (line 17,
Troja) finds its own.
Where no model answers there is no point: the survey's deck or the span between the ends answers there.

**The survey's decks** (data/city.dtm.json, as the tiles draw them: tools/tile_decks.py) are exact, the models coarse:
a face within SNAP m of a deck of the way's kind at the point (a road's, CAR_DECKS; a footway's, FOOT_DECKS) takes the
deck's height. The models lie a median 1.07 m off the survey's road decks at the roads' points (6,295 points; 0.84 m
with the slab rule), and a page reads the survey only along its own line: line 37's roads on a bridge ran 1.1 m under
the deck the tiles draw (#1145).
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
SLAB = 1.2          # m: under a road, a face with another this near over it is a slab's underside (`faces`)
SNAP = 2.0          # m: a face this near the survey's deck of the way's kind at the point is that deck (`snap`)
CAR_DECKS = ("road", "parking")
FOOT_DECKS = ("paved", "sidewalk", "stairs", "cycle", "island", "median")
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

    def faces(self, x, y, floor=-math.inf, slab=0.0):
        """The level faces' heights at (x, y) over `floor`, lowest first, one within 5 cm of another left out. (Both a
        slab's top and its underside: the models' faces are wound either way, and a footbridge's box runs from its
        walkway to its handrail, so which is the deck is the page's rule, the lowest in the window, as with the line's
        models.) With `slab` (a road's chain) of faces stacked each within `slab` m of the next only the top is kept:
        the lowest was a deck slab's underside, and the road ran under its own deck (lint deckClip, 7 places on lines
        17 / 22 / 37, 0.19-1.15 m; line 9's roads 0.5 m under the survey's deck). Not a footway's: Královka's footway
        came 0.5 m over the survey's walkway, a footbridge of line 22 0.6 m over its own (#1145)."""
        out = []
        for z in sorted(z for z in self.surfaces(x, y) if z > floor):
            if not out or z - out[-1] > 0.05:
                out.append(z)
        if slab > 0:
            tops = []
            for z in out:
                if tops and z - tops[-1] <= slab:
                    tops[-1] = z
                else:
                    tops.append(z)
            out = tops
        return out


def snap(points, decks, classes, r=SNAP):
    """(the points with each face within r m of the survey's deck of `classes` there at that deck's height, how many
    points took one): `points` [(x, y, [z, ...])], `decks` tools/tile_decks.Decks."""
    if not points or decks is None:
        return points, 0
    pi, di, z = decks.hits([p[0] for p in points], [p[1] for p in points])
    sv = {}
    for i, j, h in zip(pi.tolist(), di.tolist(), z.tolist()):
        if decks.cls[j] in classes:
            sv.setdefault(i, []).append(h)
    out, n = [], 0
    for i, (x, y, zs) in enumerate(points):
        if i in sv:
            got = []
            for f in zs:
                s = min(sv[i], key=lambda v: abs(v - f))
                got.append(s if abs(s - f) <= r else f)
            n += got != list(zs)
            zs = []
            for f in sorted(got):
                if not zs or f - zs[-1] > 0.05:
                    zs.append(f)
        out.append((x, y, zs))
    return out, n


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


def chain_points(line, ground, models, slab=0.0):
    """A chain's points every STEP m where the models have a level face FLOOR m or more over the ground, each with those
    faces (a road's: `slab`, Models.faces): [(x, y, [z, ...])]; `ground(xs, ys)` heights. The window between the chain's
    ends is the page's to apply,
    with its own chain's ends (the city's roads branch where a line's do not: a chain of the build ended lower than
    line 17's on Barrandovský most, and its window passed under the deck the line's road lies on)."""
    acc = [0.0]
    for i in range(1, len(line)):
        acc.append(acc[-1] + math.dist(line[i - 1][:2], line[i][:2]))
    s = np.arange(0.0, acc[-1] + 1e-9, STEP)
    if acc[-1] - s[-1] > 0.1:
        s = np.append(s, acc[-1])    # (the chain's end: a page asks at its ways' vertices)
    xs = np.interp(s, acc, [p[0] for p in line])
    ys = np.interp(s, acc, [p[1] for p in line])
    out = []
    for x, y, g in zip(xs.tolist(), ys.tolist(), np.asarray(ground(xs, ys), float).tolist()):
        zs = models.faces(x, y, g + FLOOR if math.isfinite(g) else -math.inf, slab)
        if zs:
            out.append((x, y, zs))
    return out


def build(root=ROOT, log=print):
    import city_osm
    import ground_at
    import sources
    import tile_decks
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
    with open(os.path.join(root, "data", "city.dtm.json"), encoding="utf-8") as fh:
        decks = tile_decks.Decks(json.load(fh)["areas"], tile_decks.city_tracks(root))
    pts, carried, snapped = [], 0, 0
    for line, _, ways in chains:
        # (a chain of roads alone: its deck the top of a slab, on the survey's road deck; a footway's the lowest face,
        # on the survey's footway deck; one of both on either)
        car = [bool(roads[k].get("c")) for k in ways]
        p = chain_points(line, ground, models, SLAB if all(car) else 0.0)
        p, k = snap(p, decks, CAR_DECKS if all(car) else FOOT_DECKS if not any(car) else CAR_DECKS + FOOT_DECKS)
        carried += bool(p)
        snapped += k
        pts += [[round(x, 2), round(y, 2), *(round(z, 2) for z in zs)] for x, y, zs in p]
    prov = sources.stamp("bridge_ways.py", {"points": sources.single("structures", "mosty3d", len(pts), "points")}, root=root)
    out = {"format": 3, "graph": graph, "step": STEP, "points": sorted(pts), "provenance": prov, "attribution": sources.attribution(prov)}
    log(f"{len(pts)} points of {carried} of the {len(chains)} chains under a model's level face, {snapped} of them on the survey's deck "
        f"({time.time() - t0:.0f} s)")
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
