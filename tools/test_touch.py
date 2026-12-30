# SPDX-License-Identifier: AGPL-3.0-or-later
"""On-screen controls and the viewport-sized mirror (#79): python -P -E tools/test_touch.py [--line 17]
(its own server on a free port). #661: the five steps of both pedals, sliding, release, cancellation, brake
priority, the cab drag, the door controls and the emergency brake. Phone and tablet layouts keep the HUD, panel,
mirror and controls apart. A desktop keeps the keyboard and viewport-sized mirror. Full screen follows the
player's preference in either orientation, including pause and home-screen starts. A tablet's outside view turns
and zooms on the canvas by real touches (#1288).
"""
import argparse
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


WAIT = 60000  # ms the page has for a thing (a limit alone: a frame right after the start took over 5 s without a GPU)
FULL_IS = "!!(document.fullscreenElement || document.webkitFullscreenElement)"
FULL, NOT_FULL = f"() => {FULL_IS}", f"() => !{FULL_IS}"  # (functions: the page's policy runs no eval, #713)
# (Safari on an iPhone: a page has no Fullscreen API)
SAFARI = """for (const k of ['fullscreenEnabled', 'webkitFullscreenEnabled']) Object.defineProperty(Document.prototype, k, { get: () => false });
delete Element.prototype.requestFullscreen; delete Element.prototype.webkitRequestFullscreen;"""
# (a desktop browser that reports a coarse pointer without a touch screen, as the Firefox of #675's note)
COARSE = """const mm = window.matchMedia.bind(window);
window.matchMedia = (q) => /pointer: coarse/.test(q) ? { matches: true, media: q, addEventListener() {}, removeEventListener() {} } : mm(q);"""
# (switched on with 🎮 once, on a desktop)
STORED = "localStorage.setItem('tram-touch', '1');"
# (started from the home screen)
HOME = """const mm = window.matchMedia.bind(window);
window.matchMedia = (q) => /display-mode: (fullscreen|standalone)/.test(q) ? { matches: true, media: q, addEventListener() {}, removeEventListener() {} } : mm(q);"""


def menu(browser, port, line, script):
    """A phone's menu with a page script run first: (context, page, errors)."""
    ctx = browser.new_context(viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True)
    ctx.add_init_script(script)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/?line={line}", timeout=180000)
    page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
    return ctx, page, errors


def layout(page):
    """Check all the actual hit areas, the mirror and each HUD tile in CSS pixels."""
    return page.evaluate("""() => {
      const bad = [], boxes = [];
      for (const e of document.querySelectorAll('#touch button, #touchDesk button, #touchDesk .ctl:not(.inert), #mirror, #top > div')) {
        const {left:x, top:y, width:w, height:h} = e.getBoundingClientRect();
        if (!w || !h) continue;
        const k = e.id || e.dataset.c || e.dataset.k || e.textContent.trim();
        if (x < -.5 || y < -.5 || x+w > innerWidth+.5 || y+h > innerHeight+.5) bad.push(k+' off screen');
        if (!e.closest('#top') && e.dataset.c !== 'napeti' && (w < (k === 'smer' ? 88 : 44) || h < 44)) bad.push(k+' too small');
        for (const b of boxes) if (b.x < x+w-.5 && x < b.x+b.w-.5 && b.y < y+h-.5 && y < b.y+b.h-.5) bad.push(k+' over '+b.k);
        boxes.push({x,y,w,h,k});
      }
      const top = document.getElementById('top');
      const roof = document.querySelector('#cab .roof').getBoundingClientRect();
      const mirror = document.getElementById('mirror').getBoundingClientRect();
      if (mirror.width && mirror.top + 6 < roof.bottom) bad.push('roof over mirror');
      if (new Set(boxes.filter(b=>top.querySelector('#'+CSS.escape(b.k))).map(b=>b.y)).size>1) bad.push('HUD wraps');
      for (const sign of [-1,1]) {
        const steps = [...document.querySelectorAll('#touch [data-step]')].filter(e=>Math.sign(+e.dataset.step)===sign);
        if (steps.length !== 5 || steps.some((e,i)=>+e.dataset.step !== sign*(i+1) ||
           (i && e.getBoundingClientRect().top >= steps[i-1].getBoundingClientRect().top))) bad.push('pedal order '+sign);
      }
      return bad;
    }""")


