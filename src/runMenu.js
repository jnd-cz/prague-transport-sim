// SPDX-License-Identifier: AGPL-3.0-or-later
// The menu's run picker and its timetables (#985; src/main.js's until #1202, now the city's page's too): the timetables
// the player loaded, kept in this browser (src/timetables.js, the Data tab), and the game's (data/tram.gtfs.zip); the day
// the picker shows (today, or the one picked in it) read from the newest timetable that covers it; its trips by line and
// run, by time or by stop, each with where it is driven (src/runPicker.js). The line game's page gives it its line and
// its own timetable's trips (`here`); the city's page none (src/cityMenu.js). The status line and the lists are set as
// text (a file's own words).
import { t, onLangChange } from './i18n.js';
import { readRuns, pragueToday, provisional } from './runCards.js';
import { canKeep, keepTimetable, listTimetables, removeTimetable, dayTimetable, daysOf, archiveIndex, timetableBuffer,
  timetablePool, layoutsFor, newestFirst, newestStart } from './timetables.js';
import { runEnds, forward } from './cityRun.js';
import { dayRoutes, matchDay } from './dayRoutes.js';
import { Ways } from './cityRuns.js';
import { tripRows, pickRows, whereDriven, stopNames, hm } from './runPicker.js';
import { feedDays } from './gtfsRuns.js';

