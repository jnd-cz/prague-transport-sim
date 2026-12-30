// SPDX-License-Identifier: AGPL-3.0-or-later
// Cars that change lane to reach their turn (#1508; docs/decisions/2026-12-24-lane-changes-before-junctions.md): a car on
// the city's lanes decides which way it takes at the next junction from every way its approach has, not from its own
// lane's alone, and goes over to a lane that has it. Off unless the page asks (`&lanechange=1`): Traffic.turns is then null
// and nothing here runs, no draw is made and every seeded run is main's.
//
// - **An approach** is the street up to the next junction with a choice: a group (the lanes of one edge going one way,
//   from the driver's left), and the groups after it as long as every lane of one leads into the same next one (the
//   city's edges are cut at every node: the middle approach by a tram has two).
// - **A way** is where an approach may lead: the next edge and its direction. A lane carries as many cars as the one beside
//   it, shared among its own ways (THROUGH to straight on, 1 to a turn): that is how often a way is drawn.
// - **What a car needs**: `need(lane, way)`, the lanes it has to go over from there to be on one that has the way, over
//   strips that adjoin (ADJOIN: an island, a platform or a parked row between them is no way over).
// - **The change itself** is the traffic's (#1191: Traffic._updateRoadCars, _changeLane). Here is when one may begin:
//   `change`. What is counted: `counts`.
//
// It reads the traffic's state alone (lanes, cars, trams' places on their routes), nothing of the scene, and draws from the
// traffic's stream (Traffic.rand). Track views report every pass of a tram near the destination lane.

// When a car starts to look for its lane: this far before the stop line (m, its front), after signalling SIGNAL s
export const EARLY = 150, SIGNAL = 1.5;
// CLEAR m before the stop line it is straight in its lane; a lane is WIDE m; it goes over 1 m across per TAPER m along at
// speed, TIGHT m at a crawl (src/traffic.js CHANGE_TAPER, CHANGE_TIGHT); it slows for the room it has, never under SLOW m/s
export const CLEAR = 5, WIDE = 3.2, TAPER = 8, TIGHT = 2.5, SLOW = 4;
export const ACROSS_TAPER = 6; // m along per metre across after the handover (Traffic._updateRoadCars)
// The gap it takes in the other lane: AHEAD m and s of its own speed, BEHIND m, s of the other's speed and CLOSING s of
// what the other gains on it; PRESSED of them within PRESS m of the line, and a bold driver BOLD of them
export const AHEAD = [4, 0.7], BEHIND = [5, 1.2], CLOSING = 2, PRESS = 60, PRESSED = 0.8, BOLD = 0.75;
// A tram on the rails it goes onto: its front at least TRAM_BEHIND m, or TRAM_SECS s of its speed (a bold driver
// TRAM_BOLD), behind the car's rear; its rear TRAM_AHEAD m or a second before the car's front
export const TRAM_BEHIND = 12, TRAM_SECS = 6, TRAM_BOLD = 3, TRAM_AHEAD = 6;
// Two strips adjoin where no more than ADJOIN m lies between their edges (tools/lane_reach.py the same), for OPEN m at least
export const ADJOIN = 0.6, OPEN = 15;
// It goes over with STAND m to what stands on its own way, and HALT m behind one on the other, where the traffic halts
// behind a car that stands. The box scan subtracts 2.6 m before following() applies its 8 m stop.
// Credit a moving leader only the distance it needs at Traffic._approach's maximum braking.
export const STAND = 2, HALT = 8 + 2.6, BRAKE = 5;
export const LATE = 30;          // m before the line: a change begun nearer is counted as late
export const DROP = 3;           // m/s slower than a car beside it that has the place: it falls in behind that one
export const THROUGH = 2;        // cars going straight on from a lane for each that turns from it
const BACK_SHARE = 0.1, STRAIGHT = Math.cos(Math.PI * 40 / 180), BACK = Math.cos(Math.PI * 150 / 180);
const BESIDE = 1.25 + 0.3;       // m from a track's centre a tram's body and a margin reach (src/traffic.js BODY_W)
const STOP_LOOK = 60;            // m ahead on the other lane a stop held by a tram keeps a car out of it
const LEVEL = 2.5;               // (src/traffic.js LEVEL_APART)

