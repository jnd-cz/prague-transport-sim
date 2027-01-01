// SPDX-License-Identifier: AGPL-3.0-or-later
// The line game's signals on their junctions' controllers (#33): each signal whose tram head belongs to a junction of
// data/city.junctions.json (tools/junctions.py) shows its group of that junction's program (src/junction.js), one
// program for every line through it, its trams, cars and walkers. A signal of no junction keeps its own fixed cycle
// (src/game.js _runController).
//
// - **Which group:** a signal's `key` (its head's id, src/placementAlong.js) is a tram group's head. The opposite
//   direction's (`back`, what the oncoming trams read) is the group of the back route's signal whose stop line comes
//   last within BACK m before the crossing, of whichever junction has it; none: the oncoming trams have no signal there
//   and go.
// - **Calls:** a tram's pantographs (PANTO_FROM_FRONT behind its front, one a car, a T3's length apart) passing a
//   trolley wire contact pulse it, each one call or check-out, each way its own route's contacts (`pass`). A group with
//   no contact on the route is called CALL m before its stop line and checked out CLEAR m past the junction's far side. A tram checking in at the stop before is ready at its departure
//   or, late, once its passengers are off and on (the game's `ready`; the maintainer on #33, 2026-12-08); move() brings
//   it forward when it leaves sooner.
// - **By hand:** a tram standing at its red stop line LOCK s with no call registered (its call dropped after its greens
//   went by while it was held up) calls by hand, as a driver turns the contact lock on the pole (`stand`).
// - **Holds:** a tram committed to the junction (too close to stop when its go ends) holds its group (`hold`).
// - **Cars and walkers:** the line's car lanes and walkers' crossings (data/lineN.network.json) are bound to a signal,
//   'along' the tram street or 'cross' it; they show the junction's car (walkers') groups that do not meet the signal's
//   tram group (along) or that do (cross). Where the junction has no such group: along while no car group across goes,
//   across while neither the signal's tram group nor the oncoming trams' goes or is about to (amber first).
// - **Buttons:** a walkers' group with a button is pressed about every BUTTON s (the old on-demand crossing's two
//   minutes), from the run's random stream; where the traffic's walkers cross by the groups (the tiles' footways,
//   src/footways.js, #1192: `walkersPress`), by a walker reaching the crossing's end only.
// - **Walkers' groups** (walkGroup): a crossing's group's controller is made as its tile comes, its start from a stream of
//   its own, so the tiles' order of coming draws nothing from the run's.
import { Junction, AMBER, PHASE_HOLD } from './junction.js';
import { rng } from './random.js';
import { PlacementAlong } from './placementAlong.js';
import { PANTO_FROM_FRONT, T3 } from './tram.js';

export const CALL = 140;      // m before its stop line a tram calls a group with no check-in contact (the old controller's)
export const CLEAR = 20;      // m past the junction's far side it checks out of one with no check-out contact
export const BUTTON = 120;    // s between walkers' presses of a button, on the mean
export const LOCK = 10;       // s a tram stands at its red stop line with no call before its driver calls by hand (the
                              // contact lock on the pole: Pražské tramvaje, "Technika" 2.5; the player's is #1099)
export const STAND = 15;      // m before its stop line a tram standing counts as standing at it
export const FLUSH_REACH = CALL; // m before its stop line a tram's queue of cars on its track is served first (flush):
                              // the reach of its call
export const EXCHANGE = 15;   // s: a late tram at the stop before is ready this long after it checks in (its passengers
                              // off and on, a fixed delay: the maintainer on #33, 2026-12-08)
const SOON = 5;               // s: a car light the controller does not know turns for a tram call due this soon
const BACK = 60;              // m before the oncoming track's crossing its head's stop line is looked for
const WARM = 75;              // s a controller runs before the game, a random share of it (its phase at the start)

