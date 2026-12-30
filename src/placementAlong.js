// SPDX-License-Identifier: AGPL-3.0-or-later
// What stands on the track, read along a route (#32 step 2, #34): data/city.placement.json (tools/city_placement.py,
// #1025) places the signals, the stops, the facing switches' contacts and signs (#1057), the crossings and the roads over
// the track per edge of the city's graph and
// direction, each place [edge, m] (m along the edge from its first node) with `dir` (1 the way from the edge's first
// node). Read along a route's pieces (src/graphRoute.js) they are the lists at `s` the line file holds for its own
// direction, for any route and either direction. The reading is tools/city_placement_check.py's (`resolve`,
// `walk_signals`, `on_walk`); tools/test_placement_along.py holds the two to the same lists.

// pieces after (before) a signal's where a route's way out (in) is looked for (tools/city_placement.py AHEAD)
export const AHEAD = 12;
// m: a crossing this near after one is the same (tools/placement.py CROSSING_GAP)
const CROSSING_GAP = 25;
// m: a distant signal stands this far before its main signal along the way the route came, and not within DISTANT_FIRST
// of the route's start (src/game.js _initDistantSignals; tools/city_placement.py DISTANT_BACK, DISTANT_FIRST)
const DISTANT_BACK = 120, DISTANT_FIRST = 30;

// a stop's platform fields the route reads as they are (tools/stop_platform.py record)
const SHELTER_BACK = 12; // m: a rule's shelter behind its stop point (tools/stop_platform.py)
// m: on a later pass of a route over a record's place (a run's trips, one route over the same track again, #1285), its
// other places are read on the pass nearest it within this (a signal's stop line and crossing lie within 60 m of its s0
// on the five lines' routes)
export const PASS_NEAR = 200;
// m: a head's s0 and the stop line it gives lie on one pass within this, and it speaks for none further (80 m apart at
// most on the timetable's 574 routes, 12214963619@2121-, the others 55; tools/city_placement_check.py LINE_NEAR)
const LINE_NEAR = 100;
// rad a route turns over within GO_LOOK m of a stop line for its GO aspect to show the side (tools/city_placement.py TURN)
const TURN = 0.45, GO_LOOK = 35;
const THINGS = ['inner', 'outer', 'surveyed', 'standIn', 'shelterOuter', 'band'];
const NONE = Object.freeze([]);

export class PlacementAlong {
  // `route`: src/graphRoute.js GraphRoute (its pieces: edge, dir, from, to, s0, s1). `passes`: a record whose place the
  // route passes more than once is read on each pass (a run's trips, #1285); else on its first pass alone, as
  // tools/city_placement_check.py reads a line's route. The first pass is read the same either way.
  constructor(route, { passes = false } = {}) {
    this.route = route;
    this.multi = passes;
    this.on = new Map(); // `${edge},${dir}` -> [piece index]
    // (the same lists by a number, edge * 2 and 1 the way +1, for the pieces passed one way or the other: the timetable's
    // trams read places thousands of times a step, each made a string, #1284)
    this.byNum = new Map();
    route.pieces.forEach((p, k) => {
      const key = `${p.edge},${p.dir}`;
      if (!this.on.has(key)) this.on.set(key, []);
      this.on.get(key).push(k);
      if (p.dir === 1 || p.dir === -1) {
        const n = p.edge * 2 + (p.dir > 0 ? 1 : 0);
        if (!this.byNum.has(n)) this.byNum.set(n, []);
        this.byNum.get(n).push(k);
      }
    });
  }

  // (the pieces on edge e the way d, in the route's order)
  _pieces(e, d) {
    return (d === 1 || d === -1 ? this.byNum.get(e * 2 + (d > 0 ? 1 : 0)) : this.on.get(`${e},${d}`)) || NONE;
  }

  // the piece passing (e, m) the way d, or -1: its first pass, or with `near` (a route s) the pass nearest that within
  // PASS_NEAR
  pieceAt(e, m, d, near = null) {
    const on = this._pieces(e, d);
    let best = -1, far = Infinity;
    for (let i = 0; i < on.length; i++) {
      const k = on[i], p = this.route.pieces[k];
      if (!(Math.min(p.from, p.to) - 1e-6 <= m && m <= Math.max(p.from, p.to) + 1e-6)) continue;
      if (near === null) return k;
      const x = Math.abs(this._at(p, m) - near);
      if (x <= PASS_NEAR && x < far) { best = k; far = x; }
    }
    return best;
  }

