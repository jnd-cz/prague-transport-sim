// SPDX-License-Identifier: AGPL-3.0-or-later
// The track beds' surface and the rails' shine (#1407), a prototype behind the address's `?bed=`: without it nothing here
// runs or is fetched. On the city's page and its review mode (src/cityMain.js); docs/decisions/2026-12-23-track-surface.md.
//
//   ?bed=1        the beds' detail and the rails' shine (?bed=0, or no ?bed: the game as it is)
//   ?bed=1,plain  the beds' detail alone (the rails as they were)
//   ?bed=1,brown  every sett in the brown it has today, not in the two greys measured
//
// The bed stays the fused ground's own surface (tools/ground_mesh.py): no strip is laid over it, so nothing overlaps at a
// junction and nothing flickers. Each bed vertex gets its place in its track's frame, (d, s) m across and along the track,
// and its style's layer of one small sheet (assets/track/bed.webp, tools/track_textures.py): the setts lie across the
// rails, a panel's joints cross them, the seals run beside them, in curves too. A layer is a factor on the bed's own colour
// with a mean of 1, so far off, where its mipmaps average it, the bed is its plain colour. The setts are of two kinds: the
// street's, of mixed stones, and worn grey ones where data/city.styles.json has them for a junction or a road crossing
// (`junction`) or by an answer of the maintainer's (`surface`: tools/track_styles.py). A bed in asphalt has no layer: it is
// the road's surface and looks as the road beside it (#1409).
//
// (d, s) are worked out here from the graph's edges as a tile's mesh is made. Were this the game's own, the build would
// write them into the tile's ground file (the decision's "What the build takes over").
import * as THREE from 'three';
import { STYLE_BED_HEX } from './groundDraw.js';
import { weatherize, wetFactor } from './weather.js';
import { STREET_SNOW } from './worldMesh.js';
import { GFX } from './gfx.js';

const asked = (new URLSearchParams(location.search).get('bed') || '').split(',').filter((w) => w && w !== '0');
export const BED_LOOK = asked.length ? { shine: !asked.includes('plain'), brown: asked.includes('brown') } : null;

const HUE = 1.2;           // the widest ln(red / blue) a texel's alpha holds, from -0.6 to 0.6
const ROAD_WET = 0.8;      // the road's darkening in the wet (src/groundDraw.js attachGround's `street`)
const NONE = 255;          // a bed vertex of no style: its colour alone
const ASPHALT = 254;       // the road's surface: its colour alone, as dark in the wet as the road
const CELL = 5;            // m: the grid the tracks' segments are found by; a bed reaches less than this from its track
const AROUND = 2;          // segments each way of the nearest that a place may lie by
const AHEAD = 8;           // m from a node at which an edge's way is read: which edges go on into which
const BESIDE = 4.6;        // m: a track this near a longer run and going its way (the street's other track, a branch) takes its s
const HOLD = 1.05;         // m: this far from its line a longer run's rows go before another track's (its rail and the course beside it)
const SLEW = 0.25;         // the most a run's s may gain or lose on its length (a curve of 20 m: the outer track is 0.16 longer)

