// SPDX-License-Identifier: AGPL-3.0-or-later
// A run's end on the city's page (#1261): the end screen over the page (index.html #results, the line game's results
// card, src/main.js showResults) at a derailment and at the run's end, and the card of a trip done at its last stop.
// Both read a run's log and penalties as src/rideGame.js keeps them; the page (src/cityDrive.js) says what each button
// does. The end screen holds the controls (src/input.js stops at it); Enter, Esc, P and the pad's Start press its first
// button. The trip's card does not: the ride goes on under it, and the page takes it away as the tram moves off. It
// stands at the top left, clear of the minimap. The same card offers the ways back to a run's route after a wrong switch
// (`offer`); that one stays until a choice or the route reached again.
// Every name is written as text.
import { t } from './i18n.js';
import { fmtDev } from './game.js';

const $ = (id) => document.getElementById(id);
const PRIMARY = new Set(['enter', 'escape', 'p']); // (keys that press the end screen's first button; P is the pad's Start)

// an element with its properties and children (strings as text)
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
  return e;
}

const clockOf = (s) => [Math.floor(s / 3600) % 24, Math.floor(s / 60) % 60].map((v) => String(v).padStart(2, '0')).join(':');

// a stop of a run's log as the results list it: its departure's deviation, its arrival at a trip's end, or why not served
export function stopWhat(l) {
  if (l.dev !== undefined) return fmtDev(l.dev);
  if (l.missed) return t('res.missed');
  if (l.skipped) return t('res.requestPassed');
  if (l.arr !== undefined) return t('res.arrived', { t: clockOf(l.arr) });
  return '';
}

// the mean of the departures' deviations (s, absolute), or null where none was timed
export function meanDev(log) {
  const d = log.filter((l) => l.dev !== undefined);
  return d.length ? d.reduce((a, l) => a + Math.abs(l.dev), 0) / d.length : null;
}

// the penalties of half a point or more, by kind: [[label, points], ...]
export function penaltyRows(pen) {
  return Object.entries(pen || {}).filter(([, v]) => v >= 0.5).map(([k, v]) => [t(`pen.${k}`), Math.round(v)]);
}

const table = (rows) => el('table', { className: 'res' }, ...rows.map((r) => el('tr', {}, ...r.map((c) => el('td', {}, String(c))))));

export class RunEnd {
  constructor() {
    this.shown = null;     // the end screen's kind, or null
    this.buttons = [];
    this._key = (e) => {
      if (!this.shown || e.repeat || !PRIMARY.has(e.key.toLowerCase())) return;
      if (!$('menu').classList.contains('hidden') || $('rpBox')?.classList.contains('show')) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      this.buttons[0]?.click();
    };
    addEventListener('keydown', this._key, true);
    const css = document.createElement('style');
    css.textContent = `
#tripCard { position: fixed; top: 64px; left: 12px; z-index: 6; width: min(340px, calc(100vw - 24px)); max-height: calc(100vh - 220px);
  overflow: auto; background: rgba(29,36,32,.94); border: 1px solid #000; border-radius: 10px; padding: 12px 14px;
  box-shadow: 0 10px 30px rgba(0,0,0,.5); font-size: 13px }
#tripCard h3 { margin: 0 0 4px; font-size: 16px }
#tripCard .pts { font-size: 22px; font-weight: 800; margin: 4px 0 }
#tripCard .row { margin: 10px 0 0; gap: 8px }
#tripCard table.res, #resultsCard table.res { width: 100%; border-collapse: collapse }
#tripCard table.res td, #resultsCard table.res td { padding: 1px 4px }
#tripCard table.res td:last-child, #resultsCard table.res td:last-child { text-align: right; white-space: nowrap }
#resultsCard .row { margin-top: 16px }`;
    document.head.appendChild(css);
    this.card = el('div', { id: 'tripCard', hidden: true });
    this.kind = null; // (what the card shows: 'trip' or 'off')
    document.body.appendChild(this.card);
  }

