// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): whose track the day's trams rest on at each terminus, and in what order (#1608).
// tools/test_terminus_tracks.py runs it on a planned day (src/cityRuns.js Fleet):
//   const { termini, follow, full } = await import('/tools/bench/terminus_tracks.js');
// - `termini(F)`: per terminus { rests, own, over (on the one a fact lets its line take where its own is full), theirs (on a track a fact gives another line), free (another, no line's by a
//   fact), spare, wrong (pairs on one track, the one behind due to leave before the one in front), by (how each line's
//   track is known) }, and the driven vehicle's (`ours`) alone where the fleet has one.
// - `follow(F, ...)`: a late player on one run, the next run held up behind it, out of reach and back: the most the next
//   run came to stand before the player.
// - `full(F, ...)`: an hour beside a terminus: the trams taken off the track within the player's reach.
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
  return out;
}

// The player stands beside terminus `place` from `from` for `secs` s: the timetable's trams taken off the track though in
// reach (a reversal's not counted: `turned`), by the move they were on
export function full(F, { place, from, secs, dt = 0.25 }) {
  const r = rests(F).find((q) => q.place === place), { T } = around(F, []), [x, y] = T._xy(r.m.segs[0], 0);
  const out = { place, gone: 0, turned: 0, ex: [], most: 0 };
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
  for (; t < from + secs; t += dt) { T.step(t, x, y); out.most = Math.max(out.most, T.near.size); }
  return out;
}
