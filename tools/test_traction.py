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
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RUN = """async () => {
  const { Tram } = await import('/src/tram.js');
  const { TR37_SPEC: S, loopCurrent, loopField, brakeR, motor, groupCurrent } = await import('/src/tr37.js');
  const dt = 0.02, out = {};
  const fresh = (wiring) => { const t = new Tram(1, wiring); t.eq.mode = 'advanced'; t.eq.park(false); return t; };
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
  // #640, K-report 7–8 Feb 2019. Hold wheel speed at 50 km/h to isolate the two B1/B2 feeds.
  const neutral = (wiring, h) => {
    const eq = fresh(wiring).eq, v = 50 / 3.6;
    const spin = (sec) => { for (let i = 0; i < Math.round(sec / h); i++) eq.update(h, { v }); };
    eq.p = 99; spin(6);
    const before = eq.p, prep = eq.Ib;
    eq.direction = 0; eq.update(h, { v });
    const open = eq.Ib;
    spin(6 - h);
    const after = eq.p;
    eq.direction = 1;
    const first = eq.update(h, { v });
    spin(6 - h);
    return { before, prep, open, after, first: -first.current, peak: eq.peakBrakeA, settled: eq.Ib, mr: eq.mr };
  };
  out.neutral = [neutral(undefined, dt), neutral('early', dt)];
  out.peaks = [.002, .005, 1 / 60, 1 / 30, .04].map(h => neutral('early', h).peak);
  // Same excursion with wheel and body dynamics. A braking surge draws no current from the line.
  const reconnect = (wiring, kmh, h) => {
    const t = fresh(wiring), e = t.eq;
    t.v = kmh / 3.6; e.p = 85; e.shoe = e.shoeF = 0; e.direction = 0;
    for (let i = 0; i < Math.round(6 / h); i++) t.update(h);
    e.direction = 1;
    let slide = false, draw = false;
    for (let i = 0; i < Math.round(3 / h); i++) {
      t.update(h); slide ||= t.slide; draw ||= t.drawing || e.mr;
    }
    return { speed: t.kmh, peak: e.peakBrakeA, slide, draw };
  };
  out.moving = ['su', 'early'].map(w => reconnect(w, 50, dt));
  out.speeds = [30, 50, 70].map(kmh => [1 / 60, 1 / 30].map(h => reconnect('early', kmh, h)));
  // A stalled drive with the resistors already cut out trips MR. No frame of unbounded thrust.
  { const e = fresh().eq;
    e.p = 99; e.ls = true; e.lsT = 1; e.pressTo(5);
    let broken = 0; e.onLineContactor = x => { if (!x.closed) broken = x.current; };
    const trip = e.update(dt, { v: 0 });
    const held = e.mr && !e.ls;
    e.pressTo(0); e.update(dt);
    out.trip = [held, broken, trip.drive, trip.line, e.mr];
  }
  // Recover a known current from the chart's voltage balance, including both sides
  // of each knot. One group in drive, both groups on the brake ammeter.
  out.maxError = 0;
  for (const phi of [1, .83, .55]) for (const knot of [1, 60, 80, 100, 125, 150, 175, 200, 250, 300, 350, 390, 600]) {
    for (const i of [knot - .001, knot, knot + .001]) {
      const rpm = S.gear * 60 / (2 * Math.PI * S.wheelR);
      const emf = (300 - i * S.rMotor) * rpm / motor(i, phi)[0];
      const U = 2 * (i * (S.rMotor + .25) + emf * 8);
      const v = i * (S.rMotor + S.rLoop + brakeR(15)) / emf;
      out.maxError = Math.max(out.maxError, Math.abs(groupCurrent(U, 8, .25, phi) - i), Math.abs(loopCurrent(v, 15, phi) - 2 * i));
    }
  }
  // With 30 Hz outer ticks this downhill change used to miss LO and take 126.62 m.
  // Reference the same model at 480 Hz, no controller or timetable in the loop.
  out.handover = [30, 60, 480].map(hz => {
    const t = new Tram(2), ctx = { grade: -.025 };
    t.passengers = 140; t.supply = { u0: 630, r: .07 };
    t.eq.mode = 'advanced'; t.eq.park(false); t.eq.setStep(2);
    for (let j = 0; j < 16 * hz; j++) t.update(1 / hz, ctx);
    const start = t.s;
    t.eq.setStep(-5);
    let shoe = null, handover = null;
    for (let j = 0; j < 30 * hz && t.v > 0; j++) {
      t.update(1 / hz, ctx);
      if (j + 1 === Math.round(.7 * hz)) handover = { lo: t.eq.lo, ib: t.eq.Ib, timer: t.eq.loT };
      if (shoe === null && t.eq.shoe === 2) shoe = (j + 1) / hz;
    }
    return { hz, shoe, handover, distance: t.s - start, speed: t.v };
  });
  // An independent voltage balance at and beyond the TE 022 chart end, both field settings.
  out.balance = [1, loopField(S.pMin, true)].map(phi => {
    const R = S.rMotor + S.rLoop + brakeR(S.pMin), [rpm, torque] = motor(390, phi);
    const rpmPerMps = S.gear * 60 / (2 * Math.PI * S.wheelR);
    const at = 390 * R * rpm / (300 - 390 * S.rMotor) / rpmPerMps;
    return { amps: [.999, 1, 1.001, 2, 4].map(f => loopCurrent(f * at, S.pMin, phi)),
      torqueRatio: motor(780, phi)[1] / torque, stall: groupCurrent(600, 0, 0, phi) * S.rMotor };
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
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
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
    factory, early = r["neutral"]
    if not (factory["open"] == early["open"] == 0 and factory["before"] == factory["after"]
            and 40 < factory["prep"] < 65 and abs(factory["peak"] - factory["prep"]) < 1 and early["after"] < 3
            and 0 < early["first"] < 780 < early["peak"] and not early["mr"] and 40 < early["settled"] < 65):
        fails.append(f"neutral, B1/B2 feed: {r['neutral']}")
    if not all(abs(peak / early["peak"] - 1) < .02 for peak in r["peaks"]):
        fails.append(f"surge vs step size: {r['peaks']}")
    su, old = r["moving"]
    if not (0 < old["speed"] < su["speed"] and su["peak"] < 100 and old["peak"] > 780 and old["slide"] and not su["slide"]
            and not su["draw"] and not old["draw"]):
        fails.append(f"coast and reconnect: {r['moving']}")
    prev = 0
    for city, line in r["speeds"]:
        if not (prev < city["peak"] and abs(line["peak"] / city["peak"] - 1) < .05 and abs(line["speed"] - city["speed"]) < 1):
            fails.append(f"reconnection vs speed and page time step: {r['speeds']}")
        prev = city["peak"]
    if not (r["trip"][0] and r["trip"][1] > 1200 and r["trip"][2:] == [0, 0, False]):
        fails.append(f"stalled drive, trip and release: {r['trip']}")
    if r["maxError"] is None or r["maxError"] > 1e-6:
        fails.append(f"TE 022 chart inversion error {r['maxError']} A")
    line, city, fine = r["handover"]
    # At .700 s a single 33 ms step gave 123.8 A and reset the timer at exactly
    # .100 s. Both callers must instead see the same LO drop as the fine reference.
    if not (line["handover"] == city["handover"] and all(
            not x["handover"]["lo"] and x["handover"]["ib"] < 120 and x["handover"]["timer"] > .100
            and abs(x["shoe"] - fine["shoe"]) <= 1 / 60 for x in r["handover"])):
        fails.append(f"brake current and LO timer at .700 s: {r['handover']}")
    if not (59 < fine["distance"] < 61 and abs(line["distance"] - city["distance"]) < .001
            and all(x["speed"] == 0 and x["shoe"] and x["shoe"] < 2 and abs(x["distance"] - fine["distance"]) < 1
                    for x in r["handover"])):
        fails.append(f"direct change to brake on descent, LO and stopping distance: {r['handover']}")
    for case in r["balance"]:
        a = case["amps"]
        if not (775 < a[0] < 780 and all(abs(x - 780 * f) < .01 for x, f in zip(a[1:], [1, 1.001, 2, 4]))
                and case["torqueRatio"] == 2 and abs(case["stall"] - 300) < .01):
            fails.append(f"TE 022 chart boundary and saturation: {case}")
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
    print("traction: five starts, top speed, coasting, brake step 5, LO, interlocks, both wirings and surge currents: pass")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    main()
