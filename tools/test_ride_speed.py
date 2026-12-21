# SPDX-License-Identifier: AGPL-3.0-or-later
"""The speed rules on the city's page (src/rideGame.js _speedRules, #1257): python -P -E tools/test_ride_speed.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles and data/city.limits.json). The free ride
from test_free_ride's place is driven by the tram's own steps at a held speed through the first switch's restriction
ahead (15 km/h): at 30 km/h it says the speeding and derails after DERAIL.secs (src/speedRules.js: over 1.7 times
the 15), with the crash's sound, no points off the run, and the tram stands with the drive lever on, the end screen
over it (#1261: Back on the rails; the ride is not finished); at 24 km/h it says the speeding and drives on past the
restriction. A curve's derailment ends where the curve does (#1475): the turn into Myslíkova is driven at the limit under
the tram and gathers speed past it to 45 km/h without derailing, and held at 40 km/h it derails in the turn; and along every
route of data/city.routes.json a tram of one car and of two, at the limit under it and 3 km/h over, derails nowhere
(src/speedRules.js derailRisk with the ride's own radius, worked out along the route, not driven)."""
import faulthandler
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_free_ride import AT, Quiet  # noqa: E402

# the ride driven at `kmh` from where it starts to 40 m past the first trackwork restriction ahead
DRIVE = """async (kmh) => {
  const A = window.ride, R = A.ride, T = A.tram, G = A.game;
  const { t } = await import('/src/i18n.js');
  const { DERAIL } = await import('/src/speedRules.js');
  A.paused = true;
  const lim = G.lists?.lim;
  if (!lim) return { error: 'no limits on the ride' };
  let sw = null;
  for (let s = Math.ceil(R.s) + 30; s < R.route.length - 60 && sw === null; s += 1) if (lim.restriction(s) <= DERAIL.upTo) sw = s;
  if (sw === null) return { error: 'no trackwork restriction ahead' };
  const out = { kmh, restriction: lim.restriction(sw), at: sw - R.s, DERAIL };
  A.audio.trace = [];
  const heard = 0, target = kmh / 3.6, said = [], say = G.msg.bind(G);
  G.msg = (text, ...rest) => { said.push(text); return say(text, ...rest); }; // (the messages fade: each as said)
  let most = 0;
  for (let i = 0; i < 20000 && R.s < sw + 40 && !G.derailed; i++) {
    T.eq.setLever(T.v < target - 0.15 ? 5 : T.v > target + 0.15 ? -3 : 0);
    A.step(0.05);
    if (R.s > sw - 30) most = Math.max(most, T.kmh);
  }
  out.most = most;
  out.derailed = G.derailed;
  out.finished = G.finished;
  out.results = !document.getElementById('results').classList.contains('hidden');
  out.past = R.s - sw;
  out.score = G.score;
  out.speeding = said.filter((x) => x.startsWith(t('msg.speeding', { v: 0 }).split('0')[0])).length;
  out.derailMsg = said.some((x) => x.startsWith(t('msg.derailed')));
  out.crash = A.audio.trace.slice(heard).filter((x) => x.e === 'crash').length;
  // (held: the drive lever on, it stands)
  out.before = T.v;
  if (!G.derailed) return out;
  T.eq.setLever(5);
  A.step(0.05, 60);
  out.after = T.v;
  return out;
}"""

