// SPDX-License-Identifier: AGPL-3.0-or-later
// City trial (#1438). Decide whether a road needs the full obstacle sweep on
// staggered ticks. The inherited movement, signal, lane, crossing, whole-group
// waits and random turn choices all run on the original clock.
import { Traffic } from './traffic.js';

const NEAR = 150; // m from our tram
const LOOK = 40; // m, Traffic._obstacleAhead

// At a decision bound the lane strip for the next few ticks. A path is
// piecewise linear. Retaining both ends of each touched segment also covers
// bends between the two-metre samples. The original sweep handles forced exits.
function bound(b, c, seq, seconds) {
  const p = c.pose, end = LOOK + ((c.vNow ?? c.v) + seconds) * seconds;
  b.valid = false;
  b.paths.length = seq.length;
  b.s = c.s; b.until = c.s + end - LOOK;
  const last = seq[seq.length - 1];
  if (!p || c.change || last[0].length + last[1] < end) return;
  b.hx = p.hx; b.hy = p.hy;
  b.lo = Infinity; b.hi = -Infinity;
  for (let k = 0; k < seq.length; k++) {
    const path = b.paths[k] = seq[k][0], off = seq[k][1];
    // Paths can join at a slight angle or offset, so include each separately.
    for (let i = 0; i < path.p.length; i++) {
      if (i && path.s[i - 1] + off > end) break;
      if (i + 1 < path.s.length && path.s[i + 1] + off < 0) continue;
      const d = path.p[i][0] * b.hy - path.p[i][1] * b.hx;
      if (d < b.lo) b.lo = d;
      if (d > b.hi) b.hi = d;
    }
  }
  b.valid = b.lo <= b.hi;
}

// The box axes in _obstacleAhead are unit vectors. Project the same expanded
// rectangles onto the strip normal. Keep degenerate boxes for the original test.
// Never keep an old location, a previous leader or a lane-change permission.
function shortlist(out, b, c, boxes) {
  out.length = 0;
  const { hx, hy, lo, hi } = b, shift = Math.abs(c.d || 0) + 1e-5;
  for (const o of boxes) {
    if (o.car === c) continue;
    if (b.valid && (o.hx || o.hy)) {
      const d = o.x * hy - o.y * hx;
      const span = Math.abs(o.hx * hy - o.hy * hx) * (o.l + c.half)
        + Math.abs(o.hy * hy + o.hx * hx) * (o.w + c.halfW + 0.1) + shift;
      if (d < lo - span || d > hi + span) continue;
    }
    out.push(o);
  }
  return out;
}

function samePaths(seq, paths) {
  for (let k = 0; k < seq.length; k++) if (seq[k][0] !== paths[k]) return false;
  return true;
}

export class StaggeredCars extends Traffic {
  _updateRoadCars(dt, cx, cy) {
    this.decisionTick = (this.decisionTick || 0) + 1;
    this.fixedStep = dt === 1 / 60;
    this.focusX = cx; this.focusY = cy;
    for (const { car } of this.game.carsOnTrack) car.onWayTick = this.decisionTick;
    for (const { car } of this.game.carsCrossing) car.onWayTick = this.decisionTick;
    super._updateRoadCars(dt, cx, cy);
  }

  _obstacleAhead(c, seq, boxes) {
    const tick = this.decisionTick, p = c.pose, b = c.sweep ||= { paths: [] };
    const near = !p || c.onWayTick === tick || c.xing || c.yielding ||
      (p.x - this.focusX) ** 2 + (p.y - this.focusY) ** 2 <= NEAR * NEAR;
    const period = near ? 3 : 6; // 20 and 10 decisions/s
    const due = b.id !== c.id || b.period !== period || b.route !== this.routeEpoch ||
      tick % period === c.id % period || tick - b.tick >= period;
    b.due = due;
    if (due || b.paths.length !== seq.length || c.s < b.s || c.s > b.until ||
        b.valid && !samePaths(seq, b.paths)) {
      b.tick = tick; b.id = c.id; b.period = period; b.route = this.routeEpoch;
      bound(b, c, seq, period / 60);
    }
    if (c.change || !this.fixedStep) b.valid = false;
    const candidates = shortlist(this._candidates ||= [], b, c, boxes);
    return candidates.length ? super._obstacleAhead(c, seq, candidates) : null;
  }
}
