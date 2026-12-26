// SPDX-License-Identifier: AGPL-3.0-or-later
// The controls explained on request over the drive (#1469): F1, the pause panel's Controls or, on a touch screen, the
// hint of a ride's first seconds open a picture of the device in use with every control named on it, and the lists under
// it, what a drive starts with first. The same key, Esc, the pause key or Close shuts it. Whether it stops the game is
// the option the route map reads too (src/overlays.js).
//
// Nothing here names a key, a button or what it does: the keyboard is drawn from src/keys.js, the pad from
// src/gamepad.js (its shape is the menu's, src/menu.js), the touch controls from src/touch.js, as they stand when the
// help opens. The device: the touch controls where they are on, else a connected gamepad, else the keyboard; the tabs show
// the others. The letters stand where the player's keyboard has them (the browser's layout map; else Czech is QWERTZ).
import { t, getLang } from './i18n.js';
import { ROWS, BASIC, rowKeys, keyName, keyOf, actionOf, is } from './keys.js';
import { BUTTONS, PAD_NAME, LT, RT } from './gamepad.js';
import { PAD_AT, PAD_SVG } from './menu.js';
import { MAIN, SIDE } from './touch.js';
import { holdGame, overlayFree } from './overlays.js';

const HINT_S = 15; // s of the game's clock from a ride's start the hint stands
const DEVICES = ['keyboard', 'pad', 'touch'];
const basicActions = () => new Set([...ROWS.filter((r) => BASIC.includes(r[0])).flatMap((r) => r[1]), 'help']);

function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}
function svg(tag, attrs = {}, ...kids) {
  const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids);
  return e;
}

export function deviceNow() {
  if (document.body.classList.contains('touch')) return 'touch';
  let pads = [];
  try { pads = [...(navigator.getGamepads?.() ?? [])]; } catch { /* (not allowed on this page) */ }
  return pads.some((g) => g?.connected && g.mapping === 'standard') ? 'pad' : 'keyboard';
}

// ------------------------------------------------------------------ the keyboard
// Its rows, in key widths from the left: [the key (KeyboardEvent.key, lower-cased), its width]; null a gap. The letters'
// places are the US ones, their letters the player's (`letters`)
const w = (s) => [...s].map((c) => [c, 1]);
const MAIN_ROWS = [
  [['escape', 1], [null, 1], ['f1', 1], ['f2', 1], ['f3', 1], ['f4', 1], [null, 0.5], ['f5', 1], ['f6', 1], ['f7', 1], ['f8', 1], [null, 0.5], ['f9', 1], ['f10', 1], ['f11', 1], ['f12', 1]],
  [...w('`1234567890-='), ['backspace', 2]],
  [['tab', 1.5], ...w('qwertyuiop[]'), ['\\', 1.5]],
  [['caps', 1.75], ...w("asdfghjkl;'"), ['enter', 2.25]],
  [['shift', 2.25], ...w('zxcvbnm,./'), ['rshift', 2.75]],
  [['ctrl', 1.5], ['win', 1.25], ['alt', 1.25], [' ', 6.5], ['altgr', 1.5], ['menu', 1.25], ['rctrl', 1.75]],
];
const NAV = [[], ['insert', 'home', 'pageup'], ['delete', 'end', 'pagedown'], [], [null, 'arrowup', null], ['arrowleft', 'arrowdown', 'arrowright']];
const NAV_X = 15.35, UNIT = 52, KEY_GAP = 4;
let layout = null; // the browser's: code → letter
try { navigator.keyboard?.getLayoutMap?.().then((m) => { layout = m; }, () => {}); } catch { /* (not a browser that tells) */ }

function letterAt(k) {
  if (!/^[a-z]$/.test(k)) return k;
  const own = layout?.get?.(`Key${k.toUpperCase()}`);
  if (own && /^[a-z]$/i.test(own)) return own.toLowerCase();
  return getLang() === 'cs' ? { y: 'z', z: 'y' }[k] ?? k : k;
}

