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
import { GROUND_GROUPS, STYLE_BED_HEX } from './groundDraw.js';
import { weatherize, wetFactor } from './weather.js';
import { STREET_SNOW } from './worldMesh.js';
import { GFX } from './gfx.js';
import { NONE, ASPHALT, NO_RAIL } from './trackPattern.js';

const asked = (new URLSearchParams(location.search).get('bed') || '').split(',').filter((w) => w && w !== '0');
export const BED_LOOK = asked.length ? { shine: !asked.includes('plain'), strips: asked.includes('strips'), brown: asked.includes('brown') } : null;

const HUE = 1.2;           // the widest ln(red / blue) a texel's alpha holds, from -0.6 to 0.6
const ROAD_WET = 0.8;      // the road's darkening in the wet (src/groundDraw.js attachGround's `street`)
const CELL = 5;            // m: the grid the tracks' segments are found by; a bed reaches less than this from its track
const AROUND = 2;          // segments each way of the nearest that a place may lie by
const AHEAD = 8;           // m from a node at which an edge's way is read: which edges go on into which
const BESIDE = 4.6;        // m: a track this near a longer run and going its way (the street's other track, a branch) takes its s
const HOLD = 1.05;         // m: this far from its line a longer run's rows go before another track's (its rail and the course beside it)
const RAIL = 0.72;         // m: a rail's middle from its track's line
const COURSE = [0.243, 0.266]; // m from a rail's middle the course of stones along it ends, inside the track and outside (tools/track_textures.py setts_grey)
const PLATE = 0.26;        // m: two rails nearer than this have steel between them and no stone (the crossings' and switches' castings on the photographs)
const STEEL = [0.17, 0.175, 0.185]; // its colour, linear: worn, not polished as the heads
const ONE_RAIL = 0.03;     // m: two tracks' rails this near are one yet
const FIELD = 8;           // m from a track its rows may reach in a junction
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
      if (!v.q) return;
      // (where the other track's s runs the other way, its mirror image: the rows' borders lie at the same places)
      const d = (v.q[1] * way < 0 ? -v.q[0] : v.q[0]) - way * v.u;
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

  // a longer run's [s, 1 or -1 by its direction] beside a track's point and going its way (hx, hy), the nearest one's: its s where
  // the two beds meet square to the track, so the rows meet there also where the two tracks are not quite parallel
  _beside(x, y, hx, hy, r) {
    let best = null, off = Infinity;
    this._around(x, y, (e, i, d, t) => {
      const q = this.edges[e];
      if (q.run >= r || d > BESIDE || d >= off) return;
      const a = q.p[i - 1], b = q.p[i], c = ((b[0] - a[0]) * hx + (b[1] - a[1]) * hy) / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1);
      if (Math.abs(c) < 0.95) return;
      if ((t === 0 || t === 1) && Math.abs((x - a[0] - (b[0] - a[0]) * t) * hx + (y - a[1] - (b[1] - a[1]) * t) * hy) > 0.5) return; // (past its end, not abreast)
      off = d;
      best = [e, i, c * q.dir > 0 ? 1 : -1, (a[0] + (b[0] - a[0]) * t - x) * -hy + (a[1] + (b[1] - a[1]) * t - y) * hx > 0 ? 1 : -1];
    });
    if (!best) return null;
    const m = best[3] * Math.min(off / 2, Math.max(0, off - HOLD));
    return [this._at(best[0], best[1], x - hy * m, y + hx * m)[2], best[2]];
  }

  // m between a bed's rows there: what a track's s is moved by to meet another's. (tools/track_textures.py LAYERS `pitch`, `length`:
  // tools/test_track_textures.py holds them to it. A track that keeps beside another has the same stones too.)
  _period(e, i) {
    const s = this.edges[e].acc[i], r = this.edges[e].styles.find((q) => s >= q[0] && s <= q[1]);
    return !r ? 4 : r[2] === 'panels' ? 6 : r[2] === 'ballast' ? 4 / 6 : r[2] !== 'setts' ? 4 : r[3] === 'junction' || r[3] === 'surface' ? 4 / 21 : 4 / 22;
  }

  // see(edge, segment, m from it, 0-1 along it) of every segment in the cells round (x, y)
  _around(x, y, see, reach = 1) {
    const c = this._cell(x, y);
    for (let i = -reach; i <= reach; i++) for (let j = -reach; j <= reach; j++) {
      const list = this.cells.get(c + i * 65536 + j);
      if (!list) continue;
      for (let k = 0; k < list.length; k += 2) {
        const p = this.edges[list[k]].p, a = p[list[k + 1] - 1], b = p[list[k + 1]];
        const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1e-9)));
        const ex = a[0] + dx * t - x, ey = a[1] + dy * t - y;
        see(list[k], list[k + 1], Math.sqrt(ex * ex + ey * ey), t); // (Math.hypot is several times slower, and this is asked millions of times)
      }
    }
  }

  // Whose the place is: { edge, seg, own }, own = 2 x the run, + 1 in a junction's setts; null with no track near. only: a run
  // to keep to
  near(x, y, only = -1, reach = 1) {
    let edge = -1, seg = 0, best = Infinity, by = Infinity;
    const cell = this._cell(x, y); // (as _around, written out: a tile asks for tens of thousands of places)
    for (let i = -reach; i <= reach; i++) for (let j = -reach; j <= reach; j++) {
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

  // In a junction's one field of setts: whose rows lie at (x, y), by the rails round it. Between a track's rails its own (the longer
  // run's where two tracks' lie over each other), between two tracks the longer run's; past the outer track that track's own:
  // a run counts only where no nearer one lies the same way.
  field(x, y) {
    const by = new Map();
    this._around(x, y, (e, i, d, t) => {
      const { run, p } = this.edges[e], was = by.get(run);
      if (d > FIELD || (was && was.d <= d)) return;
      const a = p[i - 1], b = p[i];
      by.set(run, { edge: e, seg: i, run, d, x: a[0] + (b[0] - a[0]) * t - x, y: a[1] + (b[1] - a[1]) * t - y });
    }, 2);
    let near = null, best = null;
    for (const q of by.values()) if (!near || q.d < near.d) near = q;
    for (const q of by.values()) {
      if (near.d < RAIL ? q.d >= RAIL : q !== near && q.x * near.x + q.y * near.y > 0.3 * q.d * near.d) continue;
      if (!best || q.run < best.run) best = q;
    }
    return best;
  }

  // The two rails nearest to (x, y), each { run, side: 1 left of its track or -1 }; two tracks' that are still one rail count once
  rails(x, y) {
    const by = new Map();
    this._around(x, y, (e, i, d) => {
      const { run } = this.edges[e], was = by.get(run);
      if (d < 3 && (!was || d < was.d)) by.set(run, { e, i, d });
    });
    const all = [];
    for (const [run, { e, i }] of by) {
      const [d] = this.place(e, i, x, y);
      const p = this.edges[e].p, l = this.edges[e].dir / (Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]) || 1), nx = -(p[i][1] - p[i - 1][1]) * l, ny = (p[i][0] - p[i - 1][0]) * l;
      for (const side of [1, -1]) { const o = side * RAIL - d; all.push({ run, side, far: Math.abs(o), x: nx * o, y: ny * o }); } // (from the place to the rail)
    }
    all.sort((a, b) => a.far - b.far || a.run - b.run);
    const out = [];
    for (const q of all) {
      const same = out.find((r) => Math.hypot(r.x - q.x, r.y - q.y) < ONE_RAIL);
      if (!same) out.push(q); else if (q.run < same.run) Object.assign(same, q);
      if (out.length === 3) break;
    }
    return out.slice(0, 2);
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

// The junctions' setts as whole areas (assets/track/junctions.json, tools/junction_setts.py): over the tracks from fork to fork and
// what lies between them
export class JunctionAreas {
  // areas: [[outer ring, holes...], ...], a ring [x, y, x, y, ...]
  constructor(areas) {
    this.areas = areas.map((rings) => {
      const box = [Infinity, Infinity, -Infinity, -Infinity], r = rings[0];
      for (let i = 0; i < r.length; i += 2) { box[0] = Math.min(box[0], r[i]); box[1] = Math.min(box[1], r[i + 1]); box[2] = Math.max(box[2], r[i]); box[3] = Math.max(box[3], r[i + 1]); }
      return { rings, box };
    });
  }
  // those that reach a box
  within(x0, y0, x1, y1) { const out = new JunctionAreas([]); out.areas = this.areas.filter(({ box }) => box[0] < x1 && box[2] > x0 && box[1] < y1 && box[3] > y0); return out; }
  has(x, y) {
    for (const { rings, box } of this.areas) {
      if (x < box[0] || x > box[2] || y < box[1] || y > box[3]) continue;
      let odd = false;
      for (const r of rings) for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) if ((r[i + 1] > y) !== (r[j + 1] > y) && x < (r[j] - r[i]) * (y - r[i + 1]) / (r[j + 1] - r[i + 1]) + r[i]) odd = !odd;
      if (odd) return true;
    }
    return false;
  }
}

