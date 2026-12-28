# SPDX-License-Identifier: AGPL-3.0-or-later
"""The performance log and test (src/perf.js, #350): python -P -E tools/test_perf.py [--line 17] [--runs N [--same-page]] [--headed]
    python -P -E tools/test_perf.py --switch 17,9 --times 3     # line switches in one page, memory and CPU watched
    python -P -E tools/test_perf.py --switch 17,9 --firefox --address [--no-release]

tools/serve.py's handler on a free port, the notes in a temp folder, Chromium on the GPU (tools/gpu.py). Checks:
- F9 opens the localized feedback form and pauses the game. A non-empty note carries the place, screenshot,
  captured errors, GPU, load times and frame log. The form shows its stored ID and resumes the game;
- the pause panel's performance report (src/perfReport.js, #1225) once 10 s are logged: Send stores a perf note;
- the menu's performance test (shortened to 8 s) drives, shows its result card, and Send stores a perftest note;
- with every frame held to 68 ms, the game keeps real time: several 50 ms steps a frame (#609);
- the reference test started on line 9 opens the city's reference run (line 17 from Palackého náměstí over the city's
  graph, #1308), runs there with the detailed model, and goes back to line 9.
--runs N: N full one-minute tests instead (headed, so the GPU draws as it does for a player), and the spread of
their numbers: how comparable two runs on one machine are.
--switch A,B: loads the lines in turn in one page as a player does (the menu's line choice: a navigation, with the
back/forward cache on as in a player's Chrome; Playwright turns it off by default), each
with a 20 s autopilot shift, --times rounds. After each run or load (--runs and --switch) it prints what the page
and the browser hold: the JS heap, the GPU geometries and textures three.js keeps, the main thread's busy time,
and the private memory and CPU of this browser's processes by type (Windows; the machine should be quiet, as
every Playwright browser of that kind on it is counted).
--firefox: --switch in Playwright's Firefox (its own back/forward cache on: browser.sessionhistory.max_total_viewers
-1, Firefox's default); no JS heap or main-thread time there (Chromium's DevTools protocol). --address: each line by
a new address in the same tab, as typed into the address bar, instead of the menu. --no-release: the page's
release of the graphics on leaving (src/main.js pagehide) left out, to compare.
"""
import argparse
import faulthandler
import http.server
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback  # noqa: E402
import gpu  # noqa: E402
import menu_ui  # noqa: E402  (the menu's controls in their tabs, #896)
import serve  # noqa: E402


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def menu(page, url, short):
    if short:
        page.add_init_script(f"window.perfTestMs = {short}; window.perfTraceMs = 3000")
    page.goto(url, timeout=180000)
    page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)


PS = ("Get-CimInstance Win32_Process -Filter \"Name='{exe}'\" | Where-Object {{ $_.ExecutablePath -like '*ms-playwright*' }} | "
      "ForEach-Object {{ '{{0}}|{{1}}|{{2}}|{{3}}' -f $_.ProcessId, $_.PrivatePageCount, ($_.KernelModeTime + $_.UserModeTime), $_.CommandLine }}")
EXE = "chrome.exe"  # (firefox.exe with --firefox)


def kind_of(cmd):
    """renderer, gpu, browser or other, from a process's command line (Chromium's --type=, Firefox's last word)."""
    if "-contentproc" in cmd:  # (Firefox: "... tab", "... gpu", "... rdd" ...)
        k = cmd.split()[-1].strip('"')
        return "renderer" if k == "tab" else "gpu" if k == "gpu" else "other"
    m = re.search(r"--type=([\w-]+)", cmd)
    return "browser" if not m else "renderer" if m[1] == "renderer" else "gpu" if m[1] == "gpu-process" else "other"


def procs():
    """{pid: (type, private MB, CPU s)} of Playwright's browser processes (Windows; {} elsewhere)."""
    if sys.platform != "win32":
        return {}
    out = subprocess.run(["powershell", "-NoProfile", "-Command", PS.format(exe=EXE)], capture_output=True, text=True).stdout
    got = {}
    for ln in out.splitlines():
        parts = ln.split("|", 3)
        if len(parts) == 4 and parts[0].isdigit():
            got[int(parts[0])] = (kind_of(parts[3]), int(parts[1] or 0) / 1e6, int(parts[2] or 0) / 1e7)
    return got


class Watch:
    """What the page and the browser hold after each step, and the CPU spent since the last one."""

    def __init__(self, page):
        self.attach(page)
        self.t, self.cpu, self.task = time.time(), procs(), 0.0
        self.task = self.metrics().get("TaskDuration", 0)
        print(f"{'step':24} {'heap MB':>7} {'geom':>5} {'tex':>4} {'main s':>6} | {'renderer MB':>11} {'gpu MB':>6} "
              f"{'browser MB':>10} {'pages':>5} | cores busy: renderer gpu browser")

    def attach(self, page):
        self.page = page
        try:
            self.cdp = page.context.new_cdp_session(page)
        except Exception:  # (Firefox: no DevTools protocol)
            self.cdp = None

    def metrics(self):
        if not self.cdp:
            return {}
        self.cdp.send("Performance.enable")
        return {m["name"]: m["value"] for m in self.cdp.send("Performance.getMetrics")["metrics"]}

    def step(self, name):
        m, now, cur = self.metrics(), time.time(), procs()
        mem = self.page.evaluate("window.renderer ? window.renderer.info.memory : {}")
        by = {}
        for pid, (k, mb, cpu) in cur.items():
            b = by.setdefault(k, [0.0, 0.0, 0])
            b[0] += mb
            b[1] += cpu - self.cpu.get(pid, (k, 0, cpu))[2]
            b[2] += 1
        wall = now - self.t
        # (the counter starts over with each document: after a navigation the new page's whole count)
        cur_task = m.get("TaskDuration", 0)
        task, self.task = (cur_task - self.task if cur_task >= self.task else cur_task), cur_task
        busy = " ".join(f"{by.get(k, [0, 0])[1] / wall:.2f}" for k in ("renderer", "gpu", "browser"))
        print(f"{name:24} {m.get('JSHeapUsedSize', 0) / 1e6:>7.0f} {mem.get('geometries', 0):>5} {mem.get('textures', 0):>4} "
              f"{task:>6.1f} | {by.get('renderer', [0])[0]:>11.0f} {by.get('gpu', [0])[0]:>6.0f} {by.get('browser', [0])[0]:>10.0f} "
              f"{by.get('renderer', [0, 0, 0])[2]:>5} | {busy}", flush=True)
        self.t, self.cpu = now, cur


# (what the page does when it is left, src/main.js pagehide / pageshow, kept from being registered)
NO_RELEASE = """{ const add = window.addEventListener;
  window.addEventListener = function (type, ...rest) { if (type === 'pagehide' || type === 'pageshow') return; return add.call(this, type, ...rest); }; }"""


def switch(page, url, lines, times, address=False):
    """Line after line in one page, as the menu's line choice (or a new address) loads it, each with a short
    autopilot shift."""
    base = url.split("?")[0]
    menu(page, f"{base}?line={lines[0]}", 0)
    w = Watch(page)
    w.step(f"line {lines[0]} loaded")
    for r in range(times):
        for i, ln in enumerate(lines):
            if r or i:
                if address:
                    page.goto(f"{base}?line={ln}", timeout=180000)  # (as pasted into the address bar)
                else:
                    menu_ui.select(page, "#selLine", ln)  # (a navigation: the page loads the other line's world)
                page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
                page.wait_for_timeout(3000)
                w.step(f"round {r + 1}: line {ln} loaded")
            page.evaluate("document.getElementById('optAuto').checked = true")
            page.click("#btnStart")
            page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=60000)
            page.wait_for_timeout(20000)
            w.step(f"round {r + 1}: line {ln} driven")
            page.evaluate("document.getElementById('btnToMenu').click()")
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=20000)


