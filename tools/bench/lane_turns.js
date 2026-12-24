// SPDX-License-Identifier: AGPL-3.0-or-later
// What the cars of a drive on the city's page did at each junction (#1508, tools/lane_turns.py): the drive is
// tools/bench/city_run.js's own (`open`, `run`, their checks), and after each of its steps this reads which path every
// car has gone onto. It only reads.
import { open, run } from './city_run.js';

// { drive: run()'s result, turns: { 'lane>lane': cars }, red: cars that went onto a path from a lane whose head was red as
// the step began [[clock, x, y], ...], stood: seconds a car stood changing lane, walked: cars that had a walker inside them
// (each car once, whoever walks by), counts: src/laneChange.js counts, changes, perStep: ms of the traffic's step (mean) }
export async function drive({ route, seed, checks = ['u3', 'redruns', 'stops', 'traffic'], secs = Infinity }) {
  const opened = await open(route, seed);
  const T = window.ride.traffic.traffic, update = T.update, turns = {}, red = [], was = new WeakMap(), lit = new Map(), walked = new Set();
  let stood = 0, steps = 0, ms = 0;
  T.update = function (dt, ...rest) {
    lit.clear();
    for (const c of this.cars) if (c.active && !c.conn && c.lane?.light?.J) lit.set(c, c.lane.light.J.aspect(c.lane.light.group));
    const t0 = performance.now(), out = update.call(this, dt, ...rest);
    ms += performance.now() - t0;
    steps++;
    for (const w of this.slots || []) {
      if (!w || w.alpha < 0.5 || w.x === undefined) continue;
      for (const c of this.cars) {
        if (c.alpha < 0.5 || !c.pose || walked.has(c.id) || Math.abs(c.z - w.z) > 2.5) continue;
        const p = c.pose, dx = w.x - p.x, dy = w.y - p.y;
        if (Math.abs(dx * p.hx + dy * p.hy) < c.half && Math.abs(dy * p.hx - dx * p.hy) < c.halfW) walked.add(c.id);
      }
    }
    for (const c of this.cars) {
      if (!c.active) continue;
      if (c.change && c.vNow !== null && c.vNow < 0.1) stood += dt;
      if (c.conn && was.get(c) !== c.conn) {
        const k = `${c.conn.from.ln}>${c.conn.to.ln}`, a = lit.get(c), p = c.path.at(c.s);
        turns[k] = (turns[k] || 0) + 1;
        if (a !== undefined && a !== 'green' && a !== 'amber' && a !== 'redamber') red.push([Math.round(this.game.clock * 10) / 10, Math.round(p.x), Math.round(p.y)]);
      }
      was.set(c, c.conn);
    }
    return out;
  };
  const r = await run({ seed, checks, secs });
  return { route: opened, drive: r, turns, red, stood: Math.round(stood), walked: walked.size, counts: T.turns ? T.turns.counts : null, missedAt: T.turns ? T.turns.missedAt : [], changes: T.laneChanges || 0, perStep: ms / steps };
}
