#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which checks a change needs (AGENTS.md, Running and checking; #727): the tier table, once, in code. Reads what the
branch changed and prints each kind of change it holds, the files that make it so, and the commands to run; the
`regress` skill runs them.

    python -I tools/tiers.py                    # this branch against origin/main, uncommitted changes too
    python -I tools/tiers.py --base main        # against another base
    python -I tools/tiers.py --files a.js b.py  # these paths instead of a diff

A change of two kinds runs both. A file in no row is listed as such (tools/test_tiers.py holds every file of src/
to a row): its row is chosen by hand, then added here.
"""
import ast
import fnmatch
import functools
import json
import os
import re
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

import ground_rules  # noqa: E402 (which places a ground change is tried on, #865)
import test_all  # noqa: E402 (how a test runs: a page test needs --browser)

SEEDED = "u3,redruns,stops,traffic,lint,giveway"  # (stops rides on the u3 drive, #708; giveway is static, #602)
STATIC = "lint,surfaces,canted,crossing,spacing,heights"
DRAWN = "lint,surfaces,crossing,canted"

# The city's routes are a matrix of their own beside the lines' (headless.py `--lines city`, #1308). Which of the two a
# script of the game belongs to is read from the pages' imports (page_modules(), #1512), not listed here: the city's page
# starts in src/cityMain.js, a line's in src/main.js.
CITY_PAGE, LINE_PAGE = "src/cityMain.js", "src/main.js"
# What the city's drive steps: src/cityDrive.js, the bench that drives it, and what they import, but the scripts a row
# below has as drawn only (DRAWN_ROWS) and these, which show the ride or pick it. A new import of theirs is a step's until
# it is put here or in such a row.
CITY_RIDE = ("src/cityDrive.js", "tools/bench/city_run.js")
CITY_SHOWN = ("src/cityLamps.js", "src/cityTrackSigns.js", "src/cityOverlay.js", "src/cityMenu.js", "src/freeMenu.js",
              "src/runMenu.js", "src/runCrowd.js", "src/runEnd.js", "src/skipWait.js", "src/railStrip.js", "src/tileOverhead.js")
DRAWN_ROWS = {"drawing", "drawn geometry", "loading"}

# (kind, the paths that make a change that kind (fnmatch), what it runs, what it leaves out). Order: as AGENTS.md's
# table. A path may be of several kinds; "tool" takes the tools of no other kind.
KINDS = [
    ("docs", ("*.md", "docs/*", ".claude/*", ".github/*", "LICENSE", "ruff.toml", "CLAUDE.md"),
     "nothing; the PR says so", "all"),
    ("review", ("src/review.js", "src/networkChecks.js", "src/networkReview.js", "tools/test_network_review.py", "src/reviewFindings.js", "src/reviewIndex.js", "src/verdicts.js", "src/reviewView.js",
                "src/trackHeightProfile.js", "src/cardChart.js", "src/cityMain.js", "src/cityDrive.js", "src/cityStep.js", "src/skipRules.js", "tools/test_city_step.py", "tools/test_city_replay.py", "src/cityTraffic.js", "tools/test_city_ride_traffic.py", "tools/test_city_watch.py", "tools/bench/city_run.js", "src/cityLamps.js", "tools/test_city_lamps.py", "src/cityOverlay.js", "src/rideGame.js", "src/runEnd.js", "tools/test_run_end.py", "tools/test_city_continue.py", "tools/test_off_route.py", "src/skipWait.js", "tools/test_skip_wait.py", "tools/test_city_rules.py", "tools/test_run_passengers.py", "src/stopCrowd.js", "src/crowdWalk.js", "tools/test_run_crowd.py", "src/runCrowd.js", "tools/test_run_walkers.py", "tools/test_street_stop.py", "src/stopAccess.js", "tools/test_city_inspect.py", "tools/test_city_frame_rate.py", "tools/test_city_termini.py", "tools/test_city_give_way.py", "tools/test_city_rest_clear.py", "tools/test_city_queue.py", "tools/test_city_fleet.py", "tools/test_run_turns.py", "tools/test_run_depot.py", "tools/test_run_passes.py", "tools/test_run_termini.py", "src/placementAlong.js", "src/rideLists.js", "src/tileObjects.js", "src/tileNetwork.js", "src/tileOverhead.js", "tools/tile_zebras.py", "tools/tile_platforms.py", "tools/test_tile_zebras.py", "tools/tile_tunnels.py", "tools/test_tile_tunnels.py", "tools/tile_decks.py", "tools/test_tile_decks.py", "src/cityRails.js", "src/railStrip.js", "src/rideLists.js", "tools/tile_tracks.py", "tools/test_tile_tracks.py", "tools/edge_drive.py", "tools/test_edge_drive.py", "tools/tile_trees.py", "tools/test_tile_trees.py", "tools/tile_features.py", "tools/test_tile_features.py", "src/freeRide.js", "tools/test_free_ride.py", "tools/test_ride_speed.py", "src/freeMenu.js", "src/ridePlan.js", "src/rideGuide.js", "tools/test_free_menu.py", "src/cityMenu.js", "tools/test_city_menu.py", "src/welcome.js", "src/platformRide.js", "src/rideStrip.js", "src/lesson.js", "src/lessonPrompt.js", "src/controlName.js", "tools/test_welcome.py", "tools/test_first_rides.py", "src/cityRuns.js", "src/cityTrams.js", "tools/loop_rests.py", "tools/test_loop_rests.py", "src/pano.js", "pano.html", "reviews.html", "reports/review/*", "tools/test_review.py", "tools/test_review_view.py", "tools/test_review_city.py",
                "src/overview.js", "overview.html", "tools/test_overview_page.py"),  # (the overview counts like reviews.html, #826)
     "tools/test_review.py, tools/test_review_view.py, tools/test_review_city.py and tools/test_overview_page.py (phone and desktop sizes); "
     "the city's switch lamps: tools/test_city_lamps.py; the ride's speed rules: tools/test_ride_speed.py; "
     "the first screen and its rides: tools/test_welcome.py (#1450) and tools/test_first_rides.py (their boards and the outside view under trees, #1665)", "the lines' headless runs"),
    # (a page of its own: the game loads none of these, and it loads no city, #726)
    ("asset viewer", ("asset-viewer.html", "src/assetViewer.js", "src/assetReport.js", "src/assetFile.js", "src/assetPack.js", "src/assetOurs.js", "src/assetText.js",
                      "src/packageCheck.js", "src/packageText.js", "tools/check_package.py", "tools/test_check_package.py", "tools/test_asset_viewer.py"),
     "tools/test_asset_viewer.py and tools/test_check_package.py (a contributor's folder)", "the lines' headless runs, the drives"),
    ("timetable", ("src/gtfsRuns.js", "src/gtfsRunsWorker.js", "src/runCards.js", "src/tramFeed.js", "src/timetables.js", "src/timetablePack.js", "tools/test_first_rides.py",
                   "tools/test_gtfs_runs_js.py", "tools/vehicle_runs.py", "tools/test_vehicle_runs.py",
                   "tools/runs_answer_key.py", "tools/test_runs_answer_key.py",  # (a day's own feed as the key, #1299)
                   "tools/tram_feed.py", "tools/test_tram_feed.py", "src/runPicker.js", "src/runMenu.js", "tools/test_run_picker.py",
                   "tools/stop_depots.py", "tools/test_stop_depots.py", "src/cityRun.js", "tools/test_run_ride.py", "src/dayRoutes.js", "tools/test_day_routes.py", "src/routeMatch.js", "src/routeMatchWorker.js", "tools/test_route_match.py",
                   "src/cityJunctions.js", "tools/test_city_signals.py", "tools/bench/shared_section.js", "tools/bench/shared_section.py", "tools/bench/head_calls.py",
                   "tools/city_shifts.py", "tools/test_city_shifts.py", "tools/bench/city_shift.js", "tools/bench/city_day.js",  # (whole shifts, #1017)
                   "src/cityTrackSigns.js", "src/signPlates.js", "tools/test_city_track_signs.py"),  # (the city's signals, read on a run, #1195; its track signs, #1314, #1521)
     # (the page module against the tool, #985)
     "tools/test_gtfs_runs_js.py (the page's runs and cut = the tools' on the pinned feed, the five lines' cards, the "
     "browser's store, the picker's order), tools/test_vehicle_runs.py, tools/test_runs_answer_key.py, tools/test_tram_feed.py, tools/test_stop_depots.py and "
     "tools/test_run_picker.py (the picker in the game) and tools/test_run_ride.py (every vehicle chained over the graph, a run "
     "driven on the city's page); the day's routes by shape: tools/test_day_routes.py and the page's matcher against tools/graph_routes.py: tools/test_route_match.py; the city's signals: tools/test_city_signals.py and tools/test_city_trams.py; its track signs: tools/test_city_track_signs.py", "the lines' headless runs"),
    # (what a package's author packs with and starts from: the game reads none of these, #726)
    ("package tools", ("tools/pack_package.py", "tools/test_pack_package.py", "tools/test_pack_package_game.py", "tools/package_templates.py", "tools/templates/*/*",
                       "assets/templates/*"),
     "tools/test_pack_package.py and tools/test_pack_package_game.py (packed, and installed by the game's own code)", "the lines' headless runs, the drives"),
    ("ground rule", ground_rules.TOOLS,  # (what a place's build runs, #865)
     "the tool's test; tools/ground_place.py --locality (the fixed set with one ring and two) and --rule on the "
     "changed rules' places (tools/ground_rules.py), before → after (a new case becomes a place in data/truth.json "
     "groundPlaces and of its rule); no line rebuilt",
     "--all --rings, the lines' rebuild and their checks: once for the batch (#757)"),
    ("world", ("data/MANIFEST.json", "data/truth.json", "snapshots/*"),  # (and the tools a rebuild runs: world())
     f"the tool's test; the lines rebuilt; --checks {STATIC} on them; tools/datadiff.py or tools/track_moves.py per "
     "line; a smoke drive per line (--checks u3 --seeds 1)", "redruns, traffic, seeds 2-5"),
    ("track heights", ("tools/line_heights.py", "tools/track_profile.py", "tools/track_curve.py", "tools/height_vertices.py"),
     "also heights", ""),
    ("drawn geometry", ("src/terrain.js", "src/world.js", "src/worldMesh.js", "src/railStrip.js", "src/groundDraw.js", "src/streets.js",
                        "src/features.js", "src/heights.js", "src/platforms.js", "src/pedestrianCrossings.js", "src/structures.js",
                        "src/gameView.js", "src/platformRules.js", "tools/lint.js"),
     f"--checks {DRAWN} on every line; every seedless move needs a reason", "seeded checks"),
    ("drawing", ("src/models.js", "src/buildings.js", "src/wallRuns.js", "tools/test_wall_windows.py", "src/furniture.js", "src/lamps.js", "src/figures.js", "src/rigged.js",
                 "src/vehicles.js", "src/t3simple.js", "src/t3photo.js", "src/cabframe.js", "src/mirror.js", "src/weather.js", "src/crownCut.js", "tools/outside_view.py", "tools/bench/outside_view.js",
                 "src/landmarks.js", "src/farTrams.js", "src/nearTrams.js", "src/settle.js", "src/standardLight.js", "tools/test_standard_light.py", "src/ledPanels.js", "src/indicators.js", "src/boxes.js", "src/nearbatch.js",
                 "src/benches.js", "src/shelters.js", "src/solids.js", "src/bridgeModels.js", "src/lampMaterials.js", "src/supportModels.js", "src/signalModels.js", "src/lampModels.js", "src/stopModels.js", "src/shine.js",
                 "src/xmasModels.js", "src/nightLight.js", "src/daylight.js", "src/sun.js", "src/litMaterials.js",
                 "tools/test_city_light.py",  # (the light by the clock, #1557)
                 "src/season.js", "src/christmasTram.js", "tools/test_christmas_tram.py", "tools/test_dressed_trams.py",  # (the season's trams, #1547)
                 "src/greasingCar.js", "src/greasingCarModel.js", "src/greasingWrap.js", "src/greasingRun.json", "tools/greasing_run.py",
                 "tools/test_greasing_run.py", "tools/test_greasing_car.py",  # (the season's greasing car, #1554)
                 "src/historicTrams.js", "src/historicShow.js",
                 "src/catenary.js", "src/wire.js", "src/speedSigns.js", "src/fonts.js", "src/packages.js", "src/packageRules.json", "src/audio.js",
                 "src/announcementPacks.js",
                 "src/rideKeep.js", "tools/test_ride_books.py",  # (the ride kept and what the page says of it, #1652)
                 "src/graphics.js", "src/awake.js", "tools/test_lost_graphics.py", "tools/test_screen_awake.py",  # (#1605)
                 "src/perf.js", "src/webgpu.js", "tools/test_webgpu.py", "src/gfx.js", "src/autoscale.js", "src/trafficAuto.js", "src/between.js", "src/groundFile.js", "src/groundWorker.js",
                 "src/farGround.js", "src/farMesh.js", "src/cityLandmarks.js", "src/loading.js", "src/patient.js", "src/missing.js", "src/later.js", "src/hud.js",
                 "src/trackSurface.js", "src/trackPattern.js", "tools/test_track_surface.py", "tools/test_track_pattern_page.py",  # (the track bed's look, #1407)
                 "src/chips.js", "src/controlsHelp.js", "src/overlays.js",
                 "src/panel.js", "src/panel.css", "src/help.js", "src/i18n.js", "src/touch.js", "src/gamepad.js",
                 "src/pedals.js", "src/pedalMenu.js",
                 "src/localFiles.js", "src/packagesMenu.js", "src/menu.js", "src/keys.js", "src/report.js", "src/deployState.js", "src/debugOverlay.js", "src/inspect.js",
                 "src/provenance.js", "src/buildId.js", "src/main.js", "src/compileAhead.js", "src/boot.js", "src/announceMenu.js", "src/cameras.js", "src/input.js", "src/cabCommands.js", "src/perfTest.js", "src/perfReport.js", "src/perfStrip.js",
                 "src/vehicleMenu.js", "src/lineFiles.js", "index.html", "app.webmanifest", "assets/*", "lib/*",
                 "src/trafficView.js", "src/streetLights.js", "tools/test_street_lights.py", "src/cars.js",
                 "src/carTypes.js", "src/passengerView.js", "src/mintPeople.js", "tools/frametime.py", "tools/drawcost.py", "tools/bench/drawcost.js", "tools/shot.py",
                 # (the timetable's trams' types: tools/test_tram_models.py, tools/test_city_tram_types.py, #1520)
                 "src/passengerSigns.js", "src/matrixSurface.js", "src/tramMatrix.js", "src/tramGlyphs.js", "tools/test_tram_matrix.py",
                 "src/pidBoards.js", "src/pidDisplay.js", "src/pidFont.js", "src/pidDepartures.js", "tools/bench/pid_boards.js", "tools/test_pid_boards.py",
                 "src/tramShapes.js", "src/tramTypes.js", "src/cityTramTypes.js"),
     "screenshots main vs branch (tools/shot.py), tools/frametime.py; for a load cut, the world after load compared "
     "with main's", "seeded checks"),
    ("loading", ("src/groundFile.js", "src/cityTracks.js", "src/groundWorker.js", "src/trackPattern.js", "src/farGround.js", "src/farMesh.js", "src/cityLandmarks.js",
                 "src/world.js",
                 "src/loading.js", "src/localFiles.js", "src/patient.js", "src/missing.js", "src/later.js"),
     "a smoke drive per line as a player loads it beside the checks' world (--checks u3 --seeds 1 --player): the same "
     "counts, or each move with its heights from the 10 m grid (#710)", ""),
    ("simulation", ("src/traffic.js", "src/laneChange.js", "src/trackView.js", "src/roadHeights.js", "src/waits.js", "src/autopilot.js", "src/tram.js", "src/tr37.js", "src/electric.js",
                    "src/game.js", "src/stopRules.js", "src/people.js", "src/streetbot.js", "src/route.js", "src/speedRules.js", "src/speedSwitch.js",
                    "src/consist.js", "src/articulated.js", "src/random.js", "src/geo.js", "src/main.js", "src/compileAhead.js", "src/run.js",
                    "src/input.js", "src/cabCommands.js", "src/vehicleMenu.js", "src/lineFiles.js", "src/weather.js", "src/rail.js",
                    "tools/traffic_lint.js", "tools/autopilot.js", "src/trafficView.js", "src/platformRules.js",
                    "src/carTypes.js", "src/passengers", "src/passengers/*", "src/passengerView.js",
                    "src/trackGraph.js", "src/graphRoute.js", "src/trackPlace.js", "src/switchRadio.js", "src/routeFile.js", "src/edgeLists.js", "src/placementAlong.js",
                    "src/edgeLimits.js", "tools/edge_limits.py", "tools/test_edge_limits.py", "tools/edge_limits_ref.js", "tools/sign_facts.py",  # (the limits a route reads, #1056)
                    "src/cityLists.js", "src/junction.js", "src/lineJunctions.js", "src/junctionCore.js", "src/coreProgram.js",
                    "src/hypot.js", "tools/test_hypot.py",  # (the steps' lengths with no garbage, #1481)
                    "src/footways.js", "tools/test_footways.py",  # (the walkers' footways from the tiles, #1192)
                    "src/networkFeed.js", "tools/test_repeat.py"),  # (the tiles' network layers at fixed steps; a seed repeats, #1304)
     f"--checks {SEEDED} on every line, seeds 1-5, --compare; the tram or the autopilot: also test_traction, "
     "test_electric, test_drives", "the geometry checks"),
    # (a file of tools/bench/ goes by the checks that load it, bench_checks(): one a seeded check loads is "simulation",
    # one only seedless checks load is this; one no check loads takes the row of a script that imports it, else it is
    # a "tool"; #891)
    ("static check", (), "the checks that load it on every line, --compare; every move needs a reason",
     "seeded checks, the rebuild"),
    # (the city's page, by its imports: city_steps(), city_benches(); #1512)
    ("city drive", (), "the checks the city's page has of the seeded ones, on its five routes, seeds 1-5, --compare",
     "the lines' matrix, unless the change is simulation too"),
    ("city static check", (), "the checks that load it on the city's routes, --compare; every move needs a reason", "seeded checks"),
    ("tool", ("tools/*",),
     "the changed tools' tests (tools/test_<tool>.py); the whole suite before the PR is ready", ""),
]
TRAM = ("src/tram.js", "src/tr37.js", "src/electric.js", "src/autopilot.js", "src/consist.js", "tools/autopilot.js")


def lines(root=ROOT):
    """The built lines, from the manifest's files (line9.json …)."""
    try:
        files = json.load(open(os.path.join(root, "data", "MANIFEST.json"), encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError):
        return ["9", "17", "22", "23", "37"]
    return sorted({m[1] for f in files if (m := re.fullmatch(r"line(\d+)\.json", f))}, key=int)


def world_tools(root=ROOT):
    """The tools a rebuild runs, and what they import, but the queue's and the cache's (board.build_tools)."""
    import board
    return board.build_tools(os.path.join(root, "tools"))


def js_imports(path, root=ROOT, under=("tools/",)):
    """The files under tools/ (or `under`) a page script imports (`from '…'`, `import '…'`, `import('…')`), or starts as a
    worker (`new URL('…'`), its comment lines left out."""
    try:
        with open(os.path.join(root, path), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return set()
    text = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith(("//", "*")))
    out = set()
    for rel in re.findall(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\bnew URL\(\s*)['"](\.{0,2}/[\w./-]+)['"]""", text):
        p = rel[1:] if rel.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(path), rel)).replace(os.sep, "/")
        if p.startswith(under):
            out.add(p)
    return out


