// SPDX-License-Identifier: AGPL-3.0-or-later
// The city's junctions round the player (#1195, #33): every controller of data/city.junctions.json (tools/junctions.py)
// with a tram group, within REACH m of the player, runs its program (src/junction.js, or with `?core=1` and the build's
// plans the controller core, src/coreProgram.js, #33), one for every tram through it:
// ours and the timetable's, each on its own route over the graph. Apart from drawing (no Three.js); its randomness is
// a stream per controller from the run's seed, so a controller's phase and its walkers' presses do not depend on which
// others were made before it. src/lineJunctions.js is the line game's binding of the same controllers to one line.
//
// - **Which head:** a route's signals are the placement's read along it (src/placementAlong.js `signals`); a signal's
//   `key` is a tram group's head. A signal the build dropped is no signal. A signal whose controller does not run (too
//   far from the player) shows go: no tram is driven near it.
// - **Calls:** a tram's pantographs (PANTO_FROM_FRONT behind its front, one a car, a T3's length apart) passing a
//   trolley wire contact of the junction pulse it, each one call or check-out. A group with no contact on the route is
//   called CALL m before its stop line and checked out CLEAR m past the junction's far side: so is a tram off any
//   timetabled route (a head stands for all that pass its stop line, #1607; F8's signal line says which, `describe`). A check-in with a stop
//   between it and the stop line says when the tram is ready there (`ready`: its departure, or late, once its
//   passengers are off and on; the maintainer on #33, 2026-11-26 and 2026-12-08); ready() brings it forward when the
//   tram moves off sooner. A tram first seen, or a controller made after the tram passed its check-in, is called where
//   the tram stands between a check-in and its check-out.
// - **A shared section** (the record's `sections`, #1218): an entry group's `enter` contact, just past its stop line,
//   counts each collector into the section till its check-out; a tram first seen between the two is counted in, and
//   one that leaves the game (`forget`) out.
// - **By hand:** a tram standing at its stop line LOCK s with no call registered calls by hand (`stand`).
// - **Holds:** a tram committed to the junction holds its group (`hold`).
// - **Cars and walkers:** with no traffic on the ride, their groups stay in each program as #1096 has them: a car stage
//   runs its share with nobody in it, and at a walkers' group with a button a walker comes about every BUTTON s (the
//   controller's stream, as the line game's presses), presses it and waits for the green (`walks`: each one's wait, by
//   controller). With the traffic (#1193, `traffic`), the cars' lights and the walkers' crossings read their groups here
//   as the line game's do of src/lineJunctions.js (carGroups, walkGroup), the controllers with no tram group are made
//   round the player too, and the traffic's walkers press the buttons.
// - **A controller of trams alone** (no group it gives way to: a head the build placed by a crossing or a junction whose
//   cars and walkers the data has no group for; 141 controllers, 143 heads, and the on-demand one, #1309): src/junction.js would rest it on the
//   trams' go for good. The line game runs such a signal on its own cycle, the cross street's red between (src/game.js
//   _initSignals), so here it gets a cross group with no heads (`alone`): a car group that meets each tram group, and the
//   program runs as at a junction of cars, the trams' stage on their call. The on-demand crossing (the placement's
//   `demand`: no street or footway there) gets a walkers' group with a button instead: it rests on the trams' go, a
//   walker coming presses the button and waits for the green, and the trams have priority: the walkers' stage comes in a
//   gap between them only (`yields`, src/junction.js), and a tram's call ends it once it had its minimum (the user,
//   2026-12-14, #1309: "the walkers can press the button when they want to cross and wait for the green signal.
//   Controller would usually give priority to the trams"). `walks` keeps their waits and the trams' calls held by it.
import { Junction, PHASE_HOLD, headShow } from './junction.js';
import { CoreProgram, readPlans } from './coreProgram.js';
import { link } from './junctionCore.js';
import { PlacementAlong, PASS_NEAR } from './placementAlong.js';
import { PANTO_FROM_FRONT, T3 } from './tram.js';
import { rng } from './random.js';
import { endKey } from './trackGraph.js';
import { CALL, CLEAR, BUTTON, LOCK, EXCHANGE, FLUSH_REACH } from './lineJunctions.js';

