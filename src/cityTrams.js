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
//   stops 3 m before a head at stop (the autopilot's point; at its stop's sign where that lies within them), braking
//   at BRAKE; at the warning it stops if it can at 0.9 m/s² (src/autopilot.js's test), else goes through and holds
//   its go; standing with no call lit it calls by hand.
// - **A tram ahead on its track**, the player's too: it stands GAP m behind its tail (the place of the tail or the
//   front read along this tram's route, so trams of different lines on one track see each other; of two that overlap,
//   the one whose front is behind waits).
// - **A tram in its way anywhere else** (`cross`): a merging or crossing track, or one coming the other way on a
//   single track. Its way ahead, as far as it needs to stop and a little, is checked against every other tram's body
//   (ours too) by their places on the ground: a point of the way within FOUL m of a body's centre line is not free,
//   and it stands GAP m before the first such point. Tracks side by side lie further apart than FOUL.
//   **Right of way** where two trams' ways ahead foul each other (the stretch both would take: a merge's frog, a
//   crossing, a single or interlaced track such as Letenská's, whose signal the city's junctions do not have yet,
//   #33's gauntlet): a tram waits before the stretch for one that is in it, and for one before it in the order, unless
//   that one stands or has a head at stop before it; one too near to stop keeps its way; else the trams go in one
//   fixed order (ours before any), so no ring of them can wait for each other. Looked at every YIELD_EVERY s,
//   WAY_LOOK m ahead of each. Before
//   this rule a tram of line 20 and one of line 22 met head-on on Letenská and stood for good. Among the timetable's
//   trams (the user, #1272): only one its timetable has due before the waiting one (the later of the two), moving or
//   standing (#1274); one moving only within GIVE_NEAR m of a merge or a crossing (head on, as on a single track, as
//   before: else both go in and meet); one standing, itself held up, no longer than GIVE_UP s of its standing, then
//   the waiting one goes. Before, line 37's trams at Spojovací gave way at the merge to a line 30
//   tram stuck behind the second switch for 19 min, nothing near them. Ours, first in the order (#1285 point 8): moving,
//   waited for by the same reach, and wherever it could not stop at its planned braking (ME_BRAKE), up to FAR; not
//   where it stands first, at a head at stop or its run's next stop (the player's `sigRoom`). Before, they waited for
//   it up to FAR: at Strossmayerovo náměstí while it crept to the stop.
// - **A switch** another tram holds or stands over (#1254, src/switchRadio.js): it stands before the switch's receiver,
//   RECEIVER m before the tip, braking to it, whichever way the switch lies (D 1/2 § 29.14-16), and asks for its
//   leg as its front passes the receiver; the switch is held for it until its rear has left the frog. Standing there
//   with its whole length on its next stop's platform, it serves the stop as the second tram at a stop does.
// **The second tram at a stop** (D 1/2 § 27.6, the maintainer on #1195's PR, 2026-12-10): one standing behind another
// (or before a switch's receiver, #1254) at a stop with its whole length on the platform (data/city.placement.json's
// ends, its rear no more than 3 m short of the start: src/stopRules.js stopZone) serves the stop from there: after
// EXCHANGE s, and not before its departure, it goes on behind the first without stopping at the sign again.
// **Behind a tram ahead** on its track (#1285 point 7, the user: "departing behind another too soon without gap, then
// suddenly stopping"): standing, it starts once the one moving off is START_ROOM m clear; driving, it keeps the braking
// distance to the GAP behind it at FOLLOW, with the one ahead's own to a stand at BRAKE counted in. Before, it started
// with the one ahead, followed 2 m behind it and stopped as that one did: at Kotlářka 28 of 29 trams braked over
// 1.0 m/s² held by the one ahead, up to 33.
// A tram held up is behind its timetable: it has its own timetable time `tau` (the time the timetable has it where
// it is), which stands while the tram is held. Late, it drives as any tram does, at the track's limits (the
// timetable's driving, src/cityRuns.js runProfile), and makes the time up at the stops: where the timetable has it
// waiting for a departure, it stands EXCHANGE s (its passengers off and on) and its time goes on to that departure,
// or to the clock where that comes first. Its speed grows by no more than START m/s². `late` is the s it is behind.
//
// A tram that comes within reach appears where the timetable has it, or behind the tail of one standing there; not
// while that place is in another's way and the other in its own (a single track taken the other way).
//
// **Out of reach a late tram stays late** (`away`, #1608): it goes on by its own timetable time, made up at the stops as a
// near one's is and at a terminus by its layover (`_late`; a near one's too), past a reversal as well. One whose place those
// standing before it take back, past BACK or to where it cannot be put, waits out of sight, its time standing. Before, it was
// where the timetable had it again, past the tram that had held it up: with the player 563 s late on an 8-minute headway, 26/20 was put on the track before 26/19 of the
// player's, though it had never passed it (two notes, 25 December 2026).
//
// Its next move (a terminus's turn or resting track, its next trip) it drives on from where it is (#1272): where the
// move's way goes on from the last one's end, no reversal between, its route is the last one's final metres and the
// move's way joined (`_way`; the plan's places `off` m further along it), its tail on the way it came by. Its sign is
// the trip it is on, the next one's from its last stop on (the user, #1272). Past a reversal it is put on its next way
// as one coming into reach is, so it may be away for a while where another stands at the move's start.
//
// **A works car** (`works` on its vehicle: the Christmas greasing car, src/greasingCar.js, #1554) passes the stops: it has
// none to make its time up at, so late it drives at the track's limits, `pace` times its sheet's own speed, and waits the
// less at its termini. Its trips are 3 to 33 km round the city and pass a track more than once, so what lies ahead of it is
// read on the pass it is on.
//
// Not yet: a reversal is a jump to the other end of the tram's way (a bidirectional tram's cab, a backing move).
import { TrackPlace } from './trackPlace.js';
import { RECEIVER } from './switchRadio.js';
import { nextCall } from './passengerSigns.js';
import { signCalls, withTransfer } from './cityRun.js';
import { makeT3, placeConsist, poseT3, setNextStop, setConsistLine, disposeModel, CONTACT_WIRE, RAIL_TOP } from './models.js';
import { matchRiggedInterior, setRiggedLevel } from './rigged.js';
import { PANTO_FROM_FRONT } from './tram.js';
import { joined } from './cityRuns.js';
import { PASS_NEAR } from './placementAlong.js';
import { REQUEST } from './freeRide.js';
import { EXCHANGE } from './cityJunctions.js';
import { indicating, junctionTurns } from './indicators.js';
import { signalsAt, updateLights } from './lamps.js';

export const NEAR = 800;  // m round the player the trams drive on the graph and are drawn
const LEAVE = 900;        // m at which a near one goes back to the timetable alone
const WAIT_PACE = 10;     // times faster a late works car's wait at a terminus runs down (step)
const LOOK = 0.5;         // s between the checks which are near
export const GAP = 2;     // m a tram stands behind the one ahead (D 1/2 § 27.6: at least 1 m; src/autopilot.js TRAM_GAP)
const BRAKE = 1.0;        // m/s² to a stop line or a tram ahead (src/cityRuns.js ACC)
const START = 1.2;        // m/s²: the most its speed grows by (the timetable's 1.0, and a little)
const SIGHT = 200;        // m ahead a signal or a tram is looked for
const STAND = 15;         // m before its stop line a tram standing counts as standing at it (src/lineJunctions.js)
const STOP_SHORT = 3;     // m before the head a tram stops (src/autopilot.js)
const LATE = 1;           // s: a tram out of reach behind its timetable by more keeps its own time (`away`, #1608)
const BACK = 80;          // m behind its timetable place a tram may appear, behind others standing there
export const FOUL = 2.3;  // m between a way's point and a body's centre line under which the way is not free (a T3 is
                          // 2.5 m wide; tracks side by side lie 3 m apart and more)
const BODY_STEP = 2.5;    // m between the points a body is checked by
const WAY_STEP = 2;       // m between the points of the way ahead
const WAY_LOOK = 400;     // m of its way ahead a tram's right of way is looked for: longer than a single track's
                          // stretch and the way to stop before it (at 160 m two trams were both on Letenská's
                          // interlaced track before either saw the other's way)
const FAR = 120;          // m: one further than this from the shared stretch does not hold up one nearer to it
const YIELD_EVERY = 0.25; // s between those looks
const JUMP = 5;           // m in one step past which a tram was put there, drawn where it is (src/between.js, #1267)
const LEAD = 10;          // m of the last move's way a tram's route begins with beyond its length and GAP (#1272)
const GIVE_NEAR = 50;     // m: a moving tram is given way to only this near the stretch both would take (the user, #1272)
const GIVE_UP = 20;       // s: a standing one due first is given way to no longer than it has stood (the user, #1272)
const MOVING = 0.3;       // m/s: a tram going at least this moves
const ME_BRAKE = 0.65;    // m/s²: ours' planned braking behind something that moves (src/autopilot.js DECEL): another
                          // waits for ours where it could not stop by it, up to FAR
const ME_LOOK = 0.4;      // m/s²: the braking our look ahead for a body across our way reckons with, less than ME_BRAKE: down
                          // a steep descent the autopilot plans so little
const SLOWING = 0.2;      // m/s²: a tram slowing more than this shows its brake lamps (looks)
const DOOR_CLOSE = 3;     // s before it leaves a stop its doors shut (looks)
const AT_STOP = 2;        // m: a tram at most this far short of where its timetable has it stands at its stop (its doors)
const DOOR_MOVE = 2;      // s its doors take to open or shut (as the line game's AI trams', src/traffic.js)
const FOLLOW = 0.65;      // m/s²: the braking a tram keeps in hand behind one ahead, as the autopilot's DECEL (#1285 point 7)
const START_ROOM = 5;     // m clear of the one ahead moving off before one standing behind it starts (#1285 point 7)

