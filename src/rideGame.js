// SPDX-License-Identifier: AGPL-3.0-or-later
// What the game's cab reads of a shift, given by the free ride (#1123): the desk and the overlays (src/hud.js,
// src/panel.js), the controls (src/input.js) and the sound (src/audio.js) are built round a shift's game
// (src/game.js), which the ride on the city's graph (src/freeRide.js, src/rideLists.js) has none of. This is the
// ride's side of what they read and call: the tram and its step, the doors, the bell, the heating's switches, the
// switch iron, the limit under the tram and the next lower one, the stops and the switch ahead, the messages.
//
// The rules here are the game's, as far as the ride has what they act on: the doors' times and the switch iron's walk
// (src/game.js DOOR_OPEN_TIME, crowbar), the limit under the whole tram and the limit ahead that needs braking soonest
// (limitUnder, nextLimitChange), the speed rules (_speedRules: overspeed said, scored on a run, and a derailment, #1257),
// and on a run the stops' rules and what the autopilot reads (below), the dead-man pedal (the menu's option), the doors
// open while moving, rolling back and locked wheels (_driveRules: the line game's points on a run, words off it), a
// collision's outcome, the sand box refilled at a trip's end, "at the platform" and the doors opened off it (#1309).
// Grip and heating are the line game's, including its climate penalty on a run with passengers (#1310).
// Not here: obstacles; off a run, a timetable and points.
//
// The route's tram signals (#1195) are heads of the city's junctions (src/cityJunctions.js `junctions`): each shows
// its group of its junction's program, our pantographs call it and check out, and the rules are the line game's
// (src/game.js _runJunction): a tram committed to the junction holds its go, one standing at the stop line with no
// call lit calls by hand, a head passed at stop costs 200 points on a run (said, without points, on the free ride).
// The timetable's trams ahead on our track (src/cityTrams.js `trams`) are what the autopilot keeps behind. Driven into
// one, the tram is held RECOVER s, and on a run it costs TRAM_PENALTY points; set back on the rails after a derailment,
// it is held as long. No time is added besides: the line game puts its clock on by 60 s (src/game.js _collision), but
// here the run's delay is what the hold costs it against the timetable (the user, 2026-12-14, #1309: "add timer to
// recover the car, something like 10s, don't add artificial delay").
//
// On a run of the timetable (#1184, `run`: src/cityRun.js through src/cityDrive.js) the route's stops are the run's,
// each with its departure in the timetable, and the stop rules are the line game's (src/stopRules.js): the zone where
// the front may stand, the points for the arrival's precision, a stop passed unserved and the departure's deviation (a
// trip's last stop is not timed). The clock is the timetable's (the page sets it).
// A trip is done at its last stop, served or passed: its points, penalties and stops since the trip before go to the
// page's card (`tripEnd`, src/runEnd.js, #1261). The run ends (`ended`) at its last stop, or where the player ends it
// off its route ('left', endHere); the ride then goes on free and keeps no timetable. A switch thrown against the
// route is said while it is ahead (thrown back, the ride is on the route again); the front past it, the tram is off the
// route (`off`, sjetí z trasy, OFF_ROUTE points, the user, 2026-12-13): the page offers the way back (src/cityDrive.js),
// and on the route again (src/freeRide.js rejoin) the stops left out are missed. Past the route's end,
// which is its last stop's sign, the run goes on through that stop's zone. A derailment (`derailed`) stands the tram
// until the player sets it back on the rails (`rerail`, the page's end screen); on a run its points stay and the run
// goes on. `finished` stays false here: the controls (src/input.js) and the page's frames go on after the run's end.
//
// A run's passengers (#1203 step 1; src/game.js _updateStops is the line game's): each stop's crowd from src/stopCrowd.js on a
// stream of the stop's own (the run's seed and the stop's index in the route's stops: the same on Continue and over the
// route's remakes), at its departure in the timetable; each trip's last stop everybody off. They go through the line
// game's consist (src/passengers/consist.js, the T3's saloon): those to alight get ready READY_DIST m out and get off on
// arrival, the stop's crowd boards through the open doors (counted: no places on the platform yet, step 2), those coming
// while the tram stands board after them, a full tram leaves the rest; the doorway clear lets the autopilot close
// (doorwayClear), one point a passenger, 10 for each who could not get off, 15 for each the doors closed on. The crowd is
// drawn (step 2, src/runCrowd.js). Those coming while the tram stands walk in to their door as the line game's comers
// (src/game.js _spawnWalker: from the platform's ends); with the city's walkers (#1193, src/cityTraffic.js) each is a
// walker of the traffic first, whose way ends at one of the platform's accesses when the stream has them come, and walks
// on from there (step 3, src/stopAccess.js, _comeOnFoot); one getting off walks to the access nearest their door and on
// as one of the city's walkers (walkerOut). One who would miss the tram at a walk but make it at a run runs, on the
// footways or along the platform, and the driver ready to leave waits for those running, WAITED_FOR points each who got
// on; those left behind wait for the next, no penalty (src/game.js _updateRunners, the user, #1203: at a platform from
// where it joins the footways, at a stop on the sidewalk from either way along it).
//
// With an end stop (#1146, src/rideGuide.js `guide`) a facing switch's required leg is the way's, not the one it lies
// in: the desk's chip says the side to take and whether the switch lies so, the minimap shows the way and each
// switch's state, and the contact in the wire ahead says to draw current or coast for the way's leg (src/cityDrive.js
// works the switch at it as the pantograph passes).
import { t } from './i18n.js';
import { PANTO_FROM_FRONT, CAR_PITCH, T3 } from './tram.js';
import { createConsist, passengerPerson, READY_DIST } from './passengers/consist.js';
import { crowdAt, demandAt } from './stopCrowd.js';
import { rng } from './random.js';
import { RailRecord } from './rail.js';
import { stopZone, arrived, missed, departed, needed } from './stopRules.js';
import { EXCHANGE } from './cityJunctions.js';
import { fmtDev, Game, JOIN_D, RUN_HOPE, RUN_IF, RUN_V, WAITED_FOR } from './game.js';
import { platformOf, walkOff, walkOffStep } from './platformRules.js';
import { CrowdWalk } from './crowdWalk.js';
import { bindsFirst, lowerAhead } from './edgeLimits.js';
import { DERAIL, FROG, derailRisk, stopPassPoints } from './speedRules.js';
import { CALL_TIME, ENTRY_BACK, PLATE_BACK, SELECT_REACH, shownNumber } from './speedSwitch.js';
import { RECEIVER } from './switchRadio.js';
import { walk } from './freeRide.js';

const DOOR_OPEN_TIME = 2.0, DOOR_CLOSE_TIME = 3.0; // s (src/game.js)
const DOOR_PASSABLE = 0.8; // the doors' share open from which passengers pass (src/game.js)
const NEAR_BACK = 200, NEAR_ON = 60; // m: the route's nearest point looked for round our tram (route.nearest)
const FRONT_ONLY = [{ Front: true }]; // (Dveře I: the first car's front door alone, src/game.js)
const COME_HEADWAY = 600; // s: the gap between trams a stop's comers are spread over (src/game.js _comeTo; the line game's from its timetable)
// (#1203 step 3) a comer on the city's footways is set on its way this many s before the stream has them at the access
// (at most the access's walk's length away); one not there this many s after it (held at a kerb, at a red light, turned
// back) walks on as a walker, not to this tram
const COME_LEAD = 25, COME_LATE = 30;
const IRON_REACH = 40;  // m ahead the driver walks to a switch with the iron (src/game.js crowbar)
export const COARSE = 10; // m between the points of our route on the minimap (and inspect's nearest, src/cityDrive.js)
const STAND = 15;       // m before its stop line a tram standing counts as standing at it (src/lineJunctions.js)
const SIGNAL_PENALTY = 200; // points for a head passed at stop (src/game.js)
const SECTION_PENALTY = 300; // points for a shared section's entry head passed at stop (the line game's, src/game.js)
const TRAM_PENALTY = 400; // points for running into the tram ahead (src/game.js _collision's 'obj.tramAhead')
const CAR_PENALTY = 300;  // points for a car driven into (src/game.js _collision's default)
const RECOVER = 10;      // s the tram is held after a collision, or once set back on the rails (the user, 2026-12-14, #1309)
const WAITS = 60;        // m to a tram ahead at a terminus the top bar names (waitsBehind, #1608)
const END_SHORT = 1;    // m short of a run's pull-in's end the autopilot stands (#1247): the yard's track end
const PULL_END = 5;     // m from it a tram standing has pulled in: the run's end
export const OFF_ROUTE = 150; // points for leaving a run's route by a switch (the line game's wrong switch, src/game.js)
export const OTHER_PLATFORM = 30; // served at the same terminus on another track (#1261, maintainer 2026-12-18)

