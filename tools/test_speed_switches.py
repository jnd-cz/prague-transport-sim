# SPDX-License-Identifier: AGPL-3.0-or-later
"""The speed switches' registration, signals and limit on the line game (#380): python -P -E tools/test_speed_switches.py
[--lines 17,9] (its own server on a free port).

Each line's speed switch (line 17's R09, line 9's R07: data/truth.json `speed-switches`, the build's stretches in
data/city.limits.json `speedSwitches`) is driven by the autopilot from the stop before its number plate, three ways:
- `radio`: the onboard computer (the menu's automatic switches) registers it at the receiver;
- `selector`: the radio's selector set by hand before the receiver (the autopilot presses it, src/autopilot.js);
- `none`: no way set (game.irc does nothing): not registered.
Registered: the call signal lights the way for CALL_TIME s from the receiver, the switch signal shows the number in the
circuits, and the limit under the tram over the switch's stretch is the number (or a lower limit of the track's own),
which the tram may run at; not registered: the call stays dark, no number, and the limit there is the facing switch's
15 km/h, which the tram keeps to.

On the city's page (`--city 17`, the default; `--city ''` none): the run of the line's first trip (tools/bench/city_signals.py
picks it), no timetable's trams, driven by the autopilot with the radio (`radio=1`: registered at the receiver, the lamp's
number, the limit the number), without it and Tab pressed once 60 m before the plate (the selector set to the way the
run takes: registered so), and without either (not registered: 15 km/h). And the number shown for a way at the
lockable switch's 15 km/h: none, but with the Simple controls (src/speedSwitch.js shownNumber, D 1/2 § 30.6).
Skipped without data/city.limits.json `speedSwitches` (published data before #380).
"""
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
sys.stdout.reconfigure(encoding="utf-8")
FACING = 15
PENALTIES = {"speed", "switch", "derail", "collision"}   # (the ones a speed switch could earn; not the drive's comfort)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


# the line's speed switch and the stop to start from: the last stop at least 60 m before its plate
FIND = r"""async () => {
  const run = await window.startRun({ seed: 1, startStop: 0, trip: 40, weather: 'dry', obstacles: 'off', temp: 'autumn', autopilot: true });
  const g = run.game, sw = g.switches.find((w) => w.speedSwitch && w.fast?.length);
  if (!sw) return null;
  let k = 0;
  g.stops.forEach((st, i) => { if (st.target < sw.plateAt - 60 && i < g.stops.length - 1) k = i; });
  return { s: sw.s, plate: sw.plateAt, number: sw.speedSwitch.number, startStop: k, from: g.stops[k].name };
}"""

# one drive: from the stop to past the switch's stretch, every step's state where it matters
DRIVE = r"""async ([startStop, how]) => {
  window.headless = true;
  const previous = window.game;
  const run = await window.startRun({ seed: 1, startStop, trip: 40, weather: 'dry', obstacles: 'off', temp: 'autumn', autopilot: true, autoSwitch: how === 'radio' });
  if (run.game === previous) throw Error('speed switch mode reused the previous game');
  const g = run.game, camera = window.camera, view = run.gameView;
  if (how === 'none') g.irc = () => {};
  const sw = g.switches.find((w) => w.speedSwitch && w.fast?.length), q = sw.fast[0], call = view.calls.get(sw);
  g.paused = false;
  const out = { how, a: q.a, b: q.b, v: q.v, required: sw.required, limits: [], speeds: [], calls: [], numbers: [], registered: null, reg: null, end: null };
  const h = 1 / 30;
  let lit = null;
  for (let k = 0; k < 30 * 600; k++) {
    const s = g.tram.s;
    if (s - g.tram.length > q.b + 5 || g.finished) { out.end = 'past'; break; }
    const p = g.route.at(s);
    camera.position.set(p.x, g.profile.height(s) + 2.6, -p.y);
    run.step(h, null, camera);
    const t = g.tram.s;
    if (sw.registered && out.registered === null) out.registered = +t.toFixed(1);
    // (the call signal's face: lit while the clock is before callUntil)
    const face = call ? call.children.find((c) => c.material?.map && c.geometry?.type === 'PlaneGeometry') : null;
    if (face && face.material.map !== lit) { lit = face.material.map; out.calls.push([+t.toFixed(1), +(g.clock).toFixed(1), sw.callUntil > g.clock ? sw.call : 'none']); }
    if (sw.shown.number != null && !out.numbers.length) out.numbers.push([+t.toFixed(1), sw.shown.number, sw.shown.dir]);
    // (over the stretch, a metre inside it: the limit under the tram, read every metre from its rear, reaches the front's
    // metre only past its fraction of the tram's length; and the tram's speed)
    if (t >= q.a + 1 && t - g.tram.length <= q.b - 1) { out.limits.push(g.currentLimit); out.speeds.push(+(g.tram.v * 3.6).toFixed(1)); }
  }
  out.reg = sw.reg;
  out.callUntil = sw.callUntil;
  out.inCircuitDark = sw.shown.dir;
  out.penalties = Object.keys(g.penalties || {});
  return out;
}"""


