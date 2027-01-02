# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run the tools' tests: every tools/test_*.py, each in its own process, the way it must run.

    python -I tools/test_all.py                  # the tests without a browser (CI runs these)
    python -I tools/test_all.py --smoke          # start and drive the line and city games
    python -I tools/test_all.py --browser        # full matrix, with a separate turn for timings
    python -I tools/test_all.py --functional     # full matrix except timings
    python -I tools/test_all.py --timings        # only checks that measure real time
    python -I tools/test_all.py --pages          # functional browser checks only
    python -I tools/test_all.py --quick --list   # the current diff and remaining coverage
    python -I tools/test_all.py --resume         # repeat a scope, reusing verified passes
    python -I tools/test_all.py -k track --list  # only names containing "track"; show the plan

Each test runs with `-I` when everything it imports is in the standard library or in tools/, else with
`-P -E` (numpy, shapely, pyproj, pyosmium, Pillow live in the user site packages; AGENTS.md), either in UTF-8
mode. A test that starts a browser itself is a browser test. A test whose data is not in this checkout (NEEDS
below) is skipped and says what it needs. Exit code 1 when a test fails.
"""
import argparse
import ast
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import nullcontext
from functools import cache
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, TOOLS)
import check_runs  # noqa: E402

# Measured on the development PC (#1233). A run with a page test in it takes
# an exclusive turn, whole or `-k` (#1336, the user: page tests failed or timed out beside a compare or a rebuild, and
# passed alone): only the tests without a browser share the machine.
SHARED = {"python": {"gb": 3, "cores": 2}}
# A file that holds a data file to main's published one where it was built here, and the GB its run takes then (#1505: 7.1
# measured; within 3 its watch ended the whole run).
MEASURES = {"test_junction_paths.py": ("city.lanes.json", 9)}
# 101 and 103 minutes on the development PC (#1441). Separate turn for real-time measurements.
EXPECT = {"python": 540, "functional": 6120, "smoke": 80, "timings": 300}
PAGE_BUDGET = 120  # Report slow files even if they pass. Never shorten their timeout.
PAGE_TEST = 120  # (s a page test is expected to take in a `-k` run's turn: most take 20-60 s, test_run_passes 200-300 s)
TIMINGS = {"test_idle.py", "test_perf.py", "test_city_perf.py"}
# A drive on the line game's page, the city's free ride, and the city's ride among cars and walkers (#1512).
SMOKE = {"test_frame_rate.py": ["FrameRate.test_cars_drawn_between_the_steps_at_60_fps"], "test_free_ride.py": [],
         "test_city_ride_traffic.py": []}
SMOKE_NEEDS = ("data/tiles.json", "data/city.routes.json", "data/city.placement.json", "data/city.lanes.json",
               "data/city.roads.json", "data/city.heads.json", "data/city.junctions.json", "data/tram.gtfs.zip")
# The line game's drive alone needs a line's file: without it the city's still run, and it is reported as skipped.
SMOKE_LINE = {"test_frame_rate.py": "data/line37.json"}

# tests that read data this checkout may not have (a fresh clone has only data/MANIFEST.json and
# data/truth.json; snapshot.py data-fetch brings data/, fetch brings raw/)
NEEDS = {
    "test_audio_pause.py": "data/line23.json",
    "test_free_camera.py": "data/line37.json",
    "test_geo_js.py": "raw/proj/cz_cuzk_table_-y-x_3_v1710.tif",
    "test_height_styles.py": "data/line37.json",
    "test_idle.py": "data/line23.json",
    "test_mirror_game.py": "data/line17.json",
    "test_perf.py": "data/line17.json",
    "test_review.py": "data/line17.json",
    "test_review_view.py": "data/line37.json",
    "test_touch.py": "data/line17.json",
    "test_cab_view.py": "data/line17.json",
    "test_panel.py": "data/line17.json",
    "test_gamepad.py": "data/line17.json",
    "test_run_picker.py": "data/line37.json",
    "test_run_ride.py": "data/tram.gtfs.zip",
    "test_run_end.py": "data/tram.gtfs.zip",
    "test_city_continue.py": "data/tram.gtfs.zip",
    "test_off_route.py": "data/tram.gtfs.zip",
    "test_skip_wait.py": "data/tram.gtfs.zip",
    "test_welcome.py": "data/tram.gtfs.zip",
    "test_first_rides.py": "data/tram.gtfs.zip",
    "test_city_rules.py": "data/tram.gtfs.zip",
    "test_run_passengers.py": "data/tram.gtfs.zip",
    "test_run_crowd.py": "data/tram.gtfs.zip",
    "test_run_walkers.py": "data/tram.gtfs.zip",
    "test_street_stop.py": "data/tram.gtfs.zip",
    "test_city_inspect.py": "data/tram.gtfs.zip",
    "test_city_frame_rate.py": "data/tram.gtfs.zip",
    "test_city_perf.py": "data/tram.gtfs.zip",
    "test_city_termini.py": "data/tram.gtfs.zip",
    "test_city_give_way.py": "data/tram.gtfs.zip",
    "test_city_watch.py": "data/tram.gtfs.zip",
    "test_city_rest_clear.py": "data/tram.gtfs.zip",
    "test_city_queue.py": "data/tram.gtfs.zip",
    "test_city_fleet.py": "data/tram.gtfs.zip",
    "test_run_turns.py": "data/tram.gtfs.zip",
    "test_terminus_tracks.py": "data/tram.gtfs.zip",
    "test_run_depot.py": "data/tram.gtfs.zip",
    "test_run_passes.py": "data/tram.gtfs.zip",
    "test_run_termini.py": "data/tram.gtfs.zip",
    "test_city_signals.py": "data/city.junctions.json",
    "test_city_core.py": "data/city.plans.json",
    "test_city_track_signs.py": "data/city.limits.json",
}


def imports(path):
    """Top-level module names a file imports."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"), path)
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            out.add(n.module.split(".")[0])
    return out