export class RideGame {
  // ride: FreeRide; lists: RideLists or null (the data has no placement: no stops, the general speed nowhere);
  // tram: Tram; audio: TramAudio; lamps: the page's (src/input.js); tracks: the city's track records (the minimap's);
  // opts: { assist, rail (src/rail.js), toutAt }; junctions: src/cityJunctions.js CityJunctions or null (no signal then)
  constructor({ ride, lists, tram, audio, lamps, tracks, guide = null, run = null, clock = null, opts = {}, junctions = null, saloon = null, seed = 12345 }) {
    Object.assign(this, { ride, lists, tram, audio, lamps, guide, run, junctions });
    // (a run's passengers, #1203: the consist on the T3's saloon, its own stream as the line game's; none off a run)
    this.seed = seed;
    this.pax = run && saloon ? createConsist(saloon, { cars: tram.cars, crush: T3.crushCapacity, rand: rng(seed ^ 0x2490),
      onDepart: (k, a) => this._alighter(k, a) }) : null;
    this.crowdWalk = this.pax && new CrowdWalk(this); // (a stop's crowd on its way to the doors, #945)
    this.walkingOff = new Set();
    this.comeRand = rng(seed ^ 0x249c);
    this._paxS = null;
    this.trams = null;         // src/cityTrams.js CityTrams, set by the page: the trams ahead on our track
    this.sigs = new Map();     // a signal's state by its head's key (kept over the route's remakes)
    this.signalsPassed = [];   // heads passed at stop: { key, s, clock }
    this.runStops = new Map(); // a run's stop states by their index in the route's stops (kept over the route's remakes)
    this.opts = { assist: true, deadman: false, autoIrc: false, ...opts };
    // (a run with no points, #1450: the first screen's rides, src/cityDrive.js; "Take a ride" counts from the takeover.
    // A penalty is then said without its points, a bonus not at all)
    this.scoring = opts.scoring !== false;
    this.data = { line: 'city', tracks };
    // (what the autopilot reads besides, src/autopilot.js: nothing on the track, no runners)
    this.obstacles = [];
    this.runners = []; // (those coming while the tram stands, walking in to their door: _paxStep, the line game's runners)
    this.onFoot = [];  // (#1203 step 3: the city's walkers on their way to a stop's access, _comeOnFoot)
    this.paxProblems = []; // (counts and places at each stop: the line game's check, tools/bench/stops.js)
    this.came = { aboard: 0, left: 0, ran: 0, waited: 0 }; // (of those coming: boarded, left behind, ran, waited for and got on)
    this.stopAccess = null; // (the run stops' accesses with the city's walkers, src/stopAccess.js: src/cityDrive.js sets it)
    this.carsOnTrack = [];
    this.putRight = null; // (where a switch stands that its contact threw against the run's route under the autopilot, which has it set back: src/cityStep.js _work)
    this.line = '';
    this.profile = ride; // (its height(s))
    this.messages = [];
    this.score = 0;
    this.penalties = {};
    this.holdTimer = 0; // s the tram is still held, recovering (RECOVER)
    this.log = [];             // a run's stops as left: { name, trip, dev | arr | missed | skipped }
    this.finished = false;     // (the line game's: never set here, see above)
    this.ended = null;         // the run's end: { why: 'end' | 'left', clock, s, stop (the stop's name it ended at or before) }
    this.tripEnd = null;       // a trip done short of the run's end, for the page's card: { trip, score, penalties, log }
    this.off = null;           // off the run's route past a switch: { at (the switch's route s), rel (along the record), stop, clock }
    this.offEvent = null;      // (the page's: `off` as it began, taken by the page to offer the way back)
    this.serves = 0;           // a run's stops served so far (the page keeps the ride as each is: "back a stop")
    this.deadmanTimer = 0;
    this._mark = { score: 0, penalties: {}, log: 0 }; // (the score, the penalties and the log's length at the last trip's end)
    this.paused = false;
    this.autopilot = false;
    this.clock = clock ?? 0; // (the page's: the timetable's clock its trams run by)
    this.doorState = 'closed';
    this.doorTimer = 0;
    this.frontOnly = false;
    this.frontAhead = false;
    this.ironWait = null;
    this.action = null;
    this._initClimate();
    this.rail = new RailRecord(opts.rail); // (what lies on the rail, with its changes: the run's record, #1557)
    this.overspeed = false;
    this.overspeedWarned = false;
    this.derailT = 0;          // s on end over a curve's or a switch's margin (src/speedRules.js derailRisk)
    this.derailed = false;
    this.points = [];          // a run's stop signs the front passes at `stop-pass-speed` (src/speedRules.js stopPassPoints)
    this._frontWas = null;
    // (the route's curves for derailRisk: the track's radius metre by metre, as the limits have it, and the build's cant)
    this.curves = { radiusAt: (s) => ride.radiusOf(s), cantAt: (s) => ride.cantAt(s) };
    this.deadmanWarn = false;
    this.latAcc = 0;
    this.signals = []; // (the route's, made in sync)
    this.stops = [];
    this.switches = [];
    // the speed switches met (src/speedSwitch.js, #380), by trunk: { sel, registered, leg, v, call, callUntil, number }
    this.fast = new Map();
    this.chosen = null;   // the way out picked with the switch key for the corner ahead on the radio: { trunk, name } (#1254)
    this.preview = null;  // where that way goes, for the minimap: { trunk, coarse }
    this.sent = null;     // the corner the radio last sent its way for (its trunk and route s)
    this.nextStop = 0;
    this.stopsMade = 0; // (the stops are another list after each remake of the route: the panel's timetable)
    this.made = -1;
    this.guided = -1; // (the guide's way the switches' states were read for)
    this.sync();
    // A run begun at its stop (its first, or the menu's start stop) stands there with the doors open and the boarding
    // done, as the line game begins a shift (src/game.js): only its departure and the stops after it are scored (the
    // user, 2026-12-11, #1202). A run begun in its depot's yard (#1247) stands there with the doors shut: it serves its
    // first stop as any other
    const L = this.ride.line, st = this.onRun ? this.stops[this.nextStop] : null;
    if (st && !st.done && !(L?.rec.pullOut && this.tram.s < L.s0 + L.rec.pullOut.s1 - 1)) { Object.assign(st, { arrived: true, arriveClock: this.clock, served: true }); this.doorState = 'open'; }
    // (#1203: a run begun at its trip's first stop, or in the yard, starts empty and nobody alights there; at a later stop, with
    // those aboard the line game draws, src/game.js)
    if (this.pax && st) {
      const r = rng(seed ^ 0x1203), load = Math.min(T3.crushCapacity * tram.cars, Math.floor((10 + r() * 25) * demandAt(this.clock)));
      const first = !st.arrived || this.stops.findIndex((x) => x.trip === st.trip) === this.nextStop;
      this.tram.passengers = this.pax.load(first ? 0 : load);
      if (first) st.alightFrac = 0;
      if (st.arrived) this._comeTo(st);
    }
  }

  // After the ride's route was made again (and its lists): the stops, the switches and the frogs along it, our route
  // for the minimap. True when it was.
  sync() {
    const R = this.ride, L = this.lists, G = this.guide;
    if (this.made === R.made && (!L || L.made === R.made)) {
      if (!G || this.guided === G.made) return false;
      this.guided = G.made;
      this._switches();
      this._planAnnouncements();
      return true;
    }
    this.made = R.made;
    this.guided = G ? G.made : -1;
    this.stopsMade++;
    this.stops = this.onRun ? this._runStops() : L ? L.stops : [];
    this.stops.forEach((st, i) => { st.i = i; });
    this.points = this.onRun && L ? stopPassPoints(this.stops, L.facts) : [];
    this._frontWas = null; // (the route's s begins anew)
    this._switches();
    this._signals();
    const coarse = [];
    for (let s = 0; s <= R.route.length; s += COARSE) { const p = R.at(s); coarse.push([p[0], p[1]]); }
    this.route = {
      length: R.route.length,
      coarse,
      at: (s) => { const p = R.at(s), h = R.heading(s); return { x: p[0], y: p[1], hx: h[0], hy: h[1] }; },
      heading: (s) => { const h = R.heading(s); return { hx: h[0], hy: h[1] }; },
      // (a point `lat` m left of the track, src/route.js offset: the stop's crowd and its walk to the doors, #1203)
      offset: (s, lat) => { const p = R.at(s), h = R.heading(s); return { x: p[0] - h[1] * lat, y: p[1] + h[0] * lat, hx: h[0], hy: h[1] }; },
      // (the route's point nearest (x, y) near our tram, NEAR_BACK m behind it to NEAR_ON ahead: { s, d }, src/route.js nearest;
      // where one getting off walks off along the platform, src/passengerView.js)
      nearest: (x, y) => {
        const T = this.tram, lo = Math.max(0, T.s - NEAR_BACK), hi = Math.min(R.route.length, T.s + NEAR_ON), d = (s) => { const p = R.at(s); return Math.hypot(p[0] - x, p[1] - y); };
        let s0 = lo, d0 = Infinity;
        for (let s = lo; s <= hi; s += 2) { const e = d(s); if (e < d0) { d0 = e; s0 = s; } }
        for (let s = Math.max(lo, s0 - 2); s <= Math.min(hi, s0 + 2); s += 0.1) { const e = d(s); if (e < d0) { d0 = e; s0 = s; } }
        return d0 < Infinity ? { s: s0, d: d0 } : null;
      },
    };
    // A longer route or another way at a switch: place the ice anew, and replay the seed so the leaves on
    // the part kept stay put. Its own stream, independent of the passengers and the signals.
    this.data.crossings = L?.crossings ?? [];
    this._layRail();
    this._next();
    this._planAnnouncements();
    return true;
  }

  // the route's signals as the autopilot and the heads read them (src/game.js `signals`): the junctions' record of each
  // ({ s, key, cross, goDir, ctl, g }) with `state`, `timer`, `preferred` and `show`
  _signals() {
    const J = this.junctions;
    if (!J) { this.signals = []; return; }
    // (one record a pass: a run's route meets a head again on later trips, each at its own s, #1285)
    const nth = new Map();
    this.signals = J.bind(this.ride.route).signals.map((d) => {
      const i = nth.get(d.key) ?? 0, key = `${d.key}#${i}`;
      nth.set(d.key, i + 1);
      let o = this.sigs.get(key);
      if (!o) { o = { state: 'go', timer: Infinity, preferred: false, cars: [], show: { aspect: 'go', goDir: d.goDir, blink: false, call: 'off' } }; this.sigs.set(key, o); }
      return Object.assign(o, d, { jn: d });
    });
  }

  // one step of the signals: our pantographs over the contacts, the holds and the call by hand, each head's state, a
  // head passed at stop (src/game.js _updateSignals, _runJunction)
  _stepSignals(dt, prevS) {
    const J = this.junctions, tram = this.tram;
    if (!J) return;
    // (at the stop before a junction we are ready at our departure, or late, once the passengers are off and on)
    J.pass('us', this.ride.route, tram.s, (a, b) => {
      const st = this.stops.find((x) => x.departClock === null && x.target > a && x.target < b && x.target > tram.s - 3);
      return st ? Math.max((st.sched ?? 0) - this.clock, EXCHANGE) : 0;
    }, tram.cars);
    for (const sig of this.signals) {
      const dist = sig.s - tram.s;
      if (dist < -200 || dist > 1500) { sig.state = 'go'; continue; }
      const committed = dist > 0 && tram.v > 1 && dist - 3 < (tram.v * tram.v) / 1.8 + tram.v;
      if (committed) J.hold(sig.jn);
      // (by hand after 10 s at red, src/lineJunctions.js LOCK, the doors open or not, as the line game's driver,
      // src/game.js _runJunction: "doors open too", the maintainer on #1296, 2026-12-14)
      if (dist > 0 && dist < STAND && Math.abs(tram.v) < 0.1) J.stand(sig.jn, 'us', dt);
      J.queue(sig.jn, tram.s, this.carsOnTrack); // (cars on our track before it: one queue, served first)
      sig.show = J.show(sig.jn);
      sig.state = sig.show.aspect;
      sig.timer = sig.state === 'warn' ? J.warnLeft(sig.jn) : sig.state === 'stop' ? J.toGo(sig.jn) : Infinity;
      sig.preferred = J.called(sig.jn);
      if (prevS < sig.s && tram.s >= sig.s && sig.state === 'stop' && J.stopFor(sig.jn) > 1.5) {
        this.signalsPassed.push({ key: sig.key, s: sig.s, clock: this.clock });
        if (this.onRun) this.penalty('signal', sig.jn.section ? SECTION_PENALTY : SIGNAL_PENALTY, t('msg.passedSignal'));
        else this.msg(t('msg.passedSignal'), 'bad', 5);
      }
    }
  }