// Called after pose, on the city's other hybrid T3s only. At 4K a 10 cm part is one pixel at
// about 180 m. Keep the full rig while the doors or turn signals matter, or the merged collector
// would visibly miss its wire. The two thresholds keep a set at the boundary from flickering.
export function timetableDetail(n, pxPerM) {
  const m = n.model, d = m.userData;
  if (!d.rigged) return;
  const was = d.level === 'light';
  const error = n.collector == null ? 0 : Math.abs(n.collector - (CONTACT_WIRE - RAIL_TOP)) * pxPerM;
  const light = pxPerM < (was ? 12 : 10) && error < (was ? 1.2 : 1) &&
    !n.doorU && !n.indicating && !(n.stopUntil != null && n.v < 0.05);
  if (light === was) return;
  if (light && !(d.matchedInterior ??= matchRiggedInterior(m))) return;
  setRiggedLevel(m, light ? 'light' : 'full');
  // The merged level skipped the bogies, wheels and couplers. A zoom can bring them back
  // on a stationary tram whose placement would otherwise stay cached.
  if (!light) placeConsist(m, n.posed, n.at);
  d.moved = true;
}

const place = () => ({ move: null, R: null, s: 0, standing: false, until: undefined }); // (src/cityRuns.js where's `out`)
const NONE = [];

export class CityTrams {
  // `fleet`: src/cityRuns.js Fleet; `graph`: TrackGraph; `z(edge, off)`: the top of rail there; `world`: the scene's
  // group the models go in; `length(cars)`: a tram's of that many cars (m); `junctions`: src/cityJunctions.js
  // CityJunctions or null (no signals then); `player`: () => { route, s, length } (its front on its route) or null;
  // `dealer`: the ride's src/vehicles.js FleetDealer, ours dealt first, `vehicle` its vehicle's id (the trams' model);
  // `skip`: the fleet's vehicles that are the player's tram (its run's), planned with the others but not driven here;
  // `wire(edge, off)`: the contact wire's height over the rail top there (the collectors, pose), or null; `types`:
  // src/cityTramTypes.js TramTypes, which draws the low-floor ones as their own types (#1520), or null
  constructor(fleet, graph, z, world, length, { junctions = null, player = null, dealer = null, vehicle = null, skip = null, wire = null, types = null, tramDecisions = true } = {}) {
    Object.assign(this, { fleet, graph, z, world, length, junctions, player, dealer, vehicle, skip, wire, types, tramDecisions });
    types?.assign(fleet);
    this.away = new Map();   // a late vehicle out of reach -> { tau (its own timetable time), dwell, held (its place taken) } (`_late`)
    this.near = new Map();   // vehicle -> { place, R, move, model, tau, v, late, why, behind, go, stopFor }
    this.models = new Map(); // vehicle -> its model, kept while it is away
    this.festive = null;     // the season's decorated trams (wear, #1547), or none
    this.looked = -Infinity;
    this.count = 0;          // vehicles on the way at the last look
    this.t = null;           // the clock at the last step
    this.redRuns = [];       // heads passed at stop: { run, key, t, v }
    this.alongs = new WeakMap(); // a route -> its reader of places, where no junctions run
    // (what the steps write into instead of new arrays and objects: the timetable's trams made 270 MB of garbage a
    // second, #1284)
    this.keys = new WeakMap();   // a vehicle -> its line/run, the order of right of way (_key)
    this._p = [0, 0];
    this._f = [0, 0];
    this._q = {};
    const way = () => ({ R: null, s0: 0, n: 0, xy: new Float64Array(2 * (Math.ceil(SIGHT / WAY_STEP) + 2)) });
    this._wayD = way();          // (a tram's way ahead as _drive checks it against each body: _fouled)
    this._wayP = way();          // (the player's, roomAhead)
    this._grid = null;           // (the looks' points of bodies and ways by FOUL m cells: _hits)
    this._held = { room: Infinity, why: null, by: null, lead: Infinity, cap: Infinity, capBy: null }; // (what holds up the tram _drive drives)
    this.ways = new WeakMap();   // a move's way -> Map(the way before it -> [cut, the two joined]) (`_way`)
    this._order = new Map();     // (two of the timetable's whose ways meet -> the key of the one due first: _giveWay)
    this._orderSeen = null;      // (the pairs whose ways meet in this look; null outside a look)
    this.turns = new WeakMap();  // a way -> its junction turns, for the indicators (looks)
    this._st = {};               // (the state pose hands each model)
    this._looks = { braking: false, indicate: null, open: false };
    // (the timetable's places: this step's, the clock's, half a second on)
    this._w0 = place(); this._w1 = place(); this._w2 = place();
    // (_leaders' check of each other near tram: one callback kept, no pairs made)
    this._look = { n: null, A: null, W: null, s0: 0, look: 0, key: '', near: null };
    this._first = [{ s: 0, car: null }]; // (_drive's car before a signal, as CityJunctions.queue reads it)
    this._others = (m, u) => {
      const L = this._look, n = L.n;
      if (m === n) return;
      let tail;
      if (this.tramDecisions) {
        const q = m.tail, r = L.look + FOUL;
        tail = q ? L.A.sOf(q.edge, q.off, q.dir, L.near) : null;
        if (tail === null) {
          const x = n.pts[0][0], y = n.pts[0][1];
          if (m.x0 - x > r || x - m.x1 > r || m.y0 - y > r || y - m.y1 > r) return;
        } else if (tail - L.s0 > SIGHT) return;
      }
      this._ahead(L.A, n.R, L.s0, L.look, L.W, m.R, m.place.s, m.place.length, this._key(u) < L.key, u, m.pts, m.v, n.v, L.near, tail);
    };
    // (the cars and walkers of the page's traffic where it has them, #1193, src/cityTraffic.js: (R, s0, look) -> the
    // nearest one in the way of route R's tram between s0 and s0 + look: { s, half, who, kind ('car' or 'walker') }, or
    // null)
    this.cars = null;
  }

  // one step at timetable time t (s of the service day), the player's front at (x, y)
  step(t, x, y) {
    const dt = this.t === null ? 0 : t - this.t;
    this.t = t;
    this.graph.tick?.(t); // (the switches move by the timetable's clock, #1254)
    // (where each stood before this step, on its route then: drawn between, pose)
    for (const n of this.near.values()) { n.was = n.place.s; n.wasR = n.R; }
    // (the clock set: every near tram back where the timetable has it)
    if (dt < 0 || dt > 2) { for (const [v, n] of [...this.near]) this._drop(v, n); this.away.clear(); this.looked = -Infinity; }
    if (t - this.looked >= LOOK || t < this.looked) {
      for (const [v, a] of this.away) if (!this._late(v, a, t, t - this.looked)) this.away.delete(v);
      this.looked = t;
      const on = this.fleet.at(t);
      this.count = on.length;
      for (const v of on) if (!this.away.has(v)) this._come(v, t, t, x, y);
      for (const [v, a] of this.away) this._come(v, a.tau, t, x, y);
    }
    if (dt <= 0 || dt > 2) return;
    const me = this.player?.();
    if (me) { me.pts = this._pts(me.route, me.s, me.length, this._mePts ||= []); me.id = 'us'; }
    for (const n of this.near.values()) if (!n.pts) this._setBody(n);
    // (each tram's way ahead and whom it gives way to, a few times a second)
    if (this.yieldT === undefined || t - this.yieldT >= YIELD_EVERY || t < this.yieldT) {
      this.yieldT = t;
      const all = [...this.near.entries()].map(([v, n]) => this._body(v, n));
      if (me) all.push({ ...me, R: me.route, box: this.meBox ?? null, held: me.v < 0.1, sigRoom: me.sigRoom ?? Infinity, me: true, key: '' });
      for (const a of all) a.way = this._wayPts(a.R, a.s, a.n ? (a.n.wayPts ||= []) : (this._meWay ||= []));
      // (which points of theirs lie within FOUL of each other's, through a grid of FOUL m cells: each pair's every point
      // against every other's took 35 ms a second, 130 in a skipped wait, #1284)
      this.meYield = null;
      this._orderSeen = new Set();
      this._crossings(all, this._hits(all));
      // (a pair's order kept while their ways meet, forgotten once they part)
      for (const k of this._order.keys()) if (!this._orderSeen.has(k)) this._order.delete(k);
      this._orderSeen = null;
    }
    for (const [v, n] of this.near) {
      // (a works car late: driving, as fast as the limits let it; standing on a terminus's track, its wait runs down)
      n.pace = !v.works || t - n.tau <= 0.5 ? 1 : n.move.trip ? n.move.trip.run.pace(n.place.s - n.off) : n.move.kind === 'rest' && this.fleet.where(v, n.tau, this._w0)?.standing ? WAIT_PACE : 1;
      let tau1 = Math.min(t, n.tau + dt * n.pace);
      let w = this.fleet.where(v, tau1, this._w0);
      // (late and waiting for a departure: on to it once its passengers are off and on)
      if (w && w.until !== undefined && w.move === n.move && t - tau1 > 0.5) {
        n.dwell = (n.dwell || 0) + dt;
        if (n.dwell >= EXCHANGE) { tau1 = Math.min(t, Math.max(tau1, w.until)); w = this.fleet.where(v, tau1, this._w0); }
      } else if (!w || w.until === undefined) n.dwell = 0;
      // (late on a terminus's track: its layover takes up what it can, as out of reach (_late), up to its next move there.
      // Before, a tram 4 min late with 10 min to wait left 4 min late, #1608)
      if (w && !v.works && w.move === n.move && w.move.kind === 'rest' && w.standing && t - tau1 > 0.5) {
        const g = w.move.legs.find((q) => q.t0 >= tau1);
        if (g) { tau1 = Math.min(t, g.t0); w = this.fleet.where(v, tau1, this._w0); }
      }
      // (at a stop of its trip, the departure its timetable gives: its doors, looks)
      n.stopUntil = w && w.until !== undefined && w.move?.kind === 'trip' ? w.until : null;
      if (!w || this._dist(n.R, n.place.s, x, y) > LEAVE) {
        this._drop(v, n);
        if (w && !v.works && t - tau1 > LATE) this.away.set(v, { tau: tau1, dwell: n.dwell || 0, held: false });
        continue;
      }
      if (w.R !== n.base || w.move !== n.move) {
        // (the next move on from the last one's way: driven on where it is, its tail on the way it came by, #1272)
        if (this._onward(v, n, w)) { this._drive(v, n, w, tau1, dt, me); n.late = t - n.tau; continue; }
        // (the next move past a reversal. It is put on it as one coming into reach is, where that is free:
        // put there unseen, a tram of line 3 and one of line 30 came onto our track right before our front at
        // 28 and 48 km/h, the autopilot's two collisions on line 37's route. Till then it is away; a late one by its
        // own time still, #1608)
        this._drop(v, n);
        if (!v.works && t - tau1 > LATE) { this.away.set(v, { tau: tau1, dwell: 0, held: false }); this._come(v, tau1, t, x, y); continue; }
        const now = this.fleet.where(v, t, this._w1);
        if (now && this._dist(now.R, now.s, x, y) < NEAR) this._add(v, now, t);
        continue;
      }
      this._drive(v, n, w, tau1, dt, me);
      n.late = t - n.tau;
      // (m behind where the timetable has it now, on the same way)
      const now = n.late > 1e-6 ? this.fleet.where(v, t, this._w1) : w;
      n.behind = now && now.R === n.base ? Math.max(0, now.s + n.off - n.place.s) : 0;
    }
  }