// The tracks' frame, one for the whole net, so that rows, joints and stones run on where they do in a street (the maintainer's
// photographs of junctions):
// - s is carried through the nodes: the edges are joined into runs, each edge with the one that goes on straightest (a run
//   that comes back beside itself, out by one track, round a loop and home by the other, is two);
// - a track beside a longer run, or leaving it at a switch, takes that run's s from the point abreast of it, so the two tracks of
//   a street have one course of rows. Where the run beside it changes, the difference (by whole periods, at most half a
//   one) is spread along the track, at most SLEW m a metre;
// - a place within HOLD m of a longer run is that run's, else the nearest track's: at a switch the main track's rows go on
//   to its own course of stones and the branch's begin there.
// near(x, y) says whose a place is, place(edge, segment, x, y) its [d, s] there (d + to the left of the run's direction).
export class TrackFrame {
  // tracks: [{ p: [[x, y], ...], a, b, styles: [[from m, to m, style, why], ...] }] (src/cityTracks.js; a, b: the end nodes)
  constructor(tracks) {
    this.edges = tracks.map((t) => {
      const acc = [0];
      for (let i = 1; i < t.p.length; i++) acc.push(acc[i - 1] + Math.hypot(t.p[i][0] - t.p[i - 1][0], t.p[i][1] - t.p[i - 1][1]));
      return { p: t.p, acc, a: t.a, b: t.b, ph: acc.slice(), dir: 1, run: 0, styles: t.styles || [],
        junctions: (t.styles || []).filter((r) => r[2] === 'setts' && (r[3] === 'junction' || r[3] === 'surface')) };
    });
    this.cells = new Map();
    this.edges.forEach(({ p }, e) => {
      for (let i = 1; i < p.length; i++) {
        const [ax, ay] = p[i - 1], [bx, by] = p[i], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / CELL));
        let last = null;
        for (let k = 0; k <= n; k++) {
          const c = this._cell(ax + (bx - ax) * k / n, ay + (by - ay) * k / n);
          if (c === last) continue;
          last = c;
          if (!this.cells.has(c)) this.cells.set(c, []);
          this.cells.get(c).push(e, i);
        }
      }
    });
    const runs = this._runs();
    runs.forEach((run, r) => { for (const [e] of run) this.edges[e].run = r; });
    runs.forEach((run, r) => this._phase(run, r));
  }
  _cell(x, y) { return Math.floor(x / CELL) * 65536 + Math.floor(y / CELL); }

  // The edges joined into runs, the longest first: [[edge, 1 as drawn or -1], ...]
  _runs() {
    const E = this.edges, ends = new Map(), mate = E.map(() => [null, null]);
    E.forEach((q, e) => [q.a, q.b].forEach((n, k) => { if (n !== undefined) (ends.get(n) || ends.set(n, []).get(n)).push([e, k]); }));
    const way = ([e, k]) => { // (from the node to AHEAD m along the edge: at a switch's tip the two ways are still one)
      const { p, acc } = E[e], l = acc[acc.length - 1];
      let i = k ? acc.length - 1 : 0;
      const o = p[i];
      while (k ? i > 0 && l - acc[i] < AHEAD : i < acc.length - 1 && acc[i] < AHEAD) i += k ? -1 : 1;
      const dx = p[i][0] - o[0], dy = p[i][1] - o[1], h = Math.hypot(dx, dy) || 1;
      return [dx / h, dy / h];
    };
    for (const at of ends.values()) {
      const w = at.map(way), pairs = [];
      for (let i = 0; i < at.length; i++) for (let j = 0; j < i; j++) if (at[i][0] !== at[j][0]) pairs.push([w[i][0] * w[j][0] + w[i][1] * w[j][1], i, j]);
      for (const [c, i, j] of pairs.sort((u, v) => u[0] - v[0])) {
        const [e, k] = at[i], [f, l] = at[j];
        if (c > -0.8 || mate[e][k] || mate[f][l]) continue;
        mate[e][k] = [f, l]; mate[f][l] = [e, k];
      }
    }
    const seen = E.map(() => false), runs = [];
    const walk = (e, k) => { // (out of edge e by its end k)
      const run = [];
      for (let at = [e, k]; at && !seen[at[0]];) {
        seen[at[0]] = true;
        run.push([at[0], at[1] ? 1 : -1]);
        const next = mate[at[0]][at[1]];
        at = next && [next[0], 1 - next[1]];
      }
      return run;
    };
    for (let e = 0; e < E.length; e++) {
      if (seen[e]) continue;
      const run = walk(e, 1), before = mate[e][0];
      if (before && !seen[before[0]]) run.unshift(...walk(before[0], 1 - before[1]).reverse().map(([f, d]) => [f, -d]));
      runs.push(...this._parted(run));
    }
    const long = (run) => run.reduce((l, [e]) => l + E[e].acc[E[e].acc.length - 1], 0);
    return runs.map((run) => [long(run), run]).sort((a, b) => b[0] - a[0]).map((r) => r[1]);
  }

  // A run parted where it comes to lie beside what it has been over
  _parted(run) {
    const out = [[]], over = new Set();
    for (const [e, dir] of run) {
      const { p } = this.edges[e];
      let by = false;
      for (let i = 1; i < p.length && !by; i += 3) {
        const x = (p[i - 1][0] + p[i][0]) / 2, y = (p[i - 1][1] + p[i][1]) / 2;
        this._around(x, y, (f, j, d, t) => { if (d > 2 && d < BESIDE && t > 0 && t < 1 && f !== e && over.has(f) && Math.abs(this._along(e, i, f, j)) > 0.95) by = true; });
      }
      if (by) { out.push([]); over.clear(); }
      out[out.length - 1].push([e, dir]);
      over.add(e);
    }
    return out.filter((r) => r.length);
  }

  // the cosine between two edges' segments, as drawn
  _along(e, i, f, j) {
    const [a, b] = [this.edges[e].p[i - 1], this.edges[e].p[i]], [c, d] = [this.edges[f].p[j - 1], this.edges[f].p[j]];
    return ((b[0] - a[0]) * (d[0] - c[0]) + (b[1] - a[1]) * (d[1] - c[1])) / (Math.hypot(b[0] - a[0], b[1] - a[1]) * Math.hypot(d[0] - c[0], d[1] - c[1]) || 1);
  }

  // The s of a run's points: its own length and a correction to the longer runs beside it
  _phase(run, r) {
    const E = this.edges, at = [];
    let u = 0, with_ = 0;
    for (const [e, dir] of run) {
      const { p, acc } = E[e], n = p.length, l = acc[n - 1];
      for (let k = 0; k < n; k++) {
        const i = dir > 0 ? k : n - 1 - k, a = p[Math.max(0, i - 1)], b = p[Math.min(n - 1, i + 1)], h = dir / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1);
        const q = r && this._beside(p[i][0], p[i][1], (b[0] - a[0]) * h, (b[1] - a[1]) * h, r);
        if (q) with_ += q[1];
        at.push({ e, i, u: u + (dir > 0 ? acc[i] : l - acc[i]), q });
      }
      u += l;
      E[e].dir = dir;
    }
    const way = with_ < 0 ? -1 : 1, fix = at.map(() => null);
    let c = null;
    at.forEach((v, k) => {
      if (!v.q || v.q[1] * way < 0) return;
      const d = v.q[0] - way * v.u;
      if (c === null) c = d;
      else { const P = this._period(v.e, v.i); c = d + P * Math.round((c - d) / P); }
      fix[k] = c;
    });
    // (between two stretches beside a longer run the correction changes evenly, elsewhere it stays)
    let last = -1;
    for (let k = 0; k <= at.length; k++) {
      if (k < at.length && fix[k] === null) continue;
      for (let j = last + 1; j < k; j++) fix[j] = last < 0 ? (k < at.length ? fix[k] : 0) : k < at.length ? fix[last] + (fix[k] - fix[last]) * (at[j].u - at[last].u) / (at[k].u - at[last].u || 1) : fix[last];
      last = k;
    }
    at.forEach((v, k) => {
      if (k) { const m = SLEW * (v.u - at[k - 1].u); fix[k] = Math.max(fix[k - 1] - m, Math.min(fix[k - 1] + m, fix[k])); }
      E[v.e].ph[v.i] = way * v.u + fix[k];
    });
    if (way < 0) for (const [e] of run) E[e].dir = -E[e].dir;
  }

  // a longer run's [s, 1 or -1 by its direction] beside a track's point and going its way (hx, hy), the longest one's: its s where
  // the two beds meet square to the track, so the rows meet there also where the two tracks are not quite parallel
  _beside(x, y, hx, hy, r) {
    let best = null, by = r, off = Infinity;
    this._around(x, y, (e, i, d, t) => {
      const q = this.edges[e];
      if (q.run > by || q.run === r || d > BESIDE || (q.run === by && d >= off)) return;
      const a = q.p[i - 1], b = q.p[i], c = ((b[0] - a[0]) * hx + (b[1] - a[1]) * hy) / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1);
      if (Math.abs(c) < 0.95) return;
      if ((t === 0 || t === 1) && Math.abs((x - a[0] - (b[0] - a[0]) * t) * hx + (y - a[1] - (b[1] - a[1]) * t) * hy) > 0.5) return; // (past its end, not abreast)
      by = q.run; off = d;
      best = [e, i, c * q.dir > 0 ? 1 : -1, (a[0] + (b[0] - a[0]) * t - x) * -hy + (a[1] + (b[1] - a[1]) * t - y) * hx > 0 ? 1 : -1];
    });
    if (!best) return null;
    const m = best[3] * Math.min(off / 2, Math.max(0, off - HOLD));
    return [this._at(best[0], best[1], x - hy * m, y + hx * m)[2], best[2]];
  }

  _period(e, i) {
    const s = this.edges[e].acc[i], r = this.edges[e].styles.find((q) => s >= q[0] && s <= q[1]);
    return r && r[2] === 'panels' ? 6 : 4; // (tools/track_textures.py LAYERS `along`: test_track_textures holds them to it)
  }

  // see(edge, segment, m from it, 0-1 along it) of every segment in the cells round (x, y)
  _around(x, y, see) {
    const c = this._cell(x, y);
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
      const list = this.cells.get(c + i * 65536 + j);
      if (!list) continue;
      for (let k = 0; k < list.length; k += 2) {
        const p = this.edges[list[k]].p, a = p[list[k + 1] - 1], b = p[list[k + 1]];
        const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1e-9)));
        see(list[k], list[k + 1], Math.hypot(a[0] + dx * t - x, a[1] + dy * t - y), t);
      }
    }
  }

  // Whose the place is: { edge, seg, own }, own = 2 x the run, + 1 in a junction's setts; null with no track near. only: a run
  // to keep to
  near(x, y, only = -1) {
    let edge = -1, seg = 0, best = Infinity, by = Infinity;
    const cell = this._cell(x, y); // (as _around, written out: a tile asks for tens of thousands of places)
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
      const list = this.cells.get(cell + i * 65536 + j);
      if (!list) continue;
      for (let k = 0; k < list.length; k += 2) {
        const q = this.edges[list[k]], r = q.run;
        if (only >= 0 && r !== only) continue;
        const a = q.p[list[k + 1] - 1], b = q.p[list[k + 1]], dx = b[0] - a[0], dy = b[1] - a[1], ex = x - a[0], ey = y - a[1];
        const t = Math.max(0, Math.min(1, (ex * dx + ey * dy) / (dx * dx + dy * dy || 1e-9))), d = (ex - dx * t) ** 2 + (ey - dy * t) ** 2;
        const held = d < HOLD * HOLD ? r : Infinity;
        if (held < by || (held === by && d < best)) { by = held; best = d; edge = list[k]; seg = list[k + 1]; }
      }
    }
    if (edge < 0) return null;
    const { run, junctions } = this.edges[edge];
    let j = 0;
    if (junctions.length) { const s = this._at(edge, seg, x, y)[1]; j = junctions.some((q) => s >= q[0] && s <= q[1]) ? 1 : 0; }
    return { edge, seg, own: 2 * run + j };
  }

  // [m off the edge, + left as drawn; m along it as drawn; its s]
  _at(edge, seg, x, y) {
    const { p, acc, ph } = this.edges[edge], out = [0, 0, 0];
    let best = Infinity;
    for (let i = Math.max(1, seg - AROUND); i <= Math.min(p.length - 1, seg + AROUND); i++) {
      const a = p[i - 1], b = p[i], dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1e-9;
      let t = ((x - a[0]) * dx + (y - a[1]) * dy) / (l * l);
      // (past an edge's end the frame runs straight on)
      if (t < 0 && i > 1) t = 0;
      if (t > 1 && i < p.length - 1) t = 1;
      const ex = x - a[0] - dx * t, ey = y - a[1] - dy * t, d = ex * ex + ey * ey;
      if (d >= best) continue;
      best = d;
      out[0] = (dx * ey - dy * ex >= 0 ? 1 : -1) * Math.sqrt(d);
      out[1] = acc[i - 1] + t * l;
      out[2] = ph[i - 1] + t * (ph[i] - ph[i - 1]);
    }
    return out;
  }

  place(edge, seg, x, y) {
    const q = this._at(edge, seg, x, y);
    return [q[0] * this.edges[edge].dir, q[2]];
  }
}

