# SPDX-License-Identifier: AGPL-3.0-or-later
"""The facing switches' lamps on the city's page (#1252; src/cityLamps.js, src/cityDrive.js):
python -P -E tools/test_city_lamps.py [--shots DIR] [--audit FILE] [--placement FILE]
(tools/serve.py's handler on a free port; skipped without data/tiles.json or data/city.placement.json).

The ride stands 70 m before a facing switch by Palackého náměstí (a corner of two switches, three ways out): every
lamp within reach of the tram is drawn and none far off; the switch's lamp shows the leg it lies in, and another once
the switch is thrown (Tab, the contacts' mode), after the middle dot for half a second; it blinks from the front 20 m
before the switch, where the radio's receiver locks it, until the rear has left the frog (#1254); its number
(data/city.placement.json `number`) on a plate under it. `--shots DIR`: the cab's view before and after the throw, 25 m
before the switch. On the radio (`radio=1`) the switch key picks the corner's next way without throwing it, the
minimap drawing it, and the radio sends it at the receiver (src/rideGame.js _choose, _radio).

For every covered route compare the head with the one facing switch from its approach to 30 m past the conflict.
--audit FILE writes the differing approaches for review. A head can describe a turn beyond the fork. Only independently
confirmed aspects are assertions (Olšanské náměstí, #1399, and both legs from Biskupcova, #1415).
--placement FILE tests a locally built placement with the reviewed directions before publication.

At Újezd (switch:1312, a branch the maintainer answered to show left and right with no straight, data/truth.json
switchLamps) the ride's switch chip and Tab name the switch's two ways as its lamp shows them (src/freeRide.js
nextSwitch, `lampShows`): left and right, none straight; where the page's data predates the answer, the test gives the
switch the answer itself. Two trams' places there (src/switchRadio.js, #1254): the first asks for the switch at its
receiver and holds it, standing at the tip while it moves; a second stands before the receiver until the first's
rear has left the frog."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (50.0716 N 14.4140 E: 70 m before the corner at Palackého náměstí, Na Moráni towards Zborovská)
AT = (-740.7, -1607.9)
NEAR, AWAY = 200, 240  # src/cityLamps.js
# (Újezd, 70 m before switch:1312 along its way in: dir -1)
UJEZD, UJEZD_TRUNK = (-1189.4, -526.8), 1312
BISKUPCOVA, BISKUPCOVA_TRUNK = (3386.18, -321.66), 3438  # 70 m before interlaced switch 626

LAMPS = """async ([NEAR, AWAY]) => {
  const A = window.ride, R = A.ride, L = A.switchLamps;
  A.paused = true;
  const frames = async (n = 3) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); await new Promise((ok) => setTimeout(ok, 80)); };
  A.step(0.05, 12); // (twice half a second of the game's clock: the lamps looked for)
  const here = () => { const p = R.at(R.s); return [p[0], p[1]]; };
  const near = () => { const [x, y] = here(); return L.recs.filter((r) => Math.hypot(r.x - x, r.y - y) <= NEAR).length; };
  const far = () => { const [x, y] = here(); return L.list().filter((l) => Math.hypot(l.x - x, l.y - y) > AWAY + 3).length; };
  const n = R.nextSwitch(400);
  const out = { recs: L.recs.length, drawn: L.list().length, near: near(), far: far(), next: n && { dist: n.dist, corner: n.corner, names: n.paths.map((p) => p.name) } };
  if (!n) return out;
  const lamp = () => L.list().find((l) => l.trunk === n.sw.trunk);
  // (the leg the switch lies in, named as the ride names its legs: the path through it, or its own leg's)
  const name = () => { const m = R.nextSwitch(400), single = m.paths.find((p) => p.steps[0][1] === m.sw.set && p.steps.length === 1);
    return single ? single.name : null; };
  out.before = { lamp: lamp(), single: name(), set: n.sw.set };
  // (its number on a plate under it, where the placement has one)
  const rec = L.recs.find((q) => q.rec.trunk === n.sw.trunk)?.rec, drawn = rec && L.drawn.get(rec.id);
  out.number = { rec: rec?.number ?? null, plate: drawn?.mesh.userData.plate ?? null };
  // Coast to 25 m before the switch (about 115 steps). Report a stopped ride before the process watchdog fires.
  for (let i = 0; i <= 400; i++) {
    const next = R.nextSwitch(400);
    if (next?.sw === n.sw && next.dist <= 25) break;
    if (next?.sw !== n.sw || i === 400) {
      const G = A.game;
      throw new Error('Approach to switch failed: ' + JSON.stringify({ steps: i, s: R.s, trunk: n.sw.trunk,
        next: next?.sw.trunk, distance: next?.dist, paused: G.paused, derailed: G.derailed, hold: G.holdTimer }));
    }
    A.tram.v = 8; A.step(0.05, 1);
  }
  A.tram.v = 0; A.step(0.05, 2);
  await frames();
  out.shotBefore = true;
  return out;
}"""

DIRECTIONS = """async () => {
  const { GraphRoute } = await import('/src/graphRoute.js');
  const { PlacementAlong } = await import('/src/placementAlong.js');
  const L = window.ride.switchLamps, graph = L.graph;
  const { routes, graph: build } = await (await fetch('/data/city.routes.json')).json();
  if (graph.build !== build) throw new Error('Routes and track graph builds differ');
  const { signals } = await (await fetch('/data/city.placement.json')).json();
  const lamps = new Map(L.recs.map(({sw, rec}) => [sw.trunk, L._names(sw, rec.lampShows)]));
  for (const js of L.joined.values()) for (const j of js) lamps.set(j.sw.trunk, L._names(j.sw, j.shows));
  const rows = new Map(), lines = {}, olsanske = new Set();
  for (const r of routes) {
    if (r.status !== 'covered') continue;
    const route = new GraphRoute(graph, r.edges), along = new PlacementAlong(route, { passes: true });
    const forks = route.pieces.filter(p => p.facing);
    const count = lines[r.route] ??= { routes: 0, compared: 0, different: 0 };
    count.routes++;
    for (const head of along.signals(signals)) {
      if (head.drop || !head.goDir || head.cross == null) continue;
      // Include a head just beyond the fork on one leg but anchored on the approach (#1399).
      const within = forks.filter(p => p.s1 >= Math.min(head.s0, head.s) && p.s1 <= head.cross + 30);
      if (within.length !== 1) continue;
      const { facing: sw, leg } = within[0], lamp = lamps.get(sw.trunk)?.get(leg);
      if (!lamp) continue;
      count.compared++;
      if (sw.node === 1066 && head.id === 'osm:node/1826208710') olsanske.add([leg, lamp, head.goDir].join('/'));
      if (lamp === head.goDir) continue;
      count.different++;
      const id = [head.id, sw.trunk, leg, head.goDir].join('/');
      if (!rows.has(id)) rows.set(id, { id, trunk: sw.trunk, leg, node: sw.node, x: graph.nodeX[sw.node], y: graph.nodeY[sw.node],
        lamp, signal: head.goDir, lines: [] });
      const row = rows.get(id);
      if (!row.lines.includes(r.route)) row.lines.push(r.route);
    }
  }
  return { graph: graph.build, lines, olsanske: [...olsanske].sort(), differences: [...rows.values()] };
}"""


# Vinice's 639 (#1607): two tracks join at the fork's node, two switches of the graph and one set of points: one lamp,
# lit for the way in a tram holds, else the one that moved last. A separate drawing, as PAIRS.
JOINED = """async () => {
  const { CityLamps } = await import('/src/cityLamps.js');
  const graph = window.ride.switchLamps.graph, records = (await (await fetch('/data/city.placement.json')).json()).switches;
  const [loop, south] = [4197, 4204].map((k) => records.find((r) => r.trunk === k));
  const { lampOf, ...own } = south; // (as the build before #1607 wrote it, too)
  const recs = [{ ...loop, lamp: own.lamp, lampFaces: own.lampFaces, lampOf: 4204 }, own];
  const L = new CityLamps(recs, graph, { z: () => 230 }), a = graph.switchAt(4197), b = graph.switchAt(4204);
  const was = [a, b].map((s) => [s.set, s.lock, s.until]), A = L._names(a), B = L._names(b), at = {};
  const show = (clock) => { L.update(clock); const [q] = L.list(); return [q.dir, q.locked]; };
  try {
    [a.set, b.set] = [a.legs[0], b.legs[1]]; a.lock = b.lock = null; a.until = b.until = 0;
    const [x, y] = own.lamp;
    L.look(x, y);
    const names = { a: A.get(a.set), b: B.get(b.set) };
    show(100); show(110);
    at.rest = show(120);
    a.lock = {}; show(130); at.loop = show(140);
    a.lock = null; b.lock = {}; show(150); at.south = show(160);
    b.lock = null; a.until = 170; show(170); at.last = show(180);
    const drawn = L.drawn.size, plates = L.list().length;
    L.look(x + 1000, y);
    return { drawn, plates, names, at, left: L.drawn.size };
  } finally { [a, b].forEach((s, i) => { [s.set, s.lock, s.until] = was[i]; }); }
}"""


# Two physical indicators on one graph fork. Use a separate drawing so a throw cannot affect the ride.
PAIRS = """async () => {
  const { CityLamps } = await import('/src/cityLamps.js');
  const graph = window.ride.switchLamps.graph, records = (await (await fetch('/data/city.placement.json')).json()).switches;
  return [[3609, '544'], [2082, '723']].map(([trunk, base]) => {
    const source = records.find(r => r.trunk === trunk);
    // Allow the test to run against data predating these plates.
    const rec = source.secondLamp || source.secondNumber ? source : { ...source, number: base + 'P',
      secondNumber: base + 'L', secondLamp: [source.lamp[0] + 1, source.lamp[1], 2] };
    const L = new CityLamps([rec], graph, {z: () => 230}), sw = graph.switchAt(trunk);
    const original = sw.set, names = L._names(sw), leg = dir => sw.legs.find(k => names.get(k) === dir);
    const result = {base, built: !!source.secondLamp};
    try {
      sw.set = leg('straight');
      L.look(rec.lamp[0], rec.lamp[1]);
      const state = t => { L.update(t); return L.list().map(l => l.dir); };
      result.plates = [...L.drawn.values()].map(l => l.mesh.userData.plate);
      result.anchors = [...L.drawn.values()].every(l => l.mesh.position.x === l.rec.lamp[0] && -l.mesh.position.z === l.rec.lamp[1]);
      result.straight = state(0);
      sw.set = leg('right'); result.moving = state(1); result.right = state(2);
      sw.set = leg('left'); state(3); result.left = state(4);
      L.look(rec.lamp[0]+500, rec.lamp[1]);
      result.remaining = L.group.children.length;
    } finally { sw.set = original; }
    return result;
  });
}"""


THROW = """async () => {
  const A = window.ride, R = A.ride, L = A.switchLamps, n = R.nextSwitch(400);
  const lamp = () => L.list().find((l) => l.trunk === n.sw.trunk);
  const was = { dir: lamp().dir, set: n.sw.set };
  const thrown = A.game.throwSwitch();
  A.step(0.05, 1);
  const moving = lamp().dir;
  A.step(0.05, 12);
  await new Promise((ok) => requestAnimationFrame(ok));
  const now = { dir: lamp().dir, set: n.sw.set };
  await new Promise((ok) => setTimeout(ok, 80));
  window.lampTest = { n, lamp };
  return { was, thrown, moving, now };
}"""

PASS = """async () => {
  const A = window.ride, R = A.ride, { n, lamp } = window.lampTest;
  // from the receiver on: locked (blinking), until the rear has left the switch's frog (#1254)
  const runs = [], tip = n.s;
  let lastLocked = null;
  for (let k = 0; k < 2000 && runs.length < 600; k++) {
    A.tram.v = 5; A.step(0.05, 1);
    const l = lamp(), d = n.sw.over > 0 ? 0 : R.nextSwitch(400)?.sw === n.sw ? R.nextSwitch(400).dist : -1;
    runs.push([+d.toFixed(1), l ? l.locked : null]);
    if (n.sw.lock || n.sw.over > 0) lastLocked = +(R.s - A.tram.length - tip).toFixed(1);
    if (d < 0 && n.sw.over === 0) break;
  }
  const firstLocked = runs.find((r) => r[1]);
  const { frogOf } = await import('./src/switchRadio.js');
  return { firstLocked: firstLocked ? firstLocked[0] : null, lockedAtEnd: runs[runs.length - 1][1], steps: runs.length,
    rearPastTip: lastLocked, frog: frogOf(n.sw.graph, n.sw) };
}"""


SIDES = """async ([trunk, shows]) => {
  const A = window.ride, R = A.ride, L = A.switchLamps;
  A.paused = true;
  A.step(0.05, 12);
  const n0 = R.nextSwitch(400);
  if (!n0 || n0.sw.trunk !== trunk) return { found: n0 ? n0.sw.trunk : null };
  const r = L.recs.find((q) => q.rec.trunk === trunk);
  const answered = r?.rec.lampShows ?? null;
  if (answered == null) {
    // (the page's data from before the answer: given here, as the build writes it)
    r.rec.lampShows = shows;
    R.lampShows = new Map([...(R.lampShows ?? []), [trunk, shows]]);
    A.lists.made = -1;
    A.lists.refresh();
    const have = L.drawn.get(r.rec.id);
    if (have) { L.group.remove(have.mesh); L.drawn.delete(r.rec.id); }
    const p = R.at(R.s); L.look(p[0], p[1]);
  }
  A.step(0.05, 2);
  await new Promise((ok) => requestAnimationFrame(ok));
  await new Promise((ok) => setTimeout(ok, 80));
  const n = R.nextSwitch(400), l = L.drawn.get(r.rec.id);
  const chip = A.game.nextSwitch();
  // The head shared by the two interlaced tracks must display the active movement, including after Tab.
  const movement = () => {
    const sig = A.game.signals.find(s => s.s > n.s);
    const face = sig && A.heads.get(A.junctions.shownBy.get(sig.key) ?? sig.key)?.userData.head;
    const w = A.lists.switches.find(w => Math.abs(w.s - n.s) < 1);
    return [n.sw.set, A.game.nextSwitch()?.curSide, L.list().find(q => q.trunk === trunk)?.dir,
      sig?.goDir, face && A.junctions.face(face, A.game).goDir, w?.routeDiverging];
  };
  const out = { found: trunk, answered, corner: n.corner, chip: n.paths.map((q) => [q.out, q.name]), lamp: l ? n.sw.legs.map((leg) => [leg, l.names.get(leg)]) : null,
    cur: chip?.curSide ?? null, shown: L.list().find((q) => q.trunk === trunk)?.dir ?? null };
  out.moves = [movement()];
  // thrown to its other way: both name it alike again
  // (the lamps look at the frames, src/cityDrive.js pose: one sees the throw, the clock runs on, the next the new way)
  const frame = async () => { await new Promise((ok) => requestAnimationFrame(ok)); await new Promise((ok) => setTimeout(ok, 80)); };
  A.game.throwSwitch(); A.step(0.05, 1);
  await frame();
  A.step(0.05, 14);
  await frame();
  out.thrown = { cur: A.game.nextSwitch()?.curSide ?? null, shown: L.list().find((q) => q.trunk === trunk)?.dir ?? null };
  out.moves.push(movement());
  return out;
}"""

# Two trams' places at the switch ahead (#1254, src/switchRadio.js): the first asks for it at its receiver and holds it;
# a second behind must stand before the receiver until the first's rear has left the frog; the switch moving to the
# first's leg holds that tram at the tip for MOVE s
RADIO = """async () => {
  const A = window.ride, R = A.ride, g = R.graph, n = R.nextSwitch(400);
  const { TrackPlace } = await import('./src/trackPlace.js');
  const { RECEIVER, MOVE, frogOf } = await import('./src/switchRadio.js');
  R.place.unlock();
  const sw = n.sw, tip = n.s, other = sw.legs.find((leg) => leg !== sw.set), out = { receiver: RECEIVER, tip: +tip.toFixed(2) };
  const route = R.route, leg = route.pieces[n.piece].leg;
  sw.set = other; // (lying against the way the first will ask for: it moves)
  let now = 1000;
  g.tick(now);
  const a = new TrackPlace(route, tip - RECEIVER - 6, 15, true), b = new TrackPlace(route, tip - RECEIVER - 40, 15, true);
  const ask = (p) => p.requestAhead(120, RECEIVER + 1, RECEIVER);
  ask(a); out.beforeReceiver = { lock: sw.lock === a, set: sw.set === leg };
  a.advance(6); ask(a); out.atReceiver = { lock: sw.lock === a, set: sw.set === leg, still: sw.still };
  ask(b); out.behind = b.waitAt === null ? null : +(b.waitAt - (tip - RECEIVER)).toFixed(2);
  a.advance(40); out.atTipMoving = +(a.s - tip).toFixed(2);
  now += MOVE + 0.05; g.tick(now);
  a.advance(1); out.onAfterMove = +(a.s - tip).toFixed(2);
  const frog = frogOf(g, sw);
  a.advance(frog + 15 - a.s + tip - 0.5); ask(b); out.rearShortOfFrog = { lock: sw.lock === a, wait: b.waitAt !== null };
  a.advance(1); ask(b); out.rearPastFrog = { lock: sw.lock, over: sw.over, wait: b.waitAt };
  b.advance(40.5); ask(b); out.secondHolds = sw.lock === b;
  return out;
}"""

# On the radio (the menu's automatic switches, #1254): the switch key picks the corner's next way, not thrown, the minimap
# drawing where it goes; the radio sends it as the front passes the receiver, and the corner is held for the tram
CHOOSE = """async () => {
  const A = window.ride, G = A.game, R = A.ride;
  A.paused = true; A.step(0.05, 4);
  const n = R.nextSwitch(400), set0 = n.sw.set, at0 = n.paths[n.at].name;
  const ok = G.throwSwitch(), chosen = G.chosen, chip = G.nextSwitch();
  const out = { dist: +n.dist.toFixed(1), ok, at0, picked: chosen?.name ?? null, thrownAtOnce: n.sw.set !== set0, chip: chip.sel, preview: G.preview?.coarse.length ?? 0 };
  for (let k = 0; k < 4000; k++) {
    A.tram.v = 6; A.step(0.05, 1);
    const m = R.nextSwitch(400);
    if (!m || m.sw !== n.sw) continue;
    if (!out.before && m.dist <= RECV + 2.5) out.before = { dist: +m.dist.toFixed(1), at: m.paths[m.at].name, lock: !!n.sw.lock };
    if (m.dist <= RECV - 0.5) {
      out.after = { dist: +m.dist.toFixed(1), at: m.paths[m.at].name, lock: n.sw.lock === R.place, picked: G.chosen, preview: G.preview };
      out.again = G.throwSwitch();
      break;
    }
  }
  return out;
}"""


class Quiet(serve.NoCache):
    def log_message(self, *a):
        pass


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
    placement = sys.argv[sys.argv.index("--placement") + 1] if "--placement" in sys.argv else None
    for f in ("tiles.json", "city.placement.json", "city.routes.json"):
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []

    def check(ok, what):
        if not ok:
            fails.append(what)
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            errors = []

            def open_ride(at, direction, radio):
                page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
                if placement:
                    page.route("**/data/city.placement.json*", lambda route: route.fulfill(path=placement, content_type="application/json"))
                query = f"line=city&radio={radio}&at={at[0]},{at[1]}&dir={direction}&trams=0&seed=1252"
                messages = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: messages.append(m.text[:300]) if m.type == "error" else None)
                page.on("requestfailed", lambda r: messages.append(f"{r.url} {r.failure}"))
                print("starting", query, flush=True)
                try:
                    page.goto(f"http://127.0.0.1:{server.server_port}/?{query}", timeout=120000)
                    # rideCity publishes the API before it schedules its first frame. Poll independently of rendering.
                    page.wait_for_function("() => !!window.ride", polling=100, timeout=120000)
                except Exception:
                    print("ride startup failed", query, errors[:3], messages[-5:], flush=True)
                    raise
                return page

            page = open_ride(AT, 1, 0)
            r = page.evaluate(LAMPS, [NEAR, AWAY])
            audit = page.evaluate(DIRECTIONS)
            print("lamp and signal directions", audit["olsanske"], len(audit["differences"]), "differences",
                  sum(row["compared"] for row in audit["lines"].values()), "passes")
            # Maintainer, #1399 and #1252: straight to Nákladové nádraží and right to Flora.
            check(audit["olsanske"] == ["3090/straight/straight", "3092/right/right"],
                  f"Olšanské náměstí, leg/lamp/signal: {audit['olsanske']}")
            if "--audit" in sys.argv:
                with replacing(sys.argv[sys.argv.index("--audit") + 1], "w", encoding="utf-8") as f:
                    json.dump(audit, f, ensure_ascii=False, indent=2)
            j = page.evaluate(JOINED)
            print("one lamp for two ways in", j)
            check(j["drawn"] == 1 and j["left"] == 0, f"one lamp drawn for one set of points: {j}")
            check(j["names"]["a"] != j["names"]["b"] and j["at"] == {
                "rest": [j["names"]["b"], False], "loop": [j["names"]["a"], True], "south": [j["names"]["b"], True],
                "last": [j["names"]["a"], False]}, f"it shows the way in a tram holds, else the last moved: {j}")
            for pair in page.evaluate(PAIRS):
                print("paired lamps", pair)
                check(pair["plates"] == [pair["base"] + side for side in "PL"], f"one plate on each lamp: {pair}")
                check(pair["anchors"] and pair["remaining"] == 0, f"both lamp mounts and their release: {pair}")
                check(pair["straight"] == ["straight", "straight"] and pair["moving"] == ["undetermined", "straight"]
                      and pair["right"] == ["right", "straight"] and pair["left"] == ["straight", "left"],
                      f"each lamp shows only its own turn: {pair}")
            if shots:
                os.makedirs(shots, exist_ok=True)
                page.screenshot(path=os.path.join(shots, "lamp-before.png"))
            if r.get("next"):
                r["throw"] = page.evaluate(THROW)
                if shots:
                    page.screenshot(path=os.path.join(shots, "lamp-after.png"))
                r["throw"].update(page.evaluate(PASS))
            page.context.close()
            page2 = open_ride(UJEZD, -1, 0)
            u = page2.evaluate(SIDES, [UJEZD_TRUNK, "sides"])
            rd = page2.evaluate(RADIO)
            page2.context.close()
            page_b = open_ride(BISKUPCOVA, -1, 0)
            fork = page_b.evaluate(SIDES, [BISKUPCOVA_TRUNK, "other"])
            print("Biskupcova 626", fork)
            check(not placement or fork.get("answered") == "other", f"626 answer missing from local placement: {fork}")
            check(sorted(fork.get("moves", [])) == [
                [3423, "straight", "straight", "straight", "straight", False],  # Krejcárek
                [3429, "right", "right", "right", "right", True],  # Ohrada
            ], f"626 leg, chip, lamp, signal, common face, contact: {fork}")
            page_b.context.close()
            page3 = open_ride(AT, 1, 1)
            ch = page3.evaluate(CHOOSE.replace("RECV", "20"))
            browser.close()
        print(json.dumps(r))
        print(json.dumps(u))
        print(json.dumps(rd))
        print(json.dumps(ch))
        check(r["recs"] > 600, f"the placement's facing switches with a lamp: {r['recs']}")
        check(r["drawn"] >= r["near"] > 0 and r["far"] == 0, f"the lamps drawn near the tram: {r['drawn']} drawn, {r['near']} within {NEAR} m, {r['far']} past {AWAY} m")
        check(r.get("next") is not None, "a facing switch ahead of the start")
        if r.get("next"):
            b = r["before"]
            check(b["lamp"] is not None and b["lamp"]["dir"] in ("left", "straight", "right"), f"the switch's lamp drawn and lit: {b}")
            check(b["single"] is None or b["single"] == b["lamp"]["dir"], f"the lamp shows the leg it lies in: {b}")
            check(r["number"]["plate"] == r["number"]["rec"], f"the switch's number on a plate under its lamp: {r['number']}")
            t = r["throw"]
            check(t["thrown"] and t["moving"] == "undetermined", f"thrown, the lamp shows the middle dot: {t}")
            check(t["now"]["set"] != t["was"]["set"] and t["now"]["dir"] not in (t["was"]["dir"], "undetermined"), f"then the other leg: {t}")
            check(t["firstLocked"] is not None and 18.5 < t["firstLocked"] <= 21.5, f"locked (blinking) from the receiver on, 20 m before: {t}")
            check(t["lockedAtEnd"] is False or t["lockedAtEnd"] is None, f"let go once the tram has left the switch: {t}")
            check(t["rearPastTip"] is not None and abs(t["rearPastTip"] - t["frog"]) < 0.6 and 5 <= t["frog"] <= 25,
                  f"held until the rear has left the frog, {t['frog']} m past the tip: {t}")
        check(u.get("found") == UJEZD_TRUNK, f"switch:{UJEZD_TRUNK} ahead of the start at Újezd: {u}")
        if u.get("found") == UJEZD_TRUNK:
            names = dict((leg, nm) for leg, nm in (u["lamp"] or []))
            check(u["lamp"] is not None and sorted(names.values()) == ["left", "right"], f"Újezd's lamp names its ways left and right: {u}")
            check(all(names.get(leg) == nm for leg, nm in u["chip"]), f"the ride names each way as the lamp does: {u}")
            check(u["cur"] in ("left", "right") and u["cur"] == u["shown"], f"the switch chip says the side the lamp shows: {u}")
            t = u["thrown"]
            check(t["cur"] in ("left", "right") and t["cur"] != u["cur"] and t["cur"] == t["shown"], f"thrown: the other side on both: {u}")
        check(rd["beforeReceiver"] == {"lock": False, "set": False}, f"before its receiver the switch is not asked for: {rd}")
        check(rd["atReceiver"] == {"lock": True, "set": True, "still": False}, f"at the receiver: moved to the leg asked for and held: {rd}")
        check(rd["behind"] == 0, f"a second tram stands before the receiver while the first holds the switch: {rd}")
        check(rd["atTipMoving"] == 0 and rd["onAfterMove"] > 0.9, f"the first stands at the tip while the switch moves, then goes on: {rd}")
        check(rd["rearShortOfFrog"] == {"lock": True, "wait": True}, f"held while the first's rear is short of the frog: {rd}")
        check(rd["rearPastFrog"] == {"lock": None, "over": 0, "wait": None}, f"let go once its rear has left the frog: {rd}")
        check(rd["secondHolds"], f"the second asks for it at its receiver then: {rd}")
        check(ch["ok"] and ch["picked"] not in (None, ch["at0"]) and not ch["thrownAtOnce"], f"the switch key on the radio picks a way, the switch not thrown: {ch}")
        check(ch["chip"] == ch["picked"] and ch["preview"] > 10, f"the chip says the way picked, the minimap draws it: {ch}")
        b, a = ch.get("before") or {}, ch.get("after") or {}
        check(b.get("at") == ch["at0"] and not b.get("lock"), f"before the receiver it lies as it lay, held for no one: {ch}")
        check(a.get("at") == ch["picked"] and a.get("lock") and a.get("picked") is None and a.get("preview") is None,
              f"at the receiver the radio sends the way picked and the corner is held for the tram: {dict(ch, after={**a, 'preview': bool(a.get('preview'))})}")
        check(ch.get("again") is False, f"past the receiver the switch key changes nothing: {ch}")
        check(not errors, f"page errors: {errors[:3]}")
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f)
    print("the switches' lamps in the city:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
