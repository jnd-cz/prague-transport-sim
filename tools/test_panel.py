# SPDX-License-Identifier: AGPL-3.0-or-later
"""The driver's panel and the cab's frame (#246): python -P -E tools/test_panel.py [--line 17] (its own server on a free
port, 1600 x 900). Checks:
- the lower limit on all speedometers, its fade with distance and the arc down to it, with assistance on and off;
- the lamp strip's V (výstup): dark before a passenger's stop request, lit from it until the doors open, dark at a
  request stop nobody gets off at (src/panel.js requested);
- the heaters' knobs point at their position labels in every position (src/panel.js POS), the control switch's
  handle at its mark 1 (CAM);
- the cab frame leaves the mirror's picture out while it is shown, and covers it when the mirror is off (src/cabframe.js);
- the eye stays still relative to a steadily moving car, and its window frame is repainted only on change (#705);
- in windows from 1600 x 900 to 5120 x 1305, the head ahead: the band's sections meet with no gap and no rounded corner, and no group
  of a side's controls is cut by the window's edge or the game's block; on the wide ones the sides show some (src/panel.js sidePlaces);
- with the head turned all the way left, the cab's rear wall stands at the screen's left edge (src/cabframe.js REAR);
- every figure of every meter, the panel's and the compact strips', lies inside its plate and off its unit letter, in the
  page's font and in Arial, as wide as a phone's Roboto (src/panel.js meter(), #691);
- (#249, the maintainer's Firefox at 3840 x 2008: labels larger than their plates) in Firefox with a 16 px minimum font size (its fonts
  settings), every plate's and lamp's label drawn as large as without one (within 1 px, 5 % wide) and none past its plate
  (src/panel.js fit, minFont); skipped without Playwright's Firefox."""
import argparse
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# the V lamp at a request stop somebody gets off at: before the press, after it, once the doors opened; and with nobody
# getting off
REQUEST = """async () => {
  // (the panel draws its lamps in a frame, src/main.js hud.update at most 30 a second: frames drawn, then up to 3 s for the
  // lamp to show what is expected, not a fixed 150 ms, which slow frames outran with the GPU busy beside the test: V read dark
  // after the request, all four 'off')
  const g = window.game, frame = () => new Promise((r) => requestAnimationFrame(() => r()));
  const wait = async (want = 'off') => {
    for (let k = 0; k < 3; k++) await frame();
    for (const t0 = performance.now(); lamp() !== want && performance.now() - t0 < 3000;) await frame();
  };
  const lamp = () => document.querySelector('#dash .full [data-l="V"]').getAttribute('class');
  const st = g.stops.find((s) => s.request && s.i > 0);
  if (!st) return { skip: 'no request stop' };
  const prev = g.stops[st.i - 1], frac = st.alightFrac, out = {}, was = [g.nextStop, g.tram.s];
  g.paused = true; g.tram.v = 0; g.tram.a = 0; g.nextStop = st.i; st.alightFrac = 0.2;
  g.tram.s = prev.target + 5; await wait(); out.before = lamp();
  g.tram.s = st.target - 3; await wait('on g'); out.after = lamp();
  st.served = true; await wait(); out.served = lamp();
  st.served = false; st.alightFrac = 0; await wait(); out.nobody = lamp();
  st.alightFrac = frac;
  // (back at the shift's start, running: the head turns only while the game runs)
  [g.nextStop, g.tram.s] = was; g.paused = false;
  return out;
}"""
# Render known approaches synchronously through the HUD. Leave the shift's position and speed alone.
LIMITS = """() => {
  const {game, hud} = window, g = Object.create(game), bad = [];
  g.tram = Object.create(game.tram);
  const dials = [...document.querySelectorAll('#dash .speedo')];
  if (dials.length !== 3) bad.push('missing full, folded or touch dial');
  // The white ticks end at radius 88. Both marks taper towards them from the rim.
  for (const dial of dials.filter(d => d.offsetWidth)) { // hidden SVGs have no hit-test geometry
    for (const mark of dial.querySelectorAll('.lim, .limAhead path')) {
      const box = mark.getBBox();
      if (box.y + box.height > -88 || !mark.isPointInFill(new DOMPoint(5, -97)) || mark.isPointInFill(new DOMPoint(5, -89)))
        bad.push('limit mark reversed or covering ticks');
    }
    const arc = dial.querySelector('.limAhead circle');
    if (arc.r.baseVal.value - Number(arc.getAttribute('stroke-width')) / 2 <= 88) bad.push('arc covers ticks');
  }
  const shown = hud.panel.speedShown;
  for (const [limit, v, d, speed, assist, opacity, arc] of [
    [50, 20, 150, 40, true, 0, 0], [50, 20, 105, 40, true, .5, 67.5],
    [50, 20, 60, 40, true, 1, 67.5], [50, 30, 25, 30, true, 1, 0],
    [50, 30, 5, 25, true, 1, 0], [30, 30, 0, 25, true, 0, 0],
    [30, 50, 20, 25, true, 0, 0], [50, 20, 10, 40, false, 0, 0],
    [50, 20, 10, 40, true, 1, 67.5], [50, null, 0, 40, true, 0, 0],
  ]) {
    Object.defineProperty(g, 'currentLimit', {value: limit, configurable: true});
    g.nextLimitChange = () => v === null ? null : {v, d};
    g.tram.v = speed / 3.6;
    hud.panel.speedShown = speed;
    hud.update(g, {...game.opts, assist});
    const turn = s => 'rotate(' + (s * 3.375 - 135) + ')';
    for (const dial of dials) {
      const red = dial.querySelector('.lim'), yellow = dial.querySelector('.limAhead');
      if (red.getAttribute('visibility') !== (assist ? 'visible' : 'hidden') ||
          (assist && red.getAttribute('transform') !== turn(limit)) ||
          Number(yellow.getAttribute('opacity')) !== opacity ||
          (opacity && (yellow.getAttribute('transform') !== turn(v) ||
            parseFloat(yellow.querySelector('circle').getAttribute('stroke-dasharray')) !== arc))) {
        bad.push({limit, v, d, speed, assist});
      }
    }
  }
  hud.panel.speedShown = shown;
  hud.update(game, game.opts);
  return bad;
}"""


