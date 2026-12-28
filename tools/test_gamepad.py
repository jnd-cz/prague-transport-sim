# SPDX-License-Identifier: AGPL-3.0-or-later
"""A gamepad drives a shift (#592): python -P -E tools/test_gamepad.py [--line 17]
(its own server on a free port). A standard-layout pad, played by a page script in place of navigator.getGamepads():
it is announced when it connects. A closes the doors. The right trigger half pressed sets drive step 3 and the tram
moves. Held just over a step's edge and eased back a little, the trigger keeps its step. The left trigger over it
brakes at step 5, and both released free the pedals. LB held is the emergency brake, and let go the lever is on 0 (#837). A
held D-pad ↑ repeats. A key pressed beside a pad at rest stays. Start pauses and resumes, and Y and
the D-pad's sides send their keys. The right stick turns the head in proportion, nothing in its dead zone. In advanced controls a trigger puts the pedal straight on its step's angle,
for drive once Y has released the parking brake (before it, a warning says so); the dead-man pedal counts as held while the pad is connected. A simulated G29 runs the T3's
analog pedals and both track brake stages, with checks for parking, pause and unplugging. A second wheel
calibrates independent axes in the Controls menu and drives the T3 with mixed directions and ranges."""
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
import menu_ui  # noqa: E402  (the menu's controls in their tabs, #896)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# a pad the test sets through window.pad({ buttons: {i: value}, axes: [..] }); every key event is logged
PAD = """(() => {
  const state = { buttons: {}, axes: [0, 0, 0, 0] };
  const pad = () => ({ id: 'Test pad (STANDARD GAMEPAD)', index: 0, connected: true, mapping: 'standard', timestamp: performance.now(),
    axes: state.axes.slice(), buttons: Array.from({ length: 17 }, (_, i) => ({ value: state.buttons[i] || 0, pressed: (state.buttons[i] || 0) > 0.5, touched: !!state.buttons[i] })) });
  let on = false;
  let wheel = null;
  navigator.getGamepads = () => [on ? pad() : null, wheel, null, null];
  window.wheel = (axes, id = '046d-c24f-G29 Driving Force Racing Wheel') => {
    wheel = axes && { id, index: 1, connected: true, mapping: '', axes, buttons: pad().buttons.concat(Array(8).fill({ value: 0 })) };
  };
  window.pad = (s) => { Object.assign(state, s); if (!on) { on = true; const e = new Event('gamepadconnected'); e.gamepad = pad(); window.dispatchEvent(e); } };
  window.keys = [];
  window.addEventListener('keydown', (e) => window.keys.push('+' + e.key + (e.shiftKey && e.key !== 'Shift' ? '^' : '') + (e.repeat ? '*' : '')), true);
  window.addEventListener('keyup', (e) => window.keys.push('-' + e.key), true);
})();"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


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
    port, r = server.server_port, {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            ctx.add_init_script(PAD)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/?line={args.line}", timeout=180000)
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
            page.click("#btnStart")
            page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=60000)
            ev = lambda js: page.evaluate(js)  # noqa: E731
            # (the pad is read once a frame: wait for a few)
            frames = lambda: ev("new Promise((ok) => { let n = 0; const f = () => (++n >= 4 ? ok() : requestAnimationFrame(f)); requestAnimationFrame(f); })")  # noqa: E731
            pad = lambda **s: (ev(f"window.pad({json.dumps(s)})"), frames())  # noqa: E731
            lever = lambda: ev("window.game.tram.eq.lever")  # noqa: E731
            step = lambda sec: ev(f"for (let i = 0; i < {int(sec / 0.05)}; i++) window.game.update(0.05, {{}})")  # noqa: E731
            pad(buttons={})
            r["announced"] = ev("document.body.textContent.includes('Test pad')")
            pad(buttons={0: 1})
            pad(buttons={})
            step(6)
            r["doors"] = ev("window.game.doorState")
            pad(buttons={7: 0.5})
            r["drive"] = lever()
            step(4)
            r["kmh"] = round(ev("window.game.tram.v") * 3.6, 1)
            pad(buttons={7: 0.27})
            r["edge"] = [lever()]
            pad(buttons={7: 0.23})
            r["edge"].append(lever())
            pad(buttons={7: 0.5, 6: 1})
            r["brake"] = lever()
            pad(buttons={})
            r["free"] = lever()
            pad(buttons={4: 1})
            r["emergency"] = [lever()]
            pad(buttons={})
            r["emergency"].append(lever())
            page.keyboard.press("Digit2")
            frames()
            r["keyBeside"] = lever()
            ev("window.keys.length = 0")
            pad(buttons={12: 1})
            # Polling caps each frame's contribution. Wait for the repeats even on a slow renderer.
            page.wait_for_function("() => window.keys.filter((k) => k === '+w*').length >= 2", timeout=20000)
            pad(buttons={})
            r["repeats"] = ev("window.keys.filter((k) => k === '+w*').length")
            ev("window.keys.length = 0")
            pad(buttons={9: 1})
            pad(buttons={})
            r["paused"] = [ev("window.game.paused")]
            pad(buttons={9: 1})
            pad(buttons={})
            r["paused"].append(ev("window.game.paused"))
            # Compare the real camera yaw once it reaches each target. Wall-clock intervals can contain
            # no rendered frames on software WebGL, so two equal samples alone don't show convergence.
            page.keyboard.press("Shift+Digit5")  # (stopped: a moving tram turns the view itself)
            step(20)
            frames()
            r["lookStill"] = round(ev("window.game.tram.v"), 3)
            y0 = ev("camera.rotation.y")
            limit = ev("import('./src/cameras.js').then(({lookMax}) => lookMax(camera).left)")

            def yaw(target):
                page.wait_for_function("(target) => Math.abs(camera.rotation.y - target) < 0.008", arg=target, timeout=30000)
                return ev("camera.rotation.y")

            pad(axes=[0, 0, -0.575, 0])
            y1 = yaw(y0 + limit / 2)
            pad(axes=[0, 0, -1, 0])
            y2 = yaw(y0 + limit)
            pad(axes=[0, 0, 0.1, 0])
            y3 = yaw(y0)
            page.keyboard.down("q")
            yq = yaw(y0 + limit)
            page.keyboard.up("q")
            yaw(y0)
            ev("window.keys.length = 0")
            r["look"] = [round(y1 - y0, 2), round(y2 - y0, 2), round(y3 - y0, 2)]
            r["lookQ"] = round(yq - y0, 2)
            pad(buttons={3: 1})
            pad(buttons={})
            pad(buttons={14: 1})
            pad(buttons={})
            r["keys"] = ev("window.keys")
            pad(buttons={7: 0.1})  # (drive step 1: the dead-man pedal is needed)
            r["deadman"] = ev("window.game.opts.deadman = true, window.game.deadmanTimer = 0, new Promise((ok) => setTimeout(() => ok(window.game.deadmanTimer), 1500))")
            r["deadmanNotch"] = ev("window.game.tram.notch")
            pad(buttons={})
            r["errors"] = errors[:3]
            ctx.close()
            # advanced controls: the trigger puts the pedal on the step at once, drive once the ratchet is released (Y)
            ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            ctx.add_init_script(PAD)
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/?line={args.line}", timeout=180000)
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
            menu_ui.select(page, "#optControls", "advanced")
            page.click("#btnStart")
            page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=60000)
            pedals = lambda: ev("[window.game.tram.eq.pedal.drive, window.game.tram.eq.pedal.brake]")  # noqa: E731
            a = r["advanced"] = {"mode": ev("window.game.tram.eq.mode")}
            pad(buttons={0: 1})
            pad(buttons={})
            step(6)
            pad(buttons={7: 0.5})
            a["parked"] = pedals()
            a["warned"] = ev("window.game.messages.some((m) => m.kind === 'warn' && m.text.includes('Y)'))")
            pad(buttons={})
            pad(buttons={3: 1})
            pad(buttons={})
            # (no game step between a trigger and the reading: the pedal is there at once)
            pad(buttons={7: 0.5})
            a["drive3"] = pedals()
            pad(buttons={7: 1})
            a["drive5"] = pedals()
            pad(buttons={})
            a["free"] = pedals()
            pad(buttons={6: 1})
            a["brake5"] = pedals()
            pad(buttons={6: 0.1})
            a["brake1"] = pedals()
            pad(buttons={})
            g29 = a["g29"] = {}
            wheel = lambda d, b: (ev(f"window.wheel([0,1,{d},0,0,{b},0,0,0,0])"), frames())  # noqa: E731
            track_pairs = lambda: ev("window.game.tram.eq.update(0, {v: window.game.tram.v}).trackPairs")  # noqa: E731
            wheel(0, 1)
            g29["connectedHeld"] = pedals()
            wheel(1, 1)
            wheel(0, 1)
            g29["drive"] = pedals()
            wheel(1, 1)
            page.keyboard.press("r")
            wheel(0, 1)
            g29["parked"] = pedals()
            page.keyboard.press("r")
            wheel(0, 0)
            g29["brakeOverDrive"] = [pedals(), track_pairs()]
            g29["track"] = []
            for brake in (-0.84, -0.85, -0.97, -0.975, -1):
                wheel(1, brake)
                g29["track"].append(track_pairs())
            page.keyboard.down("Space")
            wheel(1, 0)
            g29["keyboardEmergency"] = track_pairs()
            page.keyboard.up("Space")
            wheel(1, 1)
            wheel(0, 1)
            page.keyboard.press("p")
            frames()
            g29["paused"] = pedals()
            page.keyboard.press("p")
            frames()
            g29["resumedHeld"] = pedals()
            wheel(1, 1)
            wheel(0, 1)
            g29["rearmed"] = pedals()
            ev("window.wheel(null)")
            frames()
            g29["unplugged"] = pedals()
            generic = a["generic"] = {}

            def generic_pedals(drive, brake):
                ev(f"window.wheel([0,{drive},0,0,{brake},0,0,0,0,0], 'Generic wheel')")
                frames()

            generic_pedals(0.8, 0.7)
            generic["beforeCalibration"] = pedals()
            page.keyboard.press("p")
            ev("window.menu.open({midShift: true, tab: 'controls'})")
            page.locator("#pedalDevice").select_option(label="Generic wheel")
            capture = lambda: page.locator("#pedalCapture").click()  # noqa: E731
            generic_pedals(-0.8, 0.7)
            capture()
            generic_pedals(0.8, 0.7)
            capture()
            # Same axis for both pedals must be rejected.
            generic_pedals(0, 0.7)
            capture()
            generic["sharedRejected"] = ev("localStorage.getItem('tram.pedals') === null")
            generic_pedals(-0.8, 0.7)
            capture()
            generic_pedals(0.8, 0.7)
            capture()
            generic_pedals(-0.8, -0.5)
            capture()
            # The combined test and final release are both required.
            capture()
            generic["singleStillDown"] = ev("localStorage.getItem('tram.pedals') === null")
            generic_pedals(0.8, -0.5)
            capture()
            capture()
            generic["bothStillDown"] = ev("localStorage.getItem('tram.pedals') === null")
            generic_pedals(-0.8, 0.7)
            capture()
            generic["axes"] = ev("(() => { const p = JSON.parse(localStorage.getItem('tram.pedals')); return [p.drive.axis, p.brake.axis]; })()")
            ev("window.menu.back()")
            page.keyboard.press("p")
            frames()
            generic_pedals(0, 0.7)
            generic["partialDrive"] = pedals()
            generic_pedals(0.8, -0.5)
            generic["fullBrake"] = [pedals(), track_pairs()]
            generic_pedals(-0.8, 0.7)
            generic["released"] = pedals()
            ev("window.menu.open({midShift: true, tab: 'controls'})")
            page.locator("#pedalClear").click()
            ev("window.menu.back()")
            generic_pedals(0.8, 0.7)
            generic["cleared"] = pedals()
            a["errors"] = errors[:3]
            ctx.close()
            browser.close()
    finally:
        server.shutdown()
    print(json.dumps(r, ensure_ascii=False))
    fails = []
    if not r["announced"]:
        fails.append("the pad was not announced")
    if r["doors"] != "closed" or r["drive"] != 3 or r["kmh"] <= 1:
        fails.append(f"the pad did not drive the tram (doors {r['doors']}, step {r['drive']}, {r['kmh']} km/h)")
    if r["edge"] != [2, 2]:
        fails.append(f"a trigger eased back at a step's edge flickers: {r['edge']} (want [2, 2])")
    if r["brake"] != -5 or r["free"] != 0:
        fails.append(f"left trigger over the right: {r['brake']} (want -5); both released: {r['free']} (want 0)")
    if r["emergency"] != [-6, 0]:
        fails.append(f"emergency brake held, let go: {r['emergency']} (want [-6, 0], the sprung lever, #837)")
    if r["keyBeside"] != 2:
        fails.append(f"a key pressed beside the pad at rest gave {r['keyBeside']} (want 2)")
    if r["repeats"] < 2:
        fails.append(f"a held D-pad ↑ repeated {r['repeats']} times before release")
    if r["paused"] != [True, False]:
        fails.append(f"Start did not pause and resume: {r['paused']}")
    want = ["+r", "-r", "+,", "-,"]
    q = r["lookQ"]
    if not (0.5 < q < 2.0 and abs(r["look"][0] - q / 2) <= 0.02 and abs(r["look"][1] - q) <= 0.02 and abs(r["look"][2]) < 0.02):
        fails.append(f"the right stick at half, full and in its dead zone turned the head {r['look']} "
                     f"(want {q / 2:.2f}, {q:.2f} as Q, 0)")
    if r["keys"] != want:
        fails.append(f"Y, D-pad ←: {r['keys']} (want {want})")
    if r["deadman"] != 0 or r["deadmanNotch"] <= 0:
        fails.append(f"the dead-man pedal not held with a pad connected: its timer {r['deadman']} s on step {r['deadmanNotch']}")
    a = r["advanced"]
    want = {"mode": "advanced", "parked": [0, 0], "drive3": [21, 0], "drive5": [36, 0], "free": [0, 0], "brake5": [0, 23.5], "brake1": [0, 3.5]}
    if {k: a[k] for k in want} != want or not a["warned"] or a["errors"]:
        fails.append(f"advanced controls: the pedals {a} (want {want})")
    pedals_want = {"connectedHeld": [0, 0], "drive": [20, 0], "parked": [0, 0],
                   "brakeOverDrive": [[0, 20], 0], "track": [0, 1, 1, 2, 2],
                   "keyboardEmergency": 2, "paused": [0, 0], "resumedHeld": [0, 0],
                   "rearmed": [20, 0], "unplugged": [0, 0]}
    if a["g29"] != pedals_want:
        fails.append(f"G29 pedal angles, emergency contacts and release: {a['g29']} (want {pedals_want})")
    generic_want = {"beforeCalibration": [0, 0], "sharedRejected": True, "singleStillDown": True,
                    "bothStillDown": True, "axes": [1, 4], "partialDrive": [20, 0],
                    "fullBrake": [[0, 40], 2], "released": [0, 0], "cleared": [0, 0]}
    if a["generic"] != generic_want:
        fails.append(f"generic pedal calibration: {a['generic']} (want {generic_want})")
    if r["errors"]:
        fails.append(f"page errors: {r['errors']}")
    if fails:
        sys.exit("; ".join(fails))
    print("gamepad: announced, doors, trigger steps with a margin, brake over drive, emergency brake, repeats, a key beside it, "
          "pause, parking brake, look, indicators, the dead-man held, advanced controls' pedals at once: pass")


if __name__ == "__main__":
    main()
