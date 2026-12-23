// SPDX-License-Identifier: AGPL-3.0-or-later
// The core of one controller per junction area (#33), a prototype: nothing in the game reads it yet
// (docs/decisions/2026-12-23-junction-controller.md, where each number's source is). No drawing, no page, no randomness.
//
// The build supplies the plan (tools/junction_plan.py): the groups with their least greens, the seconds between every
// two that conflict (`ig`), the pairs that may go together one giving way (`soft`), the stages in their turn. The core
// decides only when: how long the running stage stays and which comes next.
//
// - **The guard** (`eta`): a group starts only when every group it conflicts with has ended and its seconds have run.
//   Nothing else can start one, whatever the program wants. A walkers' green never starts while cars that turn over the
//   crossing are running: they stop, and start again LEAD s after the walkers.
// - **The turn:** the stages in their order, those nobody waits for left out. A tram's stage put in between leaves the
//   turn where it was.
// - **The limit** (`bound`): each group has the most seconds it may wait. Whatever costs others time (a stage staying past
//   its least greens, a tram's stage put in, a group joining the running stage) is done only while the rest of the turn at
//   its least greens still reaches everyone by their limit (`_fits`). The limit is never under the longest such turn from
//   any state, so the program can always keep it: no stage and no tram starves, whoever calls and however often.
// - **Two things are outside it**, counted apart: a tram still in the junction after its go (`hold`, HOLD s a go at most)
//   and a way on that is not free (`block`: a shared section, a full stop past the junction).
//
// It decides every STEP s of its own clock, so that a run does not depend on the frame rate.

export const STEP = 0.5;        // s between two decisions
export const AMBER = 3;         // s of amber after a car's green, of warning after a tram's go
export const REDAMBER = 2;      // s of red and amber before a car's green
export const LEAD = 1;          // s from the walkers' green to that of the cars turning over their crossing
export const HOLD = 10;         // s the warning of a tram still in the junction is held on, a go
export const CUT = 8;           // s of its green a stage with cars keeps from a tram that would cut it
export const STAY = 20;         // s the most a stage stays past its green for a tram on its way through
export const RETRIES = 2;       // goes offered again to a tram that did not check out
export const TARGET = { car: 120, walk: 90, tram: 0 };   // s of waiting a group may be asked for though the turn is shorter

export class JunctionCore {
  // plan: tools/junction_plan.py `plan`. prefer: 2 a tram's stage may be put in out of turn, 1 trams only shorten and
  // stretch the stages in their turn, 0 nothing for trams.
  constructor(plan, { prefer = 2, target = TARGET } = {}) {
    this.id = plan.ctl;
    this.of = plan.of ?? [plan.ctl];
    this.prefer = prefer;
    this.groups = plan.groups.map((g, i) => ({ id: g.id, i, kind: g.kind, min: g.min, button: !!g.button, assumed: !!g.assumed,
      on: false, at: -1e6, starting: false, from: 0, since: null, due: Infinity, bound: 0, calls: [], blocked: false,
      held: -1e6, stretched: 0, foes: [], under: [], over: [] }));
    this.byId = new Map(this.groups.map((g) => [g.id, g]));
    for (const [a, b, ab, ba] of plan.ig) {
      const A = this.byId.get(a), B = this.byId.get(b);
      B.foes.push({ g: A, s: ab }); A.foes.push({ g: B, s: ba });
    }
    for (const [a, b, s] of plan.soft ?? []) {   // (a turning car group, the walkers it gives way to; other pairs need nothing here)
      const A = this.byId.get(a), B = this.byId.get(b);
      if (A.kind === 'car' && B.kind === 'walk') { B.under.push({ g: A, s }); A.over.push(B); }
    }
    this.stages = plan.stages.map((s) => {
      const gs = s.groups.map((id) => this.byId.get(id));
      return { gs, has: new Set(gs), green: s.green, cars: gs.some((g) => g.kind === 'car') };
    });
    for (const g of this.groups) {
      // (what it goes without being asked: cars and walkers with no button; a tram beside cars, or where nothing that goes
      // by itself meets it, shows go to an empty track, but waits for nothing until a tram calls)
      g.always = g.kind !== 'tram' && !g.button;
    }
    for (const g of this.groups) {
      g.free = g.always || (g.kind === 'tram' && (this.stages.some((s) => s.cars && s.has.has(g)) || g.foes.every((f) => !f.g.always)));
    }
    this.now = 0;
    this.rest = 0;             // s of update() not yet decided on
    this.stage = 0;
    this.turn = 0;             // the stage that last ran in its turn
    this.since = 0;            // the clock the running stage's last group started
    this.going = false;        // the change to it is under way
    this.put = false;          // the running stage was put in for a tram
    this.owed = this.stages.map(() => 0);   // s of green a tram cut from each stage, given back in its next turn
    this.log = [];             // the last decisions (F8): { t, why, stage, for }
    this._bounds(target);
    for (const g of this.stages[0].gs) if (g.free) { g.on = true; g.at = 0; }
    for (const g of this.groups) if (g.always && !g.on) this._wait(g, 0);
  }