  _planAnnouncements() {
    if (!this.audio.announcements) return;
    const line = this.ride.following ? this.ride.line : null;
    // (on a run each trip's last stop is a terminus, and the next trip's first stop is called there once the doors are
    // open: the user, #1285; before, the chain's last stop alone was, and each trip's end called the next one's first
    // stop as the next, which was called again on the way to it from the loop)
    this.announcementStops = line
      ? this.ride.lineStops(this.lists, -Infinity).map((x, k, a) => ({ ...x, last: a[k + 1]?.trip !== x.trip, first: k > 0 && a[k - 1].trip !== x.trip }))
      : this.stops;
    const ahead = this.announcementStops.findIndex(stop => stop.target >= this.tram.s - 3);
    this.announcementIndex = ahead < 0 ? this.announcementStops.length : ahead;
    const terminus = line?.stops.at(-1)?.id ?? this.guide?.way?.goal.id;
    this.audio.announcements.prepareRide(this.announcementStops, this.announcementIndex, terminus, this.clock);
  }

  _announce() {
    const stops = this.announcementStops;
    if (!stops) return;
    const i = this.announcementIndex;
    const stop = stops[i];
    if (!stop) return;
    const distance = stop.target - this.tram.s;
    if (distance < -3) {
      this.announcementIndex++;
      this.audio.announcements.preload(i + 2);
      return;
    }
    const at = Math.abs(distance) <= 3 && Math.abs(this.tram.v) < 0.2;
    if (stop.first && !(at && this.doorState === 'open')) return;
    this.audio.announcements.approach(i, distance, at);
    if (at) this.audio.announcements.preload(i + 1);
  }

  // the facing switches along the route for the minimap: as they lie, or (guided) whether they lie in the way's leg
  _switches() {
    const P = this.ride.route.pieces;
    this.switches = (this.lists ? this.lists.switches : []).map((w) => {
      const p = P[w.pieces[0]], need = this.guide?.need(p.exit) ?? null;
      return { s: w.s, pos: 'set', required: need === null || need === p.facing.set ? 'set' : 'other' };
    });
  }

  _next() {
    // (a run's trip's last stop, done once served, stays the next while the doors are open: the driver, or the autopilot,
    // closes them there before the next trip's first stop is the next, which may be the same platform, #1261)
    const cur = this.stops[this.nextStop];
    if (this.onRun && cur?.done && cur.last && this.doorState !== 'closed') return;
    const s = this.tram.s, i = this.onRun ? this.stops.findIndex((st) => !st.done) : this.stops.findIndex((st) => st.target >= s - 3);
    this.nextStop = i < 0 ? this.stops.length : i;
  }

  // m from our front to the run's next stop, where it stands before going on: not served yet, and one a request stop
  // nobody needs is passed (src/stopRules.js needed); Infinity: none, or off a run. The timetable's trams do not wait
  // for ours where it stands short of the stretch both would take (src/cityTrams.js _giveWay, #1285 point 8)
  stopRoom() {
    const st = this.onRun ? this.stops[this.nextStop] : null;
    if (!st || st.done || st.served || !needed(st)) return Infinity;
    const d = st.target - this.tram.s;
    return d > 1 ? d : Infinity;
  }

  // Where a run's rest stands it on a terminus's track (#1247, #1285 point 4): its vehicle's plan (src/cityRun.js runRoute
  // `turns`) stands it there and moves it on to the first stop at the last leg's time, `approach` s before the
  // departure (data/city.rests.json); before, the autopilot drove on to the first stop at once and waited there.
  // { kind ('rest', 'out' or 'in'), s (the ride's), until (the clock) } for the autopilot, or null: no rest ahead, or its time come. A run's pull-in
  // (#1247): past its last stop, the end of its way into the depot's yard, END_SHORT m short of it; its pull-out: where
  // it stands in the yard, until the plan's time
  restHold() {
    const L = this.ride.line, turns = this.onRun ? L?.rec.turns : null;
    if (!turns) return null;
    // (a run from its depot stands in the yard until its pull-out's time, #1247)
    const P = L.rec.pullOut;
    if (P && this.clock < P.t0 && this.tram.s < L.s0 + P.s1) return { kind: 'out', s: this.tram.s, until: P.t0 };
    for (const t of turns) {
      if (!t.rest) continue;
      const leg = t.rest.legs[t.rest.legs.length - 1], at = L.s0 + t.s + leg.s0;
      if (at < this.tram.s - 1) continue; // (passed)
      return this.clock < leg.t0 ? { kind: 'rest', s: at, until: leg.t0 } : null;
    }
    if (L.rec.pullIn && this.nextStop >= this.stops.length) return { kind: 'in', s: L.s0 + L.rec.length - END_SHORT, until: Infinity };
    return null;
  }

  // ------------------------------------------------------------------ a run's stops (#1184)
  // on a run's route still (src/freeRide.js `following`), or past its end (its last stop's sign) until the run ends
  get onRun() { return !!this.run && !this.ended && (this.ride.following || this.ride.left?.why === 'end'); }

  // The run's stops along the route, each its state kept by its index in the route's stops: { name, target, request,
  // zone, sched (the departure, or null), trip, last (its trip's last stop), arrived, served, departClock, done, dev }
  _runStops() {
    const L = this.ride.lineStops(this.lists, -Infinity);
    return L.map((x, k) => {
      let o = this.runStops.get(x.n);
      if (!o) { o = { arrived: false, served: false, departClock: null, done: false, dev: null }; this.runStops.set(x.n, o); }
      // (the stops before the one the run begins at, the menu's, #1202: passed, not scored)
      if (!o.done && x.n < (this.ride.line?.from ?? 0)) o.done = o.skipped = true;
      Object.assign(o, { id: x.id, name: x.name, target: x.target, request: x.request, p0: x.p0, p1: x.p1, n: x.n, sched: x.dep,
        trip: x.trip, last: L[k + 1]?.trip !== x.trip,
        otherPlatform: !!this.ride.line?.rec?.changes?.some((choice) => choice.n === x.n) });
      // (its platform: the city's record of it, src/platformRules.js; where its crowd stands and its passengers walk, #1203)
      platformOf(o, x.city ?? null);
      // (its crowd, #1203: from a stream of the stop's own, its place in its trip's stops; drawn once, kept with its state)
      if (o.waiting === undefined) {
        const of = L.filter((y) => y.trip === x.trip), i = of.indexOf(x);
        Object.assign(o, crowdAt(rng((this.seed ^ 0x1203 ^ Math.imul(x.n + 1, 0x9e3779b1)) | 0), i, of.length, { request: x.request, sched: x.dep ?? this.clock }),
          { alight: 0 });
      }
      o.zone = stopZone(o, this.tram.length);
      return o;
    });
  }

  // The stop rules at the run's next stop (src/game.js _updateStops): standing in its zone the tram
  // has arrived; with the doors open there, served; moving off, departed; past the zone, the stop is done and scored.
  // A trip's last stop is done once served (the next trip's first stop may be the same platform), and its trip with it.
  _runStep(dt) {
    const tram = this.tram, st = this.stops[this.nextStop];
    if (!st) { this._pulledIn(); return; }
    const at = tram.s >= st.zone[0] && tram.s <= st.zone[1] && Math.abs(tram.v) < 0.05;
    if (this.pax) this._paxStep(dt, st, at);
    if (st.done) return; // (at a terminus the last alighters keep walking while _next waits for the doors to close)
    if (at && !st.arrived) { st.arrived = true; st.arriveClock = this.clock; this.scored(arrived(tram.s - st.target)); if (this.pax) this._comeTo(st); }
    if (this.pax && st.arrived && !st.alightSet) { // (on arrival: those to alight, the nearest the doors; the crowd to the doors)
      st.alightSet = true;
      const carry = this.pax.toAlight;
      st.alight = carry + this.pax.alight(Math.round((this.pax.aboard - carry) * st.alightFrac));
      st.boarders = st.waiting; // (how many waited when the tram came: the stop crowd's places, src/runCrowd.js)
    }
    if (this.pax) this.crowdWalk.step(dt, st); // (the stop's crowd on its way to the doors, from shortly before the tram stands)
    if (at && this.doorState === 'open' && !st.served) {
      st.served = true;
      this.serves++;
      // A choice alone earns nothing. Replace the charge once, on actual service, before the trip is scored.
      if (st.otherPlatform && this.scoring) {
        this.score += OFF_ROUTE;
        this.penalties.offRoute -= OFF_ROUTE;
        if (!this.penalties.offRoute) delete this.penalties.offRoute;
        this.penalty('platform', OTHER_PLATFORM, t('pen.platform'));
      }
    }
    if (this.pax && at && this.doorState === 'open' && st.alight === 0 && st.waiting > 0 && this.pax.full) {
      const n = this.pax.leaveFull(st.n);
      if (n) { this.msg(t('msg.full', { n }), 'warn', 5); st.leftFull = (st.leftFull || 0) + n; st.waiting -= n; }
    }
    if (st.served && st.departClock === null && tram.v > 0.3) { st.departClock = this.clock; this.junctions?.ready('us'); }
    // The doors opened (served), but can already be closing when the last alighter steps off (#942).
    // Waiting for them to be open again would miss the next trip's first stop at this very platform (#1203).
    if ((st.last && st.served && !(this.pax && st.alight > 0)) || tram.s > st.zone[1]) {
      this._finishStop(st);
      this._next();
      if (st.last) this._tripDone(st);
    }
  }

  _finishStop(st) {
    st.done = true;
    if (this.pax) { // (#1203: whoever still waits for this tram stays on the platform; those who could not get off, 10 each)
      if (st.alightSet) {
        // (one who walked or ran in and was still at the doors: back on the platform, where their door was, the same figure)
        const back = [];
        st.waiting -= this.pax.abandon(st.n, back);
        for (const r of back) {
          r.state = 'left';
          this.runners.push(r);
          this.came.aboard--; this.came.left++;
          st.came[0]--; st.came[1]++;
          if (r.waitedFor) { this.came.waited--; st.waited--; }
        }
      }
      const bad = this.pax.check();
      if (bad.length) { this.paxProblems.push({ stop: st.name, bad }); console.warn(`passengers at ${st.name}: ${bad.join('; ')}`); }
      if (st.served && st.alight > 0) this.penalty('leftBehind', st.alight * 10, t('msg.cantAlight', { n: st.alight }));
      if (st.served && st.waited) this.bonus(WAITED_FOR * st.waited, t('msg.waitedFor', { n: st.waited })); // (_runnersStep)
    }
    if (!st.served) {
      // (as the line game: a request stop nobody boards or leaves at is passed)
      const need = needed(st);
      this.log.push(need ? { name: st.name, trip: st.trip, missed: true } : { name: st.name, trip: st.trip, skipped: true });
      if (need) this.scored(missed(st.name));
      return;
    }
    if (st.last || st.sched === null) { this.log.push({ name: st.name, trip: st.trip, arr: st.arriveClock ?? this.clock }); return; }
    st.dev = (st.departClock ?? this.clock) - st.sched;
    this.log.push({ name: st.name, trip: st.trip, dev: st.dev });
    this.scored(departed(st.dev));
  }

