# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a step costs for a few hundred cars and walkers round the player (#1140 step 1,
docs/decisions/2026-12-10-city-traffic.md): tools/bench/city_traffic.js run in headless Chromium (own free-port
server). Timings: run it alone.

    python -I tools/heavy.py --expect 6m "#1140 stepping" -- python -P -E tools/bench/city_traffic.py --json OUT
    python -P -E tools/bench/city_traffic.py [--cars 30,...,1200] [--walkers 0,...,1200] [--agents 300,...] [--t 20] [--quick]

**Today's rules** (`core`): src/traffic.js with every count of --cars and of --walkers together, on a grid of 6 x 6
junctions 110 m apart (13.2 lane-km; the walkers on 3.6 km of footway round the nine middle blocks, crossing the
streets between them): ms a step (mean, median, 95th percentile) at the game's step of 1/30 s, the cars still
driving and moving at the end and their mean speed, the walkers left, the cars held by a walker (a second's mean). **The models** (`kernels`): µs a car or a walker a step for the movement and the search alone (rail,
strip, free; graph, area). --quick: 5 s runs, for the test.
"""
import argparse
import faulthandler
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def measure(cars, agents, t, runs=5, walkers=(0, 90)):
    from playwright.sync_api import sync_playwright
    from headless import serve, stop_server
    import gpu
    faulthandler.dump_traceback_later(900, exit=True)
    server, url = serve(0)
    out = {"core": [], "kernels": []}
    try:
        with sync_playwright() as pw:
            browser, renderer = gpu.launch(pw)
            page = browser.new_page()
            html = (ROOT / "index.html").read_text(encoding="utf-8")
            importmap = re.search(r'<script type="importmap">.*?</script>', html, re.S)[0]
            page.route("**/city-traffic-bench", lambda r: r.fulfill(body=importmap, content_type="text/html"))
            page.goto(url + "/city-traffic-bench")
            page.evaluate("async () => { window.B = await import('/tools/bench/city_traffic.js'); }")
            out["browser"] = browser.version
            page.evaluate("(a) => window.B.core(a)", {"cars": 30, "t": 3})    # (warm)
            for n in cars:
                for w in walkers:
                    out["core"].append(page.evaluate("(a) => window.B.core(a)", {"cars": n, "walkers": w, "t": t}))
            for n in agents:
                out["kernels"].append(page.evaluate("(a) => window.B.kernels(a)", {"N": n, "t": t, "runs": runs}))
            browser.close()
    finally:
        stop_server(server)
        faulthandler.cancel_dump_traceback_later()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cars", default="30,100,300,600,900,1200")
    ap.add_argument("--walkers", default="0,90,300,600,1200")
    ap.add_argument("--agents", default="300,1000,2000,4000")
    ap.add_argument("--t", type=float, default=20.0, help="s of game time a run")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    cars = [int(x) for x in a.cars.split(",")]
    agents = [int(x) for x in a.agents.split(",")]
    out = measure(cars, agents, 5.0 if a.quick else a.t, 3 if a.quick else 5, [int(x) for x in a.walkers.split(",")])
    print(f"today's rules (src/traffic.js), ms a step of 1/30 s ({out.get('browser')}):")
    for r in out["core"]:
        print(f"  {r['cars']:4d} cars ({r['carsPerLaneKm']:3.0f} a lane-km) {r['walkers']:4d} walkers ({r['walkersPerKm']:3.0f} a km): mean {r['mean']:6.3f}"
              f"  median {r['median']:6.3f}  p95 {r['p95']:6.3f}   driving {r['driving']}, moving {r['moving']}, mean {r['meanSpeed'] * 3.6:4.1f} km/h,"
              f" walking {r['walking']} ({r['walkersCrossing']:.1f} on a crossing), cars held by walkers {r['heldByWalkers']:.1f}")
    print("the models alone, µs an agent a step (ms a step for all):")
    for r in out["kernels"]:
        print(f"  {r['N']:4d}: " + "  ".join(f"{k} {r[k]['us']:.3f} ({r[k]['ms']:.3f})" for k in ("rail", "strip", "free", "graph", "area")))
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1)
            f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
