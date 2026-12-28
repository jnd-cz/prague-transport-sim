// SPDX-License-Identifier: AGPL-3.0-or-later
// Independent analog pedals through the Gamepad API. Match the browser's layout as well as its device ID.
export const PEDAL_KEY = 'tram.pedals';
const MIN_TRAVEL = 0.15; // Reject small changes such as movement of a wheel held at rest.

export function pedalDevice(g) {
  return JSON.stringify([g.id, g.mapping, g.axes.length, g.buttons.length]);
}

function validAxis(a) {
  return a && Number.isInteger(a.axis) && a.axis >= 0
    && Number.isFinite(a.rest) && Math.abs(a.rest) <= 1
    && Number.isFinite(a.full) && Math.abs(a.full) <= 1
    && Math.abs(a.full - a.rest) >= MIN_TRAVEL;
}

function readCalibration() {
  try {
    const p = JSON.parse(localStorage.getItem(PEDAL_KEY));
    if (typeof p?.device === 'string' && typeof p.name === 'string'
      && validAxis(p.drive) && validAxis(p.brake) && p.drive.axis !== p.brake.axis) return p;
  } catch { /* missing, invalid or unavailable storage */ }
  return null;
}

let calibration = readCalibration();
export const getPedalCalibration = () => calibration;
export function keepPedalCalibration(keep) {
  try {
    if (keep && calibration) localStorage.setItem(PEDAL_KEY, JSON.stringify(calibration));
    else localStorage.removeItem(PEDAL_KEY);
  } catch { /* keep using the in-memory calibration */ }
}
export function setPedalCalibration(value, keep) {
  calibration = value;
  keepPedalCalibration(keep);
}

// Capture one pedal while everything else stays still. A combined axis can pass this step for either
// pedal on its own, so the caller also checks that the two captured axes differ and can travel together.
export function capturePedal(rest, axes) {
  const changed = axes.map((full, axis) => ({ axis, rest: rest[axis], full })).filter(validAxis);
  return changed.length === 1 ? changed[0] : null;
}

export function pedalTravel(axes, { axis, rest, full }) {
  const travel = (axes[axis] - rest) / (full - rest);
  if (!Number.isFinite(travel)) return null;
  // Ignore small movements at rest without shifting the T3's contact angles.
  return travel <= 0.01 ? 0 : Math.min(1, travel);
}

const G29 = { drive: { axis: 2, rest: 1, full: -1 }, brake: { axis: 5, rest: 1, full: -1 } };
export function g29Layout(g) {
  // Logitech G29, Windows/Firefox USB layout measured in the player's report (#592).
  return !g.mapping && g.id.startsWith('046d-c24f-') && g.axes.length === 10 && g.buttons.length === 25 ? G29 : null;
}

export function pedalSample(g, layout) {
  const drive = pedalTravel(g.axes, layout.drive), brake = pedalTravel(g.axes, layout.brake);
  return drive === null || brake === null ? null : { index: g.index, drive, brake };
}