  // The end screen. `o`: { kind ('derailed' | 'end' | 'left'), line, title, sub, score (null: no points, a free ride),
  // log, penalties, buttons [{ label, on, primary }] (the first is pressed by Enter, Esc, P and the pad's Start), extra (an
  // element above the buttons: the offer of a performance report, src/perfTest.js offerPerf) }
  show(o) {
    const card = $('resultsCard');
    card.replaceChildren();
    const h = el('h1', {}, o.line ? el('span', {}, String(o.line)) : null, o.title);
    card.append(h, el('div', { className: 'sub' }, o.sub || ''));
    if (o.score !== null && o.score !== undefined) {
      card.append(el('div', { style: 'font-size:34px;font-weight:800;margin:6px 0' }, t('res.points', { n: Math.round(o.score) })));
      const avg = meanDev(o.log || []);
      if (avg !== null) card.append(el('div', {}, `${t('res.avgDev')} `, el('b', {}, fmtDev(avg).slice(1))));
      const pen = penaltyRows(o.penalties);
      if (pen.length) card.append(el('h3', {}, t('res.penalties')), table(pen.map(([k, v]) => [k, `−${v}`])));
      if (o.log?.length) card.append(el('h3', {}, t('res.stops')), table(o.log.map((l) => [l.name, stopWhat(l)])));
    }
    this.buttons = o.buttons.map((b, i) => el('button', { className: i === 0 ? 'primary' : '', textContent: b.label, onclick: b.on }));
    if (o.extra) card.append(o.extra);
    card.append(el('div', { className: 'row' }, ...this.buttons));
    $('results').classList.remove('hidden');
    this.shown = o.kind;
    this.trip(null);
    this.buttons[0]?.focus();
  }

  hide() {
    if (!this.shown) return;
    $('results').classList.add('hidden');
    $('resultsCard').replaceChildren(); // buttons close over the ride
    this.shown = null;
    this.buttons = [];
  }

  // The card of a trip done, or null to take it away. `o`: { line, title, sub, score (the trip's), total (the run's so
  // far), log, penalties (the trip's), buttons [{ label, on }] }
  trip(o) {
    const c = this.card;
    if (!o) { c.hidden = true; c.replaceChildren(); this.kind = null; return; }
    this.kind = 'trip';
    c.replaceChildren(el('h3', {}, o.title), el('div', { className: 'sub' }, o.sub || ''),
      el('div', { className: 'pts' }, t('res.points', { n: Math.round(o.score) })),
      el('div', {}, t('res.runSoFar', { n: Math.round(o.total) })));
    const pen = penaltyRows(o.penalties);
    if (pen.length) c.append(table(pen.map(([k, v]) => [k, `−${v}`])));
    if (o.log?.length) c.append(table(o.log.map((l) => [l.name, stopWhat(l)])));
    c.append(el('div', { className: 'row' }, ...o.buttons.map((b, i) => el('button', { className: i === 0 ? 'primary' : '', textContent: b.label, onclick: b.on }))));
    c.hidden = false;
  }

  // The ways back to a run's route, on the card. `o`: { title, sub, note (or null), buttons [{ label, on }] (one a row) }
  offer(o) {
    const c = this.card;
    this.kind = 'off';
    c.replaceChildren(...[el('h3', {}, o.title), el('div', { className: 'sub' }, o.sub || ''), o.note ? el('div', { className: 'bad' }, o.note) : null,
      ...o.buttons.map((b, i) => el('div', { className: 'row' }, el('button', { className: i === 0 ? 'primary' : '', textContent: b.label, onclick: b.on })))]
      .filter(Boolean));
    c.hidden = false;
  }

  get tripShown() { return !this.card.hidden && this.kind === 'trip'; }
  get offShown() { return !this.card.hidden && this.kind === 'off'; }
}
