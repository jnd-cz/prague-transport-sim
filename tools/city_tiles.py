# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's tiles (#715 step 4; docs/decisions/2026-11-29-city-data-model.md §3): every 500 m tile of the world's grid
(tools/geo.py) within REACH m of a track of the city's graph (data/city.graph.json, tools/track_graph.py).

    python -P -E tools/city_tiles.py              # the count, and what of it the built lines list today
    python -P -E tools/city_tiles.py --reach 400  # at another reach
    python -P -E tools/city_tiles.py --list       # every tile: its name, its metres of track, the lines listing it
    python -P -E tools/city_tiles.py --districts  # the survey districts the network's tiles need, held or not
    python -P -E tools/city_tiles.py --pid-plan --reach 250  # estimate extending the current world to PID routes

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
COVERAGE = "reports/city-coverage.json"  # optional local expansion, expressed in the tiles' own coordinates


def extra(root=ROOT):
    """Sorted additional ground cells for a local expansion. The tram tiles always remain in the world."""
    try:
        with open(os.path.join(root, COVERAGE), encoding="utf-8") as f:
            cells = json.load(f)
    except FileNotFoundError:
        return []
    if not isinstance(cells, list) or not all(isinstance(c, list) and len(c) == 2 and
                                             all(type(i) is int for i in c) for c in cells):
        raise ValueError(f"{COVERAGE} must contain a list of [e, n] tile pairs")
    return sorted(set(map(tuple, cells)))


def footprint(lines, root=ROOT):
    return sorted(set(tiles(lines)).union(extra(root)))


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


def pid_segments(path, frame):
    """Undirected segments of the shapes used by trips in the pinned PID feed, across all modes.
    Index a coordinate once, even when hundreds of trip variants follow the same street."""
    import csv
    import io
    import zipfile
    from array import array

    def rows(name):
        with archive.open(name) as f, io.TextIOWrapper(f, encoding="utf-8-sig", newline="") as stream:
            yield from csv.DictReader(stream)

    with zipfile.ZipFile(path) as archive:
        used = {r["shape_id"] for r in rows("trips.txt") if r.get("shape_id")}
        shapes = {sid: array("q") for sid in used}
        points = {}
        for r in rows("shapes.txt"):
            seq = shapes.get(r["shape_id"])
            if seq is None:
                continue
            point = float(r["shape_pt_lat"]), float(r["shape_pt_lon"])
            seq.append(int(r["shape_pt_sequence"]))
            seq.append(points.setdefault(point, len(points)))
    segments = set()
    for seq in shapes.values():
        ids = np.frombuffer(seq, dtype=np.int64).reshape(-1, 2)
        p = ids[np.argsort(ids[:, 0], kind="stable"), 1].tolist()
        segments.update((a, b) if a < b else (b, a) for a, b in zip(p, p[1:]) if a != b)
    if not segments:
        raise ValueError("no usable shapes for PID trips")
    xy = np.column_stack(frame.xy(*np.asarray(list(points)).T))
    return shapely.linestrings(xy[np.asarray(list(segments))])


def pid_distances(segments, city):
    """Prague tiles and their minimum distance in metres to a PID route inside Prague.
    Clip the routes first so regional services beyond the boundary cannot extend the plan."""
    shapely.prepare(city)
    lines = segments[shapely.intersects(city, segments)]
    crossing = ~shapely.covers(city, lines)
    lines[crossing] = shapely.intersection(lines[crossing], city)
    if not len(lines):
        raise ValueError("no PID routes in the city")
    cells = tiles([city], 0)
    boxes = shapely.box(*np.array([geo.tile_box(*cell) for cell in cells]).T)
    pairs, distances = shapely.STRtree(lines).query_nearest(boxes, all_matches=False, return_distance=True)
    return {cells[i]: float(d) for i, d in zip(pairs[0], distances)}


def pid_plan(current, distances, reach):
    """Cumulative expansion tiers. Each tile is assigned once, keeping the whole existing footprint."""
    covered = set(current)
    for stage, limit in (("current", -1), ("on PID routes", 0), (f"within {reach:g} m", reach), ("whole city", np.inf)):
        added = {cell for cell, d in distances.items() if d <= limit} - covered
        covered.update(added)
        yield stage, added, covered.copy()


