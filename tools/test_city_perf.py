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
- Back to the menu releases the test; a note from a normal ride (F9) carries the machine, the load times and the
  frame log with its parts;
- the player's performance report (src/perfReport.js): the pause panel's button once 10 s are logged opens it, the ride
  paused, showing the numbers that go; Send stores a perf note with the player's note; the menu's Graphics tab opens it
  too, and a run's end screen offers it once 30 s are logged.
--runs N: N full one-minute reference runs instead, each in a fresh page (headed, vsync off: the interval is what a
frame costs, as tools/cityframe.py; --vsync as a player's), and the spread of their numbers: how comparable two runs
on one machine are. --cpu slows the page's processor (Chromium's throttle). --headless runs them headless on the GPU.
For #1438 compare --runs 2 --traffic low with the same command plus --full-search on the same machine.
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
# the parts a city frame names (src/cityDrive.js, src/cityMain.js); 'mirror' and 'desk' are not in every frame, nor
# 'landmarks' (data without the city's landmarks file)
PARTS = {"ride", "game", "trams", "junctions", "pose", "trams pose", "camera", "cab", "sound", "weather", "tiles", "objects", "matrices", "draw",
         "traffic", "traffic pose", "cars", "people", "other"}


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def open_menu(page, url, short):
    if short:
        page.add_init_script(f"window.perfTestMs = {short}; window.perfTraceMs = 3000")
    page.goto(url, timeout=300000)
    page.wait_for_function("() => window.perfTest && window.cityPage?.ride && !document.getElementById('menu').classList.contains('hidden')",
                           timeout=300000)


def city_test(page, timeout=300000):
    # Include boarding before departure, which the frame timer deliberately excludes.
    # Sample the live batches in the page, without adding work to players' frames.
    page.evaluate("""() => {
      delete window.perfTestResult;
      const rows = window.riderSamples = [];
      window.testRides = new Map();
      let frame = 0;
      function sample() {
        if (window.perfTestResult) return;
        requestAnimationFrame(sample);
        const ride = window.ride, p = ride?.people;
        if (ride && window.perfTest.test && !testRides.has(cityPage.ride.id)) {
          const a = cityPage.ride, t = ride.traffic?.traffic;
          testRides.set(a.id, { url: a.url, model: a.model.userData.vehicle, tramDecisions: ride.trams?.tramDecisions,
            refs: [a.game, a.model, t, ride.trams].filter(Boolean).map(x => new WeakRef(x)) });
        }
        const t = ride?.traffic?.traffic;
        if (t?.trafficScan && t._carLists && t._walkTime > 0) window.scanSeen = true;
        if (++frame % 12 || !p || !ride.game.onRun || !window.perfTest.test) return;
        const { mint, detailed, simplified, mirror, near, far } = p.stats;
        let steps = 0, missing = 0;
        for (const r of p.recs) {
          if (!r.pax?.legPose || !r.mirror) continue;
          steps++;
          const f = p.near.get(r.key);
          if (!f?.mint || !f.batch.material.map || !f.batch.geometry.attributes.poseRow) missing++;
        }
        rows.push({ mint, detailed, simplified, mirror, steps, missing, legacy: near + far - (mint || 0) });
      }
      sample();
    }""")
    menu_ui.click(page, "#btnPerfTest")
    page.wait_for_function("() => window.perfTestResult", timeout=timeout)
    result, rows = page.evaluate("[window.perfTestResult, window.riderSamples]")
    result["tramDecisions"] = page.evaluate("[...testRides.values()][0]?.tramDecisions")
    if rows:
        result["riders"] = {key: [round(statistics.mean(row[key] for row in rows), 1), max(row[key] for row in rows)]
                            for key in rows[0]}
    return result