// The room a car of speed v wants ahead (the car there going vo) and behind it (closing in at vo), times k
export const roomAhead = (v, k = 1) => k * Math.max(AHEAD[0], AHEAD[1] * v);
export const roomBehind = (v, vo, k = 1) => k * Math.max(BEHIND[0], BEHIND[1] * vo + CLOSING * Math.max(0, vo - v));
// m along the lane a car at v needs to go `across` m over
export const taperOf = (v, across) => Math.abs(across) * Math.max(TIGHT, Math.min(TAPER, v));
// On the original lane clear the leader's corner by handover. On the destination lane
// leave room to centre the car before it halts behind the queue.
export const roomOver = (distance, vo, stand = STAND) => distance + stand - (vo * vo) / (2 * BRAKE);
// how a tram going vt, its front `behind` m behind the car's rear, leaves room for it on the rails
export const tramLeavesRoom = (behind, vt, bold) => behind >= Math.max(TRAM_BEHIND, vt * (bold ? TRAM_BOLD : TRAM_SECS));

// the counts in a line, for F8
export const turnsText = (n) => `cars' lanes for a turn: ${n.wanted} of ${n.decided} came in another, ${n.made} changes (${n.late} late, ${n.rails} onto rails), `
  + `held back by cars ${n.refused.car}, trams ${n.refused.tram}, a stop ${n.refused.stop}, an island ${n.refused.kerb}; turn missed ${n.missed + n.lost}`;

const PA = { x: 0, y: 0, hx: 0, hy: 0 }, PB = { x: 0, y: 0, hx: 0, hy: 0 }, NEAR = { d: 0, s: 0 }, BOX = { x: 0, y: 0, hx: 0, hy: 0, l: 0, w: 0 };
const R_CAR = 1, R_TRAM = 2, R_STOP = 4, R_KERB = 8;

export class LaneTurns {
  // T: the traffic, on the city's lanes; apart(a, b): the separation of two boxes (src/traffic.js boxesApart)
  constructor(T, apart) {
    this.T = T;
    this.apart = apart;
    this.groups = new Map(); // lane -> its group
    this.ahead = new Map();  // lane -> the paths a car on it drives into next, and how far on
    // wanted: approaches in a lane without its way; started: changes begun; made: handovers (late: begun within LATE m of
    // the line, rails: onto the rails); missed: gave up, too near the line (it takes a way its lane has); lost: no lane
    // of its approach leads there any more; refused: wishes held back at least once, by what
    this.counts = { decided: 0, wanted: 0, started: 0, made: 0, late: 0, rails: 0, missed: 0, lost: 0, refused: { car: 0, tram: 0, stop: 0, kerb: 0 } };
    this.missedAt = []; // (the last 50 places of the missed, [x, y])
  }

  // the group of a lane: { lanes, ways: [{ key, share, lanes: Map lane -> [the lanes it leads into], need: Map }],
  // on: the group the street runs on into, end: its approach's last, run: m from this one's end to that one's, plain: one
  // lane all the way }
  of(lane) {
    let g = this.groups.get(lane);
    if (g) return g;
    let first = lane;
    while (first.left) first = first.left;
    g = { lanes: [], ways: [], on: null, end: null, run: 0, plain: true };
    for (let l = first; l; l = l.right) { g.lanes.push(l); this.groups.set(l, g); }
    for (const l of g.lanes) {
      const h = l.path.at(l.path.length), mine = [];
      let sum = 0;
      for (const { to } of l.outs || []) {
        const key = `${to.k}|${to.dir}`;
        let w = g.ways.find((x) => x.key === key);
        if (!w) g.ways.push(w = { key, share: 0, lanes: new Map(), need: new Map() });
        if (w.lanes.has(l)) { w.lanes.get(l).push(to); continue; }
        w.lanes.set(l, [to]);
        const q = to.path.at(0), c = h.hx * q.hx + h.hy * q.hy, share = c > STRAIGHT ? THROUGH : c < BACK ? BACK_SHARE : 1;
        mine.push([w, share]);
        sum += share;
      }
      l.shares = mine.map(([w, share]) => { w.share += share / sum; return [w, share / sum]; });
    }
    // (the street runs on where there is one way alone; never round in a ring: a group still being made has no end)
    const n = g.ways.length === 1 ? this.of(g.ways[0].lanes.values().next().value[0]) : null;
    if (n?.end) { g.on = n; g.run = this._long(n) + n.run; }
    g.plain = g.lanes.length < 2 && (!g.on || n.plain);
    g.end = g.on ? n.end : g;
    return g;
  }
  _long(g) { return Math.max(...g.lanes.map((l) => l.path.length)); }
  _back(g) { return Math.min(g.lanes[0].light?.back ?? 0, this._long(g)); }

