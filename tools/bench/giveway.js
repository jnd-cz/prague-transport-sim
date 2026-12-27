// SPDX-License-Identifier: AGPL-3.0-or-later
// Cars and the trams' bodies where the car ways meet the tracks (#602). Static: every way a car drives through a
// junction (a lane, the connector, the next lane), against both tracks, with the tram's body as its bogies place it
// (articulated.js placeUnit: 14.0 x 2.5 m a car, swung out in curves). Seedless; on a page with a run started:
//   (await import('/tools/bench/giveway.js')).run()
// Counts, each with its places [x, y, s on our route]:
//   waitInBody    a spot where a car gives way (as src/traffic.js's give-way loop places it) that a passing body overlaps
//   letGoInBody   the body still over the car's way within LET_GO m of that spot when the loop lets the car go
//   skippedCross  a way that crosses a track where the loop gives way nowhere (before #602: one coming in at 45° or less),
//                 or where no place of it watches every part of the route the way comes into the band at
//   skippedReach  a way within a passing body's reach, beside the track, where the loop gives way nowhere
//   skippedRails  a way on the rails (a lane along them) where the loop gives way nowhere, or not at every part of the
//                 route it comes into the band at
// Each of these also where the way comes near a part of the route other than the nearest one (a street the route takes
// out and back: the car on one pass's rails, the other pass beside it, #1292), counted apart as `byPass`.
// and as context: the waits, the band entries by kind and how many the give-way covers, and the let-gos further on.
// The give-way spots and the let-go read the loop's rule (YIELD_GAP before the band, the group of tracks, the spot
// before a junction, and no nearer than where the car's box keeps clear of the passing bodies: _waitBack): a change of
// that rule changes them here too. The entries' kinds are geometry only.
import { placeUnit } from '../../src/articulated.js';
import { T3, CAR_PITCH } from '../../src/tram.js';

// the loop's (src/traffic.js): band 2.6 m each side of a track's centre, a car's front YIELD_GAP before it, half a car
// CAR_HALF; a car's box (src/models.js makeCar: 4.3 x 1.8 m) and a T3's body (14.0 x 2.5 m)
const BAND = 2.6, YIELD_GAP = 1.5, CAR_HALF = 2.2, LEVEL_APART = 2.5;
const CAR_L = 2.15, CAR_W = 0.9, BODY_L = 7.0, BODY_W = 1.25;
const STEP = 0.5;        // m along a path
const RAILS = 1.6;       // m: a car's middle this near a track's centre is on the rails (traffic.js _carsOnTracks)
const RAILS_RUN = 12;    // m: a way on the rails this far is a lane along them (the loop's `along`)
const CROSSES = 0.3;     // m: a way this near the centre line, or over to its other side, crosses the track
const LET_GO = 2;        // m: a conflict this near the waiting spot when let go is the car's first metres
const NEAR = 3.6;        // m: a way that stays out of the band but within this may bring a car's corner into the body
const S_JUMP = 4;        // m: a track s this far from those seen on a stretch is another part of the route
const HOLDS = 5;         // m: a place's stretch of track (lo to hi) this near the s where a way comes into the band watches it
const PASS_APART = 20;   // m: two points of the route this far apart along it are on two parts of it (#1292)

// every part of route rt within `reach` m of (x, y), the nearest point of each ({ d, s }): runs of the route's 4 m samples
// next to each other along it, each refined onto the chords to its neighbours (the route's nearest() gives the nearest
// part's only; this check's own reading of the samples, not src/route.js's passes())
export function partsNear(rt, x, y, reach) {
  const S = samplesOf(rt), cx = Math.floor(x / S.cell), cy = Math.floor(y / S.cell), idx = [];
  for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
    for (const q of S.grid.get((cx + dx) * 100003 + (cy + dy)) || []) if (Math.hypot(q[0] - x, q[1] - y) < reach + 4) idx.push(q[3]);
  }
  idx.sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < idx.length;) {
    let j = i;
    while (j + 1 < idx.length && idx[j + 1] - idx[j] <= 2) j++;
    let best = null;
    for (let k = idx[i]; k <= idx[j]; k++) {
      const a = S.samples[k], b = S.samples[k + 1];
      if (!b) continue;
      const ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey;
      const t = l2 < 1e-9 ? 0 : Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / l2));
      const d = Math.hypot(a[0] + ex * t - x, a[1] + ey * t - y);
      if (!best || d < best.d) best = { d, s: a[2] + (b[2] - a[2]) * t };
    }
    if (best && best.d < reach) out.push(best);
    i = j + 1;
  }
  return out;
}