// A tile's bed mesh (src/groundWorker.js meshes) with each vertex's place in its track's frame: { pos, nor, col, idx, track (d, s),
// layer }. The triangles are cut where the bed goes over from one run to another or to a junction's setts, so that border is a clean
// line and not the triangles' own; a vertex on it is there once for each. box: the tile's corner; layerOf(r, g, b, junction)
// the style's layer by the bed's colour.
export function dressBed(m, [bx, by], frame, layerOf) {
  const pos = Array.from(m.pos), nor = Array.from(m.nor), col = Array.from(m.col), at = [], cut = new Map();
  const P = [], Q = [], C = [], T = [], L = [], idx = [], made = new Map(), many = 2 * (frame.edges.length + 1);
  const ownOf = (v) => (at[v] === undefined ? at[v] = frame.near(bx + pos[3 * v], by - pos[3 * v + 2]) : at[v])?.own ?? -1;
  // (the corner of `o`'s part: `o` even where the vertex lies on the border)
  const corner = (v, o) => {
    const key = v * many + o + 1;
    let i = made.get(key);
    if (i !== undefined) return i;
    made.set(key, i = L.length);
    const x = bx + pos[3 * v], y = by - pos[3 * v + 2], q = o < 0 ? null : at[v] && at[v].own >> 1 === o >> 1 ? at[v] : frame.near(x, y, o >> 1);
    for (let k = 3 * v; k < 3 * v + 3; k++) { P.push(pos[k]); Q.push(nor[k]); C.push(col[k]); }
    const ds = q ? frame.place(q.edge, q.seg, x, y) : [0, 0];
    T.push(ds[0], ds[1]);
    L.push(layerOf(col[3 * v], col[3 * v + 1], col[3 * v + 2], o & 1));
    return i;
  };
  const tri = (a, b, c, o) => idx.push(corner(a, o), corner(b, o), corner(c, o));
  // (where the edge from v to w leaves v's part; one point for the triangles on both sides)
  const border = (v, w) => {
    if (v > w) [v, w] = [w, v];
    const key = v * 0x4000000 + w;
    let i = cut.get(key);
    if (i !== undefined) return i;
    let lo = 0, hi = 1;
    for (let k = 0; k < 8; k++) {
      const t = (lo + hi) / 2, q = frame.near(bx + pos[3 * v] + (pos[3 * w] - pos[3 * v]) * t, by - pos[3 * v + 2] - (pos[3 * w + 2] - pos[3 * v + 2]) * t);
      if ((q?.own ?? -1) === ownOf(v)) lo = t; else hi = t;
    }
    cut.set(key, i = pos.length / 3);
    for (const A of [pos, nor, col]) for (let k = 0; k < 3; k++) A.push(A[3 * v + k] + (A[3 * w + k] - A[3 * v + k]) * hi);
    return i;
  };
  for (let t = 0; t < m.idx.length; t += 3) {
    const v = [m.idx[t], m.idx[t + 1], m.idx[t + 2]];
    // (asphalt and what has no style take no detail: no place on a track is asked for)
    if (layerOf(col[3 * v[0]], col[3 * v[0] + 1], col[3 * v[0] + 2], 0) >= ASPHALT) { tri(...v, -1); continue; }
    const o = v.map(ownOf);
    if (o[0] === o[1] && o[1] === o[2]) { tri(...v, o[0]); continue; }
    const k = o[0] === o[1] ? 2 : o[1] === o[2] ? 0 : o[0] === o[2] ? 1 : -1;
    if (k >= 0) { // (one corner beyond the border)
      const a = v[k], b = v[(k + 1) % 3], c = v[(k + 2) % 3], p = border(a, b), q = border(a, c), rest = o[(k + 1) % 3];
      tri(a, p, q, o[k]); tri(p, b, c, rest); tri(p, c, q, rest);
    } else {
      const p = border(v[0], v[1]), q = border(v[1], v[2]), r = border(v[2], v[0]);
      tri(v[0], p, r, o[0]); tri(v[1], q, p, o[1]); tri(v[2], r, q, o[2]); tri(p, q, r, o[0]);
    }
  }
  return { ...m, pos: new Float32Array(P), nor: new Float32Array(Q), col: new Float32Array(C), idx: new Uint32Array(idx), track: new Float32Array(T), layer: new Uint8Array(L) };
}

