# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's text in the fonts the decision names (#1600; docs/decisions/2026-12-28-text-fonts.md, tools/text_fonts.py
decided): python -P -E tools/test_game_fonts.py [--pictures DIR]   (its own server on a free port; needs line 17 and the city)

- On a line's ride and on the city's page, on a desktop and on a phone: every stack of the sources is drawn in an entry
  the decision allows it; the panel's plates, lamp labels and figures are in the game's own Barlow Condensed letter by
  letter, by the browser's own answer (the DevTools protocol), a Czech plate too; no board was drawn before its face had
  come; the game says no face is missing (game.fonts), and none is asked from another host.
- With the font files refused: the game starts all the same, says which faces are missing, its labels stand in the
  system's font, and the check above sees it.
- With the font files late: the wait ends in its time, and the panel takes the face when it comes.
--pictures: the panel of both desks and the built-in cars' boards, saved there.
"""
import argparse
import base64
import faulthandler
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drive_screen  # noqa: E402
import gpu  # noqa: E402
import text_fonts as T  # noqa: E402
from shot import site  # noqa: E402

NEED = ["line17.json", "tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]
OURS = "Barlow Condensed"
LABELS = "#dash .plate .t, #touchDesk .plate, #dash .lstrip .lab .t, #dash .meter .fig, #dash .meter .unit, #dash .speedo .fig"
# every font set on a canvas with whether our faces in it had come by then
HOOK = """(() => { window.__drawn = []; const d = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, 'font');
  Object.defineProperty(CanvasRenderingContext2D.prototype, 'font', { ...d, set(v) { const f = [...document.fonts].filter((x) => String(v).includes(x.family.replace(/["']/g, '')));
    if (/Barlow|D-DIN/.test(v)) window.__drawn.push([String(v), f.length > 0 && f.every((x) => x.status === 'loaded')]); d.set.call(this, v); } }); })();"""
# the built-in cars' boards and a switch's number plate, side by side in one picture (its data URL)
BOARDS = r"""async () => { const M = await import('/src/models.js'); await import('/src/fonts.js').then((F) => F.fontsReady(), () => {}); // (an older code has none)
  const boards = [], see = (o) => o.traverse((m) => { const i = m.material?.map?.image; if (i?.getContext && i.width <= 560 && !boards.includes(i)) boards.push(i); });
  for (const [variant, dest] of [['T3SUCS', 'Sídliště Řepy'], ['T3', 'Nádraží Holešovice'], ['T3M', 'Ďáblice']]) see(M.makeT3({ line: '17', cars: 1, vehicle: 't3simple', variant, dest, run: '805' }));
  see(M.makeSwitchIndicator({ number: '663' }));
  const c = document.createElement('canvas'); c.width = 1100; c.height = 900; const g = c.getContext('2d'); g.fillStyle = '#667'; g.fillRect(0, 0, 1100, 900);
  let x = 10, y = 10, tall = 0; for (const b of boards) { if (x + b.width > 1090) { x = 10; y += tall + 10; tall = 0; } g.drawImage(b, x, y); x += b.width + 10; tall = Math.max(tall, b.height); }
  return c.toDataURL('image/jpeg', 0.9); }"""


def ours(fonts):
    """Whether a text is drawn in our face alone (its 600 calls itself "Barlow Condensed SemiBold")."""
    return all(own and name.startswith(OURS) for name, own in fonts)


# The T3M's 28 by 19 number displays (#1572). Sample the centre of each diode
# on both canvases after the lazy font arrives. Only the front has a rim.
DOTS = """async () => { const M = await import('/src/models.js'), out = [];
  const { rbMat, rearMat } = M.makeT3({ line: '17', cars: 1, vehicle: 't3simple', variant: 'T3M', run: '805' }).userData.mats;
  for (const [mat, rim] of [[rbMat, 5], [rearMat, 0]]) {
    await mat.map.userData.ready;
    const c = mat.map.image, { width: w, height: h } = c, d = c.getContext('2d').getImageData(0, 0, w, h).data;
    let n = 0, was = false;
    for (let col = 0; col < 28; col++) {
      const x = rim + Math.floor((col + 0.5) * (w - 2 * rim) / 28);
      let lit = false;
      for (let row = 0; row < 19; row++) {
        const y = rim + Math.floor((row + 0.5) * (h - 2 * rim) / 19);
        lit ||= d[(y * w + x) * 4 + 1] > 200;
      }
      if (lit && !was) n++;
      was = lit;
    }
    out.push(n);
  }
  return out; }"""


def page_of(browser, url, path, phone, lang, start, block=False, hold=False):
    ctx = browser.new_context(viewport={"width": 844, "height": 390} if phone else {"width": 1600, "height": 900}, is_mobile=phone, has_touch=phone, device_scale_factor=2 if phone else 1)
    ctx.add_init_script(HOOK)
    ctx.add_init_script(f"try {{ localStorage.setItem('tram.lang', '{lang}'); localStorage.setItem('tram-fullscreen', '0'); localStorage.removeItem('tram-panel-fold'); }} catch {{}}")
    page = ctx.new_page()
    page.asked = []
    page.on("request", lambda r: page.asked.append(r.url) if r.resource_type == "font" else None)
    if block:
        page.route("**/*.woff2", lambda r: r.abort())
    page.held = []
    if hold:  # (kept waiting until the test lets them through)
        page.route("**/*.woff2", lambda r: page.held.append(r))  # (a lambda: Playwright 1.65 refuses a built-in method as a handler)
    page.goto(url + path, timeout=60000, wait_until="commit")  # (a font still on its way holds back the page's load event; nothing in the game waits for that)
    page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=300000)
    if start:
        page.click("#btnStart")
        page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=120000)
        page.wait_for_timeout(500)
    return ctx, page


def drawn_in(ctx, page):
    """[(the label's text, the fonts the browser drew it in)] of the panel's labels in view."""
    cdp = ctx.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument")["root"]["nodeId"]
    out = []
    for node in cdp.send("DOM.querySelectorAll", {"nodeId": root, "selector": LABELS})["nodeIds"]:
        fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
        if fonts:
            out.append((cdp.send("DOM.getOuterHTML", {"nodeId": node})["outerHTML"][:90], [(f["familyName"], f["isCustomFont"]) for f in fonts]))
    return out


def astray(page, ask, names):
    """The stacks this page draws in an entry the decision does not allow them: ["stack: the entry"]."""
    got = page.evaluate(T.PROBE, {"stacks": ask, "names": names})["stacks"]
    return [f"{p['key']}: {got[p['key']].get('winner')}" for p in ask
            if (got[p["key"]].get("winner") or "").strip('"').lower() not in T.decided([t.strip('"') for t in p["tokens"]])]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pictures", help="a folder for the panel's and the boards' pictures")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    faulthandler.dump_traceback_later(840, exit=True)
    if missing := [f for f in NEED if not os.path.exists(os.path.join(T.ROOT, "data", f))]:
        print(f"no data/ {missing}: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    if a.pictures:
        os.makedirs(a.pictures, exist_ok=True)
    ask, fails = T.probes(T.scan()), []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        if not ok:
            fails.append(what)

    with sync_playwright() as p, site(T.ROOT) as url:
        browser = gpu.launch(p)[0]
        for what, path, phone, lang in (("a line's ride", "/index.html?line=17", False, "en"), ("a line's ride on a phone, in Czech", "/index.html?line=17", True, "cs")):
            ctx, page = page_of(browser, url, path, phone, lang, True)
            bad = astray(page, ask, [OURS])
            check(bad == [], f"{what}: every stack in a font the decision names: {bad}")
            labels = drawn_in(ctx, page)
            other = [x for x in labels if not ours(x[1])]
            check(len(labels) > 12 and other == [], f"{what}: {len(labels)} labels in our {OURS}: {other[:4]}")
            early = page.evaluate("() => window.__drawn.filter(([, come]) => !come).map(([f]) => f)")
            check(page.evaluate("() => window.__drawn.length") > 0 and early == [], f"{what}: no board or sign drawn before its face had come: {early[:3]}")
            check(page.evaluate("() => window.game.fonts()") == [], f"{what}: no face missing")
            check(page.asked and all(u.startswith(url) for u in page.asked), f"{what}: {len(page.asked)} font files, all from our own host")
            if not phone:
                dots = page.evaluate(DOTS)
                check(dots == [2, 2], f"{what}: a T3M's dot-matrix 17 is two figures apart at both ends: {dots}")
            if a.pictures:
                page.screenshot(path=os.path.join(a.pictures, f"panel-{'phone' if phone else 'desk'}.jpg"), type="jpeg", quality=85)
                if not phone:
                    with open(os.path.join(a.pictures, "boards.jpg"), "wb") as f:
                        f.write(base64.b64decode(page.evaluate(BOARDS).split(",")[1]))
            ctx.close()
        ctx, page = drive_screen.open_page(browser, url, "landscape", "cs")
        bad = astray(page, ask, [OURS])
        check(bad == [], f"the city's ride on a phone: every stack in a font the decision names: {bad}")
        check(page.evaluate("() => window.ride.game.fonts()") == [], "the city's ride: no face missing")
        ctx.close()
        # ---- the files refused
        ctx, page = page_of(browser, url, "/index.html?line=17", False, "en", True, block=True)
        gone = page.evaluate("() => window.game.fonts()")
        check(gone == [f"{OURS} 600", f"{OURS} 700", "D-DIN Condensed 700"], f"the font files refused: the ride starts and says so: {gone}")
        bad = astray(page, ask, [OURS])
        check(any(OURS.lower() in b for b in bad), f"and this check sees it: {len(bad)} stacks astray")
        check(all(not own for _, fonts in drawn_in(ctx, page) for _, own in fonts), "the labels in the system's font")
        ctx.close()
        # ---- the files late: let through once the ride has begun without them
        ctx, page = page_of(browser, url, "/index.html?line=17", False, "en", True, hold=True)
        check(len(page.held) == 5 and len(page.evaluate("() => window.game.fonts()")) == 3, f"the font files late: the ride began without them: {len(page.held)} on their way")
        for r in page.held:
            r.continue_()
        page.wait_for_function("() => window.game.fonts().length === 0", timeout=60000)
        page.wait_for_timeout(400)
        other = [x for x in drawn_in(ctx, page) if not ours(x[1])]
        check(other == [], f"and the panel takes them when they come: {other[:3]}")
        ctx.close()
        browser.close()
    print("\nOK" if not fails else f"\nFAILED {len(fails)}: " + "; ".join(f[:120] for f in fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
