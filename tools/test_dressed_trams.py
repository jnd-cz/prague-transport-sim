# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Christmas trams keep their lights while the timetable's trams are drawn together (#1547 and #1554 with #908).

Usage: python -P -E tools/test_dressed_trams.py [--pictures DIR]

src/farTrams.js and src/nearTrams.js draw the timetable's trams as instances and hide their own models; the strings of
lights (src/christmasTram.js) hang on those models, so a tram in lights has to stay its own (`festive` in its userData).
Neither change sees the other's fault alone: with both and without that rule every string was gone, near and far.
On the city's page as a player opens it on 25 December: the day's single car and pair in lights, and the greasing car
5572 where the day has it, each found on a trip of its own and followed from 45 m behind while it drives off, past the
distance from which trams are drawn as the far ones. In every second of it the renderer has to draw its lights. That the
trams round it are drawn together, near and far, is checked too: without them the test would say nothing.
--pictures: the view behind each.
"""
import argparse
import faulthandler
import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402
from test_far_trams import NEEDS, ROOT, Quiet  # noqa: E402

NOW = "2026-12-25T10:00:00Z"
# A page a program drives keeps the timetable's day (src/cityDrive.js dayFixed): this makes it a player's browser. And the
# ride stands still from its first moment, stepped by the test alone
PLAYER = """Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false });
let ride; Object.defineProperty(window, 'ride', { configurable: true, get: () => ride, set(v) { ride = v; if (v) v.paused = true; } });"""
NEAR, FAR, SECONDS = 80, 120, 34  # m to its nearest car: each has to be seen nearer than the first and further than the second

# the first trip of each on which it drives at least 60 m in 25 s: { line, run, the place 45 m behind it, the time }
FIND = r"""() => {
  const T = window.ride.trams, F = T.fleet, out = {}, two = (n) => String(n).padStart(2, '0');
  const see = (name, v) => {
    for (let t = 7 * 3600; t < 22 * 3600 && !out[name]; t += 300) {
      const w = F.where(v, t), w1 = F.where(v, t + 25);
      if (!w || !w1 || w1.R !== w.R || w1.move !== w.move || w1.s - w.s < 60 || w.s < 130 || w.move.kind !== 'trip') continue;
      const q = [0, 0]; T._xy(w.R, w.s - 14.7 * (v.cars ?? 1) - 45, q);
      out[name] = { line: String(v.line), run: String(v.run), at: q.map((x) => x.toFixed(2)).join(','), time: `${two(t / 3600 | 0)}:${two(t % 3600 / 60)}` };
    }
  };
  for (const v of F.vehicles) { if (v.works) see('5572', v); else if (T.festive.has(v)) see((v.cars ?? 1) > 1 ? 'the pair' : 'the single car', v); }
  return out;
}"""
FOLLOW = r"""async ([line, run, seconds]) => {
  const P = window.ride, T = P.trams, R = window.renderer, draw = R.renderBufferDirect, rows = [];
  const frames = () => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  let model = null, lights = 0, eye = null, batched = { near: 0, far: 0 };
  R.renderBufferDirect = function (cam, sc, g, m, o, gr) {
    if (cam.isPerspectiveCamera && cam !== P.mirror.camera) {
      eye = cam;
      if (o.name === 'christmas-lights') for (let q = o; q; q = q.parent) if (q === model) { lights++; break; }
    }
    draw.call(this, cam, sc, g, m, o, gr);
  };
  try {
    for (let i = 0; i < seconds; i++) {
      const n = [...T.near].find(([v]) => String(v.line) === line && String(v.run) === run)?.[1];
      model = n?.model ?? null;
      await frames(); lights = 0; await frames();
      for (const x of T.near.values()) { if (x.far) batched.far++; else if (!x.model.visible) batched.near++; }
      if (n) {
        const c = eye.position, m = Math.min(...n.model.userData.cars.map((a) => Math.hypot(a.position.x - c.x, a.position.z - c.z)));
        rows.push({ m: Math.round(m), lights, together: !!n.far || !n.model.visible });
      }
      P.step(1 / 60, 60);
    }
  } finally { R.renderBufferDirect = draw; }
  return { rows, batched };
}"""


# With the low-floor trams drawn as their own types (`?gfx=tramtypes`, #1520) a decorated tram stays a T3: the strings are
# laid on the T3's body alone. One the types would draw is made a Christmas tram here, first before its model is made
# (src/cityTrams.js _model), then one already near as a type (wear, as when the season's module comes late).
TYPED = r"""() => {
  const T = window.ride.trams, F = T.fleet, has = T.festive.has, typed = (v) => !!T.types?.of(v)?.type;
  const lit = (m) => { let n = 0; m.traverse((o) => { if (o.name === 'christmas-lights') n++; }); return n; };
  const out = { types: !!T.types, fresh: null, near: null };
  const a = F.vehicles.find((v) => typed(v) && !T.models.has(v) && !has(v));
  if (a) { T.festive.has = (v) => v === a || has(v); const m = T._model(a); out.fresh = { type: m.userData.tramType ?? null, lights: lit(m) }; }
  const b = [...T.near].find(([v, n]) => n.model.userData.tramType && v !== a)?.[0];
  if (b) { const was = T.festive.has; T.wear({ ...T.festive, has: (v) => v === b || was(v) }); const m = T.near.get(b).model; out.near = { type: m.userData.tramType ?? null, lights: lit(m), shown: m.parent != null }; }
  return out;
}"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pictures", default="")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [f for f in NEEDS if not os.path.exists(os.path.join(ROOT, "data", f))]
    if missing:
        print(f"(skipped: no data/{missing[0]}; python -I tools/snapshot.py data-fetch)")
        return
    faulthandler.dump_traceback_later(600, exit=True)  # the whole test: page.evaluate has no time limit
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    want, batched, errors = {}, {"near": 0, "far": 0}, []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]

            def ride(at, time, more=""):
                page = browser.new_page(viewport={"width": 1280, "height": 720})
                page.set_default_timeout(180000)
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.add_init_script(PLAYER)
                page.clock.set_fixed_time(NOW)
                page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&at={at}&time={time}{more}")
                page.wait_for_function("() => window.ride?.trams?.festive")  # (its module is loaded after the ride opens)
                return page

            page = ride("4673.84,-1830.48", "08:00")
            found = page.evaluate(FIND)
            works = page.evaluate("() => window.ride.trams.fleet.vehicles.some((v) => v.works)")
            page.close()
            page = ride("4673.84,-1830.48", "08:00", "&gfx=tramtypes")
            # (the ride stands, PLAYER: stepped here until a tram of a type of its own is near)
            page.wait_for_function("() => { const P = window.ride; P.step(1 / 60, 60); return [...P.trams.near.values()].some((n) => n.model.userData.tramType); }", polling=250)
            typed = page.evaluate(TYPED)
            page.close()
            print(f"  with the types on: {typed}", flush=True)
            want["with the types on: one of them made a Christmas tram is a T3 in lights"] = bool(typed["fresh"]) and not typed["fresh"]["type"] and typed["fresh"]["lights"] > 0
            want["with the types on: one near as a type becomes a T3 in lights"] = bool(typed["near"]) and not typed["near"]["type"] and typed["near"]["lights"] > 0 and typed["near"]["shown"]
            names = ["the single car", "the pair"] + (["5572"] if works else [])
            for name in names:
                want[f"{name}: a trip of its own to follow"] = name in found
            for name, w in ((k, found[k]) for k in names if k in found):
                page = ride(w["at"], w["time"])
                got = page.evaluate(FOLLOW, [w["line"], w["run"], SECONDS])
                if args.pictures:
                    os.makedirs(args.pictures, exist_ok=True)
                    page.screenshot(path=os.path.join(args.pictures, f"{name.replace(' ', '-')}.png"))
                page.close()
                rows = got["rows"]
                for k in batched:
                    batched[k] += got["batched"][k]
                m, dark = [r["m"] for r in rows] or [0], [r["m"] for r in rows if not r["lights"]]
                print(f"  {name} ({w['line']}/{w['run']}, {w['time']}): {len(rows)} s seen, {min(m)} to {max(m)} m off; lights drawn in {len(rows) - len(dark)}", flush=True)
                want[f"{name}: seen near and far ({min(m)} to {max(m)} m in {len(rows)} s)"] = len(rows) >= SECONDS // 2 and min(m) < NEAR and max(m) > FAR
                want[f"{name}: its lights drawn all the way (not at {dark[:5]} m)"] = bool(rows) and not dark
                want[f"{name}: drawn by its own model"] = not any(r["together"] for r in rows)
            browser.close()
    finally:
        server.shutdown()
    want[f"the other trams drawn together meanwhile, near and far ({batched})"] = batched["near"] > 0 and batched["far"] > 0
    want[f"no page error {errors[:2]}"] = not errors
    faulthandler.cancel_dump_traceback_later()
    fails = [k for k, ok in want.items() if not ok]
    for k in fails:
        print("FAIL", k)
    print(f"dressed trams: {len(want) - len(fails)} of {len(want)} checks: {'FAIL' if fails else 'pass'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