  // trip `st.trip` done at its last stop `st`: the run's last ends the run; another's points, penalties and stops since
  // the trip before go to the page's card
  _tripDone(st) {
    this.tram.sand = 1; // (the sand box refilled at the terminus: data/truth.json t3-sand-refill, src/game.js _changeLine)
    const m = this._mark, pen = {};
    for (const [k, v] of Object.entries(this.penalties)) if (v - (m.penalties[k] || 0) >= 0.5) pen[k] = v - (m.penalties[k] || 0);
    const done = { trip: st.trip, score: this.score - m.score, penalties: pen, log: this.log.slice(m.log) };
    this._mark = { score: this.score, penalties: { ...this.penalties }, log: this.log.length };
    if (st === this.stops[this.stops.length - 1] && !this.ride.line?.rec.pullIn) this._end('end', st.name);
    else this.tripEnd = done;
  }

  // a run with its pull-in (src/cityRun.js `pullIn`, #1247) ends standing at its end in the depot's yard
  _pulledIn() {
    const L = this.ride.line, P = L?.rec.pullIn;
    if (P && this.tram.s >= L.s0 + L.rec.length - PULL_END && Math.abs(this.tram.v) < 0.05) this._end('end', P.depot);
  }

  // the run ended: at its last stop ('end') or off its route ('left', before stop `stop`)
  _end(why, stop) {
    if (this.ended) return;
    this.ended = { why, clock: this.clock, s: this.tram.s, stop: stop ?? null };
    if (why === 'end') this.msg(this.scoring ? t('msg.runEnd', { pts: Math.round(this.score) }) : t('msg.rideEnd'), 'good', 8);
  }

  // A run's state for the page's record of the last ride (src/cityDrive.js, #1261 Continue): its points, penalties and
  // log, each stop's state by its index in the route's stops, a derailment, the doors
  saved() {
    const stops = [...this.runStops].map(([n, o]) => [n, { arrived: o.arrived, served: o.served, arriveClock: o.arriveClock ?? null,
      departClock: o.departClock, done: o.done, dev: o.dev, skipped: !!o.skipped,
      waiting: o.waiting, alightFrac: o.alightFrac, come: o.come, ambient: o.ambient, alight: o.alight ?? 0 }]);
    return { score: this.score, penalties: { ...this.penalties }, log: this.log.slice(), mark: this._mark, stops, derailed: this.derailed, passengers: this.pax?.aboard ?? null,
      rail: String(this.rail), railAsked: this.rail.asked,
      doors: this.doorState === 'closed' || this.doorState === 'closing' ? 'closed' : 'open' };
  }

  // What `saved` gave put back on a run begun again: the stops' states by their index (`stops` false, the run's route of
  // another graph build: none, the stops before its start passed as a run begun at a later stop passes them)
  restore(o, stops = true) {
    Object.assign(this, { score: o.score, penalties: { ...o.penalties }, log: o.log.slice(), _mark: { ...o.mark }, derailed: !!o.derailed });
    if (o.rail) this.rail.resume(o.rail, o.railAsked, this.clock); // (laid with the route, below)
    if (stops) {
      this.runStops.clear();
      for (const [n, st] of o.stops) this.runStops.set(n, { ...st });
      if (this.pax && o.passengers != null) this.tram.passengers = this.pax.load(o.passengers); // (#1203: those aboard, seated anew)
      this.doorState = o.doors === 'open' ? 'open' : 'closed';
    }
    this.made = -1;
    this.sync();
  }

  // the run ended off its route, before its next stop (the page's choice, #1261)
  endHere() { if (this.run && !this.ended) this._end('left', this.off?.stop ?? this.stops[this.nextStop]?.name ?? null); }

  // The line game's driving rules (src/game.js update, _updateDoors, _updateRules; #1261 step 5) after the tram's step:
  // the doors open while it moves (100), rolling back (30), locked wheels sliding (40), the wheels spinning said; on a run
  // with points, off it said only. The dead-man pedal is read before the step (update).
  _driveRules() {
    const tram = this.tram, pen = (key, pts, text) => { if (this.onRun) this.penalty(key, pts, text); else this.msg(text, 'bad', 4); };
    if (this.doorState !== 'closed' && Math.abs(tram.v) > 0.4) {
      if (!this.doorsMovingFlag) { this.doorsMovingFlag = true; pen('doors', 100, t('msg.doorsMoving')); }
    } else if (Math.abs(tram.v) < 0.1) this.doorsMovingFlag = false;
    if (tram.v * (tram.eq.direction || 1) < -0.4 && !this.rollFlag) { this.rollFlag = true; pen('rollback', 30, t('msg.rollback')); }
    if (tram.v * (tram.eq.direction || 1) >= 0) this.rollFlag = false;
    if (tram.slideTime > 1.2 && tram.v > 3 && !this.flatFlag) { this.flatFlag = true; pen('flats', 40, t('msg.flats')); }
    if (!tram.slide) this.flatFlag = false;
    if (tram.slip && !this.slipWarned) { this.slipWarned = true; this.msg(t('msg.wheelspin'), 'warn'); }
    if (!tram.slip && !tram.slide) this.slipWarned = false;
  }

  // The line game's passenger comfort (src/game.js _updateRules): with passengers aboard, a harsh pull or brake (over
  // 1.5 m/s²), jerk (over 2.2 m/s³) and the curve's sideways acceleration (over 1.0 m/s²) cost points on a run, the more
  // the fuller the tram; over 1.4 m/s² sideways it says so once, on any ride, and again after it fell below 0.8. Missing
  // on the city's page until #1308's side-by-side table showed it: 0 on every seed of line 17's trip 40, 74-93 in the
  // line game (#733, 2026-12-21; #1261 had left it for the passengers, #1203). The first screen's rides score none
  // (`scoring`; the maintainer, 2026-12-24: comfort is a topic for later lessons)
  _comfort(dt) {
    const tram = this.tram;
    if (!(tram.passengers > 0)) return;
    const harsh = Math.max(0, Math.abs(tram.a) - 1.5) * 4 + Math.max(0, Math.abs(tram.jerk) - 2.2) * 0.6
      + Math.max(0, this.latAcc - 1.0) * 5;
    if (harsh > 0 && this.onRun && this.scoring) {
      const pts = harsh * dt * (0.5 + tram.passengers / 60);
      this.score -= pts;
      this.penalties.comfort = (this.penalties.comfort || 0) + pts;
    }
    if (this.latAcc > 1.4 && !this.latWarned) { this.latWarned = true; this.msg(t('msg.lateral'), 'warn'); }
    if (this.latAcc < 0.8) this.latWarned = false;
  }

  // A run off its route by a switch thrown against it (#1261 step 4): said while the switch is ahead; the front past
  // it, OFF_ROUTE points and `off` (the page offers the way back); on the route again, said
  _offRoute() {
    const R = this.ride, L = R.left, tram = this.tram;
    if (!this.run || this.ended) return;
    if (!L || L.why === 'end') {
      if (this.off) { this.off = null; this.msg(t('msg.backOnRoute'), 'good', 5); }
      this._leftStop = undefined;
      return;
    }
    if (this._leftStop === undefined) this._leftStop = this.stops[this.nextStop]?.name ?? null; // (the run's, as it left)
    if (this.off) return;
    if (tram.s <= L.at) {
      if (!this._againstSaid) { this._againstSaid = true; this.msg(t('msg.againstRoute'), 'warn', 6); }
      return;
    }
    this._againstSaid = false;
    this.off = this.offEvent = { at: L.at, rel: L.at - R.line.s0, stop: this._leftStop, clock: this.clock };
    this.penalty('offRoute', OFF_ROUTE, t('msg.offRoute'));
  }

  // The tram set back on the rails where it stands (the page's end screen after a derailment, #1261): standing and
  // braked; on a run the derailment's points stay and the run goes on
  rerail() {
    if (!this.derailed) return;
    const tram = this.tram;
    this.derailed = false;
    this.derailT = 0;
    this.holdTimer = RECOVER; // (the car recovered, #1309)
    tram.v = 0;
    if (tram.eq.mode === 'arcade') tram.eq.setLever(-5); else tram.eq.pressTo(-5);
  }

  penalty(key, pts, text) {
    if (!this.scoring) { if (text) this.msg(text, 'bad', 5); return; }
    this.score -= pts;
    this.penalties[key] = (this.penalties[key] || 0) + pts;
    if (text) this.msg(`${text} (−${Math.round(pts)})`, 'bad', 5);
  }

  bonus(pts, text) {
    if (!this.scoring) return;
    this.score += pts;
    if (text) this.msg(`${text} (+${pts})`, 'good', 3);
  }

  // what a rule of src/stopRules.js decided (null: nothing), scored and said (src/game.js scored)
  scored(ev) {
    if (!ev) return;
    const a = ev.args?.dev !== undefined ? { ...ev.args, t: fmtDev(ev.args.dev) } : ev.args;
    if (ev.kind === 'bonus') this.bonus(ev.pts, t(ev.msg, a));
    else this.penalty(ev.key, ev.pts, t(ev.msg, a));
  }

  // ------------------------------------------------------------------ what the desk and the overlays read
  msg(text, kind = 'info', ttl = 4) {
    this.messages.push({ text, kind, ttl, t: 0 });
    if (this.messages.length > 5) this.messages.shift();
    this.told?.(text, kind, ttl); // (to the page, as an event: src/cityStep.js)
  }

