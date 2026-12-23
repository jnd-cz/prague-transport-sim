// SPDX-License-Identifier: AGPL-3.0-or-later
// A review set's findings and their identity, shared by review mode (src/review.js) and the review
// directory (reviews.html, src/reviewIndex.js, #288), so both count the same findings and answers.
// No three.js here: the directory loads only this and src/verdicts.js.

// (a finding's place and kind: the same after a rebuild that leaves it where it was; the answers are
// stored under it, src/verdicts.js)
const placeKey = (f) => `${f.src}|${f.kind}|${f.x.toFixed(1)},${f.y.toFixed(1)}`;
// (a set whose cards share a place says "answer_key": "id" and its answers go by the card's id: one terminus's
// lines on one point shared one answer, #1164)
export const fid = (f) => f.kind === 'trackheight' ? `${f.src}|trackheight|${f.id}` : f.byId ? `${f.src}|${f.kind}|#${f.id}` : placeKey(f);

// a finding's stored record in {key: record}: under its key, or, for a set answered by id, one stored under its
// place before the set said so, if it carries the card's id (the other cards on that point get none, #1164)
export function storedOf(items, f) {
  const r = items[fid(f)];
  if (r || !f.byId) return r;
  const old = items[placeKey(f)];
  return old?.id === f.id ? old : undefined;
}

// a finding's answer: the page's, or the one data/truth.json records for it (`recorded`, what the import
// reads: a track-height decision renamed by a rebuilt queue keeps its answer, #379), the newer of the two
export const answerOf = (f, page) => f.recorded?.v && (!page?.v || (f.recorded.t || 0) > (page.t || 0)) ? f.recorded : page;

// A set by rule and sample (#729, tools/review_rule.py): {class: its entry} of the classes with cards, and what the
// rules decide without a card. (tools/city_stops_review.py writes `stops` for `members` and no `byRule`.)
export function setClasses(json) {
  const cs = Array.isArray(json?.classes) ? json.classes.filter((c) => c && typeof c.class === 'string') : null;
  if (!cs) return null;
  const leaves = cs.filter((c) => !c.into?.length);
  const num = (v) => (Number.isFinite(v) ? v : 0);
  return { rule: typeof json.rule === 'string' ? json.rule : '', byRule: leaves.reduce((a, c) => a + num(c.byRule), 0),
    classes: Object.fromEntries(leaves.map((c) => [c.class, { class: c.class, rule: String(c.rule ?? ''), members: num(c.members ?? c.stops),
      answered: num(c.answered), against: num(c.against), cards: num(c.cards), byRule: num(c.byRule), ...(c.parent ? { parent: String(c.parent) } : {}) }])) };
}

