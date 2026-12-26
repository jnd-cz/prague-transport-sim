// SPDX-License-Identifier: AGPL-3.0-or-later
// The lesson of "First drive" (#1450, the design of 2026-12-21): one prompt at a time, each passed by what the tram
// does and never by a key, a button or a timer, so it does not matter which key, pedal or touch button did it.
// The steps, in their order: the doors closed, moving, coasting, braking, driving on towards the next stop, standing
// at its platform, the doors open there, the passengers boarded, the doors closed and away. "Stop at the platform"
// comes only once the stop is within a gentle braking's reach at the speed driven (`stopNear`: v² / 2·SLOW, LEAD s
// to begin it in, SPARE m; the maintainer's yes of 2026-12-26: asked 890 m before the stop, a beginner stood far
// short of it); a tram standing short of the platform under it is asked to drive on again. A tram signal, a facing
// switch and a lower speed limit are explained
// when the first one comes within NEAR m, in place of the step then shown, until the front has passed it. So is the
// first road car in the tram's way (on its track ahead, or crossing it: the traffic's own lists, which the autopilot
// brakes for) within CAR_NEAR m: watch for cars and keep a distance (the maintainer, 2026-12-26, after a first drive
// that ended in a crossing car); it is shown while a car is in the way, for CAR_RUN m of driving at most, as a car
// may go on ahead for a whole street. A player
// who already stands at the stop is not asked to coast first: the steps before the platform are passed over.
// A stop missed before its doors opened is not waited for: the lesson goes on to the run's next stop, and where that
// is the run's last it ends there with the run. A tram standing again while a prompt says to let it roll or to
// brake is asked to set off again; braked to a stand short of the platform, it has braked.
// Skip ends the guidance and leaves the player driving. The ride counts no points and has no timetable
// (src/cityDrive.js `intro=drive`, src/platformRide.js).
//
// The script reads the game through one narrow reader (`readLesson`: a handful of plain fields of the ride's game),
// so it moves with the simulation's step into a Worker (#37): nothing else of the game is touched here.
// A prompt names actions (src/keys.js: `keys`), never a letter; what draws it reads the keys then (src/lessonPrompt.js).
// `hides`: the desk's chips and messages that would say the same as the prompt (src/hud.js, src/input.js `prompted`).
// Pure: no DOM.

const NEAR = 160;   // m ahead a signal or a switch is explained from
const CAR_NEAR = 120; // m ahead a car in the tram's way is warned of: as far as the autopilot looks for one on the track
                      // (src/autopilot.js), and a gentle braking's reach from 50 km/h (96 m at SLOW, with LEAD s 124 m)
const CAR_RUN = 80;   // m driven the warning stays for at most
const ROLL = 40;    // m rolled with the controller at 0 that count as coasting
const BRAKED = 10;  // m under the brake that count as braking
const STANDING = 0.3; // m/s under which the tram stands
const SLOW = 1.0;   // m/s² a gentle braking to a stop slows by
const LEAD = 2;     // s to begin it in
const SPARE = 15;   // m beside
// whether a stop `dist` m ahead is within a gentle braking's reach at `v` m/s
export const stopNear = (v, dist) => dist <= (v * v) / (2 * SLOW) + LEAD * v + SPARE;

