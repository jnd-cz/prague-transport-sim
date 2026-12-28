# SPDX-License-Identifier: AGPL-3.0-or-later
"""A recorded drive on the city's page replays to the same state (#37 stage 2; src/cityStep.js tape, replay):
python -P -E tools/test_city_replay.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

A run of the pinned feed's first day (test_run_end's pick), seed 1, with the timetable's trams and the cars and walkers
at Low, is driven by the player's own keys: the keys go to the window as a player's do and the time comes in uneven
frames (src/cityStep.js advance, as the page's frame calls it). It begins minutes before its departure: the wait is
skipped, given back, and skipped again to its end (longer steps, the autopilot on and off). Then the bell, the doors,
sand, the lever held and let go, a brake step, a switch thrown, a pause, the autopilot on, and a control that takes over
from it. Its tape (each command with the step it came before) goes through JSON, as a file would, to a fresh page with the same run
and seed, where the steps are made without keys or frames. At each look (every 400 steps) and at the end both are in the
same state: our tram, its equipment, the points, the messages, the timetable's trams, the controllers, the cars and
walkers, the obstacles. A tape with one command left out ends elsewhere."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
from test_run_end import NEEDS, PICK, ROOT, Quiet  # noqa: E402

LOOK = 400  # steps between two looks: the network's tiles are settled there, as tools/bench/city_run.js does

SETUP = """async ([url]) => {
  window.headless = true;
  window.runSeed = 1;
  window.tape = true;
  if (!await window.cityPage.begin(url)) throw Error('the run did not start');
  const A = window.ride, F = A.traffic?.feed;
  A.paused = true;
  if (!A.game.onRun || !A.trams || !F) throw Error('missing run, timetable trams or cars');
  F.auto = false;
  window.settled = async () => { const [x, y] = A.traffic.traffic.focus(); await F.sync(x, y); };
  window.state = () => {
    const G = A.game, T = A.tram, q = T.eq, X = A.traffic.traffic;
    return JSON.stringify([A.core.ticks, A.time, G.clock, A.ride.s, A.ride.place.edge, T.v, T.a, T.current, q.lever, q.pedal, q.direction, G.doorState, G.score, G.penalties, G.log,
      G.messages, G.paused, G.autopilot, !!A.pilot, !!A.fast, T.passengers, G.signals.map((x) => x.state), A.ride.nextSwitch(400)?.set ?? null,
      [...A.trams.near.values()].map((n) => [n.place.s, n.v]), [...(A.junctions?.ctl.values() ?? [])].map((c) => [c.J.clock, [...c.J.groups.keys()].map((i) => c.J.open(c.J.groups[i].id))]),
      X.cars.map((c) => [c.s, c.v]), X.walkers.map((w) => [w.x, w.y]), G.hazards.counts, G.obstacles.map((o) => [o.type, o.s, o.lat, o.state])]);
  };
  await window.settled();
}"""

# the keys by the step they are pressed or let go at: [step, 'down' | 'up', key, code, shift]
GO = 3700  # (the wait of 180 to 240 s skipped by then, to a minute before the departure)
KEYS = [
    [20, "down", "t", "KeyT"], [500, "down", "n", "KeyN"], [560, "down", "t", "KeyT"],
    *[[GO + k, *key] for k, *key in [
        [30, "down", "b", "KeyB"], [32, "up", "b", "KeyB"], [60, "down", "d", "KeyD"], [62, "up", "d", "KeyD"],
        [240, "down", "a", "KeyA"], [300, "down", "w", "KeyW"], [420, "up", "w", "KeyW"], [430, "down", "3", "Digit3"], [700, "up", "a", "KeyA"],
        [900, "down", "Tab", "Tab"], [1100, "down", "s", "KeyS"], [1200, "up", "s", "KeyS"], [1300, "down", "2", "Digit2", True],
        [1500, "down", "p", "KeyP"], [1500, "down", "p", "KeyP"], [1700, "down", "o", "KeyO"], [3300, "down", "n", "KeyN"],
        [3400, "down", "4", "Digit4", True], [3600, "down", "o", "KeyO"]]],
]
END = GO + 4300

DRIVE = """async ([keys, ticks, look]) => {
  const C = window.ride.core, looks = [window.state()];
  const press = ([, way, key, code, shiftKey = false]) => window.dispatchEvent(new KeyboardEvent('key' + way, { key, code, shiftKey, bubbles: true }));
  let i = 0, n = 0, skipped = false;
  while (C.ticks < ticks) {
    const was = Math.floor(C.ticks / look);
    skipped ||= !!window.ride.fast;
    C.advance([0.017, 0.034, 0.009, 0.05, 0.0166][n++ % 5]); // (uneven frames, none or several steps each)
    C.settle();
    for (; i < keys.length && keys[i][0] <= C.ticks; i++) press(keys[i]); // (before the look: the replay's holds those of its step too)
    if (Math.floor(C.ticks / look) !== was) { looks.push(window.state()); await window.settled(); }
  }
  looks.push(window.state());
  return { looks, tape: JSON.stringify(C.tape), cut: C.tapeCut, skipped };
}"""

# the trip's departure (s of its day): begun without the others, once, to read it
DEPARTS = """async ([url]) => { await window.cityPage.begin(url.replace('trams=1', 'trams=0').replace('traffic=low', 'traffic=off')); return window.ride.opened.run.dep; }"""


def time_before(dep):
    m = int(dep // 60) - 3
    return f"&time={m // 60}:{m % 60:02}"


REPLAY = """async ([tape, at]) => {
  const play = window.ride.core.replay(JSON.parse(tape)), looks = [window.state()];
  for (const k of at) { play(k); looks.push(window.state()); await window.settled(); }
  return looks;
}"""


def main_test(base):
    errors = []
    with sync_playwright() as p:
        browser = gpu.launch(p)[0]

        def page_with(url=None):
            page = browser.new_page(viewport={"width": 640, "height": 400}, locale="en-US")
            page.set_default_timeout(300000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script("window.headless = true; window.headlessDraw = false;")
            page.goto(f"{base}/index.html?line=city&trams=0&traffic=off")
            page.wait_for_function("() => window.cityPage?.ride")
            if url:
                page.evaluate(SETUP, [url])
            return page

        page = page_with()
        pick = page.evaluate(PICK)
        url = f"?trams=1&traffic=low&obstacles=normal&temp=autumn&weather=dry&radio=0&controls=arcade&day={pick['date']}&trip={pick['first']}&stop=0"
        dep = page.evaluate(DEPARTS, [url])
        page.close()
        url += time_before(dep)
        page = page_with(url)
        got = page.evaluate(DRIVE, [KEYS, END, LOOK])
        page.close()
        tape, at = json.loads(got["tape"]), [json.loads(s)[0] for s in got["looks"][1:]]
        names = [e["c"] for e in tape if "c" in e]
        print(f"{at[-1]} steps, {len(tape)} entries on the tape ({len(got['tape'])} bytes): {sorted(set(names))}")
        assert not got["cut"] and got["skipped"] and {"press", "release", "throw", "skip", "unskip", "mode", "pad"} <= set(names), names
        assert ["done"] in [e["a"] for e in tape if e.get("c") == "unskip"] and len([e for e in tape if "h" in e]) >= 5, tape
        ks = [e["k"] for e in tape]
        assert ks == sorted(ks), ks

        page = page_with(url)
        again = page.evaluate(REPLAY, [got["tape"], at])
        page.close()
        for i, (a, b) in enumerate(zip(got["looks"], again, strict=True)):
            assert a == b, f"look {i}: the first difference " + str(next((x, y) for x, y in zip(json.loads(a), json.loads(b)) if x != y))[:600]
        print(f"{len(again)} looks equal")

        # (the check sees a difference: the same tape without the autopilot's second start)
        k = max(i for i, e in enumerate(tape) if e.get("c") == "press" and e["a"][0].get("act") == "autopilot")
        page = page_with(url)
        other = page.evaluate(REPLAY, [json.dumps(tape[:k] + tape[k + 1:]), at])
        assert other[-1] != got["looks"][-1]
        browser.close()
    assert errors == [], errors


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(900, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("ok")
