// SPDX-License-Identifier: AGPL-3.0-or-later
// The core of a signal controller (#33, docs/decisions/2026-12-23-junction-controller.md, where each number's source is). No
// drawing, no page, no randomness. The city's page runs today's records on it with `?core=1` (src/coreProgram.js); a plan
// for a whole junction area (tools/junction_plan.py) runs in the bench alone yet.
//
// The build supplies the plan (tools/junction_plan.py): the groups with their least greens, the seconds between every
// two that conflict (`ig`), the pairs that may go together one giving way (`soft`, `left`), the stages in their turn. The core
// decides only when: how long the running stage stays and which comes next.
//
// - **The guard** (`eta`): a group starts only when every group it conflicts with has ended and its seconds have run.
//   Nothing else can start one, whatever the program wants. A walkers' green never starts while cars that turn over the
//   crossing are running: they stop, and start again LEAD s after the walkers.
// - **The turn:** the stages in their order, those nobody waits for left out, or passed through where the limit needs it (`_turn`).
//   A tram's stage put in between leaves the turn where it was.
// - **The limit** (`bound`): each group has the most seconds it may wait. Whatever costs others time (a stage staying past
//   its least greens, a tram's stage put in, a group joining the running stage) is done only while the rest of the turn at
//   its least greens still reaches everyone by their limit (`_fits`). The limit is never under the longest such turn from
//   any state, so the program can always keep it: no stage and no tram starves, whoever calls and however often.
//   A tram's wait runs from the time it said it is ready, and from LATE s after the first such time at the latest: one that
//   puts it off again and again is still served.
// - **Cars before a tram on its own track** (`flush`, #1190) go first: their stage is put in as a tram's own would be, and
//   kept while they go, both only as far as the limits allow. **Walkers who give way to the trams** (`yields`, #1309) wait for
//   a gap between them, till their limit.
// - **Two things are outside it:** a tram still in the junction after its go (`hold`), which takes nobody more than HOLD s
//   past their limit, however many trams stand there and however often: it is held on no longer than that allows; and a way
//   on that is not free (`block`: a shared section, a full stop past the junction).
//
// **Some conflicts are left to the drivers:** cars that turn left on the full green over the tracks have it together with the
// trams, and give way to them; so do they before the street opposite. The core holds nobody for it. It names the one car
// that gives way (`givesWay`, for the traffic) and says where it is (`watch`, for the bell and the tram's driver).
//
// It decides every STEP s of its own clock and hears what was asked since the last decision then. Asked the same between the
// same two decisions, it does the same, however the time between came in updates.

export const STEP = 0.5;        // s between two decisions
export const AMBER = 3;         // s of amber after a car's green, of warning after a tram's go
export const REDAMBER = 2;      // s of red and amber before a car's green
export const LEAD = 1;          // s from the walkers' green to that of the cars turning over their crossing
export const HOLD = 10;         // s the warning of a tram still in the junction is held on, a go; and past anybody's limit
export const CUT = 8;           // s of its green a stage with cars keeps from a tram that would cut it
export const STAY = 20;         // s the most a stage stays past its green for a tram on its way through
export const LATE = 20;         // s a tram may put off the time it said it is ready before its wait counts all the same
export const EARLY = 5;         // s into its go a tram may start and still find the next junction's go (`link`)
export const RETRIES = 2;       // goes offered again to a tram that did not check out
export const TARGET = { car: 120, walk: 90, tram: 0 };   // s of waiting a group may be asked for though the turn is shorter

// What the forecast (`_project`) works on: for each group whether it goes, since when it does or does not, and when it
// would start. One set for every core, since each forecast is read before the next is made: these arrays are no garbage. (A
// change of stage still makes some: a line of the log with its reason, the calls kept when a tram's go ends.)
let ON, SINCE, START, ENDS, most = 0;
function room(n) {
  if (n <= most) return;
  most = n;
  ON = new Uint8Array(n); ENDS = new Uint8Array(n);
  SINCE = new Float64Array(n); START = new Float64Array(n);
}

