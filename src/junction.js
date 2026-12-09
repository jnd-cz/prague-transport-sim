// SPDX-License-Identifier: AGPL-3.0-or-later
// One controller per junction (#33): the signal groups of one junction's tram, car and walkers' heads, run by one
// program for every line through it. Apart from drawing and from the traffic (no Three.js, no randomness): the game and
// the benches drive it by update(dt) and request(), and read each group's aspect.
//
// It reads a controller's record as tools/junctions.py writes it (data/city.junctions.json): `ctl` (the road junction's
// lowest OSM node, the maintainer's answer on #33, 2026-12-06), `groups` [{ id, kind: 'tram' | 'car' | 'walk', button,
// before }] and `conflicts` [[a, b, m, m]]: two groups whose movements meet, each one's metres from its stop line to
// where they first do.
//
// The program:
// - **Stages** are sets of groups that may go together: no two of a stage conflict. Built greedily, the tram groups
//   first (each its own stage unless it goes with one already made), then cars and walkers into the first stage they
//   fit, each stage then filled with every group that fits it (a group may go in several stages).
// - **Intergreens** from the conflicts (the German RiLSA's form, as ČSN 73 6021 takes it): the group that ends clears
//   the meeting point, its distance and its own length at its clearing speed, after its amber (cars) or the tram's
//   warning; the one that starts reaches it at its entering speed. At least ALL_RED s of red between.
// - **Cycle:** the stages in turn, each its share of `cycle` s and at least its groups' MIN_GREEN.
// - **Tram priority:** a tram's request (its call, 140 m before the head today, src/game.js) cuts the stage running
//   once it had its minimum and jumps to the tram's stage; the turn then goes on after the stage that was cut, so a
//   tram calling again and again starves no stage (#1160). A tram at the stop before the junction asks with the time it
//   will be ready to leave (its departure, the maintainer on #33, 2026-11-26: "let the tram go as soon as it closes door
//   and would start moving"; a tram late or off its timetable leaves once its passengers are off and on, a fixed
//   delay, the maintainer on #33, 2026-12-08): the cut waits until the change-over ends at that time, not before, so the
//   cross street keeps its green while the tram dwells. A tram committed to the junction holds its stage up to PHASE_HOLD s,
//   or, its go already ended, its warning as long (the groups that meet it starting as much later).
// - **Go to an empty track:** a tram group that goes in a stage beside a car flow it does not meet shows go whenever
//   that stage runs, called or not (the maintainer on #33, 2026-12-07: most Prague junctions do so, as a tram detector
//   is not wholly reliable and a tram may stand past it and miss its call; keeping the tram's go costs nothing where the
//   flows do not cross).
// - **On demand:** walkers with a button, and a tram group that meets every car flow (a stage of its own), go only when
//   asked. A request while its stage runs starts the group in it, the stage lasting its minimum more; a stage of none
//   but such groups is skipped while nobody asks. With nothing else wanted the program goes back to its first stage and
//   rests there: a crossing with no car rests on the trams' go until a walker asks, as src/game.js's on-demand crossings.
// - **Check-out** (by default; `checkout: false` for a junction with no detector where the tram leaves it): each
//   tram's call is its own, kept in the order the trams checked in. It stays lit (called(), the head's call bar) until
//   that tram checks out (leave() takes the oldest: trams on one track cannot overtake). A tram that checks in while
//   the one before it is still in the junction keeps its call when the first checks out. A green that ended with a
//   tram not checked out is offered again, RETRIES times more, before its call is dropped (the maintainer on #33,
//   2026-12-07; how Prague's controllers count it is still to be found out). With no detector, one go per call.
// - **Trolley wire contacts** (the record's `contacts`, tools/junctions.py; the maintainer on #33, 2026-12-08): pulse()
//   is one current collector passing one, anonymous, so a 2×T3 checks in and out twice (its second collector checks in
//   only as it leaves the stop) and its two calls are two. A check-in of several groups (heads at one stop line) is one
//   call to each: the tram's way is known only when it checks out, and its calls to the others are withdrawn then. A check-out of several groups (past a merging switch) is the
//   group's that goes now, else the one whose go ended last.