def third_party(test, read_imports=imports):
    """The non-stdlib modules a test needs, through the tools modules it imports."""
    seen, todo, ext = set(), [test[:-3]], set()
    while todo:
        m = todo.pop()
        if m in seen:
            continue
        seen.add(m)
        for name in read_imports(os.path.join(TOOLS, m + ".py")):
            if os.path.exists(os.path.join(TOOLS, name + ".py")):
                todo.append(name)
            elif name not in sys.stdlib_module_names:
                ext.add(name)
    return ext


def kind_of(test, ext=None):
    """How a test runs: "browser" (it starts one), "-P -E" (it needs the user site packages) or "-I"."""
    ext = third_party(test) if ext is None else ext
    launches = re.search(r"sync_playwright|chromium\.launch", Path(TOOLS, test).read_text(encoding="utf-8"))
    return "browser" if launches else "-P -E" if ext else "-I"


def plan(pattern, only=None):
    patterns = [pattern] if isinstance(pattern, str) else pattern
    tests = sorted(f for f in os.listdir(TOOLS) if re.fullmatch(r"test_\w+\.py", f) and f != "test_all.py")
    read_imports = cache(imports)
    rows = []
    for t in tests:
        if (patterns and not any(p in t for p in patterns)) or (only is not None and t not in only):
            continue
        ext = third_party(t, read_imports)
        rows.append((t, kind_of(t, ext), sorted(ext)))
    return rows


