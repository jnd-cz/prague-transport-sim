# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's trams on the free ride's page (?line=city, src/cityRuns.js, src/cityTrams.js; #35):
python -P -E tools/test_city_trams.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, data/tram.gtfs.zip and the city's
routes, speeds, stops, depots and resting tracks). Every vehicle of the pinned feed's first day gets its way over the
graph: out of its depot, its trips, onto a terminus's resting track and on to its next trip, into its depot. One run is
followed through a terminus into its next trip and one run's end into its depot's yard; every vehicle's place is sampled
over its day for jumps; the waiting trams every 30 s for two standing on one another (#1161: none but a tram fresh out of
its depot at the first stop, which does not queue yet), with what the resting rule decided (src/cityRuns.js restStats);
the trams near the player drive on the graph's edges for a minute, as the timetable has them. Over that minute every
look's right of way through its grid (src/cityTrams.js _hits, #1284) is checked against each pair's every point against
every other's, as before, and every check of a way against a body (_fouled with its kept way) against one making each
point anew. Every decision over the trams ahead made from their kept places is made by the full search too, who holds the
tram up included (#1438), and once more from the places of one move before, which must part from it: the comparison sees it."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (the junction by Vozovna Strašnice, as tools/test_free_ride.py: trams pass, pull out and pull in there)
AT = (4673.84, -1830.48)
TIME = "08:00"
SPEED = 50 / 3.6 + 0.05  # m/s: no place moves faster between two samples (src/cityRuns.js VMAX)


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


RUN = """async (speed) => {
  const wait = async (f) => { for (let i = 0; i < 300 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  await wait(() => window.ride && window.ride.trams);
  const A = window.ride, C = A.trams;
  if (!C) return { trams: false };
  A.paused = true;
  const F = C.fleet, g = F.g, ways = F.ways;
  const xy = (w) => { const p = w.R.placeAt(Math.min(w.R.length, Math.max(0, w.s))); return g.pointAlong(p.edge, 0, p.off); };
  const d2 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const yardEnd = (name, p) => Math.min(...[...(ways.yards.get(name) || [])].map((k) => { const n = g.nodeAt(k); return Math.hypot(g.nodeX[n] - p[0], g.nodeY[n] - p[1]); }));
  const out = { vehicles: F.vehicles.length, planned: 0, why: [], late: 0, lateHeld: 0, lateMax: 0, moves: {}, rest: F.restStats().all };
  for (const v of F.vehicles) {
    const p = F.plan(v);
    if (!p) { out.why.push(v.why); continue; }
    out.planned++;
    if (v.late > 60) { if (v.held > 1) out.lateHeld++; else out.late++; }
    out.lateMax = Math.max(out.lateMax, v.late);
    for (const m of p) out.moves[m.kind] = (out.moves[m.kind] || 0) + 1;
  }
  // one run through a terminus onto a loop's resting track and on into its next trip, the layover 10 min or more
  let pick = null;
  for (const v of F.vehicles) {
    const p = v.plan;
    if (!p) continue;
    for (let i = 0; i + 2 < p.length && !pick; i++) {
      const r = p[i + 1];
      if (p[i].kind === 'trip' && r.kind === 'rest' && r.track !== 'platform' && v.held <= 1 && p[i + 2].kind === 'trip' && p[i + 2].t0 - p[i].t1 >= 600
        && r.legs[0].s1 - r.legs[0].s0 >= 30) pick = { v, a: p[i], rest: r, b: p[i + 2] };
    }
    if (pick) break;
  }
  if (pick) {
    const { v, a, rest, b } = pick, at = (t) => F.where(v, t), L = rest.legs, last = L[L.length - 1];
    let gap = [L[0].t1, last.t0];   // (the longest stand between its legs)
    for (let i = 0; i + 1 < L.length; i++) if (L[i + 1].t0 - L[i].t1 > gap[1] - gap[0]) gap = [L[i].t1, L[i + 1].t0];
    const endA = at(a.t1 - 0.5), startB = b.segs[0].placeAt(0), mid = at((L[0].t0 + L[0].t1) / 2), wait = at((gap[0] + gap[1]) / 2);
    const standB = at(b.t0 - 5), goneB = at(b.t0 + 90);
    out.turn = { run: v.run, line: v.line, place: rest.place, track: rest.track, a: a.trip.id, b: b.trip.id, layover: b.t0 - a.t1,
      metres: Math.round(rest.segs[0].length), endA: endA.move === a && endA.standing, joinA: d2(xy(endA), xy({ R: rest.segs[0], s: 0 })),
      mid: mid.move === rest && !mid.standing, waits: wait.move === rest && wait.standing && wait.s < rest.segs[0].length - 1,
      pulls: b.t0 - last.t0 >= 30 && b.t0 - last.t0 <= 120,
      standB: standB.move === rest && standB.standing, atB: d2(xy(standB), g.pointAlong(startB.edge, 0, startB.off)),
      goneB: goneB.move === b && goneB.s > b.knots[0][0] + 20 };
  }
  // the waiting trams every 30 s: two standing on one another (their bodies' points within 1.2 m)
  const len = (v) => (v.cars === 1 ? F.rests?.single ?? 15.2 : F.rests?.double ?? 30.4);
  const pts = (v, w) => { const q = []; for (let d = 0; d <= len(v) + 1e-6; d += 5) { const s = Math.min(w.R.length, w.s) - d; if (s < 0) break; const p = w.R.placeAt(s); if (p) q.push(g.pointAlong(p.edge, 0, p.off)); } return q; };
  out.waits = { samples: 0, on: 0, pullOut: 0, ex: [] };
  for (let t = 4 * 3600; t <= 25 * 3600; t += 30) {
    const grid = new Map(), seen = new Set();
    for (const v of F.at(t)) {
      const w = F.where(v, t);
      if (!w || !w.standing || !['rest', 'trip', 'turn'].includes(w.move.kind) || (w.move.kind === 'trip' && t > w.move.knots[0][1])) continue;
      out.waits.samples++;
      for (const p of pts(v, w)) {
        const gx = Math.floor(p[0] / 4), gy = Math.floor(p[1] / 4);
        for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (const o of grid.get(`${gx + dx},${gy + dy}`) || []) {
          const k = `${[v.run, o.v.run].join()}${v.line}${o.v.line}${t}`;
          if (o.v === v || seen.has(k) || Math.hypot(o.p[0] - p[0], o.p[1] - p[1]) > 1.2) continue;
          seen.add(k);
          const fresh = (x) => x.move.kind === 'trip' && x.move === x.v.plan.find((m) => m.kind === 'trip');  // (a trip out of the depot)
          if (fresh({ v, move: w.move }) || fresh(o)) out.waits.pullOut++;
          else { out.waits.on++; if (out.waits.ex.length < 5) out.waits.ex.push([t, `${v.line}/${v.run}`, w.move.place || w.move.kind, `${o.v.line}/${o.v.run}`, o.move.place || o.move.kind]); }
        }
        const k = `${gx},${gy}`;
        if (!grid.has(k)) grid.set(k, []);
        grid.get(k).push({ v, p, move: w.move });
      }
    }
  }
  // one run's end into its depot's yard, and its start out of one
  const vin = (pick && pick.v) || F.vehicles.find((v) => v.plan);
  const pin = vin.plan.filter((m) => m.kind === 'in'), pout = vin.plan.filter((m) => m.kind === 'out');
  const last = pin[pin.length - 1], first = pout[0];
  const inEnd = F.where(vin, last.t1), outStart = F.where(vin, first.t0);
  out.depot = { run: vin.run, depot: vin.depot, depotIn: vin.depotIn, inMoves: pin.length, outMoves: pout.length,
    inKind: F.where(vin, (pin[0].t0 + pin[0].t1) / 2).move.kind, inYard: yardEnd(vin.depotIn, xy(inEnd)), after: F.where(vin, last.t1 + 1),
    outYard: yardEnd(vin.depot, xy(outStart)), before: F.where(vin, first.t0 - 1) };
  // `where` against itself as it was before #1495, with no run kept by its knot: at every bound of every move of the day
  // and between, with the limits and without them (a stretch's run by the tram's cars, as `where` asks it since #733:
  // with none, the limits held behind a train of NaN m and 3.6 M of 5.8 M answers differed, the batch of 25 December)
  const { DWELL, VMAX, ACC, along } = await import('/src/cityRuns.js'), driveTime = (d) => (d > 0 ? d / VMAX + VMAX / ACC : 0);
  const old = (F, v, t) => {
    const p = F.plan(v);
    if (!p || t < p[0].t0 || t > p.at(-1).t1) return null;
    let m = p[0];
    for (const x of p) { if (x.t0 <= t) m = x; else break; }
    const R = m.segs[0];
    if (m.kind === 'rest') {
      let s = 0;
      for (const g of m.legs) {
        if (t < g.t0) break;
        if (t < g.t1) return { move: m, R, s: g.s0 + along(g.s1 - g.s0, g.t1 - g.t0, t - g.t0), standing: false };
        s = g.s1;
      }
      return { move: m, R, s, standing: true };
    }
    if (m.kind !== 'trip') {
      const run = m.kind === 'out' || m.kind === 'in' ? F._run(R, 0, R.length, v.cars) : null;
      return { move: m, R, s: run ? run.pos(t - m.t0) : along(R.length, m.t1 - m.t0, t - m.t0), standing: t >= m.t1 };
    }
    const K = m.knots;
    if (t <= K[0][1]) return { move: m, R, s: K[0][0], standing: true, until: K[0][1] };
    for (let i = 0; i < K.length - 1; i++) {
      const [s0, t0] = K[i], [s1, t1] = K[i + 1];
      if (t > t1) continue;
      const run = F._run(R, s0, s1, v.cars);
      if (run) return t - t0 >= run.total ? { move: m, R, s: s1, standing: true, until: t1 } : { move: m, R, s: s0 + run.pos(t - t0), standing: false };
      const arrive = t1 - Math.min(DWELL, Math.max(0, t1 - t0 - driveTime(s1 - s0)));
      return { move: m, R, s: s0 + along(s1 - s0, arrive - t0, t - t0), standing: t >= arrive };
    }
    return { move: m, R, s: K.at(-1)[0], standing: true };
  };
  const bare = new F.constructor(ways, [...F.shapes.values()], F.day, { rests: F.rests, single: (await (await fetch('/data/truth.json')).json()).singleCars, limits: null });
  out.was = [];
  for (const G of [F, bare]) {
    const r = { n: 0, off: 0, ex: null, kinds: {}, over: G.restStats().all.over }, one = {};
    for (const v of G.vehicles) for (const m of G.plan(v) || []) {
      const at = [m.t0, m.t1, ...(m.knots || []).map((k) => k[1]), ...(m.legs || []).flatMap((g) => [g.t0, g.t1])];
      for (let t = m.t0; t < m.t1; t += 15) at.push(t);
      for (const b of at) for (const t of [b - 0.01, b, b + 0.01]) {
        const a = old(G, v, t), w = G.where(v, t, one);
        r.n++;
        if (a ? !w || w.move !== a.move || w.R !== a.R || !Object.is(w.s, a.s) || w.standing !== a.standing || w.until !== a.until : w !== null) { r.off++; r.ex ??= `run ${v.line}/${v.run} at ${t}: ${m.kind}`; }
        else if (a) r.kinds[a.move.kind] = (r.kinds[a.move.kind] || 0) + 1;
      }
    }
    out.was.push(r);
  }
  // every vehicle's place over its day, every 2 s: no jump faster than `speed`
  let worst = [0, null], samples = 0;
  // (and the answer written over a kept one, as the near trams ask it (#1495), the same as a new one)
  const kept = { move: null, R: null, s: 0, standing: false, until: undefined };
  out.kept = { n: 0, off: 0, ex: null };
  for (const v of F.vehicles) {
    const p = v.plan;
    if (!p) continue;
    let q = null;
    for (let t = p[0].t0; t <= p[p.length - 1].t1; t += 2) {
      const w = F.where(v, t);
      const k = F.where(v, t, kept);
      out.kept.n++;
      if (w ? k !== kept || k.move !== w.move || k.R !== w.R || !Object.is(k.s, w.s) || k.standing !== w.standing || k.until !== w.until : k !== null) { out.kept.off++; out.kept.ex ??= `run ${v.line}/${v.run} at ${t}`; }
      if (!w) { q = null; continue; }
      const c = xy(w);
      samples++;
      if (q) { const s = d2(c, q) / 2; if (s > worst[0]) worst = [s, `run ${v.line}/${v.run} at ${t}: ${w.move.kind}`]; }
      q = c;
    }
  }
  out.jumps = { samples, worst };
  // the near ones driven on the edges for a minute where the player stands; the right of way and the ways checked
  // against bodies as before #1284 beside them
  const { FOUL } = await import('/src/cityTrams.js');
  const WAY_STEP = 2; // (src/cityTrams.js)
  const ref = { looks: 0, pairs: 0, hits: 0, differ: 0, ex: [], fouled: 0, foul: 0, fouledDiffer: 0, fex: [] };
  const hits = C._hits.bind(C), fouled = C._fouled.bind(C);
  const hit = (p, arr) => arr.some((q) => Math.abs(q[0] - p[0]) < FOUL && Math.abs(q[1] - p[1]) < FOUL && Math.hypot(q[0] - p[0], q[1] - p[1]) < FOUL);
  const firstOf = (way, ...sets) => way.findIndex((p) => sets.some((set) => hit(p, set)));
  C._hits = (all) => {
    const H = hits(all), N = H.N;
    ref.looks++;
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
      if (i === j) continue;
      const a = all[i], b = all[j], f = firstOf(a.way, b.pts, b.way), into = a.pts.some((q) => hit(q, b.way));
      ref.pairs++;
      if (f >= 0) ref.hits++;
      if (f !== H.first[i * N + j] || into !== (H.into[i * N + j] === 1)) {
        ref.differ++;
        if (ref.ex.length < 3) ref.ex.push({ a: a.key, b: b.key, first: [f, H.first[i * N + j]], into: [into, H.into[i * N + j]] });
      }
    }
    return H;
  };
  C._fouled = (R, s0, look, pts, W) => {
    const d = fouled(R, s0, look, pts, W);
    let e = null;
    if (pts?.length) {
      const f = C._xy(R, s0);
      if (Math.min(...pts.map((q) => Math.hypot(q[0] - f[0], q[1] - f[1]))) <= look + FOUL) {
        for (let dd = 0; dd <= look && e === null; dd += WAY_STEP) {
          const p = dd ? C._xy(R, s0 + dd) : f;
          if (pts.some((q) => Math.hypot(q[0] - p[0], q[1] - p[1]) < FOUL)) e = dd;
        }
      }
    }
    ref.fouled++;
    if (e !== null) ref.foul++;
    if (d !== e) { ref.fouledDiffer++; if (ref.fex.length < 3) ref.fex.push({ s0, look, kept: !!W, d, e }); }
    return d;
  };
  // Keep the full scan (and its independent _fouled check above) alongside the switched one. Both see precisely
  // the same bodies, including the trams that have already driven on in this step (#1438).
  const leaders = C._leaders.bind(C), ahead = C._ahead.bind(C), checked = C._fouled;
  Object.assign(ref, { switched: C.tramDecisions, full: 0, kept: 0, decisions: 0, changed: 0 });
  let pairs = 0;
  C._ahead = (...args) => { pairs++; ahead(...args); };
  // (`left`: the switch as the ride has it between the decisions. Off for the first half of the minute, on for the
  // second: turned on in a running ride, the search ahead must find the places kept, not stale or missing)
  let left = false;
  // (`stale`: the decisions that come out otherwise from the places as each tram's move before left them: the
  // comparison's own test, it must see them)
  ref.stale = 0;
  const setBody = C._setBody.bind(C), before = new WeakMap(), KEPT = ['tail', 'x0', 'x1', 'y0', 'y1'];
  const places = (m) => Object.fromEntries(KEPT.map((k) => [k, k === 'tail' && m.tail ? { ...m.tail } : m[k]]));
  C._setBody = (n, pts) => {
    if (n.pts && n.x0 !== undefined) before.set(n, places(n));
    setBody(n, pts);
  };
  C._leaders = (reader, n, look, W, key, near) => {
    const H = C._held, H0 = { ...H };
    C._held = { ...H };
    C.tramDecisions = false;
    pairs = 0;
    leaders(reader, n, look, W, key, near);
    ref.full += pairs;
    const expected = C._held;
    C.tramDecisions = true;
    C._fouled = fouled;
    const now = [...C.near.values()].filter((m) => before.has(m)).map((m) => [m, places(m)]), old = C._held = H0;
    for (const [m] of now) Object.assign(m, before.get(m));
    W.n = 0;
    leaders(reader, n, look, W, key, near);
    for (const [m, p] of now) Object.assign(m, p);
    if (Object.keys(old).some((k) => old[k] !== expected[k])) ref.stale++;
    C._held = H;
    W.n = 0;
    pairs = 0;
    leaders(reader, n, look, W, key, near);
    ref.kept += pairs;
    C._fouled = checked;
    C.tramDecisions = left;
    ref.decisions++;
    if (Object.keys(H).some((k) => H[k] !== expected[k])) ref.changed++;
  };
  A.time = TIME0;
  C.tramDecisions = left;
  A.step(0.05, 600);
  C.tramDecisions = left = true;
  A.step(0.05, 600);
  C._setBody = setBody;
  C._leaders = leaders;
  C._ahead = ahead;
  C._hits = hits;
  C._fouled = fouled;
  out.ref = ref;
  // _onward's body is sampled from the s it works out, not from its place's, which has gone through the edge's metres
  // and back (#1438): the day's pairs of moves joined into one way. `rounded`: the place's s is another than the one
  // worked out, `apart`: its points are too. None of the day's joins is apart, so this cannot tell the two bodies from
  // each other: it holds the points to the s worked out
  const on = out.onward = { asked: 0, rounded: 0, apart: 0, wrong: 0, ex: null }, sign = C._sign, J0 = C.junctions, L0 = len({ cars: 2 });
  const same = (a, b) => a.length === b.length && a.every((p, k) => Object.is(p[0], b[k][0]) && Object.is(p[1], b[k][1]));
  C._sign = () => {};
  C.junctions = null;
  for (const v of F.vehicles) {
    const p = v.plan || [];
    if (on.asked >= 4000) break;
    for (let i = 1; i < p.length; i++) {
      const prev = p[i - 1].segs[0], R = p[i].segs[0], w = { move: p[i], R, s: 0 };
      for (let d = 0.37; d < 20; d += 4.13) {
        const from = prev.length + d, way = C._way(v, w, L0, from);
        if (way.R === R && !way.off) break;
        const n = { place: { s: from, length: L0, _release() {}, unlock() {} }, R: prev, base: prev, off: 0, move: p[i - 1], pts: [] };
        if (!C._onward(v, n, w)) continue;
        const s = from - (prev.length - way.off), raw = C._pts(way.R, s, L0);
        on.asked++;
        if (n.place.s !== s) on.rounded++;
        if (!same(raw, C._pts(way.R, n.place.s, L0))) on.apart++;
        if (!same(raw, n.pts)) { on.wrong++; on.ex ??= [`${v.line}/${v.run}`, i, d]; }
      }
    }
  }
  C._sign = sign;
  C.junctions = J0;
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  const near = [...C.near.entries()].map(([v, n]) => { const w = F.where(v, A.time); const p = n.model.children.length ? n.model.userData.cars[0].position : null;
    const r = C._at(n.R, n.place.s); return { run: `${v.line}/${v.run}`, kind: n.move.kind, why: n.why, late: n.late, behind: n.behind, off: w ? Math.abs(w.s - n.place.s) : null, wrong: n.place.log.wrong, passed: n.place.log.passed, rail: r[2], body: p ? p.y : null, inWorld: !!n.model.parent }; });
  out.near = { count: C.count, near, time: A.time, redRuns: C.redRuns.length, controllers: A.junctions ? A.junctions.ctl.size : null };
  out.panel = document.getElementById('rideBox').textContent;
  return out;
}"""


def main():
    faulthandler.dump_traceback_later(600, exit=True)
    for f in ("tiles.json", "tram.gtfs.zip", "city.routes.json", "city.speeds.json", "city.depots.json", "city.stops.json", "city.rests.json"):
        if not os.path.exists(os.path.join(serve.ROOT, "data", f)):
            print(f"no data/{f}: python -I tools/snapshot.py data-fetch (skipped)")
            return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails = []
    h, m = map(int, TIME.split(":"))
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&at={AT[0]},{AT[1]}&time={TIME}", timeout=120000)
            page.wait_for_function("() => window.ride", timeout=120000)
            r = page.evaluate(RUN.replace("TIME0", str(h * 3600 + m * 60)), SPEED)
            browser.close()

        def check(ok, what):
            if not ok:
                fails.append(what)
        check(r.get("vehicles", 0) >= 400, f"{r.get('vehicles')} vehicles of the day")
        check(r["planned"] == r["vehicles"], f"{r['planned']} of {r['vehicles']} vehicles with a way: {r['why'][:3]}")
        check(r["late"] <= 2, f"{r['late']} vehicles whose turn does not fit its layover")
        rest = r["rest"]
        print("the resting rule (src/cityRuns.js restStats):", json.dumps(rest))
        check(rest["stands"] >= 6000 and rest["plain"] == 0, f"waits on the termini's tracks: {rest}")
        # (held behind a tram that leaves after it: the timetable plans trams arriving later to leave first, which the real
        # termini let pass where the graph has no track for it, #1161: 46 trams, 489 min on 2026-10-21's feed; 28, 332
        # min with the tracks chosen ahead, Libuš's dead end last in first out and the chosen track before a full one;
        # 3, 12 min with the spare tracks; 1 with the trams leaving within SETTLE s not counted against the room; more
        # points at a rule gone wrong)
        check(rest["held"] <= 4 and r["lateHeld"] <= 6, f"{rest['held']} trams held behind one leaving later, {r['lateHeld']} late for it")
        w = r["waits"]
        check(w["samples"] > 100000 and w["on"] == 0, f"{w['on']} times two waiting trams on one another over {w['samples']} samples: {w['ex']}")
        check(w["pullOut"] <= 5, f"{w['pullOut']} times a tram fresh out of its depot on a waiting one")
        t = r.get("turn")
        check(t, "no run rests on a loop's track with 10 min or more")
        if t:
            check(t["endA"] and t["joinA"] < 0.5, f"the trip's end and the rest's start: {t}")
            check(t["mid"] and t["waits"] and t["pulls"], f"onto the resting track, waiting there, on to the first stop 30-120 s before it departs: {t}")
            check(t["standB"] and t["atB"] < 0.5 and t["goneB"], f"standing at the next trip's first stop, then gone: {t}")
        d = r["depot"]
        check(d["inMoves"] >= 1 and d["inKind"] == "in" and d["inYard"] < 0.5 and d["after"] is None, f"the run's end into its depot's yard: {d}")
        check(d["outMoves"] >= 1 and d["outYard"] < 0.5 and d["before"] is None, f"the run's start out of its depot's yard: {d}")
        j = r["jumps"]
        check(j["samples"] > 100000 and j["worst"][0] <= SPEED, f"a place moving {j['worst'][0]:.1f} m/s ({j['worst'][1]}) over {j['samples']} samples")
        k = r["kept"]
        check(k["n"] > 100000 and k["off"] == 0, f"a place written over a kept answer is the same as a new one: {k}")
        for w, label in zip(r["was"], ("with the limits", "without")):
            check(w["n"] > 100000 and w["off"] == 0 and set(w["kinds"]) >= {"trip", "rest", "turn", "out", "in"},
                  f"where, its runs kept by their knots, as it was before #1495, {label}: {w}")
        n = r["near"]
        check(n["count"] >= 100, f"{n['count']} trams on the way at {TIME}")
        check(len(n["near"]) >= 1, f"no tram within reach of the player at {TIME} + 60 s")
        for x in n["near"]:
            # (on its timetable place, or held up by a signal, a tram ahead or a switch and no more than a minute behind, #1195)
            held = x["why"] is not None or x["late"] > 0.05
            check(x["inWorld"] and x["wrong"] == 0 and x["off"] is not None and (x["late"] < 60 if held else x["behind"] < 1 and x["off"] < 1), f"a near tram off its timetable place: {x}")
            check(x["body"] is None or abs(x["body"] - x["rail"]) < 2.5, f"a near tram's body at {x['body']} over a rail at {x['rail']}")
        check(n["redRuns"] == 0, f"{n['redRuns']} heads passed at stop by the near trams")
        f = r["ref"]
        print(f"the right of way's grid against every point: {f['looks']} looks, {f['pairs']} pairs, {f['hits']} near, {f['differ']} apart; "
              f"a way against a body with its kept points: {f['fouled']} checks, {f['foul']} fouled, {f['fouledDiffer']} apart")
        check(f["looks"] >= 100 and f["hits"] >= 1 and f["differ"] == 0, f"the right of way's grid against every point (#1284): {f}")
        check(f["fouled"] >= 100 and f["fouledDiffer"] == 0, f"a way's kept points against made anew (#1284): {f}")
        print(f"the trams ahead from their kept places: {f['decisions']} decisions compared with the full search, {f['changed']} differ, "
              f"{f['kept']} of {f['full']} pairs looked at; from the places of one move before {f['stale']} differ")
        check(f["switched"] is True, "the trams' kept places are not the default")
        check(f["decisions"] >= 4000 and 0 < f["kept"] < f["full"] and f["changed"] == 0, f"the trams ahead from their kept places (#1438): {f}")
        check(f["stale"] >= 100, f"the comparison does not see places one move old: {f}")
        o = r["onward"]
        print(f"a tram going on to its next move: {o['asked']} asked, its place's s rounded at {o['rounded']}, "
              f"other points from that at {o['apart']}, {o['wrong']} off")
        check(o["asked"] >= 1000 and o["wrong"] == 0, f"the body from the s worked out (#1438): {o}")
        check(n["controllers"] is None or n["controllers"] >= 1, "no junction's controller runs round the player")
        check("trams on the way" in r["panel"], f"the panel: {r['panel']!r}")
        check(not errors, f"page errors: {errors[:3]}")
        print(json.dumps(r))
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f.encode("ascii", "backslashreplace").decode())
    print("the timetable's trams on the city's graph:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