def pid_batches(current, distances, reach):
    """For an eventual full-city build, visit each block once, prioritizing missing route tiles.
    Within each tier, take the blocks contributing the most tiles of that tier first."""
    import city_ground
    by_cell = {cell: rank for rank, (_, added, _) in enumerate(pid_plan(current, distances, reach)) for cell in added}
    batches = []
    for key, cells in city_ground.blocks_of(by_cell).items():
        counts = tuple(sum(by_cell[c] == rank for c in cells) for rank in (1, 2, 3))
        batches.append((counts, key, cells))
    return sorted(batches, key=lambda row: (tuple(-n for n in row[0]), row[1]))


def block_districts(batches, districts):
    """Names of survey districts touching each planned ground box, including its working margin."""
    import city_ground
    names = sorted(districts)
    tree = shapely.STRtree([districts[name] for name in names])
    return {key: sorted(names[i] for i in tree.query(shapely.box(*city_ground.block_box(cells)), predicate="intersects"))
            for _, key, cells in batches}


def survey_pairs(root, codes):
    """Keep the other districts in the report even if a snapshot was only partly fetched."""
    import dtm_packages
    try:
        return {p.district for p in dtm_packages.select_packages(root)}
    except FileNotFoundError:
        have = set()
        for code in codes:
            try:
                dtm_packages.select_packages(root, districts=[code])
            except FileNotFoundError:
                continue
            have.add(code)
        return have


def pid_districts(batches, parts, root=ROOT):
    """Report source gaps separately from the geometry plan. An available district needs a complete OPL/KR pair."""
    import osm_local
    codes = {r["tags"]["name"]: r["tags"]["ref:cobe"] for r in osm_local.relations(
        lambda t: t.get("admin_level") == "9" and "ref:cobe" in t and t.get("name", "").startswith("Praha"))}
    districts = {name: g for kind, name, g in parts if kind == "district" and name in codes}
    if len(codes) != 57 or districts.keys() != codes.keys():
        raise ValueError("the PID plan needs the boundaries and codes of all 57 Prague districts")
    have = survey_pairs(root, codes.values())
    needs = block_districts(batches, districts)
    missing = {key: [name for name in names if codes[name] not in have] for key, names in needs.items()}
    print(f"Survey packages: {sum(c in have for c in codes.values())} of {len(codes)} districts, "
          f"{sum(not m for m in missing.values())} of {len(batches)} planned blocks fully supplied")
    for i, (_, key, _) in enumerate(batches, 1):
        if missing[key]:
            print(f"  {i} {key} missing " + ", ".join(f"{name} ({codes[name]})" for name in missing[key]))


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
    ap.add_argument("--pid-plan", action="store_true", help="plan PID coverage inside Prague without building or publishing")
    ap.add_argument("--list", action="store_true", help="every tile with its metres of track and the lines listing it")
    ap.add_argument("--districts", action="store_true", help="the survey districts needed, held or not (reads OSM: a minute)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with open(track_graph.OUT, encoding="utf-8") as f:
        g = json.load(f)
    if args.pid_plan:
        import city_ground
        import city_terrain
        if not 0 <= args.reach < float("inf"):
            ap.error("--reach must be finite and nonnegative")
        frame = geo.Frame()
        city, parts = city_terrain.boundaries(frame)
        segments = pid_segments(os.path.join(ROOT, "raw", "PID_GTFS.zip"), frame)
        distances = pid_distances(segments, city)
        current = tiles(edges(g))
        print(f"Prague touches {len(distances)} tiles, {len(set(current) - distances.keys())} existing tiles outside")
        for stage, added, covered in pid_plan(current, distances, args.reach):
            blocks = city_ground.blocks_of(covered)
            print(f"{stage}: {len(covered)} tiles in {len(blocks)} blocks, "
                  f"adding {len(added)} tiles in {len(city_ground.blocks_of(added))} blocks")
        batches = pid_batches(current, distances, args.reach)
        print(f"Full expansion in {len(batches)} distinct blocks, {sum(c[0] > 0 for c, _, _ in batches)} containing new route tiles")
        if args.list:
            print("Block (route, buffer, infill) and all new tiles in build order")
            for counts, key, cells in batches:
                print(f"  {key} {counts}: " + " ".join(geo.tile_name(*c) for c in cells))
        if args.districts:
            pid_districts(batches, parts)
        return 0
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