  // the limits along the route as the autopilot reads them (src/game.js limits, gentleLimits), the lowest of `lim`
  // under the tram (limitUnder), the grip at s (muAt)
  get limits() { return this.lists?.lim ?? null; }
  get gentleLimits() { return this.lists?.gentle ?? null; }
  limitUnder(lim) {
    let v = 99;
    for (let s = this.tram.s - this.tram.length; s <= this.tram.s + 0.1; s += 1) v = Math.min(v, lim.at(s));
    return v;
  }
  keepClear() { return null; } // (no cross street's cars yet to keep a junction clear for, #1190)
  // (the autopilot waits while one runs for the tram: before it was ready to leave, or one it was ready to leave without;
  // src/game.js) those running along the platform, and on the footways to it: those at most RUN_HOPE s once it is ready (one
  // on the footways may be held at a kerb or a light; on the platform, a run makes it within RUN_HOPE by its choice)
  runnersFor(st) {
    return Game.prototype.runnersFor.call(this, st) || this.onFoot.some((e) => e.st === st && e.ran && !e.taken
      && (st.readyAt == null || (e.waitedFor && this.clock <= st.readyAt + RUN_HOPE)));
  }
  // the radio's selector (src/game.js irc): set for the next speed switch whose receiver lies ahead within reach; the
  // ride's other switches are thrown by their contacts, the switch iron or the radio (the menu's automatic switches)
  irc(dir) {
    const L = this.lists;
    if (!L || L.made !== this.ride.made) return;
    const w = L.switches.find((x) => x.speed && this._plate(x) - this.tram.s > 0 && this._plate(x) - this.tram.s < SELECT_REACH);
    if (!w) return;
    const st = this._fast(this.ride.route.pieces[w.pieces[0]].facing.trunk);
    if (!st.registered) st.sel = dir;
  }
  _plate(w) { return w.speed.plate ?? w.s - PLATE_BACK; }
  // Tab before the next switch's number plate, where it is a speed switch and the radio is the driver's: the selector
  // set to the way the route takes there (a run's or the guide's leg, else the way the switch lies: a run's switches are
  // asked for its legs only as the tram nears them), then on to the next way each press (src/speedSwitch.js); the switch
  // is thrown that way as the front passes the plate. False where it is no such switch (Tab throws it then).
  _select() {
    const L = this.lists, R = this.ride;
    if (this.opts.autoIrc || !L || L.made !== R.made) return false;
    const n = R.nextSwitch(), w = n && L.switches.find((x) => x.speed && Math.abs(x.s - n.s) < 1);
    if (!w || this.tram.s >= this._plate(w)) return false;
    const st = this._fast(n.sw.trunk);
    if (st.registered) return false;
    const names = n.paths.map((q) => q.name), k = names.indexOf(st.sel);
    const p = R.route.pieces[w.pieces[0]], want = this.guide?.need(p.exit) ?? p.leg;
    const own = n.paths.findIndex((q) => q.steps[0][1] === want);
    st.sel = k < 0 ? names[own >= 0 ? own : Math.max(0, n.at)] : names[(k + 1) % names.length];
    this.audio.emit('switch.radio');
    this.msg(t('msg.ircSel', { dir: t(`dirShort.${st.sel}`) }), 'info', 3);
    return true;
  }
  _fast(trunk) {
    let st = this.fast.get(trunk);
    if (!st) this.fast.set(trunk, (st = { sel: null, registered: false, leg: null, v: null, call: null, callUntil: 0, number: null }));
    return st;
  }
  // whether the graph's switch `sw` was registered, and so is locked by radio: its contact throws it no more
  radioLocked(sw) { return !!sw && this.fast.get(sw.trunk)?.leg != null; }
  // the speed switches' numbers shown now, by trunk (src/cityLamps.js update)
  speedNumbers() {
    const out = new Map();
    for (const [trunk, st] of this.fast) if (st.number !== null) out.set(trunk, st.number);
    return out;
  }

  // The speed switches along the route each step (src/speedSwitch.js; src/game.js _speedSwitchStep): registered as the
  // front passes the receiver, the way the radio (the menu's automatic switches: the guide's leg, or the route's) or the
  // selector gives, and thrown that way; the stretch of the limits open while the switch lies in the leg registered; the
  // switch signal's number while the front is in the circuits. Forgotten once the rear is past its frog, or off the route.
  _speedSwitches(prevS) {
    const L = this.lists, R = this.ride;
    if (!L || L.made !== R.made) return;
    const P = R.route.pieces, s = this.tram.s, on = new Set();
    for (const w of L.switches) {
      // (held while the rear is in the metre where its stretch of the limits ends: they are read in whole metres,
      // src/edgeLimits.js. Let go at the frog itself, the last part of it was the facing switch's 15 km/h again, with the
      // tram at 28-30 on every run of line 17, #1607)
      const rear = s - this.tram.length, frog = w.s + (w.speed?.frog ?? FROG);
      if (!w.speed || Math.floor(rear) > Math.floor(frog)) continue;
      const p = P[w.pieces[0]], sw = p.facing, st = this._fast(sw.trunk), plate = this._plate(w);
      on.add(sw.trunk);
      if (!st.registered && prevS < plate && s >= plate) {
        st.registered = true;
        // (the way: the radio's, the guide's leg or else the route's; the selector's by its name)
        const n = R.nextSwitch(w.s - s + 1), G = this.guide, want = G?.need(p.exit) ?? p.leg;
        const pick = this.chosen?.trunk === sw.trunk ? this.chosen.name : null;
        const k = n && n.sw === sw ? n.paths.findIndex((q) => (this.opts.autoIrc ? (pick ? q.name === pick : q.steps[0][1] === want) : q.name === st.sel)) : -1;
        const q = k >= 0 ? n.paths[k] : null;
        if (q && (sw.set === q.steps[0][1] || R.throwNext(k, w.s - s + 1))) {
          Object.assign(st, { leg: q.steps[0][1], v: q.name === 'straight' ? w.speed.straight : w.speed.diverging, call: q.name, callUntil: this.clock + CALL_TIME });
          this.audio.emit('switch.radio');
        }
      }
      const open = st.leg !== null && sw.set === st.leg;
      st.open = open;
      st.number = open && rear <= frog && s >= (w.speed.entry ?? w.s - ENTRY_BACK) ? shownNumber(st.v, this.tram.eq.mode === 'arcade') : null;
    }
    for (const trunk of [...this.fast.keys()]) if (!on.has(trunk)) this.fast.delete(trunk);
    for (const q of L.lim.speedSwitches || []) { const st = this.fast.get(q.trunk); q.open = !!st?.open && st.leg === q.leg; }
  }
  _atStop(st) { return !!st.zone && this.tram.s >= st.zone[0] && this.tram.s <= st.zone[1]; }

  // the lowest limit under the tram, a metre each along its length (src/game.js limitUnder)
  get currentLimit() {
    const L = this.lists;
    if (!L) return 99;
    let v = 99;
    for (let s = this.tram.s - this.tram.length; s <= this.tram.s + 0.1; s += 1) v = Math.min(v, L.limitAt(s));
    return v;
  }

  // the lower limits ahead, and the one that needs braking soonest (src/game.js limitsAhead, nextLimitChange)
  limitsAhead(lim = this.limits) { return lim ? lowerAhead((s) => lim.at(s), this.limitUnder(lim), this.tram.s, this.points) : []; }
  nextLimitChange() { return bindsFirst(this.limitsAhead()); }

  // The line game's speed rules (src/game.js _updateRules) on the ride's route: 3 km/h over the limit under the tram it
  // says so once, and on a run costs (km/h over) × 0.6 a second; a run's stop sign passed over `stop-pass-speed` costs
  // the same for the time the tram takes to pass it; a curve or a switch taken over its margin for DERAIL.secs derails
  // the tram on any ride: it stands where it is until the player sets it back (rerail, the page's end screen)
  _speedRules(dt) {
    const tram = this.tram, lim = this.currentLimit, scoring = this.onRun && this.scoring;
    this.overspeed = tram.kmh > lim + 3;
    if (this.overspeed) {
      if (scoring) { const pts = (tram.kmh - lim) * 0.6 * dt; this.score -= pts; this.penalties.speed = (this.penalties.speed || 0) + pts; }
      if (!this.overspeedWarned) { this.overspeedWarned = true; this.msg(t('msg.speeding', { v: lim }), 'bad'); }
    } else if (tram.kmh < lim) this.overspeedWarned = false;
    const was = this._frontWas ?? tram.s;
    for (const p of scoring ? this.points : []) {
      if (!(was < p.s && tram.s >= p.s) || tram.kmh <= p.v + 3) continue;
      const pts = (tram.kmh - p.v) * 0.6 * (tram.length / Math.max(tram.v, 1));
      this.score -= pts;
      this.penalties.speed = (this.penalties.speed || 0) + pts;
      this.msg(t('msg.speedingStop', { v: p.v, stop: p.stop }), 'bad');
    }
    this._frontWas = tram.s;
    const L = this.lists;
    if (!L?.lim || this.derailed) return;
    this.derailT = derailRisk(this.curves, L.lim, tram.s, tram.length, tram.v) ? this.derailT + dt : 0;
    if (this.derailT < DERAIL.secs) return;
    this.derailed = true;
    tram.v = 0; // (it stands where it left the rails: the page's end screen pauses the ride in this step)
    this.audio.emit('crash');
    if (scoring) this.penalty('derail', 1000, t('msg.derailed'));
    else this.msg(t('msg.derailed'), 'bad', 8);
  }

  // The switch faced next, as the game's lists name one: `pos` 'straight' or 'diverging', `divSide` the side its other
  // leg leads to; at a junction's corner (src/freeRide.js) the corner's way out the switches lie in, `curSide` and
  // `needSide` its name and the one required (the desk's chip reads them: a corner may lie left and need right). Free,
  // the way it lies in is the one required; guided, the way's (`need`: its index in the corner's ways, `legs` of them).
  nextSwitch() {
    const n = this.ride.nextSwitch();
    if (!n) return null;
    const name = n.paths.map((q) => q.name), at = Math.max(0, n.at), pos = name[at] === 'straight' ? 'straight' : 'diverging';
    // (the way out the guide's way takes: each of its switches in the way's leg)
    const G = this.guide, need = G ? n.paths.findIndex((q) => q.steps.every(([w, leg]) => G.need(w.trunk) === leg)) : -1;
    const required = need < 0 ? pos : name[need] === 'straight' ? 'straight' : 'diverging';
    const divSide = pos === 'diverging' ? name[at] : required === 'diverging' ? name[need] : name.find((x) => x !== 'straight') ?? 'left';
    // (its contact in the wire not passed yet: the chip offers no switch iron, the contact sets it)
    const c = this._contactOf(n.s);
    // (a speed switch's selector, set before its plate: the chip shows it)
    const sel = this.fast.get(n.sw.trunk)?.sel ?? (this.chosen?.trunk === n.sw.trunk ? this.chosen.name : null);
    return { s: n.s, pos, required, divSide, curSide: name[at], needSide: need < 0 ? name[at] : name[need], auto: !!this.opts.autoIrc, sel,
      passedContact: !c, legs: n.paths.length, set: at, need, sideNeed: need < 0 ? null : name[need], corner: n.corner };
  }

