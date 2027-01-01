// SPDX-License-Identifier: AGPL-3.0-or-later
// The menu in tabs (#896): Drive starts a shift (the line, the stop, the trip); Gameplay, Graphics, Audio, Vehicles
// and add-ons, Controls, Data and About hold the settings. Start and Help stay in the foot, visible from every tab;
// the language stays in the head. The tabs are a tablist (arrows, Home, End), and the address opens one
// (#settings/graphics). The pause panel's Settings opens the same menu over the paused shift ("midshift"): the shift's
// own choices (data-shift) show disabled, Back returns to the paused shift.
//
// Kept on this device: every control marked data-keep, under one key (STORE), on its change; a select whose options
// come later (the tram models, after the packages) takes its kept value when the option appears. The settings that
// have kept themselves since before (the language, the line, the drawing's, the fleet, livery and sound picks, the
// announcements', the performance summary's) stay in their own keys; Reset clears them all (RESET).
import { t, onLangChange } from './i18n.js';
import { ROWS, BASIC, rowKeys, actionOf } from './keys.js';
import { BUTTONS, LT, RT, PAD_NAME } from './gamepad.js';
import { MAIN, SIDE } from './touch.js';
import { volume } from './audio.js';
import { initPedalMenu } from './pedalMenu.js';
import { keepPedalCalibration, PEDAL_KEY } from './pedals.js';
import { autoLevel, STORE as TRAFFIC_AUTO } from './trafficAuto.js';
import { GFX, TICKS, CITY_PAGE, BY_ADDRESS, setting, setSetting } from './gfx.js';

const TABS = ['drive', 'gameplay', 'graphics', 'audio', 'vehicles', 'controls', 'data', 'about'];
const STORE = 'tram.settings';
export const PERF_KEY = 'tram.perfSend'; // 'always', 'never'; none: ask after a shift (src/perfTest.js offerPerf)
// what Reset clears: this store and the keys of the settings that keep themselves (the line and the language stay)
const RESET = [STORE, PERF_KEY, PEDAL_KEY, 'tram.gfx', 'tram.fleet', 'tram.livery', 'tram.sounds', 'tram.volume',
  'tram.announcementVoice', 'tram.announcementDistance', 'tram.announcementVolume', TRAFFIC_AUTO,
  'tram.welcome']; // (the first screen's record, src/welcome.js: after a Reset it greets again, the maintainer, 2026-12-21, #1450)

// a standard-layout pad (src/gamepad.js's button numbers): where each is drawn and its name
export const PAD_AT = { 0: [430, 190], 1: [470, 150], 2: [390, 150], 3: [430, 110], 4: [130, 40], 5: [430, 40], 8: [235, 130],
  9: [325, 130], 10: [200, 215], 12: [130, 115], 13: [130, 185], 14: [95, 150], 15: [165, 150], [LT]: [130, 8], [RT]: [430, 8] };
const PAD_ORDER = [RT, LT, 4, 5, 12, 13, 14, 15, 0, 1, 2, 3, 8, 9, 10];
export const PAD_SVG = '<svg viewBox="28 -12 504 258" role="img" aria-hidden="true">'
  + '<path d="M150 70 Q280 50 410 70 Q500 80 520 190 Q530 240 470 235 Q420 230 380 180 L180 180 Q140 230 90 235 Q30 240 40 190 Q60 80 150 70Z" fill="#1d2420" stroke="#4a5a50"/>'
  + Object.entries(PAD_AT).map(([i, [x, y]]) => `<circle cx="${x}" cy="${y}" r="${PAD_NAME[i].length > 2 ? 22 : 16}" fill="#2c3631" stroke="#6b7a70"/>`
    + `<text x="${x}" y="${y + 4}" text-anchor="middle" font-size="12" fill="#fff">${PAD_NAME[i]}</text>`).join('') + '</svg>';