export class JunctionCore {
  // plan: tools/junction_plan.py `plan`. prefer: 2 a tram's stage may be put in out of turn, 1 trams only shorten and
  // stretch the stages in their turn, 0 nothing for trams. None said: the place's own (`plan.prefer`), else 2.
  constructor(plan, { prefer = null, target = TARGET } = {}) {
    this.id = plan.ctl;
    this.of = plan.of ?? [plan.ctl];
    this.prefer = prefer ?? plan.prefer ?? 2;
    this.leads = plan.leads ?? [];
    this.groups = plan.groups.map((g, i) => ({ id: g.id, i, kind: g.kind, min: g.min, button: !!g.button, assumed: !!g.assumed, blind: !!g.blind, yields: !!g.yields, asks: !!g.asks,
      on: false, at: -1e6, starting: false, from: 0, since: null, due: Infinity, bound: 0, calls: [], blocked: false,
      held: -1e6, said: false, stretched: 0, foes: [], under: [], over: [], lefts: g.left ?? null, why: g.why ?? null, watch: [], gives: [], next: [], queue: null, queued: -1e6, shut: false }));
    this.byId = new Map(this.groups.map((g) => [g.id, g]));
    for (const g of plan.groups) for (const id of g.also ?? []) this.byId.set(id, this.byId.get(g.id));   // (a crossing two records had: one group)
    for (const [a, b, ab, ba] of plan.ig) {
      const A = this.byId.get(a), B = this.byId.get(b);
      B.foes.push({ g: A, s: ab }); A.foes.push({ g: B, s: ba });
    }
    for (const [a, b, s] of plan.soft ?? []) {   // (a turning car group, the walkers it gives way to; other pairs need nothing here)
      const A = this.byId.get(a), B = this.byId.get(b);
      if (A.kind === 'car' && B.kind === 'walk') { B.under.push({ g: A, s }); A.over.push(B); }
    }
    // (cars that turn left, whom they give way to, the m from each stop line to there, and the lanes they do on: `turns`)
    const turns = new Map(plan.groups.map((g) => [g.id, g.turns ?? []]));
    for (const [a, b, at, bt, on] of plan.left ?? []) {
      const A = this.byId.get(a), B = this.byId.get(b);
      if (B.kind === 'tram') B.watch.push({ g: A, at: bt });
      A.gives.push({ g: B, at, on: on ?? turns.get(A.id), turns: turns.get(A.id), but: [] });
    }
    // (each before the other, on other ways: where both turn, the first by its name gives way, so it is always one. Whose lanes
    // no data has, its cars that turn left do: true)
    for (const A of this.groups) for (const y of A.gives) if (y.g.id < A.id) {
      const x = y.g.gives.find((z) => z.g === A);
      if (x) y.but = x.on.length ? x.on : true;
    }
    this.stages = plan.stages.map((s) => {
      const gs = s.groups.map((id) => this.byId.get(id));
      return { gs, has: this.groups.map((g) => gs.includes(g)), green: s.green, cars: gs.some((g) => g.kind === 'car') };
    });
    this.trams = this.groups.filter((g) => g.kind === 'tram');
    room(this.groups.length);
    for (const g of this.groups) {
      // (what it goes without being asked: cars and walkers with no button; a tram beside cars, or where nothing that goes
      // by itself meets it, shows go to an empty track, but waits for nothing until a tram calls. One that `asks`, a shared
      // section's entry, never does)
      g.always = g.kind !== 'tram' && !g.button;
    }
    for (const g of this.groups) {
      g.free = g.always || (g.kind === 'tram' && !g.asks && (this.stages.some((s) => s.cars && s.has[g.i]) || g.foes.every((f) => !f.g.always)));
    }
    this.now = 0;
    this.rest = 0;             // s of update() not yet decided on
    this.stage = 0;
    this.turn = 0;             // the stage that last ran in its turn
    this.since = 0;            // the clock the running stage's last group started
    this.going = false;        // the change to it is under way
    this.put = false;          // the running stage was put in for a tram
    this.owed = this.stages.map(() => 0);   // s of green a tram cut from each stage, given back in its next turn
    this.said = false;         // a hold was said since the last update
    this.refused = 0;          // times it was asked with no time (NaN) and did nothing (F8)
    this.strange = 0;          // times a car's way was asked for that the plan has not, and it was told to give way (F8)
    this.log = [];             // the last decisions (F8): { t, why, stage, for }
    this._bounds(target);
    for (const g of this.stages[0].gs) if (g.free) { g.on = true; g.at = 0; }
    for (const g of this.groups) if (g.always && !g.on) this._wait(g, 0);
  }

  // ------------------------------------------------------------ what is asked of it