# every frame of the page made to take MS ms at least (a busy wait before it runs), as on a slow machine
SLOW = """(() => { window.slowFrameMs = MS;
  if (window.slowRaf) return;
  const raf = window.slowRaf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (cb) => raf(() => { const end = performance.now() + (window.slowFrameMs || 0); while (performance.now() < end); cb(performance.now()); });
})()"""


# counts the frames the page drew and those left black: after each frame that drew, eight pixels at the canvas's middle
# read back, all black on a canvas cleared after its draw (a resize clears it: the render scale's steps, #705)
BLACK = """(() => {
  if (window.blackFrames !== undefined) return;
  window.blackFrames = 0; window.drawnFrames = 0;
  const raf = window.requestAnimationFrame.bind(window), px = new Uint8Array(32);
  window.requestAnimationFrame = (cb) => raf((t) => {
    const before = window.drawCount;
    cb(t);
    if (window.drawCount === before) return;
    const gl = window.renderer.getContext();
    gl.readPixels((gl.drawingBufferWidth >> 1) - 4, gl.drawingBufferHeight >> 1, 8, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    window.drawnFrames++;
    if (px.every((v, i) => i % 4 === 3 || v === 0)) window.blackFrames++;
  });
})()"""


def canvas(page):
    return page.evaluate("[document.getElementById('gl').width, document.getElementById('gl').height]")


def perf_test(page, timeout):
    page.evaluate("delete window.perfTestResult")  # (the last run's)
    menu_ui.click(page, "#btnPerfTest")
    page.wait_for_function("() => window.perfTestResult", timeout=timeout)
    return page.evaluate("window.perfTestResult")


def send_shift_note(page):
    page.click("#btnStart")
    page.wait_for_function("() => window.game && document.body.classList.contains('shift') && window.perfLog.n > 10",
                           timeout=60000)
    button = page.is_visible("#rpBtn")
    page.keyboard.press("F9")
    page.wait_for_selector("#rpBox.show")
    paused = page.evaluate("window.game.paused")
    page.click("#rpSend")
    empty = page.text_content("#rpMsg")
    with page.expect_event("pageerror"):
        page.evaluate("() => { setTimeout(() => { throw new Error('a test error'); }); }")
    czech = page.evaluate("""async () => {
      const { setLang } = await import('/src/i18n.js');
      setLang('cs');
      const title = document.getElementById('rpTitle').textContent;
      setLang('en');
      return title;
    }""")
    page.fill("#rpNote", "jerky here")
    page.select_option("#rpKind", "city")
    page.click("#rpSend")
    page.wait_for_function("() => document.getElementById('rpMsg').textContent.includes('Sent as')", timeout=20000)
    message = page.text_content("#rpMsg")
    page.wait_for_function("() => !document.getElementById('rpBox').classList.contains('show')", timeout=8000)
    return button, paused, empty, czech, message, page.evaluate("window.game.paused")


def check_shift_note(report, note, local, fails):
    button, paused, empty, czech, message, after = report
    if not button or not paused or after:
        fails.append(f"feedback button or pause: visible {button}, paused {paused}, after {after}")
    if empty != "Write a note first." or czech != "Napište nám":
        fails.append(f"feedback form: empty {empty!r}, Czech {czech!r}")
    if not note:
        fails.append("no note stored")
        return
    if note.get("kind") != "city" or not any("a test error" in e.get("msg", "") for e in note.get("errors") or []):
        fails.append(f"the note has the wrong kind or no captured error: {note.get('kind')}, {note.get('errors')}")
    if not (note.get("tram") or {}).get("x") or not note.get("lat") or "review&at=" not in note.get("review", ""):
        fails.append("the note is missing the tram's place, latitude or review link")
    image = local / (note["id"] + ".jpg")
    jpg = image.read_bytes() if image.is_file() else b""
    if note.get("shot") != image.name or not jpg.startswith(b"\xff\xd8") or len(set(jpg[600:4000])) < 2:
        fails.append("the note has no non-blank JPEG beside it")
    if note["id"] not in (message or ""):
        fails.append("the feedback form did not show the stored ID")
    if not (note.get("machine") or {}).get("gpu"):
        fails.append("the note names no GPU")
    # (whether the browser could draw with WebGPU, #1539: asked as the note goes; tools/test_webgpu.py has the cases)
    if ((note.get("machine") or {}).get("webgpu") or {}).get("state") not in ("yes", "none", "no adapter"):
        fails.append(f"the note does not say whether there is WebGPU: {(note.get('machine') or {}).get('webgpu')}")
    if not (note.get("load") or {}).get("total"):
        fails.append("the note has no load times")
    if (note.get("perf") or {}).get("frames", 0) <= 10:
        fails.append(f"the note's frame log is empty: {note.get('perf')}")


# (#1225 step 6: the GPU's passes as the log folds them, from a context whose timer answers with the times set: three
# frames of three passes, the second one's mirror drawing nothing; a frame not logged and one paused ask nothing; a
# disjoint drops the answers pending. Without a timer a draw waited for once a second, its frame and the next not
# counted, none where the page says not to sample. A program compiled in a frame: its time in that frame's hitch)
PASSES_JS = """async () => {
  const { GpuPasses, PerfLog, compiles, watchCompiles } = await import('/src/perf.js');
  let ready = false, disjoint = false, asked = 0;
  const gl = { createQuery: () => { asked++; return {}; }, beginQuery() {}, endQuery() {}, deleteQuery() {}, QUERY_RESULT_AVAILABLE: 3, QUERY_RESULT: 4,
    getExtension: () => ({ TIME_ELAPSED_EXT: 1, GPU_DISJOINT_EXT: 2 }), getParameter: () => disjoint, getQueryParameter: (q, w) => (w === 3 ? ready : q.ns) };
  const l = new PerfLog(), g = new GpuPasses(gl);
  const pass = (name, ms) => { g.pass(name); if (g.q) g.q.q.ns = ms * 1e6; };
  const frame = (log, lm, main, mirror, keep = true) => { g.frame(log); pass('landmarks', lm); pass('main', main); g.end(); pass('mirror', mirror); g.end(keep); };
  frame(l, 0.5, 2.0, 1.0); frame(l, 0.4, 2.2, 0.9, false); frame(l, 0.6, 1.8, 1.2);
  const first = asked;
  frame(null, 9, 9, 9);
  g.paused = true; frame(l, 9, 9, 9); g.paused = false;
  const idle = asked - first, before = l.gpuSummary();
  ready = true;
  frame(l, 0.5, 3.0, 1.0);
  g.frame(l);
  const s = l.gpuSummary();
  frame(l, 7, 7, 7); disjoint = true; g.frame(l);
  const after = { main: l.gpuSummary().main.n, pending: g.pending.length };
  // (no timer)
  let reads = 0;
  const w = new GpuPasses({ createQuery() {}, getExtension: () => null, readPixels: () => { reads++; }, RGBA: 1, UNSIGNED_BYTE: 2 }), l2 = new PerfLog(), counted = [];
  for (let i = 0; i < 25; i++) {
    const now = 1000 + i * 100;
    w.frame(l2); w.pass('main'); w.end(); w.wait(now, performance.now() - 5);
    counted.push(l2.frame(now, 0, null, 0.1));
  }
  w.frame(l2, false); w.wait(4000, 0);
  // (a program compiled: two shaders, a link, its status waited for 20 ms)
  const spin = (ms) => { const t = performance.now(); while (performance.now() - t < ms); };
  const gl3 = { LINK_STATUS: 0x8B82, compileShader: () => spin(1), linkProgram: () => {}, getProgramParameter: (p, what) => { if (what === 0x8B82) spin(20); return true; } };
  const h = new PerfLog(), c0 = { ...compiles };
  watchCompiles(gl3);
  let t = 1000;
  for (let i = 0; i < 40; i++) { h.frame(t, 0, null, 1 / 60); h.spent(5); t += 16.7; }
  h.frame(t, 0, null, 1 / 60);
  gl3.compileShader(1); gl3.compileShader(2); gl3.linkProgram(3); gl3.getProgramParameter(3, gl3.LINK_STATUS); gl3.getProgramParameter(3, 0x8B86);
  h.spent(25);
  h.frame(t + 60, 0, null, 1 / 60);
  return { first, idle, before, s, after, reads, wait: l2.gpuSummary(), counted,
    compiles: { n: compiles.n - c0.n, ms: compiles.ms - c0.ms, log: h.summary(false).compiles }, hitch: h.hitch.worst[0] || null };
}"""

