# SPDX-License-Identifier: AGPL-3.0-or-later
"""The line game's rules on a run on the city's page (#1309; src/rideGame.js, src/cityDrive.js, src/cityJunctions.js
`alone`): python -P -E tools/test_city_rules.py (tools/serve.py's handler on a free port; needs data/ with the city's
tiles, data/city.routes.json, data/city.junctions.json and data/tram.gtfs.zip).

- A controller of trams alone gets a cross group with no heads, the on-demand crossing's a walkers' button, each one the
  file has (counted from it: a build may move a tram's head to the junction it stands at); such a program stands the trams at stop until they call, and the on-demand one rests on their go
  until a walker presses, the trams first: a walker waits while a tram has called.
- A run of the pinned feed's first day (test_run_end's pick), with the timetable's trams:
  - begun at its stop, the shift's start said;
  - "at the platform" at its stop, not 50 m before it;
  - the doors opened 50 m before the next stop and 300 m before it: the line game's two messages;
  - a collision with the tram ahead: 400 points, the tram held 10 s to recover, nothing added to its departures'
    deviations; set back on the rails after a derailment, held 10 s too (the user, 2026-12-14);
  - the sand box refilled at a trip's end;
  - passenger comfort as the line game scores it: a harsh pull and a curve taken fast with passengers aboard cost
    points, the curve said once; nothing with nobody aboard, nor on a ride that scores nothing (#1308);
  - driven by the autopilot: the junction turns and the kerb stops along its route, and its indicators on at them.
- 31/1's run begun in its depot's yard (test_run_depot's): the shift's start in the depot said."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_depot import TRIP as DEPOT_TRIP  # noqa: E402
from test_run_end import NEEDS, PICK, ROOT, Quiet, begin_paused  # noqa: E402

STEP = 0.05

# the city's controllers as their programs run them, and two programs of trams alone stepped
ALONE = """async () => {
  const { alone } = await import('/src/cityJunctions.js');
  const { Junction } = await import('/src/junction.js');
  const [file, pl] = await Promise.all(['junctions', 'placement'].map(async (n) => (await fetch(`/data/city.${n}.json`)).json()));
  const demandHeads = new Set(pl.signals.filter((d) => d.demand).map((d) => d.id.replace('osm:node/', '')));
  let crossed = 0, buttons = 0;
  for (const rec of file.junctions) {
    const dem = rec.groups.some((g) => g.kind === 'tram' && g.heads.some((h) => demandHeads.has(h.split('@')[0])));
    const r = alone(rec, dem);
    if (r === rec) continue;
    if (dem) buttons++; else crossed++;
  }
  // (one tram group alone: nobody calls for 120 s, then it calls; the on-demand one: 120 s untouched, then a press)
  const rec = { ctl: 'x', groups: [{ id: 't', kind: 'tram', heads: ['h'] }], conflicts: [], contacts: [] };
  const J = new Junction(alone(rec));
  let stop = 0;
  for (let i = 0; i < 240; i++) { J.update(0.5); if (J.aspect('t') === 'stop') stop += 0.5; }
  J.request('t');
  let go = null;
  for (let i = 0; i < 240 && go === null; i++) { J.update(0.5); if (J.aspect('t') !== 'stop') go = (i + 1) * 0.5; }
  const D = new Junction(alone(rec, true));
  let dstop = 0;
  for (let i = 0; i < 240; i++) { D.update(0.5); if (D.aspect('t') === 'stop') dstop += 0.5; }
  D.request('x~walk');
  let pressed = null, back = null;
  for (let i = 0; i < 240 && back === null; i++) {
    D.update(0.5);
    if (pressed === null && D.aspect('t') === 'stop') pressed = (i + 1) * 0.5;
    else if (pressed !== null && D.aspect('t') === 'go') back = (i + 1) * 0.5;
  }
  // (a tram called, then a walker presses: the walkers wait while it has its call, and go once it checked out)
  const P = new Junction(alone(rec, true));
  for (let i = 0; i < 60; i++) P.update(0.5);
  P.request('t'); P.request('x~walk');
  let tstop = 0;
  for (let i = 0; i < 120; i++) { P.update(0.5); if (P.aspect('t') === 'stop') tstop += 0.5; }
  P.leave('t');
  let walked = null;
  for (let i = 0; i < 120 && walked === null; i++) { P.update(0.5); if (P.aspect('x~walk') === 'green') walked = (i + 1) * 0.5; }
  return { crossed, buttons, stop, go, dstop, pressed, back, tstop, walked };
}"""

# the run as begun: the shift's word, at its platform, the doors off it, a collision, the sand
RULES = """async () => {
  const A = window.ride, G = A.game, R = A.ride, T = G.tram;
  A.paused = true;
  const said = () => G.messages.map((m) => m.text);
  const out = { start: said().find((x) => /Shift started/.test(x)) ?? null };
  const st = G.stops[G.nextStop], s0 = T.s;
  out.atStop = G.atPlatform;
  T.s = st.target - 50; out.short = G.atPlatform;
  // (the doors shut, standing 50 m before the stop, then 300 m)
  G.doorState = 'closed'; T.v = 0; G.messages.length = 0;
  G.toggleDoors(); out.near = said();
  G.doorState = 'closed'; G.messages.length = 0; T.s = st.target - 300;
  G.toggleDoors(); out.far = said();
  G.doorState = 'closed'; T.s = s0;
  // (a collision: the tram ahead touched at 3 m/s)
  const trams = G.trams, score = G.score;
  G.trams = { roomAhead: () => 0.1, aheadOf: { line: '9' } };
  G.touching = false; T.v = 3;
  G._stepTrams();
  out.hit = { pts: score - G.score, pen: G.penalties.collision ?? null, hold: G.holdTimer, said: said().slice(-1) };
  G.trams = trams;
  let held = 0;
  for (let i = 0; i < 300; i++) { G.update(STEP_, {}); if (T.forcedStop) held += STEP_; }
  out.held = +held.toFixed(2);
  // (derailed, then set back on the rails: held as long)
  G.derailed = true; G.rerail();
  held = 0;
  for (let i = 0; i < 300; i++) { G.update(STEP_, {}); if (T.forcedStop) held += STEP_; }
  out.rerailed = +held.toFixed(2);
  const k = G.log.length;
  G._finishStop({ name: 'x', trip: 0, served: true, sched: G.clock, departClock: G.clock, last: false });
  out.dev = G.log[k]?.dev ?? null;
  G.log.length = k;
  // (passenger comfort, the line game's: 60 aboard, pulling at 2 m/s² in a curve at 1.5 m/s² sideways, for 1 s; then
  // the same with nobody aboard)
  out.onRun = G.onRun;
  const pax = T.passengers, a = T.a, jerk = T.jerk, lat = G.latAcc, sc = G.score, pc = G.penalties.comfort || 0;
  T.passengers = 60; T.a = 2.0; T.jerk = 0; G.latAcc = 1.5; G.latWarned = false; G.messages.length = 0;
  G._comfort(1);
  G._comfort(1); // (said once)
  out.comfort = { pts: +(sc - G.score).toFixed(3), pen: +((G.penalties.comfort || 0) - pc).toFixed(3),
    said: said().filter((x) => /passengers thrown sideways/.test(x)).length };
  const sc2 = G.score;
  T.passengers = 0; G._comfort(1);
  out.comfort.empty = +(sc2 - G.score).toFixed(3);
  // (the first screen's rides, `scoring` false: no points, the curve said all the same)
  const sc3 = G.score, pc3 = G.penalties.comfort, scoring = G.scoring;
  T.passengers = 60; G.scoring = false; G.latWarned = false; G.messages.length = 0;
  G._comfort(1);
  out.comfort.unscored = [sc3 - G.score, G.penalties.comfort - pc3, said().filter((x) => /passengers thrown sideways/.test(x)).length];
  G.scoring = scoring;
  Object.assign(T, { passengers: pax, a, jerk }); G.latAcc = lat; G.latWarned = false;
  // (the sand at a trip's end)
  T.sand = 0.2;
  G._tripDone({ trip: 0 });
  out.sand = T.sand;
  return out;
}""".replace("STEP_", str(STEP))

# on the autopilot for `secs` s of the clock: the turns and kerb stops along the route, the indicators shown
BLINK = """async (secs) => {
  const A = window.ride, G = A.game, R = A.ride, L = A.lamps;
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  if (!A.pilot) A.pilot = new Autopilot();
  // Compare the actual calls to the city's stop records, before the platforms are turned into flags.
  const street = new Set(G.lists.placement.stops.filter((x) => Number.isFinite(x.vienna)).map((x) => x.id));
  const expected = G.stops.filter((st) => street.has(st.id)).map((st) => st.target);
  const exact = L.kerb.length === expected.length && expected.every((s, i) => L.kerb[i] === s);
  const calls = { street: expected.length, platform: G.stops.length - expected.length, exact };
  const shown = { left: 0, right: 0 }, at = [];
  let last = null;
  for (let t = 0; t < secs && G.onRun; t += %s) {
    A.step(%s);
    const v = L.indicate;
    if (v) shown[v] += %s;
    if (v && v !== last) at.push({ side: v, s: +R.s.toFixed(0), turn: L.turns.some((x) => R.s >= x.s0 && R.s <= x.s1), kerb: L.kerb.some((k) => Math.abs(k - R.s) < 70) });
    last = v;
  }
  return { turns: L.turns.length, kerb: L.kerb.length, calls, shown, at, s: R.s };
}""" % (STEP, STEP, STEP)


def main_test(base):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode())
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        ctx = browser.new_context(viewport={"width": 1100, "height": 700}, locale="en-US")
        ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
        page = ctx.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")

        a = page.evaluate(ALONE)
        print(json.dumps(a))
        # (the file's own count, and that within a band: 140 of them since #1607 gave a head the track its trams use, 141 before.
        # Many more would be tram heads that lost their road or crossing)
        with open(os.path.join(ROOT, "data", "city.junctions.json"), encoding="utf-8") as f:
            alone = sum(1 for j in json.load(f)["junctions"] if j["groups"] and all(g["kind"] == "tram" for g in j["groups"])
                        and not j["conflicts"] and not j.get("sections"))
        check(130 <= alone <= 150 and a["crossed"] == alone - 1 and a["buttons"] == 1,
              f"the controllers of trams alone given a cross group: {a['crossed']} of the file's {alone}, the on-demand crossing's a walkers' button: {a['buttons']}")
        check(a["stop"] > 100 and a["go"] is not None and a["go"] <= 20, f"one of trams alone: at stop {a['stop']} s of 120 with nobody calling, at go {a['go']} s after its call")
        check(a["dstop"] == 0 and a["pressed"] is not None and a["back"] is not None,
              f"the on-demand one: at stop {a['dstop']} s of 120 untouched; a press stopped it after {a['pressed']} s, go again {a['back']} s after the press")
        check(a["tstop"] == 0 and a["walked"] is not None and a["walked"] <= 10,
              f"the trams first: a walker pressing while a tram has called waits (the tram at stop {a['tstop']} s of 60), green {a['walked']} s after the tram checked out (the user, 2026-12-14)")

        pick = page.evaluate(PICK)
        print(json.dumps(pick))
        assert pick, "no vehicle of two trips chained to its last"
        page.goto(f"{base}/index.html?line=city&radio=0&trip={pick['first']}&day={pick['date']}")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun && window.ride.trams")
        r = page.evaluate(RULES)
        print(json.dumps(r, ensure_ascii=True))
        check(bool(r["start"]) and "Doors are open" in r["start"], f"the shift's start said: {r['start']}")
        check(r["atStop"] and not r["short"], f"at the platform at its first stop: {r['atStop']}; 50 m before it: {r['short']}")
        check(any("Not at the platform yet" in m for m in r["near"]) and any("No platform here" in m for m in r["far"]),
              f"the doors opened off the platform: 50 m before {r['near'][-1:]}, 300 m before {r['far'][-1:]}")
        h = r["hit"]
        check(h["pts"] == 400 and h["hold"] == 10 and 9.9 <= r["held"] <= 10.2,
              f"a collision with the tram ahead: {h['pts']} points, held {r['held']} s to recover: {h['said']}")
        check(r["dev"] is not None and abs(r["dev"]) < 0.01, f"a departure on time after it: {r['dev']} s late (no time added)")
        check(9.9 <= r["rerailed"] <= 10.2, f"set back on the rails after a derailment: held {r['rerailed']} s to recover")
        check(r["sand"] == 1, f"the sand box after a trip's end: {r['sand']} (was 0.2)")
        # ((2.0 - 1.5) × 4 + (1.5 - 1.0) × 5 = 4.5 a second, × (0.5 + 60 / 60): 6.75 points a second, twice)
        c = r["comfort"]
        check(r["onRun"] and c["pts"] == 13.5 and c["pen"] == 13.5 and c["said"] == 1 and c["empty"] == 0,
              f"passenger comfort as the line game's: {c['pts']} points and {c['pen']} of the comfort penalty for 2 s "
              f"of 2 m/s² in a 1.5 m/s² curve with 60 aboard, the curve said {c['said']} times, {c['empty']} with nobody aboard")
        check(c["unscored"] == [0, 0, 1], f"on a ride that scores nothing no comfort points, the curve said: {c['unscored']}")

        begin_paused(page, pick["first"], pick["date"])
        b = page.evaluate(BLINK, 900)
        calls = b["calls"]
        check(calls["street"] > 0 and calls["platform"] > 0 and calls["exact"],
              f"kerb indicators only at the street stops: {b['kerb']} targets for {calls}")
        # Repeated braking at a kerb can fill the first eight events before the first turn.
        turned = [x for x in b["at"] if x["turn"]]
        print(json.dumps(dict(b, events=len(b["at"]), at=b["at"][:8]), ensure_ascii=True))
        check(b["turns"] > 0 and b["shown"]["left"] + b["shown"]["right"] > 0 and turned,
              f"the autopilot's indicators: {b['turns']} turns and {b['kerb']} kerb stops on the route, shown {b['shown']} s, at turns {turned[:3]}")

        date = pick["date"]
        page.goto(f"{base}/index.html?line=city&radio=0&trip={DEPOT_TRIP}&day={date}&depot=1")
        page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")
        d = page.evaluate("() => window.ride.game.messages.map((m) => m.text).find((x) => /Shift started/.test(x)) ?? null")
        check(bool(d) and "depot" in d, f"the shift's start in the depot's yard: {d}")
        browser.close()
    check(errors == [], f"page errors {errors[:3]}")
    return fails


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(serve.ROOT, "data", f)) for f in NEEDS + ["city.junctions.json"]):
        print("skipped: needs " + ", ".join(NEEDS + ["city.junctions.json"]))
        sys.exit(0)
    faulthandler.dump_traceback_later(1500, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=serve.ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fails = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("the line game's rules on a city run:", "OK" if not fails else f"{len(fails)} failed")
    sys.exit(1 if fails else 0)