  // The radio (the menu's automatic switches, #1202; the receiver, #1254, src/switchRadio.js): the onboard computer sends
  // the way out of the corner ahead as the front passes its receiver, RECEIVER m before it: the one picked with the
  // switch key (`chosen`), else the guide's, else the route's (a run's, or the track as it lies); the corner moves
  // there and is held for the tram until its rear has left the frogs (src/trackPlace.js). Another tram holding it, it
  // stays as it lies: the tram should have stood before the receiver (src/freeRide.js `place.waitAt`). A speed switch
  // registers at its own plate (_speedSwitches). The contacts in the wire set none (src/cityDrive.js).
  _radio() {
    // (as the ride's own requests are held: src/freeRide.js ask, a metre for the step)
    const R = this.ride, n = R.nextSwitch(RECEIVER + 2);
    if (!n || n.dist > RECEIVER + 1) return;
    const key = `${n.sw.trunk}@${Math.round(n.s)}`;
    if (this.sent === key || this._speedAt(n)) return;
    this.sent = key;
    const k = this._wayOf(n);
    this.chosen = null;
    this.preview = null;
    if (k < 0 || k === n.at) return;
    if (R.throwNext(k, RECEIVER + 2)) this.audio.emit('switch.radio');
    else this.msg(t('msg.radioHeld'), 'warn', 3);
  }
  _speedAt(n) { return !!this.lists?.switches.some((x) => x.speed && Math.abs(x.s - n.s) < 1); }
  // the way out of corner `n` (src/freeRide.js nextSwitch) the radio sends: the one picked, else the guide's, else the
  // route's; an index into its paths
  _wayOf(n) {
    const c = this.chosen, G = this.guide;
    if (c && c.trunk === n.sw.trunk) { const k = n.paths.findIndex((q) => q.name === c.name); if (k >= 0) return k; }
    if (G) { const k = n.paths.findIndex((q) => q.steps.every(([w, leg]) => G.need(w.trunk) === leg)); if (k >= 0) return k; }
    const P = this.ride.route.pieces, legOf = (w) => { for (let j = n.piece; j < P.length; j++) if (P[j].facing === w) return P[j].leg; return null; };
    const k = n.paths.findIndex((q) => q.steps.every(([w, leg]) => legOf(w) === leg));
    return k >= 0 ? k : n.at;
  }
  // The switch key on the radio (#1254): the corner ahead's next way out picked (or way `to`), not thrown: the radio
  // sends it at the receiver, and the minimap shows where it goes till then. Past the receiver the corner is held: the
  // key does nothing there (the switch iron, X, works a switch by hand)
  _choose(to) {
    const n = this.ride.nextSwitch();
    if (!n) { this.audio.emit('warning'); this.msg(t('ride.noThrow'), 'warn', 2.5); return false; }
    if (n.dist <= RECEIVER + 1) { this.audio.emit('warning'); this.msg(t('msg.radioSent'), 'warn', 2.5); return false; }
    const k0 = this._wayOf(n), k = to === null ? (k0 + 1) % n.paths.length : Math.max(0, Math.min(n.paths.length - 1, to));
    // (the way the radio sends anyway: nothing picked)
    this.chosen = k === this._routeWay(n) ? null : { trunk: n.sw.trunk, name: n.paths[k].name };
    this.preview = this.chosen ? this._previewOf(n, k) : null;
    this.audio.emit('switch.radio');
    this.msg(t('msg.radioSel', { dir: t(`dirShort.${n.paths[k].name}`), m: RECEIVER }), 'info', 3);
    return true;
  }
  // the way the radio would send with nothing picked
  _routeWay(n) { const c = this.chosen; this.chosen = null; const k = this._wayOf(n); this.chosen = c; return k; }
  // where way `k` out of corner `n` goes: its points every COARSE m for 600 m, past the corner as the switches lie
  _previewOf(n, k) {
    const g = this.ride.graph, q = n.paths[k], y = q.steps[0][1], e = y >> 1, dir = (y & 1) ? -1 : 1;
    const coarse = [[g.nodeX[n.sw.node], g.nodeY[n.sw.node]]];
    for (const [edge, d, a, b] of walk(g, e, dir, dir > 0 ? 0 : g.length[e], 600, new Map(q.steps))) {
      for (let m = COARSE; m <= Math.abs(b - a); m += COARSE) coarse.push(g.pointAlong(edge, 0, a + d * m));
    }
    return { trunk: n.sw.trunk, coarse };
  }
  // where our tram must stand before a switch's receiver while another tram holds the switch (the autopilot's point,
  // src/autopilot.js), or null
  switchWaitAt() { return this.ride.place?.waitAt ?? null; }

  // the build's contact in the wire for the facing switch at route s, not yet passed by the pantograph, or null
  _contactOf(s) {
    const L = this.lists;
    if (!L || L.made !== this.ride.made) return null;
    return L.switches.find((w) => Math.abs(w.s - s) < 1 && w.contact != null && w.contact > this.ride.s - PANTO_FROM_FRONT - 0.01) || null;
  }

  // The contact ahead of a facing switch the way takes (guided, or on a run): `required` 'diverging' where the
  // pantograph must pass under it drawing current to set the way's leg, 'straight' where coasting (src/cityDrive.js
  // work: drawing current sets the leg the route as it lies does not turn off by, coasting the other)
  nextContact() {
    if (this.opts.autoIrc || (!this.guide && !this.onRun)) return null; // (by radio none, as src/game.js's)
    const n = this.ride.nextSwitch(200), c = n && this._contactOf(n.s);
    // (on a run the route is the run's legs: the leg it takes is the route's, #1184)
    if (this.onRun) return c && n.legs.length === 2 ? { s: n.s, contact: c.contact, required: c.routeDiverging ? 'diverging' : 'straight' } : null;
    const leg = c ? this.guide.need(n.sw.trunk) : null;
    if (leg === null || n.legs.length !== 2) return null;
    const div = leg === n.sw.set ? !!c.routeDiverging : !c.routeDiverging;
    return { s: n.s, contact: c.contact, required: div ? 'diverging' : 'straight' };
  }
  // the current through a contact the pantograph passes under (src/game.js contactCurrent): the drive's, the switch
  // button's (drive off, the accelerator at 1-30: M1's rest contact and ZR9, § 8.2) or the heating's not cut out
  contactCurrent() {
    const inp = this.input || {};
    return this.tram.drawing || (!!inp.switchBtn && this.tram.eq.buttonLive) || (this.heatingDraws() && !inp.cutout);
  }
  // m from our front to the tail of the nearest of the timetable's trams ahead on our track, or null (src/game.js)
  // (or to where one on a merging or crossing track is in our way)
  // (and where we give way to one whose way shares a stretch with ours: src/cityTrams.js, right of way)
  tramAheadGap() {
    if (!this.trams) return null;
    const room = this.trams.roomAhead(this.ride.route, this.tram.s, this.tram.v), give = this.trams.yieldAhead(this.tram.s);
    return room === null ? give : give === null ? room : Math.min(room, give);
  }

  // Whom our tram waits behind at a terminus, and when that one leaves (the maintainer, 2026-12-24, #733; the top bar,
  // src/chips.js): { line, run, dep, late, gap } of the tram ahead, or of the one we give way to where that is nearer,
  // within WAITS m on a run's way round a terminus (before its trip's last stop or its next one's first, or on the
  // resting track), or null
  waitsBehind(gap = this.tramAheadGap()) {
    const st = this.onRun ? this.stops[this.nextStop] : null, T = this.trams;
    const u = !T || gap === null || gap >= WAITS ? null : T.yieldAhead(this.tram.s) === gap ? T.meYield.to : T.aheadOf;
    if (!st || !u) return null;
    const first = !this.stops[this.nextStop - 1] || this.stops[this.nextStop - 1].trip !== st.trip;
    if (!first && !st.last) return null;
    const x = this.trams.leaves(u);
    return x && x.dep > this.clock - 600 ? { ...x, gap } : null;
  }

  // The terminus's track the run rests on next (or stands on), and how it is known to be its line's (window.game; F8 is
  // the map's): { place, track, line, by ('fact': data/truth.json loopTracks; 'rule': the maintainer's rule, no fact;
  // 'only': the one its platform leads to), own, tracks, theirs }, or null (src/cityRuns.js whoseTrack)
  restTrack() {
    const L = this.ride.line, turns = this.onRun ? L?.rec.turns : null;
    for (const x of turns || []) {
      const legs = x.rest?.legs;
      if (legs && L.s0 + x.s + legs[legs.length - 1].s1 >= this.tram.s - 1) return { place: x.place, track: x.track, ...x.rest.whose };
    }
    return null;
  }

  // Our tram against the timetable's (#1195): it does not drive into one. Touching one (its tail on our track, or its
  // body in our way at a merge or a crossing) it stands; driven into one at more than a walking pace it is a
  // collision, with the line game's points on a run (src/game.js _collision)
  _stepTrams() {
    if (!this.trams) return false;
    const tram = this.tram, room = this.trams.roomAhead(this.ride.route, tram.s, tram.v);
    if (room === null || room > 0.3) { if (room === null || room > 2) this.touching = false; return false; }
    if (tram.v > 1.4 && !this.touching) {
      this.audio.emit('crash');
      this.collisions = (this.collisions || 0) + 1;
      this.holdTimer = RECOVER;
      const text = t('msg.collision', { what: t('obj.tramAhead', { line: this.trams.aheadOf?.line ?? '' }) });
      if (this.onRun) this.penalty('collision', TRAM_PENALTY, text); else this.msg(text, 'bad', 5);
    }
    this.touching = true;
    if (tram.v > 0) tram.v = 0;
    return true; // (held: the drive is cut while it touches)
  }

  // A car of the traffic driven into (src/cityTraffic.js, #1193: the traffic finds it, src/traffic.js _updateRoadCars):
  // the tram stops and is held RECOVER s, with the line game's points on a run (src/game.js _collision's CAR_PENALTY)
  collision(what) {
    this.audio.emit('crash');
    this.collisions = (this.collisions || 0) + 1;
    this.holdTimer = RECOVER;
    this.tram.v = 0;
    this.tram.force = 0;
    const text = t('msg.collision', { what });
    if (this.onRun) this.penalty('collision', CAR_PENALTY, text); else this.msg(text, 'bad', 5);
  }
  // (#942, #1203) the stop's exchange done as far as the doors are concerned: served, and the doorway clear (src/game.js)
  doorwayClear(st) {
    if (!this.onRun) return false;
    return !this.pax || (!!st && st.served && this.pax.clear(st.n) && !this.crowdWalk.coming(st).length);
  }
  // the front in the next stop's zone (src/game.js atPlatform): the desk's label and chip
  get atPlatform() {
    const st = this.stops[this.nextStop];
    return !!st && this._atStop(st);
  }

  // ------------------------------------------------------------------ the doors (src/game.js: Dveře II, Dveře I)
  get doorOpenness() {
    const d = this.doorState;
    return d === 'open' ? 1 : d === 'closed' ? 0 : d === 'opening' ? 1 - this.doorTimer / DOOR_OPEN_TIME : this.doorTimer / DOOR_CLOSE_TIME;
  }
  get frontDoorOpenness() { return this.frontAhead ? 1 : this.doorOpenness; }
  get otherDoorsOpenness() { return this.frontOnly ? 0 : this.doorOpenness; }

  toggleDoors() {
    if (this.doorState === 'closed' || this.doorState === 'closing' || this.frontOnly) this._openDoors(false);
    else this._closeDoors();
  }

  toggleFrontDoor() {
    if (this.doorState === 'closed' || this.doorState === 'closing') this._openDoors(true);
    else if (this.frontOnly) this._closeDoors();
  }

