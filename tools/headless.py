# SPDX-License-Identifier: AGPL-3.0-or-later
"""Headless checks from the command line (issue #2): the in-page benches and lints in headless Chromium.

    python -P -E tools/headless.py --lines 17,23 --checks u3,redruns --seeds 1-3
    python -P -E tools/headless.py --lines city17 --checks u3,stops --seeds 1-5 --out reports/city17 --resume
    python -P -E tools/headless.py --lines 23 --checks traffic --seeds 22,7,1234
    python -P -E tools/headless.py --lines 17 --checks lint            # static lints (no seed)
    python -P -E tools/headless.py --lines 9,17,22,23 --checks u3,lint --jobs 4   # 4 pages at once
    python -P -E tools/headless.py --lines 9,17,22,23 --checks canted             # rail/bed visibility
    python -P -E tools/headless.py --lines 9,17,22,23 --checks crossing           # pedestrian surfaces over rails
    python -P -E tools/headless.py --lines 17 --checks heights   # top of rail against the staged heights, junctions (#197)
    python -P -E tools/headless.py --lines 9,17,22,23 --checks limits   # the speed limits and what sets them (#211)
    python -P -E tools/headless.py --lines 9,17,22,23 --checks giveway  # cars giving way against the trams' bodies (#602)
    python -P -E tools/headless.py --lines 9,17,22,23 --checks lanes    # the cars' lanes on the drawn street: steps, tilts (#1018)
    python -P -E tools/headless.py --lines 9,17,22,23 --checks u3 --seeds 1 --player --gpu   # as a player loads (#710)
    python -P -E tools/headless.py --lines city --checks u3,redruns,stops   # its routes as runs on the city's page (#1308)
    python -P -E tools/headless.py --lines 17,city17 --checks u3,stops   # line 17's drive on both pages, side by side
    python -P -E tools/headless.py --lines city@9_26298_261219@2026-12-20 --timetables alpha   # a player's trip on its day (#1471)

The city's page (#1308): `--lines city17` is line 17's drive in the line game as a run of the timetable over the
city's graph (its trip 40, 12:49 from Levského, as the pinned feed has it, tools/bench/city_run.js open; on line 9 the
run's first two trips, out as 9 and back as 10, its line file's round trip), `--lines city` the routes of
CITY_ROUTES, a line without a line file by its busiest route's trip nearest noon. Its
checks (CITY_CHECKS) are the drive's as the city's page has them: u3 (our collisions with the timetable's trams, our
heads passed at stop, two trams one inside another, conflicting groups open together, the switches ours passed, and
where the ride has cars the line game's car counts on our track), redruns (the timetable's trams' heads passed at
stop), stops and load10/load90 (the line game's watcher on the ride's game), traffic (the line game's watcher on the
ride's cars and walkers, #1193, at Low; the timetable's trams among the vehicles), giveway (the line game's bench on
the city's lanes against the run's route), autumn, rain and winter (the stops' watcher in that weather; temperature
held at autumn) and lint (the line game's lints that read the track, tools/bench/city_lint.js). Its runs are keyed
`linecity17-…` in the baselines, a matrix of their own beside the line game's. A run named by its trip of the pinned
feed, `city@TRIP` (on the feed's first day, the line game's service date) or `city@TRIP@YYYY-MM-DD`, drives that trip
(tools/bench/city_run.js openTrip), keyed `linecity@TRIP…`: `city@17_39061_261007` is the same trip as `city17`. Asked
with the line game's line (`--lines 17,city17`), the counts both keep are set side by side seed by seed (beside_rows,
reports/headless/beside.md). Before 2026-12-21 `cityN` took the trip from the line's first stop to its last leaving
nearest 08:00 (line 17's 07:57, another shape): a baseline of `linecity…` from before is of other trips.
--timetables SITE|DIR (#1471): the pages get a copy of a host's timetable archive (alpha: this machine's copy of that
site's, tools/timetable_archive.py), as players had it on the run's day, so `city@TRIP@YYYY-MM-DD` drives a trip of a
player's note on the day it was driven. Only for such runs and never against a baseline: every other run, and every run
without the option, has no archive and reads the pinned feed.

Each run gets a fresh page (`/?line=N&keepgeo`), waits for the loading screen to finish, imports the
check and awaits it, exactly like tools/bench/batch.html. Results: one JSON per run in reports/headless/
and a table; the exit code is 1 when a run fails its thresholds (HARD below: u3 no red entries,
collisions, stuck tram or signal penalty; redruns no red runs; traffic must finish; lint has no
thresholds, `--compare` shows its moves).

Needs Playwright (`python -m pip install --user playwright`, `python -m playwright install chromium`).
Starts its own tools/serve.py on a free port (--port names one) and verifies its launch identity before
any job; an occupied port fails. --url explicitly uses an existing server. The pages draw
nothing (#411): they keep what a draw did for the checks, the world matrices and the walkers' poses. The counts
are the same, run by run, on every check of every line, at a sixth of the CPU (--draw: once a second in
software as before; --gpu: on the machine's GPU, tools/gpu.py). A batch runs checks of one line one after another in one
loaded page, starting a new shift for each: the load (6-27 s a line on the dev PC, 2026-11-19) once per batch instead of once per run, the
counts the same as in fresh pages (#205: all 21 of line 17's runs, run by run). The batches are planned from
this machine's run times (TIMINGS, kept by every run): each line split so that the pages, taking the longest
batch first, finish soonest (#413); --batch N: at most N runs a batch instead (1: a fresh page per run). --jobs N runs N pages
at once, each in a worker process with its own browser (default: half the cores, at most 8, and what free
memory holds at ~4 GB a page: line 17 measured 4.1 GB): every run is seeded, so the counts are the same as
one after another.

Baseline (#89): `--baseline` stores each run's key counts in reports/baseline/headless.json (this machine's,
ignored by git; --publish puts them in the data store), with what they were measured on (the git trees of the game, the in-page checks, the data manifest and
data/truth.json: MEASURED; the data files must match the manifest and those paths be committed). `--compare`
prints baseline -> now per run as a table for the PR (reports/headless/compare.md) and warns when the
baseline was not measured on the code, data and facts of main (the merge base). Main's baseline is
measured at night (tools/autodeploy.py), not by PRs:

    python -P -E tools/headless.py --lines 9,17,22,23 --checks u3,redruns,traffic,lint,surfaces --compare

What --compare reads (#282, #709): --against NAME that checkpoint's run. Otherwise, per run, main's baseline of the
merge base, committed or published; where there is none, the run is measured on demand at the merge base in a pinned
worktree (a seeded check with the seeds asked) and kept on this machine by its key for the next branch on the same
base. --no-measure-base leaves that out: a seeded run then takes the latest world checkpoint's, which is not a
compare with main (the note says so, #582). A checkpoint is stored by
`--baseline --publish --checkpoint W1`; a name other than W<n> is a test's: stored under that name only, since a
partial run under the key would stop the nightly measurement of main.

As a player (#710): `--player` runs each job twice, in the checks' world (`?keepgeo`: every ground tile held, the
geometry kept) and as a player's page loads it (the tiles held round the camera and the route ahead, drawn once a
second), and tables the counts side by side (reports/headless/player.md). The page counts the height reads it answered
from the 10 m grid where the file has a tile not held (src/groundFile.js TiledLookup.missed, `farGround` in each
result): a move with such reads has its reason, one without fails the run. The stepping stays the benches' (1/30 s,
not frame time). A change of the loaders runs it (tools/tiers.py), and so does a world checkpoint.

The full run (all lines, all checks, seeds 1-5) takes ~27 min at 4 pages (2026-11-04, #205; ~2 h before).

Seed spread (#156): a change to the tram's timing reshuffles traffic like a new seed (#151 moved walkerHit
+54 % on one seed and -33 % on another). So --baseline and --compare run seeds 1-5 by default, and a
count is judged by the branch's mean over its seeds against the min-max of main's stored seeds; inside
it, the move is listed as noise. Problems that must stay at zero (stuck, collisions, red entries,
signal penalties, a traffic run that does not finish) are compared per seed as before.
"""
import argparse
import collections
import hashlib
import json
import multiprocessing
import os
import queue
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from sysinfo import workers  # noqa: E402
import gpu  # noqa: E402
import baseline_store  # noqa: E402
import snapshot  # noqa: E402
import timetable_archive  # noqa: E402
from atomic import replacing  # noqa: E402
from baseline_store import MEASURED, HeavyJob  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")

# the page-side call per check; `seed` is substituted (static lints take none)
# (a static check starts a shift and reads its world 2 s after it is there: 2 s after the click alone, 8 pages loading at once
# had none yet, 'start a shift first', #735. Each text whole: tools/tiers.py reads them without running this file)
CALLS = {
    "u3": "const { run } = await import('/tools/bench/u3.js'); return await run(SEED);",
    "redruns": "const { run } = await import('/tools/bench/redruns.js'); return await run(SEED);",
    # u3, redruns, stops and traffic drive the same trip with the same seed: one drive, their watchers (#205, #708,
    # #722), reported as each one asked (DRIVE). A watcher only reads, so the counts are those of the checks run alone.
    "drive": "const { run } = await import('/tools/bench/u3.js'); const { redrunsWatch } = await import('/tools/bench/redruns.js');"
             "const { stopsWatch } = await import('/tools/bench/stops.js'); const { trafficWatch } = await import('/tools/traffic_lint.js');"
             "const r = await run(SEED, { also: [redrunsWatch, stopsWatch, trafficWatch] }); const [red, stops, traffic] = r.also; delete r.also;"
             "return { u3: r, redruns: red, stops, traffic };",
    "stops": "const { run } = await import('/tools/bench/stops.js'); return await run(SEED);",
    "autumn": "const { run } = await import('/tools/bench/stops.js'); return await run(SEED, { weather: 'leaves', full: true });",
    # (the other weathers the game has: rain lowers the grip everywhere, snow packs ice into the rails at the crossings, #242)
    "rain": "const { run } = await import('/tools/bench/stops.js'); return await run(SEED, { weather: 'rain', full: true });",
    "winter": "const { run } = await import('/tools/bench/stops.js'); return await run(SEED, { weather: 'snow', full: true });",
    # (the same drive with the passengers held at 10 % and 90 % of the capacity: how the timetable and the driving follow the load, #351)
    "load10": "const { run } = await import('/tools/bench/stops.js'); return await run(SEED, { load: 0.1 });",
    "load90": "const { run } = await import('/tools/bench/stops.js'); return await run(SEED, { load: 0.9 });",
    "traffic": "const { trafficRun } = await import('/tools/traffic_lint.js'); return await trafficRun({ seed: SEED });",
    "lint": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
            "const { lint } = await import('/tools/lint.js'); return await lint({ save: false });",
    "canted": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
              "const { cantedRailVisibility, buriedRails } = await import('/tools/lint.js'); "
              "const b = buriedRails(window.game, window.world); "
              "return { checks: { cantedRailVisibility: cantedRailVisibility(window.game, window.world), buriedRails: b, "
              "sunkenBesideBed: b.sunken } };",
    "crossing": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
                "const { run } = await import('/tools/bench/crossingSlab.js'); return run();",
    "surfaces": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
                "const { run } = await import('/tools/bench/surfaces.js'); return await run();",
    "spacing": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
               "const { run } = await import('/tools/bench/spacing.js'); return run();",
    "heights": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
               "const { run } = await import('/tools/bench/heights.js'); return run();",
    "limits": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
              "const { run } = await import('/tools/bench/speedLimits.js'); return run();",
    # (the cars' ways against the tracks and the trams' bodies, as the give-way places the cars: static, #602)
    "giveway": "await window.startRun({ seed: 1, startStop: 0, autopilot: true });"
               "const { run } = await import('/tools/bench/giveway.js'); return run();",
    # (the cars' lanes driven on the drawn street, steps, grades, tilts and kinks: static, #1018)
    "lanes": "await (await import('/tools/bench/shift.js')).startShift({ timeout: 120 }); await new Promise((r) => setTimeout(r, 2000));"
             "const { run } = await import('/tools/bench/lanes.js'); return await run();",
}
# The city's page (#1308): a line `cityN` is line N's drive in the line game as a run over the city's graph
# (tools/bench/city_run.js open, in a page loaded at `?line=city`), its cars and walkers at Low as the line game's
# benches; the checks its page has (the lints of the line game's own build, of its world and its line file, are not the
# city's)
CITY = "city"
# `--lines city` (the nightly's, tools/autodeploy.py): the line games' drives, and three lines without a line file, each
# by a trip of the day (city_run.js busiestTrip), for the track the line games no longer drive (#1436): 8 and 31 for the
# retired line 37's (8.2 of its 9.6 km; Hloubětín to Lehovec is line 12's), 10 for Vinohradská, line 9's way back until
# the timetable of 4 January 2027
CITY_ROUTES = ("9", "17", "22", "23", "8", "10", "31")
CITY_CHECKS = ("u3", "redruns", "stops", "load10", "load90", "traffic", "giveway", "autumn", "rain", "winter", "lint")
CITY_WEATHER = {"autumn": "leaves", "rain": "rain", "winter": "snow"}  # (city_run.js WEATHERS: the ride's weather)