  // m from a car's front on its lane to its approach's stop line
  dist(c) {
    const g = this.of(c.lane);
    return c.path.length - c.s - c.half + g.run - this._back(g.end);
  }

  // the lanes to go over from `lane` to be on one that has `way` at its approach's end; Infinity: none leads there
  need(lane, way) {
    let n = way.need.get(lane);
    if (n !== undefined) return n;
    const g = this.of(lane), stays = g.lanes.map((l) => this._stays(l, g, way));
    g.lanes.forEach((l, i) => {
      let best = stays[i];
      for (const step of [-1, 1]) {
        for (let j = i + step, a = l; j >= 0 && j < g.lanes.length && this.open(a, g.lanes[j]); a = g.lanes[j], j += step) best = Math.min(best, Math.abs(j - i) + stays[j]);
      }
      way.need.set(l, best);
    });
    return way.need.get(lane);
  }
  // the same for a car that keeps this lane to its end
  _stays(lane, g, way) {
    if (g === g.end || !g.on) return way.lanes.has(lane) ? 0 : Infinity;
    let best = Infinity;
    for (const { to } of lane.outs || []) best = Math.min(best, this.need(to, way));
    return best;
  }
  // the side it goes over to now: -1 left, 1 right, 0 where its lane does (or a change is no use yet)
  side(lane, way) {
    const n = this.need(lane, way), g = this.of(lane), i = g.lanes.indexOf(lane);
    if (!(n > 0) || n === Infinity) return 0;
    for (const step of [-1, 1]) {
      for (let j = i + step, a = lane; j >= 0 && j < g.lanes.length && this.open(a, g.lanes[j]); a = g.lanes[j], j += step) if (Math.abs(j - i) + this._stays(g.lanes[j], g, way) === n) return step;
    }
    return 0;
  }

  // m between the edges of the strips of lanes a and b, s m along a (NaN: b is not there), and b's middle in PB
  between(a, b, s) {
    const m = this.T._mOf(a, s);
    if (m < b.m0 || m > b.m1) return NaN;
    const sb = b.sOf(m), p = a.path.at(s, PA), q = b.path.at(sb, PB);
    return Math.abs((q.x - p.x) * p.hy - (q.y - p.y) * p.hx) - (a.wAt(s) + b.wAt(sb)) / 2;
  }
  // whether a car can go over from lane a to b beside it somewhere: OPEN m of adjoining strips
  open(a, b) {
    const M = (a.opens ||= new Map());
    let ok = M.get(b);
    if (ok === undefined) {
      let run = 0;
      ok = false;
      for (let s = 0; s <= a.path.length && !ok; s += 2.5) { run = this.between(a, b, s) <= ADJOIN ? run + 2.5 : 0; ok = run > OPEN; }
      M.set(b, ok);
    }
    return ok;
  }

