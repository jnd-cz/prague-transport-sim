// SPDX-License-Identifier: AGPL-3.0-or-later
// Runs junction plans (tools/junction_plan.py) through an hour of trams and walkers, on src/junctionCore.js or on
// today's src/junction.js, and checks each step against the plan, not against the controller's word (#33).
// For tools/junction_core.py and tools/test_junction_core.py, which open it in a page.
import { JunctionCore, STEP, HOLD, LATE, REDAMBER } from '/src/junctionCore.js';
import { Junction } from '/src/junction.js';
import { alone } from '/src/cityJunctions.js';
import { rng } from '/src/random.js';

const PASS = 3;       // s from the go to a waiting tram's front over the stop line
const WAY = 6;        // s more till it checks out
const DT = 0.25;

// today's controllers of an area behind the core's calls: each of its records its own program, started a random while ago.
// (a street's left turns with a green of their own, `{group}:left`, are its one group there)
class Today {
  constructor(recs, rand) {
    this.J = recs.map((r) => new Junction(alone(r), { sections: false }));
    this.of = new Map();
    for (const j of this.J) for (const g of j.groups) this.of.set(g.id, j);
    for (const j of this.J) for (let t = 75 * rand(); t > 0; t -= DT) j.update(DT);
  }
  update(dt) { for (const j of this.J) j.update(dt); }
  later() {}
  call(id, ahead, who) { const j = this.of.get(id); if (j) j.request(id, j.clock + ahead, who); }
  leave(id) { this.of.get(id)?.leave(id); }
  hold() {}
  on(id) { const o = id.replace(/:left$/, ''), j = this.of.get(o); return !j || j.green.has(o); }
  has(id) { return this.of.has(id.replace(/:left$/, '')); }
}

class Core extends JunctionCore {
  call(id, ahead, who) { this.request(id, this.now + this.rest + ahead, who); }
  later(who, ahead) { this.move(who, this.now + this.rest + ahead); }
  on(id) { return this.byId.get(id).on; }
  has(id) { return this.byId.has(id); }
}

