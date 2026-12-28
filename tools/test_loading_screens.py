# SPDX-License-Identifier: AGPL-3.0-or-later
"""The loading screen over every wait (#1315): python -P -E tools/test_loading_screens.py

tools/serve.py's handler on a free port, Chromium on the GPU (tools/gpu.py). A loop of animation frames notes each frame
of the page: its time, whether the loading screen is shown, its label and whether the tile objects are all made. A wait
is a stretch of over 300 ms with no frame (the page blocked) or with the loading screen shown. Checks:
- the city's page (a free ride from the address first): a run begun as the menu's Start begins it, Continue of a kept
  run (the menu's button), a free ride, a run of the next day: no blocked stretch over 300 ms that a frame with the
  loading screen does not come before; the labels name the day's timetable, the trams' planning, the ground; the
  screen closes only with the objects of the drawn tiles made;
- the line game (line 17): the first shift and another from the menu's Start, the same of their blocked stretches.
Prints each wait: its time, its longest blocked stretch, the labels it showed.
"""
import datetime
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import menu_ui  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip", "line17.json"]
FROM = "U237Z7P"  # Palackého náměstí, platform I
BLOCKED = 300     # ms: a stretch without a frame longer than this looks frozen

# each frame: [time, the loading screen shown, its label, the tile objects all made, the menu shown]
TICKS = """(() => { window.__ticks = []; const $ = (id) => document.getElementById(id);
  const f = () => { const el = $('loading'), o = window.tileObjects;
    window.__ticks.push([performance.now(), !!el && !el.classList.contains('hidden'), $('loadStep')?.textContent || '',
      o ? o.settled : null, !!$('menu') && !$('menu').classList.contains('hidden')]);
    requestAnimationFrame(f); };
  requestAnimationFrame(f); })()"""

# the frames from t0 to t1 (and 300 ms after): the stretches over BLOCKED ms with no frame and whether the frame before
# showed the loading screen; the labels shown; whether the objects were made at the frame that closed the screen
SUM = """([t0, t1, B]) => { const T = window.__ticks.filter((x) => x[0] >= t0 && x[0] <= t1 + 300);
  const frozen = [], labels = []; let prev = [t0, false, ''], worst = 0, closed = null;
  for (const x of T) {
    const g = x[0] - prev[0];
    worst = Math.max(worst, g);
    if (g > B && !prev[1]) frozen.push([Math.round(prev[0] - t0), Math.round(g)]);
    if (x[1] && x[2] && labels[labels.length - 1] !== x[2]) labels.push(x[2]);
    if (prev[1] && !x[1] && closed === null) closed = x[3];
    prev = x;
  }
  return { ms: Math.round(t1 - t0), frames: T.length, worst: Math.round(worst), frozen, labels, objectsAtClose: closed }; }"""

