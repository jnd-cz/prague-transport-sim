# SPDX-License-Identifier: AGPL-3.0-or-later
"""How a ride is counted and kept (#1652; src/rideGame.js, src/game.js, src/tram.js, src/crowdWalk.js,
src/passengers/consist.js, src/rideKeep.js): python -P -E tools/test_ride_books.py (its own server on a free port; no
data, no city: the games' own rules on a page of their own, for the city's ride and the line game alike).

- Continue: the number aboard kept is the number aboard after, two Continues on end, for a run begun at its first stop
  (nobody aboard) and at a later one (a load drawn), with one car and with two.
- The doors closed twice on the same people: 15 points a person, once, whether they were still walking to their door the
  first time or at it, and with the front door alone opened between (those of the second car walk over to it).
- The doors reversed on their way: neither the front door nor the others ever jump, each goes on from where it is at its
  own pace (2 s open, 3 s shut), nobody is let through a door under 80 % open, and an unbroken movement takes what it took.
- The tram held after hard braking (a collision): no comfort points during the hold, the braking's own as before.
- The ride kept (src/rideKeep.js): written means read back as it was written. A full storage, a write that does nothing, a
  read that fails and another tab's ride in its place are each told, and what Continue then has is said, in both languages."""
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

# a game of either page with what the doors, the crowd and the passengers read, a set of `cars` standing at a stop
SETUP = """
  const { Game } = await import('/src/game.js'), { RideGame } = await import('/src/rideGame.js');
  const { createConsist } = await import('/src/passengers/consist.js'), { CrowdWalk } = await import('/src/crowdWalk.js');
  const { platformOf } = await import('/src/platformRules.js'), { rng } = await import('/src/random.js');
  const { Tram, T3, COUPLING_GAP } = await import('/src/tram.js');
  const saloon = await (await fetch('/assets/passengers/t3-saloon.json')).json();
  const PAGES = { city: RideGame, line: Game }, H = 1 / 60;
  const game = (page, { cars = 2, waiting = 0, seed = 5 } = {}) => {
    const st = { i: 0, n: 0, trip: 0, target: 100, zone: [95, 105], departClock: null, waiting, ambient: 0, arrived: true, alight: 0, alightFrac: 0 };
    platformOf(st, null);
    const g = Object.assign(Object.create(PAGES[page].prototype), { run: true, scoring: true, clock: 0, score: 0, penalties: {}, log: [], messages: [],
      tram: { s: 100, v: 0, cars, length: cars * T3.length + (cars - 1) * COUPLING_GAP }, ride: { following: true },
      route: { at: (x) => ({ x, y: 0 }), offset: (x, y) => ({ x, y }) }, audio: { emit() {} },
      stops: [st], nextStop: 0, runStops: new Map([[0, st]]), runners: [], onFoot: [], obstacles: [],
      doorState: 'open', doorTimer: 0, frontOnly: false, frontAhead: false, saloon, seed });
    g.pax = createConsist(saloon, { cars, crush: T3.crushCapacity, rand: rng(seed) });
    g.crowdWalk = new CrowdWalk(g);
    return { g, st };
  };
  // (the doors' part of a step, as each page's update has it)
  const doors = (g, dt) => {
    if (g._updateDoors) { g._updateDoors(dt); return; }
    if (g.doorState === 'opening' || g.doorState === 'closing') {
      g.doorTimer -= dt;
      if (g.doorTimer <= 0) { g.doorState = g.doorState === 'opening' ? 'open' : 'closed'; g.frontAhead = false; }
    }
  };
"""

CONTINUED = "async () => {" + SETUP + """
  // the city's ride alone keeps its passengers; its rail and route stand still here
  const out = [];
  for (const cars of [1, 2]) for (const load of [0, 33 * cars]) {
    const { g } = game('city', { cars });
    Object.assign(g, { rail: { resume() {}, asked: 'dry' }, _mark: { score: 0, log: 0, penalties: {} }, derailed: false, sync() {} });
    g.tram.passengers = g.pax.load(load);
    const seen = [g.pax.aboard];
    let kept = JSON.parse(JSON.stringify(g.saved()));
    for (let i = 0; i < 2; i++) {
      const { g: n } = game('city', { cars });
      Object.assign(n, { rail: { resume() {}, asked: 'dry' }, _mark: { score: 0, log: 0, penalties: {} }, derailed: false, sync() {} });
      n.tram.passengers = n.pax.load(load); // (the run begun again draws its first load again: RideGame's constructor)
      n.restore(kept);
      seen.push(n.pax.aboard);
      if (n.tram.passengers !== n.pax.aboard || n.pax.check().length) seen.push('wrong');
      kept = JSON.parse(JSON.stringify(n.saved()));
    }
    out.push({ cars, load, seen });
  }
  return out;
}"""