  // one car's step, before the traffic chooses its next lane: its way chosen where a new approach begins, the side it wants,
  // and the turn given up where there is no more room for it
  step(c) {
    if (c.conn) return;
    const w = (c.want ||= { end: null, way: null, lane: null, side: 0, n: 0, since: NaN, refused: 0, dist: Infinity, slow: Infinity });
    if (w.lane !== c.lane) this._enter(c, w);
    if (!w.side) return;
    w.dist = this.dist(c);
    if (w.dist < w.n * WIDE * SLOW + CLEAR && !c.change) this._miss(c, w, 'missed');
  }
  _miss(c, w, how) {
    this.counts[how]++;
    this.missedAt.push([Math.round(c.path.at(c.s, PA).x), Math.round(PA.y)]);
    if (this.missedAt.length > 50) this.missedAt.shift();
    w.way = null; w.side = 0;
  }
  _enter(c, w) {
    const lane = c.lane, g = this.of(lane), was = w.side;
    w.lane = lane;
    w.side = 0; w.slow = Infinity;
    if (w.end !== g.end) {
      w.end = g.end; w.way = null; w.refused = 0; w.since = NaN;
      if (g.plain) return;
      w.way = this._decide(c, g);
      if (w.way) { this.counts.decided++; if (this.need(lane, w.way) > 0) this.counts.wanted++; }
    }
    if (!w.way) return;
    w.n = this.need(lane, w.way);
    if (w.n === Infinity) { this._miss(c, w, 'lost'); return; }
    w.side = this.side(lane, w.way);
    if (w.side !== was) w.since = NaN;
  }
  // the way of a new approach: the one its next lane has where that is chosen already (Traffic._seq looks two lanes on), else
  // drawn by the ways' shares from those it has the room to reach
  _decide(c, g) {
    const ways = g.end.ways;
    if (g.end === g && c.next) return ways.find((w) => w.lanes.get(c.lane)?.includes(c.next)) || null;
    const room = this.dist(c);
    let sum = 0;
    for (const w of ways) if (this._reaches(c.lane, w, room)) sum += w.share;
    if (!(sum > 0)) return null;
    let r = this.T.rand() * sum;
    for (const w of ways) if (this._reaches(c.lane, w, room) && (r -= w.share) < 0) return w;
    return null;
  }
  _reaches(lane, way, room) {
    const n = this.need(lane, way);
    return n === 0 || n * WIDE * TAPER + CLEAR <= room;
  }

  // the lane a car takes at the end of `lane` (its own, or one on its way): towards its way; where it has none, or `lane`
  // does not lead there, one of the lane's own ways by their shares. undefined: the traffic's own rule (a street of one
  // lane a way all along)
  next(c, lane) {
    const g = this.of(lane), w = c.want?.way;
    if (w && g.end === c.want.end) {
      if (g === g.end) { const outs = w.lanes.get(lane); if (outs) return this._same(outs, lane); }
      else if (lane.outs?.length) {
        let best = null, n = Infinity;
        for (const { to } of lane.outs) { const k = this.need(to, w); if (k < n || (k === n && to.sel === lane.sel)) { best = to; n = k; } }
        if (best) return best;
      }
    }
    if (g.lanes.length < 2 || !lane.shares.length) return undefined;
    let r = this.T.rand();
    for (const [x, share] of lane.shares) if ((r -= share) < 0) return this._same(x.lanes.get(lane), lane);
    return this._same(lane.shares[lane.shares.length - 1][0].lanes.get(lane), lane);
  }
  _same(outs, lane) { return outs.find((o) => o.sel === lane.sel) || outs[0]; }

  // the speed that leaves it the room to go over before the line, and lets a car beside it get ahead (Infinity: nothing to
  // go over for)
  cap(c) {
    const w = c.want;
    if (c.change?.why === 'turn') return c.change.limit;
    return w?.side && !c.conn && !c.change && w.dist < EARLY ? Math.max(SLOW, Math.min(w.slow, (w.dist - CLEAR) / (w.n * WIDE))) : Infinity;
  }
  // whether a change to pass a slow car (#1191) may take it to lane `to`: not away from its way near the line
  allows(c, to) {
    const w = c.want;
    return !w?.way || c.conn || this.dist(c) > EARLY || this.need(to, w.way) <= this.need(c.lane, w.way);
  }
  // the side a car signals for its lane: from when it looks for it to when it is over; 0: none
  signals(c) { return c.change ? (c.change.to === c.change.from.left ? -1 : 1) : c.want?.side && c.want.dist < EARLY && !c.conn ? c.want.side : 0; }

  _refuse(w, bit, what) {
    if (!(w.refused & bit)) { w.refused |= bit; this.counts.refused[what]++; }
    return null;
  }

