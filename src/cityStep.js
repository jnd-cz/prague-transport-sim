// SPDX-License-Identifier: AGPL-3.0-or-later
// The city ride's simulation step behind its boundary (#37 stage 2, docs/decisions/2026-12-20-simulation-worker.md):
// commands in, fixed steps, events out. src/cityDrive.js makes the ride's parts (our tram on the graph, its game, the
// junctions, the timetable's trams, the cars and walkers), hands them over here and draws; what a step changes changes
// here. Still on the page's thread: the page reads these objects to draw (stage 3 gives it a snapshot instead).
//
//   send(name, ...args)  a command, applied before the next step (`take`); the page has it applied at once, between two
//                        steps, which is the same step. The driver's hand: src/cabCommands.js; the rest: COMMANDS below
//   advance(dt)          a frame's elapsed time: the steps it owes, 1/60 s each, or a skipped wait's. Returns the s stepped
//   steps(list)          steps of these lengths (inspect mode); tick(h) one
//   drain()              the events since the last call, in order, none dropped: { type, ... }
//   stopAhead()          the stop ahead for the announcements, as the last step left it, once: one record used again
//                        (`ahead` below), or null
//   tape                 with `taping`: every command and change of the step's length with the step it came before, for
//                        `replay`; no ride the player drives keeps one
//
// The events: 'sound' { e, o }, 'voice' { call, args } (the announcements) and 'contactor' { edge } for src/audio.js;
// 'message' { text, kind, ttl, at }; 'look' { x, y } (what stands round the tram looked for again); 'route' { posts, track,
// turns } (the route made again: what of it is new); 'keep' { rec } (the ride's record, for the page's storage); 'trip' (a
// trip done), 'offer' { stop, choices, none } and 'offerOver' (the ways back to a run's route), 'end' (the run's end or a
// derailment); 'level' { name } (the traffic lowered); 'taken' { ok } ("Take a ride" taken over, #1450) and 'lesson'
// { prompt, state } ("First drive"'s prompt now, and how the lesson stands: src/lesson.js).
// No three.js, no document, no storage and no wall clock (tools/test_city_step.py): the page gives `parts` (the frame's
// timed parts, src/perf.js), `now` (a skipped wait's share of a frame) and `trafficClock` (a performance test's).
import { PANTO_FROM_FRONT } from './tram.js';
import { Autopilot } from './autopilot.js';
import { CAB } from './cabCommands.js';
import { RideGuide } from './rideGuide.js';
import { tripAt, runUrl } from './cityRun.js';
import { OFF_ROUTE } from './rideGame.js';
import { waitFor, goesOn, FAST, BUDGET } from './skipRules.js';
import { t } from './i18n.js';

export const STEP = 1 / 60;  // s: the simulation's step
const SAVE_EVERY = 10; // s of a ride between its records (and as the tram leaves each stop)
const OFF_LOOK = 12;   // a run's stops ahead looked at for the ways back to its route (#1261)
const OFF_NEAR = 300;  // m: the shortest way on is the earliest stop within this of the least detour (#1261, measured there)
const TAPE_MAX = 50000; // entries: a long ride's tape ends there (`tapeCut`), some 10 MB; a pad's pedals fill one a frame
const NO_PARTS = { begin() {}, end() {} };
const NONE = Object.freeze([]); // (no events: one array, asked for at every step)
// (a stop's name into a message, which the desk writes as markup)
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

// The sound as the game calls it (src/audio.js TramAudio's emit and announcements), kept as events
export function soundEvents(events) {
  const voice = (call) => (...args) => { events.push({ type: 'voice', call, args }); };
  // (the game says how far the next stop is at every step, and standing there which to load next: one record used again,
  // the latest is all the announcements need, src/audio.js approach and preload; `next`: the stop to load, or -1)
  const ahead = { fresh: false, i: 0, m: 0, at: false, next: -1 }, prepare = voice('prepareRide'), preload = voice('preload');
  return { ahead, emit: (e, o) => { events.push({ type: 'sound', e, o }); },
    announcements: { prepareRide: (...args) => { ahead.fresh = false; prepare(...args); },
      approach: (i, m, at) => { ahead.fresh = true; ahead.i = i; ahead.m = m; ahead.at = at; ahead.next = -1; },
      preload: (i) => { if (ahead.fresh && ahead.at && i === ahead.i + 1) ahead.next = i; else preload(i); } } };
}