const $ = (id) => document.getElementById(id);
const isoDay = (d) => `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
const span = (tt) => `${isoDay(tt.start)} – ${isoDay(tt.end)}`;
const MAX = 500; // rows listed at once

// `vehicleRuns`: data/truth.json's; `lines`: data/lines.json's; `routeFile`: the city's routes (src/routeFile.js) and
// `graph` the track graph they run on, or null; `line`: the page's line ('' on the city's page: every line listed);
// `here()`: Map of its timetable's rows (src/runPicker.js hereIndex); `offDrawn(shape)`: null where a shape runs along its
// drawn route; `stopName()`: the stop field's first name; `onDay(got)`: a day read, what the page makes of it: { found,
// trips } (its line's trips given their run cards) or null; `onNone()`: no timetable for the day; `onPick(x, stop)`: a
// row picked ({ r: the trip, w: where it is driven }, the stop field's name in the stop order); `next()`: whether the
// list, drawn again, picks a run by itself (the city's page, #1202: the one picked before, else the one leaving next)
export function initRunPicker({ vehicleRuns, boardStops = [], lines = [], routeFile = null, graph = null, line = '', here = () => new Map(),
  offDrawn = () => null, stopName = () => '', onDay = () => null, onNone = () => {}, onPick, next = null }) {
  let gtfsMsg = ['data.gtfsAbout', {}], gameTimetable = null;
  const session = []; // (the timetables loaded where this browser keeps none: for this visit)
  const showGtfs = () => { $('gtfsStatus').textContent = t(gtfsMsg[0], gtfsMsg[1]); };
  function listGtfs(kept) {
    const box = $('gtfsList');
    box.replaceChildren();
    const row = (text, remove) => {
      const p = document.createElement('div');
      p.className = 'dim';
      p.textContent = text;
      if (remove) {
        const b = document.createElement('button');
        b.textContent = t('data.gtfsRemove');
        b.addEventListener('click', remove);
        p.append(' ', b);
      }
      box.append(p);
    };
    if (gameTimetable) row(`${t('data.gtfsGame')}: ${span(gameTimetable)}`);
    for (const tt of kept) {
      row(`${span(tt)} · ${(tt.size / 1e6).toFixed(1)} MB`, async () => {
        if (tt.blob) session.splice(session.indexOf(tt), 1);
        else await removeTimetable(tt.name).catch(() => {});
        await applyCards();
      });
    }
  }
  // (the day the cards and the run picker show: today, or the one picked in the picker; `day`: its read)
  let wantDay = null, day = null, dayRows = [], pickShown = [], keptNow = [], archive = null, pack = null, dayMarks = '', depotTrack = null;
  async function applyCards() {
    const kept = keptNow = [...await listTimetables().catch(() => []), ...session];
    if (!archive) ({ versions: archive, pack } = await archiveIndex()); // (the host's archive and pack, #1201, #1210)
    listGtfs(kept);
    const { pick, date, archived } = dayTimetable(kept, gameTimetable, wantDay ?? pragueToday(), archive, pack);
    fillDays(timetablePool(kept, gameTimetable, archive), date);
    if (!pick) { day = null; onNone(); renderPick(); gtfsMsg = ['data.gtfsAbout', {}]; showGtfs(); return; }
    gtfsMsg = ['data.gtfsBusy', {}];
    showGtfs();
    try {
      const buffer = await timetableBuffer(pick, gameTimetable);
      const layouts = date && !pick.pack ? await layoutsFor(date, archive, kept) : []; // (a pack's runs come chained)
      const got = await readRuns(buffer, { ...vehicleRuns, track: depotTrack }, date, { calls: true, ids: true, shapes: !!routeFile, layouts, boardStops });
      // (the marks of a day not wholly the newest timetable's own, #1201: older times, a borrowed run order; a pack's
      // day names the feed it came from and the order file it borrowed, both named by their first day)
      const lay = got.layout && (layouts.find((l) => l.name === got.layout)?.start ?? got.layout.slice(0, 8));
      const guess = provisional(got); // (#1299: a day the feed files in pieces: its runs' joins mostly guessed)
      dayMarks = (archived ? t('data.gtfsArchived', { date: isoDay(got.source ?? pick.start) }) : '') +
        (lay ? t('data.gtfsOrder', { date: isoDay(lay) }) : '') + (guess.provisional ? t('data.gtfsProvisional', { n: guess.guessed }) : '');
      day = got;
      dayShapes = await shapesOf(got); // (the day's routes by shape, matched where the file has none of theirs, #1017)
      dayRows = tripRows(got, guess);
      endsOf = await cityEnds(got);
      fillPickLists();
      renderPick();
      const mine = onDay(got);
      window.runCards = { date: got.date, from: pick.name ?? 'game', runs: got.runs, cards: mine?.cards ?? [], archived, layout: got.layout, provisional: guess.provisional, guessed: guess.guessed }; // (the console and tests)
      const from = pick === gameTimetable ? t('data.gtfsGame') : span(pick), s = (got.ms / 1000).toFixed(1);
      gtfsMsg = mine ? ['data.gtfsDone', { date: got.date, from, runs: got.runs.length, found: mine.found, trips: mine.trips, s, marks: dayMarks }]
        : ['data.gtfsDay', { date: got.date, from, runs: got.runs.length, s, marks: dayMarks }];
    } catch (e) {
      gtfsMsg = ['data.gtfsFail', { err: String(e?.message || e) }];
    }
    showGtfs();
  }
  // The run picker (#985 step 3): the day's trips by line and run, by time or by stop, each with where it is driven
  function fillDays(all, date) {
    const sel = $('pickDay');
    sel.replaceChildren();
    // (a day read from an older timetable than the newest known is marked as the archive's, #1201; a day of the host's
    // pack, one before the newest feed's first, #1210)
    const newest = [...all].sort(newestFirst)[0], first = newestStart([...all, ...(archive || [])]);
    for (const [d, tt] of daysOf(pack ? [...all, pack] : all)) {
      const ymd = d.replaceAll('-', ''), old = pack && pack.start <= ymd && ymd <= pack.end ? ymd < first : tt !== newest;
      sel.add(new Option(old ? `${d} ${t('pick.archive')}` : d, d));
    }
    sel.value = date ?? '';
  }
  function fillPickLists() {
    const ln = $('pickLine'), was = ln.value || line;
    ln.replaceChildren(new Option(t('pick.allLines'), ''));
    const ls = [...new Set(dayRows.map((r) => r.line))].sort((a, b) => (+a || 1e9) - (+b || 1e9) || a.localeCompare(b));
    for (const l of ls) ln.add(new Option(l, l));
    ln.value = ls.includes(was) ? was : '';
    const dl = $('pickStops');
    dl.replaceChildren(...stopNames(day).map((n) => new Option(n)));
    if (!$('pickStop').value) $('pickStop').value = stopName() ?? '';
  }
  // Where each trip's run ends for the player on the city's page (src/cityRun.js runEnds: a turn with no way forward for a
  // one-ended car, a track's end for two-way trams): Map(trip id -> the stop), empty without the city's files
  let endsOf = new Map(), speedsDir = null, dayShapes = null;
  const speeds = async () => {
    if (!speedsDir) {
      const sp = await (await fetch('data/city.speeds.json')).json();
      if (sp.graph !== graph.build) throw new Error(`data/city.speeds.json is of graph build ${sp.graph}`);
      speedsDir = sp.dir;
    }
    return speedsDir;
  };
  async function cityEnds(got) {
    if (!graph || !routeFile) return new Map();
    try {
      return runEnds(got, dayShapes ?? routeFile.byShape, forward(Ways, graph, await speeds()));
    } catch (e) { console.warn('the runs\' ends not found: the picker warns of none', e); return new Map(); }
  }
  // the day's routes by shape (src/dayRoutes.js, #1017): the file's that calls at a shape's trips' stops and runs its way,
  // the others matched over the graph in the page; where that cannot be, the file's by the stops alone
  async function shapesOf(got) {
    if (!routeFile) return null;
    try {
      if (!graph) throw new Error('no track graph');
      return (await matchDay(got, routeFile.file, graph, await speeds())).byShape;
    } catch (e) {
      console.warn('the run picker: the day\'s shapes not matched', e);
      return dayRoutes(got, routeFile.routes).byShape;
    }
  }
  // null where the city's graph covers a shape's route in the day's timetable (data/city.routes.json, src/dayRoutes.js),
  // else why not
  function onGraph(shape) {
    if (!routeFile) return 'no data/city.routes.json';
    const r = dayShapes ? dayShapes.get(shape) : routeFile.route(shape);
    return !r ? `no route of shape ${shape} in data/city.routes.json` : r.status === 'covered' ? null : `the route of shape ${shape}: ${r.status}`;
  }
  function renderPick() {
    const box = $('pickList'), mode = $('pickMode').value;
    $('pickStopBox').hidden = mode !== 'stop';
    box.replaceChildren();
    if (!day) { $('pickNote').textContent = t('pick.none'); pickShown = []; return; }
    const rows = pickRows(dayRows, day, { mode, line: $('pickLine').value, stop: $('pickStop').value.trim() });
    const mine = here(), count = { here: 0, other: 0, city: 0, not: 0 };
    const where = rows.map((r) => {
      const w = whereDriven(r, mine, lines, offDrawn, onGraph);
      count[w.here !== undefined ? 'here' : w.line ? 'other' : w.city ? 'city' : 'not']++;
      return w;
    });
    // (the city's page, #1202: the rows listed round the run it picks, past the first MAX where that one lies further)
    const k = next?.() ? pickIndex(rows, where, mode) : -1, from = k >= MAX ? Math.max(0, Math.min(k - 10, rows.length - MAX)) : 0;
    pickShown = rows.slice(from, from + MAX).map((r, n) => ({ r, w: where[from + n] }));
    for (const [n, { r, w }] of pickShown.entries()) {
      const run = r.run != null ? `${r.guessed ? '≈' : ''}${r.group}/${r.run}` : '–'; // (≈: its joins guessed, #1299)
      const time = hm(mode === 'stop' ? r.at : r.dep);
      const text = mode === 'line'
        ? `${run.padEnd(6)} ${time} ${r.line.padStart(3)} ${r.from} → ${r.to}`
        : `${time} ${r.line.padStart(3)} ${run.padEnd(6)} ${r.from} → ${r.to}`;
      const end = w.city ? endsOf.get(r.id) : null;
      const why = w.here !== undefined ? '' : w.line ? ` — ${t('pick.otherLine', { line: w.line })}`
        : w.city ? ` — ${t('pick.city')}${end ? ` ⚠ ${t('pick.endsAt', { at: end })}` : ''}` : ` — ${t(line ? 'pick.offTrack' : 'pick.offGraph')}`;
      const o = new Option(text + why, n);
      if (w.why) o.title = w.why; // (where its route leaves the drawn one or the graph does not cover it, src/routeFile.js)
      if (end) o.title = t('run.stubEnd', { at: end }); // (a track's end the one-ended car cannot turn at)
      else if (r.guessed) o.title = t('pick.guessed');
      o.disabled = !!w.not;
      box.add(o);
    }
    // (the city's page has no line's own trips: its note counts the others)
    const more = rows.length <= pickShown.length ? '' : from ? t('pick.moreFrom', { shown: pickShown.length, at: hm(mode === 'stop' ? rows[from].at : rows[from].dep) })
      : t('pick.more', { shown: pickShown.length });
    const guessed = pickShown.some(({ r }) => r.guessed) ? ` ${t('pick.guessed')}` : '';
    $('pickNote').textContent = t(line ? 'pick.note' : 'pick.noteCity', { n: rows.length, ...count, more }) + dayMarks + guessed;
    if (k >= 0) pickAt(k - from);
  }
  // The run picked before where the list still has it, else the one leaving next by the device's clock (the earliest
  // once the day's last has left), among those driven on the city's page (the user, 2026-12-11, #1202): its index in
  // `rows` (all of them, not the MAX listed), or -1
  let chosen = null;
  function pickIndex(rows, where, mode) {
    const d = new Date(), now = d.getHours() * 3600 + d.getMinutes() * 60 + d.getSeconds();
    let n = rows.findIndex((r, k) => r.id === chosen && where[k].city), wait = Infinity;
    if (n < 0) {
      rows.forEach((r, k) => {
        const m = ((((mode === 'stop' ? r.at : r.dep) - now) % 86400) + 86400) % 86400; // (a feed's times pass 24:00)
        if (where[k].city && m < wait) { wait = m; n = k; }
      });
    }
    return n;
  }
  // row n of those listed picked, as the player would
  function pickAt(n) {
    const box = $('pickList'), mode = $('pickMode').value;
    box.value = String(n);
    box.options[n].scrollIntoView?.({ block: 'nearest' });
    chosen = pickShown[n].r.id;
    onPick(pickShown[n], mode === 'stop' ? $('pickStop').value.trim() : '');
  }
  // a trip's calls: [{ name, at (its time there, s), si (the call's place in the trip) }]
  const callsOf = (r) => {
    const c = day?.calls?.[r.i] ?? [], out = [];
    for (let k = 0; k < c.length; k += 2) out.push({ name: day.names[c[k]], at: c[k + 1], si: k / 2 });
    return out;
  };
  for (const id of ['pickMode', 'pickLine']) $(id).addEventListener('change', renderPick);
  $('pickStop').addEventListener('change', renderPick);
  $('pickDay').addEventListener('change', () => { wantDay = $('pickDay').value; void applyCards(); });
  $('pickList').addEventListener('change', () => {
    const x = pickShown[+$('pickList').value];
    if (x) chosen = x.r.id;
    if (x) onPick(x, $('pickMode').value === 'stop' ? $('pickStop').value.trim() : '');
  });
  showGtfs();
  onLangChange(() => { showGtfs(); listGtfs(keptNow); if (day) fillPickLists(); renderPick(); });
  $('optGtfs').addEventListener('change', async () => {
    const file = $('optGtfs').files?.[0];
    if (!file) return;
    gtfsMsg = ['data.gtfsBusy', {}];
    showGtfs();
    try {
      const kept = await keepTimetable(await file.arrayBuffer());
      if (!canKeep()) session.push(kept);
    } catch (e) {
      gtfsMsg = ['data.gtfsFail', { err: String(e?.message || e) }];
      showGtfs();
      return;
    }
    $('optGtfs').value = '';
    await applyCards();
  });
  // (the game's timetable, fetched beside the world: nothing waits for it; and the depots nearest by track to each
  // platform, data/city.depots.json, for the runs the timetable gives no depot, #985 step 5)
  void (async () => {
    try {
      const res = await fetch('data/city.depots.json');
      if (res.ok) depotTrack = (await res.json()).stops;
    } catch { /* none in the data: those runs have no depot */ }
    try {
      const res = await fetch('data/tram.gtfs.zip');
      if (res.ok) {
        const buffer = await res.arrayBuffer();
        gameTimetable = { ...(await feedDays(buffer)), buffer, size: buffer.byteLength };
      }
    } catch { /* no timetable in the data: the placeholder cards */ }
    await applyCards();
  })();
  return { apply: applyCards, render: renderPick, calls: callsOf, get day() { return day; }, get shown() { return pickShown; } };
}