  // (piece p's s at m on its edge)
  _at(p, m) { return p.s0 + (p.s1 - p.s0) * Math.abs(m - p.from) / (Math.abs(p.to - p.from) || 1); }

  // every s the route passes (e, m) the way d, in its order
  passes(e, m, d) {
    const out = [];
    for (const k of this._pieces(e, d)) {
      const p = this.route.pieces[k];
      if (Math.min(p.from, p.to) - 1e-6 <= m && m <= Math.max(p.from, p.to) + 1e-6) out.push(this._at(p, m));
    }
    return out;
  }

  // a record's anchor at each pass the reader reads (`multi`): the first as sEither reads it, then the route's other
  // passes either way, by s; without `multi` the first alone. [[s, near]]: near null on the first pass (its places read
  // as they always were), else its s
  _anchors(place, d = null) {
    const first = d === null ? this.sEither(place) : place ? this.sOf(place[0], place[1], d) : null;
    if (first === null || first === undefined) return [];
    if (!this.multi) return [[first, null]];
    const all = (d === null ? [1, -1] : [d]).flatMap((x) => this.passes(place[0], place[1], x));
    return [[first, null], ...all.filter((s) => Math.abs(s - first) > 1e-6).sort((a, b) => a - b).map((s) => [s, s])];
  }

  // the route's s at the place (e, m) passed the way d, or null (the metres on from the piece's start, as the walks read)
  sOf(e, m, d, near = null) {
    const k = this.pieceAt(e, m, d, near);
    return k < 0 ? null : this._at(this.route.pieces[k], m);
  }

  // the route's s at a place either way, or null
  sEither(place, near = null) {
    if (!place) return null;
    if (near === null) return this.sOf(place[0], place[1], 1) ?? this.sOf(place[0], place[1], -1);
    const a = this.sOf(place[0], place[1], 1, near), b = this.sOf(place[0], place[1], -1, near);
    return a === null ? b : b === null ? a : Math.abs(a - near) <= Math.abs(b - near) ? a : b;
  }

  // (a signal's stop lines as the entries of their tracks, and the piece of the pass its s0 at s, on piece k, speaks for,
  // or -1; a switch has none)
  _linePiece(rec, k, s) {
    const out = { k: -1, on: new Set() };
    if (rec.trunk !== undefined) return out;
    let far = LINE_NEAR;
    for (const [e, m, d] of [[...rec.at, rec.dir], ...(rec.lines || [])]) {
      for (const x of this._pieces(e, d)) {
        const p = this.route.pieces[x], q = Math.abs(this._at(p, m) - s);
        out.on.add(p.entry);
        if (q <= far) { far = q; out.k = x; }
      }
    }
    return out;
  }

  // A signal or switch record as this route reads it: the way out (`leg`) or in (`from`) it takes where `ways` lists it,
  // null where that way has none (tools/city_placement_check.py resolve). A signal is looked for by its s0 either way, a
  // switch (`trunk`) by its fork the way it is faced.
  // `at`: the place it is looked for by instead (a signal's stop line, signalRecords)
  resolve(rec, near = null, at = rec.s0 ?? rec.at) {
    if (!rec.ways) return rec;
    const [e, m] = at, P = this.route.pieces;
    let seq = null, back = null;
    for (const d of (rec.trunk !== undefined ? [rec.dir, -rec.dir] : [1, -1])) {
      const k = this.pieceAt(e, m, d, near);
      if (k < 0) continue;
      // (up to where the route comes round to this track or to the head's stop line again: past it is another pass's way,
      // the review of PR #1613)
      const line = this._linePiece(rec, k, this._at(P[k], m));
      const other = (x) => P[x].entry === P[k].entry || (x !== line.k && line.on.has(P[x].entry));
      let i = k + 1, j = k;
      while (i < P.length && i <= k + AHEAD && !other(i)) i++;
      while (j > 0 && j > k - AHEAD && !other(j - 1)) j--;
      seq = new Set(P.slice(k + 1, i).map((p) => p.entry));
      back = new Set(P.slice(j, k).map((p) => p.exit));
      break;
    }
    for (const w of rec.ways) {
      const out = 'leg' in w && ((w.leg !== null && seq && seq.has(w.leg)) || (w.leg === null && !seq));
      const inn = 'from' in w && back && back.has(w.from);
      if (out || inn) {
        if (w.none) return null;
        const r = { ...rec };
        for (const [k, v] of Object.entries(w)) if (k !== 'leg' && k !== 'from') r[k] = v;
        return r;
      }
    }
    return rec;
  }