export class LineJunctions {
  // `recs`: data/city.junctions.json's; `signals`: the game's (each with `key`, `s`, `cross`, `backCross`); `route`,
  // `backRoute`: the game's (their graphRoute); `rand`: the run's stream; `placed`: data/city.placement.json's signals
  // (the back route's read from them)
  constructor(recs, signals, route, backRoute, rand, placed = []) {
    this.rand = rand;
    this.byHead = new Map();
    for (const rec of recs) for (const g of rec.groups) if (g.kind === 'tram') for (const h of g.heads) this.byHead.set(h, [rec, g.id]);
    this.byCar = new Map();     // a car group's id -> its junction's record (carGroups)
    for (const rec of recs) for (const g of rec.groups) if (g.kind === 'car') this.byCar.set(g.id, rec);
    this.byWalk = new Map();    // a walkers' group's id -> its junction's record (walkGroup)
    for (const rec of recs) for (const g of rec.groups) if (g.kind === 'walk') this.byWalk.set(g.id, rec);
    this.walkersPress = false;  // (the traffic's walkers press the buttons: no random presses, step)
    const fwd = route.graphRoute ? new PlacementAlong(route.graphRoute) : null;
    const back = backRoute?.graphRoute ? new PlacementAlong(backRoute.graphRoute) : null;
    // (the back route's signals with a junction, by their stop line's s there)
    const backSigs = back ? back.signals(placed).filter((d) => !d.drop && this.byHead.has(d.key)) : [];
    this.ctl = new Map();       // ctl -> Junction
    this.bound = [];            // the signals bound
    this.points = { fwd: [], back: [] };   // [{ s, J, kind: 'in' | 'out', cid?, g }] along each route, by s
    this.missing = [];          // signals with a key of no junction
    for (const sig of signals) {
      if (!sig.key || sig.gauntlet || !fwd) continue;
      const hit = this.byHead.get(sig.key);
      if (!hit) { this.missing.push(sig.key); continue; }
      const [rec, g] = hit;
      const J = this._junction(rec);
      sig.jn = { J, g, bJ: null, back: null };
      // (the oncoming trams' head where the back route passes this junction: its stop line within BACK m before the
      // crossing, of whichever controller has it)
      if (sig.backCross !== undefined) {
        const d = backSigs.filter((x) => x.s <= sig.backCross + 1 && x.s > sig.backCross - BACK)
          .sort((x, y) => y.s - x.s)[0];
        if (d) {
          const [rb, gb] = this.byHead.get(d.key);
          sig.jn.bJ = this._junction(rb);
          sig.jn.back = gb;
          this._points(this.points.back, back, sig.jn.bJ, rb, gb, d.s, sig.backCross);
        }
      }
      this.bound.push(sig);
      this._points(this.points.fwd, fwd, J, rec, g, sig.s, sig.cross);
    }
    for (const k of ['fwd', 'back']) this.points[k].sort((a, b) => a.s - b.s);
    this.buttons = [...this.ctl.values()].flatMap((J) => J.groups.filter((x) => x.button).map((x) => [J, x.id]));
    this.seen = new Map();      // who (a name) -> the last s each pantograph passed, per route
    this.objs = new WeakMap();  // who (an AI tram): the same, forgotten with it
  }

  // (a controller, made once: it runs a random share of WARM s first, its phase at the start; its clock its own)
  _junction(rec, rand = this.rand) {
    let J = this.ctl.get(rec.ctl);
    if (J) return J;
    J = new Junction(rec, { sections: false });   // (the line game's own block for a shared track, src/game.js _initGauntlets)
    for (let t = rand() * WARM; t > 0; t -= 0.5) J.update(0.5);
    this.ctl.set(rec.ctl, J);
    return J;
  }

  // (the check-in and check-out points of group g along a route: its contacts there, else CALL m before its stop line
  // and CLEAR m past the junction's far side)
  _points(list, along, J, rec, g, line, far) {
    const at = (c) => along.sOf(c.at[0], c.at[1] / 1000, c.at[2]);
    let inn = null, out = null;
    for (const c of rec.contacts || []) {
      if (!c.groups.includes(g)) continue;
      const s = at(c);
      if (s === null) continue;
      if (c.kind === 'in' && s <= line + 1 && (!inn || s > inn.s)) inn = { s, cid: c.id };
      if (c.kind === 'out' && s > line && (!out || s < out.s)) out = { s, cid: c.id };
    }
    list.push({ s: inn ? inn.s : line - CALL, J, kind: 'in', cid: inn?.cid ?? null, g });
    list.push({ s: out ? out.s : far + CLEAR, J, kind: 'out', cid: out?.cid ?? null, g });
  }

  // The controllers of the junctions the car groups `ids` are of (the city's lanes' lights, src/traffic.js _cityLights,
  // #1190): a Map group -> Junction, of the groups some junction has. Each controller is made once, a junction's first
  // group first in the order given (a sorted list: the run's stream draws them alike), and runs from then on as the
  // route's do; its walkers' buttons are pressed as theirs.
  carGroups(ids) {
    const out = new Map();
    for (const id of ids) { const rec = this.byCar.get(id); if (rec) out.set(id, this._junction(rec)); }
    this.buttons = [...this.ctl.values()].flatMap((J) => J.groups.filter((x) => x.button).map((x) => [J, x.id]));
    return out;
  }