def kill_tree(p):
    """Stops a test and everything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    else:
        import signal
        os.killpg(p.pid, signal.SIGKILL)


def flags(kind):
    """The interpreter's flags for a test of this kind. -X utf8: its output to our pipe is UTF-8, as on CI's Linux; a
    commit title with "ř" stopped test_overview_page.py on a cp1252 pipe (#891). PYTHONIOENCODING can't do it: -I and
    -E ignore the PYTHON* variables."""
    return ["-I", "-X", "utf8"] if kind == "-I" else ["-P", "-E", "-X", "utf8"]


def summary(out):
    """unittest's last lines: 'Ran 12 tests', 'OK (skipped=2)' or 'FAILED (failures=1)'."""
    ran = re.findall(r"^Ran (\d+) tests?", out, re.M)
    end = re.findall(r"^(OK.*|FAILED.*)$", out, re.M)
    return f"{ran[-1]} tests, {end[-1]}" if ran and end else ""


def groups(rows, suite):
    """Partition a full run into separate queue turns. The list view retains discovery order."""
    if suite == "pages":
        yield "functional", [r for r in rows if r[1] == "browser" and r[0] not in TIMINGS]
    if suite in ("functional", "browser"):
        yield "functional", [r for r in rows if r[0] not in TIMINGS]
    if suite in ("timings", "browser"):
        yield "timings", [r for r in rows if r[0] in TIMINGS]
    if suite == "smoke":
        yield "smoke", [r for r in rows if r[0] in SMOKE]
    if suite == "python":
        yield "python", rows


def share_of(group, batch=None):
    """What a group's shared turn takes (None: its turn is not shared): more where one of the batch's files will measure data
    built here (MEASURES)."""
    share = SHARED.get(group)
    needs = [MEASURES[name] for name, _, _ in batch or () if name in MEASURES] if share else []
    if not needs:
        return share
    from data_reference import unpublished
    return {**share, "gb": max([share["gb"], *(gb for data, gb in needs if unpublished(ROOT, data))])}


def turn(group, whole, batch=None, pattern=None):
    """The heavy turn a group's batch runs in. With a page test in it (a browser test; `batch` None: the whole group's),
    alone (#1336), whole or `-k`; without one, the python group's shared turn when whole, none for a `-k` run. Inside
    another job's turn: none of its own, and a page test refused where that turn is a shared one."""
    pages = group != "python" and (batch is None or any(kind == "browser" for _, kind, _ in batch))
    if not whole and not pages:
        return nullcontext()
    sys.path.insert(0, TOOLS)
    import heavy
    from baseline_store import HeavyJob, queued_turns
    if heavy.held():
        parent = int(os.environ[heavy.HELD])
        if pages and any(j["pid"] == parent and j.get("share") for j in queued_turns()):
            raise SystemExit(f"{'timings' if group == 'timings' else 'page tests'} need an exclusive turn (#1336): run "
                             f"test_all.py --{'timings' if group == 'timings' else 'browser'}{f' -k {pattern}' if pattern else ''} "
                             "by itself, not inside a shared heavy job")
        return nullcontext()
    if not whole:
        # (a `-k` run's page tests: their own kind in the history, kind_of(argv); with --browser a kind of DAY_KINDS,
        # by day whatever its time, as the full run's; by day it waits for every job running or queued before it)
        n = sum(kind == "browser" for _, kind, _ in batch)
        # The ground comparison loads all five lines in one file (266 s on the city tiles, #1385).
        seconds = sum(300 if name == "test_ground_at.py" else PAGE_TEST for name, _, _ in batch)
        return HeavyJob(f"test_all -k {pattern} ({n} page test{'s' if n != 1 else ''})", expect=min(EXPECT[group], seconds))
    # Keep the existing daytime exception for the full functional browser run (#1019).
    kind = {"python": "test_all.py", "functional": "test_all.py --browser --functional",
            "smoke": "test_all.py --smoke", "timings": "test_all.py --timings"}[group]
    return HeavyJob(f"test_all {group}", share=share_of(group, batch), expect=EXPECT[group], kind=kind)


# These short modes are followed by the full test when proving the change (#1385).
FOCUSED = {
    "test_people.py": ["--synthetic"],
    "test_ground_mesh.py": ["--synthetic"],
    "test_run_passengers.py": ["--transfer"],
    "test_city_signals.py": ["CitySignals.test_1_module", "CitySignals.test_1b_reference_heads"],
    "test_touch.py": ["--phone"],
}


def test_args(name, group, quick):
    if group == "smoke":
        return SMOKE[name]
    # This file's CLI runs only its synthetic rules unless asked to load the page (#1385).
    if group == "functional" and name == "test_ground_at.py":
        return ["--browser"]
    return FOCUSED.get(name, []) if quick else []


def without_lines(selected):
    """(the groups without the smoke drives whose line file is not here, [(those tests, why)])."""
    left = [(r[0], f"needs {SMOKE_LINE[r[0]]}") for group, batch in selected if group == "smoke" for r in batch
            if r[0] in SMOKE_LINE and not os.path.isfile(os.path.join(ROOT, SMOKE_LINE[r[0]]))]
    names = {name for name, _ in left}
    return [(group, [r for r in batch if group != "smoke" or r[0] not in names]) for group, batch in selected], left


def skip_notice(out):
    """Some page scripts print their own skips instead of unittest's skipped=N."""
    return next((line.strip()[:500] for line in out.splitlines()
                 if re.search(r"\bskipped=[1-9]|\((?:part \d+ )?skipped[): ]|^\s*skip(?:ped)?\s*:", line, re.I)), "")


# Only overlap suites whose fixture files and subprocesses are independent. In particular,
# test_baseline_store and test_heavy exercise the queue and stay serial (#1385).
INDEPENDENT = ("test_ground_mesh.py", "test_rebuild.py", "test_line_heights.py", "test_deploy.py")

# Opt-in pilot (#1441). Separate processes, private browsers and ephemeral ports. Start long drives
# first. Unknown files, frame-rate checks, screenshots and tests of the queue itself stay serial.
PAGE_PAIRS = tuple(f"test_{name}.py" for name in """
    run_depot ground_at speed_switches run_passengers run_turns fleet
    bed_surface_page run_walkers run_passes run_end run_ride run_termini run_crowd run_picker
    city_fleet city_give_way city_lists city_queue city_rest_clear city_ride_traffic city_rules
    city_termini city_trams crossing_check day_routes edge_limits edge_lists_js
    far_ground features_page follow footways giveway graph_route ground_tiles gtfs_runs_js
    height_styles junction lanes line_junctions lint_decks network_layer
    off_route passengers pedestrian_crossings people placement_along placement_page
    road_heights route_direction route_match route_ride stop_signs surfaces_check switch_blocked
    terminus_tracks tile_network_page tile_shelters track_height_profile traffic_scenes tram_cycles walkers wire_build
""".split())


def lanes(rows, group, jobs):
    """Keep Python and browser workers separate. Drain each pool before starting other files."""
    if jobs == 2 and group in ("python", "functional"):
        paired = [r for r in rows if r[1] != "browser" and r[0] in INDEPENDENT]
        if len(paired) > 1:
            yield sorted(paired, key=lambda r: INDEPENDENT.index(r[0])), 2
            rows = [r for r in rows if r not in paired]
        if group == "functional":
            pages = [r for r in rows if r[1] == "browser" and r[0] in PAGE_PAIRS]
            if len(pages) > 1:
                yield sorted(pages, key=lambda r: PAGE_PAIRS.index(r[0])), 2
                rows = [r for r in rows if r not in pages]
    if rows:
        yield rows, 1


def worker_count(job, rows, group, jobs):
    # A nested invocation does not own its parent's reservation.
    if not job or not any(width == 2 for _, width in lanes(rows, group, jobs)):
        return 1
    from sysinfo import available_gb
    room = job.room()
    free = available_gb() or 0
    pages = any(width == 2 and batch[0][1] == "browser" for batch, width in lanes(rows, group, jobs))
    if pages:
        if job.share is not None or free < 20 or room["gb"] < 16 or room["cores"] < 4:
            print("Keeping one worker: two pages need an exclusive turn, four cores and 16 GB beyond the reserve")
            return 1
        print("Two workers for independent files inside this exclusive turn", flush=True)
        return 2
    if free < 8 or room["gb"] < 6 or room["cores"] < 2:
        print("Keeping one Python worker: need two cores and 6 GB beyond the reserve")
        return 1
    job.claim(gb=max(6, share_of("python", rows)["gb"]), cores=2)
    print("Two Python workers for independent suites", flush=True)
    return 2


def collect(p, timeout):
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out
    except subprocess.TimeoutExpired:
        kill_tree(p)
        out, _ = p.communicate()
        return "timeout", (out or "") + f"\n(timed out after {timeout} s)"


def page_profile(output):
    """Only collect complete measurements. A killed child need not have printed its final line."""
    for line in reversed(output.splitlines()):
        if line.startswith("PAGE_PROFILE "):
            try:
                return json.loads(line.removeprefix("PAGE_PROFILE "))
            except ValueError:
                return None


def report_slow_pages(tests):
    slow = sorted(((r["seconds"], name) for name, r in tests.items()
                   if "page_budget" in r and r.get("seconds", 0) > r["page_budget"]), reverse=True)
    if slow:
        print(f"Over browser budget ({PAGE_BUDGET} s per file):")
        for seconds, name in slow:
            print(f"  {seconds:7.1f} s  {name}")


def run(rows, group, timeout, journal, quick=False, jobs=1, profile=False):
    failed, skipped, t0 = [], [], time.monotonic()

    def start(row):
        t, kind, _ext = row
        if kind == "browser" and group == "python":
            skipped.append((t, "browser test (--browser)"))
            journal.update(t, "omitted", reason=skipped[-1][1])
            return None
        need = NEEDS.get(t)
        if need and not os.path.exists(os.path.join(ROOT, need)):
            skipped.append((t, f"needs {need} (python -I tools/snapshot.py {'fetch' if need.startswith('raw/') else 'data-fetch'})"))
            journal.update(t, "skipped", reason=skipped[-1][1])
            return None
        t1 = time.monotonic()
        args = test_args(t, group, quick)
        command = [sys.executable, *flags(kind), os.path.join(TOOLS, t), *args]
        if profile and kind == "browser" and group == "functional":
            command.insert(1 + len(flags(kind)), os.path.join(TOOLS, "page_profile.py"))
        journal.update(t, "running", command=command, group=group, timeout=timeout)
        # (its own process group: on a timeout the servers and browsers it started go with it)
        p = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             # (a test that runs a heavy tool's main does not queue behind the real jobs, #280)
                             env={**os.environ, "TRAM_HEAVY_NOWAIT": "1"},
                             start_new_session=os.name != "nt",
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
        return t, kind, t1, command, p

    def report(info, outcome):
        t, kind, t1, command, _ = info
        code, out = outcome
        ok = code == 0
        status = "passed" if ok else "timeout" if code == "timeout" or "Timeout (" in out else "failed"
        if not ok and re.search(r"net::ERR_CONNECTION_REFUSED|ConnectionAbortedError|TargetClosedError", out):
            status = "infrastructure"
        notice = skip_notice(out)
        extra = {}
        if kind == "browser":
            extra["page_budget"] = PAGE_BUDGET
            if profile and (phases := page_profile(out)):
                extra["page_profile"] = phases
        journal.update(t, status, seconds=round(time.monotonic() - t1, 3), exit=code, summary=summary(out), **extra,
                       skips=bool(notice), reason=notice, output="" if ok else out)
        if ok and notice and "skipped=" not in notice:
            skipped.append((t, notice))
            journal.update(t, "skipped")
            return
        print(f"{'ok  ' if ok else 'FAIL'} {t:40} {kind:8} {time.monotonic() - t1:6.1f} s  {summary(out)}", flush=True)
        if not ok:
            failed.append(t)
            print("     reproduce:", subprocess.list2cmdline(command))
            print("\n".join("     " + ln for ln in out.strip().splitlines()[-25:]), flush=True)

    for batch, width in lanes(rows, group, jobs):
        # The main thread owns every child and the atomic journal. Only pipe reads and timeouts overlap.
        if width == 1:
            for row in batch:
                if info := start(row):
                    try:
                        report(info, collect(info[-1], timeout))
                    except KeyboardInterrupt:
                        kill_tree(info[-1])
                        info[-1].communicate()
                        journal.update(info[0], "interrupted")
                        raise
            continue
        active = {}
        with ThreadPoolExecutor(width) as pool:
            try:
                pending = iter(batch)
                while True:
                    while len(active) < width and (row := next(pending, None)):
                        if info := start(row):
                            active[pool.submit(collect, info[-1], timeout)] = info
                    if not active:
                        break
                    done, _ = wait(active, timeout=1, return_when=FIRST_COMPLETED)
                    for future in done:
                        outcome = future.result()
                        report(active.pop(future), outcome)
            except BaseException:
                for t, _, _, _, p in active.values():
                    if p.poll() is None:
                        kill_tree(p)
                    journal.update(t, "interrupted")
                raise
    return failed, skipped, time.monotonic() - t0


def totals(passed, failed, skipped, elapsed):
    return f"{passed} passed, {failed} failed, {skipped} skipped in {elapsed:.0f} s"


def full_browser(timeout, recovery=None, jobs=1, profile=False):
    """Each queue turn gets its own PID, watchdog, and process-tree resource record."""
    counts = [0, 0, 0, 0]
    missing = []
    rc = 0
    for group in ("functional", "timings"):
        command = [sys.executable, "-I", __file__, f"--{group}", "--timeout", str(timeout)]
        if jobs == 2 and group == "functional":
            command.extend(["--jobs", "2"])
        if profile and group == "functional":
            command.append("--profile-pages")
        if recovery:
            command.append("--" + recovery)
        completed = None
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace") as child:
            for line in child.stdout:
                match = re.fullmatch(r"(\d+) passed, (\d+) failed, (\d+) skipped in (\d+) s\n?", line)
                if match:
                    completed = [int(n) for n in match.groups()]
                print(line, end="", flush=True)
            phase_rc = child.wait()
            rc = rc or phase_rc
        if completed is None:
            missing.append(group)
            print(f"{group} ended without a summary", flush=True)
            rc = rc or 1
        else:
            counts = [n + m for n, m in zip(counts, completed)]
    if recovery == "failed":
        print("PARTIAL: previously failed or interrupted files only")
    if missing:
        print(f"INCOMPLETE: missing {', '.join(missing)}. Completed phases only: {totals(*counts)}")
    else:
        print(totals(*counts))
    return rc


def main(argv=None):
    started = time.monotonic()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    modes = ap.add_mutually_exclusive_group()
    for mode, help_text in (("browser", "run the entire matrix in separate functional and timing turns"),
                            ("functional", "run the entire matrix except timings"),
                            ("pages", "only functional page tests"),
                            ("quick", "first checks for this diff, with remaining proof listed"),
                            ("smoke", "start and drive the line and city games"),
                            ("timings", "run only timing-sensitive browser checks")):
        modes.add_argument(f"--{mode}", const=mode, action="store_const", dest="suite", help=help_text)
    ap.set_defaults(suite="python")
    ap.add_argument("-k", dest="patterns", action="append", default=[], help="filename substring, repeat for a union")
    ap.add_argument("--jobs", type=int, choices=(1, 2), default=1,
                    help="allow two independent files at once, including selected functional page tests (default 1)")
    ap.add_argument("--list", action="store_true", help="show the plan and stop")
    ap.add_argument("--base", default="origin/main", help="diff base for --quick")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per test (default 900)")
    ap.add_argument("--slowest", type=int, metavar="N", help="show the N slowest recent test files")
    ap.add_argument("--profile-pages", action="store_true",
                    help="record Playwright phase and call-site times in the journal for a fresh functional run")
    recovery = ap.add_mutually_exclusive_group()
    for mode, help_text in (("resume", "reuse exact passes with verified inputs"),
                            ("fresh", "force fresh execution (default)"),
                            ("failed", "partial rerun of previous failures in this scope")):
        recovery.add_argument(f"--{mode}", dest="recovery", action="store_const", const=mode, help=help_text)
    recovery.add_argument("--no-cache", dest="recovery", action="store_const", const="uncached",
                          help="with --quick or -k, run without hashing inputs or reusing results in either direction")
    a = ap.parse_args(argv)
    if a.profile_pages and (a.suite not in ("browser", "functional", "pages") or a.recovery not in (None, "fresh")):
        ap.error("--profile-pages requires a fresh --browser, --functional or --pages run")
    uncached = a.recovery == "uncached"
    if uncached and a.suite != "quick" and not a.patterns:
        ap.error("--no-cache requires --quick or -k")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.slowest is not None:
        if a.slowest <= 0:
            ap.error("--slowest needs a positive count")
        for (name, args), seconds in sorted(check_runs.durations().items(), key=lambda x: -x[1])[:a.slowest]:
            print(f"{seconds:7.1f} s  {name} {' '.join(args)}")
        return 0
    if a.suite == "browser" and not a.patterns and not a.list:
        return full_browser(a.timeout, a.recovery, a.jobs, a.profile_pages)
    only = SMOKE if a.suite == "smoke" else TIMINGS if a.suite == "timings" else None
    quick = a.suite == "quick"
    if quick:
        import tiers
        if a.patterns:
            ap.error("--quick selects its own files. Use -k with a suite instead")
        try:
            choice = tiers.quick_plan(tiers.changed(a.base, strict=True), base=a.base)
        except ValueError as exc:
            ap.error(str(exc))
        only = set(choice["tests"])
        if choice["smoke"]:
            only.update(SMOKE)
        for why in choice["reasons"]:
            print(why)
        remaining = list(choice["remaining"])
        # The required Python suite already includes the full ground mesh audit.
        if not choice["full"]:
            full_pages = sorted(only.intersection(FOCUSED) - {"test_ground_mesh.py"})
            if full_pages:
                remaining.append("python -I tools/test_all.py --browser" + "".join(f" -k {t}" for t in full_pages))
        for cmd in remaining:
            print("Still required:", cmd)
    rows = plan(a.patterns, only)
    if a.patterns:
        for pattern in a.patterns:
            if not any(pattern in name for name, *_ in rows):
                ap.error(f"no test matched {pattern!r}")
    if quick:
        # Smoke before deeper checks. A file selected in full already covers its smoke case.
        smoke = [r for r in rows if r[0] not in choice["tests"]]
        focused = [r for r in rows if r[0] in choice["tests"]]
        selected = [("smoke", smoke), ("python", [r for r in focused if r[1] != "browser"]),
                    ("functional", [r for r in focused if r[1] == "browser" and r[0] not in TIMINGS]),
                    ("timings", [r for r in focused if r[0] in TIMINGS])]
    else:
        selected = list(groups(rows, a.suite))
    scope = [a.suite, sorted(set(a.patterns)), a.base if quick else None]
    if a.profile_pages:
        scope.append("profile-pages")
    partial = a.recovery == "failed"
    if partial:
        try:
            retry = check_runs.failures(scope)
        except ValueError as exc:
            ap.error(str(exc))
        print("PARTIAL: previously failed or interrupted files only")
        selected = [(g, [r for r in batch if r[0] in retry]) for g, batch in selected]
    selected, no_line = without_lines(selected)
    cases = {name: [*flags(kind), *test_args(name, group, quick)] for group, batch in selected for name, kind, _ in batch}
    if a.profile_pages:
        for group, batch in selected:
            for name, kind, _ in batch:
                if group == "functional" and kind == "browser":
                    cases[name].append("--profile-pages")
    if a.list or quick:
        times = check_runs.durations()
        known = [times[(name, tuple(args))] for name, args in cases.items() if (name, tuple(args)) in times]
        print(f"Recorded test time {sum(known):.1f} s for {len(known)}/{len(cases)} files, excludes queue wait")
    if a.list:
        for group, batch in selected:
            for t, kind, ext in batch:
                need = NEEDS.get(t)
                print(f"{t:40} {kind:8} {', '.join(ext) or '-'}{'  (needs ' + need + ')' if need else ''}",
                      *test_args(t, group, quick))
        return 0
    if not cases:
        print("No selected tests. No verification performed.")
        if partial:
            print(totals(0, 0, 0, 0))
        return 0
    if any(group == "smoke" and batch for group, batch in selected):
        missing = [file for file in SMOKE_NEEDS if not os.path.isfile(os.path.join(ROOT, file))]
        if missing:
            ap.error(f"smoke needs {', '.join(missing)} (python -I tools/snapshot.py data-fetch)")
    scan = time.monotonic()
    if uncached:
        print("Edit only: no input byte hashes. These results cannot be reused.", flush=True)
    else:
        print("Fingerprinting checkout, built data and raw inputs…", flush=True)
    key, info = check_runs.inputs(timeout=a.timeout, uncached=uncached)
    ready = time.monotonic()
    journal = check_runs.Journal(scope, cases, key, info, partial)
    journal.data["setup"] = {"selection": round(scan - started, 3), "inputs": round(ready - scan, 3)}
    print(f"Selection {scan - started:.1f} s, inputs {ready - scan:.1f} s", flush=True)
    print(f"Test report: {journal.path}", flush=True)
    passed, failed, skipped, elapsed = 0, [], list(no_line), 0.0
    for group, batch in selected:
        if not batch:
            continue
        wait = time.monotonic()
        pattern = ",".join(a.patterns) or ("quick" if quick else "failed")
        whole = not (a.patterns or partial or quick) or (quick and group == "python")
        parallel = a.jobs == 2 and not any(r[1] == "browser" for r in batch) and any(
            width == 2 for _, width in lanes(batch, group, a.jobs))
        with turn(group, whole or parallel, batch, pattern) as job:
            journal.data["queue"][group] = round(time.monotonic() - wait, 3)
            journal.check_checkout()
            # Verify Chromium only inside its exclusive turn. Never warm up a timing check.
            pages = {name for name, kind, _ in batch if kind == "browser" and group not in ("python", "timings")}
            browser = check_runs.browser_identity() if pages and not uncached else None
            reuse = {}
            if a.recovery == "resume":
                reuse = check_runs.reusable(key, cases, ignore=journal.data["id"], pages=pages, browser=browser)
            fresh = []
            for row in batch:
                name, kind, _ = row
                if name in pages:
                    journal.data["tests"][name]["browser"] = browser
                if name in reuse and name not in TIMINGS and (kind != "browser" or name in pages):
                    print(f"reuse {name} from {reuse[name]}")
                    journal.update(name, "passed", source=reuse[name], exit=0, skips=False)
                    passed += 1
                else:
                    fresh.append(row)
            width = worker_count(job, fresh, group, a.jobs)
            journal.data.setdefault("workers", {})[group] = width
            errors, omitted, wall = run(fresh, group, a.timeout, journal, quick, width, a.profile_pages)
            journal.check_checkout()
            if job:
                job.rc = int(bool(errors))
        passed += len(fresh) - len(errors) - len(omitted)
        failed.extend(errors)
        skipped.extend(omitted)
        elapsed += wall
    for t, why in skipped:
        print(f"skip {t:40} {why}")
    wall = time.monotonic() - started
    journal.data["wall"] = round(wall, 3)
    journal.finish()
    print(f"Elapsed {wall:.1f} s including setup and {sum(journal.data['queue'].values()):.1f} s in queue")
    incomplete = [name for name, result in journal.data["tests"].items()
                  if result.get("status") == "passed" and result.get("skips")]
    if incomplete:
        print("Files containing skipped cases (no reuse): " + ", ".join(incomplete))
    report_slow_pages(journal.data["tests"])
    print(totals(passed, len(failed), len(skipped), elapsed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
