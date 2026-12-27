// SPDX-License-Identifier: AGPL-3.0-or-later
// A gamepad (#592): the standard layout (Xbox and PlayStation pads), read every frame and sent as the keyboard's
// key events, as the touch buttons are (src/touch.js), so src/input.js keeps one control path. The triggers set the
// steps by how far they are pressed (the right one drive, the left one brake, the left over the right), in advanced
// controls the pedal on the step at once (tr37.js pressTo); a trigger
// sends a step only when its step changes, so the keyboard works beside a pad at rest. While a pad is connected the
// dead-man pedal counts as held (src/input.js: a button held all shift tires the hand). Its mapping is in README.md.

import { getPedalCalibration, g29Layout, pedalDevice, pedalSample } from './pedals.js';

// standard-layout button index → [key, code]; every one is held: keydown on press, keyup on release
// (exported: the menu's Controls tab draws the pad from it, src/menu.js)
export const BUTTONS = {
  0: ['d', 'KeyD'],          // A / ✕: doors
  1: ['b', 'KeyB'],          // B / ○: bell
  2: ['a', 'KeyA'],          // X / □: sand
  3: ['r', 'KeyR'],          // Y / △: the parking brake on and off (advanced controls), away from the brake trigger
  4: [' ', 'Space'],         // LB / L1: emergency and track brakes, beside the brake trigger for a finger that brakes
                             // on it (maintainer, 2026-11-14)
  5: ['g', 'KeyG'],          // RB / R1: look closer
  8: ['v', 'KeyV'],          // Back / Share: cab or outside view
  9: ['p', 'KeyP'],          // Start / Options: pause
  10: ['z', 'KeyZ'],         // L3: mirror
  12: ['w', 'KeyW'],         // D-pad up: a step towards drive
  13: ['s', 'KeyS'],         // D-pad down: a step towards brake
  14: [',', 'Comma'],        // D-pad left: indicators left
  15: ['.', 'Period'],       // D-pad right: indicators right
};
// held W / S repeat as a held key does: after 0.4 s, every 0.15 s
const REPEAT = new Set([12, 13]), DELAY = 0.4, EVERY = 0.15;
export const LT = 6, RT = 7;
// a standard-layout pad's buttons by name (the menu's Controls tab, src/menu.js; the help over the drive,
// src/controlsHelp.js; a prompt's control, src/controlName.js)
export const PAD_NAME = { 0: 'A', 1: 'B', 2: 'X', 3: 'Y', 4: 'LB', 5: 'RB', 8: 'Back', 9: 'Start', 10: 'L3', 12: '▲', 13: '▼', 14: '◀', 15: '▶', [LT]: 'LT', [RT]: 'RT' };
const STEPS = 5;
// a trigger's step: step n from (n - 1) / 5 + 0.06 of its travel, back below n - 1 only under (n - 1) / 5 + 0.01, so a
// trigger held at a step's edge doesn't flicker between two
export function trigStep(v, cur) {
  let n = cur;
  while (n < STEPS && v >= n / STEPS + 0.06) n++;
  while (n > 0 && v < (n - 1) / STEPS + 0.01) n--;
  return n;
}

export class Gamepad {
  constructor({ onConnect, onLook, onPedals } = {}) {
    this.pads = new Map(); // index → { down: Map(button → { h: held s, next: next repeat }), drive, brake, cmd, look }
    this.onConnect = onConnect;
    this.onPedals = onPedals;
    this.onLook = onLook; // (x): the right stick across, -1 left to 1 right, 0 in its dead zone
    this.last = null;
    window.addEventListener('gamepadconnected', (e) => { this.onConnect?.(e.gamepad.id); });
    window.addEventListener('gamepaddisconnected', (e) => this.release(e.gamepad.index));
    if (navigator.getGamepads) requestAnimationFrame((t) => this.frame(t));
  }

  get active() { return this.pads.size > 0; }

  send(type, key, code, extra = {}, pad = false) {
    const e = new KeyboardEvent(type, { key, code, bubbles: true, ...extra });
    if (pad) e.pad = true; // (a trigger: advanced controls put the pedal on the step at once, src/input.js)
    window.dispatchEvent(e);
  }

  // a pad gone: whatever it held is let go
  release(i) {
    const p = this.pads.get(i);
    if (!p) return;
    for (const b of p.down.keys()) this.send('keyup', ...BUTTONS[b]);
    if (p.look) this.onLook?.(0);
    this.pads.delete(i);
  }

  frame(now) {
    requestAnimationFrame((t) => this.frame(t));
    const dt = this.last === null ? 0 : Math.min(0.1, (now - this.last) / 1000);
    this.last = now;
    let list;
    try { list = navigator.getGamepads(); } catch { this.onPedals?.(null); return; }
    let calibrated = null, g29 = null;
    const calibration = getPedalCalibration();
    for (const g of list) {
      if (!g?.connected) continue;
      if (calibration && pedalDevice(g) === calibration.device) {
        this.release(g.index);
        calibrated ??= pedalSample(g, calibration);
        continue;
      }
      if (g.mapping !== 'standard') {
        const layout = g29Layout(g);
        if (layout) g29 ??= pedalSample(g, layout);
        continue;
      }
      let p = this.pads.get(g.index);
      if (!p) this.pads.set(g.index, (p = { down: new Map(), drive: 0, brake: 0, cmd: 0, look: 0 }));
      this.poll(g, p, dt);
    }
    this.onPedals?.(calibrated ?? g29);
  }

  poll(g, p, dt) {
    const B = g.buttons;
    for (const [i, [key, code]] of Object.entries(BUTTONS)) {
      const b = +i, on = !!B[b]?.pressed, held = p.down.get(b);
      if (on && held === undefined) { p.down.set(b, { h: 0, next: DELAY }); this.send('keydown', key, code); }
      else if (on) {
        held.h += dt;
        if (REPEAT.has(b) && held.h >= held.next) { held.next += EVERY; this.send('keydown', key, code, { repeat: true }); }
      } else if (held !== undefined) { p.down.delete(b); this.send('keyup', key, code); }
    }
    // the triggers: a drive or brake step, sent as the number keys (with Shift a brake step, 0 both pedals released)
    p.drive = trigStep(B[RT]?.value ?? 0, p.drive);
    p.brake = trigStep(B[LT]?.value ?? 0, p.brake);
    const cmd = p.brake ? -p.brake : p.drive;
    if (cmd !== p.cmd) {
      p.cmd = cmd;
      const n = Math.abs(cmd), ev = { shiftKey: cmd < 0 };
      this.send('keydown', String(n), `Digit${n}`, ev, true);
      this.send('keyup', String(n), `Digit${n}`, ev);
    }
    // the right stick across: the head turned in proportion (maintainer, 2026-11-14), nothing in a dead zone of 0.15 (a stick at rest drifts)
    const raw = g.axes[2] ?? 0, x = Math.abs(raw) < 0.15 ? 0 : Math.sign(raw) * (Math.abs(raw) - 0.15) / 0.85;
    if (x !== p.look) { p.look = x; this.onLook?.(x); }
  }
}
