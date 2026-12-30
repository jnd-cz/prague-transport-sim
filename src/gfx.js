// SPDX-License-Identifier: AGPL-3.0-or-later
// How the page draws (#705): the menu's settings, kept in the browser, and the address's switches for measuring.
//
// A weak GPU is short of fragments, not of triangles. Two things made every fragment dear, each about half of the
// fill cost where it was measured (DEVELOPING.md, "What the fragments cost"), and the page now draws without both:
// the logarithmic depth buffer (with it three.js writes every fragment's depth, gl_FragDepth, and the GPU cannot
// reject a hidden fragment before shading it) and the snow's noise in every weather (src/weather.js).
//
// The menu's settings (SETTINGS):
//   scale  the share of the display's pixels drawn along each axis: auto (src/autoscale.js steps it down while
//          the driving frames are slow), 1, 0.75 or 0.5
//   aa     antialiasing (the canvas's multisampling): on or off. The canvas gets it when the page loads, so a
//          change loads the page again
//   signs  the driver's signs as plates (below), on or off, a tick of its own on the city's page: a change loads it again
//   the experiments (TICKS, #1583): stops, supports, lamps, xmas, tramtypes, as described below, each off or on; a
//          change loads the page again. A line game's page has those that change it, stops and supports: the tram
//          types are the city's page's own, and the lamps need a dark hour, which only that page has.
//          Review mode ignores them and the signs' tick: a reviewer judges the page as it is
// The address's switches, each alone or several together: ?gfx=log,pr1
// An address with `gfx=` draws the page as it comes with exactly what it names and ignores the menu's experiments and the
// signs' tick, whatever it names: ?gfx=pr1 has no experiment and the signs' plates, as has a bare ?gfx=, so a result is
// always its link's. The scale and the antialiasing stay the menu's unless named (pr<n>, noaa): a result carries them apart.
//   log      the logarithmic depth buffer, as before
//   snowall  the snow's noise in every weather, as before
//   front    front faces only on the ground and the buildings (src/groundDraw.js, src/buildings.js). For timing
//            only: roofs are wound inwards, so some vanish and others show their dark insides (2026-11-27)
//   pr<n>    the pixel ratio at most n (pr1, pr0.75; without it the display's, at most 1.75), and no render scale:
//            a measurement draws what it asked for
//   noaa     no antialiasing, whatever the menu's setting
//   nofartrams  city only: the timetable's hybrid T3s far off drawn as their own models, not as instances (src/farTrams.js, #908)
//   nonearinst  city only: the nearer ones drawn as their own models too, not as instances (src/nearTrams.js, #908)
//   notrafficscan  city only: every car searches all obstacles and every walker its clear pavement in each step,
//            as before 2026-12-20. Without it cars keep a list of the obstacles near them for 1/15 s and walkers
//            their clear pavement for 1/10 s, which decides the same (#1429: 1,170 paired samples equal) and
//            costs a tenth less of the traffic's time
//   nosigns  city only: the driver's signs drawn one by one, as before #1521. Without it they are plates of one
//            atlas, two draw calls for all of them, with the section insulators', the radio receivers' and the
//            photographed ones (src/signPlates.js)
//   tramtypes  city only: the timetable's low-floor trams as the 15T, KT8D5R.N2P, 14T and 52T (src/cityTramTypes.js, #1520)
//   supports  city only: the overhead line's masts, arms and rosettes as Prague has them (src/supportModels.js, #1234)
//   stops     city only: the stops' furniture as Prague has it, posts, shelters, railings and the rest (src/stopModels.js, #889)
//   lamps     city only: the street lamps as models by day too (src/lampModels.js, #1089), of tiles whose records name
//            their types; after dark they stand without it (src/daylight.js, #1557)
//   xmas      with lamps: the Christmas lights on their masts (src/xmasModels.js), of tiles whose records name them (#1089)
//   nolog    the frame-time log off (src/perf.js): no frame counted, no named parts, GPU passes, browser records or
//            programs' compiles watched; what the logging itself costs is the difference (#1225)
// A performance test's result and a note carry the list (the menu's experiments in it as if named), the scale and what
// the canvas got (src/perf.js machine), so a number says what it ran with.
import * as THREE from 'three';