// a key's words in at most three lines, the letters smaller where the longest word needs it
function words(text, x, y, width, size) {
  const lines = [];
  for (const word of text.split(' ')) {
    const last = lines.at(-1);
    if (last !== undefined && (last + word).length * size * 0.54 < width) lines[lines.length - 1] = `${last} ${word}`; else lines.push(word);
  }
  const fit = Math.min(size, width / (0.56 * Math.max(...lines.map((l) => l.length))));
  return lines.map((l, i) => svg('text', { x, y: y - (lines.length - 1 - i) * (fit + 0.5), 'text-anchor': 'middle', 'font-size': fit.toFixed(1), class: 'what' }, l));
}

function keyboard({ city, deadman }) {
  const basic = basicActions(), out = [];
  const key = (k, x, row, width) => {
    const px = x * UNIT, py = row * UNIT + (row ? 8 : 0), kw = width * UNIT - KEY_GAP, kh = UNIT - KEY_GAP;
    const act = actionOf(k), digit = /^[1-5]$/.test(k);
    let name = act && !['debug', 'inspect'].includes(act) ? t(`key.${act}`) : null, first = basic.has(act);
    if (act === 'panel' && city) name = t('key.junction');                    // (src/cityDrive.js onTab)
    if (digit) name = `J${k} ⇧B${k}`;                                          // (read by their place, src/input.js)
    if (k === '0') name = t('key.neutral');
    if (k === 'shift') name = deadman ? t('tb.deadman') : t('ch.shift');
    if (k === 'shift' && deadman) first = true;
    const g = svg('g', { class: `key${name ? (first ? ' first' : ' used') : ''}`, ...(act ? { 'data-act': act } : {}) },
      svg('rect', { x: px, y: py, width: kw, height: kh, rx: 6 }));
    const cap = { caps: '⇪', enter: '⏎', shift: '⇧', rshift: '⇧', ctrl: 'Ctrl', rctrl: 'Ctrl', win: '', alt: 'Alt', altgr: 'Alt', menu: '' }[k] ?? keyName(k, t('kbd.space'));
    g.append(svg('text', { x: px + 6, y: py + 15, 'font-size': cap.length > 3 ? 10 : 13, class: 'cap' }, cap));
    if (name) g.append(...words(name, px + kw / 2, py + kh - 6, kw - 4, 9.8));
    out.push(g);
  };
  MAIN_ROWS.forEach((row, r) => {
    let x = 0;
    for (const [k, width] of row) { if (k !== null) key(letterAt(k), x, r, width); x += width; }
    NAV[r].forEach((k, i) => { if (k) key(k, NAV_X + i, r, 1); });
  });
  return svg('svg', { viewBox: `-2 -2 ${(NAV_X + 3) * UNIT} ${6 * UNIT + 8}`, class: 'device keyboard', role: 'img', 'aria-label': t('ch.keyboard') }, ...out);
}

// ------------------------------------------------------------------ the lists: a control and what it does
const pairs = (rows) => rows.flatMap(([name, what]) => [el('kbd', { textContent: name }), el('span', { textContent: what })]);
const list = (title, rows) => (rows.length ? [el('h3', { textContent: title }), el('div', { className: 'keys' }, ...pairs(rows))] : []);
const both = (rows) => [...list(t('ch.basic'), rows.filter((r) => r[2])), ...list(t('ch.more'), rows.filter((r) => !r[2]))];

function keyboardView(opts) {
  const space = t('kbd.space');
  const rows = ROWS.map((r) => [rowKeys(r, space), t(opts.city && r[0] === 'k.panel' ? 'ch.city' : r[0]), BASIC.includes(r[0]) || r[0] === 'k.help']);
  if (opts.deadman) rows.unshift(['Shift', t('pad.deadman'), true]);
  return [keyboard(opts), ...both(rows)];
}

