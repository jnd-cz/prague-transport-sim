// SPDX-License-Identifier: AGPL-3.0-or-later
// What the driver's controls do to the tram and the game (src/input.js's until #37's stage 2): each method of Cab named in
// CAB is a command, its arguments plain values, so the page can send it, the simulation apply it between two steps and
// keep it with its tick (src/cityStep.js). The line game applies them as they come. What is held (input: the dead-man
// pedal, the sand, the cut-out and the switch button) the game is given each step; the lever's and the pedals' steps go to
// the tram's equipment (src/tr37.js) at once. No page and no drawing here: src/input.js has the keys and the view.
import { Autopilot } from './autopilot.js';
import { t } from './i18n.js';
import { keyOf } from './keys.js';

export const CAB = new Set(['press', 'release', 'foot', 'pad', 'blur', 'pedals', 'mode', 'say']);
// (the actions of src/keys.js that are the driver's hand on the tram, the game's doors and bell, or the pause)
export const PRESSED = new Set(['autopilot', 'mainOff', 'mainRun', 'mainStart', 'forward', 'directionZero', 'reverse', 'rescue', 'sand', 'cutout',
  'switchBtn', 'pause', 'drive', 'brake', 'emergency', 'neutral', 'park', 'doors', 'frontDoor', 'bell', 'crowbar', 'heatSaloon', 'heatCab', 'heatFlap']);
export const RELEASED = new Set(['emergency', 'mainStart', 'sand', 'cutout', 'switchBtn', 'drive', 'brake']);
const NOBODY = { game: null, tram: null, pilot: null, emit() {} }; // (no ride)

export class Cab {
  // host: { game, tram, pilot (the autopilot, also set here), emit(sound) }, or null while there is no ride
  constructor(host = null) {
    this.host = host;
    this.input = { deadman: false, sand: false, cutout: false, switchBtn: false };
    this.shiftHeld = false; // the dead-man pedal: Shift held, or a gamepad connected (holding a button all shift tires the hand, maintainer, 2026-11-14)
    this.padOn = false;
    this.asked = null;      // the controls the menu has now ('arcade' | 'advanced'), taken where the driver takes over
    this.pedalKey = null;   // advanced: a held W / S moves the pedal on after 0.35 s
    this.pedalSlot = null;
    this.pedalReady = false;
    this.pedalEquipment = null; // equipment currently commanded by the physical pedals
    this.emergencyHeld = false;
    this.leverHeard = 0; // arcade: the lever's step last clicked (the steps it takes held or let go click in the loop)
  }
  get host() { return this._host; }
  set host(h) { this._host = h ?? NOBODY; }