// a route's 4 m samples and their hash (src/route.js _buildSamples): the line game's route's own; for a route without
// them (the city's page's, read by the track graph's edges, src/trackView.js) made alike from its at(s), once a route
const SAMPLED = new WeakMap();
function samplesOf(rt) {
  if (rt.grid && rt.samples) return rt;
  let S = SAMPLED.get(rt);
  if (S) return S;
  S = { cell: 40, grid: new Map(), samples: [] };
  for (let s = 0; s <= rt.length; s += 4) {
    const p = rt.at(s), q = [p.x, p.y, s, S.samples.length], k = Math.floor(p.x / S.cell) * 100003 + Math.floor(p.y / S.cell);
    S.samples.push(q);
    if (!S.grid.has(k)) S.grid.set(k, []);
    S.grid.get(k).push(q);
  }
  SAMPLED.set(rt, S);
  return S;
}

// the nearest point of the part of the route stretch w lies by: rt.nearest for the nearest part's, else of the parts near,
// the one whose s is within PASS_APART of the stretch's
function nearOf(w, x, y) {
  if (!w.alt) return w.rt.nearest(x, y);
  const lo = Math.min(w.sxIn, w.sxOut) - PASS_APART, hi = Math.max(w.sxIn, w.sxOut) + PASS_APART;
  return partsNear(w.rt, x, y, NEAR + 4).find((m) => m.s >= lo && m.s <= hi) || null;
}

// the parts of the route a stretch comes near, each with the first s where it comes into the band there (null: never). A
// part: its s within S_JUMP of the others seen on it, told by the s within NEAR, which runs on without gaps
function addPart(parts, s, first = null, lo = s, hi = s) {
  const p = parts.find((o) => lo <= o.hi + S_JUMP && hi >= o.lo - S_JUMP);
  if (!p) { parts.push({ first, lo, hi }); return; }
  p.lo = Math.min(p.lo, lo); p.hi = Math.max(p.hi, hi);
  if (p.first === null) p.first = first;
}

const box = (x, y, hx, hy, l, w) => ({ x, y, hx, hy, l, w });

// separation of two boxes (separating axes): > 0 apart by that much, < 0 overlapping by that much
export function sep(a, b) {
  let best = -Infinity;
  for (const [ax, ay] of [[a.hx, a.hy], [-a.hy, a.hx], [b.hx, b.hy], [-b.hy, b.hx]]) {
    const r = (q) => q.l * Math.abs(q.hx * ax + q.hy * ay) + q.w * Math.abs(-q.hy * ax + q.hx * ay);
    const d = Math.abs((b.x - a.x) * ax + (b.y - a.y) * ay) - r(a) - r(b);
    if (d > best) best = d;
  }
  return best;
}

// a tram's bodies with its front at route position sF: one box per car, placed by its running gear
export function bodies(rt, sF, cars = 1) {
  const at = (q) => { const p = rt.at(q); return [p.x, p.y, 0, 0]; }, out = [];
  for (let k = 0; k < cars; k++) {
    const s = sF - k * CAR_PITCH;
    if (s - T3.length < -1 || s > rt.length + 1) continue;
    const p = placeUnit(T3, s, at).sections[0];
    out.push(box(p.p[0], p.p[1], Math.sin(p.yaw), -Math.cos(p.yaw), BODY_L, BODY_W));
  }
  return out;
}

export const carBox = (q) => box(q.x, q.y, q.hx, q.hy, CAR_L, CAR_W);

// the side of route rt's centre line a point is on (+ left of its direction), and how far
function side(rt, n, q) {
  const p = rt.at(n.s);
  return p.hx * (q.y - p.y) - p.hy * (q.x - p.x);
}