// The sheet's layers as an array's texels, one each style: the slope across, the slope along (0.5 none), the light's
// factor / 2, ln(red / blue) / HUE + 0.5. rgba: size x size x layers, 0-255; layers: [{ along, relief }] m
export function bedTexels(rgba, size, across, layers) {
  const grey = new Uint8Array(size * size * layers.length);
  for (let i = 0; i < grey.length; i++) grey[i] = rgba[4 * i + 1];
  const out = new Uint8Array(size * size * layers.length * 4);
  layers.forEach(({ along, relief }, l) => {
    const o = l * size * size, kx = relief / 255 * 2 / (2 * across / size), ky = relief / 255 * 2 / (2 * along / size);
    for (let j = 0; j < size; j++) {
      const up = o + ((j + size - 1) % size) * size, dn = o + ((j + 1) % size) * size, row = o + j * size;
      for (let i = 0; i < size; i++) {
        const gx = (grey[row + (i + 1) % size] - grey[row + (i + size - 1) % size]) * kx, gy = (grey[dn + i] - grey[up + i]) * ky, q = 4 * (row + i);
        out[q] = Math.max(0, Math.min(255, Math.round(127.5 + 127.5 * gx)));
        out[q + 1] = Math.max(0, Math.min(255, Math.round(127.5 + 127.5 * gy)));
        out[q + 2] = grey[row + i];
        out[q + 3] = Math.max(0, Math.min(255, Math.round(127.5 + 255 / HUE * Math.log(Math.max(1, rgba[q]) / Math.max(1, rgba[q + 2])))));
      }
    }
  });
  return out;
}

