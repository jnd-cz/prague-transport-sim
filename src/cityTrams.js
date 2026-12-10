// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's trams round the player on the free ride's page (#35): every vehicle of the day has a place by the
// timetable (src/cityRuns.js Fleet.where); the ones within NEAR m of the player are on the graph's edges, each a
// src/trackPlace.js place driven on to where the timetable has it: it asks the switches it faces within REQUEST m for
// its route's leg, which then hold for it until it has passed them (src/trackGraph.js Switch.request's lock, as an
// interlocking holds a route), and the ones under it. Drawn as the game's T3 with its line and run.
//
// Each a single car or a pair as the facts say (src/cityRuns.js `cars`), standing at a terminus where the Fleet queues it.
//
// What holds one up (#1195), each step:
// - **A signal** (src/cityJunctions.js `junctions`): its pantographs call the junctions and check out as ours do; it
//   stops 3 m before a head at stop (the autopilot's point), braking at BRAKE; at the warning it stops if it can at
//   0.9 m/s² (src/autopilot.js's test), else goes through and holds its go; standing with no call lit it calls by hand.
// - **A tram ahead on its track**, the player's too: it stands GAP m behind its tail (the place of the tail or the
//   front read along this tram's route, so trams of different lines on one track see each other; of two that overlap,
//   the one whose front is behind waits).
// - **A switch** another tram holds, as before.
// A tram held up is behind its timetable: it has its own timetable time `tau` (the time the timetable has it where
// it is), which stands while the tram is held and then runs CATCH times as fast as the clock until it has caught up,
// so it drives and dwells that much shorter, its speed growing by no more than START m/s². `late` is the s it is behind.
//
// A tram that comes within reach appears where the timetable has it, or behind the tail of one standing there.
//
// Not yet: a reversal is a jump to the other end of the tram's way (a bidirectional tram's cab, a backing move), and so
// is a tram's next move where another stands at its start; trams the opposite ways on one track (a single-track
// stretch) do not see each other.
import { TrackPlace } from './trackPlace.js';
import { makeT3, placeConsist } from './models.js';
import { REQUEST } from './freeRide.js';
import { EXCHANGE } from './cityJunctions.js';

export const NEAR = 800;  // m round the player the trams drive on the graph and are drawn
const LEAVE = 900;        // m at which a near one goes back to the timetable alone
const LOOK = 0.5;         // s between the checks which are near
export const GAP = 2;     // m a tram stands behind the one ahead (D 1/2 § 27.6: at least 1 m; src/autopilot.js TRAM_GAP)
export const CATCH = 1.15; // a late tram's timetable time runs this much faster than the clock
const BRAKE = 1.0;        // m/s² to a stop line or a tram ahead (src/cityRuns.js ACC)
const START = 1.5;        // m/s²: the most its speed grows by (CATCH² of the timetable's 1.0, and a little)
const SIGHT = 200;        // m ahead a signal or a tram is looked for
const STAND = 15;         // m before its stop line a tram standing counts as standing at it (src/lineJunctions.js)
const STOP_SHORT = 3;     // m before the head a tram stops (src/autopilot.js)
const BACK = 80;          // m behind its timetable place a tram may appear, behind others standing there

export class CityTrams {
  // `fleet`: src/cityRuns.js Fleet; `graph`: TrackGraph; `z(edge, off)`: the top of rail there; `world`: the scene's
  // group the models go in; `length(cars)`: a tram's of that many cars (m); `junctions`: src/cityJunctions.js
  // CityJunctions or null (no signals then); `player`: () => { route, s, length } (its front on its route) or null
  constructor(fleet, graph, z, world, length, { junctions = null, player = null } = {}) {
    Object.assign(this, { fleet, graph, z, world, length, junctions, player });
    this.near = new Map();   // vehicle -> { place, R, move, model, tau, v, late, why, behind, go, stopFor }
    this.models = new Map(); // vehicle -> its model, kept while it is away
    this.looked = -Infinity;
    this.count = 0;          // vehicles on the way at the last look
    this.t = null;           // the clock at the last step
    this.redRuns = [];       // heads passed at stop: { run, key, t, v }
    this.alongs = new WeakMap(); // a route -> its reader of places, where no junctions run
  }

