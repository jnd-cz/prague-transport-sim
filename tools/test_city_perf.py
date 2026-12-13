# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's performance test and frame log (src/perfTest.js CityPerfTest, src/cityDrive.js; #1225):
    python -P -E tools/test_city_perf.py                      # the checks: the test shortened to 8 s, headless on the GPU
    python -I tools/heavy.py --expect 6m "city perf runs" -- python -P -E tools/test_city_perf.py --runs 3 [--cpu 4] [--json FILE]

tools/serve.py's handler on a free port, the notes in a temp folder, Chromium on the GPU (tools/gpu.py). Checks:
- the menu's performance test on the city's page begins the reference run (line 17 from Palackého náměstí, the trip
  nearest 8:00 of the game's timetable's first day) with the detailed model and the autopilot, drives, shows its card,
  and Send stores a perftest note naming the city, its trip and day;
- its result names the frame's parts (the steps of our tram, the timetable's trams and the junctions, the poses, the
  camera, the tiles and their objects, the matrices, the draw), and they hold the page's own time a frame;
- Back to the menu opens the menu over the ride; a note from the ride (F9) carries the machine, the load times and the
  frame log with its parts.
--runs N: N full one-minute reference runs instead, each in a fresh page (headed, vsync off: the interval is what a
frame costs, as tools/cityframe.py; --vsync as a player's), and the spread of their numbers: how comparable two runs
on one machine are. --cpu slows the page's processor (Chromium's throttle). --headless runs them headless on the GPU.
"""
import argparse
import faulthandler
import json
import os
import shutil
import statistics
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback  # noqa: E402
import gpu  # noqa: E402
import menu_ui  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
# the parts a city frame names (src/cityDrive.js, src/cityMain.js); 'mirror' and 'desk' are not in every frame
PARTS = {"ride", "game", "trams", "junctions", "pose", "trams pose", "camera", "cab", "sound", "tiles", "objects", "matrices", "draw", "other"}


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def open_menu(page, url, short):
    if short:
        page.add_init_script(f"window.perfTestMs = {short}")
    page.goto(url, timeout=300000)
    page.wait_for_function("() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')",
                           timeout=300000)


def city_test(page, timeout=300000):
    page.evaluate("delete window.perfTestResult")
    menu_ui.click(page, "#btnPerfTest")
    page.wait_for_function("() => window.perfTestResult", timeout=timeout)
    return page.evaluate("window.perfTestResult")


def line(r):
    return (f"{r.get('fps')} fps, over 20/33/50 ms {r['over']['20']}/{r['over']['33']}/{r['over']['50']} %, p50/p90/p99 "
            f"{r['ms']['p50']}/{r['ms']['p90']}/{r['ms']['p99']} ms, own {r.get('cpuMs')} ms (p90 {r.get('cpuP90')}), steps {r.get('cpuSim')}, "
            f"draws {r.get('cpuDraw')}, gpu {r.get('gpuMs')} ms, {r['calls']['mean']} calls, {r['triangles']['mean'] / 1e6:.2f} M triangles, "
            f"drove {r.get('driven')} m, heap {r.get('heapMB')} MB")


def parts_line(r):
    return " · ".join(f"{k} {v['ms']} ({v.get('p90', '-')})" for k, v in (r.get("parts") or {}).items())


def runs(p, url, n, cpu, headless, vsync, out):
    if headless:
        browser = gpu.launch(p)[0]
    else:
        browser = p.chromium.launch(headless=False, args=[*gpu.HARDWARE, *([] if vsync else ["--disable-gpu-vsync", "--disable-frame-rate-limit"])])
    got = []
    for i in range(n):
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
        open_menu(page, url, 0)
        if cpu != 1:
            page.context.new_cdp_session(page).send("Emulation.setCPUThrottlingRate", {"rate": cpu})
        r = city_test(page, 600000)
        r["errors"] = errors[:3]
        got.append(r)
        print(f"run {i + 1}: {line(r)}", flush=True)
        print(f"  parts ms (p90): {parts_line(r)}", flush=True)
        page.close()
    browser.close()
    for k in ("fps", "cpuMs"):
        v = [r.get(k) or 0 for r in got]
        if len(v) > 1:
            print(f"{k} {min(v)}-{max(v)}, spread {max(v) - min(v):.2f} ({(max(v) - min(v)) / max(statistics.mean(v), 1e-9) * 100:.1f} %)")
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(got, f, indent=1, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", type=int, default=0, help="full one-minute reference runs instead of the checks")
    ap.add_argument("--cpu", type=float, default=1, help="--runs with the page's processor slowed this many times")
    ap.add_argument("--headless", action="store_true", help="--runs headless on the GPU")
    ap.add_argument("--vsync", action="store_true", help="--runs with vsync on, as a player's browser")
    ap.add_argument("--json", default="", help="--runs: write the results here")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900 + 240 * args.runs * max(1, args.cpu), exit=True)  # page.evaluate has no time limit
    tmp = tempfile.mkdtemp()
    feedback.DEST = tmp
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/?line=city"
    fails = []
    try:
        with sync_playwright() as p:
            if args.runs:
                runs(p, url, args.runs, args.cpu, args.headless, args.vsync, args.json)
                return
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}")
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            open_menu(page, url, 8000)
            label = page.text_content("#btnPerfTest")
            res = city_test(page)
            card = page.text_content("#resultsCard")
            page.click("#ptSend")
            page.wait_for_function("() => document.getElementById('ptSend').textContent.includes('Sent')", timeout=20000)
            page.click("#ptMenu")
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=20000)
            after = page.evaluate("({ paused: window.cityPage.ride.game.paused, results: !document.getElementById('results').classList.contains('hidden'),"
                                  " model: window.cityPage.ride.model.userData.vehicle })")
            # (the ride on again, the menu closed: a note from it, F9)
            page.evaluate("() => { window.menu.back(); window.cityPage.ride.game.paused = false; }")
            page.wait_for_function("() => window.perfLog.n > 30", timeout=60000)
            page.keyboard.press("F9")
            page.wait_for_selector("#rpBox.show")
            page.fill("#rpNote", "city lag here")
            page.click("#rpSend")
            page.wait_for_function("() => document.getElementById('rpMsg').textContent.includes('Sent as')", timeout=20000)
            browser.close()
    finally:
        server.shutdown()
    notes = [n for _, n in feedback.notes(tmp)]
    shutil.rmtree(tmp, ignore_errors=True)
    test = next((n for n in notes if n.get("kind") == "perftest"), None)
    note = next((n for n in notes if n.get("note") == "city lag here"), None)
    print(f"the city's test: {line(res)}")
    print(f"  {res.get('trip')} of {res.get('date')} ({res.get('run')} → {res.get('head')}) from {res.get('stop')}, model {res.get('model')}")
    print(f"  parts ms (p90): {parts_line(res)}")
    if errors:
        fails.append(f"page errors: {errors[:3]}")
    if label != "Performance test (the city, line 17, 1 min)":
        fails.append(f"the menu's button says {label!r}")
    if not (res.get("city") and res.get("reference") and res.get("line") == "city" and res.get("trip") and res.get("date")
            and res.get("stop") == "Palackého náměstí" and res.get("model") == "t3h"):
        fails.append(f"the result is not the city's reference run with the detailed model: { {k: res.get(k) for k in ('city', 'reference', 'line', 'trip', 'date', 'stop', 'model')} }")
    if not (res.get("frames", 0) > 10 and res.get("driven", 0) > 5 and 0.97 <= (res.get("gameRate") or 0) <= 1.01):
        fails.append(f"the test measured no drive: {res.get('frames')} frames, {res.get('driven')} m, game rate {res.get('gameRate')}")
    rp = res.get("parts") or {}
    held = sum(v["ms"] for v in rp.values())
    if not (PARTS - {"cab", "sound"} <= set(rp) and abs(held - (res.get("cpuMs") or 0)) <= 0.3):
        fails.append(f"the result's parts {sorted(rp)} (wants {sorted(PARTS)}) hold {held:.2f} ms of its {res.get('cpuMs')} ms")
    if set(rp) - PARTS - {"mirror", "desk"}:
        fails.append(f"parts no one named: {sorted(set(rp) - PARTS - {'mirror', 'desk'})}")
    if not (0 < (res.get("cpuSim") or 0) and 0 < (res.get("cpuDraw") or 0) and res["cpuSim"] + res["cpuDraw"] <= res.get("cpuMs", 0) + 0.2):
        fails.append(f"the page's own time {res.get('cpuMs')} ms does not hold its steps {res.get('cpuSim')} and draws {res.get('cpuDraw')}")
    half = res.get("half") or {}
    if not (res.get("drawWaitMs") and half.get("fps") and (half.get("full") or {}).get("fps")):
        fails.append(f"no draw waited for or windows at half the resolution: {res.get('drawWaitMs')}, {half}")
    if "Performance test in the city" not in (card or "") or "Palackého náměstí" not in card:
        fails.append(f"the result card: {card!r}")
    if not test or test.get("line") != "city" or (test.get("perftest") or {}).get("trip") != res.get("trip"):
        fails.append(f"Send stored no perftest note of the city's run: {test and {k: test.get(k) for k in ('kind', 'line')} }")
    if after["results"] or not after["paused"] or after["model"] != "t3h":
        fails.append(f"after Back to the menu: {after}")
    if not note:
        fails.append("no note from the ride")
    else:
        perf = note.get("perf") or {}
        if not ((note.get("machine") or {}).get("gpu") and (note.get("load") or {}).get("total") and perf.get("frames", 0) > 10
                and perf.get("line") == "city" and "draw" in (perf.get("parts") or {})):
            fails.append(f"the ride's note: machine {note.get('machine')}, load {note.get('load')}, perf {perf}")
    if fails:
        sys.exit("; ".join(fails))
    print("city perf: the menu's test drives the reference run, names its parts, sends; a ride's note carries the log: pass")


if __name__ == "__main__":
    main()