export const REACH = 1100;  // m round the player a controller runs (past src/cityTrams.js LEAVE: every tram driven is in it)
const AWAY = 1300;          // m at which it is forgotten
const WARM = 75;            // s a controller runs before it is first read, a random share of it (its phase)
const STOP_SEARCH = 30;     // m before a check-in a stop still counts as the stop before the junction (src/game.js)

const ALONE_MEET = 5;       // m from a stop line to where the trams and the cross group (`alone`) meet, either way

// A controller's record as its program runs it: one of trams alone given its cross group with no heads (above), the
// on-demand crossing's a walkers' group with a button (`demand`); any other as it is
export function alone(rec, demand = false) {
  if (rec.conflicts.length || rec.sections?.length || !rec.groups.length || rec.groups.some((g) => g.kind !== 'tram')) return rec;
  const id = `${rec.ctl}~${demand ? 'walk' : 'cross'}`;
  const g = demand ? { id, kind: 'walk', button: true, yields: true, heads: [] } : { id, kind: 'car', heads: [] };
  return { ...rec, groups: [...rec.groups, g], conflicts: rec.groups.map((t) => [t.id, id, ALONE_MEET, ALONE_MEET]) };
}

// a string's 32-bit hash (FNV-1a): a controller's own stream from its id
function hash(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193);
  return h | 0;
}

export class CityJunctions {
  // `file`: data/city.junctions.json; `placement`: data/city.placement.json; `graph`: src/trackGraph.js TrackGraph;
  // `seed`: the run's; `junction`: src/junction.js Junction's options (the benches'); `core`: null, or { plans, bytes, preferAll }: the
  // built plans (data/city.plans.json, or null where there are none) and the junction file's own bytes, to run the core;
  // preferAll: trams have preference at every junction, also where the plans give none (the menu's option)
  constructor(file, placement, graph, seed = 12345, junction = {}, core = null) {
    this.junction = junction;
    this.file = file;
    if (file.graph !== graph.build) throw new Error(`data/city.junctions.json is of graph build ${file.graph}, data/city.graph.json is ${graph.build}: tools/rebuild.py's city phase`);
    Object.assign(this, { placement, graph, seed });
    this.byHead = new Map();   // a tram head's id -> [its controller's record, its group]
    this.recs = [];            // the records with a tram group: { rec, x, y } (where its tram heads' stop lines lie)
    this.heads = [];           // every tram head: { key, ctl, g, goDir, edge, off, dir, x, y } (its stop line's place)
    const placed = new Map(placement.signals.map((d) => [keyOf(d), d]));
    // Interlaced tracks can have two separately controlled movements displayed on one head (#1415).
    this.shownBy = new Map(placement.signals.filter((d) => d.shownBy).map((d) => [keyOf(d), d.shownBy]));
    this.demand = new Set();   // the controllers of an on-demand crossing's head (`alone`)
    for (const rec of file.junctions) {
      let n = 0, x = 0, y = 0;
      for (const g of rec.groups) if (g.kind === 'tram') for (const h of g.heads) {
        this.byHead.set(h, [rec, g.id]);
        const d = placed.get(h);
        if (!d) continue;
        if (d.demand) this.demand.add(rec.ctl);
        const p = graph.pointAlong(d.at[0], 0, d.at[1]);
        x += p[0]; y += p[1]; n++;
        // (one head for two tracks side by side, or one signal's two records drawn in one place, is drawn once, by the
        // record it is shownBy: tools/city_placement.py mark_approaches, the maintainer's answers, #1234; one_place, #1399)
        if (!d.drop && !d.shownBy) this.heads.push({ key: h, ctl: rec.ctl, g: g.id, goDir: d.goDir || 'straight', edge: d.at[0], off: d.at[1], dir: d.dir, x: p[0], y: p[1] });
      }
      if (n) this.recs.push({ rec, x: x / n, y: y / n });
    }
    this._sharedHeads(placed);
    // the program every controller runs (F8, window.ride): today's, or the core with the plans; `why` not, where it was asked for
    this.plans = null;
    this.program = { runs: 'today', asked: !!core, why: null };
    if (core) {
      const demand = new Set([...this.demand].filter((c) => { const { rec } = this.recs.find((r) => r.rec.ctl === c); return alone(rec, true) !== rec; }));
      const { plans, why } = readPlans(core.plans, file, core.bytes, demand);
      this.plans = plans;
      Object.assign(this.program, { runs: plans ? 'core' : 'today', why, ...(plans && core.preferAll ? { preferAll: true } : {}) });
    }
    this.callBar = false;        // the end of go told by the call bar (the menu's option, src/junction.js headShow)
    this.ctl = new Map();        // ctl -> { J, born, rand, since: Map(group -> the clock its stop began), buttons }
    this.epoch = 0;              // counts the controllers made: a tram's memory knows which it has met
    this.routes = new WeakMap(); // a route -> { along, signals, points }
    this.seen = new Map();       // who (a name) -> its memory
    this.objs = new WeakMap();   // who (an object): the same, forgotten with it
    this.clock = 0;
    // ctl -> its walkers at its buttons and its trams held by them: { waits: [s each walker waited for the green],
    // waiting: [the clock each one still waiting came], held: s a tram's call waited through the walkers' stage, holds:
    // how many calls did } (kept over the controller's remaking)
    this.walks = new Map();
    this.walkersPress = false; // (the traffic's walkers press the buttons: no random presses, step)
  }