TIMED = """async ([js, arg]) => { const t0 = performance.now(); let err = null;
  try { await (eval(js))(arg); } catch (e) { err = String(e); }
  const t1 = performance.now(); await new Promise((r) => setTimeout(r, 400)); return { t0, t1, err }; }"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def timed(page, name, js, arg=None):
    t = page.evaluate(TIMED, [js, arg])
    s = page.evaluate(SUM, [t["t0"], t["t1"], BLOCKED])
    s.update(name=name, err=t["err"])
    print(f"{name}: {s['ms']} ms, the longest stretch without a frame {s['worst']} ms, frozen {s['frozen']}, labels {s['labels']}",
          flush=True)
    return s


def label(page, key):
    return page.evaluate("async (k) => (await import('/src/i18n.js')).t(k)", key)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900, exit=True)  # page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    fails, waits = [], []
    try:
        with sync_playwright() as p:
            browser, name = gpu.launch(p)
            print(f"WebGL: {name}")
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.add_init_script(TICKS)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + f"?line=city&obstacles=off&from={FROM}&time=08:00", timeout=300000)
            page.wait_for_function("() => window.cityPage?.ride && window.tileObjects?.settled", timeout=300000)
            trip = page.evaluate("async () => (await import('/tools/bench/cityframe.js')).pickTrip('17', 8 * 3600)")
            run = f"?line=city&trip={trip['trip']}&day={trip['date']}"
            free = f"?line=city&from={FROM}"
            nxt = (datetime.date.fromisoformat(trip["date"]) + datetime.timedelta(days=1)).isoformat()
            want = {k: label(page, k) for k in ("load.day", "load.plan", "load.ground")}

            # a run, as the menu's Start begins it (src/cityMenu.js: begin(picked.url))
            waits.append(timed(page, "city: a run begun", "(u) => cityPage.begin(u)", run))
            # Continue: the run kept, a free ride begun, the run's record kept again (the ride keeps itself as it goes),
            # then the menu's Continue rebuilds it
            page.evaluate("() => cityPage.keep()")
            rec = page.evaluate("() => localStorage.getItem('tram.cityPlace')")
            waits.append(timed(page, "city: a free ride begun", "(u) => cityPage.begin(u)", free))
            page.evaluate("(r) => { localStorage.setItem('tram.cityPlace', r); cityPage.menu.open(); }", rec)
            waits.append(timed(page, "city: Continue", "async () => { document.getElementById('btnContinue').click();"
                               " const t = performance.now(); await new Promise((r) => setTimeout(r, 50));"
                               " while (!document.getElementById('loading').classList.contains('hidden') && performance.now() - t < 120000)"
                               " await new Promise((r) => setTimeout(r, 20)); }"))
            waits.append(timed(page, "city: a run of the next day", "(u) => cityPage.begin(u)", run.replace(trip["date"], nxt)))
            city = waits[:]
            page.close()

            # the line game: the first shift, then another (the menu's Start)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.add_init_script(TICKS)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "?line=17", timeout=300000)
            page.wait_for_function("() => document.getElementById('loading').classList.contains('hidden')"
                                   " && !document.getElementById('menu').classList.contains('hidden')", timeout=300000)
            start = ("async () => { document.getElementById('btnStart').click(); const t = performance.now();"
                     " while (!document.getElementById('menu').classList.contains('hidden') && performance.now() - t < 120000)"
                     " await new Promise((r) => setTimeout(r, 20)); }")
            waits.append(timed(page, "line 17: the first shift", start))
            page.wait_for_timeout(1000)
            page.evaluate("() => document.getElementById('menu').classList.remove('hidden')")
            menu_ui.reveal(page, "#btnStart")
            waits.append(timed(page, "line 17: another shift", start))
            page.close()
            browser.close()
    finally:
        server.shutdown()

    for w in waits:
        if w["err"]:
            fails.append(f"{w['name']}: {w['err']}")
        if w["frozen"]:
            fails.append(f"{w['name']}: frozen with no loading screen painted before (ms after the start, how long): {w['frozen']}")
        if w["ms"] > BLOCKED and not w["labels"]:
            fails.append(f"{w['name']}: {w['ms']} ms and no loading screen")
    for w in city:
        if w["objectsAtClose"] is False:
            fails.append(f"{w['name']}: the loading screen closed before the tile objects were made")
    shown = {x for w in city for x in w["labels"]}
    for k, v in want.items():
        if v not in shown:
            fails.append(f"the city's waits never named {k} ({v!r}): {sorted(shown)}")
    if errors:
        fails.append(f"page errors: {errors[:3]}")
    print(json.dumps([{k: w[k] for k in ("name", "ms", "worst", "labels")} for w in waits], ensure_ascii=False))
    if fails:
        sys.exit("; ".join(fails))
    print("loading screens: every wait over 300 ms on the city's page and in the line game shows the loading screen first, "
          "names its stages and closes with the start's objects made: pass")


if __name__ == "__main__":
    main()