  // the change car c begins now ({ to, from, d, why }, as Traffic._wantChange's), or null
  change(c, live) {
    const w = c.want, T = this.T;
    if (w) w.slow = Infinity;
    if (!w?.side || c.conn || c.lane !== w.lane || c.lightGo || w.dist > EARLY) return null;
    const clock = T.game.clock;
    if (Number.isNaN(w.since)) w.since = clock;
    const v = c.vNow ?? 0, A = c.lane, B = w.side < 0 ? A.left : A.right;
    // (signalled first; moving: a car standing cannot go sideways; the last change done)
    if (clock - w.since < SIGNAL || v < 1 || Math.abs(c.d || 0) > 0.6) return null;
    const L = A.path.length;
    const g0 = this.between(A, B, c.s), sB = B.sOf(T._mOf(A, c.s));
    if (Number.isNaN(g0)) return null; // (the other lane begins further on)
    const x = PB.x, y = PB.y, hx = PB.hx, hy = PB.hy, d = (x - PA.x) * PA.hy - (y - PA.y) * PA.hx;
    // Reserve the first half on this edge at the speed we actually hold until handover.
    // After that Traffic centres the car at ACROSS_TAPER, even at a crawl.
    const first = taperOf(v, d / 2 - (c.d || 0)), half = first + 1;
    const long = first + Math.max(taperOf(v, d / 2), Math.abs(d / 2) * ACROSS_TAPER);
    if (w.dist < long + CLEAR || c.s + half > L || sB + half > B.path.length) return null;
    if (!(g0 <= ADJOIN && this.between(A, B, c.s + half) <= ADJOIN && !(this.between(A, B, Math.min(L, c.s + long)) > ADJOIN))) return this._refuse(w, R_KERB, 'kerb');
    const k = (w.dist < PRESS ? PRESSED : 1) * (c.bold ? BOLD : 1);
    // (whatever its own way meets first, a car of another lane half in its strip too: once it goes over it looks along the
    // other lane alone, and would go round that one's corner through it. Nothing seen where the traffic lets it through a
    // circle of waits, Traffic._letGo: that one goes over, further from what it passes)
    const ob = c.seen;
    if (ob && ob.gap < roomOver(first, ob.v)) return this._refuse(w, ob.tram || ob.what === 'our tram' ? R_TRAM : R_CAR, ob.tram || ob.what === 'our tram' ? 'tram' : 'car');
    if (!this._carsLeaveRoom(c, B, sB, v, k, live, w.side, long)) return this._refuse(w, R_CAR, 'car');
    if (this._stopHeld(c, B, sB)) return this._refuse(w, R_STOP, 'stop');
    const rails = this._trams(c, x, y);
    if (rails < 0) return this._refuse(w, R_TRAM, 'tram');
    // (and nothing standing or walking there: any box of the step's in its place)
    BOX.x = x; BOX.y = y; BOX.hx = hx; BOX.hy = hy; BOX.l = c.half + 1; BOX.w = c.halfW;
    for (const o of T._obstacles) {
      if (o.car === c || Math.abs(o.x - x) > 15 || Math.abs(o.y - y) > 15 || Math.abs(o.z - (c.z ?? NaN)) > LEVEL) continue;
      if (this.apart(BOX, o) < 0) return this._refuse(w, o.tram || o.what === 'our tram' ? R_TRAM : R_CAR, o.tram || o.what === 'our tram' ? 'tram' : 'car');
    }
    this.counts.started++;
    return { to: B, from: A, d, why: 'turn', limit: v, late: w.dist < LATE, rails };
  }

  // A proposal can still be abandoned if the lane ends. Count only the actual transfer.
  handedOver(change) {
    this.counts.made++;
    if (change.late) this.counts.late++;
    if (change.rails) this.counts.rails++;
  }