// The page's commands beside the cab's (src/cabCommands.js CAB), each on the step's object
const COMMANDS = {
  pause(on) { this.game.paused = on; },
  pilot(on) { this.pilot = on ? new Autopilot() : null; this.game.autopilot = on; },
  // Tab: the switch ahead to its next leg, at once (src/rideGame.js throwSwitch)
  throw() { this.game.throwSwitch(); this.remade(); },
  skip() { this._skip(); },
  unskip(why = null) { this._unskip(why); },
  // the tram back on the rails after a derailment
  rerail() { this.game.rerail(); },
  // a way back to the run's route taken: the offer's choice (`choices`)
  way(i) { this._way(i); },
  // the page holds the ride's end back: its end screen is up, the menu or the feedback form open
  busy(on) { this.busy = on; },
  offered(on) { this.offered = on; }, // (the offer's card there still, or closed by the page)
  skipLesson() { if (this.lesson) { this.lesson.skip(); this._lesson(); } }, // (the lesson's prompt skipped, #1450)
  // the traffic to a lower level (the page's judge of this machine, src/trafficAuto.js)
  level(name) { if (this.traffic?.traffic.lowerLevel(name)) { this.event('level', { name }); this.game.msg(t('traffic.lowered'), 'info', 10); } },
  remade() { this.remade(); }, // (`settle` between two steps, for the tape)
};

export class CityStep {
  // The ride's parts as src/cityDrive.js makes them: `events` the list the game's sound goes into already; `clock` the
  // timetable's at the start; radio: the switches by radio (a contact in the wire then sets none); url, id: the ride's
  // address part and its id, for its record; date: the run's day; ways(): src/ridePlan.js PlayerWays;
  // alternative(rec, choice): a terminus's other platform; keeps: the page keeps this ride's record (not the one behind
  // the menu, nor a performance test's); taping: its commands kept for `replay` (tools/test_city_replay.py).
  // The first rides' (#1450): touring: "Take a ride", the autopilot's until the player takes over, no points before;
  // lesson, readLesson: "First drive"'s script and its one reader of the game (src/lesson.js, read by the page as such
  // a ride begins); served: a ride named by its platforms, no trip of a day its own
  constructor({ ride, tram, game, lists, junctions, trams, traffic, guide, run, line, radio, cab, events, clock, url, id, date, ways, alternative,
    touring = false, lesson = null, readLesson = null, served = false,
    keeps = true, taping = false, parts = NO_PARTS, now = () => 0, trafficClock = () => null }) {
    Object.assign(this, { ride, tram, game, lists, junctions, trams, traffic, guide, run, line, radio, cab, events, url, id, date, ways, alternative, touring, lesson, readLesson, served, keeps, taping, parts, now, trafficClock });
    this.pilot = null;     // the autopilot driving, or null
    this.taken = false;    // "Take a ride": the player has taken over
    this.time = clock;     // the timetable's clock, s
    this.ticks = 0;        // steps made
    this.queue = [];       // commands sent, not yet applied
    this.tape = [];        // { k: the step it came before, c: the command, a: its arguments } or { k, h: the step's length from here }
    this.tapeCut = false;
    this.tapeH = 0;
    this.contacts = true;  // (false: Tab alone sets the switches, for the page's test)
    this.worked = [];      // (the contacts passed: { s, current }, for the page's test)
    this.threw = 0;        // (the ride's throws by the one its contact made against the run's route, _work)
    this.lookedAt = -Infinity;
    this.aged = 0;         // s the messages have aged: the game's own steps
    // the frame's: the time owed, the s stepped in frames, when the ride was last kept; where our tram was before the last
    // step, on the route as it was made then
    this.owed = 0; this.clock = 0; this.keptAt = 0;
    this.sWas = null; this.madeWas = -1;
    // A wait skipped (src/skipRules.js, #1261 step 6): { n (the stop's index in the route's stops), pilot (the autopilot
    // drove before), sim and real (s stepped and s of frames, the pace shown) }; a frame steps FAST times its time while
    // it lasts, the autopilot driving
    this.fast = null;
    this.busy = false;
    this.offered = false;
    this.choices = [];
    this.endSeen = null; this.stubSaid = false; this.logged = game.log.length; this.served = game.serves;
    this.snaps = []; // (a run's state as each stop is served, the last few: "back a stop" after a wrong switch, #1261)
    this.triangleGoal = null;
    for (const m of game.messages) this.event('message', { text: m.text, kind: m.kind, ttl: m.ttl, at: -m.t }); // (said as the ride was made)
    game.told = (text, kind, ttl) => this.event('message', { text, kind, ttl, at: this.aged });
    tram.eq.onLineContactor = (edge) => this.event('contactor', { edge });
    this._junctions(0);
    if (this.lesson) { this.lesson.step(this.readLesson(game)); this._lesson(); }
  }