export const AMBER = 3;        // s of amber after a car's green; a tram head's warning (src/game.js 'warn') as long
export const REDAMBER = 2;     // s of red and amber before a car's green (src/traffic.js lightAspect)
export const ALL_RED = 1;      // s: the least red between two conflicting groups
export const PHASE_HOLD = 10;  // s: the most a stage is held for a committed tram (src/game.js)
export const MIN_GREEN = { tram: 5, car: 8, walk: 6 };
export const RETRIES = 2;     // greens offered again to a call with no check-out, before it is dropped
const LENGTH = { tram: 15, car: 5, walk: 0 };       // m: a T3's length, a car's; walkers clear by their path
const CLEAR = { tram: 5, car: 10, walk: 1.2 };      // m/s through the meeting point after the end of its green
const ENTER = { tram: 4, car: 8, walk: 1.2 };       // m/s to it from the stop line at the start of green
const WIDE = { tram: 2.6, car: 2, walk: 3 };        // m across: past the meeting point by this before it is clear


export class Junction {
  constructor(rec, { cycle = 75, clock = 0, checkout = true } = {}) {
    this.ctl = rec.ctl;
    this.groups = rec.groups.map((g) => ({ ...g }));
    this.byId = new Map(this.groups.map((g) => [g.id, g]));
    this.conf = new Map(this.groups.map((g) => [g.id, new Map()]));
    for (const [a, b, da, db] of rec.conflicts) {
      if (!this.byId.has(a) || !this.byId.has(b)) continue;
      this.conf.get(a).set(b, [da, db]);
      this.conf.get(b).set(a, [db, da]);
    }
    this.hasCars = this.groups.some((g) => g.kind === 'car');
    this.stages = this._stages();
    // (the tram groups that go beside a car flow: go to an empty track there)
    this.besideCars = new Set();
    for (const st of this.stages) {
      if (st.groups.some((id) => this.byId.get(id).kind === 'car')) for (const id of st.trams) this.besideCars.add(id);
    }
    this.checkout = checkout;
    // (checkout: tram group id -> its trams' calls in the order they checked in, each { ready, who, offered, waiting }:
    // asking for a green, or given one (offered greens so far) and not checked out yet)
    this.calls = new Map();
    this.contacts = new Map((rec.contacts ?? []).map((c) => [c.id, c]));
    this.pulses = 0;           // (a tag for each check-in of several groups)
    this.cycle = cycle;
    this.share = this._shares();
    this.clock = clock;
    this.requests = new Map(); // group id -> the clock it is ready from (checkout: its first waiting tram's)
    this.holds = new Map();    // group id -> the clock it last asked to be held
    this.held = 0;             // s the running stage was held
    this.stretched = new Map(); // tram group id -> s its last go's warning was held on
    this.green = new Set(this.stages[0].groups.filter((id) => !this._onDemand(id)));
    this.endedAt = new Map();  // group id -> the clock its last green ended (its amber, the tram's warning, began)
    this.ending = new Map();   // group id -> the clock its green ended, while its amber or warning lasts
    this.starting = new Map(); // group id -> the clock it goes green
    this.stage = 0;
    this.turn = 0;             // the stage that last ran in its turn (a tram's cut-in leaves it where it was, #1160)
    this.stageSince = clock;
    this.until = clock;        // the running stage lasts at least till then (a group started in it had its minimum)
    this.next = null;          // the stage changed to
  }

  // the seconds from the end of `a`'s green (its amber, the tram's warning) to the start of `b`'s, or null where
  // they do not conflict
  intergreen(a, b) {
    const c = this.conf.get(a)?.get(b);
    if (!c) return null;
    const A = this.byId.get(a), B = this.byId.get(b);
    const clear = (c[0] + LENGTH[A.kind] + WIDE[B.kind]) / CLEAR[A.kind];
    const enter = c[1] / ENTER[B.kind];
    const amber = A.kind === 'walk' ? 0 : AMBER;
    return amber + Math.max(ALL_RED, clear - enter);
  }

  _stages() {
    const order = { tram: 0, car: 1, walk: 2 };
    const gs = [...this.groups].sort((a, b) => order[a.kind] - order[b.kind] || (a.id < b.id ? -1 : 1));
    const fits = (st, g) => st.every((id) => id !== g.id && !this.conf.get(g.id).has(id));
    const stages = [];
    for (const g of gs) {
      const st = stages.find((s) => fits(s, g));
      if (st) st.push(g.id); else stages.push([g.id]);
    }
    for (const st of stages) for (const g of gs) if (!st.includes(g.id) && fits(st, g)) st.push(g.id);
    return stages.map((ids) => ({ groups: ids, trams: ids.filter((id) => this.byId.get(id).kind === 'tram') }));
  }

