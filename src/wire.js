// SPDX-License-Identifier: AGPL-3.0-or-later
// The contact wire's height over the rail heads: its normal height (src/models.js CONTACT_WIRE), and lower under a
// structure (#71). No imports: tools/test_wire.py loads it alone.
//
// Under a bridge lower than the wire's normal height the wire drops to just under the structure and rises back on a
// gentle slope, and every wire near it comes down with it (the maintainer, #71: under Výtoň's railway bridge "the
// whole overhead network gets noticeably low and affects the nearby junction"). The collectors follow it; the T3's
// goes low enough for Výtoň's bridge (the maintainer, #13, 2026-11-28). Until this the wire was 5.34 m everywhere and
// the bridge models were cut where it passed: on line 17 Výtoň's railway bridge (4.32 m over the rails at its lowest)
// and the two bridges before Nádraží Holešovice (4.12 and 4.52 m).
export const COLLECTOR = 1.0;      // m a side of a track's axis that the collector takes (the lint's mounted-clear-of-tram)
export const WIRE_FROM = 3.6;      // m over the rails: what stands from here up is over the collector, lower is beside the car body
export const WIRE_UNDER = 0.15;    // m: the wire under the lowest point of a structure over the collector
export const WIRE_MIN = 3.9;       // m: the wire is never lower over the rails: the T3's collector reaches down to 3.89 m (the rigged T3's rig, minContactHeight)
// The wire's slope: at most 1 in (5 x the speed in km/h) is the desired figure of Yarra Trams' CE-019-ST-0032 (4.11.4, #71),
// 1 in 250 at the network's 50 km/h, the gentlest it asks for at any speed driven here; 1 in 75 is its absolute limit.
export const WIRE_GRADE = 1 / 250;
// A model's slab over a track (the Divadelní rule of the survey's decks, tools/zps_decks.py, for the bridge models;
// the maintainer, #71): a model that leaves less than the clearance OSM posts for the way under it, CLEAR_MARGIN m and
// the wire's gap, has its underside lifted to that, as far as SLAB_LEFT m of slab stay under its top. The models are
// photogrammetry of 2001-2008 with a nominal depth; the streets under them were rebuilt since. Where OSM posts nothing
// the legal height without a sign holds, for a track as for a road (the maintainer, #71). The wire is over the sign's
// height, not the slab alone: a sign under tram wires shows noticeably less than the wires' height, so that no vehicle
// comes near them (the maintainer, #71); how much less is not known here, CLEAR_MARGIN is the least. A sign lower
// than a collector reaches (3.1 m under Výtoň's bridge, 3.2 m in U Výstaviště) so asks for the lowest wire and its gap.
export const CLEARANCE = 4.2;      // m: the clearance where no sign says less (tools/clearances.py's default for car roads)
export const CLEAR_MARGIN = 0.1, SLAB_LEFT = 0.3; // m (tools/zps_decks.py MARGIN, MIN_SLAB)
export const LIFT_REACH = 12;      // m in plan from a lifted point over a track: the model's underside comes up this far aside, the street under it
const TOP_NEAR = 0.45;             // m in plan: a point's top is the highest point of the model this near (the models are sampled every 0.4 m)
// m: a posted clearance holds for a structure's points this near its way. The street's axis lies up to 8 m from a track
// on its own lane, and a tagged way may end before the bridge: 13.2 m from the first point under the bridge in
// Dukelských hrdinů (line 17).
const HEADROOM_REACH = 20;
const SAME_LEVEL = 3;              // m: a low point lowers the wires of tracks within this of its own rail height
const LOW_STEP = 0.5, BESIDE = 6;  // m: the tracks are read for structures this often; within BESIDE m of a low point the wire keeps its height, not its height over the rails
const CELL = 0.5;