  // ------------------------------------------------------------------ in and out
  event(type, data) { this.events.push({ type, ...data }); }
  emit(e, o) { this.event('sound', { e, o }); } // (the cab's sounds, src/cabCommands.js host)
  drain() {
    if (!this.events.length) return NONE;
    return this.events.splice(0);
  }
  stopAhead() {
    const { ahead } = this.game.audio;
    if (!ahead?.fresh) return null;
    ahead.fresh = false;
    return ahead;
  }
  send(name, ...args) { this.queue.push([name, args]); }
  take() {
    if (!this.queue.length) return;
    for (const [name, args] of this.queue.splice(0)) this.apply(name, args);
  }
  // a command now, kept with the step it comes before
  apply(name, args = []) {
    if (this.taping) this._tape({ k: this.ticks, c: name, a: args });
    if (CAB.has(name)) this.cab[name](...args);
    else COMMANDS[name].call(this, ...args);
  }
  _tape(e) {
    if (this.tapeCut) return;
    if (this.tape.length >= TAPE_MAX) { this.tapeCut = true; return; }
    this.tape.push(e);
  }
  // A tape played on a ride begun as its was: returns play(ticks), which goes on with its commands and steps to the step
  // `ticks` (the commands sent after the last one too)
  replay(tape) {
    let i = 0, h = STEP;
    const due = () => { for (; i < tape.length && tape[i].k <= this.ticks; i++) { const e = tape[i]; if (e.h !== undefined) h = e.h; else this.apply(e.c, e.a); } };
    return (ticks) => { for (due(); this.ticks < ticks; due()) this.tick(h); };
  }

  // ------------------------------------------------------------------ the steps
  // A frame's elapsed time `dt`: the steps owed. (A wait skipped: FAST frames' worth of steps, within BUDGET ms; what is
  // left over is let go, the pace then lower.) During a skip use the 50 ms ticks of test_run_end. The scene draws once
  // per batch. A control ends the batch before ordinary driving resumes.
  advance(dt) {
    this.take();
    const t0 = this.now(), c0 = this.clock, h = this.fast ? 3 * STEP : STEP;
    this.owed += dt * (this.fast ? FAST : 1);
    while (this.owed >= h) {
      this.sWas = this.ride.s; this.madeWas = this.ride.made;
      this.tick(h); this.owed -= h; this.clock += h;
      const { fast, game } = this;
      if (!fast) continue;
      if (!goesOn(game, fast.n)) this.apply('unskip', [game.onRun && !game.ended && !game.derailed ? 'done' : null]);
      else if (this.now() - t0 > BUDGET) { this.owed = 0; break; }
    }
    const f = this.fast, simmed = this.clock - c0;
    if (f) { f.sim += simmed; f.real += dt; if (f.real > 1) { f.pace = f.sim / f.real; f.sim = f.real = 0; } }
    this._keepDue();
    return simmed;
  }
  steps(list) {
    this.take();
    for (const h of list) { this.tick(h); this.clock += h; }
    this._keepDue();
  }
  // (the ride kept every SAVE_EVERY s of it, #1261)
  _keepDue() { if (this.clock - this.keptAt >= SAVE_EVERY) { this.keptAt = this.clock; this._keep(); } }
  _keep() { if (this.keeps) this.event('keep', { rec: this.record() }); }

