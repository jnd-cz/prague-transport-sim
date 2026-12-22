# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page against a host that changes under it (#1459; src/deployState.js, tools/deploy.py's version.json):
python -P -E tools/test_deploy_state.py
(tools/serve.py's handler on a free port, reached as http://game.test:<port>/ so the page reads version.json as on a
host; the test serves version.json itself and changes it under the open page; needs data/ with the city's files.)

- Opened: the version the page loaded with on window.deployVersion and window.deployState, named in About; no line.
- The same commit served again (another deploy time): read again when the menu opens, nothing shown.
- Another commit served: the menu says a new version is ready, with a Reload button that reloads; the tag from
  version.json written as text (markup in it shows as written). The line at the pause panel and at a ride's end
  (the end screen as both games fill it, #results) too. In Czech after a language change.
- The host marked "updating": the menu says the game is being updated, with no button.
- A ride driven: a tile's failure reads nothing then; the pause panel read again, its reason the tile's.
- A note sent from a page older than the host says so (its `host` facts).
- A load that fails while the host is updating (data/city.graph.json not there, 404): the loading screen tells
  the player the game is being updated, the developer's message in the console only. The same failure on a host that
  is neither updating nor changed keeps the developer's message.
- On localhost: no version.json asked for, the state 'local'.
"""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

HOST = "game.test"
OLD = {"commit": "a" * 40, "subject": "the old one", "data": {"snapshot": "2026-12-14a"}, "deployed": "2026-12-20T10:00:00+01:00", "by": ""}
NEW = {**OLD, "commit": "b" * 40, "tag": "alpha-<b>9</b>", "deployed": "2026-12-20T22:00:00+01:00"}
MARK = {**OLD, "updating": {"to": "b" * 40, "since": "2026-12-20T21:50:00+01:00"}}
MENU = "() => window.cityPage && window.ride && !document.getElementById('menu').classList.contains('hidden')"
# the lines and what was decided
NOTES = """() => { const one = (w) => { const el = document.getElementById(`srvNote-${w}`);
    return el ? { shown: !el.hidden && el.isConnected, text: el.children[0].textContent, button: !el.children[1].hidden,
      label: el.children[1].textContent, markup: !!el.querySelector('b') } : null; };
  const d = window.deployState;
  return { menu: one('menu'), pause: one('pause'), end: one('end'), state: d.state, reads: d.reads, why: d.why,
    loaded: d.loaded?.commit ?? null, last: d.last?.commit ?? null, at: d.at, version: window.deployVersion?.commit ?? null,
    about: document.getElementById('attrib').textContent }; }"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def main():
    faulthandler.dump_traceback_later(1200, exit=True)
    if hasattr(sys.stdout, "reconfigure"):  # (the Czech line on a cp1252 console)
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    need = ["tiles.json", "city.placement.json", "city.routes.json", "tram.gtfs.zip"]
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in need):
        print(f"no data/ {need}: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    server.handle_error = lambda *a: None  # (a page left while its files came)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_port
    base = f"http://{HOST}:{port}"
    fails = []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        if not ok:
            fails.append(what)

    served = {"v": OLD}

    with sync_playwright() as p:
        # (game.test resolves to this machine, and counts as secure, as the host's https does)
        browser = gpu.launch(p, args=[f"--host-resolver-rules=MAP {HOST} 127.0.0.1",
                                      f"--unsafely-treat-insecure-origin-as-secure={base}"])[0]

        def context():
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-GB")
            ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
            page = ctx.new_page()
            page.set_default_timeout(240000)
            page.errors, page.console, page.asked = [], [], []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            page.on("console", lambda m: page.console.append(m.text))
            page.on("request", lambda r: page.asked.append(r.url) if r.url.split("?")[0].endswith("/version.json") else None)
            page.route("**/version.json*", lambda route: route.fulfill(status=200, content_type="application/json",
                                                                         headers={"Cache-Control": "no-cache"}, body=json.dumps(served["v"])))
            return ctx, page

        def notes(page):
            return page.evaluate(NOTES)

        def reopen(page):
            """The menu closed and opened again: a read; its result settled."""
            n = page.evaluate("window.deployState.reads")
            page.evaluate("() => { window.menu.back(); }")
            page.evaluate("() => window.menu.open()")
            page.wait_for_function(f"() => window.deployState.reads > {n}")
            return notes(page)

        # ---------------------------------------------------------------- the menu over the city, the host changing
        ctx, page = context()
        page.goto(f"{base}/")
        page.wait_for_function(MENU)
        page.wait_for_function("() => window.deployState.reads >= 1 && document.getElementById('attrib').textContent.includes('Version')")
        s = notes(page)
        check(s["loaded"] == OLD["commit"] and s["version"] == OLD["commit"] and s["state"] == "same",
              f"opened: the version loaded with on window.deployVersion and deployState, the state same ({s['state']})")
        about = s["about"][s["about"].find("Version"):][:60]
        check("aaaaaaa (2026-12-20), data 2026-12-14a" in s["about"], f"About names it: {about!r}")
        check(not (s["menu"] or {}).get("shown"), "nothing shown in the menu")

        served["v"] = {**OLD, "deployed": "2026-12-20T23:00:00+01:00"}
        s = reopen(page)
        # (the city's menu.back() shows the paused ride's pause panel first: one read for both, its reason either)
        check(s["state"] == "same" and not s["menu"]["shown"] and s["why"] in ("menu", "pause"),
              f"the same commit served again: read when the menu opened ({s['why']}), nothing shown")

        served["v"] = NEW
        s = reopen(page)
        m = s["menu"]
        check(s["state"] == "changed" and m["shown"] and m["button"] and "A new version of the game is ready" in m["text"]
              and m["label"] == "Reload", f"another commit: the menu's line and its Reload button ({m})")
        check("alpha-<b>9</b>" in m["text"] and not m["markup"], "the tag from version.json written as text")
        check(s["last"] == NEW["commit"] and s["loaded"] == OLD["commit"] and s["at"],
              "window.deployState: what the page loaded with, what the host said last and when")
        page.evaluate("() => window.__mark = 1")
        page.evaluate("async () => (await import('/src/i18n.js')).setLang('cs')")
        s = notes(page)
        check("Je připravena nová verze hry" in s["menu"]["text"] and s["menu"]["label"] == "Načíst znovu",
              f"in Czech after the language changed: {s['menu']['text']!r}")
        page.evaluate("async () => (await import('/src/i18n.js')).setLang('en')")

        # a ride driven: a tile that failed reads nothing; the pause panel reads, for the tile
        page.evaluate("() => { window.menu.back(); window.ride.paused = false; window.ride.game.paused = false; }")
        page.wait_for_function("() => document.getElementById('menu').classList.contains('hidden') && !document.getElementById('pausePanel').classList.contains('show')")
        n = page.evaluate("window.deployState.reads")
        served["v"] = MARK
        page.evaluate("async () => (await import('/src/deployState.js')).failed('tile')")
        page.wait_for_timeout(1500)
        s = notes(page)
        check(s["reads"] == n and s["state"] == "changed", f"a tile failed while the ride is driven: no read ({s['reads'] - n})")
        page.evaluate("() => { window.ride.game.paused = true; }")
        page.wait_for_function("() => document.getElementById('pausePanel').classList.contains('show')")
        page.wait_for_function(f"() => window.deployState.reads > {n}")
        s = notes(page)
        check(s["why"] == "pause after tile" and s["state"] == "updating" and s["pause"]["shown"] and not s["pause"]["button"]
              and "being updated" in s["pause"]["text"], f"paused: read for the tile, the update's line at the pause panel ({s['why']}, {s['pause']})")
        page.click("#btnToMenu")
        page.wait_for_function(MENU)
        page.wait_for_function(f"() => window.deployState.reads > {s['reads']}")
        s = notes(page)
        check(s["state"] == "updating" and s["menu"]["shown"] and not s["menu"]["button"]
              and "The game is being updated on the server. Reload the page in a few minutes." == s["menu"]["text"],
              f"the host marked: the menu says the game is being updated, no button ({s['menu']})")

        # a ride's end (the end screen as both games fill it): the line in it
        served["v"] = NEW
        n = s["reads"]
        page.evaluate("""() => { window.menu.back(); const c = document.getElementById('resultsCard');
          const h = document.createElement('h1'), sub = document.createElement('div'); h.textContent = 'End'; sub.className = 'sub';
          c.replaceChildren(h, sub); document.getElementById('results').classList.remove('hidden'); }""")
        page.wait_for_function(f"() => window.deployState.reads > {n}")
        s = notes(page)
        check(s["why"] == "end" and s["end"]["shown"] and s["end"]["button"] and page.evaluate(
              "document.querySelector('#resultsCard h1 + .sub + .srvNote') !== null"), f"a ride's end: read, the line in the end screen ({s['end']})")
        page.evaluate("() => { document.getElementById('results').classList.add('hidden'); document.getElementById('resultsCard').replaceChildren(); window.menu.open(); }")

        # a note from a page older than the host says so
        sent = []

        def took(route):
            sent.append(json.loads(route.request.post_data or "{}"))
            route.fulfill(status=200, content_type="application/json", body='{"id":"t"}')
        page.route("**/feedback.php", took)
        page.evaluate("async () => (await import('/src/report.js')).sendNote({ note: 'test' })")
        host = (sent or [{}])[0].get("host") or {}
        check(host.get("state") == "changed" and host.get("commit") == NEW["commit"] and sent[0].get("version", {}).get("commit") == OLD["commit"],
              f"a note from the stale page says so: {host}")

        # the Reload button reloads the page
        with page.expect_navigation():
            page.click("#srvNote-menu button")
        check(page.evaluate("window.__mark") is None, "Reload reloaded the page")
        check(not page.errors, f"no page errors {page.errors[:3]}")
        ctx.close()

        # ---------------------------------------------------------------- a load that fails while the host updates
        for mark, want in ((MARK, "updating"), (OLD, "the developer's")):
            served["v"] = mark
            ctx, page = context()
            # (a file the deploy has not sent yet, or has removed: the city's start stops, naming the rebuild tool)
            page.route("**/data/city.graph.json*", lambda route: route.fulfill(status=404, body="not found"))
            page.goto(f"{base}/")
            page.wait_for_function("() => /Cannot start/.test(document.getElementById('loadPct').textContent)")
            if mark is MARK:
                page.wait_for_function("() => /being updated/.test(document.getElementById('loadStep').textContent)", timeout=30000)
            else:
                page.wait_for_timeout(3000)  # (the read after the failure settled)
            step = page.evaluate("document.getElementById('loadStep').textContent")
            dev = any("city.graph.json" in c and "#1459" in c for c in page.console)
            if mark is MARK:
                check("being updated" in step and "rebuild" not in step and dev,
                      f"a failed load while the host updates: the player's message ({step!r}), the developer's in the console ({dev})")
            else:
                check("no data/city.graph.json (tools/rebuild.py)" in step and not dev, f"the same failure on a host not updating keeps {want} message ({step[:90]!r})")
            ctx.close()

        # ---------------------------------------------------------------- localhost: nothing
        ctx, page = context()
        page.goto(f"http://127.0.0.1:{port}/")
        page.wait_for_function("() => window.deployState")
        page.wait_for_timeout(2000)
        check(page.evaluate("window.deployState.state") == "local" and not page.asked, f"localhost: no version.json asked for ({page.asked[:2]})")
        ctx.close()
        browser.close()
    server.shutdown()
    print(f"{'FAIL' if fails else 'ok'}: {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