// The clearance posted near a place: `list` is the line's `headroom` (tools/clearances.py: [{p: [[x, y], ...], mh}],
// OSM's ways with a posted maxheight near the tracks), the answer the highest of the ways within HEADROOM_REACH m, or
// 0 where there is none. (The highest: a sign says the structures on its way are no lower, and a way tagged for a
// low bridge farther on passes other structures too.)
export function headroomAt(list) {
  const ways = (list || []).filter((w) => w.mh > 0 && w.p?.length > 1).map((w) => ({ w, x0: Math.min(...w.p.map((q) => q[0])) - HEADROOM_REACH, x1: Math.max(...w.p.map((q) => q[0])) + HEADROOM_REACH,
    y0: Math.min(...w.p.map((q) => q[1])) - HEADROOM_REACH, y1: Math.max(...w.p.map((q) => q[1])) + HEADROOM_REACH }));
  return (x, y) => {
    let mh = 0;
    for (const b of ways) {
      if (b.w.mh <= mh || x < b.x0 || x > b.x1 || y < b.y0 || y > b.y1) continue;
      const p = b.w.p;
      for (let i = 0; i + 1 < p.length; i++) {
        const ex = p[i + 1][0] - p[i][0], ey = p[i + 1][1] - p[i][1];
        const u = Math.max(0, Math.min(1, ((x - p[i][0]) * ex + (y - p[i][1]) * ey) / Math.max(ex * ex + ey * ey, 1e-9)));
        const d = Math.hypot(p[i][0] + u * ex - x, p[i][1] + u * ey - y);
        if (d <= HEADROOM_REACH) { mh = b.w.mh; break; }
      }
    }
    return mh;
  };
}

// The structures' points over the tracks, by 0.5 m cell (each point once to 0.1 m in plan and 5 cm in height): what a
// wire must pass under. A point is x, y, its height (as lifted, below), the rail under it and its height in the model.
export class Ceilings {
  constructor() { this.cells = new Map(); this.seen = new Set(); this.count = 0; this.lifted = []; }

  add(x, y, z, zr = NaN) {
    const id = `${Math.round(x * 10)},${Math.round(y * 10)},${Math.round(z * 20)}`;
    if (this.seen.has(id)) return;
    this.seen.add(id);
    const k = Math.floor(x / CELL) * 2000003 + Math.floor(y / CELL);
    let c = this.cells.get(k);
    if (!c) this.cells.set(k, (c = []));
    c.push(x, y, z, zr, z);
    this.count++;
  }

  // the highest point of the models within r m of (x, y) in plan, or null
  highest(x, y, r) {
    let top = null;
    for (let ix = Math.floor((x - r) / CELL); ix <= Math.floor((x + r) / CELL); ix++) {
      for (let iy = Math.floor((y - r) / CELL); iy <= Math.floor((y + r) / CELL); iy++) {
        const c = this.cells.get(ix * 2000003 + iy);
        if (!c) continue;
        for (let n = 0; n < c.length; n += 5) if ((top === null || c[n + 4] > top) && Math.hypot(c[n] - x, c[n + 1] - y) <= r) top = c[n + 4];
      }
    }
    return top;
  }

  // The models' undersides lifted to the clearance (the rule at CLEARANCE, above): `posted(x, y)` is the clearance
  // posted near a place (headroomAt), 0 for none. One clearance for a structure: the points that touch (cells within
  // 1 m of each other: the tracks under one bridge) take the highest posted near any of them, or CLEARANCE; OSM's
  // tagged way ends 5 m before the face of the bridge in Dukelských hrdinů (line 17), 25 m from its far side. A point
  // lower over its rail than the clearance, CLEAR_MARGIN and the wire's gap (at least the lowest wire and its gap) comes
  // up to that, or to SLAB_LEFT m under the model's top over it, whichever is lower; a point of the model's top stays. Returns the
  // lifted points ({x, y, zr, from, z, to: the height asked for, mh}), kept as `lifted`.
  lift(posted) {
    this.lifted = [];
    const done = new Set();
    for (const [k0, c0] of this.cells) {
      if (done.has(k0)) continue;
      done.add(k0);
      const cells = [], stack = [c0];
      let mh = 0;
      while (stack.length) {
        const c = stack.pop(), ix = Math.floor(c[0] / CELL), iy = Math.floor(c[1] / CELL);
        cells.push(c);
        mh = Math.max(mh, posted((ix + 0.5) * CELL, (iy + 0.5) * CELL));
        for (let dx = -2; dx <= 2; dx++) for (let dy = -2; dy <= 2; dy++) {
          const k = (ix + dx) * 2000003 + iy + dy, n = this.cells.get(k);
          if (n && !done.has(k)) { done.add(k); stack.push(n); }
        }
      }
      mh = mh || CLEARANCE;
      for (const c of cells) {
        for (let n = 0; n < c.length; n += 5) {
          const zr = c[n + 3], z0 = c[n + 4];
          if (!(zr === zr)) continue; // (a point with no rail given)
          const to = zr + Math.max(mh + CLEAR_MARGIN, WIRE_MIN) + WIRE_UNDER;
          if (z0 >= to) continue;
          const z = Math.min(to, this.highest(c[n], c[n + 1], TOP_NEAR) - SLAB_LEFT);
          if (z > z0 + 0.005) { c[n + 2] = z; this.lifted.push({ x: c[n], y: c[n + 1], zr, from: z0, z, to, mh }); }
        }
      }
    }
    return this.lifted;
  }