  // ------------------------------------------------------------------ the commands
  // an action's key pressed (PRESSED), or a number key: `digit` a step, with `shift` a brake step; `now`: the pedal on the
  // step at once (a gamepad's trigger, a touch pedal)
  press({ act = null, digit = null, repeat = false, shift = false, now = false }) {
    const P = this.host, { game, tram } = P, input = this.input;
    if (act === 'autopilot' && !repeat) {
      if (!P.pilot && (!tram.eq.control || tram.eq.rescueTrip || tram.eq.direction !== 1)) { game.msg(t('msg.autoForward'), 'warn'); return; }
      this.releasePedals();
      this.pedalReady = false;
      P.pilot = P.pilot ? null : new Autopilot();
      game.autopilot = !!P.pilot;
      if (!P.pilot) this.takeOver();
      game.msg(t(P.pilot ? 'msg.autoOn' : 'msg.autoOff', { take: keyOf('autopilot') }), 'info', 4);
      return;
    }
    const main = { mainOff: 0, mainRun: 1, mainStart: 2 }[act];
    const direction = { forward: 1, directionZero: 0, reverse: -1 }[act];
    const cab = main !== undefined || direction !== undefined || act === 'rescue';
    if (cab && (game.paused || repeat)) return;
    // touching the controller or the doors takes over from the autopilot
    if (P.pilot && (cab || ['drive', 'brake', 'emergency', 'neutral', 'doors', 'frontDoor', 'park'].includes(act) || digit !== null)) {
      P.pilot = null;
      game.autopilot = false;
      this.takeOver();
      game.msg(t('msg.autoOff'), 'info', 4);
    }
    if (cab) {
      const eq = tram.eq;
      // Allow coasting in neutral and reselecting the same direction. Counter-current
      // braking is outside this motor model, so stop before selecting the opposite way.
      if (direction !== undefined && direction * tram.v < -0.05) { game.msg(t('msg.stopFirst'), 'warn'); return; }
      if (act === 'rescue') {
        if (!eq.tripRescue()) return;
        game.ringBell();
      } else if (main !== undefined) eq.setMain(main);
      else eq.direction = direction;
      if (!eq.control || !eq.direction || eq.rescueTrip) {
        if (eq.lever > 0) eq.setLever(0);
        if (eq.pedal.drive || eq.goal?.drive) eq.pressTo(0);
        if (this.pedalKey?.dir > 0) this.pedalKey = null;
      }
      game.msg(t(!eq.control ? 'msg.mainOff' : eq.rescueTrip ? 'msg.rescue' : !eq.direction ? 'msg.directionZero' : eq.direction > 0 ? 'msg.forward' : 'msg.reverse'), 'info', 2);
      return;
    }
    if (act === 'sand') input.sand = true;
    if (act === 'cutout') input.cutout = true;     // heating cut-out button (pass a contact coasting in winter)
    if (act === 'switchBtn') input.switchBtn = true;  // "Výhybka" button: current through the contact
    if (act === 'pause') { game.paused = !game.paused; return; }
    if (game.paused) return;
    if (repeat && act !== 'drive' && act !== 'brake') return;
    const prev = this.command();
    // number keys: a drive step, with Shift a brake step, 0 both pedals released
    if (digit !== null && !repeat) this.setStep(shift ? -digit : digit, now);
    switch (act) {
      case 'drive': this.control(+1, repeat); break;
      case 'brake': this.control(-1, repeat); break;
      case 'emergency':
        this.emergencyHeld = true;
        this.pedalEquipment = null;
        this.pedalReady = false;
        if (this.arcade()) tram.eq.emergency(true); else this.setStep(-6);
        break;
      case 'neutral': this.setStep(0); break;
      case 'park': if (!this.arcade()) tram.eq.park(); break; // the brake pedal's ratchet (arcade parks by itself)
      case 'doors': game.toggleDoors(); break;
      case 'frontDoor': game.toggleFrontDoor(); break; // (Dveře I, the front door alone; not Shift+D: the dead-man pedal is a held Shift)
      case 'bell': game.ringBell(); break;
      case 'crowbar': game.crowbar(); break;
      case 'heatSaloon': game.setHeating('saloon'); break;
      case 'heatCab': game.setHeating('cab'); break;
      case 'heatFlap': game.setHeating('flap'); break;
    }
    if (this.command() > 0 && prev <= 0 && game.doorState !== 'closed') {
      if (this.arcade()) tram.eq.lever = 0;
      P.emit('warning');
      if (!game.prompted?.has('doors')) game.msg(t('msg.closeDoors', { key: keyOf('doors') }), 'warn'); // (a prompt says it already, #1450)
    }
    if (this.command() !== prev) P.emit(this.command() > prev ? 'notch.up' : 'notch.down');
    this.leverHeard = tram.eq.lever;
  }

  // a held action's key let go (RELEASED), or a touch pedal's step (`pedal`). The finger can lift while paused, or after
  // the game has returned to its menu.
  release({ act = null, pedal = false }) {
    const P = this.host, input = this.input;
    if (pedal && P.game && !P.pilot && this.command() !== -6) this.setStep(0, true);
    if (act === 'emergency') this.emergencyHeld = false;
    if (act === 'mainStart') P.tram?.eq.releaseMain();
    if (act === 'sand') input.sand = false;
    if (act === 'cutout') input.cutout = false;
    if (act === 'switchBtn') input.switchBtn = false;
    // (the emergency stop let go: brake step 5; in Simple controls 0 as after N, or brake step 5 while S is held)
    if (act === 'emergency' && P.tram && this.command() === -6) { if (this.arcade()) P.tram.eq.emergency(false); else this.setStep(-5); }
    const dir = { drive: 1, brake: -1 }[act];
    if (dir && P.game && this.arcade() && P.tram.eq.held === dir) P.tram.eq.press(0); // (let go: back to 0, #837)
    if (dir && this.pedalKey) this.pedalKey = null;
  }

  // the dead-man pedal's key held or let go; a gamepad there or gone
  foot(on) { this.shiftHeld = on; }
  pad(on) { this.padOn = on; }