CLOSED_ON = "async () => {" + SETUP + """
  const out = [];
  const step = (g, st, secs) => { for (let t = 0; t < secs; t += H) { g.clock += H; doors(g, H); const d = g._paxDoors(true); for (const x of g.pax.update(H, d.open, d.opening)) if (x.dir === 'in') st.waiting--; g.crowdWalk.step(H, st); } };
  for (const page of ['city', 'line']) {
    // closed as the crowd sets off to a single car's doors, opened again and closed once they stand at them
    { const { g, st } = game(page, { cars: 1, waiting: 7 });
      step(g, st, H);
      const walking = g.crowdWalk.coming(st).length;
      g.toggleDoors();
      const once = g.penalties.leftBehind || 0;
      step(g, st, 12);
      const at = g.pax.shutOn(0).length;
      g.toggleDoors(); step(g, st, 0.5); g.toggleDoors(); step(g, st, 4);
      out.push({ page, what: 'walking, then at the door', people: 7, first: walking, again: at, once, twice: g.penalties.leftBehind, waiting: st.waiting }); }
    // closed on those at the doors of both cars, then the front door alone: they walk to it, and it shuts on them
    { const { g, st } = game(page, { waiting: 7 });
      step(g, st, 0.3); g.doorState = 'closed'; step(g, st, 8);
      const at = g.pax.shutOn(0).length;
      g.toggleDoors(); step(g, st, 0.2); g.toggleDoors();
      const once = g.penalties.leftBehind || 0;
      step(g, st, 4); g.toggleFrontDoor(); step(g, st, 0.5);
      const over = g.pax.cars[0].c.actors.size;
      g.toggleFrontDoor(); step(g, st, 4);
      out.push({ page, what: 'at both cars, then the front door', people: 7, first: at, again: over, once, twice: g.penalties.leftBehind, waiting: st.waiting }); }
  }
  return out;
}"""

REVERSED = "async () => {" + SETUP + """
  // [the state begun in, then [key, s after it]...]: D all the doors, U the front one alone
  const WAYS = { 'D D at 0.6': ['closed', ['D', 0.6], ['D', 5]], 'D shut, D at 0.6': ['open', ['D', 0.6], ['D', 5]],
    'U, D at 1.8': ['closed', ['U', 1.8], ['D', 5]], 'U, D open': ['closed', ['U', 3], ['D', 5]], 'D shut, U at 0.3': ['open', ['D', 0.3], ['U', 5]],
    'U, U at 1, D at 0.5': ['closed', ['U', 1], ['U', 0.5], ['D', 5]], 'U, D at 1, D at 0.5': ['closed', ['U', 1], ['D', 0.5], ['D', 5]] };
  const rand = rng(1652);
  for (let i = 0; i < 300; i++) WAYS['drawn ' + i] = [rand() < 0.5 ? 'open' : 'closed', ...Array.from({ length: 8 }, () => [rand() < 0.6 ? 'D' : 'U', rand() * 2.5])];
  const out = [];
  for (const page of ['city', 'line']) {
    const worst = { jump: 0, at: null, fast: 0, through: 0, throughAt: null }, named = {};
    for (const [name, [state, ...keys]] of Object.entries(WAYS)) {
      const { g } = game(page);
      g.doorState = state;
      const now = () => [g.frontDoorOpenness, g.otherDoorsOpenness];
      let jump = 0;
      for (const [key, secs] of keys) {
        const was = now();
        if (key === 'D') g.toggleDoors(); else g.toggleFrontDoor();
        now().forEach((x, i) => { jump = Math.max(jump, Math.abs(x - was[i])); });
        for (let t = 0; t < secs; t += H) {
          const a = now();
          doors(g, H);
          const b = now(), d = g._paxDoors(true).open;
          b.forEach((x, i) => { worst.fast = Math.max(worst.fast, x - a[i] - H / 2, a[i] - x - H / 3); });
          if ((d === true && Math.min(...b) < 0.8 - 1e-9) || (Array.isArray(d) && b[0] < 0.8 - 1e-9)) { worst.through++; worst.throughAt ??= name; }
        }
      }
      if (!name.startsWith('drawn')) named[name] = +jump.toFixed(3);
      if (jump > worst.jump) { worst.jump = jump; worst.at = name; }
    }
    // how long each movement takes, whole and from part of the way
    const time = (state, before, key) => { const { g } = game(page); g.doorState = state; g.toggleDoors(); for (let t = 0; t < before - 1e-9; t += H) doors(g, H); if (key) g.toggleDoors(); let n = 0; while (g.doorState === 'opening' || g.doorState === 'closing') { doors(g, H); n++; } return +(n * H).toFixed(2); };
    out.push({ page, ...worst, named, times: { open: time('closed', 0), shut: time('open', 0), shutFrom30: time('closed', 0.6, true), openFrom80: time('open', 0.6, true) } });
  }
  return out;
}"""