  // a tram's call (ready: the clock it can go from) or a walkers' button. The same tram again moves its ready time; calls
  // with no name are one tram's. led: a neighbour's word that one is coming (`lead`), no tram's own call.
  request(id, ready = this.now, who = null, led = false) {
    const g = this.byId.get(id);
    if (!g || g.always) return;
    if (g.kind !== 'tram') { if (g.since === null && !g.on) this._wait(g, this.now); return; }
    if (!Number.isFinite(ready)) { this.refused++; return; }
    const c = g.calls.find((x) => x.who === who);
    const at = Math.max(ready, this.now);
    if (!c) g.calls.push({ who, ready, first: at, from: at, given: false, offered: 0, led });
    else if (!c.given && (ready > this.now || c.ready > this.now)) {   // (one ready already that asks again waits on)
      c.ready = ready;
      c.first = Math.min(c.first, at);
      c.from = Math.min(at, c.first + LATE);
    }
    this._asks(g);
  }

  // the tram `who` is ready from `ready`: its calls not yet given a go move there (its doors closed, or a longer stop)
  move(who, ready = this.now) {
    for (const g of this.trams) if (g.calls.some((c) => c.who === who)) this.request(g.id, ready, who);
  }

  // a tram checked out: the one named, else the oldest (trams on one track keep their order)
  leave(id, who = null) {
    const g = this.byId.get(id);
    if (g?.kind !== 'tram') return;
    const k = g.calls.findIndex((x) => (who === null ? !x.led : x.who === who));
    if (k >= 0) g.calls.splice(k, 1);
    this._asks(g);
  }

  // the junction before gave a tram its go: it is at this group's stop line in `s` s. The group is opened for it then, whatever
  // preference the place has, and kept open EARLY s for it, as far as everyone's limit allows. A tram that started later into
  // that go may find it gone, and waits for the turn as any other
  lead(id, s, from) { this.request(id, this.now + this.rest + s, `lead ${from}`, true); }

  _led(g) { const { calls } = g; for (let i = 0; i < calls.length; i++) if (calls[i].led) return true; return false; }

  // a tram of the group is committed to the junction or still in it: said before each update() while it is, however long
  // that is. Its go runs on HOLD s past its stage's green while the others can wait; ended, its warning lasts HOLD s more
  // at most, and with it the red of whoever it meets, unless that took somebody more than HOLD s past their limit
  hold(id) {
    const g = this.byId.get(id);
    if (g?.kind === 'tram') g.said = this.said = true;
  }

  // a tram group's way on is taken: it is given no go (one it has runs out as the program has it). Free again, it waits
  // from then
  block(id, on) {
    const g = this.byId.get(id);
    if (g?.kind !== 'tram' || g.blocked === on) return;
    g.blocked = on;
    if (on) g.starting = false; else if (g.since !== null) g.due = Math.max(g.since, this.now) + g.bound;
  }

  // a tram group's go ends at the next decision, before its stage does, if it had its least green (a shared section's entry
  // behind the last tram that asked)
  close(id) {
    const g = this.byId.get(id);
    if (g?.kind === 'tram') g.shut = true;
  }

  // cars of group `car` stand on the tram group's track between a tram and its stop line: said before each update() while
  // they do. Their stage comes first, the tram's own call puts nothing in until they are gone, and a go it cannot use is not
  // kept for it. They put its wait off as its own word does, LATE s at most: the turn still reaches a tram that stands before
  // them all, with another behind
  flush(id, car) {
    const g = this.byId.get(id), f = this.byId.get(car);
    if (g?.kind === 'tram' && f?.kind === 'car') {
      g.queue = f; g.queued = this.now + this.rest;
      if (g.since !== null) g.due = Math.max(g.due, Math.min(this.now, g.since + LATE) + g.bound);
    }
  }

  _queue(g) { return g.queue !== null && this.now - g.queued <= STEP + 1e-9 ? g.queue : null; }

  // ------------------------------------------------------------ what it shows

  // (a car's red and amber never goes back to red; it lasts longer than REDAMBER only while a tram in the junction is held)
  // (null: no such group here)
  aspect(id) {
    const g = this.byId.get(id), t = g?.kind === 'tram';
    if (!g) return null;
    if (g.on) return t ? 'go' : 'green';
    if (g.kind !== 'walk' && this.now - g.at < AMBER) return t ? 'warn' : 'amber';
    if (g.kind === 'car' && this._soon(g)) return 'redamber';
    return t ? 'stop' : 'red';
  }

  // (cars about to start: they show red and amber, and nobody they turn over may still join. A tram in the junction can keep
  // them exactly REDAMBER s off for a while, so both ask it here)
  _soon(c) { return c.starting && this.eta(c) - this.now <= REDAMBER + 1e-9; }