  // ------------------------------------------------------------ what is asked of it

  // a tram's call (ready: the clock it can go from) or a walkers' button. The same tram again moves its ready time.
  request(id, ready = this.now, who = null) {
    const g = this.byId.get(id);
    if (!g || g.always) return;
    if (g.kind !== 'tram') { if (g.since === null && !g.on) this._wait(g, this.now); return; }
    const c = who === null ? undefined : g.calls.find((x) => x.who === who);
    if (c) { if (!c.given) c.ready = ready; } else g.calls.push({ who, ready, given: false, offered: 0 });
    this._asks(g);
  }

  // a tram checked out: the one named, else the oldest (trams on one track keep their order)
  leave(id, who = null) {
    const g = this.byId.get(id), k = who === null ? 0 : g.calls.findIndex((x) => x.who === who);
    if (k >= 0) g.calls.splice(k, 1);
    this._asks(g);
  }

  // a tram that passed its stop line is still in the junction (said each step while it is)
  hold(id) { this.byId.get(id).held = this.now; }

  // a tram group's way on is taken: it is given no go (one it has runs out as the program has it). Free again, it waits
  // from then
  block(id, on) {
    const g = this.byId.get(id);
    if (g.kind !== 'tram' || g.blocked === on) return;
    g.blocked = on;
    if (on) g.starting = false; else if (g.since !== null) g.due = Math.max(g.since, this.now) + g.bound;
  }

  // ------------------------------------------------------------ what it shows

  aspect(id) {
    const g = this.byId.get(id), t = g.kind === 'tram';
    if (g.on) return t ? 'go' : 'green';
    if (g.kind !== 'walk' && this.now - g.at < AMBER) return t ? 'warn' : 'amber';
    if (g.kind === 'car' && g.starting && this.eta(g) - this.now <= REDAMBER) return 'redamber';
    return t ? 'stop' : 'red';
  }

  open(id) { const a = this.aspect(id); return a !== 'stop' && a !== 'red' && a !== 'redamber'; }
  called(id) { return this.byId.get(id).calls.length > 0; }

  // s until the group goes: 0 while it does, null before it is decided (a tram's call bar flashes the last 3)
  toGo(id) {
    const g = this.byId.get(id);
    return g.on ? 0 : g.starting ? Math.max(0, this.eta(g) - this.now) : null;
  }

  // a distant signal `s` s of run before the group's head: go is to be expected, or stop
  distant(id, s = 0) { const t = this.toGo(id); return t !== null && t <= s ? 'go' : 'stop'; }

  // for F8 and window.game: every group's aspect, wait and limit, the stage and the last decisions
  report() {
    return { id: this.id, of: this.of, now: this.now, stage: this.stage, put: this.put, ran: this.now - this.since, log: this.log,
      groups: this.groups.map((g) => ({ id: g.id, kind: g.kind, aspect: this.aspect(g.id), assumed: g.assumed, blocked: g.blocked, calls: g.calls.length,
        waits: g.since === null ? null : Math.max(0, this.now - g.since), left: g.since === null ? null : g.due - this.now, bound: g.bound })) };
  }

  // ------------------------------------------------------------ the guard

