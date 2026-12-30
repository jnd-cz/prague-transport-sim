// SPDX-License-Identifier: AGPL-3.0-or-later
// The walkers' footways from the tiles' `network` layer (#1192, step 6 of #1140; docs/decisions/2026-12-10-city-traffic.md
// §3, §4): the footway graph's runs of each held tile (src/tileNetwork.js readNetwork; tools/tile_network.py) as walks
// the traffic's walkers walk (src/traffic.js _updateWalkers), joined where the graph joins them, with the tile's doors and
// crossings. The tiles' objects (src/tileObjects.js) hand each tile's layer in as it is read and take it out as the tile
// is dropped; a walk of a dropped tile is `gone` and its walkers leave.
//
// A walk is one run: an edge's points lying in one tile with the point before and after, so the runs of one edge in two
// tiles overlap by a segment. Its links (walk.links [at its start, at its end], each [{ walk, s }]), as the line's network
// had them (tools/network.py link_walks):
// - where the graph's edges meet: an end on a point (the footway build's mm) where other runs end, to each of them;
// - along one edge across a tile's edge: a run's end on a point of the same edge's run in the neighbour tile, to that run
//   at that point (the walker goes on along it).
// Every list is kept in one order (edge, first point, s, tile), whichever tile came first, so that a seeded run draws alike.
//
// A walk's place across: `offAt(s, side)` m right of its line. A street's sidewalk (the layer's `sides`, cm left and
// right of the street's line per station, every `step` m from the edge's `a`): on the walker's side (its `side`'s
// sign), the other where that side has none; a footway of its own, the walker's `side` (±0.6 m) as before.
// A walk's `on` is its footway edge's (the layer's, #1189; null in a layer written before it): 0 a way of its own, 1 a
// sidewalk tagged on the street, 2 the street's carriageway, 3 the survey's sidewalk along it; `street` on 1 or 3 (a
// sidewalk on the street's line: its sides the survey's or the layer's stand-in, its `stand`).
// What a walk carries for the rules (src/traffic.js): `cross` where its end is a crossing's place (the layer's
// crossings: kind road / tram / level, control, the walkers' groups and button, the lanes it crosses and its `kerb`: how
// far from its place a walker steps into the street); `plat` on a platform's outline (the
// layer's accesses at distance 0); `under` where no station has a height (on a bridge or in a tunnel: walked unseen, as
// the line's underpasses, until the layer says which).
import { Path } from './traffic.js';

const CELL = 60;          // m: the spawning index's cells (src/traffic.js's `cell`)
const EVERY = 20;         // m between a walk's entries in the index
const SIDE_IN = 0.3;      // m: a walker on a sidewalk keeps within this of the sidewalk's line, by its `side`
const NODE = 0.006;       // m: a crossing's place (cm) is its footway node's (mm) within this
const KERB_LANE = 3.2, KERB_EDGE = 0.8; // m: a lane's width, and the room from the outer lane's edge to the kerb
const TRK_NEAR = 1.5;     // m: a walk whose line passes this near a crossing over the tracks is on it

const key = (x, y) => `${Math.round(x * 1000)},${Math.round(y * 1000)}`;
// Two runs can both start at point 0. Break ties in the feed's tile order even after a return
// to the same terminus, when one of the tiles may have stayed loaded (#1188, line 9).
const order = (a, b, ds = 0) => a.edge - b.edge || a.p0 - b.p0 || ds || (a.tile < b.tile ? -1 : a.tile > b.tile ? 1 : 0);

export class Footways {
  // `layer`: data/tiles.json's layers.network (its `step`, its kinds and controls)
  constructor(layer) {
    this.step = layer.step;
    this.kinds = layer.kinds || ['road', 'tram', 'level'];
    this.controls = layer.controls || ['signals', 'zebra', 'none', 'unknown'];
    this.byTile = new Map();  // tile key -> { walks, doors }
    this.byEdge = new Map();  // edge -> its walks
    this.ends = new Map();    // point key -> [[walk, 0 | 1]] the walks ending there
    this.index = new Map();   // "i,j" -> [[walk, s]] by order
    this.doorIdx = new Map(); // "i,j" (50 m) -> doors
    this.groups = new Map();  // a walkers' group id -> [crossing] (the traffic binds them to their controllers)
    this.crossAt = new Map(); // a crossing's place "x,y" (cm) -> the crossings held there
    this.trkAt = new Map();   // "i,j" (CELL) -> the crossings over the tracks held there (a walk over one mid-way: _crossOf)
    this.version = 0;         // (one more at every tile set: the traffic's counts read it)
    this.counts = { tiles: 0, walks: 0, links: 0, doors: 0, crossings: 0, crossWalks: 0, plat: 0, under: 0, sides: 0 };
  }

