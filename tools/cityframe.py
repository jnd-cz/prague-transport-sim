# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where a frame's time goes on the city's page (?line=city; tools/bench/cityframe.js), in a headed Chromium (#705).

Usage: python -I tools/heavy.py --expect 5m "city frame time" -- python -P -E tools/cityframe.py [--run 17] [--free]
           [--from U237Z7P] [--time 08:00] [--seconds 60] [--cpu 1,4] [--params gfx=noaa] [--headless] [--json FILE]

Its own server on a free port; each case is a fresh page at 1280 x 720, vsync off (the interval is what a frame
costs, not the display's rate). Two cases, both unless one is asked for:
  --free    the free ride standing at a platform (--from, a stop record's id of data/city.placement.json; Palackého
            náměstí's towards Výtoň without), the timetable's trams running round it at --time;
  --run N   a run of the day's timetable driven by the autopilot: line N's trip leaving nearest --time, from its
            first stop (the tiles arrive as it drives: the slowest frames are printed with what they spent).
--cpu slows the page's processor (Chromium's own throttle, its rate nominal: at 4 the draws' calls took 9 to 12 times
as long on the Arc A770 PC, a machine weaker than the N100; it compares a change, not a machine). Prints, per case and slowing, the frame interval, the page's own time a frame and its
parts, what a frame draws and the slowest frames; --json writes the rows. It takes no turn among the heavy jobs by
itself: run it through tools/heavy.py with --expect (a bare bench of unknown time is held for the night).
"""
import argparse
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves it out)
import gpu  # noqa: E402

NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
FROM = "U237Z7P"  # Palackého náměstí, platform I


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


BENCH = "async (o) => { const b = await import('/tools/bench/cityframe.js'); return await b.run(o); }"
PICK = "async (o) => { const b = await import('/tools/bench/cityframe.js'); return b.pickTrip(o.line, o.at); }"


def measure(cases, frames=100000, seconds=60, warm=120, cpus=(1,), params="", headless=False, time="08:00", origin=FROM, size=(1280, 720),
            vehicle=None):
    """A row per case and slowing. cases: "free" and/or ("run", line). vehicle: the menu's tram model (assets/vehicles.json
    id), kept as the menu keeps it; since #1202 the timetable's trams wear it too. None: the menu's default."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/?line=city"
    extra = "".join(f"&{q}" for q in params.split("&") if q)
    h, m = time.split(":")
    out = []
    try:
        with sync_playwright() as p:
            if headless:
                browser = gpu.launch(p)[0]
            else:
                browser = gpu.in_english(p.chromium.launch(headless=False, args=["--disable-gpu-vsync", "--disable-frame-rate-limit"]))

            def open_page(query):
                page = browser.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1)
                if vehicle:  # (the menu's kept choice, src/menu.js STORE)
                    page.add_init_script(f"localStorage.setItem('tram.settings', JSON.stringify({{ values: {{ optModel: {json.dumps(vehicle)} }} }}))")
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(base + query + extra, timeout=300000)
                page.wait_for_function("() => window.ride", timeout=300000)
                return page, errors

            for case in cases:
                if case == "free":
                    name, query, pilot = "free ride, standing", f"&from={origin}&time={time}", False
                else:
                    # (a ride in the address: without one the page opens its menu, no timetable's trams round it, #1202)
                    page, _ = open_page(f"&from={origin}&time={time}")
                    trip = page.evaluate(PICK, {"line": case[1], "at": int(h) * 3600 + int(m) * 60})
                    page.close()
                    if not trip:
                        raise SystemExit(f"no trip of line {case[1]} in the day's timetable that the graph covers")
                    name, query, pilot = f"run, line {case[1]} ({trip['head']})", f"&trip={trip['trip']}&day={trip['date']}", True
                for cpu in cpus:
                    page, errors = open_page(query)
                    if cpu != 1:
                        cdp = page.context.new_cdp_session(page)
                        cdp.send("Emulation.setCPUThrottlingRate", {"rate": cpu})
                    r = page.evaluate(BENCH, {"frames": frames, "seconds": seconds, "warm": warm, "pilot": pilot})
                    r.update(case=name, cpu=cpu, errors=errors[:3], params=params)
                    out.append(r)
                    page.close()
            browser.close()
    finally:
        server.shutdown()
    return out


# (the page's own named parts of a frame, src/cityDrive.js and src/cityMain.js, #1225; `rest` the bench's: what none holds)
PARTS = ["ride", "game", "trams", "junctions", "pose", "trams pose", "camera", "cab", "desk", "sound", "tiles", "objects", "matrices", "draw",
         "mirror", "rest"]