  // the clock group b may start from; Infinity while something it conflicts with goes
  eta(b) {
    let t = Math.max(b.from, this.now);
    for (const { g, s } of b.foes) t = Math.max(t, g.on ? Infinity : g.at + s);
    for (const { g, s } of b.under) t = Math.max(t, g.on ? Infinity : g.at + s);
    for (const w of b.over) if (w.starting) t = Math.max(t, this.eta(w) + LEAD); else if (w.on) t = Math.max(t, w.at + LEAD);
    return b.kind === 'car' ? Math.max(t, b.at + AMBER + REDAMBER) : t;
  }

  // ------------------------------------------------------------ the limits

  // when each group would start if the stages of `seq` ran one after another, each left once its groups had their least
  // greens. on, t: for each group whether it goes, and since when it does or does not (changed); leave: the soonest the
  // running stage is left. Every group of a stage is taken as wanted, and one on demand as first asked for in it, though
  // it went in the one before: whoever does not come only makes it shorter.
  _project(seq, on, t, leave) {
    const start = new Array(on.length).fill(Infinity), G = this.groups;
    for (let i = 0; i < on.length; i++) if (on[i]) { start[i] = t[i]; leave = Math.max(leave, t[i]); }
    for (const k of seq) {
      const { gs, has } = this.stages[k], ends = [];
      for (const g of G) if (on[g.i] && (!has.has(g) || g.over.some((w) => has.has(w) && !(on[w.i] && w.always)))) {
        ends.push(g);
        leave = Math.max(leave, t[g.i] + g.min);
      }
      for (const g of ends) { on[g.i] = false; t[g.i] = leave; }
      let last = leave;
      for (const car of [false, true]) for (const b of gs) {
        if ((on[b.i] && b.always) || (b.kind === 'car') !== car) continue;
        let s = car ? Math.max(leave + REDAMBER, t[b.i] + AMBER + REDAMBER) : leave;
        for (const f of b.foes) if (!on[f.g.i]) s = Math.max(s, t[f.g.i] + f.s);
        for (const f of b.under) if (!on[f.g.i]) s = Math.max(s, t[f.g.i] + f.s);
        for (const w of b.over) if (on[w.i]) s = Math.max(s, t[w.i] + LEAD);
        if (on[b.i]) { t[b.i] = Math.max(t[b.i], s); continue; }
        start[b.i] = Math.min(start[b.i], s);
        on[b.i] = true; t[b.i] = s;
        last = Math.max(last, s);
      }
      leave = Math.max(last, ...gs.map((g) => t[g.i]));
    }
    return start;
  }

  _round(turn) { return this.stages.map((_, i) => (turn + 1 + i) % this.stages.length); }

  // each group's limit: the longest turn at least greens that can lie before it from any state (any stage just begun, all
  // else just ended, the turn anywhere), with one tram's stage put in first, and no less than its kind's target
  _bounds(target) {
    const trams = this.stages.map((s, k) => (s.gs.some((g) => g.kind === 'tram') ? k : -1)).filter((k) => k >= 0);
    const most = this.groups.map(() => 0);
    this.stages.forEach(({ has }, i) => this.stages.forEach((_, turn) => {
      for (const first of [[], ...trams.map((k) => [k])]) {
        const on = this.groups.map((g) => has.has(g)), t = on.map(() => 0);
        for (const g of this.groups) if (on[g.i]) t[g.i] = Math.max(0, ...g.foes.map((f) => f.s), ...g.under.map((f) => f.s), g.kind === 'car' ? AMBER + REDAMBER : 0);
        for (const g of this.groups) if (on[g.i]) for (const w of g.over) if (on[w.i]) t[g.i] = Math.max(t[g.i], t[w.i] + LEAD);
        // (its own stage begun without it, a call a moment too late: it waits for the next)
        const start = this._project([...first, ...this._round(turn)], on, t, 0);
        const next = this._again(i, [...first, ...this._round(turn)]);
        this.groups.forEach((g, j) => { most[j] = Math.max(most[j], has.has(g) ? next[j] : start[j]); });
      }
    }));
    this.groups.forEach((g, j) => { g.bound = Math.max(target[g.kind], Math.ceil(most[j])); });
  }

