// SPDX-License-Identifier: AGPL-3.0-or-later
// The driver's controls (src/main.js's until #421): the keys (src/keys.js says which action a key is), and the touch
// buttons and the gamepad, which send the same key events (src/touch.js, src/gamepad.js): one control path. What is held
// (input: the dead-man pedal, the sand, the cut-out and the switch button) the loop gives the game each step; the
// lever's and the pedals' steps go to the tram's equipment (src/tr37.js) at once. The view's keys set the view the cameras
// ease towards (src/cameras.js), and the mouse and fingers turn the outside view's orbit.
import { Autopilot } from './autopilot.js';
import { actionOf, keyOf } from './keys.js';
import { t } from './i18n.js';
import { ZOOM, ORBIT_EL, lookMax } from './cameras.js';

const $ = (id) => document.getElementById(id);

// The controls (#221): 'arcade' moves a sprung lever (W / S held step it on, let go it is on 0 as after N, #837; the
// number keys set a step) and a helper works the pedals; 'advanced' moves the pedals (a tap to the next step's angle, held on at
// 20°/s) and the ratchet (R) is the driver's
export function controlMode() { return $('optControls').value === 'advanced' ? 'advanced' : 'arcade'; }

export class Controls {
  // page: what the page holds now (getters): the shift's game, tram, traffic and run, the autopilot (also set here), the
  // feedback form (reporter) and inspect mode; view: the cameras' (src/cameras.js); lamps: our tram's (src/main.js);
  // audio: the tram's sound; camera, canvas: the page's; debugOverlay: src/debugOverlay.js
  constructor(page, { view, lamps, audio, camera, canvas, debugOverlay }) {
    Object.assign(this, { page, view, lamps, audio, camera });
    this.input = { deadman: false, sand: false, cutout: false, switchBtn: false };
    this.shiftHeld = false; // the dead-man pedal: Shift held, or a gamepad connected (holding a button all shift tires the hand, maintainer, 2026-11-14)
    this.pedalKey = null; // advanced: a held W / S moves the pedal on after 0.35 s
    this.pedalSlot = null;
    this.pedalReady = false;
    this.pedalEquipment = null; // equipment currently commanded by the physical pedals
    this.emergencyHeld = false;
    this.leverHeard = 0; // arcade: the lever's step last clicked (the steps it takes held or let go click in the loop)
    const P = page, input = this.input;
    window.addEventListener('keydown', (e) => {
      const game = P.game, reporter = P.reporter, inspect = P.inspect;
      if (!game || !$('menu').classList.contains('hidden') || reporter.isOpen) return;
      const tram = P.tram;
      const k = e.key.toLowerCase(), act = actionOf(k); // (the action: src/keys.js, the table the menu lists)
      // (the feedback form over the results and the city's end screen too, #1261; every other key stops at them)
      if (act === 'report' && !e.repeat) { e.preventDefault(); reporter.open(); return; }
      if (game.finished || !$('results').classList.contains('hidden')) return;
      // dev overlay of signals, stop lines, conflicts and platforms (src/debugOverlay.js; ?debug shows it at the start)
      if (act === 'debug' && !e.repeat) { e.preventDefault(); debugOverlay.toggle(game, P.traffic, P.run.gameView); return; }
      // dev inspect mode (src/inspect.js): its keys first
      if (inspect.active ? inspect.key(e) : act === 'inspect' && !e.repeat && (inspect.toggle(true), true)) return;
      if (act === 'autopilot' && !e.repeat) {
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
      if (cab) {
        e.preventDefault();
        if (game.paused || e.repeat) return;
      }
      // touching the controller or the doors takes over from the autopilot
      if (P.pilot && (cab || ['drive', 'brake', 'emergency', 'neutral', 'doors', 'frontDoor', 'park'].includes(act) || /^Digit[0-5]$/.test(e.code))) {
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
      if (e.key === 'Shift') this.shiftHeld = true;
      if (act === 'sand') input.sand = true;
      if (act === 'cutout') input.cutout = true;     // heating cut-out button (pass a contact coasting in winter)
      if (act === 'switchBtn') input.switchBtn = true;  // "Výhybka" button: current through the contact
      if (['drive', 'brake', 'emergency'].includes(act)) e.preventDefault();
      if (act === 'pause') { game.paused = !game.paused; return; }
      if (act === 'zoom') { view.zoomTarget = ZOOM; return; }   // held: look closer (also while paused, to read a sign)
      if (act === 'lights' && !e.repeat) { // the high beams: held a flash, with Shift on and off
        if (e.shiftKey) { lamps.high = !lamps.high; game.msg(t(lamps.high ? 'msg.highOn' : 'msg.highOff'), 'info', 2); } else lamps.held = true;
      }
      if (game.paused) return;
      if (e.repeat && act !== 'drive' && act !== 'brake') return;
      const prev = this.command();
      // number keys: a drive step, with Shift a brake step, 0 both pedals released
      const digit = /^Digit[0-5]$/.test(e.code) ? +e.code.slice(5) : null;
      // (a gamepad's trigger, e.pad: the pedal on the step at once, src/gamepad.js)
      if (digit !== null && !e.repeat) this.setStep(e.shiftKey ? -digit : digit, e.pad || e.pedal);
      switch (act) {
        case 'exterior':
          lamps.night = !lamps.night;
          game.msg(t(lamps.night ? 'msg.night' : 'msg.day'), 'info', 2);
          break;
        case 'drive': this.control(+1, e.repeat); break;
        case 'brake': this.control(-1, e.repeat); break;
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
        case 'lookLeft': view.lookTarget = lookMax(camera).left; break;    // look out of the left window
        case 'lookRight': view.lookTarget = -lookMax(camera).right; break; // look right, at the front door
        case 'mirror': view.mirrorOn = !view.mirrorOn; document.body.classList.toggle('nomirror', !view.mirrorOn); break;
        case 'heatSaloon': game.setHeating('saloon'); break;
        case 'heatCab': game.setHeating('cab'); break;
        case 'heatFlap': game.setHeating('flap'); break;
        case 'view': view.chase = !view.chase; document.body.classList.toggle('chase', view.chase); break;
        case 'mute': audio.setMuted(!audio.muted); break;
      }
      // the indicators' switch (by the keys' places, the same on Czech and English keyboards; the touch buttons' by their
      // names): on until switched off
      const side = { Comma: 'left', Period: 'right', Slash: 'hazard' }[e.code] ?? (e.code ? null : { ',': 'left', '.': 'right', '/': 'hazard' }[e.key]);
      if (side) { lamps.indicate = lamps.indicate === side ? null : side; game.msg(t(`msg.ind.${lamps.indicate ?? 'off'}`), 'info', 2); }
      if (this.command() > 0 && prev <= 0 && game.doorState !== 'closed') {
        if (this.arcade()) tram.eq.lever = 0;
        audio.emit('warning');
        if (!game.prompted?.has('doors')) game.msg(t('msg.closeDoors', { key: keyOf('doors') }), 'warn'); // (a prompt says it already, #1450)
      }
      if (this.command() !== prev) audio.emit(this.command() > prev ? 'notch.up' : 'notch.down');
      this.leverHeard = tram.eq.lever;
    });
    // a held key whose keyup never comes (the window lost focus) lets the view go back, and the lever
    window.addEventListener('blur', () => { view.zoomTarget = 1; if (P.game && P.tram.eq.held) P.tram.eq.press(0); });
    window.addEventListener('keyup', (e) => {
      // The finger can lift while paused, or after the game has returned to its menu.
      if (e.pedal && P.game && !P.pilot && this.command() !== -6) this.setStep(0, true);
      if (e.key === 'Shift') this.shiftHeld = false;
      const au = actionOf(e.key);
      if (au === 'emergency') this.emergencyHeld = false;
      if (au === 'mainStart') P.tram?.eq.releaseMain();
      if (au === 'sand') input.sand = false;
      if (au === 'cutout') input.cutout = false;
      if (au === 'switchBtn') input.switchBtn = false;
      if (au === 'lookLeft' || au === 'lookRight') view.lookTarget = 0;
      if (au === 'zoom') view.zoomTarget = 1;
      if (au === 'lights') lamps.held = false;
      // (the emergency stop let go: brake step 5; in Simple controls 0 as after N, or brake step 5 while S is held)
      if (au === 'emergency' && this.command() === -6) { if (this.arcade()) P.tram.eq.emergency(false); else this.setStep(-5); }
      const dir = { drive: 1, brake: -1 }[au];
      if (dir && P.game && this.arcade() && P.tram.eq.held === dir) P.tram.eq.press(0); // (let go: back to 0, #837)
      if (dir && this.pedalKey) this.pedalKey = null;
    });
    window.addEventListener('blur', () => {
      P.tram?.eq.releaseMain();
      this.emergencyHeld = false;
      this.pedalReady = false;
      this.releasePedals();
      if (P.game && !P.game.finished && !P.pilot) { P.game.paused = true; audio.setActive(false); }
    }); // keep riding on autopilot
    cameraDrag(canvas, view, camera, () => P.game && !P.inspect.active && !window.freeCam);
  }

  arcade() { return this.page.tram.eq.mode === 'arcade'; }
  // what the driver has set: the lever (arcade, the helper moves the pedals on the next step) or the pedals' step
  command() { return this.arcade() ? this.page.tram.eq.lever : this.page.tram.notch; }
  // (taken over from the autopilot no hand is on the lever: it is on 0, as let go, unless the key that took over holds it)
  takeOver() {
    const tram = this.page.tram;
    tram.eq.mode = controlMode();
    tram.eq.setLever(Math.max(-5, Math.min(5, tram.notch)));
    tram.eq.press(0);
    this.leverHeard = tram.eq.lever;
  }
  control(dir, repeat) {
    const eq = this.page.tram.eq;
    if (this.arcade()) { if (!repeat) eq.press(dir); return; } // (the key's repeat is the lever's own, at its rate)
    if (dir > 0 && eq.parked && eq.pedal.brake === 0) this.parkedWarn();
    if (!repeat) { eq.tap(dir); this.pedalKey = { dir, t: 0 }; }
  }
  // advanced: drive asked for while the ratchet holds the brake does nothing; say why (a tester and the maintainer's own try
  // with a pad were held by it, maintainer, 2026-11-14)
  parkedWarn() {
    const text = t('msg.parked'), game = this.page.game;
    if (game.messages.some((m) => m.text === text)) return;
    this.audio.emit('warning');
    game.msg(text, 'warn', 4);
  }
  setStep(n, now = false) {
    const eq = this.page.tram.eq;
    if (this.arcade()) eq.setLever(n);
    else if (n > 0 && eq.parked) this.parkedWarn();
    else if (now) eq.pressTo(n);
    else eq.setStep(n);
  }

  releasePedals() {
    this.pedalEquipment?.pressPedals(0, 0);
    this.pedalEquipment = null;
  }

  physicalPedals(sample) {
    const P = this.page, game = P.game, eq = P.tram?.eq;
    const slot = sample?.index ?? null;
    if (slot !== this.pedalSlot) {
      this.releasePedals();
      this.pedalSlot = slot;
      this.pedalReady = false;
    }
    if (!sample || eq?.mode !== 'advanced' || !eq.pressPedals || !game || game.paused || game.finished
      || P.pilot || P.inspect.active || P.reporter.isOpen || this.emergencyHeld || document.hidden
      || !$('menu').classList.contains('hidden') || !$('results').classList.contains('hidden')) {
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

  // a new shift: no pedal key held, the lever's step heard
  reset() {
    this.releasePedals();
    this.pedalReady = false;
    this.emergencyHeld = false;
    this.pedalKey = null;
    this.leverHeard = this.page.tram.eq.lever;
  }
  // each game step h (s): a W / S held in advanced controls moves the pedal on
  hold(h) {
    const P = this.page, k = this.pedalKey;
    if (k && !P.pilot && !P.game.paused && (k.t += h) > 0.35) P.tram.eq.hold(k.dir, h);
  }
  // each frame: the steps the sprung lever took, held or let go, click
  leverClicks() {
    const eq = this.page.tram.eq;
    if (this.arcade() && eq.lever !== this.leverHeard) { this.audio.emit(eq.lever > this.leverHeard ? 'notch.up' : 'notch.down'); this.leverHeard = eq.lever; }
  }
}

// Only fingers starting on the glass count. A thumb holding a pedal never starts a pinch.
// The cab springs back when the last finger lifts. Outside, keep the orbit until a double tap.
function cameraDrag(canvas, view, camera, active) {
  const ptr = new Map(), orbit = view.orbit;
  const on = () => active() && (view.chase || document.body.classList.contains('touch'));
  let pinch = null, outside;
  const reset = () => {
    if (ptr.size && !outside) { view.lookTarget = view.tiltTarget = 0; view.zoomTarget = 1; }
    ptr.clear();
    pinch = null;
  };
  canvas.addEventListener('pointerdown', (e) => {
    if (!on() || ptr.size >= 2) return;
    outside = view.chase;
    ptr.set(e.pointerId, { x: e.clientX, y: e.clientY });
    canvas.setPointerCapture(e.pointerId);
    if (ptr.size === 2) {
      const [a, b] = ptr.values();
      pinch = Math.hypot(a.x - b.x, a.y - b.y);
    }
  });
  canvas.addEventListener('pointermove', (e) => {
    const p = ptr.get(e.pointerId);
    if (!p) return;
    if (!on() || outside !== view.chase) { reset(); return; }
    const dx = e.clientX - p.x, dy = e.clientY - p.y;
    p.x = e.clientX; p.y = e.clientY;
    if (ptr.size === 2) {
      const [a, b] = ptr.values(), d = Math.hypot(a.x - b.x, a.y - b.y);
      if (d && pinch) {
        if (outside) orbit.k = Math.max(.3, Math.min(4, orbit.k * pinch / d));
        else view.zoomTarget = Math.min(ZOOM, Math.max(1, view.zoomTarget * d / pinch));
      }
      pinch = d;
    } else if (outside) {
      orbit.yaw -= dx * .006;
      orbit.pitch = Math.max(.03 - ORBIT_EL, Math.min(1.45 - ORBIT_EL, orbit.pitch + dy * .004));
    } else {
      const m = lookMax(camera);
      view.lookTarget = Math.min(m.left, Math.max(-m.right, view.lookTarget + dx / (innerWidth * .28 * view.zoom)));
      view.tiltTarget = Math.max(-.55, Math.min(.55, view.tiltTarget + dy / (innerHeight * .55 * view.zoom)));
    }
    if (outside) orbit.drag = .3;
  });
  const up = (e) => {
    if (!ptr.has(e.pointerId)) return;
    if (ptr.size === 1) reset(); else ptr.delete(e.pointerId);
  };
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) canvas.addEventListener(event, up);
  for (const event of ['blur', 'resize', 'pagehide']) window.addEventListener(event, reset);
  canvas.addEventListener('wheel', (e) => { if (!active() || !view.chase) return; e.preventDefault(); orbit.k = Math.max(0.3, Math.min(4, orbit.k * Math.exp(e.deltaY * 0.001))); orbit.drag = 0.3; }, { passive: false });
  canvas.addEventListener('dblclick', () => { if (active() && view.chase) Object.assign(orbit, { yaw: 0, pitch: 0, k: 1 }); });
  canvas.addEventListener('contextmenu', (e) => { if (active() && view.chase) e.preventDefault(); });
}