# A run named by its trip (#1308): `city@TRIP` the pinned feed's trip by its trip_id on the feed's first day (the line
# game's service date, as `cityN` takes it), `city@TRIP@YYYY-MM-DD` on another day of the feed (tools/bench/city_run.js
# openTrip), its first trip alone. Line 17's trip 40, the line game's drive (tools/bench/u3.js) and `city17`'s, is
# city@17_39061_261007. Its keys are `linecity@TRIP…`; a trip id holds nothing a file name or the page's call could take
# otherwise.
CITY_TRIP = re.compile(r"city@([A-Za-z0-9_.+-]+)(?:@(\d{4}-\d{2}-\d{2}))?$")


def is_city(line):
    return str(line).startswith(CITY)


def city_trip(line):
    """(trip, day or None) of a run named by its trip, `city@TRIP[@DAY]`; None for anything else."""
    m = CITY_TRIP.match(str(line))
    return (m.group(1), m.group(2)) if m else None


def city_line(line):
    """The line game's line a city run is of: N of `cityN`, the trip's line by its id (PID's `17_…`) of `city@TRIP`;
    None for the line game's lines and a trip id without one. (The page names the trip's line in its result: `route`.)"""
    if not is_city(line):
        return None
    trip = city_trip(line)
    s = trip[0].split("_")[0] if trip else str(line)[len(CITY):]
    return s if s.isdigit() else None


def city_call(check, line):
    """The page-side call of a check on the city's page; `SEED` substituted as CALLS's."""
    route, weather = line[len(CITY):], CITY_WEATHER.get(check, "dry")
    trip = city_trip(line)
    opened = ("const B = await import('/tools/bench/city_run.js'); const o = await "
              + (f"B.openTrip({json.dumps(trip[0])}, SEED, {{ day: {json.dumps(trip[1])}, weather: '{weather}' }});" if trip else
                 f"B.open('{route}', SEED, {{ weather: '{weather}' }});"))
    if check == "giveway":  # (seedless: the lanes against the run's route, no drive)
        return opened.replace("SEED", "1") + "const x = await B.giveway(); x.route = o; return x;"
    if check == "lint":
        return opened.replace("SEED", "1") + ("const { lint } = await import('/tools/bench/city_lint.js');"
                                              "const x = await lint(); x.route = o; return x;")
    # (the line game's drive watches the traffic too: here where the ride has it, a page without cars or walkers drives
    # the rest)
    opts = {"drive": "checks: ['u3', 'redruns', 'stops', ...(window.ride.traffic ? ['traffic'] : [])]", "stops": "checks: ['stops']",
            "load10": "checks: ['stops'], load: 0.1", "load90": "checks: ['stops'], load: 0.9"}.get(check, f"checks: ['{check}']")
    take = {"drive": "r", "load10": "r.stops", "load90": "r.stops"}.get(check, f"r.{check}")
    # (each result with the run it drove: its trip, line, whether the whole route, its departure and day)
    each = "for (const v of Object.values(x)) v.route = o;" if check == "drive" else "x.route = o;"
    # (a line game's drive takes the trips open() names: two on line 9's round trip)
    return opened + f"const r = await B.run({{ seed: SEED, trips: o.trips ?? 1, {opts} }}); const x = {take}; {each} return x;"


SEEDLESS = {"lint", "surfaces", "canted", "crossing", "spacing", "heights", "limits", "giveway", "lanes"}
DRIVE = ("u3", "redruns", "stops", "traffic")  # the checks one drive serves: two or more of a line and seed run as one "drive"


def merge_drives(jobs):
    """The runs for the jobs (line, check, seed): where two or more of DRIVE are asked for one line and seed, one
    "drive" in the place of the first and the others left out (#205, #708)."""
    asked = {}
    for line, check, seed in jobs:
        if check in DRIVE:
            asked.setdefault((line, seed), []).append(check)
    first = {(line, cs[0], seed) for (line, seed), cs in asked.items() if len(cs) > 1}
    merged = {k for k, cs in asked.items() if len(cs) > 1}
    return [(line, "drive", seed) if (line, check, seed) in first else (line, check, seed) for line, check, seed in jobs
            if (line, check, seed) in first or check not in DRIVE or (line, seed) not in merged]


def judge(check, r):
    """(ok, one-line summary): the checks' thresholds are here; tools/bench/batch.html shows them in a page."""
    if "error" in r:
        return False, r["error"][:300]
    bad = []
    if r.get("done") is False and r.get("stuck") is None and check in ("u3", "redruns", *STOPS_LIKE):
        bad.append(f"not done at {r.get('s')} m")
    if check == "u3":
        if (r.get("carsIntoJunctions") or {}).get("red"):
            bad.append(f"{r['carsIntoJunctions']['red']} red entries")
        if r.get("hits"):
            bad.append(f"{r['hits']} collisions at {', '.join(str(round(c['s'])) for c in r.get('collisions') or [])}")
        if r.get("stuck") is not None:
            bad.append(f"stuck at {round(r['stuck'])}")
        if r.get("signalPenalty"):
            bad.append(f"signal penalty {r['signalPenalty']}")
        # (#32: the trams take the leg a switch lies in. The AI trams' route requests set theirs: one against an AI tram's
        # route is the graph's fault. Ours is the driver's, its contact passed the wrong way, as main's switch penalty)
        sw = r.get("switches") or {}
        if r.get("overlaps"):  # (the city's page: two trams one inside another, #1308)
            bad.append(f"{r['overlaps']} s of two trams one inside another at {', '.join(str(o['s']) for o in r.get('overlapAt') or [])}")
        if r.get("conflictsOpen"):
            bad.append(f"{r['conflictsOpen']} s of conflicting groups open together")
        if (sw.get("theirs") or {}).get("wrong"):
            bad.append(f"{sw['theirs']['wrong']} switches against an AI tram's route")
        if "overlaps" in r:  # (the city's page)
            more = (f"{r.get('km')} km in {r.get('minutes')} min, collision penalty {r.get('collisionPenalty')}"
                    + (f", switches {sw['ours']['passed']}, wrong {sw['ours']['wrong']}" if sw else "")
                    + (f"; yielded {r.get('yielded')}, cut-ins {r.get('closeCuts')}, junctions {r.get('carsIntoJunctions')}, "
                       f"inside the tram {r.get('bodyHits')}, in its path {r.get('inPath')}" if "yielded" in r else ""))
        else:
            more = (f"yielded {r.get('yielded')}, cut-ins {r.get('closeCuts')}, junctions {r.get('carsIntoJunctions')}, "
                f"inside the tram {r.get('bodyHits')}, in its path {r.get('inPath')}/{r.get('inPathBack')}"
                    + (f", switches {sw['ours']['passed']}+{sw['theirs']['passed']}, wrong {sw['ours']['wrong']}" if sw else ""))
    elif check == "redruns":
        if r.get("stuck") is not None:
            bad.append(f"stuck at {round(r['stuck'])}")
        if r.get("redRuns"):
            bad.append(f"{r['redRuns']} oncoming red runs ({r.get('avoidable')} avoidable)")
        if r.get("aheadRedRuns"):
            bad.append(f"{r['aheadRedRuns']} ahead red runs")
        if r.get("ourSignalPenalty"):
            bad.append(f"our signal penalty {r['ourSignalPenalty']}")
        more = f"warn passes {r.get('warnPasses')}, holds {r.get('holds')}" if "overlaps" not in r and r.get("warnPasses") is not None else \
            f"{r.get('km')} km in {r.get('minutes')} min"
    elif check in STOPS_LIKE:
        if check in WEATHER and r.get("requestedWeather") and r.get("weather") != r["requestedWeather"]:
            bad.append(f"weather {r.get('weather')} instead of {r['requestedWeather']}")
        # (#351: once braking for a stop the autopilot does not go back to the drive pedal, unless what is in
        # front of it changed, such as a tram it follows)
        if r.get("stuck") is not None:
            bad.append(f"stuck at {round(r['stuck'])}")
        if r.get("flipsFree"):
            bad.append(f"{r['flipsFree']} brake-to-drive flips with nothing in front")
        if r.get("missedStops"):
            bad.append(f"missed {len(r['missedStops'])} required stops (first: {r['missedStops'][0]})")
        if r.get("paxProblems"):  # (#249: the passengers' counts or places gone wrong at a stop, src/passengers/consist.js check)
            bad.append(f"passengers wrong at {r['paxProblems']} stops (first: {r.get('paxProblem')})")
        if r.get("over"):
            bad.append(f"{r['over']} stops overrun by more than 3 m")
        if r.get("short"):
            bad.append(f"{r['short']} stops more than 3 m short")
        if r.get("hits"):
            bad.append(f"{r['hits']} collisions")
        if r.get("signalPenalty"):
            bad.append(f"signal penalty {r['signalPenalty']}")
        more = (f"{r.get('stops')} stops, flips short/ahead/signal/car/contact {r.get('flipsShort')}/{r.get('flipsAhead')}/{r.get('flipsSignal')}/{r.get('flipsCar')}/{r.get('flipsContact')}, pulses {r.get('pulses')}, "
                f"shoes at speed {r.get('shoesAtSpeed')}, decel {r.get('maxDecel')}, jerk {r.get('maxJerk')}, err p90 {r.get('errP90')} max {r.get('errMax')}, comfort {r.get('comfort')}, pedal/km {r.get('pedalChangesPerKm')}, "
                f"late {r.get('late')}, dev mean {r.get('devMean')} s, over 3 min {r.get('lateStops')}, on time by D 1/2 {r.get('depOnTime')}, "
                f"exchange mean {r.get('exchangeMean')} s max {r.get('exchangeMax')}, came aboard {r.get('cameAboard')} left {r.get('cameLeft')} ran {r.get('cameRan')} waited for {r.get('cameWaited')}, presses {r.get('presses')} ({r.get('pressesRolling')} rolling), brakes {r.get('brakeApplies')}, wire {r.get('lineKWh')} kWh/km of it waste {r.get('wasteKWh')}"
                + (f", slip {r.get('slipSecs')} s ({r.get('slips')}), slide {r.get('slideSecs')} s ({r.get('slides')}, {r.get('slidesAtStops')} at stops), emergencies {r.get('emergencies')}" if check in WEATHER else ""))
    elif check == "canted":
        c = (r.get("checks") or {}).get("cantedRailVisibility", {})
        if c.get("count"):
            bad.append(f"{c['count']} curves with bed above a rail")
        if c.get("unmeasuredCurves"):
            bad.append(f"{c['unmeasuredCurves']} curves missing a rail-side sample")
        if c.get("missingBed"):
            bad.append(f"{c['missingBed']} rail samples without their own bed")
        more = f"curves {c.get('curves')}, samples {c.get('of')}, missing samples {c.get('missing')}"
        # (every drawn track's rails under the ground and the trough beside its bed, #548: measured, not judged)
        b = (r.get("checks") or {}).get("buriedRails")
        if b:
            more += (f"; every track: {b.get('buriedSamples')} places with a rail under the ground of {b.get('of')} rail samples, "
                     f"sunken beside the bed {(b.get('sunken') or {}).get('metres')} m; by depth {b.get('depth')}, by surface {b.get('kinds')}")
    elif check == "crossing":
        c = (r.get("checks") or {}).get("crossingSlab", {})
        if not c.get("of"):
            bad.append("no rail samples")
        if c.get("count"):
            bad.append(f"{c['count']} unexplained pedestrian obstructions")
        more = f"raw sections {c.get('rawCount')}, samples {c.get('of')}, missing samples {c.get('missing')}"
    elif check == "spacing":
        c = (r.get("checks") or {}).get("spacing", {})
        for sec in c.get("sections") or []:
            if sec.get("outside"):
                bad.append(f"{sec['name']}: {sec['outside']} sections outside {sec['expect']}")
            if sec.get("expect") and sec.get("kinks"):
                bad.append(f"{sec['name']}: {sec['kinks']} kinks")
        more = "; ".join(f"{s['name']} {s['min']}-{s['max']} m ({s['alongside']}/{s['sections']})"
                         for s in c.get("sections") or []) or "no pilot section on this line"
    elif check == "heights":
        c = (r.get("checks") or {}).get("heights", {})
        for k in ("path", "pathBack"):
            if (c.get(k) or {}).get("p90") is not None and c[k]["p90"] > 0.10:
                bad.append(f"{k} p90 {c[k]['p90']} m from the staged heights")
        if c.get("apartCount"):
            bad.append(f"{c['apartCount']} junctions with two heights")
        # (a line without them is not a full build: #237 published five so, this check passing)
        if not c.get("assembled"):
            bad.append("no assembled heights on this line")
        more = (f"path {c.get('path')}, pathBack {c.get('pathBack')}, junctions {c.get('junctions')}"
                if c.get("assembled") else "")
    elif check == "limits":  # (no thresholds: what the limits are, and what sets them, #211)
        c = (r.get("checks") or {}).get("speedLimits", {})
        more = (f"by cause {c.get('byCause')}, over 50 untagged {c.get('over50WithoutTag')} km, held at 60 {c.get('heldAt60')} km, "
                f"curves under 25 m {len(c.get('smallRadius') or [])}, limit lifts past a switch {c.get('liftPast')}, "
                f"held there by {c.get('heldBy')}, km at the switch's speed {c.get('km15')}, past a curve's end {c.get('curveEnd')}, "
                f"steep stretches {len(c.get('descents') or [])}")
    elif check == "giveway":  # (measured, not judged yet: #602 sets its thresholds with the rule)
        c = r.get("checks") or {}
        more = (f"waits {c.get('waits')}: in a passing body {(c.get('waitInBody') or {}).get('count')} "
                f"{(c.get('waitInBody') or {}).get('byRule')}, let go into it {(c.get('letGoInBody') or {}).get('count')} "
                f"(further on {c.get('letGoLater')}); skipped entries crossing {(c.get('skippedCross') or {}).get('count')}, "
                f"in the body's reach {(c.get('skippedReach') or {}).get('count')}, "
                f"on the rails {(c.get('skippedRails') or {}).get('count')} "
                f"(by a part of the route other than the nearest {({k: v for k, v in (c.get('byPass') or {}).items() if k != 'at'}) or None}); "
                f"entries {c.get('entries')}, "
                f"given way {c.get('covered')}; deepest {c.get('deepest')}")
    elif check == "lanes":  # (measured, not judged yet: #1018 calibrates its thresholds on the five lines first)
        c = r.get("checks") or {}
        more = (f"ways {r.get('ways')}, samples {r.get('samples')}: "
                + ", ".join(f"{k} {(c.get(k) or {}).get('count')} ({(c.get(k) or {}).get('bridge')} on bridges)"
                            for k in ("steps", "steep", "tilted", "kinks"))
                + f"; grade p50/90/99/max {(r.get('grade') or {}).get('p50_90_99_max')}, "
                  f"roll {(r.get('roll') or {}).get('p50_90_99_max')}")
    elif check == "traffic":
        st = r.get("stats") or {}
        if not st.get("finished"):
            bad.append(f"did not finish (stop {st.get('nextStop')}, {st.get('simSeconds')} s): a jam")
        more = ", ".join(f"{k} {v.get('count') if isinstance(v, dict) else v}" for k, v in (r.get("checks") or {}).items())
        # (the waits-for graph, #560: heads of chains standing a minute or more by kind, circles by class; measured)
        heads, rings, let = st.get("chainHeads") or {}, st.get("waitCircles") or {}, st.get("circlesLetGo") or {}
        if heads or rings or let or st.get("givenUp") or st.get("cyclesBroken"):
            more += (f"; chain heads {', '.join(f'{k} {v}' for k, v in sorted(heads.items())) or 0}"
                     f"; circles {', '.join(f'{k} {v}' for k, v in sorted(rings.items())) or 0}"
                     f"; let go {', '.join(f'{k} {v}' for k, v in sorted(let.items())) or 0}"
                     f"; through a tram broken {st.get('cyclesBroken', 0)}; given up {st.get('givenUp', 0)}")
    else:  # lint
        more = ", ".join(f"{k} {v.get('count')}" for k, v in (r.get("checks") or {}).items()
                         if isinstance(v, dict) and "count" in v)
    return not bad, ("; ".join(bad) or "clean") + " · " + more