// One plan for `t` s. trams: calls an hour of each tram group (by id), each `ahead` s before the tram is there, or `flood`: every tram group always has a tram
// calling, half of which cannot use their go, some of which stand in the junction after it, some of which say again and
// again that they are ready in a second, walkers always at their buttons and ways on blocked now and then; `holdAll`: every
// tram group is said to have a tram in the junction all the time. Returns { bad: [what broke], waits: { kind: [s] }, worst: { kind: [s, id] },
// both: s two groups that conflict were open together, by kinds (near: those of the plan's `close` pairs), clears: starts too soon after another's end, puts,
// passes: trams that went, watched: those with cars that may turn left over their way then }.
export function drive(plan, { t = 3600, seed = 1, trams = {}, walkers = 60, flood = false, holdAll = false, ahead: lead = 20, today = null, prefer = 2, target } = {}) {
  const rand = rng(seed), kind = new Map(plan.groups.map((g) => [g.id, g.kind]));
  const C = today ? new Today(today, rand) : new Core(plan, { prefer, ...(target ? { target } : {}) });
  // (a crossing two of today's records have is one group of the plan: its button is that of the record measured)
  const pressed = today && new Map(today.flatMap((r) => r.groups.map((g) => [g.id, !!g.button])));
  const G = plan.groups.filter((g) => C.has(g.id)).map((g) => (today && g.kind === 'walk' ? { ...g, button: pressed.get(g.id) } : g)).map((g) => ({ ...g, was: C.on(g.id), at: C.on(g.id) ? 0 : -1e6, since: C.on(g.id) || g.kind === 'tram' || g.button ? null : 0,
    next: Infinity, queue: [], freed: 0, blocked: false, shown: null, ready: null, held: 0 }));
  const by = new Map(G.map((g) => [g.id, g])), out = { bad: [], waits: { car: [], walk: [], tram: [] }, worst: {}, both: {}, near: {}, clears: {}, puts: 0, green: {}, over: 0, held: 0, passes: 0, watched: 0 };
  const bad = (...x) => { if (out.bad.length < 20) out.bad.push([plan.ctl, seed, +now.toFixed(2), ...x]); };
  const pairs = plan.ig.map(([a, b, ab, ba]) => [by.get(a), by.get(b), ab, ba]).filter(([a, b]) => a && b);
  const soft = (plan.soft ?? []).map(([a, b]) => [by.get(a), by.get(b)]).filter(([a, b]) => a && b);
  const foes = new Map(G.map((g) => [g.id, []]));
  for (const [a, b, ab, ba] of pairs) { foes.get(b.id).push([a, ab]); foes.get(a.id).push([b, ba]); }
  const close = new Set(plan.close ?? []);
  const key = (a, b) => [a.kind, b.kind].sort().join('-');
  const gap = (g) => { const n = trams[g.id] ?? 0; return flood ? 5 * rand() : n > 0 ? -Math.log(1 - rand()) * 3600 / n : Infinity; };
  let now = 0, n = 0, puts = -1;
  let held = 0;      // s so far that trams still in the junction took from everybody (the same second, however many are held)
  for (const g of G) if (g.kind === 'tram') g.next = gap(g); else if (g.button) g.next = flood ? 0 : -Math.log(1 - rand()) * walkers;
  const waited = (g, s, since, id = g.id) => {   // (since: `held` as the wait began)
    out.waits[g.kind].push(s);
    if (s > (out.worst[g.kind]?.[0] ?? -1)) out.worst[g.kind] = [s, id];
    if (today) return;
    const { bound } = C.byId.get(g.id), past = s - STEP - bound;   // (a call between two decisions is heard at the next)
    if (bound) out.over = Math.max(out.over, (s - STEP) / bound);
    out.held = Math.max(out.held, past);
    // (past its limit no longer than trams in the junction were held while it waited, and HOLD at most, however many)
    if (past > Math.min(HOLD, held - since) + 1e-6) bad('waited past its limit', g.id, s, bound, held - since);
  };
  while (now < t - 1e-9) {
    // the trams and the walkers
    for (const g of G) {
      if (g.next <= now) {
        if (g.kind === 'tram') {
          const ahead = flood ? 20 * rand() : lead, who = `${g.id}#${n++}`;
          g.queue.push({ who, ready: now + ahead, from: now + ahead, first: now + ahead, late: flood && rand() < 0.2 ? now + 60 * rand() : 0, lame: flood && rand() < 0.5, line: null, out: Infinity });
          C.call(g.id, ahead, who);
          g.next = now + gap(g) + (flood ? 10 * rand() : 0);
          if (g.queue.length > 3) g.next = now + 30;
        } else if (!C.on(g.id)) {
          C.call(g.id, 0, null);
          if (g.since === null) { g.since = now; g.held = held; }
          g.next = now + (flood ? 1 : -Math.log(1 - rand()) * walkers);
        } else g.next = now + 1;
      }
      for (const q of g.queue) if (q.late > now && !q.met && q.line === null && q.ready > now) {   // (its stop takes longer)
        q.ready = now + 1; q.from = Math.min(q.ready, q.first + LATE);
        C.later(q.who, 1);
      }
      const q = g.queue[0];
      if (q) {
        // (the first waiting tram goes PASS s into the go it finds, and is out WAY s later; a lame one stands there a while)
        if (q.line === null && C.on(g.id) && q.ready <= now) q.line = now + PASS * (q.stood ? 1 : 0.2);
        if (q.line !== null && q.out === Infinity) {
          if (!C.on(g.id)) { q.line = null; if (!g.told) g.told = 0; }
          else if (now >= q.line && !(q.lame && now < q.ready + 90)) { q.out = now + WAY; out.passes++; if (!today && C.watch(g.id).length) out.watched++; }
        }
        if (q.line === null && q.ready <= now) q.stood = true;
        // (past the line as its go ends: the intergreen is for it. Slower than that, it holds the junction)
        if (flood && q.out < Infinity && !C.on(g.id)) { if (rand() < 0.02) q.out += 2; C.hold(g.id); }
        if (now >= q.out) { C.leave(g.id, today ? undefined : q.who); g.queue.shift(); }
        else if (q.line === null && q.ready <= now && !today && !C.byId.get(g.id).calls.some((c) => c.who === q.who)) C.call(g.id, 0, q.who);   // (its go gone by RETRIES times: the driver asks again)
        else if (q.line === null && q.ready <= now && today && !C.of.get(g.id).called(g.id)) C.call(g.id, 0, q.who);
      }
    }
    if (flood && !today && rand() < 0.005 && plan.groups.some((g) => g.kind === 'tram')) {
      const ts = G.filter((g) => g.kind === 'tram'), g = ts[Math.floor(rand() * ts.length)];
      g.blocked = !g.blocked;
      C.block(g.id, g.blocked);
    } else if (flood && !today) for (const g of G) if (g.blocked && rand() < 0.01) { g.blocked = false; C.block(g.id, false); }
    if (holdAll) for (const g of G) if (g.kind === 'tram') C.hold(g.id);
    const before = today ? null : new Map(G.map((g) => [g.id, C.byId.get(g.id).at])), long = today ? [] : C.trams.map((g) => g.stretched);
    C.update(DT);
    now += DT;
    const was = held;
    if (!today && C.trams.some((g, i) => g.stretched > long[i])) held += STEP;
    // what it did, by the plan's own conflicts
    for (const g of G) {
      const on = C.on(g.id);
      if (on && !g.was) {
        for (const [f, s] of foes.get(g.id)) if (!f.was && !C.on(f.id) && now - f.at < s - 1e-6) {
          const k = `${f.kind}-${g.kind}`;
          out.clears[k] = (out.clears[k] || 0) + 1;
          if (!today) bad('started too soon', f.id, g.id, now - f.at, s);
        }
        if (!today) for (const [c, w] of soft) if (w === g && c.was && C.on(c.id)) bad('walkers start under turning cars', c.id, w.id);
        g.at = now;
      }
      if (!on && g.was) {
        if (!today && now - g.at < g.min - 1e-6) bad('green too short', g.id, now - g.at, g.min);
        g.at = now;
        for (const q of g.queue) if (!q.met && q.ready > now) q.first = q.from = q.ready;   // (it had its chance with this go)
        if (g.kind !== 'tram' && !g.button) { g.since = now; g.held = held; }
      }
      if (!today && !on && C.byId.get(g.id).at > before.get(g.id) && !g.was && g.kind === 'tram') g.at = C.byId.get(g.id).at;   // (its warning held on)
      if (on) out.green[g.id] = (out.green[g.id] || 0) + DT;
    }
    if (!today) for (const g of G) {
      if (C.byId.get(g.id).stretched > HOLD) bad('held on too long', g.id);
      // (a car's head: amber after its green; red and amber before it, REDAMBER s, and never back to red)
      if (g.kind !== 'car') continue;
      const a = C.aspect(g.id);
      if (a === g.shown) continue;
      if (a === 'redamber') g.ready = now;
      if (a === 'green' && g.shown !== null && (g.shown !== 'redamber' || now - g.ready < REDAMBER - 1e-6)) bad('green without its red and amber', g.id, g.shown);
      if (a === 'red' && g.shown === 'redamber') bad('red and amber taken back', g.id);
      if (g.shown === 'green' && a !== 'amber') bad('no amber after a green', g.id, a);
      g.shown = a;
    }
    for (const g of G) {
      const on = C.on(g.id);
      if (g.blocked) { g.freed = now; g.held = held; if (g.since !== null) g.since = now; }
      if (on && g.since !== null) { waited(g, now - g.since, g.held); g.since = null; }
      g.was = on;
      // (each tram, from the time it was ready to the first go it finds)
      for (const q of g.queue) {
        if (q.met || q.from > now) continue;
        if (q.held === undefined || g.blocked) q.held = was;
        if (on && !g.blocked) { q.met = true; waited(g, Math.max(0, now - Math.max(q.from, g.freed)), q.held); }
      }
    }
    for (const [a, b] of pairs) if (a.was && b.was) {
      const k = key(a, b);
      out.both[k] = (out.both[k] || 0) + DT;
      if (close.has(`${a.id}|${b.id}`)) out.near[k] = (out.near[k] || 0) + DT;
      if (!today) bad('conflicting groups open together', a.id, b.id);
    }
    if (!today && C.log.length && C.log.at(-1).why === 'put in' && C.log.at(-1).t !== puts) { puts = C.log.at(-1).t; out.puts++; }
  }
  for (const g of G) if (g.since !== null && !g.blocked) waited(g, now - g.since, g.held, `${g.id} (not yet)`);
  for (const g of G) for (const q of g.queue) if (!q.met && q.from < now && !g.blocked) waited(g, now - Math.max(q.from, g.freed), q.held ?? held, `${g.id} (not yet)`);
  out.stages = today ? C.J.map((j) => j.stages.length) : [plan.stages.length];
  out.bounds = today ? null : Object.fromEntries(C.groups.map((g) => [g.id, g.bound]));
  return out;
}