  // After a frame's steps, or without any: the lever's clicks, and the route as something after the last step made it anew
  settle() {
    this.cab.leverClicks();
    if (this.remade() && this.taping) this._tape({ k: this.ticks, c: 'remade', a: [] });
  }
  // How far between the tram's place before the last step and after it the time owed stands, 0 to 1. None across a jump
  // over 5 m, a remade route or a skipped wait
  between() {
    const { ride, sWas } = this;
    return sWas === null || this.madeWas !== ride.made || this.fast || Math.abs(ride.s - sWas) > 5 ? 1 : Math.min(1, this.owed / STEP);
  }

  // one step of the simulation: the held pedal key, the tram on its place (held at the track's end), the doors
  tick(h) {
    this.take();
    if (h !== this.tapeH) { this.tapeH = h; if (this.taping) this._tape({ k: this.ticks, h }); }
    const { ride, tram, game, lists, trams, traffic, cab, parts: P } = this;
    cab.hold(h);
    cab.input.deadman = cab.shiftHeld || cab.padOn; // (the dead-man pedal: Shift held, or a gamepad, src/main.js)
    // (a contact the pantograph passes under in this step works its switch, by the current the tram draws there)
    lists?.refresh();
    const w = this.contactAhead(), p0 = ride.s - PANTO_FROM_FRONT;
    // (the autopilot drives a run: src/autopilot.js on the ride's game, as src/run.js steps it on a line's; off the
    // run's route it lets go; not before a switch its own contact threw the wrong way, which it has set back, once: _work, #1623)
    if (game.putRight !== null && (!this.pilot || ride.left?.why !== 'thrown' || ride.s >= game.putRight || ride.thrown > this.threw)) game.putRight = null;
    if (this.pilot && !game.onRun && game.putRight === null) this._letGo();
    P.begin('junctions'); this._junctions(h); P.end();
    P.begin('game');
    if (this.pilot && !game.paused && !game.finished) this.pilot.step(game, h);
    // (our requests of the switches reach to the tram ahead, or to where we wait for one on another track)
    if (trams) { ride.tramAhead = trams.roomAhead(ride.route, ride.s, tram.v) ?? Infinity; ride.lead = Math.min(ride.tramAhead, trams.yieldAhead(ride.s) ?? Infinity); }
    const ages = !game.paused;
    game.update(h, this.pilot ? this.pilot.input : cab.input);
    if (ages) this.aged += h;
    P.end();
    // (the current as the line game counts it: the drive, the switch button or the heating, src/rideGame.js contactCurrent)
    if (this.contacts && !this.radio && w && p0 < w.contact && ride.s - PANTO_FROM_FRONT >= w.contact) { const c = game.contactCurrent(); this.worked.push({ s: w.s, current: c }); this._work(w, c); }
    this.remade();
    // (the guide follows the tram along the way: a new way where it left it, the end stop reached)
    const guide = this.guide, ev = guide?.update();
    if (ev === 'arrived') game.msg(t('guide.arrived', { to: esc(guide.name) }), 'good', 8);
    else if (ev === 'new') game.msg(t('guide.new', { to: esc(guide.name), km: (guide.left / 1000).toFixed(1) }), 'warn', 5);
    else if (ev === 'lost') game.msg(t('guide.lost', { to: esc(guide.name) }), 'bad', 6);
    if (ev && game.sync()) this.event('route', { posts: false, track: true, turns: false });
    this.time += h;
    if (trams) { const q = ride.at(ride.s); P.begin('trams'); trams.step(this.time, q[0], q[1]); P.end(); }
    if (traffic) { P.begin('traffic'); traffic.step(h, this.trafficClock()); P.end(); }
    if (this.run?.endAt && !this.stubSaid && ride.following && ride.line.s1 - ride.s < 800) { this.stubSaid = true; game.msg(t('run.stubEnd', { at: esc(this.run.endAt) }), 'warn', 12); }
    if (game.log.length !== this.logged) { this.logged = game.log.length; this._keep(); } // (the ride kept as the tram leaves each stop)
    if (this.touring && !this.taken && !this.pilot) this._taken();
    if (this.lesson?.step(this.readLesson(game))) this._lesson();
    this._ending();
    this.ticks++;
  }