// where a path comes near a track, per track: one stretch per approach within NEAR of its centre, [{ rt, sIn, sOut, sxIn,
// sxOut, bIn (where it first comes within the band, or null), bParts (addPart), railsLen (metres within RAILS), minD,
// sides: [first, last], flips, startsIn, endsIn, alt }] (cached on the path). By the nearest part of the route; and by each
// other part within NEAR (alt), where no stretch by the nearest takes up that part too
export function stretches(path, tracks) {
  if (path._gwStretches) return path._gwStretches;
  const out = [];
  for (const rt of tracks) {
    const step = (cur, n, q, s, last, list, alt) => {
      const sd = Math.sign(side(rt, n, q)) || 1;
      if (!cur) {
        cur = { rt, sIn: s, sOut: path.length, sxIn: n.s, sxOut: n.s, bIn: null, bParts: [], railsLen: 0, minD: n.d, sides: [sd, sd], flips: 0, startsIn: s === 0, endsIn: true, alt };
        list.push(cur);
      }
      if (sd !== cur.sides[1] && n.d > 0.05) cur.flips++;
      if (n.d > 0.05) cur.sides[1] = sd;
      cur.minD = Math.min(cur.minD, n.d);
      cur.sxOut = n.s;
      if (n.d < BAND && cur.bIn === null) cur.bIn = s;
      addPart(cur.bParts, n.s, n.d < BAND ? n.s : null);
      if (n.d < RAILS) cur.railsLen += s - last;
      return cur;
    };
    const alts = [];
    let cur = null, last = 0, open = [];
    for (let s = 0; ; s = Math.min(path.length, s + STEP)) {
      const q = path.at(s), n = rt.nearest(q.x, q.y);
      if (n && n.d < NEAR) {
        cur = step(cur, n, q, s, last, out, false);
        const now = [];
        for (const m of partsNear(rt, q.x, q.y, NEAR)) {
          if (Math.abs(m.s - n.s) < PASS_APART) continue;
          now.push(step(open.find((o) => Math.abs(m.s - o.sxOut) < PASS_APART) || null, m, q, s, last, alts, true));
        }
        for (const o of open) if (!now.includes(o)) { o.sOut = s; o.endsIn = false; }
        open = now;
      } else {
        if (cur) { cur.sOut = s; cur.endsIn = false; cur = null; }
        for (const o of open) { o.sOut = s; o.endsIn = false; }
        open = [];
      }
      last = s;
      if (s >= path.length) break;
    }
    const mine = out.filter((w) => w.rt === rt);
    for (const a of alts) if (!mine.some((w) => w.bParts.some((o) => a.bParts.some((p) => p.lo <= o.hi + PASS_APART && p.hi >= o.lo - PASS_APART)))) out.push(a);
  }
  return (path._gwStretches = out);
}

// a way: [{ path, off, conn, hf }]: the point at distance d along it (past its ends straight on)
export function wayAt(seq, d) {
  for (let i = seq.length - 1; i >= 0; i--) if (d >= seq[i].off || i === 0) {
    const { path, off } = seq[i], ls = d - off, q = path.at(Math.max(0, Math.min(path.length, ls)));
    const e = ls < 0 ? ls : ls > path.length && i === seq.length - 1 ? ls - path.length : 0;
    return { x: q.x + q.hx * e, y: q.y + q.hy * e, hx: q.hx, hy: q.hy, k: i };
  }
  return null;
}

// a way's approaches (pieces of consecutive paths joined), each with its kind: rails (RAILS_RUN m or more within RAILS: a
// lane on them, also where the way leaves on the other side), cross (in the band and out on its other side, or over the
// centre line and back), or null: judged by the body's reach (reach(): 'reach' or 'clear')
export function wayStretches(seq, tracks) {
  const out = [];
  for (const piece of seq) {
    for (const st of stretches(piece.path, tracks)) {
      const prev = out.findLast((o) => o.rt === st.rt && !!o.alt === !!st.alt && (!st.alt || Math.abs(o.sxOut - st.sxIn) < PASS_APART));
      const dIn = piece.off + st.sIn, dOut = piece.off + st.sOut;
      if (prev && prev.endsIn && st.startsIn && Math.abs(prev.dOut - dIn) < 1e-6) {
        prev.flips += st.flips + (prev.sides[1] !== st.sides[0] ? 1 : 0);
        prev.sides[1] = st.sides[1]; prev.dOut = dOut; prev.endsIn = st.endsIn; prev.sxOut = st.sxOut;
        prev.minD = Math.min(prev.minD, st.minD); prev.railsLen += st.railsLen;
        for (const p of st.bParts) addPart(prev.bParts, p.lo, p.first, p.lo, p.hi);
        if (prev.dBand === null && st.bIn !== null) prev.dBand = piece.off + st.bIn;
        continue;
      }
      out.push({ ...st, sides: [...st.sides], bParts: st.bParts.map((p) => ({ ...p })), dIn, dOut, dBand: st.bIn === null ? null : piece.off + st.bIn, k: seq.indexOf(piece) });
    }
  }
  for (const w of out) {
    w.kind = w.dBand === null ? null : w.railsLen >= RAILS_RUN ? 'rails'
      : (!w.endsIn && w.sides[0] !== w.sides[1]) || w.flips > 0 || w.minD < CROSSES ? 'cross' : null;
  }
  return out;
}

