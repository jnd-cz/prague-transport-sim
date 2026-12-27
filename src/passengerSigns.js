// SPDX-License-Identifier: AGPL-3.0-or-later
// Exterior panels (#1572). PID, Seznam certifikovaných zařízení TRAM 2026-03-16,
// DPT1/2/3. Physical columns, rows, and the face on a section are separate choices.
// Never use the duty/run number as a fleet number.
import { callsOn } from './cityRun.js';
// The normal city menu and printed plates need no glyph data. Modern panels
// and T3M canvases share the first request. A later sign can retry a failed load.
export let tramMatrix;
let loading;
export function loadSignFont() {
  return loading ??= import('./tramMatrix.js').then((m) => {
    tramMatrix = m.tramMatrix;
  }, (e) => {
    loading = null;
    console.warn('Could not load tram display lettering', e);
  });
}

// The service table assigns a vehicle type, never a fleet number. Expose that
// assumption in the inspector. The equipment bench also exercises other layouts.
const narrow = new Set(['KT8', 'KT8D5R.N2P', '14T', 'T3R.P', 'T3R.PLF']);
export function hardware(type, layout = null) {
  const family = layout?.family ?? (['KT8', 'KT8D5R.N2P', 'T3M', 'T3M2-DVC', 'T3R.P'].includes(type) ? 'buse' : 'bustec');
  const green = family === 'buse';
  const number = green ? 28 : 32, side = green ? 112 : 120;
  const front = type === 'T3M' || type === 'T3M2-DVC' ? number : narrow.has(type) ? side : 144;
  const stacked = type === '52T' && family === 'bustec' && !layout?.long;
  const boarding = type === '15T' && family === 'bustec';
  const split = type === '15T' && family === 'em' && !!layout?.split;
  return { family, stacked, boarding, split, kind: green ? 1 : family === 'em' ? 2 : 0, height: family === 'em' ? 20 : 19,
    front, side, number, assumed: !layout, glyphs: 'observed and reconstructed', estimatedGrid: family === 'em' || stacked };
}

// Each car occupies one array layer. Stacked bands, with dark gutters, let
// trilinear minification average the dots without picking up a neighbouring face.
export const STRIDE = 160, BAND = 32, LAYER = STRIDE * BAND * 3;
export const ROLES = ['front', 'side', 'number'];
export function writeSigns(dst, offset, profile, state, sideOnly = false) {
  const { family, height } = profile;
  for (let k = 0; k < ROLES.length; k++) {
    if (sideOnly && k !== 1) continue;
    const role = ROLES[k], width = profile[role];
    const mask = tramMatrix({ ...state, family, role, width, height });
    if (mask.length !== width * height) throw new RangeError('matrix dimensions for ' + role);
    const start = offset + k * BAND * STRIDE;
    dst.fill(0, start, start + BAND * STRIDE);
    for (let y = 0; y < height; y++) dst.set(mask.subarray(y * width, (y + 1) * width), start + (6 + y) * STRIDE + 8);
  }
  // The 15T and 52T never need both compact layouts. The 15T lower
  // row slides in the shader. Opening the doors never uploads a new mask.
  if ((profile.boarding && !sideOnly) || profile.split) {
    const role = profile.split ? 'upper' : 'boarding';
    const mask = tramMatrix({ ...state, family, role, width: 96, height });
    const start = offset + 2 * BAND * STRIDE;
    for (let y = 0; y < height; y++) dst.set(mask.subarray(y * 96, (y + 1) * 96), start + (6 + y) * STRIDE + 52);
  }
  if (profile.stacked && !sideOnly) {
    // Reuse the empty part of the number band. Columns 48..155 include
    // dark margins either side of the shorter illuminated area.
    const short = tramMatrix({ ...state, family, role: 'stacked', width: 64, height });
    const start = offset + 2 * BAND * STRIDE;
    for (let y = 0; y < height; y++) dst.set(short.subarray(y * 64, (y + 1) * 64), start + (6 + y) * STRIDE + 70);
  }
}

// The PID feed uses paired letters (tools/announcements.py). Retain them only
// in the display state, leaving names used for navigation and speech untouched.
export function withTransfer(name, icons) {
  if (!name || !icons) return name;
  const metro = [...icons.matchAll(/M([a-d])/g)].map(m => m[1].toUpperCase()).join('');
  return name + (/Ra|Sb/.test(icons) ? ' [R]' : '') + (metro ? ' [' + metro + ']' : '');
}

// Match displayed calls to positions once per trip. Skipped calls and unmapped
// stops must not advance every subsequent label by one.
export function signCalls(day, trip, stops) {
  if (!day?.names || !stops || !trip) return [];
  return callsOn(day, trip.i, stops).map(([k, , c]) => ({
    s: stops[k][1], name: withTransfer(day.names[day.calls[trip.i][2 * c]], day.signIcons?.get(stops[k][0])),
  })).filter((q) => q.name);
}

export function nextCall(calls, s) {
  let lo = 0, hi = calls.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (calls[mid].s < s - 2) lo = mid + 1; else hi = mid;
  }
  return lo;
}