  // a tile's layer (src/tileNetwork.js readNetwork), or null: the tile was dropped
  set(tileKey, net) {
    this._drop(tileKey);
    this.version++;
    if (!net) return;
    const walks = [], step = this.step;
    for (const r of net.runs) {
      const n = r.points.length / 2, pts = new Array(n);
      for (let i = 0; i < n; i++) pts[i] = [r.points[2 * i], r.points[2 * i + 1]];
      const path = new Path(pts);
      if (path.length < 0.05) continue;
      // (the first point's m along its edge: its first station's, and half a station on where the run does not begin at
      // the edge's `a`: the layer gives the station at or before it)
      const at0 = r.p0 === 0 ? 0 : r.k0 * step + step / 2;
      const w = { path, edge: r.edge, p0: r.p0, k0: r.k0, at0, tile: tileKey, off: 0, links: [[], []], doors: [], hf: null,
        sides: r.sides, gone: false, on: r.on ?? null, street: r.on === 1 || r.on === 3 };
      if (r.sides) {
        w.sideL = filled(r.sides, 0); w.sideR = filled(r.sides, 1);
        if (w.sideL || w.sideR) { w.offAt = (s, side) => this._sideOff(w, s, side); w.rightAt = (s, out) => rightAt(w.path, s, vertexNormals(w), out); }
      }
      if (r.z.length && r.z.every((z) => z !== z)) { w.under = true; this.counts.under++; }
      // (its own height m along it, NaN where the layer has none: the ground's, but on a deck it runs over, #449. Not a
      // street's sidewalk: its heights are the street's line's, up to 13 m beside the walker)
      else if (r.z.length && !w.street) w.zAt = (s) => this._layerZ(w, r.z, s);
      walks.push(w);
    }
    walks.sort(order);
    for (const w of walks) this._add(w);
    const doors = [];
    for (const [edge, , x, y, ix, iy, metro] of net.doors) {
      const w = (this.byEdge.get(edge) || []).find((o) => o.tile === tileKey);
      if (!w) continue;
      const door = { walk: w, s: nearS(w.path, x / 100, y / 100), x: x / 100, y: y / 100, ix: ix / 100, iy: iy / 100 };
      if (metro) door.metro = true;
      w.doors.push(door);
      doors.push(door);
      const k = `${Math.floor(door.x / 50)},${Math.floor(door.y / 50)}`;
      if (!this.doorIdx.has(k)) this.doorIdx.set(k, []);
      // (a metro entrance stands for many doors, as on the line's network: src/traffic.js METRO_DOORS; a cell's doors in
      // one order whichever of two tiles came first)
      for (let m = metro ? 8 : 1; m > 0; m--) insert(this.doorIdx.get(k), door, (u, v) => order(u.walk, v.walk, u.s - v.s));
    }
    for (const w of walks) w.doors.sort((a, b) => a.s - b.s);
    // the crossings: on the walks ending at the crossing's place
    const crossings = [];
    for (const X of net.crossings) {
      const [id, kind, control, x, y, , , , , , gi, button, lanes] = X;
      const rec = { id, kind: this.kinds[kind], control: this.controls[control], x: x / 100, y: y / 100,
        groups: (gi || []).map((g) => net.groups[g]), button: !!button, lanes: lanes || [] };
      // (its kerb: m from its place, the street's line, to where a walker steps off the kerb: half the lanes it crosses
      // and the edge's room, KERB_LANE and KERB_EDGE; two lanes where the layer names none)
      rec.kerb = (Math.max(2, rec.lanes.length) * KERB_LANE) / 2 + KERB_EDGE;
      rec.trk = rec.kind !== 'road';
      const k = `${x},${y}`;
      if (!this.crossAt.has(k)) this.crossAt.set(k, []);
      this.crossAt.get(k).push(rec);
      if (rec.trk) { const c = cellOf(rec.x, rec.y); if (!this.trkAt.has(c)) this.trkAt.set(c, []); this.trkAt.get(c).push(rec); }
      // (its place in cm, the walks' ends in mm: the ends within NODE of it, a tile's or its neighbour's; over the tracks,
      // the walks passing it too)
      for (const w of this._walksAt(rec)) { this._crossOf(w); this.counts.crossWalks++; }
      for (const g of rec.groups) { if (!this.groups.has(g)) this.groups.set(g, []); this.groups.get(g).push(rec); }
      crossings.push(rec);
    }
    // on a platform: a walk of an edge the platform's outline holds (its access at distance 0); every access kept, the
    // ways onto the platforms for a run's stops (#1203: src/stopAccess.js)
    const accesses = [];
    for (const [platform, , edge, mm, d] of net.accesses || []) {
      accesses.push({ platform, edge, m: mm / 1000, d: d / 100, tile: tileKey });
      if (d !== 0) continue;
      for (const w of this.byEdge.get(edge) || []) if (w.tile === tileKey && !w.plat) { w.plat = true; this.counts.plat++; }
    }
    this.byTile.set(tileKey, { walks, doors, crossings, accesses });
    this.counts.tiles++;
    this.counts.walks += walks.length;
    this.counts.doors += doors.length;
    this.counts.crossings += crossings.length;
    this.counts.sides += walks.filter((w) => w.sides).length;
  }

