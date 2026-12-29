// SPDX-License-Identifier: AGPL-3.0-or-later
// What the host serves against what this page loaded with (#1459). tools/deploy.py writes version.json (the commit, the
// data, when) and, while it uploads, the old one marked "updating" ({to, since}): for those minutes the host is a mix of
// two builds. The page reads it at its start and again, with cache: 'no-store', when the menu opens, the pause panel
// shows or a ride ends (the line game's results and the city's end screen are one element, #results), when a note's
// form opens, and after a failed load, tile or module fetch. Never while a ride is driven (a failure then is checked at
// the next pause), never on a timer, and the page never reloads by itself. Nothing on localhost, where there is no
// version.json.
// - another commit served: a line in the menu, at the pause panel and at the ride's end, "A new version is ready", with
//   a Reload button; the ride is not interrupted;
// - the host updating: the same places say the game is being updated, reload in a few minutes; a load that fails then
//   (another graph build, a line file of another build, a module or a tile that did not arrive) tells the player that in
//   place of the developer's message, which goes to the console. A failure on a host neither updating nor changed keeps
//   the developer's message.
// window.deployState holds what was decided, beside window.deployVersion (the version the page loaded with): for the
// tests and for a tester's note (src/report.js). What version.json says is shown as text only.
import { t, onLangChange } from './i18n.js';

const HAS_DOM = typeof document !== 'undefined';
const LOCAL = !HAS_DOM || ['localhost', '127.0.0.1'].includes(location.hostname);
const TIMEOUT = 8000; // ms: a read that hangs gives up (the host mid-upload can be slow)

// loaded: version.json as the page started (null: none read); last: the host's at the last read, at: when (ms since
// 1970); state: 'same', 'changed' (another commit served), 'updating' (the host marked), 'unknown' (not read yet, or
// the read failed), 'local'; reads: how many; why: what asked for the last one; pending: a failure met while driving
export const deployState = { loaded: null, last: null, at: null, state: LOCAL ? 'local' : 'unknown', reads: 0, why: null, pending: null };
if (HAS_DOM) window.deployState = deployState;

const verdict = (v) => {
  if (!v || typeof v !== 'object') return 'unknown';
  if (v.updating) return 'updating';
  const l = deployState.loaded;
  // (a page that loaded under the mark names the commit before it: a finished update is another commit then)
  return l && typeof v.commit === 'string' && v.commit !== l.commit ? 'changed' : l ? 'same' : 'unknown';
};

const get = async () => {
  const r = await fetch('version.json', { cache: 'no-store', signal: AbortSignal.timeout?.(TIMEOUT) });
  if (!r.ok) throw new Error(`version.json: ${r.status}`);
  const v = await r.json();
  return v && typeof v === 'object' && !Array.isArray(v) ? v : null;
};

// the version the page started with (null on localhost or when none was read); main.js and cityMenu.js name it in About
export const loadedVersion = LOCAL ? Promise.resolve(null) : get().then((v) => {
  deployState.loaded = v;
  window.deployVersion = v; // (in each report, src/report.js)
  settle(v, 'start');
  return v;
}).catch(() => { settle(null, 'start'); return null; });

// About's words for a deployed version (a tagged release by its name, as the changelog has it, #931): '' for none
export function versionLine(v) {
  if (!v || typeof v.commit !== 'string') return '';
  const day = typeof v.deployed === 'string' ? v.deployed.slice(0, 10) : '?';
  return ` · Version ${v.tag ? `${v.tag}, ` : ''}${v.commit.slice(0, 7)} (${day}), data ${v.data?.snapshot ?? '?'}.`;
}

function settle(v, why) {
  deployState.reads++;
  deployState.why = why;
  deployState.at = Date.now();
  // (a read that failed leaves what the last one said)
  if (v) { deployState.last = v; deployState.state = verdict(v); }
  show();
}

// the host's version.json read again (one read at a time): the state it settles on
let reading = null;
export function check(why) {
  if (LOCAL) return Promise.resolve(deployState.state);
  if (!reading) {
    reading = loadedVersion.then(get).then((v) => settle(v, why), () => settle(null, why))
      .finally(() => { reading = null; }).then(() => deployState.state);
  }
  return reading;
}

// a ride being driven: no menu, no pause panel, no loading screen, no end screen
const shown = (id, cls = 'hidden', on = false) => { const el = document.getElementById(id); return !!el && el.classList.contains(cls) === on; };
const driving = () => HAS_DOM && !shown('loading') && !shown('menu') && !shown('results') && !shown('pausePanel', 'show', true);

// a fetch that failed (a tile's, a module's): the host read again now, or at the next pause when a ride is driven
export function failed(why) {
  if (LOCAL) return;
  if (driving()) { deployState.pending = why; return; }
  void check(why);
}