BASELINE = os.path.join(ROOT, "reports", "baseline", "headless.json")
PLACES = os.path.join(ROOT, "reports", "baseline", "headless-places.json")  # where each counted problem was (#157)


def load_places():
    return json.load(open(PLACES, encoding="utf-8")) if os.path.exists(PLACES) else {}
# counts that are problems when they rise (the rest are context: yields, junction phases, holds)
# (#602: cars inside our tram's body and standing in a tram's path, judged against main's spread until main has none)
BAD = {"u3": {"stuck", "hits", "red", "signalPenalty", "bodyHits", "inPath", "inPathBack", "switchesWrong", "aiSwitchesWrong",
              "overlaps", "conflictsOpen"},
       "stops": {"stuck", "flipsFree", "short", "over", "late", "lateStops", "overspeed", "paxProblems"},
       "load10": {"stuck", "flipsFree", "short", "over", "late", "lateStops", "overspeed", "paxProblems"},
       "load90": {"stuck", "flipsFree", "short", "over", "late", "lateStops", "overspeed", "paxProblems"},
       # (overspeed too: down 55 ‰ on leaves the branch of #351 ran 35 km/h into a 20 in 23 of 25 runs, unflagged)
       "autumn": {"stuck", "hits", "signalPenalty", "flipsFree", "short", "over", "late", "lateStops", "slideSecs", "emergencies", "overspeed", "paxProblems"},
       "rain": {"stuck", "hits", "signalPenalty", "flipsFree", "short", "over", "late", "lateStops", "slideSecs", "emergencies", "overspeed", "paxProblems"},
       "winter": {"stuck", "hits", "signalPenalty", "flipsFree", "short", "over", "late", "lateStops", "slideSecs", "emergencies", "overspeed", "paxProblems"},
       "redruns": {"stuck", "redRuns", "aheadRedRuns", "ourSignalPenalty"}}
# per seed: problems that must not appear on any seed (the rest are judged against the seed spread)
HARD = {"u3": {"done", "stuck", "hits", "red", "signalPenalty", "aiSwitchesWrong", "overlaps", "conflictsOpen"},
        "stops": {"done", "stuck", "flipsFree", "paxProblems"},
        "load10": {"done", "stuck", "flipsFree", "paxProblems"},
        "load90": {"done", "stuck", "flipsFree", "paxProblems"},
        "autumn": {"done", "stuck", "hits", "signalPenalty", "paxProblems"},
        "rain": {"done", "stuck", "hits", "signalPenalty", "paxProblems"},
        "winter": {"done", "stuck", "hits", "signalPenalty", "paxProblems"},
        "redruns": {"done", "stuck", "redRuns", "aheadRedRuns", "ourSignalPenalty"},
        "traffic": {"finished"}}
SPREAD_SEEDS = "1-5"
WEATHER = ("autumn", "rain", "winter")  # the stops bench in another weather, with what the drive itself found
STOPS_LIKE = ("stops", *WEATHER, "load10", "load90")  # the stops bench and its variants
for _check in STOPS_LIKE:
    HARD[_check].add("missedStops")


def car_counts(r):
    """u3's car counts of a drive (tools/bench/u3.js carsWatch), as the line game's baseline keeps them; the city's
    page's drive gives the same where its ride has cars (#1308)."""
    j = r.get("carsIntoJunctions") or {}
    w = r.get("waits") or {}  # (#560: chain heads by kind, circles let go by class, through a tram broken, given up)
    return {"red": j.get("red", 0), "yielded": r.get("yielded"), "closeCuts": r.get("closeCuts"), "green": j.get("green"), "amber": j.get("amber"),
            **{"heads " + k: (w.get("chainHeads") or {}).get(k, 0) for k in ("car", "light", "tram", "our tram", "walker")},
            **{"let go " + k: (w.get("circlesLetGo") or {}).get(k, 0) for k in ("rules", "followers", "tangled")},
            "cyclesBroken": w.get("cyclesBroken", 0), "givenUp": w.get("givenUp", 0)}


def counts(check, r):
    """The key numbers of one run (what the baseline keeps)."""
    if "error" in r:
        return {"error": 1}
    if check == "u3" and "overlaps" in r:  # (the city's page, #1308)
        sw = r.get("switches") or {"ours": {}}
        return {"stuck": None if r.get("stuck") is None else round(r["stuck"]), "hits": r.get("hits") or 0,
                "signalPenalty": r.get("signalPenalty") or 0, "overlaps": r.get("overlaps") or 0,
                "conflictsOpen": r.get("conflictsOpen") or 0, "done": int(bool(r.get("done"))),
                "switches": sw["ours"].get("passed"), "switchesWrong": sw["ours"].get("wrong"),
                # (the line game's car counts where the ride has cars, tools/bench/u3.js carsWatch: the same keys)
                **(car_counts(r) if "yielded" in r else {})}
    if check == "u3":
        sw = r.get("switches")
        return {"stuck": None if r.get("stuck") is None else round(r["stuck"]), "hits": r.get("hits") or 0,
                "signalPenalty": r.get("signalPenalty") or 0, **car_counts(r),
                # (#32: the facing switches driven over on the graph by our tram and the AI trams, each in the leg its
                # request set; ours stood at against the route, the driver's contact passed the wrong way; the AI trams')
                **({"switches": sw["ours"]["passed"] + sw["theirs"]["passed"], "switchesWrong": sw["ours"]["wrong"],
                    "aiSwitchesWrong": sw["theirs"]["wrong"], "aiSwitchWaits": sw["theirs"].get("waits", 0)} if sw else {})}
    # Only the city drive reports done here. A run that lost its route must not enter the seed spread.
    completion = {"done": int(bool(r["done"]))} if "done" in r else {}
    if check == "redruns":
        return completion | {k: r.get(k) for k in ("stuck", "redRuns", "avoidable", "aheadRedRuns", "ourSignalPenalty", "warnPasses", "holds")}
    if check in STOPS_LIKE:
        if "missedStops" in r:
            completion["missedStops"] = len(r["missedStops"])
        keep = ("hits", "signalPenalty", "slipSecs", "slideSecs", "slips", "slides", "slidesAtStops", "sandSecs", "sandLeft", "emergencies") if check in WEATHER else ("simSeconds",) if check.startswith("load") else ()
        return completion | {k: r.get(k) for k in keep + ("stuck", "flipsFree", "flipsShort", "flipsAhead", "flipsSignal", "flipsCar", "flipsContact", "restarts", "pulses", "shoesAtSpeed", "short", "over", "maxDecel", "maxJerk", "errP90", "comfort", "overspeed", "late", "devMean", "lateStops", "depOnTime", "paxProblems", "exchangeMean", "exchangeMax", "cameAboard", "cameLeft", "cameRan", "cameWaited", "presses", "pressesPerKm", "pressesPerStop", "pressesRolling", "brakeApplies", "coastStretches", "coastM", "driveM", "brakeM", "pedalChangesPerKm", "lineKWh", "wasteKWh", "brakeKWh")}
    out = {k: v.get("count") if isinstance(v, dict) else v for k, v in (r.get("checks") or {}).items()
           if not isinstance(v, dict) or "count" in v}
    if check == "traffic":
        out["finished"] = int(bool((r.get("stats") or {}).get("finished")))
        out["cyclesBroken"] = (r.get("stats") or {}).get("cyclesBroken", 0)  # (#154: a car on the track left a deadlock)
        # (#560: of a circle of cars, one let go, by class: every car held by a rule, none, both; cars taken off after 200 s
        # standing out of sight, the last net)
        for cls in ("rules", "followers", "tangled"):
            out["let go " + cls] = ((r.get("stats") or {}).get("circlesLetGo") or {}).get(cls, 0)
        out["givenUp"] = (r.get("stats") or {}).get("givenUp", 0)
        out["walkersLeft"] = (r.get("stats") or {}).get("walkersLeft", 0)  # (#366: walkers with nowhere to go that left)
        # (#560: the heads of chains standing a minute or more, by kind; the circles of waits, by class)
        st = r.get("stats") or {}
        for kind in ("car", "light", "tram", "our tram", "walker"):
            out["heads " + kind] = (st.get("chainHeads") or {}).get(kind, 0)
        for cls in ("rules", "followers", "tangled"):
            out["circles " + cls] = (st.get("waitCircles") or {}).get(cls, 0)
    return out