  _shares() {
    const n = this.stages.length, change = n * (AMBER + 2 * ALL_RED);
    return this.stages.map((st) => Math.max(this._minGreen(st), (this.cycle - change) / n));
  }

  _minGreen(st) {
    return Math.max(...st.groups.map((id) => MIN_GREEN[this.byId.get(id).kind]));
  }

  // a group that goes only when asked: walkers' with a button; a tram's that meets every car flow
  _onDemand(id) {
    const g = this.byId.get(id);
    return !!g.button || (g.kind === 'tram' && this.hasCars && !this.besideCars.has(id));
  }

  _counted(id) {
    return this.checkout && this.byId.get(id)?.kind === 'tram';
  }

  // (checkout: the group's request from its first waiting tram; a group with no call left forgotten)
  _sync(id) {
    const cs = this.calls.get(id) ?? [];
    let ready = Infinity;
    for (const c of cs) if (c.waiting) ready = Math.min(ready, c.ready);
    if (ready < Infinity) this.requests.set(id, ready); else this.requests.delete(id);
    if (!cs.length) this.calls.delete(id);
  }

  // a green given to the group: its request dropped, or (checkout) each tram ready by now counted as offered it, its
  // call kept until it checks out
  _served(id, now = this.clock) {
    if (!this._counted(id)) { this.requests.delete(id); return; }
    const cs = this.calls.get(id);
    if (!cs) return;
    for (const c of cs) if (c.waiting && c.ready <= now + 1e-9) { c.waiting = false; c.offered++; }
    this._sync(id);
  }

  // (checkout: the group's green ended; each tram given it and not checked out asks again, RETRIES times, then its
  // call is dropped)
  _missed(id, now) {
    const cs = this.calls.get(id);
    if (!cs) return;
    for (let i = cs.length - 1; i >= 0; i--) {
      const c = cs[i];
      if (c.waiting) continue;
      if (c.offered <= RETRIES) { c.waiting = true; c.ready = now; } else cs.splice(i, 1);
    }
    this._sync(id);
  }

  // a tram passed the group's check-out detector: the oldest call is done (trams on one track keep their order)
  leave(id) {
    if (!this._counted(id)) { this.requests.delete(id); return; }
    const c = this.calls.get(id)?.shift();
    this._sync(id);
    // (a check-in of several groups: the tram went this way, the others' calls of it withdrawn)
    if (c?.tag != null) for (const [other, xs] of [...this.calls]) {
      const keep = xs.filter((x) => x.tag !== c.tag);
      if (keep.length !== xs.length) { this.calls.set(other, keep); this._sync(other); }
    }
  }

  // whether a group's call is registered (a tram head's call bar lit): asked and not yet served, checked out or dropped
  called(id) {
    return this.requests.has(id) || this.calls.has(id);
  }

  // the trams whose calls the group holds (checkout), asking or not yet checked out
  waiting(id) {
    return this.calls.get(id)?.length ?? (this.requests.has(id) ? 1 : 0);
  }

  // whether group id asks to go now (a request ready by then)
  _asks(id, now = this.clock) {
    return (this.requests.get(id) ?? Infinity) <= now + 1e-9;
  }

  // whether stage k has anyone for it: a stage of none but groups on demand waits for one of them to ask
  _wanted(k) {
    return this.stages[k].groups.some((id) => !this._onDemand(id) || this._asks(id));
  }

  // a tram's call (ready: the clock it can go from, its departure at the stop before; now where omitted) or a walker's
  // button: the group asks for its stage. With checkout each call is one more tram, unless `who` names a tram that
  // already called (its ready time moved: it reached the stop before after checking in)
  request(id, ready = this.clock, who = null, tag = null) {
    if (!this.byId.has(id)) return;
    if (!this._counted(id)) { this.requests.set(id, Math.min(this.requests.get(id) ?? Infinity, ready)); return; }
    const cs = this.calls.get(id) ?? [];
    const c = who !== null ? cs.find((x) => x.who === who) : null;
    if (c) { if (c.waiting) c.ready = ready; } else cs.push({ ready, who, tag, offered: 0, waiting: true });
    this.calls.set(id, cs);
    this._sync(id);
  }