def drives(page, line, base):
    page.goto(f"{base}/?line={line}", timeout=300000)
    page.wait_for_function("() => typeof window.startRun === 'function'", timeout=300000)
    found = page.evaluate(FIND)
    if not found:
        return None, []
    out = []
    # startRun disposes the old views and creates a new seeded game. Load each line's
    # files once for this test, then drive every mode from the same approach.
    for how in ("radio", "selector", "none"):
        out.append(page.evaluate(DRIVE, [found["startStop"], how]))
    return found, out


# a run on the city's page: to past the speed switch `trunk`'s stretch (the route's s begins anew where the ride's
# route is made again: the stretch is found by the switch each step)
CITY = r"""async ([trunk, tab]) => {
  const A = window.ride, G = A.game, R = A.ride;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  A.pilot = new Autopilot();
  const out = { radio: !!G.opts.autoIrc, tab, limits: [], last: [], speeds: [], numbers: [], reg: null, call: null, v: null, seen: false, end: null, steps: 0, sel: null };
  const h = 1 / 30;
  let pressed = false;
  for (let k = 0; k < 30 * 3600; k++) {
    A.step(h);
    out.steps++;
    const L = G.lists, q = L && L.made === R.made ? (L.lim.speedSwitches || []).find((x) => x.trunk === trunk) : null;
    // (Tab once, 60 m before the plate: src/cityDrive.js onTab)
    const w = L && L.made === R.made ? L.switches.find((x) => x.speed && Math.abs(x.s - (q ? q.a + 4 : -1e9)) < 3) : null;
    if (tab && !pressed && w && G._plate(w) - R.s < 60 && G._plate(w) - R.s > 0) { pressed = true; G.throwSwitch(); out.sel = G.fast.get(trunk)?.sel ?? null; }
    const st = G.fast.get(trunk);
    if (st?.leg != null && out.reg === null) { out.reg = st.leg; out.call = st.callUntil > G.clock ? st.call : null; out.v = st.v; out.regAt = +R.s.toFixed(1); }
    const n = G.speedNumbers().get(trunk);
    if (n != null && !out.numbers.includes(n)) out.numbers.push(n);
    if (q && R.s >= q.a + 1 && R.s - A.tram.length <= q.b - 1) { out.seen = true; out.limits.push(G.currentLimit); out.speeds.push(+(A.tram.v * 3.6).toFixed(1)); out.qv = q.v; }
    // (the stretch's last metre, the rear still in it: the number holds to its end, #1607)
    else if (out.seen && q && Math.floor(R.s - A.tram.length) <= q.b) { out.last.push(G.currentLimit); out.speeds.push(+(A.tram.v * 3.6).toFixed(1)); }
    else if (out.seen) { out.end = 'past'; break; }
    if (G.finished || (!G.onRun && k > 100)) { out.end = 'ended'; break; }
  }
  out.penalties = Object.keys(G.penalties || {});
  return out;
}"""