  // Palackého náměstí from Výtoň (maintainer, #1382): two successive heads. Past the platform
  // a surveyed head and a generated one on the two legs of a fork describe one face. They
  // share a check-in and show conflicting movements. Keep both groups for the driving rules.
  _sharedHeads(placed) {
    const { graph, heads } = this, hide = new Set();
    const entry = (h) => endKey(h.edge, h.dir > 0 ? 0 : 1);
    for (const turn of heads) {
      const d = placed.get(turn.key);
      if (!d.approach || !d.pole || turn.goDir === 'straight') continue;
      const [rec] = this.byHead.get(turn.key);
      for (const trunk of graph.passes.get(entry(turn)) || []) {
        const sw = graph.switches.get(trunk);
        if (sw?.legs.length !== 2) continue;
        const leg = sw.legs.find((l) => l !== entry(turn));
        const h = heads.find((x) => x.ctl === turn.ctl && entry(x) === leg && x.goDir === 'straight');
        if (!h || placed.get(h.key).pole) continue;
        if (!rec.conflicts.some(([a, b]) => (a === h.g && b === turn.g) || (a === turn.g && b === h.g))) continue;
        if (!rec.contacts?.some((c) => c.kind === 'in' && c.groups.includes(h.g) && c.groups.includes(turn.g))) continue;
        h.turn = turn; h.pole = d.pole;
        hide.add(turn);
        // The platform signal lets a tram turn the other way or continue to this fork.
        for (const first of heads) {
          if (placed.get(first.key).approach !== d.approach) continue;
          const before = graph.switches.get(entry(first) ^ 1);
          if (before?.legs.length === 2 && before.legs.includes(trunk ^ 1)) {
            first.pole = placed.get(first.key).pole;
            first.fork = { trunk: before.trunk, through: trunk ^ 1, side: turn.goDir === 'right' ? 'left' : 'right' };
          }
        }
      }
    }
    this.heads = heads.filter((h) => !hide.has(h));
  }

  // The physical face may show go for the other movement while ours is at stop. The
  // autopilot and the driver's penalty still read show() for their own movement alone.
  face(h, game) {
    const { turn, fork } = h;
    if (turn && (this.aspect(turn) !== 'stop' ||
        (this.aspect(h) === 'stop' && this.called(turn) && (!this.called(h) || this.toGo(turn) < this.toGo(h))))) return this.show(turn);
    // RideGame.sigs is keyed by head AND pass. Only the current route's passes
    // count, and only the nearest one's direction where the run returns here.
    if (this._passesOf !== game.signals) {
      this._passesOf = game.signals;
      this._passes = new Map();
      for (const s of game.signals) {
        const face = this.shownBy.get(s.key) ?? s.key;
        if (!this._passes.has(face)) this._passes.set(face, []);
        this._passes.get(face).push(s);
      }
    }
    const s = game.tram.s, passes = this._passes.get(h.key);
    const own = passes?.reduce((a, b) => Math.abs(b.s - s) < Math.abs(a.s - s) ? b : a);
    const sh = this.show(own?.jn ?? h);
    if (fork) sh.goDir = this.graph.switches.get(fork.trunk).set === fork.through ? 'straight' : fork.side;
    return sh;
  }

