# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whole shifts on the city's page (#1017): a vehicle's day of the timetable, from its depot to its depot, driven by the
autopilot trip after trip round the termini's loops, among the timetable's trams alone (no cars, no walkers).

    python -I tools/heavy.py --expect 2h "#1017 shifts" -- python -P -E tools/city_shifts.py --date 2026-12-18 \\
        --runs 31/10,26/18,13/7 --timetables DIR --jobs 4 --out reports/1017/shifts
    python -P -E tools/city_shifts.py --runs 1/5              # a run of the pinned feed's first day
    python -P -E tools/city_shifts.py --runs 31/10:4-6,20/8:4   # trips 4 to 6 of one, the 4th of another

--timetables DIR: a copy of the host's timetables/ (index.json, the pack's two .ttp files; docs/deployment.md, Timetable
archive), given to the page as the host gives it, for a day the pinned feed does not have. The page is driven by
tools/bench/city_shift.js, which says what is counted and where a drive begins again; a run whose vehicle goes into a
depot and out again later is one shift per vehicle (31/10, then 31/10.2). One JSON a shift in --out, and the table.

Exit 1: a trip not driven, a tram driven into or derailed, a head passed at stop, a stop missed, our tram stuck, two
trams one inside another, conflicting groups open together, or trams waiting for each other in a circle. Deviations from the timetable and waits are listed only.
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
TTP = re.compile(r"^[\w.-]+$")
SPEC = re.compile(r"^(\d+/\d+)(?:\.(\d+))?(?::(\d+)(?:-(\d+))?)?$")


def parse(spec):
    """'31/10.2:4-6' -> (run, its vehicle's index, the trips done before the drive, the last one driven or None)."""
    m = SPEC.match(spec)
    if not m or (m[3] and int(m[3]) < 1) or (m[4] and int(m[4]) < int(m[3])):
        raise ValueError(f"{spec}: a run as 31/10, its second vehicle 31/10.2, its trips 31/10:4 or 31/10:4-6")
    first = int(m[3]) - 1 if m[3] else 0
    return m[1], int(m[2] or 1) - 1, first, int(m[4]) if m[4] else first + 1 if m[3] else None


