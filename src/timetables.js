// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetables in this browser (#985): the game's (data/tram.gtfs.zip, the pinned feed's trams, tools/tram_feed.py)
// and the ones the player loads (PID's zip as downloaded, or an older one), each kept as its trams' part
// (src/tramFeed.js) in the origin's private file system, beside the add-on packages (src/packages.js). Each is named
// by the days it covers (feed_info.txt) and a hash of its text, so nothing else need be stored about it.
//
// A day is read from the newest timetable that covers it (the latest first day, then the latest last day): a fresh
// download adds the coming days and an older one keeps serving its past ones. Nothing is replaced on its own; the
// Data tab lists them and removes one on the player's word.
//
// The host's archive (#1201, tools/timetable.php: timetables/ beside the page) adds its versions to these: a past day's
// own timetable and the run orders of feeds released on each day type. PID's file lays out run by run only the day type
// a feed is released on (#985), so a day borrows the order of the release day holding the most of its trips
// (src/gtfsRuns.js chooseLayout): the archive's orders whose release day has the day's own timetable, or was the same
// day of the week, and the player's kept timetables' own (each kept with its order). Offline, or on a host without an
// archive, the game's and the player's timetables serve as before.
import { tramCut, zipFiles } from './tramFeed.js';
import { readFeed, pieces } from './gtfsRuns.js';
import { crc32 } from './buildId.js';
import { patient } from './patient.js';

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
  return b.start.localeCompare(a.start) || b.end.localeCompare(a.end) || (b.name ?? '').localeCompare(a.name ?? ''); // (the game's has no name)
}

// keep a GTFS zip (its trams' part): resolves its entry as listTimetables gives it; the same timetable twice is one
// (and its release day's run order beside it, <name without .zip>.order.json, as the host's archive keeps one)
export async function keepTimetable(buffer) {
  const { files, start, end } = await tramCut(buffer);
  if (!files.has('trips.txt') || !start || !end) throw new Error('not a GTFS timetable with trams and feed_info.txt');
  const text = new TextEncoder().encode([...files.values()].join('\u0000'));
  const name = `${start}-${end}-${crc32(text)}.zip`; // (crc32: 8 hex digits)
  const blob = await zipFiles(files);
  const order = await releaseOrder(await blob.arrayBuffer(), start);
  if (canKeep()) {
    navigator.storage.persist?.().catch(() => {});
    await writeFile(name, blob);
    await writeFile(orderName(name), new Blob([JSON.stringify({ name, day: start, pieces: order })]));
  }
  return { name, start, end, size: blob.size, added: Date.now(), blob, order };
}

async function writeFile(name, blob) {
  const w = await (await (await home()).getFileHandle(name, { create: true })).createWritable();
  await w.write(blob);
  await w.close();
}

const orderName = (name) => `${name.slice(0, -4)}.order.json`;
const iso = (ymd) => `${ymd.slice(0, 4)}-${ymd.slice(4, 6)}-${ymd.slice(6, 8)}`;

// rule 1's pieces of a feed's release day (its first), as lists of trip ids: the order other days may borrow
export async function releaseOrder(buffer, start) {
  return pieces((await readFeed(buffer, iso(start))).trips).map((p) => p.map((t) => t.id));
}

export async function readTimetable(name) {
  return (await (await (await home()).getFileHandle(name)).getFile()).arrayBuffer();
}

export async function removeTimetable(name) {
  await (await home()).removeEntry(name);
  await (await home()).removeEntry(orderName(name)).catch(() => {});
}

// ------------------------------------------------------------------ the host's archive (#1201)
// { versions, pack }: its versions [{ name, start, end, days: {YYYYMMDD: signature}, trips, zip, order, archive: the
// folder's URL }] and its timetable pack (#1210: { pack: true, name, network, start, end, archive }, the month of every
// mode with the trams' runs chained on the host) or null; none where there is no archive
export async function archiveIndex(base = 'timetables/') {
  try {
    const r = await patient(`${base}index.json`, { init: { cache: 'no-cache' } });
    if (!r.ok) return { versions: [], pack: null };
    const j = r.json();
    const versions = (j.versions || []).filter((v) => NAME.test(v.name)).map((v) => ({ ...v, archive: base }));
    const p = j.pack;
    let pack = null;
    if (p && /^network-[0-9a-f]{8}\.ttp$/.test(p.network) && /^timetable-\d{8}-\d+-[0-9a-f]{8}\.ttp$/.test(p.timetable)
        && /^\d{8}$/.test(p.first) && p.days > 0) {
      const end = new Date(Date.UTC(+p.first.slice(0, 4), +p.first.slice(4, 6) - 1, +p.first.slice(6, 8) + p.days - 1));
      pack = { pack: true, name: p.timetable, network: p.network, start: p.first, end: end.toISOString().slice(0, 10).replaceAll('-', ''),
        archive: base };
    }
    return { versions, pack };
  } catch { return { versions: [], pack: null }; }
}