  // the side the route turns to at a head ('left' | 'right' | 'straight'), for a leg the build names no way for:
  // tools/city_placement.py go_dir's rule, from 5 m before the conflict (`cross`) to 30 m past it. A conflict on the
  // record's own leg is not on this route (null): then over GO_LOOK m from the stop line at s, which names 639 of 665
  // timetabled passes as the build does (from the first fork 636)
  goDir(s, cross = null) {
    const { graph, length } = this.route;
    const p = (x) => { const q = this.route.placeAt(Math.max(0, Math.min(length, x))); return graph.pointAlong(q.edge, 0, q.off); };
    const [a, b, c, d] = (cross === null ? [s - 5, s, s + GO_LOOK - 8, s + GO_LOOK] : [cross - 10, cross, cross + 22, cross + 38]).map(p);
    const hx = b[0] - a[0], hy = b[1] - a[1], kx = d[0] - c[0], ky = d[1] - c[1];
    const turn = Math.atan2(hx * ky - hy * kx, hx * kx + hy * ky);
    return turn > TURN ? 'left' : turn < -TURN ? 'right' : 'straight';
  }

  // The signals the route passes, by their s0, as the line file's `signals`: { id, s0, s (the stop line), cross, edge,
  // farEdge?, demand?, drop?, hang?, head (the stop's timetable id), rule, goDir?, distant? (its distant signal's s or null, #1057),
  // backCross? (the opposite tracks' places [[edge, m], ...], nearest first: read along the back route), key } at the route's s
  // (tools/city_placement_check.py walk_signals: the record the route reads, its stop line passed the record's way).
  // `by` 'line' where the route passes its stop line and not its s0, `leg` 'unlisted' where no way of the record is the
  // route's (its goDir then the route's own turn): signalRecords.
  // `key`: its tram head's id in data/city.heads.json, `{node}@{edge}{+|-}` (tools/city_heads.py), by which its junction
  // knows it (data/city.junctions.json, src/lineJunctions.js).
  signals(list) {
    const out = [];
    for (const { s0, at, r, near, rec, by, listed } of this.signalRecords(list)) {
      // (named by the record's own stop line, as tools/city_heads.py names its head: a way whose stop line stands on
      // another edge gave a name no junction knew, and its trams no signal, five heads, 944 trips a day, #1607)
      const d = { id: r.id, s0, s: at, cross: this.sEither(r.cross, near), edge: this.sEither(r.edge, near), rule: r.rule,
        key: `${String(rec.id).split('/').pop()}@${rec.at[0]}${rec.dir > 0 ? '+' : '-'}` };
      if (r.farEdge) d.farEdge = this.sEither(r.farEdge, near);
      for (const k of ['demand', 'drop', 'hang', 'head', 'goDir', 'backCross', 'approach']) if (r[k] !== undefined) d[k] = r[k];
      if (by === 'line') d.by = by;
      if (!listed) { d.leg = 'unlisted'; if (d.goDir !== undefined) d.goDir = this.goDir(at, d.cross); }
      if (r.goDir !== undefined) d.distant = r.distant && at - DISTANT_BACK >= DISTANT_FIRST ? at - DISTANT_BACK : null;
      out.push(d);
    }
    return out.sort((a, b) => a.s0 - b.s0);
  }