  // the cars on lane B, on the lanes it leads into and coming to it: their gaps to a car at sB. One beside it or just ahead
  // that drives on: the car slows to fall in behind it (slow); beside a standing queue it drives on
  _carsLeaveRoom(c, B, sB, v, k, live, side, long) {
    const ahead = roomAhead(v, k), on = this._ahead(B), far = side < 0 ? B.left : B.right;
    let ok = true;
    for (let i = 0; i < live.length; i++) {
      const o = live[i];
      if (o === c) continue;
      let at = NaN;
      if (o.path === B.path) at = o.s;
      else if (o.change?.to === B) at = B.sOf(this.T._mOf(o.lane, o.s));
      else if (o.conn) { if (o.conn.to === B) at = o.s - o.conn.path.length; }
      else if (o.next === B) at = o.s - o.path.length - (o.plan ? o.plan.path.length : 0);
      else if (o.next2 === B && o.next2From === o.next) at = o.s - o.path.length - (o.plan ? o.plan.path.length : 0) - o.next.path.length;
      // (one on B's other side that wants it too: the one with the lower number goes first)
      else if (far && o.lane === far && o.want?.side === -side && o.id < c.id && o.want.dist < EARLY) at = B.sOf(this.T._mOf(far, o.s));
      if (Number.isNaN(at)) for (let j = 0; j < on.length; j++) if (o.path === on[j][0]) { at = on[j][1] + o.s; break; }
      if (Number.isNaN(at)) continue;
      const gap = Math.abs(at - sB) - o.half - c.half, vo = o.vNow ?? 0;
      if (gap >= (at >= sB ? Math.max(ahead + Math.max(0, v - vo), roomOver(long, vo, HALT)) : roomBehind(v, vo, k))) continue;
      ok = false;
      if (vo > SLOW && at + o.half > sB - c.half) c.want.slow = Math.min(c.want.slow, vo - DROP);
    }
    return ok;
  }
  // the paths past B's end within 40 m of it, as far as there is one alone: [[path, m from B's start], ...]
  _ahead(B) {
    let out = this.ahead.get(B);
    if (out) return out;
    this.ahead.set(B, (out = []));
    for (let l = B, off = B.path.length; l.outs?.length === 1 && off < B.path.length + 40;) {
      const n = l.outs[0].to, cn = this.T.connector(l, n);
      if (cn) { out.push([cn.path, off]); off += cn.path.length; }
      if (n === B) break;
      out.push([n.path, off]);
      off += n.path.length; l = n;
    }
    return out;
  }

  // whether a tram keeps the cars out of a stop with no platform on lane B, by the car or ahead of it (Traffic._stopGap)
  _stopHeld(c, B, sB) {
    const recs = this.T.ground.roadHeights?.stopLane?.get(B.ln);
    if (!recs) return false;
    for (const r of recs) {
      const A = this.T._stopArea(r);
      if (A && A.lane === B && A.hi > sB - c.half && A.lo < sB + STOP_LOOK && this.T._stopHeld(A)) return true;
    }
    return false;
  }

  // the trams on the rails at the place (x, y) of its new lane: -1 one is there, or too near; 1 there are rails, free; 0 none
  _trams(c, x, y) {
    const T = this.T, g = T.game;
    let rails = this._tram(c, x, y, T.route, g.tram, T._ourBoxes);
    for (let k = 0; k < 3 && rails >= 0; k++) {
      const list = k === 0 ? T.ahead : k === 1 ? T.oncoming : T._othersNow;
      for (let i = 0; i < list.length; i++) {
        const t = list[i], r = (t.alpha ?? 0) < 0.3 ? 0 : this._tram(c, x, y, k === 0 ? T.route : k === 1 ? T.back : t.view, t, t.boxes);
        if (r < 0) return r;
        rails = Math.max(rails, r);
      }
    }
    return rails;
  }
  _tram(c, x, y, rt, t, boxes) {
    const n = rt?.nearest(x, y, NEAR, BESIDE + c.halfW);
    if (!n || n.d > BESIDE + c.halfW) return 0;
    if (boxes?.length && c.z !== undefined && Math.abs(boxes[0].z - c.z) > LEVEL) return 0;
    // A second pass on the same street can be kilometres away in route distance.
    for (const p of rt.passes ? rt.passes(x, y, BESIDE + c.halfW) : [n]) {
      const behind = p.s - t.s;
      if (behind > 0 ? !tramLeavesRoom(behind - c.half, t.v, c.bold)
          : -behind - t.length - c.half < Math.max(TRAM_AHEAD, c.vNow ?? 0)) return -1;
    }
    return 1;
  }
}