export async function archiveVersions(base = 'timetables/') {
  return (await archiveIndex(base)).versions;
}

// a day's timetable as an ArrayBuffer: the game's, one the player loaded this visit, a kept one or an archive's cut
// (fetched; the browser's HTTP cache keeps it)
// (the host's pack: { network, timetable }, both fetched; src/runCards.js readRuns takes either)
export async function timetableBuffer(pick, game = null) {
  if (pick === game) return game.buffer.slice(0);
  if (pick.pack) {
    const get = async (n) => { const r = await patient(pick.archive + n); if (!r.ok) throw new Error(`${pick.archive}${n}: ${r.status}`); return r.bytes.buffer; };
    const [network, timetable] = await Promise.all([get(pick.network), get(pick.name)]);
    return { network, timetable };
  }
  if (pick.blob) return pick.blob.arrayBuffer();
  if (pick.archive) {
    const r = await patient(pick.archive + pick.name);
    if (!r.ok) throw new Error(`${pick.archive}${pick.name}: ${r.status}`);
    return r.bytes.buffer;
  }
  return readTimetable(pick.name);
}

const weekday = (ymd) => new Date(`${iso(ymd)}T12:00:00Z`).getUTCDay();

// The run orders a day (YYYY-MM-DD) may borrow, [{ name, start, pieces }]: of the archive's, those whose release day
// has the day's own timetable (its signature in the newest version covering it), then those released on the same day
// of the week, newest first, at most `max`; and the kept timetables' own orders of those released on that day of the
// week (an order missing for one kept before #1201 is made once and kept). src/gtfsRuns.js chooseLayout picks.
export async function layoutsFor(date, archive = [], kept = [], max = 3) {
  const ymd = date.replaceAll('-', ''), wd = weekday(ymd);
  const own = [...archive].sort(newestFirst).find((v) => v.days?.[ymd])?.days[ymd];
  const withOrder = archive.filter((v) => v.order).sort(newestFirst);
  const picks = [...new Set([...withOrder.filter((v) => own && v.days?.[v.start] === own),
    ...withOrder.filter((v) => weekday(v.start) === wd)])].slice(0, max);
  const out = [];
  for (const v of picks) {
    try {
      const r = await patient(v.archive + v.order);
      if (r.ok) out.push({ name: v.name, start: v.start, pieces: r.json().pieces });
    } catch { /* (an order not to be had: the day goes without it) */ }
  }
  for (const k of kept) {
    if (weekday(k.start) !== wd || out.some((o) => o.name === k.name)) continue;
    let pcs = k.order ?? null;
    if (!pcs && canKeep()) {
      try {
        pcs = JSON.parse(await (await (await (await home()).getFileHandle(orderName(k.name))).getFile()).text()).pieces;
      } catch {
        try {
          pcs = await releaseOrder(await readTimetable(k.name), k.start);
          await writeFile(orderName(k.name), new Blob([JSON.stringify({ name: k.name, day: k.start, pieces: pcs })]));
        } catch { pcs = null; }
      }
    }
    if (pcs) out.push({ name: k.name, start: k.start, pieces: pcs });
  }
  return out;
}

// the timetable for a day (YYYY-MM-DD) among `list` (entries with start, end), or null
export function timetableFor(list, date) {
  const ymd = date.replaceAll('-', '');
  return [...list].sort(newestFirst).find((t) => t.start <= ymd && ymd <= t.end) ?? null;
}