def places(check, r):
    """Where each counted problem was, as [x, y, s] per count (x, y null for the benches, which give the route
    position only): the baseline keeps them so --compare lists places new and gone (#157)."""
    if "error" in r:
        return {}
    if check == "u3":
        return {k: [[None, None, round(i["s"])] for i in r.get(src) or [] if i.get("s") is not None]
                for k, src in (("hits", "collisions"), ("closeCuts", "cuts"), ("overlaps", "overlapAt"))}
    if check == "redruns":
        return {k: [[None, None, round(i["s"])] for i in r.get(src) or [] if isinstance(i, dict) and i.get("s") is not None]
                for k, src in (("redRuns", "red"), ("aheadRedRuns", "aheadRed"))}
    return {k: v["at"] for k, v in (r.get("checks") or {}).items() if isinstance(v, dict) and "at" in v}


def line_order(line):
    """Lines in their order in a table: the line game's by number, then the city's routes by theirs."""
    s = str(line)
    return (1, int(city_line(s) or 0), s) if is_city(s) else (0, int(s) if s.isdigit() else 0, s)


NEAR = 15  # m: a place counts as the same within this (route metres when there is no x, y)


def near(a, b):
    if a[0] is not None and b[0] is not None:
        return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 <= NEAR * NEAR
    return a[2] is not None and b[2] is not None and abs(a[2] - b[2]) <= NEAR


def place_rows(stored_places, found, limit=6, replays=None):
    """Markdown rows: per line, check and count, the places new on the branch (none of main's stored
    runs of any seed had one within NEAR) and the places gone (main had them, no branch run has),
    most repeated first: 'x,y (s S) ×runs'. replays, a list: the new places listed, each with the first seed that had
    it, as (line, check, seed, s, what) for replay_rows."""
    groups, seeds = {}, {}
    for (line, check, seed), p in sorted(found.items(), key=lambda kv: kv[0][2]):
        groups.setdefault((line, check), []).append(p)
        seeds.setdefault((line, check), []).append(seed)
    rows = []
    for (line, check), runs in sorted(groups.items(), key=lambda kv: (line_order(kv[0][0]), kv[0][1])):
        prefix = f"line{line}-{check}" + ("" if check in SEEDLESS else "-seed")
        stored = [v for k, v in stored_places.items() if (k == prefix if check in SEEDLESS else k.startswith(prefix))]
        if not stored:
            continue
        for k in sorted({k for p in runs for k in p} & {k for p in stored for k in p}):
            mine = [p.get(k, []) for p in runs]
            main = [p.get(k, []) for p in stored]

            def lonely(lists, others, tags=None):
                out = []  # [place, how many runs, the first list's tag]
                flat = [q for o in others for q in o]
                for i, lst in enumerate(lists):
                    for q in lst:
                        if any(near(q, o) for o in flat):
                            continue
                        hit = next((x for x in out if near(x[0], q)), None)
                        if hit:
                            hit[1] += 1
                        else:
                            out.append([q, 1, tags[i] if tags else None])
                return sorted(out, key=lambda x: -x[1])

            def fmt_places(ps):
                # (a place in one run only is mostly the seed's reshuffle, as the counts' noise: counted, not
                # listed; seedless checks list every place)
                many = ps if check in SEEDLESS else [x for x in ps if x[1] > 1]
                parts = [((f"{q[0]},{q[1]}" if q[0] is not None else "") + (f" (s {q[2]})" if q[2] is not None else "")
                          + (f" ×{n}" if n > 1 else "")).strip() for q, n, _ in many[:limit]]
                if len(many) > limit:
                    parts.append(f"+{len(many) - limit}")
                if len(ps) > len(many):
                    parts.append(f"{len(ps) - len(many)} once")
                return f"{len(ps)}: " + "; ".join(parts) if parts else "0"
            new, gone = lonely(mine, main, seeds[(line, check)]), lonely(main, mine)
            if new or gone:
                rows.append(f"| {line} | {check} | {k} | {fmt_places(new)} | {fmt_places(gone)} |")
            if replays is not None and check not in SEEDLESS:
                for q, n, seed in new[:REPLAY_PLACES]:
                    if q[2] is not None and (n > 1 or len(new) == 1):
                        replays.append((line, check, seed, q[2], f"{k} at " + (f"{q[0]},{q[1]} " if q[0] is not None else "")
                                        + f"(s {q[2]})" + (f" ×{n}" if n > 1 else "")))
    return rows


REPLAY_PLACES = 3  # the new places a row's replays list, most repeated first
REPLAY_BEFORE = 50  # m before a stuck run's place or a problem's the replay stops: the scene as it comes about
# the check whose run a replay reruns (src/main.js replayTo): u3, redruns, stops and traffic are one drive
REPLAY_CHECK = {"u3": "drive", "redruns": "drive", "stops": "drive", "traffic": "drive", "drive": "drive",
                "autumn": "autumn", "rain": "rain", "winter": "winter", "load10": "load10", "load90": "load90"}


def replay_address(line, check, seed, s, params=""):
    """The line page's address that reruns a check's run of a seed to REPLAY_BEFORE m before s and hands it over paused
    (src/main.js replayTo, #1338), with the run's page options (--params: its traffic level among them); None for a
    check that has no such run (the seedless ones, the city's routes)."""
    rc = REPLAY_CHECK.get(check)
    if rc is None or is_city(line):
        return None
    extra = "&" + params.lstrip("&?") if params else ""
    return f"index.html?line={line}&replay={rc}&seed={seed}&at={max(0, round(s) - REPLAY_BEFORE)}{extra}"


def replay_rows(base, results, places, params=""):
    """Markdown list: a replay address for each run newly stuck (main's run of the seed was not, or elsewhere) and for
    the most repeated new places (place_rows' replays), to open in the page served from this checkout."""
    out, seen = [], set()
    for (line, check, seed), c in sorted(results.items(), key=lambda kv: (line_order(kv[0][0]), kv[0][1], kv[0][2])):
        st = c.get("stuck") if isinstance(c, dict) else None
        if st is None or ((base.get(key_of(line, check, seed)) or {}).get("counts") or {}).get("stuck") == st:
            continue
        url = replay_address(line, check, seed, st, params)
        if url and url not in seen:
            seen.add(url)
            out.append(f"- line {line} {check} seed {seed}, stuck at s {st}: `{url}`")
    for line, check, seed, s, what in places:
        url = replay_address(line, check, seed, s, params)
        if url and url not in seen:
            seen.add(url)
            out.append(f"- line {line} {check} seed {seed}, {what}: `{url}`")
    return out


git, trees = baseline_store.git, baseline_store.trees


def data_matches(lines):
    """Whether data/ holds the manifest's files for these lines (a hand-copied file would mix builds)."""
    man = json.load(open(os.path.join(ROOT, "data", "MANIFEST.json"), encoding="utf-8"))["files"]
    bad = []
    # (the city's routes read the city's files and their line's, for its stops; a run named by its trip the city's alone)
    want = [f"line{ln[len(CITY):]}." if is_city(ln) else f"line{ln}." for ln in lines if not city_trip(ln)] + (["city.", "tram.gtfs"] if any(map(is_city, lines)) else [])
    for name, f in man.items():
        if not any(name.startswith(w) for w in want):
            continue
        p = os.path.join(ROOT, "data", name)
        h = hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
        if h != f["sha256"]:
            bad.append(name)
    return bad


def key_of(line, check, seed):
    return f"line{line}-{check}" + ("" if check in SEEDLESS else f"-seed{seed}")


# counts a check keeps apart from its problems: a rise is no worse (the kerbs lowered at crossings, #303; a raised tram
# belt's kerb, #770; the kerbs' median height)
CONTEXT = {"surfaces": {"loweredKerbs", "bedKerbs", "kerbMedianCm"}}


def problem(check, k):
    """A count that is a problem when it rises (lint and traffic counts are; u3's yields are context)."""
    if k in CONTEXT.get(check, ()):
        return False
    return check in ("lint", "traffic", "surfaces") or k in BAD.get(check, ()) or k == "error"


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def fmt(v):
    return f"{v:.0f}" if abs(v) >= 10 else f"{v:.2g}"


def spread_cell(k, before, after, check):
    """'k mean [min-max] → mean [min-max]' and its mark; None when the branch's mean stays inside main's
    spread (noise). before/after: the values of one count over the stored and the run seeds."""
    b, a = [v for v in before if num(v)], [v for v in after if num(v)]
    if not b or not a:
        return None
    bm, am = sum(b) / len(b), sum(a) / len(a)
    lo, hi = min(b), max(b)
    if lo <= am <= hi:
        return None
    rng = lambda v: "" if min(v) == max(v) else f" [{fmt(min(v))}–{fmt(max(v))}]"
    mark = (" **worse**" if am > hi else " better") if problem(check, k) else ""
    return f"{k} {fmt(bm)}{rng(b)} → {fmt(am)}{rng(a)}{mark}"


def jammed(c):
    """A run that did not get through (stuck, unfinished, an error): its counts measure the jam, not the
    traffic (line 17 traffic seed 4 in #151's check: walkerHit 133 against 11-39 on the other seeds);
    it is reported per seed and left out of the spread."""
    return bool(c.get("error")) or c.get("stuck") is not None or c.get("finished") == 0 or c.get("done") == 0


def origin(entries, want):
    """Where one line's stored runs of a check come from: 'main: 2', and those of other trees by their commit, a
    checkpoint's or an older main's: 'main: 1; seed 2 of c0ffee1' (#735). entries: {seed: stored run}; want: the merge
    base's trees (None: all are main's)."""
    other = {}
    for s, v in sorted(entries.items()):
        if want is not None and v.get("measured_on") != want:
            other.setdefault(v.get("commit") or "an unnamed commit", []).append(str(s))
    n = len(entries) - sum(map(len, other.values()))
    return "; ".join(([f"main: {n}"] if n else []) + [f"seed{'s' * (len(s) > 1)} {','.join(s)} of {c}" for c, s in other.items()])


def unmatched(base, results):
    """The runs of a comparison that had nothing to compare with."""
    return sorted(key_of(*job) for job in results if key_of(*job) not in base)


