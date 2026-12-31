// SPDX-License-Identifier: AGPL-3.0-or-later
// A stop's crowd on its way to the doors (#945, #1203), for the line game (src/game.js) and a run on the city's page
// (src/rideGame.js). The maintainer: people start towards the tram shortly before it arrives, so that the exchange is quick
// (2026-11-30); they keep to the platform, board at the doors along it, and at a stop on the roadway cross to the tram once the
// road is clear; the tram short of the sign or second in the stop works as at the sign (2026-12-19).
//
// Each has a place along the track and across it (along, lat: the platform's own measures), never one in the tram's frame:
// as the tram rolls in slowly (COME_V, COME_NEAR) they pick a door where its front will stand (_front) and walk along the
// platform to the place beside that door where they will queue (src/passengers/boarding-state.js asidePlace). Should it stand
// elsewhere they pick again from where they are. Once it stands at the stop each goes over to the passenger core
// (src/passengers/consist.js board) when near their place; from a stop on the roadway (st.walk.vienna) they walk along behind
// the kerb and go over when no car is on their way or coming. (Before, the core had them in the car's frame from 60 m before
// the stop: where the track bends there they stood on the road and slid to the platform with the tram.)
import { CROWD_MAX, crowdPerson, crowdPlaces } from './platformRules.js';
import { T3 } from './tram.js';

const COME_V = 4.0, COME_NEAR = 60; // they set off with the tram at most this fast (m/s), this near its stop point (m)
const REBIND_D = 4;  // m: its front to stand this much elsewhere than they walk to: they pick their doors again
const TRAM_GAP = 2;  // m our front stands behind a tram in the way (src/autopilot.js TRAM_GAP)
const TAIL_D = 0.5, TAIL_T = 1; // it stands while its tail has moved less than this (m), one that moved after this long (s)
// the pace by the way to the door: a walk up to the first m, rising evenly to a jog from the second on, m/s. Each picks the
// door where they would be up soonest: after their walk, or after those bound for it before them (DOOR_SERVE s each: a door's
// two lanes let a pair up about every 1.7 s, #945's measurements), whichever is later
const COME_PACE = [[6, 1.3], [20, 2.6]], DOOR_SERVE = 0.85;
export const comePace = (d) => { const [[d0, v0], [d1, v1]] = COME_PACE; return d <= d0 ? v0 : d >= d1 ? v1 : v0 + (v1 - v0) * (d - d0) / (d1 - d0); };
const JOIN_D = 2.5, CROSS_D = 0.6; // m from their place beside the door: over to the core; along the kerb: across to it
const CLEAR_MAX = 10; // s at the kerb at most for a car standing in the way
const END_IN = 0.5;   // m in from the platform's ends: a door there is at the platform
const GONE = 450;     // m past the stop they are let go (src/gameView.js syncCrowd draws a stop's crowd as far)
const NONE = [];

export class CrowdWalk {
  constructor(game) {
    this.game = game;
    this.at = new Map(); // stop -> { front (they walk to the doors of a set standing there), list, over }
    this._tail = null;   // the tram ahead's: { s, t (since when there), still }
  }

  // a stop's people on their way: [{ j (their place in the crowd, src/platformRules.js crowdPlaces), along, lat, home, person,
  // state: 'come' | 'in' (the core's) | 'home', car, door, x, z (the queue place, in the car's frame), pace, walked, way }]
  of(st) { return this.at.get(st)?.list || NONE; }

  // those of a stop not yet at the doors (src/game.js doorwayClear, _closeDoors)
  coming(st) { return this.of(st).filter((p) => p.state === 'come'); }

