// SPDX-License-Identifier: AGPL-3.0-or-later
// The run cards from a GTFS zip (#985, #26): the vehicle runs of src/gtfsRuns.js (in its worker) for the line's
// timetable trips, as src/main.js runNumber reads them: `data.runs[trip] = { depot, run }`, the depot's digit and the
// run's number (801 = depot 8, run 01). A timetable trip is the feed's trip of the line that leaves the line's first
// stop (by name) at the same second; one with no such trip, or several, keeps the placeholder card.

// cards[k] for each timetable trip k: { depot, run, trip } or null. `trips`: the worker's [[id, line, first stop's
// name, departure s]]; `runs`: its runs (each trip's card is its vehicle stretch's digit, else the run's).
export function cardsFor(trips, runs, line, firstStop, timetable) {
  const at = new Map();
  for (const [id, l, name, dep] of trips) {
    if (l !== line || name !== firstStop) continue;
    at.set(dep, at.has(dep) ? null : id); // (two trips at one second: neither)
  }
  const card = new Map();
  for (const r of runs) {
    for (const v of r.vehicles) {
      const depot = v.digit ?? r.digit;
      for (const id of v.trips) card.set(id, depot == null ? null : { depot, run: r.number, trip: id });
    }
  }
  return timetable.map((row) => {
    const id = at.get(row[0]);
    return id ? card.get(id) ?? null : null;
  });
}

// Read a zip in the worker: resolves { date, runs, trips, ms } (with `calls`: also names and calls, the trips' stops;
// with `ids` too their GTFS IDs, stopIds and callStops;
// src/gtfsRunsWorker.js); `date` (YYYY-MM-DD) falls back to the feed's first day when the zip does not cover it.
// (`layouts`: run orders the day may borrow, src/timetables.js layoutsFor; the answer's `layout` names the one taken)
// (`buffer` may be the host's timetable pack instead, { network, timetable } ArrayBuffers, #1210)
// (`shapes`: the day's tram shapes too, their stops' places and names: src/gtfsRuns.js dayShapes, #1017)
export function readRuns(buffer, facts, date = null, { calls = false, ids = false, shapes = false, layouts = [], boardStops = [] } = {}) {
  return new Promise((resolve, reject) => {
    const w = new Worker(new URL('./gtfsRunsWorker.js', import.meta.url), { type: 'module' });
    w.onmessage = ({ data }) => {
      w.terminate();
      if (data.error) reject(new Error(data.error));
      else resolve(data);
    };
    w.onerror = (e) => { w.terminate(); reject(new Error(e.message || 'the timetable worker failed')); };
    if (buffer.network) w.postMessage({ id: 1, pack: buffer, date, calls, ids, shapes, boardStops }, [buffer.network, buffer.timetable]);
    else w.postMessage({ id: 1, buffer, date, orFirstDay: true, facts, calls, ids, shapes, layouts, boardStops }, [buffer]);
  });
}

// How much of a day's runs rule 2 guessed (#1299): the joins the feed does not give in its order, stitches and filled
// holes (two each) alike (a GTFS day's `stitched` pairs, a pack's `stitches` counts). Provisional where they are 3 % of the day's trips or more (5 at least).
// The host's pack of 2026-12-20 (32 days): the ordinary days 0-60 joins (0-1.0 %: a feed's own release day and a day
// borrowing an order of its kind), the holiday days filed in pieces 221-941 (6.4-20.6 %). Each trip stays right; a
// run's next trip may not.
export function provisional(day) {
  const guessed = day.runs.reduce((n, r) => n + (r.stitched?.length ?? r.stitches ?? 0), 0);
  return { guessed, provisional: guessed >= Math.max(5, 0.03 * day.trips.length) };
}

// today in Prague's time zone, as YYYY-MM-DD (the service day the cards are for)
export function pragueToday(now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Prague' }).format(now);
}