def until(page, what, arg=None, limit=WAIT):
    """Wait for `what` (a function's source) in the page, at most `limit` ms; the check after it says what is missing."""
    try:
        page.wait_for_function(what, arg=arg, timeout=limit)
    except PlaywrightTimeout:
        pass


# the boxes layout() checks, with the window's size
BOXES = """() => [innerWidth, innerHeight, ...[...document.querySelectorAll('#touch button, #touchDesk button, #touchDesk .ctl, #mirror, #top > div, #cab .roof')]
  .map((e) => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round).join(); })]"""


def still(page, read, limit=20):
    """What `read` (a function's source) gives once it is the same, and not null, twice four drawn frames apart: what a
    change set off in the page is over then. (A fixed 0.3 s is one frame without a GPU.) After `limit` s its last
    answer: the check that follows says what is wrong."""
    return page.evaluate("""async (limit) => {
      const read = %s, end = performance.now() + limit * 1000;
      for (let was = null; ;) {
        for (let i = 0; i < 4; i++) await new Promise(requestAnimationFrame);
        await new Promise((ok) => setTimeout(ok, 50)); // (the panel follows 30 times a second, a screen may be faster)
        const now = await read(), text = JSON.stringify(now);
        if (now !== null && text === was || performance.now() > end) return now;
        was = text;
      }
    }""" % read, limit)


def laid_out(page, w=None, h=None):
    """layout() of the page, its window first made w x h: read once the boxes stand still."""
    if w:
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_function("([w, h]) => innerWidth === w && innerHeight === h", arg=[w, h], timeout=WAIT)
    still(page, BOXES)
    return layout(page)


def outside(page):
    page.tap("#touchDesk [data-more]")
    page.tap("#pSheet [data-key='v']")


def paused(page):
    """Paused by II: what's wrong with the pause panel's place, [] when nothing."""
    page.tap("#touch button[data-k='p']")
    page.wait_for_selector("#pausePanel.show", timeout=WAIT)
    return page.evaluate("""() => {
      const box = (e) => e.getBoundingClientRect(), bad = [];
      const touch = [...document.querySelectorAll('#touch button')].filter((e) => e.offsetParent);
      for (const b of document.querySelectorAll('#pausePanel button')) {
        const r = box(b);
        if (r.left < 0 || r.top < 0 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5) bad.push(`${b.id} off the screen`);
        for (const o of touch.map(box)) if (r.left < o.right - 0.5 && o.left < r.right - 0.5 && r.top < o.bottom - 0.5 && o.top < r.bottom - 0.5) bad.push(`${b.id} under a button`);
      }
      return bad;
    }""")


# the canvas's pointer events counted (a drag the browser takes over ends in a pointercancel)
COUNT = """() => { const c = document.getElementById('gl'), n = window.__ptr = { down: 0, move: 0, up: 0, cancel: 0 };
  for (const k of ['down', 'move', 'up', 'cancel']) c.addEventListener(`pointer${k}`, () => n[k]++, true); }"""
CAMERA = "[camera.position.x, camera.position.y, camera.position.z]"