  // one step at timetable time t (s of the service day), the player's front at (x, y)
  step(t, x, y) {
    const dt = this.t === null ? 0 : t - this.t;
    this.t = t;
    // (the clock set: every near tram back where the timetable has it)
    if (dt < 0 || dt > 2) { for (const [v, n] of [...this.near]) this._drop(v, n); this.looked = -Infinity; }
    if (t - this.looked >= LOOK || t < this.looked) {
      this.looked = t;
      const on = this.fleet.at(t);
      this.count = on.length;
      for (const v of on) {
        if (this.near.has(v)) continue;
        const w = this.fleet.where(v, t);
        if (w && this._dist(w.R, w.s, x, y) < NEAR) this._add(v, w, t);
      }
    }
    if (dt <= 0 || dt > 2) return;
    const me = this.player?.();
    for (const [v, n] of this.near) {
      const tau1 = Math.min(t, n.tau + (n.tau < t - 1e-6 ? CATCH : 1) * dt);
      const w = this.fleet.where(v, tau1);
      if (!w || this._dist(n.R, n.place.s, x, y) > LEAVE) { this._drop(v, n); continue; }
      if (w.R !== n.R || w.move !== n.move) { // (the next move: another way, a reversal)
        n.place._release(true);
        n.place.unlock();
        this.junctions?.forget(v);
        Object.assign(n, { place: new TrackPlace(w.R, w.s, this.length(v.cars ?? 1), true), R: w.R, move: w.move, tau: tau1, v: 0, why: null, go: null, stopFor: null, behind: 0 });
        n.late = t - n.tau;
        continue;
      }
      this._drive(v, n, w, tau1, dt, me);
      n.late = t - n.tau;
      // (m behind where the timetable has it now, on the same way)
      const now = n.late > 1e-6 ? this.fleet.where(v, t) : w;
      n.behind = now && now.R === n.R ? Math.max(0, now.s - n.place.s) : 0;
    }
  }