def modules(starts, root=ROOT, stop=lambda p: False, under=("src/", "tools/")):
    """The scripts that load with `starts`, themselves too, through every import; `stop`: one not followed nor counted."""
    todo, seen = list(starts), set()
    while todo:
        p = todo.pop()
        if p not in seen and not stop(p):
            seen.add(p)
            todo += js_imports(p, root, under)
    return seen


@functools.lru_cache(maxsize=8)
def page_modules(root=ROOT):
    """(what a line's page loads, what the city's page loads). src/main.js opens both: a line's without src/cityMain.js."""
    return modules([LINE_PAGE], root, lambda p: p == CITY_PAGE), modules([CITY_PAGE], root)


def rows_of(path):
    """The rows of KINDS whose paths name the file."""
    return {k for k, pats, *_ in KINDS[:-1] if any(fnmatch.fnmatch(path, pat) for pat in pats)}


def drawn_only(path):
    return bool(rows := rows_of(path)) and rows <= DRAWN_ROWS


@functools.lru_cache(maxsize=8)
def city_steps(root=ROOT):
    """The scripts of the game the city's drive steps (CITY_RIDE)."""
    return {p for p in modules(CITY_RIDE, root, lambda p: p in CITY_SHOWN or drawn_only(p)) if p.startswith("src/")}