  open(id) { const a = this.aspect(id); return a !== null && a !== 'stop' && a !== 'red' && a !== 'redamber'; }
  called(id) { return this.byId.get(id)?.calls.some((c) => !c.led) ?? false; }

  // s until the group goes: 0 while it does, null before it is decided (a tram's call bar flashes the last 3)
  toGo(id) {
    const g = this.byId.get(id);
    return !g ? null : g.on ? 0 : g.starting ? Math.max(0, this.eta(g) - this.now) : null;
  }

  // a distant signal `s` s of run before the group's head: go is to be expected, or stop
  distant(id, s = 0) { const t = this.toGo(id); return t !== null && t <= s ? 'go' : 'stop'; }

  // the streets whose cars may turn left over a tram group's way now, or are about to, and must give way to its trams:
  // [{ id, at: the m from the tram's stop line to there }]. Empty where every such turn has a green of its own
  watch(id) {
    return (this.byId.get(id)?.watch ?? []).filter(({ g }) => this.aspect(g.id) !== 'red').map(({ g, at }) => ({ id: g.id, at }));
  }

  // whom a car of the group must give way to on its way over the connector from lane `from` to lane `to`, of those that go
  // now or are about to: [{ id, at: the m from its own stop line to there, but: the other's connectors [[from, to]] whose
  // cars give way to this one instead, or true: those of its cars that turn left }]. `left`: whether it turns left, by the
  // traffic's own word. It decides where no data has the lanes. A car that says it turns left (or says nothing) where the plan
  // has lanes and no such turn gives way too, and is counted: the lanes are of another build
  givesWay(id, from, to, left = null) {
    const has = (on) => on.some(([a, b]) => a === from && b === to), out = [];
    let strange = false;
    for (const { g, at, on, turns, but } of this.byId.get(id)?.gives ?? []) {
      const known = has(on), lost = !known && !has(turns) && left !== false;
      if (lost && (on.length || turns.length || left === null)) strange = true;
      if ((known || lost) && !['stop', 'red'].includes(this.aspect(g.id))) out.push({ id: g.id, at, but });
    }
    if (strange) this.strange++;
    return out;
  }

  // for F8 and window.game: every group's aspect, wait and limit, the stage and the last decisions
  report() {
    return { id: this.id, of: this.of, now: this.now, stage: this.stage, put: this.put, ran: this.now - this.since, log: this.log, refused: this.refused, strange: this.strange,
      groups: this.groups.map((g) => ({ id: g.id, kind: g.kind, aspect: this.aspect(g.id), assumed: g.assumed, blind: g.blind, blocked: g.blocked, calls: g.calls.length,
        waits: g.since === null ? null : Math.max(0, this.now - g.since), left: g.since === null ? null : g.due - this.now, bound: g.bound,
        lefts: g.lefts, why: g.why, watch: g.watch.length ? this.watch(g.id) : null })) };
  }

  // ------------------------------------------------------------ the guard

  // the clock group b may start from; Infinity while something it conflicts with goes
  eta(b) {
    let t = Math.max(b.from, this.now);
    const { foes, under, over } = b;
    for (let i = 0; i < foes.length; i++) { const { g, s } = foes[i]; t = Math.max(t, g.on ? Infinity : g.at + s); }
    for (let i = 0; i < under.length; i++) { const { g, s } = under[i]; t = Math.max(t, g.on ? Infinity : g.at + s); }
    for (let i = 0; i < over.length; i++) {
      const w = over[i];
      if (w.starting) t = Math.max(t, this.eta(w) + LEAD); else if (w.on) t = Math.max(t, w.at + LEAD);
    }
    return b.kind === 'car' ? Math.max(t, b.at + AMBER + REDAMBER) : t;
  }

  // ------------------------------------------------------------ the limits

