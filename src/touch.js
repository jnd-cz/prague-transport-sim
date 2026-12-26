// SPDX-License-Identifier: AGPL-3.0-or-later
// Touch pedals, pause and the controls needed on approach (#661). The dashboard and its sheet are in panel.js.
// Full screen is opt-in. Leave orientation to the player, including in the installed app.
import { t } from './i18n.js';

const KEY = 'tram-touch';
const FS_KEY = 'tram-fullscreen'; // '1' yes, '0' no, unset: not asked yet
const STARTS = ['btnStart', 'btnPerfTest', 'btnPerfRef', 'btnFirstDrive', 'btnTakeRide', 'welcomeDrive', 'welcomeRide']; // (the first rides' too, #1450)
const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { /* (no storage) */ } return null; };
const fsElement = () => document.fullscreenElement || document.webkitFullscreenElement || null;
const fsAble = () => !!(document.fullscreenEnabled || document.webkitFullscreenEnabled);
// (shown by default only where the device takes touch: a coarse pointer alone is no touch screen. A desktop Firefox
// showed them at load with navigator.maxTouchPoints 0, the player's note fb-20261118-083538, #675)
const touchDevice = () => navigator.maxTouchPoints > 0 && matchMedia('(pointer: coarse)').matches;
// (started from the home screen: full screen already, the browser's bars gone)
const standalone = () => matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches || navigator.standalone === true;
// The menu lists the gestures and the principal controls, including those on the desk.
export const MAIN = [['s', 'B1–5'], ['w', 'J1–5'], [' ', 'tb.stop'], ['Shift', 'tb.deadman'], ['r', 'tb.park']];
export const SIDE = [['d', 'tb.doors'], ['b', 'tb.bell'], ['a', 'tb.sand'], ['y', 'tb.switch'], ['c', 'tb.cutout'],
  ['g', '🔍'], ['v', 'tb.view'], ['z', 'tb.mirror'], ['p', '⏸']];

// CSS pixels after the browser's safe area. Reflow the controls before their hit areas shrink below 44 px.
// The mirror and pause move inboard independently when the pedals reach them.
export function touchLayout(preference) {
  const b = document.body, style = getComputedStyle(b);
  const inset = (k) => parseFloat(style.getPropertyValue('--safe' + k)) || 0;
  const w = innerWidth - inset('L') - inset('R'), h = innerHeight - inset('T') - inset('B');
  const flat = h < (w < 600 ? 398 : 348) && w >= 380;
  const tight = flat && w < 480, side = tight ? 60 : 74;
  const width = flat ? w - 2 * side : w;
  const narrow = width < 600, centre = width >= 720 && h >= (preference === 'centre' ? 510 : 600) && preference !== 'low';
  const z = Math.min(1, Math.max(0, (width - 720) / 304));
  const height = narrow ? (flat ? 154 : 168) : centre ? Math.round(Math.min(Math.max(186, h * .31), 200 + 40 * z)) : h < 385 ? 108 : 118;
  const pad = centre ? 74 : tight ? 44 : narrow ? 54 : 56;
  const step = Math.max(44, Math.min(centre ? 56 : narrow ? 48 : 46, Math.floor((h - height - 22) / 5)));
  const above = h - (flat ? 0 : height) - 10 - 5 * step;
  const mirror = centre ? 130 : flat ? (tight ? 48 : 72) : narrow ? Math.min(98, w * .22) : 80;
  const left = above < 66 ? pad + 24 : 10, right = above < 24 + mirror * 190 / 150 ? pad + 24 : 12;
  const head = w - left - 46 - right - mirror - 16;
  b.dataset.desk = centre ? 'centre' : narrow ? 'narrow' : 'low';
  b.dataset.hud = head >= 680 ? 'full' : head >= 500 ? 'wide' : head >= 345 ? 'mid' : head >= 260 ? 'clock' : 'stop';
  b.classList.toggle('flatDesk', flat);
  b.classList.toggle('tightDesk', tight);
  b.classList.toggle('shortKeys', flat && (w < 580 || h < 320));
  b.classList.toggle('noVolt', !centre && width < 800);
  b.classList.toggle('noLights', width < 700);
  b.classList.toggle('noFlash', width < 650);
  const sizes = { dashH: height, pad, step, mirror, left, right, head, side, stripH: 5 * step, dial: narrow ? (flat ? 72 : 83) : Math.min(height - 16, centre ? Math.round(w * .22) : 102),
    meterW: centre ? 52 + 18 * z : narrow ? 34 : 39, keysW: centre ? 74 + 18 * z : 59,
    letters: centre ? 11 + 1.5 * z : width < 720 ? 11 : 11.5, knob: centre ? Math.min(13 + 2 * z, (height - 72) / 9) : 12 };
  for (const [k, v] of Object.entries(sizes)) b.style.setProperty('--' + k, v + 'px');
}