  // a current collector passed trolley wire contact `cid` (ready: for a check-in, the clock the tram can go from; who:
  // the game's name for the tram, which the contact does not know, only to move its ready time by move()):
  // the groups it called, or the group it checked out of
  pulse(cid, ready = this.clock, who = null) {
    const c = this.contacts.get(cid);
    if (!c) return null;
    const gs = c.groups.filter((id) => this.byId.has(id));
    if (c.kind === 'in') {
      const tag = gs.length > 1 ? ++this.pulses : null;
      for (const id of gs) {
        this.request(id, ready, null, tag);
        const cs = this.calls.get(id);
        if (who !== null && cs) cs[cs.length - 1].who = who;   // (each collector its own call, the tram named on it)
      }
      return gs;
    }
    if (!this.checkout) return null;
    const id = this._checkedOut(gs);
    if (id !== null) this.leave(id);
    return id;
  }

  // the tram `who` is ready from `ready` (it closed its doors, or will at its departure): its waiting calls move there
  move(who, ready = this.clock) {
    for (const [id, cs] of this.calls) {
      let hit = false;
      for (const c of cs) if (c.who === who && c.waiting) { c.ready = ready; hit = true; }
      if (hit) this._sync(id);
    }
  }

  // (which of a check-out's groups, with a call, a collector came from: the one that goes now, else the one whose go
  // ended last; a tram clears the junction after its warning, when its call already asks again)
  _checkedOut(gs) {
    let best = null, score = -Infinity;
    for (const id of gs) {
      if (!this.calls.get(id)?.length) continue;
      const s = this.open(id) ? Infinity : this.endedAt.get(id) ?? -1e9;
      if (s > score) { best = id; score = s; }
    }
    return best;
  }

  // a tram committed to the junction (too close to stop when its warning comes): its stage held, PHASE_HOLD s at most
  hold(id) {
    if (this.byId.has(id)) this.holds.set(id, this.clock);
  }

  // the clock group b may go green from: every group it conflicts with cleared, by their intergreens from the end of
  // their green (those still green clear from now), and at least `from`
  _greenFrom(b, from) {
    let at = from;
    for (const [a] of this.conf.get(b)) {
      const end = this.green.has(a) ? from : this.endedAt.get(a);
      if (end !== undefined) at = Math.max(at, end + this.intergreen(a, b));
    }
    return at;
  }

  // the seconds a change from the running stage to stage k takes until the last group it starts is green
  _changeTime(k, now) {
    let t = 0;
    const to = new Set(this.stages[k].groups);
    for (const b of to) {
      if (this.green.has(b) || (this._onDemand(b) && !this.requests.has(b))) continue;
      let at = now;
      for (const [a] of this.conf.get(b)) {
        const end = this.green.has(a) && !to.has(a) ? now : this.endedAt.get(a);
        if (end !== undefined) at = Math.max(at, end + this.intergreen(a, b));
      }
      t = Math.max(t, at - now);
    }
    return t;
  }