  // When each group would start (START) if stage `first` (-1: none) and then the turn after stage `turn` ran one after
  // another, each left once its groups had their least greens. From ON, SINCE: for each group whether it goes, and since
  // when it does or does not (changed); leave: the soonest the running stage is left. Every group of a stage is taken as
  // wanted, and one on demand as first asked for in it, though it went in the one before: whoever does not come only
  // makes it shorter. A stage left out does not always: a group it would have ended goes on, and clears later (`_turn`).
  _project(first, turn, leave) {
    const G = this.groups, n = G.length, S = this.stages, m = S.length;
    for (let i = 0; i < n; i++) {
      START[i] = ON[i] ? SINCE[i] : Infinity;
      if (ON[i]) leave = Math.max(leave, SINCE[i]);
    }
    for (let q = first < 0 ? 1 : 0; q <= m; q++) {
      const { gs, has } = S[q ? (turn + q) % m : first];
      for (let i = 0; i < n; i++) {
        ENDS[i] = ON[i] && (!has[i] || this._yields(G[i], has)) ? 1 : 0;
        if (ENDS[i]) leave = Math.max(leave, SINCE[i] + G[i].min);
      }
      for (let i = 0; i < n; i++) if (ENDS[i]) { ON[i] = 0; SINCE[i] = leave; }
      let last = leave + STEP;    // (one change a decision, though the stage could be left at once)
      for (let cars = 0; cars < 2; cars++) for (let k = 0; k < gs.length; k++) {
        const b = gs[k], i = b.i, { foes, under, over } = b;
        if ((ON[i] && b.always) || (b.kind === 'car') !== (cars === 1)) continue;
        let s = cars ? Math.max(leave + REDAMBER, SINCE[i] + AMBER + REDAMBER) : leave;
        for (let j = 0; j < foes.length; j++) { const f = foes[j], x = f.g.i; if (!ON[x]) s = Math.max(s, SINCE[x] + f.s); }
        for (let j = 0; j < under.length; j++) { const f = under[j], x = f.g.i; if (!ON[x]) s = Math.max(s, SINCE[x] + f.s); }
        for (let j = 0; j < over.length; j++) { const x = over[j].i; if (ON[x]) s = Math.max(s, SINCE[x] + LEAD); }
        if (ON[i]) { SINCE[i] = Math.max(SINCE[i], s); continue; }
        START[i] = Math.min(START[i], s);
        ON[i] = 1; SINCE[i] = s;
        last = Math.max(last, s);
      }
      leave = last;
      for (let k = 0; k < gs.length; k++) leave = Math.max(leave, SINCE[gs[k].i]);
    }
  }

  // (in the forecast) whether cars that go must stop for walkers of a stage who start under them
  _yields(g, has) {
    const { over } = g;
    for (let j = 0; j < over.length; j++) { const w = over[j]; if (has[w.i] && !(ON[w.i] && w.always)) return true; }
    return false;
  }

  // each group's limit: the longest turn at least greens that can lie before it from any state (any stage just begun, all
  // else just ended, the turn anywhere), with one tram's stage put in first, and no less than its kind's target
  _bounds(target) {
    const G = this.groups, S = this.stages, longest = G.map(() => 0), firsts = [-1];
    S.forEach((s, k) => { if (s.gs.some((g) => g.kind === 'tram')) firsts.push(k); });
    // (stage i just begun, without group `but`: that one missed it, a call a moment too late, and waits for the next)
    const from = (i, but, first, turn) => {
      for (const g of G) {
        ON[g.i] = S[i].has[g.i] && g !== but ? 1 : 0;
        SINCE[g.i] = ON[g.i] ? Math.max(0, ...g.foes.map((f) => f.s), ...g.under.map((f) => f.s), g.kind === 'car' ? AMBER + REDAMBER : 0) : 0;
      }
      // (turning cars after the walkers of the stage, who wait themselves till those cars have cleared; without `but` a second more)
      for (const g of G) if (ON[g.i] && g.over.length) {
        if (but) SINCE[g.i] += LEAD;
        for (const w of g.over) if (ON[w.i]) SINCE[g.i] = Math.max(SINCE[g.i], SINCE[w.i] + LEAD);
      }
      this._project(first, turn, 0);
    };
    for (let i = 0; i < S.length; i++) for (let turn = 0; turn < S.length; turn++) for (const first of firsts) {
      from(i, null, first, turn);
      for (const g of G) if (!S[i].has[g.i]) longest[g.i] = Math.max(longest[g.i], START[g.i]);
      for (const g of S[i].gs) { from(i, g, first, turn); longest[g.i] = Math.max(longest[g.i], START[g.i]); }
    }
    for (const g of G) g.bound = Math.max(target[g.kind], Math.ceil(longest[g.i]));
  }

  // whether everyone waiting is still reached by their limit and `past` s, with stage `first` (-1: none) before the turn
  // after stage `turn`, the running one left at `leave` at the soonest
  _fits(first, leave, turn = this.turn, past = 0) {
    const G = this.groups;
    for (let i = 0; i < G.length; i++) {
      const g = G[i];
      ON[i] = g.on || g.starting ? 1 : 0;
      SINCE[i] = g.starting ? this.eta(g) : g.at;
    }
    this._project(first, turn, leave);
    for (let i = 0; i < G.length; i++) if (this._waits(G[i]) && START[i] > G[i].due + past + 1e-9) return false;
    return true;
  }