  // the junctions near the tram made (looked for twice a second), then stepped with the simulation
  _junctions(h) {
    const { junctions } = this;
    if (Math.abs(this.time - this.lookedAt) >= 0.5) {
      this.lookedAt = this.time;
      const q = this.ride.at(this.ride.s);
      junctions?.look(q[0], q[1]);
      this.event('look', { x: q[0], y: q[1] });
    }
    if (junctions && h > 0) junctions.step(h);
  }

  // A facing switch's overhead contact (the build's, src/rideLists.js; #1057): the pantograph passing under it with
  // current throws a two-way switch to its diverging leg, coasting to its straight one (src/game.js, D 1/2 § 25)
  contactAhead() {
    const { lists, ride } = this;
    return lists && lists.made === ride.made ? lists.switches.find((w) => w.contact != null && w.contact > ride.s - PANTO_FROM_FRONT - 0.01) : null;
  }
  _work(w, current) {
    const { ride } = this, n = ride.nextSwitch(80);
    if (!n || Math.abs(n.s - w.s) > 1 || n.legs.length !== 2 || !!w.routeDiverging === current) return;
    if (this.game.radioLocked(n.sw)) return; // (a speed switch registered at its receiver is locked by radio: src/rideGame.js)
    const was = ride.following;
    ride.throwNext(1 - n.set, 400, true); // (the contact sets its own switch alone)
    if (this.pilot && was && ride.left?.why === 'thrown') { this.game.putRight = ride.left.at; this.threw = ride.thrown; }
  }

  // the route made again: its lists, the posts along it, the game's view of them and the frogs; true where something was
  remade() {
    const posts = !!this.lists?.refresh(), track = !!this.game.sync();
    if (posts || track) this.event('route', { posts, track, turns: track });
    return posts || track;
  }

  // the autopilot gone, the driver's hand on the controls
  _letGo() {
    this.pilot = null;
    this.game.autopilot = false;
    this.cab.takeOver();
  }

  // ------------------------------------------------------------------ the first rides (#1450)
  // "Take a ride" taken over: the ride the player's own from here. The stops kept before are the player's too ("back to
  // stop" does not hand the ride back to the autopilot), and the points count from here wherever the tram is: set
  // back on the track or back at a stop. `ok`: there is a run to drive (not ended, the tram on its rails)
  _taken() {
    const { game } = this;
    this.taken = true;
    this.url = own(this.url);
    for (const b of this.snaps) { b.url = own(b.url); if (b.fallback) b.fallback = own(b.fallback); }
    game.scoring = true;
    game.prompted = null;
    const ok = game.onRun && !game.derailed;
    if (ok) game.msg(t('intro.taken'), 'good', 8);
    this.event('taken', { ok });
  }
  // The lesson's prompt as its last step left it; `prompted`: what it says, which the desk's chips and messages then
  // leave out. Ended: said once, and the page keeps it on the device; the run ended or left under it: nothing said
  _lesson() {
    const { game, lesson } = this, prompt = lesson.prompt ?? null;
    game.prompted = prompt ? new Set(prompt.hides) : null;
    if (lesson.state === 'skipped') game.msg(t('lesson.skipped'), 'info', 6);
    if (lesson.state !== 'on') this.lesson = null;
    // (finished: said where the prompt stood, src/lessonPrompt.js `say`; the stop's name is the build's, set there as text)
    this.event('lesson', { prompt, state: lesson.state, to: lesson.state === 'finished' ? this.run.trips[0].to : null });
  }