def touch_drag(cdp, page, start, end, steps=30):
    """touch points moved together from `start` to `end` in `steps` by CDP touch events: the camera at each fifth step"""
    points = lambda ps: [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(ps)]  # noqa: E731
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": points(start)})
    at = [page.evaluate(CAMERA)]
    for k in range(1, steps + 1):
        f = k / steps
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": points([(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                                                                                          for a, b in zip(start, end)])})
        page.wait_for_timeout(30)
        if k % 5 == 0:
            at.append(page.evaluate(CAMERA))
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(200)
    counted = page.evaluate("({ ...window.__ptr })")
    page.evaluate("Object.assign(window.__ptr, { down: 0, move: 0, up: 0, cancel: 0 })")
    dist = lambda a, b: round(sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5, 2)  # noqa: E731
    return {**counted, "first": dist(at[0], at[len(at) // 2]), "last": dist(at[len(at) // 2], at[-1])}


def shift(browser, port, line, vp, mobile, before=None, script=None, dpr=1):
    ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, is_mobile=mobile, has_touch=mobile, device_scale_factor=dpr)
    if script:
        ctx.add_init_script(script)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/?line={line}", timeout=180000)
    page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
    if before:
        before(page)
    page.click("#btnStart")
    page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=60000)
    return ctx, page, errors


def phone_failures(r):
    """Same checks on the first phone in isolation and across all sizes in a full run."""
    fails = []
    if not r["buttons"]:
        fails.append("no on-screen controls on a phone")
    if not r["switchHeld"]:
        fails.append("the held switch button vanished as the contact passed")
    if r["doors"] != "closed" or r["notch"] != 3 or r["kmh"] <= 1:
        fails.append(f"the buttons did not drive the tram (doors {r['doors']}, J3 held 1.2 s: lever {r['notch']}, {r['kmh']} km/h)")
    if r["tap"] != [1, 0] or r["back"] != 0:
        fails.append(f"the sprung lever: touched and lifted {r['tap']} (want [1, 0]), let go {r['back']} (want 0)")
    if r["key"][0] != -1 or not -5 <= r["key"][1] <= -3 or r["key"][2] != 0:
        fails.append(f"S held, its repeat, 1.2 s on, let go: lever {r['key']} (want -1, -3 to -5, 0)")
    if r["held"] != -6 or r["released"] != 0:
        fails.append(f"emergency brake held {r['held']}, released {r['released']} (want -6, 0)")
    if r["stopBrake"] != [-6, -5, 0]:
        fails.append(f"Space and S held, Space let go, S let go: lever {r['stopBrake']} (want [-6, -5, 0])")
    if r["stopPedal"] != [-5, 0]:
        fails.append(f"STOP released with brake pedal held, then lifted: {r['stopPedal']} (want [-5, 0])")
    if r["orbit"] < 5:
        fails.append("a drag does not turn the outside view")
    if r["phoneErrors"]:
        fails.append(f"page errors: {r['phoneErrors']}")
    if not r["asked"] or r["noFull"] != [False, "0"]:
        fails.append(f"full screen: a phone not asked, or 'Not now' still went full screen ({r['noFull']})")
    if r["pedals"] != [4, -2, 0, 0]:
        fails.append(f"brake priority, release, cancellation: {r['pedals']}")
    if min(r["look"]) < .1:
        fails.append(f"two-axis cab drag: {r['look']}")
    if max(map(abs, r["forward"])) > .08:
        fails.append(f"cab still turned after release: {r['forward']}")
    if r["mirrorTap"][0] <= r["mirrorTap"][1]:
        fails.append(f"tap to enlarge and restore the mirror: {r['mirrorTap']}")
    for size, bad in r["layout"].items():
        if bad:
            fails.append(f"layout {size}: {'; '.join(bad)}")
    for size, bad in r["pause"].items():
        if bad:
            fails.append(f"pause panel at {size}: {'; '.join(bad)}")
    pf = r["pauseFs"]
    if not (pf["label"].startswith("⛶") and pf["in"] and pf["out"] and pf["leave"] != pf["label"]):
        fails.append(f"⛶ on the pause panel did not enter and leave full screen, or its label stays: {pf}")
    return fails


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    ap.add_argument("--phone", action="store_true", help="only the first phone drive, including pedals, cab and pause")
    args = ap.parse_args()
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port, r, fails = server.server_port, {}, []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            def no(page):
                r["asked"] = page.is_visible("#fsAsk")
                page.tap("#fsAsk button[data-a='0']")
            ctx, page, errors = shift(browser, port, args.line, (390, 844), True, no, dpr=3)
            r["noFull"] = [page.evaluate(FULL), page.evaluate("localStorage.getItem('tram-fullscreen')")]
            r["layout"] = {"390x844@3": laid_out(page)}
            page.tap("#mirror")
            r["mirrorTap"] = [page.locator("#mirror").bounding_box()["width"]]
            page.tap("#mirror")
            r["mirrorTap"].append(page.locator("#mirror").bounding_box()["width"])
            r["buttons"] = page.is_visible("#touch [data-step='1']")
            # Bring just the HUD's next contact within range. The held button must stay under
            # the finger as the contact passes and let go even when it is no longer needed.
            page.evaluate("window.game.nextContact = () => ({contact: window.game.tram.panto + 50, required: 'diverging'})")
            switch = page.locator("#touch [data-k=y]")
            switch.wait_for(state="visible", timeout=WAIT)
            box = switch.bounding_box()
            page.mouse.move(box["x"] + 20, box["y"] + 20)
            page.mouse.down()
            page.wait_for_function("() => window.game.input?.switchBtn", timeout=WAIT)
            page.evaluate("window.game.nextContact = () => null")
            page.wait_for_timeout(300)
            r["switchHeld"] = switch.is_visible()
            page.mouse.up()
            page.wait_for_function("() => !window.game.input.switchBtn", timeout=WAIT)
            switch.wait_for(state="hidden", timeout=WAIT)
            page.evaluate("delete window.game.nextContact")
            # (headless software WebGL draws line 17 at ~2.5 fps, so game time crawls: the test steps it)
            step = lambda sec: page.evaluate(f"for (let i = 0; i < {int(sec / 0.05)}; i++) window.game.update(0.05, {{}})")  # noqa: E731
            page.tap("#touchDesk [data-c='dvere2']")
            step(6)
            r["doors"] = page.evaluate("window.game.doorState")
            page.tap("#touchDesk [data-neutral]")
            lever = "window.game.tram.eq.lever"  # (arcade: the lever; the pedals follow on the next step)
            def pedal(n):
                b = page.locator(f"#touch [data-step='{n}']").bounding_box()
                return {"x": b["x"] + b["width"] / 2, "y": b["y"] + b["height"] / 2}
            page.mouse.move(**pedal(1))
            page.mouse.down()
            r["tap"] = [page.evaluate(lever)]
            page.mouse.up()
            r["tap"].append(page.evaluate(lever))
            page.mouse.down()
            page.mouse.move(**pedal(3))
            step(1.2)
            r["notch"] = page.evaluate(lever)
            step(2)
            page.mouse.up()
            r["back"] = page.evaluate(lever)
            step(3)
            cdp = ctx.new_cdp_session(page)

            def fingers(kind, *steps):
                points = [dict(pedal(n), id=i) for i, n in enumerate(steps)]
                cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

            fingers("touchStart", 4)
            r["pedals"] = [page.evaluate(lever)]
            fingers("touchStart", 4, -2)
            r["pedals"].append(page.evaluate(lever))
            # CDP ends the listed finger. Keep the cancelled drive finger on the screen.
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": [dict(pedal(-2), id=1)]})
            r["pedals"].append(page.evaluate(lever))
            fingers("touchEnd")
            fingers("touchStart", -4)
            fingers("touchCancel")
            r["pedals"].append(page.evaluate(lever))
            r["kmh"] = round(page.evaluate("window.game.tram.v") * 3.6, 1)
            # the keyboard's S the same: a step at once, the key's repeat no step of its own, held on, let go 0
            page.keyboard.down("s")
            page.keyboard.down("s")  # (held: Playwright sends it as a repeat)
            r["key"] = [page.evaluate(lever)]
            step(1.2)
            r["key"].append(page.evaluate(lever))
            page.keyboard.up("s")
            r["key"].append(page.evaluate(lever))
            # the emergency brake: held, then let go (0, as any let go of the lever in the Simple controls)
            stop = page.locator("#touchDesk [data-stop]").bounding_box()
            page.mouse.move(stop["x"] + 20, stop["y"] + 20)
            page.mouse.down()
            r["held"] = page.evaluate("window.game.tram.eq.lever")
            page.mouse.up()
            r["released"] = page.evaluate("window.game.tram.eq.lever")
            fingers("touchStart", -2)
            page.keyboard.down("Space")
            page.keyboard.up("Space")
            r["stopPedal"] = [page.evaluate(lever)]
            fingers("touchEnd")
            r["stopPedal"].append(page.evaluate(lever))
            # brake held while the emergency stop is let go: brake step 5, until brake is let go too (maintainer, 2026-11-23)
            page.keyboard.down("Space")
            page.keyboard.down("s")
            r["stopBrake"] = [page.evaluate(lever)]
            page.keyboard.up("Space")
            r["stopBrake"].append(page.evaluate(lever))
            page.keyboard.up("s")
            r["stopBrake"].append(page.evaluate(lever))
            # The glass moves the head in both axes. Lifting returns to the cab's forward view.
            start = page.evaluate("[camera.rotation.x,camera.rotation.y]")
            page.mouse.move(160, 300)
            page.mouse.down()
            page.mouse.move(250, 420, steps=6)
            until(page, "([x, y]) => Math.min(camera.rotation.x - x, camera.rotation.y - y) >= .1", start)
            r["look"] = page.evaluate("([x,y])=>[camera.rotation.x-x,camera.rotation.y-y]", start)
            page.mouse.up()
            until(page, "([x, y]) => Math.max(Math.abs(camera.rotation.x - x), Math.abs(camera.rotation.y - y)) <= .08", start)
            r["forward"] = page.evaluate("([x,y])=>[camera.rotation.x-x,camera.rotation.y-y]", start)
            outside(page)
            page.wait_for_timeout(600)
            a = page.evaluate("[camera.position.x, camera.position.z]")
            page.mouse.move(195, 300)
            page.mouse.down()
            page.mouse.move(345, 300, steps=8)
            page.mouse.up()
            page.wait_for_timeout(300)
            b = page.evaluate("[camera.position.x, camera.position.z]")
            r["orbit"] = round(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5, 1)
            outside(page)
            r["layout"]["844x390@3"] = laid_out(page, 844, 390)
            laid_out(page, 390, 844)
            # ⛶ on the pause panel (#691): in, then out
            r["pause"] = {"390x844": paused(page)}
            fs = {"label": page.text_content("#btnFs")}
            page.tap("#btnFs")
            page.wait_for_function(FULL, timeout=WAIT)
            fs["in"] = page.evaluate(FULL)
            # (the page writes the label at the browser's fullscreenchange, a frame after full screen is there)
            until(page, "(was) => document.getElementById('btnFs').textContent !== was", fs["label"])
            fs["leave"] = page.text_content("#btnFs")
            page.tap("#btnFs")
            page.wait_for_function(NOT_FULL, timeout=WAIT)
            fs["out"] = not page.evaluate(FULL)
            r["pauseFs"] = fs
            r["phoneErrors"] = errors[:3]
            ctx.close()
            if args.phone:
                browser.close()
                print(json.dumps(r))
                fails = phone_failures(r)
                if fails:
                    sys.exit("; ".join(fails))
                print("touch: phone drive, pedals, view and pause passed")
                return
            # landscape: the question's yes, full screen again on a start after leaving it, the layout at two sizes
            def yes(page):
                r["askedL"] = page.is_visible("#fsAsk")
                page.tap("#fsAsk button[data-a='1']")
                page.wait_for_function(FULL, timeout=WAIT)
                page.evaluate("document.exitFullscreen()")
                page.wait_for_function(NOT_FULL, timeout=WAIT)
            ctx, page, errors = shift(browser, port, args.line, (844, 390), True, yes, dpr=2)
            page.wait_for_function(FULL, timeout=WAIT)
            r["fullAgain"] = page.evaluate(FULL)
            r["layout"]["844x390@2"] = laid_out(page)
            page.evaluate("document.exitFullscreen()")  # (a full-screen window can't be resized)
            page.wait_for_function(NOT_FULL, timeout=WAIT)
            r["layout"]["360x740@2"] = laid_out(page, 360, 740)
            r["layout"]["740x360@2"] = laid_out(page, 740, 360)
            r["pause"]["740x360"] = paused(page)
            page.tap("#btnResume")
            r["layout"]["640x360"] = laid_out(page, 640, 360)
            r["pause"]["640x360"] = paused(page)
            r["landscapeErrors"] = errors[:3]
            ctx.close()
            # a tablet: a finger's long drag and a pinch on the canvas in the outside view, by touch events (#1288)
            def no_full(page):
                if page.is_visible("#fsAsk"):
                    page.tap("#fsAsk button[data-a='0']")
            ctx, page, errors = shift(browser, port, args.line, (768, 1024), True, no_full)
            for w, h in [(768, 1024), (1024, 768), (360, 740), (800, 600), (568, 320), (768, 1024)]:
                r["layout"][f"{w}x{h}"] = laid_out(page, w, h)
            outside(page)
            page.wait_for_timeout(600)
            page.evaluate(COUNT)
            cdp = ctx.new_cdp_session(page)
            r["tablet"] = {"touchAction": page.evaluate("getComputedStyle(document.getElementById('gl')).touchAction"),
                           "drag": touch_drag(cdp, page, [(200, 500)], [(560, 560)]),
                           "pinch": touch_drag(cdp, page, [(330, 500), (430, 500)], [(180, 500), (580, 500)]),
                           "zoom": page.evaluate("visualViewport.scale"), "errors": errors[:3]}
            ctx.close()
            # the controls switched off in the menu: 🎮 stays in the shift and brings them back; ⛶ apart from it
            def off(page):
                a, b = (page.locator(q).bounding_box() for q in (".tbToggle:not(.fs)", ".tbToggle.fs"))
                r["apart"] = round(abs(b["x"] - a["x"]))
                page.tap(".tbToggle:not(.fs)")
            ctx, page, errors = shift(browser, port, args.line, (844, 390), True, off)
            way = {"off": not page.evaluate("document.body.classList.contains('touch')"), "toggle": page.is_visible(".tbToggle:not(.fs)")}
            way["factsOff"] = page.evaluate("import('/src/perf.js').then((m) => m.machine({ getContext() { throw 0; } }).controls)")
            if way["toggle"]:
                page.tap(".tbToggle:not(.fs)")
            way["back"] = page.evaluate("document.body.classList.contains('touch')") and page.is_visible("#touch button[data-k='p']")
            way["factsOn"] = page.evaluate("import('/src/perf.js').then((m) => m.machine({ getContext() { throw 0; } }).controls)")
            way["errors"] = errors[:3]
            r["wayBack"] = way
            ctx.close()
            # Safari on an iPhone, then started from the home screen; the manifest and its icons
            ctx, page, errors = menu(browser, port, args.line, SAFARI)
            r["safari"] = {"hint": page.is_visible("#fsAsk.home"), "text": page.text_content("#fsAsk span"),
                           "toggle": page.is_visible(".tbToggle.fs")}
            page.tap("#fsAsk button")
            r["safari"]["after"] = [page.is_visible("#fsAsk"), page.evaluate("localStorage.getItem('tram-fullscreen')")]
            r["safari"]["errors"] = errors[:3]
            ctx.close()
            ctx, page, errors = menu(browser, port, args.line, HOME)
            r["home"] = {"asked": page.is_visible("#fsAsk"), "toggle": page.is_visible(".tbToggle.fs"),
                         "fs": page.evaluate("document.body.classList.contains('fs')"), "errors": errors[:3]}
            r["manifest"] = page.evaluate("""async () => {
              const href = document.querySelector('link[rel=manifest]').href, m = await (await fetch(href)).json();
              const urls = [...m.icons.map((i) => new URL(i.src, href).href), document.querySelector('link[rel=apple-touch-icon]').href];
              const got = await Promise.all(urls.map(async (u) => { const x = await fetch(u); return [x.status, x.headers.get('content-type')]; }));
              return { display: m.display, orientation: m.orientation, icons: got };
            }""")
            ctx.close()
            r["mirror"] = {}
            for vp in ((1280, 720), (2560, 1440)):
                ctx, page, errors = shift(browser, port, args.line, vp, False)
                box = page.locator("#mirror").bounding_box()
                r["mirror"][f"{vp[0]}x{vp[1]}"] = [round(box["width"]), round(box["height"])]
                r.setdefault("deskButtons", []).append(page.is_visible("#touch [data-step='1']"))
                r.setdefault("deskAsked", []).append(page.evaluate("!!document.getElementById('fsAsk')?.classList.contains('show')"))
                ctx.close()
            # a desktop reporting a coarse pointer without touch (#675): hidden at load, ⛶ in the menu changes nothing;
            # one switched on with 🎮 once: shown, and the menu's 🎮 says so
            seen = {}
            def full(page):
                seen["menu"] = [page.evaluate("document.body.classList.contains('touch')"), page.evaluate("document.querySelector('.tbToggle:not(.fs)').classList.contains('on')")]
                page.click(".tbToggle.fs")
                page.wait_for_timeout(300)
                seen["afterFull"] = page.evaluate("document.body.classList.contains('touch')")
            ctx, page, errors = shift(browser, port, args.line, (1699, 1016), False, full, COARSE)
            r["deskCoarse"] = {**seen, "shift": page.is_visible("#touch [data-step='1']"), "errors": errors[:3]}
            ctx.close()
            def menu_on(page):
                seen["stored"] = page.evaluate("document.querySelector('.tbToggle:not(.fs)').classList.contains('on')")
            ctx, page, errors = shift(browser, port, args.line, (1280, 720), False, menu_on, STORED)
            r["deskStored"] = {"marked": seen["stored"], "shift": page.is_visible("#touch [data-step='1']"), "errors": errors[:3]}
            ctx.close()
            browser.close()
    finally:
        server.shutdown()
    print(json.dumps(r))
    fails.extend(phone_failures(r))
    tb = r["tablet"]
    d, pi = tb["drag"], tb["pinch"]
    if d["cancel"] or d["move"] < 30 or d["first"] < 1 or d["last"] < 1:
        fails.append(f"a finger's drag on a tablet: the browser took it ({d['cancel']} pointercancel, {d['move']} of 30 moves) or the view "
                     f"stopped turning (m moved in its halves: {d['first']}, {d['last']}): {tb}")
    if pi["cancel"] or pi["move"] < 60 or pi["first"] + pi["last"] < 1 or tb["zoom"] != 1 or tb["errors"]:
        fails.append(f"a pinch on a tablet: the browser took it, the page zoomed or the view did not: {tb}")
    if any(r["deskButtons"]):
        fails.append("on-screen controls shown on a desktop")
    if r["deskCoarse"] != {"menu": [False, False], "afterFull": False, "shift": False, "errors": []}:
        fails.append(f"a desktop reporting a coarse pointer without touch: controls shown, or changed by ⛶ (#675): {r['deskCoarse']}")
    if r["deskStored"] != {"marked": True, "shift": True, "errors": []}:
        fails.append(f"a desktop with the controls switched on: not shown, or the menu's 🎮 does not say so: {r['deskStored']}")
    if not r["askedL"] or not r["fullAgain"]:
        fails.append("full screen: 'Full screen' or the next start after leaving it did not enter it")
    if any(r["deskAsked"]):
        fails.append("full screen asked on a desktop")
    wb = r["wayBack"]
    if wb != {"off": True, "toggle": True, "factsOff": False, "back": True, "factsOn": True, "errors": []}:
        fails.append(f"controls switched off on a phone: no way back in the shift, or the note's facts miss it: {wb}")
    if r["apart"] < 300:
        fails.append(f"⛶ only {r['apart']} px from 🎮")
    sf = r["safari"]
    if not sf["hint"] or "Add to Home Screen" not in (sf["text"] or "") or sf["toggle"] or sf["after"] != [False, "0"] or sf["errors"]:
        fails.append(f"Safari on an iPhone: the home-screen hint not shown once, or ⛶ offered: {sf}")
    if r["home"]["asked"] or r["home"]["toggle"] or not r["home"]["fs"] or r["home"]["errors"]:
        fails.append(f"started from the home screen: asked, ⛶ offered or not counted as full screen: {r['home']}")
    m = r["manifest"]
    if m["display"] != "fullscreen" or m["orientation"] != "any" or any(st != 200 or "image/png" not in (ct or "") for st, ct in m["icons"]):
        fails.append(f"the web manifest or its icons: {m}")
    if r["landscapeErrors"]:
        fails.append(f"page errors in landscape: {r['landscapeErrors']}")
    (w0, h0), (w1, h1) = r["mirror"].values()
    if not h1 > h0 * 1.5 or abs(w0 / h0 - 150 / 190) > 0.03 or abs(w1 / h1 - 150 / 190) > 0.03:
        fails.append(f"the mirror does not grow with the viewport at a fixed aspect: {r['mirror']}")
    if fails:
        sys.exit("; ".join(fails))
    print("touch: buttons drive the tram, emergency brake held and let go, outside view turns, mirror sized by the viewport, "
          "full screen asked once and entered on a start, the landscape layout, Safari's home screen, the manifest, the way back to the controls: pass")


if __name__ == "__main__":
    main()
