// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): whose track the day's trams rest on at each terminus, and in what order (#1608).
// tools/test_terminus_tracks.py runs it on a planned day (src/cityRuns.js Fleet):
//   const { termini, follow, full, shut, delayed, hidden } = await import('/tools/bench/terminus_tracks.js');
// - `termini(F)`: per terminus { rests, own, over (on the one a fact lets its line take where its own is full), theirs
//   (on a track a fact gives another line), free (another, no line's by a fact), spare, wrong (pairs on one track, the one behind due to leave before the one in front), by (how each line's
//   track is known) }, and the driven vehicle's (`ours`) alone where the fleet has one.
// - `follow(F, ...)`: a late player on one run, the next run held up behind it, out of reach and back: the most the next
//   run came to stand before the player.
// - `full(F, ...)`: an hour beside a terminus: the trams taken off the track within the player's reach, and the latest.
// - `shut(F)`: the trams a queue standing over a terminus's entry switch keeps out of another track, and how late for it.
// - `delayed(F, ...)`: a tram held up on its way into a terminus beside the player: its delay past a reversal, and whether
//   its layover takes it up. `hidden(F)`: a tram whose place the player's takes back to where it cannot stand.
import { CityTrams } from '../../src/cityTrams.js';

const id = (v) => `${v.line}/${v.run}`;
const tripAfter = (p, i) => p.slice(i + 1).find((m) => m.kind === 'trip');

// every rest of the day: { v, m (the move), next (the trip it waits for), key (its track), front }
function rests(F) {
  const out = [];
  for (const v of F.vehicles) {
    const p = F.plan(v);
    p?.forEach((m, i) => { if (m.kind === 'rest') out.push({ v, m, next: tripAfter(p, i).trip, place: m.place }); });
  }
  return out;
}

// whose track it is by the data (data/city.rests.json `lines`; not the planner's own word, src/cityRuns.js whoseTrack)
function whose(P, line, track) {
  const of = (x) => (x?.tracks || (x?.track === undefined ? [] : [x.track])).map((k) => P.tracks[k].name), L = P.lines || {};
  const own = of(L[line]).includes(track), over = !own && (L[line]?.overflow || []).some((k) => P.tracks[k].name === track);
  return { line, by: L[line]?.by ?? null, own, over, theirs: own ? [] : Object.keys(L).filter((l) => l !== line && L[l].by === 'fact' && of(L[l]).includes(track)) };
}

export function termini(F) {
  const at = {}, ours = { rests: 0, own: 0, over: 0, named: 0, off: [] }, by = new Map();
  for (const r of rests(F)) {
    const P = F.rests.places.find((q) => q.name === r.place && q.tracks.some((t) => t.name === r.m.track)), w = whose(P, String(r.next.line), r.m.track);
    const o = (at[r.place] ??= { rests: 0, own: 0, over: 0, theirs: 0, free: 0, spare: 0, wrong: 0, by: {} });
    o.rests++;
    o.by[w.line] = w.by;
    if (w.own) o.own++; else if (w.over) o.over++; else if (w.theirs.length) o.theirs++; else o.free++;
    if (r.m.spare) o.spare++;
    if (r.v.trips[0].id === F.ours) {
      ours.rests++;
      if (w.by === 'fact') { ours.named++; if (w.own) ours.own++; else if (w.over) ours.over++; else ours.off.push([r.place, w.line, r.m.track]); }
    }
    // (its track: the queue's own, by the place its trams stand at, termini sharing one; a dead end is last in, first out)
    const legs = r.m.legs, q = r.m.segs[0].placeAt(legs[legs.length - 1].s0), key = `${q.edge}.${q.dir}`;
    if (P.tracks.find((t) => t.name === r.m.track)?.stub) continue;
    if (!by.has(key)) by.set(key, []);
    by.get(key).push({ ...r, come: r.m.t0, go: legs[legs.length - 1].t0 });
  }
  const pairs = [];
  for (const L of by.values()) {
    L.sort((a, b) => a.come - b.come || a.next.dep - b.next.dep); // (the queue's order: as they come in)
    for (let i = 0; i < L.length; i++) for (let j = i + 1; j < L.length && L[j].come < L[i].go; j++) {
      if (L[j].next.dep >= L[i].next.dep) continue;
      at[L[j].place].wrong++;
      pairs.push([L[j].place, `${id(L[j].v)} behind ${id(L[i].v)}`, L[i].next.dep - L[j].next.dep]);
    }
  }
  return { at, ours, pairs, stats: F.restStats().all };
}