  // one near tram a step on: to where the timetable has it at tau1, short of what holds it up
  _drive(v, n, w, tau1, dt, me) {
    const J = this.junctions, s0 = n.place.s, want = Math.max(0, w.s - s0);
    let room = Infinity, why = null, by = null;
    const hold = (d, what, who = null) => { if (d < room) { room = Math.max(0, d); why = what; by = who; } };
    // the signals ahead
    if (J) {
      J.pass(v, n.R, s0, (a, b) => this._ready(n, a, b), v.cars ?? 1);
      for (const sig of J.bind(n.R).signals) {
        if (sig.s <= s0) continue;
        if (sig.s - s0 > SIGHT) break;
        const d = sig.s - STOP_SHORT - s0, a = J.aspect(sig);
        if (a === 'go') { if (n.stopFor === sig) n.stopFor = null; continue; }
        if (a === 'warn' && n.go !== sig && n.stopFor !== sig && n.v > 1) {
          if (d < (n.v * n.v) / 1.8 + n.v) n.go = sig; else n.stopFor = sig;
        }
        // (red after all, its hold run out: it stops if braking still can, src/autopilot.js)
        if (a === 'stop' && n.go === sig && (d > (n.v * n.v) / 2.2 + 0.5 || n.v < 0.3)) n.go = null;
        if (n.go === sig) { J.hold(sig); continue; }
        hold(d, 'signal', sig);
        if (d < STAND && n.v < 0.1 && !w.standing) J.stand(sig, v, dt); // (not while it dwells at a stop there)
        break;
      }
    }
    // the tram ahead on its track: another near one, or the player's
    const A = this._along(n.R);
    let lead = Infinity; // m to the tail of the nearest tram ahead
    const ahead = (R, s, l, tie, who) => {
      const front = this._sOn(A, R, s), tail = this._sOn(A, R, s - l);
      if (front === null && tail === null) return;
      const f = front ?? tail + l, b = tail ?? front - l;
      if (f < s0 - 1e-6 || b - s0 > SIGHT || (Math.abs(f - s0) <= 1e-6 && !tie)) return;
      lead = Math.min(lead, Math.max(0, b - s0));
      hold(b - GAP - s0, 'tram', who);
    };
    for (const [u, m] of this.near) if (m !== n) ahead(m.R, m.place.s, m.place.length, `${u.line}/${u.run}` < `${v.line}/${v.run}`, u);
    if (me) ahead(me.route, me.s, me.length, true, 'us');
    // (a switch another tram holds; its own requests reach no further than the tram ahead: one queued behind another
    // asked for the switch before both, held it for its own leg, and the first could not take its own: line 2 behind
    // line 17 stood so for three minutes)
    if (lead < REQUEST) n.place.unlockBeyond(lead, REQUEST); // (one it held before a tram came in between, off a branch)
    const sw = n.place.requestAhead(Math.min(REQUEST, lead));
    // the step: no further than the room, braking to its end, its speed growing by START at most
    let go = Math.min(want, room, (n.v + START * dt) * dt);
    if (room < Infinity && room > 0.05) go = Math.min(go, Math.max(Math.sqrt(2 * BRAKE * room) * dt, 0.002));
    const was = n.v;
    if (go > 0) n.place.advance(go);
    const moved = n.place.s - s0;
    if (sw !== null && moved < go - 1e-6) why = 'switch';
    n.v = moved / dt;
    n.tau = want > 1e-6 && moved < want - 1e-6 ? n.tau + (tau1 - n.tau) * moved / want : tau1;
    n.why = want > 0 && moved < want - 1e-9 ? why ?? 'start' : null;
    n.by = n.why === 'tram' || n.why === 'signal' ? by : null; // (the tram it stands behind: a vehicle, or 'us'; the signal)
    if (was < 0.05 && n.v >= 0.05) J?.ready(v);
    // a head passed at stop
    if (J && moved > 0) for (const sig of J.bind(n.R).signals) {
      if (sig.s <= s0) continue;
      if (sig.s > n.place.s) break;
      if (n.go === sig) n.go = null;
      if (J.aspect(sig) === 'stop' && J.stopFor(sig) > 1.5) this.redRuns.push({ run: `${v.line}/${v.run}`, key: sig.key, t: this.t, v: n.v });
    }
  }

  // the s from now the tram is ready to leave a stop of its trip standing between route positions a and b (0: none): the
  // stop's departure by the tram's own timetable time, or late, once its passengers are off and on
  _ready(n, a, b) {
    const K = n.move.kind === 'trip' ? n.move.knots : null;
    if (!K) return 0;
    for (const [s, dep] of K) {
      if (s <= a || s >= b || s < n.place.s - 3 || dep <= n.tau) continue;
      return Math.max((dep - n.tau) / CATCH, EXCHANGE);
    }
    return 0;
  }

  // (a route's reader of places: the junctions' where they run, src/cityJunctions.js bind)
  _along(R) {
    if (this.junctions) return this.junctions.bind(R).along;
    let a = this.alongs.get(R);
    if (!a) {
      const on = new Map();
      R.pieces.forEach((p, k) => { const key = `${p.edge},${p.dir}`; if (!on.has(key)) on.set(key, []); on.get(key).push(k); });
      a = { sOf: (e, m, d) => {
        for (const k of on.get(`${e},${d}`) || []) {
          const p = R.pieces[k];
          if (Math.min(p.from, p.to) - 1e-6 <= m && m <= Math.max(p.from, p.to) + 1e-6) return p.s0 + (p.s1 - p.s0) * Math.abs(m - p.from) / (Math.abs(p.to - p.from) || 1);
        }
        return null;
      } };
      this.alongs.set(R, a);
    }
    return a;
  }

