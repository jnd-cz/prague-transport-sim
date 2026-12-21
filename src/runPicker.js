// SPDX-License-Identifier: AGPL-3.0-or-later
// The run picker (#985 step 3): every tram trip of the chosen day with its vehicle's run (src/gtfsRuns.js, read in its
// worker with the trips' stops), irregular ones too (short turns, pull-outs and pull-ins, diversions), listed
//   'line': by line, then run number, then departure (a run's trips one after another);
//   'hour': by departure from the first stop;
//   'stop': the trips calling at a stop, any line, by their time there.
// Each says where it can be driven: on the city's page over the track graph (the trip and its vehicle's next trips,
// src/cityRun.js) wherever the graph covers its route, the city mode first (the user, 2026-12-10, #1185); else, legacy,
// here (the line's world has its route: the trip's timetable row) or on another built line (data/lines.json: the same
// line from the same first stop); or not yet (the decision record of 2026-11-29 §2: a route the graph does not cover is
// listed with its reason). Pure: src/main.js draws it.

// the trips of a worker result ({ trips, runs, names, calls }) with their run: [{ i, id, line, from, dep, to, arr,
// head, shape, group, run, digit, nth, of, night, out (its vehicle's first trip: a run may begin in the depot, #1247),
// guessed (on a provisional day, src/runCards.js provisional: its run has joins rule 2 guessed, #1299) }]
export function tripRows(got, { provisional = false } = {}) {
  const runOf = new Map();
  for (const r of got.runs) {
    r.trips.forEach((id, k) => runOf.set(id, { r, k }));
    for (const v of r.vehicles) v.trips.forEach((id, j) => Object.assign(runOf.get(id), { digit: v.digit ?? r.digit, out: j === 0 }));
  }
  return got.trips.map(([id, line, from, dep, to, arr, head, shape], i) => {
    const x = runOf.get(id);
    return { i, id, line, from, dep, to, arr, head, shape: shape || null, group: x?.r.group ?? line, run: x?.r.number ?? null,
      digit: x?.digit ?? null, nth: x ? x.k + 1 : null, of: x?.r.trips.length ?? null, night: !!x?.r.night, out: !!x?.out,
      guessed: provisional && (x?.r.stitched?.length ?? x?.r.stitches ?? 0) > 0 };
  });
}

const lineKey = (l) => [Number.isFinite(+l) ? +l : 1e9, l];

// the rows in the mode's order; 'stop' keeps those calling at `stop` (a stop's name), each with `at` (its time there)
// and `si` (the call's place in the trip); `line` ('' for all) keeps one line's
export function pickRows(rows, got, { mode = 'line', line = '', stop = '' } = {}) {
  let out = line ? rows.filter((r) => r.line === line) : rows.slice();
  if (mode === 'stop') {
    const n = got.names?.indexOf(stop) ?? -1;
    if (n < 0) return [];
    const hits = [];
    for (const r of out) {
      const c = got.calls[r.i];
      for (let k = 0; k < c.length; k += 2) if (c[k] === n) { hits.push({ ...r, at: c[k + 1], si: k / 2 }); break; }
    }
    return hits.sort((a, b) => a.at - b.at || cmpLine(a, b));
  }
  if (mode === 'hour') return out.sort((a, b) => a.dep - b.dep || cmpLine(a, b));
  return out.sort((a, b) => cmpLine(a, b) || (a.run ?? 1e9) - (b.run ?? 1e9) || a.dep - b.dep);
}

function cmpLine(a, b) {
  const x = lineKey(a.group), y = lineKey(b.group);
  return x[0] - y[0] || x[1].localeCompare(y[1]);
}

// where a trip is driven: { here: timetable row } on this page's line, { line } another built line's, { city: true } on
// the city's page over the track graph (src/cityRun.js: the trip and its vehicle's next ones), or { not: true, why? }.
// `here`: Map(`${line}|${first stop}|${dep}` -> row) of this page's timetable; `built`: data/lines.json's lines;
// `offDrawn(shape)`: null where the trip's route (its shape's, data/city.routes.json) runs along this line's drawn route,
// else why not (src/routeFile.js along; #32): a trip of the timetable's row whose route leaves the built track is not
// driven here; `onGraph(shape)`: null where the graph covers the shape's route, else why not (a page without the city's
// routes: () => 'no city routes'). The city's page comes first wherever it can; the line games are legacy (the user,
// 2026-12-10, #1185: they stay in the menu until the whole network has their rules, #1183 question 2).
export function whereDriven(r, here, built, offDrawn = () => null, onGraph = () => 'no city routes') {
  const why = r.shape ? onGraph(r.shape) : 'the trip has no shape';
  if (!why) return { city: true };
  const k = here.get(`${r.line}|${r.from}|${r.dep}`);
  if (k !== undefined) {
    const off = r.shape ? offDrawn(r.shape) : null;
    return off ? { not: true, why: off } : { here: k };
  }
  const l = built.find((b) => b.line === r.line && b.from === r.from && (b.then || b.to === r.to));
  return l ? { line: l.line } : { not: true, why };
}

export function hereIndex(line, firstStop, timetable) {
  const m = new Map();
  timetable.forEach((row, k) => m.set(`${line}|${firstStop}|${row[0]}`, k));
  return m;
}

// the stops' names of the day's trips, sorted (for the stop field's list)
export function stopNames(got) {
  return [...new Set(got.names || [])].filter(Boolean).sort((a, b) => a.localeCompare(b, 'cs'));
}

export function hm(s) {
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return `${String(h % 24).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}
