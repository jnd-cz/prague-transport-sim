# SPDX-License-Identifier: AGPL-3.0-or-later
"""One controller per junction area (#33) measured beside today's: every area of the city for an hour of its timetable's
trams (junction_plan.PEAK of the feed's trips), walkers at the buttons every minute, on src/junctionCore.js with tools/junction_plan.py's
plans and on src/junction.js with data/city.junctions.json's records, all by tools/bench/junction_core.js in a page.

    python -I tools/heavy.py --expect 5m "#33 junction core" -- python -P -E tools/bench/junction_core.py [--json OUT]
                                                                 [--secs 3600] [--seed 11] [--ahead 20] [--lefts own|yield]

Prints Markdown: stages and cycles; what the running of every core allocates and takes a second of the game; the longest wait of each area by kind, as a distribution; every wait; the seconds an
hour in which two groups whose movements meet were open together; and the ten areas with the longest waits, tram, walkers and cars added up. A wait is the
red of cars and walkers, a walker's from the button, and a tram's from when it was ready to its first go.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
KINDS = ("tram", "walk", "car")
PAIR = """async ([plans, opts]) => (await import('/tools/bench/junction_core.js')).pair(plans, opts)"""
RUN = """async ([jobs, opts]) => {
  const { drive } = await import('/tools/bench/junction_core.js');
  return jobs.map(([plan, trams, today]) => {
    const r = drive(plan, { ...opts, trams, today });
    r.long = Object.fromEntries(Object.entries(r.waits).filter(([, w]) => w.length).map(([k, w]) => [k, Math.max(...w)]));
    return r;
  });
}"""


def garbage(page, plans, secs=120):
    """(kB allocated, collected or not, ms taken) a second of the game by every plan's core, at 60 updates a second in the
    page: by Chromium's sampling heap profiler, whatever src/junctionCore.js or what it calls makes."""
    from city_profile import heap_items
    page.evaluate("""async (plans) => { const { city } = await import('/tools/bench/junction_core.js');
      window.__city = city(plans); window.__city.step(200); }""", plans)
    cdp = page.context.new_cdp_session(page)
    cdp.send("HeapProfiler.enable")
    cdp.send("HeapProfiler.startSampling", {"samplingInterval": 4096, "includeObjectsCollectedByMajorGC": True, "includeObjectsCollectedByMinorGC": True})
    ms = page.evaluate("(s) => { const t = performance.now(); window.__city.step(s); return performance.now() - t; }", secs)
    items = heap_items(cdp.send("HeapProfiler.stopSampling")["profile"])
    page.evaluate("() => { delete window.__city; }")
    mine = [mb for stack, mb in items if any((c.get("url") or "").endswith("/src/junctionCore.js") for c in stack)]
    return sum(mine) * 1000 / secs, ms / secs


def pc(v, *qs):
    return " / ".join(f"{np.percentile(v, q, method='higher'):.0f}" for q in qs) if len(v) else "-"


# (a plan of each record: preference everywhere, and as data/city.plans.json has it, without it where truth.json says so)
PAGES = ("the core on today's records", "the core on the page's plans")