// The areas of assets/track/junctions.json, none where the file is of another graph build (its tracks lie elsewhere) or format
export function areasOf({ format, graph, areas }, build) {
  if (format === 1 && graph === build) return new JunctionAreas(areas);
  console.warn(`track surface: assets/track/junctions.json is of ${format === 1 ? 'another graph build' : `format ${format}`}, not read: the junctions keep each track's own bed (python -P -E tools/junction_setts.py --write)`);
  return new JunctionAreas([]);
}

// A mesh cut along the areas' border: { pos, nor, col, idx, inside: 1 for each triangle in an area }. A triangle is cut once, by which of its
// corners are inside: one that reaches an area is first halved until no side is longer than `most` m
export function cutAtAreas(m, [bx, by], areas, most = 2) {
  const pos = Array.from(m.pos), nor = Array.from(m.nor), col = Array.from(m.col), idx = [], inside = [], cut = new Map();
  const X = (v) => bx + pos[3 * v], Y = (v) => by - pos[3 * v + 2];
  const tri = (a, b, c, i) => { idx.push(a, b, c); inside.push(i ? 1 : 0); };
  const border = (v, w) => {
    if (v > w) [v, w] = [w, v];
    const key = v * 0x4000000 + w;
    let i = cut.get(key);
    if (i !== undefined) return i;
    let lo = 0.01, hi = 0.99;
    const at = (t) => areas.has(X(v) + (X(w) - X(v)) * t, Y(v) + (Y(w) - Y(v)) * t), first = at(lo);
    for (let k = 0; k < 9; k++) { const t = (lo + hi) / 2; if (at(t) === first) lo = t; else hi = t; }
    cut.set(key, i = pos.length / 3);
    for (const A of [pos, nor, col]) for (let k = 0; k < 3; k++) A.push(A[3 * v + k] + (A[3 * w + k] - A[3 * v + k]) * hi);
    return i;
  };
  const halves = new Map(), todo = [];
  const half = (v, w) => {
    const key = Math.min(v, w) * 0x4000000 + Math.max(v, w);
    let i = halves.get(key);
    if (i === undefined) { halves.set(key, i = pos.length / 3); for (const A of [pos, nor, col]) for (let k = 0; k < 3; k++) A.push((A[3 * v + k] + A[3 * w + k]) / 2); }
    return i;
  };
  for (let t = m.idx.length - 3; t >= 0; t -= 3) todo.push([m.idx[t], m.idx[t + 1], m.idx[t + 2]]);
  while (todo.length) {
    const v = todo.pop(), xs = v.map(X), ys = v.map(Y), l = [0, 1, 2].map((k) => Math.hypot(xs[(k + 1) % 3] - xs[k], ys[(k + 1) % 3] - ys[k])), k0 = l[0] >= l[1] && l[0] >= l[2] ? 0 : l[1] >= l[2] ? 1 : 2;
    if (!areas.within(Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)).areas.length) { tri(...v, 0); continue; }
    if (l[k0] > most) { const a = v[k0], b = v[(k0 + 1) % 3], c = v[(k0 + 2) % 3], h = half(a, b); todo.push([a, h, c], [h, b, c]); continue; }
    const cx = (X(v[0]) + X(v[1]) + X(v[2])) / 3, cy = (Y(v[0]) + Y(v[1]) + Y(v[2])) / 3;
    // (each corner a little inside the triangle: many lie on the border itself)
    const o = v.map((w) => areas.has(X(w) + (cx - X(w)) * 0.03, Y(w) + (cy - Y(w)) * 0.03));
    if (o[0] === o[1] && o[1] === o[2]) { tri(...v, o[0]); continue; }
    const k = o[0] === o[1] ? 2 : o[1] === o[2] ? 0 : 1, a = v[k], b = v[(k + 1) % 3], c = v[(k + 2) % 3], p = border(a, b), q = border(a, c);
    tri(a, p, q, o[k]); tri(p, b, c, !o[k]); tri(p, c, q, !o[k]);
  }
  return { ...m, pos: new Float32Array(pos), nor: new Float32Array(nor), col: new Float32Array(col), idx: new Uint32Array(idx), inside };
}