# Click the real marks, including the momentary 2 and the crank at the left wall.
SWITCHES = """() => {
  const eq = window.game.tram.eq, out = [];
  const press = (selector, index, hold = false) => {
    const target = document.querySelectorAll('#dash .full ' + selector)[index];
    const rect = target.getBoundingClientRect();
    const event = type => target.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 7,
      clientX: rect.left + rect.width / 2, clientY: rect.top + rect.height / 2 }));
    event('pointerdown');
    out.push([eq.mainSwitch, eq.control, eq.direction, window.game.lamps.night]);
    event('pointerup');
    if (hold) out.push([eq.mainSwitch, eq.control, eq.direction, window.game.lamps.night]);
  };
  for (const i of [0, 1, 2]) press('[data-c="vypinac"] .marks b', i, i === 2);
  for (const i of [1, 2, 0]) press('.crank text', i);
  for (let i = 0; i < 2; i++) press('[data-c="osvetl"]', 0);
  return out;
}"""
# each heater position: the knob's angle against the direction from its middle to the position's label; the control
# switch: its handle against its mark 1
KNOBS = """async () => {
  const g = window.game, wait = () => new Promise((r) => setTimeout(r, 400)), out = [];
  const mid = (el) => { const b = el.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; };
  for (const [id, key, n] of [['kalor', 'cab', 4], ['salon', 'saloon', 3]]) {
    const ctl = document.querySelector(`#dash .full [data-c="${id}"]`), knob = ctl.querySelector('.knob');
    const labels = [...ctl.querySelectorAll('.pos')], was = g.climate[key];
    for (let k = 0; k < n; k++) {
      g.climate[key] = k; await wait();
      const m = new DOMMatrix(getComputedStyle(knob).transform), a = Math.atan2(m.b, m.a) * 180 / Math.PI;
      const [cx, cy] = mid(knob.parentElement), [lx, ly] = mid(labels[k]);
      out.push({ id, k, label: labels[k].textContent, knob: Math.round(a), toLabel: Math.round(Math.atan2(ly - cy, lx - cx) * 180 / Math.PI) });
    }
    g.climate[key] = was;
  }
  const cam = document.querySelector('#dash .full [data-c="vypinac"] .cam'), h = cam.querySelector('.handle');
  const m = new DOMMatrix(getComputedStyle(h).transform), [cx, cy] = mid(cam), [lx, ly] = mid(cam.querySelectorAll('.marks b')[1]);
  out.push({ id: 'vypinac', k: 1, label: '1', knob: Math.round(Math.atan2(m.b, m.a) * 180 / Math.PI), toLabel: Math.round(Math.atan2(ly - cy, lx - cx) * 180 / Math.PI) });
  return out;
}"""
# each meter's figures: how far past the plate (in the meter's own units) and whether on the unit letter; the compact
# strips shown for it, the label font given or the page's
METERS = """async (font) => {
  const st = document.createElement('style'), cmp = [...document.querySelectorAll('#dash .cmp, #touchDesk')], out = [];
  if (font) st.textContent = `#dash, #pSheet, #pTip { --f-label: ${font} !important; }`;
  document.head.appendChild(st);
  for (const c of cmp) c.style.display = 'block';
  await new Promise((r) => requestAnimationFrame(() => r()));
  const overlap = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  for (const m of document.querySelectorAll('#dash .meter')) {
    const pl = m.querySelector('.pl'), p = pl.getBoundingClientRect(), u = m.querySelector('.unit').getBoundingClientRect();
    const k = p.width / pl.getBBox().width, where = m.closest('.cl') ? 'folded' : m.closest('#touchDesk') ? 'touch' : 'panel';
    for (const t of m.querySelectorAll('.fig')) {
      const r = t.getBoundingClientRect(), off = Math.max(p.left - r.left, r.right - p.right, p.top - r.top, r.bottom - p.bottom, 0) / k;
      out.push({ m: `${m.dataset.c} ${where}`, fig: t.textContent, off: +off.toFixed(2), onUnit: overlap(r, u) });
    }
  }
  for (const c of cmp) c.style.display = '';
  st.remove();
  return out;
}"""
# Use the shared camera and cab frame with a moving T3 on straight track. The clock used to move the
# window even with the controls untouched. Check the eye as well as the drawing, so a stale canvas can't hide it.
STEADY = """async () => {
  const T = await import('three'), { CabFrame } = await import('/src/cabframe.js');
  const { makeView, poseCamera, leadFront } = await import('/src/cameras.js');
  const { hangConsist } = await import('/src/consist.js');
  const model = new T.Group(), car = new T.Group(), view = makeView(), tram = { v: 8, a: 0 };
  car.rotation.order = 'YXZ'; model.add(car); model.userData.cars = [car];
  const camera = new T.PerspectiveCamera(62, innerWidth / innerHeight, 0.05, 800);
  const frame = new CabFrame(document.createElement('canvas')), g = frame.g, clear = g.clearRect.bind(g);
  let paints = 0, roll = 0, drift = 0, turn = 0, start, orientation;
  g.clearRect = (...args) => { if (args[2] === frame.w) paints++; clear(...args); };
  const route = { rollAt: () => roll }, profile = { height: () => 0 };
  const draw = (t, open = 0, hole = null) => {
    const s = tram.v * t;
    hangConsist(model, s, q => [0, q, 0, roll]);
    poseCamera(camera, view, { model, s, tram, route, profile, dt: 1/60, t });
    frame.draw(camera, car, leadFront(model), open, hole);
  };
  for (let i = 0; i <= 120; i++) {
    draw(i/60);
    const eye = car.worldToLocal(camera.position.clone());
    if (!i) { start = eye; orientation = camera.quaternion.clone(); }
    drift = Math.max(drift, eye.distanceTo(start));
    turn = Math.max(turn, camera.quaternion.angleTo(orientation));
  }
  const counts = [paints];
  draw(2, 1); counts.push(paints);
  draw(2, 1, document.getElementById('mirror')); counts.push(paints);
  draw(2, 1); counts.push(paints);
  view.zoomTarget = 3; draw(2, 1); counts.push(paints);
  view.zoomTarget = view.zoom; view.tiltTarget = 0.2; draw(2, 1); counts.push(paints);
  roll = 0.04; draw(2, 1);
  return { drift, turn, counts, roll: camera.rotation.z, tilt: camera.rotation.x + 0.035 };
}"""