function pedal(sign) {
  const prefix = sign > 0 ? 'J' : 'B';
  return `<div class="pedal ${prefix}" data-sign="${sign}">` +
    [1, 2, 3, 4, 5].map((n) => `<button data-step="${sign * n}"><span>${prefix}${n}</span></button>`).join('') + '</div>';
}

// Each pedal captures its own finger. A brake cancels traction until a fresh press.
// Use the same signed steps and immediate pedal travel as a gamepad trigger.
function wire(box) {
  const down = new Map();
  const send = (type, key) => window.dispatchEvent(new KeyboardEvent(type, { key, bubbles: true }));
  let selected = null, emergency = false;
  function select(step) {
    if (selected) selected.classList.remove('down');
    selected = step ? box.querySelector(`[data-step="${step}"]`) : null;
    selected?.classList.add('down');
    const event = new KeyboardEvent(step ? 'keydown' : 'keyup', {
      key: String(Math.abs(step)), code: 'Digit' + Math.abs(step), shiftKey: step < 0, bubbles: true,
    });
    event.pedal = true;
    window.dispatchEvent(event);
  }
  function lift(id) {
    const b = down.get(id);
    if (!b) return;
    down.delete(id);
    if (b.sign) {
      if (!emergency) select(0);
      else { selected?.classList.remove('down'); selected = null; }
    } else {
      b.classList.remove('down');
      send('keyup', b.dataset.k);
    }
  }
  function release() { for (const id of down.keys()) lift(id); emergency = false; }
  function cancelDrive() {
    for (const [id, b] of down) if (b.sign > 0) lift(id);
  }
  const brake = () => [...down.values()].find((b) => b.sign < 0);
  window.addEventListener('keydown', (e) => {
    if (e.key === ' ' && !e.repeat) { cancelDrive(); emergency = true; }
    if (e.key.toLowerCase() === 'n' && !emergency) {
      for (const [id, b] of down) if (b.sign) lift(id);
    }
    if (['p', 'P', 'Escape', 'F9'].includes(e.key)) release();
  }, true);
  window.addEventListener('keyup', (e) => {
    if (e.key !== ' ' || !emergency) return;
    emergency = false;
    const b = brake();
    if (b) { b.n = 5; select(-5); }
  });
  box.addEventListener('pointerdown', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    e.preventDefault();
    const p = b.closest('.pedal');
    if (p) {
      const sign = +p.dataset.sign, n = Math.abs(+b.dataset.step);
      if (sign > 0 && (emergency || brake())) return;
      if ([...down.values()].some((v) => v.sign === sign)) return;
      if (sign < 0) cancelDrive();
      down.set(e.pointerId, { sign, n, rect: p.getBoundingClientRect() });
      if (!emergency) select(sign * n);
    } else {
      if (b.classList.contains('down')) return;
      if (b.hasAttribute('data-hold')) {
        down.set(e.pointerId, b);
        b.classList.add('down');
      }
      send('keydown', b.dataset.k);
      if (!b.hasAttribute('data-hold')) send('keyup', b.dataset.k);
    }
    try { b.setPointerCapture(e.pointerId); } catch { lift(e.pointerId); }
  });
  box.addEventListener('pointermove', (e) => {
    const b = down.get(e.pointerId);
    if (!b?.sign || emergency) return;
    const f = (b.rect.bottom - e.clientY) * 5 / b.rect.height;
    if (f >= b.n - 1.1 && f < b.n + .1) return; // a tenth of a step of hysteresis
    const n = Math.max(1, Math.min(5, Math.floor(f) + 1));
    if (n !== b.n) { b.n = n; select(b.sign * n); }
  });
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) box.addEventListener(event, (e) => lift(e.pointerId));
  box.addEventListener('contextmenu', (e) => e.preventDefault());
  for (const event of ['blur', 'resize', 'pagehide']) window.addEventListener(event, release);
  document.addEventListener('visibilitychange', release);
  return release;
}