// A tile's bed mesh (src/groundWorker.js meshes) with each vertex's place in its track's frame: { pos, nor, col, idx, track (d, s),
// layer, rails }. The triangles are cut where the bed goes over from one run to another or to a junction's setts, so that border is a clean
// line and not the triangles' own; a vertex on it is there once for each. box: the tile's corner; layerOf(r, g, b, junction)
// the style's layer by the bed's colour. A triangle of a junction's area (m.inside, cutAtAreas) is not cut: its rows are the frame's
// field(), and `rails` holds its place in the frames of the two rails nearest to it, (d, s) each, by which the shader lays a course
// of stones along each and cuts the rows at it.
export function dressBed(m, [bx, by], frame, layerOf) {
  const pos = Array.from(m.pos), nor = Array.from(m.nor), col = Array.from(m.col), at = [], cuts = new Map();
  const P = [], Q = [], C = [], T = [], L = [], W = [], idx = [], made = new Map(), many = 2 * (frame.edges.length + 1);
  const nearest = (x, y) => frame.near(x, y)?.own ?? -1, rowsOf = (x, y) => frame.field(x, y)?.run ?? -1;
  const own = (v) => (at[v] === undefined ? at[v] = frame.near(bx + pos[3 * v], by - pos[3 * v + 2]) : at[v])?.own ?? -1;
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
    W.push(0, 0, 0, 0);
    return i;
  };
  const inJunction = new Map(), fields = [], parted = new Map(), placed = new Map();
  const placeOn = (run, w, x, y) => { // (a vertex is asked for by each kind of triangle round it)
    const key = w * many + run;
    let at = placed.get(key);
    if (at === undefined) { const q = frame.near(x, y, run, 2); placed.set(key, at = q ? frame.place(q.edge, q.seg, x, y) : null); }
    return at;
  };
  const fieldOf = (v) => (fields[v] === undefined ? fields[v] = frame.field(bx + pos[3 * v], by - pos[3 * v + 2])?.run ?? -1 : fields[v]);
  const joint = (v, layer) => {
    const mx = bx + (pos[3 * v[0]] + pos[3 * v[1]] + pos[3 * v[2]]) / 3, my = by - (pos[3 * v[0] + 2] + pos[3 * v[1] + 2] + pos[3 * v[2] + 2]) / 3;
    const f = frame.field(mx, my), two = frame.rails(mx, my), key = `${f?.run}|${two.map((r) => r.run * r.side + 0.5 * r.side).join('|')}|`;
    for (const w of v) {
      let i = inJunction.get(key + w);
      if (i === undefined) {
        inJunction.set(key + w, i = L.length);
        const x = bx + pos[3 * w], y = by - pos[3 * w + 2];
        for (let k = 3 * w; k < 3 * w + 3; k++) { P.push(pos[k]); Q.push(nor[k]); C.push(col[k]); }
        const ds = f ? placeOn(f.run, w, x, y) || frame.place(f.edge, f.seg, x, y) : [0, 0];
        T.push(ds[0], ds[1]);
        L.push(f ? layer : NONE);
        // (each rail as the left one of its track: the layers are alike on both sides of the rails)
        for (const r of [two[0], two[1]]) { const q = r && placeOn(r.run, w, x, y); W.push(q ? q[0] * r.side : NO_RAIL, q ? q[1] : 0); }
      }
      idx.push(i);
    }
  };
  const tri = (a, b, c, o) => idx.push(corner(a, o), corner(b, o), corner(c, o));
  // (where the edge from v to w leaves v's part; one point for the triangles on both sides)
  const border = (v, w, ownOf = own, cut = cuts, owner = nearest) => {
    if (v > w) [v, w] = [w, v];
    const key = v * 0x4000000 + w;
    let i = cut.get(key);
    if (i !== undefined) return i;
    let lo = 0, hi = 1;
    for (let k = 0; k < 8; k++) {
      const t = (lo + hi) / 2, x = bx + pos[3 * v] + (pos[3 * w] - pos[3 * v]) * t, y = by - pos[3 * v + 2] - (pos[3 * w + 2] - pos[3 * v + 2]) * t;
      if (owner(x, y) === ownOf(v)) lo = t; else hi = t;
    }
    cut.set(key, i = pos.length / 3);
    for (const A of [pos, nor, col]) for (let k = 0; k < 3; k++) A.push(A[3 * v + k] + (A[3 * w + k] - A[3 * v + k]) * hi);
    return i;
  };
  for (let t = 0; t < m.idx.length; t += 3) {
    const v = [m.idx[t], m.idx[t + 1], m.idx[t + 2]];
    if (m.inside?.[t / 3]) { const l = layerOf(col[3 * v[0]], col[3 * v[0] + 1], col[3 * v[0] + 2], 2); if (l < ASPHALT) {
      const o = v.map(fieldOf), k = o[0] === o[1] ? (o[1] === o[2] ? -1 : 2) : o[1] === o[2] ? 0 : o[0] === o[2] ? 1 : -1;
      if (k < 0) { joint(v, l); continue; }
      const a = v[k], b = v[(k + 1) % 3], c = v[(k + 2) % 3], p = border(a, b, fieldOf, parted, rowsOf), q = border(a, c, fieldOf, parted, rowsOf);
      joint([a, p, q], l); joint([p, b, c], l); joint([p, c, q], l);
      continue;
    } }
    // (asphalt and what has no style take no detail: no place on a track is asked for)
    if (layerOf(col[3 * v[0]], col[3 * v[0] + 1], col[3 * v[0] + 2], 0) >= ASPHALT) { tri(...v, -1); continue; }
    const o = v.map(own);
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
  return { ...m, pos: new Float32Array(P), nor: new Float32Array(Q), col: new Float32Array(C), idx: new Uint32Array(idx), track: new Float32Array(T), layer: new Uint8Array(L), rails: new Float32Array(W) };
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
        attribute vec2 track; attribute float layer; attribute vec4 rails; varying vec3 vTrack; varying vec4 vRails;`)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vTrack = vec3(track, layer); vRails = rails;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
        uniform mediump sampler2DArray uBed; uniform vec3 uBedTile[${layers}]; varying vec3 vTrack; varying vec4 vRails;`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec4 bedAt = vec4(0.5);
        vec2 bedDx = dFdx(vTrack.xy), bedDy = dFdy(vTrack.xy); // (taken outside the branch, where they are defined)
        vec2 bedTo = vTrack.xy;
        float bedCut = 1.0, bedSteel = 0.0;
        if (vRails.y != 0.0 || vRails.x != 0.0) { // (a junction's field of setts)
          vec4 dx = dFdx(vRails), dy = dFdy(vRails);
          vec2 off = vRails.xz - ${RAIL.toFixed(2)}; // (m from the middle of the two nearest rails, + outside its track)
          bvec2 on = bvec2(off.x > -${COURSE[0].toFixed(3)} && off.x < ${COURSE[1].toFixed(3)}, off.y > -${COURSE[0].toFixed(3)} && off.y < ${COURSE[1].toFixed(3)});
          vec2 far = abs(off);
          // (the rows' own courses are along their own rails alone: elsewhere the part of the layer clear of them, there and back,
          // turned on the joints at its two ends)
          float d = abs(bedTo.x), turn = 1.0;
          if (d > ${(RAIL + COURSE[1]).toFixed(3)}) turn = sign(bedTo.x) * (mod(d - ${(RAIL + COURSE[1]).toFixed(3)}, ${(2 * (across / 2 - RAIL - COURSE[1])).toFixed(3)}) < ${(across / 2 - RAIL - COURSE[1]).toFixed(3)} ? 1.0 : -1.0), bedTo.x = ${(across / 2).toFixed(2)} - abs(mod(d - ${(RAIL + COURSE[1]).toFixed(3)}, ${(2 * (across / 2 - RAIL - COURSE[1])).toFixed(3)}) - ${(across / 2 - RAIL - COURSE[1]).toFixed(3)});
          else bedTo.x = clamp(bedTo.x, -${(RAIL - COURSE[0]).toFixed(3)}, ${(RAIL - COURSE[0]).toFixed(3)});
          bedDx.x *= turn; bedDy.x *= turn;
          if (on.x && (!on.y || far.x <= far.y)) { bedTo = vRails.xy; bedDx = dx.xy; bedDy = dy.xy; }
          else if (on.y) { bedTo = vRails.zw; bedDx = dx.zw; bedDy = dy.zw; }
          // (where two courses meet, a joint between them)
          if (on.x && on.y) bedCut = smoothstep(0.004, 0.018, abs(far.x - far.y));
          // (rails too near each other for a stone: the crossing's or the switch's steel between them)
          // (between them: where the way from one leads to the other, on the ground and not on the picture)
          vec2 a = sign(off.x) * vec2(dx.x, dy.x), b = sign(off.y) * vec2(dx.z, dy.z);
          vec3 p1 = dFdx(vViewPosition), p2 = dFdy(vViewPosition);
          if (dot(p2, p2) * a.x * b.x - dot(p1, p2) * (a.x * b.y + a.y * b.x) + dot(p1, p1) * a.y * b.y < 0.0) bedSteel = 1.0 - smoothstep(${(PLATE - 0.01).toFixed(3)}, ${(PLATE + 0.01).toFixed(3)}, far.x + far.y);
        }
        // (a bed wider than the layer and its mirror: back before the mirrored rail's place)
        else if (abs(bedTo.x) > ${(across - 1).toFixed(2)}) bedTo.x = ${(2 * (across - 1)).toFixed(2)} - abs(bedTo.x);
        int bedLayer = int(vTrack.z + 0.5);
        if (bedLayer < ${layers}) {
          vec2 bedPer = uBedTile[bedLayer].xy;
          bedAt = textureGrad(uBed, vec3(bedTo * bedPer + vec2(0.5, 0.0), float(bedLayer)), bedDx * bedPer, bedDy * bedPer);
          float bedHue = (bedAt.a - 0.5) * ${(HUE / 2).toFixed(2)};
          bedAt.b *= mix(${(0.5).toFixed(1)}, 1.0, bedCut);
          bedAt.rg = mix(bedAt.rg, vec2(0.5), bedSteel);
          diffuseColor.rgb *= 2.0 * bedAt.b * vec3(1.0 + bedHue, 1.0, 1.0 - bedHue);
        } else if (bedLayer == ${ASPHALT}) diffuseColor.rgb *= mix(1.0, ${(ROAD_WET / wet).toFixed(4)}, uWet); // (as the road, not as the other beds)`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(${STEEL.map((v) => v.toFixed(3)).join(', ')}), bedSteel);`)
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
// its `trackSurface`) and the rails' material. Asked before any tile is made. graph: data/city.graph.json. The sheet
// itself is not waited for: until it is there the beds are their plain colours.
//
// Where the tiles' files have the track pattern (tools/track_pattern.py; data/tiles.json layers.ground.track says that all do) the workers lay it out
// (src/trackPattern.js) and neither the frame nor the junctions' areas are made. A tile without it is dressed here, as before it was in the build.
export async function dressTracks(tiles, tracks, graph, objects, sky) {
  const t0 = performance.now(), about = await fetch('assets/track/bed.json').then((r) => r.json()), names = Object.keys(about.layers), layers = Object.values(about.layers);
  if (about.format !== 3) throw new Error(`assets/track/bed.json: format ${about.format}, not 3`);
  const built = !BED_LOOK.strips, all = built && !!tiles.layout.track; // (?bed=1,strips: each track's own bed at a junction, which is not in the files)
  const t1 = performance.now(), frame = all ? null : new TrackFrame(tracks.map((t) => ({ p: t.p, styles: t.styles, a: graph.edges.a[t.e], b: graph.edges.b[t.e] }))), t2 = performance.now();
  const colours = names.map((n) => (STYLE_BED_HEX[n] ? new THREE.Color(STYLE_BED_HEX[n]).toArray() : [9, 9, 9])), asphalt = new THREE.Color(STYLE_BED_HEX.embedded).toArray();
  const near = (c, r, g, b) => Math.abs(c[0] - r) + Math.abs(c[1] - g) + Math.abs(c[2] - b) < 1e-4;
  const setts = names.indexOf('setts'), grey = names.indexOf('setts_grey');
  const layerOf = (r, g, b, junction) => {
    let l = 0;
    while (l < colours.length && !near(colours[l], r, g, b)) l++;
    if (l === colours.length) l = -1;
    return l < 0 ? (near(asphalt, r, g, b) ? (junction === 2 ? grey : ASPHALT) : NONE) : l === setts && junction ? grey : l;
  };
  // (the colours the sheet states for its beds, in place of the city's)
  const own = layers.map((l) => (l.colour && !BED_LOOK.brown ? new THREE.Color(l.colour).toArray() : null));
  const uniforms = { uBed: { value: layersTexture(new Uint8Array(4 * layers.length).fill(128), 1, layers.length) },
    uBedTile: { value: layers.map((l) => new THREE.Vector3(1 / about.across, 1 / l.along, 0)) } };
  // (the junctions' areas: a prototype's file, the build is to lay them itself)
  const junctions = all || BED_LOOK.strips ? new JunctionAreas([]) : areasOf(await fetch('assets/track/junctions.json').then((r) => r.json()), graph.build);
  const street = GROUND_GROUPS.indexOf('street'), bed = GROUND_GROUPS.indexOf('bed'), settsHex = new THREE.Color(STYLE_BED_HEX.setts).toArray();
  const reach = (m, [bx, by]) => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (let v = 0; v < m.pos.length; v += 3) { const x = bx + m.pos[v], y = by - m.pos[v + 2]; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    return junctions.within(x0, y0, x1, y1);
  };
  if (built) tiles.pool.lay({ layers: Object.fromEntries(names.map((n, i) => [n, i])), colours: own, setts: settsHex, street, bed });
  const times = { laid: 0, fetch: t1 - t0, frame: t2 - t1, sheet: null, texels: 0, dress: 0, filled: 0, tiles: 0, vertices: 0, added: 0 };
  const sheet = fetchSheet(about).then((rgba) => {
    const t = performance.now(), tex = layersTexture(bedTexels(rgba, about.size, about.across, layers), about.size, layers.length);
    uniforms.uBed.value.dispose();
    uniforms.uBed.value = tex;
    times.texels = performance.now() - t;
    times.sheet = performance.now() - t0;
  }).catch((e) => console.error('track surface: no sheet', e));
  tiles.trackSurface = {
    material: bedMaterial(uniforms, layers.length, about.across),
    // the road between a junction's tracks taken out of the street's meshes: a bed's mesh more
    fill(ms, box) {
      const t = performance.now(), out = [];
      for (const m of ms) {
        const near = m.group === street ? reach(m, box) : null;
        if (!near?.areas.length) { out.push(m); continue; }
        const c = cutAtAreas(m, box, near), keep = [], take = [];
        c.inside.forEach((i, k) => (i ? take : keep).push(c.idx[3 * k], c.idx[3 * k + 1], c.idx[3 * k + 2]));
        if (!take.length) { out.push(m); continue; }
        out.push({ ...c, idx: new Uint32Array(keep) });
        const pos = new Float32Array(3 * take.length), nor = new Float32Array(3 * take.length), col = new Float32Array(3 * take.length);
        take.forEach((v, i) => { for (let q = 0; q < 3; q++) { pos[3 * i + q] = c.pos[3 * v + q]; nor[3 * i + q] = c.nor[3 * v + q]; col[3 * i + q] = settsHex[q]; } });
        out.push({ group: bed, pos, nor, col, idx: Uint32Array.from(take, (_, i) => i) });
        times.filled += take.length / 3;
      }
      times.dress += performance.now() - t;
      return out;
    },
    // a bed's mesh the worker has laid out
    laid(m) {
      times.laid++;
      times.vertices += m.layer.length;
    },
    dress(m, box) {
      // (the index says that every tile has the pattern and this one has not: its beds in their colours alone)
      if (!frame) { const n = m.pos.length / 3; return { ...m, track: new Float32Array(2 * n), layer: new Uint8Array(n).fill(NONE), rails: new Float32Array(4 * n) }; }
      const t = performance.now(), near = reach(m, box), out = dressBed(near.areas.length ? cutAtAreas(m, box, near) : m, box, frame, layerOf);
      for (let i = 0; i < out.layer.length; i++) if (own[out.layer[i]]) out.col.set(own[out.layer[i]], 3 * i);
      times.dress += performance.now() - t;
      times.tiles++;
      times.vertices += out.layer.length;
      times.added += out.layer.length - m.pos.length / 3;
      return out;
    },
    times,
    frame,
    junctions,
    sheet, // (done once the detail is on the beds)
  };
  if (BED_LOOK.shine && objects?.railMat) shineRails(objects.railMat, sky);
  return times;
}