  _openDoors(front) {
    if (Math.abs(this.tram.v) > 0.3) { this.audio.emit('warning'); this.msg(t('msg.noOpenMoving'), 'warn'); return; }
    // (why nothing happens when the doors open away from the platform, as src/game.js _openDoors; the front door alone
    // opens for the driver too)
    const st = this.stops[this.nextStop];
    if (!front && st?.zone && !this._atStop(st)) {
      const d = st.target - this.tram.s;
      if (d > 0 && d < 200) this.msg(t('msg.notAtPlatform', { go: Math.round(st.zone[0] - this.tram.s), d: Math.round(d) }), 'warn', 5);
      else if (d >= 200) this.msg(t('msg.noPlatform'), 'warn');
    }
    this.frontAhead = !front && this.frontOnly && this.doorState === 'open';
    if (this.doorState !== 'opening') { this.doorState = 'opening'; this.doorTimer = DOOR_OPEN_TIME; }
    this.pax?.onlyDoor(front ? 'Front' : null, CAR_PITCH); // (Dveře I: everyone to the one door open, src/game.js)
    this.frontOnly = front;
    this.audio.emit('door.open');
  }

  _closeDoors() {
    this.frontAhead = false;
    if (this.frontOnly) this.pax?.onlyDoor(null);
    this.doorState = 'closing';
    this.doorTimer = DOOR_CLOSE_TIME;
    this.audio.emit('door.buzzer');
    this.audio.emit('door.close');
    // (those at the doors not yet past the leaves' line wait there and get on when they open again; closing on them costs 15
    // each, once a person, src/game.js)
    const st = this.onRun ? this.stops[this.nextStop] : null;
    if (this.pax && st && st.arrived && st.waiting > 0 && this._atStop(st)) {
      const shut = [...this.pax.shutOn(st.n), ...this.crowdWalk.coming(st)].filter((a) => !a.shutOn);
      for (const a of shut) a.shutOn = true;
      if (shut.length) this.penalty('leftBehind', shut.length * 15, t('msg.closedOn', { n: shut.length }));
    }
  }

  // ------------------------------------------------------------------ a run's passengers (#1203; src/game.js _updateStops)
  // the doors as the passengers pass them: open (all, or the front door alone), or opening
  _paxDoors(at) {
    if (!at) return { open: false, opening: false };
    if (this.doorState === 'open' || (this.doorState === 'opening' && this.doorOpenness >= DOOR_PASSABLE)) return { open: this.frontOnly ? FRONT_ONLY : true, opening: false };
    return { open: this.frontAhead ? FRONT_ONLY : false, opening: this.doorState === 'opening' ? (this.frontOnly ? FRONT_ONLY : true) : false };
  }

  // the passengers a step on: through the doors standing at the stop (a point each), those to alight getting ready as it
  // comes near, those coming while it stands
  _paxStep(dt, st, at) {
    const tram = this.tram, doors = this._paxDoors(at);
    for (const x of this.pax.update(dt, doors.open, doors.opening)) {
      if (this.scoring) this.score += 1;
      if (x.dir === 'in') { const o = this.runStops.get(x.tag); if (o) o.waiting--; } else if (st.alight > 0) st.alight--;
    }
    tram.passengers = this.pax.aboard;
    if (!st.readySet && !st.arrived && st.alightFrac > 0 && st.target - tram.s < READY_DIST && tram.v > 0.5) {
      st.readySet = true;
      this.pax.ready(Math.round((this.pax.aboard - this.pax.toAlight) * st.alightFrac));
    }
    if (this._paxS != null && tram.s !== this._paxS) this.pax.shift(tram.s - this._paxS);
    this._paxS = tram.s;
    // (those coming while it stands at the stop, its departure not yet taken: in to their door, from the platform's ends or,
    // with the city's walkers, on the footways to an access first, COME_LEAD s ahead of their time)
    if (st.arrived && at && st.departClock === null) {
      const acc = this.stopAccess?.of(st);
      while (this.clock >= (st.nextCome ?? Infinity) - (acc?.length ? COME_LEAD : 0)) {
        if (acc?.length) this._comeOnFoot(st, acc); else this._spawnWalker(st);
        st.nextCome += this._comeGap(st);
      }
    }
    this._onFootStep(st, at);
    this._runnersStep(dt, st);
  }

  // (#1203 step 3) one coming to the stop on the city's footways: a walker of the traffic set on an access's walk, on the
  // side with the more room, as far from it as they walk by their time (st.nextCome, at most the walk's length), going to
  // it; there they walk on to their door as the line game's comer (_spawnWalker from the access: _arrived). With no walker's
  // slot free, from the access at once
  _comeOnFoot(st, accs) {
    const a = accs[Math.floor(this.comeRand() * accs.length)], len = a.walk.path.length;
    const dir = a.s >= len - a.s ? 1 : -1, room = Math.max(0, dir > 0 ? a.s : len - a.s), due = st.nextCome;
    const e = { st, a, due, w: null, vRun: RUN_V[0] + this.comeRand() * RUN_V[1] }; // (its run's pace, should it run)
    e.w = this.stopAccess.traffic.walkerAt(a.walk, a.s, dir, { s: a.s, done: () => this._arrived(e) });
    if (!e.w) { this._spawnWalker(st, null, this._fromAccess(st, a, null)); return; }
    e.w.s = a.s - dir * Math.min(room, e.w.v * Math.max(0, due - this.clock));
    this.onFoot.push(e);
  }

  // the place a comer walks in from at an access: along the track its own, across it within the platform's band
  _fromAccess(st, a, person) {
    return { s: a.along, lat: -Math.max(st.band[0], Math.min(st.band[1], -a.lat)), person };
  }

  // a walker at its access (src/traffic.js walkerAt's done): on to their door while the tram stands, else on as a walker
  _arrived(e) {
    e.taken = true;
    const st = e.st;
    if (!st.arrived || st.departClock !== null || st.done) return false;
    this._spawnWalker(st, null, this._fromAccess(st, e.a, e.w.person));
    const r = this.runners[this.runners.length - 1];
    if (e.ran) { r.ran = true; r.vRun = e.w.v; }
    if (e.waitedFor) r.waitedFor = true;
    return true;
  }

  // those on their way: one at its access is off the list; one whose walker is gone comes in from the access at once; one not
  // there COME_LATE s after their time walks on as a walker.
  // One still on the footways while the tram stands at their stop runs where a walk to their door would not reach it RUN_IF s
  // before the departure time and a run would RUN_HOPE s after it (src/game.js _updateRunners: to the access, and from it
  // along the platform to the door nearest it)
  _onFootStep(now, at) {
    if (!this.onFoot.length) return;
    const slots = this.stopAccess?.traffic.slots || [];
    const here = now && now.arrived && now.departClock === null && at && now.sched != null;
    this.onFoot = this.onFoot.filter((e) => {
      if (e.taken) return false;
      if (here && e.st === now && !e.ran && slots.includes(e.w)) {
        const left = Math.max(0, now.sched - this.clock), [car, door] = this.frontOnly ? [0, 'Front'] : this._nearestDoor(e.a.along);
        const far = Math.abs(e.w.s - e.a.s) + Math.abs(this.doorS(car, door) - e.a.along);
        if (far / e.w.v > left + RUN_IF && far / e.vRun <= left + RUN_HOPE) { e.ran = true; e.w.v = e.vRun; this._ranFor(now); }
      }
      const st = e.st;
      // (its walker gone with its tile, or its slot given to another: in from the access at once, as the stream has them)
      if (e.w.leave || e.w.walk.gone || !slots.includes(e.w)) {
        if (st.arrived && st.departClock === null && !st.done) this._spawnWalker(st, null, this._fromAccess(st, e.a, e.w.person));
        return false;
      }
      if (this.clock < e.due + COME_LATE) return true;
      e.w.to = null; e.w.goal = e.w.walked + 100; // (not there in time: on as a walker)
      return false;
    });
  }

  // one more running for the tram at stop st: counted, and said (once in 5 s, src/game.js)
  _ranFor(st) {
    this.came.ran++;
    if (this.clock - (st.runMsgAt ?? -Infinity) < 5) return;
    st.runMsgAt = this.clock;
    const n = this.runners.filter((x) => x.st === st && x.ran && x.state === 'walk').length + this.onFoot.filter((e) => e.st === st && e.ran && !e.taken).length;
    this.msg(t('msg.runners', { n }), 'info');
  }

  // those walking in to their door (src/game.js _updateRunners, the line game's comers): along the platform to it while the
  // tram stands, running where a walk would miss it, into its queue near it with the doors passable, left behind as the tram
  // goes (walking on to where it was). The tram ready to leave (st.readyAt: its time come, nobody at the doors, the doors
  // open), those running then are waited for (the autopilot: runnersFor), WAITED_FOR points each who gets on (_finishStop)
  _runnersStep(dt, now) {
    const tr = this.tram, here = now && now.arrived && now.departClock === null && this._atStop(now);
    if (here && now.readyAt == null && now.sched != null && this.clock >= now.sched && now.waiting === 0 && now.alight === 0 && this.doorState === 'open') {
      now.readyAt = this.clock;
      for (const r of this.runners) if (r.st === now && r.ran && (r.state === 'walk' || r.state === 'door')) r.waitedFor = true;
      for (const e of this.onFoot) if (e.st === now && e.ran && !e.taken) e.waitedFor = true;
    }
    if (!this.runners.length) return;
    for (const r of this.runners) {
      if (r.state === 'walk' || r.state === 'left') {
        if (r.state === 'walk' && this._atStop(r.st)) r.target = this.doorS(r.car, r.door);
        const d = r.target - r.s;
        if (r.state === 'walk' && !r.ran && r.st === now && here && now.sched != null) {
          const left = Math.max(0, now.sched - this.clock), far = Math.abs(d);
          if (far / r.v > left + RUN_IF && far / r.vRun <= left + RUN_HOPE) { r.ran = true; this._ranFor(now); }
        }
        const step = (r.ran && r.state === 'walk' ? r.vRun : r.v) * dt;
        r.s += Math.sign(d) * Math.min(Math.abs(d), step);
        if (r.state === 'walk' && here && r.st === now && Math.abs(d) <= JOIN_D && this._doorPassable(r.car, r.door)) r.state = 'join';
        else if (Math.abs(d) <= step && r.state === 'walk') r.state = 'door';
      }
      if (r.state === 'door' || r.state === 'walk' || r.state === 'join') {
        if ((r.state === 'door' || r.state === 'join') && this._doorPassable(r.car, r.door) && this._atStop(r.st) && tr.v < 0.05) {
          r.st.waiting++;
          // (where they stand, in their car's frame: x along it from its middle, z right of it; at their own pace, a runner at their run)
          const mid = tr.s - (tr.length / tr.cars) * (r.car + 0.5);
          this.pax.board(1, r.st.n, { car: r.car, door: r.door, who: r, x: r.s - mid, z: -r.lat, approach: r.ran ? r.vRun : r.v });
          r.state = 'aboard';
          this.came.aboard++;
          (r.st.came ||= [0, 0])[0]++;
          if (r.waitedFor) { this.came.waited++; r.st.waited = (r.st.waited || 0) + 1; }
        } else if (tr.s > r.st.zone[1] + 2 || (tr.v > 0.5 && this.doorState === 'closed')) {
          r.state = 'left';
          this.came.left++;
          (r.st.came ||= [0, 0])[1]++;
        }
      }
    }
    this.runners = this.runners.filter((r) => !(r.state === 'aboard' || (r.state === 'left' && tr.s - r.s > 150)));
  }