export class TouchControls {
  constructor({ deadman, city = false }) {
    this.deadman = deadman; // () => the dead-man option is on: a held button for Shift
    this.city = city;
    let on;
    try { on = localStorage.getItem(KEY); } catch { /* (no storage) */ }
    this.set(on === null || on === undefined ? touchDevice() : on === '1', false);
    const css = document.createElement('style');
    css.textContent = `
#touch { display: none; position: fixed; inset: 0; pointer-events: none; z-index: 6; user-select: none; -webkit-user-select: none }
body.touch.shift #touch { display: block }
body.touch #rpBtn { display: none !important }
.tbToggle { position: fixed; top: 8px; left: 8px; z-index: 11; font-size: 18px; padding: 6px 9px }
/* (switched on: the menu says so, so a desktop that once switched them on can tell why they show, #675) */
.tbToggle.on { background: rgba(44,107,55,.9); border: 1px solid rgba(170,230,180,.8); border-radius: 6px }
body.shift .tbToggle { display: none }
/* (a touch screen with the controls switched off has no pause and no way back to them: 🎮 stays in the shift, the
   maintainer's phone in landscape, #485) */
@media (pointer: coarse) { body.shift:not(.touch) .tbToggle:not(.fs) { display: block } }
/* (⛶ at the other corner: beside 🎮, a tap meant for full screen switched the controls off) */
.tbToggle.fs { left: auto; right: 8px }
#fsAsk { position: fixed; top: 8px; left: 56px; right: 56px; z-index: 11; display: none; gap: 8px; align-items: center; flex-wrap: wrap;
  background: rgba(15,20,17,.94); border: 1px solid rgba(255,255,255,.2); border-radius: 8px; padding: 6px 10px; font: 14px system-ui, sans-serif; color: #eee }
/* (only over the game's menu: not in a shift, nor over ?review's map) */
#menu:not(.hidden) ~ #fsAsk.show { display: flex } body.shift #fsAsk { display: none }
#fsAsk button { font: 600 14px system-ui, sans-serif; padding: 6px 12px; border-radius: 6px }
`;
    document.head.appendChild(css);
    const box = (this.box = document.createElement('div'));
    box.id = 'touch';
    box.innerHTML = `${pedal(-1)}${pedal(1)}
      <button data-k="p" class="pause"></button>
      <div class="context">
        <button data-k="Shift" data-hold data-l="tb.deadman" hidden></button>
        <button data-k="r" data-l="tb.park" hidden></button>
        <button data-k="Tab" hidden></button>
        <button data-k="y" data-hold data-l="tb.switch" hidden></button>
        <button data-k="c" data-hold data-l="tb.cutout" hidden></button>
        <button data-k="x" data-l="tb.iron" hidden></button>
      </div>`;
    document.body.appendChild(box);
    this.keys = Object.fromEntries([...box.querySelectorAll('[data-k]')].map((b) => [b.dataset.k, b]));
    this.release = wire(box);
    this.labels();
    document.getElementById('mirror').addEventListener('click', (e) => {
      if (this.on) e.currentTarget.classList.toggle('large');
    });
    // the switch, in the menu and in a shift
    const tg = (this.toggle = document.createElement('button'));
    tg.className = 'tbToggle';
    tg.textContent = '🎮';
    tg.onclick = () => this.set(!this.on);
    document.body.appendChild(tg);
    this.set(this.on, false);
    this.fullscreen();
    this.sync();
  }