// the timetable's trams round a player who stands or drives as told, without a drawing, junctions or traffic
function around(F, skip) {
  const world = { add() {}, remove() {} };
  class Bare extends CityTrams {
    _model() { return { userData: {} }; }
    _sign() {}
    far() {}
  }
  const me = { route: null, s: 0, length: 30.4, v: 0 };
  const T = new Bare(F, F.g, () => 0, world, (cars) => (cars === 1 ? 15.2 : 30.4), { player: () => (me.route ? me : null), skip: new Set(skip) });
  return { T, me };
}

// Its trams off the track again: the switches they hold are the graph's, so the next check found them locked
function clear(T) {
  for (const [v, n] of [...T.near]) CityTrams.prototype._drop.call(T, v, n);
}

// The player on trip `trip` of the day, START s into it and `was` s late, stands a while until it is `late` s late (in the note
// of 25 December 26/19 with 563 s), the next run `next` coming up behind it; then it drives on for `secs` s, and a car holds
// the next run where it stands for the first `hold` s, so that it falls out of the player's reach.
// { ahead: the most m its front came to stand before the player's on the player's way (none: null), dropped (times it left
// the player's reach), near (steps it was in it), back (m behind the player, the last seen), lateBy (s, then) }
const START = 1200;
export function follow(F, { trip, next, late, was = 200, hold = 240, secs = 900, dt = 0.25 }) {
  const me0 = F.vehicles.find((v) => F.plan(v)?.some((m) => m.trip?.id === trip)), m0 = F.plan(me0).find((m) => m.trip?.id === trip);
  const u = F.vehicles.find((v) => id(v) === next && F.plan(v)?.some((m) => m.kind === 'trip' && m.t0 > m0.t0 && m.t0 < m0.t1));
  const { T, me } = around(F, [me0]), out = { ahead: null, dropped: 0, near: 0, back: null, lateBy: null }, drop = T._drop;
  T._drop = function (v, n) { if (v === u) out.dropped++; return drop.call(this, v, n); };
  const t0 = m0.t0 + START + was, t1 = t0 + late - was; // (it stands from t0 to t1)
  let t = t0;
  T.cars = (R, s0) => (t >= t1 && t < t1 + hold && T.near.get(u)?.R === R ? { s: s0 + 2, half: 0, who: null, kind: 'car' } : null);
  me.route = m0.segs[0];
  me.s = F.where(me0, m0.t0 + START).s;
  for (; t < t1 + secs; t += dt) {
    const w = F.where(me0, t < t1 ? m0.t0 + START : t - late);
    if (w?.move !== m0) break;
    me.v = Math.max(0, w.s - me.s) / dt;
    me.s = w.s;
    const [x, y] = T._xy(me.route, me.s);
    T.step(t, x, y);
    const n = T.near.get(u);
    if (!n) continue;
    out.near++;
    const s = T._sOn(T._along(me.route), n.R, n.place.s, me.s);
    if (s === null) continue;
    out.back = Math.round(me.s - s);
    out.lateBy = Math.round(n.late);
    if (s > me.s) out.ahead = Math.max(out.ahead ?? 0, Math.round(s - me.s));
  }
  clear(T);
  return out;
}