  // a vehicle out of reach, at its own timetable time tau (the clock's, or a late one's), taken near where it is in reach
  _come(v, tau, t, x, y) {
    if (this.near.has(v) || this.skip?.has(v)) return;
    const w = this.fleet.where(v, tau, this._w0);
    if (!w || !(this._dist(w.R, w.s, x, y) < NEAR)) { const a = this.away.get(v); if (a) a.held = false; return; }
    const got = this._add(v, w, t, tau), a = this.away.get(v);
    if (got === true) this.away.delete(v);
    else if (a) a.held = got === 'behind';
    else if (got === 'behind' && !v.works) this.away.set(v, { tau, dwell: 0, held: true }); // (its place taken: its time stands)
  }

  // A late vehicle out of reach dt s on, by its own time (the module's header): at a stop it stands EXCHANGE s and is off
  // at its departure; its layover on a terminus's track takes up what it can, up to its move on to the first stop. False
  // once it is on time again, or its day is done
  _late(v, a, t, dt) {
    if (a.held) return true;
    let tau = Math.min(t, a.tau + dt);
    const w = this.fleet.where(v, tau, this._w0);
    if (!w) return false;
    if (w.move.kind === 'rest') tau = Math.max(tau, Math.min(t, w.move.legs[w.move.legs.length - 1].t0));
    else if (w.until !== undefined) {
      a.dwell += dt;
      if (a.dwell >= EXCHANGE) tau = Math.min(t, Math.max(tau, w.until));
    } else a.dwell = 0;
    a.tau = tau;
    return t - tau > LATE;
  }

  // one near tram a step on: to where the timetable has it at tau1, short of what holds it up
  _drive(v, n, w, tau1, dt, me) {
    const J = this.junctions, s0 = n.place.s, want = Math.max(0, w.s + n.off - s0);
    // (the least room ahead, why and by what; `lead`: m to the tail of the nearest tram ahead, or to where it waits for
    // one on another track. In one kept object: as a closure's variables every step's numbers were boxed anew, #1284)
    const H = this._held;
    H.room = Infinity; H.why = null; H.by = null; H.lead = Infinity; H.cap = Infinity; H.capBy = null;
    // the signals ahead
    let head = null; // (the first of them)
    if (J) {
      J.pass(v, n.R, s0, n.ready ||= (a, b) => this._ready(n, a, b), v.cars ?? 1);
      for (const sig of J.bind(n.R).signals) {
        if (sig.s <= s0) continue;
        if (sig.s - s0 > SIGHT) break;
        head ??= sig;
        const d = this._stopShort(n, sig.s) - s0, a = J.aspect(sig);
        if (a === 'go') { if (n.stopFor === sig) n.stopFor = null; continue; }
        if (a === 'warn' && n.go !== sig && n.stopFor !== sig && n.v > 1) {
          // (a works car, slower past the head than it comes to it by its sheet, goes on only where it could not stop)
          if (d < (v.works ? (n.v * n.v) / 2.2 + 0.5 : (n.v * n.v) / 1.8 + n.v)) n.go = sig; else n.stopFor = sig;
        }
        // (red after all, its hold run out: it stops if braking still can, src/autopilot.js. Standing, it is committed to
        // no go but one it sees: one that took the warning braking into its stop just before the head, and stood there
        // dwelling, moved off on the warning and passed at stop; 5/10 on line 9 seed 2, 4.6 m before the head past Zborovská, #1309)
        if (n.go === sig && (n.v < 0.3 ? a !== 'go' : a === 'stop' && d > (n.v * n.v) / 2.2 + 0.5)) n.go = null;
        if (n.go === sig) { J.hold(sig); continue; }
        this._hold(d, 'signal', sig);
        if (d < STAND && n.v < 0.1) J.stand(sig, v, dt); // (dwelling at a stop there too: the maintainer on #1296, 2026-12-14)
        break;
      }
    }
    // the tram ahead on its track: another near one, or the player's
    const A = this._along(n.R);
    const look = Math.min(SIGHT, (n.v * n.v) / (2 * BRAKE) + 25), W = this._wayD;
    W.R = n.R; W.s0 = s0; W.n = 0;
    const near = v.works ? s0 : null; // (a works car's: read on the pass it is on)
    this._leaders(A, n, look, W, this._key(v), near);
    if (me) this._ahead(A, n.R, s0, look, W, me.route, me.s, me.length, true, 'us', me.pts, me.v ?? 0, n.v, near);
    // (a car of the traffic on its track ahead, going its way, or a car or a walker in its way across it, #1193: it stands
    // GAP m before it, as behind a tram)
    const car = this.cars?.(n.R, s0, look);
    if (car) this._hold(car.s - car.half - GAP - s0, car.kind, car.who);
    // (a car before its signal at a light of the same junction: that light is served first, as for ours, #733)
    if (car?.kind === 'car' && head) {
      const q = this._first[0];
      q.s = car.s; q.car = car.who;
      J.queue(head, s0, this._first);
      q.car = null;
    }
    // (one it gives way to: before the stretch their ways share)
    // (its requests of the switches reach no further than where it waits: one that held the switch past its waiting
    // point for itself kept it from the tram it waited for, a resting tram of line 7 and line 12's on line 9's route,
    // and both stood for an hour)
    if (n.yieldAt != null && n.yieldAt > s0 - 1) { this._hold(n.yieldAt - GAP - s0, 'cross', n.yieldTo); H.lead = Math.min(H.lead, Math.max(0, n.yieldAt - s0)); }
    const lead = H.lead;
    n.sigRoom = H.why === 'signal' ? H.room : Infinity;
    // (a switch another tram holds; its own requests reach no further than the tram ahead: one queued behind another
    // asked for the switch before both, held it for its own leg, and the first could not take its own: line 2 behind
    // line 17 stood so for three minutes)
    if (lead < REQUEST) n.place.unlockBeyond(lead, REQUEST); // (one it held before a tram came in between, off a branch)
    // (its requests held from the receiver on: the step's metres, the front past it within the step, #1254)
    const sw = n.place.requestAhead(Math.min(REQUEST, lead), RECEIVER + n.v * dt + 0.5, RECEIVER);
    if (n.place.waitAt !== null) this._hold(n.place.waitAt - s0, 'switch');
    else if (sw !== null) this._hold(sw - s0, 'switch');
    else if (lead < REQUEST) {
      // (behind a tram on its track: the first switch past that one's tail it takes first and holds, so this one plans
      // to stand before that switch's receiver until it is let go; else it learnt of the hold at the receiver and
      // braked up to 4.9 m/s² there, the second out of Kotlářka's loop)
      const at = n.place.facingAhead(lead, REQUEST);
      if (at !== null && at - RECEIVER > s0 - 0.5) this._hold(at - RECEIVER - s0, 'switch');
    }
    const room = H.room;
    // the step: no further than the room, braking to its end, its speed growing by START at most
    let go = Math.min(want, room, (n.v + START * dt) * dt);
    if (room < Infinity && room > 0.05) go = Math.min(go, Math.max(Math.sqrt(2 * BRAKE * room) * dt, 0.002));
    // (behind a tram ahead, no faster than the braking distance it keeps: _ahead's cap)
    if (H.cap * dt < go) { go = H.cap * dt; H.why = 'tram'; H.by = H.capBy; }
    // (late, coming up on where its timetable has it slower than it goes: it brakes to that pace at BRAKE, not into it
    // in a step. 9/43, held behind 7/16 past its departure 32 m short of its stop at Kotlářka, came onto the stop at
    // 6.9 m/s, where the timetable was leaving it, and went 0.5 m/s the next step, #1285 point 7)
    if (n.late > 0.5 && n.v > 0.5 && want < (n.v * n.v) / (2 * BRAKE) + n.v * dt) {
      const w2 = this.fleet.where(v, tau1 + 0.5, this._w2), vt = w2 && w2.R === w.R && w2.move === w.move ? Math.max(0, (w2.s - w.s) / 0.5) * n.pace : 0;
      go = Math.min(go, Math.max(Math.sqrt(vt * vt + 2 * BRAKE * Math.max(0, want - vt * dt)) * dt, vt * dt));
    }
    const was = n.v;
    if (go > 0) n.place.advance(go);
    const moved = n.place.s - s0;
    n.stood = moved > 0.005 ? 0 : (n.stood || 0) + dt; // (s it has stood: GIVE_UP)
    if (sw !== null && moved < go - 1e-6) H.why = 'switch';
    n.v = moved / dt;
    n.braking = n.v < 0.05 || n.v < was - SLOWING * dt; // (its brake lamps: standing, or slowing, looks)
    // (its doors, pose; shut at once if it moves off with them open: its simulation has no door interlock)
    n.doorU = n.v > 0.3 ? 0 : Math.max(0, Math.min(1, (n.doorU ?? 0) + (this._open(n) ? dt : -dt) / DOOR_MOVE));
    if (n.doorU < 1e-6) n.doorU = 0; // (shut, not a step's rounding short of it)
    n.tau = want > 1e-6 && moved < want - 1e-6 ? n.tau + (tau1 - n.tau) * moved / want : tau1;
    n.why = want > 0 && moved < want - 1e-9 ? H.why ?? 'start' : null;
    n.by = n.why === 'tram' || n.why === 'cross' || n.why === 'signal' || n.why === 'car' || n.why === 'walker' ? H.by : null; // (the tram it stands behind or before: a vehicle, or 'us'; the signal; the traffic's car or walker, #1193)
    if (moved > 0) this._setBody(n);
    this._serveBehind(n, dt);
    if (was < 0.05 && n.v >= 0.05) J?.ready(v);
    // a head passed at stop
    if (J && moved > 0) for (const sig of J.bind(n.R).signals) {
      if (sig.s <= s0) continue;
      if (sig.s > n.place.s) break;
      if (n.go === sig) n.go = null;
      if (J.aspect(sig) === 'stop' && J.stopFor(sig) > 1.5) this.redRuns.push({ run: `${v.line}/${v.run}`, key: sig.key, t: this.t, v: n.v });
    }
  }