def city_runs(page, base, line):
    """The city's run of the line's first trip, with the radio and without: [result, ...] or a reason it could not."""
    from urllib.parse import quote
    from bench.city_signals import TRIPS, ends, pick
    with open(os.path.join(ROOT, "data", "city.placement.json"), encoding="utf-8") as f:
        sw = [r for r in json.load(f).get("switches") or () if r.get("speed")]
    page.goto(f"{base}/tools/bench/batch.html")
    day = page.evaluate(TRIPS)
    name, first, last = ends(line)
    trip, _ = pick(day["trips"], name, first, last, 8 * 3600)
    if not trip:
        return f"no trip of line {name} from {first}"
    out = []
    for radio, tab in ((1, False), (0, True), (0, False)):
        page.goto(f"{base}/?line=city&trip={quote(trip[0])}&day={day['date']}&seed=1&trams=0&radio={radio}")
        page.wait_for_function("() => window.ride && window.ride.game", timeout=600000)
        # (the speed switch the run passes: the one whose stretch is on its route, by the placement's records)
        trunk = page.evaluate("(ts) => { const L = window.ride.game.lists; return (L.lim.speedSwitches || []).map((q) => q.trunk).find((t) => ts.includes(t)) ?? null; }",
                              [r["trunk"] for r in sw])
        if trunk is None:
            return f"the run of trip {trip[0]} passes no speed switch's stretch"
        out.append({"trip": trip[0], "trunk": trunk} | page.evaluate(CITY, [trunk, tab]))
    return out


def judge_city(line, runs):
    fails = []
    for r in runs:
        name = f"city line {line} trunk {r['trunk']} radio {r['radio']} tab {r['tab']}"
        if not r["seen"]:
            fails.append(f"{name}: never ran over the stretch ({r['end']}, {r['steps']} steps)")
            continue
        top, vmax = max(r["limits"]), max(r["speeds"])
        if r["tab"] and r["sel"] != "straight":
            fails.append(f"{name}: Tab set the selector to {r['sel']}, not the way the run takes (straight)")
        if r["radio"] or r["tab"]:
            if r["reg"] is None or not r["call"]:
                fails.append(f"{name}: not registered at the receiver: leg {r['reg']}, call {r['call']}")
            if r["numbers"] != [r["v"]] or r["v"] != r.get("qv"):
                fails.append(f"{name}: the number shown {r['numbers']}, the leg's {r['v']}, the stretch's {r.get('qv')}")
            if top <= FACING or top > r["v"]:
                fails.append(f"{name}: the limit over the stretch {top} km/h, the number {r['v']}")
            if vmax > top + 3:
                fails.append(f"{name}: ran at {vmax} km/h where {top} holds")
            if not r["last"] or min(r["last"]) <= FACING:
                fails.append(f"{name}: the limit in the stretch's last metre {r['last']} km/h, the number {r['v']}")
        else:
            if r["reg"] is not None or r["numbers"]:
                fails.append(f"{name}: registered without the radio: leg {r['reg']}, numbers {r['numbers']}")
            if top > FACING or vmax > FACING + 3:
                fails.append(f"{name}: the limit {top} km/h and the speed {vmax} over the stretch unregistered")
        if set(r["penalties"]) & PENALTIES:
            fails.append(f"{name}: penalties {r['penalties']}")
    return fails


