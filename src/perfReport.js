// SPDX-License-Identifier: AGPL-3.0-or-later
// A performance report from the game (#1225): how the shift or the ride has run so far on this machine, sent to the
// authors by the player. The dialog shows what goes before anything does: the frame-time log's numbers (src/perf.js
// PerfLog summary: the frames a second, the slow frames, the page's own time a frame and where it went), the machine
// as the page sees it (the graphics card, the screen) and the browser, with a note of the player's. Send posts it as a
// note of kind 'perf' the way every note goes (src/report.js: feedback.php on the host, tools/serve.py locally;
// tools/feedback.py --perf reads it). Nothing is sent without the player's click on Send.
// It opens from the pause panel and the menu's Graphics tab during a shift or a ride (both shown once the log holds
// MIN_S s of driving, `sync`), and from a shift's or a run's end (src/perfTest.js offerPerf). Both pages use it: the line
// game's (src/main.js) and the city's (src/cityDrive.js).
import { t, onLangChange } from './i18n.js';
import { machine, browserOf } from './perf.js';
import { sendNote, errors } from './report.js';

export const MIN_S = 10; // s of logged driving before a report is offered
const MAX_NOTE = 5000;   // (feedback.php's cap)
const $ = (id) => document.getElementById(id);

// an element with its properties and children (strings as text)
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
  return e;
}

// the summary's rows as the dialog shows them: [[label, value], ...]
export function reportRows(s, m, ua = navigator.userAgent) {
  const rows = [[t('pr.measured'), t('pr.seconds', { s: s.seconds, n: s.frames })], [t('pt.fps'), String(s.fps)],
    [t('pr.slow'), `${s.over[20]} / ${s.over[33]} / ${s.over[50]} %`]];
  if (s.cpuMs !== undefined) rows.push([t('pt.cpu'), `${s.cpuMs} ms (${t('pt.p90')} ${s.cpuP90} ms)`]);
  const parts = Object.entries(s.parts || {}).filter(([k]) => k !== 'other').slice(0, 5);
  if (parts.length) rows.push([t('pr.parts'), parts.map(([k, v]) => `${k} ${v.ms}`).join(' · ') + ' ms']);
  if (s.hitches) rows.push([t('pr.hitches'), t('pr.hitchesAre', { n: s.hitches.n, ms: s.hitches.longest ?? '–' })]);
  if (s.cpuScore !== undefined) rows.push([t('pr.score'), String(s.cpuScore)]);
  rows.push([t('pt.gpuName'), m.gpu || '?'], [t('pr.browser'), browserOf(ua)],
    [t('pt.screen'), `${m.viewport} @${m.dpr}${m.pixelRatio !== undefined && m.pixelRatio !== m.dpr ? ` (${m.pixelRatio})` : ''}`]);
  return rows;
}

export class PerfReport {
  // log(): the page's frame-time log (src/perf.js PerfLog); renderer: the page's; line(): what the page drives ('city'
  // or a line's name); pause(on): as the feedback form's (src/report.js Reporter): with no argument the game paused,
  // returning whether it was, with one set so
  constructor({ log, renderer, line, pause = () => true }) {
    Object.assign(this, { log, renderer, line, pause });
    this.shown = false; // (the buttons offering it: shown once the log holds MIN_S s)
    const css = document.createElement('style');
    css.textContent = `
#prBox { position: fixed; inset: 0; z-index: 80; display: none; align-items: center; justify-content: center; background: rgba(0,0,0,.45) }
#prBox.show { display: flex }
#prBox .p { width: min(520px, calc(100vw - 24px)); max-height: calc(100vh - 24px); overflow: auto; background: #1b1e24; color: #eee; border-radius: 10px;
  padding: 12px; font: 14px/1.4 system-ui, sans-serif; box-sizing: border-box }
#prBox table { width: 100%; border-collapse: collapse; margin: 6px 0 }
#prBox td { padding: 1px 4px; vertical-align: top }
#prBox td:last-child { text-align: right; word-break: break-word }
#prBox textarea { width: 100%; box-sizing: border-box; font: inherit; color: #eee; background: #111318; border: 1px solid #444; border-radius: 6px; padding: 6px 8px; margin: 4px 0 }
#prBox .row { display: flex; gap: 8px; justify-content: flex-end; margin-top: 6px; flex-wrap: wrap }
#prBox button { font: inherit; color: #eee; background: #2c313a; border: 1px solid #555; border-radius: 6px; padding: 8px 14px; cursor: pointer }
#prBox button.go { background: #3d5a80; border-color: #6a8fc0 }
#prBox .dim { opacity: .7; font-size: 12px; word-break: break-word }`;
    document.head.appendChild(css);
    this.box = el('div', { id: 'prBox' });
    this.box.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Escape') this.close(); });
    document.body.append(this.box);
    this.buttons = ['btnPerfReport', 'btnPerfReportMenu'].map($).filter(Boolean);
    for (const b of this.buttons) { b.hidden = true; b.addEventListener('click', () => this.open()); }
    onLangChange(() => { if (this.isOpen) this.render(); });
  }

  get isOpen() { return this.box.classList.contains('show'); }

  // each frame: the buttons offering a report shown once the log holds MIN_S s of driving (a change only touches them)
  sync() {
    const on = this.log().sum >= MIN_S * 1000;
    if (on === this.shown) return;
    this.shown = on;
    for (const b of this.buttons) b.hidden = !on;
  }

  // the dialog over whatever is shown (the menu too), the game paused while it is open
  open() {
    if (this.isOpen) return;
    this.sum = this.log().summary(); // (what is shown is what goes)
    this.wasPaused = this.pause();
    this.render();
    this.box.classList.add('show');
    this.box.querySelector('textarea')?.focus();
  }

  render() {
    const s = this.sum, p = el('div', { className: 'p' }, el('b', {}, t('pr.title')));
    const ok = s && s.seconds >= MIN_S;
    if (!ok) p.append(el('p', {}, t('pr.none', { s: MIN_S })));
    else {
      const m = machine(this.renderer);
      p.append(el('div', { className: 'dim' }, t('pr.what')),
        el('table', {}, ...reportRows(s, m).map(([k, v]) => el('tr', {}, el('td', {}, k), el('td', {}, v)))),
        el('div', { className: 'dim' }, t('pr.also', { n: errors.length })));
      this.note = el('textarea', { rows: 3, maxLength: MAX_NOTE, placeholder: t('pr.note') });
      p.append(this.note);
    }
    this.msg = el('div', { className: 'dim' });
    this.sendBtn = ok ? el('button', { className: 'go', textContent: t('fb.send'), onclick: () => this.send() }) : null;
    p.append(el('div', { className: 'row' }, el('button', { textContent: t('fb.cancel'), onclick: () => this.close() }), this.sendBtn), this.msg);
    this.box.replaceChildren(p);
  }

  close() {
    this.box.classList.remove('show');
    this.pause(this.wasPaused);
  }

  async send() {
    this.sendBtn.disabled = true;
    this.msg.textContent = t('fb.sending');
    const id = await sendNote({ kind: 'perf', line: this.line(), note: this.note.value.trim(), perf: this.sum, report: true });
    if (!id) { this.msg.textContent = t('fb.errorFailed'); this.sendBtn.disabled = false; return; }
    this.msg.textContent = t('fb.sent', { id });
    this.note.value = '';
    setTimeout(() => { if (this.isOpen && this.msg.textContent.includes(id)) this.close(); }, 4000);
    window.perfReportSent = id; // (tools/test_city_perf.py, tools/test_perf.py)
  }
}