// ------------------------------------------------------------------ the gamepad: its shape with the names between two lists
const LEFT = [LT, 4, 12, 13, 14, 15, 10, 8], RIGHT = [RT, 5, 3, 2, 1, 0, 9];
function padView() {
  const basic = basicActions();
  const act = (i) => (i === LT ? 'brake' : i === RT ? 'drive' : actionOf(BUTTONS[i]?.[0] ?? ''));
  const what = (i) => (i === LT ? t('pad.brakeTrigger') : i === RT ? t('pad.driveTrigger') : t(`pad.${act(i) ?? 'none'}`));
  const pic = el('div', { className: 'device pad' });
  pic.innerHTML = PAD_SVG; // (our own markup: no text from a package or a player in it)
  Object.keys(PAD_AT).forEach((i, n) => pic.querySelectorAll('circle')[n].classList.toggle('first', basic.has(act(+i))));
  const side = (ids, extra = []) => el('div', { className: 'keys' }, ...pairs([...ids.map((i) => [PAD_NAME[i], what(i)]), ...extra]));
  const box = el('div', { className: 'padBox' }, side(LEFT), pic, side(RIGHT, [['R', t('ch.stick')]]));
  box.querySelectorAll('kbd').forEach((k) => { const i = Object.keys(PAD_NAME).find((n) => PAD_NAME[n] === k.textContent); k.classList.toggle('first', i !== undefined && basic.has(act(+i))); });
  return [box];
}

// ------------------------------------------------------------------ the touch screen: where the controls are
function touchView(opts) {
  const basic = basicActions(), out = [];
  const name = (l) => (l.startsWith('tb.') ? t(l) : l);
  const label = (key) => name([...MAIN, ...SIDE].find((b) => actionOf(b[0]) === key)?.[1] ?? '');
  const box = (x, y, width, height, text, cls = 'first', size = 12) => out.push(svg('g', { class: `key ${cls}` },
    svg('rect', { x, y, width, height, rx: 7 }), ...words(text, x + width / 2, y + height / 2 + 4, width - 4, size)));
  out.push(svg('rect', { x: 2, y: 2, width: 596, height: 276, rx: 26, class: 'frame' }), svg('rect', { x: 14, y: 12, width: 572, height: 256, rx: 12, class: 'glass' }));
  box(24, 22, 40, 34, label('pause'));
  box(528, 22, 48, 52, t('key.mirror'), 'used', 10);
  for (const [x, p, action] of [[24, 'B', 'brake'], [524, 'J', 'drive']]) {
    for (let n = 1; n <= 5; n++) box(x, 190 - 22 * n, 52, 20, `${p}${n}`, 'first', 11);
    out.push(svg('text', { x: x + 26 + (p === 'B' ? 34 : -34), y: 140, 'text-anchor': p === 'B' ? 'start' : 'end', 'font-size': 14, class: 'say' }, t(`key.${action}`)));
  }
  out.push(svg('text', { x: 300, y: 88, 'text-anchor': 'middle', 'font-size': 13, class: 'say' }, `↔ ${t('ch.glass')}`),
    svg('text', { x: 300, y: 108, 'text-anchor': 'middle', 'font-size': 13, class: 'say' }, t('ch.pinch')));
  out.push(svg('rect', { x: 14, y: 198, width: 572, height: 70, rx: 8, class: 'desk' }));
  [['emergency', 'first'], ['doors', 'first'], ['bell', 'first'], ['sand', 'used']].forEach(([a, cls], i) => box(112 + 96 * i, 212, 86, 42, label(a), cls, 13));
  box(500, 212, 76, 42, `••• ${t('tb.panel')}`, 'used');
  const rows = [...MAIN, ...SIDE].filter(([k]) => k !== 'Shift' || opts.deadman)
    .map(([k, l]) => [name(l), t(`pad.${k === 'Shift' ? 'deadman' : actionOf(k) ?? 'none'}`), k === 'Shift' || basic.has(actionOf(k))]);
  return [svg('svg', { viewBox: '0 0 600 280', class: 'device phone', role: 'img', 'aria-label': t('ch.touch') }, ...out), ...both(rows), el('p', { className: 'dim', textContent: t('ctl.touchText') })];
}

const VIEWS = { keyboard: keyboardView, pad: padView, touch: touchView };