  // the walks of a cell's index ([walk, s]), for the traffic's spawning and counts
  cellAt(i, j) { return this.index.get(`${i},${j}`); }

  // (#1203) the platforms' accesses held, where a walk of their edge holding them is held too: { platform (data/
  // city.platforms.json's index), edge, m (along it), d (m from the platform's outline), tile, walk, s (on the walk), x, y }.
  // A run starts at its first point's edge vertex, its m along the edge `at0` within half a station (src/footways.js set):
  // the access's place on it within that
  accesses() {
    const out = [];
    for (const T of this.byTile.values()) {
      for (const a of T.accesses || []) {
        let walk = null;
        for (const w of this.byEdge.get(a.edge) || []) {
          const s = a.m - w.at0;
          if (s < -0.5 || s > w.path.length + 0.5) continue;
          if (!walk || w.tile === a.tile) walk = w;
        }
        if (!walk || walk.under) continue;
        const s = Math.max(0, Math.min(walk.path.length, a.m - walk.at0)), q = walk.path.at(s);
        out.push({ ...a, walk, s, x: q.x, y: q.y });
      }
    }
    return out;
  }

  // the walks a crossing is on: those ending at its place, and over the tracks those passing within TRK_NEAR of it
  _walksAt(rec) {
    const out = new Set(this._endsNear(rec.x, rec.y).map(([w]) => w));
    if (rec.trk) {
      const i0 = Math.floor(rec.x / CELL), j0 = Math.floor(rec.y / CELL);
      for (let i = i0 - 1; i <= i0 + 1; i++) for (let j = j0 - 1; j <= j0 + 1; j++) {
        for (const [w] of this.index.get(`${i},${j}`) || []) if (!out.has(w) && distTo(w.path, rec.x, rec.y) <= TRK_NEAR) out.add(w);
      }
    }
    return out;
  }

