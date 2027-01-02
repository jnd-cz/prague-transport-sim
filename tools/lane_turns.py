# SPDX-License-Identifier: AGPL-3.0-or-later
"""The turns the cars make on a city route, without and with their lane changes before a junction (#1508): seeded drives
of the city's page, each in a fresh page, and which of the turns no car could make before got cars.

    python -I tools/heavy.py --expect 10m "#1508 city17" -- python -P -E tools/lane_turns.py --route 17 --seeds 1
    # Add --queues for a third drive with just compactqueue=1. Use --route city for the five routes, up to two at once.
    python -P -E tools/lane_turns.py --read reports/lane_turns/17.json        # the table again from a kept result

A drive is tools/headless.py's of `city17` (tools/bench/city_run.js) with its checks u3, redruns, stops and traffic, once as the
page is and once with `&lanechange=1`. Counted beside them: every path a car went onto (tools/bench/lane_turns.js), held
against the lane graph's turns that no car could reach (tools/lane_reach.py: `dead`, `by changing`, `never chosen`), and
against the lanes' arrows where a file of them is given (--arrows: {"lane>lane": true} of the paths their lane's arrow
forbids). One route, one seed a side by day; more is the night's (docs/heavy-jobs.md)."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import headless  # noqa: E402
import lane_reach  # noqa: E402
import sysinfo  # noqa: E402
from baseline_store import HeavyJob  # noqa: E402

SIDES = (("off", ""), ("on", "lanechange=1"))
JS = """o => {
    import('/tools/bench/lane_turns.js').then(m => m.drive(o)).then(
        r => { window.laneResult = r; }, e => { window.laneError = String(e.stack || e); });
}"""


def drives(route, seeds, secs, keep, sides=SIDES):
    """{side: {seed: tools/bench/lane_turns.js drive()}}, each in a page of its own; `keep` is given them after each."""
    server, url = headless.serve(0)
    out = {side: {} for side, _ in sides}
    try:
        with sync_playwright() as pw:
            browser = gpu.launch(pw)[0]
            for seed in seeds:
                for side, params in sides:
                    page, errors, load = headless.load_page(browser, url, f"{headless.CITY}{route}", 1800, {"params": params})
                    if isinstance(load, dict):
                        raise SystemExit(f"the page did not load: {load}")
                    page.set_default_timeout(1_800_000)
                    t0 = time.monotonic()
                    page.evaluate(JS, {"route": str(route), "seed": seed, **({"secs": secs} if secs else {})})
                    page.wait_for_function("() => !!(window.laneResult || window.laneError)", polling=250)
                    if error := page.evaluate("window.laneError"):
                        raise RuntimeError(error)
                    r = page.evaluate("window.laneResult")
                    if (r["counts"] is not None) != (side == "on") or r["compact"] != (side == "compact"):
                        raise RuntimeError(f"Wrong traffic switches on {route} seed {seed} side {side}")
                    r["errors"] = list(errors)
                    out[side][str(seed)] = r
                    page.close()
                    keep(out)
                    print(f"city{route} seed {seed} {side}: {time.monotonic() - t0:.0f} s, {sum(r['turns'].values())} paths, page errors {len(errors)}", flush=True)
            browser.close()
    finally:
        headless.stop_server(server)
    return out


def table(got, route, folder, arrows=None):
    """Lines of text: the turns that got cars, and the drives' own counts, off and on."""
    f, R = lane_reach.read(folder)
    L = f["lanes"]
    lanes, per = lane_reach.driven(f)
    out, into, ways = lane_reach.turns(f, lanes)
    D = lane_reach.dead(out, per, into)
    sets = {"turns of the route's junctions": {(s, t) for s, ts in out.items() for t in ts}, "dead": D, "by changing": lane_reach.by_change(f, R, D, out, per, into),
            "never chosen, several lanes": {(s, t) for s, t in lane_reach.never(out, ways, L) if len(per[s]) > 1}}
    near = lane_reach.tram_lines(R)[str(route)]
    lines = [f"route {route}: of the turns by its tracks, how many got a car / had a car on their street (cars)", f"{'':>34}{'of':>7}{'off':>16}{'on':>16}"]

    def made(side):
        n = {}
        for r in got[side].values():
            for k, c in r["turns"].items():
                a, b = map(int, k.split(">"))
                key = ((L["edge"][a], L["dir"][a]), (L["edge"][b], L["dir"][b]))
                n[key] = n.get(key, 0) + c
        return n
    M = {side: made(side) for side, _ in SIDES}
    for name, S in sets.items():
        S = {x for x in S if x[0] in near}
        # (of those whose street had a car come to its end at all: "got / came by (cars)")
        came = {side: {s for s, _ in M[side]} for side, _ in SIDES}
        cell = {side: f"{sum(x in M[side] for x in S)}/{sum(x[0] in came[side] for x in S)} ({sum(M[side].get(x, 0) for x in S)})" for side, _ in SIDES}
        lines.append(f"{name:>34}{len(S):>7}{cell['off']:>16}{cell['on']:>16}")
    if arrows is not None:
        def wrong(side):
            return sum(c for r in got[side].values() for k, c in r["turns"].items() if arrows.get(k))

        def known(side):
            return sum(c for r in got[side].values() for k, c in r["turns"].items() if k in arrows)
        lines.append(f"{'against their lane arrow, of read':>34}{'':>7}" + "".join(f"{f'{wrong(s)} of {known(s)}':>14}" for s, _ in SIDES))
    lines += ["", f"{'the drive':>34}{'seed':>7}{'off':>14}{'on':>14}"]
    for seed in (s for s in got["off"] if s in got["on"]):
        rows = {side: numbers(got[side][seed]) for side, _ in SIDES}
        for k in rows["off"]:
            lines.append(f"{k:>34}{seed:>7}{str(rows['off'][k]):>14}{str(rows['on'].get(k)):>14}")
        lines.append(f"{'lane changes for a turn':>34}{seed:>7}  {json.dumps(got['on'][seed]['counts'])}")
    if "compact" in got:
        for seed, r in got["compact"].items():
            lines.append(f"seed {seed} compact queue only: {json.dumps(numbers(r))}")
    return lines