  // (_drive's: where it stops for a head at stop line s: STOP_SHORT m before it, or at its trip's next stop where that
  // lies within those metres, the head hung just past the platform's front: it serves the stop at its sign, as the
  // autopilot does, src/autopilot.js)
  _stopShort(n, s) {
    if (n.move.kind === 'trip') for (const K of n.move.knots) {
      const at = K[0] + n.off, dep = K[1];
      if (at < n.place.s - 1 || dep <= n.tau) continue;
      if (at < s && at > s - STOP_SHORT) return at;
      break;
    }
    return s - STOP_SHORT;
  }

  // (_drive's: what holds the tram up d m on, `what` and by whom, where it is the nearest yet)
  _hold(d, what, who = null) {
    const H = this._held;
    if (d < H.room) { H.room = Math.max(0, d); H.why = what; H.by = who; }
  }

  // Locate each tail once per move (#1438; with `&tramDecisions=0` at every look, the same decisions). Still project
  // it onto this route first: a tram on it is followed up to SIGHT, even beyond the shorter look for crossings. Only
  // off it can we reject a body by _fouled's first distance test on its bounds. Keep the order even for ties.
  _leaders(A, n, look, W, key, near = null) {
    const L = this._look;
    L.n = n; L.A = A; L.W = W; L.s0 = n.place.s; L.look = look; L.key = key; L.near = near;
    this.near.forEach(this._others);
    L.n = L.A = L.W = L.near = null;
  }

  // (_drive's: another tram, its front at s on R and its length l, as it holds up the one at s0 on route NR, whose
  // reader is A, looking `look` m on its way W; `tie`: whether it is ahead where both fronts are level)
  // `vl`, `nv`: its speed and the speed of the one it holds up (#1285 point 7); `near`: read on the pass of NR nearest that
  // s (a works car's)
  _ahead(A, NR, s0, look, W, R, s, l, tie, who, pts, vl = 0, nv = 0, near = null, tail = this._sOn(A, R, s - l, near)) {
    const H = this._held, front = this._front(A, R, s, l, tail);
    if (tail === null) {
      // (not on its track with its whole length: on a track that merges into its way, crosses it or comes the other
      // way; its body's place on the ground decides)
      const d = this._fouled(NR, s0, look, pts, W);
      if (d !== null) { this._hold(d - GAP, 'cross', who); H.lead = Math.min(H.lead, Math.max(0, d)); }
      return;
    }
    const f = front, b = tail;
    if (f < s0 - 1e-6 || b - s0 > SIGHT || (Math.abs(f - s0) <= 1e-6 && !tie)) return;
    H.lead = Math.min(H.lead, Math.max(0, b - s0));
    this._hold(b - GAP - s0, 'tram', who);
    // (behind it, a braking distance in hand at FOLLOW with the one ahead's own to a stand at BRAKE; standing behind one
    // that moves off, it starts once that one is START_ROOM m clear, #1285 point 7)
    const r = b - GAP - s0, c = nv < MOVING && vl > 0.05 && r < START_ROOM ? 0 : Math.sqrt(2 * FOLLOW * Math.max(0, r + (vl * vl) / (2 * BRAKE)));
    if (c < H.cap) { H.cap = c; H.capBy = who; }
  }

  // The second tram at a stop: standing behind another with its whole length on the platform of its trip's next stop,
  // it serves the stop from there (the head's note): its timetable time goes to the stop's departure once it has stood
  // EXCHANGE s and the departure has come
  _serveBehind(n, dt) {
    const why = n.why === 'tram' || n.why === 'switch';
    if (!why || n.v > 0.05 || n.move.kind !== 'trip' || !this.junctions) { if (!why) n.serve = null; return; }
    const s = n.place.s, off = n.off, K = n.move.knots.find(([ks, dep]) => ks + off >= s - 1 && dep > n.tau);
    if (!K || K[0] + off - s > 80) { n.serve = null; return; }
    const st = this.junctions.bind(n.R).stops.find((x) => Math.abs(x.s - K[0] - off) < 12 && x.p0 != null && x.p1 != null);
    if (!st || s - n.place.length < Math.min(st.p0, st.p1) - 3) { n.serve = null; return; }
    if (n.serve?.k !== K[0]) n.serve = { k: K[0], t: 0 };
    n.serve.t += dt;
    if (n.serve.t >= EXCHANGE && this.t >= K[1]) { n.tau = Math.max(n.tau, Math.min(this.t, K[1] + 0.01)); n.served = (n.served || 0) + 1; n.serve = null; }
  }

  // (a near tram as the right of way reads it)
  _body(v, n) {
    return { n, id: v, R: n.R, s: n.place.s, length: n.place.length, pts: n.pts, v: n.v, sigRoom: n.sigRoom ?? Infinity,
      held: n.v < 0.1 && n.why !== 'cross', box: n.box ?? null, late: n.late || 0, stood: n.stood || 0, key: this._key(v) };
  }

  // (a body's place in that order: its key, else its vehicle's)
  _keyOf(x) { return x.key ?? (x.id === 'us' ? '' : this._key(x.id)); }

  // (a vehicle's line/run: the right of way's order, ours ('') before any; made once, not twice a pair a step)
  _key(v) {
    let k = this.keys.get(v);
    if (k === undefined) this.keys.set(v, (k = `${v.line}/${v.run}`));
    return k;
  }

  // whether one's tail is on the other's route (one track: the one behind follows, the rule above). Ours read on its
  // route's pass near it (a run's route passes a track every other trip, #1285): on any pass, a tram arriving at
  // Petřiny lay on our run's trip 4 and settled nothing with ours, which stood at the first stop: it drove on until
  // each stood with its body in the other's way
  // (and only where that tail is no further back than the other's own: one that has come onto track the other left long
  // ago follows nobody. 21/4 leaving Sídliště Barrandov's arrival stop came so onto the way 15/12 had taken round the
  // loop, whose end crosses it: their order was dropped 4 m before the crossing, both went in and stood nose to nose
  // for the rest of the evening, eight trams behind them, #1017)
  _sameTrack(a, b) {
    const on = (x, y) => {
      const q = this._sOn(this._along(x.R), y.R, y.s - y.length, x.me || x.id?.works ? x.s : null);
      return q !== null && q > x.s - x.length - GAP;
    };
    return on(a, b) || on(b, a);
  }

  // a tram's way ahead as points, WAY_STEP m apart, WAY_LOOK m on (not past its route's end); `out`: the array (and its
  // points) written over
  _wayPts(R, s, out = []) {
    let k = 0;
    for (let d = WAY_STEP; d <= WAY_LOOK && s + d <= R.length; d += WAY_STEP, k++) this._xy(R, s + d, out[k] || (out[k] = [0, 0]));
    out.length = k;
    return out;
  }