  // ------------------------------------------------------------ the program

  _waits(g) { return g.since !== null && g.since <= this.now + 1e-9 && !g.on && !g.blocked; }

  _wait(g, since) { g.since = since; g.due = since + g.bound; }

  // (a tram group waits from its first call not yet given a go)
  _asks(g) {
    let ready = Infinity;
    for (const c of g.calls) if (!c.given) ready = Math.min(ready, c.from);
    if (g.on || ready === Infinity) { g.since = null; return; }
    if (g.since === null || g.since > this.now || ready > this.now) this._wait(g, Math.max(ready, this.now));
  }

  _end(g) {
    g.on = false; g.at = this.now; g.stretched = 0;
    if (g.always) this._wait(g, this.now);
    if (g.kind !== 'tram') return;
    // (a tram that was given this go and did not check out asks again, RETRIES times)
    // (one not ready yet had its chance with this go: its wait begins anew)
    for (const c of g.calls) {
      if (c.given) { c.given = false; c.ready = this.now; }
      c.first = c.from = Math.max(c.ready, this.now);
    }
    g.calls = g.calls.filter((c) => c.offered <= (c.led ? 0 : RETRIES));
    this._asks(g);
  }

  _start(g) {
    g.on = true; g.at = this.now; g.starting = false; g.since = null; g.due = Infinity;
    this._give(g);
  }

  // start whoever the guard lets start now; whether some still wait for it
  _light() {
    let busy = false;
    const G = this.groups;
    for (let i = 0; i < G.length; i++) { const g = G[i]; if (g.starting) if (this.eta(g) <= this.now + 1e-9) this._start(g); else busy = true; }
    if (this.going) { this.since = this.now; this.going = busy; }
    return busy;
  }

  _give(g) {
    const { calls, next } = g;
    for (let i = 0; i < calls.length; i++) {
      const c = calls[i];
      if (c.given || c.ready > this.now + 1e-9) continue;
      c.given = true; c.offered++;
      if (!c.led && this.now - g.at <= EARLY + 1e-9) for (let j = 0; j < next.length; j++) next[j].core.lead(next[j].id, next[j].s, g.id);
    }
  }

  // the stage k has somebody waiting for it that does not go now
  _wanted(k) {
    const { gs } = this.stages[k];
    for (let i = 0; i < gs.length; i++) if (this._waits(gs[i])) return true;
    return false;
  }

  // the next stage in the turn that somebody waits for (-1: none)
  _next() {
    const n = this.stages.length;
    for (let q = 1; q <= n; q++) { const k = (this.turn + q) % n; if (this._wanted(k)) return k; }
    return -1;
  }

  // whether every group that would end for stage k had its least green, and (cut) cars theirs from a tram
  _ripe(k, cut) {
    const { has } = this.stages[k], G = this.groups;
    for (let i = 0; i < G.length; i++) {
      const g = G[i];
      if (g.on && (!has[i] || this._breaks(g, has)) && this.now - g.at < (cut && g.kind === 'car' ? Math.max(g.min, CUT) : g.min) - 1e-9) return false;
    }
    return true;
  }

  _breaks(g, has) {
    const { over } = g;
    for (let j = 0; j < over.length; j++) { const w = over[j]; if (has[w.i] && !w.on && this._waits(w)) return true; }
    return false;
  }

  // cars that turn over the walkers g show red and amber already: they go, and the walkers wait for the next time
  _readied(g) {
    const { under } = g;
    for (let j = 0; j < under.length; j++) if (this._soon(under[j].g)) return true;
    return false;
  }

  // s the change to stage k takes until the tram group g of it goes
  _change(k, g) {
    const { has } = this.stages[k], { foes } = g;
    let t = 0;
    for (let j = 0; j < foes.length; j++) { const f = foes[j]; t = Math.max(t, f.g.on && !has[f.g.i] ? f.s : f.g.at + f.s - this.now); }
    return t;
  }

  // the tram group that waits for another stage and called next after `last` (null: the first)
  _caller(last) {
    const { trams } = this;
    let c = null;
    for (let i = 0; i < trams.length; i++) {
      const g = trams[i];
      if (g.on || g.blocked || g.since === null || (last && (g.since < last.since || (g.since === last.since && g.i <= last.i)))) continue;
      if (c === null || g.since < c.since) c = g;
    }
    return c;
  }