// The sheet's layers, each drawn to the array's size (a coarse one is smaller in the file)
async function fetchSheet({ size, layers }) {
  const blob = await fetch('assets/track/bed.webp').then((r) => r.blob()), all = Object.values(layers);
  const img = await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }), cv = document.createElement('canvas');
  if (all.some(({ at: [x, y, n] }) => x + n > img.width || y + n > img.height)) throw new Error('assets/track/bed.webp and .json do not belong together');
  cv.width = size; cv.height = size * all.length;
  const c = cv.getContext('2d', { willReadFrequently: true });
  all.forEach(({ at: [x, y, n] }, l) => c.drawImage(img, x, y, n, n, 0, l * size, size, size));
  return c.getImageData(0, 0, cv.width, cv.height).data;
}

function layersTexture(texels, size, count) {
  const tex = new THREE.DataArrayTexture(texels, size, size, count);
  tex.format = THREE.RGBAFormat;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.generateMipmaps = true;
  tex.anisotropy = 8;
  tex.needsUpdate = true;
  return tex;
}

// a material's shader patched after the patch it has (src/weather.js weatherize's)
function patch(material, key, change) {
  const before = material.onBeforeCompile, was = material.customProgramCacheKey;
  material.onBeforeCompile = (sh, r) => { before.call(material, sh, r); change(sh); };
  material.customProgramCacheKey = () => `${was.call(material)}|${key}`;
  material.needsUpdate = true;
  return material;
}

