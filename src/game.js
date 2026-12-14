// SPDX-License-Identifier: AGPL-3.0-or-later
// Gameplay: timetable, stops & passengers, doors, signals, switches, obstacles, scoring.
// Only the rules and their state live here (#228): plain objects, no meshes. src/gameView.js draws them: the platforms
// and stops (src/platformRules.js), each signal's aspect (sig.show, a gauntlet's G.their), each switch indicator's
// (sw.shown), the signs where the rules want them (signPlan, diagSigns), the obstacles, the late passengers, the cross
// streets' cars, the driver with the switch iron and the leaf mash (leafSmears). Every rand() draw stays here.
import { ADHESION, CAR_PITCH, PANTO_FROM_FRONT, T3 } from './tram.js';
import { Route } from './route.js';
import { GraphRoute } from './graphRoute.js';
import { TrackPlace } from './trackPlace.js';
import { DERAIL, FROG, derailRisk, stopPassPoints, withoutOwnPieces } from './speedRules.js';
import { limitsAlong, signsAlong } from './edgeLimits.js';
import { toLatLon } from './geo.js';
import { junctionTurns } from './indicators.js';
import { CALL_TIME, ENTRY_BACK, PLATE_BACK, SELECT_REACH, legOf, shownNumber, switchSignal } from './speedSwitch.js';
import { t } from './i18n.js';
import { stopZone, arrived, missed, departed, needed as neededStop } from './stopRules.js';

const DOOR_OPEN_TIME = 2.0, DOOR_CLOSE_TIME = 3.0;
// (#942) the doors are passable from this far open (0..1): those at the steps go up, those in the doorway down, before the leaves are
// quite there (the maintainer, 2026-11-30)
const DOOR_PASSABLE = 0.8;
const FRONT_ONLY = [{ Front: true }]; // (the passengers' doors with Dveře I: the first car's front door alone, src/passengers/consist.js)
const STOP_AHEAD = 6;          // without a stop sign in the data: the front stops this far past the GTFS point
// Without a platform (_stopZone): any front position this far either side of the sign counts.
// Stopping within 3 m of the sign earns a bonus; overshooting > 4 m is served but penalised.
const PHASE_HOLD = 10;        // s: the most a junction holds its phase for each tram committed to it (_runController)

import { rng } from './random.js';
import { EXCHANGE, LineJunctions, STAND } from './lineJunctions.js';
import { createConsist, READY_DIST } from './passengers/consist.js';
import { carTypeOf } from './carTypes.js';
import { Feeding } from './electric.js';
import { CROWD_MAX, crowdPlaces, platformsOf, stopOf } from './platformRules.js';

// Passenger demand by time of day (weekday): morning and afternoon peaks, quiet nights.
const DEMAND = [[0, 0.3], [5, 0.35], [6, 1.0], [7, 2.2], [8.5, 2.3], [9.5, 1.3], [11, 1.0], [14, 1.3],
  [15.5, 2.0], [17.5, 2.0], [19, 1.1], [21, 0.7], [23, 0.4], [24, 0.3]];
export function demandAt(sec) {
  const h = ((sec / 3600) % 24 + 24) % 24;
  for (let i = 1; i < DEMAND.length; i++) {
    const [h1, v1] = DEMAND[i], [h0, v0] = DEMAND[i - 1];
    if (h <= h1) return v0 + ((v1 - v0) * (h - h0)) / (h1 - h0);
  }
  return 0.3;
}

export const fmtTime = (sec) => {
  sec = ((Math.floor(sec) % 86400) + 86400) % 86400;
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
};
export const fmtDev = (d) => {
  const sign = d < 0 ? '−' : '+';
  d = Math.abs(Math.round(d));
  return `${sign}${Math.floor(d / 60)}:${String(d % 60).padStart(2, '0')}`;
};

// (#249) those walking in while the tram stands at a stop (src/game.js _updateRunners): their walk and their run (m/s, the base and
// the drawn span); one runs once a walk would not reach the door RUN_IF s before the departure time but a run would RUN_HOPE s after
// it; WAITED_FOR points each one running for the tram the driver waited for who got on
const WALK_V = [1.2, 0.3], RUN_V = [3.4, 0.6], RUN_IF = 2, RUN_HOPE = 8, WAITED_FOR = 5;
// (#942) one walking or running in joins their door from where they are once this near it along the platform (m) with the doors
// passable, and goes on at their own pace: with nobody at the door straight to the step foot (src/passengers/boarding-state.js)
const JOIN_D = 2.5;
// (#945) the stop's crowd sets off for the doors as the tram rolls in: from COME_V m/s on, within COME_NEAR m of the sign,
// to where its front will stand: the sign, or behind a tram standing in the way (standing REBIND_D m or more from there, a
// driver stopping short, they pick their doors again on its arrival from where they stand); each at a pace by the way to
// their door (COME_PACE: a walk up to the first m, rising evenly to a jog from the second on, m/s; the time to a door grows with
// its distance), and picks the door where they would be up
// soonest: after their walk, or after those bound for it before them (DOOR_SERVE s each: a door's two lanes let a pair up about every
// 1.7 s, #945's measurements), whichever is later; the nearest of all chooses first
const COME_V = 4.0, COME_NEAR = 60, REBIND_D = 4, COME_PACE = [[6, 1.3], [20, 2.6]], DOOR_SERVE = 0.85;
const comePace = (d) => { const [[d0, v0], [d1, v1]] = COME_PACE; return d <= d0 ? v0 : d >= d1 ? v1 : v0 + (v1 - v0) * (d - d0) / (d1 - d0); };

export class Game {
  constructor(data, route, tram, audio, opts) {
    this.data = data;
    this.route = route;
    this.tram = tram;
    this.audio = audio;
    audio.watchEquipment(tram.eq);
    this.opts = opts;
    this.rand = rng(opts.seed ?? 12345);
    this.messages = [];
    this.score = 0;
    this.penalties = {};
    this.log = [];
    this.finished = false;
    this.paused = false;

    this.trip = data.timetable[opts.tripIndex];
    // (s before the departure from the first stop: boarding time; the performance test starts closer, src/main.js)
    this.clock = this.trip[opts.startStop] - (opts.lead ?? 40);
    this.doorState = 'open';
    this.doorTimer = 0;
    // (Dveře I, #249: the doors doorState works are the first car's front door alone, the others shut; frontAhead: the others
    // opening after it, it open meanwhile)
    this.frontOnly = false;
    this.frontAhead = false;
    this.ironWait = null; // (the driver with the switch iron waiting for the front door, crowbar)
    this.doorsMovingFlag = false;
    this.overspeedAcc = 0;
    this.comfortAcc = 0;
    // climate (T3SUCS, DPP training manual): saloon seat heaters 0/1/2, cab fan heater (kalorifer)
    // 0 off / 1 fan / 2 half / 3 full, flap for the accelerator resistors' waste heat; the outdoor
    // temperature comes from the menu (real Prague weather, or a fixed season)
    const tout = opts.toutAt ? opts.toutAt(this.clock) : 12;
    const preheated = tout < 12;
    this.climate = { saloon: preheated ? 2 : 0, cab: preheated ? 3 : 0, flap: preheated, tout,
      tin: preheated ? 15 : tout + 1, tcab: preheated ? 17 : tout + 1, warned: 0 };
    this.deadmanHeld = false;
    this.deadmanTimer = 0;
    this.action = null; // { label, t, done }
    this.runners = []; // those walking in while the tram stands at a stop, and running for it (C14; #249)
    this.came = { aboard: 0, left: 0, ran: 0, waited: 0 }; // (of those walking in: boarded, left behind, ran, waited for and got on;
    // per stop st.came; tools/bench/stops.js)
    this.holdTimer = 0;

    this.profile = route.ground.profile;
    this.weather = opts.weather || 'dry';
    this.flatFlag = false;
    this.rollFlag = false;

    // a vehicle run may change its line number at a terminus (e.g. 9 continuing as 10)
    this.segments = data.segments || [{ line: String(data.line), from: 0 }];
    this.line = this.segments.filter((g) => g.from <= opts.startStop).pop().line; // starting at the change stop = new line
    this.onLineChange = null;
    this.backRoute = data.pathBack?.length > 1 ? new Route(data.pathBack) : null;
    // (its radius from the build; its cant the city's edges' with the city's track, src/lineFiles.js routeLean, else none)
    this.backRoute?.useBuilt(data.curvature.pathBack, data.curvature.unit, data.cantBack || null,
      data.crossLevel?.pathBack && { ...data.crossLevel, c: data.crossLevel.pathBack });
    this.backRoute && (this.backRoute.ground = route.ground);
    // the routes over the city's track graph (#32): our tram's place is on it, and what the graph holds along the route
    // (its facing and trailing switches, the crossings) is read from it; its switches start in their first legs, as
    // every run's (the page keeps the graph). Line data without a route over it has the build's lists at s.
    const graph = data.trackGraph, gr = route.graphRoute;
    this.aiSwitchLog = { passed: 0, onRoute: 0, wrong: 0, waits: 0 }; // (the AI trams' facing switches, src/trackPlace.js log;
    // waits: a switch held against an AI tram within its request's reach, once per tram and switch)
    if (graph && gr) {
      graph.reset();
      const at = (s) => route.at(s);
      this.track = { switches: gr.facing(at), trackwork: { ...gr.trackwork(at), loops: data.trackwork?.loops || [] },
        // (where each route came from: the timetable's shapes in data/city.routes.json, or the line file's, and why)
        routes: Object.fromEntries(Object.entries(data.trackRoutes || {}).map(([k, r]) => [k, { shapes: r.shapes, from: r.from, why: r.why }])) };
      tram.place = new TrackPlace(gr, 0, tram.length);
      if (this.backRoute && data.trackRoutes?.pathBack) this.backRoute.graphRoute = new GraphRoute(graph, data.trackRoutes.pathBack.pieces);
    } else this.track = { switches: data.switches, trackwork: data.trackwork || null };
    this._initStops();
    this._initSignals();
    this._initSwitches();
    this._initObstacles();
    this._initAdhesion();
    // The speed limits: the build's per edge and direction read along the route (data/city.limits.json,
    // tools/edge_limits.py, #1056): the curves and the posted speeds, the switches and crossings (D 1/2 § 25.4-5), the
    // turning loops and a local rule where OSM tags no speed; a slope itself sets none (`gradient-no-speed`; maintainer,
    // 2026-11-07: the steep descents are tagged in OSM). Under the car's top speed. The opposite track's too: the oncoming
    // trams take its curves by the same rule (#451, src/traffic.js); and our route's at the autopilot's milder curves.
    const facts = opts.speedFacts, trackwork = this.track.trackwork, top = T3.vMax * 3.6, LIM = data.cityLimits;
    // (the posted speeds without OSM's own 15 km/h pieces at trackwork, as the build has them: the signs read them)
    if (data.speed) route.speedInfo = { ...data.speed, osm: withoutOwnPieces(data.speed.osm, data.speed.step, this.switches, trackwork, facts) };
    this.limits = limitsAlong(LIM, route.graphRoute.pieces, route.length, { top });
    this._bindSpeedSwitches();
    this.gentleLimits = limitsAlong(LIM, route.graphRoute.pieces, route.length, { top, gentle: true });
    const back = this.backRoute?.graphRoute;
    this.backLimits = back ? limitsAlong(LIM, back.pieces, this.backRoute.length, { top }) : null;
    // (the turning loops the build found on the route, for F8 and window.game: tools/track_loops.py's rule, #211)
    this.loops = trackwork?.loops || [];
    // the frogs the axles sound over (src/audio.js setTrack, #528): the facing switches', the trailing ones', the crossings'
    audio.setTrack({ switches: this.switches, trailing: trackwork?.trailing, crossings: trackwork?.crossings }, FROG);
    this.points = stopPassPoints(this.stops, facts);
    this._frontWas = null;
    this._initSigns();
    this.aiTrams = []; // same-direction trams ahead, kept up to date by the traffic module
    this.otherTrams = []; // { s, i }: the trams on the wire near us, by route position and current (traffic.js)
    this.feeding = opts.substations ? new Feeding(route, opts.substations, data.frame?.origin) : null;

    const st = this.stops[opts.startStop];
    tram.s = st.target;
    // switches whose contact is already behind the pantograph were set for us on arrival
    for (const w of this.switches) {
      if (w.contact < tram.panto && w.s > tram.s - 1) { w.passedContact = true; w.pos = w.required; this._showSwitch(w); }
    }
    // the passengers (#249): the passenger lab's core for each car on the T3's saloon (src/passengers/consist.js), drawing from a
    // stream of their own (a passenger's draws leave the rules' and the traffic's as they were); the count is theirs
    this.pax = createConsist(opts.saloon, { cars: tram.cars, crush: T3.crushCapacity, rand: rng((opts.seed ?? 12345) ^ 0x2490) });
    this.paxProblems = []; // (what pax.check() found at the stops: none, or a count or a place gone wrong)
    // (#249) those coming to a stop while the tram stands there (_comeTo): a stream of their own, so the passengers', the rules'
    // and the traffic's draws stay as they were
    this.comeRand = rng((opts.seed ?? 12345) ^ 0x249c);
    // a run from the line's first stop, its terminus, starts empty and nobody alights there, at that first terminus only
    // (#249); from any other stop, the one where the run takes its next line too, with those aboard
    // already (drawn either way: the stream after it stays)
    const first = opts.startStop === 0;
    const load = Math.min(tram.crushCapacity, Math.floor((10 + this.rand() * 25) * demandAt(this.clock)));
    tram.passengers = this.pax.load(first ? 0 : load);
    if (first) st.alightFrac = 0;
    this.nextStop = opts.startStop;
    st.arrived = true;
    st.arriveClock = this.clock;
    this._comeTo(st);
    audio.announcements?.prepareRun(data.line, this.stops, opts.startStop);
  }

  // ------------------------------------------------------------------ setup
  _initStops() {
    const r = this.rand;
    const n = this.data.stops.length;
    this._buildPlatforms();
    // the run's own lines at a stop (both at the one where it changes its line)
    const segs = this.segments;
    const oursAt = (i) => new Set(segs.filter((g, k) => g.from <= i && (segs[k + 1]?.from ?? Infinity) >= i).map((g) => g.line));
    this.stops = this.data.stops.map((s, i) => {
      const central = i > n * 0.25 && i < n * 0.7 ? 1 : 0;
      const request = !!s.request;
      const demand = demandAt(this.trip[i]); // peak hours bring crowds
      let waiting = Math.floor(r() * (8 + central * 14) * demand);
      if (request && r() < 0.55) waiting = 0;
      const alightFrac = 0.08 + r() * 0.25 + central * 0.05;
      // (the late runners' draws, kept so that the stream after them stays: they are drawn no more, those walking in who see the
      // tram and can still catch it run, _updateRunners; #249)
      if (r() < 0.35) r();
      r();
      const stop = {
        i, name: s.name, request,
        // the front stops beside the stop sign (D 1/2 § 27.6; tools/build_line.py, #258)
        target: Math.min(s.sign ?? s.s + STOP_AHEAD, this.route.length - 2),
        p0: s.p0, p1: s.p1,
        sched: this.trip[i],
        waiting, alightFrac, alight: 0,
        arrived: false, served: false, done: false, departClock: null,
      };
      if (request && r() < 0.5) stop.alightFrac = 0;
      // (#249: how many wait for us here on the mean at demand 1, the draw's above: those coming while we stand, _comeTo)
      stop.come = i === n - 1 ? 0 : (4 + central * 7) * (request ? 0.45 : 1);
      this._stopZone(stop);
      // those waiting for other lines (drawn only: src/gameView.js), who stay when we leave: only where other lines stop (the
      // platform's day tram lines, tools/build_line.py; #249: none left waiting where our line alone
      // stops), more with more lines and at busier times. Without the lines, two others.
      // (one draw either way: the stream after it stays)
      const others = s.lines ? s.lines.filter((l) => !oursAt(i).has(l)).length : 2, u = r();
      stop.ambient = others === 0 ? 0 : request ? Math.floor(u * 2) : Math.floor(u * others * (3 + central * 3) * demand);
      stop.otherLines = others;
      if (i === n - 1) { stop.waiting = 0; stop.alightFrac = 1; }
      // the run continues as its next line here: those aboard may stay (#249), the stop's share alights as anywhere
      const change = this.segments.find((g) => g.from === i && g.from > 0);
      if (change) stop.lineChange = change.line;
      this._buildStop(stop);
      return stop;
    });
  }

