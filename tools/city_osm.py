# SPDX-License-Identifier: AGPL-3.0-or-later
"""OSM's layers round the city's tracks (#715 step 4): what tools/build_line.py reads round one line's ways, read once
round every track of the city's graph. Now the green areas, which the city's survey sorts its medians by
(tools/dtm.py --city, tools/zps_medians.py); the roads, buildings and water come with the tiles' inputs.

    python -P -E tools/city_osm.py          # the counts
"""
import json
import math
import os
import sys

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GREEN_REACH = 240.0   # m from a track (tools/build_line.py Q_GREEN)
APART = 0.6           # m: a ring's points nearer than this to the one before are left out (build_line's `ring`)
LANDUSE = {"grass", "forest", "meadow", "recreation_ground", "village_green", "cemetery", "allotments"}
LEISURE = {"park", "garden", "pitch"}
NATURAL = {"wood", "scrub", "grassland"}


def is_green(t):
    """OSM's green as a line takes it (tools/build_line.py Q_GREEN)."""
    return t.get("landuse") in LANDUSE or t.get("leisure") in LEISURE or t.get("natural") in NATURAL


def ring(pts):
    """A way's points as a line's ring: those APART m and more from the one kept before, the closing point dropped,
    to 0.1 m (tools/build_line.py `ring`)."""
    out = []
    for p in pts:
        if not out or math.dist(out[-1], p) > APART:
            out.append(p)
    if len(out) > 2 and math.dist(out[0], out[-1]) < APART:
        out.pop()
    return [[round(x, 1), round(y, 1)] for x, y in out]


def green(ways, xy, tracks, reach=GREEN_REACH):
    """The green areas within `reach` of `tracks` (lines in the city frame): [{"p": ring, "t": "wood" | "grass"}], as
    a line's `green`."""
    tree = shapely.STRtree(tracks)
    out = []
    for e in ways:
        t = e.get("tags", {})
        if len(e.get("geometry") or []) < 2 or not is_green(t):
            continue
        x, y = xy([g["lat"] for g in e["geometry"]], [g["lon"] for g in e["geometry"]])
        pts = [(float(a), float(b)) for a, b in zip(x, y)]
        if not len(tree.query(shapely.LineString(pts), predicate="dwithin", distance=reach)):
            continue
        r = ring(pts)
        if len(r) >= 3:
            wood = t.get("landuse") == "forest" or t.get("natural") in ("wood", "scrub")
            out.append({"p": r, "t": "wood" if wood else "grass"})
    return out


def city_green(root=ROOT):
    """The green round every track of data/city.graph.json, from the snapshot's OSM extract."""
    from geo import Frame
    import osm_local
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    tracks = [shapely.LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]
    return green(osm_local.ways(is_green), Frame().xy, tracks)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = city_green()
    print(f"green within {GREEN_REACH:.0f} m of the city's tracks: {len(out)} areas, {sum(a['t'] == 'wood' for a in out)} wood")
    return 0


if __name__ == "__main__":
    sys.exit(main())