function bedMaterial(uniforms, layers, across) {
  const wet = wetFactor('#77736a', '#5f5c56'), m = weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side: GFX.side }), { wet, snow: STREET_SNOW, slush: true });
  return patch(m, 'bed', (sh) => {
    Object.assign(sh.uniforms, uniforms);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>
        attribute vec2 track; attribute float layer; varying vec3 vTrack;`)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vTrack = vec3(track, layer);');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
        uniform mediump sampler2DArray uBed; uniform vec3 uBedTile[${layers}]; varying vec3 vTrack;`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec4 bedAt = vec4(0.5);
        vec2 bedDx = dFdx(vTrack.xy), bedDy = dFdy(vTrack.xy); // (taken outside the branch, where they are defined)
        vec2 bedTo = vTrack.xy;
        // (a bed wider than the layer and its mirror: back before the mirrored rail's place)
        if (abs(bedTo.x) > ${(across - 1).toFixed(2)}) bedTo.x = ${(2 * (across - 1)).toFixed(2)} - abs(bedTo.x);
        int bedLayer = int(vTrack.z + 0.5);
        if (bedLayer < ${layers}) {
          vec2 bedPer = uBedTile[bedLayer].xy;
          bedAt = textureGrad(uBed, vec3(bedTo * bedPer + vec2(0.5, 0.0), float(bedLayer)), bedDx * bedPer, bedDy * bedPer);
          float bedHue = (bedAt.a - 0.5) * ${(HUE / 2).toFixed(2)};
          diffuseColor.rgb *= 2.0 * bedAt.b * vec3(1.0 + bedHue, 1.0, 1.0 - bedHue);
        } else if (bedLayer == ${ASPHALT}) diffuseColor.rgb *= mix(1.0, ${(ROAD_WET / wet).toFixed(4)}, uWet); // (as the road, not as the other beds)`)
      // (the slopes in the track's frame, whose two directions follow from how (d, s) runs over the picture)
      .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>
        {
          vec3 p1 = dFdx(-vViewPosition), p2 = dFdy(-vViewPosition);
          vec2 t1 = bedDx, t2 = bedDy;
          float det = t1.x * t2.y - t2.x * t1.y;
          if (abs(det) > 1e-12) {
            vec3 across = (p1 * t2.y - p2 * t1.y) / det, along = (p2 * t1.x - p1 * t2.x) / det;
            normal = normalize(normal - (2.0 * bedAt.r - 1.0) * across - (2.0 * bedAt.g - 1.0) * along);
          }
        }`);
  });
}

// The rails' polished heads mirror the sky, more the flatter one looks along them: from the cab the head stands out
// light, near and far. By night the sky is dark and only the lamps' light shows on them. Their gloss stays the dry one in the
// wet: glossier, as the line game has them (src/world.js setWeather), a lamp's glint narrows and the head is darker than
// before from 10 m on. sky: the scene's own colour object
const SHINE = 0.55; // of the sky's light seen from above (steel's reflectance); all of it at a grazing look
const SKY = 0.5;    // the sky's colour against its light: the head 1.4 of a panel's light, 6 of dark asphalt's by day
export function shineRails(material, sky) {
  return patch(material, 'shine', (sh) => {
    sh.uniforms.uSky = { value: sky };
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n uniform vec3 uSky;')
      .replace('#include <opaque_fragment>', `{
          // (the strip's colour says how much of the head a fragment holds: the head is its lightest part)
          float head = smoothstep(0.12, 0.5, diffuseColor.g), look = 1.0 - saturate(dot(normal, normalize(vViewPosition)));
          outgoingLight += uSky * head * mix(${SHINE.toFixed(2)}, 1.0, look * look * look * look * look) * ${SKY.toFixed(2)};
        }
        #include <opaque_fragment>`);
  });
}