// What the lesson reads of the game (src/rideGame.js RideGame): { onRun, doors ('open' | 'closed' | 'moving'), v (m/s),
// s (m), command (the controller's step: + drive, 0 none, - brake), stop (the next stop of the run: { n, name, dist,
// at (standing at its platform), served (the doors opened there), boarded (nobody left to get on or off) } or null),
// signal (the next within NEAR: { id, dist, state ('go' | 'stop' | 'warn') } or null), sw (the next facing switch
// within NEAR: { id, dist, how ('radio' | 'coast' | 'power' | 'lies') } or null), limit (the lower speed limit ahead
// that needs braking soonest, within NEAR: { id, dist, v (km/h) } or null), car (the nearest road car in the tram's
// way within CAR_NEAR: { id, dist, how ('on' its track | 'cross'ing it) } or null), ended (the run ended at its last stop) }
export function readLesson(game) {
  const tram = game.tram, s = tram.s, st = game.onRun ? game.stops[game.nextStop] ?? null : null;
  const d = game.doorState, sig = game.signals.find((g) => g.s > s) ?? null, w = game.nextSwitch(), c = w ? game.nextContact() : null;
  const nl = game.nextLimitChange();
  let car = null;
  for (const [list, how] of [[game.carsOnTrack, 'on'], [game.carsCrossing, 'cross']]) {
    for (const c of list || []) if (c.s > s && c.s - s < CAR_NEAR && (!car || c.s - s < car.dist)) car = { id: 'car', dist: c.s - s, how };
  }
  return {
    onRun: game.onRun, ended: game.ended?.why === 'end', doors: d === 'open' || d === 'closed' ? d : 'moving', v: tram.v, s, command: Math.sign(tram.notch),
    stop: st && { n: st.n, name: st.name, dist: st.target - s, at: game.atPlatform && Math.abs(tram.v) < 0.05, served: !!st.served,
      boarded: !!st.served && (st.waiting || 0) + (st.alight || 0) === 0 && game.doorwayClear(st) },
    signal: sig && sig.s - s < NEAR ? { id: sig.key, dist: sig.s - s, state: sig.state } : null,
    sw: w && w.s - s < NEAR ? { id: Math.round(w.s), dist: w.s - s, how: game.opts.autoIrc ? 'radio' : !c ? 'lies' : c.required === 'diverging' ? 'power' : 'coast' } : null,
    limit: nl && nl.d < NEAR ? { id: nl.v, dist: nl.d, v: nl.v } : null,
    car,
  };
}

// the steps: [id, the actions whose keys the prompt shows, what it hides of the desk, passed(r, L)]
const STEPS = [
  ['close', ['doors'], ['doors'], (r) => r.doors === 'closed'],
  ['move', ['drive'], [], (r) => r.v > 2],
  ['coast', [], [], (r, L) => L.run(r, r.command === 0 && r.v > 1.5) >= ROLL],
  ['brake', ['brake'], [], (r, L) => L.run(r, r.command < 0 && r.v > 0.5) >= BRAKED || (r.command < 0 && r.v < STANDING)],
  ['on', ['drive'], [], (r, L) => !!r.stop && r.stop.n === L.at && (r.stop.at || (r.v > 1 && stopNear(r.v, r.stop.dist)))],
  ['stop', ['brake'], [], (r, L) => !!r.stop && r.stop.n === L.at && r.stop.at],
  ['open', ['doors'], ['doors'], (r, L) => L.served(r)],
  ['board', [], ['doors'], (r, L) => !r.stop || r.stop.n !== L.at || r.stop.boarded],
  ['leave', ['doors', 'drive'], ['doors'], (r) => r.doors === 'closed' && r.v > 1],
];
const AT_STOP = STEPS.findIndex((x) => x[0] === 'open'), MOVE = STEPS.findIndex((x) => x[0] === 'move'), ON = STEPS.findIndex((x) => x[0] === 'on'), ROLLING = ['coast', 'brake'];

export class Lesson {
  constructor() {
    this.k = 0;            // the step shown
    this.state = 'on';     // 'on', 'finished', 'skipped', or 'off' (the run ended or left under it)
    this.at = null;        // the lesson's stop: the run's next as it begins (its index in the route's stops)
    this.aside = null;     // a signal, a switch, a limit or a car explained now: { kind, id, how (a switch's, a signal's state), v (a limit's), s0 (where it began) }
    this.told = new Set(); // 'signal', 'sw', 'limit', 'car': explained once each
    this._from = null;     // where the stretch a step counts began
    this._was = null;      // the step it counts for
  }

  // m the tram has run since `on` last began to hold (coasting, braking), for the step now
  run(r, on) {
    if (!on || this._was !== this.k) { this._from = on ? r.s : null; this._was = this.k; return 0; }
    this._from ??= r.s;
    return r.s - this._from;
  }

  // the doors opened at the lesson's stop (or the run past it)
  served(r) { return !r.stop || r.stop.n !== this.at || r.stop.served; }

