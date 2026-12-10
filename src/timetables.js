// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetables in this browser (#985): the game's (data/tram.gtfs.zip, the pinned feed's trams, tools/tram_feed.py)
// and the ones the player loads (PID's zip as downloaded, or an older one), each kept as its trams' part
// (src/tramFeed.js) in the origin's private file system, beside the add-on packages (src/packages.js). Each is named
// by the days it covers (feed_info.txt) and a hash of its text, so nothing else need be stored about it.
//
// A day is read from the newest timetable that covers it (the latest first day, then the latest last day): a fresh
// download adds the coming days and an older one keeps serving its past ones. Nothing is replaced on its own; the
// Data tab lists them and removes one on the player's word.
import { tramCut, zipFiles } from './tramFeed.js';
import { crc32 } from './buildId.js';

const DIR = 'timetables';
export const canKeep = () => !!navigator.storage?.getDirectory;
const home = async () => (await navigator.storage.getDirectory()).getDirectoryHandle(DIR, { create: true });
const NAME = /^(\d{8})-(\d{8})-([0-9a-f]{8})\.zip$/;

// [{ name, start, end, size, added }] (start, end: YYYYMMDD; added: ms), newest first
export async function listTimetables() {
  if (!canKeep()) return [];
  const out = [];
  for await (const [name, h] of (await home()).entries()) {
    const m = NAME.exec(name);
    if (!m || h.kind !== 'file') continue;
    const f = await h.getFile();
    out.push({ name, start: m[1], end: m[2], size: f.size, added: f.lastModified });
  }
  return out.sort(newestFirst);
}

export function newestFirst(a, b) {
  return b.start.localeCompare(a.start) || b.end.localeCompare(a.end) || b.name.localeCompare(a.name);
}

// keep a GTFS zip (its trams' part): resolves its entry as listTimetables gives it; the same timetable twice is one
export async function keepTimetable(buffer) {
  const { files, start, end } = await tramCut(buffer);
  if (!files.has('trips.txt') || !start || !end) throw new Error('not a GTFS timetable with trams and feed_info.txt');
  const text = new TextEncoder().encode([...files.values()].join('\u0000'));
  const name = `${start}-${end}-${crc32(text)}.zip`; // (crc32: 8 hex digits)
  const blob = await zipFiles(files);
  if (canKeep()) {
    navigator.storage.persist?.().catch(() => {});
    const w = await (await (await home()).getFileHandle(name, { create: true })).createWritable();
    await w.write(blob);
    await w.close();
  }
  return { name, start, end, size: blob.size, added: Date.now(), blob };
}

export async function readTimetable(name) {
  return (await (await (await home()).getFileHandle(name)).getFile()).arrayBuffer();
}

export async function removeTimetable(name) {
  await (await home()).removeEntry(name);
}

// the timetable for a day (YYYY-MM-DD) among `list` (entries with start, end), or null
export function timetableFor(list, date) {
  const ymd = date.replaceAll('-', '');
  return [...list].sort(newestFirst).find((t) => t.start <= ymd && ymd <= t.end) ?? null;
}

// The timetable a day is read from, as the menu's run picker and the city's page pick it: the newest of `kept` and
// `game` (the game's own) covering `date` (YYYY-MM-DD), else the game's on its first day (else the newest kept one):
// { pick, date }, pick null where there is none
export function dayTimetable(kept, game, date) {
  const pick = timetableFor(game ? [...kept, game] : kept, date);
  if (pick) return { pick, date };
  const p = game ?? kept[0] ?? null;
  return { pick: p, date: p && `${p.start.slice(0, 4)}-${p.start.slice(4, 6)}-${p.start.slice(6, 8)}` };
}

// every day the timetables cover, as YYYY-MM-DD, each with the timetable that serves it (for the run picker)
export function daysOf(list) {
  const days = new Map();
  for (const t of [...list].sort(newestFirst)) {
    const d = new Date(Date.UTC(+t.start.slice(0, 4), +t.start.slice(4, 6) - 1, +t.start.slice(6, 8)));
    const last = t.end;
    for (let i = 0; i < 400; i++, d.setUTCDate(d.getUTCDate() + 1)) {
      const iso = d.toISOString().slice(0, 10);
      if (iso.replaceAll('-', '') > last) break;
      if (!days.has(iso)) days.set(iso, t);
    }
  }
  return new Map([...days].sort((a, b) => a[0].localeCompare(b[0])));
}