// The player stands beside terminus `place` from `from` for `secs` s: the timetable's trams taken off the track though in
// reach (a reversal's not counted: `turned`), by the move they were on, and `late`: the most any was behind its time, s
export function full(F, { place, from, secs, dt = 0.25 }) {
  const r = rests(F).find((q) => q.place === place), { T } = around(F, []), [x, y] = T._xy(r.m.segs[0], 0);
  const out = { place, gone: 0, turned: 0, ex: [], most: 0, late: 0 };
  let t = from;
  const drop = T._drop;
  T._drop = function (v, n) {
    const p = this._xy(n.R, n.place.s), i = v.plan.indexOf(n.move), C = v.plan[i + 1]?.segs[0], end = t >= v.plan[v.plan.length - 1].t1 - 1;
    if (Math.hypot(p[0] - x, p[1] - y) < 850 && !end && C) {
      // (whether the trip's shape goes on into the next move, a cut in it or not: no reversal)
      const rec = n.move.kind === 'trip' && F.shapes.get(n.move.trip.shape), whole = rec ? F._tripRoute(rec) : n.base;
      const cut = this._goesOn(n.base, C), on = cut || whole.pieces.some((q) => q.edge === C.pieces[0].edge && q.dir === C.pieces[0].dir);
      if (on) { out.gone++; if (out.ex.length < 5) out.ex.push([id(v), n.move.kind, Math.round(t)]); } else out.turned++;
    }
    return drop.call(this, v, n);
  };
  for (; t < from + secs; t += dt) {
    T.step(t, x, y);
    out.most = Math.max(out.most, T.near.size);
    for (const n of T.near.values()) if (n.late > out.late) out.late = Math.round(n.late);
  }
  clear(T);
  return out;
}