  // the platforms of both directions (src/platformRules.js: the build's records; the tiles draw them)
  _buildPlatforms() {
    this.stopTypeDiffs = [];
    this.platforms = platformsOf({ data: this.data, route: this.route, backRoute: this.backRoute });
  }

  // one of our stops' kind: vienna, its band and walk lanes (src/platformRules.js)
  _buildStop(stop) {
    stopOf({ stop, data: this.data });
  }

  _initSignals() {
    // where each signal stands: the build's placement (tools/placement.py, #22: the same rules, decided once with
    // each decision's rule) where the data has it, else the rules here. With the build's, the rules here run too on
    // the signals as build_line found them, and every place where they disagree is logged (placementDiffs).
    const built = this.data.signals?.some((d) => d.rule) ? this.data.signals : null;
    const own = this._placeSignals(built ? (this.data.signalsRaw || []) : this.data.signals);
    // grade separation: where our track is on a bridge, the junctions and their traffic lights
    // belong to the road underneath (e.g. the Modřany estakáda), not to the tram (the build's answer, by the signal's
    // crossing: tools/network.py over_bridge, #658: Start reads no ground past the window). Each of the build's keeps its
    // index in the data (`i`): the network's lanes are bound to it (src/traffic.js _loadSignals)
    const over = new Set((this.data.network?.overBridge || []).map((i) => this.data.signals[i].cross));
    const live = (list) => list.map((d, i) => ({ ...d, i: list === built ? i : undefined })).filter((d) => !d.drop && !over.has(d.cross));
    let placed;
    if (built) {
      placed = live(built).map((d) => ({ ...d, head: d.head !== undefined ? this.stops[d.head] : undefined }));
      // (within 1 mm: the city's lists hang a signal 3 m past its sign, both read along the route, 6 µm apart, #32)
      this.signalsBeforeSign = placed.filter((d) => d.head && d.s - 3 < d.head.target - 0.001).map((d) => this._beforeSign(d.head, d));
      this.placementDiffs = [...(this.stopTypeDiffs || []), ...this._placementDiffs(placed, live(own).map((d) => this._platformRule(d, true)))];
      if (this.placementDiffs.length) console.log(`placement: the build and the game differ at ${this.placementDiffs.join('; ')}`);
    } else {
      this.signalsBeforeSign = [];
      placed = live(own).map((d) => this._platformRule(d));
    }
    if (this.signalsBeforeSign.length) console.log(`signals hung before their stop's sign (not used to move it, #694): ${this.signalsBeforeSign.map((b) => b.info).join('; ')}`);
    // (each signal's head drawn where src/gameView.js mounts it; sig.show: what it shows)
    // A signal the city's lists give (`goDir` set: data/city.placement.json, tools/city_placement.py, #1057) takes the
    // build's way out, distant signal and opposite track's crossing; the rules here run beside them, and every place
    // where they differ is logged (wayDiffs).
    this.wayDiffs = [];
    const wayDiff = (d, what, build, rule) => this.wayDiffs.push(`s ${d.s.toFixed(0)}: ${what} ${build} (build), ${rule} (rule)`);
    this.signals = placed.map((d, i) => {
      // the GO aspect shows the direction the route takes through the junction
      const h0 = this.route.heading(d.cross - 5, 5), h1 = this.route.heading(d.cross + 30, 8);
      const turn = Math.atan2(h0.hx * h1.hy - h0.hy * h1.hx, h0.hx * h1.hx + h0.hy * h1.hy);
      const ruleDir = turn > 0.45 ? 'left' : turn < -0.45 ? 'right' : 'straight';
      if (d.goDir !== undefined && d.goDir !== ruleDir) wayDiff(d, 'goDir', d.goDir, ruleDir);
      const goDir = d.goDir ?? ruleDir;
      const sig = { ...d, goDir, state: 'stop', timer: 0, preferred: false, show: { aspect: 'stop', goDir }, cars: [], spawn: 0, seed: i * 31 };
      // the junction's controller: one fixed cycle (60-90 s): trams going straight in both
      // directions together, then a short turning phase if our route turns here, then the cross
      // street; our GO is the straight phase or the turning phase
      const C = 60 + this.rand() * 30, gS = 20 + this.rand() * 10, gT = goDir === 'straight' ? 0 : 10;
      sig.cycle = { C, gS, gT, ours: goDir === 'straight' ? [0, gS] : [gS, gS + gT], cross: gS + gT };
      sig.t = this.rand() * C;
      sig.ext = 0;
      // where the opposite track passes the junction: oncoming trams stop there on red
      if (this.backRoute) {
        const x = this.route.at(d.cross), n = this.backRoute.nearestOnHeading(x.x, x.y, -x.hx, -x.hy);
        const rule = n && n.d < 15 ? n.s : undefined;
        if (d.goDir !== undefined) {
          if ((d.backCross === undefined) !== (rule === undefined) || (rule !== undefined && Math.abs(d.backCross - rule) > 1)) wayDiff(d, 'backCross', d.backCross?.toFixed(1) ?? 'none', rule?.toFixed(1) ?? 'none');
        } else sig.backCross = rule;
        if (sig.backCross === undefined) delete sig.backCross;
      }
      return sig;
    }).sort((a, b) => a.s - b.s);
    this._initGauntlets();
    this._initDistantSignals();
    // the junctions' controllers (#33, src/lineJunctions.js): a signal of one shows its group of the junction's program,
    // from its own stream (the run's other draws as without them)
    this.junctions = null;
    if (this.data.junctions) {
      const J = new LineJunctions(this.data.junctions, this.signals, this.route, this.backRoute, rng((this.opts.seed ?? 12345) ^ 0x3303), this.data.placementSignals);
      this.junctions = J;
      const lone = this.signals.filter((s) => !s.jn && !s.gauntlet).length, backs = J.bound.filter((s) => s.jn.back).length;
      console.log(`junctions: ${J.bound.length} signals on ${J.ctl.size} controllers (${backs} with the oncoming trams' group), ${lone} on their own cycles${J.missing.length ? ` (${J.missing.length} heads of no junction: ${J.missing.slice(0, 4).join(', ')})` : ''}`);
    }
  }

  // A signal never stands along a platform: it moves to the platform head, just past where the tram front stops; if the
  // crossing follows too closely for that, it hangs from the wire past the crossing (tools/placement.py platform_rule,
  // the same). No signal moves the stop point (#694): one hung before its stop's sign is listed (signalsBeforeSign).
  // `dry`: decide only, for the comparison with the build's placement.
  _platformRule(d, dry = false) {
    if (d.placed) return d; // (a stop line the maintainer placed stands there, #1068)
    for (const st of this.stops) {
      const target = st.target;
      const a = (st.p0 ?? target - 30) - 1, b = target + 2;
      if (d.s > a && d.s < b) {
        // (only while the platform head is still before the junction's near edge)
        if (b < (d.edge ?? d.cross) - 1) d.s = b;
        else {
          // (the crossing right after the platform: its stop point, 3 m before the signal, is where the
          // front stops for the passengers, or the crossing's edge if that comes first; hung 12-15 m
          // back over the platform it made trams stop short of the platform end at red, Kublov)
          d.hang = true; d.head = st;
          d.s = Math.max(d.s, Math.min(target, d.farEdge ?? d.edge ?? d.cross) + 3); // (farEdge: kept short of it, Nádraží Modřany)
          if (d.s - 3 < target && !dry) this.signalsBeforeSign.push(this._beforeSign(st, d));
        }
      }
    }
    return d;
  }

  // A signal hung with its stop line before its stop's sign: listed, the stop point stays at the sign (before #694 it
  // moved to 3 m before the signal: 7.6 m short of the maintainer's sign at Čechův most, where per the maintainer no tram signal
  // stands after the stop, only at the bridge junction; the signals' placement is #406's)
  _beforeSign(st, d) {
    const by = st.target - d.s;
    return { s: d.s, stop: st.name, by, info: `sig@${Math.round(d.s0 ?? d.s)} hung at ${d.s.toFixed(1)}, ${by.toFixed(1)} m before ${st.name}'s sign` };
  }

  // Where the build's placement and the rules here disagree: ["sig@s0: what"], by the signals' input position s0.
  _placementDiffs(built, own) {
    const key = (d) => Math.round((d.s0 ?? d.s) * 10), mine = new Map(own.map((d) => [key(d), d])), out = [];
    for (const b of built) {
      const o = mine.get(key(b)), at = `sig@${Math.round(b.s0 ?? b.s)}`;
      mine.delete(key(b));
      if (!o) { out.push(`${at}: only the build's`); continue; }
      if (Math.abs(o.s - b.s) > 0.15) out.push(`${at}: at ${b.s.toFixed(1)}, the game's at ${o.s.toFixed(1)}`);
      if (!!o.hang !== !!b.hang || o.head?.name !== b.head?.name) out.push(`${at}: hung ${!!b.hang} at ${b.head?.name ?? '-'}, the game's ${!!o.hang} at ${o.head?.name ?? '-'}`);
    }
    for (const o of mine.values()) out.push(`sig@${Math.round(o.s0 ?? o.s)}: only the game's`);
    return out;
  }

  // Interlaced track (gauntlet), e.g. Letenska under the building near Malostranske namesti:
  // both directions share ~65 m of track, so only one tram may be inside at a time. Signals at
  // both ends; the block is granted to one direction, returns to STOP behind the entering
  // tram, and the other direction only gets GO after the section is clear plus clearance time.
  _initGauntlets() {
    this.gauntlets = [];
    const back = this.backRoute;
    if (!back) return;
    const segs = [];
    let cur = null;
    for (let s = 0; s < this.route.length; s += 3) {
      const p = this.route.at(s);
      const n = back.nearestOnHeading(p.x, p.y, -p.hx, -p.hy);
      if (n && n.d < 1.8) {
        // Consecutive 3 m samples must follow the same reverse traversal; a jump at a
        // crossing or between legs of a loop must not join two conflict sections.
        if (!cur || n.s > cur[2] || cur[2] - n.s > 15) { cur = [s, s, n.s]; segs.push(cur); }
        else { cur[1] = s; cur[2] = n.s; }
      } else cur = null;
    }
    for (const [a, b] of segs) {
      if (b - a < 25) continue;
      const s0 = a - 6, s1 = b + 6; // conflict zone incl. car body overhang
      const pa = this.route.at(s0), pb = this.route.at(s1);
      const enter = back.nearestOnHeading(pb.x, pb.y, -pb.hx, -pb.hy);
      const exit = back.nearestOnHeading(pa.x, pa.y, -pa.hx, -pa.hy);
      if (!enter || !exit || enter.s >= exit.s) continue;
      const G = {
        s0, s1,
        b0: enter.s, // oncoming trams enter at our far end
        b1: exit.s,
        state: 'idle', timer: 0, entered: false, lastServed: 'theirs', grantedAt: 0,
        theirs: { requested: false, occupied: false },
      };
      // drop ordinary traffic-light signals that fall inside or just before the block
      this.signals = this.signals.filter((x) => !(x.s > s0 - 30 && x.s < s1));
      G.sig = { s: s0 - 4, cross: s0, goDir: 'straight', gauntlet: G, state: 'stop', timer: Infinity, preferred: false, show: { aspect: 'stop', goDir: 'straight' }, cars: [], spawn: 0 };
      this.signals.push(G.sig);
      // the opposite direction's signal, facing oncoming trams 4 m before they enter (G.their: what it shows)
      G.their = { aspect: 'stop', goDir: 'straight', call: 'off' };
      this.gauntlets.push(G);
    }
    this.signals.sort((a, b) => a.s - b.s);
    for (const sig of this.signals) sig.xroad = sig.gauntlet ? null : this._crossRoad(sig.cross);
  }