# the embankment's track towards Jiráskovo náměstí's turn into Myslíkova, 60 m before the turn's edge begins
TURN = (-667.1, -1116.5)
# the turn driven to 110 m past where its tightest metre is met: `held` km/h all the way, or (0) at the limits, up to 45
CORNER = """async (held) => {
  const A = window.ride, R = A.ride, T = A.tram, G = A.game;
  A.paused = true;
  if (!G.lists?.lim) return { error: 'no limits on the ride' };
  const find = () => { let x = null; for (let s = Math.ceil(R.s) + 10; s < R.s + 130; s += 1) if (R.radiusOf(s) < (x?.r ?? 30)) x = { s, r: R.radiusOf(s) }; return x; };
  // (the switch before it thrown to the turn, where it lies straight on)
  let turn = find();
  for (let k = 0, n = R.nextSwitch(130)?.paths.length ?? 0; k < n && !turn; k++) { R.throwNext(k, 130); A.step(0.05, 100); turn = find(); } // (5 s for the switch to move)
  if (!turn) return { error: 'no turn under R 30 m within 130 m' };
  const out = { held, radius: turn.r, length: T.length, most: 0 };
  for (let i = 0; i < 20000 && R.s < turn.s + 110 && !G.derailed; i++) {
    const nx = G.nextLimitChange(), lim = Math.min(45, G.currentLimit) / 3.6;
    const ok = held ? held / 3.6 : nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
    T.eq.setLever(T.v > ok + 0.1 ? -5 : T.v < ok - 0.3 ? 5 : 0);
    // (held over the limits: the switch's own derailment set aside, the curve's alone judged)
    if (held) G.lists.lim.restriction = () => 99;
    A.step(0.05);
    out.most = Math.max(out.most, T.kmh);
  }
  out.derailed = G.derailed;
  out.past = R.s - turn.s;
  return out;
}"""

# every route: the fastest a tram may go at the limit under it and `over` km/h more (gathering at UP m/s², braking at DOWN
# for the lower ones), and where the rule derails it
EVERY = """async ([lengths, overs]) => {
  const UP = 1.2, DOWN = 1.0;
  const { FreeRide } = await import('/src/freeRide.js');
  const { limitsAlong } = await import('/src/edgeLimits.js');
  const { derailRisk, DERAIL } = await import('/src/speedRules.js');
  const R0 = window.ride.ride, g = R0.graph;
  const j = async (n) => (await fetch(`/data/city.${n}.json`)).json();
  const [{ routes }, file, drive] = await Promise.all(['routes', 'limits', 'drive'].map(j));
  R0.place._release(true); // (the page's tram holds no switch for these rides)
  R0.place.unlock();
  const out = { routes: 0, km: 0, canted: R0.leans.size, ends: 0, bent: [], faults: [], unmade: [] };
  for (const rec of routes) {
    if (rec.status !== 'covered') continue;
    let R;
    try { R = new FreeRide(g, [], 1, null, lengths[0], drive, rec); } catch (e) { out.unmade.push([rec.shape, e.message]); continue; }
    R.leans = R0.leans;
    R.place._release(true);
    R.place.unlock();
    out.routes++;
    // (a track that ends: straight there, not a half turn over no length)
    if (R.ended) { out.ends++; const r = R.radiusOf(R.route.length); if (r < 1e6) out.bent.push([rec.shape, r]); }
    // (the timetable's route alone, from its first metre to its last)
    const a = Math.ceil(R.line.s0), n = Math.floor(R.line.s1) - a + 1, lim = limitsAlong(file, R.route.pieces, R.route.length);
    out.km += n / 1000;
    // (read once a metre, as the rule samples it from the front back)
    const at = new Float64Array(n), rad = new Float64Array(n), cant = new Float64Array(n);
    for (let i = 0; i < n; i++) { at[i] = lim.at(a + i); rad[i] = R.radiusOf(a + i); cant[i] = R.cantAt(a + i); }
    const m = (s) => Math.max(0, Math.min(n - 1, Math.round(s))), curves = { radiusAt: (s) => rad[m(s)], cantAt: (s) => cant[m(s)] };
    const limits = { restriction: (s) => lim.restriction(a + Math.max(0, s)) };
    for (const length of lengths) for (const over of overs) {
      const v = new Float64Array(n);
      for (let i = 0; i < n; i++) {
        let u = Infinity;
        for (let k = Math.max(0, Math.floor(i - length)); k <= i; k++) u = Math.min(u, at[k]);
        v[i] = Math.min((u + over) / 3.6, i ? Math.sqrt(v[i - 1] ** 2 + 2 * UP) : 0);
      }
      for (let i = n - 2; i >= 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * DOWN));
      for (let i = 1, t = 0; i < n; i++) {
        const u = Math.max(v[i], 0.5), why = derailRisk(curves, limits, i, length, u);
        t = why ? t + 1 / u : 0;
        if (t < DERAIL.secs) continue;
        out.faults.push({ route: rec.route, shape: rec.shape, s: i, edge: R.route.placeAt(a + i)?.edge, kmh: +(u * 3.6).toFixed(1), why, length, over });
        t = -1e9; // (once a route)
      }
    }
  }
  out.km = Math.round(out.km);
  return out;
}"""