export class ControlsHelp {
  // hud: its game now, and whether the page is the city's (there Tab picks the junction's way, hud.panel.foldKey false)
  constructor(hud) {
    this.hud = hud;
    this.box = null;
    this.read = false; // (opened once since the page loaded: a player who knows it needs no hint at the next ride)
    this.hinted = null; // the ride the hint is for, and its clock then
    this.tip = el('button', { id: 'helpHint', className: 'hidden', onclick: () => this.open() });
    document.body.append(this.tip);
    $('btnControls')?.addEventListener('click', () => this.open());
    // (set before the page's controls and heard before them, as the route map's: src/hud.js)
    window.addEventListener('keydown', (e) => {
      const toggle = is(e.key, 'help');
      if (this.box) {
        const close = toggle || is(e.key, 'pause') || e.key === 'Escape';
        if (close || this.hold.held) e.stopImmediatePropagation();
        if (close) { e.preventDefault(); if (!e.repeat) this.close(); }
      } else if (toggle && !e.ctrlKey && !e.altKey && !e.metaKey && this.hud.game) {
        e.preventDefault(); // (the browser's own help)
        if (!e.repeat && this.open()) e.stopImmediatePropagation();
      }
    }, true);
    for (const event of ['gamepadconnected', 'gamepaddisconnected']) window.addEventListener(event, () => { if (this.box && !this.picked) this.show(deviceNow()); });
  }

  open() {
    const game = this.hud.game;
    if (this.box || !overlayFree(game)) return false;
    const box = this.box = el('dialog', { id: 'controlsHelp' });
    box.setAttribute('aria-label', t('pause.controls'));
    this.tabs = DEVICES.map((d) => el('button', { textContent: t(`ch.${d}`), onclick: () => { this.picked = true; this.show(d); } }));
    const touch = document.body.classList.contains('touch');
    const shut = el('button', { className: 'shut', autofocus: true, textContent: t('help.close') + (touch ? '' : ` · ${keyOf('help')}`), onclick: () => this.close() });
    this.body = el('div', { className: 'body' });
    box.append(el('header', {}, el('strong', { textContent: t('pause.controls') }), el('div', { className: 'tabs' }, ...this.tabs), shut), this.body);
    box.oncancel = (e) => { e.preventDefault(); this.close(); };
    document.body.append(box);
    this.picked = false;
    this.show(deviceNow());
    this.hold = holdGame(game, this.hud.setPause);
    this.read = true;
    this.tip.classList.add('hidden');
    box.showModal();
    return true;
  }

  show(device) {
    this.device = device;
    this.tabs.forEach((b, i) => b.setAttribute('aria-pressed', String(DEVICES[i] === device)));
    this.body.replaceChildren(...VIEWS[device]({ city: this.hud.panel.foldKey === false, deadman: !!this.hud.game?.opts.deadman }));
    this.body.scrollTop = 0;
  }

  // Shut, by the player or as the ride ends or another takes its place (src/hud.js). This object lives as long as the
  // page, so nothing here may keep a ride that is over: with it stay its tram, traffic and model.
  close() {
    this.tip.classList.add('hidden');
    this.hinted = null;
    if (!this.box) return;
    this.box.close();
    this.box.remove();
    this.box = null;
    this.hold.release();
    this.hold = null;
  }

  // with each update of the HUD: the help named for a ride's first seconds
  hint(game) {
    if (this.hinted?.game !== game) this.hinted = { game, from: game.clock };
    const past = game.clock - this.hinted.from, on = !this.read && past >= 0 && past < HINT_S;
    if (on) {
      // (on a touch screen a sign under the pause button, its words for a screen reader: beside the street, not over it)
      const touch = document.body.classList.contains('touch'), text = touch ? '?' : t('hint.help', { key: keyOf('help') });
      if (this.tip.textContent !== text) this.tip.textContent = text;
      const label = touch ? t('pause.controls') : text;
      if (this.tip.getAttribute('aria-label') !== label) this.tip.setAttribute('aria-label', label);
    }
    if (this.tip.classList.contains('hidden') === on) this.tip.classList.toggle('hidden', !on);
  }
}

function $(id) { return document.getElementById(id); }
