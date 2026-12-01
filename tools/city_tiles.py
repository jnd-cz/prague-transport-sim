# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tiles (#715 step 4; docs/decisions/2026-11-29-city-data-model.md §3): every 500 m tile of the world's grid
(tools/geo.py) within REACH m of a track of the city's graph (data/city.graph.json, tools/track_graph.py).

    python -P -E tools/city_tiles.py              # the count, and what of it the built lines list today
    python -P -E tools/city_tiles.py --reach 400  # at another reach
    python -P -E tools/city_tiles.py --list       # every tile: its name, its metres of track, the lines listing it
    python -P -E tools/city_tiles.py --districts  # the survey districts the network's tiles need, held or not

A tile belongs to the city's world when its square lies within REACH of any edge of the graph: the lines' ground
reaches as far today (tools/ground_partition.py CORRIDOR, a line's route and drawn tracks), so the city's world covers
what the lines' worlds do and a tile's two builds can be compared (the maintainer, #715, 2026-12-01: the reach stays
until the far ground comes from the build, #30). A line also cuts its ground to the box of its 10 m grid
(`line_box`); the city has no box, so it holds a line's tiles and those past the line's box.

The tiles are the build's unit from here: a tile's inputs are everything of the city in it and in the ring round it
(tools/ground_place.py's rule), and it is built once, whichever lines pass (#715 step 4's later stages).
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import geo  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REACH = 1200.0  # m from a track (tools/ground_partition.py CORRIDOR; test_city_tiles holds the two to each other)


def edges(g):
    """The graph's edges as lines in the city frame."""
    return [shapely.LineString(track_graph.edge_points(g, i)) for i in range(len(g["edges"]["a"]))]


def tiles(lines, reach=REACH):
    """The tiles within `reach` of any of `lines`: [(e, n)] sorted, a tile's square against the line itself."""
    lines = [ln for ln in lines if not ln.is_empty]
    if not lines:
        return []
    tree = shapely.STRtree(lines)
    b = shapely.total_bounds(np.asarray(lines, dtype=object))
    (e0, e1), (n0, n1) = geo.tile_index([b[0] - reach, b[2] + reach], [b[1] - reach, b[3] + reach])
    cells = [(e, n) for e in range(int(e0), int(e1) + 1) for n in range(int(n0), int(n1) + 1)]
    boxes = np.asarray([shapely.box(*geo.tile_box(e, n)) for e, n in cells], dtype=object)
    hit = np.unique(tree.query(boxes, predicate="dwithin", distance=reach)[0]) if reach > 0 else \
        np.unique(tree.query(boxes, predicate="intersects")[0])
    return [cells[int(k)] for k in hit]


def ring(cells, k=1):
    """The tiles of `cells` with the k rings round them: what their builds read (tools/ground_place.py tiles_of)."""
    return sorted({(e + de, n + dn) for e, n in cells for de in range(-k, k + 1) for dn in range(-k, k + 1)})


def track_metres(lines, cells):
    """{(e, n): metres of `lines` inside the tile} for `cells`."""
    lines = [ln for ln in lines if not ln.is_empty]
    tree = shapely.STRtree(lines) if lines else None
    out = {}
    for e, n in cells:
        box = shapely.box(*geo.tile_box(e, n))
        near = tree.query(box, predicate="intersects") if tree is not None else []
        out[(e, n)] = float(sum(lines[int(k)].intersection(box).length for k in near))
    return out


def listed(root=ROOT):
    """{(e, n): [the lines whose ground file lists the tile today]} from data/lineN.ground.json."""
    out = {}
    for p in sorted(glob.glob(os.path.join(root, "data", "line*.ground.json"))):
        ln = os.path.basename(p)[4:].split(".")[0]
        with open(p, encoding="utf-8") as f:
            for t in json.load(f)["tiles"]:
                out.setdefault((t["e"], t["n"]), []).append(ln)
    return {k: sorted(v, key=lambda x: (len(x), x)) for k, v in out.items()}


def report(g, reach=REACH, root=ROOT):
    """The counts: the network's tiles against the lines' today."""
    lines = edges(g)
    cells = tiles(lines, reach)
    on_track = tiles(lines, 0)
    now = listed(root)
    inside = set(cells)
    return {"reach": reach, "edges": len(lines), "km": sum(ln.length for ln in lines) / 1000,
            "tiles": len(cells), "with_track": len(on_track), "with_ring": len(ring(cells)),
            "listed": sum(len(v) for v in now.values()), "listed_distinct": len(now),
            "listed_outside": sorted(geo.tile_name(*k) for k in now if k not in inside),
            "new": len(inside - set(now))}


def survey_districts():
    """The survey districts the network needs (tools/dtm_di.py districts, OSM's tram ways included) and whether
    raw/dtm/ holds each one's package: [(code, name, lines, held)]."""
    import re
    from dtm_di import districts
    from dtm_packages import CORRIDOR, DTM, NAME
    have = {m.group(1) for p in glob.glob(os.path.join(ROOT, "raw", "dtm", "**", "*"), recursive=True)
            for m in [re.search(NAME.pattern.rstrip("$"), os.path.basename(p))] if m}
    return [(d["code"], d["name"], d["lines"], d["code"] in have)
            for d in districts(tuple(int(k) for k in DTM), CORRIDOR, network=True)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--reach", type=float, default=REACH)
    ap.add_argument("--list", action="store_true", help="every tile with its metres of track and the lines listing it")
    ap.add_argument("--districts", action="store_true", help="the survey districts needed, held or not (reads OSM: a minute)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with open(track_graph.OUT, encoding="utf-8") as f:
        g = json.load(f)
    r = report(g, args.reach)
    print(f"the track graph: {r['edges']} edges, {r['km']:.1f} km")
    print(f"tiles within {r['reach']:.0f} m of a track: {r['tiles']} ({r['tiles'] * (geo.TILE / 1000) ** 2:.0f} km2); "
          f"{r['with_track']} hold track; {r['with_ring']} with the ring their builds read")
    print(f"the lines' ground files today: {r['listed']} tiles listed, {r['listed_distinct']} distinct; "
          f"{r['new']} of the network's are in none; {len(r['listed_outside'])} listed lie outside the network's"
          + (f": {', '.join(r['listed_outside'][:8])}" if r["listed_outside"] else ""))
    if args.list:
        lines = edges(g)
        cells = tiles(lines, args.reach)
        m, now = track_metres(lines, cells), listed()
        print("| tile | track m | lines listing it |\n|---|---|---|")
        for c in cells:
            print(f"| {geo.tile_name(*c)} | {m[c]:.0f} | {', '.join(now.get(c, []))} |")
    if args.districts:
        ds = survey_districts()
        print(f"survey districts the network needs: {len(ds)}, {sum(h for *_, h in ds)} in raw/dtm/")
        for code, name, lns, held in ds:
            print(f"  {code} {name}: lines {', '.join(map(str, lns)) or 'none built'}{'' if held else '; NOT in raw/dtm/'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
