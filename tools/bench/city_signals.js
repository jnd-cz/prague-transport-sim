// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): a run of the timetable on the city's page driven by the autopilot through its
// first trip, and what its signals did (#1195). In the page (`?line=city&trip=…&day=…&seed=N`, after loading):
//   const { run } = await import('/tools/bench/city_signals.js'); await run()
// Counted as the line game's checks count them, so the two stand side by side: `held` the seconds standing or under
// 1.5 m/s by what the autopilot stopped for (tools/bench/stops.js `held`: signal, tram, none; the last 30 m into a stop
// left out, and a stretch's time only from when the tram moves off: a stand at a head just past the stop it served,
// before it moved, is the stop's; a shared section's entry head is `gauntlet`, as the line game's single track),
// `heldAll` the same with those stands, `passedAtStop` our heads passed at stop (the game's penalty,
// tools/bench/redruns.js ourSignalPenalty) and `othersAtStop` the timetable's trams' (redruns' redRuns).
// Besides: `signals` the heads passed, `metStop` those the tram stood at (under 0.1 m/s within 15 m, the head not at
// go), `waits` the seconds at each of them, `byHand` calls by hand (no call lit after 10 s; every tram's), `overlaps`
// the seconds two trams near stood or drove one inside another on one track (ours among them), `conflictsOpen` the
// seconds two conflicting groups of one controller were open together, `lateMax` the most a near tram was behind its
// timetable (`latest`: which, and what held it), `otherWaits` the longest stands of the others at a head, `crossHeld`
// the seconds the others stood before a tram on a merging or crossing track, `servedBehind` the stops one of them
// served standing behind another on the platform, `collisions` ours with another tram, and the run's stops as the
// page's test reads them.
// And what every controller that ran did (`signalWatch`, #33): `all` the trams' waits at every head, ours and the others',
// `reds` the longest red a car's, a walkers' and a tram's head showed, `caught` who stood in a junction when somebody else's go
// began, `stepMs` the controllers' own time.
// opts: `secs` of the game's time at most; `untilRed`: it ends with our tram standing at a head at stop.

