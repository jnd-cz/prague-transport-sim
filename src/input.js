// SPDX-License-Identifier: AGPL-3.0-or-later
// The driver's controls (src/main.js's until #421): the keys (src/keys.js says which action a key is), and the touch
// buttons and the gamepad, which send the same key events (src/touch.js, src/gamepad.js): one control path. What a key
// does to the tram and the game goes as a command (src/cabCommands.js): the line game's applied at once, the city's sent
// to its simulation (#37). The view's keys set the view the cameras ease towards (src/cameras.js), the lamps' the lamps,
// and the mouse and fingers turn the outside view's orbit.
import { Cab, PRESSED, RELEASED } from './cabCommands.js';
import { actionOf } from './keys.js';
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
  // audio: the tram's sound; camera, canvas: the page's; debugOverlay: src/debugOverlay.js; cab, send(name, ...args): the
  // driver's hand and the way a command takes to it (the city's); without them its own, applied at once
  constructor(page, { view, lamps, audio, camera, canvas, debugOverlay, cab = null, send = null }) {
    this.cab = cab ?? new Cab({ get game() { return page.game; }, get tram() { return page.tram; }, get pilot() { return page.pilot; }, set pilot(p) { page.pilot = p; },
      emit: (e) => audio.emit(e) });
    this.to = send ?? ((name, ...args) => this.cab[name](...args));
    const P = page, say = (text, kind, ttl) => this.send('say', text, kind, ttl);
    this.noPedals = false; // (the last poll had no pedals: another without them says nothing new)
    this.held = () => P.inspect.active || P.reporter.isOpen || document.hidden || !$('menu').classList.contains('hidden') || !$('results').classList.contains('hidden');
    window.addEventListener('keydown', (e) => {
      const game = P.game, reporter = P.reporter, inspect = P.inspect;
      if (!game || !$('menu').classList.contains('hidden') || reporter.isOpen) return;
      const k = e.key.toLowerCase(), act = actionOf(k); // (the action: src/keys.js, the table the menu lists)
      // (the feedback form over the results and the city's end screen too, #1261; every other key stops at them)
      if (act === 'report' && !e.repeat) { e.preventDefault(); reporter.open(); return; }
      if (game.finished || !$('results').classList.contains('hidden')) return;
      // dev overlay of signals, stop lines, conflicts and platforms (src/debugOverlay.js; ?debug shows it at the start)
      if (act === 'debug' && !e.repeat) { e.preventDefault(); debugOverlay.toggle(game, P.traffic, P.run.gameView); return; }
      // dev inspect mode (src/inspect.js): its keys first
      if (inspect.active ? inspect.key(e) : act === 'inspect' && !e.repeat && (inspect.toggle(true), true)) return;
      if (['mainOff', 'mainRun', 'mainStart', 'forward', 'directionZero', 'reverse', 'rescue', 'drive', 'brake', 'emergency'].includes(act)) e.preventDefault();
      if (e.key === 'Shift') this.send('foot', true);
      // number keys: a drive step, with Shift a brake step, 0 both pedals released
      // (a gamepad's trigger, e.pad: the pedal on the step at once, src/gamepad.js)
      const digit = /^Digit[0-5]$/.test(e.code) ? +e.code.slice(5) : null;
      if (PRESSED.has(act) || digit !== null) this.send('press', { act, digit, repeat: e.repeat, shift: e.shiftKey, now: !!(e.pad || e.pedal) });
      if (act === 'pause' || (act === 'autopilot' && !e.repeat)) return;
      if (act === 'zoom') { view.zoomTarget = ZOOM; return; }   // held: look closer (also while paused, to read a sign)
      if (act === 'lights' && !e.repeat) { // the high beams: held a flash, with Shift on and off
        if (e.shiftKey) { lamps.high = !lamps.high; say(t(lamps.high ? 'msg.highOn' : 'msg.highOff'), 'info', 2); } else lamps.held = true;
      }
      if (game.paused || e.repeat) return;
      switch (act) {
        case 'exterior':
          lamps.night = !lamps.night;
          say(t(lamps.night ? 'msg.night' : 'msg.day'), 'info', 2);
          break;
        case 'lookLeft': view.lookTarget = lookMax(camera).left; break;    // look out of the left window
        case 'lookRight': view.lookTarget = -lookMax(camera).right; break; // look right, at the front door
        case 'mirror': view.mirrorOn = !view.mirrorOn; document.body.classList.toggle('nomirror', !view.mirrorOn); break;
        case 'view': view.chase = !view.chase; document.body.classList.toggle('chase', view.chase); break;
        case 'mute': audio.setMuted(!audio.muted); break;
      }
      // the indicators' switch (by the keys' places, the same on Czech and English keyboards; the touch buttons' by their
      // names): on until switched off
      const side = { Comma: 'left', Period: 'right', Slash: 'hazard' }[e.code] ?? (e.code ? null : { ',': 'left', '.': 'right', '/': 'hazard' }[e.key]);
      if (side) { lamps.indicate = lamps.indicate === side ? null : side; say(t(`msg.ind.${lamps.indicate ?? 'off'}`), 'info', 2); }
    });
    window.addEventListener('keyup', (e) => {
      const au = actionOf(e.key);
      if (e.key === 'Shift') this.send('foot', false);
      if (e.pedal || RELEASED.has(au)) this.send('release', { act: RELEASED.has(au) ? au : null, pedal: !!e.pedal });
      if (au === 'lookLeft' || au === 'lookRight') view.lookTarget = 0;
      if (au === 'zoom') view.zoomTarget = 1;
      if (au === 'lights') lamps.held = false;
    });
    // a held key whose keyup never comes (the window lost focus) lets the view go back, and the lever
    window.addEventListener('blur', () => {
      view.zoomTarget = 1;
      const pausing = P.game && !P.game.finished && !P.pilot; // keep riding on autopilot
      this.send('blur');
      if (pausing) audio.setActive(false);
    });
    cameraDrag(canvas, view, camera, () => P.game && !P.inspect.active && !window.freeCam);
  }

  // a command to the cab, after the menu's controls where they changed (the driver's from where they next take over)
  send(name, ...args) {
    this.tell();
    this.to(name, ...args);
  }
  tell() {
    const m = controlMode();
    if (m !== this.cab.asked) this.to('mode', m);
  }

  physicalPedals(sample) {
    if (!sample && this.noPedals) return;
    this.noPedals = !sample;
    this.send('pedals', sample && { index: sample.index, drive: sample.drive, brake: sample.brake }, this.held());
  }

  // (what the line game's loop reads and calls: src/cabCommands.js)
  get input() { return this.cab.input; }
  get shiftHeld() { return this.cab.shiftHeld; }
  reset() { this.cab.reset(); }
  hold(h) { this.cab.hold(h); }
  leverClicks() { this.cab.leverClicks(); }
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