  // The controller of walkers' group `id` (a crossing of the tiles' footways, src/footways.js, #1192), or null where no
  // junction has it: made the first time, its start drawn from a stream of its controller's own (the tiles come in an
  // order the run does not decide)
  walkGroup(id) {
    const rec = this.byWalk.get(id);
    if (!rec) return null;
    let h = 0x3303;
    for (const ch of String(rec.ctl)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0;
    return this._junction(rec, rng(h));
  }

  // the controllers one step on; the buttons pressed (by the traffic's walkers where they press them)
  step(dt) {
    for (const J of this.ctl.values()) J.update(dt);
    if (!this.walkersPress) for (const [J, id] of this.buttons) if (this.rand() < dt / BUTTON) J.request(id);
  }

  // tram `who` of `cars` cars, its front at s (back: along the back route): the contacts its pantographs passed since the
  // last call pulsed; `ready(s)`: the s from now it is ready for a check-in at s (now where omitted). A pantograph
  // first seen calls the groups whose check-in lies behind it and check-out ahead.
  pass(who, s, back = false, ready = null, cars = 1) {
    for (let k = 0; k < cars; k++) this._pass(who, s - PANTO_FROM_FRONT - k * T3.length, `${back ? 'back' : 'fwd'}${k}`, back, ready);
  }

  _pass(who, p, key, back, ready) {
    const list = this.points[back ? 'back' : 'fwd'];
    const mem = this._mem(who, key);
    const p0 = mem.p ?? null;
    mem.p = p;
    if (p0 === null) {
      // (first seen: called where it stands between a check-in and its check-out)
      const open = new Map();
      for (const x of list) {
        if (x.s > p) break;
        const k = `${x.J.ctl}|${x.g}`;
        if (x.kind === 'in') open.set(k, x); else open.delete(k);
      }
      for (const x of open.values()) this._pulse(x, who, ready);
      return;
    }
    if (p <= p0) return;
    const done = new Set();
    for (const x of list) {
      if (x.s <= p0) continue;
      if (x.s > p) break;
      const k = x.cid ? `${x.J.ctl}|${x.cid}` : `${x.J.ctl}|${x.g}|${x.kind}`;
      if (done.has(k)) continue;   // (one contact, several groups' point: one pulse)
      done.add(k);
      this._pulse(x, who, ready);
    }
  }

  _mem(who, key) {
    const by = typeof who === 'object' ? this.objs : this.seen;
    let m = by.get(who);
    if (!m) by.set(who, (m = {}));
    return (m[key] ||= {});
  }

  _pulse(x, who, ready) {
    const J = x.J, r = J.clock + (x.kind === 'in' && ready ? Math.max(0, ready(x.s)) : 0);
    if (x.cid) J.pulse(x.cid, r, who);
    else if (x.kind === 'in') J.request(x.g, r, who);
    else J.leave(x.g);
  }

  // the tram `who` is ready now (it closed its doors): its waiting calls move here
  ready(who) {
    for (const J of this.ctl.values()) J.move(who, J.clock);
  }

  // the tram `who` is ready `secs` from now (it stopped to dwell): its waiting calls move there
  later(who, secs) {
    for (const J of this.ctl.values()) J.move(who, J.clock + secs);
  }

  // tram `who` stood dt s within STAND m before the signal's stop line (back: the oncoming trams'): with no call of its
  // group registered for LOCK s, it calls by hand
  stand(sig, who, dt, back = false) {
    const J = back ? sig.jn.bJ : sig.jn.J, g = back ? sig.jn.back : sig.jn.g;
    if (!g) return;
    const m = this._mem(who, 'lock'), k = `${J.ctl}|${g}`;
    if (J.called(g) || J.open(g) || J.starting.has(g)) { delete m[k]; return; }
    m[k] = (m[k] ?? 0) + dt;
    if (m[k] >= LOCK) { J.request(g, J.clock, who); delete m[k]; }
  }

  // A tram at `from` and its head's stop line at `line` (s along one route), of group g of controller J: the first of
  // `cars` ([{ s, car }] on that route's track: src/traffic.js _carsOnTracks) standing between them at a light of J tells
  // J so (Junction.flush: one queue, the cars first), within FLUSH_REACH of the line; a car on a short unlit lane by its
  // next one's light. Our tram (src/game.js), the AI trams ahead of it and the oncoming ones (src/traffic.js) each ask
  // for its own head (#1190)
  queue(J, g, from, line, cars) {
    if (!J || !g || line - from <= 0 || line - from > FLUSH_REACH) return;
    for (const o of cars || []) {
      if (o.s <= from || o.s >= line || o.car.conn) continue;
      const L = o.car.atLight || o.car.lane?.light || o.car.next?.light;
      if (L && L.J === J) { J.flush(g, L.group); return; }
    }
  }

  // a committed tram holds the signal's group (back: the oncoming trams')
  hold(sig, back = false) {
    if (back) { if (sig.jn.back) sig.jn.bJ.hold(sig.jn.back); } else sig.jn.J.hold(sig.jn.g);
  }

  // the signal's tram aspect: 'go' | 'warn' | 'stop'; back: the oncoming trams' (go where they have no signal)
  tram(sig, back = false) {
    if (back) return sig.jn.back ? sig.jn.bJ.aspect(sig.jn.back) : 'go';
    return sig.jn.J.aspect(sig.jn.g);
  }

  // the s until the signal's group goes (0 while it goes; Infinity while no change to it is under way)
  toGo(sig) {
    const J = sig.jn.J, g = sig.jn.g;
    if (J.green.has(g)) return 0;
    const at = J.starting.get(g);
    return at === undefined ? Infinity : Math.max(0, at - J.clock);
  }

  // the s its warning lasts yet (0 unless it shows one)
  warnLeft(sig) {
    const J = sig.jn.J, at = J.ending.get(sig.jn.g);
    return at === undefined ? 0 : Math.max(0, AMBER - (J.clock - at));
  }

  // whether the signal's call is registered (the head's call bar)
  called(sig) {
    return sig.jn.J.called(sig.jn.g);
  }

  // the s a committed tram can still be held for
  holdLeft(sig) {
    const J = sig.jn.J, g = sig.jn.g;
    return Math.max(0, PHASE_HOLD - (J.ending.has(g) ? J.stretched.get(g) ?? 0 : J.held));
  }

  // the junction's groups of a kind that meet the signal's tram group (cross) or not (along)
  _groups(sig, kind, cross) {
    const J = sig.jn.J, c = J.conf.get(sig.jn.g);
    return J.groups.filter((x) => x.kind === kind && c.has(x.id) === cross).map((x) => x.id);
  }

  // a car lane's light bound to the signal: 'green' | 'amber' | 'red' | 'redamber'
  carAspect(sig, kind) {
    const J = sig.jn.J, gs = this._groups(sig, 'car', kind === 'cross');
    if (!gs.length) {
      // (no such group: green while _without says so; turned red, AMBER s of amber first)
      const go = this._without(sig, kind === 'cross'), m = (this.fall ||= new Map()), k = `${sig.key}|${kind}`;
      const was = m.get(k);
      if (go) { m.set(k, null); return 'green'; }
      if (was === null || was === undefined) m.set(k, was === null ? J.clock : -Infinity);
      return J.clock - m.get(k) < AMBER ? 'amber' : 'red';
    }
    const as = gs.map((id) => J.aspect(id));
    for (const a of ['green', 'amber', 'redamber']) if (as.includes(a)) return a;
    return 'red';
  }

  // a walkers' crossing bound to the signal: 'green' | 'red' (along: across a side street; else across the tram street)
  walkAspect(sig, along) {
    const J = sig.jn.J, gs = this._groups(sig, 'walk', !along);
    if (!gs.length) return this._without(sig, !along) ? 'green' : 'red';
    return gs.some((id) => J.aspect(id) === 'green') ? 'green' : 'red';
  }

  // (no group of the kind: along while the cross street's cars stand; across while neither the signal's tram group nor the
  // oncoming trams' goes, is about to, or has a call due within SOON s: the controller knows no such cars, so they stop
  // before a tram's go comes. Not every tram group of the junction: one going to an empty track beside other cars kept
  // these red nearly always, their queues on the track, line 17 seed 3 late 148 s against 24)
  _without(sig, cross) {
    if (!cross) {
      // (along: while no car group across the tram's way goes or is about to; with the oncoming trams' go alone, a
      // junction whose trams go on demand kept them red nearly always)
      const J = sig.jn.J;
      return !this._groups(sig, 'car', true).some((id) => J.open(id) || J.starting.has(id));
    }
    const busy = (J, g) => g && (J.open(g) || J.starting.has(g) || (J.requests.get(g) ?? Infinity) <= J.clock + SOON);
    return !busy(sig.jn.J, sig.jn.g) && !busy(sig.jn.bJ, sig.jn.back);
  }
}
