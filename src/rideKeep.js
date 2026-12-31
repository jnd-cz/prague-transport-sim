// SPDX-License-Identifier: AGPL-3.0-or-later
// The last ride kept on this device (#1261; src/cityDrive.js `keep`): written, read back, and what the card after a lost
// graphics context says of it (#1605, #1652). A write can fail (the storage full or shut off), do nothing, or be
// overwritten by another tab at once. Read back equal, the browser holds the ride now. Whether it is on the disk the
// page cannot know: a browser that crashes in the seconds after may still lose it.
import { t } from './i18n.js';
import { fmtTime } from './game.js';

// { build (the graph's), edge, off, dir (the way along it), x, y (its place), and since #1261 what Continue begins }
export const KEPT = 'tram.cityPlace';

// the ride's record written: true where it reads back as it was written
export function writeRide(rec) {
  try {
    const text = JSON.stringify(rec);
    localStorage.setItem(KEPT, text);
    return localStorage.getItem(KEPT) === text;
  } catch { return false; }
}

// the kept ride Continue begins, or null (none, or only a place kept before #1261)
export function readRide() {
  try { const k = JSON.parse(localStorage.getItem(KEPT) || 'null'); return k && typeof k.url === 'string' ? k : null; } catch { return null; }
}

// what the card says of ride `id`, `kept` whether it was written just now: kept from here; from where it was last kept; or not
export function keptWord(id, kept) {
  if (kept) return t('gl.keptRide');
  const k = readRide();
  return k?.id === id && Number.isFinite(k.clock) ? t('gl.keptBefore', { time: fmtTime(k.clock).slice(0, 5) }) : t('gl.notKept');
}
