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

Many tiles take one shared turn of the heavy jobs and build --jobs at once, each in a process of its own (its peak
memory is the tile's; nothing is carried from one tile to the next), every 8th tile first so that a run cut short is
still a sample of the whole. A failed tile is counted and the rest go on. --resume leaves out a tile with a report of
the same ring and margin that holds the margins asked for. The summary (reports/places/city-summary.json, -margins
with --margins, and a few lines) adds the reports up: the steps' times, the memory, the lines' differences, the
margins' verdicts.
"""
import argparse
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


class Steps:
    """What a run took step by step: rows of {what, s, peak GB}, each counted from the end of the one before."""

    def __init__(self, clock=time.time, peak=None):
        if peak is None:
            from city_terrain import peak_gb as peak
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
    place_files.HELD[CITY] = (city_tile.as_line(sl), {"areas": [a for _, a in sl["areas"]]})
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
           "border": {label: border_of(kept[label][0][0], box) for label, _ in boxes}, "lines": {}}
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
    place_files.HELD[CITY] = (city_tile.as_line(sl), {"areas": [q for _, q in sl["areas"]]})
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
    a = ap.parse_args(argv)
    a.margins = tuple(float(v) for v in a.margins.split(",") if v.strip())
    tiles = list(dict.fromkeys(a.tiles + (lines_tiles(a.every) if a.lines else [])))
    if not tiles:
        ap.error("a tile's name or --lines")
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