def main():
    import faulthandler
    from playwright.sync_api import sync_playwright
    from headless import serve, stop_server
    import gpu
    import junction_plan as jp
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", help="write every area's numbers")
    ap.add_argument("--secs", type=int, default=3600)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--ahead", type=float, default=20, help="s a tram calls before it is there")
    ap.add_argument("--lefts", choices=jp.LEFTS, help="every left turn on a green of its own, or giving way (tools/junction_plan.py)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    faulthandler.dump_traceback_later(1200, exit=True)
    plans, _, _ = jp.city(a.lefts, log=lambda *x: print(*x, file=sys.stderr))
    with open(ROOT / "data" / "city.junctions.json", encoding="utf-8") as f:
        recs = {r["ctl"]: r for r in json.load(f)["junctions"]}
    own = jp.records()[0]   # (as the page runs them, `?core=1`)
    calls = lambda p: {i: n * jp.PEAK for i, n in p.get("trips", {}).items()}  # noqa: E731
    trips = {i: n for p in plans for i, n in p["trips"].items()}
    single = [{**p, "trips": {g["id"]: trips.get(g["id"], 0) for g in p["groups"] if g["kind"] == "tram"}} for p in own]
    runs = {"today": (plans, True, {}), "the core on today's records": (single, False, {"prefer": 2}), "the core on the page's plans": (single, False, {}), "one per area": (plans, False, {}), "one per area, preference everywhere": (plans, False, {"prefer": 2}),
            "one per area, in turn only": (plans, False, {"prefer": 1}), "one per area, no preference": (plans, False, {"prefer": 0})}
    server, url = serve(0)
    res = {}
    try:
        with sync_playwright() as pw:
            browser = gpu.launch(pw)[0]
            page = browser.new_page()
            page.route("**/junction-test", lambda r: r.fulfill(body="<!doctype html>", content_type="text/html"))
            page.goto(url + "/junction-test")
            for name, (ps, today, o) in runs.items():
                out = []
                for i in range(0, len(ps), 100):
                    jobs = [[p, calls(p), [recs[c] for c in p["of"] if c in recs] if today else None] for p in ps[i:i + 100]]
                    out += page.evaluate(RUN, [jobs, {"t": a.secs, "seed": a.seed, "ahead": a.ahead, **o}])
                res[name] = out
                print(f"{name}: done", file=sys.stderr)
            cost = {name: garbage(page, ps) for name, ps in ((f"all {len(plans)}", plans), ("those with trams", [p for p in plans if p["trips"]]))}
            two, pairs = [p for p in plans if p.get("leads")], {}
            for name, o in (("preference, no link", {"prefer": 2, "linked": False}), ("no preference, no link", {"linked": False}), ("no preference, linked", {})):
                n = max(g_trips * jp.PEAK for p in two for g_trips in p["trips"].values()) if two else 0
                pairs[name] = [page.evaluate(PAIR, [two, {"t": a.secs, "n": n, "ahead": a.ahead, "seed": a.seed + s, **o}]) for s in range(10)] if two else []
            browser.close()
    finally:
        stop_server(server)
    hours = a.secs / 3600
    asked = {name: [round(sum(r["asked"][k] for r in rs), 3) for k in (0, 1)] for name, rs in res.items()}
    if len({tuple(v) for name, v in asked.items() if name not in ("today", *PAGES)} | {tuple(asked["today"])}) > 1:
        raise SystemExit(f"the programs did not meet the same trams and walkers: {asked}")
    many = [p for p in plans if len(p["stages"]) > 1]
    print(f"{len(plans)} areas of {len(recs)} records, {sum(1 for p in plans if p['trips'])} with trams; {a.secs} s, seed {a.seed}, trams call {a.ahead:g} s ahead; every program on the areas meets the same {asked['today'][0]} trams and presses of a button\n")
    print("| stages | " + " | ".join(str(n) for n in range(1, 9)) + " |\n|---|" + "---|" * 8)
    for name, v in (("today's program, a record", [n for r in res["today"] for n in r["stages"]]),
                    ("the new stages on today's records", [n for r in res["the core on today's records"] for n in r["stages"]]),
                    ("the new stages, an area", [len(p["stages"]) for p in plans])):
        print(f"| {name} | " + " | ".join(str(v.count(n)) for n in range(1, 9)) + " |")
    print(f"\nCycle of the areas with two stages or more, s, p10 / p50 / p90 / most: {pc([p['cycle'] for p in many], 10, 50, 90, 100)}; "
          f"of it lost between stages {pc([p['lost'] for p in many], 10, 50, 90, 100)}\n")
    print("The cores at 60 updates a second, for each second of the game: " + "; ".join(f"{n}: {kb:.0f} kB allocated, {ms:.1f} ms" for n, (kb, ms) in cost.items()) + "\n")
    print("| s, p50 / p90 / p99 / most | tram, every wait | mean | walkers | cars | tram, an area's longest | walkers | cars | over 180 s | cars' green |\n|" + "---|" * 10)
    for name, rs in res.items():
        w = {k: [x for r in rs for x in r["waits"][k]] for k in KINDS}
        long = {k: [r["long"][k] for r in rs if k in r["long"]] for k in KINDS}
        over = sum(1 for r in rs if max(r["long"].values(), default=0) > 180)
        green = [r["green"].get(g["id"], 0) / a.secs for r, p in zip(rs, runs[name][0]) for g in p["groups"] if g["kind"] == "car" and not g.get("assumed") and p.get("trips")]
        print(f"| {name} | {pc(w['tram'], 50, 90, 99, 100)} | {np.mean(w['tram']):.1f} | {pc(w['walk'], 50, 90, 99, 100)} | {pc(w['car'], 50, 90, 99, 100)} | "
              + " | ".join(pc(long[k], 50, 90, 99, 100) for k in KINDS) + f" | {over} | {np.mean(green):.0%} |")
    print("\n| open together, h of pairs an hour (within 25 m of both lines) | areas |", end="")
    ks = sorted({k for r in res["today"] for k in r["both"]})
    print("".join(f" {k} |" for k in ks) + "\n|---|---|" + "---|" * len(ks))
    for name, rs in res.items():
        if name in PAGES:
            continue
        print(f"| {name} | {sum(1 for r in rs if r['both'])} ({sum(1 for r in rs if r['near'])}) |" + "".join(
            f" {sum(r['both'].get(k, 0) for r in rs) / 3600 / hours:.1f} ({sum(r['near'].get(k, 0) for r in rs) / 3600 / hours:.1f}) |" for k in ks))
    one = res["one per area"]
    print(f"\nTrams that go with cars that may turn left over their way: {sum(r['watched'] for r in one) / max(1, sum(r['passes'] for r in one)):.0%}, in "
          f"{sum(1 for r in one if r['watched'])} areas")
    print("\n| area | its records | groups | stages | cycle | limit, tram / walkers / cars | longest: tram | walkers | cars | today: tram | walkers | cars |\n|" + "---|" * 12)
    now = {p["ctl"]: r for p, r in zip(plans, res["today"])}
    rows = sorted(zip(plans, res["one per area"]), key=lambda x: -sum(x[1]["long"].values()))[:10]
    f0 = lambda r, k: f"{r['long'][k]:.0f}" if k in r["long"] else "-"  # noqa: E731
    for p, r in rows:
        lim = " / ".join(str(max([r["bounds"][g["id"]] for g in p["groups"] if g["kind"] == k], default="-")) for k in KINDS)
        print(f"| {p['ctl']} | {len(p['of'])} | {len(p['groups'])} | {len(p['stages'])} | {p['cycle']} | {lim} | "
              + " | ".join(f0(r, k) for k in KINDS) + " | " + " | ".join(f0(now[p["ctl"]], k) for k in KINDS) + " |")
    if two:
        print(f"\nI. P. Pavlova, {' and '.join(p['ctl'] for p in two)}, {n:.0f} trams an hour each way, ten hours:\n\n"
              "| | passed both in one go | of those that started early | wait at the first, mean / most | at the second | cars' green |\n|" + "---|" * 6)
        for name, rs in pairs.items():
            f, s = ([x for r in rs for x in r[k]] for k in ("first", "second"))
            print(f"| {name} | {sum(r['went'] for r in rs) / len(s):.0%} | {sum(r['early'][0] for r in rs) / sum(r['early'][1] for r in rs):.0%} | "
                  f"{np.mean(f):.1f} / {max(f):.0f} | {np.mean(s):.1f} / {max(s):.0f} | {np.mean([r['cars'] for r in rs]):.0%} |")
    lim = {k: [r["bounds"][g["id"]] for p, r in zip(plans, res["one per area"]) if len(p["stages"]) > 1 for g in p["groups"] if g["kind"] == k] for k in KINDS}
    print("\nLimits, s, p50 / p90 / most: " + ", ".join(f"{k} {pc(v, 50, 90, 100)}" for k, v in lim.items()))
    bad = [b for n, rs in res.items() if n != "today" for r in rs for b in r["bad"]]
    print(f"{len(bad)} broken guarantees" + "".join(f"\n  {b}" for b in bad[:10]))
    starved = [(p["ctl"], k, round(r["worst"][k][0]), r["worst"][k][1]) for p, r in zip(plans, res["today"]) for k in r["worst"] if r["worst"][k][0] > 300]
    print("Today over 300 s: " + "; ".join(f"{c} {k} {s} s {i}" for c, k, s, i in starved))
    if a.json:
        slim = {n: [{k: v for k, v in r.items() if k != "waits"} for r in rs] for n, rs in res.items()}
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"plans": plans, "runs": slim}, f, ensure_ascii=False)
    faulthandler.cancel_dump_traceback_later()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
