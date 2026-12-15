# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trams' lamps in the game (#436), in headless Chromium: our driver's keys and the AI trams' own.

Usage: python -P -E tools/test_lamps.py [--line 17]

Needs the line's data (python -I tools/snapshot.py data-fetch); skips without it. Starts a shift with the built-in
model and checks: the line's junction turns and its stops where passengers cross a car lane are found; the
indicator keys (, . /) blink our tram's indicators on both cars and switch them off, L held shows the high beams'
glow and Shift+L latches it; an AI T3M placed by the traffic before such a stop brakes with its brake lamps lit at
the rear, indicates right and shows that stop on its side display, and before a junction turn indicates to its side.
"""
import argparse
import faulthandler
import functools
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves it out)
import gpu  # noqa: E402
import serve  # noqa: E402
import menu_ui  # noqa: E402  (the menu's controls in their tabs, #896)

# a car's lamps lit by function (the colours as built, not dimmed: src/t3simple.js setLamps)
LIT = """(car) => {
  const lp = car.userData.lamps, C = lp.geo.attributes.color.array, on = [];
  for (const [fn, rs] of Object.entries(lp.byFn)) {
    let x = 0, y = 0;
    for (const r of rs) for (let i = r.start * 3; i < (r.start + r.count) * 3; i++) { x += C[i]; y += lp.lit[i]; }
    if (x / y > 0.4) on.push(fn !== 'corner' ? fn : x / y > 1 ? 'brake' : 'tail');
  }
  return on.sort().join(' ');
}"""

# the lamps seen frame by frame over 1.5 s of the game's clock (by the clock, not the wall: on SwiftShader, where
# tools/gpu.py finds no GPU, a frame of the city takes about a second and moves the clock 0.1 s): every state the two
# cars showed
SEEN = """async () => {
  // (two frames first: a key pressed just before takes effect in the next frame's update, and a sample before it saw
  // the last state; frames short enough lost that race, #610)
  for (let i = 0; i < 2; i++) await new Promise((r) => requestAnimationFrame(r));
  const lit = %s, seen = new Set(), t0 = performance.now(), c0 = window.game.clock;
  while (window.game.clock - c0 < 1.5 && performance.now() - t0 < 90000) {
    seen.add(window.tramModel.userData.cars.map(lit).join(' | '));
    await new Promise((r) => requestAnimationFrame(r));
  }
  return { indicate: window.game.lamps.indicate, seen: [...seen].sort(), clock: +(window.game.clock - c0).toFixed(2) };
}""" % LIT

AI = """async () => {
  const models = await import('/src/models.js');
  const { indicating } = await import('/src/indicators.js');
  const tr = window.traffic, view = window.run.trafficView, g = window.game, way = tr.lampWays.ahead, lit = %s;
  const m = models.makeT3({ line: '9', cars: 2, vehicle: 't3simple', variant: 'T3M', run: '801' });
  view.group.add(m);
  const out = { turns: way.turns.length, kerb: way.kerb.length, stops: way.stops.length, ours: { turns: g.lamps.turns.length, kerb: g.lamps.kerb.length } };
  // braking 20 m before the first stop where passengers cross a car lane
  const k = way.kerb.find((x) => x > 200);
  if (k !== undefined) {
    const t = { s: k - 20, v: 3, vWas: 5, id: 1, cars: 2 };
    tr._tramState(t, tr.route, () => 0, 0.1); view.poseTram(t, m, tr.route, () => 0);
    out.kerbStop = { want: way.stops.find((st) => st.s > t.s - 2)?.name, next: m.userData.next,
      indicate: indicating(way.turns, way.kerb, t.s, t.v, true), lamps: m.userData.cars.map(lit), signals: m.userData.lampState.signals };
  }
  // running through a junction turn, 10 m before its switch
  const j = way.turns[0];
  if (j) {
    const t = { s: j.s0 + 40, v: 6, vWas: 6, id: 2, cars: 2 };
    tr._tramState(t, tr.route, () => 0, 0.1); view.poseTram(t, m, tr.route, () => 0);
    out.turn = { side: j.side, indicate: indicating(way.turns, way.kerb, t.s, t.v, false), braking: m.userData.lampState.braking };
  }
  view.group.remove(m);
  models.disposeModel(m);
  return out;
}""" % LIT


# two frames drawn (the keys act on the next one)
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"


# The two player views use the same keyboard and lamp circuits. Take a short step on the city page
# while its real-time clock is paused, or let the frame loop present the line game.
CAB = """async city => {
  const { tramLights } = await import('/src/lamps.js');
  const a = city ? window.ride : null, g = a?.game ?? window.game;
  const t = g.tram, e = t.eq, m = a?.model ?? window.tramModel, lit = %s;
  if (city) a.paused = true;
  const send = (key, type = 'keydown') => window.dispatchEvent(new KeyboardEvent(type, { key }));
  const read = async () => {
    if (city) a.step(.02, 2);
    else for (let i = 0; i < 3; i++) await new Promise(r => requestAnimationFrame(r));
    return [e.mainSwitch, e.control, e.direction, lit(m.userData.cars[0])];
  };
  const out = { wiring: e.wiring };
  send('End'); send('j'); out.off = await read();
  send('Insert'); out.one = await read();
  send('Home'); send('Backspace'); out.start = await read();
  send('Home', 'keyup'); send('PageDown'); out.reverse = await read();
  send('Delete'); out.neutral = await read();
  send('PageUp'); send('j'); out.forward = await read();
  send('Backspace'); out.rescue = await read();
  send('Home'); send('Home', 'keyup'); out.reset = await read();
  const { Tram } = await import('/src/tram.js');
  const solo = new Tram(1), eq = solo.eq;
  eq.mode = 'advanced'; eq.park(false);
  out.circuits = [0, .5, 2, 4, 27, 38, 40, 0].map((angle, i) => {
    eq.pedal.brake = angle;
    solo.update(.02, { deadmanTrip: i === 7 });
    const l = tramLights(solo, { night: false });
    return [l.braking, l.track];
  });
  if (city) {
    // Back along the graph over a piece just traversed. The speedometer reads speed either way.
    e.mode = 'advanced'; e.park(false); e.pressTo(3); a.step(.02, 180);
    const start = t.s;
    send('PageDown'); out.opposite = e.direction;
    e.pressTo(-5); a.step(.02, 300); e.park(true); send('PageDown');
    const before = t.s;
    e.park(false); e.pressTo(2); a.step(.02, 150);
    out.back = [start, before, t.s, t.v, t.kmh, !!g.rollFlag];
  }
  return out;
}""" % LIT


class Quiet(serve.NoCache):
    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if not os.path.exists(os.path.join(ROOT, "data", f"line{args.line}.json")):
        print(f"skipped: no data/line{args.line}.json (python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(900, exit=True)  # the whole test: page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    errors, r = [], {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]  # (WebGL on the machine's GPU where it has one)
            page = browser.new_page(viewport={"width": 960, "height": 540})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{base}/?line={args.line}", timeout=300000)
            page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=300000)
            page.evaluate("document.getElementById('optAuto').checked = false")
            menu_ui.select(page, "#optModel", "t3simple")
            r["defaultWiring"] = page.locator("#optWiring").input_value()
            menu_ui.select(page, "#optWiring", "early")
            page.evaluate("document.getElementById('btnStart').click()")
            page.wait_for_function("() => window.game && window.tramModel && window.traffic && window.game.lamps", timeout=60000)
            page.wait_for_timeout(1500)
            r["kind"] = page.evaluate("window.tramModel.userData.kind")
            r["rest"] = page.evaluate(SEEN)
            page.keyboard.press("Comma")
            r["left"] = page.evaluate(SEEN)
            page.keyboard.press("Comma")
            r["off"] = page.evaluate(SEEN)
            page.keyboard.press("Slash")
            r["hazard"] = page.evaluate(SEEN)
            page.keyboard.press("Slash")
            beams = "window.tramModel.userData.cars.map((c) => !!c.userData.beams?.visible)"
            page.keyboard.down("l")
            page.evaluate(FRAMES)
            r["flash"] = page.evaluate(beams)
            page.keyboard.up("l")
            page.evaluate(FRAMES)
            r["flashEnd"] = page.evaluate(beams)
            page.keyboard.press("Shift+L")
            page.evaluate(FRAMES)
            r["latched"] = page.evaluate(beams)
            r["ai"] = page.evaluate(AI)
            page.keyboard.press("Shift+L")
            r["line"] = page.evaluate(CAB, False)
            if os.path.exists(os.path.join(ROOT, "data", "tiles.json")):
                page.goto(f"{base}/?line=city&at=4673.84,-1830.48&trams=0&controls=advanced", timeout=180000)
                page.wait_for_function("() => window.ride", timeout=120000)
                r["city"] = page.evaluate(CAB, True)
            browser.close()
    finally:
        server.shutdown()
    print(json.dumps(r, ensure_ascii=False))
    ai = r["ai"]
    # (standing at its first stop, held braked: the brake lamps lit; the rear red lamps on both cars)
    idle, on = "brake head pos | brake", "brake head indL pos | brake indL"
    want = {
        "our tram is the built-in model": r["kind"] == "simple",
        "in service: the front lamps on the leading car, the bright corners on both, nothing blinking": r["rest"]["seen"] == [idle],
        ", blinks the left indicators on both cars": r["left"]["indicate"] == "left" and r["left"]["seen"] == sorted([on, idle]),
        ", again switches them off": r["off"]["indicate"] is None and r["off"]["seen"] == [idle],
        "/ blinks all of them": r["hazard"]["indicate"] == "hazard" and "brake head indL indR pos | brake indL indR" in r["hazard"]["seen"],
        "L held: the high beams' glow on the leading car, gone when let go; Shift+L latches it":
        r["flash"] == [True, False] and r["flashEnd"] == [False, False] and r["latched"] == [True, False],
        f"the line's junction turns and kerb stops found ({ai['ours']})": ai["ours"]["turns"] > 0 and ai["ours"]["kerb"] > 0 and ai["turns"] == ai["ours"]["turns"],
        "an AI T3M braking into a kerb stop: the stop on its side display, the right indicators, the brake lamps on both cars":
        "kerbStop" in ai and ai["kerbStop"]["next"] == ai["kerbStop"]["want"] and ai["kerbStop"]["indicate"] == "right"
        and all("brake" in x for x in ai["kerbStop"]["lamps"]) and not ai["kerbStop"]["signals"].get("left"),
        "an AI tram before a junction turn indicates to its side": "turn" in ai and ai["turn"]["indicate"] == ai["turn"]["side"],
    }
    for mode in ("line", "city"):
        if mode not in r:
            continue
        cab = r[mode]
        want[f"{mode} saved TR 37 wiring reaches the tram"] = r["defaultWiring"] == "su" and cab["wiring"] == "early"
        want[f"{mode} control off, 1 alone, start, spring back, reverse, neutral and forward"] = (
            cab["off"] == [0, False, 1, ""] and cab["one"] == [1, False, 1, ""]
            and cab["start"] == [2, True, 1, "brake head"] and cab["reverse"] == [1, True, -1, "brake head rev"]
            and cab["neutral"] == [1, True, 0, "brake head"] and cab["forward"] == [1, True, 1, "brake head pos"])
        want[f"{mode} cab rescue and reset"] = cab["rescue"] == [1, True, 1, "brake extra head pos"] and cab["reset"] == cab["forward"]
        want[f"{mode} BK10, K2, K1, rescue"] = cab["circuits"] == [[False, 0]] * 2 + [[True, 0]] * 3 + [[True, 1], [True, 2], [True, 2]]
        if mode == "city":
            start, before, after, v, kmh, rollback = cab["back"]
            want["city reverse on graph, no rollback penalty"] = cab["opposite"] == 1 and before >= start and after < before and v < 0 < kmh and not rollback
    fails = [k for k, ok in want.items() if not ok] + [f"page error: {e}" for e in errors[:3]]
    if fails:
        print("FAILED\n  " + "\n  ".join(fails))
        sys.exit(1)
    print(f"lamps on line {args.line}: keys, high beams, AI trams' indicators, brake lamps and next stop: pass")


if __name__ == "__main__":
    main()
