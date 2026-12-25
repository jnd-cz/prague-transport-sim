// SPDX-License-Identifier: AGPL-3.0-or-later
// What the cars of a drive on the city's page did at each junction (#1508, tools/lane_turns.py): the drive is
// tools/bench/city_run.js's own (`open`, `run`, their checks), and after each of its steps this reads which path every
// car has gone onto. It only reads.
import { open, run } from './city_run.js';
import { boxesApart } from '../../src/traffic.js';

const AFTER = 10; // s after a car's change of lane that what befalls it is put to the change

// { drive: run()'s result, turns: { 'lane>lane': cars }, red: cars that went onto a path from a lane whose head was red as
// the step began [[clock, x, y], ...], stood: seconds a car stood changing lane, walked: cars that had a walker inside them
// (each car once, whoever walks by), touch: two cars' boxes overlapping, once an episode at its deepest [{ clock, x, y, depth,
// why, ago }]; `why` there and in `red` ([..., why, ago]) and `walkedBy` ({ why: cars }): the change of lane one of the cars was in or had
// ended no more than AFTER s before ('turn' #1508's, 'faster' and 'pass' #1191's), null for none; ago: s since that change ended,
// 0 while it is on. Not a cause by itself: the two on route 17, seed 1, 5 s after a change that had long ended, were a place
// where two ways cross unwatched and a car that kept going on amber, both main's too; counts: src/laneChange.js counts, changes, perStep: ms of the traffic's step (mean) }
export async function drive({ route, seed, checks = ['u3', 'redruns', 'stops', 'traffic'], secs = Infinity }) {
  const opened = await open(route, seed);
  const T = window.ride.traffic.traffic, update = T.update, turns = {}, red = [], was = new WeakMap(), lit = new Map(), walked = new Set();
  const last = new Map(), touch = [], open2 = new Map(), walkedBy = {}; // last: car id -> [why, clock of its change's last step]
  let stood = 0, steps = 0, ms = 0;
  const agoOf = (T, c) => { const l = last.get(c.id), ago = l ? T.game.clock - l[1] : Infinity; return ago <= AFTER ? Math.round(ago * 10) / 10 : null; };
  const whyOf = (T, c) => (agoOf(T, c) === null ? null : last.get(c.id)[0]);
  const box = (c) => ({ x: c.pose.x, y: c.pose.y, hx: c.pose.hx, hy: c.pose.hy, l: c.half, w: c.halfW });
  T.update = function (dt, ...rest) {
    lit.clear();
    for (const c of this.cars) if (c.active && !c.conn && c.lane?.light?.J) lit.set(c, c.lane.light.J.aspect(c.lane.light.group));
    const t0 = performance.now(), out = update.call(this, dt, ...rest);
    ms += performance.now() - t0;
    steps++;
    for (const c of this.cars) if (c.active && c.change) last.set(c.id, [c.change.why, this.game.clock]);
    const shown = this.cars.filter((c) => c.alpha >= 0.5 && c.pose), now = new Set();
    for (let i = 0; i < shown.length; i++) {
      for (let j = i + 1; j < shown.length; j++) {
        const a = shown[i], b = shown[j];
        if (Math.abs(a.pose.x - b.pose.x) > 15 || Math.abs(a.pose.y - b.pose.y) > 15 || Math.abs(a.z - b.z) > 2.5) continue;
        const depth = Math.round(-boxesApart(box(a), box(b)) * 100) / 100;
        if (!(depth > 0.05)) continue;
        const k = a.id < b.id ? `${a.id}|${b.id}` : `${b.id}|${a.id}`, e = open2.get(k);
        now.add(k);
        if (!e) {
          const o = { clock: Math.round(this.game.clock * 10) / 10, x: Math.round(a.pose.x), y: Math.round(a.pose.y), depth, cars: k, why: whyOf(this, a) || whyOf(this, b), ago: agoOf(this, whyOf(this, a) ? a : b) };
          open2.set(k, o);
          touch.push(o);
        } else if (depth > e.depth) e.depth = depth;
      }
    }
    for (const k of [...open2.keys()]) if (!now.has(k)) open2.delete(k);
    for (const w of this.slots || []) {
      if (!w || w.alpha < 0.5 || w.x === undefined) continue;
      for (const c of this.cars) {
        if (c.alpha < 0.5 || !c.pose || walked.has(c.id) || Math.abs(c.z - w.z) > 2.5) continue;
        const p = c.pose, dx = w.x - p.x, dy = w.y - p.y;
        if (Math.abs(dx * p.hx + dy * p.hy) < c.half && Math.abs(dy * p.hx - dx * p.hy) < c.halfW) { walked.add(c.id); const y = String(whyOf(this, c)); walkedBy[y] = (walkedBy[y] || 0) + 1; }
      }
    }
    for (const c of this.cars) {
      if (!c.active) continue;
      if (c.change && c.vNow !== null && c.vNow < 0.1) stood += dt;
      if (c.conn && was.get(c) !== c.conn) {
        const k = `${c.conn.from.ln}>${c.conn.to.ln}`, a = lit.get(c), p = c.path.at(c.s);
        turns[k] = (turns[k] || 0) + 1;
        if (a !== undefined && a !== 'green' && a !== 'amber' && a !== 'redamber') red.push([Math.round(this.game.clock * 10) / 10, Math.round(p.x), Math.round(p.y), whyOf(this, c), agoOf(this, c)]);
      }
      was.set(c, c.conn);
    }
    return out;
  };
  const r = await run({ seed, checks, secs });
  return { route: opened, drive: r, turns, red, stood: Math.round(stood), walked: walked.size, walkedBy, touch, counts: T.turns ? T.turns.counts : null, missedAt: T.turns ? T.turns.missedAt : [], changes: T.laneChanges || 0, perStep: ms / steps };
}