  // ------------------------------------------------------------------ a wait skipped
  _skip() {
    const { game, ride } = this;
    if (this.fast) return this._unskip('taken');
    const st = waitFor(game, ride);
    if (!st) return;
    this.fast = { n: st.n, pilot: !!this.pilot, sim: 0, real: 0, pace: FAST };
    if (!this.pilot) { this.pilot = new Autopilot(); game.autopilot = true; }
  }
  // `why`: 'taken' (a control), 'done' (SKIP_TO s before the departure), or null (the run's stop passed, ended, paused)
  _unskip(why = null) {
    if (!this.fast) return;
    const had = this.fast.pilot, { game, ride } = this;
    this.owed = Math.min(this.owed, STEP);
    this.fast = null;
    if (!had && this.pilot) this._letGo();
    // (ended on a terminus's resting track: the plan moves it on now, the player pulls up to the stop, #1247)
    const st = game.stops[game.nextStop];
    if (why === 'done' && st && st.target - ride.s > 3) game.msg(t('skip.pullUp', { stop: st.name }), 'info', 6);
    else if (why) game.msg(t(`skip.${why}`), 'info', 5);
  }

  // ------------------------------------------------------------------ a wrong switch, a trip's end, the ride's end
  // The ways back to a run's route after a wrong switch (#1261 step 4; rideGame `off`): from where the tram is, forward
  // only (src/ridePlan.js PlayerWays), to each of the run's next OFF_LOOK stops: the next stop's way, and the shortest way
  // on (the earliest stop within OFF_NEAR m of the least detour over the route's own way there; the stops between
  // missed); back to the stop served before the switch, its kept state and the penalty; the run from its start; its end.
  // The event's `choices` in the card's order: { kind, and what its label says }; 'back' and 'restart' begin another ride
  // (the page's), the others come back as the command `way` with their place in the list.
  _offerWays(e) {
    const { ride, game, run, tram } = this;
    const L = ride.line, p = ride.route.pieces[ride.place.i], here = { edge: ride.place.edge, dir: p.dir, off: ride.place.off };
    const ways = this.ways();
    const later = L.stops.filter((st) => L.rec.stops[st.n][1] > e.rel + 1 && !game.runStops.get(st.n)?.done).slice(0, OFF_LOOK);
    const opts = [];
    let why = null;
    for (const [k, st] of later.entries()) {
      const x = L.rec.stops[st.n][1], g = ride.recPlace(x);
      if (!g) continue;
      const goal = { ...g, id: st.id, name: st.name }, w = ways.to(here, [goal]);
      if (w.why) { why ??= w.why; continue; }
      opts.push({ st, k, goal, length: w.length, extra: w.length - (x - e.rel) });
    }
    const next = opts.find((o) => o.k === 0) ?? null, least = Math.min(...opts.map((o) => o.extra));
    const best = opts.find((o) => o.extra <= least + OFF_NEAR) ?? null;
    const take = (o) => { this.guide = new RideGuide(ride, ways, [o.goal], o.st.name); game.guide = this.guide; game.sync(); this._offerOver(); };
    const near = [], long = [];
    const fork = L.at.findIndex((x) => Math.abs(x - e.rel) < 0.01);
    const entry = ride.route.pieces[ride.place.i - 1]?.facing;
    const st = later[0], choice = { fork, leg: p.entry, n: st?.n };
    const alt = st && this.alternative(L.rec, choice);
    if (alt && (!next || alt.distance < next.length)) {
      const stop = [alt.platform.name, alt.platform.code, alt.departure?.code].filter(Boolean).join(' · ');
      near.push({ say: { kind: 'platform', stop, m: alt.distance }, on: () => {
        if (!ride.takePlatform(alt.rec, fork)) { game.msg(t('off.past'), 'warn'); return; }
        this.line = run.rec = alt.rec;
        run.trips = this.line.trips;
        game.off = null;
        this._offerOver();
        this.remade();
      } });
    }
    const route = (o, kind) => (o.length > 10000 ? long : near).push({ say: { kind, stop: o.st.name, length: o.length, n: o.k, far: o.length > 10000 }, on: () => take(o) });
    if (next) route(next, 'next');
    if (best && best !== next) route(best, 'shortest');
    const goal = st && ride.recPlace(L.rec.stops[st.n][1]);
    const triangle = !next && goal && ways.triangle(here, goal, tram.length);
    const shunt = (plan) => {
      ride.shunt = { fork, triangle: plan, entry: [entry, p.entry] };
      if (plan) this.triangleGoal = { goal, name: st.name };
      this._offerOver();
    };
    if (triangle) near.push({ say: { kind: 'triangle' }, on: () => shunt(triangle) });
    if (entry && fork > 0 && !next) near.push({ say: { kind: 'reverse' }, on: () => shunt(null) });
    const b = this._backSnap();
    if (b) near.push({ say: { kind: 'back', stop: b.label.at ?? b.label.stop, rec: withPenalty(b) } });
    this.choices = [...near, ...long, { say: { kind: 'restart' } }, { say: { kind: 'end' }, on: () => { this._offerOver(); game.endHere(); } }];
    this.offered = true;
    this.event('offer', { stop: e.stop ?? '', choices: this.choices.map((c) => c.say), none: opts.length || alt || triangle ? null : { fork: fork > 0, why: why ?? 'apart' } });
  }
  _way(i) { this.choices[i]?.on?.(); }
  _offerOver() { this.offered = false; this.event('offerOver'); }

