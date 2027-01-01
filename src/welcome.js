// SPDX-License-Identifier: AGPL-3.0-or-later
// The first screen of the city's page (#1450, the design of 2026-12-21): shown once to everyone, the players with kept
// settings too, over the menu as the page opens with no ride in its address. Three large choices: First drive, Take a
// ride, Drive a shift. The first two begin a fixed ride named by its platforms (FIRST_RIDES, src/platformRide.js: no
// trip of the timetable is theirs, and the trams round them are those of a weekend day that serves their platforms,
// src/timetables.js pickQuietDay); the third closes the screen, and the menu is there as before. Both
// rides stay in the menu, on the Drive tab (src/cityMenu.js).
// What the page keeps (KEY, one setting): when the screen was answered, what was chosen, and `lesson`, null until the
// lesson (First drive's guidance, src/lesson.js) ends: 'finished' or 'skipped' (`keepLesson`; finished stays). The
// menu's Reset clears it (src/menu.js), and the screen comes again. It is kept as the
// player chooses, not as the screen is drawn: a page closed or loaded again before a choice shows it again.
// An automated browser (navigator.webdriver: the page tests and the tools that open the menu) is not shown it; a test
// of the screen itself says it is a person's (tools/test_welcome.py).
// The rides' stops are written from the build's data as text, never as markup.
import { t, getLang, setLang, onLangChange } from './i18n.js';

export const KEY = 'tram.welcome';
// The first screen's rides: the line on the boards and the platforms (stop records of data/city.placement.json) the
// ride calls at, in their order; the way between two is the shortest (src/platformRide.js), so a ride names as many as
// fix its way. `clock`: when it begins, on the quiet day its trams are read from (src/cityDrive.js S.quiet): a moment
// the pinned timetable's day for it has no tram at or passing its first platform for a minute (the ride's, Sunday
// 2026-11-01, for on 2026-10-25 none ran past Královský letohrádek, #1665: 10:07:00, the next there at 10:12) or coming
// to it for four (the drive's, Sunday 2026-10-25: 10:00:00, the next at 10:04:13); another timetable's day is not looked
// at. One setting each, so another stretch can be tried:
// ride: line 22, Národní divadlo (B) over the bridge to Újezd, Tyršův dům, Malostranské náměstí, Malostranská, up the
//   Chotkova bends to Královský letohrádek, Pražský hrad, Brusnice and Pohořelec (B)
// drive: line 17 along the river, Podolská vodárna (A, towards the centre) to Výtoň (A) and Palackého náměstí: the
//   lesson (src/lesson.js) is taught on the way to Výtoň and at its platform, where passengers get on as well as off
//   (at a ride's last stop they only get off); the first kilometre has two tram signals and a facing switch
export const FIRST_RIDES = {
  ride: { line: '22', clock: '10:07:00', stops: ['U483Z2P', 'U809Z4P', 'U138Z2P', 'U361Z2P', 'U360Z2P', 'U20Z2P', 'U598Z2P', 'U46Z2P', 'U531Z2P'] },
  drive: { line: '17', clock: '10:00:00', stops: ['U583Z1P', 'U878Z1P', 'U237Z7P'] },
};
const LANGS = [['cs', 'Čeština'], ['en', 'English']];

// a first ride's address part (src/cityDrive.js: `served` the line on its boards, a ride by its platforms with no
// timetable; `via` the platforms between its first and last; `intro` which of the two it is; `clock` when it begins)
export const firstRideUrl = (kind) => {
  const r = FIRST_RIDES[kind], via = r.stops.slice(1, -1);
  return `?line=city&from=${r.stops[0]}${via.length ? `&via=${via.join(',')}` : ''}&to=${r.stops.at(-1)}&served=${r.line}&intro=${kind}&clock=${r.clock}`;
};

// what the page kept of the first screen: { shown (ms), chosen ('drive' | 'ride' | 'shift'), lesson } or null
export function readWelcome() {
  try { const o = JSON.parse(localStorage.getItem(KEY) || 'null'); return o && typeof o === 'object' && o.shown ? o : null; } catch { return null; }
}
// (`patch`: the fields set; the lesson's part writes { lesson } here)
export function keepWelcome(patch) {
  const o = { shown: Date.now(), chosen: null, lesson: null, ...readWelcome(), ...patch };
  try { localStorage.setItem(KEY, JSON.stringify(o)); } catch { /* storage unavailable: the screen comes again */ }
  return o;
}
// the lesson's end kept: 'finished', or 'skipped' unless it was finished before
export const keepLesson = (how) => (readWelcome()?.lesson === 'finished' ? readWelcome() : keepWelcome({ lesson: how }));
// whether the page opens with it: never answered on this device, and a person's browser
export const wantsWelcome = () => !readWelcome() && !navigator.webdriver;