// every object with numeric x and y in a findings file; its kind from the keys above it
export function fileFindings(json, label) {
  const out = [], skip = new Set(['places', 'checks', 'result', 'review', 'findings', 'bad', 'classes']);
  const opts = Array.isArray(json?.options) ? json.options.map(String) : undefined;
  const ruled = setClasses(json), byId = json?.answer_key === 'id';
  const walk = (o, kind) => {
    if (Array.isArray(o)) { for (const v of o) walk(v, kind); return; }
    if (!o || typeof o !== 'object') return;
    if (typeof o.x === 'number' && typeof o.y === 'number') {
      if (o.kind === 'trackheight' && Array.isArray(o.spans)) {
        out.push({ ...o, src: 'file', mag: typeof o.mag === 'number' ? o.mag : 1 });
        return;
      }
      const k = [kind, o.kind].filter(Boolean).join(': ') || label;
      // (marks: other points to show with it, {x, y, label, color}; pick: the answer may be a point placed
      // on the map, #258; place_options: the answers that place points, and how many, one or two: a platform's
      // two ends, #967; "many": the poles along a stretch, #277)
      const marks = Array.isArray(o.marks) ? o.marks.filter((m) => typeof m?.x === 'number' && typeof m?.y === 'number') : undefined;
      // (lines: polylines to show with it, {pts: [[x, y], ...], color, label}: a pole gap's track, #1046; `w` m: a strip
      // drawn at that width, named in the card, #556)
      const lines = Array.isArray(o.lines) ? o.lines.filter((l) => Array.isArray(l?.pts) && l.pts.length > 1
        && l.pts.every((q) => Array.isArray(q) && typeof q[0] === 'number' && typeof q[1] === 'number')) : undefined;
      const places = o.place_options && typeof o.place_options === 'object'
        ? Object.fromEntries(Object.entries(o.place_options).map(([a, n]) => [String(a), n === 'many' ? 'many' : +n === 2 ? 2 : 1])) : null;
      out.push({ src: 'file', kind: k, x: o.x, y: o.y, mag: typeof o.mag === 'number' ? o.mag : 1, info: o.info || o.msg || '',
        options: Array.isArray(o.options) ? o.options.map(String) : opts, ...(typeof o.place_option === 'string' ? { placeOption: o.place_option } : {}),
        ...(places && Object.keys(places).length ? { placeOptions: places } : {}),
        ...(typeof o.title === 'string' ? { title: o.title } : {}), // (the list's name for it: a stop, #967)
        ...(typeof o.class === 'string' && ruled?.classes[o.class] ? { cls: ruled.classes[o.class] } : {}), // (its class's rule, #729)
        ...(Array.isArray(o.options) && Array.isArray(o.keys) ? { keys: o.options.map((_, i) => (/^[1-9]$/.test(o.keys[i]) ? String(o.keys[i]) : '')) } : {}), // (each answer's own key, #1114)
        ...(o.flat === true ? { flat: true } : {}), // (opens on the flat photo: a surface read on it, #1114)
        ...(marks?.length ? { marks } : {}), ...(lines?.length ? { lines } : {}), ...(o.pick ? { pick: true } : {}), ...(o.id ? { id: String(o.id), ...(byId ? { byId } : {}) } : {}),
        ...(o.recorded?.v ? { recorded: o.recorded } : {}),
        // (z: the place's own height, a rail's top from the build: the pin stands on it, not on the ground read later)
        ...(typeof o.z === 'number' ? { z: o.z, ownZ: true } : {}),
        // (chart: the heights the card carries along a line, src/cardChart.js, #1107)
        ...(o.chart && Array.isArray(o.chart.x) && Array.isArray(o.chart.series) ? { chart: o.chart } : {}) });
      return;
    }
    for (const [k, v] of Object.entries(o)) walk(v, skip.has(k) ? kind : k);
  };
  walk(json, '');
  return out;
}

// A track-height findings file references the shared queue instead of repeating all profiles.
export async function loadFindings(url) {
  let response = await fetch(url);
  // (a set named without its folder is the review folder's: ?review=city-track-radius.json)
  if (response.status === 404 && !url.includes('/')) { url = `reports/review/${url}`; response = await fetch(url); }
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const json = await response.json();
  if (json.span_file) {
    const r = await fetch(json.span_file);
    if (!r.ok) throw new Error(`span queue: HTTP ${r.status}`);
    const bytes = await r.arrayBuffer();
    if (globalThis.crypto?.subtle) {
      const hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map((n) => n.toString(16).padStart(2, '0')).join('');
      if (hash !== json.span_sha256) throw new Error('span queue differs from the findings file');
    }
    const queue = JSON.parse(new TextDecoder().decode(bytes));
    if (queue.snapshot !== json.snapshot) throw new Error('span queue snapshot differs from the findings file');
    const spans = new Map(queue.spans.map((s) => [s.id, s]));
    for (const f of json.findings) {
      f.spans = f.decision.span_ids.map((id) => {
        if (!spans.has(id)) throw new Error(`span queue missing ${id}`);
        return spans.get(id);
      });
      f.span_sha256 = json.span_sha256;
    }
  }
  return fileFindings(json, url.split('/').pop());
}