  // Which points of the looks' bodies and ways lie within FOUL of each other's, by a grid of FOUL m cells (a point within
  // FOUL of another lies in its cell or one of the eight round it): for trams i, j of `all`, `first[i * N + j]` the first
  // point of i's way within FOUL of a point of j's body or way (-1: none), `into[i * N + j]` 1 where a point of i's body
  // is within FOUL of one of j's way. The pairs' tests as before, every point against every other's (#1284)
  _hits(all) {
    const N = all.length;
    let P = 0;
    for (const a of all) P += a.pts.length + a.way.length;
    let G = this._grid;
    if (!G || G.X.length < P || G.first.length < N * N) {
      const n = Math.max(1024, 2 * P), m = Math.max(64, 2 * N * N);
      let B = 1024;
      while (B < 2 * n) B *= 2;
      G = this._grid = { X: new Float64Array(n), Y: new Float64Array(n), own: new Int32Array(n), way: new Uint8Array(n),
        next: new Int32Array(n), head: new Int32Array(B), first: new Int32Array(m), into: new Uint8Array(m), N: 0 };
    }
    const { X, Y, own, way, next, head, first, into } = G, mask = head.length - 1, F2 = FOUL * FOUL;
    const cell = (cx, cy) => (Math.imul(cx, 73856093) ^ Math.imul(cy, 19349663)) & mask;
    head.fill(-1);
    first.fill(-1, 0, N * N);
    into.fill(0, 0, N * N);
    G.N = N;
    let k = 0;
    for (let i = 0; i < N; i++) {
      for (const set of [all[i].pts, all[i].way]) for (const q of set) {
        const h = cell(Math.floor(q[0] / FOUL), Math.floor(q[1] / FOUL));
        X[k] = q[0]; Y[k] = q[1]; own[k] = i; way[k] = set === all[i].way ? 1 : 0; next[k] = head[h]; head[h] = k++;
      }
    }
    for (let i = 0; i < N; i++) {
      const a = all[i];
      // (each point of i's way in order: the first near each other tram's body or way)
      for (let w = 0; w < a.way.length; w++) {
        const x = a.way[w][0], y = a.way[w][1], cx = Math.floor(x / FOUL), cy = Math.floor(y / FOUL);
        for (let ox = -1; ox <= 1; ox++) for (let oy = -1; oy <= 1; oy++) {
          for (let c = head[cell(cx + ox, cy + oy)]; c >= 0; c = next[c]) {
            const j = own[c];
            if (j === i || first[i * N + j] >= 0) continue;
            const dx = X[c] - x, dy = Y[c] - y;
            if (dx * dx + dy * dy < F2) first[i * N + j] = w;
          }
        }
      }
      // (i's body in another's way)
      for (const q of a.pts) {
        const x = q[0], y = q[1], cx = Math.floor(x / FOUL), cy = Math.floor(y / FOUL);
        for (let ox = -1; ox <= 1; ox++) for (let oy = -1; oy <= 1; oy++) {
          for (let c = head[cell(cx + ox, cy + oy)]; c >= 0; c = next[c]) {
            const j = own[c];
            if (j === i || !way[c] || into[i * N + j]) continue;
            const dx = X[c] - x, dy = Y[c] - y;
            if (dx * dx + dy * dy < F2) into[i * N + j] = 1;
          }
        }
      }
    }
    return G;
  }

  // The nearest crossing each tram must wait at. Keep the other tram's index for the
  // three-way check below. On a second look only the one now giving way is skipped.
  _waitFor(all, H, i, skip = -1) {
    const a = all[i];
    a.at = null; a.to = -1;
    for (let j = 0; j < H.N; j++) {
      if (j === i || j === skip || H.first[i * H.N + j] < 0 || this._sameTrack(a, all[j])) continue;
      const d = this._giveWay(a, all[j], H, i, j);
      if (d !== null && (a.at === null || a.s + d < a.at)) { a.at = a.s + d; a.to = j; }
    }
  }

  _crossings(all, H) {
    const { N, first, into } = H;
    for (let i = 0; i < N; i++) this._waitFor(all, H, i);
    // Újezd, city22 seed 2: B already across A's track and C across B's, but C
    // waits for A. Standing behind B, A would span C's way too. While A can still
    // stop clear of C, let C go first. Never overrule a body already in the way.
    for (let i = 0; i < N; i++) {
      const a = all[i], j = a.to;
      if (j < 0 || !into[j * N + i]) continue;
      const k = all[j].to;
      if (k < 0 || all[k].to !== i || !into[k * N + j] || into[i * N + k]) continue;
      const d = (first[i * N + k] + 1) * WAY_STEP;
      if (!d || d >= a.at - a.s || a.at - a.s - d > a.length + GAP) continue;
      // Check room to start yielding, not to keep yielding. At Na Poříčí (city23 rain)
      // 26/9 took its way back from 24/16 as it reached braking distance, trapping both and 8/4.
      if ((a.me || a.n.yieldTo !== all[k].id) && d < GAP + a.v + a.v * a.v / (2 * ME_BRAKE)) continue;
      a.at = a.s + d; a.to = k;
      this._waitFor(all, H, k, i);
    }
    // (nor does a tram stand waiting with its body across a third one's way: it waits before that way instead, while it
    // still can (a driver enters no junction he cannot leave). 6/16 at Karlovo náměstí waited for 21/4 and then 10/14
    // standing across 24/12's way, 24/12 went as far as it and stood across 10/14's: a ring that held 47 trams for the
    // rest of the morning, #1017)
    for (let i = 0; i < N; i++) {
      const a = all[i];
      let box = null;
      for (let again = true; again && a.at !== null;) {
        again = false;
        for (let k = 0; k < N; k++) {
          const f = first[i * N + k];
          if (k === i || k === a.to || f < 0 || into[i * N + k]) continue;
          const d = (f + 1) * WAY_STEP;
          if (a.s + d >= a.at || a.s + d < a.at - GAP - a.length) continue; // (not reached, or cleared)
          if (a.v > 0.1 && a.box !== all[k].id && d < GAP + a.v + a.v * a.v / (2 * ME_BRAKE)) continue; // (too near to stop)
          if (this._sameTrack(a, all[k])) continue;
          a.at = a.s + d; box = all[k].id; again = true;
        }
      }
      if (a.me) this.meBox = box; else a.n.box = box;
    }
    for (const a of all) {
      const to = a.to < 0 ? null : all[a.to].id;
      if (a.me) this.meYield = a.at === null ? null : { at: a.at, to };
      else Object.assign(a.n, { yieldAt: a.at, yieldTo: to });
    }
  }

  // m along a's way to where it waits for b (the first point of its way within FOUL m of b's body or way), or null:
  // it waits where b is in the stretch they share, or is nearer to it and neither stands nor has a head at stop before it
  // (`H`: the look's points near each other's, _hits, a and b its i and j; without it, the pair's own)
  _giveWay(a, b, H = this._hits([a, b]), i = 0, j = 1) {
    const N = H.N, da = H.first[i * N + j];
    if (da < 0) return null;
    const S = this._orderSeen, pk = S && !a.me && !b.me ? this._pairKey(a, b) : null;
    if (pk) S.add(pk);
    const d = (da + 1) * WAY_STEP;
    const bIn = H.into[j * N + i] === 1, aIn = H.into[i * N + j] === 1;
    if (bIn) return aIn ? null : d;
    if (aIn || b.held) return null;
    const db = H.first[j * N + i];
    if (db < 0 || (db + 1) * WAY_STEP > b.sigRoom) return null;
    // (one too near to stop before the stretch keeps its way: a tram moving off a stop beside a merge took it from
    // ours at speed, the autopilot's one collision on line 22's route)
    // (ours by the autopilot's braking and a second to see it; another by its own, which brings it to a stand exactly
    // at its waiting point: with any margin on that, one braking to wait counted as too near, took its way back 20 m
    // before Letenská's shared track and met the one it had waited for)
    const committed = (x, m) => x.v > 1 && m < (x.me ? (x.v * x.v) / 1.6 + x.v : (x.v * x.v) / (2 * BRAKE) - 3);
    if (committed(a, d)) return null;
    if (committed(b, (db + 1) * WAY_STEP)) return d;
    const first2 = this._keyOf(b) < this._keyOf(a);
    // (else in one fixed order, ours before any: by their distances three trams at one junction each waited for the
    // next, lines 26, 8 and 24 on line 23's route, and stood for good. One far off does not hold up one nearer)
    if (a.me) return null;
    if (b.me) {
      // (ours, first in the order, moving: waited for as one of the timetable's is, within GIVE_NEAR of a merge or a
      // crossing and head on FAR, the user, #1285 point 8: up to FAR they waited while ours crept to Strossmayerovo
      // náměstí's stop and went once it stood. And wherever ours could not stop for this one at the autopilot's planned
      // braking and a second to see it: ours brakes as a tram does, the timetable's at once)
      const m = (db + 1) * WAY_STEP;
      if (this._headOn(a, b, da)) return !(m > FAR && da < db) ? d : null;
      return m <= Math.max(GIVE_NEAR, Math.min(FAR, (b.v * b.v) / (2 * ME_BRAKE) + b.v)) ? d : null;
    }
    // (two of the timetable's, the user, #1272: only one due first, by its timetable (the later of the two, the order
    // between equals); moving, only near the stretch; standing, itself held up, only for GIVE_UP s of its standing:
    // then this one goes, and the stretch is the first one's in it. One order whether it moves or stands: with the
    // line order for a moving one, two side by side behind a third at Výstaviště took turns, 12/5 waiting for 5/17
    // standing, due first, 5/17 for 12/5 moving, first in the line order, #1274)
    // (the order settled as their ways first meet, and kept while they meet (`_order`): the one waiting grows late, and
    // its lateness a second over the other's made it the one due first; 4/5 and 5/10 on line 9 seed 4 at 19:13, at a
    // crossing of the pack's, took turns, each creeping in as the other stood, until each one's body stood in the
    // other's way and 19 trams behind them stood for good, #1285)
    const la = a.late || 0, lb = b.late || 0;
    let due = lb > la + 1 || (Math.abs(lb - la) <= 1 && first2);
    if (pk) {
      const f = this._order.get(pk);
      if (f === undefined) this._order.set(pk, due ? this._keyOf(b) : this._keyOf(a)); else due = f === this._keyOf(b);
    }
    if (!due) return null;
    if (b.v > MOVING) {
      // (head on, as on a single track: the old reach, FAR, else both go in and meet in it; at a merge or a crossing the
      // one that waits goes in behind or across)
      return (this._headOn(a, b, da) ? !((db + 1) * WAY_STEP > FAR && da < db) : (db + 1) * WAY_STEP <= GIVE_NEAR) ? d : null;
    }
    return (b.stood || 0) < GIVE_UP ? d : null;
  }