def check_calls(root=ROOT):
    """({check: the page call tools/headless.py runs for it}, its seedless checks): its CALLS and SEEDLESS, read
    without importing it (it reconfigures stdout and reads the machine's setup)."""
    tree = ast.parse(open(os.path.join(root, "tools", "headless.py"), encoding="utf-8").read())
    got = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
           if isinstance(t, ast.Name) and t.id in ("CALLS", "SEEDLESS")}
    return ast.literal_eval(got["CALLS"]), ast.literal_eval(got["SEEDLESS"])


DRIVE = ("u3", "redruns", "stops", "traffic")  # (headless.py DRIVE: the checks its "drive" call serves)


@functools.lru_cache(maxsize=8)
def city_checks(root=ROOT):
    """(the checks the city's page has, the page scripts its calls load): headless.py's CITY_CHECKS and the imports of its
    city_call(), read as CALLS is."""
    with open(os.path.join(root, "tools", "headless.py"), encoding="utf-8") as f:
        text = f.read()
    has, loads = (), ()
    for n in ast.parse(text).body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "CITY_CHECKS" for t in n.targets):
            has = ast.literal_eval(n.value)
        elif isinstance(n, ast.FunctionDef) and n.name == "city_call":
            loads = tuple(re.findall(r"""import\('/(tools/[^']+)'\)""", ast.get_source_segment(text, n)))
    return has, loads


