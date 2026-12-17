# SPDX-License-Identifier: AGPL-3.0-or-later
"""A check's drive watched on the city's page (#1193, tools/bench/city_run.js replayTo `watch`): python -P -E
tools/test_city_watch.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles, lanes, heads,
junctions and the day's timetable). The user wants to see in the game what a seed's check saw (2026-12-15): the page
drives the run as the check does (1/30 s steps, the autopilot, the network feed synced every 600 of them) and, past S,
draws each frame at a pace to look at. Line 17's checked trip (tools/bench/city_run.js open, `city17`), seed 1, cars and
walkers at Low:
- watched: `&at=S&watch=P`, the drive driven past S, drawn, to a whole second of the game's clock a couple of minutes on;
- the check's way: `&at=HH:MM:SS` of that second, the drive driven flat out, nothing drawn.
The two stand alike there: our tram, every car (lane, place, speed), every walker, every timetable tram near. Then the
watched page drew frames past S, and its syncs were the drive's (one a chunk)."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

TRIP, DAY, SEED = "17_39383_261007", "2026-10-21", 1  # (the city17 check's trip and day, #1308)
S, SECS, PACE = 1500, 120, 12  # m along the run to begin watching; the game's s watched; times the game's pace

# Count frames from startup. After replayTo hands over, even a paused frame can start
# a normal feed sync. Save the drive's count before that first frame draws (#1308).
COUNT = r"""
window._frames = 0;
const _raf = window.requestAnimationFrame.bind(window);
window.requestAnimationFrame = (f) => _raf((t) => {
  window._frames++;
  if (window._replaySyncs == null && window.ride?.game?.paused && !window.headless && /^Replay: s \d+, [\d:]+$/.test(document.title))
    window._replaySyncs = window.ride.traffic.feed.counts.syncs;
  f(t);
});
"""

# the state at the drive's end, once handed over (paused, the inspector on)
STATE = """async () => {
  const wait = async (f, n = 3000) => { for (let i = 0; i < n && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  if (!await wait(() => window._replaySyncs != null)) throw new Error('Replay did not hand over to the paused view');
  const A = window.ride, G = A.game, T = A.traffic.traffic, r3 = (v) => Math.round((v ?? 0) * 1000) / 1000;
  return {
    title: document.title, clock: r3(G.clock), frames: window._frames, syncs: window._replaySyncs, afterDraw: A.traffic.feed.counts.syncs,
    tram: [r3(A.ride.s), r3(A.tram.v)],
    cars: T.cars.filter((c) => c.active).map((c) => [c.id, c.lane?.id ?? null, c.conn ? 'conn' : 'lane', r3(c.s), r3(c.vNow)]).sort((a, b) => a[0] - b[0]),
    walkers: (T.slots || []).map((w, i) => (w && w.x !== undefined ? [i, r3(w.x), r3(w.y)] : null)).filter(Boolean),
    trams: [...(A.trams?.near || [])].map(([v, m]) => [v.id ?? v.run ?? null, r3(m.place.s)]).sort((a, b) => String(a[0]).localeCompare(String(b[0]))),
  };
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def clock_of(t):
    t = int(t)
    return f"{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}"


def first_apart(a, b):
    for k in ("tram", "cars", "walkers", "trams"):
        if a[k] != b[k]:
            if isinstance(a[k], list) and a[k] and isinstance(a[k][0], list):
                da, db = {json.dumps(x) for x in a[k]}, {json.dumps(x) for x in b[k]}
                return f"{k}: {len(a[k])} against {len(b[k])}; watched only {sorted(da - db)[:3]}, check only {sorted(db - da)[:3]}"
            return f"{k}: {a[k]} against {b[k]}"
    return None


def main():
    faulthandler.dump_traceback_later(900, exit=True)
    for f in ("tiles.json", "tram.gtfs.zip", "city.lanes.json", "city.roads.json", "city.heads.json", "city.junctions.json"):
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/?line=city&radio=0&trip={TRIP}&day={DAY}&seed={SEED}&traffic=low"
    fails = []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            out = {}
            for name in ("watched", "check"):
                page = browser.new_context(viewport={"width": 960, "height": 600}).new_page()
                page.set_default_timeout(600000)
                errors = []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                page.add_init_script(COUNT)
                if name == "watched":
                    page.goto(f"{base}&at={S}&watch={PACE}", timeout=120000)
                    # (its end: a whole second of the game's clock SECS s past where watching began)
                    page.wait_for_function("() => window.watchedRun && window.watchedRun.watching", timeout=600000, polling=50)
                    end = page.evaluate("""(secs) => { const G = window.ride.game, t = Math.ceil(G.clock) + secs;
                      window.watchedRun.stop = () => G.clock >= t; return { t, s: window.ride.ride.s - window.ride.ride.line.s0, frames: window._frames }; }""", SECS)
                else:
                    page.goto(f"{base}&at={clock_of(end['t'])}", timeout=120000)
                st = page.evaluate(STATE)
                st["errors"] = errors
                out[name] = st
                page.context.close()
            browser.close()

        w, c = out["watched"], out["check"]
        for k, v in out.items():
            print(k, json.dumps({"title": v["title"], "clock": v["clock"], "frames": v["frames"], "syncs": v["syncs"], "afterDraw": v["afterDraw"], "tram": v["tram"],
                                 "cars": len(v["cars"]), "walkers": len(v["walkers"]), "trams": len(v["trams"]), "errors": v["errors"][:3]}))
        print("watching from", json.dumps(end))

        def check(ok, what):
            if not ok:
                fails.append(what)
        check(not w["errors"] and not c["errors"], f"page errors: {w['errors'][:2]} {c['errors'][:2]}")
        check(w["clock"] == c["clock"] and w["clock"] >= end["t"], f"the drives ended at {w['clock']} and {c['clock']}, not at {end['t']}")
        check(len(w["cars"]) >= 5 and len(w["walkers"]) >= 5, f"too few to compare: {len(w['cars'])} cars, {len(w['walkers'])} walkers")
        apart = first_apart(w, c)
        check(apart is None, f"the watched drive and the check's apart at {clock_of(end['t'])}: {apart}")
        # (drawn while watched: the page's frames at the pace, a frame each game's 1/PACE s at the least)
        drawn = w["frames"] - end["frames"]
        check(drawn >= SECS / PACE * 20, f"{drawn} frames drawn over {SECS} s of the game watched at {PACE}x")
        # (the check's syncs: one before each chunk of 600 steps, the same on both pages)
        check(w["syncs"] == c["syncs"] > 0, f"syncs {w['syncs']} watched, {c['syncs']} the check's")
    finally:
        server.shutdown()
    if fails:
        print("FAIL:", *fails, sep="\n  ")
        return 1
    print("OK: the watched drive stood as the check's at", clock_of(end["t"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