  // A walk's crossing: of those held at either of its ends (within NODE), and of those over the tracks its line passes
  // within TRK_NEAR of (a level crossing's place is its road's node, which a walk along the road passes mid-way: line 9
  // at (524, -384), its walkers turned back before the rails both ways and left, 1-3 a run), one over the tracks first,
  // then the lowest id, whichever tile brought it first (null: none)
  _crossOf(w) {
    let best = null;
    const take = (rec) => { if (!best || (rec.trk && !best.trk) || (rec.trk === best.trk && rec.id < best.id)) best = rec; };
    const cells = new Set(w.path.p.map(([x, y]) => cellOf(x, y)));
    for (let s = 0; s < w.path.length; s += EVERY) { const q = w.path.at(s); cells.add(cellOf(q.x, q.y)); }
    for (const c of cells) for (const rec of this.trkAt.get(c) || []) if (distTo(w.path, rec.x, rec.y) <= TRK_NEAR) take(rec);
    for (const p of [w.path.p[0], w.path.p[w.path.p.length - 1]]) {
      const X = Math.round(p[0] * 100), Y = Math.round(p[1] * 100);
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const rec of this.crossAt.get(`${X + i},${Y + j}`) || []) {
        if (Math.abs(rec.x - p[0]) > NODE || Math.abs(rec.y - p[1]) > NODE) continue;
        take(rec);
      }
    }
    w.cross = best;
  }

  // the walks' ends within NODE of (x, y): [[walk, 0 | 1]]
  _endsNear(x, y) {
    const out = [], X = Math.round(x * 1000), Y = Math.round(y * 1000), r = NODE * 1000;
    for (let i = -r; i <= r; i++) for (let j = -r; j <= r; j++) for (const e of this.ends.get(`${X + i},${Y + j}`) || []) out.push(e);
    return out;
  }

  // (a walk in: its index entries, its ends, its links to the walks held)
  _add(w) {
    const n = w.path.p.length, a = w.path.p[0], b = w.path.p[n - 1];
    for (let s = 0; s < w.path.length; s += EVERY) {
      const p = w.path.at(s), k = `${Math.floor(p.x / CELL)},${Math.floor(p.y / CELL)}`;
      if (!this.index.has(k)) this.index.set(k, []);
      insert(this.index.get(k), [w, s], (u, v) => order(u[0], v[0], u[1] - v[1]));
    }
    // where the graph's edges meet (an end of an edge: its point is another run's end)
    for (const [end, p] of [[0, a], [1, b]]) {
      const k = key(p[0], p[1]);
      for (const [o, oe] of this.ends.get(k) || []) {
        if (o.edge === w.edge && o.tile !== w.tile) continue; // (one edge's runs in two tiles: joined along it, below)
        this._link(w, end, o, oe ? o.path.length : 0);
        this._link(o, oe, w, end ? w.path.length : 0);
      }
      if (!this.ends.has(k)) this.ends.set(k, []);
      this.ends.get(k).push([w, end]);
    }
    this._crossOf(w); // (a crossing a neighbour tile brought, at its end)
    // along one edge across a tile's edge: the runs overlap by a segment
    const same = this.byEdge.get(w.edge) || [];
    for (const o of same) {
      const lo = Math.max(w.p0, o.p0), hi = Math.min(w.p0 + n, o.p0 + o.path.p.length) - 1;
      if (hi < lo) continue;
      // (w's end on a point inside o: on along o from there; and o's on a point inside w)
      if (w.p0 + n - 1 < o.p0 + o.path.p.length - 1 && w.p0 + n - 1 >= o.p0) this._link(w, 1, o, o.path.s[w.p0 + n - 1 - o.p0]);
      if (w.p0 > o.p0 && w.p0 <= o.p0 + o.path.p.length - 1) this._link(w, 0, o, o.path.s[w.p0 - o.p0]);
      if (o.p0 + o.path.p.length - 1 < w.p0 + n - 1 && o.p0 + o.path.p.length - 1 >= w.p0) this._link(o, 1, w, w.path.s[o.p0 + o.path.p.length - 1 - w.p0]);
      if (o.p0 > w.p0 && o.p0 <= w.p0 + n - 1) this._link(o, 0, w, w.path.s[o.p0 - w.p0]);
    }
    same.push(w);
    same.sort(order);
    this.byEdge.set(w.edge, same);
  }

  _link(w, end, o, s) {
    insert(w.links[end], { walk: o, s }, (u, v) => order(u.walk, v.walk, u.s - v.s));
    this.counts.links++;
  }

  // (a tile out: its walks gone, the links to them, their index entries, ends and doors)
  _drop(tileKey) {
    const T = this.byTile.get(tileKey);
    if (!T) return;
    this.byTile.delete(tileKey);
    const gone = new Set(T.walks);
    for (const w of T.walks) {
      w.gone = true;
      const same = (this.byEdge.get(w.edge) || []).filter((o) => o !== w);
      // A shorter run sharing one end with a longer one links into it at the other end, with no
      // link back. Check the edge's other runs too, or a later drive can pick a gone walk (#1188).
      const neighbours = new Set(same);
      for (const list of w.links) for (const { walk } of list) neighbours.add(walk);
      for (const o of neighbours) if (!gone.has(o)) for (let e = 0; e < 2; e++) o.links[e] = o.links[e].filter((x) => x.walk !== w);
      if (same.length) this.byEdge.set(w.edge, same); else this.byEdge.delete(w.edge);
      for (const p of [w.path.p[0], w.path.p[w.path.p.length - 1]]) {
        const k = key(p[0], p[1]), list = (this.ends.get(k) || []).filter(([o]) => o !== w);
        if (list.length) this.ends.set(k, list); else this.ends.delete(k);
      }
      for (let s = 0; s < w.path.length; s += EVERY) {
        const p = w.path.at(s), k = `${Math.floor(p.x / CELL)},${Math.floor(p.y / CELL)}`, list = (this.index.get(k) || []).filter(([o]) => o !== w);
        if (list.length) this.index.set(k, list); else this.index.delete(k);
      }
    }
    // (the links into the dropped walks from walks of this same tile are gone with them; from the others, above)
    for (const d of T.doors) {
      const k = `${Math.floor(d.x / 50)},${Math.floor(d.y / 50)}`, list = (this.doorIdx.get(k) || []).filter((o) => o !== d);
      if (list.length) this.doorIdx.set(k, list); else this.doorIdx.delete(k);
    }
    for (const X of T.crossings) {
      for (const g of X.groups) {
        const list = (this.groups.get(g) || []).filter((o) => o !== X);
        if (list.length) this.groups.set(g, list); else this.groups.delete(g);
      }
      const k = `${Math.round(X.x * 100)},${Math.round(X.y * 100)}`, list = (this.crossAt.get(k) || []).filter((o) => o !== X);
      if (list.length) this.crossAt.set(k, list); else this.crossAt.delete(k);
      if (X.trk) {
        const c = cellOf(X.x, X.y), l2 = (this.trkAt.get(c) || []).filter((o) => o !== X);
        if (l2.length) this.trkAt.set(c, l2); else this.trkAt.delete(c);
      }
      for (const w of this._walksAt(X)) if (w.cross === X) this._crossOf(w); // (a neighbour's walk keeps another, if any)
    }
  }

  // m right of a sidewalk's line at s along walk w for a walker of `side` (its sign: right +, left -): the layer's offset
  // on that side between the stations there, on the other side where the walk has none on its own the whole way; the
  // walker's own SIDE_IN within it. One side the whole walk (a station with none on it takes its nearest one's): a
  // walker switched to the other side where one station had none, a jump of twice the street's half width (line 9 at
  // High: 12,433 walkers' jumps of 19-22 m in 0.2 s against none on the line's walks)
  _sideOff(w, s, side) {
    const right = side >= 0 ? !!w.sideR : !w.sideL, A = right ? w.sideR : w.sideL, n = A.length;
    const u = Math.max(0, Math.min(n - 1, (w.at0 + s) / this.step - w.k0)), k = Math.min(n - 2, Math.floor(u)), t = u - Math.max(0, k);
    const v = n > 1 ? A[Math.max(0, k)] * (1 - t) + A[Math.max(0, k) + 1] * t : A[0];
    const jit = Math.max(-SIDE_IN, Math.min(SIDE_IN, Math.abs(side) - 0.3));
    return right ? v / 100 + jit : -v / 100 - jit;
  }

  // (a run's own height at s of its walk, between its stations' Z)
  _layerZ(w, Z, s) {
    const n = Z.length, u = Math.max(0, Math.min(n - 1, (w.at0 + s) / this.step - w.k0)), k = Math.max(0, Math.min(n - 2, Math.floor(u)));
    return n > 1 ? Z[k] + (Z[k + 1] - Z[k]) * (u - k) : Z[0];
  }
}