def city_has(checks, root=ROOT):
    """Those of the checks ("a,b") the city's page has."""
    return ",".join(c for c in checks.split(",") if c in city_checks(root)[0])


@functools.lru_cache(maxsize=8)
def city_benches(root=ROOT):
    """{a script of tools/ the city's checks load: those checks}: the line's checks that load it as well, where the city's
    page has them; for the city's own scripts, those of what they import, else of the script that loads them."""
    has, entries = city_checks(root)
    lines_ = {}
    for check, call in check_calls(root)[0].items():
        for p in modules(re.findall(r"""import\(\s*['"]/(tools/[^'"]+)['"]""", call), root, under=("tools/",)):
            lines_.setdefault(p, set()).update(c for c in (DRIVE if check == "drive" else (check,)) if c in has)
    out = {}
    for e in entries:
        direct = {p: set().union(*(lines_.get(q, ()) for q in js_imports(p, root))) for p in modules([e], root, under=("tools/",))}
        for p, checks in direct.items():
            out.setdefault(p, set()).update(lines_.get(p) or checks or direct[e])
    return out


def bench_checks(root=ROOT):
    """(loads, seedless, used) for the files of tools/bench/: loads {file: the checks whose page call loads it, itself
    or through what it imports}; seedless: headless.py's seedless checks; used {file: the page scripts directly in
    tools/ that import it, themselves or through another}."""
    def closure(start):
        todo, seen = set(start), set()
        while todo:
            p = todo.pop()
            if p not in seen:
                seen.add(p)
                todo |= js_imports(p, root)
        return seen

    calls, seedless = check_calls(root)
    loads, used = {}, {}
    for check, call in calls.items():
        for p in closure(m[1:] for m in re.findall(r"""import\(\s*['"](/tools/[^'"]+)['"]""", call)):
            if p.startswith("tools/bench/"):
                loads.setdefault(p, set()).update(DRIVE if check == "drive" else (check,))
    for n in sorted(os.listdir(os.path.join(root, "tools"))):
        if n.endswith(".js"):
            for p in closure(js_imports(f"tools/{n}", root)):
                if p.startswith("tools/bench/"):
                    used.setdefault(p, set()).add(f"tools/{n}")
    return loads, seedless, used