  update(dt) {
    this.clock += dt;
    const now = this.clock;
    // (a tram held as its go ended, committed to the junction: its warning lasts on, PHASE_HOLD s at most a go, and the
    // groups that meet it start as much later; it may still be in the junction then, src/lineJunctions.js)
    for (const [id, t] of this.ending) {
      if (this.byId.get(id).kind !== 'tram' || now - (this.holds.get(id) ?? -Infinity) >= 0.5) continue;
      const used = this.stretched.get(id) ?? 0;
      if (used >= PHASE_HOLD) continue;
      this.stretched.set(id, used + dt);
      this.ending.set(id, t + dt);
      this.endedAt.set(id, this.endedAt.get(id) + dt);
      for (const [b] of this.conf.get(id)) if (this.starting.has(b)) this.starting.set(b, this.starting.get(b) + dt);
    }
    this._tick(now);
    if (this.next !== null) return;
    const st = this.stages[this.stage], ran = now - this.stageSince;
    // (a group of this stage on demand that asks now goes within it, the stage lasting its minimum more)
    for (const id of st.groups) {
      if (this.green.has(id) || this.starting.has(id)) { if (this.green.has(id)) this._served(id); continue; }
      if (!this._asks(id, now)) continue;
      const at = this._greenFrom(id, now);
      this.starting.set(id, at);
      this.until = Math.max(this.until, at + MIN_GREEN[this.byId.get(id).kind]);
    }
    // (a committed tram of this stage holds it)
    const holding = st.trams.some((id) => this.green.has(id) && now - (this.holds.get(id) ?? -Infinity) < 0.5);
    if (holding && this.held < PHASE_HOLD && ran >= this.share[this.stage]) { this.held += dt; return; }
    if (now < this.until || this.starting.size) return;
    // (a tram asking for another stage: cut this one once it had its minimum, timed so the change ends when the tram is
    // ready; else on in turn)
    let want = null;
    for (const [id, ready] of this.requests) {
      if (this.byId.get(id).kind !== 'tram' || st.groups.includes(id)) continue;
      const k = this.stages.findIndex((s) => s.groups.includes(id));
      if (ran >= this._minGreen(st) && now + this._changeTime(k, now) >= ready) { want = k; break; }
    }
    if (want === null && ran >= this.share[this.stage]) {
      // (in turn from the stage whose turn it last was, not from the running one: a tram's cut-in is no turn. From the
      // tram's stage, a tram that could not use its go, behind a car held at the same stop line, cut each next stage
      // again with its call still open, and the program ran its first two stages only; the car's stage, the seventh,
      // never came: line 9 s 20296, seed 2, the tram stood for good, #1160)
      const n = this.stages.length;
      for (let i = 1; i <= n; i++) {
        const k = (this.turn + i) % n;
        if (k !== this.stage && this._wanted(k)) { want = k; break; }
      }
      // (none: back to the first stage, unless this one is still wanted)
      if (want === null && this.stage !== 0 && !this._wanted(this.stage)) want = 0;
      this.turn = want ?? this.stage;
    }
    if (want !== null && want !== this.stage) this._begin(want, now);
  }

  _begin(k, now) {
    const to = new Set(this.stages[k].groups);
    for (const id of [...this.green]) if (!to.has(id)) {
      this.green.delete(id);
      this.ending.set(id, now);
      this.endedAt.set(id, now);
      if (this._counted(id)) this._missed(id, now);
    }
    for (const id of [...this.starting.keys()]) if (!to.has(id)) this.starting.delete(id);
    for (const b of to) {
      if (this.green.has(b) || this.starting.has(b) || (this._onDemand(b) && !this._asks(b, now))) continue;
      this.starting.set(b, this._greenFrom(b, now));
    }
    this.next = k;
    this._tick(now);
  }

  _tick(now) {
    for (const [id, t] of this.ending) {
      const end = this.byId.get(id).kind === 'walk' ? 0 : AMBER;
      if (now - t >= end) this.ending.delete(id);
    }
    for (const [id, t] of this.starting) {
      if (now >= t - 1e-9 && !this.ending.has(id)) {
        this.starting.delete(id);
        this.green.add(id);
        this.stretched.delete(id);
        this._served(id);
      }
    }
    if (this.next !== null && this.starting.size === 0 && this.ending.size === 0) {
      this.stage = this.next;
      this.next = null;
      this.stageSince = now;
      this.until = now;
      this.held = 0;
      for (const id of this.stages[this.stage].groups) if (this.green.has(id)) this._served(id);
    }
  }

  // what a group shows: a tram head 'go' | 'warn' | 'stop'; a car head 'green' | 'amber' | 'red' | 'redamber'; a walkers'
  // head 'green' | 'red'
  aspect(id) {
    const g = this.byId.get(id);
    if (this.green.has(id)) return g.kind === 'tram' ? 'go' : 'green';
    if (this.ending.has(id)) return g.kind === 'tram' ? 'warn' : g.kind === 'car' ? 'amber' : 'red';
    const s = this.starting.get(id);
    if (g.kind === 'car' && s !== undefined && s - this.clock <= REDAMBER) return 'redamber';
    return g.kind === 'tram' ? 'stop' : 'red';
  }

  // whether a group may move into the junction now (its go, green, warning or amber)
  open(id) {
    return this.green.has(id) || (this.ending.has(id) && this.byId.get(id).kind !== 'walk');
  }
}
