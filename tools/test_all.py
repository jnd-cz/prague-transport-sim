# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run the tools' tests: every tools/test_*.py, each in its own process, the way it must run.

    python -I tools/test_all.py                  # the tests without a browser (CI runs these)
    python -I tools/test_all.py --smoke          # start and drive the line and city games
    python -I tools/test_all.py --browser        # full matrix, with a separate turn for timings
    python -I tools/test_all.py --functional     # full matrix except timings
    python -I tools/test_all.py --timings        # only checks that measure real time
    python -I tools/test_all.py -k track --list  # only names containing "track"; show the plan

Each test runs with `-I` when everything it imports is in the standard library or in tools/, else with
`-P -E` (numpy, shapely, pyproj, pyosmium, Pillow live in the user site packages; AGENTS.md), either in UTF-8
mode. A test that starts a browser itself is a browser test. A test whose data is not in this checkout (NEEDS
below) is skipped and says what it needs. Exit code 1 when a test fails.
"""
import argparse
import ast
from contextlib import nullcontext
from functools import cache
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")

# Measured on the development PC (#1233). The browser group runs one file at a time. A run with a page test in it takes
# an exclusive turn, whole or `-k` (#1336, the user: page tests failed or timed out beside a compare or a rebuild, and
# passed alone): only the tests without a browser share the machine.
SHARED = {"python": {"gb": 3, "cores": 2}}
EXPECT = {"python": 540, "functional": 2700, "smoke": 60, "timings": 180}
PAGE_TEST = 120  # (s a page test is expected to take in a `-k` run's turn: most take 20-60 s, test_run_passes 200-300 s)
TIMINGS = {"test_idle.py", "test_perf.py", "test_city_perf.py"}
SMOKE = {"test_frame_rate.py": ["FrameRate.test_cars_drawn_between_the_steps_at_60_fps"], "test_free_ride.py": []}
SMOKE_NEEDS = ("data/line37.json", "data/tiles.json", "data/city.routes.json", "data/city.placement.json")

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
    "test_city_rules.py": "data/tram.gtfs.zip",
    "test_run_passengers.py": "data/tram.gtfs.zip",
    "test_run_crowd.py": "data/tram.gtfs.zip",
    "test_run_walkers.py": "data/tram.gtfs.zip",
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
    "test_run_depot.py": "data/tram.gtfs.zip",
    "test_run_passes.py": "data/tram.gtfs.zip",
    "test_run_termini.py": "data/tram.gtfs.zip",
    "test_city_signals.py": "data/city.junctions.json",
    "test_city_track_signs.py": "data/city.limits.json",
}


def imports(path):
    """Top-level module names a file imports."""
    tree = ast.parse(open(path, encoding="utf-8").read(), path)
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
    launches = re.search(r"sync_playwright|chromium\.launch", open(os.path.join(TOOLS, test), encoding="utf-8").read())
    return "browser" if launches else "-P -E" if ext else "-I"


def plan(pattern, only=None):
    tests = sorted(f for f in os.listdir(TOOLS) if re.fullmatch(r"test_\w+\.py", f) and f != "test_all.py")
    read_imports = cache(imports)
    rows = []
    for t in tests:
        if (pattern and pattern not in t) or (only is not None and t not in only):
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
    if suite in ("functional", "browser"):
        yield "functional", [r for r in rows if r[0] not in TIMINGS]
    if suite in ("timings", "browser"):
        yield "timings", [r for r in rows if r[0] in TIMINGS]
    if suite == "smoke":
        yield "smoke", [r for r in rows if r[0] in SMOKE]
    if suite == "python":
        yield "python", rows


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
        return HeavyJob(f"test_all -k {pattern} ({n} page test{'s' if n != 1 else ''})", expect=min(EXPECT[group], PAGE_TEST * len(batch)))
    # Keep the existing daytime exception for the full functional browser run (#1019).
    kind = {"python": "test_all.py", "functional": "test_all.py --browser --functional",
            "smoke": "test_all.py --smoke", "timings": "test_all.py --timings"}[group]
    return HeavyJob(f"test_all {group}", share=SHARED.get(group), expect=EXPECT[group], kind=kind)


def run(rows, group, timeout):
    failed, skipped, t0 = [], [], time.monotonic()
    for t, kind, _ext in rows:
        if kind == "browser" and group == "python":
            skipped.append((t, "browser test (--browser)"))
            continue
        need = NEEDS.get(t)
        if need and not os.path.exists(os.path.join(ROOT, need)):
            skipped.append((t, f"needs {need} (python -I tools/snapshot.py {'fetch' if need.startswith('raw/') else 'data-fetch'})"))
            continue
        t1 = time.monotonic()
        args = SMOKE[t] if group == "smoke" else []
        # (its own process group: on a timeout the servers and browsers it started go with it)
        p = subprocess.Popen([sys.executable, *flags(kind), os.path.join(TOOLS, t), *args], cwd=ROOT, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             # (a test that runs a heavy tool's main does not queue behind the real jobs, #280)
                             env={**os.environ, "TRAM_HEAVY_NOWAIT": "1"},
                             start_new_session=os.name != "nt",
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
        try:
            out, _ = p.communicate(timeout=timeout)
            code = p.returncode
        except subprocess.TimeoutExpired:
            kill_tree(p)
            out, _ = p.communicate()
            code, out = "timeout", (out or "") + f"\n(timed out after {timeout} s)"
        ok = code == 0
        print(f"{'ok  ' if ok else 'FAIL'} {t:40} {kind:8} {time.monotonic() - t1:6.1f} s  {summary(out)}", flush=True)
        if not ok:
            failed.append(t)
            print("\n".join("     " + ln for ln in out.strip().splitlines()[-25:]), flush=True)
    return failed, skipped, time.monotonic() - t0


def totals(passed, failed, skipped, elapsed):
    return f"{passed} passed, {failed} failed, {skipped} skipped in {elapsed:.0f} s"


def full_browser(timeout):
    """Each queue turn gets its own PID, watchdog, and process-tree resource record."""
    counts = [0, 0, 0, 0]
    missing = []
    rc = 0
    for group in ("functional", "timings"):
        command = [sys.executable, "-I", __file__, f"--{group}", "--timeout", str(timeout)]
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
    if missing:
        print(f"INCOMPLETE: missing {', '.join(missing)}. Completed phases only: {totals(*counts)}")
    else:
        print(totals(*counts))
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    modes = ap.add_mutually_exclusive_group()
    for mode, help_text in (("browser", "run the entire matrix in separate functional and timing turns"),
                            ("functional", "run the entire matrix except timings"),
                            ("smoke", "start and drive the line and city games"),
                            ("timings", "run only timing-sensitive browser checks")):
        modes.add_argument(f"--{mode}", const=mode, action="store_const", dest="suite", help=help_text)
    ap.set_defaults(suite="python")
    ap.add_argument("-k", dest="pattern", help="only tests whose file name contains this")
    ap.add_argument("--list", action="store_true", help="show what would run, how, and stop")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per test (default 900)")
    a = ap.parse_args()
    # (a failed test's last lines go out as they are: a Czech letter on a cp1252 pipe ended the old runner)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.suite == "browser" and not a.pattern and not a.list:
        return full_browser(a.timeout)
    only = SMOKE if a.suite == "smoke" else TIMINGS if a.suite == "timings" else None
    rows = plan(a.pattern, only)
    selected = list(groups(rows, a.suite))
    if a.list:
        names = {t for _, batch in selected for t, _, _ in batch}
        for t, kind, ext in rows:
            if t not in names:
                continue
            need = NEEDS.get(t)
            print(f"{t:40} {kind:8} {', '.join(ext) or '-'}{f'  (needs {need})' if need else ''}")
        return 0
    if a.suite == "smoke":
        missing = [file for file in SMOKE_NEEDS if not os.path.isfile(os.path.join(ROOT, file))]
        if missing:
            ap.error(f"smoke needs {', '.join(missing)} (python -I tools/snapshot.py data-fetch)")
    passed, failed, skipped, elapsed = 0, [], [], 0.0
    for group, batch in selected:
        if not batch:
            continue
        with turn(group, not a.pattern, batch, a.pattern) as job:
            errors, omitted, wall = run(batch, group, a.timeout)
            if job:
                job.rc = int(bool(errors))
        passed += len(batch) - len(errors) - len(omitted)
        failed.extend(errors)
        skipped.extend(omitted)
        elapsed += wall
    for t, why in skipped:
        print(f"skip {t:40} {why}")
    print(totals(passed, len(failed), len(skipped), elapsed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