# the cab frame's canvas at the middle of the mirror's picture and at the screen's left edge
PIXELS = """(rect) => {
  const cv = document.getElementById('cabFrame'), g = cv.getContext('2d'), k = cv.width / innerWidth;
  const at = (x, y) => [...g.getImageData(Math.round(x * k), Math.round(y * k), 1, 1).data];
  const b = document.getElementById('mirror').getBoundingClientRect(), m = rect || b;
  return { shown: b.width > 0, rect: { left: m.left, top: m.top, width: m.width, height: m.height },
           mirror: at(m.left + m.width / 2, m.top + m.height / 2), edge: at(4, innerHeight * 0.35),
           z: getComputedStyle(document.getElementById('mirror')).zIndex };
}"""


# (#249) every label's words as drawn: the plates' and the lamp strip's, their drawn boxes against their plates'
LABELS = """() => [...document.querySelectorAll('#dash .plate, #dash .lstrip .lab')].filter((p) => p.offsetParent).map((p) => {
  const t = p.firstElementChild.getBoundingClientRect(), b = p.getBoundingClientRect();
  return { id: p.closest('[data-c]').dataset.c + (p.dataset.strip || ''), w: +t.width.toFixed(1), h: +t.height.toFixed(1),
    over: p.classList.contains('plate') ? +(t.width - b.width).toFixed(1) : 0 };
})"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def labels_in_firefox(p, base, line):
    """(#249, the maintainer's Firefox at 3840 x 2008: the panel's labels' text too large) the panel's labels
    in Firefox without a minimum font size and with one of 16 px (its fonts settings): {minimum: labels} (None: no Firefox)."""
    out = {}
    for mins in (0, 16):
        try:
            browser = gpu.in_english(p.firefox.launch(headless=True, firefox_user_prefs={f"font.minimum-size.{g}": mins for g in ("x-western", "x-unicode")}))
        except Exception as e:  # (Playwright's Firefox not installed: python -m playwright install firefox)
            print(f"(the labels in Firefox skipped: {str(e).splitlines()[0]})")
            return None
        page = browser.new_page(viewport={"width": 1600, "height": 900})
        page.goto(f"{base}/?line={line}", timeout=180000)
        page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
        page.evaluate("document.getElementById('optAuto').checked = false")
        page.click("#btnStart")
        page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=120000)
        page.wait_for_timeout(1500)
        out[mins] = page.evaluate(LABELS)
        browser.close()
    return out


# the desktop band with the head ahead: where its sections meet, px, and the side groups cut or shown whole
SIDES = """async () => {
  const frame = () => new Promise((r) => requestAnimationFrame(() => r()));
  for (let k = 0; k < 8; k++) await frame();
  const W = innerWidth, dash = document.getElementById('dash'), rect = (q) => dash.querySelector(q).getBoundingClientRect();
  const secs = ['wall', 'console', 'panel', 'wing'].map((k) => rect(`.band .sec.${k}`)), block = rect('.gm.desk').left;
  const round = [...dash.querySelectorAll('.band .surface')].filter((e) => getComputedStyle(e).borderRadius !== '0px').length;
  const cut = [], whole = [];
  for (const g of dash.querySelectorAll('.band [data-grp]')) {
    const r = g.getBoundingClientRect(), tilt = 8; // (px: the timetable lies 1.2 degrees askew)
    const out = r.right <= tilt || r.left >= W - tilt, all = r.left >= -tilt && r.right <= block + tilt;
    if (all) whole.push(g.dataset.grp); else if (!out) cut.push([g.dataset.grp, Math.round(r.left), Math.round(r.right)]);
  }
  return { w: W, h: innerHeight, gaps: secs.slice(1).map((s, i) => +(s.left - secs[i].right).toFixed(1)), ends: [secs[0].left <= 0, secs[3].right >= W], round, cut, whole };
}"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    args = ap.parse_args()
    if not os.path.exists(os.path.join(ROOT, "data", f"line{args.line}.json")):
        print(f"skip: data/line{args.line}.json missing (python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(600, exit=True)
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails, r = [], {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            ctx = browser.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
            ctx.add_init_script("try { localStorage.setItem('tram-fullscreen', '0'); localStorage.removeItem('tram-panel-fold'); } catch {}")
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line={args.line}", timeout=180000)
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
            page.click("#btnStart")
            page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=60000)
            page.mouse.move(8, 200)
            r["steady"] = page.evaluate(STEADY)
            r["limits"] = page.evaluate(LIMITS)
            r["request"] = page.evaluate(REQUEST)
            r["knobs"] = page.evaluate(KNOBS)
            r["switches"] = page.evaluate(SWITCHES)
            r["meters"] = {font or "page": page.evaluate(METERS, font) for font in ("", "Arial, sans-serif")}
            r["sides"] = []
            for w, h in ((1600, 900), (2560, 1080), (3440, 1305), (3440, 1440), (5120, 1305)):
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(400)
                r["sides"].append(page.evaluate(SIDES))
            page.set_viewport_size({"width": 1600, "height": 900})
            page.wait_for_timeout(400)
            page.keyboard.down("q")
            page.wait_for_timeout(2500)
            r["left"] = page.evaluate(PIXELS)
            page.keyboard.press("z")
            page.wait_for_timeout(300)
            r["noMirror"] = page.evaluate(PIXELS, r["left"]["rect"])
            page.keyboard.up("q")
            r["errors"] = errors[:3]
            browser.close()
            r["firefox"] = labels_in_firefox(p, f"http://127.0.0.1:{server.server_port}", args.line)
    finally:
        server.shutdown()
    print(json.dumps(r))
    if r["limits"]:
        fails.append(f"speedometer limit marks or arc: {r['limits']}")
    q = r["request"]
    if "skip" not in q:
        if "on" in q["before"]:
            fails.append(f"V lit before the stop request: {q}")
        if q["after"] != "on g":
            fails.append(f"V dark after the stop request: {q}")
        if "on" in q["served"] or "on" in q["nobody"]:
            fails.append(f"V lit once the doors opened or with nobody getting off: {q}")
    if r["switches"] != [[0, False, 1, True], [1, False, 1, True], [2, True, 1, True], [1, True, 1, True],
                         [1, True, 0, True], [1, True, -1, True], [1, True, 1, True], [1, True, 1, False], [1, True, 1, True]]:
        fails.append(f"main switch, crank or lights: {r['switches']}")
    for k in r["knobs"]:
        d = (k["knob"] - k["toLabel"] + 180) % 360 - 180
        if abs(d) > 6:
            fails.append(f"{k['id']} at {k['label']}: the knob points {d}° off its label")
    for font, figs in r["meters"].items():
        for g in figs:
            if g["off"] > 0.05 or g["onUnit"]:
                fails.append(f"{g['m']} meter, {font} font: {g['fig']} {g['off']} past its plate{' and on its unit' if g['onUnit'] else ''}")
    for x in r["sides"]:
        if any(abs(g) > 1 for g in x["gaps"]) or not all(x["ends"]) or x["round"]:
            fails.append(f"{x['w']} x {x['h']}: the band's sections part by {x['gaps']} px, its ends {x['ends']}, {x['round']} with rounded corners")
        if x["cut"] or (x["w"] > 2000 and not {"sand", "tt", "term"} & set(x["whole"])):
            fails.append(f"{x['w']} x {x['h']}: side groups cut {x['cut']}, whole {x['whole']}")
    steady = r["steady"]
    if steady["drift"] > 1e-8 or steady["turn"] > 1e-7 or steady["counts"] != [1, 2, 3, 4, 5, 6]:
        fails.append(f"cab movement or missed repaint on door, mirror, zoom or tilt change: {steady}")
    if abs(steady["roll"] - 0.04) > 1e-8 or steady["tilt"] <= 0:
        fails.append(f"cab lost track cant or touch tilt: {steady}")
    m, n = r["left"], r["noMirror"]
    if r["left"]["z"] != "6":
        fails.append(f"the mirror's frame is not over the HUD (z-index {m['z']})")
    if not m["shown"] or m["mirror"][3] != 0:
        fails.append(f"the cab frame covers the mirror's picture: {m['mirror']}")
    if n["shown"] or n["mirror"][3] == 0:
        fails.append(f"with the mirror off (Z), the cab frame leaves its place out: {n['mirror']}")
    if m["edge"][3] < 255 or abs(m["edge"][0] - 0x5f) > 3:
        fails.append(f"no rear wall at the left edge with the head turned all the way left: {m['edge']}")
    ff = r["firefox"]
    if ff:
        plain, held = ({x["id"]: x for x in ff[m]} for m in (0, 16))
        if set(plain) != set(held) or not plain:
            fails.append(f"Firefox: other labels with a minimum font size ({sorted(set(plain) ^ set(held))})")
        for k, a in plain.items():
            b = held.get(k)
            if b and (b["over"] > 0.5 or abs(b["h"] - a["h"]) > 1 or b["w"] > a["w"] * 1.05 + 1):
                fails.append(f"Firefox, a 16 px minimum font size: {k} drawn {b['w']} x {b['h']}, past its plate by {b['over']} (without: {a['w']} x {a['h']})")
    if r["errors"]:
        fails.append(f"page errors: {r['errors']}")
    for f in fails:
        print("FAIL", f)
    print("ok" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