// What the controllers round the player do, whichever program runs them (#33), looked at every half second:
// - `all`: { passed: heads passed by every tram near, ours too, stood: s they stood at one, over60: such stands }, the mean wait;
// - `reds`: by kind the longest [s, controller, group, x, y]: a car's head not at green, a walkers' the same (one with a button
//   from the press), a tram's a tram standing at it;
// - `caught`: when a group goes, the cars on their way through and the walkers on the crossing that a group it conflicts with let in,
//   past the meeting point or not: { starts, car, walk, worst: [[controller, how many]] };
// - `limits`, of the core alone (null on today's program, which has none): by kind the longest `wait` since it was asked (a tram's
//   since it was ready) and the most anybody was `over` their own limit, each [s, controller, group]. A way on that is taken
//   (`blocked`) is not counted: the core cannot shorten it. HOLD s over is what a tram still in the junction may cost;
// - `ours`: our own waits of 5 s and more since ready, on the core: { g, ctl, s, why: the program as the wait began, then as the go came };
// - `still`: the ten longest stands of a tram near, ours too, with 2 min and more held by something else than its stop: { who, s, from: the clock, x, y, why: s by
//   reason (the timetable's own words, the autopilot's of ours), by: the trams it stood behind or for };
// - `stepMs`: ms of the controllers' step for a second of the game.
function signalWatch(A) {
  const J = A.junctions, T = A.trams, R = A.ride, X = A.traffic?.traffic, at = new Map(J.recs.map((r) => [r.rec.ctl, r]));
  const since = new Map(), open = new Map(), long = { car: [], walk: [], tram: [] }, stood = new Map(), were = new Map();
  const limits = J.program?.runs === 'core' ? Object.fromEntries(['tram', 'car', 'walk'].map((k) => [k, { wait: [0], over: [0] }])) : null, ours = [];
  let mine = null;
  const caught = { starts: 0, car: 0, walk: 0 }, where = new Map(), all = { passed: 0, stood: 0, over60: 0 };
  const still = [], stands = new Map();
  const stand = (who, name, x, y, v, why, by) => {
    let k = stands.get(who);
    if (v >= 0.1) { if (k?.s >= 120) still.push(k); stands.delete(who); return; }
    if (!k) stands.set(who, k = { who: name, s: 0, from: Math.round(J.clock), x: Math.round(x), y: Math.round(y), why: {}, by: [] });
    if (!why || why === 'stop' || why === 'rest') return;   // (at its stop or its terminus by the timetable)
    k.s += 0.5; k.why[why] = (k.why[why] ?? 0) + 0.5;
    if (by && !k.by.includes(by) && k.by.length < 5) k.by.push(by);
  };
  let last = -Infinity, ms = 0, secs = 0;
  const keep = (kind, s, ctl, g) => {
    const L = long[kind], k = L.findIndex((x) => x[2] === g);
    if (k >= 0) { if (L[k][0] < s) L[k][0] = s; } else if (L.length < 5 || L.at(-1)[0] < s) { const r = at.get(ctl); L.push([s, ctl, g, Math.round(r?.x), Math.round(r?.y)]); }
    L.sort((a, b) => b[0] - a[0]);
    if (L.length > 5) L.length = 5;
  };
  const step = J.step;
  J.step = (dt) => { const t = performance.now(); step.call(J, dt); ms += performance.now() - t; secs += dt; };
  // (one tram: its heads passed since the last look, its stand at the next: the s it stands at red with nothing said of why, one
  // stand till it is past the head, so a go it cannot use parts it in no two. Only the first at the line: 15 m)
  const tram = (who, route, s, v) => {
    const w = were.get(who), b = J.bind(route);
    if (w && w.route === route) for (const x of b.signals) if (x.s > w.s && x.s <= s) all.passed++;
    were.set(who, { route, s });
    const x = b.signals.find((q) => q.s > s), here = x && x.s - s < 15 && v < 0.1 && J.aspect(x) !== 'go' ? x : null, k = stood.get(who);
    if (k && k.x !== x) { all.stood += k.s; if (k.s > 60) all.over60++; keep('tram', k.s, k.x.ctl, k.x.g); stood.delete(who); }
    if (here) { const q = stood.get(who); if (q) q.s += 0.5; else stood.set(who, { x: here, s: 0.5 }); }
  };
  return {
    look() {
      if (J.clock - last < 0.5 - 1e-9) return;
      last = J.clock;
      tram('us', R.route, R.s, A.tram.v);
      const p = R.at(R.s);
      stand('us', 'ours', p[0], p[1], A.tram.v, A.pilot?.stopWhy);
      if (T) for (const [v, n] of T.near) { const q = T._xy(n.R, n.place.s); stand(v, `${v.line}/${v.run}`, q[0], q[1], n.v, n.why, n.by?.line ? `${n.by.line}/${n.by.run}` : n.by === 'us' ? 'ours' : null); }
      if (T) for (const [v, n] of T.near) tram(v, n.R, n.place.s, n.v);
      if (limits) {
        for (const c of J.ctl.values()) for (const g of c.J.groups) if (g.since !== null && !g.blocked && !g.assumed) {
          const L = limits[g.kind], wait = c.J.now - g.since, over = c.J.now - g.due;
          if (wait > L.wait[0]) L.wait = [wait, c.J.ctl, g.id];
          if (over > L.over[0]) L.over = [over, c.J.ctl, g.id];
        }
        const x = J.bind(R.route).signals.find((q) => q.s > R.s), c = x && J.ctl.get(x.ctl), g = c?.J.byId.get(x.g), waits = g && g.since !== null && g.since <= c.J.now;
        if (mine && (!waits || mine.g !== x.g)) { mine.why.push(mine.J.describe(mine.g)); delete mine.J; if (mine.s >= 5) ours.push(mine); mine = null; }
        if (waits) { mine ??= { g: x.g, ctl: x.ctl, s: 0, why: [c.J.describe(x.g)], J: c.J }; mine.s = c.J.now - g.since; }
      }
      for (const c of J.ctl.values()) for (const g of c.J.groups) {
        const key = `${c.born}|${g.id}`, on = c.J.open(g.id), a = c.J.aspect(g.id);
        if (g.kind !== 'tram' && at.has(c.J.ctl) && !g.id.includes('~')) {   // (a street or a crossing assumed has no head)
          const waits = a !== 'green' && (!g.button || c.J.waiting(g.id) > 0);
          if (!waits) since.delete(key); else if (!since.has(key)) since.set(key, J.clock); else keep(g.kind, J.clock - since.get(key), c.J.ctl, g.id);
        }
        if (on && open.get(key) === false) {
          const foes = c.J.conf.get(g.id);
          caught.starts++;
          let n = 0;
          if (X) for (const q of X.cars) if (q.active && q.conn && q.lane?.light?.J?.ctl === c.J.ctl && foes.has(q.lane.light.group)) { caught.car++; n++; }
          if (X) for (const w of X.walkers) if (w.walk?.cross && !w.waitKerb && w.walk.cross.groups.some((i) => foes.has(i))) { caught.walk++; n++; }
          if (n) where.set(c.J.ctl, (where.get(c.J.ctl) ?? 0) + n);
        }
        open.set(key, on);
      }
    },
    result() {
      J.step = step;
      for (const [who, k] of stood) { all.stood += k.s; if (k.s > 60) all.over60++; keep('tram', k.s, k.x.ctl, k.x.g); stood.delete(who); }
      return { program: { ...J.program }, all, reds: long, caught: { ...caught, worst: [...where].sort((a, b) => b[1] - a[1]).slice(0, 5) }, limits, ours, still: still.concat([...stands.values()].filter((k) => k.s >= 120)).sort((a, b) => b.s - a.s).slice(0, 10), stepMs: +(ms / Math.max(1, secs)).toFixed(2) };
    },
  };
}