// what to tell the player of a load that failed (the error: the developer's), after the host is read again: the update's
// message when the host is updating or has another commit by now, else null (the developer's message stays)
export async function playerMessage(error, why = 'load') {
  if (LOCAL) return null;
  const s = await check(why);
  if (s !== 'updating' && s !== 'changed') return null;
  console.error(`${why} failed while the host is ${s === 'updating' ? 'updating' : 'serving another commit'} (#1459):`, error?.message || error);
  return t(s === 'updating' ? 'srv.failUpdating' : 'srv.failChanged');
}

// ------------------------------------------------------------------ the line, where the player looks
const CSS = `.srvNote { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 10px 0 0; padding: 8px 12px;
  border: 1px solid #c9a227; border-radius: 6px; background: rgba(201,162,39,.14); color: #f3e6b5; font-size: 14px; }
.srvNote[hidden] { display: none; }
.srvNote button { cursor: pointer; flex: 0 0 auto; }
#pausePanel .srvNote { flex-basis: 100%; margin: 0; justify-content: center; background: rgba(24,22,12,.88); }
#resultsCard .srvNote { margin: 8px 0; }`;
const lines = new Map(); // id: { fill(el), at: Map(where: its element) }, a line of its own in each of the three places

function note(id, where) {
  const at = lines.get(id).at;
  if (at.has(where)) return at.get(where);
  const el = document.createElement('div');
  el.className = 'srvNote';
  el.id = `${id}-${where}`;
  el.setAttribute('role', 'status');
  el.hidden = true;
  const text = document.createElement('span'), btn = document.createElement('button');
  btn.className = 'primary';
  btn.addEventListener('click', () => location.reload());
  el.append(text, btn);
  at.set(where, el);
  return el;
}

// A line with a Reload button where the player looks: the menu, the pause panel, the end screen. fill(el): its text and
// whether it shows (this module's own, and what did not load, src/missing.js). The function returned fills it again
export function playerLine(id, fill) {
  if (!lines.size) {
    const css = document.createElement('style');
    css.textContent = CSS;
    document.head.appendChild(css);
    // (the end screen's card is filled again for each ride: the lines put back in it)
    const card = document.getElementById('resultsCard');
    if (card) new MutationObserver(() => { for (const k of lines.keys()) if (!note(k, 'end').isConnected) show(k); }).observe(card, { childList: true });
    onLangChange(() => { for (const k of lines.keys()) show(k); });
  }
  lines.set(id, { fill, at: new Map() });
  show(id);
  return () => show(id);
}

// the version the host serves, as a name: its tag, else its commit's first seven
const named = (v) => String(v?.tag || (typeof v?.commit === 'string' ? v.commit.slice(0, 7) : '') || '');

function fill(el) {
  const s = deployState.state, [text, btn] = el.children;
  el.hidden = s !== 'changed' && s !== 'updating';
  if (el.hidden) return;
  const v = named(deployState.last);
  text.textContent = s === 'updating' ? t('srv.updating') : v ? t('srv.ready', { v }) : t('srv.readyNone');
  btn.textContent = t('srv.reload');
  btn.hidden = s !== 'changed';
}

// a line placed where it goes (the end screen's card is made anew each time) and filled
function show(id = 'srvNote') {
  if (!lines.has(id)) return;
  const head = document.getElementById('menuHead'), pause = document.getElementById('pausePanel'), card = document.getElementById('resultsCard');
  if (head && !note(id, 'menu').isConnected) head.after(note(id, 'menu'));
  if (pause && !note(id, 'pause').isConnected) pause.prepend(note(id, 'pause'));
  if (card && !note(id, 'end').isConnected) (card.querySelector('h1 + .sub') || card.querySelector('h1'))?.after(note(id, 'end'));
  const L = lines.get(id);
  for (const el of L.at.values()) L.fill(el);
}

if (HAS_DOM && !LOCAL) {
  playerLine('srvNote', fill);
  // the moments the page reads the host again: the menu shown, the pause panel shown, a ride's end shown
  const watch = (id, cls, on, why) => {
    const el = document.getElementById(id);
    if (!el) return;
    let was = el.classList.contains(cls) === on;
    new MutationObserver(() => {
      const now = el.classList.contains(cls) === on;
      if (now && !was) {
        const p = deployState.pending;
        deployState.pending = null;
        void check(p ? `${why} after ${p}` : why);
      }
      was = now;
    }).observe(el, { attributes: true, attributeFilter: ['class'] });
  };
  watch('menu', 'hidden', false, 'menu');
  watch('pausePanel', 'show', true, 'pause');
  watch('results', 'hidden', false, 'end');
  // a module that did not arrive (a lazy import: the deploy replaced or removed it)
  addEventListener('unhandledrejection', (e) => {
    if (/dynamically imported module|Importing a module script failed|error loading dynamically/i.test(String(e.reason?.message || e.reason))) failed('module');
  });
}