// Every plan's core at 60 updates a second, its trams calling 20 s ahead and out 25 s after: what a page would run, for the
// profilers. Returns { step(s): runs s seconds of the game }.
export function city(plans, seed = 5) {
  const rand = rng(seed), C = plans.map((p) => new JunctionCore(p)), trams = [];
  plans.forEach((p, i) => { for (const g of p.groups) if (g.kind === 'tram' && p.trips?.[g.id]) trams.push({ C: C[i], id: g.id, rate: p.trips[g.id] * 0.07 / 3600, next: 0, out: Infinity, who: 0 }); });
  for (const t of trams) t.next = -Math.log(1 - rand()) / t.rate;
  let now = 0, n = 0;
  return { step(s) {
    for (const end = now + s; now < end; now += 1 / 60) {
      for (let i = 0; i < trams.length; i++) {
        const t = trams[i];
        if (t.out <= now) { t.C.leave(t.id, t.who); t.out = Infinity; t.next = now - Math.log(1 - rand()) / t.rate; }
        else if (t.next <= now) { t.who = ++n; t.C.request(t.id, now + 20, t.who); t.out = now + 45; t.next = Infinity; }
      }
      for (let i = 0; i < C.length; i++) C[i].update(1 / 60);
    }
  } };
}

export { STEP };