  // Where streets, footways and pedestrian crossings cross our route: { s, start, car } sorted by s
  // (the conflict points a signal protects): s where the centre line crosses, start where its near
  // edge does (half its width, longer at a slant). Not ways on a bridge or in a tunnel (other levels).
  _routeConflicts() {
    const R = this.route, out = [];
    for (const r of this.data.roads) {
      if (r.t) continue;
      // (a bridge way counts where it meets the track at its end, at street level: the road off
      // Palackého most enters the junction there; it was left out and the signal moved into the junction)
      const chain = r.b ? (r.way || r.p) : null, ends = chain && [chain[0], chain[chain.length - 1]];
      const P = r.p;
      for (let i = 1; i < P.length; i++) {
        const a = P[i - 1], b = P[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1e-9;
        const m = R.nearest((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        if (!m || m.d > L / 2 + 3) continue;
        for (let t = 0; t <= L; t += 1) {
          const x = a[0] + ((b[0] - a[0]) * t) / L, y = a[1] + ((b[1] - a[1]) * t) / L, n = R.nearest(x, y);
          if (!n || n.d > 1.2) continue;
          if (ends && Math.min(...ends.map((e) => Math.hypot(e[0] - x, e[1] - y))) > 25) break;
          const h = R.at(n.s);
          // (crossing at more than ~18°: streets meet the track at a slant where it curves through a
          // junction, Kobylisy; "more than 37°" missed most of that junction)
          const cos = Math.abs(((b[0] - a[0]) * h.hx + (b[1] - a[1]) * h.hy) / L);
          if (cos < 0.95) out.push({ s: n.s, start: n.s - (r.w || 3) / 2 / Math.max(0.3, Math.sqrt(1 - cos * cos)), car: !r.f && !!r.c });
          break;
        }
      }
    }
    // (not a crossing that starts inside our platform with no OSM crossing over the tracks there: a zebra
    // from the island platform across the road beside it, which the line data projected onto the track;
    // the signal at Palackého náměstí stopped the tram 15 m short of the platform end for one, the maintainer's
    // orthophoto reading 2026-10-24; also Jiráskovo nám., Strossmayerovo nám., Veletržní palác)
    const osmTram = (this.data.osmSignals?.tram || []).map((c) => R.nearest(c.x, c.y)).filter((n) => n && n.d < 4).map((n) => n.s);
    const inPlatform = (s) => this.data.osmSignals && this.stops?.some((st) => st.p0 !== undefined && s > st.p0 + 2 && s < st.p1 - 0.5) && !osmTram.some((t) => Math.abs(t - s) < 5);
    for (const s of this.data.crossings) if (!inPlatform(s)) out.push({ s, start: s - 2, car: false });
    // signalled crossings over the tram track from OSM (data/lineN.signals.json, .claude/tools/osm_signals.py)
    for (const c of this.data.osmSignals?.tram || []) { const n = R.nearest(c.x, c.y); if (n && n.d < 4) out.push({ s: n.s, start: n.s - 2.5, car: false }); }
    return out.sort((a, b) => a.s - b.s);
  }

  // Where each signal stands (maintainer, 2026-10-24: one after the junction at Kobylisy, some in the
  // middle of nowhere, some far before their junction). The conflicts come in clusters (gaps under
  // 20 m: a wide junction has 18 m between its streets' centre lines): a junction. A signal standing after a street junction (car crossings within 45 m before
  // it) that has no signal of its own belongs to it; if the junction has one, it is the junction's
  // far-side pedestrian crossing and is dropped (Kobylisy s 20819 stood after the junction, matched to
  // the zebra beyond it); else to the cluster around its crossing point. It stands 4 m before the
  // cluster's first conflict's near edge (the stop line), forward or back (the platform rule in _initSignals may
  // still move or hang it). No conflict within 30 m (a cycle path or footway we do not have): an
  // on-demand crossing (d.demand), resting on GO for the tram.
  _placeSignals(list) {
    const C = this._routeConflicts(), GAP = 20, JUNCTION_GAP = 30;
    const edge = (lo, hi) => Math.min(...C.slice(lo, hi + 1).map((c) => c.start)); // the cluster's near edge
    const clusterOf = (k) => { let lo = k, hi = k; while (lo > 0 && C[lo].s - C[lo - 1].s < GAP) lo--; while (hi < C.length - 1 && C[hi + 1].s - C[hi].s < GAP) hi++; return [lo, hi]; };
    // (the last conflict of the junction a head lets the tram into: on while the next lies within JUNCTION_GAP m,
    // Balabenka's 24 and 29 m, #1068; tools/placement.py junction_end)
    const junctionEnd = (hi) => { while (hi < C.length - 1 && C[hi + 1].s - C[hi].s < JUNCTION_GAP) hi++; return C[hi].s; };
    const out = list.map((d) => ({ ...d }));
    const moved = [], ends = new Map(), plats = new Set(); // (the junction's end each signal guards; those along a platform)
    for (const d of out) {
      const s0 = d.s;
      d.s0 = s0; // (its input position: a stable id for the annotations, docs/architecture.md §10.4)
      // (the first conflict ahead of the signal, within 40 m: the crossing point can lie between two
      // clusters, Palackého náměstí s 12435 is 15 m after one and 12 m before the next, and the nearest
      // one was the far side of the junction)
      // (from the platform end for a signal standing along a platform: Přístaviště's stood 72 m before
      // the crossing that follows the platform, matched to nothing and ran on demand mid-platform)
      const plat = this.stops?.find((st) => d.s > (st.p0 ?? st.target - 30) - 1 && d.s < st.target + 2);
      const from = plat ? Math.max(d.s, plat.target) : d.s;
      if (plat) plats.add(d);
      let k = C.findIndex((c) => c.s > from - 3), best = k < 0 ? Infinity : C[k].s - from;
      if (best > 40) {
        k = -1; best = Infinity;
        C.forEach((c, i) => { const e = Math.abs(c.s - d.cross); if (e < best) { best = e; k = i; } });
        if (best > 30) k = -1;
      }
      // (OSM's head on the tram's track, or the one the maintainer placed: it stands where it is mapped, #1068)
      if (d.own) { d.edge = d.s + 4; if (k >= 0) ends.set(d, junctionEnd(clusterOf(k)[1])); continue; }
      if (k < 0) { d.demand = true; moved.push(`${Math.round(s0)} on demand`); continue; }
      const [lo, hi] = clusterOf(k);
      // matched to a pedestrian crossing (no street in its cluster) right after a street junction (its
      // last street crossing within 25 m before the signal) that has no signal of its own: the junction's
      const ownStreet = C.slice(lo, hi + 1).some((c) => c.car);
      const behind = C.filter((c) => c.car && c.s < d.s && c.s > d.s - 25);
      if (!ownStreet && behind.length) {
        const [blo, bhi] = clusterOf(C.indexOf(behind[behind.length - 1]));
        const first = edge(blo, bhi);
        if (!list.some((o) => o !== d && o.s > first - 30 && o.s < first)) {
          ends.set(d, junctionEnd(bhi));
          d.s = first - 4; d.edge = first; d.cross = C.slice(blo).find((c) => c.car).s;
          moved.push(`${Math.round(s0)}→${Math.round(d.s)} (it stood after its junction)`);
          continue;
        }
        // the junction has its signal: this one is for the junction's far-side pedestrian crossing, which
        // belongs to the same controller; no tram signal of its own after the junction (Kobylisy s 20819)
        d.drop = true;
        moved.push(`${Math.round(s0)} dropped (a far-side crossing of the junction before it)`);
        continue;
      }
      d.edge = edge(lo, hi);
      ends.set(d, junctionEnd(hi));
      // (never past the crossing it was made for: there the conflicts missed its own junction and the
      // next one took it; line 23 s 283 went to 307, 18 m past its junction at 288, onto the stop point
      // of the next signal, which stayed red: a red pass on a GO). Not for a signal along a platform:
      // there the data's crossing is often a road-only one inside the platform and the platform end
      // decides (Palackého náměstí, Přístaviště above).
      if (!plat && d.cross !== undefined && d.edge > d.cross + 5 && d.cross > d.s) {
        moved.push(`${Math.round(s0)} kept (the first conflict at ${Math.round(d.edge)} lies past its own crossing ${Math.round(d.cross)})`);
        d.edge = d.cross; continue;
      }
      const want = d.edge - 4;
      // (forward by 25 m at most: the OSM signal is usually near its stop line; a conflict missing in our
      // data must not move it far into a junction)
      if (want > d.s + 25) { moved.push(`${Math.round(s0)} kept (its junction edge ${Math.round(want - d.s)} m on)`); d.farEdge = d.edge; d.edge = d.s + 4; continue; }
      if (Math.abs(want - d.s) > 1) { d.s = want; moved.push(`${Math.round(s0)}→${Math.round(d.s)}`); }
    }
    // a junction is entered once: a signal whose stop line lies before the last conflict of the junction the signal
    // before it lets the tram into stands inside it, where there is none, in any direction: the junction's controller
    // covers it as a whole (maintainer, #732, #1068). A platform's signal stays, for the platform rule
    let prev = null;
    for (const d of out.filter((x) => !x.drop).sort((a, b) => a.s - b.s)) {
      if (!ends.has(d)) continue;
      if (prev && !plats.has(d) && !d.keep && prev.s < d.s && d.s < ends.get(prev)) {
        d.drop = true;
        moved.push(`${Math.round(d.s0)} dropped (inside the junction entered at ${Math.round(prev.s)})`);
        continue;
      }
      prev = d;
    }
    // two signals at one stop line are one: a tram cannot obey two heads there (one GO, one red); the
    // one whose crossing comes first stays, but a stop line the maintainer placed
    const live = out.filter((d) => !d.drop).sort((a, b) => a.s - b.s);
    for (let i = 1; i < live.length; i++) {
      const a = live[i - 1], b = live[i];
      if (b.s - a.s >= 8 || a.drop) continue;
      let later = (b.cross ?? b.s) >= (a.cross ?? a.s) ? b : a;
      if (later.placed) later = later === b ? a : b;
      later.drop = true;
      moved.push(`${Math.round(later.s0)} dropped (at the stop line of ${Math.round((later === b ? a : b).s0)})`);
    }
    console.log(`signals placed: ${moved.join(', ')}`);
    this.signalMoves = moved;
    return out;
  }

  // The street crossing the route at a signalled junction (for cross traffic), as a polyline
  // through the crossing point, or null where the signal only protects a pedestrian crossing.
  _crossRoad(sCross) {
    const P = this.route.at(sCross), h = this.route.heading(sCross, 6);
    const side = (p) => h.hx * (p[1] - P.y) - h.hy * (p[0] - P.x);
    let best = null;
    for (const r of this.data.roads) {
      if (!r.c || r.w < 5 || r.b || r.f) continue;
      for (let i = 1; i < r.p.length; i++) {
        const a = r.p[i - 1], b = r.p[i];
        if (Math.min(Math.hypot(a[0] - P.x, a[1] - P.y), Math.hypot(b[0] - P.x, b[1] - P.y)) > 80) continue;
        const fa = side(a), fb = side(b);
        if (fa * fb >= 0) continue;
        const t = fa / (fa - fb), x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t;
        const along = Math.abs((x - P.x) * h.hx + (y - P.y) * h.hy);
        const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        const cos = Math.abs(((b[0] - a[0]) * h.hx + (b[1] - a[1]) * h.hy) / l);
        if (along > 15 || cos > 0.8) continue;
        if (!best || along < best.along) best = { r, i, x, y, along };
      }
    }
    if (!best) return null;
    // polyline 45 m either side of the crossing point; OSM often splits the street right at
    // the junction, so it continues into the connecting way that carries straight on
    const { r, i } = best, X0 = [best.x, best.y];
    const walk = (pts) => {
      const out = [];
      let acc = 0, prev = X0, used = new Set([r]);
      while (acc < 45) {
        for (const q of pts) { acc += Math.hypot(q[0] - prev[0], q[1] - prev[1]); out.push(q); prev = q; if (acc >= 45) break; }
        if (acc >= 45 || out.length < 1) break;
        const end = out[out.length - 1], before = out.length > 1 ? out[out.length - 2] : X0;
        const dx = end[0] - before[0], dy = end[1] - before[1], dl = Math.hypot(dx, dy) || 1;
        let next = null;
        for (const o of this.data.roads) {
          if (used.has(o) || o.f || o.p.length < 2) continue;
          for (const [first, rest] of [[o.p[0], o.p.slice(1)], [o.p[o.p.length - 1], o.p.slice(0, -1).reverse()]]) {
            if (Math.hypot(first[0] - end[0], first[1] - end[1]) > 1 || !rest.length) continue;
            const ex = rest[0][0] - end[0], ey = rest[0][1] - end[1], el = Math.hypot(ex, ey) || 1;
            if ((dx * ex + dy * ey) / (dl * el) > 0.7) { next = { o, rest }; break; }
          }
          if (next) break;
        }
        if (!next) break;
        used.add(next.o);
        pts = next.rest;
      }
      return out;
    };
    const back = walk(r.p.slice(0, i).reverse()), fwd = walk(r.p.slice(i));
    if (back.length < 1 || fwd.length < 1) return null;
    const line = [...back.reverse(), X0, ...fwd];
    const cum = [0];
    for (let k = 1; k < line.length; k++) cum.push(cum[k - 1] + Math.hypot(line[k][0] - line[k - 1][0], line[k][1] - line[k - 1][1]));
    const at = (s) => {
      s = Math.max(0, Math.min(cum[cum.length - 1], s));
      let k = 1;
      while (k < cum.length - 1 && cum[k] < s) k++;
      const a = line[k - 1], b = line[k], seg = cum[k] - cum[k - 1] || 1e-9, u = (s - cum[k - 1]) / seg;
      return { x: a[0] + (b[0] - a[0]) * u, y: a[1] + (b[1] - a[1]) * u, hx: (b[0] - a[0]) / seg, hy: (b[1] - a[1]) / seg };
    };
    const sX = cum[back.length], length = cum[cum.length - 1];
    if (sX < 15 || length - sX < 15) return null; // too short to show traffic queueing
    return { at, length, sX, w: r.w, oneway: r.o || 0 };
  }

  _updateGauntlets(dt) {
    const tram = this.tram;
    for (const G of this.gauntlets) {
      const overlaps = (front, len = tram.length) => front > G.s0 && front - len < G.s1;
      const approaching = (front) => front <= G.s0 && G.s0 - front < 150;
      const occOurs = overlaps(tram.s) || this.aiTrams.some((t) => overlaps(t.s, t.length));
      const reqOurs = approaching(tram.s) || this.aiTrams.some((t) => approaching(t.s));
      const { requested: reqTheirs, occupied: occTheirs } = G.theirs;
      G.reqOurs = reqOurs;
      if (G.state === 'idle') {
        if (occTheirs) G.state = 'theirs';
        else if (occOurs) G.state = 'ours';
        else if (reqOurs && (!reqTheirs || G.lastServed === 'theirs')) G.state = 'ours';
        else if (reqTheirs) G.state = 'theirs';
        G.entered = false;
        G.grantedAt = this.clock;
      } else if (G.state === 'ours') {
        if (occOurs) G.entered = true;
        const done = G.entered && !occOurs;
        const timeout = !G.entered && reqTheirs && this.clock - G.grantedAt > 45;
        if (done || timeout || (!reqOurs && !occOurs)) { G.state = 'clearing'; G.timer = 6; G.lastServed = 'ours'; }
      } else if (G.state === 'theirs') {
        if (occTheirs) G.entered = true;
        if ((G.entered && !occTheirs) || (!reqTheirs && !occTheirs)) { G.state = 'clearing'; G.timer = 6; G.lastServed = 'theirs'; }
      } else if (G.state === 'clearing') {
        G.timer -= dt;
        if (G.timer <= 0) G.state = 'idle';
      }
      // our signal shows GO only until our tram enters; then it returns to STOP behind it
      G.sig.state = G.state === 'ours' && !G.entered ? 'go' : 'stop';
      if (G.sig.state === 'stop' && G.sig.lastState !== 'stop') G.sig.stopSince = this.clock;
      G.sig.lastState = G.sig.state;
      const theirGo = G.state === 'theirs' && !G.entered;
      G.their = { aspect: theirGo ? 'go' : 'stop', goDir: 'straight', call: G.theirs.requested && !theirGo ? 'on' : 'off' };
      // head-on: we are inside while an oncoming tram is too
      if (overlaps(tram.s) && occTheirs && !G.crashed) {
        G.crashed = true;
        this._collision(t('msg.headOn'), 600);
      }
      if (!overlaps(tram.s)) G.crashed = false;
    }
  }

  // Distant signals (předvěst, yellow P plate) before main signals hidden behind a curve. A signal of the city's lists
  // has the build's (sig.distant: its s, or null; tools/city_placement.py signal_ways, #1057); the rule here places the
  // others' and runs beside the build's (wayDiffs).
  _initDistantSignals() {
    this.distants = [];
    const rule = new Map();
    let lastS = -1e9;
    for (const sig of this.signals) {
      let minR = Infinity;
      // (at the nearest metre, not radiusAt's 5 m grid: a grid from the route's start samples a curve ending at the
      // look's edge apart from the build's, which reads from its walk's start; tools/city_placement.py radius_on)
      for (let s = sig.s - 140; s < sig.s - 20; s += 10) minR = Math.min(minR, this.route._radius(s));
      const ds = sig.s - 120;
      if (minR > 110 || ds < 30 || ds - lastS < 60) continue;
      if (this.signals.some((o) => o !== sig && o.s > ds - 20 && o.s < sig.s)) continue;
      rule.set(sig, ds);
      lastS = sig.s;
    }
    for (const sig of this.signals) {
      const r = rule.get(sig) ?? null, built = sig.goDir !== undefined && sig.distant !== undefined;
      if (built && ((sig.distant === null) !== (r === null) || (r !== null && Math.abs(sig.distant - r) > 1))) {
        this.wayDiffs.push(`s ${sig.s.toFixed(0)}: distant ${sig.distant?.toFixed(1) ?? 'none'} (build), ${r?.toFixed(1) ?? 'none'} (rule)`);
      }
      const ds = built ? sig.distant : r;
      if (ds !== null) this.distants.push({ s: ds, main: sig }); // (it shows its main signal's GO or STOP)
    }
    if (this.wayDiffs.length) console.log(`signals' ways: the build and the game differ at ${this.wayDiffs.join('; ')}`);
  }

  // The speed switch (truth.json `speed-switches`, by its OSM node's lat, lon) whose node lies within 15 m of the facing
  // switch at s, or null. R07 lies 9 m from line 9's switch (DI's and OSM's node differ), R09 on it.
  _speedSwitchAt(s) {
    const list = this.opts.signFacts?.speedSwitches || [], origin = this.data.frame?.origin;
    if (!list.length || !origin) return null;
    const p = this.route.at(s), [lat, lon] = toLatLon(p.x, p.y, origin);
    const m = (e) => Math.hypot((e.lat - lat) * 111320, (e.lon - lon) * 111320 * Math.cos(lat * Math.PI / 180));
    return list.find((e) => m(e) < 15) || null;
  }

  // the facing switches: where each one's overhead contact is, its position (sw.pos; sw.shown, what its indicator
  // shows) and whether it is worked by radio. A speed switch's (truth.json `speed-switches`) elements are drawn by
  // src/gameView.js at R01's distances. Where the city's lists give them (data.citySwitches: data/city.placement.json
  // `switches`, tools/city_placement.py, #1057; src/cityLists.js), each switch the build has at its fork (within 1 m)
  // takes its contact, indicator and speed switch with its elements' places (sw.at); the rules here place the others,
  // and run beside the build's: every place where they differ by more than 1 m is logged (switchDiffs).
  _initSwitches() {
    // contacts of closely following switches keep their order and at least 4 m between them
    const list = this.track.switches;
    const place = (sigs) => {
      const out = [];
      list.forEach((d, k) => {
        let c = this._contactPos(d.s, sigs);
        const prev = out[k - 1];
        if (k > 0 && c < prev + 4 && d.s - list[k - 1].s < 40) c = Math.min(prev + 4, d.s - PANTO_FROM_FRONT - 1);
        out.push(c);
      });
      return out;
    };
    const contacts = place(this.signals);
    const city = this.data.citySwitches;
    // (the rule beside the build's reads the signals the build knows: a line signal the city has none of (src/cityLists.js
    // `lineOnly`) is no standing zone of the city's. Line 9's at Kotlářka, s 23459, the city's zebra head on line 7's leg
    // only since #1234 (the maintainer: no head for the straight track), moved the rule's contact 4.6 m before the build's)
    const only = new Set((this.data.cityLists?.signals.lineOnly || []).map((x) => x.i));
    const ruled = city && only.size ? place(this.signals.filter((g) => !only.has(g.i))) : contacts;
    const built = list.map((d) => (city ? city.find((b) => Math.abs(b.s - d.s) < 1) ?? null : null));
    this.switchDiffs = [];
    if (city) {
      list.forEach((d, k) => {
        const b = built[k], own = this._speedSwitchAt(d.s);
        if (!b) { this.switchDiffs.push(`s ${d.s.toFixed(0)}: no switch of the city's`); return; }
        if (b.contact !== null && Math.abs(b.contact - ruled[k]) > 1) this.switchDiffs.push(`s ${d.s.toFixed(0)}: contact ${b.contact.toFixed(1)} (build), ${ruled[k].toFixed(1)} (rule)`);
        if ((b.speed?.number ?? null) !== (own?.number ?? null)) this.switchDiffs.push(`s ${d.s.toFixed(0)}: speed switch ${b.speed?.number ?? 'none'} (build), ${own?.number ?? 'none'} (rule)`);
        const [rt] = junctionTurns(this.route, [{ s: d.s }]), bt = b.turn ?? null;
        if ((bt === null) !== (rt === undefined) || (bt && (bt.side !== rt.side || bt.to === null || Math.abs(bt.to - rt.s1) > 2))) {   // (the rule's end is found in steps of 2 m: src/indicators.js)
          this.switchDiffs.push(`s ${d.s.toFixed(0)}: turn ${bt ? `${bt.side} to ${bt.to?.toFixed(0)}` : 'none'} (build), ${rt ? `${rt.side} to ${rt.s1.toFixed(0)}` : 'none'} (rule)`);
        }
      });
      if (this.switchDiffs.length) console.log(`switches: the build and the game differ at ${this.switchDiffs.join('; ')}`);
    }
    const gr = this.route.graphRoute;
    this.switches = list.map((d, k) => {
      const required = d.routeDiverging ? 'diverging' : 'straight';
      const divSide = d.routeDiverging ? d.routeSide : (d.routeSide === 'left' ? 'right' : 'left');
      const b = built[k];
      const speedSwitch = b ? (b.speed ? { number: b.speed.number, straight: b.speed.straight, diverging: b.speed.diverging } : null) : this._speedSwitchAt(d.s);
      const pos = this.rand() < 0.5 ? 'straight' : 'diverging';
      const sw = {
        ...d, required, divSide, speedSwitch, pos,
        contact: b?.contact ?? contacts[k], passedContact: false, passed: false,
      };
      // (the build's places of its signs: src/gameView.js; null where the build has none, the rule's there)
      if (b) Object.defineProperty(sw, 'at', { value: { indicator: b.indicator, plate: b.speed?.plate ?? null, call: b.speed?.call ?? null, entry: b.speed?.entry ?? null } });
      // (the build's turn at it, src/indicators.js junctionTurns; not enumerable: the switches are logged)
      if (b && b.turn !== undefined) Object.defineProperty(sw, 'turn', { value: b.turn, enumerable: false });
      // on the graph (#32): its position is the graph's switch's, which a route request sets (`pos` = asks for that
      // leg: refused while a tram stands over it). The pieces after the first are the other forks of one crossover
      // (within 3 m): the route's legs asked of them with it.
      if (gr && d.pieces) {
        const first = gr.pieces[d.pieces[0]], gsw = first.facing, alt = gsw.legs.find((z) => z !== first.leg);
        const other = required === 'straight' ? 'diverging' : 'straight';
        Object.defineProperty(sw, 'pos', {
          enumerable: true,
          get: () => (gsw.set === first.leg ? required : other),
          set: (v) => {
            gsw.request(v === required ? first.leg : alt);
            for (const i of d.pieces.slice(1)) gr.pieces[i].facing.request(gr.pieces[i].leg);
          },
        });
        Object.defineProperty(sw, 'graph', { value: gsw }); // (the graph's switch; not enumerable: the switches are logged)
        sw.pos = pos;
      }
      // Every facing switch is worked by an overhead contact: the driver passes under it with
      // current (turn) or coasting (straight), also right after a stop, at a signal or on a
      // gradient. Radio (IRC) control is only used where the data marks a switch as such.
      // Trailing switches are not in the data at all: the tram simply trails through them.
      sw.auto = !!d.irc || !!this.opts.autoSwitch;
      if (sw.auto && this.opts.autoIrc) sw.pos = required;
      // a speed switch (src/speedSwitch.js): its receiver at the number plate, the circuits from the entry signal; `sel`
      // the way the selector was set for it, `reg` the leg it was registered for, `call` the way its call signal shows
      if (speedSwitch) {
        Object.assign(sw, { plateAt: sw.at?.plate ?? d.s - PLATE_BACK, entryAt: sw.at?.entry ?? d.s - ENTRY_BACK,
          sel: null, registered: false, reg: null, call: null, callUntil: 0 });
      }
      this._showSwitch(sw);
      return sw;
    });
  }

  // each speed switch's stretches of the limits (src/edgeLimits.js `speedSwitches`: from TIP m before its fork), which
  // _updateSwitches opens while the switch lies in the leg registered and the route takes it
  _bindSpeedSwitches() {
    const list = this.limits.speedSwitches || [];
    for (const sw of this.switches) {
      if (!sw.speedSwitch) continue;
      Object.defineProperty(sw, 'fast', { value: list.filter((q) => Math.abs(q.a - (sw.s - 4)) < 3), enumerable: false });
    }
  }

  // The front passes a speed switch's receiver: registered the way the selector (or the onboard computer) gives, the
  // switch thrown that way and locked by radio, the call signal lit (src/speedSwitch.js); nothing without a way set
  _register(sw) {
    sw.registered = true;
    const dir = this.opts.autoIrc ? (sw.required === 'straight' ? 'straight' : sw.divSide) : sw.sel;
    const leg = legOf(dir, sw.divSide);
    if (!leg) return;
    sw.reg = leg;
    sw.pos = leg;
    this._showSwitch(sw);
    sw.call = dir;
    sw.callUntil = this.clock + CALL_TIME;
    this.audio.emit('switch.radio');
  }

  // Overhead contact position: ~22 m before the switch, but never where a tram stands with
  // its pantograph at a stop or a signal (it could not pass under it coasting from rest);
  // there it is moved back before the standing area, as on the real network. `sigs`: the signals whose stop lines count.
  _contactPos(sSwitch, sigs = this.signals) {
    const P = PANTO_FROM_FRONT, zones = [];
    // (the line's stops, and on the city's lists every stop point the route passes, served or not: the contact hangs
    // in the wire for every tram stopping there; tools/city_placement.py passed_points)
    for (const t of [...this.stops.map((st) => st.target), ...(this.data.cityStopPoints || [])]) zones.push([t - 20 - P - 3, t + 12 - P + 2]);
    for (const g of sigs) zones.push([g.s - 3 - 18 - P, g.s - P + 1]);
    let c = sSwitch - 22;
    for (let k = 0; k < 3; k++) {
      const z = zones.find(([a, b]) => c > a && c < b);
      if (!z) break;
      if (sSwitch - (z[1] + 4) >= 10) c = z[1] + 4;          // room after the standing area
      else if (sSwitch - (z[0] - 2) <= 75) c = z[0] - 2;     // otherwise just before it
      else break;
    }
    return c;
  }

  // IRC direction buttons: set the next radio-controlled switch within 80 m
  irc(dir) {
    // a speed switch's receiver ahead within reach: the selector is set for it (src/speedSwitch.js)
    const sp = this.switches.find((w) => w.speedSwitch && !w.registered && w.plateAt - this.tram.s > 0 && w.plateAt - this.tram.s < SELECT_REACH);
    if (sp) { sp.sel = dir; this.ircLast = dir; return; }
    // each press goes to the next radio switch ahead that the driver has not set yet
    const inRange = this.switches.filter((w) => w.auto && !w.passed && !w.locked && w.s - this.tram.s > 2 && w.s - this.tram.s < 80);
    const sw = inRange.find((w) => !w.ircSet) || inRange[inRange.length - 1];
    if (!sw) {
      const locked = this.switches.some((w) => w.auto && !w.passed && w.locked);
      this.audio.emit('warning');
      this.msg(t(locked ? 'msg.ircLocked' : 'msg.ircNone'), 'warn', 2.5);
      return;
    }
    sw.ircSet = true;
    let pos = null;
    if (dir === 'straight') pos = 'straight';
    else if (dir === sw.divSide) pos = 'diverging';
    if (!pos) { this.audio.emit('warning'); this.msg(t('msg.ircNoBranch', { dir: t(`dirShort.${dir}`) }), 'warn'); return; }
    sw.pos = pos;
    this._showSwitch(sw);
    this.audio.emit('switch.radio');
    this.ircLast = dir;
  }

  // Track signs (#364): D 1/2's speed and gradient signs where the build puts them along every route (data/city.limits.json
  // `signs`, tools/edge_limits.py, #1056; src/edgeLimits.js signsAlong), from the posted speeds, the trackwork, the curves
  // under 25 m and the listed dangerous gradients; and a diagnostic board where a limit
  // comes from a curve alone. signPlan: where the rule wants each sign; diagSigns: the diagnostic boards' { s, v, movable }.
  // src/gameView.js mounts them (moved off a platform, or to a span) and lists each with where it stands (signBoards).
  _initSigns() {
    const route = this.route, sp = route.speedInfo, top = Math.round(T3.vMax * 3.6);
    const posted = sp?.osm || [], pstep = sp?.step ?? 5;
    const plan = signsAlong(this.data.cityLimits.signs, route.graphRoute.pieces, { top });
    this.signPlan = plan;
    // Diagnostic boards: a curve's limit with no real sign (R 25 m and more; kept for diagnosis until a more stable
    // release, maintainer, 2026-11-08). Where the limit lies under both the posted
    // speed and the restrictions for 25 m or more: the lowest at the start, 12 m before it, and the speed after it.
    // They show only with the debug overlay (F8, src/debugOverlay.js; #389): in the
    // old design they read as real signs, three to one against those. None within 20 m of a real sign, which stands there
    // (src/gameView.js, where they are mounted).
    this.diagSigns = [];
    const lim = this.limits, step = lim.step, vals = lim.values;
    const postedAt = (s) => Math.min(posted[Math.floor(s / pstep)] || 50, top);
    const curveBin = (i) => vals[i] < Math.min(postedAt(i * step), lim.restriction(i * step + step / 2));
    const near = (s) => plan.some((g) => g.kind === 'smallRadius' && Math.abs(g.s - s) < 40);
    let last = -1e9;
    for (let i = 1; i < vals.length; i++) {
      if (!curveBin(i) || curveBin(i - 1)) continue;
      let k = i, low = vals[i];
      while (k < vals.length && curveBin(k)) low = Math.min(low, vals[k++]);
      if ((k - i) * step < 25 || near(i * step)) { i = k; continue; }
      for (const [s, v] of [[i * step - 12, low], [k * step, vals[Math.min(k, vals.length - 1)]]]) {
        if (s - last < 35 || s < 20) continue;
        last = s;
        this.diagSigns.push({ s, v, movable: v > low ? 'after' : true });
      }
      i = k;
    }
  }

  // what the switch's indicator shows: the way it is set (dir), steady (off: the blink's dark half while it is locked)
  _showSwitch(sw) {
    sw.shown = { dir: sw.pos === 'straight' ? 'straight' : sw.divSide, off: false, number: null };
  }

  _initObstacles() {
    this.obstacles = [];
    const p = { off: 0, normal: 0.28, many: 0.6 }[this.opts.obstacles] ?? 0.28;
    if (!p) return;
    for (let i = this.opts.startStop; i < this.stops.length - 1; i++) {
      const a = this.stops[i].target + 40, b = this.stops[i + 1].target - 60;
      if (b - a < 80 || this.rand() > p) continue;
      const s = a + this.rand() * (b - a);
      if (this.switches.some((w) => Math.abs(w.s - s) < 30) || this.signals.some((g) => Math.abs(g.cross - s) < 40)) continue;
      const type = this.rand() < 0.5 ? 'parked' : 'pedestrian';
      // (its look, one of eight, drawn here as when its model was made here; turn: its heading against the track's)
      const ob = { type, model: Math.floor(this.rand() * 8), s, lat: type === 'parked' ? -1.5 : -6, turn: 0, state: 'idle', timer: 0, rung: false, speed: 1.3 };
      // a parked car's type (#250): its half length and width, numbered past the traffic's ids and the signal scenes'
      if (type === 'parked') { ob.carType = carTypeOf(0x50000000 + i); ob.half = ob.carType.length / 2; ob.halfW = ob.carType.width / 2; }
      this.obstacles.push(ob);
    }
    // jaywalkers at some unsignalised pedestrian crossings, none on the road under a bridge (the build's answer:
    // tools/network.py over_bridge. Asked here, the ground under the span was past the window at Start, #823)
    const under = new Set(this.data.network?.overBridgeCrossings);
    this.data.crossings.forEach((s, k) => {
      if (s < this.stops[this.opts.startStop].target + 50 || this.rand() > p * 0.15) return;
      if (under.has(k)) return;
      const model = Math.floor(this.rand() * 8);
      this.obstacles.push({ type: 'pedestrian', model, s, lat: this.rand() < 0.5 ? -6 : 6, turn: 0, state: 'idle', timer: 0, rung: false, speed: 1.3 });
    });
  }

  // Wheel/rail adhesion along the line. Rain lowers it everywhere; in autumn, crushed wet
  // leaves form short, very slippery patches (drawn as a dark leaf mash on and between the rails);
  // in snow, feet (and cars) pack snow and ice into the rails where they cross the track (the
  // pedestrian crossings, ±4 m: ~5 % of line 17; road junctions would be the next to add).
  _initAdhesion() {
    this.muBase = ADHESION[this.weather] ?? ADHESION.dry;
    this.patches = [];
    this.icy = this.weather === 'snow' ? this.data.crossings.map((s) => [s - 4, s + 4]) : [];
    this.leafSmears = []; // { s, lat, turn, size }: the mash's smears, drawn by src/gameView.js
    if (this.weather !== 'leaves') return;
    for (let s = 150 + this.rand() * 200; s < this.route.length - 50; s += 180 + this.rand() * 420) {
      const len = 15 + this.rand() * 45;
      this.patches.push([s, s + len]);
      // overlapping irregular smears, thickest in the middle of the patch
      for (let k = s; k < s + len; k += 1.6 + this.rand() * 1.4) {
        const turn = this.rand() * Math.PI * 2;
        const size = (1.4 + this.rand() * 1.4) * (0.6 + 0.4 * Math.sin(Math.PI * (k - s) / len));
        this.leafSmears.push({ s: k, lat: (this.rand() - 0.5) * 1.2, turn, size });
      }
    }
  }

  muAt(s) {
    let mu = this.muBase;
    if (this.weather === 'rain') mu += 0.02 * Math.sin(s / 37);
    for (const [a, b] of this.patches) if (s > a && s < b) return 0.06;
    for (const [a, b] of this.icy) if (s > a && s < b) return 0.08;
    return mu;
  }

  get atPlatform() {
    const st = this.stops[this.nextStop];
    return !!st && this._atStop(st);
  }

  // ------------------------------------------------------------------ helpers
  msg(text, kind = 'info', ttl = 4) {
    this.messages.push({ text, kind, ttl, t: 0 });
    if (this.messages.length > 5) this.messages.shift();
  }

  penalty(key, pts, text) {
    this.score -= pts;
    this.penalties[key] = (this.penalties[key] || 0) + pts;
    if (text) this.msg(`${text} (−${Math.round(pts)})`, 'bad', 5);
  }

  bonus(pts, text) {
    this.score += pts;
    if (text) this.msg(`${text} (+${pts})`, 'good', 3);
  }

  // what a rule of src/stopRules.js decided (null: nothing), scored and said
  scored(ev) {
    if (!ev) return;
    const a = ev.args?.dev !== undefined ? { ...ev.args, t: fmtDev(ev.args.dev) } : ev.args;
    if (ev.kind === 'bonus') this.bonus(ev.pts, t(ev.msg, a));
    else this.penalty(ev.key, ev.pts, t(ev.msg, a));
  }

  get currentLimit() { return this.limitUnder(this.limits); }

  // the lowest limit under the tram in `lim` (the game's limits, or the autopilot's milder ones, #242): the whole tram length
  // must respect a restriction (metre by metre, as the limits are: 5 m steps could step over a curve's lowest few metres, and
  // did so differently at each position of the tram)
  limitUnder(lim) {
    let v = 99;
    for (let s = this.tram.s - this.tram.length; s <= this.tram.s + 0.1; s += 1) v = Math.min(v, lim.at(s));
    return v;
  }

  // The most restrictive lower limit ahead: the one that needs braking soonest (a 10 km/h
  // curve shortly after a 40 km/h section matters more than the 40).
  nextLimitChange(lim = this.limits) {
    const cur = this.limitUnder(lim);
    let best = null, bestNeed = Infinity;
    for (let d = 1; d < 300; d += 1) {
      const v = lim.at(this.tram.s + d);
      if (v >= cur) continue;
      const need = Math.sqrt((v / 3.6) ** 2 + 2 * 0.7 * d); // speed allowed now to make it
      if (need < bestNeed) { bestNeed = need; best = { v, d }; }
    }
    // the points the front alone keeps (a stop's sign passed without stopping), until the front is at them
    for (const p of this.points) {
      const d = p.s - this.tram.s;
      if (d <= 0 || d >= 300 || p.v >= cur) continue;
      const need = Math.sqrt((p.v / 3.6) ** 2 + 2 * 0.7 * d);
      if (need < bestNeed) { bestNeed = need; best = { v: p.v, d, point: true }; }
    }
    return best;
  }

  get doorsClosed() { return this.doorState === 'closed'; }
  // how far the doors are open, 0..1 (the drawn doors follow it): those doorState works
  get doorOpenness() {
    const d = this.doorState;
    return d === 'open' ? 1 : d === 'closed' ? 0 : d === 'opening' ? 1 - this.doorTimer / DOOR_OPEN_TIME : this.doorTimer / DOOR_CLOSE_TIME;
  }
  // (Dveře I, #249) the first car's front door, by the driver (the cab's view of it, the switch iron), and the others, 0..1
  get frontDoorOpenness() { return this.frontAhead ? 1 : this.doorOpenness; }
  get otherDoorsOpenness() { return this.frontOnly ? 0 : this.doorOpenness; }

  // the doors the passengers may cross now (src/passengers/consist.js update), the tram standing at the stop (at): open: all (true),
  // none, or with the front door alone per car its doors; passable from DOOR_PASSABLE open (#942); opening: likewise the doors on
  // their way open and not yet passable (those alighting walk to the landing meanwhile)
  _paxDoors(at) {
    if (!at) return { open: false, opening: false };
    if (this.doorState === 'open' || (this.doorState === 'opening' && this.doorOpenness >= DOOR_PASSABLE)) return { open: this.frontOnly ? FRONT_ONLY : true, opening: false };
    return { open: this.frontAhead ? FRONT_ONLY : false, opening: this.doorState === 'opening' ? (this.frontOnly ? FRONT_ONLY : true) : false };
  }
  // (#942) the stop's exchange done as far as the doors are concerned: served, and the doorway clear (everyone boarding past the
  // leaves' line, everyone alighting past it outward; src/passengers/consist.js clear). The doors may close (the autopilot, the
  // ready lamp); those on the steps finish while they do. Before, once the last one was on the floor (st.waiting and st.alight 0)
  doorwayClear(st) {
    return !!st && st.served && (this.pax ? this.pax.clear(st.i) : st.waiting === 0 && st.alight === 0);
  }
  // may one on the platform pass car k's door `id` now (#942: a walker joins their door's queue then)
  _doorPassable(k, id) {
    const o = this._paxDoors(true).open;
    return o === true || !!(o && o[k]?.[id]);
  }

  // ------------------------------------------------------------------ input
  // Dveře II (D): all the doors: open them (with the front door alone open, the others), or close them
  toggleDoors() {
    if (this.finished) return;
    if (this.doorState === 'closed' || this.doorState === 'closing' || this.frontOnly) this._openDoors(false);
    else this._closeDoors();
  }

  // Dveře I (U): the first car's front door alone, by the driver (#249; in service it opens for the driver, as to work
  // a switch, or for someone running up from the front of the tram): open it, the others shut, or close it. With all of them open
  // it does nothing (Dveře II closes them). Those waiting for the tram walk to it and get on there, those to alight in the first car
  // leave through it (#249; src/passengers/consist.js onlyDoor); whether to use it is the player's choice, no points either way
  toggleFrontDoor() {
    if (this.finished) return;
    if (this.doorState === 'closed' || this.doorState === 'closing') this._openDoors(true);
    else if (this.frontOnly) this._closeDoors();
  }

  _openDoors(front) {
    if (Math.abs(this.tram.v) > 0.3) { this.audio.emit('warning'); this.msg(t('msg.noOpenMoving'), 'warn'); return; }
    // tell the driver why nothing happens when the doors open away from the platform (the front door alone opens for the driver too)
    const st = this.stops[this.nextStop];
    if (!front && st && !this._atStop(st)) {
      const d = st.target - this.tram.s;
      if (d > 0 && d < 200) this.msg(t('msg.notAtPlatform', { go: Math.round(st.zone[0] - this.tram.s), d: Math.round(d) }), 'warn', 5);
      else if (d >= 200) this.msg(t('msg.noPlatform'), 'warn');
    }
    // (from the front door alone to all of them: the others open, it stays open; one still opening goes on with them)
    this.frontAhead = !front && this.frontOnly && this.doorState === 'open';
    if (this.doorState !== 'opening') {
      this.doorState = 'opening';
      this.doorTimer = DOOR_OPEN_TIME;
    }
    this.pax.onlyDoor(front ? 'Front' : null, CAR_PITCH); // (the cars' middles as drawn, src/models.js placeConsist)
    if (front !== this.frontOnly) {
      this.frontOnly = front;
      // (those walking in to a door, or at one: to the one open, or with all open the nearest)
      for (const r of this.runners) {
        if (r.state !== 'walk' && r.state !== 'door') continue;
        const [car, door] = front ? [0, 'Front'] : this._nearestDoor(r.s);
        if (car !== r.car || door !== r.door) Object.assign(r, { car, door, state: 'walk' });
      }
    }
    this.audio.emit('door.open');
  }

  _closeDoors() {
    this.frontAhead = false;
    // (the front door alone shut: nobody goes to it any more; those at it wait there. frontOnly stays until the next opening, which
    // door is drawn closing and where those walking in go meanwhile)
    if (this.frontOnly) this.pax.onlyDoor(null);
    this.doorState = 'closing';
    this.doorTimer = DOOR_CLOSE_TIME;
    this.audio.emit('door.buzzer');
    this.audio.emit('door.close');
    // (those on the entry steps finish the climb; those at the doors not yet on them wait there and get on when the doors open
    // again, the lab's door predicate; they go home if the tram leaves, _finishStop. Closing on them costs 15 each, once a person;
    // #249)
    const st = this.stops[this.nextStop];
    if (st && st.arrived && st.waiting > 0 && this._atStop(st)) {
      const shut = this.pax.shutOn(st.i).filter((a) => !a.shutOn); // (#942: those not yet past the leaves' line)
      for (const a of shut) a.shutOn = true;
      if (shut.length) this.penalty('leftBehind', shut.length * 15, t('msg.closedOn', { n: shut.length }));
    }
  }

  ringBell() {
    this.audio.emit('bell');
    for (const ob of this.obstacles) {
      const d = ob.s - this.tram.s;
      if (d > 0 && d < 120) ob.rung = true;
    }
  }

  // The driver gets out with the switch iron (stavěcí klíč; C14; the code keeps the name crowbar): walks
  // from the cab door along the tram's right side to
  // the switch (1.6 m/s), throws it (2 s crouched over the points) and walks back; at least 9 s.
  // Out by the front door: shut, it opens by itself (alone, Dveře I), the driver sets off once it is open, and it shuts behind them
  // on the way back unless somebody waits at it (#249)
  crowbar() {
    if (this.action || this.ironWait) return;
    const sw = this.switches.find((w) => !w.passed && w.s - this.tram.s > 0 && w.s - this.tram.s < 40);
    if (!sw) { this.msg(t('msg.noSwitch'), 'warn'); return; }
    if (this.tram.v > 0.05) { this.msg(t('msg.stopFirst'), 'warn'); return; }
    if (this.frontDoorOpenness >= 1) { this._ironOut(sw, false); return; }
    const auto = this.doorState === 'closed' || this.doorState === 'closing';
    if (auto) this._openDoors(true);
    this.ironWait = { sw, auto }; // (out once the front door is open: _updateDoors)
  }

  _ironOut(sw, auto) {
    const door = this.tram.s - 1.5, walk = (sw.s - 0.6 - door) / 1.6, total = Math.max(9, 2 * walk + 2);
    // (driver: out of the cab while the action lasts, drawn by src/gameView.js)
    this.action = {
      label: t('msg.crowbar'), t: total, total, walk, door, at: sw.s - 0.6, driver: true,
      done: () => {
        sw.pos = sw.pos === 'straight' ? 'diverging' : 'straight';
        this._showSwitch(sw);
        this.audio.emit('switch.iron');
        this.msg(t('msg.switchManual', { dir: t(`dirShort.${sw.pos === 'straight' ? 'straight' : sw.divSide}`) }), 'info');
        // (back in: the front door opened for the driver shuts behind them, unless somebody waits at it to get on)
        const st = this.stops[this.nextStop], waiting = st?.arrived && this._atStop(st) && this.pax.outside(st.i).length > 0;
        if (auto && this.frontOnly && this.doorState === 'open' && !waiting) this._closeDoors();
      },
    };
  }

  // (#249: more people keep getting in as they come, so waiting for the departure time makes sense) People come to the stop while the tram stands there: as many in a headway as wait for a tram on
  // the mean (stop.come, by the time of day), the headway the timetable's (the trip before this one at this stop, else the one
  // after; 3 to 30 min). Their times a Poisson stream from the tram's arrival on, drawn from their own stream (comeRand)
  _comeTo(st) {
    const T = this.data.timetable, k = this.opts.tripIndex, i = st.i, a = T[k - 1]?.[i], b = T[k + 1]?.[i];
    const gap = a != null && this.trip[i] > a ? this.trip[i] - a : b != null && b > this.trip[i] ? b - this.trip[i] : 600;
    st.headway = Math.max(180, Math.min(1800, gap));
    st.comeRate = ((st.come ?? 0) * demandAt(this.clock)) / st.headway;
    st.nextCome = this.clock + this._comeGap(st);
  }

  _comeGap(st) { return st.comeRate > 0 ? -Math.log(1 - this.comeRand()) / st.comeRate : Infinity; }

  // a stop's platform along our track: [its back end, its front end] (the OSM platform, else from the crowd's 26 m behind the stop
  // point, or the set's length, to 2 m past it)
  platformEnds(st) {
    return st.p0 !== undefined && st.p1 - st.p0 >= 15 ? [st.p0, st.p1] : [st.target - Math.max(28, this.tram.length + 4), st.target + 2];
  }

  // where a door of our set is along the track: car k (0 the front one), the door's id in the saloon (src/passengers/consist.js)
  doorS(k, id) {
    const tr = this.tram, d = this.pax.cars[0].c.layout.doors.find((x) => x.id === id);
    return tr.s - (tr.length / tr.cars) * (k + 0.5) + (d?.x ?? 0);
  }

  // the door of our set nearest s along the track: [car, its id]
  _nearestDoor(s) {
    let car = 0, door = null, best = Infinity;
    for (let k = 0; k < this.tram.cars; k++) {
      for (const d of this.pax.cars[0].c.layout.doors) {
        const e = Math.abs(this.doorS(k, d.id) - s);
        if (e < best) { best = e; car = k; door = d.id; }
      }
    }
    return [car, door];
  }

  // one coming to the stop (_comeTo): in from the platform's back or front end, at a walk, to the door nearest that end (with the
  // front door alone open, to it), along the stop's walking lane (src/platformRules.js stopWalk: behind those waiting at the doors, where
  // those off walk too; #942, before along the edge through the first waiting row). With the doors passable they join its queue from
  // where they are, JOIN_D before it (_updateRunners). Each with a look of their own (look: src/people.js's person number; model: the
  // box figure's shirt), kept into the tram (the passenger core's boarder is `who` them, src/passengerView.js). (from: 'back' or
  // 'front' for the tests, tools/test_people.py; drawn the same)
  _spawnWalker(st, from = null) {
    const r = this.comeRand, [lo, hi] = this.platformEnds(st), u = r();
    const s = (from ? from === 'back' : u < 0.5) ? lo - 1 : hi + 1;
    const [car, door] = this.frontOnly ? [0, 'Front'] : this._nearestDoor(s);
    const look = (r() * 4294967296) >>> 0;
    this.runners.push({ walk: true, st, car, door, look, model: look % 10, s, lat: -(st.walk.lane - 0.2 + r() * 0.4), v: WALK_V[0] + r() * WALK_V[1],
      vRun: RUN_V[0] + r() * RUN_V[1], ran: false, target: this.doorS(car, door), state: 'walk' });
  }

  // those waiting at the stop when the tram comes (#249; the maintainer, 2026-11-29: "the people wanting to board come to the
  // doors as soon as the tram stops"; #945: as it rolls in, to where it will stand, `ahead` m on from where it is): each from where
  // they stand in its crowd (src/platformRules.js crowdPlaces, the places drawn) to the door that takes them least time (their walk
  // at the pace for its length, COME_PACE, plus DOOR_SERVE for each bound for it before them), the nearest of all first, so that a
  // door's queue is in the order they come to it; one bound for a car with no room left goes to the one with the most
  // (src/passengers/consist.js board's soft). Those over the crowd's places (CROWD_MAX) to the car with the most room, as before.
  // They are placed in their car's frame where it will stand (the track may bend between here and there), `ahead` m further
  // along it for now; while the car moves on, pax.shift brings them back by its way (_updateStops), so they stay where they stand
  _boardCrowd(st, ahead = 0) {
    const tr = this.tram, pitch = tr.length / tr.cars, places = crowdPlaces(st, Math.min(st.waiting, CROWD_MAX)), doors = [];
    for (let k = 0; k < tr.cars; k++) for (const d of this.pax.cars[0].c.layout.doors) doors.push({ k, id: d.id, s: this.doorS(k, d.id) + ahead, free: 0 });
    const order = this._pickDoors(places.map((p, j) => ({ p, j, along: p.along })), doors);
    // (in the car's frame: its middle between its bogies' pivots, its axis their chord, as the car is drawn, src/articulated.js)
    const frames = [];
    for (let k = 0; k < tr.cars; k++) {
      const mid = tr.s + ahead - pitch * (k + 0.5), a = this.route.at(mid + T3.bogies / 2), b = this.route.at(mid - T3.bogies / 2);
      const l = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      frames.push({ ox: (a.x + b.x) / 2, oy: (a.y + b.y) / 2, ux: (a.x - b.x) / l, uy: (a.y - b.y) / l });
    }
    for (const { p, j, d, walk } of order) {
      const f = frames[d.k], w = this.route.offset(p.along, p.lat), dx = w.x - f.ox, dy = w.y - f.oy;
      this.pax.board(1, st.i, { car: d.k, door: d.id, soft: true, x: dx * f.ux + dy * f.uy + ahead, z: dx * f.uy - dy * f.ux, spot: j, pitch, approach: comePace(walk) });
    }
    if (st.waiting > places.length) this.pax.board(st.waiting - places.length, st.i);
  }

  // each of people ({ along, ... }, along the track) their door of doors ({ s, free: 0 }): the one where they would be up soonest
  // (their walk at the pace for its length, or the door busy with those before them, whichever is later, then their own turn,
  // DOOR_SERVE), the nearest of all choosing first; returns them with d and walk, nearest first
  _pickDoors(people, doors) {
    const near = (q) => Math.min(...doors.map((d) => Math.abs(q.along - d.s)));
    const order = people.map((q, i) => ({ ...q, i, d: null, walk: near(q) })).sort((a, b) => a.walk - b.walk || a.i - b.i);
    for (const q of order) {
      let bc = Infinity;
      for (const d of doors) {
        const walk = Math.abs(q.along - d.s), c = Math.max(walk / comePace(walk), d.free) + DOOR_SERVE;
        if (c < bc) { bc = c; q.d = d; }
      }
      q.d.free = bc;
      q.walk = Math.abs(q.along - q.d.s);
    }
    return order.sort((a, b) => a.walk - b.walk || a.i - b.i);
  }

  // (#945) the tram stands elsewhere than the crowd set off for: those still on the platform pick their door again from where they
  // stand (along the set: each car's frame pitch m from the next, a straight platform; the same figures on), at the pace for the way left
  _rebindCrowd(st) {
    const tr = this.tram, pitch = tr.length / tr.cars, doors = [];
    for (let k = 0; k < tr.cars; k++) for (const d of this.pax.cars[0].c.layout.doors) doors.push({ k, id: d.id, s: d.x - pitch * k, free: 0 });
    const taken = this.pax.takeWaiting(st.i).map((p) => ({ ...p, along: p.x - pitch * p.car }));
    for (const { d, walk, car, x, z, spot, id } of this._pickDoors(taken, doors)) {
      this.pax.board(1, st.i, { car: d.k, door: d.id, soft: true, x: x + (car - d.k) * pitch, z, spot, pitch, approach: comePace(walk), from: id });
    }
  }

  // is anybody running for the tram at this stop whom the driver waits for (the autopilot keeps its doors open): until the tram is
  // ready to leave (st.readyAt) anybody running, then those who were running then; not those walking (maintainer, 2026-11-26),
  // nor those who set off running after it
  runnersFor(st) {
    return this.runners.some((r) => r.st === st && r.ran && (r.state === 'walk' || r.state === 'door') && (st.readyAt == null || r.waitedFor));
  }

  // those coming to the stop (#249): in at a walk; one who sees that a walk would not reach the door by the departure time (RUN_IF s
  // to spare; the tram past it, now) but a run would by RUN_HOPE s after it, runs, not a runner out of nowhere
  // (maintainer, 2026-11-26). The tram ready to leave (st.readyAt: its time come, nobody at the doors, the doors open), those running
  // then are waited for, WAITED_FOR points each who gets on (_finishStop; the player trades them off against running late). Those
  // the tram leaves walk on to where their door was and wait there, without a penalty (a driver is right to leave one who misses it)
  _updateRunners(dt) {
    const tr = this.tram, now = this.stops[this.nextStop];
    const here = now?.arrived && now.departClock === null && this._atStop(now);
    if (here) while (this.clock >= now.nextCome) { this._spawnWalker(now); now.nextCome += this._comeGap(now); }
    if (here && now.readyAt == null && this.clock >= now.sched && now.waiting === 0 && now.alight === 0 && this.doorState === 'open') {
      now.readyAt = this.clock;
      for (const r of this.runners) if (r.st === now && r.ran && (r.state === 'walk' || r.state === 'door')) r.waitedFor = true;
    }
    for (const r of this.runners) {
      if (r.state === 'walk' || r.state === 'left') {
        // (to their door, which stays with the tram while it is at the stop; one the tram left walks on to where it was)
        if (r.state === 'walk' && this._atStop(r.st)) r.target = this.doorS(r.car, r.door);
        const d = r.target - r.s;
        if (r.state === 'walk' && !r.ran && r.st === now && here) {
          const left = Math.max(0, r.st.sched - this.clock), far = Math.abs(d);
          if (far / r.v > left + RUN_IF && far / r.vRun <= left + RUN_HOPE) {
            r.ran = true;
            this.came.ran++;
            if (!(this.clock - (r.st.runMsgAt ?? -Infinity) < 5)) {
              r.st.runMsgAt = this.clock;
              this.msg(t('msg.runners', { n: this.runners.filter((x) => x.st === r.st && x.ran && x.state === 'walk').length }), 'info');
            }
          }
        }
        const step = (r.ran && r.state === 'walk' ? r.vRun : r.v) * dt;
        r.s += Math.sign(d) * Math.min(Math.abs(d), step);
        // (#942: near their door with it passable they join from where they are; else on to it, and wait there for the doors)
        if (r.state === 'walk' && here && r.st === now && Math.abs(d) <= JOIN_D && this._doorPassable(r.car, r.door)) r.state = 'join';
        else if (Math.abs(d) <= step && r.state === 'walk') r.state = 'door';
      }
      if (r.state === 'door' || r.state === 'walk' || r.state === 'join') {
        if ((r.state === 'door' || r.state === 'join') && this._doorPassable(r.car, r.door) && this._atStop(r.st) && tr.v < 0.05) { // (at their door they join its queue)
          r.st.waiting++;
          // (where they stand, in their car's frame: x along it from its middle, z right of it; at their own pace, a runner at their run)
          const mid = tr.s - (tr.length / tr.cars) * (r.car + 0.5);
          this.pax.board(1, r.st.i, { car: r.car, door: r.door, who: r, x: r.s - mid, z: -r.lat, approach: r.ran ? r.vRun : r.v });
          r.state = 'aboard';
          this.came.aboard++;
          (r.st.came ||= [0, 0])[0]++;
          if (r.waitedFor) { this.came.waited++; r.st.waited = (r.st.waited || 0) + 1; }
        } else if (tr.s > r.st.zone[1] + 2 || (tr.v > 0.5 && this.doorState === 'closed')) { // (the tram leaves)
          r.state = 'left';
          this.came.left++;
          (r.st.came ||= [0, 0])[1]++;
        }
      }
    }
    // aboard, or left far behind: gone
    this.runners = this.runners.filter((r) => !(r.state === 'aboard' || (r.state === 'left' && tr.s - r.s > 150)));
  }


  // ------------------------------------------------------------------ update
  update(dt, input) {
    if (this.paused || this.finished) return;
    const tram = this.tram;
    const prevS = tram.s;
    this.clock += dt;

    // dead-man pedal
    let deadmanTrip = false;
    if (this.opts.deadman) {
      const needs = tram.v > 0.5 || tram.notch > 0;
      if (input.deadman || !needs) this.deadmanTimer = 0;
      else {
        this.deadmanTimer += dt;
        if (this.deadmanTimer > 0.2 && Math.floor(this.deadmanTimer * 4) !== Math.floor((this.deadmanTimer - dt) * 4)) this.audio.emit('warning');
        if (this.deadmanTimer > 2.0) deadmanTrip = true;
      }
      if (deadmanTrip && !this.deadmanTripped) { this.deadmanTripped = true; this.penalty('deadman', 50, t('msg.deadman')); }
      if (!deadmanTrip) this.deadmanTripped = false;
    }
    this.deadmanWarn = this.deadmanTimer > 0.2;

    // actions outside the cab and collisions hold the tram
    if (this.action) {
      this.action.t -= dt;
      tram.forcedStop = true;
      if (this.action.t <= 0) { const a = this.action; this.action = null; a.done(); }
    } else if (this.holdTimer > 0) {
      this.holdTimer -= dt;
      tram.forcedStop = true;
    } else tram.forcedStop = false;

    // the wire at the pantograph, with the other trams on our feed (src/electric.js); the heaters on the line, and the
    // switch button's resistor while its current flows (≈100 A: 600 V over RV ≈3.5 Ω and the dampers, § 8.1)
    if (this.feeding) tram.supply = this.feeding.supply(tram.panto, this.otherTrams);
    tram.loadW = ([0, 3000, 10000][this.climate.saloon] * tram.cars + [0, 0, 2000, 4000][this.climate.cab]) * (input.cutout ? 0 : 1);
    tram.buttonA = input.switchBtn && tram.eq.buttonLive ? tram.voltage / 5.5 : 0;

    const mid = tram.s - tram.length / 2;
    tram.update(dt, {
      deadmanTrip,
      grade: this.profile.grade(mid),
      radius: this.route.radiusAt(tram.s - 4),
      mu: (s) => this.muAt(s), // (each axle its own rail, #265)
      weather: this.weather,
      sandKey: !!input.sand,
      doorsOpen: this.doorState !== 'closed', // (the door relay keeps the line contactor out; no brake from it)
    });

    this._updateDoors(dt);
    this._updateStops(dt);
    this._updateRunners(dt);
    this.input = input;
    this._updateClimate(dt);
    this._updateSwitches(prevS);
    this._updateSignals(dt, prevS);
    this._updateObstacles(dt);
    this._updateRules(dt);

    for (const m of this.messages) m.t += dt;
    this.messages = this.messages.filter((m) => m.t < m.ttl);
  }

  _atStop(st) {
    return this.tram.s >= st.zone[0] && this.tram.s <= st.zone[1];
  }

  // Where the tram front may stand to serve a stop. The stop point is the sign for every set (D 1/2 § 27.6;
  // #694: the OSM platform is the boarding area; a longer set's rear stands wherever it can and its doors along the platform board). With the OSM
  // platform known, the zone keeps the whole set alongside it where it fits (rear at most 3 m short of its start, front
  // at most 4 m past its end), so on a long platform a second tram can stop behind the first one, and it always reaches
  // 2.5 m before and 3 m past the sign. Otherwise 20 m behind to 12 m past the stop sign.
  _stopZone(st) {
    st.zone = stopZone(st, this.tram.length); // (src/stopRules.js, #1184)
  }

  _updateDoors(dt) {
    if (this.doorState === 'opening' || this.doorState === 'closing') {
      this.doorTimer -= dt;
      if (this.doorTimer <= 0) { this.doorState = this.doorState === 'opening' ? 'open' : 'closed'; this.frontAhead = false; }
    }
    // (the driver with the switch iron waiting for the front door: out once it is open; it shut again, or the tram moving: not)
    const w = this.ironWait;
    if (w && !this.action) {
      if (this.frontDoorOpenness >= 1) { this.ironWait = null; this._ironOut(w.sw, w.auto); }
      else if (this.doorState === 'closing' || this.doorState === 'closed' || Math.abs(this.tram.v) > 0.05) this.ironWait = null;
    }
    if (this.doorState !== 'closed' && Math.abs(this.tram.v) > 0.4) {
      if (!this.doorsMovingFlag) { this.doorsMovingFlag = true; this.penalty('doors', 100, t('msg.doorsMoving')); }
    } else if (Math.abs(this.tram.v) < 0.1) this.doorsMovingFlag = false;
  }

  _updateStops(dt) {
    const tram = this.tram;
    const st = this.stops[this.nextStop];
    const at = !!st && this._atStop(st) && Math.abs(tram.v) < 0.05;
    // the passengers (#249): through the doors only while they are open with the tram standing at the stop (one on the steps
    // finishes the way); inside, the freed seats taken also while it drives. A crossing is the head of the entry steps in, their
    // foot out: the counts change there, and the autopilot waits for the last one (with Dveře I, the front door's alone)
    const doors = this._paxDoors(at);
    for (const x of this.pax.update(dt, doors.open, doors.opening)) {
      this.score += 1;
      if (x.dir === 'in') this.stops[x.tag].waiting--;
      else if (st?.alight > 0) st.alight--;
    }
    tram.passengers = this.pax.aboard;
    if (!st) return;
    this.audio.announcements?.approach(st.i, st.target - tram.s, at);

    // (#249 step 4: the stop near, those to alight there get up and go to their doors' doorway places, so that they are out first
    // when the doors open; arrival takes the same ones: src/passengers/consist.js ready)
    if (!st.readySet && !st.arrived && st.alightFrac > 0 && st.target - tram.s < READY_DIST && tram.v > 0.5) {
      st.readySet = true;
      this.pax.ready(Math.round((this.pax.aboard - this.pax.toAlight) * st.alightFrac));
    }
    // (#945) the boarders on the platform stay where they stand while the set moves on (placed in their car's frame: _boardCrowd);
    // the stop's crowd sets off for the doors as the tram rolls in slowly enough, to where its front will have stopped
    if (this._paxS != null && tram.s !== this._paxS) this.pax.shift(tram.s - this._paxS);
    this._paxS = tram.s;
    this.pax.lead(st.crowdBound && !st.arrived ? Math.max(0, st.crowdFor - tram.s) : 0); // (they make for the doors' places at the stop point)
    if (!st.crowdBound && !st.done && st.waiting > 0 && Math.abs(tram.v) <= COME_V && tram.s >= st.target - COME_NEAR && tram.s <= st.zone[1]) {
      st.crowdBound = true;
      this.pax.waitDepth(st.walk.wait); // (they wait beside the doors as deep as the platform allows: src/platformRules.js stopWalk)
      this.pax.hold(true); // (to the places beside the doors, not onto the steps, until the alighters are set on arrival)
      // (where its front will stand: the sign, or 2 m behind a tram standing in the way, as the autopilot stops, src/autopilot.js TRAM_GAP)
      let front = Math.min(st.zone[1], st.target);
      for (const ai of this.aiTrams) if (Math.abs(ai.v) < 0.3 && ai.s - ai.length - 2 > tram.s && ai.s - ai.length - 2 < front) front = ai.s - ai.length - 2;
      st.crowdFor = Math.max(tram.s, front);
      this._boardCrowd(st, st.crowdFor - tram.s);
    }
    if (at && !st.arrived) {
      this.audio.announcements?.preload(st.i + 1);
      st.arrived = true;
      st.arriveClock = this.clock;
      this._comeTo(st);
      this.scored(arrived(tram.s - st.target));
    }
    // on arrival the share of those aboard to alight here, the nearest to the doors (the maintainer's rule, #249), with any who could
    // not get off at the stop before; the waiting queue at the doors
    if (st.arrived && !st.alightSet) {
      st.alightSet = true;
      const carry = this.pax.toAlight;
      st.alight = carry + this.pax.alight(Math.round((this.pax.aboard - carry) * st.alightFrac));
      if (!st.crowdBound) { // (the tram came in faster than COME_V: the crowd sets off now)
        st.crowdBound = true;
        this.pax.waitDepth(st.walk.wait);
        this._boardCrowd(st);
      } else if (Math.abs(tram.s - st.crowdFor) >= REBIND_D) this._rebindCrowd(st);
      st.boarders = st.waiting; // (how many waited when the tram came: the stop crowd's places, src/gameView.js)
      this.pax.hold(false);
    }
    // the exchange through the open doors is the passengers' own (src/passengers/consist.js); with the set full and everybody
    // off, those left wait for the next tram
    if (at && this.doorState === 'open') {
      st.served = true;
      if (st.alight === 0 && st.waiting > 0 && this.pax.full) {
        const n = this.pax.leaveFull(st.i);
        if (n) { this.msg(t('msg.full', { n }), 'warn', 5); st.leftFull = (st.leftFull || 0) + n; st.waiting -= n; }
      }
    }
    // last passengers of the old line are out: the route boxes and the HUD show the new line
    if (st.lineChange && st.arrived && st.alightSet && st.alight === 0 && this.line !== st.lineChange) this._changeLine(st.lineChange);
    // departure detection
    if (st.served && st.departClock === null && tram.v > 0.3) { st.departClock = this.clock; this.junctions?.ready('us'); }

    // (past the zone it is passed: a tram standing in the metre after it was neither at the stop nor past
    // it, and stood for good, the autopilot aiming at a stop point behind it: #241's checks)
    const passed = tram.s > st.zone[1];
    const last = this.nextStop === this.stops.length - 1;
    if (last && st.served && st.alight === 0 && this.doorState === 'open') {
      this._finishStop(st);
      this._end();
      return;
    }
    if (passed && !last) {
      if (!st.arrived) this.audio.announcements?.preload(st.i + 1);
      this._finishStop(st);
      this.nextStop++;
    }
  }

  _finishStop(st) {
    st.done = true;
    // (#249: whoever still waits for this tram stays on the platform; the counts and places checked once a stop)
    const needed = neededStop(st); // (src/stopRules.js)
    this.pax.hold(false);
    if (st.alightSet || st.crowdBound) {
      // (one who walked or ran in and was still at the doors: back on the platform, where their door was, the same figure)
      const back = [];
      st.waiting -= this.pax.abandon(st.i, back);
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
    if (!st.served) {
      if (!needed) {
        this.log.push({ name: st.name, skipped: true });
        return;
      }
      this.scored(missed(st.name));
      this.log.push({ name: st.name, missed: true });
      return;
    }
    if (st.alight > 0) this.penalty('leftBehind', st.alight * 10, t('msg.cantAlight', { n: st.alight }));
    if (st.waited) this.bonus(WAITED_FOR * st.waited, t('msg.waitedFor', { n: st.waited })); // (#249: _updateRunners)
    const dep = st.departClock ?? this.clock;
    const dev = dep - st.sched;
    st.dev = dev;
    this.log.push({ name: st.name, dev });
    const last = st.i === this.stops.length - 1;
    if (last) return;
    this.scored(departed(dev));
  }

  _updateSwitches(prevS) {
    const tram = this.tram;
    const blinkOff = Math.floor(this.clock * 2.5) % 2 === 1;
    for (const sw of this.switches) {
      // the indicator blinks while the switch is locked under/for the approaching tram
      if (Math.abs(sw.s - tram.s) < 250) {
        sw.locked = (sw.auto ? tram.s > sw.s - 8 : tram.panto > sw.contact) && tram.s - tram.length < sw.s + 2;
        sw.shown = { dir: sw.pos === 'straight' ? 'straight' : sw.divSide, off: sw.locked && blinkOff };
      }
      if (sw.speedSwitch) this._speedSwitchStep(sw, prevS, blinkOff);
      // (on the graph the tram took the leg the switch lies in, or stood at its tip where that is not the route's: #32. A
      // switch already passed still takes the reset when the place stands at its tip: the record's s lies a few cm before
      // the graph's node, and at a creep the front passed it a step before the place reached the node, marked it passed
      // with nothing wrong, and the tram stood blocked at the tip for good, the autopilot asking 3-4 m/s: line 22 s 16337,
      // node 1375, seed 6 in autumn on the second pack, #733)
      const blocked = tram.place && tram.place.blocked !== null && sw.pieces?.includes(tram.place.blocked);
      if (sw.passed && !blocked) continue;
      if (!sw.passed && !sw.passedContact && prevS - PANTO_FROM_FRONT < sw.contact && tram.panto >= sw.contact) {
        sw.passedContact = true;
        // (one registered at its receiver is locked by radio: the contact throws it no more)
        if (!sw.auto && !sw.reg) {
          sw.pos = this.contactCurrent() ? 'diverging' : 'straight';
          this._showSwitch(sw);
          this.audio.emit('switch.contact');
        }
      }
      if ((prevS < sw.s && tram.s >= sw.s) || blocked) {
        sw.passed = true;
        if (tram.place && sw.pieces ? blocked : sw.pos !== sw.required) {
          tram.s = sw.s - 0.3;
          tram.v = 0;
          tram.force = 0;
          this.holdTimer = 6;
          this.clock += 30;
          sw.pos = sw.required;
          this._showSwitch(sw);
          this.audio.emit('crash');
          this.penalty('switch', 150, t('msg.wrongSwitch'));
        }
      }
    }
  }

  // A speed switch each step (src/speedSwitch.js): registered as the front passes its receiver; its limit's stretches
  // open while it lies in the leg registered, the route's; its switch signal dark outside the circuits, in them the way
  // it lies and the number of the leg registered (sw.shown.number)
  _speedSwitchStep(sw, prevS, blinkOff) {
    const tram = this.tram;
    if (!sw.registered && prevS < sw.plateAt && tram.s >= sw.plateAt) this._register(sw);
    const open = sw.reg !== null && sw.pos === sw.reg;
    for (const q of sw.fast || []) q.open = open && sw.reg === sw.required;
    const v = open ? shownNumber(sw.speedSwitch[sw.reg], tram.eq.mode === 'arcade') : null;
    const inCircuit = tram.s >= sw.entryAt && tram.s - tram.length < sw.s + (sw.frog ?? FROG);
    const locked = inCircuit && tram.s > sw.s - 8;
    sw.shown = switchSignal(inCircuit, sw.pos === 'straight' ? 'straight' : sw.divSide, locked || open, blinkOff, v);
  }

  // Does current flow through the pantograph as it passes an overhead contact? Traction power
  // (the classic way), the "Výhybka" button, or the heating (seat heaters / cab heater) unless
  // the driver holds the heating cut-out button, as the T3 manual tells drivers in winter.
  heatingDraws() { const c = this.climate; return c.saloon > 0 || c.cab >= 2; }
  contactCurrent() {
    const inp = this.input || {};
    // (the button works only with drive off and the accelerator at 1–30: M1's rest contact and ZR9, § 8.2)
    return this.tram.drawing || (!!inp.switchBtn && this.tram.eq.buttonLive) || (this.heatingDraws() && !inp.cutout);
  }

  setHeating(which) {
    const c = this.climate;
    if (which === 'saloon') c.saloon = (c.saloon + 1) % 3;
    if (which === 'cab') c.cab = (c.cab + 1) % 4;
    if (which === 'flap') c.flap = !c.flap;
    this.audio.emit('heating');
    const key = { saloon: `msg.heatSaloon${c.saloon}`, cab: `msg.heatCab${c.cab}`, flap: c.flap ? 'msg.flapOpen' : 'msg.flapClosed' }[which];
    this.msg(t(key), 'info', 2.5);
  }

  // Indoor temperature of the saloon (per car; the set is heated alike from the first car) and
  // of the cab: heaters, waste heat of the resistors through the flap, passengers' body heat,
  // losses through the body and much larger ones while the doors are open.
  _updateClimate(dt) {
    const c = this.climate, tram = this.tram, cars = tram.cars;
    if (this.opts.toutAt) c.tout = this.opts.toutAt(this.clock);
    const seat = [0, 3000, 10000][c.saloon] * cars;
    const el = tram.electric || 0, v = Math.abs(tram.v);
    const waste = c.flap ? 0.35 * Math.max(0, -el) + 0.5 * Math.max(0, el) * Math.max(0, 1 - v / 9) : 0;
    const people = tram.passengers * 90;
    const open = this.doorState !== 'closed' ? 2500 * cars : 0;
    const windows = c.tin > 21 ? 1200 * cars : 0; // passengers open the sliding windows
    const loss = (450 * cars + windows + open) * (c.tin - c.tout);
    c.tin += ((seat + waste + people - loss) / (2.0e6 * cars)) * dt;
    const kal = [0, 0, 2000, 4000][c.cab];
    const mix = c.cab >= 1 ? 120 : 30; // the fan also stirs in saloon air
    c.tcab += ((kal - 60 * (c.tcab - c.tout) - mix * (c.tcab - c.tin)) / 1.5e5) * dt;
    // passengers mind the cold below ~12 °C, and heat the driver caused (heating or the flap
    // on a warm day): above 27 °C and more than 4 K over the outside temperature
    if (tram.passengers > 0) {
      const bad = Math.max(0, 12 - c.tin) + Math.max(0, c.tin - Math.max(27, c.tout + 4));
      if (bad > 0) {
        const pts = bad * 0.04 * dt * (0.5 + tram.passengers / 60);
        this.score -= pts;
        this.penalties.climate = (this.penalties.climate || 0) + pts;
        c.warned -= dt;
        if (c.warned <= 0) { c.warned = 90; this.msg(t(c.tin < 12 ? 'msg.cold' : 'msg.hot', { t: Math.round(c.tin) }), 'warn', 5); }
      }
    }
  }

  // the next overhead contact ahead (a contact can lie before the previous switch)
  nextContact() {
    return this.switches.find((w) => !w.auto && !w.passedContact && w.contact > this.tram.panto - 1);
  }

  nextSwitch() {
    return this.switches.find((w) => !w.passed && w.s > this.tram.s - 1);
  }

  _updateSignals(dt, prevS) {
    const tram = this.tram;
    this._updateGauntlets(dt);
    if (this.junctions) {
      this.junctions.step(dt);
      // (our pantographs over the contacts; at the stop before a junction we are ready at our departure, or late, once
      // the passengers are off and on)
      this.junctions.pass('us', tram.s, false, (s) => {
        const st = this.stops.find((x) => x.departClock === null && Math.abs(x.target - s) < 30);
        return st ? Math.max((st.sched ?? 0) - this.clock, EXCHANGE) : 0;   // (s from now)
      }, tram.cars);
    }
    for (const sig of this.signals) {
      if (sig.gauntlet) {
        let call = 'off';
        if (sig.gauntlet.reqOurs && sig.state === 'stop') call = sig.gauntlet.state === 'clearing' && Math.floor(this.clock * 3) % 2 ? 'off' : 'on';
        sig.show = { aspect: sig.state, goDir: 'straight', call };
        if (prevS < sig.s && tram.s >= sig.s && sig.state === 'stop' && this.clock - (sig.stopSince ?? -1e9) > 1.0) {
          this.penalty('signal', 300, t('msg.passedGauntlet'));
        }
        continue;
      }
      if (sig.jn) this._runJunction(sig, dt);
      else this._runController(sig, dt);
      const blink = sig.state === 'warn' && Math.floor(this.clock * 2) % 2 === 0;
      // call lamp: lit once the tram request is registered, blinking in the last 3 s before GO
      let call = 'off';
      if (sig.preferred && sig.state === 'stop') call = sig.timer < 3 && Math.floor(this.clock * 3) % 2 ? 'off' : 'on';
      sig.show = { aspect: sig.state, goDir: sig.goDir, blink, call };

      if (prevS < sig.s && tram.s >= sig.s && sig.state === 'stop' && this.clock - (sig.stopSince ?? -1e9) > 1.5) {
        this.penalty('signal', 200, t('msg.passedSignal'));
      }
      this._crossTraffic(sig, dt);
    }
  }

  // Junction controller (fixed cycle, see _initSignals) with tram priority: a tram detected 140 m
  // before the signal cuts the cross street's green short (after at least 8 s of it) and jumps to
  // our tram phase; a tram committed to the junction (dilemma zone: too close to stop when the GO
  // starts blinking) holds the phase up to 10 s more: ours, an AI tram ahead of us (sig.aheadCommitted)
  // or an oncoming one (sig.backCommitted; both set by traffic.js). Sets sig.state (our head: go / warn = last 3 s / stop), sig.timer (s to the
  // next change of our head) and sig.backState (the opposite direction, whose GO is the straight
  // phase but ends 3 s before it for clearance: go / warn = its last 3 s, blinking / stop).
  _runController(sig, dt) {
    const tram = this.tram, Y = sig.cycle, dist = sig.s - tram.s;
    const [a, b] = Y.ours;
    const inOurs = () => sig.t >= a && sig.t < b;
    const ourCall = dist > 0 && dist < 140;
    if ((ourCall || sig.aiRequest) && !inOurs()) {
      if (ourCall && !sig.preferred) sig.preferred = true; // (the call lamp: our tram's request)
      // cut the cross street's green short once it had its minimum: on to the tram phases (the
      // straight one first, so the opposite direction is never starved when our route turns:
      // that deadlocked the Letenská single track) through the cross street's amber and all-red
      // (D2: its cars see the lights now; the jump straight to 0 turned them from green to red)
      if (sig.t >= Y.cross + 8 && sig.t < Y.C - 6) sig.t = Y.C - 6;
    }
    if (dist < -tram.length) sig.preferred = false;
    // dilemma zone: hold GO for a tram committed to the junction
    // (committed: moving, and too close to stop comfortably before the stop point 3 m before the
    // signal, the autopilot's own test; "within 15 m + v²/1.6" held the phase 10 s for a slow tram still
    // 50 m out, and the hold was spent before it arrived, line 17 s 10251; standing: it can wait)
    const committed = dist > 0 && tram.v > 1 && dist - 3 < (tram.v * tram.v) / 1.8 + tram.v;
    // (each its own 10 s: our tram, an AI tram ahead of it, an oncoming one; holding for another tram
    // used a shared budget up, and ours then got a red it could not stop for, line 17 s 3158, 10251)
    const backWarn = sig.t >= Y.gS - 6 && sig.t < Y.gS - 3, endOurs = inOurs() && b - sig.t < 3.2;
    const holds = [['ext', endOurs && committed], ['extAhead', endOurs && sig.aheadCommitted], ['extBack', backWarn && sig.backCommitted]];
    const h = holds.find(([k, want]) => want && (sig[k] ?? 0) < PHASE_HOLD);
    // an on-demand crossing (sig.demand: no street or footway we know there) rests on GO for the trams
    // (before both directions' blinking) until someone asks to cross, about every two minutes; then
    // one cycle runs
    const rest = sig.demand && Y.gT === 0 && !sig.request && inOurs() && sig.t >= a + 1 && b - sig.t > 6.5;
    if (rest && this.rand() < dt / 120) sig.request = true;
    if (h) sig[h[0]] = (sig[h[0]] ?? 0) + dt;
    else if (!rest) sig.t += dt;
    if (sig.t >= Y.C) { sig.t -= Y.C; sig.ext = 0; sig.extAhead = 0; sig.extBack = 0; sig.request = false; }
    sig.aheadHoldLeft = PHASE_HOLD - (sig.extAhead ?? 0); // (what an AI tram ahead can still count on, src/traffic.js)
    const prev = sig.state;
    sig.state = inOurs() ? (b - sig.t > 3 ? 'go' : 'warn') : 'stop';
    if (sig.state === 'stop' && prev !== 'stop') sig.stopSince = this.clock;
    sig.timer = sig.state === 'go' ? b - 3 - sig.t : sig.state === 'warn' ? b - sig.t : (a - sig.t + Y.C) % Y.C;
    const back = sig.t < Y.gS - 6 ? 'go' : sig.t < Y.gS - 3 ? 'warn' : 'stop';
    if (back === 'stop' && sig.backState !== 'stop') sig.backStopSince = this.clock;
    sig.backState = back;
  }

  // A signal on its junction's controller (src/lineJunctions.js): its aspects and the fields _runController sets, from
  // the program; our tram committed to it (as there), an AI tram ahead (sig.aheadCommitted) or an oncoming one
  // (sig.backCommitted) holds its group.
  _runJunction(sig, dt) {
    const J = this.junctions, tram = this.tram, dist = sig.s - tram.s;
    const committed = dist > 0 && tram.v > 1 && dist - 3 < (tram.v * tram.v) / 1.8 + tram.v;
    if (committed || sig.aheadCommitted) J.hold(sig);
    if (dist > 0 && dist < STAND && tram.v < 0.1) J.stand(sig, 'us', dt);   // (by hand, when no call is lit)
    // (cars on our track between us and the stop line, at a light of this junction: one queue, its controller serves
    // them first, src/lineJunctions.js queue, #1190)
    J.queue(sig.jn.J, sig.jn.g, tram.s, sig.s, this.carsOnTrack);
    if (sig.backCommitted) J.hold(sig, true);
    const prev = sig.state;
    sig.state = J.tram(sig);
    if (sig.state === 'stop' && prev !== 'stop') sig.stopSince = this.clock;
    sig.timer = sig.state === 'warn' ? J.warnLeft(sig) : sig.state === 'stop' ? J.toGo(sig) : Infinity;
    sig.preferred = J.called(sig);
    sig.aheadHoldLeft = J.holdLeft(sig);
    const back = J.tram(sig, true);
    if (back === 'stop' && sig.backState !== 'stop') sig.backStopSince = this.clock;
    sig.backState = back;
  }

  _crossTraffic(sig, dt) {
    const tram = this.tram;
    const X = sig.xroad;
    if (!X) return; // pedestrian signal: no crossing street
    const near = Math.abs(sig.cross - tram.s) < 400;
    const tramOnCrossing = sig.cross > tram.s - tram.length - 1 && sig.cross < tram.s + 4;
    // drivers also see a tram about to enter, and give way to one standing in the junction past its
    // signal, whatever the lights show them (#268; a tram stopped
    // there behind a car, the cross street's green came, and its cars drove on, line 9 s 8852)
    const inJunction = sig.s <= tram.s && sig.cross > tram.s;
    const tramComing = tramOnCrossing || inJunction || (sig.cross > tram.s && sig.cross < tram.s + 6 + tram.v * 2.5 && tram.v > 0.1);
    if (near && sig.state === 'stop' && sig.timer > 5) {
      sig.spawn -= dt;
      if (sig.spawn <= 0 && sig.cars.length < 4) {
        sig.spawn = 3 + this.rand() * 4;
        const dir = X.oneway || (this.rand() < 0.5 ? 1 : -1);
        const start = dir > 0 ? 0 : X.length;
        // (its look and its type, #250, from the signal's own counter, not the run's stream, the type numbered past the
        // traffic's ids; drawn by src/gameView.js on the street's right side)
        if (!sig.cars.some((c) => c.dir === dir && Math.abs(c.s - start) < 9)) {
          const type = carTypeOf(0x40000000 + sig.seed);
          sig.cars.push({ s: start, dir, model: sig.seed++, v: 0, type, half: type.length / 2 });
        }
      }
    }
    for (const car of sig.cars) {
      // distance to the crossing point along the car's way (+ = still before it)
      const toX = (X.sX - car.s) * car.dir;
      // the cross street has red while the tram has GO (and 3 s of clearance before it);
      // cars wait at their stop line, and always give way to a tram on the crossing
      // (the cross street has green only in its own phase of the cycle)
      const red = sig.jn ? this.junctions.carAspect(sig, 'cross') !== 'green' : sig.t < sig.cycle.cross || sig.t > sig.cycle.C - 3;
      const waiting = toX > 3.5 && toX < 12 && (red || tramComing);
      // queue behind the car in front
      let gap = Infinity;
      for (const o of sig.cars) if (o !== car && o.dir === car.dir && (o.s - car.s) * car.dir > 0) gap = Math.min(gap, (o.s - car.s) * car.dir - o.half - car.half);
      const vt = waiting ? 0 : Math.min(9, Math.max(0, (gap - 3) * 0.9));
      car.v = vt > car.v ? Math.min(vt, car.v + dt * 2.5) : Math.max(vt, car.v - dt * 6);
      car.s += car.dir * car.v * dt;
      // a hit: the car inside the tram's body on the crossing (its front plus the car's half width), not
      // the 4 m ahead in which drivers see it coming (a car 4 m ahead counted, line 9 seed 7, #268); within its half
      // length and 0.1 m of the crossing point (2.3 m for every car before #250)
      const inBody = sig.cross > tram.s - tram.length - 1 && sig.cross < tram.s + 1;
      if (Math.abs(toX) < car.half + 0.1 && inBody && tram.v > 0.2 && !car.hit) {
        car.hit = true;
        this._collision(t('obj.crossingCar'));
      }
    }
    sig.cars = sig.cars.filter((c) => !(c.s < -1 || c.s > X.length + 1));
  }

  _updateObstacles(dt) {
    const tram = this.tram;
    for (const ob of this.obstacles) {
      if (ob.state === 'gone') continue;
      const d = ob.s - tram.s;
      if (ob.type === 'parked') {
        if (ob.state === 'idle' && d > 0 && d < 70 && tram.v < 0.1) { ob.state = 'waiting'; ob.timer = 10 + this.rand() * 14; }
        if (ob.state === 'waiting') {
          if (ob.rung && !ob.rungHandled) { ob.rungHandled = true; ob.timer = Math.min(ob.timer, 4); this.msg(t('msg.bellHeard'), 'info'); }
          ob.timer -= dt;
          if (ob.timer <= 0) ob.state = 'leaving';
        }
        if (ob.state === 'leaving') {
          // drives off forwards and steers out of the track to the right (no sideways sliding)
          ob.v = Math.min(8, (ob.v || 0) + 2 * dt);
          const ds = ob.v * dt, dl = Math.min(ds * 0.2, ob.lat + 4.5);
          ob.s += ds;
          ob.lat -= dl;
          ob.driven = (ob.driven || 0) + ds;
          ob.turn = ds > 0 ? -Math.atan2(dl, ds) : 0;
          if (ob.driven > 45) ob.state = 'gone';
        }
      } else {
        if (ob.state === 'idle' && d > 0 && d < 55 + tram.v * 2) {
          ob.state = 'walking';
          ob.dir = ob.lat < 0 ? 1 : -1;
        }
        if (ob.state === 'walking') {
          const sp = ob.rung ? 3.2 : ob.speed;
          // pedestrians pause in the middle when the tram is very close and slow
          ob.lat += ob.dir * sp * dt;
          ob.turn = ob.dir > 0 ? Math.PI / 2 : -Math.PI / 2;
          if (Math.abs(ob.lat) > 7) ob.state = 'gone';
        }
      }
      // collision with tram body (a parked car: from its rear to its front, its middle within 0.65 m and its half width of
      // the track centre, 1.55 m for the 1.8 m box car; a walker: where it is. Before #250 only a car's middle counted: the
      // tram ran 2.2 m into it without a collision)
      const hl = ob.half ?? 0, hw = ob.halfW !== undefined ? 0.65 + ob.halfW : 1.55;
      if (ob.state !== 'gone' && Math.abs(ob.lat) < hw && ob.s - hl <= tram.s + 0.2 && ob.s + hl >= tram.s - tram.length) {
        if (tram.v > 0.15 || ob.type === 'pedestrian') {
          ob.state = 'gone';
          this._collision(t(ob.type === 'parked' ? 'obj.parkedCar' : 'obj.pedestrian'), ob.type === 'pedestrian' ? 500 : 300);
        }
      }
    }
    // running into the rear of the tram ahead
    for (const ai of this.aiTrams) {
      const rear = ai.s - ai.length;
      if (!ai.hit && tram.s > rear - 0.3 && tram.s < ai.s) {
        ai.hit = true;
        tram.s = rear - 0.4;
        this._collision(t('obj.tramAhead', { line: ai.line ?? '?' }), 400);
      }
      if (tram.s < rear - 5) ai.hit = false;
    }
  }

  // where the current line goes (the destination card): the stop where the run changes its number,
  // else the last stop
  get destination() {
    const i = this.segments.findIndex((g) => g.line === this.line), next = this.segments[i + 1];
    return this.data.stops[next ? next.from : this.data.stops.length - 1].name;
  }

  _changeLine(line) {
    const old = this.line;
    this.line = line;
    // (the sand box is refilled at the terminus: data/truth.json t3-sand-refill)
    this.tram.sand = 1;
    this.msg(t('msg.lineChange', { a: old, b: line }), 'info', 8);
    this.onLineChange?.(line, old);
  }

  // gap from our front to the rear of the next tram ahead (m), or null
  // Keep the junction clear (#259): a tram whose front is still before a signal does not follow a tram
  // whose rear is between that signal and the junction's far side; it waits at the stop line (s − 3) until
  // the junction is clear. With trams queueing 2 m apart, one following into a junction stood across it
  // with a car crossing in front (line 9 seed 5: the traffic check jammed). The far side is taken as
  // symmetric about the crossing's centre. Returns the stop point, or null.
  keepClear(front, leaderRear) {
    for (const sig of this.signals) {
      if (sig.s < front + 0.5 || leaderRear < sig.s - 2) continue;
      const far = sig.cross + (sig.cross - (sig.edge ?? sig.s)) + 2;
      if (leaderRear < far) return sig.s - 3;
    }
    return null;
  }

  tramAheadGap() {
    let gap = null;
    for (const ai of this.aiTrams) {
      const d = ai.s - ai.length - this.tram.s;
      if (d > -1 && (gap === null || d < gap)) gap = d;
    }
    return gap;
  }

  _collision(what, pts = 300) {
    const tram = this.tram;
    this.audio.emit('crash');
    this.penalty('collision', pts, t('msg.collision', { what }));
    tram.v = 0;
    tram.force = 0;
    this.holdTimer = 8;
    this.clock += 60;
  }

  _updateRules(dt) {
    const tram = this.tram;
    const lim = this.currentLimit;
    this.overspeed = tram.kmh > lim + 3;
    if (this.overspeed) {
      const pts = (tram.kmh - lim) * 0.6 * dt;
      this.overspeedAcc += pts;
      this.score -= pts;
      this.penalties.speed = (this.penalties.speed || 0) + pts;
      if (!this.overspeedWarned) { this.overspeedWarned = true; this.msg(t('msg.speeding', { v: lim }), 'bad'); }
    } else if (tram.kmh < lim) this.overspeedWarned = false;
    // (src/speedRules.js derailRisk: a second on end over the curve's or the switch's margin)
    this.derailT = derailRisk(this.route, this.limits, tram.s, tram.length, tram.v) ? (this.derailT || 0) + dt : 0;
    if (this.derailT >= DERAIL.secs && !this.derailed) {
      this.derailed = true;
      this.audio.emit('crash');
      this.penalty('derail', 1000, t('msg.derailed'));
      this._end(true);
    }
    // a point limit is kept as the front passes it; over it, the penalty is the overspeed's above as if the limit held over
    // the set's own length (a point passes in a few frames)
    const was = this._frontWas ?? tram.s;
    for (const p of this.points) {
      if (!(was < p.s && tram.s >= p.s) || tram.kmh <= p.v + 3) continue;
      const pts = (tram.kmh - p.v) * 0.6 * (tram.length / Math.max(tram.v, 1));
      this.overspeedAcc += pts;
      this.score -= pts;
      this.penalties.speed = (this.penalties.speed || 0) + pts;
      this.msg(t('msg.speedingStop', { v: p.v, stop: p.stop }), 'bad');
    }
    this._frontWas = tram.s;

    // passenger comfort: harsh longitudinal acceleration, jerk and sideways (curve) acceleration
    this.latAcc = (tram.v * tram.v) / this.route.radiusAt(tram.s - 4);
    if (tram.passengers > 0) {
      const harsh = Math.max(0, Math.abs(tram.a) - 1.5) * 4 + Math.max(0, Math.abs(tram.jerk) - 2.2) * 0.6
        + Math.max(0, this.latAcc - 1.0) * 5;
      if (harsh > 0) {
        const pts = harsh * dt * (0.5 + tram.passengers / 60);
        this.comfortAcc += pts;
        this.score -= pts;
        this.penalties.comfort = (this.penalties.comfort || 0) + pts;
      }
      if (this.latAcc > 1.4 && !this.latWarned) { this.latWarned = true; this.msg(t('msg.lateral'), 'warn'); }
      if (this.latAcc < 0.8) this.latWarned = false;
    }
    if (tram.trackBrake && tram.v > 4 && !this.emergencyFlag) {
      this.emergencyFlag = true;
      if (tram.passengers > 20) this.msg(t('msg.emergencyPax'), 'warn');
    }
    if (Math.abs(tram.v) < 0.1) this.emergencyFlag = false;

    // rolling back on a gradient (released the brake before applying power)
    if (tram.v < -0.4 && !this.rollFlag) { this.rollFlag = true; this.penalty('rollback', 30, t('msg.rollback')); }
    if (tram.v >= 0) this.rollFlag = false;

    // locked wheels slide and grind flats into the tyres
    if (tram.slideTime > 1.2 && tram.v > 3 && !this.flatFlag) { this.flatFlag = true; this.penalty('flats', 40, t('msg.flats')); }
    if (!tram.slide) this.flatFlag = false;
    if (tram.slip && !this.slipWarned) { this.slipWarned = true; this.msg(t('msg.wheelspin'), 'warn'); }
    if (!tram.slip && !tram.slide) this.slipWarned = false;
  }

  _end(failed = false) {
    this.finished = true;
    this.failed = failed;
  }
}
