// SPDX-License-Identifier: AGPL-3.0-or-later
// Exterior panels (#1572). PID, Seznam certifikovaných zařízení TRAM 2026-03-16,
// DPT1/2/3. Physical columns, rows, and the face on a section are separate choices.
// Never use the duty/run number as a fleet number.
import { callsOn } from './cityRun.js';
import { tramMatrix } from './tramMatrix.js';

const narrow = new Set(['KT8', 'KT8D5R.N2P', '14T', 'T3R.P', 'T3R.PLF']);
// Observations through Dec 2026. A dated individual fit overrides the model's
// typical equipment. Where the timetable has only a type it cannot identify a car.
const amberKT = new Set([9059, 9089, 9094, 9098, 9099, 9101, 9102, 9104, 9105, 9107, 9108, 9109, 9110]);
const green14 = new Set([9122, 9126, 9132, 9138, 9146, 9149, 9162, 9168]);
const greenPLF = new Set([8264, 8276, 8277, 8278, 8279, 8281, 8284]);

export function hardware(type, fleet, installed) {
  const car = Number(fleet);
  const lowerBox = type === '15T' && (car === 9224 || car === 9245);
  const family = installed || (lowerBox ? 'em' : null) || ((type === 'KT8' || type === 'KT8D5R.N2P') && !amberKT.has(car)
    || type === '14T' && green14.has(car) || type === 'T3M' || type === 'T3M2-DVC'
    || type === 'T3R.P' || type === 'T3R.PLF' && greenPLF.has(car) ? 'buse' : 'bustec');
  const green = family === 'buse';
  const number = green ? 28 : 32, side = green ? 112 : 120;
  const front = type === 'T3M' || type === 'T3M2-DVC' ? number : narrow.has(type) ? side : 144;
  // The short end windows of a 52T can stack route above destination (9503,
  // 9518). 9506 has the long composition there. Leave the centre panels alone.
  const stacked = type === '52T' && family === 'bustec' && car !== 9506;
  const boarding = type === '15T' && family === 'bustec';
  const split = lowerBox && family === 'em';
  return { family, stacked, boarding, split, kind: green ? 1 : family === 'em' ? 2 : 0, height: family === 'em' ? 20 : 19, front, side, number };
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