  // the state kept as the last stop before the switch was served
  _backSnap() {
    const { game, ride, snaps } = this;
    const at = game.off ? game.off.rel : ride.line ? ride.s - ride.line.s0 : Infinity;
    for (let i = snaps.length - 1; i >= 0; i--) if (snaps[i].rel <= at + 1) return snaps[i];
    return null;
  }

  // (#1261) a trip done: its card's; the run's end or a derailment: the end screen's, the ride paused behind it and the
  // autopilot let go. The run's end is shown once (Ride on free goes on without it); a derailed tram's screen again
  // whenever the ride comes back to it, until the tram is back on the rails
  _ending() {
    const { game, ride, run } = this;
    if (game.tripEnd) {
      const e = game.tripEnd, tr = this.line?.trips?.[e.trip];
      game.tripEnd = null;
      this.event('trip', { k: e.trip, n: this.line.trips.length, line: tr?.line ?? null, head: tr ? tr.head || tr.to : null, score: e.score, total: game.score, log: e.log, penalties: e.penalties });
    }
    if (game.offEvent) { const e = game.offEvent; game.offEvent = null; this._offerWays(e); }
    if (this.triangleGoal && !ride.shunt) {
      if (game.off) {
        this.guide = game.guide = new RideGuide(ride, this.ways(), [this.triangleGoal.goal], this.triangleGoal.name);
        game.sync();
      }
      this.triangleGoal = null;
    }
    // (on the route again: the ways and the run's guide gone, the route's own requests set its switches)
    if (!game.off && (this.offered || (run && this.guide))) { if (this.offered) this._offerOver(); this.guide = null; game.guide = null; game.sync(); }
    if (game.serves !== this.served) { this.served = game.serves; if (game.onRun) { this.snaps.push(this.record()); if (this.snaps.length > 6) this.snaps.shift(); } }
    if (this.busy) return;
    const kind = game.derailed ? 'derailed' : game.ended && game.ended !== this.endSeen ? game.ended.why : null;
    if (!kind) return;
    if (!game.derailed) this.endSeen = game.ended;
    if (this.pilot) this._letGo();
    game.paused = true;
    this.busy = true;      // (its screen comes up,
    this.offered = false;  // and the cards go)
    const L = ride.line, tr = run && L ? tripAt(L.rec, ride.s - L.s0) : null;
    this.event('end', { kind, line: tr?.line ?? this.line?.route ?? null, at: game.ended?.stop ?? game.stops[game.nextStop]?.name ?? '', clock: game.clock,
      endAt: run?.endAt ?? null, score: run && game.scoring ? game.score : null, log: game.log, penalties: game.penalties });
  }