// The unit vector right of a polyline at s, turning evenly along each segment from its start's vertex normal to its end's
// (a vertex's: the mean of its two segments', as tools/city_lanes.py moves a lane): a sidewalk 2-13 m off the street's
// line moved square to each segment jumped by the offset times the turn at a vertex (line 9 at High: 34 walkers' jumps
// in 240 s at the corners of two streets, #1192). Into `out` [x, y].
function rightAt(path, s, N, out) {
  const S = path.s;
  s = Math.max(0, Math.min(path.length, s));
  let lo = 0, hi = S.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (S[m] <= s) lo = m; else hi = m; }
  const t = S[hi] > S[lo] ? (s - S[lo]) / (S[hi] - S[lo]) : 0;
  const x = N[2 * lo] * (1 - t) + N[2 * hi] * t, y = N[2 * lo + 1] * (1 - t) + N[2 * hi + 1] * t, l = Math.hypot(x, y) || 1;
  out[0] = x / l; out[1] = y / l;
  return out;
}

// (a walk's vertex normals, right of its line, made the first time: [x, y] a vertex)
function vertexNormals(w) {
  if (w.normals) return w.normals;
  const P = w.path.p, n = P.length, seg = [];
  for (let i = 0; i < n - 1; i++) {
    const dx = P[i + 1][0] - P[i][0], dy = P[i + 1][1] - P[i][1], l = Math.hypot(dx, dy) || 1;
    seg.push([dy / l, -dx / l]);
  }
  const N = new Float64Array(2 * n);
  for (let i = 0; i < n; i++) {
    const a = seg[Math.max(0, i - 1)] || [0, 0], b = seg[Math.min(n - 2, i)] || a, x = a[0] + b[0], y = a[1] + b[1], l = Math.hypot(x, y) || 1;
    N[2 * i] = x / l; N[2 * i + 1] = y / l;
  }
  return (w.normals = N);
}

