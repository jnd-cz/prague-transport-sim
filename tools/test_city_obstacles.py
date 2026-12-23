# SPDX-License-Identifier: AGPL-3.0-or-later
"""The menu's obstacles on the city's page (#1311; src/obstacles.js, src/cityObstacles.js, src/cityObstaclesView.js):
python -P -E tools/test_city_obstacles.py (its own server on a free port; needs data/ with the city's tiles and lanes,
data/city.routes.json and data/tram.gtfs.zip).

One morning run of line 17 with Obstacles on. Each kind is put on the run ahead where it can stand, and met:
- a parked car stands on a car lane, on the rails or right beside them, drawn. The autopilot stops behind it; without the bell
  its driver comes back 10 to 24 s after the tram stands, with the bell 4 s after hearing it, and drives off as one of the
  traffic's cars; the tram goes on without a collision;
- a walker comes off a footway beside the track as the tram comes, crosses ahead of it, hurrying at the bell, and goes on as
  one of the traffic's walkers; one at a pedestrian crossing (a jaywalker) starts from the footway at the crossing;
- one who comes to the track's edge with the tram too near to stop waits there until it has passed;
- one driven into costs the line game's points (300 a car, 500 a person) and holds the tram 10 s.
How many: over SEEDS seeds of the run's gaps between stops and its crossings, as many as the line game's rule has there on
one stream of its own, a gap without a car lane having a person instead of a car. The same seed has the same ones.
With Obstacles off nothing of it is made."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = serve.ROOT
NEEDS = ["tiles.json", "city.routes.json", "city.lanes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip"]
ROUTE = "17"
STEP = 1 / 30  # s a step (tools/bench/city_run.js)
SEEDS = 150

# the run over the route, paused before its first step (as tools/headless.py opens one)
OPEN = """async ([route, seed]) => {
  const B = await import('/tools/bench/city_run.js');
  const o = await B.open(route, seed), A = window.ride;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  window._pilot = () => new Autopilot();
  // `n` steps, the tiles round the tram asked for between them, until `done` is true: the seconds it took, or null
  window._go = async (dt, secs, done, every = 60) => {
    const G = A.game, frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    for (let i = 0; i < secs / dt; i++) {
      if (done()) return i * dt;
      A.step(dt);
      if (i % every === 0) await frame();
    }
    return done() ? secs : null;
  };
  return { ...o, on: !!A.obstacles, traffic: !!A.traffic, stops: A.game.stops.length, things: A.traffic?.traffic.things ?? null, list: A.game.obstacles.length };
}"""

# how many the seeds have over the whole run, and the rule alone on the same gaps (one stream over them all, the line game's)
RATES = """async (seeds) => {
  const A = window.ride, G = A.game, H = A.obstacles, T = A.traffic.traffic, things = T.things;
  const R = await import('/src/obstacles.js'), { CityObstacles } = await import('/src/cityObstacles.js'), { rng } = await import('/src/random.js');
  const near = (s) => R.clearOf(s, G.switches, G.signals), rate = R.obstacleRate('many');
  const N = { gaps: 0, between: 0, crossings: 0, jaywalkers: 0, noLane: 0, cars: 0, people: 0 }, line = { between: 0, cars: 0, jaywalkers: 0 };
  let first = null, same = true;
  const all = (seed) => {
    const fake = { obstacles: [], stops: G.stops, switches: G.switches, signals: G.signals, data: G.data, made: G.made };
    const O = new CityObstacles({ game: fake, ride: A.ride, graph: A.ride.graph, rate, seed, traffic: T });
    O._route(A.ride.s);
    for (const g of O.gaps) O._draw(g);
    return O;
  };
  try {
    for (let k = 1; k <= seeds; k++) {
      const O = all(k), rand = rng(k);
      for (const f of ['gaps', 'between', 'crossings', 'jaywalkers', 'noLane']) N[f] += O.counts[f];
      for (const ob of O.waiting) N[ob.type === 'parked' ? 'cars' : 'people']++;
      const key = (o) => JSON.stringify(o.waiting.map((x) => [x.type, x.model, x.s, x.lat]));
      if (k <= 3) same &&= key(all(k)) === key(O);
      for (const g of O.gaps) {
        const ob = R.betweenStops(rand, rate, g.a + 40, g.b - 60, near, 0);
        if (ob) { line.between++; if (ob.type === 'parked') line.cars++; }
      }
      for (const g of O.gaps) for (const s of G.data.crossings) if (s >= g.a && s < g.b && R.atCrossing(rand, rate, s, T._trackLevel(A.ride.route, s) > 0)) line.jaywalkers++;
    }
  } finally { T.things = things; }
  return { N, line, same, rate };
}"""


# the next place ahead of the tram, `min` m on at the least, for one of `type` that can stand there: put there, by the city's own rule
# (none within reach: the autopilot drives on and it is looked for again, a parked car's first some way along the run)
PUT = """const put = async (type, min, opts = {}) => {
  for (let k = 0; k < 40; k++) {
    const ob = putNow(type, min, opts);
    if (ob) return ob;
    window.ride.pilot = window._pilot();
    const s = window.ride.ride.s + 400;
    if (await window._go(1 / 30, 900, () => window.ride.ride.s >= s, 600) === null) return null;
  }
  return null;
};
const putNow = (type, min, opts) => {
  const A = window.ride, G = A.game, H = A.obstacles;
  for (const o of G.obstacles) { o.state = 'gone'; o.there = false; }
  H.waiting.length = 0; for (const g of H.gaps) g.drawn = true; // (none but those put: the run's own were counted before)
  const C = (window._clearOf), free = (s) => !C(s, G.switches, G.signals) && !G.stops.some((q) => s > q.target - 70 && s < q.target + 50);
  const places = opts.crossing ? G.data.crossings.filter((s) => s > A.ride.s + min && s < A.ride.s + 900)
    : Array.from({ length: 170 }, (_, i) => A.ride.s + min + 5 * i).filter(free);
  for (const s of places) {
    if (type === 'parked' ? !H._laneAt(s) : !H._footway(s, -1)) continue;
    const ob = H.put(type, s, { kind: opts.crossing ? 'crossing' : 'put', seed: opts.seed ?? 5 });
    if (ob && (type === 'parked' ? ob.from === 'lane' : ob.from === 'footway')) return ob;
    if (ob) { ob.state = 'gone'; ob.there = false; }
  }
  return null;
};"""

# a parked car met by the autopilot, with the bell or without: what came of it
PARKED = """async ([dt, bell]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles, T = A.traffic.traffic;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  A.pilot = window._pilot();
  const ob = await put('parked', 160);
  if (!ob) return null;
  const n0 = { ...H.counts }, hits0 = G.collisions || 0, s0 = ob.s, id = new Set(T.cars.filter((c) => c.active).map((c) => c.id));
  const p = H.way.at(ob.s, { x: 0, y: 0, hx: 0, hy: 0 }), out = { from: ob.from, lat: ob.lat, lane: ob.lane.ln ?? ob.lane.id ?? null, ahead: ob.s - A.ride.s,
    off: Math.hypot(ob.x - p.x, ob.y - p.y), along: ob.hx * p.hx + ob.hy * p.hy };
  A.traffic.gameView.obstacles.sync(G.clock);
  out.drawn = !!A.traffic.gameView.obstacles.get(ob);
  const ring = G.ringBell;
  G.ringBell = () => {}; // (the autopilot rings for one by itself: here the test does, or no one)
  try {
    out.stood = await window._go(dt, 180, () => ob.state === 'waiting' || ob.state === 'gone');
    out.gap = ob.s - ob.half - A.ride.s; out.v = A.tram.v;
    if (bell) ring.call(G);
    out.back = await window._go(dt, 60, () => { out.said ||= G.messages.some((m) => m.text === window._bellHeard); return ob.state === 'gone' || ob.state === 'leaving'; });
    out.heard = H.counts.bell - n0.bell; out.said = !!out.said;
    out.asCar = H.counts.drivenOn - n0.drivenOn;
    const c = T.cars.find((x) => x.active && !id.has(x.id) && x.type === ob.carType && Math.hypot(x.pose.x - ob.x, x.pose.y - ob.y) < 6);
    out.car = c ? { v: c.vNow, model: c.model === ob.model } : null;
    out.on = await window._go(dt, 180, () => A.ride.s > s0 + 20);
  } finally { G.ringBell = ring; }
  out.hits = (G.collisions || 0) - hits0;
  return out;
}""" % PUT

# a person crossing ahead of the tram that the autopilot drives
WALKER = """async ([dt, bell, crossing]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles, T = A.traffic.traffic;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  A.pilot = window._pilot();
  const ob = await put('pedestrian', 160, { crossing });
  if (!ob) return null;
  const n0 = { ...H.counts }, hits0 = G.collisions || 0, out = { lat0: ob.lat, ahead: ob.s - A.ride.s, s: ob.s, from: ob.from, there: ob.there, far: !!ob.far,
    atCrossing: G.data.crossings.some((s) => Math.abs(s - ob.s) < 0.01), walk: Math.hypot(ob.x - ob.near.x, ob.y - ob.near.y) };
  A.traffic.gameView.obstacles.sync(G.clock);
  out.drawn = !!A.traffic.gameView.obstacles.get(ob);
  const ring = G.ringBell;
  G.ringBell = () => {};
  try {
    out.waited = await window._go(dt, 240, () => ob.state !== 'idle');
    out.d = ob.s - A.ride.s; out.dir = ob.dir; out.reach = 55 + A.tram.v * (2 + Math.max(0, ob.lead)) + 1;
    let last = ob.lat, step = 0, onTrack = false;
    out.crossed = await window._go(dt, 90, () => {
      if (bell && !out.rung && ob.s - A.ride.s < 110) { ring.call(G); out.rung = true; } // (heard within 120 m)
      if (ob.state === 'walking') { if (!(ob.pause > 0)) step = Math.max(step, Math.abs(ob.lat - last) / dt); if (Math.abs(ob.lat) < 0.7) onTrack = true; }
      last = ob.lat;
      return ob.state === 'gone';
    });
    Object.assign(out, { pace: step, onTrack, asWalker: H.counts.walkedOn - n0.walkedOn });
    out.on = await window._go(dt, 240, () => A.ride.s > ob.s + 20);
  } finally { G.ringBell = ring; }
  out.hits = (G.collisions || 0) - hits0;
  return out;
}""" % PUT

# a person at the track's edge as the tram, at 11 m/s, is too near to stop: they stay there until it has passed, then cross
EDGE = """async ([dt, bell]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  const ob = await put('pedestrian', 60);
  if (!ob) return null;
  A.pilot = null;
  const n = G.collisions || 0, n0 = H.counts.edge;
  ob.state = 'walking'; ob.dir = Math.sign(-ob.lat); ob.pause = 0; ob.rung = bell; ob.lat = (bell ? -2.604 : -2.8) * ob.dir; // (hurrying, a step takes them 0.1 m)
  A.tram.s = ob.s - 25; A.tram.v = 11; A.tram.notch = 0;
  let least = Infinity, passed = null;
  const over = await window._go(dt, 60, () => {
    const d = ob.s - A.ride.s;
    if (d > -A.tram.length && d < 20) least = Math.min(least, Math.abs(ob.lat));
    if (passed === null && d < -A.tram.length - 1) passed = ob.state;
    return ob.state === 'gone';
  });
  return { held: H.counts.edge - n0, least, passed, over, hits: (G.collisions || 0) - n };
}""" % PUT

# one driven into at 8 m/s, no one driving: the points and the hold
HIT = """async ([dt, type]) => {
  %s
  const A = window.ride, G = A.game, H = A.obstacles;
  ({ clearOf: window._clearOf } = await import('/src/obstacles.js'));
  await window._go(dt, 15, () => !(G.holdTimer > 0)); // (held by the one before)
  const ob = await put(type, 60);
  if (!ob) return null;
  A.pilot = null;
  if (type === 'pedestrian') { ob.state = 'walking'; ob.dir = 1; ob.pause = 0; ob.lat = -0.5; }
  A.tram.s = ob.s - (ob.half ?? 0) - 3; A.tram.v = 8; A.tram.notch = 0;
  const was = { ...G.penalties }, n = G.collisions || 0;
  const t = await window._go(dt, 5, () => (G.collisions || 0) > n);
  const lost = Object.fromEntries(Object.entries(G.penalties).map(([k, v]) => [k, v - (was[k] || 0)]).filter((x) => x[1]));
  const out = { t, lost, points: lost.collision || 0, v: A.tram.v, hold: G.holdTimer, state: ob.state, counted: H.counts.hit };
  await window._go(dt, 1, () => false);
  out.once = (G.collisions || 0) - n; out.left = G.obstacles.includes(ob);
  return out;
}""" % PUT


def main_test(base):
    errors, fails = [], []

    def check(ok, what):
        print(("ok   " if ok else "FAIL ") + what.encode("ascii", "replace").decode(), flush=True)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        ctx = browser.new_context(viewport={"width": 960, "height": 600}, locale="en-US")
        ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
        page = ctx.new_page()
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))

        def opened(query, seed=1):
            page.goto(f"{base}/index.html?line=city&radio=0{query}")
            page.wait_for_function("() => window.cityPage?.ride && document.getElementById('loading')?.classList.contains('hidden')")
            return page.evaluate(OPEN, [ROUTE, seed])

        o = opened("&obstacles=off")
        check(o["on"] is False and o["things"] is None and o["list"] == 0, f"with Obstacles off nothing is made: {o}")

        o = opened("&obstacles=many")
        print(json.dumps(o, ensure_ascii=True))
        check(o["on"] and o["traffic"] and o["things"] is not None, "with Obstacles on, the run has them and its traffic knows them")
        page.evaluate("async () => { window._bellHeard = (await import('/src/i18n.js')).t('msg.bellHeard'); }")

        r = page.evaluate(RATES, SEEDS)
        N, L = r["N"], r["line"]
        print(json.dumps(r))
        gaps, crossings = N["gaps"], N["crossings"]
        check(gaps >= 20 * SEEDS and crossings >= 10 * SEEDS, f"{gaps // SEEDS} gaps between stops and {crossings // SEEDS} crossings a run")
        # (two samples of the same rate p over n: within 4 standard deviations of each other)
        for what, a, b, n in (("between two stops", N["between"], L["between"], gaps), ("jaywalkers at crossings", N["jaywalkers"], L["jaywalkers"], crossings),
                              ("cars drawn", N["cars"] + N["noLane"], L["cars"], gaps)):
            q = (a + b) / (2 * n)
            check(a > 0 and abs(a - b) <= 4 * (2 * n * q * (1 - q)) ** 0.5, f"{what}: {a} over {SEEDS} seeds, the line game's rule {b} (of {n})")
        check(N["cars"] + N["people"] == N["between"] + N["jaywalkers"], f"none lost: {N['cars']} cars, {N['people']} people, {N['noLane']} of them for a car with no lane")
        check(r["same"], "the same seed has the same ones")

        for bell in (False, True):
            r = page.evaluate(PARKED, [STEP, bell])
            print(json.dumps(r))
            name = f"a parked car, {'the bell rung' if bell else 'no bell'}"
            if not r:
                check(False, f"{name}: no place for one ahead")
                continue
            check(r["from"] == "lane" and r["off"] < 2.5 and r["along"] > 0.9 and r["drawn"], f"{name}: stands {r['off']:.1f} m off the track's middle, along its lane, drawn")
            check(r["stood"] is not None and 0 < r["gap"] < 70 and r["v"] < 0.1, f"{name}: the autopilot stands {r['gap']:.1f} m behind it")
            lo, hi = (3.8, 4.3) if bell else (9.9, 24.2)
            check(r["back"] is not None and lo <= r["back"] <= hi, f"{name}: its driver drives off after {r['back']} s ({lo} to {hi})")
            check(r["heard"] == int(bell) and (r["said"] or not bell), f"{name}: heard {r['heard']} times, said: {r['said']}")
            check(r["asCar"] == 1 and r["car"] is not None and r["car"]["model"], f"{name}: it goes on as a car of the traffic: {r['car']}")
            check(r["on"] is not None and r["hits"] == 0, f"{name}: the tram went on after {r['on']} s, {r['hits']} collisions")

        for bell, crossing in ((False, False), (True, False), (False, True)):
            r = page.evaluate(WALKER, [STEP, bell, crossing])
            print(json.dumps(r))
            name = f"a {'jaywalker' if crossing else 'walker'}, {'the bell rung' if bell else 'no bell'}"
            if not r:
                check(False, f"{name}: no place for one ahead")
                continue
            check(r["from"] == "footway" and r["walk"] < (4 if crossing else 0.6) and abs(r["lat0"]) > 2.5 and r["drawn"] and not r["there"], f"{name}: waits on a footway {abs(r['lat0']):.1f} m from the track, drawn, in no one's way")
            if crossing:
                check(r["atCrossing"], f"{name}: at the crossing")
            check(r["waited"] is not None and 0 < r["d"] <= r["reach"] and r["dir"] == (1 if r["lat0"] < 0 else -1), f"{name}: sets off across with the tram {r['d']:.0f} m away")
            pace = 3.2 if bell else 1.3
            check(r["crossed"] is not None and r["onTrack"] and abs(r["pace"] - pace) < 0.05, f"{name}: crosses at {r['pace']:.2f} m/s ({pace}) in {r['crossed']} s")
            check(r["asWalker"] == int(r["far"]), f"{name}: goes on as a walker of the traffic ({r['asWalker']}, a footway there: {r['far']})")
            check(r["on"] is not None and r["hits"] == 0, f"{name}: the tram went on, {r['hits']} collisions")

        for bell in (False, True):
            r = page.evaluate(EDGE, [STEP, bell])
            print(json.dumps(r))
            # (outside the 2.5 m the autopilot stops for: nearer, a tram standing for them and they for it would stay so)
            check(bool(r) and r["held"] == 1 and 2.5 < r["least"] < 2.8 and r["passed"] == "walking" and r["over"] is not None and r["hits"] == 0,
                  f"a person too near a coming tram{', the bell rung,' if bell else ''} waits at the track's edge ({r and r['least']} m) and crosses once it has passed")

        for kind, points in (("parked", 300), ("pedestrian", 500)):
            r = page.evaluate(HIT, [STEP, kind])
            print(json.dumps(r))
            check(bool(r) and r["t"] is not None and r["points"] == points, f"{kind} driven into: {r and r['points']} points, the line game's {points}")
            check(bool(r) and r["v"] == 0 and 9 < r["hold"] <= 10 and r["once"] == 1 and not r["left"], f"{kind}: the tram held {r and r['hold']} s, once, and it is gone")
        text = page.evaluate("() => window.ride.obstacles.describe()")
        check(isinstance(text, str) and text.endswith("\n") and ("obstacles" in text or " in " in text), f"F8's line: {text.strip()}")
        browser.close()
    check(errors == [], f"page errors: {errors[:3]}")
    return fails


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)

    class Quiet(serve.NoCache):
        def log_message(self, *args):
            pass

    faulthandler.dump_traceback_later(1200, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        failed = main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    if failed:
        print("FAIL:", *failed, sep="\n  ")
        sys.exit(1)
    print("ok")