  // after a step of the game: `r` readLesson's. Returns true when what is shown changed.
  step(r) {
    if (this.state !== 'on') return false;
    // (the run ended at its last stop with the doors' steps reached there: the lesson ends with it, the stop it
    // was to teach at missed before; left or off its route: nothing kept)
    if (!r.onRun) { this.state = r.ended && this.k >= AT_STOP ? 'finished' : 'off'; return true; }
    const was = this.k, aside = this.aside?.id, how = this.aside?.how, name = this.name;
    // (the stop it teaches at: the first one ahead once the tram has left the stop it began at)
    if (this.at === null && r.stop && r.stop.dist > 30) this.at = r.stop.n;
    // (its stop missed, the doors never opened there: the game has gone on to the next stop, and so does the lesson)
    if (this.at !== null && this.k <= AT_STOP && r.stop && r.stop.n !== this.at) { this.at = r.stop.n; this.k = Math.min(this.k, ON); }
    // a signal, a switch or a lower limit explained while it is ahead, once the tram is under way
    if (this.aside && !(r[this.aside.kind] && r[this.aside.kind].id === this.aside.id)) this.aside = null;
    if (this.aside?.kind === 'car' && (r.s - this.aside.s0 > CAR_RUN || r.stop?.at)) this.aside = null;
    if (!this.aside && this.k > 1 && this.k < AT_STOP) {
      for (const kind of ['car', 'signal', 'sw', 'limit']) {
        const x = r[kind];
        if (!x || this.told.has(kind) || (r.stop && r.stop.n === this.at && x.dist > r.stop.dist)) continue; // (past the stop: later)
        this.told.add(kind);
        this.aside = { kind, id: x.id, s0: r.s };
        break;
      }
    }
    if (this.aside) { const x = r[this.aside.kind]; this.aside.how = x.how ?? x.state; this.aside.v = x.v; }
    else {
      // (standing at the stop already: on with the doors)
      if (this.k > 1 && this.k < AT_STOP && r.stop && r.stop.n === this.at && r.stop.at) this.k = AT_STOP;
      // (standing again, the controller not at the brake, while the prompt says to let it roll or to brake: set off again)
      else if (ROLLING.includes(STEPS[this.k]?.[0]) && r.v < STANDING && r.command >= 0) this.k = MOVE;
      // (standing short of the platform while the prompt says to stop at it: on towards the stop again)
      else if (this.k === ON + 1 && r.v < STANDING && r.command >= 0) this.k = ON;
      while (this.k < STEPS.length && STEPS[this.k][3](r, this)) this.k++;
      if (this.k >= STEPS.length) this.state = 'finished';
    }
    this.name = r.stop && r.stop.n === this.at ? r.stop.name : this.name ?? null;
    return was !== this.k || name !== this.name || aside !== this.aside?.id || how !== this.aside?.how || this.state !== 'on';
  }

  skip() { if (this.state === 'on') this.state = 'skipped'; }

  // what to show now: { id, text (the i18n key), vars, keys (actions), hides, n, of } or null
  get prompt() {
    if (this.state !== 'on') return null;
    const [id, keys, hides] = STEPS[this.k], n = this.k + 1, of = STEPS.length, vars = { stop: this.name ?? '' };
    if (this.aside?.kind === 'signal') return { id: 'signal', text: `lesson.signal.${this.aside.how === 'stop' ? 'stop' : 'go'}`, vars, keys: [], hides: ['signal'], n, of };
    if (this.aside?.kind === 'sw') return { id: 'switch', text: `lesson.switch.${this.aside.how}`, vars, keys: [], hides: ['switch'], n, of };
    // (nothing slows the tram for a limit: the player does; the desk's chip with the metres to it stays)
    if (this.aside?.kind === 'car') return { id: 'car', text: 'lesson.car', vars, keys: ['brake'], hides: [], n, of };
    if (this.aside?.kind === 'limit') return { id: 'limit', text: 'lesson.limit', vars: { ...vars, v: this.aside.v }, keys: ['brake'], hides: [], n, of };
    return { id, text: `lesson.${id}`, vars, keys, hides, n, of };
  }
}
