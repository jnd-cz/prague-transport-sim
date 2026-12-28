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
//   Ordinary navigation is forward only. A wrong turn can also offer a manual triangle move (#1261).
//   A stop has several platforms:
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

// A wrong turn into the same terminus (#1261, maintainer 2026-12-18). Only passenger platforms used for
// that job by the timetable qualify. At a loop the arrival can commit the next departure to another track too.
// Find the local way through both calls and back to the next booked stop, retaining the rest of the run.
// Store the fork and call on Continue, so the route is rebuilt from the city's records on the same graph.
const TERMINUS = 600; // m within the terminus, excluding the scheduled way to the following stop
export function terminalWay(rec, ways, platforms, routes, choice) {
  const { fork, leg, n } = choice, R = rec.edges, S = rec.stops, st = S[n], g = ways.graph;
  if (!st || !R[fork - 1] || !R[fork]) return null;
  const [edge, dir] = R[fork - 1];
  if (!g.next(edge * 2 + +(dir > 0)).includes(leg)) return null;
  const from = { edge: leg >> 1, dir: leg & 1 ? -1 : 1, off: leg & 1 ? g.length[leg >> 1] : 0 };
  if (ways.way[from.edge] * from.dir < 0) return null;
  const first = S[n - 1]?.[4] !== st[4], last = S[n + 1]?.[4] !== st[4];
  const name = platforms.byId.get(st[0])?.name;
  if (!name || (!first && !last)) return null;
  const pair = last && S[n + 1] && platforms.byId.get(S[n + 1][0])?.name === name;
  const end = pair ? n + 1 : n, next = S[end + 1];
  const at = [], arrivals = new Set(), departures = new Set();
  for (const r of routes) if (r.status === 'covered' && r.stops.length) {
    arrivals.add(r.stops.at(-1)[0]);
    departures.add(r.stops[0][0]);
  }
  let s = 0;
  for (const p of R) { at.push(s); s += Math.abs(p[3] - p[2]); }
  const start = at[fork];
  if (st[1] < start || st[1] - start > TERMINUS) return null;
  const anchor = Math.min(s, next?.[1] ?? s);
  const j = at.findLastIndex((x) => x <= anchor);
  const [e, d, a] = R[j], goal = { edge: e, dir: d, off: a + d * (anchor - at[j]) };
  const path = (p, q) => ways.forwardPath(p, q);
  const size = (ps) => ps.reduce((x, p) => x + Math.abs(p[3] - p[2]), 0);
  const group = platforms.byName.get(name);
  let best = null;
  for (const p of group) {
    if (p.id === st[0] || !(last ? arrivals : departures).has(p.id)) continue;
    const into = path(from, p);
    if (!into || size(into) > TERMINUS) continue;
    for (const q of pair ? group.filter((x) => departures.has(x.id)) : [p]) {
      const turn = p === q ? [] : path(p, q);
      if (!turn || size(turn) > TERMINUS) continue;
      const out = next || rec.pullIn ? path(q, goal) : [];
      if (!out || size(out) > anchor - S[end][1] + TERMINUS) continue;
      const length = size(into) + size(turn) + size(out);
      if (!best || length < best.length) best = { length, p, q, into, turn, out };
    }
  }
  if (!best) return null;
  const { p, q, into, turn, out, length } = best;
  const edges = R.slice(0, fork), distance = size(into), delta = start + length - anchor;
  const add = (x) => {
    const z = edges.at(-1);
    if (x[0] === z[0] && x[1] === z[1] && Math.abs(z[3] - x[2]) < 0.01) edges[edges.length - 1] = [z[0], z[1], z[2], x[3]];
    else edges.push(x);
  };
  for (const x of [...into, ...turn, ...out]) add(x);
  if (next) {
    add([e, d, goal.off, R[j][3]]);
    edges.push(...R.slice(j + 1));
  }
  const pos = start + distance, dep = pos + size(turn);
  const stops = S.map((x, i) => {
    if (i < n) return x;
    if (i === n) return [p.id, pos, ...x.slice(2)];
    if (i === end) return [q.id, dep, ...x.slice(2)];
    return [x[0], x[1] + delta, ...x.slice(2)];
  });
  const shift = (x) => x >= anchor ? x + delta : x;
  const trips = rec.trips.map((t, i) => ({ ...t,
    s0: i === S[end][4] && (pair || first) ? dep : shift(t.s0),
    s1: last && i === st[4] ? pos : shift(t.s1) }));
  const turns = rec.turns.map((t) => t.after === st[4] - (last ? 0 : 1)
    ? { ...t, rest: null, track: null, how: 'forward', s: last ? pos : t.s }
    : { ...t, s: shift(t.s) });
  const pullIn = rec.pullIn && { ...rec.pullIn, s0: !next ? pos : shift(rec.pullIn.s0) };
  const pullOut = rec.pullOut && { ...rec.pullOut, s1: n === 0 ? pos : rec.pullOut.s1 };
  return { platform: p, departure: pair ? q : null, distance, rec: { ...rec, edges, stops, trips, turns, pullIn, pullOut,
    length: s + delta, changes: [...(rec.changes || []), choice] } };
}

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

  forwardPath(from, goal) { return this.ways.find(from, goal)?.[0]; }

  // A triangle such as Zvonařka (#1261). Two stubs long enough to clear their points, connected
  // by a backing move. The middle pieces are in travel order, opposite the cab's orientation.
  triangle(from, goal, length) {
    const segs = this.reversing().find(from, goal);
    if (segs?.length !== 3) return null;
    const [into, back, out] = segs, a = into.at(-1), b = out[0];
    const g = this.graph;
    if (back.length < 3 || a[0] !== back[0][0] || b[0] !== back.at(-1)[0] ||
        Math.min(g.length[a[0]], g.length[b[0]]) < length + 4) return null;
    const exit = ([e, d]) => 2 * e + +(d > 0);
    const start = g.switchAt(exit(back[0])), end = g.switchAt(exit(b));
    if (!start || !end || start === end || !out[1]) return null;
    const legs = [[start, exit(back[1]) ^ 1], [end, exit(back.at(-2))], [end, exit(out[1]) ^ 1]];
    if (legs[1][1] === legs[2][1] || !legs.every(([sw, leg]) => sw.legs.includes(leg))) return null;
    // Do not route a backing move through additional junctions.
    if (back.slice(1, -1).some((p) => g.switchAt(exit(p)) || g.switchAt(exit(p) ^ 1))) return null;
    return { into, back, legs };
  }

  reversing() { return this.reverseWays ??= new Ways(this.graph, this.way, [], { bound: BOUND }); }

  // from `from` ({ edge, dir, off }) to the one of `goals` (platforms) reached soonest:
  // { pieces: [[edge, dir, from, to], ...], length (m), goal, switches (the facing ones passed) } or { why }
  to(from, goals) {
    let best = null, same = false;
    for (const g of goals) {
      if (g.edge === from.edge && g.dir === from.dir && Math.abs(g.off - from.off) < 0.5) { same = true; continue; }
      const pieces = this.forwardPath(from, g);
      if (!pieces) continue;
      const length = pieces.reduce((t, p) => t + Math.abs(p[3] - p[2]), 0);
      if (!best || length < best.length) best = { pieces, length, goal: g };
    }
    if (best) {
      const g = this.graph;
      best.switches = best.pieces.slice(0, -1).filter(([e, d]) => g.switchAt(e * 2 + (d > 0 ? 1 : 0))).length;
      return best;
    }
    if (same && goals.length === 1) return { why: 'same' };
    this.wider ??= [['reverse', this.reversing()], ['against', new Ways(this.graph, this.way.map(() => 0), [], { bound: BOUND })]];
    for (const [why, W] of this.wider) if (goals.some((g) => W.find(from, g))) return { why };
    return { why: same ? 'same' : 'apart' };
  }
}