def kinds(paths, build=None, benches=None):
    """{kind: [paths]} for the changed paths, plus "unplaced" for those of no row (a src/ file, a top-level file).
    benches: bench_checks()'s answer (None: read when a bench changed)."""
    build = world_tools() if build is None else build
    out = {}
    for p in sorted(set(paths)):
        got = [k for k, pats, *_ in KINDS[:-1] if any(fnmatch.fnmatch(p, pat) for pat in pats)]
        if p in build and "ground rule" not in got:
            got.append("world")
        if p.startswith("tools/bench/") and not got:
            benches = bench_checks() if benches is None else benches
            loads, seedless, used = benches
            checks = loads.get(p, set())
            if checks - seedless:
                got = ["simulation"]
            else:  # (loaded by static checks or by none: the row of a page script that imports it as well, shift.js, #735)
                got = ["static check"] if checks else []
                got += [k for k, pats, *_ in KINDS[:-1] if k not in got
                        and any(fnmatch.fnmatch(u, pat) for u in sorted(used.get(p, ())) for pat in pats)]
        # (the city's page beside or instead of a line's, #1512. A tool of the simulation row writes what both pages read.)
        if p in city_steps() or ("simulation" in got and re.fullmatch(r"tools/(?!test_)\w+\.py", p)):
            got.append("city drive")
        elif p.startswith("tools/") and p.endswith(".js") and (checks := city_benches().get(p)):
            got.append("city static check" if checks <= check_calls()[1] else "city drive")
        if not got and any(fnmatch.fnmatch(p, pat) for pat in KINDS[-1][1]):
            got = ["tool"]
        for k in got or ["unplaced"]:
            out.setdefault(k, []).append(p)
    if "docs" in out and len(out) > 1:
        del out["docs"]  # (docs beside code: the code's checks)
    return {k: out[k] for k in [k for k, *_ in KINDS] + ["unplaced"] if k in out}


def rebuilt_files(base, root=ROOT):
    """The built files the branch's manifest changed against base's."""
    def files(text):
        try:
            return json.loads(text)["files"]
        except (ValueError, KeyError, TypeError):
            return {}
    was = files(git("show", f"{base}:data/MANIFEST.json", root=root))
    try:
        now = files(open(os.path.join(root, "data", "MANIFEST.json"), encoding="utf-8").read())
    except OSError:
        now = {}
    return {f for f in set(was) | set(now) if was.get(f) != now.get(f)}