def by(whys):
    """What was put to a change of lane, by its kind: 'turn 2 faster 1'; '0' for nothing."""
    return " ".join(f"{k} {whys.count(k)}" for k in sorted({w for w in whys if w})) or "0"


def numbers(r):
    d = r["drive"]
    u, s, t, q = (headless.counts(c, d[c]) if c in d else {} for c in ("u3", "stops", "traffic", "redruns"))
    out = {"done": d.get("u3", {}).get("done"), "stuck": u.get("stuck"), "minutes": d.get("u3", {}).get("minutes"), "hits": u.get("hits"), "signal penalty": u.get("signalPenalty"),
           "red runs of trams": q.get("redRuns"), "late (stops)": s.get("late"), "delay mean": s.get("devMean")}
    out |= {k: t.get(k) for k in ("overlap", "slide", "jump", "walkerHit", "laneGap", "cyclesBroken", "givenUp")}
    out |= {"cars past a red head": len(r["red"]), "  after a change of lane": by([x[3] for x in r["red"] if len(x) > 3]), "cars into each other": len(r.get("touch", [])),
            "  in or after a change of lane": by([x["why"] for x in r.get("touch", [])]), "s standing changing lane": r["stood"], "cars with a walker in": r.get("walked"), "  after a change": " ".join(f"{k} {n}" for k, n in sorted(r.get("walkedBy", {}).items()) if k != "null") or "0", "lane changes": r["changes"], "ms a traffic step": round(r["perStep"], 3), "page errors": len(r["errors"])}
    if "across" in r:
        out["cars stopped across lanes"] = len(r["across"])
        out["s across lanes"] = round(sum(c["seconds"] for c in r["across"]), 3)
    if "queues" in r:
        q = r["queues"]
        lengths = sorted(q["lengths"])
        out |= {"junction queue samples": len(lengths), "junction mean m": round(sum(lengths) / len(lengths), 2) if lengths else None,
                "junction p95 m": lengths[(95 * len(lengths) - 1) // 100] if lengths else None,
                "blocked junctions (episodes)": q["blocked"], "blocked junction s": q["blockedSeconds"],
                "exit full s": q["fullSeconds"], "across tram path": d["u3"]["inPath"]}
        for kind, row in sorted(q["byType"].items()):
            out[f"{kind} per 100 m"] = round(100 * row["n"] / row["metres"], 2)
    return out


def route_workers(jobs):
    """Size the pool once inside the turn. Leave the queue's reserve free.
    A city page peaked at 5.4 GB on 28 December. Budget 6 GB per route.
    """
    free = sysinfo.available_gb()
    if jobs == 1 or free is None or free < HeavyJob.KEEP + 2 * 6 or (os.cpu_count() or 1) < 4:
        return 1
    return 2


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--route", default="17")
    ap.add_argument("--jobs", type=int, choices=(1, 2), default=2, help="maximum routes at once for --route city")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--queues", action="store_true", help="also drive with just the compact standing gap")
    ap.add_argument("--secs", type=float, help="of the game's time at most")
    ap.add_argument("--arrows", help="the paths by their lane's arrow, {\"lane>lane\": forbidden}")
    ap.add_argument("--out", help="the result kept there (reports/lane_turns/ROUTE.json)")
    ap.add_argument("--read", help="no drive: the table of a kept result")
    a = ap.parse_args()
    if a.route == "city" and (a.read or a.out):
        ap.error("use one route with --read or --out")
    routes = headless.CITY_ROUTES if a.route == "city" else [a.route]
    jobs = route_workers(a.jobs) if len(routes) > 1 else 1
    print(f"{len(routes)} route(s), {jobs} at once", flush=True)
    if jobs == 1:
        for route in routes:
            compare(a, route)
    else:
        # Each worker owns its Playwright session, free port and route file.
        with ProcessPoolExecutor(jobs) as pool:
            runs = [pool.submit(compare, a, route) for route in routes]
            for run in runs:
                run.result()


def compare(a, route):
    sides = SIDES + (("compact", "compactqueue=1"),) if a.queues else SIDES
    if a.read:
        with open(a.read, encoding="utf-8") as f:
            kept = json.load(f)
    else:
        out = a.out or os.path.join(lane_reach.ROOT, "reports", "lane_turns", f"{route}.json")
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)

        def keep(got):
            with open(out + ".part", "w", encoding="utf-8", newline="\n") as f:
                json.dump({"route": route, "got": got}, f)
            os.replace(out + ".part", out)
        kept = {"route": route, "got": drives(route, [int(s) for s in a.seeds.split(",")], a.secs, keep, sides)}
    arrows = None
    if a.arrows:
        with open(a.arrows, encoding="utf-8") as f:
            arrows = json.load(f)
    print("\n".join(table(kept["got"], kept["route"], os.path.join(lane_reach.ROOT, "data"), arrows)))


if __name__ == "__main__":
    sys.exit(main())