  // full screen: the question, ⛶, the starts that enter it, the stored preference
  fullscreen() {
    const coarse = matchMedia('(pointer: coarse)').matches;
    if (standalone()) { document.body.classList.add('fs'); this.fsLabels(); return; }
    if (!fsAble()) {
      // (Safari on an iPhone: the way to full screen is the home screen; said once)
      if (!coarse || store(FS_KEY) !== null) return;
      const ask = (this.fsAsk = document.createElement('div'));
      ask.id = 'fsAsk';
      ask.className = 'show home';
      ask.innerHTML = '<span></span><button data-a="0"></button>';
      ask.addEventListener('click', (e) => { if (e.target.closest('button')) { store(FS_KEY, '0'); ask.classList.remove('show'); } });
      document.body.appendChild(ask);
      this.fsLabels();
      return;
    }
    const fs = (this.fsToggle = document.createElement('button'));
    fs.className = 'tbToggle fs';
    fs.textContent = '⛶';
    fs.onclick = () => {
      if (fsElement()) { store(FS_KEY, '0'); (document.exitFullscreen || document.webkitExitFullscreen)?.call(document); } else { store(FS_KEY, '1'); this.enter(); }
      ask.classList.remove('show');
    };
    document.body.appendChild(fs);
    // ⛶ in a shift: the pause panel's (#691). A shift that had left full screen (the back gesture) had no way back but the
    // menu (the maintainer's phone). A click, as ⛶'s: the browser takes no
    // touch's pointerdown as the gesture full screen needs, so it is no key sent from one.
    const pause = document.getElementById('pausePanel');
    if (pause) {
      const b = (this.fsPause = document.createElement('button'));
      b.id = 'btnFs';
      b.onclick = fs.onclick;
      pause.appendChild(b);
    }
    const ask = (this.fsAsk = document.createElement('div'));
    ask.id = 'fsAsk';
    ask.innerHTML = '<span></span><button data-a="1"></button><button data-a="0"></button>';
    ask.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      store(FS_KEY, b.dataset.a);
      ask.classList.remove('show');
      if (b.dataset.a === '1') this.enter();
    });
    document.body.appendChild(ask);
    if (store(FS_KEY) === null && coarse) ask.classList.add('show');
    // (a start's tap is the gesture the browser asks for; capture: before main.js starts the shift)
    document.addEventListener('click', (e) => {
      if (store(FS_KEY) === '1' && !fsElement() && STARTS.includes(e.target.closest('button')?.id)) this.enter();
    }, true);
    const sync = () => { document.body.classList.toggle('fs', !!fsElement() || standalone()); this.fsLabels(); };
    document.addEventListener('fullscreenchange', sync);
    document.addEventListener('webkitfullscreenchange', sync);
    this.fsLabels();
  }

  enter() {
    const el = document.documentElement;
    const req = el.requestFullscreen ? el.requestFullscreen({ navigationUI: 'hide' }) : el.webkitRequestFullscreen?.();
    Promise.resolve(req).catch(() => {});
  }

  fsLabels() {
    if (this.fsToggle) this.fsToggle.title = t(fsElement() ? 'fs.off' : 'fs.on');
    if (this.fsPause) this.fsPause.textContent = '⛶ ' + t(fsElement() ? 'fs.leave' : 'fs.yes');
    if (!this.fsAsk) return;
    const [q, a, b] = this.fsAsk.children;
    if (this.fsAsk.classList.contains('home')) { q.textContent = t('fs.home'); a.textContent = t('fs.ok'); return; }
    q.textContent = t('fs.ask');
    a.textContent = t('fs.yes');
    b.textContent = t('fs.no');
  }

  set(on, keep = true) {
    if (!on) this.release?.();
    this.on = on;
    document.body.classList.toggle('touch', on);
    if (keep) try { localStorage.setItem(KEY, on ? '1' : '0'); } catch { /* (no storage) */ }
    if (this.toggle) { this.toggle.title = t(on ? 'tb.off' : 'tb.on'); this.toggle.classList.toggle('on', on); }
  }

  labels() {
    this.keys.p.setAttribute('aria-label', t('pad.pause'));
    for (const b of this.box.querySelectorAll('button[data-l]')) b.textContent = b.dataset.l.startsWith('tb.') ? t(b.dataset.l) : b.dataset.l;
    this.fsLabels();
  }

  // at the start of a shift (main.js): the dead-man button with its option
  sync() {
    this.release();
    this.keys.Shift.hidden = !this.deadman();
    document.getElementById('mirror').classList.remove('large');
  }

  update(game, sw, contact) {
    if (!this.on) return;
    const { tram } = game, k = this.keys, near = sw && sw.s - tram.s < 200;
    const stopped = Math.abs(tram.v) < .1;
    const atContact = (contact && contact.contact - tram.panto < 120) || (this.city && near && !sw.passedContact && !sw.auto);
    const show = (b, on) => {
      if (b.hidden === !!on && !b.classList.contains('down')) b.hidden = !on;
    };
    show(k.r, tram.eq.mode === 'advanced' && (stopped || tram.eq.parked));
    show(k.Tab, this.city && near);
    if (!k.Tab.hidden && sw) {
      const dir = sw.sel ?? sw.curSide;
      const label = t('tb.route') + ' ' + ({ left: '←', right: '→', straight: '↑' }[dir] ?? '↔');
      if (k.Tab.textContent !== label) k.Tab.textContent = label;
    }
    show(k.y, atContact);
    show(k.c, atContact && game.heatingDraws());
    show(k.x, near && stopped && sw.passedContact && !sw.auto);
    k.r.classList.toggle('lit', !!tram.eq.parked);
    k.Shift.classList.toggle('warn', !!game.deadmanWarn);
    k.y.classList.toggle('lit', !!atContact && game.contactCurrent());
  }
}
