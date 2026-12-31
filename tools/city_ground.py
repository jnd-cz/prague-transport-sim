# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tile's ground built from the city's files, and the same over many tiles (#715 stage C5):

    python -P -E tools/city_ground.py e-1487_n-2089                 # one tile and one ring of tiles round it
    python -P -E tools/city_ground.py e-1487_n-2089 --margins 100,200   # also with 100 m and 200 m round it: each
                                                                    # against the ring's build of the tile
    python -P -E tools/city_ground.py e-1487_n-2089 --margin 100    # with 100 m round it only (its own time and memory)
    python -P -E tools/city_ground.py --lines [--every 8] [--jobs 8] [--resume]   # every tile the lines' files list
    python -P -E tools/city_ground.py --lines --summary             # the reports there are, counted
    python -P -E tools/city_ground.py e-1487_n-2089 --block 2 --margin 100   # the 2 x 2 tiles from this one north and
                                                                    # east built as one box, against each built alone

A tile's slice of the city in a line's shape (tools/city_tile.py, its OSM layers too) is held as the city's line
(tools/place_files.py HELD) and built by tools/ground_mesh.py `build(within=box)`, the box the tile with `ring` tiles
round it. The street surface is the city's file (data/city.streets.*, a rebuild step); without it, or with --streets,
its squares over the box are built here (26 s a square). Per tile, into reports/places/city-TILE/place.json:

- **steps**: what the run took, each step's seconds and the process's peak memory at its end: the city's OSM layers
  read, the slice cut, and per build the ground's own steps (BUILD_STEPS: its log's lines).
- **lines**: the tile against each line's written copy of it (tools/ground_place.py `locality`): the vertices and
  triangles one has and the other lacks, the points at another height by what gave the height, and those points
  within NEAR_ROUTE of the line's route apart from the ones past it. A line's copy holds the tracks within 60 m of
  its route and its survey 80 m round it, the tile every track and the survey of the whole box: past the route's
  reach the two differ by rule, near it they should not.
- **border** and the summary's **seams**: the tile's vertices on each of its four sides, per build, and over the tiles
  of a run each shared side of two neighbours compared, per build: where the two hold the same points at the same heights the tiles meet
  without a gap.
- **margins** (--margins): the tile built from M metres round it against the same tile built from the ring, the
  slice the same: what a rule reads farther than M m off shows as a vertex or a triangle in one build only. The
  builds run from the smallest box up, so each one's peak memory is its own.

- **block** (--block N, with --margin): the N x N tiles from the named one built as one box, the margin round the
  block, and each of them built alone from its own margin, the slice the same: each tile of the block's build against
  its own (the same wherever the rules read no farther than the margin), and the block's seconds against the sum of
  the tiles' alone. Into reports/places/city-TILE-bN-mM/.

    python -P -E tools/city_ground.py --city --build [--block 5] [--jobs 6]   # the city's ground: every tile within the
                                                                    # network's reach, built in blocks of 5 x 5
    python -P -E tools/city_ground.py --city --plan                 # nothing built: the tiles whose key changed, why, and
                                                                    # the blocks they fall in
    python -P -E tools/city_ground.py --city --build --changed      # those tiles built
    python -P -E tools/city_ground.py --city --build --assemble     # and data/city.ground.bin and .json of the tiles built
    python -P -E tools/city_ground.py --lines --build --against     # nothing built: each tile built in a block against
                                                                    # the same tile built alone (its report)

