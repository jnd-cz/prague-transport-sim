# SPDX-License-Identifier: AGPL-3.0-or-later
"""The speed rules on the city's page (src/rideGame.js _speedRules, #1257): python -P -E tools/test_ride_speed.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles and data/city.limits.json). The free ride
from test_free_ride's place is driven by the tram's own steps at a held speed through the first switch's restriction
ahead (15 km/h): at 30 km/h it says the speeding and derails after DERAIL.secs (src/speedRules.js: over 1.7 times
the 15), with the crash's sound, no points off the run, and the tram stands with the drive lever on, the end screen
over it (#1261: Back on the rails; the ride is not finished); at 24 km/h it says the speeding and drives on past the
restriction."""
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


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    for f in ("tiles.json", "city.limits.json"):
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
    check(not errors, f"page errors: {errors}")
    for f in fails:
        print("FAIL", f)
    print("ok" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