# (#1225's limit on the logging's own cost: under 0.2 ms a frame. Here 16 named parts, two nested, the log's frame and
# its fold with the previous frame kept for a hitch and the renderer's counts read, and three GPU passes asked on the
# page's own context (the mirror's every other frame), over 2000 frames; the answers polled a few frames later)
# (#1225 step 7: a recording as the log feeds it: 60 frames of 16.7 ms but one of 80, the parts game in each and draw
# from the 20th, a tile made after the 25th; a recording of 500 ms ends with the frame that reaches it. With ?trace's
# marks on, a part is a user-timing measure and an event a mark)
TRACE_JS = """async () => {
  const { PerfLog, FrameParts, Trace } = await import('/src/perf.js');
  const l = new PerfLog(), P = new FrameParts(), tr = new Trace(500);
  l.trace = tr;
  let t = 1000;
  for (let i = 0; i < 60; i++) {
    P.drop(); P.ms.set('game', 2);
    if (i >= 20) P.ms.set('draw', 3);
    if (i === 25) P.events.push([t + 5, 'tile', '1,2', 12.3, null]);
    if (l.frame(t, 100 + i, null, 1 / 60)) l.spent(5, 1, 2, P); else P.drop();
    t += i === 27 ? 80 : 16.7;
  }
  const M = new FrameParts();
  M.marks = true;
  M.begin('trace unit'); M.end(); M.event('tile', '9,9');
  return { out: tr.out(l), done: tr.done, measures: performance.getEntriesByName('trace unit', 'measure').length,
    marks: performance.getEntriesByName('tile 9,9', 'mark').length };
}"""

COST_JS = """async () => {
  const { PerfLog, FrameParts, GpuPasses } = await import('/src/perf.js');
  const names = ['game', 'traffic', 'crowd', 'camera', 'weather', 'sound', 'desk', 'tiles', 'objects', 'people', 'cars', 'near', 'draw', 'mirror'];
  const P = new FrameParts(), c = new PerfLog(), info = { calls: 300, triangles: 1e6 };
  c.watch({ info: { programs: [1], memory: { geometries: 5, textures: 2 } } }, () => ({ x: 0, y: 0, tile: '0,0' }));
  const g = new GpuPasses(document.getElementById('gl').getContext('webgl2')), t1 = performance.now();
  for (let f = 0; f < 2000; f++) {
    g.frame(c); g.pass('landmarks'); g.pass('main'); g.end(); g.pass('mirror'); g.end(f % 2 === 0);
    P.drop();
    for (const n of names) { P.begin(n); if (n === 'draw') { P.begin('matrices'); P.end(); P.begin('landmarks'); P.end(); } P.end(); }
    if (c.frame(1000 + f * 16.7, f, info, 1 / 60)) c.spent(1, 0.2, 0.5, P); else P.drop();
  }
  const costMs = (performance.now() - t1) / 2000;
  for (let i = 0; i < 120 && g.pending.length; i++) { await new Promise((r) => requestAnimationFrame(r)); g.poll(); }
  return { costMs, timer: !!g.ext, answered: c.gpu.passes.get('main')?.n ?? 0, left: g.pending.length };
}"""


