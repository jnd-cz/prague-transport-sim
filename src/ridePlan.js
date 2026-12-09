// SPDX-License-Identifier: AGPL-3.0-or-later
// The free ride's plan (#1146): the city's platforms by their stops' names, each named by the stops that follow it,
// and the way a player's tram may drive from a place of the graph to a stop. Pure: no DOM (the menu's picker,
// src/freeMenu.js, and the ride's guide, src/rideGuide.js, read it).
//
// - **A platform:** a stop record of the build's placement (data/city.placement.json `stops`: its stop point on an
//   edge and the way trams pass it), with its letter and lines from data/city.stops.json. The tram starts with its
//   front at the platform's stop sign.
// - **The stops that follow it:** by the timetable's routes (data/city.routes.json: the stop after it in each route's
//   stops, the most trips first); a platform no route calls at, by the track ahead as the switches lie at the start.
// - **The way:** the shortest over the graph as the timetable's trams find theirs (src/cityRuns.js Ways): forward over
//   each edge the way trams run on it (data/city.speeds.json `dir`), through a switch by any leg, trailing or facing.
//   The player's T3 has one cab: no reversing anywhere, a track's dead end included. A stop has several platforms:
//   the way ends at the one it reaches soonest.
// - **No way, and why** (`why`): `same` the start's own platform; `reverse` only by reversing at a track's end;
//   `against` only against the way trams run on a track; `apart` none within BOUND even so.
import { Ways } from './cityRuns.js';
import { walk } from './freeRide.js';

const NEXT_LOOK = 3000; // m of track ahead read for the next stop of a platform no route calls at
const NEXT_MAX = 3;     // the most following stops a platform is named by
export const BOUND = 60000; // m: the longest way searched (the network's longest shortest way: 27 km, #1146)

// a name as it is searched: no diacritics, lower case ("andel" finds Anděl)
export const fold = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();

// `placement`: data/city.placement.json; `stops`: data/city.stops.json; `routes`: data/city.routes.json or null;
// `graph`: TrackGraph. { list, byId, byName (name -> its platforms), names (sorted as Czech sorts them) }
export function cityPlatforms(placement, stops, routes, graph) {
  for (const [u, d] of [['city.stops.json', stops], ['city.routes.json', routes]]) {
    if (d && d.graph !== placement.graph) throw new Error(`data/${u} is of graph build ${d.graph}, data/city.placement.json is ${placement.graph}`);
  }
  if (placement.graph !== graph.build) throw new Error(`data/city.placement.json is of graph build ${placement.graph}, data/city.graph.json is ${graph.build}`);
  const info = new Map(stops.stops.map((s) => [s.id, s]));
  const nameOf = new Map(placement.stops.map((s) => [s.id, s.name]));
  const after = new Map(); // a stop's id -> the next stop's id -> trips
  for (const r of routes?.routes || []) {
    if (r.status !== 'covered') continue;
    for (let i = 0; i + 1 < r.stops.length; i++) {
      const a = r.stops[i][0], b = r.stops[i + 1][0];
      if (!after.has(a)) after.set(a, new Map());
      after.get(a).set(b, (after.get(a).get(b) || 0) + (r.trips || 1));
    }
  }
  const list = [];
  for (const st of placement.stops) {
    if (!st.point) continue;
    const [edge, at] = st.point, i = info.get(st.id);
    const next = [];
    for (const [id] of [...(after.get(st.id) || [])].sort((a, b) => b[1] - a[1])) {
      const n = nameOf.get(id);
      if (n && n !== st.name && !next.includes(n)) next.push(n);
    }
    list.push({ id: st.id, name: st.name, edge, dir: st.dir, off: st.sign && st.sign[0] === edge ? st.sign[1] : at,
      code: i?.code || '', lines: i?.lines || [], next: next.slice(0, NEXT_MAX) });
  }
  // (no route calls there: the first stop along the track ahead)
  const on = new Map();
  for (const p of list) { if (!on.has(p.edge)) on.set(p.edge, []); on.get(p.edge).push(p); }
  for (const p of list) {
    if (p.next.length) continue;
    let best = null, s = 0;
    for (const [e, d, a, b] of walk(graph, p.edge, p.dir, p.off, NEXT_LOOK)) {
      for (const q of on.get(e) || []) {
        const m = (q.off - a) * d;
        if (q === p || q.dir !== d || q.name === p.name || m < 0 || m > Math.abs(b - a) + 1e-6) continue;
        if (!best || s + m < best.s) best = { s: s + m, name: q.name };
      }
      if (best) break;
      s += Math.abs(b - a);
    }
    if (best) p.next = [best.name];
  }
  const byName = new Map();
  for (const p of list) { if (!byName.has(p.name)) byName.set(p.name, []); byName.get(p.name).push(p); }
  const cs = new Intl.Collator('cs');
  for (const ps of byName.values()) ps.sort((a, b) => cs.compare(a.code, b.code) || cs.compare(a.id, b.id));
  return { list, byId: new Map(list.map((p) => [p.id, p])), byName, names: [...byName.keys()].sort(cs.compare) };
}

// the names `text` finds, the ones beginning with it first, `max` at most; all of them for no text
export function searchNames(names, text, max = 8) {
  const q = fold(text);
  if (!q) return names.slice(0, max);
  const head = [], word = [], inside = [];
  for (const n of names) {
    const f = fold(n), k = f.indexOf(q);
    if (k === 0) head.push(n);
    else if (k > 0) (/[\s-]/.test(f[k - 1]) ? word : inside).push(n);
  }
  return [...head, ...word, ...inside].slice(0, max);
}

// the one name `text` means: the name itself however it is written, else the only one it finds; null
export function nameOf(names, text) {
  const q = fold(text);
  if (!q) return null;
  const same = names.filter((n) => fold(n) === q);
  if (same.length) return same[0];
  const found = names.filter((n) => fold(n).includes(q));
  return found.length === 1 ? found[0] : null;
}

// the ways a player's tram drives (no reversing), and the two wider searches a missing way is explained by
export class PlayerWays {
  // `graph`: TrackGraph; `way`: data/city.speeds.json `dir`
  constructor(graph, way) {
    Object.assign(this, { graph, way, ways: new Ways(graph, way, [], { deadEnds: false, bound: BOUND }), wider: null });
  }

  // from `from` ({ edge, dir, off }) to the one of `goals` (platforms) reached soonest:
  // { pieces: [[edge, dir, from, to], ...], length (m), goal, switches (the facing ones passed) } or { why }
  to(from, goals) {
    let best = null, same = false;
    for (const g of goals) {
      if (g.edge === from.edge && g.dir === from.dir && Math.abs(g.off - from.off) < 0.5) { same = true; continue; }
      const segs = this.ways.find(from, g);
      if (!segs) continue;
      const pieces = segs[0], length = pieces.reduce((t, p) => t + Math.abs(p[3] - p[2]), 0);
      if (!best || length < best.length) best = { pieces, length, goal: g };
    }
    if (best) {
      const g = this.graph;
      best.switches = best.pieces.slice(0, -1).filter(([e, d]) => g.switchAt(e * 2 + (d > 0 ? 1 : 0))).length;
      return best;
    }
    if (same && goals.length === 1) return { why: 'same' };
    this.wider ??= [['reverse', new Ways(this.graph, this.way, [], { bound: BOUND })], ['against', new Ways(this.graph, this.way.map(() => 0), [], { bound: BOUND })]];
    for (const [why, W] of this.wider) if (goals.some((g) => W.find(from, g))) return { why };
    return { why: same ? 'same' : 'apart' };
  }
}