def drive(url, spec, date, seed, timetables, out, timeout):
    """One shift in a page of its own: its result (or {"error"}), written to out/<spec>.json."""
    from playwright.sync_api import sync_playwright
    import gpu
    run, vehicle, first, last = parse(spec)
    name = re.sub(r"[/:]", "-", spec)
    log = open(os.path.join(out, f"{name}.log"), "w", encoding="utf-8", newline="\n")
    r, t0 = None, time.monotonic()
    with sync_playwright() as pw:
        browser, _ = gpu.launch(pw, quiet=True)
        page = browser.new_page(viewport={"width": 640, "height": 360})
        page.add_init_script("window.headlessDraw = false")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type in ("warning", "error", "log") and print(f"{time.monotonic() - t0:7.0f} {m.type}: {m.text[:400]}", file=log, flush=True))

        def given(route):
            f = route.request.url.split("/timetables/")[1].split("?")[0]
            path = os.path.join(timetables or "", f)
            if timetables and TTP.match(f) and os.path.isfile(path):
                return route.fulfill(path=path)
            return route.fulfill(status=404)
        page.route("**/timetables/*", given)
        try:
            page.goto(f"{url}/index.html?line=city", timeout=120_000)
            page.wait_for_function("() => document.getElementById('loading')?.classList.contains('hidden') && window.cityPage?.ride", timeout=600_000, polling=1000)
            page.evaluate("""(o) => {
              window._shift = { done: false, at: '' };
              (async () => {
                const { shift } = await import('/tools/bench/city_shift.js');
                return shift({ ...o, to: o.to ?? Infinity, progress: (s) => { window._shift.at = s; } });
              })().then((r) => { window._shift.result = r; window._shift.done = true; }, (e) => { window._shift.result = { error: String(e?.stack || e) }; window._shift.done = true; });
            }""", {"run": run, "date": date, "vehicle": vehicle, "seed": seed, "from": first, "to": last})
            at, said = "", 0.0
            while not page.evaluate("() => window._shift.done"):
                if time.monotonic() - t0 > timeout:
                    r = {"error": f"not done in {timeout} s, at {page.evaluate('() => window._shift.at')}"}
                    break
                page.wait_for_timeout(5000)
                now = page.evaluate("() => window._shift.at")
                if now != at and time.monotonic() - said > 300:
                    at, said = now, time.monotonic()
                    print(f"{time.monotonic() - t0:7.0f} at {now}", file=log, flush=True)
            r = r or page.evaluate("() => window._shift.result")
        except Exception as e:  # noqa: BLE001 (a shift that fails is a result)
            r = {"error": f"{type(e).__name__}: {e}"}
        if errors:
            r["pageErrors"] = errors[:20]
        browser.close()
    r.setdefault("run", run)
    r["spec"] = spec
    with open(os.path.join(out, f"{name}.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(r, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    log.close()
    return r


def faults(r):
    """What fails a shift: [text]."""
    if "error" in r:
        return [r["error"].splitlines()[0]]
    out = [f"trip {x['k'] + 1} (line {x['line']}, {x['dep']} {x['from']} – {x['to']}) not driven" for x in r["trips"] if not x["driven"]]
    out += [f"{b['stop']} on trip {b['until']['k'] + 1} at {b['until']['clock']}" for b in r["begins"] if b.get("stop") and not b["stop"].startswith(("ended: end", "asked"))]
    missed = [f"{s} (trip {x['k'] + 1})" for x in r["trips"] for s in x.get("missed", [])]
    for n, what in ((len(r["collisions"]), "trams driven into"), (len(r["passed"]), "heads passed at stop"), (len(r["redRuns"]), "heads the other trams passed at stop"),
                    (len(r["overlaps"]), "pairs of trams one inside another"), (len(r["conflicts"]), "conflicting groups open together"),
                    (len(r["jams"]), "circles of trams each waiting for the next")):
        if n:
            out.append(f"{n} {what}")
    if missed:
        out.append(f"{len(missed)} stops missed: {', '.join(missed[:6])}")
    return out + [f"page error: {e}" for e in r.get("pageErrors", [])[:3]]


def table(results):
    rows = ["| shift | lines | trips driven | km | collisions | red (ours / others) | inside | conflicts | circles | stands > 60 s | worst departure, s | worst arrival, s | wall, min |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        if "trips" not in r:
            rows.append(f"| {r['spec']} | – | {r['error'].splitlines()[0]} | | | | | | | | | | |")
            continue
        worst = max((x.get("worst", 0) for x in r["trips"]), default=0)
        arr = max((x.get("arrLate", 0) for x in r["trips"]), default=0)
        rows.append(f"| {r['spec']} | {', '.join(dict.fromkeys(str(x['line']) for x in r['trips']))} | {r['done']} of {len(r['trips'])} | {r['km']} | {len(r['collisions'])} | "
                    f"{len(r['passed'])} / {len(r['redRuns'])} | {len(r['overlaps'])} | {len(r['conflicts'])} | {len(r['jams'])} | {len(r['stands'])} ({sum(s['s'] for s in r['stands']) // 60} min) | {worst} | {arr} | {round(r['wallS'] / 60)} |")
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--runs", required=True, help="31/10,26/18: a run's vehicle of the day (31/10.2: its second; 31/10:4-6: its trips 4 to 6)")
    ap.add_argument("--date", default="2026-10-21", help="the day (default: the pinned feed's first)")
    ap.add_argument("--timetables", help="a copy of the host's timetables/ folder")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=4 * 3600, help="s a shift may take")
    ap.add_argument("--out", default=os.path.join(ROOT, "reports", "shifts"))
    a = ap.parse_args(argv)
    from headless import serve, stop_server
    os.makedirs(a.out, exist_ok=True)
    specs = a.runs.split(",")
    for s in specs:
        parse(s)
    server, url = serve(0)
    results = {}
    try:
        with ProcessPoolExecutor(max(1, min(a.jobs, len(specs)))) as pool:
            todo = {pool.submit(drive, url, s, a.date, a.seed, a.timetables and os.path.abspath(a.timetables), a.out, a.timeout): s for s in specs}
            for f in as_completed(todo):
                r = results[todo[f]] = f.result()
                bad = faults(r)
                print(f"{todo[f]}: {'; '.join(bad) if bad else 'ok'}", flush=True)
    finally:
        stop_server(server)
    results = [results[s] for s in specs]
    text = table(results)
    print(text)
    with open(os.path.join(a.out, "shifts.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    return 1 if any(faults(r) for r in results) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