  // The traffic's side (#1193): its lights on the city's lanes and its walkers' crossings (src/traffic.js _cityLights,
  // _cityWalkLights, _groupRed) read their groups' controllers through carGroups and walkGroup. `heads`:
  // data/city.heads.json, whose car and walkers' heads place the controllers with no tram group (where their heads
  // stand), so that look() makes and forgets them round the player as it does the others. A group's controller is read
  // through a stand-in (`_handle`): the controller while it runs, red while it does not (no car is driven or walker
  // walked so far from the player, and the traffic reads every head of the city's).
  traffic(heads) {
    this.byCar = new Map();
    this.byWalk = new Map();
    for (const rec of this.file.junctions) for (const g of rec.groups) {
      if (g.kind === 'car') this.byCar.set(g.id, rec);
      else if (g.kind === 'walk') this.byWalk.set(g.id, rec);
    }
    const has = new Set(this.recs.map((r) => r.rec.ctl)), at = new Map();
    for (const h of heads?.heads || []) {
      const rec = h.pole && (this.byCar.get(h.group) || this.byWalk.get(h.group));
      if (!rec || has.has(rec.ctl)) continue;
      const a = at.get(rec) || [0, 0, 0];
      a[0] += h.pole[0]; a[1] += h.pole[1]; a[2]++;
      at.set(rec, a);
    }
    for (const [rec, [x, y, n]] of at) this.recs.push({ rec, x: x / n, y: y / n });
    this.handles = new Map();
    this.walkersPress = true;
    return at.size;
  }

  // (a controller as the traffic holds it: its aspects and requests while it runs)
  _handle(rec) {
    let h = this.handles.get(rec.ctl);
    if (h) return h;
    const live = () => this.ctl.get(rec.ctl)?.J ?? null;
    h = {
      ctl: rec.ctl,
      get J() { return live(); },
      aspect: (g) => live()?.aspect(g) ?? 'red',
      request: (g) => { live()?.request(g); },
    };
    this.handles.set(rec.ctl, h);
    return h;
  }

  // the controllers of the car groups `ids` (src/lineJunctions.js carGroups): a Map group -> its stand-in
  carGroups(ids) {
    const out = new Map();
    for (const id of ids) { const rec = this.byCar?.get(id); if (rec) out.set(id, this._handle(rec)); }
    return out;
  }

  // the controller of walkers' group `id`, or null where no junction has it (src/lineJunctions.js walkGroup)
  walkGroup(id) {
    const rec = this.byWalk?.get(id);
    return rec ? this._handle(rec) : null;
  }

  // the controllers within REACH m of (x, y) made, those past AWAY forgotten
  look(x, y) {
    let made = false;
    for (const r of this.recs) {
      const d = Math.hypot(r.x - x, r.y - y), has = this.ctl.has(r.rec.ctl);
      if (!has && d < REACH) { this._make(r.rec); made = true; }
      else if (has && d > AWAY) { this.ctl.delete(r.rec.ctl); made = true; }
    }
    if (made && this.plans) this._link();
  }

  // (the core's neighbours timed for one go, the plans' `leads`: linked among those that run now)
  _link() {
    const cores = [...this.ctl.values()].map((c) => c.J);
    for (const J of cores) for (const g of J.trams) g.next.length = 0;
    link(cores);
  }

