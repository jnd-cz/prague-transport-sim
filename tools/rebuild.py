# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rebuild lines from the snapshot: every build step, one log per step.

    python -P -E tools/rebuild.py 17 22         # lines (default: all)
    python -P -E tools/rebuild.py --parallel     # also the lines side by side
    python -P -E tools/rebuild.py 9 --from build_line   # that step runs again (track = build_line, heights =
                                                        # line_heights, ground = ground_mesh), the others as their
                                                        # inputs say
    python -P -E tools/rebuild.py --force        # every step runs

First, once, the city's track graph (track_graph: data/city.graph.json, from DI's network as every line's build_line
reads it, #715), its speeds (osm_speeds --graph, data/city.speeds.json), OSM's structures (graph_structures,
data/city.structures.json), its curvature (cant --graph, data/city.curvature.json) and the timetable's routes over it
(graph_routes, data/city.routes.json, after city_platforms below: its stops stand at the platforms' stop
points, #1241): none reads a line's file, and a line's build may take its route from them
(build_line.py --from-routes, #715 step 2). Then the city's world along it, still without a line (#715 step 4): its
platforms with their stop points and the timetable's stops bound to them (city_platforms: data/city.platforms.json,
data/city.stops.json), the survey round every track (dtm --city: data/city.dtm.json; it reads the platforms), the survey's lines round
it (zps_source --city: data/city.zps.json: the walls and the stairs' edges the ground reads, #715 stage C), what
every track is laid in by IPR's network scheme (ipr_track_scheme: data/city.scheme.json, #1112: the styles' baseline, the
edges' and the lines'; it reads the graph and the stops' names) and the
track styles of every edge with the rails' height over the bed (edge_styles: data/city.styles.json; it reads the
survey and the lidar as it is, before ipr_pits), the bed of every edge (edge_beds: data/city.beds.json, #715 stage C; it reads the
styles and the survey), the tracks' frame for the beds' pattern (track_frame: data/city.trackframe.json, #1407) and the placed objects round every track (features --city:
data/city.features.json, #973; it reads the survey and the platforms), and the trams' part of the timetable for the page
(tram_feed: data/tram.gtfs.zip, #985) with the depot nearest by track to each of its platforms (stop_depots:
data/city.depots.json, #985), and what stands on the track per edge and direction: the signals, stop points and
crossings by the line's placement rules along every route and track (city_placement: data/city.placement.json,
#1025), the driver's signs by it and by the features (track_plates: data/city.plates.json, #1521), and the city's road and footway graphs with their crossings of the track, the junctions and their stop places
(street_graph: data/city.roads.json, data/city.footways.json, #16), and the tracks where the timetable's trams rest at
the termini between their trips (loop_rests: data/city.rests.json, #1161; it reads the placement's stops and the
roads' crossings), and the tram heads where they stand, each tied to
the crossings it guards and its pole (city_heads: data/city.heads.json, #1035), and each junction's controller: its
signal groups, their conflicts and the trolley wire contacts (junctions: data/city.junctions.json, #33), and a plan of
each for the controller core (junction_plan --records: data/city.plans.json, its stages, intergreens and least greens, which the
page runs with `?core=1` alone, #33). After the lines' heights, which write the city's with them, the
structures under every edge (edge_structures: data/city.decks.json) and its cross level (edge_cross_level:
data/city.crosslevel.json): both read the built top of rail; then the city's street surface (street_profile --city:
data/city.streets.*, 2,580 squares of 300 m in a pool, what a tile's ground reads as a line's reads its own, #715
stage C), and the contact wire's height over every edge, lower under a structure (edge_wire: data/city.wire.json,
#1059), and on the street surface the carriageway's division (carriageway: data/city.carriageway.json, #556) and the
city's lanes and junction paths on it (city_lanes --areas: data/city.lanes.json, #1188). The city's steps run each
when the steps whose files it reads have ended (WAITS, WAITS_AFTER: side by side
where they read nothing of each other, #1157). Then per line:
build_line first, then platforms (dtm names the shelters' stops from them, #617); then, side by side (each step
reads only what those two wrote, and only the first group writes data/lineN.json, each writer whole and renamed):
  osm_speeds → cant → clearances → survey points (→ for line 17: OSM signals) → the OSM validation
  dtm → zps_source (lines with surveyed streets, not those in dtm_packages.HOLD: the areas, then
    the source lines for review mode)
then placement (the signals and the platforms placed, and the stop types from the survey's areas: after dtm, #701),
then track_styles (the maintainer's marks, the grassed-track list and the survey's grass track with their holes, and the
rails' height over the bed, #479, #503, #480: it reads the survey's areas and writes data/lineN.json), then ipr_pits once
(IPR's pits under the survey's streets filled from their rim, data/ipr.fills.json from every line's survey: the steps
after it read the raster so, #867; dtm and track_styles before it read it as it is), then line_heights
once for all the lines rebuilt (the top of rail, #197: the network's profile reads every line's survey sidecar and the
lines' lift, so it runs after them all), then line_structures per line (the spans, decks and underpasses: they read the
built top of rail, #480) and cross_level (the cross level of paved track where the road tilts across it: it reads the
opposite track's offset and the spans, #538), and for lines with surveyed streets street_profile (the street surfaces
generated from profiles, data/lineN.streets.*, #512: they read the built top of rail and the survey's areas), then per
line, the lines side by side as memory holds them (GROUND_GB each, #1157) and beside the city's steps that read the
heights, but for its street surface, which runs after both with the memory to itself, ground_mesh (data/lineN.ground.*:
it reads the street surfaces), network (data/lineN.network.json: it reads the ground file, #658) and build_id (the line
file's CRC-32 into the provenance of the files the page loads with it, which refuses a set of two builds, #702), then the
validation report (tools/validation.py, #23). On a line with surveyed streets the steps after dtm need its survey file:
a step that reads it and finds none stops the build (tools/step_inputs.py, #701). The ground reads the city mesh from the
machine cache (tools/city_terrain.py: outside the checkout, so its key is declared in the step's record); where the
mesh of the current inputs is not there, city_terrain.py builds it from the pits on, beside the heights (15 min, 15 GB). Last, a rebuild of every line
(a batch's) builds the city's tiles whose key changed and publishes every tile as the page fetches it (city_ground.py
--city --build --changed --publish: data/tiles/TILE.ground.bin and data/tiles.json, #715 stage D; then the layers
of each tile's one objects file, data/tiles/TILE.objects.bin (#1149, tools/tile_file.py: each step writes its layer
and packs the tiles whose layer changed): tile_objects.py
the buildings, walls and trees per tile on that ground, step 5, and
tile_tracks.py the tracks per tile, tile_zebras.py the crossings' paint per tile, tile_tunnels.py the tunnels through rock,
tile_decks.py the survey's decks over the ground, tile_platforms.py the stops' platforms the survey does not draw (#1058),
tile_network.py the footways, crossings, doors, platforms' accesses and roads' heights per tile (#1189),
bridge_ways.py the ways on bridges on the decks the tiles' models carry them at (the survey's where near), data/city.bridgeways.json,
and tile_features.py the placed objects per tile,
#31; each layer a cached step, from the index as the ground left it, #1243; about 20 min where
reports/city-ground holds none); a rebuild of some lines builds none.

A step whose tool, the modules it imports and the files it read hash as in one of its recorded runs is skipped, and
its outputs and log are put back as that run left them (tools/stepcache.py, #511): a rebuild after a change to one
rule runs the steps that read what changed. Its turn among the heavy jobs says what a full run takes, from each step's
last recorded run (full_time, #815): its watch measures it against that. The steps side by side are keyed with data/lineN.json as build_line
left it (what they read of it; the writers rewrite it meanwhile).
Logs: reports/rebuild/lineN.<step>.log, summary in lineN.log (each step's seconds, CPU seconds and the most memory it
held at once, or "skip", and why it ran), reports/rebuild/heights.log, heights.summary.log, ground.summary.log,
validation.md; reports/rebuild/timeline.jsonl, a line per step as it ends (where: a line or the city, the step, its
start, seconds, CPU seconds, peak GB, exit or "skip"), from which the run's critical path and idle cores are read
(#1041). After it: python -I tools/snapshot.py data-publish.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from dtm_packages import DTM, HOLD, select_packages  # noqa: E402
import stepcache  # noqa: E402
import step_inputs  # noqa: E402

PY = [sys.executable, "-P", "-E"]
BUILD = {"9": ["--line", "9", "--then", "10"], "22": ["--line", "22", "--headsign", "Zahradní Město"]}
ALIAS = {"track": "build_line", "heights": "line_heights", "structures": "line_structures", "ground": "ground_mesh"}
CACHE = None  # (stepcache.Cache of ROOT, made by main)
FORCE = set()  # steps that run whatever their records say ("*": all)
CPU = []  # (the CPU seconds of each step run)
TIMELINE = None  # (reports/rebuild/timeline.jsonl, opened by main: a line per step, #1041)
TIMELINE_LOCK = threading.Lock()   # (lines and their steps side by side write it)
# numpy's BLAS threads per step: by default one per core in every process, and with the steps and lines side by side
# hundreds of them fought for 24 cores (an ADMM-sized inverse and 300 products, n 1200: 5.1 s against 0.08 s with 4
# threads, #511). A line's steps run four at a time (and lines side by side), the heights alone. The same numbers
# whatever runs beside them: they enter the results' last bits, so the steps' keys (tools/stepcache.py ENV). An
# OPENBLAS_NUM_THREADS of the caller's own is kept. The ground's steps run one line at a time, as the heights.
BLAS = {"line": "1", "heights": "4", "ground": "4"}


def step_env(phase, needs=()):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if "OPENBLAS_NUM_THREADS" not in os.environ:
        env["OPENBLAS_NUM_THREADS"] = BLAS[phase]
    if needs:  # (the inputs the step may not go on without: tools/step_inputs.py; not in the steps' keys)
        env[step_inputs.NEEDS] = ",".join(needs)
    return env


def needs(line):
    """The inputs a line's steps after dtm.py need: its survey file, where the line has surveyed streets (#701)."""
    return (f"data/line{line}.dtm.json",) if line in DTM and line not in HOLD else ()


BEFORE = ("platforms.py",)  # (the writers that run before the groups: a step beside them reads what they write, #617)


def writers(line):
    """The steps that read build_line's output and write beside it, in order."""
    out = [["platforms.py", "--line", line], ["osm_speeds.py", "--line", line], ["cant.py", "--line", line], ["clearances.py", "--line", line]]
    # (OSM's signals on line 17 alone: their placement solved there before they go elsewhere; maintainer, #348, #22)
    if line == "17":
        out.append(["osm_signals.py", line])
    # (the validation counts OSM's signals as found before placement places them, #22)
    return out + [["osm_validate.py", line]]


def after(line):
    """The steps after the groups, in order: placement (it reads the platforms and OSM's signals, and the survey for the
    stop types: beside dtm.py it read the previous build's survey, #701), then the track styles (they read the survey's
    areas, and the heights read the styles: #479). (No feature layer of the line's: the tiles' is the city's, #1145.)"""
    return [["placement.py", "--line", line], ["track_styles.py", "--line", line]]


def steps(line, say=True):
    """The steps in order before the groups (build_line, then the platforms), the groups that run side by side (each
    group's steps in order), and the steps after them. The platforms go before: dtm names each shelter's stop from their
    polygons, and beside them it read whichever lineN.json was there first (#617: #512's rebuild wrote no shelter's
    stop)."""
    w = writers(line)
    first = [["build_line.py", *BUILD.get(line, ["--line", line])], *[st for st in w if st[0] in BEFORE]]
    groups = [[st for st in w if st[0] not in BEFORE]]   # (no Geoportál of the line's: the build reads the city's, #1145)
    if line in HOLD:
        if say:
            print(f"line {line}: survey held, not built ({HOLD[line]}; tools/dtm_packages.py HOLD)", flush=True)
    elif line in DTM:
        opl = [str(p.opl) for p in select_packages(ROOT, districts=DTM[line])]
        groups.append([["dtm.py", "--line", line, *opl], ["zps_source.py", "--line", line]])
    return first, groups, after(line)


def names():
    """Every step's name (for --from)."""
    out = {"build_line", "dtm", "zps_source", "ipr_pits", "line_heights", "line_structures", "cross_level", "street_profile"}
    out |= {st[0][:-3] for st, _, _ in CITY + CITY_AFTER}
    out |= {st[0][:-3] for st in PACKERS}
    return out | {st[0][:-3] for st in writers("17") + after("17") + ground_steps("17")}


def ground_steps(line):
    """A line's steps after its street surfaces, in order: its ground (the network built apart: a change to a traffic
    rule runs the network alone), the network on it, the build ID in the files (#702)."""
    return [["ground_mesh.py", "--line", line, "--no-network"], ["network.py", "--lines", line], ["build_id.py", "--line", line]]


def run_step(label, st, log, phase0=None, phase="line", needs=(), declared=None):
    """One step, or its outputs put back when a record of it holds: (name, seconds, exit code or "skip", why, key,
    record, ran). needs: the inputs the step may not go on without (tools/step_inputs.py); declared: what it reads that
    its trace cannot see ({name: a value that changes with it}, tools/stepcache.py Cache.save)."""
    key, t, env = CACHE.name(label, st[0], st[1:]), time.time(), step_env(phase, needs)
    name = st[0][:-3]
    rec, why = (None, "--force" if "*" in FORCE else "--from") if FORCE & {"*", name} else CACHE.match(key, phase0, env, declared)
    if rec:
        CACHE.restore(rec, stepcache.relpath(ROOT, log))
        timeline(label, st, t, None, "skip")
        return st[0], round(time.time() - t), "skip", f"as run {rec['when']}, {rec['secs']:.0f} s", key, rec, False
    tmp = CACHE.tmp_record(key)
    timeline(label, st, t, None, "start")
    with open(log, "w", encoding="utf-8") as f:
        r = subprocess.run(CACHE.command(PY, st[0], st[1:], tmp), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env=env)
    rec = CACHE.save(key, tmp, log, declared) if r.returncode == 0 else None
    if rec:
        CPU.append(rec.get("cpu", 0))
    timeline(label, st, t, rec, r.returncode)
    return st[0], round(time.time() - t), r.returncode, why, key, rec, True


def timeline(label, st, t, rec, code):
    """A step's line in reports/rebuild/timeline.jsonl as it ends: where (a line or the city), the step and its
    arguments, its start (s since the epoch), seconds, CPU seconds and peak GB (its record's, tools/stepcache.py), exit or
    "skip" (#1041). A step that runs also gets a line as it starts, exit "start" with its start alone: with steps side
    by side the overview reads what runs now from the starts no end answers (#1157)."""
    if TIMELINE is None:
        return
    row = {"where": label, "step": st[0][:-3], "args": st[1:], "start": round(t, 1), "secs": round(time.time() - t, 1),
           "cpu": rec.get("cpu") if rec else None, "peak_gb": rec.get("peak_gb") if rec else None, "exit": code}
    if code == "start":
        row = {k: row[k] for k in ("where", "step", "args", "start", "exit")}
    with TIMELINE_LOCK:
        TIMELINE.write(json.dumps(row) + "\n")
        TIMELINE.flush()


def run_steps(line, sts, phase0=None, needs=()):
    """Steps in order, each with its own log; (failed step or None, run_step's results)."""
    times = []
    for st in sts:
        log = os.path.join(ROOT, "reports", "rebuild", f"line{line}.{st[0][:-3]}.log")
        times.append(run_step(f"line{line}", st, log, phase0, needs=needs))
        if times[-1][2] not in (0, "skip"):
            return st[0], times
    return None, times


def side_by_side(line, groups, before):
    """The groups side by side, after the steps `before` (their run_step results). A file one group rewrites while
    another reads it (data/lineN.json) enters the reader's key as it was before the groups started: phase0, those
    files' states then."""
    paths = {r for t in before for r in (t[5]["outputs"] if t[5] else ())}
    for g in groups:
        for st in g:
            recs = CACHE.records(CACHE.name(f"line{line}", st[0], st[1:]))
            paths.update(recs[0]["outputs"] if recs else ())
    phase0 = {r: CACHE.hashes.state(r) for r in paths}
    with ThreadPoolExecutor(len(groups)) as ex:  # (threads only wait on the step processes)
        res = list(ex.map(lambda g: run_steps(line, g, phase0), groups))
    owner = {}
    for gi, (_, ts) in enumerate(res):
        for t in ts:
            for r in (t[5]["outputs"] if t[5] else ()):
                owner.setdefault(r, set()).add(gi)
    for gi, (_, ts) in enumerate(res):
        for t in ts:
            rec = t[5]
            if not (t[6] and rec):
                continue
            moved = [r for r in rec["inputs"] if r in phase0 and owner.get(r, set()) - {gi}]
            if moved:
                for r in moved:
                    rec["inputs"][r] = phase0[r]
                rec["phase"] = moved
                CACHE.amend(t[4], rec)
    return res


def rebuild(line):
    os.makedirs(os.path.join(ROOT, "reports", "rebuild"), exist_ok=True)
    t0 = time.time()
    first, groups, then = steps(line)
    fail, times = run_steps(line, first)
    if not fail:
        for f, ts in side_by_side(line, groups, list(times)):
            times += ts
            fail = fail or f
    if not fail:
        fail, ts = run_steps(line, then, needs=needs(line))
        times += ts
    with open(os.path.join(ROOT, "reports", "rebuild", f"line{line}.log"), "w", encoding="utf-8") as f:
        f.write(summary(times))
        cpu = sum(t[5].get("cpu", 0) for t in times if t[6] and t[5])
        f.write(f"wall clock {time.time() - t0:.0f} s, cpu {cpu:.0f} s\n")
    ran = [t[0][:-3] for t in times if t[6]]
    if fail:
        return f"line {line}: FAILED at {fail}, see reports/rebuild/line{line}.{fail[:-3]}.log"
    return f"line {line}: done in {(time.time() - t0) / 60:.1f} min, {ran_text(ran, len(times))}"


def summary(times):
    """A line per step: its seconds, the CPU seconds of its process when it ran (all its threads: CPU over seconds is the
    cores it kept busy), the most memory it held at once (every process of it together, #1041), and why it ran or what
    it was skipped for."""
    out = []
    for name, secs, code, why, _, rec, _ in times:
        cpu = f"cpu {rec.get('cpu', 0):5.0f} s  " if code != "skip" and rec else ""
        gb = f"{rec['peak_gb']:5.1f} GB  " if code != "skip" and rec and rec.get("peak_gb") is not None else ""
        out.append(f"{name:18s} {secs:5d} s  {cpu}{gb}{'skip  ' if code == 'skip' else f'exit {code}'}  ({why})\n")
    return "".join(out)


def ran_text(ran, n):
    return f"ran {', '.join(ran)}" + (f"; {n - len(ran)} skipped" if len(ran) < n else "") if ran else f"all {n} steps skipped"


# The city's steps before the lines, in order: (the step, its log, what it makes). None reads a line's file.
CITY = [(["track_graph.py"], "track_graph.log", "the track graph"),
        (["osm_speeds.py", "--graph"], "graph_speeds.log", "the track graph's speeds"),  # (and the way trams run on each edge)
        (["graph_structures.py"], "graph_structures.log", "the track graph's structures"),  # (OSM's bridges, tunnels, roads under)
        (["cant.py", "--graph"], "graph_curvature.log", "the track graph's curvature"),
        (["geoportal.py", "--city"], "city_geoportal.log", "Geoportál round every track"),  # (LOD2, bridges, walls, trees; #715)
        # (the whole Budovy 3D layer by #610's rule, the review's answers, the terrain's silhouette; #715 stage D step 4)
        (["city_landmarks.py", "--build"], "city_landmarks.log", "the city's landmarks and silhouette"),
        # the city's world along the graph (#715 step 4): each reads the ones before it
        (["city_platforms.py"], "city_platforms.log", "the city's platforms and stops"),
        # (after the speeds' one-way tracks; the stops' signs from the platforms' stop points, #1241)
        (["graph_routes.py"], "graph_routes.log", "the track graph's routes"),
        (["dtm.py", "--city"], "city_dtm.log", "the city's survey"),  # (it names the shelters' stops from the platforms)
        (["zps_source.py", "--city"], "city_zps.log", "the city's survey lines"),  # (walls, stairs edges; the stairs' areas)
        # (the styles' baseline where no fact or source says, the edges' and the lines': the graph, the stops' names; #1112)
        (["ipr_track_scheme.py"], "ipr_track_scheme.log", "the track surfaces by IPR's network scheme"),
        (["edge_styles.py"], "edge_styles.log", "the track styles of every edge"),  # (the survey's areas; the lidar before ipr_pits)
        (["edge_beds.py"], "edge_beds.log", "the beds of every edge"),  # (the styles, the survey's areas; #715 stage C)
        (["track_frame.py"], "track_frame.log", "the tracks' frame for the beds' pattern"),  # (the styles, the beds; #1407)
        (["edge_cant.py"], "edge_cant.log", "the cant of every edge"),  # (the speeds, platforms, roads, the routes' ends)
        (["features.py", "--city"], "city_features.log", "the city's placed objects"),  # (the survey's shelters, the platforms; #973)
        (["tram_feed.py"], "tram_feed.log", "the trams' timetable package"),  # (the page's runs and run cards, #985)
        (["stop_depots.py"], "stop_depots.log", "the depots nearest by track"),  # (the graph, the platforms; #985 step 5)
        # (the routes, the platforms, the survey, the timetable package; #1025)
        (["city_placement.py"], "city_placement.log", "what stands on the track per edge and direction"),
        # (the placement's switches, the features' labelled supports, the photographed signs of truth.json; #1521)
        (["track_plates.py"], "track_plates.log", "the driver's signs beside the speed boards"),
        # (the graph and OSM's extract alone; #16)
        (["street_graph.py"], "street_graph.log", "the city's road and footway graphs"),
        # (the routes, the speeds, the feed's runs with the depots, the placement's stops, the roads' crossings: where
        # the trams rest at the termini; #1161)
        (["loop_rests.py"], "loop_rests.log", "the termini's resting tracks"),
        # (the graph and the routes alone: an edge's way, its radii, the switches' sides, for the page's ride; #715)
        (["edge_drive.py"], "edge_drive.log", "the edges' driving facts"),
        # (the graph and OSM's extract alone: a place's street and quarter on the page; #1107)
        (["city_names.py"], "city_names.log", "the names of the streets along the tracks and of the quarters"),
        # (the placement's heads, the road graph's crossings, the features' survey points, the routes; the survey's areas
        # and the track styles for what carries them, tools/signal_carriers.py; #1035)
        (["city_heads.py"], "city_heads.log", "the tram heads where they stand"),
        # (the heads, the road graph, the routes: each junction's signal groups, conflicts and wire contacts; #33)
        (["junctions.py"], "junctions.log", "the junctions' controllers"),
        # (the records, the placement's on-demand crossing, the heads' stop lines, the routes' trips, truth.json's facts; #33)
        (["junction_plan.py", "--records"], "junction_plan.log", "the junctions' plans")]
# The city's steps after the lines' heights (line_heights writes data/city.heights.json with the lines'): they read it.
CITY_AFTER = [(["deck_fit.py", "--city"], "city_deck_fit.log", "the city's decks laid to their ways"),  # (the rails first, #1018)
              (["edge_structures.py"], "edge_structures.log", "the structures under every edge"),
              # (the curvature, the cant, the speeds, the routes, the placement's stops, the heights' gradients; #1056)
              (["edge_limits.py"], "edge_limits.log", "the speed limits and boards per edge and direction"),
              (["edge_cross_level.py"], "edge_cross_level.log", "the cross level of every edge"),  # (the decks, the styles)
              (["street_profile.py", "--city", "--changed"], "city_street_profile.log", "the city's street surface"),  # (the heights, decks)
              # (the built top of rail, the bridge models, the posted clearances; #1059)
              (["edge_wire.py"], "edge_wire.log", "the contact wire's height over every edge"),
              # (the roads, the street surface, the survey once the decks are fit, TSK's layers, the photo's paint; #556)
              (["carriageway.py"], "city_carriageway.log", "the carriageway's division"),
              # (the division, the roads, the heads' groups, the track with its routes and structures; the junctions
              # as areas with arms; #1188)
              (["city_lanes.py", "--areas"], "city_lanes.log", "the city's lanes and junction paths")]


# What each of the city's steps waits for, by its tool: the steps of its list whose files it reads (#1157). A step
# starts when those have ended, so the ones that read nothing of each other run side by side: in batch N's rebuild the
# 23 steps before the lines took 37 min one after another on one core, their longest chain (the graph, its speeds, the
# platforms, the survey, the styles, the beds) 21. A file two steps write (data/city.dtm.json: dtm --city, then
# deck_fit --city after the heights) is its last writer's in the list. tools/test_rebuild.py holds the table against
# what each step read in its last recorded run: a step that reads another's file without naming it here fails there.
WAITS = {
    "track_graph": (), "tram_feed": (),
    "osm_speeds": ("track_graph",), "graph_structures": ("track_graph",), "cant": ("track_graph",),
    "geoportal": ("track_graph",), "city_landmarks": ("track_graph",),
    "street_graph": ("track_graph", "graph_structures", "dtm"),   # (the tunnels and the decks over them, #449)
    "stop_depots": ("track_graph", "city_platforms"), "city_names": ("track_graph",),
    "loop_rests": ("track_graph", "graph_routes", "osm_speeds", "stop_depots",   # (vehicle_runs reads the depots)
                   "city_placement", "street_graph"),   # (the placement's stops, the roads' crossings)
    "graph_routes": ("track_graph", "osm_speeds", "city_platforms"), "city_platforms": ("track_graph", "osm_speeds"),
    "edge_drive": ("track_graph", "graph_routes"),
    "dtm": ("track_graph", "city_platforms"), "zps_source": ("dtm",),
    "ipr_track_scheme": ("track_graph", "city_platforms"),
    "edge_styles": ("dtm", "ipr_track_scheme", "osm_speeds", "graph_structures"),
    "edge_beds": ("dtm", "edge_styles"),
    "track_frame": ("dtm", "edge_styles", "edge_beds"),
    "edge_cant": ("city_platforms", "graph_routes", "ipr_track_scheme", "osm_speeds", "graph_structures"),
    "features": ("cant", "dtm", "city_platforms", "graph_structures"),
    "city_placement": ("dtm", "city_platforms", "graph_routes", "osm_speeds", "tram_feed", "features",
                       "graph_structures",    # (the bridges and tunnels: a street over or under the track, #1234)
                       "geoportal"),          # (the buildings the switches' lamps keep out of, #1252)
    "track_plates": ("track_graph", "features", "city_placement"),
    "city_heads": ("dtm", "features", "street_graph", "city_placement", "graph_routes", "edge_styles"),
    "junctions": ("city_heads", "street_graph", "graph_routes"),
    "junction_plan": ("junctions", "city_placement", "city_heads", "graph_routes", "track_graph"),
}
# (after the heights: the decks' fit rewrites the survey's file, so what reads the survey there waits for it, the wire
# too: its tunnels are the survey's underground areas no deck covers, #1152; the limits read neither the decks nor the
# cross level and run beside the street surface, as the wire does once the decks are fit)
WAITS_AFTER = {
    "deck_fit": (), "edge_limits": (), "edge_wire": ("deck_fit",),
    "edge_structures": ("deck_fit",), "edge_cross_level": ("deck_fit", "edge_structures"),
    "street_profile": ("deck_fit", "edge_structures", "edge_cross_level"),
    "carriageway": ("deck_fit", "street_profile"), "city_lanes": ("carriageway",),
}
STEP_GB = 2.0   # (a step with no record of its peak: the city's steps hold 0.4 to 6 GB)


def room_gb():
    """The memory the steps side by side may hold together: what is free now, less 4 GB for the rest of the machine;
    None where the machine does not say."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from sysinfo import available_gb
    free = available_gb()
    return None if free is None else max(STEP_GB, free - 4.0)


def by_need(steps, waits, run, gb=lambda st: STEP_GB, most=None, room=None, ended=()):
    """The steps [(step, log, what)] each started once the steps it waits for (waits[its tool's name]) have ended, as
    many side by side as `most` (half the cores) and as `room` GB hold by each step's `gb` (a step larger than the room
    runs alone); run(step, log) is run_step's result. After a step fails no other starts; those running end. ended:
    the steps of an earlier call that these may wait for.
    Returns (the results in the list's order, of the steps that ran; the first failed step's (step, log, what) or None)."""
    most = most or max(1, (os.cpu_count() or 2) // 2)
    name = lambda st: st[0][:-3]  # noqa: E731
    unknown = {w for st, _, _ in steps for w in waits[name(st)]} - {name(st) for st, _, _ in steps} - set(ended)
    assert not unknown, f"steps waited for that the list does not hold: {sorted(unknown)}"
    done, running, res, failed = set(ended), {}, {}, []
    cv = threading.Condition()

    def work(item):
        st, log, _ = item
        try:
            r = run(st, log)
        except BaseException as e:  # (a thread's exception would leave the others waiting for ever)
            r = (st[0], 0, f"{type(e).__name__}: {e}", "", None, None, True)
        with cv:
            res[name(st)] = r
            del running[name(st)]
            if r[2] in (0, "skip"):
                done.add(name(st))
            else:
                failed.append(item)
            cv.notify_all()

    left = list(steps)
    with cv:
        while left or running:
            started = False
            for item in list(left):
                if failed:
                    break
                n = name(item[0])
                if not set(waits[n]) <= done or len(running) >= most:
                    continue
                need = gb(item[0])
                if running and room is not None and sum(running.values()) + need > room:
                    continue
                left.remove(item)
                running[n] = need
                threading.Thread(target=work, args=(item,), daemon=True).start()
                started = True
            if failed and not running:
                break
            if not running and not started:
                raise AssertionError(f"steps that wait for each other: {[name(i[0]) for i in left]}")
            if not started or failed:
                cv.wait()
    return [res[name(st)] for st, _, _ in steps if name(st) in res], (failed[0] if failed else None)


def last_gb(label):
    """A step's peak memory in its last recorded run (STEP_GB without one), for by_need."""
    def gb(st):
        recs = CACHE.records(CACHE.name(label, st[0], st[1:]))
        peak = float(recs[0].get("peak_gb") or STEP_GB) if recs else STEP_GB
        # On Linux a step's record gives the largest process. Count the new workers and the parent together.
        if label == "city" and st[0] in ("edge_styles.py", "edge_cross_level.py", "graph_routes.py"):
            jobs = min(int(os.environ.get("TRAM_CITY_JOBS", "1")), max(1, (os.cpu_count() or 2) // 2))
            if jobs > 1:
                peak = max(peak, (jobs + 1) * (1.0 if st[0] == "graph_routes.py" else 3.5))
        return peak
    return gb


def city():
    """The city's track graph and what lies along it, once, before the lines (CITY), each step when what it reads
    stands (WAITS): a line's build may take its route from the timetable's routes over the graph (build_line.py
    --from-routes, #715 step 2)."""
    t = time.time()
    os.makedirs(os.path.join(ROOT, "reports", "rebuild"), exist_ok=True)
    times, fail = by_need(CITY, WAITS, lambda st, log: run_step("city", st, os.path.join(ROOT, "reports", "rebuild", log), phase="heights"),
                          gb=last_gb("city"), room=room_gb())
    if fail:
        return f"{fail[2]}: FAILED, see reports/rebuild/{fail[1]}"
    with open(os.path.join(ROOT, "reports", "rebuild", "city.summary.log"), "w", encoding="utf-8") as f:
        f.write(summary(times))
    ran = [t_[0][:-3] for t_ in times if t_[6]]
    return f"the city's track graph: done in {(time.time() - t) / 60:.1f} min, {ran_text(ran, len(times))}"


MESH, MESH_EX = None, ThreadPoolExecutor(1)   # (city_mesh() under way since the pits: heights() starts it, ground() takes it)


def heights(lines):
    """IPR's pits under the survey's streets (tools/ipr_pits.py: one file for the city from every line's survey, read by
    every step after it, #867), then the top of rail of the lines rebuilt (tools/line_heights.py), after all their steps;
    what reads it per line. The city's steps that read it (CITY_AFTER) are city_after()'s."""
    t = time.time()
    log = os.path.join(ROOT, "reports", "rebuild", "ipr_pits.log")
    times = [run_step("city", ["ipr_pits.py"], log, phase="heights")]
    if times[-1][2] not in (0, "skip"):
        return f"IPR's pits of {', '.join(lines)}: FAILED, see reports/rebuild/ipr_pits.log"
    # (the city mesh the ground reads, from the pits on: its inputs are the rasters, the pits' fills, OSM and DI's
    # network, none of them the heights'; 15 min of batch N in which nothing else ran, #1157)
    global MESH
    MESH = MESH_EX.submit(city_mesh)
    log = os.path.join(ROOT, "reports", "rebuild", "heights.log")
    times.append(run_step("heights", ["line_heights.py", *lines], log, phase="heights"))
    if times[-1][2] not in (0, "skip"):
        return f"heights of {', '.join(lines)}: FAILED, see reports/rebuild/heights.log"
    # (the spans, decks and underpasses read the built top of rail: tools/line_structures.py, #480)
    for line in lines:
        # (the survey's decks laid to their ways once the rails are solved, before what reads the decks with them:
        # tools/deck_fit.py, #1018)
        if line in DTM and line not in HOLD:
            log = os.path.join(ROOT, "reports", "rebuild", f"line{line}.deck_fit.log")
            times.append(run_step(f"line{line}", ["deck_fit.py", "--line", line], log, phase="heights", needs=needs(line)))
            if times[-1][2] not in (0, "skip"):
                return f"deck fit of line {line}: FAILED, see reports/rebuild/line{line}.deck_fit.log"
        log = os.path.join(ROOT, "reports", "rebuild", f"line{line}.line_structures.log")
        times.append(run_step(f"line{line}", ["line_structures.py", "--line", line], log, phase="heights", needs=needs(line)))
        if times[-1][2] not in (0, "skip"):
            return f"structures of line {line}: FAILED, see reports/rebuild/line{line}.line_structures.log"
        # (the cross level of paved track reads the opposite track's offset and the spans: tools/cross_level.py, #538)
        log = os.path.join(ROOT, "reports", "rebuild", f"line{line}.cross_level.log")
        times.append(run_step(f"line{line}", ["cross_level.py", "--line", line], log, phase="heights", needs=needs(line)))
        if times[-1][2] not in (0, "skip"):
            return f"cross level of line {line}: FAILED, see reports/rebuild/line{line}.cross_level.log"
        # (the street surfaces read the top of rail and the survey: tools/street_profile.py --build, #512)
        if line in DTM and line not in HOLD:
            log = os.path.join(ROOT, "reports", "rebuild", f"line{line}.street_profile.log")
            times.append(run_step(f"line{line}", ["street_profile.py", "--build", line], log, phase="heights", needs=needs(line)))
            if times[-1][2] not in (0, "skip"):
                return f"street surfaces of line {line}: FAILED, see reports/rebuild/line{line}.street_profile.log"
    with open(os.path.join(ROOT, "reports", "rebuild", "heights.summary.log"), "w", encoding="utf-8") as f:
        f.write(summary(times))
    ran = [t[0][:-3] for t in times if t[6]]
    return f"heights and structures of {', '.join(lines)}: done in {(time.time() - t) / 60:.1f} min, {ran_text(ran, len(times))}"


# The city's step after the heights that takes the machine's memory by itself: its pool counts its workers by the
# memory free at its start (street_profile.CITY_WORKER_GB: ten workers, 28.8 GB in batch N), so it runs once the lines'
# ground has given its memory back; the others (a core and under 3 GB each) run beside the ground (#1157). What reads
# the street surface follows it there: the carriageway's division (5 min, 2 GB) and the lanes on it (4 min, 4 GB).
ALONE = ("street_profile", "carriageway", "city_lanes")


def city_after(alone=False, overlap=False):
    """The city's steps that read the top of rail (CITY_AFTER), after the lines' heights, each when what it reads
    stands (WAITS_AFTER): the decks' fit, the structures and the cross level in a chain, the limits and the wire
    beside them: main() runs these beside the lines' ground, which reads none of their files. alone: the street
    surface (ALONE), after both."""
    import contextlib
    import tempfile
    t = time.time()
    sts = [x for x in CITY_AFTER if (x[0][0][:-3] in ALONE) == alone]
    waits, gb, room, reserve = WAITS_AFTER, last_gb("city"), room_gb(), 0.0
    if overlap:
        # Ground and carriageway both read the street surface. Only the network packer needs the lanes.
        reserve = max(7.0, 1.25 * max(gb(st) for st, _, _ in sts if st[0] in ("carriageway.py", "city_lanes.py")))
        sts.append((CITY_TILES, "city_tiles.log", "the city's ground"))
        waits = {**waits, "city_ground": ("street_profile",)}

    def run(st, log):
        if st == CITY_TILES:
            return city_ground(reserve, release)
        result = run_step("city", st, os.path.join(ROOT, "reports", "rebuild", log), phase="heights")
        if release and st[0] == "city_lanes.py" and result[2] in (0, "skip"):
            with open(release, "x"):
                pass
        return result

    def need(st):
        if st == CITY_TILES:
            return 14.0
        if overlap and st[0] in ("carriageway.py", "city_lanes.py"):
            return reserve
        return gb(st)

    # A fresh path per run also covers lanes restored before ground has finished computing tile keys.
    with tempfile.TemporaryDirectory(prefix="city-overlap-") if overlap else contextlib.nullcontext() as folder:
        release = os.path.join(folder, "lanes-done") if folder else None
        times, fail = by_need(sts, waits, run, gb=need, room=room,
                              ended=[x[0][0][:-3] for x in CITY_AFTER if x[0][0][:-3] not in ALONE] if alone else ())
    if fail:
        return f"{fail[2]}: FAILED, see reports/rebuild/{fail[1]}"
    name = "city_streets.summary.log" if alone else "city_after.summary.log"
    with open(os.path.join(ROOT, "reports", "rebuild", name), "w", encoding="utf-8") as f:
        f.write(summary(times))
    ran = [t_[0][:-3] for t_ in times if t_[6]]
    what = "the city's street surface, division and lanes" if alone else "the city's structures, cross level, limits and wire"
    if overlap:
        what += " and ground"
    return f"{what}: done in {(time.time() - t) / 60:.1f} min, {ran_text(ran, len(times))}"


def city_mesh():
    """The key of the city mesh the ground reads (tools/city_terrain.py, in the machine cache), the mesh built first
    where the current inputs have none; None when that fails (reports/rebuild/city_terrain.log). The mesh lies outside
    the checkout, so the ground step declares the key (tools/stepcache.py): the key holds the mesh's inputs and code."""
    import contextlib
    import io
    import city_terrain
    try:
        with contextlib.redirect_stdout(io.StringIO()):  # (its inputs' counts)
            return city_terrain.cached()[1]
    except SystemExit:
        pass
    log = os.path.join(ROOT, "reports", "rebuild", "city_terrain.log")
    print("the city mesh of the current inputs is not there: tools/city_terrain.py builds it (13 min, 15 GB)", flush=True)
    t = time.time()
    timeline("city", ["city_terrain.py"], t, None, "start")
    with open(log, "w", encoding="utf-8") as f:
        r = subprocess.run([*PY, os.path.join(ROOT, "tools", "city_terrain.py")], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                           env=step_env("ground"))
    timeline("city", ["city_terrain.py"], t, None, r.returncode)   # (no tracer: seconds only)
    if r.returncode:
        return None
    with contextlib.redirect_stdout(io.StringIO()):
        return city_terrain.cached()[1]


MESH_GB = 17.3     # the city mesh at its peak (tools/city_terrain.py, untraced: its Job Object, 2026-12-23)
GROUND_GB = 13.0   # a line's ground at its peak as measured (batch N: 11.1, 11.9, 11.9, 5.6, 5.4 GB; #1157)


def ground(lines):
    """Each line's ground, the network on it and the build ID (ground_steps), after the heights and the street surfaces
    of all of them (the ground reads both). The lines side by side, as many as free memory holds at GROUND_GB each
    (#1157: a line's steps read and write its own files alone; one after another they took 56 min of batch N on one
    core). The city mesh: the one heights() started building, or built now."""
    global MESH
    t = time.time()
    mesh, MESH = (MESH.result() if MESH else city_mesh()), None
    if mesh is None:
        return f"ground of {', '.join(lines)}: FAILED, the city mesh: see reports/rebuild/city_terrain.log"

    def one(line):
        times = []
        for st in ground_steps(line):
            log = os.path.join(ROOT, "reports", "rebuild", f"line{line}.{st[0][:-3]}.log")
            times.append(run_step(f"line{line}", st, log, phase="ground", needs=needs(line),
                                  declared={"city mesh": mesh} if st[0] == "ground_mesh.py" else None))
            if times[-1][2] not in (0, "skip"):
                # (the line's network and ID wait for its ground; the other lines go on)
                return times, f"line {line} at {st[0]}, see reports/rebuild/line{line}.{st[0][:-3]}.log"
        return times, None
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from sysinfo import workers
    with ThreadPoolExecutor(workers(GROUND_GB, most=len(lines))) as ex:  # (threads only wait on the step processes)
        got = list(ex.map(one, lines))
    times = [x for ts, _ in got for x in ts]
    failed = [f for _, f in got if f]
    with open(os.path.join(ROOT, "reports", "rebuild", "ground.summary.log"), "w", encoding="utf-8") as f:
        f.write(f"city mesh {mesh}\n" + summary(times))
    if failed:
        return f"ground of {', '.join(lines)}: FAILED " + "; ".join(failed)
    ran = [t[0][:-3] for t in times if t[6]]
    return f"ground, network and build ID of {', '.join(lines)}: done in {(time.time() - t) / 60:.1f} min, {ran_text(ran, len(times))}"


ALL_LINES = ("9", "17", "22", "23", "37")   # (a rebuild of them all, a batch's, also builds the city's tiles)
CITY_TILES = ["city_ground.py", "--city", "--build", "--changed", "--publish"]
CITY_TILES_S = 20 * 60   # s: the city's 866 tiles built whole (heavy.py --history, city_ground's two full runs: 18.7 min)
TILE_OBJECTS = ["tile_objects.py"]   # (the buildings, walls and trees per tile, with their heights from the tiles' ground)
TILE_TRACKS = ["tile_tracks.py"]     # (the tracks per tile, each point with its top of rail and lean: the page's rails, #31)
TILE_FEATURES = ["tile_features.py"]  # (the placed objects per tile with the ground under each: street detail, furniture, #31;
                                      # the supports on their track's structure where it is over the ground: #1174)
TILE_ZEBRAS = ["tile_zebras.py"]     # (the pedestrian crossings' paint per tile, each bar on the tiles' ground, #1059)
TILE_TUNNELS = ["tile_tunnels.py"]   # (the tunnels through rock per tile: the vault, the floor, the portals, #1059)
TILE_DECKS = ["tile_decks.py"]       # (the survey's decks per tile: a bridge's surface over the ground, its slab, #1059)
TILE_PLATFORMS = ["tile_platforms.py"]  # (the stops' platforms the survey does not draw, as strips per tile, #1058)
TILE_NETWORK = ["tile_network.py"]   # (the footways, crossings, doors, platforms' accesses, roads' heights and the lanes at
                                     # crossings and Vienna-type stops per tile, #1189; it reads data/city.lanes.json)
BRIDGE_WAYS = ["bridge_ways.py"]     # (the ways on bridges on the decks the tiles' models carry them at, #1145)
# (the tiles' layers in the order they run: each a cached step (#1243), started from the index as the ground left it
# (tools/tile_file.py ground_only) and reading what the ones before it wrote; bridge_ways reads tile_objects' models)
PACKERS = [TILE_OBJECTS, TILE_TRACKS, TILE_FEATURES, TILE_ZEBRAS, TILE_TUNNELS, TILE_DECKS, TILE_PLATFORMS, TILE_NETWORK, BRIDGE_WAYS]


def after_lines(built):
    """What follows the lines' own steps, as main() runs it: the heights and what reads them per line; then, side by
    side (#1157), the city's steps that read the heights (city_after) and the lines' ground (ground): neither reads a
    file the other writes; then the city's street surface with the memory to itself (ALONE); then, for a batch's
    rebuild, the city's tiles, which read both. The summaries."""
    out = [heights(built)]
    if "FAILED" in out[-1]:
        return out
    with ThreadPoolExecutor(2) as ex:   # (threads only wait on the step processes)
        a, g = ex.submit(city_after), ex.submit(ground, built)
        out += [a.result(), g.result()]
    batch = sorted(built) == sorted(ALL_LINES) and not any("FAILED" in r for r in out)
    overlap = batch and os.environ.get("TRAM_CITY_OVERLAP") == "1" and (room_gb() or 0) >= 25
    if "FAILED" not in out[-2]:
        out.insert(-1, city_after(alone=True, overlap=overlap))
    if batch and not any("FAILED" in r for r in out):
        out.append(city_tiles(ground_ready=overlap))
    return out


def city_ground(reserve=0.0, release=None):
    """Run the self-scheduling ground builder inside the rebuild's heavy turn."""
    log = os.path.join(ROOT, "reports", "rebuild", "city_tiles.log")
    t = time.time()
    st = CITY_TILES + (["--reserve-gb", str(reserve)] if reserve else [])
    if release:
        st += ["--release-file", release]
    timeline("city", st, t, None, "start")
    with open(log, "w", encoding="utf-8") as f:
        r = subprocess.run([*PY, os.path.join(ROOT, "tools", st[0]), *st[1:]], cwd=ROOT, stdout=f,
                           stderr=subprocess.STDOUT, env=step_env("ground"))
    timeline("city", st, t, None, r.returncode)
    return st[0], round(time.time() - t), r.returncode, "tile keys", None, None, True


def note_later_objects(times):
    """The first packer leaves only its own objects files. A tile getting its first objects in a later layer
    was absent then, so no removal was traced. Record that absence for replay, just like pack_objects removing
    an old tile. Otherwise new tiles change the directory listing and rerun tile_objects on the next build."""
    _, _, _, _, key, first, _ = times[0]
    if not first or "data/tiles" not in first["listings"]:
        return
    later = {r for t in times[1:] if t[5] for r, h in t[5]["outputs"].items()
             if h and r.startswith("data/tiles/") and r.endswith(".objects.bin")}
    missing = later - first["outputs"].keys() - first["inputs"].keys()
    if missing:
        first["outputs"].update(dict.fromkeys(sorted(missing)))
        CACHE.amend(key, first)


def city_tiles(ground_ready=False):
    """The city's tiles as the page fetches them (#715 stage D): city_ground.py builds the tiles whose key changed
    (tools/tile_keys.py; every tile where reports/city-ground holds none) and publishes every tile's ground,
    data/tiles/TILE.ground.bin, with data/tiles.json. After the lines' ground, which built the city mesh it reads. Not
    a cached step: the tiles' own keys say what to build (its blocks' processes are not traced as a step's are).
    Then the index as the ground left it (tools/tile_file.py ground_only) and the layers' steps (PACKERS), each a
    cached step as the lines' are: a rebuild with nothing changed skips them, and a change runs the first step it
    reaches and every one after it, as each reads the index the one before it wrote (#1243: 14 min of a rebuild with
    nothing changed, the buildings' 588 s of them, ran on every run)."""
    import tile_file
    t = time.time()
    if not ground_ready and city_ground()[2]:
        return "the city's tiles: FAILED, see reports/rebuild/city_tiles.log"
    index = tile_file.load_index(ROOT)
    if index is None:
        return "the city's tiles: FAILED, no data/tiles.json after city_ground.py"
    tile_file.write_index(tile_file.ground_only(index, ROOT), ROOT)
    times = []
    for st in PACKERS:
        times.append(run_step("city", st, os.path.join(ROOT, "reports", "rebuild", f"{st[0][:-3]}.log"), phase="ground"))
        if times[-1][2] not in (0, "skip"):
            return f"the city's tiles: {st[0][:-3]} FAILED, see reports/rebuild/{st[0][:-3]}.log"
    note_later_objects(times)
    with open(os.path.join(ROOT, "reports", "rebuild", "city_tiles.summary.log"), "w", encoding="utf-8") as f:
        f.write(summary(times))
    ran = [x[0][:-3] for x in times if x[6]]
    return f"the city's tiles: done in {(time.time() - t) / 60:.1f} min, the layers' steps {ran_text(ran, len(times))}"


def full_time(lines, par, side=None, gside=1):
    """(the seconds a run of these lines takes when every step runs, the steps with no record), from each step's last
    recorded run in the step cache (#815): the city's steps by what they wait for (the longest chain, #1157); each
    line's steps before, beside (the longest group) and after; the lines one after another, or with --parallel side by
    side, `side` at a time (the longest line, or their sum over `side`); then the heights and what reads them per line;
    then the longer of the city's steps after them and the lines' ground, `gside` lines at a time; then the city's
    street surface, as main() runs them. A rebuild
    whose cache skips steps takes less: its time rule then never ends it early, and a full one is measured against
    what a full one takes (the history's median of 'rebuild.py' mixed both: 50 min, against 141 for a full run)."""
    missing = []

    def t(label, st):
        recs = CACHE.records(CACHE.name(label, st[0], st[1:]))
        if not recs or not recs[0].get("secs"):
            missing.append(f"{label} {st[0][:-3]}")
            return 0.0
        return float(recs[0]["secs"])

    def seq(label, sts):
        return sum(t(label, st) for st in sts)

    def chain(sts, waits):
        """The longest chain of the steps, each after what it waits for (the lists name a step after those)."""
        end = {}
        for st in sts:
            end[st[0][:-3]] = t("city", st) + max([end[w] for w in waits.get(st[0][:-3], ()) if w in end] or [0.0])
        return max(end.values() or [0.0])
    city = chain([st for st, _, _ in CITY], WAITS)
    per = []
    for line in lines:
        first, groups, then = steps(line, say=False)
        lab = f"line{line}"
        per.append(seq(lab, first) + max([seq(lab, g) for g in groups] or [0.0]) + seq(lab, then))
    if par and per:
        lined = max(max(per), sum(per) / max(1, side or len(lines)))
    else:
        lined = sum(per)
    heights = t("city", ["ipr_pits.py"]) + t("heights", ["line_heights.py", *lines])
    for line in lines:
        heights += t(f"line{line}", ["line_structures.py", "--line", line]) + t(f"line{line}", ["cross_level.py", "--line", line])
        if line in DTM and line not in HOLD:
            heights += t(f"line{line}", ["street_profile.py", "--build", line])
    per = [seq(f"line{line}", ground_steps(line)) for line in lines]
    ground = max(max(per), sum(per) / max(1, gside)) if per else 0.0
    after = max(ground, chain([st for st, _, _ in CITY_AFTER if st[0][:-3] not in ALONE], WAITS_AFTER))
    after += seq("city", [st for st, _, _ in CITY_AFTER if st[0][:-3] in ALONE])
    tiles = CITY_TILES_S + seq("city", PACKERS) if sorted(lines) == sorted(ALL_LINES) else 0.0
    return city + lined + heights + after + tiles, missing


def expect(lines, par, median=None, out=sys.stdout):
    """The seconds this rebuild says it expects (HeavyJob's expect): full_time(); where steps have no record, at least
    `median` (the history's of its kind, None without one); None when nothing is known."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from sysinfo import workers
    try:
        secs, missing = full_time(lines, par, workers(2.5, most=len(lines)) if par else None, workers(GROUND_GB, most=len(lines)))
    except (OSError, ValueError, KeyError) as e:  # (no raw/: the build itself says so; the estimate is not its business)
        print(f"rebuild: no expected time from the step cache ({e}); the history's: "
              + (f"{median / 60:.0f} min" if median else "none"), file=out, flush=True)
        return median
    if missing and median:
        secs = max(secs, median)
    print(f"rebuild: expected {secs / 60:.0f} min, a full run of {' '.join(lines)} by the step cache's last runs"
          + (f"; {len(missing)} steps without a record ({', '.join(missing[:4])}{' …' if len(missing) > 4 else ''})"
             + (f", so at least the history's {median / 60:.0f} min" if median else "") if missing else ""), file=out, flush=True)
    return secs or None


def stages_gb(lines):
    """The most the stages after the lines' own steps hold, from each step's peak in its kept runs (the step cache's
    peak_gb); None where no line's ground has one. The heights' largest step beside the city mesh; the lines' grounds
    side by side with the city's steps beside them (three at a time: a chain, the limits, the wire); the street surface
    by itself. The steps' peaks added up: their moments differ, so a run holds less (50 GB added up, 34 held)."""
    def peak(label, st):
        recs = CACHE.records(CACHE.name(label, st[0], st[1:]))
        return max([float(r.get("peak_gb") or 0) for r in recs] or [0.0])
    grounds = [max(peak(f"line{line}", st) for st in ground_steps(line)) for line in lines]
    if not any(grounds):
        return None
    tops = [peak("heights", ["line_heights.py", *lines])] + [peak(f"line{line}", ["street_profile.py", "--build", line]) for line in lines]
    beside = sorted((peak("city", st) for st, _, _ in CITY_AFTER if st[0][:-3] not in ALONE), reverse=True)[:3]
    alone = [peak("city", st) for st, _, _ in CITY_AFTER if st[0][:-3] in ALONE]
    return max(max(tops) + MESH_GB, sum(grounds) + sum(beside), *alone)


def held_gb(secs, records, last=10):
    """The most the last whole rebuilds held at a look (heavy.py --history), whatever their options (the stages after
    the lines' own steps, which hold the most, are the same with --parallel, --from or neither); None without one. A
    run the step cache cut short held little and says nothing of a whole one: under half of `secs`, the whole run's
    time. The most of the ten and not their middle: a claim too large waits longer, one too small loses the build."""
    got = [r["gb"] for r in records if (r.get("kind") or "").split(" ")[0] == "rebuild.py" and r.get("rc") == 0 and r.get("gb")
           and r.get("wall", 0) >= 0.5 * (secs or 0)]
    return max(got[-last:], default=None)


def claim_gb(lines, par, stages, held, wide):
    """The memory a rebuild says it takes from the machine's share (#735): what its stages held in their last runs
    (stages_gb), and no more than whole runs held together (held_gb); at least a line's build and PEAK_GB. Neither known:
    GROUND_GB for each of the `wide` grounds free memory holds now. That count alone was the claim before: made in the
    queue beside another job it read 2 grounds, 26 GB, and the run opened 4 at its turn and held 34."""
    from ground_mesh import PEAK_GB
    known = [g for g in (stages, held) if g]
    return round(max(2.5 * (len(lines) if par else 1), PEAK_GB, min(known) if known else GROUND_GB * wide), 1)


def turn(argv, records=None):
    """What a rebuild with these arguments asks of the queue: {"share", "expect"} for its HeavyJob."""
    from baseline_store import expected, history, kind_of
    from sysinfo import city_street_cores, workers
    lines, par, _ = args(argv)
    records = history() if records is None else records
    # (its expected time from a full run's steps, for the queue and its time rule, #815)
    secs = expect(lines, par, expected(kind_of(["rebuild.py", *argv]), records))
    try:
        stages = stages_gb(lines)
    except (OSError, ValueError, KeyError):  # (no raw/: the build itself says so, as in expect())
        stages = None
    gb = claim_gb(lines, par, stages, held_gb(secs, records), workers(GROUND_GB, most=len(lines)))
    return {"share": {"gb": gb, "cores": max(city_street_cores(), (os.cpu_count() or 2) // 2)}, "expect": secs}


def args(argv):
    """(lines, --parallel, the steps forced) from the command line; None when it does not parse."""
    lines, par, force, it = [], False, set(), iter(argv)
    for a in it:
        if a == "--parallel":
            par = True
        elif a == "--force":
            force.add("*")
        elif a == "--from":
            s = next(it, None)
            s = ALIAS.get(s, s)
            if s not in names():
                print(f"--from: no step {s!r}; the steps: {', '.join(sorted(names()))} (or {', '.join(ALIAS)})")
                return None
            force.add(s)
        elif a.startswith("-"):
            return None
        else:
            lines.append(a)
    return lines or list(ALL_LINES), par, force


STREETS = ("data/city.streets.json", "data/city.streets.bin")
RECOVERY = (*STREETS, "data/tiles.json")


def remember_outputs(cache):
    """Keep the last complete batch's output hashes in this checkout. The step store already holds the bytes."""
    from atomic import replacing
    with replacing(os.path.join(cache.root, "reports", "rebuild", "outputs.json"), "w", encoding="utf-8") as f:
        json.dump({r: cache.hashes.state(r) for r in RECOVERY}, f)


def verified_blob(cache, h):
    if not isinstance(h, str) or len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
        return False
    with open(cache.blob(h), "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == h


def recover_outputs(cache):
    """Restore missing products before ipr_pits and line_heights list data/ (#1381). Both use line*.json
    matches, but the tracer sees the entire directory. Every step still checks its inputs as usual."""
    missing = {r for r in RECOVERY if not os.path.lexists(os.path.join(cache.root, r))}
    if not missing:
        return []
    try:
        with open(os.path.join(cache.root, "reports", "rebuild", "outputs.json"), encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(saved, dict):
        return []
    restored = []
    for group in (STREETS, ("data/tiles.json",)):
        needed = [r for r in group if r in missing]
        if not needed or any(cache.hashes.state(r) != saved.get(r) for r in group if r not in missing):
            continue
        # Never combine two street builds or trust a stale, damaged or pruned store entry.
        try:
            if all(verified_blob(cache, saved.get(r)) for r in needed):
                cache.restore({"outputs": {r: saved[r] for r in needed}})
                restored.extend(needed)
        except OSError:
            continue  # The regular build repairs a cache miss.
    return restored


def main():
    global CACHE
    got = args(sys.argv[1:])
    if got is None:  # (any other flag, --help too, used to fall through to a rebuild of every line)
        sys.stdout.reconfigure(encoding="utf-8")  # (the docstring's arrows on a cp1252 console)
        print(__doc__)
        sys.exit(0 if sys.argv[1:] in (["-h"], ["--help"]) else 2)
    lines, par, force = got
    # Fix the same limits for the scheduler and its children. The children can still shrink to available RAM.
    from sysinfo import city_path_jobs
    os.environ.setdefault("TRAM_CITY_JOBS", str(city_path_jobs()))
    os.environ.setdefault("TRAM_CITY_OVERLAP", "1" if (room_gb() or 0) >= 25 else "0")
    FORCE.update(force)
    CACHE = CACHE or stepcache.Cache(ROOT, stepcache.machine_dir())
    global TIMELINE
    os.makedirs(os.path.join(ROOT, "reports", "rebuild"), exist_ok=True)
    TIMELINE = open(os.path.join(ROOT, "reports", "rebuild", "timeline.jsonl"), "w", encoding="utf-8", newline="\n")
    t0 = time.time()
    batch = sorted(lines) == sorted(ALL_LINES)
    if batch and not force and (restored := recover_outputs(CACHE)):
        print("restored before checking inputs:", ", ".join(restored), flush=True)
    first = city()
    if "FAILED" in first:
        print(first)
        sys.exit(1)
    if par:
        # (lines side by side, as many as free memory holds: a line's build with its parallel steps
        # takes ~2.5 GB at its peak: build_line 1.3 GB, then its steps side by side)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from sysinfo import workers
        with ThreadPoolExecutor(min(len(lines), workers(2.5, most=len(lines)))) as ex:
            results = list(ex.map(rebuild, lines))
    else:
        results = [rebuild(line) for line in lines]
    built = [line for line, r in zip(lines, results) if "FAILED" not in r]
    results.insert(0, first)
    if built:
        results += after_lines(built)
    if batch and not any("FAILED" in r for r in results):
        remember_outputs(CACHE)
    CACHE.hashes.save()
    n, size = CACHE.prune()
    print("\n".join(results))
    wall = time.time() - t0
    print(f"total {wall:.0f} s, the steps' cpu {sum(CPU):.0f} s ({sum(CPU) / wall:.1f} cores busy on average)" + (f"; store: {n} files no record names removed ({size / 1e6:.0f} MB)" if n else ""))
    if built:  # (the report does not fail a build: most of what it counts waits for #22)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import validation
        validation.write_report(built)
        import fact_status  # the facts over a source the lines state (#670): what a source now matches
        print("facts that override a source:", fact_status.summary(fact_status.collect(ROOT)) or "none stated")
    sys.exit(1 if any("FAILED" in r for r in results) else 0)


if __name__ == "__main__":
    if args(sys.argv[1:]) is None:
        main()  # (prints the usage and exits: no turn in the queue for that)
    from baseline_store import HeavyJob
    from board import check_rebuild_label
    check_rebuild_label("rebuild", warn_only=True)  # (a local rebuild is fine; its publish needs the label, #280)
    CACHE = stepcache.Cache(ROOT, stepcache.machine_dir())
    # (waits its turn among the heavy jobs, and the nightly baseline for it; a build: beside counts and other builds
    # while its memory and half the cores fit, #728, #702)
    with HeavyJob("rebuild", **turn(sys.argv[1:])):
        main()