def compare_rows(base, results, want=None):
    """Markdown rows per line and check: counts whose mean left main's seed spread (marked when a problem
    rose or fell), the counts that moved inside it, and per-seed changes of the hard problems. want: origin()'s."""
    groups = {}
    for (line, check, seed), c in results.items():
        groups.setdefault((line, check), {})[seed] = c
    rows = []
    for (line, check), runs in sorted(groups.items(), key=lambda kv: (line_order(kv[0][0]), kv[0][1])):
        if check in SEEDLESS:
            entry = base.get(key_of(line, check, 0)) or {}
            b = entry.get("counts")
            if b is None:
                rows.append(f"| {line} | {check} | | no baseline | | |")
                continue
            c = runs[0]
            moved = [f"{k} {b.get(k)} → {c.get(k)}" + (" **worse**" if num(c.get(k)) and c[k] > (b.get(k) or 0)
                                                 and k not in CONTEXT.get(check, ()) else "")
                     for k in sorted(set(b) | set(c)) if b.get(k) != c.get(k)]
            of = "" if want is None or entry.get("measured_on") == want else f"(of {entry.get('commit') or 'an unnamed commit'}) "
            rows.append(f"| {line} | {check} | {of}| {'; '.join(moved) or 'same'} | | |")
            continue
        prefix = f"line{line}-{check}-seed"
        entries = {int(k[len(prefix):]): v for k, v in base.items() if k.startswith(prefix)}
        stored = {s: v["counts"] for s, v in entries.items()}
        if not stored:
            rows.append(f"| {line} | {check} | {','.join(map(str, sorted(runs)))} | no baseline | | |")
            continue
        hard, out, inside = [], [], []
        for seed in sorted(runs):
            b, c = stored.get(seed), runs[seed]
            if b is None:
                hard.append(f"seed {seed}: no baseline")
                continue
            for k in sorted(HARD.get(check, set()) | {"error"}):
                bv, cv = b.get(k), c.get(k)
                if bv == cv:
                    continue
                if k == "missedStops" and bv is None and cv == 0:  # older baselines did not count missed calls
                    continue
                if k == "done" and bv is None and cv == 1:  # (earlier baselines did not count it)
                    continue
                if k in ("finished", "done"):
                    worse = not cv
                elif k == "stuck":  # (a position: newly stuck is worse, stuck elsewhere is context)
                    worse = bv is None
                else:
                    worse = num(cv) and cv > (bv or 0)
                hard.append(f"seed {seed}: {k} {bv} → {cv}" + (" **worse**" if worse else ""))
        keys = sorted({k for v in [*stored.values(), *runs.values()] for k in v} - HARD.get(check, set()) - {"error"})
        same_seeds = set(runs) <= set(stored)
        for k in keys:
            before = [v.get(k) for v in stored.values() if not jammed(v)]
            after = [runs[s].get(k) for s in sorted(runs) if not jammed(runs[s])]
            if same_seeds and after == [stored[s].get(k) for s in sorted(runs) if not jammed(runs[s])]:
                continue
            cell = spread_cell(k, before, after, check)
            (out.append(cell) if cell else inside.append(k))
        seeds = ",".join(map(str, sorted(runs))) + f" ({origin(entries, want)})"
        rows.append(f"| {line} | {check} | {seeds} | {'; '.join(out) or ('same' if not inside else '–')} | "
                    f"{', '.join(inside)} | {'; '.join(hard)} |")
    return rows


def seeds_of(spec):
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


PAGE_ERROR_GRACE = 30.0  # (s a run may still finish after an error its page did not catch, #851)


class PageError(Exception):
    """A run's page threw and the run did not finish within PAGE_ERROR_GRACE (#851: a ReferenceError in a step held
    the queue for 30 min, three seeds each waiting out the timeout)."""


def stop_server(p):
    """Reap only the child we started, including failed or interrupted startup."""
    if p.poll() is None:
        p.terminate()
    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait(timeout=5)


def serve(port, startup_timeout=10):
    """(child, URL): a bound socket and a per-launch identity, never an existing listener (#116)."""
    identity = secrets.token_hex(16)
    with tempfile.TemporaryDirectory(prefix='tram-server-') as folder:
        ready = os.path.join(folder, 'ready.json')
        p = subprocess.Popen([sys.executable, '-I', os.path.join(ROOT, 'tools', 'serve.py'), str(port),
                              '--identity', identity, '--ready-file', ready], cwd=ROOT,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + startup_timeout
        try:
            while time.monotonic() < deadline:
                if os.path.exists(ready):
                    try:
                        with open(ready, encoding='utf-8') as f:
                            info = json.load(f)
                    except (PermissionError, ValueError):  # (Windows refuses it while serve.py replaces it, #851)
                        time.sleep(0.05)
                        continue
                    if info.get('error'):
                        raise SystemExit(f"tools/serve.py: {info['error']}; choose another --port or --port 0")
                    if p.poll() is not None:
                        raise SystemExit(f'tools/serve.py exited {p.returncode} before verified startup on port {port}')
                    if (info.get('identity') != identity or info.get('pid') != p.pid or not info.get('root') or
                            os.path.normcase(os.path.realpath(info.get('root', ''))) !=
                            os.path.normcase(os.path.realpath(ROOT))):
                        raise SystemExit('tools/serve.py readiness does not identify this child/checkout')
                    url = f"http://127.0.0.1:{info['port']}"
                    try:
                        with urllib.request.urlopen(url + '/index.html', timeout=1) as response:
                            if response.headers.get('X-Tram-Server-Identity') != identity:
                                raise SystemExit(f'server identity mismatch at {url}; refusing another listener')
                        if p.poll() is None:
                            return p, url
                    except OSError:
                        pass  # the child has bound, but may not have entered its request loop yet
                if p.poll() is not None:
                    if os.path.exists(ready):
                        continue  # child may have announced its bind error just before it exited
                    raise SystemExit(f'tools/serve.py exited {p.returncode} before verified startup on port {port}')
                time.sleep(.05)
            raise SystemExit(f'tools/serve.py did not verify its identity on port {port} within {startup_timeout} s')
        except BaseException:
            stop_server(p)
            raise


ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
        "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows"]


def gpu_args(headless=True):
    """ARGS with WebGL on the machine's GPU: this system's first backend, with what a window needs where one is shown
    (tools/gpu.py)."""
    return [*gpu.args(headless), *ARGS[3:]]


PAGES = 8  # pages at once by default (sysinfo.workers caps it by cores and free memory)
PAGE_GB, PAGE_CORES = 4.0, 2  # a page's memory and cores, as the queue counts them (HeavyJob's share, #728)
PAGE = {"draw": False, "viewport": (960, 540), "gpu": False, "keepgeo": True, "params": "", "timetables": None}  # (how the pages draw: --draw, --viewport, --gpu,
# #411; keepgeo: every ground tile held and the geometry kept, as the checks read it; False: as a player loads it, #30)


# This machine's run times, for planning the batches (#413): {"runs": {"line|check|seed": s}, "loads": {line: s}}, a
# run's seconds without the page load, beside the baselines kept on this machine (every checkout reads them). None: not kept.
TIMINGS = os.path.join(baseline_store._kept_dir(), "timings.json")
LOAD, RUN = 60, 60  # s: a page load and a run that this machine has not timed (#205)


def load_timings(path=None):
    path = path or TIMINGS
    try:
        with open(path, encoding="utf-8") as f:
            t = json.load(f)
        return {"runs": dict(t.get("runs", {})), "loads": dict(t.get("loads", {}))}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"runs": {}, "loads": {}}


def save_timings(runs, loads, path=None):
    """Adds these runs' seconds ({(line, check, seed): s}) and the lines' page loads ({line: s}) to the file."""
    path = path or TIMINGS
    t = load_timings(path)
    t["runs"].update({f"{l}|{c}|{s}": v for (l, c, s), v in runs.items()})
    t["loads"].update(loads)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"runs": dict(sorted(t["runs"].items())), "loads": dict(sorted(t["loads"].items()))}, f, indent=0)
    os.replace(tmp, path)