def line(r):
    return (f"{r.get('fps')} fps, over 20/33/50 ms {r['over']['20']}/{r['over']['33']}/{r['over']['50']} %, p50/p90/p99 "
            f"{r['ms']['p50']}/{r['ms']['p90']}/{r['ms']['p99']} ms, own {r.get('cpuMs')} ms (p90 {r.get('cpuP90')}), steps {r.get('cpuSim')}, "
            f"draws {r.get('cpuDraw')}, gpu {r.get('gpuMs')} ms, {r['calls']['mean']} calls, {r['triangles']['mean'] / 1e6:.2f} M triangles, "
            f"drove {r.get('driven')} m, heap {r.get('heapMB')} MB, processor score {r.get('cpuScoreBefore')} / {r.get('cpuScore')}")


def parts_line(r):
    return " · ".join(f"{k} {v['ms']} ({v.get('p90', '-')})" for k, v in (r.get("parts") or {}).items())


def runs(p, url, n, cpu, headless, vsync, out):
    if headless:
        browser = gpu.launch(p)[0]
    else:
        browser = gpu.launch(p, headless=False, args=[] if vsync else ["--disable-gpu-vsync", "--disable-frame-rate-limit"])[0]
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
        print(f"run {i + 1} ({r.get('traffic')}, tramDecisions={r['tramDecisions']}): {line(r)}", flush=True)
        print(f"  parts ms (p90): {parts_line(r)}", flush=True)
        print(f"  riders mean/peak including boarding: {r.get('riders')}", flush=True)
        page.close()
    browser.close()
    for k in ("fps", "cpuMs", "cpuScore"):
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
    ap.add_argument("--traffic", choices=("low", "medium", "high"), help="--runs: select the city's traffic level")
    ap.add_argument("--full-search", action="store_true", help="--runs: the timetable trams' full search ahead, as before #1438")
    args = ap.parse_args()
    if (args.traffic or args.full_search) and not args.runs:
        ap.error("--traffic and --full-search require --runs")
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
                if args.traffic:
                    url += f"&traffic={args.traffic}"
                if args.full_search:
                    url += "&tramDecisions=0"
                runs(p, url, args.runs, args.cpu, args.headless, args.vsync, args.json)
                return
            # (the heap read as it moves: a player's Chromium rounds it and keeps it still, #1225 step 3)
            browser, name = gpu.launch(p, args=["--enable-precise-memory-info"])
            print(f"WebGL: {name}")
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            open_menu(page, url, 8000)
            label = page.text_content("#btnPerfTest")
            res = city_test(page)
            if res["tramDecisions"] is not True:
                fails.append("the timetable trams' kept places (#1438) must be on by default")
            if res.get("traffic") != "off" and not page.evaluate("""() => {
              return window.scanSeen && document.getElementById('optTraffic').value === 'auto'
                && document.getElementById('optScale').value === '1';
            }"""):
                fails.append("the kept traffic searches did not run, or the comparison changed the menu")
            riders = res.get("riders", {})
            if not (riders and riders["steps"][1] > 0 and riders["missing"][1] == riders["legacy"][1] == 0):
                fails.append(f"textured passengers on the steps in the mirror: {riders}")
            card = page.text_content("#resultsCard")
            page.click("#ptSend")
            page.wait_for_function("() => document.getElementById('ptSend').textContent.includes('Sent')", timeout=20000)
            page.click("#ptMenu")
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=20000)
            cdp = page.context.new_cdp_session(page)
            for _ in range(2):
                cdp.send("HeapProfiler.collectGarbage")
            after = page.evaluate("""() => ({ released: !cityPage.ride && !window.ride && !cityPage.kept(),
              results: !document.getElementById('results').classList.contains('hidden'),
              rides: [...testRides.values()].map(a => [a.model, a.refs.map(x => !!x.deref())]) })""")
            print(f"after Back to the menu: {after}", flush=True)
            # Start a normal ride for the F9 note and reports.
            page.evaluate("async () => { await cityPage.begin([...testRides.values()][0].url); }")
            page.wait_for_function("() => window.perfLog.n > 30", timeout=60000)
            page.keyboard.press("F9")
            page.wait_for_selector("#rpBox.show")
            page.fill("#rpNote", "city lag here")
            page.click("#rpSend")
            page.wait_for_function("() => document.getElementById('rpMsg').textContent.includes('Sent as')", timeout=20000)
            page.wait_for_function("() => !document.getElementById('rpBox').classList.contains('show')", timeout=8000)
            # (F8: the last minute's frames as a strip over the overlay, #1225 step 2; drawn twice a second, gone with it)
            page.keyboard.press("F8")
            page.wait_for_timeout(1200)
            strip = page.evaluate("""() => { const c = document.getElementById('perfStrip'), g = c.getContext('2d');
              const px = g.getImageData(0, 0, c.width, c.height).data; let lit = 0;
              for (let i = 3; i < px.length; i += 4) if (px[i]) lit++;
              return { shown: !c.hidden, lit }; }""")
            page.keyboard.press("F8")
            page.wait_for_timeout(300)
            strip["after"] = page.evaluate("!document.getElementById('perfStrip').hidden")
            # (the tiles' files fetched since the page opened, as resource timing gave them, #1225 step 3)
            fetched = page.evaluate("async () => { const { outside, Outside } = await import('/src/perf.js'); return outside.since(new Outside().snap()).tileFetch; }")
            # (the player's performance report, #1225: the pause panel's button once the log holds 10 s of driving; the
            # dialog shows what goes and pauses the ride; Send posts it with the note)
            page.wait_for_function("() => window.perfLog.sum >= 10000", timeout=60000)
            page.keyboard.press("Escape")
            page.wait_for_selector("#pausePanel.show #btnPerfReport", state="visible", timeout=10000)
            page.click("#btnPerfReport")
            page.wait_for_selector("#prBox.show")
            report = {"shown": page.text_content("#prBox"), "paused": page.evaluate("window.cityPage.ride.game.paused")}
            page.fill("#prBox textarea", "stutters at the bridge")
            page.click("#prBox button.go")
            page.wait_for_function("() => window.perfReportSent", timeout=20000)
            page.wait_for_function("() => !document.getElementById('prBox').classList.contains('show')", timeout=8000)
            # (the menu over the ride: its Graphics tab's button, Cancel closes it with the ride as it was)
            page.click("#btnToMenu")
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=20000)
            menu_ui.click(page, "#btnPerfReportMenu")
            page.wait_for_selector("#prBox.show")
            page.click("#prBox button:not(.go)")
            report["menu"] = page.evaluate("({ open: document.getElementById('prBox').classList.contains('show'), paused: window.cityPage.ride.game.paused })")
            # (#1225 step 7: Record 30 s from the menu's Graphics tab (3 s here): back to the ride, which goes on, then the
            # dialog with the recording; Send with a note)
            menu_ui.click(page, "#btnPerfTraceMenu")
            report["rec"] = page.evaluate("""() => ({ shown: document.getElementById('prRec').classList.contains('show'),
              menu: !document.getElementById('menu').classList.contains('hidden'), paused: window.cityPage.ride.game.paused })""")
            page.wait_for_selector("#prBox.show", timeout=30000)
            report["recDialog"] = page.text_content("#prBox")
            page.fill("#prBox textarea", "recorded here")
            page.click("#prBox button.go")
            page.wait_for_function("() => window.perfTraceSent", timeout=20000)
            page.wait_for_function("() => !document.getElementById('prBox').classList.contains('show')", timeout=8000)
            # (the run's end screen offers it once the log holds 30 s: Look and send opens it)
            page.evaluate("() => { window.menu.back(); window.cityPage.ride.game.paused = false; }")
            page.wait_for_function("() => window.perfLog.sum >= 30000", timeout=90000)
            page.evaluate("() => window.cityPage.ride.game.endHere()")
            page.wait_for_selector("#resultsCard #perfSend", timeout=20000)
            page.click("#resultsCard #perfSend")
            report["end"] = page.evaluate("document.getElementById('prBox').classList.contains('show')")
            # (#1225 step 4: a ride begun far west, at Dědina, streams its start's tiles in; each tile's way is in its log)
            page.click("#prBox button:not(.go)")
            page.click("#resultsCard .row button:last-child")
            page.wait_for_selector("#menu:not(.hidden)")
            if not page.evaluate("!cityPage.ride && !window.ride && !!cityPage.kept()"):
                fails.append("finished run still live or its free ride save lost")
            page.evaluate("() => { window.cityPage.begin('?from=U554Z1P&trams=0'); }")
            page.wait_for_function("() => window.cityPage.ride?.url?.includes('U554Z1P') && window.perfLog.n > 60", timeout=120000)
            ways = page.evaluate("window.perfLog.summary().tiles")
            browser.close()
    finally:
        server.shutdown()
    notes = [n for _, n in feedback.notes(tmp)]
    shutil.rmtree(tmp, ignore_errors=True)
    test = next((n for n in notes if n.get("kind") == "perftest"), None)
    clock = ((test or {}).get("machine") or {}).get("pageTiming") or {}
    phases = [e["event"] for e in clock.get("events", [])]
    timing = ((test or {}).get("perftest") or {}).get("timing") or {}
    expected = ["warm", "run", "wait"] + (["restart", "lowWarm", "lowRun"] if res.get("traffic") != "off" else []) + ["done"]
    if not (clock.get("navigation") and phases[-len(expected):] == expected
            and timing.get("elapsedMs", 0) > 0 and timing.get("wallMs", 0) > 0):
        fails.append(f"missing test and page timing: {timing}, {clock}")
    note = next((n for n in notes if n.get("note") == "city lag here"), None)
    sent = next((n for n in notes if n.get("kind") == "perf" and n.get("note") == "stutters at the bridge"), None)
    print(f"the report shown: {' '.join(report['shown'].split())[:400]}")
    if not ("Frames per second" in report["shown"] and "WebGPU" in report["shown"] and "Where a frame's time went" in report["shown"] and report["paused"]):
        fails.append(f"the report dialog shows {report['shown']!r}, the ride paused {report['paused']}")
    if not sent or sent.get("line") != "city" or not sent.get("report") or (sent.get("perf") or {}).get("seconds", 0) < 10 \
            or not (sent.get("machine") or {}).get("gpu") or "draw" not in ((sent.get("perf") or {}).get("parts") or {}):
        fails.append(f"the report's note: {sent and {k: sent.get(k) for k in ('kind', 'line', 'report', 'perf')} }")
    traced = next((n for n in notes if n.get("kind") == "perf" and n.get("note") == "recorded here"), None)
    tr = (traced or {}).get("trace") or {}
    print(f"  Record 30 s (3 s here) from the menu: {report['rec']}; its note: {tr.get('frames')} frames over {tr.get('seconds')} s, "
          f"{len(tr.get('events') or [])} events, {len(tr.get('hitches') or [])} hitches, {len(json.dumps(tr)) // 1024} kB")
    if traced:
        print("\n".join(feedback.trace_lines(traced, most=3)))
    if not (report["rec"] == {"shown": True, "menu": False, "paused": False} and "Recorded" in report["recDialog"]
            and traced and traced.get("line") == "city" and tr.get("frames", 0) >= 60 and "draw" in (tr.get("cols") or [])
            and "trams" in (tr.get("cols") or [])):
        fails.append(f"Record 30 s from the city's menu: {report['rec']}, {traced and {k: traced.get(k) for k in ('kind', 'line')} }, {tr.get('frames')} frames, {tr.get('cols')}")
    if report["menu"] != {"open": False, "paused": True} or not report["end"]:
        fails.append(f"the report from the menu (Cancel: closed, the ride paused): {report['menu']}; from the run's end screen: {report['end']}")
    print(f"the city's test: {line(res)}")
    print(f"  {res.get('trip')} of {res.get('date')} ({res.get('run')} → {res.get('head')}) from {res.get('stop')}, model {res.get('model')}")
    print(f"  parts ms (p90): {parts_line(res)}")
    h = res.get("hitches") or {}
    print(f"  hitches: {h.get('n')}, the longest {h.get('longest')} ms; the longest's record: {(h.get('worst') or [None])[0]}")
    print(f"  the F8 strip: {strip}")
    # (#1225 step 2: every frame of 50 ms or more is a hitch, as the summary's 50 ms bin counts them, and each record says
    # where and what its frame did)
    over50 = round(res.get("frames", 0) * (res.get("over") or {}).get("50", 0) / 100)
    if (h.get("n") or 0) < over50 - 1:
        fails.append(f"{over50} frames of 50 ms or more and {h.get('n')} hitches recorded")
    for r in (h.get("worst") or []) + (h.get("last") or []):
        if not (r.get("ms", 0) > 0 and isinstance(r.get("parts"), dict) and isinstance(r.get("events"), list) and r.get("tile") and len(r.get("at") or []) == 2):
            fails.append(f"a hitch's record without its place, parts or events: {r}")
            break
    if not (strip["shown"] and strip["lit"] > 500 and not strip["after"]):
        fails.append(f"the F8 strip: {strip}")
    # (#1225 step 3: the interval outside the page's own frame, the heap's drops, the browser's long frames and the tiles'
    # files fetched; a hitch over 60 ms names the long frame over it)
    print(f"  outside {res.get('outsideMs')} ms a frame (p90 {res.get('outsideP90')}), gc {res.get('gc')}, long tasks {res.get('longTasks')}, "
          f"long frames {res.get('longFrames')}; the page's tile files: {fetched}")
    if not (res.get("outsideMs") is not None and isinstance(res.get("gc"), dict) and isinstance(res.get("longFrames"), dict)
            and isinstance(res.get("longTasks"), dict) and isinstance(res.get("tileFetch"), dict)):
        fails.append(f"the result's outside, gc, long tasks, long frames, tile files: {[res.get(k) for k in ('outsideMs', 'gc', 'longTasks', 'longFrames', 'tileFetch')]}")
    if not (fetched and fetched.get("ground", 0) > 0 and fetched.get("objects", 0) > 0 and fetched.get("ms", 0) > 0 and fetched.get("mb", 0) > 0):
        fails.append(f"the tiles' files fetched since the page opened: {fetched}")
    long_ones = [r for r in (h.get("worst") or []) if r.get("ms", 0) >= 60]
    if long_ones and not any(r.get("longFrame") for r in long_ones):
        fails.append(f"no hitch of 60 ms or more names a long frame: {long_ones[:2]}")
    g = (ways or {}).get("ground") or {}
    print(f"  a ride's start at Dědina, its tiles' ways: {ways}")
    if not (g.get("n", 0) > 0 and ways.get("start", 0) > 0 and all((g.get(k) or {}).get("max", -1) >= 0 for k in ("fetch", "worker", "queue", "wait", "make"))
            and g["total"]["ms"] >= g["fetch"]["ms"] and (ways.get("objects") or {}).get("n", 0) > 0 and ways.get("depth") and ways.get("slowest")):
        fails.append(f"the tiles' ways of a ride's start: {ways}")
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
    pacing, rear = res.get("pacing") or {}, res.get("mirror") or {}
    if not (pacing.get("frames", 0) > 10 and pacing.get("fps", 0) > 0 and pacing.get("maxMs", 0) > 0
            and pacing["frames"] >= pacing.get("over33", -1) >= pacing.get("gaps250", -1) >= 0):
        fails.append(f"the reference drive has no continuous intervals: {pacing}")
    if "mirror" in rp and not (rear.get("fresh", 0) > 0 and rear.get("freshMs") is not None):
        fails.append(f"no refreshed mirror measured: {rear}")
    held = sum(v["ms"] for v in rp.values())
    # The reference ride uses the menu's traffic level. Only a build without road data has no cars (#1193).
    needed = PARTS - {"cab", "sound"}
    if not all(os.path.isfile(os.path.join(ROOT, "data", f"city.{name}.json")) for name in ("roads", "lanes")):
        needed -= {"traffic", "traffic pose", "cars"}
    if res.get("traffic") not in (("low", "medium", "high") if "traffic" in needed else ("off",)):
        fails.append(f"the reference drive's traffic level: {res.get('traffic')}")
    if not (needed <= set(rp) and abs(held - (res.get("cpuMs") or 0)) <= 0.3):
        fails.append(f"the result's parts {sorted(rp)} (wants {sorted(needed)}) hold {held:.2f} ms of its {res.get('cpuMs')} ms")
    if set(rp) - PARTS - {"mirror", "desk", "landmarks"}:
        fails.append(f"parts no one named: {sorted(set(rp) - PARTS - {'mirror', 'desk', 'landmarks'})}")
    if not (0 < (res.get("cpuSim") or 0) and 0 < (res.get("cpuDraw") or 0) and res["cpuSim"] + res["cpuDraw"] <= res.get("cpuMs", 0) + 0.2):
        fails.append(f"the page's own time {res.get('cpuMs')} ms does not hold its steps {res.get('cpuSim')} and draws {res.get('cpuDraw')}")
    pair = res.get("trafficComparison", {})
    original, low = pair.get("baseline", {}), pair.get("low", {})
    print(f"traffic at departure: {pair}")
    if not res.get("drawWaitMs") or "half" in res or res.get("gfx"):
        fails.append("missing draw wait, an unasked switch, or unexpected resolution comparison")
    if "traffic" in needed and not (original.get("level") == res.get("traffic") == "medium" and low.get("level") == "low"
            and original.get("size") == low.get("size") == [1280, 720] and original.get("fps") and low.get("fps")
            and original.get("cars", 0) > low.get("cars", 0) > 0 and original.get("walkers", 0) > low.get("walkers", 0) > 0
            and (test or {}).get("perftest", {}).get("trafficComparison") == pair):
        fails.append(f"missing matched traffic runs: {pair}")
    g = res.get("gpu") or {}
    print(f"  GPU per pass {g}, gpuMs {res.get('gpuMs')}; compiled {res.get('compiles')}, "
          f"{sum(1 for r in h.get('worst') or [] if r.get('compile'))} of the longest hitches compiled")
    if not (g.get("timer") and (g.get("main") or {}).get("n", 0) > 0 and (g.get("mirror") or {}).get("n", 0) > 0 and res.get("gpuMs") is not None
            and ((res.get("compiles") or {}).get("page") or {}).get("n", 0) > 0):
        fails.append(f"the result's GPU per pass and programs compiled: {g}, {res.get('gpuMs')}, {res.get('compiles')}")
    if not ((res.get("cpuScoreBefore") or 0) > 0 and (res.get("cpuScore") or 0) > 0):
        fails.append(f"the result's processor score: {res.get('cpuScoreBefore')} / {res.get('cpuScore')}")
    if "Performance test in the city" not in (card or "") or "Palackého náměstí" not in card or "Processor speed" not in card:
        fails.append(f"the result card: {card!r}")
    if not test or test.get("line") != "city" or (test.get("perftest") or {}).get("trip") != res.get("trip"):
        fails.append(f"Send stored no perftest note of the city's run: {test and {k: test.get(k) for k in ('kind', 'line')} }")
    if not (res.get("heapPeakMB", 0) >= res.get("heapMB", 1) and res.get("renderPeak", {}).get("textures", 0) > 0):
        fails.append("missing peak JS heap or renderer counts")
    if (after["results"] or not after["released"] or len(after["rides"]) != (2 if pair else 1)
            or any(model != "t3h" or any(alive) for model, alive in after["rides"])):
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
    print("city perf: the menu's test drives the reference run, names its parts, sends; a ride's note carries the log; the player's "
          "report opens from the pause panel, the menu and a run's end and sends: pass")


if __name__ == "__main__":
    main()