// The timetable a day is read from, as the menu's run picker and the city's page pick it: the newest of `kept`, `game`
// (the game's own) and the archive's cuts (`archive`, archiveVersions; one the player keeps too is theirs) covering
// `date` (YYYY-MM-DD), else the game's on its first day (else the newest kept one): { pick, date, archived }, pick null
// where there is none; archived: a newer timetable is known (the day's times are from an older feed, #1201)
// The host's pack (`pack`, archiveIndex) comes first where it covers the day: its runs were chained on the host, each day
// from the feed released on it or with the order of a feed of its kind (#1210); archived: a day before the newest feed's.
export function dayTimetable(kept, game, date, archive = [], pack = null) {
  const pool = timetablePool(kept, game, archive), ymd = date.replaceAll('-', '');
  if (pack && pack.start <= ymd && ymd <= pack.end) return { pick: pack, date, archived: ymd < newestStart([...pool, ...archive]) };
  const pick = timetableFor(pool, date);
  if (pick) return { pick, date, archived: newestFirst(pick, [...pool].sort(newestFirst)[0]) > 0 };
  const p = game ?? kept[0] ?? null;
  return { pick: p, date: p && `${p.start.slice(0, 4)}-${p.start.slice(4, 6)}-${p.start.slice(6, 8)}`, archived: false };
}

// The quiet days of the newest timetable among `list` (entries with start, end), for a ride that wants few trams round it
// (the first screen's, #1450), in the order they are tried: its Sundays, then its Saturdays (YYYY-MM-DD)
export function quietDays(list) {
  const t = [...list].sort(newestFirst)[0], out = [[], []];
  if (!t) return [];
  const d = new Date(`${iso(t.start)}T12:00:00Z`);
  for (let i = 0; i < 400; i++, d.setUTCDate(d.getUTCDate() + 1)) {
    const day = d.toISOString().slice(0, 10), wd = d.getUTCDay();
    if (day.replaceAll('-', '') > t.end) break;
    if (wd === 0 || wd === 6) out[wd === 0 ? 0 : 1].push(day);
  }
  return out.flat();
}

// Which of `stops` (platforms' ids) have no tram to show a ride that passes them from `clock` (s) on: none leaves there
// between `lasts` s later, the ride over by then, and an hour after its start, so that one is on the platform's board
// (src/pidDepartures.js: the next hour's) whenever the ride comes. `day`: the worker's answer with calls and ids
// (src/runCards.js readRuns). A trip's last call is no departure.
export const RIDE_LASTS = 1800;
export function unserved(day, stops, clock, lasts = RIDE_LASTS) {
  const left = new Set(stops);
  day.callStops?.forEach((calls, i) => {
    for (let c = 0; c + 1 < calls.length; c++) {
      const at = day.calls[i][2 * c + 1];
      if (at >= clock + lasts && at < clock + 3600) left.delete(day.stopIds[calls[c]]);
    }
  });
  return [...left];
}

// The quiet day of a ride by its platforms (#1665): the first of `days` (quietDays) on which a tram leaves every one of
// `stops` at the ride's hour (unserved), of the first `most`; where none does, the one with the fewest without, the
// earliest of those. A weekend's diversion otherwise left the first ride's boards blank: on Sunday 2026-10-25 no tram ran
// past Královský letohrádek from 06:46 to 16:03. `read(date)`: the day read, { day } with it.
// { date, got (what `read` gave), tried: [{ date, without: [platforms' ids] }] }, or null for no days
export async function pickQuietDay(days, stops, clock, read, most = 4) {
  const tried = [];
  let best = null, error = null;
  for (const date of days.slice(0, most)) {
    let got;
    try { got = await read(date); } catch (e) { error = e; continue; }
    const without = unserved(got.day, stops, clock);
    tried.push({ date, without });
    if (!best || without.length < best.without.length) best = { date, got, without };
    if (!without.length) break;
  }
  if (!best && error) throw error;
  return best && { date: best.date, got: best.got, tried };
}

// the first day of the newest timetable among `list` (YYYYMMDD; '' for none)
export function newestStart(list) {
  return list.reduce((m, t) => (t.start > m ? t.start : m), '');
}

// the timetables a day may be read from: the kept ones, the game's and the archive's cuts the player does not keep
export function timetablePool(kept, game, archive = []) {
  const names = new Set(kept.map((k) => k.name));
  return [...kept, ...(game ? [game] : []), ...archive.filter((v) => v.zip && !names.has(v.name))];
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