  // the stage in which the cars f queued before a tram of group g go, one where the tram goes too before the others, the next
  // in the turn before its equals
  _stageOf(f, g, next) {
    let best = -1, top = -1;
    for (let k = 0; k < this.stages.length; k++) {
      const { has } = this.stages[k], n = (has[g.i] ? 2 : 0) + (k === next ? 1 : 0);
      if (has[f.i] && n > top) { top = n; best = k; }
    }
    return best;
  }

  // the stage k is wanted by nobody but walkers who give way to the trams, and a tram has called
  _gives(k) {
    const { gs } = this.stages[k], { trams } = this;
    for (let i = 0; i < gs.length; i++) if (!gs[i].yields && this._waits(gs[i])) return false;
    for (let i = 0; i < trams.length; i++) if (trams[i].calls.length) return true;
    return false;
  }

  // the stage that serves tram group g and the most others that wait, the next in the turn before its equals; -1 while
  // it is too soon to change to any
  _stageFor(g, next) {
    const { stages, trams } = this;
    let best = -1, top = -1, due = false;
    for (let k = 0; k < stages.length; k++) {
      const { has } = stages[k];
      if (!has[g.i]) continue;
      if (this.now + this._change(k, g) >= g.since - 1e-9) due = true;
      let n = k === next ? 0.5 : 0;
      for (let i = 0; i < trams.length; i++) { const c = trams[i]; if (has[c.i] && !c.on && !c.blocked && c.since !== null && c.since <= this.now) n++; }
      if (n > top) { top = n; best = k; }
    }
    return due ? best : -1;
  }

  // On to stage `next` of the turn. The stages between, which nobody waits for, are left out once the change can be made
  // (somebody may ask for one of them till it is): whoever would end in them ends now or goes on in `next`, so nobody waits
  // longer for it. While it cannot, the turn passes through them as soon as it can wait no more: whoever does not go there
  // ends and clears now, as the forecast counted on.
  _turn(next, why, who = null) {
    const n = this.stages.length, { now } = this;
    while (!this._ripe(next, false)) {
      const k = (this.turn + 1) % n;
      if (k === next || !this._ripe(k, false) || this._fits(-1, now + STEP)) return;
      this._go(k, 'passes', who);
      if (this.going) return;
      next = this._next();
    }
    this._go(next, why, who);
  }

  _go(k, why, who = null) {
    const { gs, has } = this.stages[k], old = this.stages[this.stage], ran = this.now - this.since;
    if (!this.put) this.owed[this.stage] = why === 'turn' ? 0 : Math.min(old.green, Math.max(0, this.owed[this.stage] + old.green - ran));
    for (const g of this.groups) {
      if (g.starting && !has[g.i]) g.starting = false;
      if (g.on && (!has[g.i] || this._breaks(g, has))) this._end(g);
    }
    for (const g of gs) if (!g.on && !g.blocked && (g.free || g.since !== null)) { g.starting = true; g.from = this.now + (g.kind === 'car' ? REDAMBER : 0); }
    this.put = why === 'put in' || why === 'passes';    // (left as soon as somebody else may go)
    if (why !== 'put in') this.turn = k;
    this.stage = k;
    this.since = this.now;
    this.going = true;
    this._light();
    this._say(why === 'turn' || this.put ? why : `turn, ${why}`, who);
  }

  _say(why, who) {
    this.log.push({ t: this.now, why, stage: this.stage, for: who });
    if (this.log.length > 20) this.log.shift();
  }

  update(dt) {
    if (!(dt >= 0 && dt < Infinity)) { this.refused++; return; }
    this.rest += dt;
    if (this.said) {   // (to the end of what this update covers, which may be many decisions or none)
      this.said = false;
      for (const g of this.trams) if (g.said) { g.said = false; g.held = this.now + this.rest; }
    }
    while (this.rest >= STEP - 1e-9) { this.rest -= STEP; this.now += STEP; this._step(); }
  }

