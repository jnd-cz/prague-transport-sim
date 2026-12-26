// SPDX-License-Identifier: AGPL-3.0-or-later
// The free ride in the menu (#1146): "Free ride" in the line's list beside the lines. Its form in the Drive tab: a
// start stop searched by its name (src/ridePlan.js over data/city.placement.json, data/city.stops.json), its platform
// by the direction (named by the stops that follow it), and an end stop if wanted, with the way there or why there is
// none. Start opens the ride (src/cityDrive.js): `?line=city&from=<platform id>&to=<stop name>`, on the city's page
// begun there with no page load (#1202). The choice is kept on this device (KEY), the free ride's being picked with it,
// so the ride's "Back to menu" comes back to it.
import { cityPlatforms, PlayerWays, searchNames, nameOf } from './ridePlan.js';
import { TrackGraph } from './trackGraph.js';
import { t, onLangChange } from './i18n.js';

export const FREE = 'city';         // the line list's value for the free ride (the address's `line`)
const KEY = 'tram.freeRide';        // { on, from (a platform's id), to (a stop's name) }
const SUGGEST = 8;                  // names offered under a search field
const $ = (id) => document.getElementById(id);

export const keptRide = () => { try { const o = JSON.parse(localStorage.getItem(KEY) || '{}'); return o && typeof o === 'object' ? o : {}; } catch { return {}; } };
const keep = (o) => { try { localStorage.setItem(KEY, JSON.stringify({ ...keptRide(), ...o })); } catch { /* storage unavailable */ } };

// the ride's address for a platform and an end stop's name ('' for none)
export const rideUrl = (from, to = '') => `?line=${FREE}&from=${encodeURIComponent(from)}${to ? `&to=${encodeURIComponent(to)}` : ''}`;

// a platform's direction as the menu names it: its letter, the stops after it, its lines
export function platformLabel(p) {
  const to = p.next.length ? `→ ${p.next.join(' / ')}` : t('free.noNext');
  return `${p.code ? `${p.code}: ` : ''}${to}${p.lines.length ? `  (${p.lines.join(', ')})` : ''}`;
}

// the city's platforms and ways, read once: `graph` the page's TrackGraph where it has one; `read(url)`: a file's body
// as the page reads it (the city's page: its loader, the files its rides read), else fetched
async function readPlan(graph, read = fetch) {
  const get = async (u) => { const r = await read(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); };
  const [pl, st, ro, sp, g] = await Promise.all(['placement', 'stops', 'routes', 'speeds', ...(graph ? [] : ['graph'])].map((n) => get(`data/city.${n}.json`)));
  const G = graph || new TrackGraph(g);
  return { P: cityPlatforms(pl, st, ro, G), W: new PlayerWays(G, sp.dir) };
}

// A search field with the names it finds listed under it as buttons: `pick(name)` on a click, Enter or a name typed
// whole; `pick(null)` when the field is cleared
function searchField(input, list, names, pick) {
  const show = () => {
    const q = input.value;
    const found = document.activeElement === input ? searchNames(names(), q, SUGGEST) : [];
    list.replaceChildren(...found.map((n) => {
      const b = Object.assign(document.createElement('button'), { type: 'button', textContent: n });
      b.addEventListener('pointerdown', (e) => e.preventDefault()); // (the field keeps its focus until the click)
      b.addEventListener('click', () => { input.value = n; list.replaceChildren(); pick(n); input.blur(); });
      return b;
    }));
    list.hidden = !found.length;
  };
  input.addEventListener('input', () => { show(); const n = nameOf(names(), input.value); if (n && n === input.value) pick(n); if (!input.value.trim()) pick(null); });
  input.addEventListener('focus', show);
  input.addEventListener('blur', () => { list.hidden = true; const n = nameOf(names(), input.value); if (n) { input.value = n; pick(n); } });
  input.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    const n = nameOf(names(), input.value) || searchNames(names(), input.value, 1)[0];
    if (n) { input.value = n; list.replaceChildren(); list.hidden = true; pick(n); }
  });
}