  // ------------------------------------------------------------------ the ride's record
  // The ride as the page keeps it (src/cityDrive.js `keep`, #1261): where it stands, the clock, and what begins it again
  // there. A run (on its route still, not ended): its address part, its place along its route (`rel`) and its state, and
  // for a graph of another build the trip and stop it was to leave next (`fallback`); a free ride, or a run ended: the
  // place with the end stop the guide had. `label`: what the menu's Continue says of it.
  record() {
    const { ride: R, run, game, guide, id } = this;
    const [x, y] = R.at(R.s), p = R.route.pieces[R.place.i], L = R.line;
    const base = { id, edge: R.place.edge, off: +(R.place.off ?? 0).toFixed(2), dir: p?.dir === -1 ? -1 : 1, x: +x.toFixed(1), y: +y.toFixed(1), clock: game.clock };
    const number = run?.run ? `${run.run.group}/${run.run.number}` : null;
    // (off the route past a wrong switch: the run back at the stop served before it, the penalty kept, #1261; a switch
    // thrown against it still ahead: on its route, where it is)
    if (run && !game.ended && game.off) { const b = this._backSnap(); if (b) return { ...withPenalty(b), id }; }
    if (L && run && !game.ended && (game.onRun || R.left?.why === 'thrown')) {
      const tr = tripAt(L.rec, R.s - L.s0), nx = L.stops.find((x) => !game.runStops.get(x.n)?.done) ?? L.stops[L.stops.length - 1];
      const x0 = L.rec.stops[nx.n], next = L.rec.trips[x0[4]] ?? tr, at = [...L.stops].reverse().find((x) => game.runStops.get(x.n)?.served);
      return { ...base, kind: 'run', url: this.url, rel: +(R.s - L.s0).toFixed(2), game: game.saved(), changes: L.rec.changes,
        fallback: this.served ? this.url : runUrl(next.id, this.date, x0[5] ?? 0),
        label: { run: number, line: tr.line, head: tr.head || tr.to, k: L.rec.trips.indexOf(tr) + 1, n: L.rec.trips.length, stop: nx.name,
          dep: nx.dep ?? null, score: Math.round(game.score), at: at?.name ?? null, first: !game.scoring } };
    }
    const to = guide && !guide.arrived ? guide.name : null, toq = to ? `&to=${encodeURIComponent(to)}` : '';
    return { ...base, kind: 'free', url: `place=${base.edge},${base.off}&dir=${base.dir}${toq}`, fallback: `at=${base.x},${base.y}&dir=${base.dir}${toq}`,
      label: { to, run: run && game.ended ? number : null, score: run && game.ended ? Math.round(game.score) : null } };
  }
  // (the run as it begins: "back a stop" before the first stop served)
  begun() { if (this.run) this.snaps.push(this.record()); }
  // The ride let go: its watch of the tram's equipment off (src/audio.js keeps the last tram's, and the ride with it by that)
  close() { this.tram.eq.onLineContactor = null; }
}

// (a ride's address as the player's own: "Take a ride" taken over, #1450)
const own = (u) => new URLSearchParams([...new URLSearchParams(u)].filter(([k]) => k !== 'intro')).toString();

// a kept state with the penalty for leaving the route
const withPenalty = (b) => ({ ...b, game: { ...b.game, score: b.game.score - OFF_ROUTE,
  penalties: { ...b.game.penalties, offRoute: (b.game.penalties.offRoute || 0) + OFF_ROUTE } }, label: { ...b.label, score: b.label.score - OFF_ROUTE } });
