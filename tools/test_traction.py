# SPDX-License-Identifier: AGPL-3.0-or-later
"""The T3's traction and brakes (#221, src/tr37.js through src/tram.js), without the game:
python -P -E tools/test_traction.py
(its own server on a free port; a blank page imports the two modules). An empty car on the level:
- a start on each drive step: the acceleration over 3 s once the current is up, against [rubook]'s 0.6 / 0.95 / 1.2 /
  1.5 / 1.8 m/s² (within 10 %), and the end of the resistors (accelerator position 75) at 26–37 km/h
  ([calc] t3-accelerator.md § 5.3, the forum's 30–35 km/h);
- the top speed on the last step: ≈80 km/h by the motor chart (65 km/h is only the legal limit, a top of 80 km/h
  is fine; maintainer, #221);
- coasting: no more than 0.14 m/s² from the preparation current ([rubook]);
- brake step 5 from 40 km/h after 3 s coasting: ≈1.2–1.5 m/s² ([ckd26] p. 5), the shoe brakes take over
  near 4 km/h and the car stops; straight from drive to step 5: the shoe brakes come in at speed (LO);
- parked: the car holds on 80 ‰; an open door or the brake pedal off zero: no traction."""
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RUN = """async () => {
  const { Tram } = await import('/src/tram.js');
  const { TR37_SPEC: S } = await import('/src/tr37.js');
  const dt = 0.02, out = {};
  const fresh = () => { const t = new Tram(1); t.eq.mode = 'advanced'; t.eq.park(false); return t; };
  const run = (t, sec, o = {}, each = null) => { for (let i = 0; i < sec / dt; i++) { t.update(dt, o); if (each && each(t) === false) break; } };
  // starts on each step
  out.steps = [];
  for (let k = 1; k <= 5; k++) {
    const t = fresh(); t.eq.setStep(k);
    // (measured once the current is up: the accelerator first has to reach it, 0.3–2.3 s, § 8.4)
    let tA = null, vA = 0, a = null, endRes = null, T = 0;
    run(t, 120, {}, (x) => {
      T += dt;
      if (tA === null && x.current >= 0.95 * S.driveCurrent[k - 1]) { tA = T; vA = x.v; }
      if (tA !== null && a === null && (x.eq.p >= 75 || T - tA >= 3)) a = (x.v - vA) / (T - tA);
      if (endRes === null && x.eq.p >= 75) endRes = x.kmh;
      return !(a !== null && endRes !== null);
    });
    out.steps.push({ step: k, a: a && +a.toFixed(3), endRes: endRes && +endRes.toFixed(1), upS: tA && +tA.toFixed(2) });
  }
  // top speed
  { const t = fresh(); t.eq.setStep(5); run(t, 240); out.top = +t.kmh.toFixed(1); out.topP = Math.round(t.eq.p);
    // Dopravopat's original case: straight from full speed into neutral down a grade.
    t.eq.pressTo(0); t.eq.direction = 0;
    run(t, 6, { grade: -0.03 });
    out.free = { kmh: t.kmh, p: t.eq.p, current: t.current, drive: t.drive };
  }
  // coasting from 40 km/h
  { const t = fresh(); t.eq.setStep(3); run(t, 120, {}, (x) => x.kmh < 40); t.eq.setStep(0); run(t, 3); const v0 = t.v; run(t, 5); out.coast = +((v0 - t.v) / 5).toFixed(3); out.coastI = Math.round(t.current); }
  // brake step 5 after coasting: deceleration 40 → 10 km/h, then the stop
  {
    const t = fresh(); t.eq.setStep(3); run(t, 120, {}, (x) => x.kmh < 40); t.eq.setStep(0); run(t, 3);
    t.eq.setStep(-5); let T = 0, t10 = null, shoeAt = null; const v0 = t.v;
    run(t, 60, {}, (x) => { T += dt; if (t10 === null && x.kmh <= 10) t10 = T; if (shoeAt === null && x.eq.shoe === 2) shoeAt = x.kmh; return x.v > 0; });
    out.brake5 = +((v0 - 10 / 3.6) / t10).toFixed(3); out.shoeAtKmh = shoeAt && +shoeAt.toFixed(1); out.stopped = t.v === 0;
  }
  // straight from drive to brake step 5: LO drops, the shoes at speed
  { const t = fresh(); t.eq.setStep(3); run(t, 120, {}, (x) => x.kmh < 40); t.eq.setStep(-5); let shoeAt = null; run(t, 3, {}, (x) => { if (shoeAt === null && x.eq.shoe === 2) shoeAt = x.kmh; }); out.fastShoeKmh = shoeAt && +shoeAt.toFixed(1); }
  // parked on 80 ‰, doors, brake pedal
  { const t = new Tram(1); t.eq.mode = 'advanced'; run(t, 10, { grade: 0.08 }); out.parkedV = +t.v.toFixed(3); }
  { const t = fresh(); t.eq.setStep(3); run(t, 3, { doorsOpen: true }); out.doorsV = +t.v.toFixed(3); }
  { const t = fresh(); t.eq.pedal.drive = 22; t.eq.pedal.brake = 2.5; run(t, 3); out.bothV = +t.v.toFixed(3); }
  // #640, K-report 7–8 Feb 2019. Control experiment: bypass just P1/Z1 in the B1/B2 feed.
  // PZ still opens the motor loops. Hold wheel speed at 50 km/h so that grade cannot mask the difference.
  out.neutral = [false, true].map(bypass => {
    const t = fresh(), eq = t.eq, v = 50 / 3.6;
    if (bypass) Object.defineProperty(eq, 'brakeContactors', { get() { return this.control && !this.ls; } });
    const spin = (sec) => { let peak = 0; for (let i = 0; i < sec / dt; i++) {
      eq.update(dt, { v }); peak = Math.max(peak, eq.Ib);
    } return peak; };
    eq.p = 99; spin(6);
    const before = eq.p, prep = eq.Ib;
    eq.direction = 0;
    spin(6);
    const open = eq.Ib, after = eq.p;
    eq.direction = 1;
    return { before, prep, open, after, peak: spin(2) };
  });
  { const t = fresh(), eq = t.eq;
    t.s = 100; eq.setMain(0); eq.pressTo(3); run(t, 60);
    out.off = [t.v, eq.mg.i, eq.mg.rpm, eq.shoe, eq.aux.dynamoA];
    eq.setMain(1); run(t, 1); out.one = [eq.control, t.v];
    eq.direction = 0; eq.setMain(2); eq.releaseMain(); run(t, 10);
    out.on = [eq.control, eq.mainSwitch, eq.mg.rpm, t.v, eq.ls];
    eq.direction = -1; run(t, 3); out.reverse = [t.s, t.v, t.drawing, t.kmh];
    eq.pressTo(-5); run(t, 6); out.stop = [t.v, eq.shoe];
  }
  { const t = fresh(), eq = t.eq;
    t.v = 50 / 3.6; eq.shoe = 0; eq.shoeF = 0; eq.direction = 0;
    run(t, 6, { grade: -0.03 }); out.downhill = t.kmh;
    eq.pressTo(-5); run(t, 1); out.mechanical = [eq.Ib, eq.shoe];
    run(t, 1, { deadmanTrip: true }); out.rescue = [t.trackMagnets, eq.shoe];
  }
  return out;
}"""


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
            r = page.evaluate(RUN)
            browser.close()
    finally:
        server.shutdown()
        faulthandler.cancel_dump_traceback_later()
    print(json.dumps(r))
    fails = []
    for s, want in zip(r["steps"], [0.6, 0.95, 1.2, 1.5, 1.8]):
        if abs(s["a"] - want) > 0.1 * want:
            fails.append(f"step {s['step']}: {s['a']} m/s², want {want} ±10 %")
        if not s["endRes"] or not 23 <= s["endRes"] <= 40:
            fails.append(f"step {s['step']}: end of the resistors at {s['endRes']} km/h, want 23–40")
    # (65 km/h is the legal limit, not the balance: maintainer, #221)
    if not 72 <= r["top"] <= 88:
        fails.append(f"top speed {r['top']} km/h, want ≈80 (the motor chart)")
    if not 0 < r["coast"] <= 0.14:
        fails.append(f"coasting {r['coast']} m/s², want 0–0.14")
    if not 1.1 <= r["brake5"] <= 1.6:
        fails.append(f"brake step 5: {r['brake5']} m/s², want 1.1–1.6")
    if not r["stopped"] or not r["shoeAtKmh"] or not 2.5 <= r["shoeAtKmh"] <= 5.5:
        fails.append(f"stop on step 5: shoes at {r['shoeAtKmh']} km/h, stopped {r['stopped']} (want ≈4 km/h, stopped)")
    if not r["fastShoeKmh"] or r["fastShoeKmh"] < 20:
        fails.append(f"drive straight to brake 5: shoes at {r['fastShoeKmh']} km/h, want at speed (LO dropped)")
    if r["parkedV"] != 0 or r["doorsV"] != 0 or r["bothV"] != 0:
        fails.append(f"held / interlocks: parked on 80 ‰ {r['parkedV']}, doors open {r['doorsV']}, both pedals {r['bothV']} m/s (want 0)")
    free = r["free"]
    if not (free["kmh"] > r["top"] and free["p"] == r["topP"] and free["current"] == free["drive"] == 0):
        fails.append(f"neutral from full speed down 30 ‰: {free}")
    factory, bypass = r["neutral"]
    if not (factory["open"] == 0 and bypass["open"] < 0.01 and factory["before"] == factory["after"]
            and 40 < factory["prep"] < 65 and abs(factory["peak"] - factory["prep"]) < 1 and bypass["after"] < 3 and bypass["peak"] > 3 * factory["peak"]):
        fails.append(f"neutral, B1/B2 feed: {r['neutral']}")
    if not (r["off"][0:2] == [0, 0] and r["off"][2] < 100 and r["off"][3:] == [2, 0]
            and r["one"] == [False, 0] and r["on"][:2] == [True, 1] and r["on"][2] > 1400 and r["on"][3:] == [0, False]):
        fails.append(f"main switch: {r['off']}, {r['one']}, {r['on']}")
    s, v, drawing, kmh = r["reverse"]
    if not (s < 99 and v < -1 and drawing and kmh > 3.6 and r["stop"] == [0, 2]):
        fails.append(f"reverse: {r['reverse']}, stop {r['stop']}")
    if not (r["downhill"] > 50 and r["mechanical"] == [0, 2] and r["rescue"] == [2, 2]):
        fails.append("neutral downhill, mechanical or rescue brake")
    if errors:
        fails.append(f"page errors: {errors[:3]}")
    if fails:
        sys.exit("; ".join(fails))
    print("traction: five starts, top speed, coasting, brake step 5 and the stop, LO at speed, holds and interlocks: pass")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    main()