// The beds of the ground's tiles from now on (tiles: src/groundFile.js GroundTiles; src/groundDraw.js attachGround reads
// its `trackSurface`) and the rails' material. Asked before any tile is made. nodes: the graph's edges' end nodes { a, b }. The sheet
// itself is not waited for: until it is there the beds are their plain colours.
export async function dressTracks(tiles, tracks, nodes, objects, sky) {
  const t0 = performance.now(), about = await fetch('assets/track/bed.json').then((r) => r.json()), names = Object.keys(about.layers), layers = Object.values(about.layers);
  if (about.format !== 3) throw new Error(`assets/track/bed.json: format ${about.format}, not 3`);
  const t1 = performance.now(), frame = new TrackFrame(tracks.map((t) => ({ p: t.p, styles: t.styles, a: nodes.a[t.e], b: nodes.b[t.e] }))), t2 = performance.now();
  const colours = names.map((n) => (STYLE_BED_HEX[n] ? new THREE.Color(STYLE_BED_HEX[n]).toArray() : [9, 9, 9])), asphalt = new THREE.Color(STYLE_BED_HEX.embedded).toArray();
  const near = (c, r, g, b) => Math.abs(c[0] - r) + Math.abs(c[1] - g) + Math.abs(c[2] - b) < 1e-4;
  const setts = names.indexOf('setts'), grey = names.indexOf('setts_grey');
  const layerOf = (r, g, b, junction) => {
    let l = 0;
    while (l < colours.length && !near(colours[l], r, g, b)) l++;
    if (l === colours.length) l = -1;
    return l < 0 ? (near(asphalt, r, g, b) ? ASPHALT : NONE) : l === setts && junction ? grey : l;
  };
  // (the colours the sheet states for its beds, in place of the city's)
  const own = layers.map((l) => (l.colour && !BED_LOOK.brown ? new THREE.Color(l.colour).toArray() : null));
  const uniforms = { uBed: { value: layersTexture(new Uint8Array(4 * layers.length).fill(128), 1, layers.length) },
    uBedTile: { value: layers.map((l) => new THREE.Vector3(1 / about.across, 1 / l.along, 0)) } };
  const times = { fetch: t1 - t0, frame: t2 - t1, sheet: null, texels: 0, dress: 0, tiles: 0, vertices: 0, added: 0 };
  const sheet = fetchSheet(about).then((rgba) => {
    const t = performance.now(), tex = layersTexture(bedTexels(rgba, about.size, about.across, layers), about.size, layers.length);
    uniforms.uBed.value.dispose();
    uniforms.uBed.value = tex;
    times.texels = performance.now() - t;
    times.sheet = performance.now() - t0;
  }).catch((e) => console.error('track surface: no sheet', e));
  tiles.trackSurface = {
    material: bedMaterial(uniforms, layers.length, about.across),
    dress(m, box) {
      const t = performance.now(), out = dressBed(m, box, frame, layerOf);
      for (let i = 0; i < out.layer.length; i++) if (own[out.layer[i]]) out.col.set(own[out.layer[i]], 3 * i);
      times.dress += performance.now() - t;
      times.tiles++;
      times.vertices += out.layer.length;
      times.added += out.layer.length - m.pos.length / 3;
      return out;
    },
    times,
    frame,
    sheet, // (done once the detail is on the beds)
  };
  if (BED_LOOK.shine && objects?.railMat) shineRails(objects.railMat, sky);
  return times;
}