  _step() {
    const now = this.now, { groups: G, trams } = this;
    // (a tram still in the junction: its warning goes on. Nobody's limit moves for it: the time comes off what the program
    // may still give away, then HOLD s come on top, and no more)
    for (let i = 0; i < trams.length; i++) {
      const g = trams[i];
      if (g.on || now > g.held + 1e-6 || now - g.at > AMBER + 1e-9 || g.stretched >= HOLD) continue;
      g.at += STEP;
      if (this._fits(-1, now, this.turn, HOLD)) g.stretched += STEP; else g.at -= STEP;
    }
    // (a neighbour's word holds EARLY s past the time it named, or past the go where that comes later: LATE s at most)
    for (let i = 0; i < trams.length; i++) {
      const g = trams[i], { calls } = g;
      for (let k = calls.length - 1; k >= 0; k--) if (calls[k].led && now > (g.on ? Math.max(calls[k].ready, g.at) + EARLY : calls[k].ready + LATE)) { calls.splice(k, 1); this._asks(g); }
    }
    for (let i = 0; i < trams.length; i++) {
      const g = trams[i];
      if (g.shut && g.on && now - g.at >= g.min - 1e-9) this._end(g);
      g.shut = false;
    }
    this._light();
    for (let i = 0; i < trams.length; i++) if (trams[i].on && trams[i].calls.length) this._give(trams[i]);
    const st = this.stages[this.stage], { gs } = st;
    // (one of this stage that asks, or is free again, joins it if the others can wait for its least green)
    for (let i = 0; i < gs.length; i++) {
      const g = gs[i];
      if (g.starting || !this._waits(g) || this._readied(g)) continue;
      g.from = now + (g.kind === 'car' ? REDAMBER : 0);
      g.starting = true;     // (tried: cars about to turn over walkers that join start later for it)
      if (this.eta(g) === Infinity || !this._fits(-1, now)) { g.starting = false; continue; }
      this._say('joins', g.id);
    }
    if (this._light()) return;
    const next = this._next(), ran = now - this.since;
    // (cars before a tram on its own track: their stage first, on the terms of a tram's own)
    for (let i = 0; i < trams.length; i++) {
      const g = trams[i], f = this._queue(g);
      if (f === null || f.on || f.starting || !this.prefer) continue;
      const best = this._stageOf(f, g, next);
      if (best < 0 || best === this.stage || !this._ripe(best, true)) continue;
      if (best === next) { this._turn(best, 'for a tram', g.id); return; }
      if (this.prefer > 1 && this._fits(best, now)) { this._go(best, 'put in', g.id); return; }
    }
    // (trams that wait for another stage, the first come first: put in, where everyone still keeps their limit)
    for (let g = this._caller(null); g; g = this._caller(g)) {
      const prefer = this._led(g) ? 2 : this.prefer;
      if (!prefer || this._queue(g) !== null) continue;
      const best = this._stageFor(g, next);
      if (best < 0) continue;     // (too soon: it is not ready)
      if (!this._ripe(best, true)) break;
      if (best === next) { this._turn(best, 'for a tram', g.id); return; }
      if (prefer > 1 && this._fits(best, now)) { this._go(best, 'put in', g.id); return; }
      if (next >= 0 && this._ripe(next, true) && g.since <= now) { this._turn(next, 'towards a tram', g.id); return; }
      break;
    }
    if (next < 0) {
      // (nobody waits: it stays, unless nothing here goes by itself and something elsewhere does)
      for (let i = 0; i < gs.length; i++) if (gs[i].free) return;
      const k = this.stages.findIndex((s) => s.gs.some((g) => g.free));
      if (k >= 0 && this._ripe(k, false)) this._go(k, 'rest');
      return;
    }
    if (this._gives(next) && this._fits(-1, now + STEP)) return;
    const wants = this.put ? 0 : st.green + this.owed[this.stage];
    let more = 0;    // (s for a tram on its way through)
    for (let i = 0; i < trams.length; i++) {
      const g = trams[i], f = this._queue(g);
      if (f !== null) { if (f.on && !this.stages[next].has[f.i] && this.prefer) more = Math.max(more, STAY); if (!f.on) continue; }
      if (g.on && !this.stages[next].has[g.i]) more = Math.max(more, g.calls.length && (this.prefer || this._led(g)) ? STAY : now <= g.held + 1e-6 ? HOLD : 0);
    }
    if (ran < wants + more && this._fits(-1, now + STEP)) return;
    this._turn(next, ran < wants ? 'the limit' : 'turn');
  }
}

// Neighbours timed for one go (the plans' `leads`: [[tram group, the next junction, its tram group, s from go to its stop line]]):
// a go of the first with a tram tells the second. Once for all the cores of a page. Returns how many it linked.
export function link(cores) {
  const by = new Map(cores.map((c) => [c.id, c]));
  let n = 0;
  for (const c of cores) for (const [a, ctl, b, s] of c.leads) {
    const g = c.byId.get(a), core = by.get(ctl);
    if (g && core?.byId.has(b)) { g.next.push({ core, id: b, s }); n++; }
  }
  return n;
}