const $ = (id) => document.getElementById(id);
// "Automatic" became the Traffic's default on 2026-12-20 (#705). Medium was the default until then, and a player who
// tried another level and came back has it kept, so a Medium kept from before is no choice against automatic: it is
// dropped once and the store marked (`trafficAuto`), so a Medium picked since holds. Low, High and Off stay.
const sinceAuto = (o) => {
  if (!o.trafficAuto) { if (o.values?.optTraffic === 'medium') delete o.values.optTraffic; o.trafficAuto = 1; }
  return o;
};
const read = () => {
  let o = {};
  try { const kept = JSON.parse(localStorage.getItem(STORE) || '{}'); if (kept && typeof kept === 'object') o = kept; } catch { /* none kept */ }
  return sinceAuto(o);
};
const write = (o) => { try { localStorage.setItem(STORE, JSON.stringify(o)); } catch { /* storage unavailable */ } };
const valueOf = (el) => (el.type === 'checkbox' ? el.checked : el.value);
// a kept control's value by its id, for a page that never opens the menu (the free ride, src/cityDrive.js); undefined: none kept
export const keptValue = (id) => { const s = read(); return s.keep !== false ? s.values?.[id] : undefined; };

// The page loaded again for a setting only a load can change (src/gfx.js), and the menu back on the tab the player was
// in: said to the next load alone, not in the address, so a later reload opens on Drive as ever.
const TAB = 'tram.tab';
export function reloadMenu() {
  try { sessionStorage.setItem(TAB, window.menu.tab); } catch { /* storage unavailable: the menu opens on Drive */ }
  location.reload();
}

// The experiments of src/gfx.js as ticks under the Graphics tab's settings (#1583), each with what it shows; the driver's
// signs, on by default (#1521), above them on the city's page. Where the address names the switches it decides: the ticks
// then show what it drew with and cannot be changed, since a change would do nothing. A browser that keeps nothing (its
// storage blocked or full) cannot have one ticked: the tick goes back, with a line under it that says why.
function drawTicks() {
  const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
  const said = (tag, key, className = '') => { const e = el(tag, { className, textContent: t(key) }); e.dataset.i18n = key; return e; };
  const on = GFX.key.split(','), notKept = said('p', 'gfx.notKept', 'dim'), list = el('div', { className: 'checks col', id: 'gfxTicks' });
  notKept.id = 'gfxNotKept';
  notKept.setAttribute('role', 'alert');
  const tick = (name, checked) => {
    const box = el('input', { type: 'checkbox', id: `optGfx-${name}`, checked, disabled: BY_ADDRESS });
    if (!BY_ADDRESS) box.dataset.shift = '';
    box.addEventListener('change', () => {
      const want = box.checked ? 'on' : 'off';
      setSetting(name, want);
      if (setting(name) === want) { reloadMenu(); return; }
      box.checked = !box.checked;
      notKept.textContent = t('gfx.notKept'); // (the language may have changed while it was off the page)
      box.closest('label').after(notKept);
    });
    return el('label', {}, box, ' ', said('span', `gfx.${name}`), el('br'), said('span', `gfx.${name}Help`, 'dim'));
  };
  if (CITY_PAGE) $('optAA').closest('.checks').append(tick('signs', GFX.signs));
  for (const name of TICKS) list.append(tick(name, on.includes(name)));
  document.querySelector('[data-panel=graphics] .btns').before(said('h3', 'gfx.title'), said('p', BY_ADDRESS ? 'gfx.byAddress' : 'gfx.help', 'dim'), list);
}

