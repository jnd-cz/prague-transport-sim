# SPDX-License-Identifier: AGPL-3.0-or-later
"""The day's timetable trams round a shared section (Letenská's interlaced track at Malostranské náměstí, #1218), with
its controller and without, for hours of the day without drawing: tools/bench/shared_section.js in the city's page.

    python -P -E tools/bench/shared_section.py                       # 06:00 to 10:00, seeds 1 to 3, both ways of running
    python -P -E tools/bench/shared_section.py --from 15:00 --to 18:00 --seeds 1 --json reports/shared_section.json
    python -P -E tools/bench/shared_section.py --opt settle=2 --opt settle=5,through=40   # the controller's options tried

Per run a row for each way through the section: the trams through, the seconds they fell behind their timetable from
400 m before it to its far end (mean, worst, sum), the seconds they stood by reason, the longest queue before the entry;
then the seconds trams of both ways were in the section together (0 with the controller, or it exits 1), the share of
the time it was taken, the most any tram near was late and the longest any stood. Own free-port server."""
import argparse
import faulthandler
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DAY = "2026-10-21"
AT = (4673.84, -1830.48)   # where the page's own tram waits meanwhile (tools/test_free_ride.py's), far from the section


def hms(x):
    h, m = x.split(":")
    return int(h) * 3600 + int(m) * 60


def row(name, r):
    out = [f"{name}: both ways in the section {r['both']} s, taken {round(r['busy'] * 100)} % of the time, the latest tram "
           f"{r['lateMax']} s ({r['latest']}), the longest stand {r['stuck']} s ({r['stuckWho']}), near {r['nearMax']}, "
           f"heads passed at stop {r['redRuns']}"]
    for w in r["ways"]:
        out.append(f"    from {w['head']}: {w['trams']} trams, behind by {w['addedMean']} s a tram (worst {w['addedMax']}, sum "
                   f"{w['addedSum']}), stood {w['stood']}, at its head {w['waits']}, queue {w['queue']}, goes {w['goes']} of {w['goMean']} s")
    return "\n".join(out)


def measure(variants, seeds, t0, t1, day=DAY):
    from playwright.sync_api import sync_playwright
    from headless import serve, stop_server
    import gpu
    faulthandler.dump_traceback_later(3 * 3600, exit=True)
    server, url = serve(0)
    out = {"day": day, "from": t0, "to": t1, "runs": []}
    try:
        with sync_playwright() as pw:
            browser = gpu.launch(pw)[0]
            page = browser.new_page(viewport={"width": 640, "height": 400}, locale="en-US")
            page.set_default_timeout(2400000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{url}/?line=city&at={AT[0]},{AT[1]}&day={day}", timeout=180000)
            page.wait_for_function("() => window.ride && window.ride.trams", timeout=600000)
            said = False
            for name, junction in variants:
                for seed in seeds:
                    r = page.evaluate("async (o) => { const { run } = await import('/tools/bench/shared_section.js'); return await run(o); }",
                                      {"from": t0, "to": t1, "seed": seed, "junction": junction})
                    r.update({"variant": name, "seed": seed})
                    out["runs"].append(r)
                    if not said and r.get("stages"):
                        said = True
                        print("the controller's stages:")
                        for k, st in enumerate(r["stages"]):
                            print(f"    {k + 1}: {st}")
                    print(row(f"{name}, seed {seed}", r), flush=True)
            out["errors"] = errors
            browser.close()
    finally:
        stop_server(server)
        faulthandler.cancel_dump_traceback_later()
    return out


def total(runs):
    """One line over a variant's seeds: the trams through, the seconds behind a tram, the worst, both-in seconds."""
    n = sum(w["trams"] for r in runs for w in r["ways"])
    s = sum(w["addedSum"] for r in runs for w in r["ways"])
    return (f"{n} trams, behind by {round(s / max(1, n), 1)} s a tram, worst {max(w['addedMax'] for r in runs for w in r['ways'])} s, "
            f"queue {max(w['queue'] for r in runs for w in r['ways'])}, both ways in {round(sum(r['both'] for r in runs), 1)} s, "
            f"latest {max(r['lateMax'] for r in runs)} s, longest stand {max(r['stuck'] for r in runs)} s")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--from", dest="t0", default="06:00")
    ap.add_argument("--to", dest="t1", default="10:00")
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--opt", action="append", default=[], help="src/junction.js Junction's options for one more run with the "
                    "controller, k=v,k=v (settle, through, entryGap in s; entryRest=0)")
    ap.add_argument("--only", choices=["controller", "none"], help="one way of running only")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    variants = []
    if a.only != "none":
        variants.append(("controller", {}))
        for o in a.opt:
            kv = dict(x.split("=") for x in o.split(","))
            variants.append((f"controller, {o}", {k: (v != "0") if k == "entryRest" else float(v) for k, v in kv.items()}))
    if a.only != "controller":
        variants.append(("no controller", {"sections": False}))
    out = measure(variants, [int(x) for x in a.seeds.split(",")], hms(a.t0), hms(a.t1))
    for name, _ in variants:
        print(f"{name}: {total([r for r in out['runs'] if r['variant'] == name])}")
    for e in out.get("errors", []):
        print("page error:", e)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1)
            f.write("\n")
    bad = [r for r in out["runs"] if r["variant"] != "no controller" and (r["both"] or r["redRuns"])]
    return 1 if bad or out.get("errors") else 0


if __name__ == "__main__":
    sys.exit(main())