  // when the groups of stage i, had they missed it, would go in the turn after it
  _again(i, seq) {
    const { gs, has } = this.stages[i], out = this.groups.map(() => 0);
    for (const m of gs) {
      const on = this.groups.map((g) => has.has(g) && g !== m), t = on.map(() => 0);
      for (const g of this.groups) if (on[g.i]) t[g.i] = Math.max(0, ...g.foes.map((f) => f.s), ...g.under.map((f) => f.s), g.kind === 'car' ? AMBER + REDAMBER : 0) + (g.over.length ? LEAD : 0);
      out[m.i] = this._project(seq, on, t, 0)[m.i];
    }
    return out;
  }

  // whether everyone waiting is still reached by their limit, with the stages `first` before the rest of the turn, the
  // running one left at `leave` at the soonest
  _fits(first, leave = this.now) {
    const on = this.groups.map((g) => g.on || g.starting), t = this.groups.map((g) => (g.starting ? this.eta(g) : g.at));
    const start = this._project([...first, ...this._round(this.turn)], on, t, leave);
    return this.groups.every((g) => !this._waits(g) || start[g.i] <= g.due + 1e-9);
  }

  // ------------------------------------------------------------ the program

  _waits(g) { return g.since !== null && g.since <= this.now + 1e-9 && !g.on && !g.blocked; }

  _wait(g, since) { g.since = since; g.due = since + g.bound; }

  // (a tram group waits from its first call not yet given a go)
  _asks(g) {
    let ready = Infinity;
    for (const c of g.calls) if (!c.given) ready = Math.min(ready, c.ready);
    if (g.on || ready === Infinity) { g.since = null; return; }
    if (g.since === null || g.since > this.now || ready > this.now) this._wait(g, Math.max(ready, this.now));
  }

  _end(g) {
    g.on = false; g.at = this.now; g.stretched = 0;
    if (g.always) this._wait(g, this.now);
    if (g.kind !== 'tram') return;
    // (a tram that was given this go and did not check out asks again, RETRIES times)
    for (const c of g.calls) if (c.given) { c.given = false; c.ready = this.now; }
    g.calls = g.calls.filter((c) => c.offered <= RETRIES);
    this._asks(g);
  }

  _start(g) {
    g.on = true; g.at = this.now; g.starting = false; g.since = null; g.due = Infinity;
    this._give(g);
  }

  // start whoever the guard lets start now; whether some still wait for it
  _light() {
    let busy = false;
    for (const g of this.groups) if (g.starting) if (this.eta(g) <= this.now + 1e-9) this._start(g); else busy = true;
    if (this.going) { this.since = this.now; this.going = busy; }
    return busy;
  }

  _give(g) { for (const c of g.calls) if (!c.given && c.ready <= this.now + 1e-9) { c.given = true; c.offered++; } }

  // the stage k has somebody waiting for it that does not go now
  _wanted(k) { return this.stages[k].gs.some((g) => this._waits(g)); }

  _next() { return this._round(this.turn).find((k) => this._wanted(k)) ?? null; }

  // whether every group that would end for stage k had its least green, and (cut) cars theirs from a tram
  _ripe(k, cut = false) {
    const { has } = this.stages[k];
    return this.groups.every((g) => !g.on || (has.has(g) && !this._breaks(g, has)) ||
      this.now - g.at >= (cut && g.kind === 'car' ? Math.max(g.min, CUT) : g.min) - 1e-9);
  }

  _breaks(g, has) { return g.over.some((w) => has.has(w) && !w.on && this._waits(w)); }

  // s the change to stage k takes until the tram group g of it goes
  _change(k, g) {
    const { has } = this.stages[k];
    let t = 0;
    for (const f of g.foes) t = Math.max(t, f.g.on && !has.has(f.g) ? f.s : f.g.at + f.s - this.now);
    return t;
  }