  // [{ s0, at, r, near, rec, by, listed }]: the records the route reads (r: with the way it takes; rec: as the build wrote
  // it), their s0 and stop line at its s, at each pass (`multi`; near: the pass's s0, null without `multi`).
  // A head stands for every tram that passes its stop line its way (the maintainer, 2026-12-24, #1607): its s0, OSM's
  // signal or the conflict it was placed for, lies past the fork on one leg of a head moved before it, and read by the s0
  // alone a route by another leg passed the head with no signal and no call (Smíchovské nádraží's loop; 19 heads on the
  // timetable's own movements, 5,700 trips a day). So a pass of the stop line that no s0 gave is the head's too (`by`
  // 'line'), with the way its leg has in `ways`; `none` there is still none, and a leg in no way (`listed` false: line
  // 11's at 1304975701@1070+ is the timetable's one) reads the record as it is.
  // An s0 speaks for the pass of the line within LINE_NEAR m, where it gave the head or said there is none: one passed
  // without the line, on a lap by another track, claimed the next lap's pass 268 m on, and that lap had no head
  // (8461434480@646+ on a run's trips, the review of PR #1613).
  // `lines` [[edge, m, dir], ...]: its stop lines on the other tracks that join at the fork it stands before (Vinice,
  // tools/city_placement.py one_head): the same head, named by its own.
  signalRecords(list) {
    const out = [], key = (s) => Math.round(s * 10);
    for (const rec of list) {
      const seen = new Set(), decided = new Set(); // (stop lines given; passes of the head's lines an s0 decided)
      const own = this.passes(rec.at[0], rec.at[1], rec.dir);
      if (rec.lines) { for (const [e, m, d] of rec.lines) own.push(...this.passes(e, m, d)); own.sort((a, b) => a - b); }
      const near1 = (s0) => { // (the pass of its lines s0 speaks for, or null)
        const s = own.length ? own.reduce((a, b) => (Math.abs(b - s0) < Math.abs(a - s0) ? b : a)) : null;
        return s !== null && Math.abs(s - s0) <= LINE_NEAR ? s : null;
      };
      // whether the pass at s0 is decided: its head given, or none by the build's word
      const give = (s0, by) => {
        const near = this.multi ? s0 : null, r = this.resolve(rec, near, by === 'line' ? this.placeOf(s0) : undefined);
        if (!r || (by === 'line' && r.drop)) return true;
        let at = this.sEither(r.at, near);
        if (at === null || Math.abs(at - s0) > LINE_NEAR || this.sOf(r.at[0], r.at[1], r.dir, near) === null) {
          // (its way's own stop line is not on this pass, or it comes by another of its lines: the head's here)
          at = by === 'line' ? s0 : rec.lines ? near1(s0) : null;
          if (at === null) return false;
        }
        if (seen.has(key(at))) return true; // (a pass the other way near one read already finds the same stop line)
        seen.add(key(at));
        out.push({ s0, at, r, near, rec, by, listed: by !== 'line' || r !== rec });
        return true;
      };
      for (const [s0] of this._anchors(rec.s0)) {
        const s = near1(s0);
        if (give(s0, 's0') && s !== null) decided.add(key(s));
      }
      for (const s of own) {
        if (!decided.has(key(s))) give(s, 'line');
        if (!this.multi) break; // (the first pass alone, as the s0's)
      }
    }
    return out.sort((a, b) => a.s0 - b.s0);
  }

  // the place [edge, m] at the route's s
  placeOf(s) { const p = this.route.placeAt(s); return p && [p.edge, p.off]; }