// `selLine`: the line list; `graph`: the page's TrackGraph or null; `read`: readPlan's; `go(url)`: the ride's address
// opened (the line game's page loads the city's; the city's page begins it); `city`: the city's page, the free ride
// picked whatever was kept; `onEdit()`: the player changed the form; `onChange()`: it or what Start opens changed;
// `canStart()`: Start has something else to open (a run picked). Returns { on(), toggle(), start(), label(), ready() }.
export function initFreeMenu({ selLine, graph = null, read = undefined, go = (url) => { location.search = url; }, city = false,
  onEdit = () => {}, onChange = () => {}, canStart = () => false }) {
  const box = $('freeBox'), lineOnly = [...document.querySelectorAll('#menu [data-line-only]')], cityOnly = [...document.querySelectorAll('#menu [data-city-only]')];
  const from = $('freeFrom'), dir = $('freeDir'), to = $('freeTo'), way = $('freeWay');
  let plan = null, reading = null, stop = null, end = null;
  const kept = keptRide();
  selLine.insertBefore(new Option(t('free.option'), FREE), selLine.firstChild); // (first, before the legacy lines' group)
  const on = () => selLine.value === FREE;

  const fillDirs = () => {
    const ps = stop ? plan.P.byName.get(stop) || [] : [];
    const was = dir.value || kept.from;
    dir.replaceChildren(...ps.map((p) => new Option(platformLabel(p), p.id)));
    if (ps.some((p) => p.id === was)) dir.value = was;
    dir.disabled = !ps.length;
  };
  // the way from the platform picked to the end stop, or why there is none
  const showWay = () => {
    way.classList.remove('bad');
    const p = plan?.P.byId.get(dir.value);
    if (!plan) { way.textContent = ''; return; }
    if (!end || !p) { way.textContent = t('free.wayNone'); return; }
    const r = plan.W.to(p, plan.P.byName.get(end));
    if (r.why) { way.textContent = t(`free.why.${r.why}`, { to: end }); way.classList.add('bad'); return; }
    way.textContent = t('free.way', { km: (r.length / 1000).toFixed(1), n: r.switches, to: end });
  };
  const ready = () => { $('btnStart').disabled = on() && !(plan && plan.P.byId.get(dir.value)) && !canStart(); onChange(); };
  const update = () => { fillDirs(); showWay(); ready(); if (plan && dir.value) keep({ from: dir.value, to: end || '' }); };

  const readAll = () => reading ??= readPlan(graph, read).then((p) => {
    plan = p;
    const k = plan.P.byId.get(kept.from);
    stop = k ? k.name : null;
    end = kept.to && plan.P.byName.has(kept.to) ? kept.to : null;
    from.value = stop || '';
    to.value = end || '';
    update();
    window.freeRide = { plan, from: () => dir.value, to: () => end }; // (for the page's test)
  }).catch((e) => { console.warn('the free ride\'s stops not read', e); way.textContent = t('free.noData'); way.classList.add('bad'); });

  searchField(from, $('freeFromList'), () => plan?.P.names || [], (n) => { stop = n; update(); onEdit(); });
  dir.addEventListener('change', () => { showWay(); keep({ from: dir.value }); onEdit(); });
  searchField(to, $('freeToList'), () => plan?.P.names || [], (n) => { end = n; showWay(); keep({ to: n || '' }); onEdit(); });

  const toggle = () => {
    box.hidden = !on();
    for (const el of lineOnly) el.hidden = on();
    for (const el of cityOnly) el.hidden = !on();
    $('menuLine').hidden = on(); // (the head's line number: the free ride has none)
    keep({ on: on() });
    if (on()) readAll();
    ready();
  };
  // (the city mode by default: kept on this device, else unless the address asks for a line; the user, 2026-12-10)
  if (city || (kept.on ?? !new URLSearchParams(location.search).has('line'))) selLine.value = FREE;
  toggle();
  onLangChange(() => { selLine.options[0].text = t('free.option'); if (plan) { const v = dir.value; fillDirs(); dir.value = v; showWay(); } });
  return {
    on,
    toggle,
    ready,
    // the ride opened at the platform picked, to the end stop if one is
    start() {
      const p = plan?.P.byId.get(dir.value);
      if (!p) return false;
      keep({ on: true, from: p.id, to: end || '' });
      go(rideUrl(p.id, end));
      return true;
    },
    // what Start opens, for the menu's line under it: the platform and the end stop, or null
    label() {
      const p = plan?.P.byId.get(dir.value);
      return p ? t('free.label', { from: `${p.name}${p.code ? ` ${p.code}` : ''}`, to: end ? ` → ${end}` : '' }) : null;
    },
  };
}