  _go(k, why, who = null) {
    const { gs, has } = this.stages[k], old = this.stages[this.stage], ran = this.now - this.since;
    if (!this.put) this.owed[this.stage] = why === 'turn' ? 0 : Math.min(old.green, Math.max(0, this.owed[this.stage] + old.green - ran));
    for (const g of this.groups) {
      if (g.starting && !has.has(g)) g.starting = false;
      if (g.on && (!has.has(g) || this._breaks(g, has))) this._end(g);
    }
    for (const g of gs) if (!g.on && !g.blocked && (g.free || g.since !== null)) { g.starting = true; g.from = this.now + (g.kind === 'car' ? REDAMBER : 0); }
    this.put = why === 'put in';
    if (!this.put) this.turn = k;
    this.stage = k;
    this.since = this.now;
    this.going = true;
    this._light();
    this._say(why === 'turn' || why === 'put in' ? why : `turn, ${why}`, who);
  }

  _say(why, who) {
    this.log.push({ t: this.now, why, stage: this.stage, for: who });
    if (this.log.length > 20) this.log.shift();
  }

  update(dt) {
    this.rest += dt;
    while (this.rest >= STEP - 1e-9) { this.rest -= STEP; this.now += STEP; this._step(); }
  }

  _step() {
    const now = this.now;
    // (a tram still in the junction: its warning goes on, and with it the limit of whoever waits)
    for (const g of this.groups) {
      if (g.on || g.kind !== 'tram' || now - g.held > STEP + 1e-9 || now - g.at > AMBER + 1e-9 || g.stretched >= HOLD) continue;
      g.stretched += STEP; g.at += STEP;
      for (const x of this.groups) if (x.since !== null && x.since <= now) x.due += STEP;
    }
    this._light();
    for (const g of this.groups) if (g.on && g.kind === 'tram' && g.calls.length) this._give(g);
    const st = this.stages[this.stage];
    // (one of this stage that asks, or is free again, joins it if the others can wait for its least green)
    for (const g of st.gs) if (this._waits(g) && !g.starting) {
      g.from = now + (g.kind === 'car' ? REDAMBER : 0);
      g.starting = true;     // (tried: cars about to turn over walkers that join start later for it)
      if (this.eta(g) === Infinity || !this._fits([])) { g.starting = false; continue; }
      this._say('joins', g.id);
    }
    if (this._light()) return;
    const next = this._next(), ran = now - this.since;
    const calls = this.prefer ? this.groups.filter((g) => g.kind === 'tram' && !g.on && !g.blocked && g.since !== null).sort((a, b) => a.since - b.since) : [];
    // (trams that wait for another stage, the first come first: put in, where everyone still keeps their limit)
    for (const g of calls) {
      const ks = this.stages.map((_, k) => k).filter((k) => this.stages[k].has.has(g));
      if (ks.every((k) => now + this._change(k, g) < g.since - 1e-9)) continue;     // (too soon: it is not ready)
      const best = ks.map((k) => [calls.filter((c) => this.stages[k].has.has(c) && c.since <= now).length + (k === next ? 0.5 : 0), k])
        .sort((a, b) => b[0] - a[0] || a[1] - b[1])[0][1];
      if (!this._ripe(best, true)) break;
      if (best === next) { this._go(best, 'for a tram', g.id); return; }
      if (this.prefer > 1 && this._fits([best])) { this._go(best, 'put in', g.id); return; }
      if (next !== null && this._ripe(next, true) && g.since <= now) { this._go(next, 'towards a tram', g.id); return; }
      break;
    }
    if (next === null) {
      // (nobody waits: it stays, unless nothing here goes by itself and something elsewhere does)
      if (!st.gs.some((g) => g.free)) {
        const k = this.stages.findIndex((s) => s.gs.some((g) => g.free));
        if (k >= 0 && this._ripe(k)) this._go(k, 'rest');
      }
      return;
    }
    if (!this._ripe(next)) return;
    const wants = this.put ? 0 : st.green + this.owed[this.stage];
    const through = this.prefer && st.gs.some((g) => g.on && g.kind === 'tram' && g.calls.length > 0 && !this.stages[next].has.has(g));
    if (ran < wants + (through ? STAY : 0) && this._fits([], now + STEP)) return;
    this._go(next, ran < wants ? 'the limit' : 'turn');
  }
}