- **--build**: the tiles in blocks of --block x --block on a fixed grid (blocks_of: a block is its tiles' box with
  --margin, 200 m, round it, built as one box; a 3 x 3 block takes 2.6 times less than its tiles alone and gives the
  same tiles, measured at Anděl). Each tile's triangles, encoded as a line's file holds a tile (ground_mesh
  encode_tiles), go to reports/city-ground/TILE.bin with TILE.json: its layout, a digest of its mesh (mesh_digest:
  the same for the same triangles whatever their order), what stands in it (ground_place.measures), its border, the
  block it came from, the code's commit and the data's snapshot. Each tile's key goes to keys.json there as its
  block ends (tools/tile_keys.py: what the block's process read, traced, and the city's files by place round the
  tile). --plan compares the keys now with those and names what changed; --changed (or --resume) builds only the
  tiles whose key differs, in their blocks. --assemble joins the tiles there into data/city.ground.bin and .json, a line's file's shape
  (local: the batch's rebuild publishes). --publish writes each built tile as the page fetches it (#715 stage D):
  data/tiles/TILE.ground.bin and the index data/tiles.json (tools/tile_file.py). --against compares each built tile with its report from a run alone
  (reports/places/city-TILE/place.json): the border from 200 m, and what stands in it.

Many tiles take one shared turn of the heavy jobs and build --jobs at once, each in a process of its own (its peak
memory is the tile's; nothing is carried from one tile to the next), every 8th tile first so that a run cut short is
still a sample of the whole. A failed tile is counted and the rest go on. --resume leaves out a tile with a report of
the same ring and margin that holds the margins asked for. The summary (reports/places/city-summary.json, -margins
with --margins, and a few lines) adds the reports up: the steps' times, the memory, the lines' differences, the
margins' verdicts.
"""
import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from geo import tile_box, tile_name  # noqa: E402

# (47 tiles, 2026-12-03, with the city's street file and the OSM layers' cache: 3.0 GB at the median, 4.4 at the most
# (Anděl); 6 s before the builds; a build of 700, 900 and 1,500 m boxes 36, 43 and 71 s at the median, a process's
# first 20 s more. A street square built here 26 s on a quiet machine, 54 s beside other jobs, and 5 GB a process)
CITY_GB = 4.5
BEFORE_S, BUILD_S, SQUARE_S = 30.0, (25.0, 50.0), 40.0  # s: before the builds; a build: (any box, more for a ring's); a street square
NEAR_ROUTE = 60.0  # m from a line's route: its copy holds the tracks this near (its survey 80 m)
JOBS = 8
# (a line of ground_mesh.build's log that ends a step, by what it holds: the first that matches names it)
BUILD_STEPS = (("partition in", "partition"), ("beds:", "beds"), ("covers over passages", "covers"),
               ("abutment lines", "abutments and walls"), (" lines, ", "lines noded"), ("owners:", "owners"),
               ("faces in", "faces"), ("face triangles", "face triangles"), ("stairs:", "stairs"),
               ("heights:", "heights"), ("stairs corners", "stairs' sides"), ("weld:", "weld"),
               ("wall triangles", "wall triangles"), ("edges checked", "edge check"), ("rails checked", "rail check"))


def build_step(msg):
    """The step a line of the build's log ends (BUILD_STEPS), or None."""
    return next((name for key, name in BUILD_STEPS if key in msg), None)


def worker_peak_gb():
    """Peak of this worker since exec. Linux ru_maxrss can include the parent's memory before exec."""
    if sys.platform == "linux":
        try:
            with open("/proc/self/status", encoding="ascii", errors="replace") as f:
                for line in f:
                    if line.startswith("VmHWM:"):
                        return int(line.split()[1]) / 2**20
        except (OSError, ValueError, IndexError):
            pass
    from city_terrain import peak_gb
    return peak_gb()


class Steps:
    """What a run took step by step: rows of {what, s, peak GB}, each counted from the end of the one before."""

    def __init__(self, clock=time.time, peak=worker_peak_gb):
        self.clock, self.peak, self.rows = clock, peak, []
        self.t = clock()

    def done(self, what):
        now = self.clock()
        self.rows.append({"what": what, "s": round(now - self.t, 1), "peak GB": round(self.peak(), 2)})
        self.t = now

    def seconds(self):
        return round(sum(r["s"] for r in self.rows), 1)


def route_near(ln, root=ROOT, reach=NEAR_ROUTE):
    """Which points ((n, 2), m) lie within `reach` of line ln's route, either way: a function of the points."""
    import shapely
    with open(os.path.join(root, "data", f"line{ln}.json"), encoding="utf-8") as f:
        L = json.load(f)
    g = shapely.union_all([shapely.LineString([q[:2] for q in L[k]]) for k in ("path", "pathBack") if len(L.get(k) or []) > 1])
    shapely.prepare(g)
    return lambda xy: shapely.dwithin(g, shapely.points(xy[:, 0], xy[:, 1]), reach)


def label_of(ring=1, margin=None):
    return f"ring {ring}" if margin is None else f"{margin:g} m"


def expected(ring=1, margin=None, margins=(), streets=False):
    """A tile's expected seconds: before the build, each build by its box's area against a ring's, the street squares
    of the largest box where they are built here."""
    side = 500.0 * (2 * ring + 1) if margin is None else 500.0 + 2 * margin
    s = BEFORE_S + sum(BUILD_S[0] + BUILD_S[1] * (b / 1500.0) ** 2 for b in [500.0 + 2 * m for m in margins] + [side])
    return s + (SQUARE_S * (side / 300.0 + 1) ** 2 if streets else 0.0)


def has_streets(root=ROOT):
    import place_files
    return os.path.exists(place_files.data(root, place_files.CITY, "streets.json"))


def out_dir(tile, margin=None):
    return os.path.join(ROOT, "reports", "places", f"city-{tile}" + ("" if margin is None else f"-m{margin:g}"))


def city_run(tile, ring=1, mesh=None, threads=4, out=None, log=print, streets=False, margin=None, margins=(), pictures=True):
    """One tile (the module's text): its report, also written to reports/places/city-TILE/place.json (city-TILE-mM
    with `margin`)."""
    import city_tile
    import city_tiles
    import ground_mesh as gm
    import ground_place as gpl
    import place_files
    CITY = place_files.CITY
    e, n = city_tile.cell(tile)
    city = city_tile.City(ROOT)
    steps = Steps()
    city_tile.osm_layers(city)
    steps.done("the city's OSM layers read")
    sl = city_tile.slice_of(city, e, n, ring, city_tile.terrain(), osm=True, margin=margin)
    steps.done("the slice cut")
    within, mid = tuple(sl["box"]), [(e, n)]
    boxes = [(label_of(margin=m), city_tile.box_of(e, n, margin=m)) for m in sorted(margins)] + [(label_of(ring, margin), within)]
    place_files.HELD[CITY] = (city_tile.as_line(sl), city_tile.survey_of(city, sl))
    builds, kept = {}, {}
    try:
        if streets or not has_streets():
            import street_profile
            gm.STREETS[CITY] = street_profile.rebuilt(CITY, within)
            steps.done(f"{len(gm.STREETS[CITY])} street squares built")
        for label, box in boxes:   # (from the smallest box up: the peak memory after each is its own)
            st = Steps()

            def note(msg, st=st):
                log(msg)
                k = build_step(msg)
                if k:
                    st.done(k)
            built = gm.build(CITY, mesh, threads, log=note, within=box)
            st.done("the build's end")
            kept[label] = (gpl.middle(built, mid), built.get("corners"))
            builds[label] = {"box m": round(box[2] - box[0]), "seconds": st.seconds(), "peak GB": st.rows[-1]["peak GB"],
                             "steps": st.rows}
            del built
            steps.done(f"the build, {label}")
    finally:
        place_files.HELD.pop(CITY, None)
        gm.STREETS.pop(CITY, None)
    mine, corners = kept[boxes[-1][0]]
    box = tile_box(e, n)
    rep = {"tile": tile, "run": {"ring": ring, "margin": margin, "margins": sorted(margins)},
           "slice": {k: len(sl.get(k) or []) for k in ("tracks", "areas", "platforms", *city_tile.OSM)},
           "builds": builds, "built": gpl.measures(*mine, box),
           "border": {label: border_of(kept[label][0][0], box) for label, _ in boxes},
           "digest": {label: mesh_digest(*kept[label][0]) for label, _ in boxes}, "lines": {}}
    if margins:
        rep["margins"] = {label: gpl.locality(kept[label][0], mine, kept[label][1]) for label, _ in boxes[:-1]}
    for ln in city_tiles.listed().get((e, n), []):
        theirs = gpl.written(ln, mid)
        if theirs is not None:
            rep["lines"][ln] = {"written": gpl.measures(*theirs, box), "locality": gpl.locality(mine, theirs, corners, near=route_near(ln))}
    steps.done("the tile against the lines' copies")
    out = out or out_dir(tile, margin)
    os.makedirs(out, exist_ok=True)
    if pictures:
        gm.picture(CITY, box, os.path.join(out, "built.png"), 4, gpl.by_class(*mine))
        for ln in rep["lines"]:
            gm.picture(ln, box, os.path.join(out, f"line{ln}.png"), 4, gpl.by_class(*gpl.written(ln, mid)))
        steps.done("pictures")
    rep["steps"], rep["seconds"], rep["peak GB"] = steps.rows, steps.seconds(), steps.rows[-1]["peak GB"]
    with open(os.path.join(out, "place.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
    log(line_of(rep))
    return rep


def block_run(tile, block, margin, mesh=None, threads=4, out=None, log=print, streets=False):
    """The block x block tiles from `tile` north and east built as one box with `margin` metres round it, and each
    built alone (the module's text): its report, also written to reports/places/city-TILE-bN-mM/place.json."""
    import city_tile
    import ground_mesh as gm
    import ground_place as gpl
    import place_files
    CITY = place_files.CITY
    e, n = city_tile.cell(tile)
    tiles = [(e + i, n + j) for i in range(block) for j in range(block)]
    a, b = city_tile.box_of(e, n, margin=margin), city_tile.box_of(e + block - 1, n + block - 1, margin=margin)
    within = (a[0], a[1], b[2], b[3])
    city = city_tile.City(ROOT)
    steps = Steps()
    city_tile.osm_layers(city)
    steps.done("the city's OSM layers read")
    sl = city_tile.slice_of(city, e, n, surface=city_tile.terrain(), osm=True, box=within)
    steps.done("the slice cut")
    place_files.HELD[CITY] = (city_tile.as_line(sl), city_tile.survey_of(city, sl))
    builds, alone = {}, {}

    def build(label, box):
        st = Steps()

        def note(msg):
            log(msg)
            k = build_step(msg)
            if k:
                st.done(k)
        built = gm.build(CITY, mesh, threads, log=note, within=box)
        st.done("the build's end")
        builds[label] = {"box m": [round(box[2] - box[0]), round(box[3] - box[1])], "seconds": st.seconds(),
                         "peak GB": st.rows[-1]["peak GB"], "steps": st.rows}
        steps.done(f"the build, {label}")
        return built
    try:
        if streets or not has_streets():
            import street_profile
            gm.STREETS[CITY] = street_profile.rebuilt(CITY, within)
            steps.done(f"{len(gm.STREETS[CITY])} street squares built")
        for t in tiles:   # (the tiles alone first, the smaller boxes: the block's peak memory after them is its own)
            built = build(tile_name(*t), city_tile.box_of(*t, margin=margin))
            alone[t] = (gpl.middle(built, [t]), built.get("corners"))
            del built
        whole = build("block", within)
    finally:
        place_files.HELD.pop(CITY, None)
        gm.STREETS.pop(CITY, None)
    rep = {"tile": tile, "run": {"block": block, "margin": margin}, "tiles": {},
           "slice": {k: len(sl.get(k) or []) for k in ("tracks", "areas", "platforms", *city_tile.OSM)}, "builds": builds}
    for t in tiles:
        mine, corners = alone[t]
        rep["tiles"][tile_name(*t)] = gpl.locality(gpl.middle(whole, [t]), mine, whole.get("corners")) if len(mine[1]) else {"empty": True}
    steps.done("the block's tiles against their own builds")
    single = sum(v["seconds"] for k, v in builds.items() if k != "block")
    rep["block"] = {"seconds": builds["block"]["seconds"], "the tiles alone, seconds": round(single, 1),
                    "tiles the same": sum(1 for v in rep["tiles"].values() if v.get("empty") or same(v)), "tiles": len(tiles)}
    rep["steps"], rep["seconds"], rep["peak GB"] = steps.rows, steps.seconds(), steps.rows[-1]["peak GB"]
    out = out or os.path.join(ROOT, "reports", "places", f"city-{tile}-b{block}-m{margin:g}")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "place.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
    log(block_line(rep))
    return rep


def block_line(rep):
    b = rep["block"]
    s = (f"city {rep['tile']} block {rep['run']['block']} x {rep['run']['block']}, {rep['run']['margin']:g} m: {b['seconds']:.0f} s "
         f"as one box, {b['the tiles alone, seconds']:.0f} s the tiles alone; {b['tiles the same']} of {b['tiles']} tiles the same")
    for k, loc in rep["tiles"].items():
        if not loc.get("empty") and not same(loc):
            p = loc["points at another height"]
            s += (f"; {k}: {loc['triangles']['only built']} / {loc['triangles']['only written']} triangles and "
                  f"{loc['vertices']['only built']} / {loc['vertices']['only written']} vertices in one only, {p['points']} points at "
                  f"another height (max {p['max cm']} cm)")
    return s


GROUND_DIR = os.path.join(ROOT, "reports", "city-ground")
BLOCK, BLOCK_MARGIN = 5, 200.0   # (5 x 5: the maintainer's, 2026-12-04, #1010; the margin is tools/tile_keys.py REACH)
PATTERN_MARGIN = 10.0   # m round a block: the next tiles' triangles this near are cut by the track pattern too (tools/track_pattern.py)
# (a 3 x 3 block at Anděl, 2026-12-03: 340 s and 5.8 GB at the most beside other jobs, before a build read the
# survey by box (1 GB less); sparse blocks take a third of it)
BLOCK_S = (40.0, 30.0)   # a block's process: s before and round a block's build, and a tile of it


def city_tiles_all():
    """The names of the city's tiles: those within the network's reach (tools/city_tiles.py), sorted."""
    import city_tile
    import city_tiles
    return [tile_name(e, n) for e, n in city_tiles.footprint(city_tile.City(ROOT).lines, ROOT)]


def blocks_of(tiles, n=BLOCK):
    """The tiles [(e, n)] by block on a fixed grid of n x n tiles: {(i, j): [(e, n)] sorted}. A tile always falls in
    the same block; of a block the tiles asked for are built, in their own box."""
    out = {}
    for e, t in sorted(tiles):
        out.setdefault((e // n, t // n), []).append((e, t))
    return out


def block_box(tiles, margin=BLOCK_MARGIN):
    """The box (x0, y0, x1, y1) of a block's tiles with `margin` metres round them."""
    b = np.array([tile_box(e, n) for e, n in tiles])
    return (float(b[:, 0].min() - margin), float(b[:, 1].min() - margin), float(b[:, 2].max() + margin), float(b[:, 3].max() + margin))


def mesh_digest(V, F, cls):
    """A digest of a mesh (V mm, F, each triangle's class): the same for the same triangles of the same classes whatever
    order they and their vertices come in (a tile from a block and the same tile built alone)."""
    import hashlib
    T = np.asarray(V, np.int64)[np.asarray(F, np.int64)]                      # (n, 3, 3)
    if not len(T):
        return hashlib.sha256(b"").hexdigest()[:16]
    key = T[:, :, 0] * 4_000_000_007 + T[:, :, 1] * 1_000_003 + T[:, :, 2]  # (a corner's order within its triangle)
    first = np.argmin(key, 1)
    T = np.take_along_axis(T, ((first[:, None] + np.arange(3)) % 3)[:, :, None], 1)   # (turned to start at its least corner)
    rows = np.column_stack([T.reshape(len(T), 9), np.asarray(cls, np.int64)])
    rows = rows[np.lexsort(rows.T[::-1])]
    return hashlib.sha256(np.ascontiguousarray(rows).tobytes()).hexdigest()[:16]


def code_id():
    """The checkout's commit, with `+` where the tools differ from it."""
    import subprocess
    try:
        c = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "tools"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return c + ("+" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return ""


def data_id(root=ROOT):
    """The data a build reads, as far as the checkout names it: the manifest's snapshot."""
    try:
        with open(os.path.join(root, "data", "MANIFEST.json"), encoding="utf-8") as f:
            return json.load(f).get("snapshot") or ""
    except (OSError, ValueError):
        return ""


def build_block(key, tiles, margin=BLOCK_MARGIN, block=BLOCK, mesh=None, threads=4, out=None, log=print):
    """One block (blocks_of) built as one box and its tiles written to `out` (GROUND_DIR): the block's report
    {block, tiles (those with ground), seconds, peak GB, steps}."""
    import city_tile
    import ground_mesh as gm
    import ground_place as gpl
    import place_files
    import track_pattern
    from geo import tile_index
    CITY = place_files.CITY
    out = out or GROUND_DIR
    os.makedirs(out, exist_ok=True)
    within = block_box(tiles, margin)
    city = city_tile.City(ROOT)
    steps = Steps()
    city_tile.osm_layers(city)
    steps.done("the city's OSM layers read")
    e0, n0 = tiles[0]
    sl = city_tile.slice_of(city, e0, n0, surface=city_tile.terrain(), osm=True, box=within)
    steps.done("the slice cut")
    place_files.HELD[CITY] = (city_tile.as_line(sl), city_tile.survey_of(city, sl))
    st = Steps()

    def note(msg):
        log(msg)
        k = build_step(msg)
        if k:
            st.done(k)
    try:
        built = gm.build(CITY, mesh, threads, log=note, within=within)
    finally:
        place_files.HELD.pop(CITY, None)
    st.done("the build's end")
    steps.done("the build")
    V, F, cls, draw, area = (built[k] for k in ("V", "F", "cls", "draw", "area"))
    # (the track pattern's borders cut into the tiles' triangles and those of the next tiles that share a side with them, #1407)
    pat, kind = track_pattern.Pattern.read(block_box(tiles, PATTERN_MARGIN)), None
    if pat:
        V, F, cls, draw, area, kind = track_pattern.cut(V, F, cls, draw, area, pat, log)
        steps.done("the track pattern")
    else:
        log("  no data/city.trackframe.json: the tiles get no track pattern (tools/track_frame.py)")
    cen = V[F].mean(1) / gpl.Q
    te, tn = tile_index(cen[:, 0], cen[:, 1])
    covered = sorted({int(sl["areas"][i][0]) for i in built.get("covered") or []})   # (the city file's indexes)
    code, data, done = code_id(), data_id(), []
    for e, n in tiles:
        m = np.flatnonzero((te == e) & (tn == n))
        name = tile_name(e, n)
        for ext in ("bin", "json"):   # (a tile with no ground now: nothing of an earlier build left)
            if os.path.exists(os.path.join(out, f"{name}.{ext}")):
                os.remove(os.path.join(out, f"{name}.{ext}"))
        if not len(m):
            continue
        used, fl = np.unique(F[m], return_inverse=True)
        fl = fl.reshape(-1, 3)
        blob, lay = gm.encode_tiles(V[used], fl, cls[m], draw[m], area[m])
        if [t["name"] for t in lay["tiles"]] != [name]:
            raise SystemExit(f"city {name}: its triangles encode as the tiles {[t['name'] for t in lay['tiles']]}")
        layout = lay["tiles"][0]["layout"]
        if pat:
            blob, layout = track_pattern.add(blob, layout, V[used], fl, cls[m], kind[m], pat.frame)
        box = tile_box(e, n)
        rec = {"tile": name, "e": e, "n": n, "bytes": len(blob), "layout": layout,
               "digest": mesh_digest(V[used], fl, cls[m]), "built": gpl.measures(V[used], fl, cls[m], box),
               "border": border_of(V[used], box), "covered": covered,
               "run": {"block": block, "margin": margin, "key": list(key), "tiles": len(tiles), "code": code, "data": data}}
        with open(os.path.join(out, f"{name}.bin"), "wb") as f:
            f.write(blob)
        with open(os.path.join(out, f"{name}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(rec, f, separators=(",", ":"), ensure_ascii=False)
        done.append(name)
    steps.done("the tiles written")
    rep = {"block": list(key), "asked": [tile_name(e, n) for e, n in tiles], "tiles": done, "run": [block, margin, code, data],
           "box m": [round(within[2] - within[0]), round(within[3] - within[1])],
           "triangles": int(len(F)), "seconds": steps.seconds(), "peak GB": steps.rows[-1]["peak GB"], "steps": steps.rows, "build": st.rows}
    log(f"city block {key[0]}_{key[1]} ({len(tiles)} tiles, {rep['box m'][0]} x {rep['box m'][1]} m): {rep['seconds']:.0f} s, "
        f"{rep['peak GB']:.1f} GB at the most; {len(done)} tiles with ground, {len(F):,} triangles")
    return rep


def built_tile(name, out=None):
    """A built tile's record (GROUND_DIR/TILE.json), or None."""
    try:
        with open(os.path.join(out or GROUND_DIR, f"{name}.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def one_block(job):
    """A block in a worker process (build_blocks()): (its key's text, whether it ran, all it printed). With `trace`,
    what the process read goes into its report (tools/tile_keys.py reads_of: the tiles' keys), and the hashes its
    tracer made of files not hashed before."""
    import contextlib
    import io
    import traceback
    key, tiles, kw = job
    kw = dict(kw)
    trace = kw.pop("trace", False)
    buf, ok = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="replace", newline="\n"), True
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            tr = None
            if trace:
                import stepcache
                tr = stepcache._Tracer(ROOT, os.path.join(kw.get("out") or GROUND_DIR, f"block-{key[0]}_{key[1]}.trace"))
                tr.install()
            rep = build_block(key, tiles, **kw)
            if tr is not None:
                modules, pkgs, _, missing = tr.found()
                if missing:
                    raise SystemExit(f"city block {key}: {missing} child process(es) left no trace")
                import tile_keys
                rep["reads"] = tile_keys.reads_of(tr, modules, pkgs, kw.get("out") or GROUND_DIR)
                rep["hashes"] = tr.hashes.new
            print("REPORT " + json.dumps(rep))
        except (Exception, SystemExit):
            traceback.print_exc()
            ok = False
    buf.flush()
    return f"{key[0]}_{key[1]}", ok, buf.buffer.getvalue().decode("utf-8", "replace")


def cost_file(block):
    cache = os.environ.get("TRAMDATA_CACHE")
    if cache:
        return os.path.join(cache, "city-ground", f"costs-{block}.json")


def previous_costs(path, block):
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return {tuple(r["block"]): r for r in json.load(f) if r["run"][0] == block
                    and 0 < r["seconds"] < float("inf") and 0 < r["peak GB"] < float("inf")
                    and isinstance(r.get("asked", []), list)}
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return {}


def remember_costs(reports, block):
    """Share estimates only. A partial rebuild of a dense block must not shrink its full-build reservation."""
    from atomic import replacing
    path = cost_file(block)
    if not path:
        return
    costs = previous_costs(path, block)
    for r in reports:
        key = tuple(r["block"])
        if r.get("asked") and r["run"][0] == block and len(r["asked"]) >= len(costs.get(key, {}).get("asked", ())):
            costs[key] = {k: r[k] for k in ("block", "run", "asked", "seconds", "peak GB")}
    if costs:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with replacing(path, "w", encoding="utf-8") as f:
                json.dump(list(costs.values()), f)
        except OSError as e:
            print(f"city block estimates could not be saved: {e}", file=sys.stderr)


def block_costs(todo, block, gdir, gb=None):
    """Each block's expected (seconds, peak GB): its own from the last run that built it at this size (blocks.json in
    gdir), else by its tiles (BLOCK_S; GB 1.5 + 0.33 a tile: a dense 3 x 3 held 4.6 GB, a dense 6 x 6 12.1, 2026-12-04);
    `gb` given: every block at that."""
    last = previous_costs(os.path.join(gdir, "blocks.json"), block)
    shared = previous_costs(cost_file(block), block)
    out = {}
    for key, ts in todo:
        names = {tile_name(*t) for t in ts}
        r = next((rec for rec in (last.get(key), shared.get(key)) if rec and
                  ("asked" not in rec or names.issubset(rec["asked"]))), None)
        s = r["seconds"] if r else BLOCK_S[0] + BLOCK_S[1] * len(ts)
        g = gb or (r["peak GB"] * 1.15 + 0.3 if r else 1.5 + 0.33 * len(ts))
        out[key] = (s, g)
    return out


def block_limits(room, jobs, peaks, reserve=0.0):
    """Worker count and GB for descending block peaks. Even the largest block can run alone."""
    n = max(1, min(jobs, int(room["cores"]) - int(reserve > 0)))
    return n, max(peaks[0], min(float(room["gb"]) - reserve, sum(peaks[:n])))


def released_limits(initial, current, jobs, peaks, held):
    """Reclaim at most the initial turn. Free memory now excludes the running blocks' measured footprint."""
    room = {"cores": min(initial["cores"], current["cores"]),
            "gb": min(initial["gb"], current["gb"] + max(0, held))}
    return block_limits(room, jobs, peaks)


def build_blocks(tiles, a, out=None):
    """The tiles' blocks built in one shared turn of the heavy jobs, each in a process of its own, the longest first,
    up to a.jobs at once and while their expected peaks (block_costs) fit in the GB the turn holds: (the blocks'
    reports, the failed blocks' keys). Counted each at its own peak, the city's 3 x 3 blocks ran 7 at once under 34 GB
    where a fixed 6 GB a block let 7 (2026-12-04)."""
    import multiprocessing
    import city_tile
    import stepcache
    import tile_keys
    from baseline_store import HeavyJob, usage
    out = out or sys.stdout
    gdir = a.out or GROUND_DIR
    now, why = plan(tiles, gdir, a.mesh)
    todo_tiles = [t for t in tiles if t in why] if a.changed else list(tiles)
    blocks = blocks_of([city_tile.cell(t) for t in todo_tiles], a.block)
    todo = sorted(blocks.items())
    cost = block_costs(todo, a.block, gdir, a.block_gb)
    todo.sort(key=lambda b: (-cost[b[0]][0], b[0]))
    print(f"{len(tiles)} tiles, {len(tiles) - len(todo_tiles)} with their key unchanged left out; {len(todo_tiles)} in "
          f"{len(todo)} blocks of {a.block} x {a.block}", file=out, flush=True)
    if not todo:
        if not a.out:
            remember_costs(previous_costs(os.path.join(gdir, "blocks.json"), a.block).values(), a.block)
        return [], []
    keys = tile_keys.load_keys(gdir)
    hashes = stepcache.Hashes(ROOT, os.path.join(stepcache.cache_dir(ROOT), "hashes.json"))
    kw = dict(margin=a.block_margin, block=a.block, mesh=a.mesh, threads=a.threads, out=gdir, trace=True)
    total = sum(c[0] for c in cost.values())
    most = max(c[1] for c in cost.values())
    n = max(1, min(a.jobs, len(todo)))
    heavy = HeavyJob("city blocks", share={"gb": most, "cores": 1}, expect=total / n + max(c[0] for c in cost.values()))
    reps, failed = [], []
    with heavy:
        room = heavy.room()
        gbs = sorted((c[1] for c in cost.values()), reverse=True)
        release = a.release_file if a.reserve_gb else None
        reserve = 0 if release and os.path.isfile(release) else a.reserve_gb
        capacity = block_limits(room, n, gbs)[0] if release and reserve else None
        n, budget = block_limits(room, n, gbs, reserve)
        before = usage(os.getpid()) if capacity else None
        heavy.claim(gb=budget, cores=n)
        heavy.expect(total / n + max(c[0] for c in cost.values()))
        print(f"{len(todo)} blocks, up to {n} at once within {budget:.0f} GB", file=out, flush=True)
        t0, done = time.time(), 0
        import queue
        got_q, running, left = queue.Queue(), {}, list(todo)
        with multiprocessing.get_context("spawn").Pool(capacity or n, maxtasksperchild=1) as pool:
            while left or running:
                # A block can take several minutes. Fill the freed slots even if none has finished.
                if capacity and left and os.path.isfile(release):
                    used = usage(os.getpid())
                    held = used[1] - before[1] if before and used else 0
                    n, budget = released_limits(room, heavy.room(), capacity, gbs, held)
                    heavy.claim(gb=budget, cores=n)
                    print(f"lanes done, up to {n} blocks at once within {budget:.1f} GB", file=out, flush=True)
                    capacity = None
                for item in list(left):   # (the longest that fits; one alone whatever it holds)
                    g = cost[item[0]][1]
                    if len(running) >= n:
                        break
                    if running and sum(running.values()) + g > budget:
                        continue
                    left.remove(item)
                    running[f"{item[0][0]}_{item[0][1]}"] = g
                    pool.apply_async(one_block, ((item[0], item[1], kw),), callback=got_q.put,
                                     error_callback=lambda e, k=item[0]: got_q.put((f"{k[0]}_{k[1]}", False, repr(e))))
                try:
                    name, ok, text = got_q.get(timeout=1 if capacity and left else None)
                except queue.Empty:
                    continue
                running.pop(name, None)
                done += 1
                lines = text.strip().splitlines()
                got = next((ln[7:] for ln in lines if ln.startswith("REPORT ")), None)
                if ok and got:
                    rep = json.loads(got)
                    hashes.merge(rep.pop("hashes", {}))
                    tile_keys.note_block(keys, rep["asked"], now, rep.pop("reads"))
                    tile_keys.save_keys(gdir, keys)   # (as each block ends: a run cut short keeps what it built)
                    reps.append(rep)
                    last = next((ln for ln in reversed(lines) if ln.startswith("city block")), "")
                else:
                    failed.append(name)
                    out.write(f"city block {name} FAILED:\n{text}")
                    last = f"city block {name} failed"
                print(f"[{done}/{len(todo)}, {(time.time() - t0) / 60:.0f} min] {last}", file=out, flush=True)
    hashes.save()
    if not a.out and a.block_margin == BLOCK_MARGIN:
        remember_costs(reps, a.block)
    return reps, failed


KEYS_GB, KEYS_S = 4.0, 60.0   # the tiles' keys: the city's files, its mesh and OSM layers loaded whole (866 tiles:
                              # 28 s, 3.3 GB, 2026-12-04)


def cached_places(tiles, gdir, mesh):
    """Reuse the spatial digests only for identical source files and grid. Block reads are checked separately."""
    import city_terrain
    import city_tile
    import stepcache
    import tile_keys
    from atomic import replacing
    city = city_tile.City(ROOT)
    terrain = mesh or city_terrain.cached()[0]
    osm = city_tile.osm_cache(city)
    paths = [*tile_keys.PLACED, os.path.join(terrain, "mesh.npz"), osm]
    paths.extend(os.path.join("tools", name + ".py") for name in
                 ("tile_keys", "city_tile", "city_tiles", "geo", "track_paths", "track_graph", "city_ground", "osm_local", "boxed"))
    os.makedirs(gdir, exist_ok=True)
    hashes = stepcache.Hashes(ROOT, os.path.join(gdir, "place-hashes.json"))
    inputs = {path: hashes.state(path) for path in paths}
    inputs.update(stepcache.versions(["numpy", "shapely"]))
    inputs["python"] = sys.version.split()[0]
    path = os.path.join(gdir, "places.json")
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        if (inputs[osm] and "?" not in inputs.values() and saved["inputs"] == inputs and set(saved["places"]) == set(tiles)
                and saved["digest"] == tile_keys.reads_hash(saved["places"])):
            hashes.save()
            return saved["places"]
    except (OSError, ValueError, TypeError, KeyError):
        pass
    places = tile_keys.places([city_tile.cell(t) for t in tiles], mesh=terrain)
    if inputs[osm] is None:   # the first load may have written the extract's layers
        inputs[osm] = hashes.state(osm)
    hashes.save()
    with replacing(path, "w", encoding="utf-8") as f:
        json.dump({"inputs": inputs, "places": places, "digest": tile_keys.reads_hash(places)}, f)
    return places


def plan(tiles, gdir=None, mesh=None):
    """The tiles' keys now (tools/tile_keys.py places; `mesh` a city mesh's folder, else the current inputs') and
    {tile: [why]} of those whose key differs from the one written when they were built (keys.json in gdir), in a
    shared turn of the heavy jobs."""
    import tile_keys
    from baseline_store import HeavyJob
    with HeavyJob("city keys", share={"gb": KEYS_GB, "cores": 1}, expect=KEYS_S):
        t0 = time.time()
        now = cached_places(tiles, gdir or GROUND_DIR, mesh)
        why = tile_keys.stale(tiles, now, tile_keys.load_keys(gdir or GROUND_DIR))
    print(f"the keys of {len(tiles)} tiles in {time.time() - t0:.0f} s", flush=True)
    return now, why


def plan_lines(tiles, why, block, gdir=None):
    """The planner's summary: how many tiles are stale and why, and the blocks they fall in."""
    import collections
    import city_tile
    c = collections.Counter(w for ws in why.values() for w in ws)
    blocks = blocks_of([city_tile.cell(t) for t in tiles if t in why], block)
    cost = block_costs(sorted(blocks.items()), block, gdir or GROUND_DIR)
    out = [f"{len(tiles)} tiles: {len(tiles) - len(why)} with their key unchanged, {len(why)} to build again"]
    out += [f"  {n:>5}  {w}" for w, n in c.most_common()]
    if blocks:
        s = sum(v[0] for v in cost.values())
        out.append(f"{len(blocks)} blocks of {block} x {block}: {s / 60:.0f} min of builds together, the longest "
                   f"{max(v[0] for v in cost.values()) / 60:.1f} min, {max(v[1] for v in cost.values()):.1f} GB at the most")
        for key, ts in sorted(blocks.items(), key=lambda b: -cost[b[0]][0]):
            names = [tile_name(e, n) for e, n in ts]
            ws = collections.Counter(w for t in names for w in why[t])
            out.append(f"  block {key[0]}_{key[1]}: {len(ts)} tiles, {cost[key][0]:.0f} s; " + ", ".join(f"{w} ({n})" for w, n in ws.most_common(4)))
    return out


def assemble(tiles, out=None, root=ROOT):
    """data/city.ground.bin and .json of the built tiles among `tiles` (names), a line's ground file's shape
    (ground_mesh.write): (tiles written, those not built, the bytes)."""
    import ground_mesh as gm
    import sources
    from atomic import replacing
    from geo import ORIGIN
    out = out or GROUND_DIR
    parts, rows, off, missing, covered = [], [], 0, [], set()
    for name in sorted(tiles):
        rec = built_tile(name, out)
        if rec is None:
            missing.append(name)
            continue
        with open(os.path.join(out, f"{name}.bin"), "rb") as f:
            b = f.read()
        rows.append({"name": name, "e": rec["e"], "n": rec["n"], "offset": off, "bytes": len(b), "layout": rec["layout"]})
        covered.update(rec.get("covered") or [])
        parts.append(b)
        off += len(b)
    layout = {"tile": gm.TILE, "origin": list(ORIGIN), "unit": 1 / gm.Q, "vertices": int(sum(t["layout"]["vertices"] for t in rows)),
              "classes": {c: int(sum(t["layout"]["classes"].get(c, 0) for t in rows)) for c in gm.CLASS_IDS}, "tiles": rows}
    layout["triangles"] = int(sum(layout["classes"].values()))
    for name in gm.LAYERS:
        names = {}
        for t in rows:
            for c, v in (t["layout"].get(name) or {}).items():
                names.setdefault(c, set()).update(v)
        if names:
            layout[name] = {c: sorted(v) for c, v in names.items()}
    layout["covered"] = sorted(covered)
    layout["provenance"] = sources.stamp("city_ground.py", {
        "ground": sources.single("terrain", "ipr-dtm", layout["triangles"], "triangles: the city mesh (IPR), the survey, the beds, "
                                 "the building plots, welded; built in blocks of tiles")})
    layout["attribution"] = sources.attribution(layout["provenance"])
    with replacing(os.path.join(root, "data", "city.ground.bin"), "wb") as fh:
        fh.write(b"".join(parts))
    with replacing(os.path.join(root, "data", "city.ground.json"), "w", encoding="utf-8") as fh:
        json.dump(layout, fh, separators=(",", ":"), ensure_ascii=False)
    return len(rows), missing, off


FAR_STEP = 20.0     # m: the far ground's grid (src/groundFile.js COARSE_STEP)
FAR_NONE = 65535    # a far grid point off the ground (its height's code)


def far_grid(V, by, draw, box, step=FAR_STEP):
    """A tile's far ground (#30 step 2, #715 stage D step 3): on a `step` m grid from the tile's corner (n x n points,
    its far border included), the height of the highest flat triangle at each point and its (class, draw name), NaN
    and None off the ground. As the page's worker made it from a tile's lookup (src/groundWorker.js coarse, find): the
    walls and the triangles upright in plan left out, a point on an edge inside its triangles. (z (n*n,), [(class,
    draw) or None] * n*n), row by row from the tile's south-west corner."""
    import ground_mesh as gm
    n = int(round(gm.TILE / step)) + 1
    x0, y0 = float(box[0]), float(box[1])
    P, code, kinds = [], [], []
    for c, F in by.items():
        if c == "wall" or not len(F):
            continue
        names = draw.get(c) if draw else None
        T = np.asarray(V)[np.asarray(F)]
        flat = ~(np.all(T[:, 0, :2] == T[:, 1, :2], 1) | np.all(T[:, 1, :2] == T[:, 2, :2], 1) | np.all(T[:, 0, :2] == T[:, 2, :2], 1))
        T = T[flat]
        nm = np.asarray(names, dtype=object)[flat] if names is not None else np.full(len(T), "", dtype=object)
        for d in np.unique(nm.astype(str)):
            m = nm.astype(str) == d
            P.append(T[m])
            code.append(np.full(int(m.sum()), len(kinds)))
            kinds.append((c, str(d)))
    z = np.full(n * n, np.nan)
    who = [None] * (n * n)
    if not P:
        return z, who
    T, code = np.concatenate(P), np.concatenate(code)
    eps = 1e-9
    i0 = np.clip(np.ceil((T[:, :, 0].min(1) - x0) / step - eps), 0, n).astype(np.int64)
    i1 = np.clip(np.floor((T[:, :, 0].max(1) - x0) / step + eps), -1, n - 1).astype(np.int64)
    j0 = np.clip(np.ceil((T[:, :, 1].min(1) - y0) / step - eps), 0, n).astype(np.int64)
    j1 = np.clip(np.floor((T[:, :, 1].max(1) - y0) / step + eps), -1, n - 1).astype(np.int64)
    wi, wj = np.maximum(i1 - i0 + 1, 0), np.maximum(j1 - j0 + 1, 0)
    cnt = wi * wj
    if not cnt.sum():
        return z, who
    t = np.repeat(np.arange(len(T)), cnt)   # (each triangle with each grid point in its box)
    k = np.arange(len(t)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    gi, gj = i0[t] + k % wi[t], j0[t] + k // wi[t]
    px, py = x0 + gi * step, y0 + gj * step
    A, B, C = T[t, 0], T[t, 1], T[t, 2]
    d = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1])
    ok = d != 0
    d = np.where(ok, d, 1.0)
    w0 = ((B[:, 1] - C[:, 1]) * (px - C[:, 0]) + (C[:, 0] - B[:, 0]) * (py - C[:, 1])) / d
    w1 = ((C[:, 1] - A[:, 1]) * (px - C[:, 0]) + (A[:, 0] - C[:, 0]) * (py - C[:, 1])) / d
    w2 = 1 - w0 - w1
    ok &= (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
    zz = w0 * A[:, 2] + w1 * B[:, 2] + w2 * C[:, 2]
    g = (gj * n + gi)[ok]
    zz, cc = zz[ok], code[t][ok]
    order = np.lexsort((zz, g))   # (per grid point the highest last)
    g, zz, cc = g[order], zz[order], cc[order]
    last = np.r_[g[1:] != g[:-1], True]
    z[g[last]] = zz[last]
    for p, c in zip(g[last].tolist(), cc[last].tolist()):
        who[p] = kinds[c]
    return z, who


def far_file(rows, out, root, graph):
    """data/tiles/far.bin, the far ground of every published tile in one file the page loads at Start and keeps (#715
    stage D step 3; the maintainer, #715, 2026-12-05: one city file, not a piece per tile): the header names the tiles
    in the index's order, the grid (step, n) and the styles ((class, draw name) pairs); the payload is each tile's base
    height (float32, m), then each tile's n*n heights in cm over its base (uint16, FAR_NONE off the ground), then its
    n*n styles (uint16 indexes into the header's), the grid row by row from the tile's south-west corner. Its entry
    in the index: {file, bytes, digest, step, n}."""
    import ground_mesh as gm
    import tile_file
    from atomic import replacing
    from geo import tile_box
    n = int(round(gm.TILE / FAR_STEP)) + 1
    styles, sid = [], {}
    bases, zs, ss = [], [], []
    for r in rows:
        rec = built_tile(r["name"], out)
        with open(os.path.join(out, f"{r['name']}.bin"), "rb") as f:
            V, by, draw = gm.decode_one(f.read(), rec["layout"], draw=True)
        z, who = far_grid(V, by, draw, tile_box(r["e"], r["n"]))
        on = np.isfinite(z)
        base = float(np.floor(z[on].min() * 100) / 100) if on.any() else 0.0
        zc = np.full(n * n, FAR_NONE, np.uint16)
        zc[on] = np.clip(np.round((z[on] - base) * 100), 0, FAR_NONE - 1).astype(np.uint16)
        s = np.zeros(n * n, np.uint16)
        for p, k in enumerate(who):
            if k is not None:
                if k not in sid:
                    sid[k] = len(styles)
                    styles.append(list(k))
                s[p] = sid[k]
        bases.append(base)
        zs.append(zc)
        ss.append(s)
    payload = (np.asarray(bases, "<f4").tobytes() + np.concatenate(zs).astype("<u2").tobytes()
               + np.concatenate(ss).astype("<u2").tobytes()) if rows else b""
    head = {"layer": "far", "graph": graph, "step": FAR_STEP, "n": n, "unit": 0.01, "none": FAR_NONE,
            "tiles": [r["name"] for r in rows], "styles": styles}
    blob = tile_file.pack(head, payload)
    with replacing(os.path.join(root, "data", "tiles", "far.bin"), "wb") as fh:
        fh.write(blob)
    return {"file": "tiles/far.bin", "bytes": len(blob), "digest": tile_file.digest(blob), "step": FAR_STEP, "n": n}


def published_far(rows, out, root, graph):
    """Reuse the distant terrain only when its source tiles, encoding and output still agree."""
    import ground_mesh
    import tile_file
    import geo
    from atomic import replacing
    key = hashlib.sha256(json.dumps([graph, FAR_STEP, rows, np.__version__, sys.version], sort_keys=True).encode())
    for source in (__file__, ground_mesh.__file__, tile_file.__file__, geo.__file__):
        with open(source, "rb") as f:
            key.update(f.read())
    path = os.path.join(out, "far-cache.json")
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        if saved["key"] == key.hexdigest():
            with open(os.path.join(root, "data", "tiles", "far.bin"), "rb") as f:
                blob = f.read()
            if tile_file.digest(blob) == saved["digest"]:
                return {"file": "tiles/far.bin", "bytes": len(blob), "digest": saved["digest"],
                        "step": FAR_STEP, "n": int(round(ground_mesh.TILE / FAR_STEP)) + 1}
    except (OSError, ValueError, TypeError, KeyError):
        pass
    entry = far_file(rows, out, root, graph)
    with replacing(path, "w", encoding="utf-8") as f:
        json.dump({"key": key.hexdigest(), "digest": entry["digest"]}, f)
    return entry


def publish(tiles, out=None, root=ROOT):
    """The built tiles among `tiles` (names) as the page fetches them (#715 stage D, tools/tile_file.py): each tile's
    ground in data/tiles/TILE.ground.bin (its layout and the graph build in the header), the files of tiles with no
    ground now removed, their far ground in one file (far_file: data/tiles/far.bin), and the ground's part of
    data/tiles.json (every tile's box, bytes and digest; the draw and area names of each class across the tiles; the
    far file's entry). (tiles written, those of `tiles` with none built, the tiles' bytes)."""
    import ground_mesh as gm
    import sources
    import tile_file
    import track_pattern
    from atomic import replacing
    from geo import ORIGIN, tile_box
    out = out or GROUND_DIR
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        graph = json.load(f)["build"]
    os.makedirs(os.path.join(root, "data", "tiles"), exist_ok=True)
    rows, missing, size, names, classes, patterned = [], [], 0, {}, dict.fromkeys(gm.CLASS_IDS, 0), 0
    for name in sorted(tiles):
        rec = built_tile(name, out)
        if rec is None:
            missing.append(name)
            continue
        with open(os.path.join(out, f"{name}.bin"), "rb") as f:
            blob = tile_file.pack({"tile": name, "layer": "ground", "graph": graph, "layout": rec["layout"]}, f.read())
        path = tile_file.path(name, "ground", root)
        if tile_file._bytes(path) != blob:
            with replacing(path, "wb") as fh:
                fh.write(blob)
        size += len(blob)
        lay = rec["layout"]
        patterned += (lay.get("track") or {}).get("format") == track_pattern.FORMAT
        for c, k in lay["classes"].items():
            classes[c] = classes.get(c, 0) + int(k)
        rows.append({"name": name, "e": rec["e"], "n": rec["n"], "box": [round(v, 3) for v in tile_box(rec["e"], rec["n"])],
                     "ground": {"bytes": len(blob), "digest": tile_file.digest(blob), "triangles": int(sum(lay["classes"].values()))}})
        for layer in gm.LAYERS:
            for c, v in (lay.get(layer) or {}).items():
                names.setdefault(layer, {}).setdefault(c, set()).update(v)
    keep = {tile_file.name_of(r["name"], "ground") for r in rows}
    for f in os.listdir(os.path.join(root, "data", "tiles")):   # (a tile with no ground now: its file of an earlier build)
        if f.endswith(".ground.bin") and f not in keep:
            os.remove(os.path.join(root, "data", "tiles", f))
    index = tile_file.load_index(root) or {}
    index.update({"version": tile_file.VERSION, "tile": gm.TILE, "origin": list(ORIGIN), "unit": 1 / gm.Q, "graph": graph})
    index["far"] = published_far(rows, out, root, graph)
    index.setdefault("layers", {})["ground"] = {"classes": classes} | {layer: {c: sorted(v) for c, v in by.items()}
                                                                       for layer, by in names.items()}
    # (each tile's entry: its box and one key per layer it has a file of; the other layers' entries kept as they were)
    # (every tile with the track pattern: the page then works out none of it itself, src/trackSurface.js, #1407)
    if rows and patterned == len(rows):
        index["layers"]["ground"]["track"] = track_pattern.FORMAT
    elif rows:
        print(f"the track pattern (#1407): {patterned} of {len(rows)} tiles have it, so the page still makes the tracks' frame", flush=True)
    entries = {t["name"]: t for t in index.get("tiles") or []}
    for name in entries.keys() - {r["name"] for r in rows}:
        entries[name].pop("ground", None)
    for r in rows:
        entries[r["name"]] = entries.get(r["name"], {}) | r
    index["tiles"] = [t for _, t in sorted(entries.items()) if any(isinstance(v, dict) and "bytes" in v for v in t.values())]
    index["provenance"] = sources.stamp("city_ground.py", prev=index.get("provenance"), lists={
        "ground": sources.single("terrain", "ipr-dtm", sum(r["ground"]["triangles"] for r in rows),
                                 "triangles: the city mesh (IPR), the survey, the beds, the building plots, welded; built in blocks of tiles")})
    index["attribution"] = sources.attribution(index["provenance"])
    path = os.path.join(root, "data", "tiles.json")
    encoded = json.dumps(index, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if tile_file._bytes(path) != encoded:
        with replacing(path, "wb") as fh:
            fh.write(encoded)
    return len(rows), missing, size


def against_alone(tiles, label="200 m", out=None):
    """Each built tile against the same tile's report from a run alone (report_of): {tiles (with both), border the same
    (the block's against the build `label`'s), built the same (the mesh's digest against that build's; a report
    without one: what stands in the tile against the alone run's last build), not the same (the first few)}."""
    res = {"tiles": 0, "no report alone": 0, "border the same": 0, "built the same": 0, "not the same": []}
    for name in sorted(tiles):
        rec, rep = built_tile(name, out), report_of(name)
        if rec is None:
            continue
        if not rep or label not in (rep.get("border") or {}):
            res["no report alone"] += 1
            continue
        res["tiles"] += 1
        b = {k: [list(v) for v in vs] for k, vs in rec["border"].items()} == {k: [list(v) for v in vs] for k, vs in rep["border"][label].items()}
        # (the mesh's digest where the report alone has one: the same triangles; else what stands in the tile)
        d = (rep.get("digest") or {}).get(label)
        m = rec["digest"] == d if d else rec["built"] == rep["built"]
        res["border the same"] += b
        res["built the same"] += m
        if not (b and m) and len(res["not the same"]) < 30:
            res["not the same"].append({"tile": name, "border": bool(b), "built": bool(m),
                                        "triangles": [rec["built"].get("triangles"), rep["built"].get("triangles")]})
    return res


def border_of(V, box, q=1000):
    """A tile's vertices (V, mm) on each side of its box (m): {"W", "E", "S", "N": sorted [mm along the side, mm of
    height]}. Two tiles that share a side meet without a gap where these are the same (seams())."""
    x0, y0, x1, y1 = (int(round(v * q)) for v in box)
    out = {}
    for side, col, at, along in (("W", 0, x0, 1), ("E", 0, x1, 1), ("S", 1, y0, 0), ("N", 1, y1, 0)):
        m = V[:, col] == at
        out[side] = sorted(set(map(tuple, V[m][:, [along, 2]].tolist())))
    return out


def seams(reps, label):
    """The tiles' shared sides compared, of the builds `label` (their reports' `border`): {sides, the same, with a wall
    (the same places, a height in common at each, and a second height in one tile: a wall standing on the tiles' line
    is one tile's, by its triangles' centres; the lines' published tiles have them too, 28 of line 9's 283 sides),
    points in one tile only, points at another height (the same place along the side in both, no height in common),
    not the same (the first few of those with either)}."""
    import city_tile
    by = {city_tile.cell(r["tile"]): r["border"][label] for r in reps if label in (r.get("border") or {})}
    out = {"sides": 0, "the same": 0, "with a wall": 0, "points in one tile only": 0, "points at another height": 0, "most cm": 0.0,
           "not the same": []}
    for (e, n), b in sorted(by.items()):
        for other, mine, theirs in (((e + 1, n), "E", "W"), ((e, n + 1), "N", "S")):
            if other not in by:
                continue
            a, c = {tuple(v) for v in b[mine]}, {tuple(v) for v in by[other][theirs]}
            out["sides"] += 1
            if a == c:
                out["the same"] += 1
                continue
            ka, kc = {}, {}
            for k, z in a:
                ka.setdefault(k, set()).add(z)
            for k, z in c:
                kc.setdefault(k, set()).add(z)
            one = len(set(ka) ^ set(kc))
            off = [min(abs(x - y) for x in ka[k] for y in kc[k]) for k in set(ka) & set(kc) if not ka[k] & kc[k]]
            if not one and not off:
                out["with a wall"] += 1
                continue
            out["points in one tile only"] += one
            out["points at another height"] += len(off)
            out["most cm"] = max(out["most cm"], max(off, default=0) / 10.0)
            if len(out["not the same"]) < 20:
                out["not the same"].append({"tiles": [tile_name(e, n), tile_name(*other)], "side": mine, "points in one only": one,
                                            "at another height": len(off), "most cm": max(off, default=0) / 10.0})
    return out


def same(loc):
    """Whether a comparison found the two the same: no vertex and no triangle in one only."""
    return not any((loc["vertices"]["only built"], loc["vertices"]["only written"], loc["triangles"]["only built"],
                    loc["triangles"]["only written"]))


def line_of(rep):
    """A tile's report in a line."""
    b = rep["builds"]
    s = f"city {rep['tile']}: {rep['seconds']:.0f} s, {rep['peak GB']:.1f} GB at the most; " + ", ".join(
        f"{k} {v['seconds']:.0f} s" for k, v in b.items())
    for k, loc in (rep.get("margins") or {}).items():
        p = loc["points at another height"]
        s += f"; {k} against the ring: " + ("the same" if same(loc) else (
            f"{loc['triangles']['only built']} / {loc['triangles']['only written']} triangles and {loc['vertices']['only built']} / "
            f"{loc['vertices']['only written']} vertices in one only, {p['points']} points at another height (max {p['max cm']} cm)"))
    for ln, r in rep["lines"].items():
        p = r["locality"]["points at another height"]
        near = p.get("near the route") or {}
        s += (f"; line {ln} {r['locality']['same %']} % of its vertices the same, {p['points']} points at another height"
              f" ({near.get('points', 0)} near its route, max {near.get('max cm', 0)} cm)")
    return s


def order(tiles):
    """The tiles with every 8th first, then the ones between them: a run cut short is a sample of the whole."""
    rank = (0, 4, 2, 6, 1, 5, 3, 7)
    return [t for _, t in sorted(enumerate(tiles), key=lambda it: (rank[it[0] % 8], it[0]))]


def lines_tiles(every=1):
    """The names of the tiles the lines' ground files list, in their order, every `every`-th."""
    import city_tiles
    return [tile_name(e, n) for e, n in sorted(city_tiles.listed())][::max(1, every)]


def report_of(tile, margin=None):
    try:
        with open(os.path.join(out_dir(tile, margin), "place.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def fits(rep, run):
    """Whether a tile's report is of this run: the same ring and margin, and every margin the run asks for (a report
    with more margins holds the ring's build too)."""
    got = (rep or {}).get("run")
    return bool(got) and "steps" in rep and (got["ring"], got["margin"]) == (run["ring"], run["margin"]) and set(run["margins"]) <= set(got["margins"])


def one(job):
    """A tile in a worker process (many()): (its name, whether it ran, all it printed, a failure's traceback too)."""
    import contextlib
    import io
    import traceback
    tile, kw = job
    buf, ok = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="replace", newline="\n"), True
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            city_run(tile, **kw)
        except (Exception, SystemExit):
            traceback.print_exc()
            ok = False
    buf.flush()
    return tile, ok, buf.buffer.getvalue().decode("utf-8", "replace")


def many(tiles, a, work=one, out=None):
    """Several tiles in one shared turn of the heavy jobs, a.jobs at once, each in a process of its own (the module's
    text). The failed tiles' names."""
    import multiprocessing
    from baseline_store import HeavyJob
    out = out or sys.stdout
    kw = dict(ring=a.ring, mesh=a.mesh, threads=a.threads, streets=a.streets, margin=a.margin, margins=a.margins,
              pictures=a.pictures)
    each = expected(a.ring, a.margin, a.margins, a.streets)
    n = max(1, min(a.jobs, len(tiles)))

    def expect(n):
        return each * len(tiles) / n + each
    heavy = HeavyJob("city tiles", share={"gb": CITY_GB, "cores": 1}, expect=expect(n))
    failed = []
    with heavy:
        room = heavy.room()
        n = max(1, min(n, int(room["gb"] // CITY_GB), int(room["cores"])))
        heavy.claim(gb=CITY_GB * n, cores=n)
        heavy.expect(expect(n))
        print(f"{len(tiles)} tiles, {n} at once", file=out, flush=True)
        t0, done = time.time(), 0
        # (a process a tile: its peak memory is the tile's, and no tool's cache of one slice meets the next)
        with multiprocessing.get_context("spawn").Pool(n, maxtasksperchild=1) as pool:
            for tile, ok, text in pool.imap_unordered(work, [(t, kw) for t in order(tiles)]):
                done += 1
                last = text.strip().splitlines()[-1] if text.strip() else ""
                if not ok:
                    failed.append(tile)
                    out.write(f"city {tile} FAILED:\n{text}")
                print(f"[{done}/{len(tiles)}, {(time.time() - t0) / 60:.0f} min] " + (last if ok else f"city {tile} failed"),
                      file=out, flush=True)
    return failed


def spread(v):
    v = np.asarray(v, float)
    if not len(v):
        return {"n": 0}
    return {"n": int(len(v)), "median": round(float(np.median(v)), 2), "90 %": round(float(np.percentile(v, 90)), 2),
            "most": round(float(v.max()), 2), "sum": round(float(v.sum()), 1)}


def summary(reps):
    """The tiles' reports added up: {tiles, seconds, peak GB, steps (the run's and the builds', each step's seconds
    over the tiles), lines (per line: its tiles, the vertices the same, the points at another height near its route and
    past it, by what gave the height), margins (per margin: the tiles the same as the ring's, the others' counts)}."""
    out = {"tiles": len(reps), "seconds": spread([r["seconds"] for r in reps]), "peak GB": spread([r["peak GB"] for r in reps]),
           "steps": {}, "builds": {}, "lines": {}, "margins": {}}
    steps = {}
    for r in reps:
        for row in r["steps"]:
            what = "street squares built" if row["what"].endswith("street squares built") else row["what"]
            steps.setdefault(what, []).append(row["s"])
        for label, b in r["builds"].items():
            d = out["builds"].setdefault(label, {"seconds": [], "peak GB": [], "steps": {}})
            d["seconds"].append(b["seconds"])
            d["peak GB"].append(b["peak GB"])
            for row in b["steps"]:
                d["steps"].setdefault(row["what"], []).append(row["s"])
        for ln, v in r["lines"].items():
            loc, p = v["locality"], v["locality"]["points at another height"]
            d = out["lines"].setdefault(ln, {"tiles": 0, "vertices": 0, "the same": 0, "points at another height": 0,
                                             "near the route": {"points": 0, "over 1 / 5 / 20 cm": [0, 0, 0], "max cm": 0.0, "the worst tiles": []},
                                             "past it": {"points": 0, "over 1 / 5 / 20 cm": [0, 0, 0], "max cm": 0.0},
                                             "by what gave the height": {}})
            d["tiles"] += 1
            d["vertices"] += loc["vertices"]["written"]
            d["the same"] += loc["vertices"]["written"] - loc["vertices"]["only written"]
            d["points at another height"] += p["points"]
            for k in ("near the route", "past it"):
                q = p.get(k)
                if q and q["points"]:
                    d[k]["points"] += q["points"]
                    d[k]["over 1 / 5 / 20 cm"] = [a + b for a, b in zip(d[k]["over 1 / 5 / 20 cm"], q["over 1 / 5 / 20 cm"])]
                    d[k]["max cm"] = max(d[k]["max cm"], q["max cm"])
                    if k == "near the route":
                        d[k]["the worst tiles"].append([q["over 1 / 5 / 20 cm"][1], q["max cm"], r["tile"]])
            for k, q in (p.get("by what gave the height") or {}).items():
                e = d["by what gave the height"].setdefault(k, {"points": 0, "max cm": 0.0})
                e["points"] += q["points"]
                e["max cm"] = max(e["max cm"], q["max cm"])
        for label, loc in (r.get("margins") or {}).items():
            d = out["margins"].setdefault(label, {"tiles": 0, "the same": 0, "triangles in one only": 0, "vertices in one only": 0,
                                                  "points at another height": 0, "max cm": 0.0, "not the same": []})
            d["tiles"] += 1
            p = loc["points at another height"]
            n = [loc["triangles"]["only built"] + loc["triangles"]["only written"], loc["vertices"]["only built"] + loc["vertices"]["only written"]]
            if same(loc):
                d["the same"] += 1
            else:
                d["not the same"].append({"tile": r["tile"], "triangles": n[0], "vertices": n[1], "points at another height": p["points"],
                                          "max cm": p["max cm"], "the farthest": p.get("the farthest")})
            d["triangles in one only"] += n[0]
            d["vertices in one only"] += n[1]
            d["points at another height"] += p["points"]
            d["max cm"] = max(d["max cm"], p["max cm"])
    out["steps"] = {k: spread(v) for k, v in steps.items()}
    out["seams"] = {label: seams(reps, label) for label in sorted({k for r in reps for k in (r.get("border") or {})})}
    for d in out["builds"].values():
        d["seconds"], d["peak GB"] = spread(d["seconds"]), spread(d["peak GB"])
        d["steps"] = {k: spread(v) for k, v in d["steps"].items()}
    for d in out["lines"].values():
        d["the same %"] = round(100 * d["the same"] / max(d["vertices"], 1), 2)
        d["near the route"]["the worst tiles"] = [t for *_, t in sorted(d["near the route"]["the worst tiles"], reverse=True)[:8]]
        d["by what gave the height"] = dict(sorted(d["by what gave the height"].items(), key=lambda kv: -kv[1]["points"]))
    return out


def summary_lines(s):
    """A summary in a few lines."""
    out = [f"{s['tiles']} tiles: {s['seconds'].get('median')} s a tile at the median ({s['seconds'].get('most')} at the most, "
           f"{s['seconds'].get('sum', 0) / 3600:.1f} h together), {s['peak GB'].get('median')} GB at the median "
           f"({s['peak GB'].get('most')} at the most)"]
    out.append("  the run's steps (median s): " + ", ".join(f"{k} {v['median']}" for k, v in s["steps"].items()))
    for label, b in s["builds"].items():
        top = sorted(b["steps"].items(), key=lambda kv: -kv[1]["sum"])
        out.append(f"  the build, {label}: {b['seconds']['median']} s at the median, {b['peak GB']['median']} GB; "
                   + ", ".join(f"{k} {v['median']}" for k, v in top))
    for label, m in (s.get("seams") or {}).items():
        if m["sides"]:
            out.append(f"  seams, {label}: {m['the same']} of {m['sides']} shared sides the same, {m.get('with a wall', 0)} more with a wall "
                       f"on the side; on the others {m['points in one tile only']} points in one tile only, "
                       f"{m['points at another height']} at another height (max {m['most cm']} cm)")
    for label, m in s["margins"].items():
        out.append(f"  {label} against the ring: {m['the same']} of {m['tiles']} tiles the same; in the others {m['triangles in one only']} "
                   f"triangles and {m['vertices in one only']} vertices in one only, {m['points at another height']} points at another "
                   f"height (max {m['max cm']} cm)")
    for ln, d in sorted(s["lines"].items(), key=lambda kv: (len(kv[0]), kv[0])):
        a, b = d["near the route"], d["past it"]
        out.append(f"  line {ln}: {d['tiles']} tiles, {d['the same %']} % of its vertices the same; points at another height: "
                   f"{a['points']} near its route (over 1 / 5 / 20 cm {a['over 1 / 5 / 20 cm']}, max {a['max cm']} cm), "
                   f"{b['points']} past it (max {b['max cm']} cm); by "
                   + ", ".join(f"{k} {v['points']}" for k, v in list(d["by what gave the height"].items())[:5]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tiles", nargs="*", help="tiles' names (e-1487_n-2089)")
    ap.add_argument("--lines", action="store_true", help="every tile the lines' ground files list")
    ap.add_argument("--every", type=int, default=1, help="--lines: every N-th of them")
    ap.add_argument("--ring", type=int, default=1)
    ap.add_argument("--margin", type=float, help="the box M metres round the tile in place of the ring")
    ap.add_argument("--block", type=int, help="one tile, with --margin: the N x N tiles from it built as one box, against "
                    "each built alone")
    ap.add_argument("--margins", default="", help="also built with these metres round the tile, each against the ring's (100,200)")
    ap.add_argument("--streets", action="store_true", help="the street surface's squares over the box built here, "
                    "whether the city's file is there or not")
    ap.add_argument("--no-pictures", dest="pictures", action="store_false")
    ap.add_argument("--jobs", type=int, default=JOBS)
    ap.add_argument("--resume", action="store_true", help="several tiles: leave out those with a report of the same run")
    ap.add_argument("--summary", action="store_true", help="build nothing: the reports there are, counted")
    ap.add_argument("--mesh")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--city", action="store_true", help="every tile within the network's reach (tools/city_tiles.py)")
    ap.add_argument("--build", action="store_true", help="the tiles' ground built in blocks and written (the module's text)")
    ap.add_argument("--assemble", action="store_true", help="--build: data/city.ground.bin and .json of the tiles built")
    ap.add_argument("--publish", action="store_true", help="--build: each built tile's ground as the page fetches it, "
                    "data/tiles/TILE.ground.bin, and data/tiles.json (tools/tile_file.py)")
    ap.add_argument("--against", action="store_true", help="--build: build nothing; each built tile against its report alone")
    ap.add_argument("--out", help="--build: the folder of the built tiles (reports/city-ground)")
    ap.add_argument("--block-gb", type=float, help="--build: every block's process counted at this GB (else its own peak of the last run, block_costs)")
    ap.add_argument("--reserve-gb", type=float, default=0.0, help="leave this memory and one core for concurrent lane generation")
    ap.add_argument("--release-file", help="return the reservation to the block pool once this file exists")
    ap.add_argument("--plan", action="store_true", help="build nothing: the tiles whose key differs from the one written "
                    "when they were built (tools/tile_keys.py), why, and their blocks")
    ap.add_argument("--changed", action="store_true", help="--build: only the tiles whose key differs (--plan); "
                    "--resume says the same with --build")
    a = ap.parse_args(argv)
    a.margins = tuple(float(v) for v in a.margins.split(",") if v.strip())
    tiles = list(dict.fromkeys(a.tiles + (lines_tiles(a.every) if a.lines else []) + (city_tiles_all() if a.city else [])))
    if not tiles:
        ap.error("a tile's name, --lines or --city")
    if a.plan:
        _, why = plan(tiles, a.out, a.mesh)
        print("\n".join(plan_lines(tiles, why, a.block or BLOCK, a.out)), flush=True)
        return 0
    if not 0 <= a.reserve_gb < float("inf"):
        ap.error("--reserve-gb must be finite and nonnegative")
    if a.build:
        a.block, a.block_margin = a.block or BLOCK, BLOCK_MARGIN if a.margin is None else a.margin
        a.changed = a.changed or a.resume
        if a.block_margin != BLOCK_MARGIN and a.changed:
            ap.error(f"--changed: the keys hold for a margin of {BLOCK_MARGIN:g} m (tools/tile_keys.py REACH)")
        failed = []
        if not a.against and not (a.assemble and a.summary):
            import snapshot
            snapshot.require_current_data(ROOT)
            if not has_streets():
                raise SystemExit("city_ground: no data/city.streets.json (street_profile.py --city, a rebuild step)")
            reps, failed = build_blocks(tiles, a)
            if reps:
                t = [r["seconds"] for r in reps]
                n = sum(len(r["tiles"]) for r in reps)
                print(f"{len(reps)} blocks built: {sum(t) / 3600:.1f} h together, {sum(t) / max(n, 1):.0f} s a tile with ground ({n}); a block "
                      f"{float(np.median(t)):.0f} s at the median, {max(t):.0f} at the most; {max(r['peak GB'] for r in reps):.1f} GB at the most",
                      flush=True)
                try:  # (with the blocks of earlier runs that this one did not build again)
                    with open(os.path.join(a.out or GROUND_DIR, "blocks.json"), encoding="utf-8") as f:
                        now = {tuple(r["block"]) for r in reps}
                        reps_all = [r for r in json.load(f) if tuple(r["block"]) not in now] + reps
                except (OSError, ValueError):
                    reps_all = reps
                with open(os.path.join(a.out or GROUND_DIR, "blocks.json"), "w", encoding="utf-8", newline="\n") as f:
                    json.dump(reps_all, f, indent=1)
            if failed:
                print(f"{len(failed)} blocks failed: {', '.join(failed)}", flush=True)
        if a.against:
            r = against_alone(tiles, out=a.out)
            print(f"{r['tiles']} tiles built in a block and alone ({r['no report alone']} with no report alone): the border the same at "
                  f"{r['border the same']}, what stands in the tile at {r['built the same']}", flush=True)
            for row in r["not the same"]:
                print(f"   {row['tile']}: border {'the same' if row['border'] else 'not the same'}, built {'the same' if row['built'] else 'not the same'} "
                      f"(triangles {row['triangles'][0]} / {row['triangles'][1]})", flush=True)
        if a.assemble:
            n, missing, size = assemble(tiles, a.out)
            print(f"data/city.ground.bin: {n} tiles, {size / 1e6:.1f} MB; {len(missing)} of the tiles asked for have no ground built", flush=True)
        if a.publish:
            if failed:
                raise SystemExit("city_ground --publish: blocks failed, the tiles are not published")
            n, missing, size = publish(tiles, a.out)
            print(f"data/tiles/: {n} tiles' ground, {size / 1e6:.1f} MB, and data/tiles.json; {len(missing)} of the tiles "
                  f"asked for have no ground built", flush=True)
        return 1 if failed else 0
    run = {"ring": a.ring, "margin": a.margin, "margins": sorted(a.margins)}
    failed = []
    if not a.summary:
        import snapshot
        snapshot.require_current_data(ROOT)
        if a.block:
            if len(tiles) != 1 or a.margin is None:
                ap.error("--block takes one tile and --margin")
            from baseline_store import HeavyJob
            n2 = a.block * a.block
            side = 500.0 * a.block + 2 * a.margin
            est = BEFORE_S + n2 * expected(margin=a.margin) + BUILD_S[0] + BUILD_S[1] * (side / 1500.0) ** 2
            est += SQUARE_S * (side / 300.0 + 1) ** 2 if a.streets or not has_streets() else 0.0
            with HeavyJob("city tile", share={"gb": CITY_GB, "cores": 1}, expect=est):
                block_run(tiles[0], a.block, a.margin, a.mesh, a.threads, streets=a.streets)
            return 0
        if len(tiles) == 1:
            from baseline_store import HeavyJob
            with HeavyJob("city tile", share={"gb": CITY_GB, "cores": 1},
                          expect=expected(a.ring, a.margin, a.margins, a.streets or not has_streets()) + 60):
                city_run(tiles[0], a.ring, a.mesh, a.threads, streets=a.streets, margin=a.margin, margins=a.margins, pictures=a.pictures)
            return 0
        if not a.streets and not has_streets():
            raise SystemExit("city_ground: no data/city.streets.json (street_profile.py --city, a rebuild step): each tile "
                             "would build its own street squares, 26 s a square; --streets to do so")
        todo = [t for t in tiles if not (a.resume and fits(report_of(t, a.margin), run))]
        print(f"{len(tiles)} tiles, {len(tiles) - len(todo)} with a report of this run left out", flush=True)
        if todo:
            failed = many(todo, a)
    reps = [r for r in (report_of(t, a.margin) for t in tiles) if fits(r, run)]
    s = summary(reps)
    s["run"], s["failed"] = run, failed
    name = "city-summary" + ("" if a.margin is None else f"-m{a.margin:g}") + ("-margins" if a.margins else "") + ".json"
    with open(os.path.join(ROOT, "reports", "places", name), "w", encoding="utf-8", newline="\n") as f:
        json.dump(s, f, indent=1, ensure_ascii=False)
    print("\n".join(summary_lines(s)), flush=True)
    if failed:
        print(f"{len(failed)} tiles failed: {', '.join(failed)}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