  // route position s of route R, read along reader A's route: its s there, or null where A's route does not pass it
  _sOn(A, R, s) {
    const q = R.placeAt(Math.max(0, Math.min(R.length, s)));
    return q ? A.sOf(q.edge, q.off, q.dir) : null;
  }

  // m from route position s on `route` to the tail of the nearest near tram ahead on it, or null
  gapAhead(route, s) {
    const A = this._along(route);
    let gap = null;
    for (const m of this.near.values()) {
      const front = this._sOn(A, m.R, m.place.s), tail = this._sOn(A, m.R, m.place.s - m.place.length);
      if (front === null && tail === null) continue;
      const f = front ?? tail + m.place.length, b = tail ?? front - m.place.length;
      if (f <= s || b - s > SIGHT) continue;
      if (gap === null || b - s < gap) gap = Math.max(0, b - s);
    }
    return gap;
  }

  _add(v, w, t) {
    let model = this.models.get(v);
    if (!model) {
      const trip = v.trips[0];
      model = makeT3({ line: v.line, cars: v.cars ?? 1, run: `${v.digit ?? ''}${String(v.run).padStart(2, '0')}`, dest: trip.head || null });
      model.userData.vehicle = v;
      this.models.set(v, model);
    }
    // (where the timetable has it another tram may stand, held up: it appears behind that one's tail, or not yet where
    // that is more than BACK m back or off its way's start)
    const len = this.length(v.cars ?? 1), A = this._along(w.R);
    let s = w.s;
    for (let pass = 0; pass < 4; pass++) {
      let moved = false;
      for (const b of this._bodies()) {
        const front = this._sOn(A, b.R, b.s), tail = this._sOn(A, b.R, b.s - b.l);
        if (front === null && tail === null) continue;
        const f = front ?? tail + b.l, r = tail ?? front - b.l;
        if (s - len < f + GAP && s > r - GAP) { s = r - GAP; moved = true; }
      }
      if (!moved) break;
    }
    if (s < len || w.s - s > BACK) return;
    this.world.add(model);
    // (its speed as the timetable has it: where it was half a second before)
    const w0 = this.fleet.where(v, t - 0.5), v0 = s === w.s && w0 && w0.R === w.R && w0.move === w.move ? Math.max(0, (w.s - w0.s) / 0.5) : 0;
    this.near.set(v, { place: new TrackPlace(w.R, s, len, true), R: w.R, move: w.move, model, behind: 0, tau: t, v: v0, late: 0, why: null, go: null, stopFor: null });
  }

  // the trams on the track: the near ones and the player's, each { R, s (its front), l }
  _bodies() {
    const out = [...this.near.values()].map((n) => ({ R: n.R, s: n.place.s, l: n.place.length }));
    const me = this.player?.();
    if (me) out.push({ R: me.route, s: me.s, l: me.length });
    return out;
  }

  _drop(v, n) {
    n.place._release(true);
    n.place.unlock();
    this.junctions?.forget(v);
    this.world.remove(n.model);
    this.near.delete(v);
  }

  _at(R, q) {
    const s = Math.max(0, Math.min(R.length, q)), p = R.pieces[R.index(s)], off = p.from + (s - p.s0) * p.k;
    const [x, y] = this.graph.pointAlong(p.edge, 0, off);
    return [x, y, this.z(p.edge, off), 0];
  }

  _dist(R, s, x, y) { const p = this._at(R, s); return Math.hypot(p[0] - x, p[1] - y); }

  // the near ones' models where their places are (each frame)
  pose() {
    for (const n of this.near.values()) placeConsist(n.model, n.place.s, (q) => this._at(n.R, q));
  }
}