// a run's sidewalk offsets on one side (the layer's [left, right] pairs a station, cm; 0 none) with each station that has
// none taking its nearest one's, or null where it has none at all
function filled(S, side) {
  const n = S.length / 2, out = new Float64Array(n);
  let any = false;
  for (let k = 0; k < n; k++) { out[k] = S[2 * k + side]; if (out[k]) any = true; }
  if (!any) return null;
  for (let k = 0; k < n; k++) {
    if (out[k]) continue;
    let d = 1;
    while (!(k - d >= 0 && S[2 * (k - d) + side]) && !(k + d < n && S[2 * (k + d) + side])) d++;
    out[k] = k - d >= 0 && S[2 * (k - d) + side] ? S[2 * (k - d) + side] : S[2 * (k + d) + side];
  }
  return out;
}

// (into a sorted list, by `cmp`)
function insert(list, item, cmp) {
  let i = list.length;
  while (i > 0 && cmp(list[i - 1], item) > 0) i--;
  list.splice(i, 0, item);
}

const cellOf = (x, y) => `${Math.floor(x / CELL)},${Math.floor(y / CELL)}`;

// the distance from (x, y) to the polyline `path`
function distTo(path, x, y) {
  const P = path.p;
  let best = Infinity;
  for (let i = 0; i < P.length - 1; i++) {
    const ax = P[i][0], ay = P[i][1], dx = P[i + 1][0] - ax, dy = P[i + 1][1] - ay, l2 = dx * dx + dy * dy || 1e-9;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / l2));
    best = Math.min(best, (ax + dx * t - x) ** 2 + (ay + dy * t - y) ** 2);
  }
  return Math.sqrt(best);
}

// the s of path's point nearest (x, y)
function nearS(path, x, y) {
  const P = path.p;
  let best = Infinity, out = 0;
  for (let i = 0; i < P.length - 1; i++) {
    const ax = P[i][0], ay = P[i][1], dx = P[i + 1][0] - ax, dy = P[i + 1][1] - ay, l2 = dx * dx + dy * dy || 1e-9;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / l2)), q = (ax + dx * t - x) ** 2 + (ay + dy * t - y) ** 2;
    if (q < best) { best = q; out = path.s[i] + t * (path.s[i + 1] - path.s[i]); }
  }
  return out;
}