// the first rides' stops by name: { ride: { line, from, to }, drive: … } of the names data/city.stops.json gives the
// platforms (the id where it has none); read once a page. `get(url)`: the page's loader's
let named = null;
export function rideNames(get) {
  return (named ??= (async () => {
    let names = new Map();
    try { names = new Map((await (await get('data/city.stops.json')).json()).stops.map((s) => [s.id, s.name])); } catch (e) { console.warn('the first rides\' stops not named', e); }
    return Object.fromEntries(Object.entries(FIRST_RIDES).map(([k, r]) => [k, { line: r.line, from: names.get(r.stops[0]) ?? r.stops[0], to: names.get(r.stops.at(-1)) ?? r.stops.at(-1) }]));
  })());
}

const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const CSS = `#welcome { z-index: 12; background: rgba(8,10,9,.9); }
#welcome .card { max-width: 980px; }
#welcome .langs { float: right; display: flex; gap: 6px; }
#welcome .langs button { cursor: pointer; padding: 4px 10px; }
#welcome .langs button[aria-pressed=true] { border-color: #d43; font-weight: 700; }
#welcome .choices { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 18px 0 12px; }
#welcome .choices button { display: flex; flex-direction: column; gap: 10px; min-height: 190px; padding: 18px 16px; text-align: left; cursor: pointer;
  border-radius: 10px; font: inherit; }
#welcome .choices button b { font-size: 24px; }
#welcome .choices button span { color: var(--dim); line-height: 1.4; }
#welcome .choices button:hover, #welcome .choices button:focus-visible { border-color: #d43; }
@media (max-width: 760px) { #welcome .choices { grid-template-columns: 1fr; } #welcome .choices button { min-height: 0; } }`;

// The first screen over the page. `names`: rideNames' promise; `choose(kind)`: 'drive', 'ride' or 'shift', after the
// choice was kept and the screen taken away. Returns { el, close() }.
export function showWelcome({ names, choose }) {
  document.head.append(el('style', { textContent: CSS }));
  const title = el('h1'), sub = el('div', { className: 'sub' }), foot = el('p', { className: 'dim' });
  const langs = el('div', { className: 'langs' }, ...LANGS.map(([l, name]) => el('button', { type: 'button', textContent: name, lang: l, onclick: () => setLang(l) })));
  const kinds = ['drive', 'ride', 'shift'];
  const buttons = kinds.map((k) => el('button', { type: 'button', id: `welcome${k[0].toUpperCase()}${k.slice(1)}` }, el('b'), el('span')));
  const box = el('div', { id: 'welcome', className: 'overlay' }, el('div', { className: 'card', role: 'dialog' }, langs, title, sub, el('div', { className: 'choices' }, ...buttons), foot));
  box.firstChild.setAttribute('aria-modal', 'true');
  let called = null;
  const draw = () => {
    title.textContent = t('welcome.title');
    sub.textContent = t('welcome.sub');
    foot.textContent = t('welcome.foot');
    for (const b of langs.children) b.setAttribute('aria-pressed', String(b.lang === getLang()));
    for (const [i, k] of kinds.entries()) {
      buttons[i].firstChild.textContent = t(`welcome.${k}`);
      buttons[i].lastChild.textContent = t(`welcome.${k}Sub`, called?.[k] ?? { line: FIRST_RIDES[k]?.line, from: '…', to: '…' });
    }
  };
  let open = true;
  const close = () => { open = false; box.remove(); };
  for (const [i, k] of kinds.entries()) buttons[i].addEventListener('click', () => { keepWelcome({ chosen: k }); close(); choose(k); });
  onLangChange(() => { if (open) draw(); });
  void names.then((n) => { called = n; if (open) draw(); });
  draw();
  // (Tab stays within the screen: the menu under it is not reached by the keyboard either)
  box.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab') return;
    const all = [...box.querySelectorAll('button')], i = all.indexOf(document.activeElement);
    e.preventDefault();
    all[(i + (e.shiftKey ? -1 : 1) + all.length) % all.length].focus();
  });
  document.body.append(box);
  buttons[0].focus();
  return { el: box, close };
}