const KNOWN = ['log', 'snowall', 'front', 'noaa', 'nolog', 'nofartrams', 'nonearinst', 'notrafficscan', 'nosigns', 'tramtypes', 'supports', 'stops', 'lamps', 'xmas'];
const params = new URLSearchParams(location.search);
// Whether this is the city's page (src/main.js then starts src/cityMain.js): `?line=city`, or no line named, but for a line's
// review mode, its street bot and the performance test's reference run, which take the last line played
export const CITY_PAGE = params.get('line') === 'city' || (!params.has('line') && !['review', 'bot', 'reftest'].some((k) => params.has(k)));

// the menu's settings: their values (the first is the default) and where the browser keeps them
const OFF = ['off', 'on'];
export const SETTINGS = { scale: ['1', '0.75', '0.5', 'auto'], aa: ['on', 'off'], stops: OFF, supports: OFF, signs: ['on', 'off'], lamps: OFF, xmas: OFF, tramtypes: OFF };
// the experiments this page's menu offers (src/menu.js), in its order
export const TICKS = CITY_PAGE ? ['stops', 'supports', 'tramtypes', 'lamps', 'xmas'] : ['stops', 'supports'];
const STORE = 'tram.gfx';
function stored() {
  try { const o = JSON.parse(localStorage.getItem(STORE) || '{}'); return o && typeof o === 'object' ? o : {}; } catch { return {}; }
}
export function setting(name) {
  const v = stored()[name];
  return SETTINGS[name].includes(v) ? v : SETTINGS[name][0];
}
export function setSetting(name, value) {
  if (!SETTINGS[name].includes(value)) return;
  try { localStorage.setItem(STORE, JSON.stringify({ ...stored(), [name]: value })); } catch { /* storage unavailable */ }
}

export const BY_ADDRESS = params.has('gfx'); // (the address decides: the menu's experiments ignored)
const ticked = () => (params.has('review') ? [] : [...(CITY_PAGE && setting('signs') === 'off' ? ['nosigns'] : []),
  ...TICKS.filter((s) => setting(s) === 'on' && (s !== 'xmas' || setting('lamps') === 'on'))]);
const asked = BY_ADDRESS ? params.get('gfx').split(',').map((s) => s.trim()).filter(Boolean) : ticked();
const pr = asked.map((s) => /^pr(\d+(?:\.\d+)?)$/.exec(s)).find(Boolean);
const list = asked.filter((s) => KNOWN.includes(s) || (pr && s === pr[0]));
for (const s of asked) if (!list.includes(s)) console.warn(`gfx: unknown switch "${s}" (${KNOWN.join(', ')}, pr<n>)`);

export const GFX = {
  key: list.join(','),                         // what is drawn with, by the address or the menu's experiments, for the results
  logDepth: list.includes('log'),
  antialias: !list.includes('noaa') && setting('aa') === 'on',
  snowAlways: list.includes('snowall'),
  trafficScan: !list.includes('notrafficscan'),
  supports: list.includes('supports'),
  stops: list.includes('stops'),
  lamps: list.includes('lamps'),
  xmas: list.includes('xmas'),
  signs: !list.includes('nosigns'),
  farTrams: !list.includes('nofartrams'),
  nearTrams: !list.includes('nonearinst'),
  tramTypes: list.includes('tramtypes'),
  side: list.includes('front') ? THREE.FrontSide : THREE.DoubleSide,
  maxPixelRatio: pr ? Math.max(0.25, +pr[1]) : 1.75,
  fixed: !!pr,                                 // (pr<n>: the pixel ratio as asked, no render scale)
  nolog: list.includes('nolog'),               // (the frame-time log off: src/perf.js)
  scale: 1,                                    // the render scale now drawn with (src/main.js applyScale)
  auto: null,                                  // what the automatic scale decided, in order (src/autoscale.js log)
};
// "&gfx=…" for an address that opens another line with the same switches (the reference test): the address's only. The menu's
// experiments are kept, so the other page reads its own, and its menu can still change them
export const gfxQuery = BY_ADDRESS ? `&gfx=${encodeURIComponent(GFX.key)}` : '';