class Kept(http.server.BaseHTTPRequestHandler):
    """Two files as a host may answer them (#339): /same.bin is asked for every time and answered 304 while its tag
    holds (the site's `no-cache`), /kept.bin may be kept an hour with no request. / is an empty page that reads them:
    the game's page may not connect to another port (its policy: connect-src 'self' https:). HTTP/1.1, as a host
    answers: Chromium asks again with a 1.0 answer's tag never (the second /same.bin came whole, 200)."""
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        if self.path == "/":
            body = b"<!doctype html><title>kept</title>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        same = self.path.startswith("/same.bin")
        hit = same and self.headers.get("If-None-Match") == '"v1"'
        self.send_response(304 if hit else 200)
        self.send_header("Cache-Control", "no-cache" if same else "max-age=3600")
        if same:
            self.send_header("ETag", '"v1"')
        body = b"" if hit else bytes(5000)
        if not hit:
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    ap.add_argument("--runs", type=int, default=0, help="full one-minute tests instead of the checks")
    ap.add_argument("--same-page", action="store_true", help="--runs one after another in one page")
    ap.add_argument("--switch", help="lines to load in turn in one page, e.g. 17,9")
    ap.add_argument("--times", type=int, default=3, help="rounds of --switch")
    ap.add_argument("--firefox", action="store_true", help="--switch in Firefox")
    ap.add_argument("--address", action="store_true", help="--switch by a new address instead of the menu")
    ap.add_argument("--no-release", action="store_true", help="--switch without the page's release on leaving")
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    faulthandler.dump_traceback_later(600 + 120 * args.runs + (240 * args.times if args.switch else 0), exit=True)
    tmp = tempfile.mkdtemp()
    feedback.DEST = tmp
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/?line={args.line}"
    fails = []
    try:
        with sync_playwright() as p:
            if args.switch and args.firefox:
                global EXE
                EXE = "firefox.exe"
                browser = gpu.in_english(p.firefox.launch(headless=False, firefox_user_prefs={"browser.sessionhistory.max_total_viewers": -1}))
                name = gpu.renderer(browser)
            elif args.switch:
                # (Playwright turns the back/forward cache off; a player's Chrome keeps the left page there, and that
                # is what a line switch may pile up)
                browser = gpu.in_english(p.chromium.launch(headless=False, args=gpu.HARDWARE, ignore_default_args=["--disable-back-forward-cache"]))
                name = gpu.renderer(browser)
            else:
                browser, name = gpu.launch(p, headless=not (args.headed or args.runs))
            print(f"WebGL: {name}")
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            if args.switch:
                if args.no_release:
                    page.add_init_script(NO_RELEASE)
                switch(page, url, args.switch.split(","), args.times, args.address)
                browser.close()
                return
            if args.runs:
                watch = None
                runs = []
                for i in range(args.runs):
                    # (a fresh page each run, as a player opens it; --same-page: the runs one after another in one
                    # page, which shows what a page carries over from shift to shift)
                    if i == 0 or not args.same_page:
                        if i:
                            page.close()
                            page = browser.new_page(viewport={"width": 1280, "height": 720})
                        menu(page, url, 0)
                        if watch:
                            watch.attach(page)
                    watch = watch or Watch(page)
                    r = perf_test(page, 120000)
                    runs.append(r)
                    print(f"run {i + 1}: {r['fps']} fps, over 20/33/50 ms {r['over']['20']}/{r['over']['33']}/{r['over']['50']} %, "
                          f"p50/p90/p99 {r['ms']['p50']}/{r['ms']['p90']}/{r['ms']['p99']} ms, cpu {r.get('cpuMs')} ms, gpu {r.get('gpuMs')} ms, "
                          f"{r['calls']['mean']} calls, {r['triangles']['mean'] / 1e6:.2f} M triangles, heap {r.get('heapMB')} MB"
                          + (f", first 300 m over 33 ms {r['first300']['over33']} % of {r['first300']['frames']}" if r.get("first300") else ""))
                    watch.step(f"run {i + 1}")
                    page.click("#ptMenu")
                fps = [r["fps"] for r in runs]
                if len(fps) > 1:
                    print(f"fps {min(fps)}-{max(fps)}, spread {max(fps) - min(fps):.1f} ({(max(fps) - min(fps)) / statistics.mean(fps) * 100:.1f} %)")
                browser.close()
                return
            menu(page, url, 8000)
            report = send_shift_note(page)
            # (the player's performance report, #1225: the pause panel's button once 10 s are logged, Send with no note)
            page.wait_for_function("() => window.perfLog.sum >= 10000", timeout=60000)
            page.keyboard.press("Escape")
            page.wait_for_selector("#pausePanel.show #btnPerfReport", state="visible", timeout=10000)
            page.click("#btnPerfReport")
            page.wait_for_selector("#prBox.show")
            page.click("#prBox button.go")
            page.wait_for_function("() => window.perfReportSent", timeout=20000)
            page.wait_for_function("() => !document.getElementById('prBox').classList.contains('show')", timeout=8000)
            # (#1225 step 7: Record 30 s from the pause panel (3 s here): the shift goes on, the seconds left shown, then
            # the dialog with the recording; Send with no note)
            page.click("#pausePanel #btnPerfTrace")
            recording = page.evaluate("""() => ({ shown: document.getElementById('prRec').classList.contains('show'), text: document.getElementById('prRec').textContent,
              paused: window.game.paused, button: !document.getElementById('btnPerfTrace').hidden })""")
            page.wait_for_selector("#prBox.show", timeout=30000)
            recording["dialog"] = page.text_content("#prBox")
            page.click("#prBox button.go")
            page.wait_for_function("() => window.perfTraceSent", timeout=20000)
            page.wait_for_function("() => !document.getElementById('prBox').classList.contains('show')", timeout=8000)
            traced_unit = page.evaluate(TRACE_JS)
            page.evaluate("document.getElementById('btnToMenu').click()")
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=20000)
            size = canvas(page)
            page.evaluate(BLACK)
            res = perf_test(page, 120000)
            page.wait_for_timeout(600)  # (the frames after the test's end: the canvas back at its size, drawn)
            size_after = canvas(page)
            black = page.evaluate("[window.blackFrames, window.drawnFrames]")
            card = page.text_content("#resultsCard")
            page.click("#ptSend")
            page.wait_for_function("() => document.getElementById('ptSend').textContent.includes('Sent')", timeout=20000)
            # frames held to 68 ms each (the maintainer's N100 nettop): the game still keeps real time (#609)
            page.click("#ptMenu")
            page.evaluate(SLOW.replace("MS", "68"))
            page.select_option("#optTraffic", "low", force=True)
            slow = perf_test(page, 120000)
            if "trafficComparison" in slow or slow.get("traffic") != "low":
                fails.append("a test already on Low replayed the same traffic")
            page.evaluate("window.slowFrameMs = 0")
            # the reference run from another line: the city's, line 17 with the detailed model, then back to the line left (#1308)
            page.click("#ptMenu")
            # (the log alone: a first frame after a gap is not counted; two frames of 4 and 6 ms of the page's own)
            own = page.evaluate("""async () => {
              const { PerfLog } = await import('/src/perf.js'), l = new PerfLog();
              const first = l.frame(1000, 0, null, 0.016);
              for (const [t, ms] of [[1016, 4], [1033, 6]]) if (l.frame(t, 0, null, 0.016)) l.spent(ms);
              const s = l.summary();
              return { first, frames: s.frames, cpuMs: s.cpuMs, cpuP90: s.cpuP90 };
            }""")
            pacing = page.evaluate("""async () => {
              const { PerfLog } = await import('/src/perf.js'), l = new PerfLog();
              l.frame(1000, 0, null, 0, 900);
              l.frame(1020, 1, null, .02, 1000);
              l.frame(1270, 2, null, .1, 1020); // long but consecutive
              l.frame(3000, 3, null, 0, 2980); // paused in between
              l.frame(3030, 4, null, .03, 3000);
              l.mirror(true, 4); l.mirror(false, .5); l.mirror(true, 6);
              const s = l.summary(false);
              l.reset(); l.frame(4000, 5, null, 0); l.frame(4020, 6, null, .02);
              const clean = l.summary(false);
              return [s.frames, s.pacing, s.mirror, !!clean.pacing, !!clean.mirror];
            }""")
            stalls = page.evaluate("""async () => {
              const { PerfLog, FrameParts, PageClock } = await import('/src/perf.js');
              const l = new PerfLog(), parts = new FrameParts();
              l.frame(1000, 0, null, 0, 900);
              l.frame(1020, 1, null, .02, 1000);
              parts.ms.set('traffic', 8); l.spent(12, 8, 0, parts);
              l.frame(4020, 2, null, .1, 1020);
              parts.ms.set('draw', 2100); l.spent(2200, 0, 2100, parts);
              l.frame(6520, 3, null, .1, 4020);
              l.frame(11000, 4, null, 0, 10980); // a pause
              const s = l.summary(false);
              l.reset(); l.frame(1000, 0, null, 0, 900); l.frame(7000, 1, null, .1, 1000);
              const c = new PageClock(100, 1000, false);
              c.tick(3100, 4000, false); c.tick(3200, 4100, true, 'hidden');
              c.tick(8800, 9700, false, 'visible'); c.phase = 'run';
              c.tick(9050, 11700, false);
              const t = c.snapshot();
              return [s.frames, s.cpuMs, s.hitches.worst.map(r => [r.ms, r.own, r.outside, r.parts]),
                l.summary(false).hitches.longest, t.hiddenMs, t.count, t.gaps.map(g => [g.phase, g.ms, g.wallMs])];
            }""")
            # (the frame's named parts, #1225: a part inside another taken off the outer one; the frames a part did
            # not run in counted as 0; ten frames, `b` in one of them)
            parts = page.evaluate("""async () => {
              const { PerfLog, FrameParts } = await import('/src/perf.js'), l = new PerfLog(), P = new FrameParts();
              const spin = (ms) => { const t = performance.now(); while (performance.now() - t < ms); };
              l.frame(1000, 0, null, 0.016);
              for (let i = 0; i < 10; i++) {
                P.drop();
                const t0 = performance.now();
                P.begin('a'); spin(2); if (i === 3) { P.begin('b'); spin(3); P.end(); } P.end();
                if (l.frame(1016 + i * 16, 0, null, 0.016)) l.spent(performance.now() - t0, 0, 0, P);
              }
              // (the recorder's own cost a frame: 16 parts, two of them nested, the log's frame and its fold with the
              // previous frame kept for a hitch and the renderer's counts read, over 5000 frames)
              const names = ['game', 'traffic', 'crowd', 'camera', 'weather', 'sound', 'desk', 'tiles', 'objects', 'people', 'cars', 'near', 'draw', 'mirror'];
              const c = new PerfLog(), info = { calls: 300, triangles: 1e6 }, t1 = performance.now();
              c.watch({ info: { programs: [1], memory: { geometries: 5, textures: 2 } } }, () => ({ x: 0, y: 0, tile: '0,0' }));
              for (let f = 0; f < 5000; f++) {
                P.drop();
                for (const n of names) { P.begin(n); if (n === 'draw') { P.begin('matrices'); P.end(); P.begin('landmarks'); P.end(); } P.end(); }
                if (c.frame(1000 + f * 16.7, f, info, 1 / 60)) c.spent(1, 0.2, 0.5, P); else P.drop();
              }
              return { parts: l.summary().parts, left: P.ms.size, costMs: (performance.now() - t1) / 5000 };
            }""")
            # (a hitch's record, #1225 step 2: 100 frames of 16.7 ms, then one whose own time was 45 ms (40 of it the draw),
            # that made a program, two geometries and a ground tile, and after it an interval of 80 ms with a tile's objects
            # made between the frames; at 120 Hz a 30 ms interval is one too, over 3 medians)
            hitch = page.evaluate("""async () => {
              const { PerfLog, FrameParts } = await import('/src/perf.js'), l = new PerfLog(), P = new FrameParts();
              const gl = { programs: [1], memory: { geometries: 10, textures: 5 } };
              l.watch({ info: gl }, () => ({ x: 1.2, y: 2.6, tile: '3,4' }));
              const run = (log, n, dt, end) => {
                let t = end - n * dt;
                log.frame(t - dt, 0, null, 1 / 60);
                for (let i = 0; i < n; i++) { t += dt; P.drop(); if (log.frame(t, i, null, 1 / 60)) { P.ms.set('a', 1); log.spent(2, 0, 0, P); } }
                return t;
              };
              const t = run(l, 100, 16.7, performance.now() - 96.7);
              l.frame(t + 16.7, 500, null, 1 / 60);
              gl.programs.push(2); gl.memory.geometries += 2;
              P.drop(); P.event('tile', '5,6', 12.34); P.ms.set('draw', 40); P.ms.set('game', 0.2);
              l.spent(45, 0, 40, P);
              P.event('objects', '5,6', 3, 17);
              l.frame(performance.now(), 501, null, 1 / 60);
              const fast = new PerfLog(), t2 = run(fast, 100, 8.33, performance.now() - 40);
              fast.frame(t2 + 30, 0, null, 1 / 120);
              const s = l.summary(), f = fast.summary();
              return { n: s.hitches.n, rec: s.hitches.worst[0], same: JSON.stringify(s.hitches.last[0]) === JSON.stringify(s.hitches.worst[0]),
                med: l.med, fast: f.hitches.n, fastMs: f.hitches.longest };
            }""")
            # (#1225 step 3: the browser's records as the log reads them: a long task, a long frame with two scripts, a
            # ground tile's file from the cache and an objects file over the wire, another file left out)
            beyond = page.evaluate("""async () => {
              const { Outside, cameBy, fileKind } = await import('/src/perf.js'), o = new Outside(), s0 = o.snap();
              o.types = ['longtask', 'long-animation-frame', 'resource'];
              o.origin = 'http://h';
              o.task({ startTime: 1000, duration: 80 });
              o.frame({ startTime: 990, duration: 120, renderStart: 1090, blockingDuration: 70, scripts: [
                { invoker: 'FrameRequestCallback', sourceURL: 'http://h/src/main.js', sourceFunctionName: 'frame', duration: 90 },
                { invoker: 'Response.arrayBuffer.then', sourceURL: 'http://h/src/tileObjects.js?v=1', sourceFunctionName: '', duration: 12 }] });
              o.fetched({ name: 'http://h/data/tiles/1_2.ground.bin?d=ab', transferSize: 0, decodedBodySize: 1000, duration: 30 });
              o.fetched({ name: 'http://h/data/tiles/1_2.objects.bin?d=ab', transferSize: 250000, decodedBodySize: 250000, duration: 120 });
              o.fetched({ name: 'http://h/data/city.graph.json', transferSize: 9, decodedBodySize: 9, duration: 5 });
              // (#339: every file by how it came: answered unchanged with the status, and without it by its sizes; a
              // tile's file from before the watch started counts as a file and as no ride's tile; another origin's)
              o.fetched({ name: 'http://h/src/main.js', transferSize: 300, encodedBodySize: 40000, decodedBodySize: 90000, responseStatus: 304, duration: 40 });
              o.fetched({ name: 'http://h/src/game.js', transferSize: 300, encodedBodySize: 40000, decodedBodySize: 90000, duration: 60 });
              o.t0 = 500;
              o.fetched({ name: 'http://h/data/tiles/1_3.ground.bin', startTime: 100, transferSize: 300, encodedBodySize: 5000, decodedBodySize: 9000, responseStatus: 304, duration: 20 });
              o.fetched({ name: 'https://cdn.example/three.module.js', transferSize: 0, decodedBodySize: 0, duration: 10 });
              const kinds = ['http://h/', 'http://h/index.html', 'http://h/data/tram.gtfs.zip', 'http://h/timetables/index.json', 'http://h/assets/t3/body.glb',
                'http://h/favicon.png', 'http://other/src/a.js'].map((n) => fileKind(n, 'http://h'));
              const by = [{ transferSize: 0, decodedBodySize: 5 }, { transferSize: 0, decodedBodySize: 0 }, { transferSize: 900, encodedBodySize: 600, responseStatus: 200 },
                { transferSize: 300, encodedBodySize: 600, responseStatus: 200 }, { transferSize: 300, encodedBodySize: 600 }].map(cameBy);
              return { since: o.since(s0), during: o.during(1050, 1100), none: o.during(2000, 2100), kinds, by };
            }""")
            # (#339: how a file came, as this browser's own records say it: downloaded, then answered unchanged; kept
            # by the cache, then read from it with no request)
            kept = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Kept)
            threading.Thread(target=kept.serve_forever, daemon=True).start()
            side = browser.new_page()  # (a context of its own: its cache holds only these two files)
            side.goto(f"http://127.0.0.1:{kept.server_port}/")
            records = side.evaluate("""async () => {
              const out = {};
              for (const f of ['same.bin', 'kept.bin']) {
                out[f] = [];
                for (let k = 0; k < 2; k++) {
                  const url = `${location.origin}/${f}`, n0 = performance.getEntriesByName(url).length;
                  await (await fetch(url)).arrayBuffer();
                  let e = null;
                  for (let i = 0; i < 50 && !e; i++) { e = performance.getEntriesByName(url)[n0] ?? null; if (!e) await new Promise((ok) => setTimeout(ok, 20)); }
                  const rec = e && { transferSize: e.transferSize, encodedBodySize: e.encodedBodySize, decodedBodySize: e.decodedBodySize };
                  if (rec && e.responseStatus !== undefined) rec.responseStatus = e.responseStatus;
                  out[f].push(rec);
                }
              }
              return out;
            }""")
            side.close()
            kept.shutdown()
            came = page.evaluate("""async (records) => {
              const { cameBy } = await import('/src/perf.js'), out = {};
              for (const f in records) out[f] = records[f].map((e) => e ? [cameBy(e), e.responseStatus ?? null, e.transferSize, e.encodedBodySize] : null);
              return out;
            }""", records)
            # (#1225 step 4: the tiles' ways as the log folds them: a ground tile made before the first frame (the start's
            # window), another and a tile's objects after it; the queue's depth read each counted frame)
            ways = page.evaluate("""async () => {
              const { PerfLog } = await import('/src/perf.js'), l = new PerfLog();
              l.watch({ info: { programs: [], memory: { geometries: 0, textures: 0 } } }, null, (d) => { d[0] = 3; d[1] = 1; d[2] = 2; });
              l.tileWay('ground', { key: 'a', fetch: 50, worker: 30, queue: 10, wait: 16, make: 4, total: 110 });
              l.frame(1000, 0, null, 1 / 60); l.frame(1016.7, 1, null, 1 / 60);
              l.tileWay('ground', { key: 'b', fetch: 80, worker: 40, queue: 0, wait: 33, make: 6, total: 159 });
              l.tileWay('objects', { key: 'b', fetch: 60, models: 0, make: 12, total: 72 });
              return l.summary().tiles;
            }""")
            # (#1225 step 5: the processor score, three as the machine is and three with Chromium slowing the page's
            # processor 4 times: a quarter, within what a busy machine moves it)
            three = "async () => { const { cpuScore } = await import('/src/perf.js'); return [cpuScore(), cpuScore(), cpuScore()]; }"
            scores = page.evaluate(three)
            cdp = page.context.new_cdp_session(page)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            slowed = page.evaluate(three)
            cost4 = page.evaluate(COST_JS)  # (the logging's own cost with the processor slowed, #1225 step 6)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
            cdp.detach()
            cost = page.evaluate(COST_JS)
            passes = page.evaluate(PASSES_JS)
            page.goto(url.split("?")[0] + "?line=9", timeout=180000)
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
            page.evaluate("document.getElementById('optModel').value = 'simple'")
            menu_ui.click(page, "#btnPerfRef")
            page.wait_for_function("() => window.perfTestResult", timeout=240000)
            ref = page.evaluate("window.perfTestResult")
            ref_title = page.text_content("#resultsCard h1")
            page.click("#ptMenu")
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden') && document.getElementById('selLine')", timeout=180000)
            back = page.evaluate("new URLSearchParams(location.search).get('line')")
            browser.close()
    finally:
        server.shutdown()
    notes = [n for _, n in feedback.notes(tmp)]
    reports = [n for n in notes if n.get("note") == "jerky here"]
    note = reports[0] if len(reports) == 1 else None
    check_shift_note(report, note, Path(tmp) / "local", fails)
    shutil.rmtree(tmp, ignore_errors=True)
    test = next((n for n in notes if n.get("kind") == "perftest"), None)
    sent = next((n for n in notes if n.get("kind") == "perf" and n.get("report") and not n.get("trace")), None)
    traced = next((n for n in notes if n.get("kind") == "perf" and n.get("trace")), None)
    if not sent or str(sent.get("line")) != args.line or (sent.get("perf") or {}).get("seconds", 0) < 10 or not (sent.get("machine") or {}).get("gpu"):
        fails.append(f"the pause panel's performance report stored no perf note of the shift: {sent and {k: sent.get(k) for k in ('line', 'perf')} }")
    print(json.dumps({"result": res, "note": {k: (note or {}).get(k) for k in ("machine", "load", "perf")},
                      "test": (test or {}).get("perftest")}, ensure_ascii=False)[:2000])
    print(f"68 ms frames: {slow.get('fps')} fps, game time per real second {slow.get('gameRate')}, frames of several steps {slow.get('multiStep')} %; "
          f"unslowed: {res.get('gameRate')}, {res.get('multiStep')} %")
    if not (0.97 <= (slow.get("gameRate") or 0) <= 1.01 and (slow.get("multiStep") or 0) > 90):
        fails.append(f"68 ms frames do not keep real time: {slow.get('gameRate')}, several steps in {slow.get('multiStep')} % of frames")
    if not (0.97 <= (res.get("gameRate") or 0) <= 1.01):
        fails.append(f"the game's time against real time {res.get('gameRate')}")
    # (the page's own time a frame: within the frames' interval; the 68 ms frames wait outside the page's frame,
    # as a slow GPU or display does, so theirs stays far under their interval)
    print(f"the page's own time a frame: {res.get('cpuMs')} ms (9 in 10 within {res.get('cpuP90')}) of {1000 / max(res.get('fps', 0), 1e-9):.1f}; "
          f"68 ms frames: {slow.get('cpuMs')} ms; the log's own: {own}")
    if not (0 < (res.get("cpuMs") or 0) <= 1000 / max(res.get("fps", 0), 1e-9) and res.get("cpuP90", -1) >= 0):
        fails.append(f"the page's own time a frame {res.get('cpuMs')} ms is not within the interval of {res.get('fps')} fps")
    if not (0 < (slow.get("cpuMs") or 0) < 500 / max(slow.get("fps", 0), 1e-9)):  # (under half their interval)
        fails.append(f"68 ms frames: the page's own time {slow.get('cpuMs')} ms of {slow.get('fps')} fps counts the wait outside it")
    pair = res.get("trafficComparison", {})
    original, low = pair.get("baseline", {}), pair.get("low", {})
    print(f"of it the steps {res.get('cpuSim')} ms, the draws' calls {res.get('cpuDraw')} ms; a draw waited for {res.get('drawWaitMs')} ms; "
          f"traffic comparison {pair}; the canvas {size} -> {size_after}")
    if not (0 < (res.get("cpuSim") or 0) and 0 < (res.get("cpuDraw") or 0) and res["cpuSim"] + res["cpuDraw"] <= res.get("cpuMs", 0) + 0.2):
        fails.append(f"the page's own time {res.get('cpuMs')} ms does not hold its steps {res.get('cpuSim')} and draws {res.get('cpuDraw')}")
    if not (res.get("drawWaitMs") or 0) >= (res.get("cpuDraw") or 1e9) * 0.5:
        fails.append(f"a draw waited for {res.get('drawWaitMs')} ms is under the draws' calls {res.get('cpuDraw')} ms")
    # (the test changes the canvas's size five times: no frame of it is left black, #705)
    print(f"frames left black over the test: {black[0]} of {black[1]} drawn")
    if black[0] or black[1] < 100:
        fails.append(f"{black[0]} of {black[1]} drawn frames were left black (a canvas resized after its draw)")
    if not (original.get("fps") and low.get("fps") and original.get("level") == "medium" and low.get("level") == "low"
            and original.get("size") == low.get("size") == size and "half" not in res):
        fails.append(f"no departure replay with low traffic at {size}: {pair}")
    if size_after != size:
        fails.append(f"the canvas is {size_after} after the test, {size} before")
    pa, pb = (parts.get("parts") or {}).get("a") or {}, (parts.get("parts") or {}).get("b") or {}
    print(f"named parts of ten frames: {parts}; the reference's: {ref.get('parts')}")
    if not (1.9 <= pa.get("ms", 0) <= 2.6 and 0.25 <= pb.get("ms", 0) <= 0.4 and pb.get("p90") == 0 and 2.9 <= pb.get("max", 0) <= 4
            and parts.get("left") == 0 and list(parts.get("parts") or {})[:2] == ["a", "b"]):
        fails.append(f"the named parts of ten frames (a 2 ms in each, b 3 ms inside it in one): {parts}")
    if not 0 < parts.get("costMs", 1) < 0.05:  # (#1225's limit is 0.2 ms a frame)
        fails.append(f"the named parts cost {parts.get('costMs')} ms a frame")
    rec = hitch.get("rec") or {}
    print(f"a hitch's record: {hitch}")
    events = [(e.get("kind"), e.get("id"), e.get("ms"), e.get("n")) for e in rec.get("events") or []]
    if not (hitch.get("n") == 1 and hitch.get("same") and hitch.get("med") == 17 and 75 <= rec.get("ms", 0) <= 100 and rec.get("own") == 45
            and rec.get("parts") == {"draw": 40} and rec.get("made") == {"programs": 1, "geometries": 2} and rec.get("at") == [1, 3]
            and rec.get("tile") == "3,4" and rec.get("s") == 500 and rec.get("stepped") == 17
            and events == [("tile", "5,6", 12.3, None), ("objects", "5,6", 3, 17)]):
        fails.append(f"a hitch's record: {hitch}")
    if not (hitch.get("fast") == 1 and 29 <= hitch.get("fastMs", 0) <= 31):
        fails.append(f"at 120 Hz a 30 ms interval is no hitch: {hitch.get('fast')}, {hitch.get('fastMs')} ms")
    if "hitches" not in res or "hitches" not in ref:
        fails.append("the test's results carry no hitches")
    want = {"longTasks": {"n": 1, "ms": 80, "max": 80},
            "longFrames": {"n": 1, "ms": 120, "blocking": 70, "render": 20, "max": 120,
                           "scripts": {"FrameRequestCallback frame (main.js)": {"ms": 90, "n": 1}, "Response.arrayBuffer.then (tileObjects.js)": {"ms": 12, "n": 1}}},
            "tileFetch": {"n": 2, "ground": 1, "objects": 1, "cached": 1, "mb": 0.3, "ms": 75, "p90": 120, "max": 120},
            "files": {"tiles": {"cache": 1, "same": 1, "new": 1, "mb": 0.3, "sameMs": 20, "newMs": 120},
                      "data": {"cache": 0, "same": 0, "new": 1, "mb": 0, "sameMs": 0, "newMs": 5},
                      "code": {"cache": 0, "same": 2, "new": 0, "mb": 0, "sameMs": 100, "newMs": 0},
                      "other": {"cache": 0, "same": 0, "new": 0, "unknown": 1, "mb": 0, "sameMs": 0, "newMs": 0}}}
    during = {"longTask": 80, "longFrame": {"ms": 120, "blocking": 70, "render": 20,
                                            "scripts": {"FrameRequestCallback frame (main.js)": 90, "Response.arrayBuffer.then (tileObjects.js)": 12}}}
    print(f"the browser's records as read (#1225 step 3): {beyond}; the test's: outside {res.get('outsideMs')} ms, gc {res.get('gc')}, "
          f"long frames {res.get('longFrames')}, tile files {res.get('tileFetch')}")
    if beyond.get("since") != want or beyond.get("during") != during or beyond.get("none") != {}:
        fails.append(f"the browser's records as read: {beyond}")
    if (beyond.get("kinds") != ["code", "code", "timetable", "timetable", "assets", "other", "other"]
            or beyond.get("by") != ["cache", None, "new", "same", "same"]):
        fails.append(f"a file's kind and how it came, from its record (#339): {beyond.get('kinds')}, {beyond.get('by')}")
    print(f"how a file came, by this browser's records (#339; how, status, over the wire, body): {came}")
    if [[x and x[0] for x in came.get(f) or []] for f in ("same.bin", "kept.bin")] != [["new", "same"], ["new", "cache"]]:
        fails.append(f"a file downloaded, then answered unchanged; one kept, then read from the cache: {came}")
    # (a player's Chromium rounds its heap and keeps it still: no collections counted, said as gc null)
    if "outsideMs" not in res or res.get("gc", "absent") is not None or "longFrames" not in res:
        fails.append(f"the test's result: outside {res.get('outsideMs')}, gc {res.get('gc', 'absent')}, long frames {res.get('longFrames')}")
    g = (ways or {}).get("ground") or {}
    print(f"the tiles' ways as folded (#1225 step 4): {ways}; the test's: {res.get('tiles')}")
    if not (g.get("n") == 2 and g.get("fetch") == {"ms": 65, "p90": 80, "max": 80} and g.get("total", {}).get("max") == 159
            and (ways.get("objects") or {}).get("n") == 1 and ways.get("start") == 1
            and ways.get("depth") == {"jobs": {"mean": 3, "max": 3}, "ready": {"mean": 1, "max": 1}, "objects": {"mean": 2, "max": 2}}
            and [s.get("key") for s in ways.get("slowest") or []] == ["b", "a"]):
        fails.append(f"the tiles' ways as folded: {ways}")
    mid = lambda v: sorted(v)[1]  # noqa: E731
    print(f"the processor score (#1225 step 5): {scores}, slowed 4 times {slowed}, the ratio {mid(scores) / max(mid(slowed), 1):.2f}; "
          f"the test's {res.get('cpuScoreBefore')} / {res.get('cpuScore')}, the reference's {ref.get('cpuScoreBefore')} / {ref.get('cpuScore')}")
    if not (min(scores) > 0 and max(scores) <= 1.5 * min(scores) and 2.5 <= mid(scores) / max(mid(slowed), 1) <= 6):
        fails.append(f"the processor score: {scores}, slowed 4 times {slowed}")
    if not all((r.get(k) or 0) > 0 for r in (res, ref) for k in ("cpuScoreBefore", "cpuScore")) or "Processor speed" not in (card or ""):
        fails.append(f"the test's processor scores: {res.get('cpuScoreBefore')} / {res.get('cpuScore')}, the reference's "
                     f"{ref.get('cpuScoreBefore')} / {ref.get('cpuScore')}, on the card {'Processor speed' in (card or '')}")
    if not ((sent or {}).get("perf") or {}).get("cpuScore") or not ((note or {}).get("perf") or {}).get("cpuScore"):
        fails.append("a note's perf has no processor score")
    # (step 6: the GPU's passes as folded; the test's and the reference's per pass, the note's; the programs compiled)
    gs = passes.get("s") or {}
    print(f"the GPU's passes as folded (#1225 step 6): {gs}; without a timer {passes.get('wait')} ({passes.get('reads')} read back); "
          f"compiled {passes.get('compiles')}, its hitch {passes.get('hitch')}")
    if not (passes.get("first") == 9 and passes.get("idle") == 0 and passes.get("before") is None and gs.get("timer") is True
            and gs.get("main") == {"n": 4, "ms": 2.25, "p50": 2.0, "p90": 3.0, "max": 3.0}
            and (gs.get("landmarks") or {}).get("n") == 4 and (gs.get("landmarks") or {}).get("ms") == 0.5
            and (gs.get("mirror") or {}).get("n") == 3 and (gs.get("mirror") or {}).get("ms") == 1.07
            and (gs.get("draw") or {}).get("n") == 3 and (gs.get("draw") or {}).get("p50") == 2.5 and (gs.get("draw") or {}).get("ms") == 2.5
            and passes.get("after") == {"main": 4, "pending": 0}):
        fails.append(f"the GPU's passes as folded: {passes}")
    counted, wt = passes.get("counted") or [], (passes.get("wait") or {})
    if not (passes.get("reads") == 3 and wt.get("timer") is False and (wt.get("wait") or {}).get("n") == 3
            and [i for i, c in enumerate(counted) if not c] == [0, 1, 10, 11, 20, 21]):
        fails.append(f"the draws waited for without a timer: {passes.get('reads')} read back, {wt}, frames not counted {[i for i, c in enumerate(counted) if not c]}")
    pc, ph = passes.get("compiles") or {}, passes.get("hitch") or {}
    if not (pc.get("n") == 1 and 20 <= pc.get("ms", 0) < 60 and (pc.get("log") or {}).get("n") == 1 and (ph.get("compile") or 0) >= 20):
        fails.append(f"a program compiled: {pc}, its hitch {ph}")
    rg, ng = res.get("gpu") or {}, ((note or {}).get("perf") or {}).get("gpu") or {}
    print(f"the test's GPU per pass: {rg}, gpuMs {res.get('gpuMs')}, low traffic {low.get('gpuMs')}; the reference's {ref.get('gpu')}; "
          f"the note's {ng}; compiled {res.get('compiles')}")
    if not (rg.get("timer") and (rg.get("main") or {}).get("n", 0) > 0 and (rg.get("draw") or {}).get("n", 0) > 0
            and res.get("gpuMs") == rg["draw"]["p50"] and low.get("gpuMs") is not None and original.get("gpuMs") is not None
            and ((ref.get("gpu") or {}).get("main") or {}).get("n", 0) > 0 and (ng.get("main") or {}).get("n", 0) > 0):
        fails.append(f"the GPU per pass: the test's {rg} (gpuMs {res.get('gpuMs')}), the reference's {ref.get('gpu')}, the note's {ng}")
    if not ((res.get("compiles") or {}).get("page") or {}).get("n", 0) > 0:
        fails.append(f"no program compiled on the page: {res.get('compiles')}")
    print(f"the logging's own cost a frame (16 parts, the log, three GPU passes): {cost}; the processor slowed 4 times: {cost4}")
    if not (cost.get("costMs", 1) < 0.2 and cost4.get("costMs", 1) < 0.2 and cost.get("timer") and cost.get("answered", 0) > 0):
        fails.append(f"the logging's own cost: {cost}, slowed {cost4}")
    # (step 7: the recording as folded, and the marks; Record 30 s on the line's page, its note and what feedback.py prints)
    tu, tout = traced_unit or {}, (traced_unit or {}).get("out") or {}
    rows = tout.get("rows") or []
    lines = feedback.trace_lines({"id": "fb-unit", "line": "17", "machine": {"gpu": "Test GPU"}, "trace": tout})
    print(f"a recording as folded (#1225 step 7): {tout.get('frames')} frames over {tout.get('seconds')} s, columns {tout.get('cols')}, "
          f"events {tout.get('events')}, hitches {[(h.get('t'), h.get('ms')) for h in tout.get('hitches') or []]}; marks {tu.get('measures')} / {tu.get('marks')}")
    print("\n".join(lines))
    ev = (tout.get("events") or [[None]])[0]
    if not (tu.get("done") and tout.get("frames") == 28 and tout.get("seconds") == 0.5 and tout.get("cols") == ["t", "dt", "own", "s", "sim", "game", "draw"]
            and rows[0] == [16.7, 16.7, 5, 101, 16.67, 2] and rows[-1][1] == 80 and len(rows[-1]) == 7 and rows[-1][6] == 3
            and len(tout.get("events") or []) == 1 and ev[1:3] == ["tile", "1,2"] and abs((ev[0] or 0) - 422.5) < 1
            and [(h.get("t"), h.get("ms")) for h in tout.get("hitches") or []] == [(531, 80)]
            and any(ln.strip().startswith("80 ms at 0.5 s, 128 m: the frame before 5 ms own (draw 3 · game 2)") for ln in lines)):
        fails.append(f"a recording as folded: {tout}; printed {lines}")
    if tu.get("measures") != 1 or tu.get("marks") != 1:
        fails.append(f"?trace's user timing: {tu.get('measures')} measures, {tu.get('marks')} marks")
    tr = (traced or {}).get("trace") or {}
    print(f"Record 30 s (3 s here): {recording}; its note: {tr.get('frames')} frames over {tr.get('seconds')} s, {tr.get('cols')}")
    if not (recording.get("shown") and "left" in (recording.get("text") or "") and recording.get("paused") is False and not recording.get("button")
            and "Recorded" in (recording.get("dialog") or "") and "frames over" in recording["dialog"]):
        fails.append(f"Record 30 s from the pause panel: {recording}")
    if not (traced and str(traced.get("line")) == args.line and tr.get("frames", 0) >= 60 and tr.get("seconds", 0) >= 3
            and (tr.get("cols") or [])[:5] == ["t", "dt", "own", "s", "sim"] and "draw" in (tr.get("cols") or [])
            and (traced.get("perf") or {}).get("frames")):
        fails.append(f"the recording's note: {traced and {k: traced.get(k) for k in ('kind', 'line', 'report')} }, {tr.get('frames')} frames, {tr.get('cols')}")
    if traced:
        print("\n".join(feedback.trace_lines(traced, most=3)))
    # (the test's result names its parts; they hold no more than the page's own time a frame)
    rp = res.get("parts") or {}
    want = {"game", "traffic", "camera", "tiles", "draw", "matrices", "other"}
    held = sum(v["ms"] for k, v in rp.items())
    if not (want <= set(rp) and abs(held - res.get("cpuMs", 0)) <= 0.3):
        fails.append(f"the test's named parts {sorted(rp)} (wants {sorted(want)}) hold {held:.2f} ms of its {res.get('cpuMs')} ms")
    if own != {"first": False, "frames": 2, "cpuMs": 5, "cpuP90": 6}:
        fails.append(f"the log's own time of two frames of 4 and 6 ms: {own}")
    if pacing != [2, {"frames": 3, "fps": 10, "gameRate": 0.5, "over33": 1, "gaps250": 1, "maxMs": 250},
                  {"fresh": 2, "cached": 1, "freshMs": 5, "cachedMs": 0.5}, False, False]:
        fails.append(f"city stalls, pause and mirror: {pacing}")
    if stalls != [1, 12, [[3000, 12, 2988, {"traffic": 8}], [2500, 2200, 300, {"draw": 2100}]],
                  6000, 5600, 2, [["load", 3000, 3000], ["run", 250, 2000]]]:
        fails.append(f"consecutive stalls, wall clock and hidden tab: {stalls}")
    if not (res.get("frames", 0) > 10 and res.get("fps", 0) > 0 and res.get("test")):
        fails.append(f"the test measured nothing: {res}")
    if "Performance test" not in (card or "") or "Frames per second" not in card:
        fails.append("no result card")
    if not test or test["perftest"].get("frames") != res.get("frames"):
        fails.append("Send stored no perftest note with the result")
    if not (ref.get("reference") and ref.get("city") and str(ref.get("line")) == "city" and ref.get("model") == "t3h" and ref.get("frames", 0) > 10):
        fails.append(f"the reference run is not the city's with the detailed model: {ref}")
    if ref.get("stop") != "Palackého náměstí":
        fails.append(f"the reference run starts at {ref.get('stop')!r}, not Palackého náměstí")
    # (10 s before the departure, measured from 5 s on for 8 s: the tram leaves within the run)
    if not (res.get("driven", 0) > 5 and ref.get("driven", 0) > 5):
        fails.append(f"the tram stood through the test: driven {res.get('driven')} m, the reference {ref.get('driven')} m")
    if "17" not in (ref_title or "") or back != "9":
        fails.append(f"the reference run: title {ref_title!r}, back on line {back!r} (wants 9)")
    if fails:
        sys.exit("; ".join(fails))
    print("perf: a note carries the machine, load times and frame log; the test drives, shows and sends; the reference "
          "runs line 17 detailed and goes back: pass")


if __name__ == "__main__":
    main()