  // the page lost the focus: a held key's keyup never comes, the lever goes back, and the game pauses but on the autopilot
  blur() {
    const P = this.host;
    if (P.game && P.tram.eq.held) P.tram.eq.press(0);
    P.tram?.eq.releaseMain();
    this.emergencyHeld = false;
    this.pedalReady = false;
    this.releasePedals();
    if (P.game && !P.game.finished && !P.pilot) P.game.paused = true;
  }

  // the physical pedals as polled: { index, drive, brake } or null (none there); `blocked`: something on the page holds
  // the controls (a menu, a form, inspect mode, a hidden tab)
  pedals(sample, blocked = false) {
    const P = this.host, game = P.game, eq = P.tram?.eq;
    const slot = sample?.index ?? null;
    if (slot !== this.pedalSlot) {
      this.releasePedals();
      this.pedalSlot = slot;
      this.pedalReady = false;
    }
    if (!sample || eq?.mode !== 'advanced' || !eq.pressPedals || !game || game.paused || game.finished
      || P.pilot || this.emergencyHeld || blocked) {
      this.releasePedals();
      this.pedalReady = false;
      return;
    }
    if (!sample.drive && !sample.brake) {
      this.releasePedals();
      this.pedalReady = true;
      return;
    }
    if (!this.pedalReady) return;
    if (!this.pedalEquipment && eq.parked && sample.drive && !sample.brake) this.parkedWarn();
    this.pedalKey = null;
    this.pedalEquipment = eq;
    eq.pressPedals(sample.drive, sample.brake);
  }

  // the menu's controls changed: the driver's from where they next take over
  mode(m) { this.asked = m; }

  // a message of the page's among the game's (the lamps' switch, a gamepad found)
  say(text, kind, ttl) { this.host.game?.msg(text, kind, ttl); }

  // ------------------------------------------------------------------ what they do
  arcade() { return this.host.tram.eq.mode === 'arcade'; }
  // what the driver has set: the lever (arcade, the helper moves the pedals on the next step) or the pedals' step
  command() { return this.arcade() ? this.host.tram.eq.lever : this.host.tram.notch; }
  // (taken over from the autopilot no hand is on the lever: it is on 0, as let go, unless the key that took over holds it)
  takeOver() {
    const tram = this.host.tram;
    tram.eq.mode = this.asked ?? tram.eq.mode;
    tram.eq.setLever(Math.max(-5, Math.min(5, tram.notch)));
    tram.eq.press(0);
    this.leverHeard = tram.eq.lever;
  }
  control(dir, repeat) {
    const eq = this.host.tram.eq;
    if (this.arcade()) { if (!repeat) eq.press(dir); return; } // (the key's repeat is the lever's own, at its rate)
    if (dir > 0 && eq.parked && eq.pedal.brake === 0) this.parkedWarn();
    if (!repeat) { eq.tap(dir); this.pedalKey = { dir, t: 0 }; }
  }
  // advanced: drive asked for while the ratchet holds the brake does nothing; say why (a tester and the maintainer's own try
  // with a pad were held by it, maintainer, 2026-11-14)
  parkedWarn() {
    const text = t('msg.parked'), game = this.host.game;
    if (game.messages.some((m) => m.text === text)) return;
    this.host.emit('warning');
    game.msg(text, 'warn', 4);
  }
  setStep(n, now = false) {
    const eq = this.host.tram.eq;
    if (this.arcade()) eq.setLever(n);
    else if (n > 0 && eq.parked) this.parkedWarn();
    else if (now) eq.pressTo(n);
    else eq.setStep(n);
  }
  releasePedals() {
    this.pedalEquipment?.pressPedals(0, 0);
    this.pedalEquipment = null;
  }

  // a new shift: no pedal key held, the lever's step heard
  reset() {
    this.releasePedals();
    this.pedalReady = false;
    this.emergencyHeld = false;
    this.pedalKey = null;
    this.leverHeard = this.host.tram.eq.lever;
  }
  // each game step h (s): a W / S held in advanced controls moves the pedal on
  hold(h) {
    const P = this.host, k = this.pedalKey;
    if (k && !P.pilot && !P.game.paused && (k.t += h) > 0.35) P.tram.eq.hold(k.dir, h);
  }
  // each frame: the steps the sprung lever took, held or let go, click
  leverClicks() {
    const eq = this.host.tram.eq;
    if (this.arcade() && eq.lever !== this.leverHeard) { this.host.emit(eq.lever > this.leverHeard ? 'notch.up' : 'notch.down'); this.leverHeard = eq.lever; }
  }
}