def median(vs):
    vs = sorted(vs)
    return (vs[(len(vs) - 1) // 2] + vs[len(vs) // 2]) / 2


def estimate(job, t):
    """A run's expected seconds: as timed, else the mean of its line's other seeds of the check, else the check's
    median on the other lines, else RUN."""
    line, check, seed = job
    runs = t["runs"]
    if (k := f"{line}|{check}|{seed}") in runs:
        return runs[k]
    keys = [k.split("|") + [v] for k, v in runs.items()]
    same = [v for l, c, _, v in keys if l == line and c == check]
    if same:
        return sum(same) / len(same)
    other = [v for _, c, _, v in keys if c == check]
    return median(other) if other else RUN


def load_of(line, t):
    loads = t["loads"]
    return loads[line] if line in loads else median(loads.values()) if loads else LOAD


def finish(durations, pages):
    """When the last of these batches ends when each free page takes the next one in this order."""
    free = [0.0] * max(1, pages)
    for d in durations:
        i = free.index(min(free))
        free[i] += d
    return max(free)


def balance(jobs, k, est):
    """These jobs in k batches of near equal expected seconds (the longest run first to the least loaded batch); a
    batch keeps the jobs' order."""
    bins = [[0.0, []] for _ in range(k)]
    for j in sorted(jobs, key=est, reverse=True):
        b = min(bins, key=lambda b: b[0])
        b[0] += est(j)
        b[1].append(j)
    return [sorted(b[1], key=jobs.index) for b in bins if b[1]]


def plan(runs, pages, t, batch=None):
    """The batches of one line's runs each, longest expected first, in the order pages take them (#413).

    Every batch pays its line's page load; more batches spread a long line over more pages. For each batch
    length that a line's split gives, every line is split into the fewest batches within it, and the pages'
    finish is modelled with the times this machine measured (TIMINGS): the length that finishes first wins, and
    of equal finishes the one with fewer loads. `batch`: at most this many runs a batch instead (--batch)."""
    est = lambda j: estimate(j, t)  # noqa: E731
    lines = list(dict.fromkeys(j[0] for j in runs))
    mine = {line: [j for j in runs if j[0] == line] for line in lines}
    dur = lambda b: load_of(b[0][0], t) + sum(est(j) for j in b)  # noqa: E731
    if batch:
        out = [b for line in lines for b in (mine[line][k:k + batch] for k in range(0, len(mine[line]), batch))]
        return sorted(out, key=dur, reverse=True)
    splits = {line: [balance(mine[line], k, est) for k in range(1, len(mine[line]) + 1)] for line in lines}
    best = None
    for limit in sorted({max(map(dur, s)) for line in lines for s in splits[line]}):
        out = [b for line in lines for b in next((s for s in splits[line] if max(map(dur, s)) <= limit), splits[line][-1])]
        out.sort(key=dur, reverse=True)
        score = (finish(map(dur, out), pages), len(out))
        if best is None or score < best[0]:
            best = (score, out)
    return best[1] if best else []


def worker(jobs, url, headed, timeout, done=None, page_opts=None):
    """A batch of one line's jobs in a worker process, with a browser of its own (sync Playwright is one per
    process): one page load for all of them, the next shift started in the same page (#205: the load is ~60 s
    of a ~145 s run). A run that fails or times out leaves the page; the rest of the batch gets a fresh one.
    Each result (job, result, seconds, of them the page load's) also goes to the queue `done` as it comes, for the
    progress lines. `page_opts`: PAGE's keys."""
    opts = {**PAGE, **(page_opts or {})}
    out = []
    with sync_playwright() as pw:
        browser = gpu.in_english(pw.chromium.launch(headless=not headed, args=gpu_args(not headed) if opts["gpu"] else ARGS))
        try:
            page = None
            for line, check, seed in jobs:
                if page is None:
                    page, errors, load = load_page(browser, url, line, timeout, opts)
                r, secs = run_one(page, errors, check, seed, timeout, load, line)
                out.append(((line, check, seed), r, secs, load if isinstance(load, (int, float)) else 0))
                load = 0
                if done is not None:
                    done.put(out[-1])
                if r.get("error") or r.get("pageErrors"):
                    page.close()
                    page = None
            if page is not None:
                page.close()
        finally:
            browser.close()
    return out


def load_page(browser, url, line, timeout, opts=None):
    """A page with the line loaded: (page, its page errors, seconds or an error)."""
    opts = {**PAGE, **(opts or {})}
    page = browser.new_page(viewport={"width": opts["viewport"][0], "height": opts["viewport"][1]})
    if not opts["draw"]:
        page.add_init_script("window.headlessDraw = false")
    if opts["timetables"]:  # (a host's archive, as players had it on the run's day, #1471)
        timetable_archive.give(page, opts["timetables"], city_trip(line)[1])
    errors, said = [], collections.deque(maxlen=8)  # (what the page said on its way, for a load that does not end, #735)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: said.append(f"{m.type}: {m.text[:200]}") if m.type in ("error", "warning") else None)
    page.on("requestfailed", lambda q: said.append(f"no answer: {q.url.split('?')[0]} ({q.failure})"))
    page.on("response", lambda a: said.append(f"HTTP {a.status}: {a.url.split('?')[0]}") if a.status >= 400 else None)

    def stopped(why):
        """The load's error with the loading screen's text and what the page said last."""
        try:  # (with a limit: a page busy for good answers nothing)
            at = " ".join((page.text_content(f"#{k}", timeout=2000) or "").strip() for k in ("loadPct", "loadStep"))
        except Exception:  # noqa: BLE001 (no page to ask, or no loading screen on it)
            at = "not read"
        return {"error": f"{why}; the loading screen: {at}" + (f"; last: {' | '.join(list(said)[-3:])}" if said else ""),
                "said": list(said)}
    t0 = time.monotonic()
    try:
        extra = "".join("&" + q for q in opts["params"].split("&") if q)
        # (the city's page: its menu over a quiet stop, each run begun on it, tools/bench/city_run.js open; #1308)
        page.goto(f"{url}/index.html?line={CITY}{extra}" if is_city(line) else
                  f"{url}/index.html?line={line}{'&keepgeo' if opts['keepgeo'] else ''}{extra}", timeout=min(120_000, timeout * 1000))
        # loaded: the loading screen is hidden and the title names the line (as batch.html waits); the city's page, its
        # menu open over the first ride
        done = "window.cityPage?.ride" if is_city(line) else f"document.title.includes('{line}')"
        # (or it says that it cannot start, src/loading.js and src/boot.js: no reason to wait the limit out)
        got = page.wait_for_function(
            f"() => (document.getElementById('loading')?.classList.contains('hidden') && {done} && 'loaded')"
            " || (['Cannot start', 'Nelze spustit'].includes(document.getElementById('loadPct')?.textContent) && 'cannot')",
            timeout=max(1, min(600_000, (timeout - (time.monotonic() - t0)) * 1000)), polling=1000).json_value()
        if got == "cannot":
            return page, errors, stopped("the page cannot start")
    except PlaywrightTimeoutError:
        return page, errors, stopped("timeout")
    except Exception as e:  # noqa: BLE001 (a failed load is a result)
        return page, errors, stopped(f"{type(e).__name__}: {e}")
    return page, errors, round(time.monotonic() - t0)


def run_single(browser, url, line, check, seed, timeout):
    """One run in a fresh page, closed after it."""
    page, errors, load = load_page(browser, url, line, timeout)
    try:
        return run_one(page, errors, check, seed, timeout, load, line)
    finally:
        page.close()


def run_one(page, errors, check, seed, timeout, load=0, line=None):
    """One check in a loaded page; its seconds include the page load when it is the first in the page."""
    if isinstance(load, dict):
        return dict(load, **({"pageErrors": errors[:20]} if errors else {})), 0
    errors.clear()
    t0 = time.monotonic()

    def remaining(cap):
        ms = (timeout - (time.monotonic() - t0)) * 1000
        if ms <= 0:
            raise PlaywrightTimeoutError("run deadline reached")
        return min(cap, ms)

    try:
        js = (city_call(check, line) if is_city(line) else CALLS[check]).replace("SEED", str(seed))
        if check in SEEDLESS:
            # (without drawing, a seedless check also leaves the game unstepped while it reads the world, as it does
            # after a drive in the same page, which sets window.headless: the same counts, #205, #411)
            js = "if (window.headlessDraw === false) window.headless = true; " + js
        # evaluate has no timeout: launch without returning the bench's promise, then wait outside it.
        page.evaluate(f"""() => {{
            window._job = {{ done: false }};
            // (an error the page does not catch: the run ends PAGE_ERROR_GRACE s after it unless it finishes, #851)
            if (!window._jobErrors) {{
                window._jobErrors = true;
                const note = (e) => {{ if (!window._job.err) {{ window._job.err = performance.now(); window._job.errText = String(e); }} }};
                addEventListener('error', (e) => note(e.error || e.message));
                addEventListener('unhandledrejection', (e) => note(e.reason));
            }}
            const lk = window.groundTiles?.lookup;
            if (lk) lk.missed = {{ reads: 0, tiles: new Set(), at: [] }};  // (this run's, #710)
            (async () => {{ {js} }})().then(
                result => {{ window._job.result = result; window._job.done = true; }},
                error => {{ window._job.result = {{ error: String(error) }}; window._job.done = true; }});
        }}""")
        page.wait_for_function(f"() => window._job.done || (window._job.err && performance.now() - window._job.err > "
                               f"{PAGE_ERROR_GRACE * 1000:.0f})", timeout=remaining(timeout * 1000), polling=100)
        if not page.evaluate("() => window._job.done"):
            raise PageError(page.evaluate("() => window._job.errText"))
        r = page.evaluate("() => window._job.result")
        r = json.loads(json.dumps(r, default=str)) if r is not None else {}
        if isinstance(r, dict):
            r.pop("watch", None)
            # (the reads a streamed page answered from the 10 m grid where the file has a tile: none with keepgeo, #710)
            # (and what the page held at the end: a player's page streams, it holds fewer tiles than the file has)
            far = page.evaluate("() => { const g = window.groundTiles, m = g?.lookup?.missed; "
                                "return m ? { reads: m.reads, tiles: m.tiles.size, at: m.at, held: g.lookups.size, "
                                "of: g.tiles.size, streamed: !!g.trim && !g.keep } : null; }")
            if far is not None:
                r["farGround"] = far
    except PlaywrightTimeoutError:
        r = {"error": "timeout"}
    except PageError as e:
        r = {"error": f"page error, the run stopped {PAGE_ERROR_GRACE:g} s after it: {e}"}
    except Exception as e:  # noqa: BLE001 (a failed run is a result)
        r = {"error": f"{type(e).__name__}: {e}"}
    if errors:
        r["pageErrors"] = errors[:20]
    return r, round(time.monotonic() - t0) + load


def run_time(runs, pages, t, batch, player=False):
    """(batches, their seconds, the run's expected seconds) of `runs` on `pages` pages from the timings `t`."""
    batches = plan(runs, pages, t, batch)
    dur = [load_of(b[0][0], t) + sum(estimate(j, t) for j in b) for b in batches]
    if player:  # (a player's page takes as long as the checks' one: 402 s against 406 s on the five lines, #710)
        dur += dur
    return batches, dur, finish(dur, pages)


def player_rows(kept, streamed):
    """The checks' world (?keepgeo) beside a player's (#710), run by run: the same counts, or the moves with the reads
    the streamed page answered from the 10 m grid where the file has a tile; a move without such a read is unexplained.
    Returns (the table's rows, the unexplained runs)."""
    rows = ["| line | check | seed | keepgeo → player | tiles held at the end | heights from the 10 m grid | verdict |",
            "|---|---|---|---|---|---|---|"]
    bad = 0
    for job in sorted(kept, key=lambda j: (int(j[0]) if j[0].isdigit() else j[0], j[1], j[2])):
        r = streamed.get(job)
        if r is None:
            continue
        line, check, seed = job
        was, now = kept[job], counts(check, r)
        moved = [f"{k} {was.get(k)} → {now.get(k)}" for k in sorted(set(was) | set(now)) if was.get(k) != now.get(k)]
        far = r.get("farGround") or {}
        reads = far.get("reads", 0)
        grid = f"{reads} reads on {far.get('tiles', 0)} tiles" + (f", first at {far['at'][0]}" if far.get("at") else "") if reads else "none"
        held = f"{far['held']} of {far['of']}" if "held" in far else "?"
        if "streamed" in far and not far["streamed"]:
            verdict, bad = "the page held every tile (not streamed): FAIL", bad + 1
        elif not moved:
            verdict = "same"
        elif reads:
            verdict = "moved: heights from the grid"
        else:
            verdict, bad = "moved without a grid read: FAIL", bad + 1
        rows.append(f"| {line} | {check} | {'' if check in SEEDLESS else seed} | {'; '.join(moved) or 'same'} | {held} | {grid} | "
                    f"{verdict} |")
    return rows, bad


# counts both pages keep under one name with another meaning, left out of the beside table: the line game's u3 adds the
# AI trams' facing switches to ours (counts), the city's counts ours alone
NOT_BESIDE = {"u3": {"switches"}}


def beside_rows(results, runs=None):
    """The line game's runs beside the city's of the same line (#1308), seed by seed, per check each count both keep
    with the same meaning: what the city's page gives where the line game's drive gave its numbers, before the line
    game goes (gate 3, #1461). `runs`: per city job the run its page drove (the result's `route`: trip, line, departure,
    day); a city run pairs with line N when it is of line N (the page's word, else `cityN`, else the trip id's). Like for
    like only where the city's run is the line game's trip (`city@TRIP`: line 17's trip 40 is city@17_39061_261007).
    Returns the rows (none without a pair)."""
    runs = runs or {}

    def of(job):
        r = runs.get(job) or {}
        return str(r["line"]) if r.get("line") is not None else city_line(job[0])

    def fmt(v):
        return "–" if v is None else f"{v:g}" if isinstance(v, float) else str(v)

    games = {j[0] for j in results if not is_city(j[0])}
    pairs = sorted({(of(j), j[0]) for j in results if is_city(j[0]) and of(j) in games},
                   key=lambda p: (line_order(p[0]), line_order(p[1])))
    rows = []
    for game, city in pairs:
        took = sorted({(r.get("trip"), r.get("date"), r.get("dep"), r.get("trips") or 1) for j, r in runs.items() if j[0] == city and r},
                      key=str)
        trip = "; ".join(f"trip {t} of {d}" + (f", {int(s) // 3600:02d}:{int(s) // 60 % 60:02d}" if num(s) else "")
                         + ((", and the run's next trip" if n == 2 else f", and the run's next {n - 1} trips") if num(n) and n > 1 else "")
                         for t, d, s, n in took) or "its trip not reported"
        checks = sorted({j[1] for j in results if j[0] == game} & {j[1] for j in results if j[0] == city})
        if not checks:
            continue
        rows += ([""] if rows else []) + [f"Line {game} in the line game beside {city} on the city's page ({trip}):", "",
                                          "| check | count | seeds | line game | city's page |", "|---|---|---|---|---|"]
        for check in checks:
            seeds = sorted({j[2] for j in results if j[0] in (game, city) and j[1] == check})
            a, b = ([results.get((ln, check, s)) or {} for s in seeds] for ln in (game, city))
            have_a, have_b = set().union(*a), set().union(*b)
            for k in sorted((have_a & have_b) - NOT_BESIDE.get(check, set())):
                va, vb = (" / ".join(fmt(c.get(k)) for c in side) for side in (a, b))
                rows.append(f"| {check} | {k} | {'/'.join(map(str, seeds))} | {va} | {vb} |")
            for who, only in (("line game", have_a - have_b), ("city's page", have_b - have_a)):
                if only - {"error"}:
                    rows.append(f"| {check} | only the {who}'s: {', '.join(sorted(only - {'error'}))} | | | |")
    return rows


def choose_baseline(base, stored_places, results, main_rev, want, measure=True, store=baseline_store, pages=None):
    """What each run compares with, when no checkpoint is named (#282, #709): main's own at the merge base, this
    machine's or published; for a run without one, what this machine measured there, or a measurement now (a seeded
    check with the seeds asked); only where that is left out or gives nothing, a seeded run takes the latest world
    checkpoint's. pages: how many at once a measurement opens (--jobs), None by its own reckoning.
    Returns (base, places, the runs left on an older baseline)."""
    jobs = {key_of(*job): job for job in results}
    # (a run of main's that ended in an error is none, wherever it was stored: measured again, #735)
    base, stored_places = baseline_store.sound(base, stored_places)
    missing = lambda b: {j for j in jobs if (b.get(j) or {}).get("measured_on") != want}  # noqa: E731
    if missing(base):
        # (main's nightly baseline, measured on exactly the merge base's code and data)
        nightly, nightly_places = store.fetch(store.key(want))
        if nightly is not None:
            print(f"note: comparing with main's published baseline of {main_rev[:7]} (the local one is older)")
            base, stored_places = baseline_store.sound(nightly, nightly_places)
    base, stored_places = dict(base), dict(stored_places)

    def take(counts, places, only):
        for j in only & set(counts):
            base[j] = counts[j]
            if j in places:
                stored_places[j] = places[j]
            else:
                stored_places.pop(j, None)

    def seedless():
        return {j for j in missing(base) if jobs[j][1] in SEEDLESS}

    if seedless():
        take(*store.kept(store.key(want)), seedless())
    if seedless() and measure:
        lines, checks = sorted({jobs[j][0] for j in seedless()}), sorted({jobs[j][1] for j in seedless()})
        counts, places = store.measure_at(main_rev, lines, checks, want, pages=pages)
        store.keep(store.key(want), counts, places)
        take(counts, places, seedless())
    def seeded():
        return {j for j in missing(base) if jobs[j][1] not in SEEDLESS}

    # (a seeded run without main's baseline: measured at the merge base too, with the seeds asked, #709. A checkpoint
    # in its place read #582's stops as 50 s late against W2 when they were main's to the second)
    if seeded():
        take(*store.kept(store.key(want)), seeded())
    if seeded() and measure:
        need = [jobs[j] for j in seeded()]
        lines, checks, seeds = (sorted({j[k] for j in need}, key=str) for k in range(3))
        print(f"note: main has no baseline of {len(need)} seeded runs at {main_rev[:7]}: measuring them there, kept on this machine")
        counts, places = store.measure_at(main_rev, lines, checks, want, seeds=seeds, pages=pages)
        store.keep(store.key(want), counts, places)
        take(counts, places, seeded())
    # (what is still without one, measuring left out or failed: the latest checkpoint's, said loudly)
    left = seeded()
    named = store.latest_checkpoint(store.checkpoints()) if left else None
    if named:
        counts, places = baseline_store.sound(*store.fetch_checkpoint(named))
        left &= set(counts)
        take(counts, places, left)
        if left:
            print(f"note: {len(left)} seeded runs compare with checkpoint {named}, not with main: main has no baseline at "
                  f"{main_rev[:7]}. Read no move from them before the same seeds are run on main at the merge base")
    else:
        left = set()
    # (compare_rows spreads over every stored seed of a line's check: one not asked for now and measured on an older main,
    # a night's five in the local file beside the two just measured, is no spread of this main's, #735)
    base = {j: v for j, v in base.items() if j in jobs or v.get("measured_on") == want}
    stored_places = {j: v for j, v in stored_places.items() if j in base}
    return base, stored_places, sorted(j for j in missing(base) - left if j in base)


def resume_identity(a, page_opts):
    """Fingerprint the local game and the actual headless browser, inside the job's queue turn."""
    import check_runs
    key, info = check_runs.inputs(timeout=a.timeout)
    if not key:
        raise SystemExit("--resume needs verifiable local inputs")
    with sync_playwright() as pw:
        browser = gpu.in_english(pw.chromium.launch(headless=not a.headed, args=gpu_args(not a.headed) if a.gpu else ARGS))
        try:
            render = gpu.renderer(browser)
            if not render:
                raise SystemExit("--resume needs an identifiable WebGL renderer")
            options = [page_opts, a.headed, a.separate, a.player, a.batch, a.checks]
            if page_opts["timetables"]:  # (what the pages are given, by the files' names, which hold their checksums)
                options.append([timetable_archive.merged(page_opts["timetables"], city_trip(x.strip())[1]) for x in a.lines.split(",") if x.strip()])
            return [key, options, browser.version, render], info["stamp"]
        finally:
            browser.close()


def receipt(identity, record):
    """The result and the exact invocation it came from. A partial write or edited file misses."""
    payload = json.dumps([identity, record], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def read_pass(folder, job, tag, identity):
    path = os.path.join(folder, key_of(*job) + tag + ".json")
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        stamp = saved.pop("resume")
        if stamp != receipt([identity, tag], saved) or (saved["line"], saved["check"], saved["seed"]) != job:
            return None
        r = saved["result"]
        if not saved["ok"] or r.get("error") or r.get("pageErrors") or not judge(job[1], r)[0]:
            return None
        return saved["run"], r
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return None


def recover(jobs, folder, identity, player, separate):
    """Keep the original drive together, including its streamed counterpart in a player comparison."""
    units = {}
    for job in jobs:
        line, check, seed = job
        unit = (line, "drive", seed) if not separate and check in DRIVE else job
        units.setdefault(unit, []).append(job)
    saved = {}
    for group in units.values():
        hits = {(job, tag): read_pass(folder, job, tag, identity)
                for job in group for tag in (("", "-player") if player else ("",))}
        # An interrupted rewrite can leave two individually valid halves from different attempts.
        if all(hits.values()) and len({hit[0] for hit in hits.values()}) == 1:
            saved.update({key: hit[1] for key, hit in hits.items()})
    return [j for j in jobs if (j, "") not in saved], saved


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default="17", help="the line games' (17), or a line game's drive as a run on the city's page "
                    "(city17; city: all its routes, #1308), or a run by its trip of the pinned feed (city@17_39061_261007; "
                    "city@TRIP@YYYY-MM-DD on another day of the feed)")
    ap.add_argument("--checks", default="u3,redruns", help="u3, redruns, stops, autumn, rain, winter, load10, load90, traffic, lint, canted, crossing, surfaces, spacing, heights, lanes")
    ap.add_argument("--seeds", help=f"default 1-3; {SPREAD_SEEDS} with --baseline or --compare (the seed spread)")
    # (a free port by default: a run beside another, or queued behind one, found the fixed 8745 taken and ended, #728)
    ap.add_argument("--port", type=int, default=0, help="own server port; 0, the default, chooses a free port atomically")
    ap.add_argument("--url", help="use a running server instead of starting tools/serve.py")
    ap.add_argument("--headed", action="store_true", help="show the browser (debugging)")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per run")
    ap.add_argument("--jobs", type=int, default=None,
                    help="pages at once (worker processes); default by cores and free memory, up to ~4 GB a page (line 17)")
    ap.add_argument("--separate", action="store_true",
                    help="u3, redruns and stops each as a drive of its own (default: one drive watched by those asked, the same counts)")
    ap.add_argument("--batch", type=int, default=None,
                    help="at most N runs of one line per page load (1: a fresh page per run; default: planned from this "
                         "machine's run times, #413); the counts are the same (#205)")
    ap.add_argument("--draw", action="store_true",
                    help="draw the pages once a second (default: no drawing, the same counts; the software draw took 5-12 cores a page, #411)")
    ap.add_argument("--viewport", default="960x540", help="the pages' size, WxH (the software draw costs by the pixel)")
    ap.add_argument("--gpu", action="store_true", help="WebGL on the machine's GPU (tools/gpu.py) instead of SwiftShader")
    ap.add_argument("--out", default=os.path.join(ROOT, "reports", "headless"))
    ap.add_argument("--resume", action="store_true",
                    help="write recovery metadata and reuse matching successful runs in --out (local server only)")
    ap.add_argument("--baseline", action="store_true",
                    help="store these runs' counts as the baseline (reports/baseline/headless.json)")
    ap.add_argument("--compare", action="store_true", help="compare these runs with the baseline (main's published one when the local one is older)")
    ap.add_argument("--publish", action="store_true", help="with --baseline: also publish it to the data store (the nightly run, #157)")
    ap.add_argument("--checkpoint", help="with --baseline --publish: also store it under this checkpoint's name (W1, #282)")
    ap.add_argument("--against", help="with --compare: compare with this checkpoint's run instead of main's")
    ap.add_argument("--player", action="store_true",
                    help="each run twice: in the checks' world (?keepgeo) and loaded as a player loads it (the ground's "
                         "tiles streamed round the tram, drawn), the counts side by side (#710)")
    ap.add_argument("--params", default="", help="added to each page's address, e.g. ground=tiles (the ground from the "
                    "city's tile files, #715); the baselines compared with are the plain pages'")
    ap.add_argument("--timetables", metavar="SITE|DIR", help="give the pages this copy of a host's timetable archive "
                    "(alpha, or a folder; tools/timetable_archive.py), for city@TRIP@YYYY-MM-DD runs of a player's day (#1471)")
    ap.add_argument("--no-measure-base", action="store_true",
                    help="with --compare: do not measure seedless runs at the merge base when it has no baseline")
    a = ap.parse_args()
    if a.resume and a.url:
        ap.error("--resume requires the checkout's own server")
    a.seeds = a.seeds or (SPREAD_SEEDS if a.baseline or a.compare else "1-3")
    if a.checkpoint and not (a.baseline and a.publish):
        ap.error("--checkpoint needs --baseline --publish")
    if a.against and not a.compare:
        ap.error("--against needs --compare")
    if a.checkpoint and not baseline_store.NAME.match(a.checkpoint):
        ap.error(f"not a checkpoint name: {a.checkpoint}")
    if a.checkpoint and a.checkpoint in baseline_store.checkpoints():
        raise SystemExit(f"checkpoint {a.checkpoint} is in the store: python -I tools/baseline_store.py rm-checkpoint {a.checkpoint} first")
    if a.against and baseline_store.fetch_checkpoint(a.against)[0] is None:  # (before the run, not after it)
        raise SystemExit(f"no checkpoint {a.against} in the store: python -I tools/baseline_store.py checkpoints")
    if a.timeout <= 0:
        ap.error("--timeout must be positive")
    if a.player and (a.baseline or a.compare):
        ap.error("--player compares the two worlds of one run, not with a baseline: no --baseline or --compare")
    try:
        vw, vh = (int(v) for v in a.viewport.lower().split("x"))
    except ValueError:
        ap.error(f"--viewport WxH, not {a.viewport!r}")
    page_opts = {"draw": a.draw, "viewport": (vw, vh), "gpu": a.gpu, "params": a.params}
    checks = [c.strip() for c in a.checks.split(",") if c.strip()]
    for c in checks:
        if c not in CALLS:
            raise SystemExit(f"unknown check {c!r}: {', '.join(CALLS)}")
    names = [x.strip() for x in a.lines.split(",") if x.strip()]
    names = [n for x in names for n in ([CITY + r for r in CITY_ROUTES] if x == CITY else [x])]
    for x in names:
        if is_city(x) and not x[len(CITY):].isdigit() and not city_trip(x):
            raise SystemExit(f"not a route or a run on the city's page: {x!r} (city17: line 17's route, city: all of CITY_ROUTES, "
                             "city@17_39061_261007: a trip of the pinned feed, city@TRIP@YYYY-MM-DD: on that day)")
        if is_city(x) and (no := [c for c in checks if c not in CITY_CHECKS]):
            raise SystemExit(f"{', '.join(no)}: not on the city's page: they read the line game's own build; "
                             f"its checks are {', '.join(CITY_CHECKS)} (#1308)")
    if a.timetables:
        if a.baseline or a.compare:
            ap.error("--timetables drives a player's day: there is no baseline of it (no --baseline or --compare)")
        if no := [x for x in names if not (city_trip(x) and city_trip(x)[1])]:
            ap.error(f"--timetables is for runs named by their trip and day (city@TRIP@YYYY-MM-DD), not {', '.join(no)}: "
                     "the others are of the pinned feed, whose run orders an archive would change")
        page_opts["timetables"] = timetable_archive.folder_of(a.timetables)
    jobs = [(line, c, s) for line in names for c in checks
            for s in ([0] if c in SEEDLESS else seeds_of(a.seeds))]
    lines = sorted({j[0] for j in jobs})
    snapshot.require_current_data()  # (#835: a merge of main moves the manifest, not the files)
    if a.baseline:
        # (measured on what is committed and published, or the baseline would name the wrong trees)
        dirty = baseline_store.dirty()
        if dirty or (bad := data_matches(lines)):
            raise SystemExit(f"--baseline needs {', '.join(MEASURED)} committed and data/ matching the manifest: "
                             f"{dirty or 'data differs: ' + ', '.join(bad)}")
    if a.compare and (bad := data_matches(lines)):
        print(f"note: data/ differs from data/MANIFEST.json ({', '.join(bad)}): comparing unpublished data")
    results, found, streamed, drove = {}, {}, {}, {}
    server, url = (None, a.url) if a.url else serve(a.port)
    failed, t0 = 0, time.time()

    timed, loads = {}, {}
    identity = None
    run = time.time_ns()

    def report(i, job, r, secs, load=0, tag=""):
        nonlocal failed
        line, check, seed = job
        ok, text = judge(check, r)
        failed += not ok
        if tag:
            streamed[job] = r
        else:
            results[job] = counts(check, r)
            found[job] = places(check, r)
            if isinstance(r.get("route"), dict):  # (the run a city page drove, for the beside table)
                drove[job] = r["route"]
        name = key_of(*job) + tag + ".json"
        record = {"line": line, "check": check, "seed": seed, "seconds": secs, "load": load, "ok": ok,
                  "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "result": r}
        path = os.path.join(a.out, name)
        if identity:
            record["run"] = run
            record["resume"] = receipt([identity, tag], record)
            if os.path.isfile(path):  # Keep the original evidence when a drive has to run again.
                previous = os.path.join(a.out, "previous", str(run))
                os.makedirs(previous, exist_ok=True)
                shutil.copyfile(path, os.path.join(previous, name))
        with replacing(path, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=1)
        print(f"[{i}/{total}] line {line} {check}" + ("" if check in SEEDLESS else f" seed {seed}") + (" as a player" if tag else "")
              + f" … {'pass' if ok else 'FAIL'} ({secs} s) {text}", flush=True)

    asked = set(jobs)
    total = len(jobs) * (2 if a.player else 1)

    def split(res, note=True):
        """A drive's result as the results of the checks asked of it (an error goes to each); its time noted."""
        (line, check, seed), r, secs, *rest = res
        load = rest[0] if rest else 0
        if note and not r.get("error") and secs - load > 0:  # (a timeout or a failed load says nothing of the run's length)
            timed[(line, check, seed)] = secs - load
            if load:
                loads[line] = load
        if check != "drive":
            return [((line, check, seed), r, secs, load)]
        extra = {k: r[k] for k in ("pageErrors", "farGround") if r.get(k)}
        return [((line, c, seed), {**r[c], **extra} if isinstance(r.get(c), dict) else dict(r), secs, load)
                for c in DRIVE if (line, c, seed) in asked]

    # (waits its turn among the heavy jobs, and the nightly baseline for it: #280. A count run: it runs beside other
    # counts and builds, a page being PAGE_GB of memory and PAGE_CORES cores, #728)
    heavy = HeavyJob("headless", share={"gb": PAGE_GB * (a.jobs or 1), "cores": PAGE_CORES * (a.jobs or 1)})
    # (its expected time before its turn: by day a run over 20 min waits for the night, #851; on the pages it would
    # open now, sized again once its turn comes)
    asked_pages = a.jobs  # (as asked, for main's side of a comparison: below it is this run's own)
    pj = a.jobs or workers(PAGE_GB, most=PAGES)
    heavy.expect(run_time(list(jobs) if a.separate else merge_drives(jobs), pj,
                          load_timings() if TIMINGS else {"runs": {}, "loads": {}}, a.batch and max(1, a.batch), a.player)[2])
    try:
        heavy.__enter__()
        t0 = time.time()  # (the run's time, not the wait's)
        if a.jobs is None:
            # (sized by the memory free once its turn comes; at most 8: without drawing a page takes ~2 cores, and 75
            # runs took 1633 s drawing at 4 pages, 721 s at 8 and 706 s at 12 without, #411; beside other shared jobs,
            # by what they leave)
            room = heavy.room()
            a.jobs = max(1, min(workers(PAGE_GB, most=PAGES), int(room["gb"] // PAGE_GB), room["cores"] // PAGE_CORES))
        os.makedirs(a.out, exist_ok=True)
        reused = 0
        if a.resume:
            import check_runs
            identity, stamp = resume_identity(a, page_opts)
            jobs, saved = recover(jobs, a.out, identity, a.player, a.separate)
            for (job, tag), r in saved.items():
                if tag:
                    streamed[job] = r
                else:
                    results[job] = counts(job[1], r)
                    found[job] = places(job[1], r)
                    if isinstance(r.get("route"), dict):
                        drove[job] = r["route"]
                print("reuse", key_of(*job) + tag, flush=True)
            reused = len(saved)
            print(f"{reused}/{total} verified results reused", flush=True)
        # (u3, redruns and stops of a line and seed: one drive; then batches of one line's runs, each in one page)
        runs = list(jobs) if a.separate else merge_drives(jobs)
        t = load_timings() if TIMINGS else {"runs": {}, "loads": {}}
        batches, dur, secs = run_time(runs, a.jobs, t, a.batch and max(1, a.batch), a.player)
        pages = min(a.jobs, len(batches))  # (what the queue keeps for this run: the pages it opens, #728)
        if pages:
            heavy.claim(gb=PAGE_GB * pages, cores=PAGE_CORES * pages)
            heavy.expect(secs)  # (its watch's time, #815)
        print(f"{len(runs)} runs in {len(batches)} batches on {min(a.jobs, len(batches))} pages, longest first; "
              f"expected {finish(dur, a.jobs):.0f} s from {len(t['runs'])} timed runs", flush=True)
        i = reused

        def go(opts, tag=""):
            """Every batch in pages of these options; each result reported as it comes."""
            nonlocal i
            if a.jobs > 1 and len(batches) > 1:
                with ProcessPoolExecutor(min(a.jobs, len(batches))) as ex, multiprocessing.Manager() as mgr:
                    done = mgr.Queue()
                    futs = [ex.submit(worker, b, url, a.headed, a.timeout, done, opts) for b in batches]
                    end = i + len(jobs)
                    while i < end:
                        try:
                            res = done.get(timeout=5)
                        except queue.Empty:
                            if all(fu.done() for fu in futs):
                                for fu in futs:
                                    fu.result()  # (a worker that failed outside a run)
                                break
                            continue
                        for part in split(res, not tag):
                            i += 1
                            report(i, *part, tag=tag)
            else:
                for b in batches:
                    for res in worker(b, url, a.headed, a.timeout, None, opts):
                        for part in split(res, not tag):
                            i += 1
                            report(i, *part, tag=tag)

        go(page_opts)
        if a.player:
            # (as a player's page: the tiles held round the camera and the route ahead only, the geometry dropped once on
            # the GPU, drawn once a second, #710)
            go({**page_opts, "keepgeo": False, "draw": True}, "-player")
        if set(results) != asked or (a.player and set(streamed) != asked):
            raise SystemExit("INCOMPLETE: missing headless results, no comparison or baseline written")
        if a.resume and check_runs.inventory(check_runs.ROOT)[1] != stamp:
            raise SystemExit("INCOMPLETE: checkout changed during headless run, verify inputs before resuming")
    finally:
        heavy.__exit__()
        if server:
            stop_server(server)
        if TIMINGS and timed:
            try:
                save_timings(timed, loads)
            except OSError as e:
                print(f"note: run times not kept ({e})")
    print(f"{total - failed}/{total} passed in {time.time() - t0:.0f} s ({a.jobs} at once); "
          f"results in {os.path.relpath(a.out, ROOT)}")
    # (the line game's runs beside the city's of the same line, where both were asked, #1308)
    if rows := beside_rows(results, drove):
        print("\n" + "\n".join(rows))
        with open(os.path.join(a.out, "beside.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")
    if a.player:
        rows, unexplained = player_rows(results, streamed)
        failed += unexplained
        print("\n" + "\n".join(rows))
        with open(os.path.join(a.out, "player.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")
    base = json.load(open(BASELINE, encoding="utf-8")) if os.path.exists(BASELINE) else {}
    stored_places = load_places()
    if a.compare:
        main_rev = git("merge-base", "HEAD", "origin/main") or git("rev-parse", "main")
        want = trees(main_rev)
        if a.against:
            base, stored_places = baseline_store.fetch_checkpoint(a.against)
            base, stored_places = baseline_store.sound(base, stored_places)
            print(f"note: comparing with checkpoint {a.against} (measured at {sorted({v.get('commit') for v in base.values()})})")
            stale = []
        else:
            base, stored_places, stale = choose_baseline(base, stored_places, results, main_rev, want, not a.no_measure_base,
                                                         pages=asked_pages)
        if stale:
            print(f"\nWARNING: the baseline of {', '.join(stale)} was not measured on main ({main_rev[:7]}): "
                  "run --baseline on main first, or read the differences as main's changes plus yours")
        rows = ["| line | check | seeds | outside main's seed spread: mean [min–max] → now | moved inside it | per seed |",
                "|---|---|---|---|---|---|", *compare_rows(base, results, want)]
        if none := unmatched(base, results):
            # (main's run ended in an error, was not measured, or main has no such check: no "same", and with none at
            # all no pass either, #735)
            alone = len(none) == len(results)
            failed += alone
            rows += ["", f"WARNING: {'NOTHING WAS COMPARED' if alone else 'not compared'}: no usable run of main's for {', '.join(none)}"
                     + (" (exit 1)" if alone else "")]
        if a.resume:
            target = a.against or f"main {main_rev[:7]}"
            rows[:0] = [f"Compared with {target} ({receipt(base, stored_places)[:16]}). "
                        f"{reused}/{total} verified results reused. Inputs {receipt(identity, None)[:16]}.", ""]
        replays = []
        prow = place_rows(stored_places, found, replays=replays)
        if prow:
            rows += ["", f"Places new on the branch and gone from it (none of main's stored runs, or none of the branch's, within {NEAR} m):",
                     "", "| line | check | count | new | gone |", "|---|---|---|---|---|", *prow]
        rrow = replay_rows(base, results, replays, a.params)
        if rrow:
            rows += ["", f"Replays: each address reruns the run to {REPLAY_BEFORE} m before the place and hands it over paused "
                     "(the page served from this checkout, `python tools/serve.py 8742`, then http://localhost:8742/ and the address):",
                     "", *rrow]
        print("\n" + "\n".join(rows))
        with open(os.path.join(a.out, "compare.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")
    if a.baseline:
        rev = git("rev-parse", "HEAD")
        measured = trees(rev)
        bad = sorted(key_of(*job) for job, c in results.items() if c.get("error"))
        if bad:  # (what an older run stored for them stays, dated by its own trees)
            print(f"note: {', '.join(bad)} ended in an error: not stored as a baseline")
        for job, c in results.items():
            if key_of(*job) in bad:
                continue
            base[key_of(*job)] = {"counts": c, "measured_on": measured, "commit": rev[:7],
                                  "time": time.strftime("%Y-%m-%d %H:%M")}
        os.makedirs(os.path.dirname(BASELINE), exist_ok=True)
        with open(BASELINE, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(base.items())), f, ensure_ascii=False, indent=1)
        stored = load_places()
        stored.update({key_of(*job): p for job, p in found.items() if key_of(*job) not in bad})
        with open(PLACES, "w", encoding="utf-8") as f:  # (one run per line: diffs stay readable)
            rows = (f"{json.dumps(k)}: {json.dumps(v, separators=(',', ':'))}" for k, v in sorted(stored.items()))
            f.write("{\n" + ",\n".join(rows) + "\n}\n")
        print(f"baseline: {len(results) - len(bad)} runs stored in {os.path.relpath(BASELINE, ROOT)}")
        if a.publish:
            mine = {k: v for k, v in base.items() if v.get("measured_on") == measured and not baseline_store.errored(v)}
            where = {k: v for k, v in stored.items() if k in mine}
            if not a.checkpoint or baseline_store.WORLD.match(a.checkpoint):
                baseline_store.publish(baseline_store.key(measured), mine, where)
                print(f"published as baselines/{baseline_store.key(measured)}.json ({len(mine)} runs of {rev[:7]})")
            if a.checkpoint:
                baseline_store.publish_checkpoint(a.checkpoint, baseline_store.key(measured), mine, where, rev[:7])
                print(f"published as checkpoint {a.checkpoint} ({len(mine)} runs of {rev[:7]})")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