// Where the facts name the tracks: each tram standing there whose body lies within FOUL m of the way another one takes onto
// another track, and those arriving meanwhile. { stands (of more than 30 s), over (over another's way), mins (how long), out
// (trams kept out), late (of them those that would leave late for it), theirs (trams on a track a fact gives another line
// that do not fit its room) }
const FOUL = 2.3, SETTLE = 30;
export function shut(F) {
  const out = { stands: 0, over: 0, mins: 0, out: 0, late: 0, theirs: 0, ex: [] }, at = new Map(), pts = new Map();
  const xy = (R, s) => { const q = R.placeAt(Math.max(0, Math.min(R.length, s))); return F.g.pointAlong(q.edge, 0, q.off); };
  const way = (R) => { let w = pts.get(R); if (!w) { w = []; for (let s = 0; s <= R.length; s++) w.push(xy(R, s)); pts.set(R, w); } return w; };
  const long = (v) => (v.cars === 1 ? F.rests.single : F.rests.double);
  for (const r of rests(F)) {
    const P = F.rests.places.find((q) => q.name === r.place && q.tracks.some((t) => t.name === r.m.track));
    if (!Object.values(P.lines || {}).some((x) => x.by === 'fact')) continue;
    if (!at.has(P)) at.set(P, []);
    at.get(P).push({ ...r, P, go: r.m.legs[r.m.legs.length - 1].t0 });
  }
  for (const [P, L] of at) for (const x of L) {
    if (whose(P, String(x.next.line), x.m.track).theirs.length) {
      const T = P.tracks.find((t) => t.name === x.m.track), before = L.filter((y) => y !== x && y.m.track === x.m.track && y.m.t0 <= x.m.t0 && y.go > x.m.t0 + 120);
      if (before.reduce((a, y) => a + long(y.v) + 3, long(x.v)) > T.room + (T.pull || 0) + 0.5) out.theirs++;
    }
    const legs = x.m.legs;
    for (let i = 0; i + 1 < legs.length; i++) {
      const t0 = legs[i].t1, t1 = legs[i + 1].t0, s = legs[i].s1, R = x.m.segs[0];
      if (t1 - t0 < SETTLE) continue;
      out.stands++;
      const body = [];
      for (let b = s; b >= Math.max(0, s - long(x.v)); b--) body.push(xy(R, b));
      const hits = (y) => way(y.m.segs[0]).slice(0, Math.ceil(y.m.legs[0].s1) + 1).some((q) => body.some((p) => (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < FOUL * FOUL));
      const others = new Map(L.filter((y) => y.m.track !== x.m.track).map((y) => [`${y.m.track} ${y.next.line}`, y])); // (one a track and line)
      if (![...others.values()].some(hits)) continue;
      out.over++;
      out.mins += (t1 - t0) / 60;
      for (const y of L) {
        if (y.m.track === x.m.track || y.m.t0 <= t0 || y.m.t0 >= t1 || !hits(y)) continue;
        out.out++;
        if (t1 + SETTLE > y.go) out.late++;
        if (out.ex.length < 5) out.ex.push([x.place, id(y.v), `kept out by ${id(x.v)}`, Math.round(t1 - y.m.t0)]);
      }
    }
  }
  out.mins = Math.round(out.mins);
  return out;
}

// The player stands beside terminus `place`; the first tram coming in there by day that has `wait` s or more to stand (with
// `turns`: past a reversal) is held by a car for `hold` s on its last 200 m. { run, held (s late as it comes in), seen (s late
// as it is first seen on its next move; past a reversal, on the first after it), left (s after its departure it leaves
// again), dropped }
export function delayed(F, { place, turns = false, wait = 480, hold = 240, dt = 0.25 }) {
  for (const r of rests(F)) {
    const p = F.plan(r.v), i = p.indexOf(r.m), trip = p.slice(0, i).findLast((m) => m.kind === 'trip'), go = r.m.legs[r.m.legs.length - 1].t0;
    if (r.place !== place || r.m.t0 < 9 * 3600 || go - r.m.t0 < wait || !trip) continue;
    const { T } = around(F, []), way = p.slice(p.indexOf(trip), i + 1), rev = way.some((m, k) => k && !T._goesOn(way[k - 1].segs[0], m.segs[0]));
    if (rev !== turns) continue;
    const [x, y] = T._xy(r.m.segs[0], 0), R0 = trip.segs[0], out = { run: id(r.v), held: null, seen: null, left: null, dropped: 0 };
    const drop = T._drop;
    T._drop = function (v, n) { if (v === r.v) out.dropped++; return drop.call(this, v, n); };
    let until = null;
    T.cars = (R, s0) => {
      const n = T.near.get(r.v);
      if (n?.R !== R || n.move !== trip || R0.length - (n.place.s - n.off) > 200) return null;
      until ??= T.t + hold;
      return T.t < until ? { s: s0 + 2, half: 0, who: null, kind: 'car' } : null;
    };
    for (let t = r.m.t0 - 300; t < r.next.dep + 600; t += dt) {
      T.step(t, x, y);
      const n = T.near.get(r.v);
      if (!n) continue;
      if (n.move === trip) out.held = Math.round(n.late);
      else if (turns && !out.dropped) continue;
      else if (n.move.trip !== r.next) out.seen ??= Math.round(n.late);
      else if (n.move.trip === r.next && n.place.s - n.off > 5) { out.left = Math.round(t - r.next.dep); break; }
    }
    clear(T);
    return out;
  }
  return null;
}

// A tram's place taken by the player's standing there, and the place behind that by one driving up: what the tram is told
// ('behind': its time stands; false: it runs on)
export function hidden(F) {
  const v = F.vehicles.find((x) => F.plan(x)?.some((m) => m.kind === 'trip')), m = F.plan(v).find((q) => q.kind === 'trip'), { T } = around(F, []);
  let t = m.t0 + 600;
  while (F.where(v, t).move !== m || F.where(v, t).s < 200) t += 5;
  const w = F.where(v, t), body = (s, speed) => ({ R: w.R, s, l: 30.4, v: speed, pts: T._pts(w.R, s, 30.4), key: 'x' });
  T._bodies = () => [body(w.s + 10, 0), body(w.s - 60, 12)];
  return T._add(v, w, t);
}