  // (_giveWay's: the pair's key in `_order`, the same either way round)
  _pairKey(a, b) {
    const ka = this._keyOf(a), kb = this._keyOf(b);
    return ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`;
  }

  // whether a's and b's ways run against each other where a's (its point da) meets b's
  _headOn(a, b, da) {
    const dir = (way, x) => { const k = Math.max(0, Math.min(x, way.length - 2)), q = way[Math.min(k + 1, way.length - 1)]; return [q[0] - way[k][0], q[1] - way[k][1]]; };
    const at = a.way[da], u = dir(a.way, da);
    let near = 0, e = Infinity;
    for (let k = 0; k < b.way.length; k++) { const fx = b.way[k][0] - at[0], fy = b.way[k][1] - at[1], f = fx * fx + fy * fy; if (f < e) { e = f; near = k; } }
    const w = dir(b.way, near);
    return u[0] * w[0] + u[1] * w[1] < -0.5 * Math.sqrt((u[0] * u[0] + u[1] * u[1]) * (w[0] * w[0] + w[1] * w[1]));
  }

  // a route's point [x, y] at s (within its ends), into `out` (none: a new one)
  _xy(R, s, out) {
    const q = Math.max(0, Math.min(R.length, s)), p = R.pieces[R.index(q)];
    return this.graph.pointAlong(p.edge, 0, p.from + (q - p.s0) * p.k, out);
  }

  // At entry, change of route and each advance, before the next tram takes its turn in this same step.
  // Bound the actual samples, including bends between the two ends. Kept with the switch off too: turned on in a
  // running ride, the search ahead finds every tram's place as it is.
  _setBody(n, pts = null) {
    const { s, length } = n.place;
    n.pts = pts || this._pts(n.R, s, length, n.pts || []);
    n.tail = n.R.placeAt(Math.max(0, Math.min(n.R.length, s - length)), n.tail || {});
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const p of n.pts) {
      x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]);
      y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]);
    }
    n.x0 = x0; n.x1 = x1; n.y0 = y0; n.y1 = y1;
  }

  // a body's centre line as points: from its front at s on R back over its length; `out`: the array (and its points)
  // written over
  _pts(R, s, l, out = []) {
    let k = 0;
    for (let d = 0; d < l; d += BODY_STEP, k++) this._xy(R, s - d, out[k] || (out[k] = [0, 0]));
    this._xy(R, s - l, out[k] || (out[k] = [0, 0]));
    out.length = k + 1;
    return out;
  }

  // m from s0 along R to the first point of the way within FOUL m of a body's points, looking `look` m on; null: free.
  // `W`: the way's points kept from s0 on R ({ R, s0, n, xy }) for the next body's check of the same way, filled as far
  // as one was asked (a tram's way was made again for every other tram near, every step, #1284)
  _fouled(R, s0, look, pts, W = null) {
    if (!pts?.length) return null;
    const kept = W !== null && W.R === R && W.s0 === s0, p = this._f, F2 = FOUL * FOUL;
    for (let k = 0, d = 0; d <= look; k++, d += WAY_STEP) {
      if (kept && k < W.n) { p[0] = W.xy[2 * k]; p[1] = W.xy[2 * k + 1]; } else {
        this._xy(R, s0 + d, p);
        if (kept && k === W.n && 2 * k + 1 < W.xy.length) { W.xy[2 * k] = p[0]; W.xy[2 * k + 1] = p[1]; W.n++; }
      }
      if (k === 0) {
        // (a body further than the look and FOUL from the way's start is not in it)
        let near = Infinity;
        for (const q of pts) { const dx = q[0] - p[0], dy = q[1] - p[1], e = dx * dx + dy * dy; if (e < near) near = e; }
        if (near > (look + FOUL) * (look + FOUL)) return null;
      }
      for (const q of pts) { const dx = q[0] - p[0], dy = q[1] - p[1]; if (dx * dx + dy * dy < F2) return d; }
    }
    return null;
  }

  // m from route position s on `route` to what a tram driving at v m/s must stop before: the tail of the nearest tram
  // ahead on its track, or the first point of its way another tram's body is in; null: free (the player's, src/rideGame.js)
  // m from the player's front to where it gives way to another tram (the last look's), or null
  yieldAhead(s) {
    return this.meYield && this.meYield.at > s - 1 ? Math.max(0, this.meYield.at - s) : null;
  }

  roomAhead(route, s, v = 0) {
    let room = this.gapAhead(route, s);
    // (as far as ours needs to stop, ME_LOOK: by the timetable's trams' BRAKE a body across its way 50 m on came into the
    // look at 36 km/h with 1.0 m/s² needed, more than the autopilot plans: two collisions at Lihovar, #1017)
    const A = this._along(route), look = Math.min(SIGHT, (v * v) / (2 * ME_LOOK) + 25), W = this._wayP;
    W.R = route; W.s0 = s; W.n = 0;
    for (const [u, m] of this.near) {
      if (this._sOn(A, m.R, m.place.s - m.place.length, s) !== null) continue;
      const d = this._fouled(route, s, look, m.pts || this._pts(m.R, m.place.s, m.place.length), W);
      if (d !== null && (room === null || d < room)) { room = d; this.aheadOf = u; }
    }
    return room;
  }

  // the s from now the tram is ready to leave a stop of its trip standing between route positions a and b (0: none): the
  // stop's departure by the tram's own timetable time, or late, once its passengers are off and on
  _ready(n, a, b) {
    const K = n.move.kind === 'trip' ? n.move.knots : null;
    if (!K) return 0;
    for (const k of K) {
      const s = k[0], dep = k[1];
      if (s <= a || s >= b || s < n.place.s - 3 || dep <= n.tau) continue;
      // (late, it leaves once its passengers are off and on)
      return this.t - n.tau > 0.5 ? EXCHANGE : Math.max(dep - n.tau, EXCHANGE);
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
      // (the first pass, or with `near` the pass nearest that within PASS_NEAR: src/placementAlong.js sOf)
      a = { sOf: (e, m, d, near = null) => {
        let best = null;
        for (const k of on.get(`${e},${d}`) || []) {
          const p = R.pieces[k];
          if (!(Math.min(p.from, p.to) - 1e-6 <= m && m <= Math.max(p.from, p.to) + 1e-6)) continue;
          const s = p.s0 + (p.s1 - p.s0) * Math.abs(m - p.from) / (Math.abs(p.to - p.from) || 1);
          if (near === null) return s;
          if (Math.abs(s - near) <= PASS_NEAR && (best === null || Math.abs(s - near) < Math.abs(best - near))) best = s;
        }
        return best;
      } };
      this.alongs.set(R, a);
    }
    return a;
  }

  // route position s of route R, read along reader A's route: its s there, or null where A's route does not pass it
  // (`near`: a route s; the pass of A's route nearest it, where the route passes the place more than once: a run's
  // trips over the same track, #1285. Without it the first pass: a tram on our track on trip 3 lay at trip 1's pass,
  // behind us, and the autopilot drove through it)
  _sOn(A, R, s, near = null) {
    const q = R.placeAt(Math.max(0, Math.min(R.length, s)), this._q); // (read at once: a kept object, #1284)
    return q ? A.sOf(q.edge, q.off, q.dir, near) : null;
  }

  // Where the front of a tram whose tail is at `tail` on reader A's route lies there: its front's place on that route
  // where it is the tail's and a length on, else a length past the tail (its front has left the route at a switch: read
  // by its own place it lay where A's route comes over that branch again, 230 km on on a ride's route made round its
  // loops, and a tram 500 m behind ours, turning off, counted as before our front: the autopilot's two "collisions" on
  // line 37's route)
  _front(A, R, s, l, tail) {
    if (tail === null) return null;
    const f = this._sOn(A, R, s, tail);
    return f !== null && Math.abs(f - tail - l) < 3 ? f : tail + l;
  }

  // The departure from a terminus vehicle u is there for, near: { line, run, dep (the timetable's), late (s it will leave
  // after that, as far as its own lateness and the layover it has left tell), m (from its front to where its way there
  // ends) } where it stands on a resting track, drives to or stands at its next trip's first stop, or comes into the terminus within `reach` m of its trip's end; else null (src/rideGame.js waitsBehind)
  leaves(u, reach = 200) {
    const n = this.near.get(u), p = u?.plan;
    if (!n || !p) return null;
    const i = p.indexOf(n.move), here = n.move.kind === 'trip' && n.tau <= n.move.knots[0][1];
    if (n.move.kind === 'trip' && !here && n.R.length - n.place.s > reach) return null;
    if (n.move.kind === 'out') return null;
    const next = here ? n.move : p.slice(i + 1).find((m) => m.kind === 'trip');
    const rest = n.move.kind === 'rest' ? n.move : p[i + 1]?.kind === 'rest' ? p[i + 1] : null;
    const left = here || !rest ? 0 : rest.legs.reduce((x, g, j) => x + Math.max(0, g.t0 - Math.max(n.tau, j ? rest.legs[j - 1].t1 : rest.t0)), 0);
    return next ? { line: String(next.trip.line), run: `${u.line}/${u.run}`, dep: next.trip.dep, late: Math.max(0, this.t - next.trip.dep, here ? 0 : n.late - left), m: n.R.length - n.place.s } : null;
  }

  // m from route position s on `route` to the tail of the nearest near tram ahead on it, or null
  gapAhead(route, s) {
    const A = this._along(route);
    let gap = null;
    this.aheadOf = null; // (the vehicle that is: for the collision's message)
    for (const [u, m] of this.near) {
      const tail = this._sOn(A, m.R, m.place.s - m.place.length, s);
      if (tail === null) continue; // (one merging in is not on the track yet: roomAhead reads its body)
      const f = this._front(A, m.R, m.place.s, m.place.length, tail), b = tail;
      if (f <= s || b - s > SIGHT) continue;
      if (gap === null || b - s < gap) { gap = Math.max(0, b - s); this.aheadOf = u; }
    }
    return gap;
  }

  // Vehicle v taken near where its plan has it at its own time tau (`w`; t the clock): true, or false where it cannot be
  // put there yet, 'behind' where those standing before it take its place back and it cannot stand there either
  _add(v, w, t, tau = t) {
    // (where the timetable has it another tram may stand, held up: it appears behind that one's tail, or not yet where
    // that is more than BACK m back or off its way's start; early on a move's way that goes on from the last one's, on
    // the two joined, #1272)
    const len = this.length(v.cars ?? 1), way = this._way(v, w, len), R = way.R, A = this._along(R);
    let s = w.s + way.off, back = false;
    for (let pass = 0; pass < 4; pass++) {
      let moved = false;
      for (const b of this._bodies()) {
        const tail = this._sOn(A, b.R, b.s - b.l, v.works ? s : null);
        if (tail === null) continue;
        const f = this._front(A, b.R, b.s, b.l, tail), r = tail;
        if (s - len < f + GAP && s > r - GAP) { s = r - GAP; moved = back = true; }
      }
      if (!moved) break;
    }
    const no = back ? 'behind' : false; // (its time stands: run on, it would come out before the one it is behind)
    if (s < len || w.s + way.off - s > BACK) return no;
    // (nor just ahead of one that drives: within what it needs to stop)
    for (const b of this._bodies()) {
      const f = this._sOn(A, b.R, b.s, v.works ? s : null);
      if (f !== null && s - len >= f - 1e-6 && s - len - f < (b.v * b.v) / 1.6 + b.v + 5) return no;
    }
    // (nor onto a merging or crossing track's tram)
    const mine = this._pts(R, s, len);
    for (const b of this._bodies()) {
      if (this._sOn(A, b.R, b.s - b.l, v.works ? s : null) !== null) continue;
      const theirs = this._pts(b.R, b.s, b.l);
      if (mine.some((p) => theirs.some((q) => (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < FOUL * FOUL))) return no;
      // (nor into a stretch it shares with one already in it the other way: the timetable knows no single track, and
      // has two trams on Letenská's at once; it appears once the other is out)
      const ahead = this._wayPts(R, s), their = this._wayPts(b.R, b.s);
      const hit = (ps, qs) => ps.some((p) => qs.some((q) => (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < FOUL * FOUL));
      if (hit(mine, their) && hit(theirs, ahead)) return no;
    }
    const model = this._model(v);
    this.world.add(model);
    // (its speed as the timetable has it: where it was half a second before)
    const w0 = this.fleet.where(v, tau - 0.5), v0 = s === w.s + way.off && w0 && w0.R === w.R && w0.move === w.move ? Math.max(0, (w.s - w0.s) / 0.5) : 0;
    // (`R` the way it drives, `base` the plan's own and `off` its places' shift on R)
    const n = { place: new TrackPlace(R, s, len, true), R, base: w.R, off: way.off, move: w.move, model, behind: 0, serve: null, tau, v: v0, late: t - tau, why: null, go: null, stopFor: null };
    this._setBody(n, mine);
    this.near.set(v, n);
    this._sign(v, model, w.move);
    return true;
  }

  // A tram's model as it comes near, with its fleet numbers (#1285 point 6): dealt by the ride's dealer so that no two
  // near trams carry one, and given back as it leaves (_drop). The model is kept while it is away, its numbers with it
  // where they are free again as it comes back; where another has been dealt them meanwhile, it is made anew with
  // others. (The day has 571 vehicles, 1065 cars, at most 850 cars out at once; the detailed T3's fleet 292 numbers:
  // none could keep its numbers the day through. From its numbers' hash before, without a dealer, and two near trams
  // carried one: fb-20261213-184807-bf5882bd)
  _model(v) {
    let model = this.models.get(v);
    // (a decorated tram stays a T3, #1547: the strings of lights are laid on its body alone)
    if (!model && !v.works && !this.festive?.has(v) && (model = this.types?.model(v))) this.models.set(v, model);
    if (model?.userData.tramType) { this.types.show(model, true); return model; }
    if (model && this.dealer && !v.works && !this.dealer.again(model.userData.dealt?.numbers)) {
      disposeModel(model);
      this.models.delete(v);
      model = null;
    }
    if (model) return model;
    if (v.works) { model = v.make(); model.userData.vehicle = v; return this._keep(v, model); } // (its own model, no fleet number dealt)
    const trip = v.trips[0], cars = v.cars ?? 1, dealt = this.dealer?.deal(cars) ?? null;
    model = makeT3({ line: v.line, cars, vehicle: this.vehicle, run: `${v.digit ?? ''}${String(v.run).padStart(2, '0')}`, dest: trip.head || null, dealt });
    model.userData.vehicle = v;
    model.userData.dealt = dealt;
    if (this.festive?.has(v)) this.festive.dress(model); // (a Christmas tram of the season's days, #1547: drawn only)
    return this._keep(v, model);
  }
  _keep(v, model) {
    // (its matrices made again only once a pose has moved it, pose: a standing tram's stay as they were, #1284. The
    // world it stands in does not move)
    const update = model.updateMatrixWorld;
    // (nor while it is hidden, drawn by src/farTrams.js or src/nearTrams.js)
    model.updateMatrixWorld = function () { if (this.visible && this.userData.moved !== false) { this.userData.moved = false; update.call(this, true); } };
    this.models.set(v, model);
    return model;
  }

  // The season's decorated trams (#1547): `festive` is src/christmasTram.js festive(), given once its module has
  // loaded; the models made before then are dressed here, and moved so that the new parts get their places.
  wear(festive) {
    this.festive = festive;
    for (const [v, model] of [...this.models]) {
      if (!festive.has(v)) continue;
      if (!model.userData.tramType) { festive.dress(model); model.userData.moved = true; continue; }
      // (one drawn as a type of its own before the module came, #1520: a T3 from here on, _model dresses it)
      const n = this.near.get(v);
      if (n) { this.far(n, false, false); this.world.remove(model); }
      this.types.show(model, false); this.types.forget(model); this.models.delete(v);
      if (n) { n.model = this._model(v); this.world.add(n.model); n.model.userData.moved = true; this._sign(v, n.model, n.move); }
    }
  }

  // The way a tram drives move `w.move` on (#1272): the move's own, or, where its front is less than its length, GAP and
  // LEAD into it (or `from` is given: its front that far along the last move's way) and the last move's way goes on into
  // it, that way's final metres and the move's joined. { R, off: m the plan's places lie further along R }
  _way(v, w, len, from = null) {
    const need = len + GAP + LEAD;
    if (from === null && w.s >= need) return { R: w.R, off: 0 };
    const p = v.plan, i = p ? p.indexOf(w.move) : -1, prev = i > 0 ? p[i - 1].segs[0] : null;
    if (!prev || !this._goesOn(prev, w.R)) return { R: w.R, off: 0 };
    const cut = Math.max(0, Math.min(prev.length - need, from === null ? Infinity : from - len - GAP));
    let m = this.ways.get(w.R);
    if (!m) this.ways.set(w.R, (m = new Map()));
    let e = m.get(prev);
    if (!e || e[0] > cut + 1e-6) m.set(prev, (e = [cut, joined(this.graph, prev, cut, w.R)]));
    return { R: e[1], off: prev.length - e[0] };
  }

  // whether route C goes on from route R's end: where R ends, C begins (on the same edge the same way, or past their
  // node), heading the same way (no reversal between)
  _goesOn(R, C) {
    const z = R.pieces[R.pieces.length - 1], a = C.pieces[0];
    if (z.edge === a.edge && z.dir === a.dir && Math.abs(z.to - a.from) < 0.5) return true;
    const p = this._xy(R, R.length), q = this._xy(C, 0);
    if (Math.hypot(q[0] - p[0], q[1] - p[1]) > 0.5) return false;
    const p0 = this._xy(R, R.length - 2), q1 = this._xy(C, 2);
    return (p[0] - p0[0]) * (q1[0] - q[0]) + (p[1] - p0[1]) * (q1[1] - q[1]) > 0;
  }

  // A near tram's next move, on from the way it is on (#1272): put on the move's way joined after the last one's final
  // metres, where it is; false (left as it is) past a reversal, or where it is not on the move just before
  _onward(v, n, w) {
    const p = v.plan, i = p.indexOf(w.move);
    if (i < 1 || p[i - 1] !== n.move) return false;
    const from = n.place.s - n.off, prev = n.base; // (its front along the last move's own way)
    const way = this._way(v, w, n.place.length, from);
    if (way.R === w.R && !way.off) return false;
    const s = from - (prev.length - way.off), len = n.place.length;
    if (s < len) return false;
    n.place._release(true);
    n.place.unlock();
    this.junctions?.forget(v);
    Object.assign(n, { place: new TrackPlace(way.R, s, len, true), R: way.R, base: w.R, off: way.off, move: w.move, serve: null, go: null, stopFor: null });
    this._setBody(n, this._pts(n.R, s, len)); // (from s itself: the place's own is rounded through its edge)
    this._sign(v, n.model, w.move);
    return true;
  }

  // the sign of a tram on `move`: its trip's, or (on its way out, its turns and resting tracks) the next trip's, past its
  // last trip the last one's (line, destination, run)
  _sign(v, model, move) {
    if (v.works) return; // (it shows no line)
    const p = v.plan || [], i = p.indexOf(move);
    let m = p.slice(Math.max(0, i)).find((x) => x.kind === 'trip');
    if (!m) for (let k = i; k >= 0 && !m; k--) if (p[k]?.kind === 'trip') m = p[k];
    if (!m) return;
    const d = model.userData;
    if (d.tramType || d.mats?.ledMat) {
      d.signCalls = signCalls(this.fleet.day, m.trip, this.fleet.shapes?.get(m.trip.shape)?.stops);
      if (d.tramType) {
        const day = this.fleet.day, head = m.trip.head || day?.trips?.[m.trip.i]?.[4] || null;
        const sign = withTransfer(head, day?.headIcons?.get(m.trip.id));
        this.types.sign(model, String(m.trip.line), sign, d.signCalls);
        return;
      }
    }
    setConsistLine(model, String(m.trip.line), m.trip.head || null, model.userData.run);
  }

  // the trams on the track: the near ones and the player's, each { R, s (its front), l }
  _bodies() {
    const out = [...this.near.values()].map((n) => ({ R: n.R, s: n.place.s, l: n.place.length, v: n.v }));
    const me = this.player?.();
    if (me) out.push({ R: me.route, s: me.s, l: me.length, v: me.v ?? 0 });
    return out;
  }

  _drop(v, n) {
    n.place._release(true);
    n.place.unlock();
    this.junctions?.forget(v);
    this.far(n, false, false);
    this.world.remove(n.model);
    if (n.model.userData.tramType) { this.types.show(n.model, false); this.types.forget(n.model); this.models.delete(v); }
    this.dealer?.give(n.model.userData.dealt?.numbers); // (its numbers free for another; it takes them again where they still are)
    this.near.delete(v);
  }

  // every tram driven taken off the graph and out of the world (the player's ride ended, src/cityDrive.js, #1202)
  clear() {
    for (const [v, n] of this.near) this._drop(v, n);
    for (const model of this.models.values()) disposeModel(model);
    this.models.clear();
    this.types?.dispose();
  }

  _at(R, q, out = [0, 0, 0, 0]) {
    const s = Math.max(0, Math.min(R.length, q)), p = R.pieces[R.index(s)], off = p.from + (s - p.s0) * p.k;
    const xy = this.graph.pointAlong(p.edge, 0, off, this._p);
    out[0] = xy[0]; out[1] = xy[1]; out[2] = this.z(p.edge, off); out[3] = 0;
    return out;
  }

  // What a near tram shows (#1313, as the line game's AI trams, src/trafficView.js): its brake lamps while it slows or
  // stands, its indicators before and through a junction turn of its way (src/indicators.js; at kerb stops none: the
  // city's stops do not say which cross a car lane yet), its doors open at a stop of its trip until DOOR_CLOSE s before it
  // leaves (`open`: the caller eases them, as a set's doors move)
  looks(n, out = {}) {
    const braking = !!n.braking || n.v < 0.05; // (one not driven since it came near stands: _add)
    let turns = this.turns.get(n.R);
    if (!turns) this.turns.set(n.R, (turns = this._turns(n.R)));
    out.braking = braking; out.indicate = indicating(turns, NONE, n.place.s, n.v, braking); out.open = this._open(n);
    return out;
  }

  // (standing where its timetable has it at a stop: not held short of it behind another, n.behind)
  _open(n) {
    const t = this.t, u = n.stopUntil ?? null;
    return n.v < 0.05 && u !== null && (n.behind ?? 0) < AT_STOP && (u > t ? u - t > DOOR_CLOSE : (n.dwell || 0) < EXCHANGE - DOOR_CLOSE);
  }

  // a way's junction turns (src/indicators.js junctionTurns over its facing switches, src/graphRoute.js)
  _turns(R) {
    const p = [0, 0], q = [0, 0];
    const at = (s) => { this._xy(R, s, p); return { x: p[0], y: p[1] }; };
    const heading = (s, span = 3) => {
      const [ax, ay] = this._xy(R, Math.max(0, s - span), p), [bx, by] = this._xy(R, Math.min(R.length, s + span), q);
      const l = Math.hypot(bx - ax, by - ay) || 1;
      return { hx: (bx - ax) / l, hy: (by - ay) / l };
    };
    try { return junctionTurns({ heading }, R.facing(at)); } catch (e) { console.warn('a timetable tram way: no junction turns', e); return []; }
  }

  _dist(R, s, x, y) { const p = this._xy(R, s, this._p), dx = p[0] - x, dy = p[1] - y; return Math.sqrt(dx * dx + dy * dy); }

  // the near ones' models where their places are (each frame): `u` of the way from where each stood before the last step
  // to where it stands (src/cityDrive.js drawnS, #1267), none across a jump over JUMP m or onto another route
  // Their looks posed too (#1313): the brake lamps, the indicators, the doors and the collector at the wire's height over
  // its first car's pantograph (read as it moves), on a detailed model's full level (its light one has none, src/rigged.js)
  pose(u = 1) {
    this.types?.begin(this.t ?? 0);
    for (const [v, n] of this.near) {
      const s = u < 1 && n.wasR === n.R && n.was !== undefined && Math.abs(n.place.s - n.was) <= JUMP ? n.was + (n.place.s - n.was) * u : n.place.s;
      const M = n.model, d = M.userData;
      if (d.tramType) { this.types.pose(n, s, n.at ||= (q) => this._at(n.R, q), this.looks(n), (this.t ?? 0) + 0.17 * ((v.run | 0) % 4)); continue; }
      if (d.signCalls) setNextStop(M, d.signCalls[nextCall(d.signCalls, s - n.off)]?.name ?? null);
      // (one standing where it was drawn stays as it was, its matrices too: most of the near ones stand at stops and
      // signals, and their running gear was solved again every frame, #1284; its doors and collector move them too)
      if (s !== n.posed || n.R !== n.posedR) {
        n.posed = s; n.posedR = n.R;
        placeConsist(M, s, n.at ||= (q, out) => this._at(n.R, q, out));
        d.moved = true;
        if (this.wire) {
          const p = n.R.placeAt(Math.max(0, s - PANTO_FROM_FRONT), this._q);
          n.collector = p ? this.wire(p.edge, p.off) : null;
        }
      }
      this._poseLook(v, n);
    }
  }

  // A near tram drawn by src/farTrams.js from now on, its own model hidden and no longer posed, or by its model again,
  // posed as it stands (`pose`: not where it goes away)
  far(n, on, pose = true) {
    if (!!n.far === on) return;
    const M = n.model;
    n.far = on;
    M.visible = !on;
    setRiggedLevel(M, on ? 'light' : 'full'); // (its running gear is not solved on the light level: src/rigged.js gear)
    if (on || !pose) return;
    placeConsist(M, n.posed, n.at);
    M.userData.moved = true;
    n.lookKey = n.posedDoors = n.posedColl = undefined;
    this._poseLook(M.userData.vehicle, n);
  }

  // (pose's: its lamps, doors and collector)
  _poseLook(v, n) {
    const M = n.model, d = M.userData;
    if (!(d.kind === 'simple' || d.rigged)) return;
    // (posed only when what it shows changes: most stand with their lamps as they were; the indicators' blink as
    // src/models.js poseT3 has it, without its object a call)
    const L = this.looks(n, this._looks), sig = signalsAt(L.indicate, (this.t ?? 0) + 0.17 * ((v.run | 0) % 4), n.sig ||= { left: false, right: false }); // (its own: the lamps keep it)
    n.indicating = !!L.indicate; // keep the full model through the dark half of a blink too
    const doors = d.rigged ? n.doorU ?? 0 : 0, coll = d.rigged ? n.collector ?? null : null;
    const key = (L.braking ? 1 : 0) + (sig.left ? 2 : 0) + (sig.right ? 4 : 0);
    if (key === n.lookKey && doors === n.posedDoors && coll === n.posedColl) return;
    if (doors !== n.posedDoors || coll !== n.posedColl) d.moved = true; // (the doors' and collector's nodes move)
    n.lookKey = key; n.posedDoors = doors; n.posedColl = coll;
    const st = this._st;
    st.braking = L.braking; st.signals = sig;
    if (n.far) { updateLights(d.lampState, st); return; }
    if (d.rigged) { st.doors = doors; st.collector = coll ?? undefined; }
    poseT3(M, st);
  }
}