  // The stops whose stop point the route passes their way, by s, as the line file's `stops` (their `s` the stop point):
  // { id, name, s, sign?, signSrc?, signOff?, p0?, p1?, side, off, request, vienna }, and its platform as the build
  // measured it along its own track (tools/stop_platform.py, #1058; data built before it: none of these): inner, outer,
  // surveyed, standIn, shelterOuter, band (m right of the track), strip [s0, s1, inner, outer] (the strip
  // the page draws), post [s, off] (its sign's pole), shelter [s, off, model] (a rule's shelter); a pole or a strip off the
  // route (a terminus's sign past its end) is left out.
  stops(list) {
    const out = [];
    for (const st of list) for (const [s, near] of this._anchors(st.point, st.dir)) {
      const d = { id: st.id, name: st.name, s, side: st.side, off: st.off, request: !!st.request, vienna: st.vienna ?? null };
      if (near !== null) d.pass = true; // (a later pass of a stop met before: src/cityDrive.js draws its sign once)
      if (st.sign) { d.sign = this.sEither(st.sign, near); d.signSrc = st.signSrc; if (st.signOff !== undefined) d.signOff = st.signOff; }
      if (st.p0) d.p0 = this.sEither(st.p0, near);
      if (st.p1) d.p1 = this.sEither(st.p1, near);
      if (st.band) {
        const at = (q) => this.sOf(q[0], q[1], st.dir, near) ?? this.sEither(q, near);
        for (const k of THINGS) if (st[k] !== undefined) d[k] = st[k];
        const ps = st.post && at(st.post[0]), sh = st.shelter && at(st.shelter[0]);
        if (ps != null) d.post = [ps, st.post[1]];
        // (a shelter behind the route's first metre, at a stop the route begins at: SHELTER_BACK m before the stop point,
        // where the route's start holds it, as the page's own rule stood it)
        if (st.shelter) d.shelter = [sh ?? s - SHELTER_BACK, st.shelter[1], st.shelter[2]];
        const a = st.strip && at(st.strip[0]), b = st.strip && at(st.strip[1]);
        if (a != null && b != null) d.strip = [Math.min(a, b), Math.max(a, b), st.strip[2], st.strip[3]];
      }
      out.push(d);
    }
    return out.sort((a, b) => a.s - b.s);
  }

  // The overhead line's spans the route passes (data/city.placement.json `supports`, tools/catenary.py, #1145): each
  // support's span on an edge the route takes, at the route's s, its side by the route's way (+1 left): [{ s, side, wall,
  // lat, x, y }]. A route that takes an edge twice passes its spans twice, at each s.
  supports(list) {
    const out = [];
    for (const [x, y, wall, spans] of list || []) {
      for (const [e, m, side, lat] of spans) {
        for (const d of [1, -1]) {
          const s = this.sOf(e, m, d);
          if (s !== null) out.push({ s: Math.round(s * 100) / 100, side: side * d, wall: !!wall, lat, x, y });
        }
      }
    }
    return out.sort((a, b) => a.s - b.s);
  }

  // The facing switches the route faces, by s, as the build placed them (tools/city_placement.py walk_switches, #1057):
  // { id, s (the fork), contact, indicator, turn (null, or { side, to: where its indicators stop }), speed?: { number,
  // straight, diverging, plate, call, entry, frog } }, each
  // place at the route's s, null before its start. A record is the route's where the route leaves its fork's node by
  // the record's trunk (src/graphRoute.js facing).
  switches(list) {
    const out = [], P = this.route.pieces;
    for (const rec of list || []) for (const [s, near] of this._anchors(rec.at, rec.dir)) {
      const k = this.pieceAt(rec.at[0], rec.at[1], rec.dir, near);
      if (k < 0 || k === P.length - 1 || P[k].exit !== rec.trunk) continue;
      const r = this.resolve(rec, near);
      if (!r) continue;
      const d = { id: r.id, s, contact: this.sEither(r.contact, near), indicator: this.sEither(r.indicator, near) };
      if (r.turn !== undefined) d.turn = r.turn && { side: r.turn.side, to: this.sEither(r.turn.to, near) };
      if (r.speed) d.speed = { ...r.speed, plate: this.sEither(r.speed.plate, near), call: this.sEither(r.speed.call, near), entry: this.sEither(r.speed.entry, near) };
      out.push(d);
    }
    return out.sort((a, b) => a.s - b.s);
  }

  // The crossings over the track the route meets, either way, as the line file's `crossings`: [s], every place of each
  // on the route, one where several lie within CROSSING_GAP m after the first (tools/placement.py merged_crossings)
  crossings(list) {
    const found = [];
    for (const c of list) for (const q of c.on) for (const [v] of this._anchors(q)) found.push(v);
    found.sort((a, b) => a - b);
    const out = [];
    for (const s of found) if (!out.length || s - out[out.length - 1] >= CROSSING_GAP) out.push(s);
    return out;
  }

  // The roads and footways over the track: [{ way, kind, s, half }] by s
  roads(list) {
    const out = [];
    for (const r of list) for (const [s] of this._anchors(r.on)) out.push({ way: r.way, kind: r.kind, s, half: r.half });
    return out.sort((a, b) => a.s - b.s);
  }
}