  // (a controller, its clock its own: it runs a random share of WARM s first, its phase when first read)
  _make(rec) {
    const rand = rng(this.seed ^ hash(rec.ctl));
    const J = this.plans ? new CoreProgram(this.plans.get(rec.ctl), rec, this.program.preferAll ? { prefer: 2 } : {}) : new Junction(alone(rec, this.demand.has(rec.ctl)), this.junction);
    for (let t = rand() * WARM; t > 0; t -= 0.5) J.update(0.5);
    const c = { J, rand, born: ++this.epoch, since: new Map(), buttons: J.groups.filter((g) => g.button).map((g) => g.id),
      trams: J.groups.filter((g) => g.kind === 'tram').map((g) => g.id), yields: J.groups.filter((g) => g.yields).map((g) => g.id) };
    if (c.buttons.length && !this.walks.has(rec.ctl)) this.walks.set(rec.ctl, { waits: [], waiting: [], held: 0, holds: 0, was: false });
    c.walk = this.walks.get(rec.ctl) ?? null;
    if (c.walk) c.walk.waiting.length = 0; // (those waiting when it was forgotten are not counted)
    for (const g of c.trams) if (J.aspect(g) === 'stop') c.since.set(g, this.clock - 60);
    this.ctl.set(rec.ctl, c);
    return c;
  }

  // the controllers one step on; the walkers' buttons pressed; when each tram group's stop began
  step(dt) {
    this.clock += dt;
    for (const c of this.ctl.values()) {
      c.J.update(dt);
      const W = c.walk;
      for (const id of c.buttons) {
        // (a walker comes and presses; with the traffic, its walkers do: the stream is drawn the same)
        if (c.rand() < dt / BUTTON && !this.walkersPress) { c.J.request(id); W.waiting.push(this.clock); }
        if (W.waiting.length && c.J.aspect(id) === 'green') { for (const t of W.waiting) W.waits.push(this.clock - t); W.waiting.length = 0; }
      }
      // (a tram's call waiting through the walkers' stage of those that give way to the trams)
      if (c.yields.length) {
        const held = c.yields.some((id) => c.J.aspect(id) !== 'red') && c.trams.some((g) => c.J.called(g) && c.J.aspect(g) === 'stop');
        if (held) { W.held += dt; if (!W.was) W.holds++; }
        W.was = held;
      }
      for (const g of c.trams) {
        if (c.J.aspect(g) !== 'stop') c.since.delete(g);
        else if (!c.since.has(g)) c.since.set(g, this.clock);
      }
    }
  }

  // A route's signals with a junction, by s: [{ s (the stop line), key, cross, goDir, distant, ctl, g }], its
  // check-in and check-out points, and the placement's stops along it (`stops`: each with its platform's ends p0, p1 at
  // the route's s where the placement has them); read once a route
  bind(route) {
    let b = this.routes.get(route);
    if (b) return b;
    const along = new PlacementAlong(route, { passes: true }); // (a run's route passes a junction on several trips, #1285)
    const signals = [], points = [];
    for (const d of along.signals(this.placement.signals)) {
      const hit = !d.drop && this.byHead.get(d.key);
      if (!hit) continue;
      const [rec, g] = hit;
      const sig = { s: d.s, key: d.key, cross: d.cross ?? d.s + 10, goDir: d.goDir || 'straight', distant: d.distant ?? null, ctl: rec.ctl, g,
        section: !!rec.sections?.some((x) => x.groups.includes(g)) };
      // (what was decided for missing data, F8 and window.ride: the head found by its stop line, no way on record for the
      // leg the route takes, `contact` the check-in's contact on this route or null)
      if (d.by) sig.by = d.by;
      if (d.leg) sig.leg = d.leg;
      signals.push(sig);
      this._points(points, along, rec, sig);
    }
    signals.sort((a, c) => a.s - c.s);
    points.sort((a, c) => a.s - c.s);
    b = { along, signals, points, stops: along.stops(this.placement.stops) };
    this.routes.set(route, b);
    return b;
  }

  // (a signal's check-in and check-out points along a route: its group's contacts there, else CALL m before its stop
  // line and CLEAR m past the junction's far side)
  _points(list, along, rec, sig) {
    let inn = null, out = null, enter = null;
    for (const c of rec.contacts || []) {
      if (!c.groups.includes(sig.g)) continue;
      // (on the signal's own pass where the route passes the contact more than once: a run's trips, #1285)
      const all = along.passes(c.at[0], c.at[1] / 1000, c.at[2]);
      for (const s of all.length > 1 ? all.filter((x) => Math.abs(x - sig.s) <= 2 * PASS_NEAR) : all) {
        if (c.kind === 'in' && s <= sig.s + 1 && (!inn || s > inn.s)) inn = { s, cid: c.id };
        if (c.kind === 'out' && s > sig.s && (!out || s < out.s)) out = { s, cid: c.id };
        if (c.kind === 'enter' && s > sig.s && (!enter || s < enter.s)) enter = { s, cid: c.id };
      }
    }
    sig.contact = inn?.cid ?? null;
    list.push({ s: inn ? inn.s : sig.s - CALL, kind: 'in', cid: inn?.cid ?? null, sig });
    if (enter && (!out || enter.s < out.s)) list.push({ s: enter.s, kind: 'enter', cid: enter.cid, sig });
    list.push({ s: out ? out.s : Math.max(sig.cross, sig.s) + CLEAR, kind: 'out', cid: out?.cid ?? null, sig });
  }