def rebuilt_lines(base, root=ROOT, moved=None):
    """The lines among the files a rebuild changed ([]: none rebuilt)."""
    moved = rebuilt_files(base, root) if moved is None else moved
    return sorted({m[1] for f in moved if (m := re.match(r"line(\d+)\.", f))}, key=int)


def rebuilt_city(moved):
    """Whether a rebuild changed what the city's page loads: a file of the whole city, or a tile's."""
    return any(re.match(r"city\.|tiles", f) for f in moved)


def headless(where, checks, more):
    return f"python -P -E tools/headless.py --lines {where} --checks {checks} {more}"


def tests_of(paths, root=ROOT):
    """tools/test_<tool>.py of each changed tool or bench (tools/bench/<name>.py or .js) that has one (a changed test
    is itself)."""
    out = []
    for p in paths:
        n = os.path.basename(p)
        bench = p.startswith("tools/bench/") and "/" not in p[12:] and n.endswith((".py", ".js"))
        if not bench and (not p.startswith("tools/") or "/" in p[6:] or not n.endswith(".py")):
            continue
        # (test_all.py is the runner, not a test: its own is test_test_all.py)
        t = n if n.startswith("test_") and n != "test_all.py" else f"test_{os.path.splitext(n)[0]}.py"
        if os.path.exists(os.path.join(root, "tools", t)) and t not in out:
            out.append(t)
    return out


def commands(found, base="origin/main", root=ROOT, ground=None, selected=None):
    """The commands for the kinds found, in the order to run them. ground: what the ground tools changed
    ([module.name]; None: read from the diff against base). selected: --quick already scheduled those tests and
    accounts for Python CI or the full matrix itself."""
    every, out = ",".join(lines(root)), []
    tests = tests_of([p for ps in found.values() for p in ps], root)
    # Avoid traversing a test's imports twice if --quick already scheduled it.
    out += [f"python -I tools/test_all.py -k {t[:-3]}" + (" --browser" if test_all.kind_of(t) == "browser" else "")
            for t in tests if selected is None or t not in selected]
    if "review" in found and (selected is None or "test_review.py" not in selected):
        out.append("python -I tools/test_all.py -k test_review.py --browser")
    if "ground rule" in found:
        out += ground_commands(found["ground rule"], base, root, ground)
    if "world" in found:
        moved = rebuilt_files(base, root)
        built, city = rebuilt_lines(base, root, moved), rebuilt_city(moved)
        ls = ",".join(built) or every
        if not built and not city:
            out.append(f"python -P -E tools/rebuild.py {ls.replace(',', ' ')} --parallel  # (no line rebuilt yet)")
        if built or not city:
            out.append(headless(ls, STATIC, "--compare"))
            out.append(headless(ls, "u3", "--seeds 1"))
            out.append("python -I tools/datadiff.py <line>  # per line, or tools/track_moves.py")
        if city or not built:
            out.append(headless("city", city_has(STATIC + ",giveway"), "--compare"))
            out.append(headless("city", "u3", "--seeds 1"))
    elif "track heights" in found:
        out.append(f"python -P -E tools/headless.py --lines {every} --checks heights --compare")
    if "drawn geometry" in found:
        out.append(f"python -P -E tools/headless.py --lines {every} --checks {DRAWN} --compare")
    if "static check" in found:
        loads = bench_checks(root)[0]
        checks = sorted({c for p in found["static check"] for c in loads.get(p, ())})
        out.append(f"python -P -E tools/headless.py --lines {every} --checks {','.join(checks)} --compare")
    if "loading" in found:
        loads_line, loads_city = page_modules()
        if any(p in loads_line or not p.startswith("src/") for p in found["loading"]):
            out.append(headless(every, "u3", "--seeds 1 --player --gpu"))
        if any(p in loads_city for p in found["loading"]):  # (the city's page loads one way: no --player)
            out.append(headless("city", "u3", "--seeds 1 --gpu"))
    if "simulation" in found:
        out.append(headless(every, SEEDED, "--seeds 1-5 --compare"))
        if any(p in TRAM for p in found["simulation"]):
            out += [f"python -I tools/test_all.py -k {t} --browser" for t in ("test_traction", "test_electric", "test_drives")
                    if selected is None or t + ".py" not in selected]
    if "city drive" in found:
        out.append(headless("city", city_has(SEEDED), "--seeds 1-5 --compare") + "  # by day one route: --lines city17")
    if "city static check" in found:
        checks = set().union(*(city_benches().get(p, ()) for p in found["city static check"]))
        if "city drive" in found:
            checks -= set(SEEDED.split(","))
        if checks:
            out.append(headless("city", ",".join(sorted(checks)), "--compare"))
    if "drawing" in found:
        out.append("python -P -E tools/shot.py ... --ref origin/main  # main vs branch; python -P -E tools/frametime.py")
    if selected is None and ("tool" in found or "world" in found or "ground rule" in found):
        out.append("python -I tools/test_all.py  # the whole suite, before the PR is ready")
    return out


def ground_commands(paths, base, root=ROOT, names=None):
    """A ground change's places (#865): the locality set, the changed rules' places, and what changed in no rule."""
    names = ground_rules.diff(paths, base, root) if names is None else names
    out = ["python -P -E tools/ground_place.py --locality  # the fixed set, one ring and two: 0 differing (#865)"]
    rules, none = ground_rules.rules_of(names or [])
    if rules:
        out.append(f"python -P -E tools/ground_place.py --rule {','.join(rules)}  # "
                   f"{len(ground_rules.places_of(rules))} places, before → after")
    if none or names is None:
        what = ", ".join(none[:8]) + (f" and {len(none) - 8} more" if len(none) > 8 else "") if none else "the diff unread"
        out.append(f"# in no rule ({what}): their places by hand (ground_place.py --list), or the code into a rule "
                   "of tools/ground_rules.py")
    return out


