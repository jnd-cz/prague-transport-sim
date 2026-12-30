# SPDX-License-Identifier: AGPL-3.0-or-later
"""The screen kept on while a ride runs (#1605; src/awake.js):
python -P -E tools/test_screen_awake.py [--browser chromium|firefox|webkit|all]
(tools/serve.py's handler on a free port; needs data/ with the city's tiles and line 17)

The Screen Wake Lock API stood in for by a counting one, which lets a lock go by itself as the page is hidden, as a
browser does. On the city's page: held in a ride, let go on a pause, in the menu and at the end screen, taken again as the
ride goes on and as the page shows again; the ride goes on where the browser refuses and where it has no such API. In the
line game: held in a shift, let go at its end, not asked for in the menu. Last the browser's own API: what it answers is
printed only, since a headless browser may refuse."""
import argparse
import faulthandler
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import page_start  # noqa: E402
import serve  # noqa: E402

NEEDS = ["tiles.json", "city.graph.json", "city.placement.json", "line9.json", "line17.json"]
RIDE = "/index.html?line=city&radio=0&trams=0&cars=0&from=U237Z7P"  # Palackého náměstí: a free ride, no timetable, no traffic
READY = "() => window.ride && !document.getElementById('loading').checkVisibility()"

# the API's stand-in (`?` its way: 'counts', 'refuses', 'none', or 'taps' as WebKit's: only within 5 s of a tap or a key, or
# granted before on the page), and the page hidden and shown by hand
STUB = """(() => {
  const way = %r, L = window.locks = { asked: 0, held: 0 };
  let live = [], tap = -1e9, granted = false;
  for (const e of ['pointerup', 'keydown']) addEventListener(e, () => { tap = performance.now(); }, true);
  const wakeLock = { request: async (type) => {
    L.asked++;
    if (way === 'refuses' || (way === 'taps' && !granted && performance.now() - tap > 5000) || document.hidden || type !== 'screen') throw new DOMException('no', 'NotAllowedError');
    granted = true;
    const l = new EventTarget();
    l.released = false;
    l.release = async () => { if (l.released) return; l.released = true; L.held--; live = live.filter((x) => x !== l); l.dispatchEvent(new Event('release')); };
    live.push(l); L.held++;
    return l;
  } };
  if (way === 'none') delete Navigator.prototype.wakeLock;
  else Object.defineProperty(Navigator.prototype, 'wakeLock', { configurable: true, get: () => wakeLock });
  let hidden = false;
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => hidden });
  window.setHidden = (on) => { hidden = on; if (on) for (const l of [...live]) l.release(); document.dispatchEvent(new Event('visibilitychange')); };
})()"""
NOW = "() => ({ ...window.locks, ...window.awake })"


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def served():
    """(the server, its address) on a free port."""
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    server.handle_error = lambda *a: None  # (a page left while its files came)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def launched(pw, name, **more):
    """A browser by its name: Chromium as every page test has it, Firefox and WebKit as Playwright starts them."""
    if name == "chromium":
        return gpu.launch(pw, **more)[0]
    page_start.watch()
    return gpu.in_english(getattr(pw, name).launch(headless=True, **more))


