# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/cityframe.py: the bench runs on the city's page and reports what it measured (headless, a second each): the
free ride standing among the timetable's trams and a run on the autopilot, the frame's own time split into its parts.

Usage: python -P -E tools/test_cityframe.py

Needs the city's files in data/ (python -I tools/snapshot.py data-fetch); skips without them. Headless: this checks
the bench, not the times. (A browser test: cityframe.measure launches Chromium through sync_playwright.)
"""
import faulthandler
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cityframe import NEEDS, ROOT, measure, parts, slowest, table  # noqa: E402


def main():
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900, exit=True)  # the whole test: page.evaluate has no time limit
    # (the built-in car, whose small parts go by their size on screen; since #1202 the timetable's trams wear the menu's model)
    rows = measure(["free", ("run", "17")], frames=40, seconds=20, warm=10, headless=True, vehicle="t3simple")
    faulthandler.cancel_dump_traceback_later()
    fails = []
    free, run = rows
    for r in rows:
        if not 1 <= r["frames"] <= 40 or r["errors"]:
            fails.append(f"{r['case']}: {r['frames']} frames, errors {r['errors']}")
        if not r["calls"] or not r["triangles"] or r["shown"] > r["meshes"] or r["meshes"] > r["nodes"]:
            fails.append(f"{r['case']}: what a frame draws: {r['calls']} calls, {r['triangles']} triangles, {r['nodes']} / {r['meshes']} / {r['shown']}")
        # the parts are the frame's own time, split: they add up to it, and the page's own (src/cityDrive.js, #1225) are among
        # them: the main draw and the timetable's trams' steps
        total = sum(r["parts"].values())
        if abs(total - r["ownMean"]) > 0.05 + 0.02 * r["ownMean"] or r["parts"].get("draw", 0) <= 0 or r["parts"].get("trams", 0) <= 0:
            fails.append(f"{r['case']}: the parts add up to {total:.2f} ms of {r['ownMean']} ms: {r['parts']}")
        if r["drawn"] != [1280, 720]:
            fails.append(f"{r['case']}: drawn at {r['drawn']}")
    if free["vehicle"] != "t3simple":
        fails.append(f"the free ride's vehicle {free['vehicle']}, not the one asked: t3simple")
    if free["pilot"] or free["run"] or free["drove"] != 0 or not free["trams"] or not free["trams"]["near"]:
        fails.append(f"the free ride stands among the timetable's trams: {free['drove']} m, {free['trams']}")
    # the trams' small parts go by their size on screen (src/t3simple.js detailSimple): each near one has its level,
    # and the ones past the plates' range show fewer meshes than they have
    d, m = free["trams"]["detail"], free["trams"]["meshes"]
    if d["none"] or d["0"] + d["1"] + d["2"] != free["trams"]["near"] or not (d["0"] + d["1"]) or not 0 < m["shown"] < m["all"]:
        fails.append(f"the near trams' detail levels: {d}, meshes {m}")
    if not (run["pilot"] and run["run"] and run["speed"] > 0.4):
        fails.append(f"the run is driven by the autopilot from where it moves: pilot {run['pilot']}, on a run {run['run']}, {run['speed']} m/s")
    text = "\n".join([table(rows), parts(rows), slowest(rows)])
    if "free ride, standing" not in text or "run, line 17" not in text or "**own time**" not in text:
        fails.append("the printed tables name both cases and the own time")
    if fails:
        print("\n".join(fails))
        sys.exit(1)
    print(f"cityframe: both cases measured ({free['frames']} and {run['frames']} frames; {free['calls']} and {run['calls']} draw calls): pass")


if __name__ == "__main__":
    main()