# The first check for a change (#1385). A tool or game module with its own test gets it by name.
# These are the other direct consumers, not a second list of tiers. The full proof stays in commands().
FOCUS = [
    (("README*.md", "AGENTS.md", "DEVELOPING.md", "docs/*.md"), ("readme",)),
    (("tools/INDEX.md", "AGENTS.md", "DEVELOPING.md", "DATA.md", "docs/*.md"), ("tools_index",)),
    (("docs/heavy-jobs.md",), ("heavy",)),
    (("tools/page_start.py", "tools/gpu.py"), ("page_start",)),  # (every page's wait for the game, #1590)
    (("src/rideKeep.js", "src/cityDrive.js"), ("ride_books", "city_continue", "lost_graphics")),  # (the ride kept, #1652)
    (("src/rideGame.js", "src/game.js", "src/tram.js", "src/crowdWalk.js", "src/passengers/consist.js"), ("ride_books",)),  # (its doors, charges and those aboard)
    (("src/graphics.js",), ("lost_graphics", "cannot_start")),  # (the renderer and its loss, a browser without one, #1605)
    (("src/awake.js",), ("screen_awake",)),
    (("src/audio.js", "src/loading.js"), ("cannot_start",)),
    (("tools/bench/sim_messages*",), ("sim_messages",)),  # (the bench's page and worker: its test runs them, #37)
    (("tools/deploy.py", "tools/data_release.py", "tools/make_dist.py"), ("deploy", "data_release")),
    (("tools/deploy.py",), ("overview",)),   # (what a public target answers)
    (("src/*.js",), ("pack_code",)),  # (that the packer knows all the code writes, #1682)
    (("tools/pack_code.py", "index.html", "src/later.js", "src/missing.js", "src/boot.js", "tools/serve.py"), ("pack_code", "packed_page")),
    (("tools/pack_code.py", "tools/make_dist.py"), ("deploy", "request_count")),
    (("tools/make_dist.py",), ("asset_viewer",)),   # (the files --viewer sends, served alone, #726)
    (("tools/timetable*.php", "src/timetablePack.js"), ("timetable_php", "timetable_pack")),
    (("tools/snapshot.py",), ("snapshot_*", "data_release")),
    (("tools/serve.py",), ("page_server", "headless_server")),  # (every tool's page server, #1590)
    # (packages: the game's check, its rules and a package's author's tools, #530, #726)
    (("src/packages.js", "src/packageRules.json", "src/vehicles.js", "tools/pack_package.py", "tools/package_templates.py", "tools/templates/*", "assets/templates/*",
      "docs/vehicles*.md"), ("pack_package", "pack_package_game")),
    (("src/packages.js", "src/packageRules.json"), ("packages", "submission_check")),
    (("src/mintPeople.js", "src/passengerView.js", "src/people.js", "src/passengers/*", "assets/*mint*"),
     ("people", "consist", "run_walkers")),
    (("src/passengers/*", "src/stopCrowd.js", "src/crowdWalk.js", "src/runCrowd.js"), ("run_passengers",)),
    (("src/cityJunctions.js", "src/junction.js", "src/lineJunctions.js"), ("city_signals",)),
    (("src/junctionCore.js", "tools/junction_plan.py", "tools/bench/junction_core.*"), ("junction_core",)),
    (("src/cityJunctions.js", "src/coreProgram.js", "src/junctionCore.js", "src/junction.js", "tools/junction_plan.py"), ("core_program", "city_core")),
    (("src/cityRun.js", "src/runPicker.js", "src/runMenu.js"), ("run_picker", "run_ride")),
    (("src/cityLandmarks.js",), ("landmarks",)),
    (("tools/bench/walls.py",), ("tile_walls",)),   # (its section is what the rule's test measures by, #984)
    (("tools/tile_passages.py", "tools/tile_objects.py"), ("buildings_over_rails",)),   # (what the openings' linings leave over the rails, #199)
    (("src/traffic.js", "src/cityTraffic.js"), ("traffic_scenes",)),
    (("src/traffic.js", "src/laneChange.js", "tools/bench/lane_scenes.js", "tools/bench/lane_place.json"), ("lane_change",)),
    (("src/input.js", "src/keys.js", "src/cabCommands.js"), ("touch", "gamepad")),
    # (the city's step and what it is driven through: its boundary, a tape replayed, the ends it says, #37)
    (("src/cityStep.js", "src/cabCommands.js", "src/skipRules.js", "src/cityDrive.js"), ("city_step", "city_replay", "skip_wait", "run_end", "off_route")),
    (("src/patient.js", "src/missing.js", "src/loading.js", "src/groundFile.js", "src/farGround.js", "src/cityLandmarks.js"), ("lost_files",)),  # (#1590)
    (("src/later.js", "src/boot.js", "src/groundFile.js", "src/groundWorker.js", "src/loading.js"), ("lost_code",)),  # (#1590)
    (("src/hud.js", "src/chips.js", "src/controlsHelp.js", "src/overlays.js", "src/keys.js"), ("drive_screen", "menu")),
    (("src/pedals.js", "src/pedalMenu.js"), ("gamepad", "menu")),
    (("src/gfx.js", "src/menu.js", "src/cityMenu.js"), ("gfx", "gfx_menu", "gfx_menu_rides", "menu", "city_menu")),
    # (the asset viewer, and what it takes from the game: the models it shows and their light, #726)
    (("asset-viewer.html", "src/asset*.js", "src/lampModels.js", "src/signalModels.js", "src/streetLights.js", "src/models.js", "src/supportModels.js", "src/solids.js", "src/sun.js",
      "src/daylight.js", "src/nightLight.js", "src/litMaterials.js", "src/standardLight.js", "src/weather.js"), ("asset_viewer",)),
    # (the folder's check: its rules, the caps and licences it shares with the vehicles' packages, the page it runs in)
    (("asset-viewer.html", "src/asset*.js", "src/packageCheck.js", "src/packageText.js", "src/packageRules.json"), ("check_package",)),
    (TRAM, ("traction", "electric", "drives")),
]