  _mem(who) {
    const by = typeof who === 'object' ? this.objs : this.seen;
    let m = by.get(who);
    if (!m) by.set(who, (m = { p: {}, epoch: 0, lock: {} }));
    return m;
  }

  // the tram is on another route: where its pantographs were is forgotten (its calls stay today's controllers'; the core,
  // which knows whose they are, drops them)
  forget(who) {
    for (const c of this.ctl.values()) c.J.gone(who);
    (typeof who === 'object' ? this.objs : this.seen).delete(who);
  }

  // Tram `who` of `cars` cars on `route`, its front at s: the contacts its pantographs passed since the last call
  // pulsed. `ready(a, b)`: the s from now it is ready to leave a stop standing between route positions a and b (0: none).
  pass(who, route, s, ready = null, cars = 1) {
    const b = this.bind(route), mem = this._mem(who);
    for (let k = 0; k < cars; k++) this._pass(b, mem, who, s - PANTO_FROM_FRONT - k * T3.length, k, ready);
    mem.epoch = this.epoch;
  }

  _pass(b, mem, who, p, k, ready) {
    const p0 = mem.p[k] ?? null;
    mem.p[k] = p;
    if (p0 === null || mem.epoch < this.epoch) {
      // (first seen, or controllers made since: called where it stands between a check-in and its check-out)
      const open = new Map();
      for (const x of b.points) {
        if (x.s > (p0 ?? p)) break;
        const key = `${x.sig.ctl}|${x.sig.g}`;
        if (x.kind === 'in') open.set(key, [x]); else if (x.kind === 'enter') open.get(key)?.push(x); else open.delete(key);
      }
      for (const xs of open.values()) {
        const c = this.ctl.get(xs[0].sig.ctl);
        if (c && (p0 === null || c.born > mem.epoch)) for (const x of xs) this._pulse(c, x, who, ready);
      }
      if (p0 === null) return;
    }
    if (p <= p0) return;
    let done = null; // (made at the first point passed: most steps pass none)
    for (const x of b.points) {
      if (x.s <= p0) continue;
      if (x.s > p) break;
      const c = this.ctl.get(x.sig.ctl);
      if (!c) continue;
      const key = x.cid ? `${x.sig.ctl}|${x.cid}` : `${x.sig.ctl}|${x.sig.g}|${x.kind}`;
      if (done?.has(key)) continue;   // (one contact, several groups' point: one pulse)
      (done ||= new Set()).add(key);
      this._pulse(c, x, who, ready);
    }
  }

  _pulse(c, x, who, ready) {
    const J = c.J, r = J.clock + (x.kind === 'in' && ready ? Math.max(0, ready(x.s - STOP_SEARCH, x.sig.s + 5)) : 0);
    if (x.cid) J.pulse(x.cid, r, who);
    else if (x.kind === 'in') J.request(x.sig.g, r, who);
    else J.leave(x.sig.g, who);
  }

  // the tram `who` is ready now (it moves off its stop): its waiting calls move here
  ready(who) {
    for (const c of this.ctl.values()) c.J.move(who, c.J.clock);
  }

  // tram `who` stood dt s at the signal's stop line: with no call of its group registered for LOCK s, it calls by hand
  // (the contact lock on the pole, src/lineJunctions.js)
  stand(sig, who, dt) {
    const c = this.ctl.get(sig.ctl);
    if (!c) return;
    const J = c.J, m = this._mem(who).lock, k = `${sig.ctl}|${sig.g}`;
    if (J.called(sig.g) || J.open(sig.g) || J.toGo(sig.g) < Infinity) { delete m[k]; return; }
    m[k] = (m[k] ?? 0) + dt;
    if (m[k] >= LOCK) { J.request(sig.g, J.clock, who); delete m[k]; }
  }