  // Two steps out from the door, the core lets this alighter go. The walk to the access belongs to
  // the simulation: walkerOut uses the traffic's random stream, even on a run with no drawing (#1203).
  // The drawing keeps the actor's walkOff to follow the same walk, through its last step.
  _alighter(k, a) {
    if (!this.stopAccess) return;
    const now = this.stops[this.nextStop], st = now?.arrived ? now : this.stops[this.nextStop - 1];
    if (!st?.arrived) return;
    const s = this.tram.s - this.tram.length / this.tram.cars * (k + 0.5) + a.x, access = this.stopAccess.near(st, s);
    if (!access) return;
    a.walkOff = walkOff(st, s, -a.z, a.index, access.along >= s ? 1 : -1, access.along, access);
    a.walkOff.person = passengerPerson(k, a);
    this.walkingOff.add(a.walkOff);
  }

  _walkOffStep(dt) {
    for (const a of this.walkingOff) {
      walkOffStep(a, dt);
      if (a.dir > 0 ? a.s < a.end : a.s > a.end) continue;
      this.walkingOff.delete(a);
      a.done = true;
      this.walkerOut(a.access, a.person);
    }
  }

  // one getting off at an access: on as one of the city's walkers, away along its walk on
  // the side with the more room, drawn at once
  walkerOut(a, person) {
    const T = this.stopAccess?.traffic;
    if (!T || a.walk.gone) return;
    const len = a.walk.path.length;
    return T.walkerAt(a.walk, a.s, a.s >= len - a.s ? -1 : 1, null, 1, person);
  }

  // the comers' rate at a stop the tram has come to (src/game.js _comeTo; the gap between trams COME_HEADWAY)
  _comeTo(st) {
    st.comeRate = ((st.come ?? 0) * demandAt(this.clock)) / COME_HEADWAY;
    st.nextCome = this.clock + this._comeGap(st);
  }

  _comeGap(st) { return st.comeRate > 0 ? -Math.log(1 - this.comeRand()) / st.comeRate : Infinity; }

  ringBell() { this.audio.emit('bell'); }

  // ------------------------------------------------------------------ the switch ahead
  // thrown to its next way out (the ride's own key), or to way `to`: at once, as by radio, the corner's switches together
  throwSwitch(to = null) {
    if (to === null && this._select()) return true;
    if (this.opts.autoIrc) return this._choose(to);
    if (!this.ride.throwNext(to)) { this.audio.emit('warning'); this.msg(t('ride.noThrow'), 'warn', 2.5); return false; }
    this.audio.emit('switch.radio');
    this._thrown();
    return true;
  }

  _thrown() {
    const sw = this.nextSwitch();
    if (sw) this.msg(t('msg.switchManual', { dir: t(`dirShort.${sw.curSide}`) }), 'info');
  }

  // The switch iron (src/game.js crowbar): the tram standing within 40 m of the switch, the driver out by the front
  // door (shut, it opens by itself and shuts behind them), 1.6 m/s to the switch and back, 2 s over the points, 9 s
  // at least
  crowbar() {
    if (this.action || this.ironWait) return;
    const n = this.ride.nextSwitch(IRON_REACH);
    if (!n || n.dist <= 0) { this.msg(t('msg.noSwitch'), 'warn'); return; }
    if (Math.abs(this.tram.v) > 0.05) { this.msg(t('msg.stopFirst'), 'warn'); return; }
    if (this.frontDoorOpenness >= 1) { this._ironOut(false); return; }
    const auto = this.doorState === 'closed' || this.doorState === 'closing';
    if (auto) this._openDoors(true);
    this.ironWait = { auto };
  }

  _ironOut(auto) {
    const n = this.ride.nextSwitch(IRON_REACH + 20);
    if (!n) return;
    const walk = (n.dist - 0.6 + 1.5) / 1.6, total = Math.max(9, 2 * walk + 2);
    // (driver: out of the cab while the action lasts, from the front door to the points, drawn by src/cityDrive.js as
    // src/gameView.js draws the line game's; route positions of the ride, #1313)
    const s = this.ride.s;
    this.action = {
      label: t('msg.crowbar'), t: total, total, walk, door: s - 1.5, at: s + n.dist - 0.6, driver: true,
      done: () => {
        if (this.ride.throwNext(null, IRON_REACH + 20, true)) { this.audio.emit('switch.iron'); this._thrown(); }
        if (auto && this.frontOnly && this.doorState === 'open') this._closeDoors();
      },
    };
  }

  // ------------------------------------------------------------------ a step
  // input: what is held (src/input.js: sand, cutout, switchBtn)
  update(dt, input = {}) {
    if (this.paused) return;
    this.input = input; // (what is held: the contact's current reads it)
    const tram = this.tram, R = this.ride;
    if (this.rail.tick(this.clock)) this._layRail(); // (a record's change of the rail, come due: src/rail.js)
    this.clock += dt;
    if (this.walkingOff.size) this._walkOffStep(dt);
    R.graph.tick?.(this.clock); // (the switches move by the timetable's clock, #1254)
    if (this.action) {
      this.action.t -= dt;
      tram.forcedStop = true;
      if (this.action.t <= 0) { const a = this.action; this.action = null; a.done(); }
    } else if (this.holdTimer > 0) { this.holdTimer -= dt; tram.forcedStop = true; } // (recovering: RECOVER)
    else tram.forcedStop = this.derailed; // (a derailed tram stands)
    if (R.shunt) {
      const h = R.shunt, phase = R.shuntStep(tram);
      if (phase !== h.phase) { h.phase = phase; this.msg(t(`shunt.${phase}`), 'info', 12); }
      if (phase === 'wait' || (h.backing && tram.s <= tram.length + 0.5 && tram.eq.direction === -1)) tram.forcedStop = true;
    }
    tram.loadW = ([0, 3000, 10000][this.climate.saloon] * tram.cars + [0, 0, 2000, 4000][this.climate.cab]) * (input.cutout ? 0 : 1);
    tram.buttonA = input.switchBtn && tram.eq.buttonLive ? tram.voltage / 5.5 : 0;
    const radius = R.radiusAt(tram.s - 4), prevS = tram.s;
    if (this._stepTrams()) tram.forcedStop = true;
    // the dead-man pedal (the menu's option, src/game.js): let go for 2 s while moving or drawing power, the tram brakes
    // (the warning sounds from 0.2 s), 50 points on a run
    let deadmanTrip = false;
    if (this.opts.deadman) {
      if (input.deadman || !(Math.abs(tram.v) > 0.5 || tram.notch > 0)) this.deadmanTimer = 0;
      else {
        this.deadmanTimer += dt;
        if (this.deadmanTimer > 0.2 && Math.floor(this.deadmanTimer * 4) !== Math.floor((this.deadmanTimer - dt) * 4)) this.audio.emit('warning');
        deadmanTrip = this.deadmanTimer > 2.0;
      }
      if (deadmanTrip && !this.deadmanTripped) { this.deadmanTripped = true; if (this.onRun) this.penalty('deadman', 50, t('msg.deadman')); else this.msg(t('msg.deadman'), 'bad', 4); }
      if (!deadmanTrip) this.deadmanTripped = false;
    }
    this.deadmanWarn = this.deadmanTimer > 0.2;
    tram.update(dt, { deadmanTrip, grade: R.grade(tram.s - tram.length / 2), radius,
      mu: (s) => this.muAt(s), rail: this.rail.now, sandKey: !!input.sand, doorsOpen: this.doorState !== 'closed' });
    this._updateClimate(dt, this.onRun);
    // held at the track's end
    if (tram.s >= R.end - 0.5 && tram.v > 0) {
      tram.v = 0;
      if (tram.eq.mode === 'arcade') tram.eq.setLever(-5); else tram.eq.pressTo(-5);
    }
    R.tend();
    if (this.opts.autoIrc && !R.shunt?.backing) this._radio();
    // (a switch ahead another tram holds: said once, as the tram nears where it must stand, #1254)
    const wait = R.place.waitAt;
    if (wait !== null && wait - tram.s < 120 && this._waitSaid !== Math.round(wait)) { this._waitSaid = Math.round(wait); this.msg(t('msg.switchHeld', { m: RECEIVER }), 'warn', 4); }
    if (this.doorState === 'opening' || this.doorState === 'closing') {
      this.doorTimer -= dt;
      if (this.doorTimer <= 0) { this.doorState = this.doorState === 'opening' ? 'open' : 'closed'; this.frontAhead = false; }
    }
    if (this.ironWait) {
      const w = this.ironWait;
      if (this.frontDoorOpenness >= 1) { this.ironWait = null; this._ironOut(w.auto); }
      else if (this.doorState === 'closing' || this.doorState === 'closed' || Math.abs(tram.v) > 0.05) this.ironWait = null;
    }
    this._speedRules(dt);
    this._driveRules();
    this.latAcc = (tram.v * tram.v) / Math.max(10, radius);
    this._comfort(dt);
    this._offRoute();
    // (a run's stops: off its route or the run ended, the ride is free and its stops are the placement's again)
    if (this.run && this.made === R.made && this.stops.length && !this.onRun && this.stops[0].n !== undefined) this.made = -1;
    if (this.onRun && this.made === R.made) this._runStep(dt);
    if (this.made === R.made) this._stepSignals(dt, prevS);
    if (this.made === R.made) this._speedSwitches(prevS);
    this._next();
    if (this.made === R.made) this._announce();
    for (const m of this.messages) m.t += dt;
    this.messages = this.messages.filter((m) => m.t < m.ttl);
  }
}

// The stop's crowd to the doors and the doors along the track: the line game's own (src/game.js), on the run's route (its
// `offset`), stops (`i` their place in the run's, the passengers' tag; `walk` and `band`: platformOf) and set (#1203)
for (const k of ['doorS', '_nearestDoor', 'platformEnds', '_spawnWalker', '_doorPassable']) RideGame.prototype[k] = Game.prototype[k];

// The rail under each axle, the heating controls and temperatures: the line game's rules on the ride's route.
for (const k of ['_initAdhesion', 'setRail', '_layRail', 'muAt', '_initClimate', '_updateClimate', 'setHeating', 'heatingDraws']) RideGame.prototype[k] = Game.prototype[k];