def table(rows):
    lines = ["| case | CPU slowed | processor score before / after | frame median / p95 (ms) | fps | own time mean / p90 / p99 / max (ms) | GPU (ms) | draw calls | triangles | nodes / meshes / shown | trams near | tiles | drove (m) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        t = r.get("trams") or {}
        d, m = t.get("detail"), t.get("meshes")
        near = f"{t.get('near')}" + (f" ({d['2']} whole, {d['1']} without plates, {d['0']} bodies; {m['shown']} of {m['all']} meshes)" if d and not d["none"] else "")
        lines.append(f"| {r['case']}{' ?' + r['params'] if r.get('params') else ''}{', ' + r['vehicle'] if r.get('vehicle') else ''} | {r['cpu']:g} x | {r.get('cpuScoreBefore')} / {r.get('cpuScore')} | {r['frameMedian']} / {r['frameP95']} | {r['fps']} | "
                     f"{r['ownMean']} / {r['ownP90']} / {r['ownP99']} / {r['ownMax']} | {r.get('gpuMs')} | {r['calls']} | {r['triangles']:,} | "
                     f"{r['nodes']:,} / {r['meshes']:,} / {r['shown']:,} | {near} | {r.get('tiles')} | {r['drove']} |")
    return "\n".join(lines)


def parts(rows):
    keys = [k for k in PARTS if any(k in r["parts"] for r in rows)] + sorted({k for r in rows for k in r["parts"]} - set(PARTS))
    lines = ["| part (ms a frame) | " + " | ".join(f"{r['case']}, {r['cpu']:g} x" for r in rows) + " |", "|---|" + "---|" * len(rows)]
    for k in keys:
        lines.append(f"| {k} | " + " | ".join(f"{r['parts'].get(k, 0):.2f}" for r in rows) + " |")
    lines.append("| **own time** | " + " | ".join(f"**{r['ownMean']:.2f}**" for r in rows) + " |")
    return "\n".join(lines)


def slowest(rows):
    out = []
    for r in rows:
        h = r["hitches"]
        out.append(f"{r['case']}, {r['cpu']:g} x: {h['frames']} of {r['frames']} frames over 3 medians, {h['over']} ms over the median in all; the slowest:")
        for f in r["slowest"]:
            out.append(f"  {f['ms']} ms at {f['s']} m: " + ", ".join(f"{k} {v}" for k, v in f["parts"].items()))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--free", action="store_true", help="the free ride standing at --from")
    ap.add_argument("--run", default="", help="a line: its trip leaving nearest --time, driven by the autopilot")
    ap.add_argument("--from", dest="origin", default=FROM, help="the free ride's platform (a stop record's id)")
    ap.add_argument("--time", default="08:00")
    ap.add_argument("--seconds", type=float, default=60, help="how long each case is measured")
    ap.add_argument("--frames", type=int, default=100000, help="or at most this many frames")
    ap.add_argument("--cpu", default="1", help="how many times the page's processor is slowed, e.g. 1,4")
    ap.add_argument("--params", default="", help="added to the page's address, e.g. gfx=noaa or trams=0")
    ap.add_argument("--headless", action="store_true", help="headless, on the GPU where there is one: checks the bench runs")
    ap.add_argument("--vehicle", default=None, help="the tram model, e.g. t3simple (the built-in car) or t3h; default the menu's")
    ap.add_argument("--json", default="", help="write the rows here")
    args = ap.parse_args()
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        sys.exit(f"no data/{missing[0]}: python -I tools/snapshot.py data-fetch")
    cases = (["free"] if args.free or not args.run else []) + ([("run", args.run)] if args.run else [] if args.free else [("run", "17")])
    faulthandler.dump_traceback_later(1800, exit=True)  # page.evaluate has no time limit
    sys.stdout.reconfigure(encoding="utf-8")  # (stops' names; -E ignores PYTHONIOENCODING)
    rows = measure(cases, args.frames, args.seconds, cpus=[float(c) for c in args.cpu.split(",") if c], params=args.params, headless=args.headless,
                   time=args.time, origin=args.origin, vehicle=args.vehicle)
    faulthandler.cancel_dump_traceback_later()
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8", newline="") as f:
            json.dump(rows, f, indent=1)
    print(table(rows))
    print()
    print(parts(rows))
    print()
    print(slowest(rows))
    for r in rows:
        if r["errors"]:
            print(f"{r['case']}: page errors {r['errors']}")


if __name__ == "__main__":
    main()