def judge(line, found, runs):
    fails = []
    for r in runs:
        name = f"line {line} {found['number']} {r['how']}"
        if not r["limits"]:
            fails.append(f"{name}: the tram never ran over the stretch ({r['end']})")
            continue
        top, vmax = max(r["limits"]), max(r["speeds"])
        if r["how"] == "none":
            if r["reg"] is not None or r["calls"][1:] or r["numbers"]:
                fails.append(f"{name}: registered without a way set: reg {r['reg']}, calls {r['calls']}, numbers {r['numbers']}")
            if top > FACING:
                fails.append(f"{name}: the limit over the stretch {top} km/h, not the facing switch's {FACING}")
            if vmax > FACING + 3:
                fails.append(f"{name}: ran over the stretch at {vmax} km/h unregistered")
        else:
            lit = [c for c in r["calls"] if c[2] != "none"]
            if r["reg"] != r["required"]:
                fails.append(f"{name}: registered {r['reg']}, the route's leg {r['required']}")
            if not lit or abs(lit[0][0] - found["plate"]) > 3:
                fails.append(f"{name}: the call signal lit {lit[:1]}, not at the plate {found['plate']:.0f}")
            if not r["numbers"] or r["numbers"][0][1] != r["v"]:
                fails.append(f"{name}: the switch signal's number {r['numbers'][:1]}, not {r['v']}")
            if top <= FACING:
                fails.append(f"{name}: the limit over the stretch stayed at {top} km/h registered (the number {r['v']})")
            if top > r["v"]:
                fails.append(f"{name}: the limit over the stretch {top} km/h, over the number {r['v']}")
            if vmax > top + 3:
                fails.append(f"{name}: ran at {vmax} km/h where {top} holds")
        if set(r["penalties"]) & PENALTIES:
            fails.append(f"{name}: penalties {r['penalties']}")
    return fails


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lines", default="17,9")
    ap.add_argument("--city", default="17", help="the line whose first trip runs on the city's page ('' none)")
    args = ap.parse_args()
    lim = os.path.join(ROOT, "data", "city.limits.json")
    if not os.path.exists(lim):
        print("(skipped: no data/city.limits.json; python -I tools/snapshot.py data-fetch)")
        return
    with open(lim, encoding="utf-8") as f:
        if not json.load(f).get("speedSwitches"):
            print("(skipped: data/city.limits.json has no speedSwitches: built before #380)")
            return
    faulthandler.dump_traceback_later(1500, exit=True)  # the whole test: page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails, report = [], {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page(viewport={"width": 960, "height": 540})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            base = f"http://127.0.0.1:{server.server_port}"
            for line in args.lines.split(","):
                found, runs = drives(page, line, base)
                if not found:
                    fails.append(f"line {line}: no speed switch with its stretch on the route")
                    continue
                report[line] = {"found": found, "runs": [{k: v for k, v in r.items() if k not in ("limits", "speeds")} | {
                    "limit": [min(r["limits"]), max(r["limits"])] if r["limits"] else None,
                    "speed": max(r["speeds"]) if r["speeds"] else None} for r in runs]}
                fails += judge(line, found, runs)
            # (a way at the lockable switch's speed shows no number, but with the Simple controls)
            page.goto(f"{base}/tools/bench/batch.html")
            got = page.evaluate("async () => { const { shownNumber } = await import('/src/speedSwitch.js'); "
                                "return [shownNumber(30), shownNumber(15), shownNumber(15, true), shownNumber(null, true)]; }")
            if got != [30, None, 15, None]:
                fails.append(f"shownNumber 30, 15, 15 simple, none: {got}, not [30, None, 15, None]")
            if args.city:
                runs = city_runs(page, base, args.city)
                if isinstance(runs, str):
                    fails.append(f"city: {runs}")
                else:
                    report["city"] = [{k: v for k, v in r.items() if k not in ("limits", "speeds")} | {
                        "limit": [min(r["limits"]), max(r["limits"])] if r["limits"] else None,
                        "speed": max(r["speeds"]) if r["speeds"] else None} for r in runs]
                    fails += judge_city(args.city, runs)
            if errors:
                fails.append(f"page errors: {errors[:3]}")
            browser.close()
    finally:
        server.shutdown()
    print(json.dumps(report, ensure_ascii=False, indent=1))
    for f in fails:
        print("FAIL", f)
    print(f"speed switches: {len(fails)} failures")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