# The loading tier also selects a player-vs-bench drive. Shared entry points and formats
# need the full matrix even if their other checks are entirely synthetic.
SHARED = {"index.html", "src/boot.js", "src/main.js", "src/cityMain.js", "src/compileAhead.js", "src/deployState.js",
          "src/graphics.js", "src/lineFiles.js", "src/routeFile.js", "src/tileObjects.js", "src/tileNetwork.js",
          "src/timetablePack.js", "src/packageRules.json", "tools/tile_file.py", "tools/tile_files.py",
          "tools/timetable_pack.php", "tools/timetable_pack.py", "tools/placement_record.py", "tools/pack_code.py"}


def quick_plan(paths, base="origin/main", root=ROOT):
    """Focused tests for test_all.py --quick, and the wider evidence still required after they pass."""
    paths = sorted({p.replace("\\", "/") for p in paths})
    build = world_tools(root) if any(p.startswith("tools/") and p.endswith(".py") for p in paths) else set()
    found = kinds(paths, build)
    available = {t for t in os.listdir(os.path.join(root, "tools")) if re.fullmatch(r"test_\w+\.py", t)
                 and t != "test_all.py"}
    tests, reasons = set(), []
    broad = set(found.get("unplaced", [])) | set(found.get("loading", [])) | SHARED.intersection(paths) | {p for p in paths if p.startswith("lib/")}
    for path in paths:
        selected = set(tests_of([path], root))
        if path.startswith("src/") and path.endswith(".js"):
            stem = re.sub(r"(?<!^)([A-Z])", r"_\1", os.path.basename(path)[:-3]).lower()
            selected |= {f"test_{stem}.py"} & available
        for patterns, names in FOCUS:
            if any(fnmatch.fnmatch(path, pat) for pat in patterns):
                selected.update(t for name in names for t in fnmatch.filter(available, f"test_{name}.py"))
        if selected:
            tests.update(selected)
            reasons.append(f"{path} -> {', '.join(sorted(selected))}")
        elif path in found.get("tool", []):
            broad.add(path)  # a tool with no identifiable checks
    smoke = any(p.startswith(("src/", "assets/", "lib/")) or p in ("index.html", "app.webmanifest") for p in paths)
    if smoke:
        reasons.append("Game change -> line and city smoke drives")
    if broad:
        reasons.append("Shared startup, loading, format or unmapped change -> full matrix: " + ", ".join(sorted(broad)))
    # Keep locality checks, comparisons and player drives. A full matrix covers all test files.
    remaining = commands(found, base, root, selected=available if broad else tests)
    if found and set(found) != {"docs"}:
        remaining.insert(0, "python -I tools/test_all.py --browser" if broad else "python -I tools/test_all.py")
    return dict(tests=sorted(tests), smoke=smoke, full=bool(broad), reasons=reasons, remaining=remaining)


def git(*args, root=ROOT, strict=False):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8")
    if strict and r.returncode:
        raise ValueError(f"git {args[0]} failed: {r.stderr.strip()}")
    return r.stdout if r.returncode == 0 else ""


def changed(base, root=ROOT, strict=False):
    """The branch's files against base (merge base), with the uncommitted and untracked ones."""
    def files(*args):
        return set(git(*args, root=root, strict=strict).split("\0")) - {""}
    out = files("diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD", "--")
    out |= files("diff", "--name-only", "--no-renames", "-z", "HEAD", "--")
    return sorted(out | files("ls-files", "-z", "--others", "--exclude-standard"))


def report(paths, base="origin/main", root=ROOT, build=None):
    found = kinds(paths, build)
    if not found:
        return "No change against " + base + "."
    rows = {k: (runs, leaves) for k, _, runs, leaves in KINDS}
    out = []
    for k, ps in found.items():
        shown = ", ".join(ps[:6]) + (f" and {len(ps) - 6} more" if len(ps) > 6 else "")
        if k == "unplaced":
            out.append(f"- **in no row**: {shown}: choose its row by hand (AGENTS.md), then add it to tools/tiers.py")
            continue
        runs, leaves = rows[k]
        out.append(f"- **{k}** ({shown}): runs {runs}" + (f"; leaves out {leaves}" if leaves else ""))
    cmds = commands(found, base, root)
    return "\n".join(out + ([""] + cmds if cmds else []))


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # (a Windows console's code page has no arrow)
    base, files = "origin/main", None
    while argv:
        if argv[0] == "--base" and len(argv) > 1:
            base, argv = argv[1], argv[2:]
        elif argv[0] == "--files":
            files, argv = argv[1:], []
        else:
            print(__doc__, file=sys.stderr)
            return 2
    print(report([f.replace(os.sep, "/") for f in files] if files is not None else changed(base), base))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