HELD = "async () => {" + SETUP + """
  // driven off on the highest drive step for 6 s, then the brake (5: the highest step, 6: the emergency stop), and `after` s
  // on into a car: stopped at once and held 10 s (RideGame.collision). 25 aboard
  const drive = (brake, after) => {
    const { g } = game('city'), tram = g.tram = new Tram(1);
    Object.assign(tram, { passengers: 25 }); g.latAcc = 0;
    const step = () => { tram.update(H, {}); g._comfort(H); return g.penalties.comfort || 0; };
    tram.eq.setLever(5);
    let braking = 0;
    for (let i = 0; i < 360; i++) braking = step();
    const before = braking;
    tram.eq.setLever(-brake);
    for (let i = 0; i < Math.round(after / H); i++) braking = step();
    const jerk = Math.abs(tram.jerk), v = tram.v;
    g.collision('x');
    tram.forcedStop = true;
    let held = braking;
    for (let i = 0; i < 10 / H; i++) held = step();
    return { brake, after, v, jerk: +jerk.toFixed(2), braking: +(braking - before).toFixed(3), held: +(held - braking).toFixed(2) };
  };
  const out = [];
  for (const brake of [5, 6]) for (let i = 1; i <= 90; i++) out.push(drive(brake, i / 60));
  return out;
}"""

KEPT = """async () => {
  const { KEPT, writeRide, readRide, keptWord } = await import('/src/rideKeep.js'), { setLang } = await import('/src/i18n.js');
  const real = window.localStorage, P = Storage.prototype, set = P.setItem, get = P.getItem;
  const old = { id: 'mine', url: 'trip=1', clock: 36000 }, now = { id: 'mine', url: 'trip=1', clock: 36042.5 };
  const other = { id: 'theirs', url: 'trip=2', clock: 20000 };
  const cases = {
    good: {}, first: { before: null },
    full: { set() { throw new DOMException('full', 'QuotaExceededError'); } }, fullFirst: { before: null, set() { throw new DOMException('full', 'QuotaExceededError'); } },
    ignored: { set() {} }, unread: { get() { throw new DOMException('no', 'SecurityError'); } },
    turned: { rec: { clock: 35400 } }, again: { ids: ['next', 'mine'], set() { throw new DOMException('full', 'QuotaExceededError'); } },
    otherTab: { set(k, v) { set.call(this, k, v); set.call(this, k, JSON.stringify(other)); } },
  };
  const out = {};
  for (const [name, c] of Object.entries(cases)) {
    real.removeItem(KEPT);
    if (c.before !== null) set.call(real, KEPT, JSON.stringify(old));
    if (c.set) P.setItem = c.set;
    if (c.get) P.getItem = c.get;
    const rec = { ...now, ...c.rec }, ok = writeRide(rec), say = {};
    P.setItem = set;
    for (const l of ['cs', 'en']) { P.getItem = get; setLang(l); if (c.get) P.getItem = c.get; say[l] = keptWord(c.ids ?? ['mine'], ok ? rec : null, now.clock); }
    P.setItem = set; P.getItem = get;
    const k = readRide(); // (what Continue has after a reload)
    out[name] = { ok, say, next: k && [k.id, k.clock] };
  }
  real.removeItem(KEPT);
  return out;
}"""


