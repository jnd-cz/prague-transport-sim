# SPDX-License-Identifier: AGPL-3.0-or-later
"""src/loading.js on responses as the test host sends them (#275), and what its screen says when the page stops (#371):
python -P -E tools/test_loading.py
For the sizes the page comes from a small server on a free port: src/ from this checkout, and a data manifest and files
the test holds. The files stop halfway until the test lets them go, so it can read the sizes during the download.
For the messages it is the game's own page from tools/serve.py, with one file answered badly."""
import faulthandler
import http.server
import json
import os
import sys
import threading
import zlib

import brotli
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
from serve import Server  # noqa: E402
import menu_ui  # noqa: E402  (the menu's controls in their tabs, #896)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BODY = bytes(i % 251 for i in range(300000))
PACKED = brotli.compress(BODY, quality=5)
MANIFEST = json.dumps({"files": {"packed.bin": {"size": len(BODY), "sha256": "0"}}}).encode()
release = threading.Event()
NAME = "loading.test"  # plain http at a name that is not this machine: not a secure context
LINE_FILE = "**/data/line23.json"
# one of the modules the page starts with, or the pack they all are in (TRAM_PACKED, tools/serve.py)
CODE = "**/src/pack-game.*.js" if os.environ.get("TRAM_PACKED") == "1" else "**/src/report.js"
CRC_TEXT = '{"line":"9","stops":["Anděl","Újezd"]}' * 1000  # (UTF-8 past ASCII, and longer than the CRC's table)
SHOT = os.environ.get("TRAM_LOADING_SHOT")  # (a picture of the https message goes here, for a PR)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, ctype, encoding=None):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if encoding:
            self.send_header("Content-Encoding", encoding)
        self.end_headers()
        if ctype != "application/octet-stream":
            self.wfile.write(body)
            return
        self.wfile.write(body[:len(body) // 2])
        self.wfile.flush()
        release.wait(60)
        self.wfile.write(body[len(body) // 2:])

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self.send(b"<!doctype html><title>t</title>", "text/html")
        elif path == "/data/MANIFEST.json":
            self.send(MANIFEST, "application/json")
        elif path == "/data/packed.bin":
            self.send(PACKED, "application/octet-stream", "br")
        elif path == "/data/notlisted.bin":
            self.send(PACKED, "application/octet-stream", "br")
        elif path == "/data/plain.bin":
            self.send(BODY, "application/octet-stream")
        elif path.startswith("/src/") and path.endswith(".js"):
            with open(os.path.join(ROOT, *path.split("/")), "rb") as f:
                self.send(f.read(), "text/javascript")
        else:
            self.send_error(404)


# the tiles of a window not drawn in detail (src/groundFile.js; the reach as in dry weather, WINDOW_NEAR)
MISSING = "(pts) => { const g = window.groundTiles; return [...g.near(pts, g.reach(1e9))].filter((k) => !g.drawn.has(k)); }"


def ground_window(page, check):
    """The ground's window (#711): round the stop the menu shows, moved with it, in the scene when Start returns; a
    tile that fails is asked for again only after a pause, its far ground drawn, the failure in the performance log."""
    check("the load's window is round the menu's stop", page.evaluate(f"() => ({MISSING})(window.menuWindow())") == [])
    menu_ui.select(page, "#selStop", index=page.evaluate("document.getElementById('selStop').options.length - 1"))
    page.wait_for_function(f"() => ({MISSING})(window.menuWindow()).length === 0", timeout=30000)
    check("another stop moves it", True)
    got = page.evaluate(f"""async () => {{
      const run = await window.startRun({{ seed: 1, autopilot: true }});
      const r = run.game.route, s = run.tram.s, p = r.at(s), pts = [[p.x, p.y]];
      for (let d = 0; d <= 1000; d += 100) {{ const q = r.at(Math.min(r.length, s + d)); pts.push([q.x, q.y]); }}
      return {{ missing: ({MISSING})(pts), shown: !document.getElementById('loading').classList.contains('hidden'),
               stop: run.game.opts.startStop }};
    }}""")
    check("Start returns with the tram's window in the scene", got["missing"] == [] and not got["shown"])
    got = page.evaluate("""async () => {
      const g = window.groundTiles, bad = [...g.tiles.keys()].find((k) => !g.drawn.has(k) && !g.busy.has(k));
      const t = g.tiles.get(bad), [x, y] = g.box(t), at = [[x + g.T / 2, y + g.T / 2]], job = g._job.bind(g);
      let asked = 0;
      g._job = (k, m) => (k === bad ? (asked++, Promise.reject(new Error('a test tile'))) : job(k, m));
      // (as each tick does, src/groundFile.js: the window, then the far ground round it; the far file's tiles have a far
      // mesh only within the fog's reach, #715)
      for (let i = 0; i < 3; i++) { await g.update(at, 10); g.farUpdate(at[0], window.scene.fog.far); }
      const f = g.failed.get(bad), wait = f.next - performance.now();
      g._job = job;
      return { asked, n: f.n, wait, far: g.coarse.get(bad)?.visible === true, logged: window.perfLog.tileFails };
    }""")
    check("a failing tile is asked for once, not again at once", got["asked"] == 1 and got["n"] == 1)
    check("and waits about a second before the next try", 500 < got["wait"] <= 1000)
    check("its far ground stays drawn", got["far"])
    check("the failure is in the performance log", got["logged"] == 1)


def messages(pw, check):
    """The screen when the page stops: a file that arrives as raw bytes, is refused or is not there, a build that throws,
    a module that does not arrive; and a normal load, which says none of it."""
    srv, url = serve(0)
    other = url.replace("127.0.0.1", NAME)
    b = gpu.launch(pw, args=[f"--host-resolver-rules=MAP {NAME} 127.0.0.1"])[0]

    def stopped(routes, base=url, locale="en-US", shot=None):
        ctx = b.new_context(locale=locale, viewport={"width": 1000, "height": 700})
        try:
            page = ctx.new_page()
            for pattern, handler in routes.items():
                page.route(pattern, handler)
            page.goto(f"{base}/?line=23")
            page.wait_for_function("() => ['Cannot start', 'Nelze spustit'].includes(document.getElementById('loadPct')?.textContent)", timeout=60000)
            if shot:
                page.wait_for_timeout(1000)  # (the other files in their rows)
                page.screenshot(path=shot)
            return page.evaluate("""() => ({ title: document.getElementById('loadPct').textContent,
              message: document.getElementById('loadStep').textContent,
              link: document.querySelector('#loadStep a')?.href ?? null,
              shown: !document.getElementById('loading').classList.contains('hidden'),
              rows: Object.fromEntries([...document.querySelectorAll('#loadFiles tr')].map((r) => [r.children[0].textContent, r.children[2].textContent])) })""")
        finally:
            ctx.close()

    raw = lambda route: route.fulfill(status=200, body=b"\x1b\xff\x00 a packed file nobody unpacked", content_type="application/json")
    refused = lambda route: route.abort("failed")
    gone = lambda route: route.fulfill(status=404, body="missing")
    broken = lambda route: route.fulfill(status=200, body='{"line": "23"}', content_type="application/json")
    try:
        s = stopped({LINE_FILE: raw})
        check("raw bytes: the screen says stopped", s["title"] == "Cannot start" and s["shown"])
        check("raw bytes: it names the file and not the bytes", "data/line23.json could not be read" in s["message"] and "packed file" not in s["message"])
        check("http on this machine is no reason to go to https", s["link"] is None and "Reload the page" in s["message"])
        s = stopped({LINE_FILE: raw}, base=other, shot=SHOT)
        check("raw bytes over http: open it over https, not reload", "only over https" in s["message"] and "Reload the page" not in s["message"])
        check("raw bytes over http: the link keeps the address", s["link"] == other.replace("http:", "https:") + "/?line=23")
        s = stopped({LINE_FILE: refused}, base=other)
        check("a refused file over http leads to https too", "data/line23.json did not load" in s["message"] and (s["link"] or "").startswith("https://"))
        check("its row says failed", s["rows"].get("line23.json") == "failed")
        s = stopped({LINE_FILE: gone}, base=other)
        check("a file the server does not have stays that", "data/line23.json did not load" in s["message"] and s["link"] is None)
        s = stopped({LINE_FILE: broken})
        check("an error in the build reaches the screen", s["title"] == "Cannot start" and "Reload the page" in s["message"] and len(s["message"]) > len("Reload the page; if it persists, report this message."))
        s = stopped({CODE: refused})
        check("a module that does not arrive", s["title"] == "Cannot start" and "code did not load" in s["message"])
        s = stopped({LINE_FILE: raw}, base=other, locale="cs-CZ")
        check("Czech: the file", s["title"] == "Nelze spustit" and "Soubor data/line23.json nejde přečíst" in s["message"] and "Otevřít přes https" in s["message"])
        s = stopped({CODE: refused}, locale="cs-CZ")
        check("Czech: the module", s["title"] == "Nelze spustit" and "Kód hry se nenačetl" in s["message"])
        if os.path.exists(os.path.join(ROOT, "data/line23.network.json")):
            def other_build(route):  # (the network file as another build left it, #702)
                resp = route.fetch()
                d = json.loads(resp.body())
                d.setdefault("provenance", {})["build"] = "deadbeef"
                route.fulfill(response=resp, body=json.dumps(d))
            s = stopped({"**/data/line23.network.json": other_build})
            check("a network file of another build stops the load", s["title"] == "Cannot start" and "data/line23.network.json is of build deadbeef" in s["message"])
            check("and names the command that rebuilds the line", "python -P -E tools/rebuild.py 23" in s["message"])
        else:
            print("skip a network file of another build: needs data/line23.* (python -I tools/snapshot.py data-fetch)")
        if os.path.exists(os.path.join(ROOT, "data/line23.json")):
            page = b.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{url}/?line=23")
            page.wait_for_function("() => document.getElementById('loading').classList.contains('hidden')", timeout=240000)
            check("a normal load says nothing", page.locator("#loadPct").inner_text() != "Cannot start" and not errors)
            page.evaluate("setTimeout(() => { throw new Error('after the load'); })")
            page.wait_for_timeout(300)
            check("a later error does not bring the screen back", page.evaluate("document.getElementById('loading').classList.contains('hidden')"))
            ground_window(page, check)
            page.close()
        else:
            print("skip a normal load: needs data/line23.json (python -I tools/snapshot.py data-fetch)")
    finally:
        b.close()
        stop_server(srv)


def main():
    faulthandler.dump_traceback_later(420, exit=True)  # (page.evaluate has no time limit)
    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []

    def check(what, ok):
        print(("ok   " if ok else "FAIL ") + what)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        b = gpu.launch(p)[0]
        page = b.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/")
        page.evaluate("""async () => {
          const { Loader } = await import('/src/loading.js');
          const l = window.l = new Loader();
          for (const f of ['packed', 'notlisted', 'plain']) l.prefetch(`data/${f}.bin`);
        }""")
        page.wait_for_function("""async () => { await window.l.sizes;
          return [...window.l.files.values()].every((d) => d.state === 'load') && window.l.files.get('data/packed.bin').total > 0; }""", timeout=30000)
        got = page.evaluate("() => Object.fromEntries([...window.l.files].map(([u, d]) => [u.slice(5, -4), { total: d.total, state: d.state }]))")
        check("a compressed file takes its real size from the manifest", got["packed"]["total"] == len(BODY))
        check("a compressed file the manifest does not list stays unknown", got["notlisted"]["total"] == 0)
        check("a plain file takes its Content-Length", got["plain"]["total"] == len(BODY))
        check("the bar is under way, not full", 0 <= page.evaluate("() => window.l.fraction()") < 1)
        release.set()
        done = page.evaluate("""async () => { const out = {};
          for (const [u, d] of window.l.files) { const buf = await d.promise; out[u.slice(5, -4)] = { n: buf.length, total: d.total, state: d.state, sum: buf.reduce((a, x) => a + x, 0) }; }
          return out; }""")
        want = sum(BODY)
        for f in ("packed", "notlisted", "plain"):
            check(f"{f}: whole and readable, its total the real size", done[f] == {"n": len(BODY), "total": len(BODY), "state": "done", "sum": want})
        check("no page errors", not errors)
        got = page.evaluate("""async () => {
          const { Loader } = await import('/src/loading.js');
          const l = new Loader();
          l.prefetch('data/none.bin');
          const waiting = l.fraction();
          l.files.get('data/none.bin').state = 'error';
          const nothing = l.fraction();
          dispatchEvent(new ErrorEvent('error', { message: 'ResizeObserver loop completed with undelivered notifications' }));
          return { waiting, nothing, failed: !!l.failed };
        }""")
        check("the bar has a number before the first byte", got["waiting"] == 0)
        check("and when no file arrived", abs(got["nothing"] - 0.05) < 1e-9)
        check("a browser's notice stops nothing", not got["failed"])
        # (the line's build ID, #702: the line file's CRC-32 as tools/build_id.py computes it, and the set held to it)
        got = page.evaluate("""async (body) => {
          const { crc32, checkBuild } = await import('/src/buildId.js');
          const bytes = new TextEncoder().encode(body), id = crc32(bytes);
          const of = (b) => ({ provenance: b === undefined ? {} : { build: b } });
          const tried = (files) => { try { return checkBuild('9', id, { 'line9.json': {}, ...files }); } catch (e) { return e.message; } };
          return { id, empty: crc32(new Uint8Array(0)), none: tried({ 'line9.network.json': of(), 'line9.geo.json': {} }),
                   same: tried({ 'line9.network.json': of(id), 'line9.ground.json': of(id) }),
                   other: tried({ 'line9.network.json': of('deadbeef'), 'line9.ground.json': of(id) }),
                   missing: tried({ 'line9.network.json': of(), 'line9.ground.json': of(id) }) };
        }""", CRC_TEXT)
        check("the page's CRC-32 is zlib's", got["id"] == f"{zlib.crc32(CRC_TEXT.encode()):08x}" and got["empty"] == "00000000")
        check("a set of no build IDs stops it (built before #702; every line stamped since batch D, #829)",
              got["none"] == "line 9: data/line9.network.json carries no build, data/line9.geo.json carries no build, "
              f"not data/line9.json's {got['id']}: python -P -E tools/rebuild.py 9")
        check("a set of the line file's ID loads", got["same"] == "same")
        check("a file of another build stops it", got["other"] == "line 9: data/line9.network.json is of build deadbeef, not "
              f"data/line9.json's {got['id']}: python -P -E tools/rebuild.py 9")
        check("so does one with none beside one with it", got["missing"].startswith("line 9: data/line9.network.json carries no build, not"))
        b.close()
        messages(p, check)
    server.shutdown()
    print(f"{len(fails)} failed" if fails else "all passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