def main():
    faulthandler.dump_traceback_later(600, exit=True)
    for f in ("tiles.json", "city.limits.json", "city.routes.json", "city.drive.json"):
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails, runs = [], {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 900, "height": 600}).new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            for kmh in (30, 24):
                page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&at={AT[0]},{AT[1]}&trams=0", timeout=120000)
                page.wait_for_function("() => window.ride", timeout=120000)
                runs[kmh] = page.evaluate(DRIVE, kmh)
            corner = {}
            for held in (0, 40):
                page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&at={TURN[0]},{TURN[1]}&trams=0", timeout=120000)
                page.wait_for_function("() => window.ride", timeout=120000)
                corner[held] = page.evaluate(CORNER, held)
            every = page.evaluate(EVERY, [[15.2, 30.9], [0, 3]])
            browser.close()
    finally:
        server.shutdown()

    def check(ok, what):
        if not ok:
            fails.append(what)

    for kmh, r in runs.items():
        print(f"{kmh} km/h: {r}")
        check("error" not in r, f"{kmh} km/h: {r.get('error')}")
    fast, slow = runs.get(30, {}), runs.get(24, {})
    if "error" not in fast:
        check(fast["restriction"] <= 15 and fast["most"] > 1.7 * fast["restriction"], f"30 km/h: {fast['most']:.1f} km/h over the {fast['restriction']} restriction")
        check(fast["derailed"] and not fast["finished"] and fast["results"] and fast["derailMsg"],
              f"30 km/h: derailed {fast['derailed']}, its message {fast['derailMsg']}, the end screen {fast['results']}")
        check(fast["past"] < 15, f"30 km/h: derailed {fast['past']:.1f} m past the restriction's start (a second at 8 m/s)")
        check(fast["crash"] == 1, f"30 km/h: {fast['crash']} crashes heard")
        check(fast["speeding"] >= 1, f"30 km/h: the speeding said {fast['speeding']} times")
        check(fast["score"] == 0, f"30 km/h: {fast['score']} points off the run")
        check(fast["after"] == 0, f"30 km/h: the derailed tram moves at {fast['after']} m/s")
    if "error" not in slow:
        check(slow["most"] > slow["restriction"] + 3, f"24 km/h: {slow['most']:.1f} km/h over the {slow['restriction']} restriction")
        check(not slow["derailed"] and not slow["finished"] and slow["past"] >= 40, f"24 km/h: derailed {slow['derailed']}, {slow['past']:.1f} m past")
        check(slow["speeding"] >= 1, f"24 km/h: the speeding said {slow['speeding']} times")
        check(slow["before"] > 6, f"24 km/h: {slow['before']:.2f} m/s 40 m past the restriction")
    for held, r in corner.items():
        print(f"the turn into Myslíkova, {f'{held} km/h' if held else 'at the limits'}: {r}")
        check("error" not in r, f"the turn, {held}: {r.get('error')}")
    kept, over = corner.get(0, {}), corner.get(40, {})
    if "error" not in kept:
        check(not kept["derailed"] and kept["past"] >= 109 and kept["most"] > 40, f"at the limits through the turn and on to 45 km/h: {kept}")
    if "error" not in over:
        check(over["derailed"] and over["past"] < 25, f"40 km/h held into the turn derails in it: {over}")
    print(f"every route: {every['routes']} routes, {every['km']} km, {len(every['faults'])} derailments within 3 km/h of the limit")
    check(every["routes"] >= 100 and not every["unmade"], f"{every['routes']} routes read, not made: {every['unmade'][:5]}")
    check(every["ends"] > 0 and not every["bent"], f"{every['ends']} routes to a track's end, a curve read there: {every['bent'][:5]}")
    check(every["canted"] > 0, "no cant on the ride's edges")
    check(not every["faults"], f"a tram within 3 km/h of the limit derails: {every['faults'][:6]} ({len(every['faults'])})")
    check(not errors, f"page errors: {errors}")
    for f in fails:
        print("FAIL", f)
    print("ok" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