# points of the first 1.5 s of braking from 28 km/h with 25 aboard, by its step (main e51bde9e)
BRAKING = {5: 0.66, 6: 10.49}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def judge(r):
    """{what: whether it holds} of the page's answers."""
    want = {}
    for c in r["continued"]:
        want[f"Continue twice, {c['cars']} car(s), begun with {c['load']} aboard: {c['seen']}"] = c["seen"] == [c["load"]] * 3
    for c in r["closed"]:
        want[f"{c['page']}: the doors closed twice on {c['people']} people ({c['what']}: {c['first']}, then {c['again']}): {c['once']} points, then {c['twice']}"] = (
            c["first"] > 0 and c["again"] > 0 and c["waiting"] == c["people"] and c["twice"] == 15 * c["people"])
    for d in r["reversed"]:
        want[f"{d['page']}: no door jumps as it is reversed: at most {d['jump']:.3f} ({d['at']}); {d['named']}"] = d["jump"] < 1e-6
        want[f"{d['page']}: none faster than its movement ({d['fast']:.4f} over)"] = d["fast"] < 1e-6
        want[f"{d['page']}: nobody let through a door under 80 % open ({d['through']} steps, {d['throughAt']})"] = d["through"] == 0
        t = d["times"]
        want[f"{d['page']}: whole movements 2 s and 3 s, a reversed one its share: {t}"] = (
            abs(t["open"] - 2) < 0.05 and abs(t["shut"] - 3) < 0.05 and abs(t["shutFrom30"] - 0.9) < 0.05 and abs(t["openFrom80"] - 0.4) < 0.05)
    h = r["held"]
    worst = max(h, key=lambda x: x["held"])
    cost = [x["held"] for x in h if x["held"] > 0]
    want[f"held after hard braking: no comfort points in the 10 s, whichever of {len(h)} moments the hold began at: {len(cost)} of them cost some, "
         f"{sorted(cost)[len(cost) // 2] if cost else 0} at the median, at most {worst['held']} (a jerk of {worst['jerk']} left, {worst['after']:.2f} s after step {worst['brake']})"] = not cost
    # (measured on main e51bde9e: what the braking itself costs in its first 1.5 s stays)
    last = {x["brake"]: x["braking"] for x in h}
    want[f"the braking itself costs what it did: {last}"] = all(abs(last[k] - v) < 0.01 for k, v in BRAKING.items())
    k = r["kept"]
    if k is None:
        want["the ride kept: src/rideKeep.js"] = False
        return want
    said = {"good": ("jízda je uložená", "your ride is kept"), "earlier": ("od 10:00", "from 10:00"), "none": ("není uložená", "not saved"),
            "turn": ("od 09:50, z místa před", "from 09:50, before the wrong turn")}
    for name, ok, words, nxt in (("good", True, "good", ["mine", 36042.5]), ("first", True, "good", ["mine", 36042.5]),
                                 ("full", False, "earlier", ["mine", 36000]), ("fullFirst", False, "none", None), ("ignored", False, "earlier", ["mine", 36000]),
                                 ("unread", False, "none", ["mine", 36042.5]),
                                 ("turned", True, "turn", ["mine", 35400]), ("again", False, "earlier", ["mine", 36000]), ("otherTab", False, "none", ["theirs", 20000])):
        c = k[name]
        right = all(w in c["say"][lang].lower() and (words in ("good", "turn") or said["good"][i] not in c["say"][lang].lower())
                    for i, (lang, w) in enumerate(zip(("cs", "en"), said[words])))
        want[f"kept, {name}: {c['ok']}, {c['say']['en']!r}, Continue has {c['next']}"] = c["ok"] is ok and right and c["next"] == nxt
    return want


def main():
    faulthandler.dump_traceback_later(300, exit=True)  # (page.evaluate has no time limit of its own)
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base, errors, r = f"http://127.0.0.1:{server.server_port}", [], {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route(base + "/__books.html", lambda q: q.fulfill(content_type="text/html", body="<!doctype html><html><head></head><body></body></html>"))
            page.goto(base + "/__books.html")
            for name, js in (("continued", CONTINUED), ("closed", CLOSED_ON), ("reversed", REVERSED), ("held", HELD)):
                r[name] = page.evaluate(js)
            r["kept"] = page.evaluate(KEPT) if os.path.exists(os.path.join(ROOT, "src", "rideKeep.js")) else None
            browser.close()
    finally:
        server.shutdown()
        faulthandler.cancel_dump_traceback_later()
    want = judge(r)
    want[f"no page errors {errors[:3]}"] = not errors
    for k, ok in want.items():
        print(("ok   " if ok else "FAIL ") + k.encode("ascii", "replace").decode())
    fails = [k for k, ok in want.items() if not ok]
    print("a ride's books:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    if "--json" in sys.argv:  # (the page's part alone, for a look at the numbers)
        print(json.dumps({"continued": CONTINUED, "closed": CLOSED_ON, "reversed": REVERSED, "held": HELD, "kept": KEPT}))
        sys.exit(0)
    sys.exit(main())