export async function run({ h = 1 / 30, chunk = 600, limit = 400000, secs = Infinity, untilRed = false } = {}) {
  const A = window.ride, G = A.game, R = A.ride, L = R.line, T = A.trams, J = A.junctions;
  if (!L || !G.onRun) throw new Error('no run on this page');
  if (!J) throw new Error('no junctions on this page (data/city.junctions.json)');
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  A.pilot = new Autopilot();
  const goal = L.s0 + L.rec.trips[0].s1 - 1, t0 = G.clock, s0 = R.s, wall = performance.now();
  const res = { trip: L.rec.trips[0].id, line: L.rec.trips[0].line, from: L.rec.trips[0].from, to: L.rec.trips[0].to, km: 0, minutes: 0,
    signals: 0, metStop: 0, waits: [], held: {}, heldAll: {}, passedAtStop: 0, othersAtStop: 0, byHand: 0, overlaps: 0, conflictsOpen: 0, latest: null,
    lateMax: 0, crossHeld: 0, servedBehind: 0, collisions: 0, nearMax: 0, controllers: 0, otherWaits: [], aspects: {}, atRed: false, done: false };
  const watch = signalWatch(A);
  const stood = new Map(); // a signal's key -> s it stood there
  let atSection = 0;
  let steps = 0, lastSecond = -Infinity, curTo = null, moved = false;
  const hand = J.stand;
  // (a call by hand: the request stand() makes)
  J.stand = (sig, who, dt) => { const c = J.ctl.get(sig.ctl), was = c ? c.J.called(sig.g) : true; hand.call(J, sig, who, dt); if (c && !was && c.J.called(sig.g)) res.byHand++; };
  const one = () => {
    const prev = R.s;
    A.step(h);
    steps++;
    watch.look();
    const tr = A.tram, p = A.pilot, st = G.stops[G.nextStop];
    for (const sig of G.signals) if (prev < sig.s && R.s >= sig.s) res.signals++;
    const nx = G.signals.find((x) => x.s > R.s);
    if (nx && nx.s - R.s < 150) res.aspects[nx.state] = (res.aspects[nx.state] || 0) + 1;
    res.atRed = !!nx && nx.state === 'stop' && nx.s - R.s < 15 && tr.v < 0.1;
    if (nx && nx.state !== 'go' && nx.s - R.s < 15 && tr.v < 0.1) {
      stood.set(nx.key, (stood.get(nx.key) || 0) + h);
      if (nx.jn?.section) atSection += h;   // (a shared section's entry head, #1218)
    }
    // (the stretch to a stop begins once the stop before it is served; its time held counts from when the tram moves
    // off, as tools/bench/stops.js counts it)
    const to = st && st.served ? G.stops[G.nextStop + 1] : st;
    if (to !== curTo) { curTo = to; moved = false; }
    if (tr.v > 0.3) moved = true;
    if (tr.v < 1.5 && p) {
      let why = p.stopWhy ?? 'none';
      // (a shared section's entry head apart, as the line game's single track: `gauntlet`)
      if (why === 'signal' && nx?.jn?.section) why = 'gauntlet';
      const into = (x) => why === 'stop' && x && p.stopAtS != null && Math.abs(p.stopAtS - x.target) < 1 && x.target - R.s < 30;
      if (!into(st)) res.heldAll[why] = (res.heldAll[why] || 0) + h;
      if (moved && !into(to)) res.held[why] = (res.held[why] || 0) + h;
    }
    if (T) {
      res.nearMax = Math.max(res.nearMax, T.near.size);
      for (const [v, n] of T.near) {
        if ((n.late || 0) > res.lateMax) { res.lateMax = n.late; res.latest = `${v.line}/${v.run} ${n.move.kind}, held by ${n.why}`; }
        // (its stand at a head: the longest are kept)
        if (n.why === 'cross' && n.v < 0.1) res.crossHeld += h;
        if (n.why === 'signal' && n.v < 0.1) n.benchStood = (n.benchStood || 0) + h;
        else if (n.benchStood) { res.otherWaits.push(Math.round(n.benchStood)); n.benchStood = 0; }
      }
    }
    if (G.clock - lastSecond >= 1) {
      lastSecond = G.clock;
      // (any two near trams, or one and ours, one inside another on one track)
      if (T) {
        const all = [...T.near.values()].map((n) => ({ R: n.R, s: n.place.s, l: n.place.length })).concat([{ R: R.route, s: R.s, l: tr.length }]);
        let hit = false;
        for (const a of all) for (const b of all) {
          if (a === b) continue;
          const f = T._sOn(T._along(a.R), b.R, b.s);
          if (f !== null && f > a.s - a.l + 0.3 && f < a.s - 0.3) hit = true;
        }
        if (hit) res.overlaps++;
      }
      // (two conflicting groups of a controller open together)
      for (const c of J.ctl.values()) for (const [a, m] of c.J.conf) for (const b of m.keys()) if (a < b && c.J.open(a) && c.J.open(b)) res.conflictsOpen++;
    }
    res.controllers = Math.max(res.controllers, J.ctl.size);
    if (T) for (const n of T.near.values()) if (n.served) { res.servedBehind += n.served; n.served = 0; }
  };
  // Deliver network tiles at the same steps on every run, independent of how often the page draws.
  const X = A.traffic, auto = X?.feed?.auto;
  if (X?.feed) X.feed.auto = false;
  try {
    drive: while (steps < limit) {
      if (X?.feed) await X.feed.sync(...X.traffic.focus());
      for (let k = 0; k < chunk && steps < limit; k++) {
        if (R.s >= goal || !G.onRun || G.finished) { res.done = R.s >= goal || G.finished; break drive; }
        if (G.clock - t0 >= secs || (untilRed && res.atRed)) break drive;
        one();
      }
      await new Promise((r) => setTimeout(r, 0));
    }
  } finally {
    if (X?.feed) X.feed.auto = auto;
    J.stand = hand;
  }
  Object.assign(res, watch.result());
  const stops = G.stops.filter((x) => x.done && x.trip === 0);
  res.km = +((R.s - s0) / 1000).toFixed(2);
  res.minutes = +((G.clock - t0) / 60).toFixed(1);
  res.metStop = stood.size;
  res.waits = [...stood.values()].map((v) => Math.round(v));
  res.waitsAt = Object.fromEntries([...stood].map(([k, v]) => [k, Math.round(v)]));
  res.atSection = Math.round(atSection);
  res.waitSum = Math.round([...stood.values()].reduce((a, v) => a + v, 0));
  res.held = Object.fromEntries(Object.entries(res.held).map(([k, v]) => [k, Math.round(v)]));
  res.heldAll = Object.fromEntries(Object.entries(res.heldAll).map(([k, v]) => [k, Math.round(v)]));
  res.passedAtStop = G.signalsPassed.length;
  res.othersAtStop = T ? T.redRuns.length : 0;
  res.others = T ? T.redRuns.slice(0, 8) : [];
  res.otherWaits = res.otherWaits.sort((a, b) => b - a).slice(0, 8);
  res.lateMax = Math.round(res.lateMax);
  res.crossHeld = Math.round(res.crossHeld);
  res.collisions = G.collisions || 0;
  res.stops = { done: stops.length, served: stops.filter((x) => x.served).length, needed: stops.filter((x) => !x.request).length };
  const devs = G.log.filter((x) => x.dev !== undefined).map((x) => x.dev);
  res.devMean = devs.length ? Math.round(devs.reduce((a, v) => a + v, 0) / devs.length) : null;
  res.devMax = devs.length ? Math.round(Math.max(...devs)) : null;
  res.score = Math.round(G.score);
  res.penalties = G.penalties;
  res.atS = Math.round(R.s - L.s0);
  res.pilotWhy = A.pilot?.stopWhy ?? null;
  res.wallS = Math.round((performance.now() - wall) / 1000);
  return res;
}