  // a step of dt s; st: the next stop
  step(dt, st) {
    const g = this.game;
    if (st && !st.done) {
      let c = this.at.get(st);
      if (!c && st.waiting > 0 && (st.arrived || this._comes(st))) this.at.set(st, c = this._gather(st));
      if (c) {
        const front = this._front(st);
        if (c.front === null || Math.abs(front - c.front) >= REBIND_D) this._pick(st, c, front);
        const stands = st.arrived && Math.abs(g.tram.v) < 0.05 && g.tram.s >= st.zone[0] && g.tram.s <= st.zone[1];
        if (stands && !c.over) { // (those over the crowd's places: to the car with the most room)
          c.over = true;
          if (st.waiting > c.list.length) g.pax.board(st.waiting - c.list.length, st.i);
        }
        this._come(dt, st, c, st.arrived ? g.tram.s : c.front, stands);
      } else this._tail = null;
    }
    for (const [s, c] of this.at) {
      if (!s.done) continue;
      if (g.tram.s - s.target > GONE) { this.at.delete(s); continue; }
      for (const p of c.list) { // (the tram gone without them: back to their place)
        if (p.state === 'come') { p.state = 'home'; p.pace = comePace(0); }
        if (p.state === 'home') this._to(p, p.home.along, p.home.lat, dt);
      }
    }
  }

  _comes(st) {
    const { s, v } = this.game.tram;
    return Math.abs(v) <= COME_V && s >= st.target - COME_NEAR && s <= st.zone[1];
  }

  _gather(st) {
    const route = this.game.route;
    const list = crowdPlaces(st, Math.min(st.waiting, CROWD_MAX)).map(({ along, lat }, j) => {
      const w = route.offset(along, lat);
      return { j, along, lat, home: { along, lat }, person: crowdPerson(w.x, -w.y), state: 'come', car: 0, door: null, x: 0, z: 0, pace: 0, walked: 0, way: null, held: 0 };
    });
    return { front: null, list, over: false };
  }

  // where the tram's front will stand: where it stands now at the stop; else the stop point, or behind a tram standing in the
  // way where our doors are at the stop too (short of its zone it draws up once that one has gone)
  _front(st) {
    const g = this.game, tr = g.tram;
    if (st.arrived) return tr.s;
    let front = Math.min(st.zone[1], st.target);
    const gap = g.tramAheadGap?.() ?? null;
    if (gap === null) this._tail = null;
    else {
      const s = tr.s + gap, behind = s - TRAM_GAP, T = (this._tail ||= { s, t: g.clock, still: true });
      if (Math.abs(s - T.s) > TAIL_D) { T.s = s; T.t = g.clock; T.still = false; } else if (g.clock - T.t > TAIL_T) T.still = true;
      if (T.still && behind < front && behind >= st.zone[0]) front = behind;
    }
    return Math.max(tr.s, front);
  }

  // each still on their way their door of a set standing with its front at `front`: of the doors along the platform, the one
  // where they would be up soonest, the nearest of all choosing first; and the place in the queue beside it, on the side they
  // come from (as the core gives its places: the other side where this one's queue is longer by two)
  _pick(st, c, front) {
    const g = this.game, pitch = g.tram.length / g.tram.cars, [lo, hi] = g.platformEnds(st), core = g.pax.cars[0].c, doors = [];
    c.front = front;
    g.pax.waitDepth(st.walk.wait); // (as deep as the platform allows: src/platformRules.js stopWalk)
    for (let k = 0; k < g.tram.cars; k++) for (const d of core.layout.doors) doors.push({ k, id: d.id, s: front - pitch * (k + 0.5) + d.x, free: 0, sides: [0, 0] });
    const along = doors.filter((d) => d.s >= lo + END_IN && d.s <= hi - END_IN);
    for (const { p, d, walk } of pickDoors(c.list.filter((p) => p.state === 'come').map((p) => ({ p, along: p.along })), along.length ? along : doors)) {
      const near = p.along < d.s ? 0 : 1, side = d.sides[near] > d.sides[1 - near] + 1 ? 1 - near : near;
      const q = core.asidePlace(d.id, side, d.sides[side]++);
      Object.assign(p, { car: d.k, door: d.id, x: q.x, z: q.z, pace: comePace(walk), held: 0 });
    }
    // (in the order they come to their doors: the core's queues are in the order they go over)
    c.list.sort((a, b) => Math.abs(a.along - this._placeAt(front, a)) - Math.abs(b.along - this._placeAt(front, b)) || a.j - b.j);
  }