  // the lowest point within r m of (x, y) in plan between the heights z0 and z1, or null
  lowest(x, y, z0, z1, r = COLLECTOR) {
    let low = null;
    for (let ix = Math.floor((x - r) / CELL); ix <= Math.floor((x + r) / CELL); ix++) {
      for (let iy = Math.floor((y - r) / CELL); iy <= Math.floor((y + r) / CELL); iy++) {
        const c = this.cells.get(ix * 2000003 + iy);
        if (!c) continue;
        for (let n = 0; n < c.length; n += 5) {
          const z = c[n + 2];
          if (z >= z0 && z <= z1 && (low === null || z < low) && Math.hypot(c[n] - x, c[n + 1] - y) <= r) low = z;
        }
      }
    }
    return low;
  }
}

// The wire over every track of `tracks` ({smooth: [[x, y], ...], z: [...]}, the rails' heights) under `ceilings`; `normal`:
// its height where nothing is over it (src/models.js CONTACT_WIRE). `over(x, y, zr)`: the wire's height over the rail head
// zr at (x, y). `low`: the low points it comes from (each track vertex under a structure: x, y, the rail, the wire's height
// there). `drops`: the places, low points within 60 m of each other, for the log. A place whose structure stands lower
// than a collector reaches (under WIRE_MIN + WIRE_UNDER over the rails) is no evidence of a low wire, the model or the
// track's height is off there: `impossible` lists it, and its wire stays at its normal height. The heights are the
// ceilings' as lifted (Ceilings.lift): `lifts` lists those places (the underside over the rails from, to; the clearance),
// and `liftAt(x, y)` is the nearest lifted point (of one a square metre) within LIFT_REACH m in plan, for the models'
// corners (src/buildings.js); `liftNear(x0, y0, x1, y1)`: whether a box comes that near a lifted place at all.
// `given`: the low points as a build found them (wireFromFile), in place of the search along the tracks.
export function makeWire(tracks, ceilings, normal, given = null) {
  let low = given ? given.slice() : [];
  if (!given && ceilings.count) {
    // (every LOW_STEP m along each track, not at its vertices alone: a structure's edge is met within half a metre)
    for (const t of tracks) {
      for (let i = 0; i < t.smooth.length; i++) {
        const a = t.smooth[i], b = t.smooth[Math.min(i + 1, t.smooth.length - 1)], za = t.z[i], zb = t.z[Math.min(i + 1, t.smooth.length - 1)];
        const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / LOW_STEP));
        for (let k = 0; k < n; k++) {
          const u = k / n, x = a[0] + (b[0] - a[0]) * u, y = a[1] + (b[1] - a[1]) * u, zr = za + (zb - za) * u;
          const c = ceilings.lowest(x, y, zr + WIRE_FROM, zr + normal + WIRE_UNDER);
          if (c === null) continue;
          const h = Math.max(WIRE_MIN, c - zr - WIRE_UNDER);
          if (h < normal - 0.005) low.push({ x, y, zr, h, under: c - zr });
        }
      }
    }
  }
  const places = [];
  for (const p of low) {
    let d = places.find((q) => Math.hypot(q.x - p.x, q.y - p.y) < 60);
    if (!d) places.push((d = { x: p.x, y: p.y, wire: p.h, under: p.under, points: [] }));
    d.points.push(p);
    if (p.under < d.under) Object.assign(d, { x: p.x, y: p.y, wire: p.h, under: p.under });
  }
  const round = (d) => ({ x: Math.round(d.x), y: Math.round(d.y), wire: Math.round(d.wire * 100) / 100, under: Math.round(d.under * 100) / 100,
    points: d.points.length, reach: Math.round((normal - d.wire) / WIRE_GRADE) });
  const impossible = places.filter((d) => d.under < WIRE_MIN + WIRE_UNDER);
  for (const d of impossible) for (const p of d.points) p.out = true;
  low = low.filter((p) => !p.out);
  // (each place's box, as far out as its lowest point lowers a wire: a point outside every box has the normal height
  // unasked; the models' envelope asks at every corner)
  const boxes = places.filter((d) => !impossible.includes(d)).map((d) => {
    const R = Math.max(BESIDE, ...d.points.map((p) => (normal - p.h) / WIRE_GRADE));
    return { points: d.points, x0: Math.min(...d.points.map((p) => p.x)) - R, x1: Math.max(...d.points.map((p) => p.x)) + R,
      y0: Math.min(...d.points.map((p) => p.y)) - R, y1: Math.max(...d.points.map((p) => p.y)) + R };
  });
  const over = (x, y, zr) => {
    let h = normal;
    for (const b of boxes) {
      if (x < b.x0 || x > b.x1 || y < b.y0 || y > b.y1) continue;
      for (const p of b.points) {
        if (Math.abs(p.zr - zr) > SAME_LEVEL + 0.08 * (Math.abs(p.x - x) + Math.abs(p.y - y))) continue;
        const d = Math.hypot(p.x - x, p.y - y);
        let v = p.h + d * WIRE_GRADE;
        // (beside the structure the wire is no higher than under it, whatever the rails do: on a street that comes
        // down to a bridge the rails before it stand higher, and a wire as high over them ran into the bridge's
        // face; the maintainer, #71)
        if (d < BESIDE) v = Math.max(WIRE_MIN, Math.min(v, p.zr + p.h - zr + d * WIRE_GRADE));
        if (v < h) h = v;
      }
    }
    return h;
  };
  // (the lifted points by place, each place with its box; for liftAt one point a square metre, by 16 m cell: every
  // corner of every model near a lifted place asks it, and with every point it took 4.8 s of line 17's load)
  const lifts = [], near = new Map(), one = new Set(), LC = 16;
  for (const p of ceilings.lifted) {
    let d = lifts.find((q) => Math.hypot(q.x - p.x, q.y - p.y) < 60);
    if (!d) lifts.push((d = { x: p.x, y: p.y, from: Infinity, to: Infinity, mh: p.mh, points: 0, x0: p.x, x1: p.x, y0: p.y, y1: p.y }));
    d.points++;
    if (p.from - p.zr < d.from) Object.assign(d, { x: p.x, y: p.y, from: p.from - p.zr, mh: p.mh });
    d.to = Math.min(d.to, p.z - p.zr);
    d.x0 = Math.min(d.x0, p.x); d.x1 = Math.max(d.x1, p.x); d.y0 = Math.min(d.y0, p.y); d.y1 = Math.max(d.y1, p.y);
    const m = Math.floor(p.x) * 2000003 + Math.floor(p.y);
    if (one.has(m)) continue;
    one.add(m);
    const k = Math.floor(p.x / LC) * 2000003 + Math.floor(p.y / LC);
    if (!near.has(k)) near.set(k, []);
    near.get(k).push(p);
  }
  // whether the box x0..x1, y0..y1 comes within LIFT_REACH m of a lifted place's box
  const liftNear = (x0, y0, x1, y1) => lifts.some((d) => x1 >= d.x0 - LIFT_REACH && x0 <= d.x1 + LIFT_REACH && y1 >= d.y0 - LIFT_REACH && y0 <= d.y1 + LIFT_REACH);
  const liftAt = (x, y) => {
    if (!near.size) return null;
    let best = null, bd = LIFT_REACH;
    for (let ix = Math.floor((x - LIFT_REACH) / LC); ix <= Math.floor((x + LIFT_REACH) / LC); ix++) {
      for (let iy = Math.floor((y - LIFT_REACH) / LC); iy <= Math.floor((y + LIFT_REACH) / LC); iy++) {
        for (const p of near.get(ix * 2000003 + iy) || []) { const d = Math.hypot(p.x - x, p.y - y); if (d <= bd) { bd = d; best = p; } }
      }
    }
    return best;
  };
  const r2 = (v) => Math.round(v * 100) / 100;
  return { over, low, drops: places.filter((d) => !impossible.includes(d)).map(round), impossible: impossible.map(round), ceilings, normal,
    lifts: lifts.map((d) => ({ x: Math.round(d.x), y: Math.round(d.y), from: r2(d.from), to: r2(d.to), mh: d.mh, points: d.points })), liftAt, liftNear };
}