  // A tram at `from` before its signal (s along one route): the first of `cars` ([{ s, car }] on its track) standing
  // between them at a light of the signal's controller has that light served first (src/junction.js flush, one queue,
  // the cars first), as the line game's do (src/lineJunctions.js queue, #1190). Before, the tram's own call held the
  // program in the stage where those cars stand at red: the tram at go behind a car at stop (a player's note
  // fb-20261219-083834 at Strossmayerovo náměstí, #733)
  queue(sig, from, cars) {
    const c = this.ctl.get(sig.ctl);
    if (!c || sig.s - from <= 0 || sig.s - from > FLUSH_REACH) return;
    for (const o of cars || []) {
      if (o.s <= from || o.s >= sig.s || o.car.conn) continue;
      const L = o.car.atLight || o.car.lane?.light || o.car.next?.light;
      if (L && L.J?.ctl === sig.ctl) { c.J.flush(sig.g, L.group); return; }
    }
  }

  // a tram committed to the junction holds the signal's group
  hold(sig) {
    this.ctl.get(sig.ctl)?.J.hold(sig.g);
  }

  // the signal's aspect: 'go' | 'warn' | 'stop' (go where its controller does not run)
  aspect(sig) {
    const c = this.ctl.get(sig.ctl);
    return c ? c.J.aspect(sig.g) : 'go';
  }

  // the s the signal has shown stop for (0 unless it does)
  stopFor(sig) {
    const t = this.ctl.get(sig.ctl)?.since.get(sig.g);
    return t === undefined ? 0 : this.clock - t;
  }

  // the s until the signal's group goes (0 while it goes; Infinity while no change to it is under way)
  toGo(sig) {
    const c = this.ctl.get(sig.ctl);
    return c ? c.J.toGo(sig.g) : 0;
  }

  // the s its warning lasts yet (0 unless it shows one)
  warnLeft(sig) {
    return this.ctl.get(sig.ctl)?.J.warnLeft(sig.g) ?? 0;
  }

  // whether the signal's call is registered (the head's call bar)
  called(sig) {
    return !!this.ctl.get(sig.ctl)?.J.called(sig.g);
  }

  // the s a committed tram can still be held for
  holdLeft(sig) {
    return this.ctl.get(sig.ctl)?.J.holdLeft(sig.g) ?? PHASE_HOLD;
  }

  // The signal's controller as its program tells it (window.ride `signal`): null where it does not run. The core's own
  // word (src/junctionCore.js `report`): every group's aspect, wait and limit, what was assumed, the last decisions
  report(sig) {
    const J = this.ctl.get(sig.ctl)?.J;
    return J ? { ...this.program, ctl: sig.ctl, group: sig.g, contact: sig.contact, text: this.describe(sig), ...(J.report ? { core: J.report() } : { stage: J.stage, next: J.next }) } : null;
  }

  // what a head shows (src/junction.js headShow)
  show(sig) {
    return headShow(this.aspect(sig), sig.goDir, this.clock, this.called(sig), this.toGo(sig), this.callBar);
  }

  // a controller's state in a line, for the overlay and the logs
  describe(sig) {
    const c = this.ctl.get(sig.ctl);
    if (!c) return `${sig.ctl}: not run`;
    return `${sig.ctl} ${c.J.describe(sig.g)}` +
      (sig.contact === null ? `, no contact on this route: called ${CALL} m before` : '') +
      (sig.leg ? ', its leg not on record' : sig.by ? ', by its stop line' : '') +
      c.J.shared(sig.g) + (this.program.asked && !this.plans ? ', the core asked for and not run: no plans of this build' : '');
  }
}

// a placement signal's head id (src/placementAlong.js `signals`, tools/city_heads.py)
export function keyOf(d) {
  return `${String(d.id).split('/').pop()}@${d.at[0]}${d.dir > 0 ? '+' : '-'}`;
}

export { EXCHANGE };