  _placeAt(front, p) { const tr = this.game.tram; return front - tr.length / tr.cars * (p.car + 0.5) + p.x; }

  // those on their way a step on, towards their places beside the doors of the set with its front at `front`, on the platform;
  // once it stands, over to the core when near (at a stop on the roadway: along the kerb, across when the road is clear)
  _come(dt, st, c, front, stands) {
    const [lo, hi] = this.game.platformEnds(st), kerb = !!st.walk.vienna;
    for (const p of c.list) {
      if (p.state !== 'come') continue;
      const left = this._to(p, Math.max(lo, Math.min(hi, this._placeAt(front, p))), kerb ? p.home.lat : -p.z, dt);
      if (stands && left <= (kerb ? CROSS_D : JOIN_D) && (!kerb || this._clear(p, dt))) this._board(st, p);
    }
  }

  // p towards (along, lat) at their pace; the m left
  _to(p, along, lat, dt) {
    const a = along - p.along, l = lat - p.lat, d = Math.hypot(a, l), step = Math.min(d, p.pace * dt);
    p.way = null;
    if (d < 1e-3) return 0;
    p.along += a / d * step; p.lat += l / d * step; p.walked += step;
    p.way = [a / d, l / d];
    return d - step;
  }

  // whether the way from the kerb to the tram is clear of cars: none on it and none coming (src/traffic.js wayClear)
  _clear(p, dt) {
    const g = this.game, T = g.stopAccess?.traffic;
    if (!T) return true;
    const a = g.route.offset(p.along, p.lat), b = g.route.offset(p.along, -p.z);
    p.held += dt;
    return T.wayClear(a.x, a.y, b.x, b.y, p.held > CLEAR_MAX);
  }

  // p over to the core from where they stand, in their car's frame (its middle between its bogies' pivots, its axis their
  // chord, as the car is drawn, src/articulated.js)
  _board(st, p) {
    const g = this.game, tr = g.tram, pitch = tr.length / tr.cars, mid = tr.s - pitch * (p.car + 0.5);
    const a = g.route.at(mid + T3.bogies / 2), b = g.route.at(mid - T3.bogies / 2), l = Math.hypot(a.x - b.x, a.y - b.y) || 1;
    const ux = (a.x - b.x) / l, uy = (a.y - b.y) / l, w = g.route.offset(p.along, p.lat), dx = w.x - (a.x + b.x) / 2, dy = w.y - (a.y + b.y) / 2;
    p.state = 'in';
    p.way = null;
    g.pax.board(1, st.i, { car: p.car, door: p.door, soft: true, x: dx * ux + dy * uy, z: dx * uy - dy * ux, spot: p.j, person: p.person, pitch, approach: p.pace, shutOn: p.shutOn });
  }
}

// each of people ({ along, ... }, along the track) their door of doors ({ s, free: 0 }): the one where they would be up soonest
// (their walk at the pace for its length, or the door busy with those before them, whichever is later, then their own turn,
// DOOR_SERVE), the nearest of all choosing first; returns them with d and walk, nearest first
export function pickDoors(people, doors) {
  const near = (q) => Math.min(...doors.map((d) => Math.abs(q.along - d.s)));
  const order = people.map((q, i) => ({ ...q, i, d: null, walk: near(q) })).sort((a, b) => a.walk - b.walk || a.i - b.i);
  for (const q of order) {
    let bc = Infinity;
    for (const d of doors) {
      const walk = Math.abs(q.along - d.s), c = Math.max(walk / comePace(walk), d.free) + DOOR_SERVE;
      if (c < bc) { bc = c; q.d = d; }
    }
    q.d.free = bc;
    q.walk = Math.abs(q.along - q.d.s);
  }
  return order.sort((a, b) => a.walk - b.walk || a.i - b.i);
}