// least separation between a car on the way in [dIn, dOut] and a tram's body passing there (centred about each point)
export function reach(seq, w) {
  let least = Infinity, where = null;
  for (let d = w.dIn; d <= w.dOut + 1e-6; d += STEP) {
    const q = wayAt(seq, d), n = nearOf(w, q.x, q.y);
    if (!n) continue;
    const car = carBox(q);
    for (const dc of [-7, -3.5, 0, 3.5, 7]) {
      for (const b of bodies(w.rt, n.s + T3.length / 2 + dc, 1)) {
        const v = sep(car, b);
        if (v < least) { least = v; where = q; }
      }
    }
  }
  return { least, where };
}

// `level(piece, s)`: where the page knows the levels by its files rather than by heights (the city's page, #1308:
// tools/bench/city_run.js giveway), whether a piece of a way (its `lane`, or its connector `cn`) lies on another level
// than our track at route position s; without it, by the heights (the line game's)
export function run(traffic = window.run.traffic, game = window.run.game, { level = null } = {}) {
  const T = traffic, route = T.route, back = T.back, tracks = [route, back].filter(Boolean);
  const prof = T.ground.profile;
  const ourCars = game.tram.cars || 1, aiCars = game.line === '23' ? 1 : 2; // (traffic.js _newTram: two-car sets, 23 one)
  const ourS = (x, y) => { const o = route.nearest(x, y); return o && o.d < 10 ? o.s : null; };
  const r1 = (v) => Math.round(v * 10) / 10, r2 = (v) => Math.round(v * 100) / 100;
  const place = (x, y) => { const s = ourS(x, y); return [r1(x), r1(y), s === null ? null : Math.round(s)]; };
  // (a way on another level than the track there: the road in a tunnel under it, on a bridge over it, the loop's level
  // test; and where our track passes over the road on a bridge)
  const apart = (piece, q) => {
    const s = ourS(q.x, q.y);
    if (s === null) return false;
    if (level) return level(piece, s);
    if (prof.overBridge && prof.overBridge(s)) return true;
    return !!piece.hf && Math.abs(piece.hf(q.x, q.y) - prof.height(s)) > LEVEL_APART;
  };
  const lanes = T.roads.flatMap((r) => r.lanes);
  const ways = [];
  for (const a of lanes) {
    const A = { path: a.path, off: 0, conn: false, hf: a.road.hf, lane: a };
    const nb = T.nextLanes(a);
    if (!nb.length) ways.push({ seq: [A], tag: `lane ${a.id}` });
    for (const b of nb) {
      const cn = T.connector(a, b), B = { path: b.path, conn: false, hf: b.road.hf, lane: b };
      const seq = [A];
      let off = a.path.length;
      if (cn) {
        seq.push({ path: cn.path, off, conn: true, hf: cn.hf, cn });
        // (a car already in the junction when the tram comes: its way starts on the connector)
        ways.push({ seq: [{ path: cn.path, off: 0, conn: true, hf: cn.hf, cn }, { ...B, off: cn.path.length }], tag: `in ${cn.id}`, inJunction: true });
        off += cn.path.length;
      }
      seq.push({ ...B, off });
      ways.push({ seq, tag: `${a.id}>${b.id}` });
    }
  }

  const checks = { waitInBody: { count: 0, at: [], depth: [], byRule: {} }, letGoInBody: { count: 0, at: [] },
    skippedCross: { count: 0, at: [] }, skippedReach: { count: 0, at: [], depth: [] }, skippedRails: { count: 0, at: [] },
    byPass: { skippedCross: 0, skippedReach: 0, skippedRails: 0, at: [] } };
  const kinds = { cross: 0, rails: 0, reach: 0, clear: 0 }, covered = { cross: 0, rails: 0, reach: 0, clear: 0 };
  let waits = 0, letGoLater = 0;
  const seenEntry = new Set(), seenWait = new Set();
  for (const { seq, tag, inJunction } of ways) {
    // the loop's places on this way, as it reads them for a car at the way's start (src/traffic.js _wayCrossings; before
    // #602 _trackCrossings per path, one copy of each, groups, as below)
    let xs;
    if (T._wayCrossings) {
      xs = T._wayCrossings(seq.map((p) => [p.path, p.off, p.conn]), Infinity);
    } else {
      xs = [];
      seq.forEach((piece, k) => { for (const x of T._trackCrossings(piece.path)) xs.push({ dC: piece.off + x.sIn, dOut: piece.off + x.sOut, sx: x.sx, rt: x.rt, k }); });
      xs.sort((a, b) => a.dC - b.dC);
      for (let i = xs.length - 1; i > 0; i--) if (xs.slice(0, i).some((o) => o.rt === xs[i].rt && Math.abs(o.sx - xs[i].sx) < 4)) xs.splice(i, 1);
      for (let i = 0; i < xs.length; i++) {
        const g = i > 0 && xs[i].dC - xs[i - 1].g.dOut < 2 * CAR_HALF + 2 * YIELD_GAP ? xs[i - 1].g : { dC: xs[i].dC, dOut: xs[i].dOut, k: xs[i].k };
        g.dOut = Math.max(g.dOut, xs[i].dOut); xs[i].g = g;
      }
    }

    // the entries into a band, by kind, and whether the loop gives way there
    if (!inJunction) {
      for (const w of wayStretches(seq, tracks)) {
        if (w.dIn <= 0) continue; // (the way comes in already on it: the way before this lane's)
        const piece = seq[w.k], q0 = wayAt(seq, w.dIn);
        if (apart(piece, q0)) continue;
        const key = `${w.rt === route ? 'o' : 'b'}${Math.round(w.sxIn)} ${Math.round(q0.x)},${Math.round(q0.y)}`;
        if (seenEntry.has(key)) continue;
        seenEntry.add(key);
        let kind = w.kind, rr = null;
        if (!kind) { rr = reach(seq, w); kind = rr.least < 0 ? 'reach' : 'clear'; }
        kinds[kind]++;
        // (given way: places on this approach whose stretches of track hold the s of every part of the route it comes into
        // the band at; the loop before #602 had one point per place)
        const here = xs.filter((x) => x.rt === w.rt && x.dC >= w.dIn - 1 && x.dC <= w.dOut);
        const spansOf = (x) => x.spans || [{ lo: x.sx, hi: x.sx }];
        const cov = here.length > 0 && w.bParts.every((p) => p.first === null || here.some((x) => spansOf(x).some((o) => o.lo - HOLDS <= p.first && p.first <= o.hi + HOLDS)));
        if (cov) covered[kind]++;
        if (!cov && kind === 'cross') { checks.skippedCross.count++; checks.skippedCross.at.push(place(q0.x, q0.y)); }
        if (!cov && kind === 'rails') { checks.skippedRails.count++; checks.skippedRails.at.push(place(q0.x, q0.y)); }
        if (!cov && kind === 'reach') { checks.skippedReach.count++; checks.skippedReach.at.push(place(rr.where.x, rr.where.y)); checks.skippedReach.depth.push(r2(-rr.least)); }
        if (!cov && w.alt && kind !== 'clear') {
          const k = kind === 'cross' ? 'skippedCross' : kind === 'rails' ? 'skippedRails' : 'skippedReach';
          checks.byPass[k]++; checks.byPass.at.push(place(q0.x, q0.y));
        }
      }
    }

    // where the loop has the car wait, against the passing body; and the body when it lets the car go
    const spots = [];
    for (const x of xs) {
      let front = x.g.dC - YIELD_GAP, rule = inJunction ? 'inJunction' : 'band';
      // (the spot before the junction: since #602 the loop takes the nearer of the two, and that one only with the car's
      // tail clear of the places before it on its way)
      const k = x.g.k, J = seq[k - 1];
      if (J && J.conn && J.off > 0 && front - 2 * CAR_HALF < seq[k].off) {
        const toJ = J.off - 1, clear = xs.every((o) => o.g === x.g || o.dC >= x.g.dC || toJ - 2 * CAR_HALF >= o.dOut);
        if (!T._wayCrossings || (toJ < front && clear)) { front = toJ; rule = 'junction'; }
      }
      spots.push({ x, front, rule, k });
      // (a car already past the group's first band waits before a later place of it where that does not leave it in a
      // place it crosses: standing on a lane along the rails, src/traffic.js _goesOn)
      if (T._goesOn && x.g.dC < x.dC && !T._goesOn(x, xs)) spots.push({ x, front: x.dC - YIELD_GAP, rule: 'inGroup', k: x.k });
    }
    for (const { x, front: f0, rule, k } of spots) {
      // (no nearer than where the car's own box keeps clear of the bodies passing over the place: the loop's _waitBack,
      // #1190. A spot clear only behind the way's start is the way before's, where a car coming onto this way stands; a
      // car already in the junction cannot go back, and stands at least wholly on the connector)
      const need = T._waitBack ? T._waitBack(x, CAR_L, CAR_W, f0 - CAR_HALF, 0, (d) => wayAt(seq, d)) : 0;
      const front = inJunction ? Math.max(Math.min(f0, 2 * CAR_HALF), f0 - need) : f0 - need;
      // (on the first lane, not wholly on it: a car there is on the way of the lane before. Since the loop's _waitBack, also
      // where the place is further on: the spot before a junction after a short first lane, which the loop moves back along
      // the car's own way, on the lane before)
      if (!inJunction && (k === 0 || T._waitBack) && front - 2 * CAR_HALF < 0) continue;
      if (inJunction && front - CAR_HALF < 0) continue;
      const qc = wayAt(seq, x.dC), piece = seq[x.k];
      if (apart(piece, qc)) continue;
      const car = carBox(wayAt(seq, front - CAR_HALF));
      const key = `${x.rt === route ? 'o' : 'b'}${Math.round(x.sx)} ${Math.round(car.x)},${Math.round(car.y)}`;
      if (seenWait.has(key)) continue;
      seenWait.add(key);
      waits++;
      const cars = x.rt === route ? ourCars : aiCars, len = T3.length * cars;
      let wait = Infinity;
      for (let sF = x.sx - 20; sF <= x.sx + 40; sF += 0.5) for (const b of bodies(x.rt, sF, cars)) wait = Math.min(wait, sep(car, b));
      if (wait < 0) {
        checks.waitInBody.count++; checks.waitInBody.at.push(place(car.x, car.y)); checks.waitInBody.depth.push(r2(-wait));
        checks.waitInBody.byRule[rule] = (checks.waitInBody.byRule[rule] || 0) + 1;
      }
      // (let go once the tram's front is its length and 2 m past the crossing, past the far end of the stretch of track
      // it takes up since #602: the loop's onBody)
      // (on each stretch of track the place takes up: the tram passes one at a time)
      let rel = Infinity, relAt = null;
      for (const o of x.spans || [{ hi: x.sx }]) {
        const tb = bodies(x.rt, o.hi + len + 2, cars);
        for (let d = front - CAR_HALF; d <= x.g.dOut + CAR_HALF + 0.5; d += 0.5) {
          const cb = carBox(wayAt(seq, d));
          for (const b of tb) { const v = sep(cb, b); if (v < rel) { rel = v; relAt = d - (front - CAR_HALF); } }
        }
      }
      if (rel < 0 && relAt <= LET_GO) { checks.letGoInBody.count++; checks.letGoInBody.at.push(place(car.x, car.y)); }
      else if (rel < 0) letGoLater++;
    }
  }
  return { checks: { ...checks, waits, letGoLater, ways: ways.length, entries: kinds, covered,
    // (the depths sorted, deepest first, for the summary)
    deepest: { wait: checks.waitInBody.depth.slice().sort((a, b) => b - a).slice(0, 5), reach: checks.skippedReach.depth.slice().sort((a, b) => b - a).slice(0, 5) } } };
}
