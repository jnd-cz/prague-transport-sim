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
const THINGS = ['inner', 'outer', 'surveyed', 'standIn', 'shelterOuter', 'band'];
const NONE = Object.freeze([]);

export class PlacementAlong {
  // `route`: src/graphRoute.js GraphRoute (its pieces: edge, dir, from, to, s0, s1)
  constructor(route) {
    this.route = route;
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

  // the piece passing (e, m) the way d, or -1
  pieceAt(e, m, d) {
    for (const k of this._pieces(e, d)) {
      const p = this.route.pieces[k];
      if (Math.min(p.from, p.to) - 1e-6 <= m && m <= Math.max(p.from, p.to) + 1e-6) return k;
    }
    return -1;
  }

  // the route's s at the place (e, m) passed the way d, or null (the metres on from the piece's start, as the walks read)
  sOf(e, m, d) {
    const k = this.pieceAt(e, m, d);
    if (k < 0) return null;
    const p = this.route.pieces[k];
    return p.s0 + (p.s1 - p.s0) * Math.abs(m - p.from) / (Math.abs(p.to - p.from) || 1);
  }

  // the route's s at a place either way, or null
  sEither(place) {
    if (!place) return null;
    return this.sOf(place[0], place[1], 1) ?? this.sOf(place[0], place[1], -1);
  }

  // A signal or switch record as this route reads it: the way out (`leg`) or in (`from`) it takes where `ways` lists it,
  // null where that way has none (tools/city_placement_check.py resolve). A signal is looked for by its s0 either way, a
  // switch (`trunk`) by its fork the way it is faced.
  resolve(rec) {
    if (!rec.ways) return rec;
    const [e, m] = rec.s0 ?? rec.at, P = this.route.pieces;
    let seq = null, back = null;
    for (const d of (rec.trunk !== undefined ? [rec.dir, -rec.dir] : [1, -1])) {
      const k = this.pieceAt(e, m, d);
      if (k < 0) continue;
      seq = new Set(P.slice(k + 1, k + 1 + AHEAD).map((p) => p.entry));
      back = new Set(P.slice(Math.max(0, k - AHEAD), k).map((p) => p.exit));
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

  // The signals the route passes, by their s0, as the line file's `signals`: { id, s0, s (the stop line), cross, edge,
  // farEdge?, demand?, drop?, hang?, head (the stop's timetable id), rule, goDir?, distant? (its distant signal's s or null, #1057),
  // backCross? (the opposite tracks' places [[edge, m], ...], nearest first: read along the back route), key } at the route's s
  // (tools/city_placement_check.py walk_signals: the record the route reads, its stop line passed the record's way).
  // `key`: its tram head's id in data/city.heads.json, `{node}@{edge}{+|-}` (tools/city_heads.py), by which its junction
  // knows it (data/city.junctions.json, src/lineJunctions.js).
  signals(list) {
    const out = [];
    for (const { s0, at, r } of this.signalRecords(list)) {
      const d = { id: r.id, s0, s: at, cross: this.sEither(r.cross), edge: this.sEither(r.edge), rule: r.rule,
        key: `${String(r.id).split('/').pop()}@${r.at[0]}${r.dir > 0 ? '+' : '-'}` };
      if (r.farEdge) d.farEdge = this.sEither(r.farEdge);
      for (const k of ['demand', 'drop', 'hang', 'head', 'goDir', 'backCross', 'approach']) if (r[k] !== undefined) d[k] = r[k];
      if (r.goDir !== undefined) d.distant = r.distant && at - DISTANT_BACK >= DISTANT_FIRST ? at - DISTANT_BACK : null;
      out.push(d);
    }
    return out.sort((a, b) => a.s0 - b.s0);
  }

  // [{ s0, at, r }]: the records the route reads (r: with the way it takes), their s0 and stop line at its s
  signalRecords(list) {
    const out = [];
    for (const rec of list) {
      const s0 = this.sEither(rec.s0);
      if (s0 === null) continue;
      const r = this.resolve(rec);
      if (!r) continue;
      const at = this.sEither(r.at);
      if (at === null || this.sOf(r.at[0], r.at[1], r.dir) === null) continue;
      out.push({ s0, at, r });
    }
    return out.sort((a, b) => a.s0 - b.s0);
  }

  // The stops whose stop point the route passes their way, by s, as the line file's `stops` (their `s` the stop point):
  // { id, name, s, sign?, signSrc?, signOff?, p0?, p1?, side, off, request, vienna }, and its platform as the build
  // measured it along its own track (tools/stop_platform.py, #1058; data built before it: none of these): inner, outer,
  // surveyed, standIn, shelterOuter, band (m right of the track), strip [s0, s1, inner, outer] (the strip
  // the page draws), post [s, off] (its sign's pole), shelter [s, off, model] (a rule's shelter); a pole or a strip off the
  // route (a terminus's sign past its end) is left out.
  stops(list) {
    const out = [];
    for (const st of list) {
      const s = st.point && this.sOf(st.point[0], st.point[1], st.dir);
      if (s === null || s === undefined) continue;
      const d = { id: st.id, name: st.name, s, side: st.side, off: st.off, request: !!st.request, vienna: st.vienna ?? null };
      if (st.sign) { d.sign = this.sEither(st.sign); d.signSrc = st.signSrc; if (st.signOff !== undefined) d.signOff = st.signOff; }
      if (st.p0) d.p0 = this.sEither(st.p0);
      if (st.p1) d.p1 = this.sEither(st.p1);
      if (st.band) {
        const at = (q) => this.sOf(q[0], q[1], st.dir) ?? this.sEither(q);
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
    for (const rec of list || []) {
      const k = this.pieceAt(rec.at[0], rec.at[1], rec.dir);
      if (k < 0 || k === P.length - 1 || P[k].exit !== rec.trunk) continue;
      const r = this.resolve(rec);
      if (!r) continue;
      const d = { id: r.id, s: this.sOf(rec.at[0], rec.at[1], rec.dir), contact: this.sEither(r.contact), indicator: this.sEither(r.indicator) };
      if (r.turn !== undefined) d.turn = r.turn && { side: r.turn.side, to: this.sEither(r.turn.to) };
      if (r.speed) d.speed = { ...r.speed, plate: this.sEither(r.speed.plate), call: this.sEither(r.speed.call), entry: this.sEither(r.speed.entry) };
      out.push(d);
    }
    return out.sort((a, b) => a.s - b.s);
  }

  // The crossings over the track the route meets, either way, as the line file's `crossings`: [s], every place of each
  // on the route, one where several lie within CROSSING_GAP m after the first (tools/placement.py merged_crossings)
  crossings(list) {
    const found = [];
    for (const c of list) for (const q of c.on) { const v = this.sEither(q); if (v !== null) found.push(v); }
    found.sort((a, b) => a - b);
    const out = [];
    for (const s of found) if (!out.length || s - out[out.length - 1] >= CROSSING_GAP) out.push(s);
    return out;
  }

  // The roads and footways over the track: [{ way, kind, s, half }] by s
  roads(list) {
    const out = [];
    for (const r of list) {
      const s = this.sEither(r.on);
      if (s !== null) out.push({ way: r.way, kind: r.kind, s, half: r.half });
    }
    return out.sort((a, b) => a.s - b.s);
  }
}
