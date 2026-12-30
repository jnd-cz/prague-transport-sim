# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/drawcost.py: the bench's three places are in the day's timetable, its frames hold the same steps whatever they
take, their groups add up to them, and the layers are put back as they were (headless, a second or two each).

Usage: python -P -E tools/test_drawcost.py

Needs the city's files in data/ (python -I tools/snapshot.py data-fetch); skips without them. This checks the bench,
not the times. (A browser test: drawcost.measure launches Chromium through sync_playwright.)
"""
import faulthandler
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drawcost import GROUPS, NEEDS, PLACES, ROOT, compare, details, measure, table  # noqa: E402


def main():
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900, exit=True)  # the whole test: page.evaluate has no time limit
    rows = measure(["ref"], hz=30, seconds=2, size=(1280, 720), layers=True, rounds=1, moving=False)
    rows += measure([p for p in PLACES if p != "ref"], hz=30, seconds=1, size=(1280, 720), moving=False)
    faulthandler.cancel_dump_traceback_later()
    fails = []
    for r in rows:
        if r["errors"] or not r["calls"] or not r["triangles"] or not r["rearCalls"]:
            fails.append(f"{r['place']}: {r['calls']} / {r['rearCalls']} calls, {r['triangles']} triangles, errors {r['errors']}")
        total = sum(r["groups"][k]["mean"] for k in GROUPS)
        if abs(total - r["own"]["mean"]) > 0.1 + 0.02 * r["own"]["mean"]:
            fails.append(f"{r['place']}: the groups add up to {total:.2f} ms of {r['own']['mean']} ms")
        if not r["own"]["p50"] <= r["own"]["p95"] <= r["own"]["p99"] <= r["own"]["max"] or r["noSim"]["mean"] >= r["own"]["mean"]:
            fails.append(f"{r['place']}: {r['own']}, without the simulation {r['noSim']}")
    if [r["frames"] for r in rows] != [60] + [30] * (len(rows) - 1):
        fails.append(f"frames: {[r['frames'] for r in rows]}")
    layers = rows[0]["layers"]
    for name in ("timetable trams", "our tram", "ground tiles", "far ground"):
        if name not in layers["layers"]:
            fails.append(f"no layer '{name}': {sorted(layers['layers'])}")
    trams = layers["layers"].get("timetable trams", {})
    if not 0 < trams.get("calls", 0) < layers["all"]["calls"]:
        fails.append(f"the timetable trams' calls: {trams.get('calls')} of {layers['all']['calls']}")
    text = "\n".join([table(rows), details(rows), compare(rows, rows)])
    if "| ref, low, 1 x |" not in text or "timetable trams" not in text:
        fails.append("the printed tables name the place and the layers")
    if fails:
        print("\n".join(fails))
        sys.exit(1)
    print(f"drawcost: {len(rows)} places measured, {len(layers['layers'])} layers of {layers['all']['calls']:.0f} calls at the first: pass")


if __name__ == "__main__":
    main()
