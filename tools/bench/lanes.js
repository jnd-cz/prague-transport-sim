// SPDX-License-Identifier: AGPL-3.0-or-later
// The cars' lanes as drawn (#1018): every lane of the network (src/traffic.js, tools/network.py) and every connector
// through a junction, driven every STEP m by a car standing on it as the traffic stands its cars (traffic.js carPose
// on the lane's surface: the street's, or its bridge's deck). Seedless; on a page with the line started:
//   python -P -E tools/headless.py --lines 9 --checks lanes
//   (await import('/tools/bench/lanes.js')).run()                                // the counts
//   (await import('/tools/bench/lanes.js')).drive({ from: [x, y], length: 300 })  // a car's way on from a lane, profiled
// Counts, each a place per CELL m cell (its samples as context), with the places [x, y, s on our route]:
//   steps   two positions STEP apart where the street under the lane's middle differs by more than STEP_Z beyond the
//           car's grade on either side: the car would jump (a seam between areas, a deck's edge, a fold)
//   steep   a grade over GRADE across the car's wheelbase
//   tilted  a roll over ROLL across the car's track
//   kinks   the grade changing by more than KINK from one position to the next (a fold the car would pitch over)
// and the grades' and rolls' percentiles as context. Measured, not judged yet: the thresholds are calibrated on the five
// lines first (see the numbers in docs/knowledge.md, #1018).
import { carPose } from '../../src/traffic.js';

const STEP = 1;        // m along a lane
const STEP_Z = 0.15;   // m between positions STEP apart, beyond the grade either side
const GRADE = 0.12;    // a car's pitch, as a grade
const ROLL = 0.08;     // a car's roll, as a crossfall
const KINK = 0.08;     // the grade's change from one position to the next
const CELL = 5;        // m: a place per cell and kind
const A = 1.35, B = 0.78; // half a car's wheelbase and track (m)

function walk(path, hf) {
  const out = [];
  for (let s = 0; s <= path.length; s += STEP) {
    const p = path.at(Math.min(s, path.length)), q = carPose(hf, p.x, p.y, p.hx, p.hy, A, B);
    // (z: the street under the lane's middle, where a step is the street's own; the car's height averages its wheels
    // and shows one step as two half steps a wheelbase apart)
    out.push({ s, x: p.x, y: p.y, z: hf(p.x, p.y), car: q.z, grade: Math.tan(q.pitch), roll: Math.tan(q.roll) });
  }
  return out;
}

// the ways a car drives: the lanes and the connectors through the junctions, each with what it stands on
function ways(tr) {
  const out = [], ground = (x, y) => tr.ground.surface(x, y);
  for (const l of tr.laneList) {
    out.push({ kind: 'lane', id: l.id, path: l.path, hf: l.road.hf || ground, way: l.road.way, bridge: !!(l.road.b || l.road.dk) });
    for (const b of tr.nextLanes(l)) {
      const c = tr.connector(l, b);
      if (c) out.push({ kind: 'connector', id: c.id, path: c.path, hf: c.hf || ground, way: null, bridge: !!(l.road.b || b.road.b || l.road.dk || b.road.dk) });
    }
  }
  return out;
}

function pct(a, ps) {
  if (!a.length) return null;
  const v = a.slice().sort((x, y) => x - y);
  return ps.map((p) => +v[Math.min(v.length - 1, Math.floor(p / 100 * v.length))].toFixed(3));
}