// The same wire from the build's file (data/city.wire.json, tools/edge_wire.py, #1145): its low points along every
// track of the city, found there by this rule from the bridge models, so that a line's page reads no model for it. The
// places are the file's; `ceilings.lowest` answers the catenary's one question (a structure in a span's or a pole's
// way over the track at (x, y): the file's `roofs`, the tracks' points every 2 m where one stands), with the lower bound
// it was asked with, not a height. `tracks`: the line's own (their points `p`); the places listed (drops, lifts,
// impossible) are then those within PLACE_NEAR m of one, as the line's own search found them: the file's are the city's.
export function wireFromFile(file, tracks = null) {
  const u = file.unit;
  const low = file.low.map(([x, y, zr, h]) => ({ x, y, zr: zr * u, h: h * u, under: h * u + WIRE_UNDER }));
  const W = makeWire([], { count: 0, lifted: [] }, file.normal, low);
  const RC = 4, roofs = new Map();
  for (const [x, y] of file.roofs) {
    const k = Math.floor(x / RC) * 2000003 + Math.floor(y / RC);
    if (!roofs.has(k)) roofs.set(k, []);
    roofs.get(k).push([x, y]);
  }
  const ROOF_NEAR = 1.5; // m: the file's points lie every 2 m along a track, the page asks on the track
  const lowest = (x, y, z0) => {
    for (let ix = Math.floor((x - ROOF_NEAR) / RC); ix <= Math.floor((x + ROOF_NEAR) / RC); ix++) {
      for (let iy = Math.floor((y - ROOF_NEAR) / RC); iy <= Math.floor((y + ROOF_NEAR) / RC); iy++) {
        for (const p of roofs.get(ix * 2000003 + iy) || []) if (Math.hypot(p[0] - x, p[1] - y) <= ROOF_NEAR) return z0;
      }
    }
    return null;
  };
  const PLACE_NEAR = 60, PC = 64, cells = new Set();
  for (const t of tracks || []) for (const p of t.p) cells.add(Math.floor(p[0] / PC) * 2000003 + Math.floor(p[1] / PC));
  const ours = (d) => {
    if (!tracks) return true;
    for (let ix = Math.floor((d.x - PLACE_NEAR) / PC); ix <= Math.floor((d.x + PLACE_NEAR) / PC); ix++) {
      for (let iy = Math.floor((d.y - PLACE_NEAR) / PC); iy <= Math.floor((d.y + PLACE_NEAR) / PC); iy++) if (cells.has(ix * 2000003 + iy)) return true;
    }
    return false;
  };
  // (on a track its own wire as the build has it along every edge, the neighbours' at one height with it where it is
  // lowered: the file's `along`, every 2 m, the nearest point within ALONG_NEAR m whose rail is within ALONG_LEVEL m;
  // the low points' rule answers beside the tracks, and on a track it knew no other track's wire: Královka's and
  // Výtoň's neighbours stood up to 0.30 m apart, tools/edge_wire.py share, #1145)
  const AC = 2, ALONG_NEAR = 1.2, ALONG_LEVEL = 1.0, along = new Map();
  for (const [x, y, zr, h] of file.along || []) {
    const k = Math.floor(x / AC) * 2000003 + Math.floor(y / AC);
    if (!along.has(k)) along.set(k, []);
    along.get(k).push([x, y, zr * u, h * u]);
  }
  const over = (x, y, zr) => {
    if (along.size) {
      let best = null, bd = ALONG_NEAR;
      for (let ix = Math.floor((x - ALONG_NEAR) / AC); ix <= Math.floor((x + ALONG_NEAR) / AC); ix++) {
        for (let iy = Math.floor((y - ALONG_NEAR) / AC); iy <= Math.floor((y + ALONG_NEAR) / AC); iy++) {
          for (const p of along.get(ix * 2000003 + iy) || []) {
            if (Math.abs(p[2] - zr) > ALONG_LEVEL) continue;
            const d = Math.hypot(p[0] - x, p[1] - y);
            if (d <= bd) { bd = d; best = p; }
          }
        }
      }
      if (best) return best[3];
    }
    return W.over(x, y, zr);
  };
  return { ...W, over, drops: file.drops.filter(ours), impossible: file.impossible.filter(ours), lifts: file.lifts.filter(ours),
    ceilings: { count: 0, lifted: [], lowest }, fromFile: true };
}