export function initMenu({ audio, city = false }) {
  drawTicks();
  $('optPreferAll').closest('label').hidden = !(CITY_PAGE && new URLSearchParams(location.search).get('core') === '1'); // (the controller core's alone, #33)
  const menu = $('menu'), tabs = [...document.querySelectorAll('#menuTabs [role=tab]')];
  let current = 'drive';

  function show(name, { focus = false } = {}) {
    if (!TABS.includes(name)) return;
    current = name;
    for (const b of tabs) {
      const on = b.dataset.tab === name;
      b.setAttribute('aria-selected', String(on));
      b.tabIndex = on ? 0 : -1;
      if (on && focus) b.focus();
    }
    for (const p of document.querySelectorAll('#menuPanels [role=tabpanel]')) p.hidden = p.dataset.panel !== name;
    $('menuPanels').scrollTop = 0;
    if (name === 'controls') drawControls();
    if (name === 'gameplay') showAuto();
    if (name === 'data') $('optPerfSend').value = perfSend();
    if (name === 'audio') { $('optMute').checked = audio.muted; showVolume(); }
    tabs.find((b) => b.dataset.tab === name).dispatchEvent(new Event('open')); // (the Vehicles tab draws itself)
  }
  for (const b of tabs) {
    b.setAttribute('aria-controls', `panel-${b.dataset.tab}`);
    b.addEventListener('click', () => show(b.dataset.tab));
  }
  for (const p of document.querySelectorAll('#menuPanels [role=tabpanel]')) {
    p.id = `panel-${p.dataset.panel}`;
    p.setAttribute('aria-labelledby', tabs.find((b) => b.dataset.tab === p.dataset.panel).id);
  }
  $('menuTabs').addEventListener('keydown', (e) => {
    const i = TABS.indexOf(current);
    const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: TABS.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    show(TABS[(to + TABS.length) % TABS.length], { focus: true });
  });
  const fromHash = () => {
    const m = /^#settings\/(\w+)$/.exec(location.hash);
    if (m) show(m[1]);
  };
  window.addEventListener('hashchange', fromHash);

  // (the traffic's "automatic" names the level it means on this device now: src/trafficAuto.js)
  function showAuto() {
    $('optTraffic').querySelector('option[value=auto]').textContent = t('traffic.auto', { level: t(`traffic.${autoLevel({ city }).level}`) });
  }
  showAuto();

  // ---------------------------------------------------------------- kept settings
  const kept = [...document.querySelectorAll('#menu [data-keep]')];
  const store = read();
  const keep = () => store.keep !== false;
  initPedalMenu(keep);
  $('optKeep').checked = keep();
  $('optKeep').addEventListener('change', () => {
    store.keep = $('optKeep').checked;
    keepPedalCalibration(store.keep);
    store.values = store.keep ? Object.fromEntries(kept.map((el) => [el.id, valueOf(el)])) : {};
    write(store);
  });
  const apply = (el, v) => {
    if (el.type === 'checkbox') el.checked = !!v;
    else el.value = v;
    el.dispatchEvent(new Event('change'));
  };
  for (const el of kept) {
    const v = keep() ? store.values?.[el.id] : undefined;
    if (v !== undefined) {
      if (el.tagName !== 'SELECT' || [...el.options].some((o) => o.value === v)) apply(el, v);
      else { // (its options come later: the value when its option appears, unless the player picked one first)
        let picked = false;
        el.addEventListener('change', () => { picked = true; }, { once: true });
        const watch = new MutationObserver(() => {
          if (picked) { watch.disconnect(); return; }
          if ([...el.options].some((o) => o.value === v)) { watch.disconnect(); apply(el, v); }
        });
        watch.observe(el, { childList: true });
      }
    }
    el.addEventListener('change', () => {
      if (!keep()) return;
      store.values = { ...store.values, [el.id]: valueOf(el) };
      write(store);
    });
  }

  // ---------------------------------------------------------------- Data
  function perfSend() { try { return localStorage.getItem(PERF_KEY) || 'ask'; } catch { return 'ask'; } }
  $('optPerfSend').addEventListener('change', () => {
    const v = $('optPerfSend').value;
    try { if (v === 'ask') localStorage.removeItem(PERF_KEY); else localStorage.setItem(PERF_KEY, v); } catch { /* storage unavailable */ }
  });
  $('btnReset').addEventListener('click', () => {
    if (!confirm(t('data.resetAsk'))) return;
    try { for (const k of RESET) localStorage.removeItem(k); } catch { /* storage unavailable */ }
    location.reload();
  });

  // ---------------------------------------------------------------- Audio
  const vol = $('optVolume');
  function showVolume() { vol.value = String(volume()); vol.nextElementSibling.value = `${vol.value} %`; }
  vol.addEventListener('input', () => { audio.setVolume(+vol.value); showVolume(); });
  $('optMute').addEventListener('change', () => audio.setMuted($('optMute').checked));
  showVolume();

  // ---------------------------------------------------------------- About: the review sets only where the site has them
  fetch('reviews.html', { method: 'HEAD' }).then((r) => { $('reviewsRow').hidden = !r.ok; }).catch(() => {});

  // ---------------------------------------------------------------- Controls: drawn from the tables the input reads
  let moreKeys = false;
  function drawControls() {
    const space = t('kbd.space');
    const pair = (row) => [Object.assign(document.createElement('kbd'), { textContent: rowKeys(row, space) }), Object.assign(document.createElement('span'), { textContent: t(row[0]) })];
    // (the basic keys first; the rest folded away under them, open once the player opened it: #1450)
    const more = Object.assign(document.createElement('details'), { id: 'keyMore', open: moreKeys });
    more.style.gridColumn = '1 / -1';
    more.addEventListener('toggle', () => { moreKeys = more.open; });
    const rest = Object.assign(document.createElement('div'), { className: 'keys' });
    rest.append(...ROWS.filter((row) => !BASIC.includes(row[0])).flatMap(pair));
    more.append(Object.assign(document.createElement('summary'), { textContent: t('keys.more') }), rest);
    $('keyList').replaceChildren(...ROWS.filter((row) => BASIC.includes(row[0])).flatMap(pair), more);
    // the pad drawn with its buttons' names, and below it each button with what it does (from src/gamepad.js's table
    // and the keys' actions, so a change there shows here)
    const what = { ...Object.fromEntries(Object.entries(BUTTONS).map(([i, [key]]) => [i, t(`pad.${actionOf(key) ?? 'none'}`)])),
      [LT]: t('pad.brakeTrigger'), [RT]: t('pad.driveTrigger') };
    const list = Object.assign(document.createElement('div'), { className: 'keys' });
    for (const i of PAD_ORDER) if (what[i]) list.append(Object.assign(document.createElement('kbd'), { textContent: PAD_NAME[i] }), Object.assign(document.createElement('span'), { textContent: what[i] }));
    const pic = document.createElement('div');
    pic.innerHTML = PAD_SVG; // (our own markup: no text from a package or a player in it)
    $('padView').replaceChildren(pic, list);
    // the touch buttons (src/touch.js's tables): each label with what its key does
    const touch = Object.assign(document.createElement('div'), { className: 'keys' });
    for (const [key, label] of [...MAIN, ...SIDE]) {
      const name = label.startsWith('tb.') ? t(label) : label;
      touch.append(Object.assign(document.createElement('kbd'), { textContent: name }),
        Object.assign(document.createElement('span'), { textContent: t(`pad.${key === 'Shift' ? 'deadman' : actionOf(key) ?? 'none'}`) }));
    }
    $('touchView').replaceChildren(touch);
  }

  // ---------------------------------------------------------------- over a paused shift
  const shiftOnly = [...document.querySelectorAll('#menu [data-shift]')];
  function open({ midShift = false, tab = midShift ? 'graphics' : current } = {}) {
    menu.classList.toggle('midshift', midShift);
    for (const el of shiftOnly) el.disabled = midShift;
    menu.classList.remove('hidden');
    show(tab);
  }
  function back() {
    menu.classList.remove('midshift');
    for (const el of shiftOnly) el.disabled = false;
    menu.classList.add('hidden');
  }
  $('btnSettings').addEventListener('click', () => open({ midShift: true }));
  $('btnBack').addEventListener('click', back);
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && menu.classList.contains('midshift') && !menu.classList.contains('hidden')
        && $('helpPanel').classList.contains('hidden')) { e.preventDefault(); back(); }
  });

  onLangChange(() => { if (current === 'controls') drawControls(); showVolume(); showAuto(); });
  show('drive');
  fromHash();
  try { const tab = sessionStorage.getItem(TAB); sessionStorage.removeItem(TAB); if (tab) show(tab); } catch { /* storage unavailable */ }
  // (for tests and tools: open the tab a control is in before a click on it, tools/menu_ui.py)
  const reveal = (sel) => { const p = document.querySelector(sel)?.closest('[role=tabpanel]'); if (p) show(p.dataset.panel); return !!p; };
  window.menu = { show, open, back, reveal, get tab() { return current; } };
  return window.menu;
}