export async function run() {
  const tr = window.traffic, route = window.game.route;
  if (!tr?.laneList) return { checks: {} };
  const checks = {}, seen = {}, grades = [], rolls = [];
  for (const k of ['steps', 'steep', 'tilted', 'kinks']) { checks[k] = { count: 0, samples: 0, at: [], bridge: 0 }; seen[k] = new Set(); }
  const hit = (k, p, bridge) => {
    const c = checks[k];
    c.samples++;
    const key = `${Math.floor(p.x / CELL)},${Math.floor(p.y / CELL)}`;
    if (seen[k].has(key)) return;
    seen[k].add(key);
    c.count++;
    if (bridge) c.bridge++;
    const o = route.nearest(p.x, p.y);
    c.at.push([+p.x.toFixed(1), +p.y.toFixed(1), o && o.d < 10 ? Math.round(o.s) : null]);
  };
  const W = ways(tr);
  let n = 0;
  for (const w of W) {
    const q = walk(w.path, w.hf);
    for (let i = 0; i < q.length; i++) {
      const p = q[i];
      if (!Number.isFinite(p.z)) continue;
      n++;
      grades.push(Math.abs(p.grade));
      rolls.push(Math.abs(p.roll));
      if (Math.abs(p.grade) > GRADE) hit('steep', p, w.bridge);
      if (Math.abs(p.roll) > ROLL) hit('tilted', p, w.bridge);
      if (i === 0) continue;
      const o = q[i - 1];
      if (!Number.isFinite(o.z)) continue;
      // (a step: the street's change between the two, less what its grade on the side that explains more of it does: the
      // pair before or the pair after; a steady slope and a crest leave little, a step its height)
      const d = p.z - o.z, ds = p.s - o.s;
      let left = Math.abs(d);
      for (const [u, v] of [[q[i - 2], o], [p, q[i + 1]]]) {
        if (u && v && Number.isFinite(u.z) && Number.isFinite(v.z) && v.s > u.s) left = Math.min(left, Math.abs(d - (v.z - u.z) / (v.s - u.s) * ds));
      }
      if (left > STEP_Z) hit('steps', { x: (p.x + o.x) / 2, y: (p.y + o.y) / 2 }, w.bridge);
      if (Math.abs(p.grade - o.grade) > KINK * ds) hit('kinks', p, w.bridge);
    }
  }
  return { checks, ways: W.length, samples: n, grade: { p50_90_99_max: pct(grades, [50, 90, 99, 100]) },
    roll: { p50_90_99_max: pct(rolls, [50, 90, 99, 100]) } };
}

// a car's way through the lane nearest `from` heading `heading` (the straightest lane at each junction, connectors
// between), from `before` m before that lane's start to `length` m on, every STEP m: { start, points: [{ s, x, y, z,
// grade, roll, kind, id }] }, for a profile
export async function drive({ from, length = 300, heading = null, before = 0 } = {}) {
  const tr = window.traffic;
  let best = null, bd = Infinity;
  for (const l of tr.laneList) {
    for (let s = 0; s <= l.path.length; s += 2) {
      const p = l.path.at(s), d = Math.hypot(p.x - from[0], p.y - from[1]);
      const ok = !heading || p.hx * heading[0] + p.hy * heading[1] > 0.5;
      if (ok && d < bd) { bd = d; best = l; }
    }
  }
  // (back from it: the straightest lane coming into its start, while `before` lasts)
  let lane = best, back = 0;
  const chain = []; // (the lanes stepped back through: the drive comes along them to the start lane)
  while (lane && back < before) {
    const here = lane.path.at(0);
    let prev = null, score = -Infinity;
    for (const a of tr.lanesTo.get(lane.from) || []) {
      if (a.road === lane.road) continue;
      const q = a.path.at(a.path.length), v = q.hx * here.hx + q.hy * here.hy;
      if (v > score) { score = v; prev = a; }
    }
    if (!prev || score < -0.6) break;
    const c = tr.connector(prev, lane);
    back += prev.path.length + (c ? c.path.length : 0);
    chain.unshift(lane);
    lane = prev;
  }
  const out = [];
  let s0 = -back;
  while (lane && s0 < length) {
    for (const p of walk(lane.path, lane.road.hf || ((x, y) => tr.ground.surface(x, y)))) out.push({ ...p, s: s0 + p.s, kind: 'lane', id: lane.id, way: lane.road.way });
    s0 += lane.path.length;
    const here = lane.path.at(lane.path.length);
    let next = chain.shift() || null, score = -Infinity;
    if (!next) for (const b of tr.nextLanes(lane)) { const q = b.path.at(0), v = q.hx * here.hx + q.hy * here.hy; if (v > score) { score = v; next = b; } }
    if (!next) break;
    const c = tr.connector(lane, next);
    if (c) {
      for (const p of walk(c.path, c.hf || ((x, y) => tr.ground.surface(x, y)))) out.push({ ...p, s: s0 + p.s, kind: 'connector', id: c.id });
      s0 += c.path.length;
    }
    lane = next;
  }
  return { start: best ? { id: best.id, way: best.road.way, d: +bd.toFixed(1) } : null, points: out.map((p) => ({ ...p,
    x: +p.x.toFixed(2), y: +p.y.toFixed(2), z: +p.z.toFixed(3), car: +p.car.toFixed(3), grade: +p.grade.toFixed(4),
    roll: +p.roll.toFixed(4) })) };
}