def browsers(about):
    """The names --browser asks for: Chromium alone in the suite."""
    ap = argparse.ArgumentParser(description=about, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--browser", default="chromium", choices=["chromium", "firefox", "webkit", "all"])
    ap.add_argument("--shots", help="a folder for pictures")
    args = ap.parse_args()
    return (["chromium", "firefox", "webkit"] if args.browser == "all" else [args.browser]), args.shots


class Checks:
    def __init__(self):
        self.fails, self.where = [], ""

    def __call__(self, ok, what):
        line = f"{self.where}: {what}"
        print(("ok    " if ok else "FAIL  ") + line.encode("ascii", "replace").decode(), flush=True)
        if not ok:
            self.fails.append(line)


def opened(browser, *scripts, lang="en", **more):
    """A page of its own context, in the language asked, its errors kept on it."""
    ctx = browser.new_context(viewport={"width": 1100, "height": 700}, locale="en-GB", **more)
    ctx.add_init_script(f"try {{ localStorage.setItem('tram.lang', '{lang}'); }} catch {{}}")
    for s in scripts:
        ctx.add_init_script(s)
    page = ctx.new_page()
    page.set_default_timeout(240000)
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    return page


def run(names, body, title):
    """body(browser's name, playwright, base, check) for each browser, the server round them; the exit code."""
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        return 0
    faulthandler.dump_traceback_later(900 * len(names), exit=True)  # (a test that drives a page has a time limit)
    server, base = served()
    check = Checks()
    try:
        with sync_playwright() as pw:
            for name in names:
                check.where = name
                body(name, pw, base, check)
    finally:
        server.shutdown()
    print(f"{title}:", "OK" if not check.fails else f"{len(check.fails)} failed")
    return 1 if check.fails else 0


def body(name, pw, base, check):
    browser = launched(pw, name)
    held = "() => window.locks.held === 1 && window.awake.held"
    free = "() => window.locks.held === 0 && !window.awake.held && !window.awake.wanted"

    def comes(page, want, what):
        try:
            page.wait_for_function(want, timeout=20000)
            ok = True
        except Exception:
            ok = False
        check(ok, f"{what}: {page.evaluate(NOW)}")

    page = opened(browser, STUB % "counts")
    page.goto(base + RIDE)
    page.wait_for_function(READY)
    comes(page, held, "a ride runs, the screen kept on")
    page.evaluate("() => { window.ride.game.paused = true; }")
    comes(page, free, "paused, let go")
    page.click("#btnResume")
    comes(page, held, "on again, taken again")
    n = page.evaluate("() => { window.setHidden(true); return window.locks; }")
    check(n["held"] == 0 and n["asked"] == 2, f"hidden, the browser lets go and nothing asks: {n}")
    page.evaluate("() => window.setHidden(false)")
    comes(page, held, "shown again, taken again")
    page.evaluate("() => { window.ride.game.paused = true; }")
    comes(page, free, "paused before the menu")
    n = page.evaluate("async () => { window.setHidden(true); window.setHidden(false); await new Promise((r) => setTimeout(r, 300)); return window.locks; }")
    check(n["held"] == 0 and n["asked"] == 3, f"hidden and shown while paused, not taken: {n}")
    page.click("#btnToMenu")
    page.wait_for_timeout(500)
    comes(page, free, "in the menu, let go")
    page.click("#btnContinue")
    page.wait_for_function("() => document.getElementById('menu').classList.contains('hidden')")
    page.evaluate("() => { window.ride.game.paused = false; }")
    comes(page, held, "back from the menu, taken again")
    page.evaluate("() => { window.ride.game.derailed = true; }")
    page.wait_for_function("() => !document.getElementById('results').classList.contains('hidden')")
    comes(page, free, "the end screen, let go")
    check(page.errors == [], f"page errors: {page.errors[:3]}")
    page.context.close()

    for way in ("refuses", "none"):
        page = opened(browser, STUB % way)
        page.goto(base + RIDE)
        page.wait_for_function(READY)
        page.wait_for_timeout(1000)
        a = page.evaluate("async () => { const t = window.ride.game.clock; await new Promise((r) => setTimeout(r, 1500)); return { ...window.awake, asked: window.locks.asked, went: window.ride.game.clock - t }; }")
        want = a["can"] and a["refused"] == "NotAllowedError" and a["asked"] == 1 if way == "refuses" else not a["can"] and a["asked"] == 0
        check(want and not a["held"] and a["went"] > 0.2 and page.errors == [],
              f"the browser {'refuses' if way == 'refuses' else 'has no such API'}, the ride goes on: {a}, errors {page.errors[:3]}")
        page.mouse.click(550, 60)
        page.wait_for_timeout(300)
        n = page.evaluate(NOW)
        check(n["asked"] == (2 if way == "refuses" else 0) and not n["held"] and page.errors == [], f"a tap there: {n}, errors {page.errors[:3]}")
        page.context.close()

    page = opened(browser, STUB % "taps")
    page.goto(base + RIDE)
    page.wait_for_function(READY)
    page.wait_for_function("() => window.awake.refused")
    check(page.evaluate(NOW)["held"] is False, "a ride begun without a tap where one is needed: refused")
    page.mouse.click(550, 60)
    comes(page, held, "the next tap, kept on")
    page.context.close()

    page = opened(browser, STUB % "taps")
    page.goto(f"{base}/index.html?line=17")
    page.wait_for_function("() => window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    page.locator("#menu h1").first.click()
    page.wait_for_timeout(5500)
    n = page.evaluate(NOW)
    check(n["asked"] == 1 and n["held"] is False and page.evaluate("() => window.locks.held") == 0, f"the menu's first tap asks and lets go: {n}")
    page.evaluate("() => { void window.startRun({ autopilot: true, traffic: 'off', seed: 1 }); }")
    comes(page, held, "a shift that begins long after the tap, kept on")
    page.context.close()

    page = opened(browser, STUB % "counts")
    page.goto(f"{base}/index.html?line=17")
    page.wait_for_function("() => window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    page.wait_for_timeout(500)
    check(page.evaluate(NOW)["asked"] == 0, "the line game's menu, nothing asked")
    page.evaluate("() => { void window.startRun({ autopilot: true, traffic: 'off', seed: 1 }); }")
    page.wait_for_function("() => window.game && document.getElementById('menu').classList.contains('hidden')")
    comes(page, held, "the line game's shift on the autopilot, kept on")
    page.evaluate("() => { window.game.finished = true; }")
    comes(page, free, "the shift's end, let go")
    check(page.errors == [], f"page errors: {page.errors[:3]}")
    page.context.close()

    page = opened(browser)
    page.goto(base + RIDE)
    page.wait_for_function(READY)
    page.wait_for_timeout(1000)
    print(f"      {name}'s own API: {page.evaluate('() => window.awake')}", flush=True)
    check(page.errors == [], f"its own API, page errors: {page.errors[:3]}")
    browser.close()


if __name__ == "__main__":
    sys.exit(run(browsers(__doc__)[0], body, "the screen kept on"))
