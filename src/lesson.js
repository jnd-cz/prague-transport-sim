// SPDX-License-Identifier: AGPL-3.0-or-later
// The lesson of "First drive" (#1450, the design of 2026-12-21): one prompt at a time, each passed by what the tram
// does and never by a key, a button or a timer, so it does not matter which key, pedal or touch button did it.
// The steps, in their order: the doors closed, moving, coasting, braking, standing at the next stop's platform, the
// doors open there, the passengers boarded, the doors closed and away. A tram signal and a facing switch are explained
// when the first one comes within NEAR m, in place of the step then shown, until the front has passed it. A player
// who already stands at the stop is not asked to coast first: the steps before the platform are passed over.
// Skip ends the guidance and leaves the player driving. The ride counts no points and has no timetable
// (src/cityDrive.js `intro=drive`, src/platformRide.js).
//
// The script reads the game through one narrow reader (`readLesson`: a handful of plain fields of the ride's game),
// so it moves with the simulation's step into a Worker (#37): nothing else of the game is touched here.
// A prompt names actions (src/keys.js: `keys`), never a letter; what draws it reads the keys then (src/lessonPrompt.js).
// `hides`: the desk's chips and messages that would say the same as the prompt (src/hud.js, src/input.js `prompted`).
// Pure: no DOM.

const NEAR = 160;   // m ahead a signal or a switch is explained from
const ROLL = 40;    // m rolled with the controller at 0 that count as coasting
const BRAKED = 10;  // m under the brake that count as braking

// What the lesson reads of the game (src/rideGame.js RideGame): { onRun, doors ('open' | 'closed' | 'moving'), v (m/s),
// s (m), command (the controller's step: + drive, 0 none, - brake), stop (the next stop of the run: { n, name, dist,
// at (standing at its platform), served (the doors opened there), boarded (nobody left to get on or off) } or null),
// signal (the next within NEAR: { id, dist, state ('go' | 'stop' | 'warn') } or null), sw (the next facing switch
// within NEAR: { id, dist, how ('radio' | 'coast' | 'power' | 'lies') } or null) }
export function readLesson(game) {
  const tram = game.tram, s = tram.s, st = game.onRun ? game.stops[game.nextStop] ?? null : null;
  const d = game.doorState, sig = game.signals.find((g) => g.s > s) ?? null, w = game.nextSwitch(), c = w ? game.nextContact() : null;
  return {
    onRun: game.onRun, doors: d === 'open' || d === 'closed' ? d : 'moving', v: tram.v, s, command: Math.sign(tram.notch),
    stop: st && { n: st.n, name: st.name, dist: st.target - s, at: game.atPlatform && Math.abs(tram.v) < 0.05, served: !!st.served,
      boarded: !!st.served && (st.waiting || 0) + (st.alight || 0) === 0 && game.doorwayClear(st) },
    signal: sig && sig.s - s < NEAR ? { id: sig.key, dist: sig.s - s, state: sig.state } : null,
    sw: w && w.s - s < NEAR ? { id: Math.round(w.s), dist: w.s - s, how: game.opts.autoIrc ? 'radio' : !c ? 'lies' : c.required === 'diverging' ? 'power' : 'coast' } : null,
  };
}

// the steps: [id, the actions whose keys the prompt shows, what it hides of the desk, passed(r, L)]
const STEPS = [
  ['close', ['doors'], ['doors'], (r) => r.doors === 'closed'],
  ['move', ['drive'], [], (r) => r.v > 2],
  ['coast', ['neutral'], [], (r, L) => L.run(r, r.command === 0 && r.v > 1.5) >= ROLL],
  ['brake', ['brake'], [], (r, L) => L.run(r, r.command < 0 && r.v > 0.5) >= BRAKED],
  ['stop', ['brake'], [], (r, L) => !!r.stop && r.stop.n === L.at && r.stop.at],
  ['open', ['doors'], ['doors'], (r, L) => L.served(r)],
  ['board', [], ['doors'], (r, L) => !r.stop || r.stop.n !== L.at || r.stop.boarded],
  ['leave', ['doors', 'drive'], ['doors'], (r) => r.doors === 'closed' && r.v > 1],
];
const AT_STOP = STEPS.findIndex((x) => x[0] === 'open');

export class Lesson {
  constructor() {
    this.k = 0;            // the step shown
    this.state = 'on';     // 'on', 'finished', 'skipped', or 'off' (the run ended or left under it)
    this.at = null;        // the lesson's stop: the run's next as it begins (its index in the route's stops)
    this.aside = null;     // a signal or a switch explained now: { kind, id, how | state }
    this.told = new Set(); // 'signal', 'sw': explained once each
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
    if (!r.onRun) { this.state = 'off'; return true; }
    const was = this.k, aside = this.aside?.id, how = this.aside?.how;
    // (the stop it teaches at: the first one ahead once the tram has left the stop it began at)
    if (this.at === null && r.stop && r.stop.dist > 30) this.at = r.stop.n;
    // a signal or a switch explained while it is ahead, once the tram is under way
    if (this.aside && !(r[this.aside.kind] && r[this.aside.kind].id === this.aside.id)) this.aside = null;
    if (!this.aside && this.k > 1 && this.k < AT_STOP) {
      for (const kind of ['signal', 'sw']) {
        const x = r[kind];
        if (!x || this.told.has(kind) || (r.stop && r.stop.n === this.at && x.dist > r.stop.dist)) continue; // (past the stop: later)
        this.told.add(kind);
        this.aside = { kind, id: x.id };
        break;
      }
    }
    if (this.aside) { const x = r[this.aside.kind]; this.aside.how = x.how ?? x.state; }
    else {
      // (standing at the stop already: on with the doors)
      if (this.k > 1 && this.k < AT_STOP && r.stop && r.stop.n === this.at && r.stop.at) this.k = AT_STOP;
      while (this.k < STEPS.length && STEPS[this.k][3](r, this)) this.k++;
      if (this.k >= STEPS.length) this.state = 'finished';
    }
    this.name = r.stop && r.stop.n === this.at ? r.stop.name : this.name ?? null;
    return was !== this.k || aside !== this.aside?.id || how !== this.aside?.how || this.state !== 'on';
  }

  skip() { if (this.state === 'on') this.state = 'skipped'; }

  // what to show now: { id, text (the i18n key), vars, keys (actions), hides, n, of } or null
  get prompt() {
    if (this.state !== 'on') return null;
    const [id, keys, hides] = STEPS[this.k], n = this.k + 1, of = STEPS.length, vars = { stop: this.name ?? '' };
    if (this.aside?.kind === 'signal') return { id: 'signal', text: `lesson.signal.${this.aside.how === 'go' ? 'go' : 'stop'}`, vars, keys: [], hides: ['signal'], n, of };
    if (this.aside?.kind === 'sw') return { id: 'switch', text: `lesson.switch.${this.aside.how}`, vars, keys: [], hides: ['switch'], n, of };
    return { id, text: `lesson.${id}`, vars, keys, hides, n, of };
  }
}
