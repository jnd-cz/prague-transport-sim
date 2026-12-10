// SPDX-License-Identifier: AGPL-3.0-or-later
// Terrain heights (ČÚZK DMR 5G grid) and the smoothed vertical profile of the route.

// A regular height grid (rows go south: dy < 0): the coarse terrain of a line (10 x 15 m, build_line.py).
export class Grid {
  constructor(x0, y0, dx, dy, nx, ny, h) {
    Object.assign(this, { x0, y0, dx, dy, nx, ny, h });
  }

  // grid value with clamping at the edges
  cell(ix, iy) {
    ix = Math.max(0, Math.min(this.nx - 1, ix));
    iy = Math.max(0, Math.min(this.ny - 1, iy));
    return this.h[iy * this.nx + ix];
  }

  contains(x, y) {
    const fx = (x - this.x0) / this.dx, fy = (y - this.y0) / this.dy;
    return fx >= 0 && fy >= 0 && fx <= this.nx - 1 && fy <= this.ny - 1;
  }

  // height at local metres (x east, y north), interpolated on the same two triangles per cell
  // as the rendered terrain mesh (split along b-c), so anything draped on it sits exactly on
  // the visible surface (bilinear interpolation differs by up to a few dm on curved ground)
  height(x, y) {
    const fx = (x - this.x0) / this.dx, fy = (y - this.y0) / this.dy;
    const ix = Math.floor(fx), iy = Math.floor(fy);
    const tx = fx - ix, ty = fy - iy;
    const a = this.cell(ix, iy), b = this.cell(ix + 1, iy), c = this.cell(ix, iy + 1), d = this.cell(ix + 1, iy + 1);
    if (tx + ty <= 1) return a + (b - a) * tx + (c - a) * ty;
    return d + (c - d) * (1 - tx) + (b - d) * (1 - ty);
  }
}

// The terrain of a line: the coarse grid over everything (10 x 15 m, build_line.py). Near the route the prebuilt ground
// answers (src/groundFile.js, useGroundLookup below, #509); this grid is the far plane's level and the ground past the
// ground file's box. (The fine blocks, tools/fine_terrain.py, and the lowering under the tracks and the streets went
// with the layers the ground file replaced, #510.)
export class Terrain extends Grid {
  constructor(t) {
    const bin = atob(t.data);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const raw = new Int16Array(bytes.buffer);
    const h = new Float32Array(raw.length);
    for (let i = 0; i < raw.length; i++) h[i] = t.base + raw[i] * t.scale;
    super(t.x0, t.y0, t.dx, t.dy, t.nx, t.ny, h);
    let min = Infinity;
    for (const v of this.h) min = Math.min(min, v);
    this.min = min;
  }
}

// Route elevation z(s): terrain sampled along the track, smoothed like real vertical
// alignment, with bridge decks bridged linearly between their abutments.
// Surfaces of the IPR "Mosty 3D" bridges right above/below the track centre, every 2 m along
// the route: Map 2 m bin -> list of z where a bridge triangle is crossed by the vertical line.
// The decks the tiles' bridge models carry the ways on bridges at, as the build found them (data/city.bridgeways.json,
// tools/bridge_ways.py, #1145): bridgeModel's deckAt where a line reads no model. The points lie every 2 m along the ways
// where a model carries them, each with the models' level faces there. `along(line)` keeps a chain's own, those within
// ON m of its line, and its deckAt answers the lowest face in the window of them within NEAR m. (Any point near took
// another way's: a footbridge a metre beside a deck 7 m over it took the deck's where its own points end, line 17 at
// Troja; 2.5 m took an arch's top 1.9 m off the end of Troja's bridge, where the line's world has the ground.)
export function builtWays(file) {
  const grid = new Map(), cell = 4, NEAR = 1.5, ON = 1.0;
  const index = (pts) => {
    const g = new Map();
    for (const p of pts) {
      const k = Math.floor(p[0] / cell) * 100003 + Math.floor(p[1] / cell);
      if (!g.has(k)) g.set(k, []);
      g.get(k).push(p);
    }
    return g;
  };
  const lookup = (g) => ({
    size: g.size,
    fromBuild: true,
    deckAt(x, y, span, floor = -Infinity) {
      const lo = Math.max(span - 3, floor), hi = span + 15;
      let best = Infinity;
      for (let i = Math.floor((x - NEAR) / cell); i <= Math.floor((x + NEAR) / cell); i++) {
        for (let j = Math.floor((y - NEAR) / cell); j <= Math.floor((y + NEAR) / cell); j++) {
          for (const p of g.get(i * 100003 + j) || []) {
            if (Math.hypot(p[0] - x, p[1] - y) > NEAR) continue;
            for (let k = 2; k < p.length; k++) if (p[k] > lo && p[k] < hi && p[k] < best) best = p[k];
          }
        }
      }
      return best < Infinity ? best : null;
    },
  });
  for (const [k, ps] of index(file?.points || [])) grid.set(k, ps);
  return {
    ...lookup(grid),
    along(line) {
      const own = new Set();
      for (let s = 1; s < line.length; s++) {
        const a = line[s - 1], b = line[s], ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey || 1e-9;
        for (let i = Math.floor((Math.min(a[0], b[0]) - ON) / cell); i <= Math.floor((Math.max(a[0], b[0]) + ON) / cell); i++) {
          for (let j = Math.floor((Math.min(a[1], b[1]) - ON) / cell); j <= Math.floor((Math.max(a[1], b[1]) + ON) / cell); j++) {
            for (const p of grid.get(i * 100003 + j) || []) {
              const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / l2));
              if (Math.hypot(a[0] + ex * t - p[0], a[1] + ey * t - p[1]) <= ON) own.add(p);
            }
          }
        }
      }
      return lookup(index(own));
    },
  };
}

// The Mosty 3D bridge models as a surface lookup anywhere (not only along the route): topAt(x, y, ref,
// tol) is the highest up-facing model surface at (x, y) within ref ± tol, or null.
export function bridgeModel(geo) {
  const grid = new Map(), cell = 10;
  if (geo?.buildings?.arr) {
    const { arr, q, chunks } = geo.buildings;
    for (const ch of chunks) {
      if (!ch.k) continue;
      const [ox, oy, oz] = ch.o;
      let v = ch.v;
      for (const [bi, count] of ch.b.entries()) {
        if (ch.k[bi] !== 1) { v += count; continue; }
        for (let t = 0; t < count; t += 3, v += 3) {
          const P = [0, 1, 2].map((k) => [ox + arr[(v + k) * 3] * q, oy + arr[(v + k) * 3 + 1] * q, oz + arr[(v + k) * 3 + 2] * q]);
          // (up-facing only: a deck's top, not its soffit or sides)
          const ux = P[1][0] - P[0][0], uy = P[1][1] - P[0][1], uz = P[1][2] - P[0][2], wx = P[2][0] - P[0][0], wy = P[2][1] - P[0][1], wz = P[2][2] - P[0][2];
          const nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx;
          if (Math.abs(nz) < 0.8 * Math.hypot(nx, ny, nz)) continue;
          const x0 = Math.min(P[0][0], P[1][0], P[2][0]), x1 = Math.max(P[0][0], P[1][0], P[2][0]);
          const y0 = Math.min(P[0][1], P[1][1], P[2][1]), y1 = Math.max(P[0][1], P[1][1], P[2][1]);
          for (let i = Math.floor(x0 / cell); i <= Math.floor(x1 / cell); i++) for (let j = Math.floor(y0 / cell); j <= Math.floor(y1 / cell); j++) {
            const k = i * 100003 + j;
            if (!grid.has(k)) grid.set(k, []);
            grid.get(k).push(P);
          }
        }
      }
    }
  }
  return {
    size: grid.size,
    topAt(x, y, ref, tol = 4) {
      const zs = this.surfaces(x, y).filter((z) => Math.abs(z - ref) <= tol);
      return zs.length ? Math.max(...zs) : null;
    },
    // the deck over a way spanning at `span`: the lowest model surface from 3 m under it to 15 m over
    // it and above `floor` (a high bridge's deck stood 14 m over the span between the ground at its
    // OSM ends; railings and arches over the deck are higher, piers' tops near the water lower)
    deckAt(x, y, span, floor = -Infinity) {
      const zs = this.surfaces(x, y).filter((z) => z > Math.max(span - 3, floor) && z < span + 15);
      return zs.length ? Math.min(...zs) : null;
    },
    surfaces(x, y) {
      const tris = grid.get(Math.floor(x / cell) * 100003 + Math.floor(y / cell));
      if (!tris) return [];
      const out = [];
      for (const [a, b, c] of tris) {
        const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
        if (Math.abs(d) < 1e-9) continue;
        const w1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d;
        const w2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d;
        const w3 = 1 - w1 - w2;
        if (w1 < -1e-6 || w2 < -1e-6 || w3 < -1e-6) continue;
        out.push(w1 * a[2] + w2 * b[2] + w3 * c[2]);
      }
      return out;
    },
  };
}

// Road tunnels and bridges drawn in OSM as several ways (a tube split at its lane changes, a bridge
// at every change of tags): each such way gets `way`, the whole chain it belongs to (joined end to end
// through ways of the same kind and level only, oriented), so its height runs between the real portals
// or abutments (makeGround().way). Per way, the inner ends took the ground there: the hill top over
// the Letenský tunel, the river under a footway on a bridge.
export function chainTunnels(roads) {
  return chainWays(roads, 't') + chainWays(roads, 'b');
}
function chainWays(roads, flag) {
  const tun = roads.filter((r) => r[flag] && r.p?.length > 1), key = (p) => `${p[0]},${p[1]}`, at = new Map();
  for (const r of tun) for (const p of [r.p[0], r.p[r.p.length - 1]]) { const k = key(p); if (!at.has(k)) at.set(k, []); at.get(k).push(r); }
  const done = new Set();
  let n = 0;
  for (const r0 of tun) {
    if (done.has(r0)) continue;
    let line = r0.p.slice();
    const members = [r0];
    done.add(r0);
    // grow at both ends while exactly one other unused tunnel way continues there
    for (let grew = true; grew;) {
      grew = false;
      for (const front of [false, true]) {
        const p = front ? line[0] : line[line.length - 1], next = (at.get(key(p)) || []).filter((r) => !done.has(r));
        if (next.length !== 1) continue;
        const r = next[0], pts = key(r.p[0]) === key(p) ? r.p : r.p.slice().reverse();
        line = front ? [...pts.slice().reverse(), ...line.slice(1)] : [...line, ...pts.slice(1)];
        members.push(r); done.add(r); grew = true;
      }
    }
    // an end is a portal where an ordinary road goes on from it; else the tunnel runs on past the
    // edge of the imported roads (the Letenský tunel's Letná end) and that end is no portal
    // (an ordinary road within 4.5 m: the importer does not always keep the shared node)
    const roadEnd = (p) => roads.some((r) => !r[flag] && r.p?.length > 1 && r.p.some((q) => Math.abs(q[0] - p[0]) < 4.5 && Math.abs(q[1] - p[1]) < 4.5 && Math.hypot(q[0] - p[0], q[1] - p[1]) < 4.5));
    line.open = [roadEnd(line[0]), roadEnd(line[line.length - 1])];
    for (const r of members) r.way = line;
    n++;
  }
  return n;
}

// m past each track's centre that the track zone reaches (#538): where the rails tilt with the street, the street
// within it is their plane; beyond it the street keeps the survey's own shape, shifted to meet it (src/groundDraw.js
// flushDtm). Half the track bed (2.7 m): carried 3 m out, the plane dropped the street 10 cm where the lidar drops 5
// (Klárov, line 23 s 2856).
export const TRACK_ZONE = 1.4;

export class Profile {
  // The track profile is the top of rail (src/heights.js), built offline (#480, #276 step 2): the line data's
  // `heights` every 2 m (tools/line_heights.py: every sample has one, the surface plus the style's lift where no
  // source does), the spans the route runs on a bridge, those with a deck (`spans`, `realDecks`) and the roads under it
  // (`underpasses`, tools/line_structures.py). `lift(s, lateral)`: the rails' height over the bed (`lift`,
  // tools/track_styles.py), `lateral` m across from our track: the other track's own (`liftBack`, #584) on it, linear
  // between the two as heightAt.
  // Until #480 the page computed a surface profile here at every load (166-505 ms) and threw it away wherever the build
  // had a height, over 99 % of the route.
  constructor(route, data, lift = () => 0, dtm = null, terrain = null, liftBack = lift) {
    const step = (this.step = 2);
    this._lift = lift;
    this._liftBack = liftBack;
    const n = (this.n = Math.ceil(route.length / step) + 1);
    Object.assign(this, { route, terrain, dtm, tunnels: data.tunnels || [] });
    const h = data.heights;
    const z = resampleHeights(h.path, h.step, n, step);
    if (z.some(Number.isNaN)) throw new Error(`line ${data.line} data has samples without a height: built before #480, rebuild it (tools/rebuild.py)`);
    const ranges = data.heightSource?.path || [];
    this.source = Array.from(z, (_, i) => ranges.find((r) => i * step >= r[0] && i * step <= r[1])?.[2] ?? 'data');
    this.bridges = data.spans;
    this.realDecks = data.realDecks;
    this.ramps = data.ramps || []; // (the parts of the spans on a walled ramp, no void under the track, #549)
    this.clearances = data.underpasses;
    this.backOff = null;
    // the opposite track across the street (its offset, left > 0, and height at each sample, from the build): the
    // cross-section between the two tracks is linear, level beyond them (heightAt). Where either track has no
    // height the cross-section is level, and it fades in and out over FADE m.
    if (h.backOff) {
      const off = resampleHeights(h.backOff, h.step, n, step), zb = resampleHeights(h.backZ, h.step, n, step);
      const ok = (i) => !Number.isNaN(off[i]) && !Number.isNaN(zb[i]);
      const FADE = 10, dz = new Float32Array(n);
      for (let i = 0; i < n; i++) {
        if (!ok(i)) continue;
        let j = i;
        while (j + 1 < n && ok(j + 1)) j++;
        for (let k = i; k <= j; k++) dz[k] = (zb[k] - z[k]) * Math.min(1, (k - i) * step / FADE, (j - k) * step / FADE);
        i = j;
      }
      this.backOff = off;
      this.backDz = dz;
      // where the build tilts the rails with the street (`crossLevel`, tools/cross_level.py, #538), the street past
      // the outer track continues the rails' tilt to the edge of the track zone (TRACK_ZONE); elsewhere it is level
      const C = data.crossLevel;
      if (C?.path) {
        const t = new Float32Array(n);
        for (let i = 0; i < n; i++) {
          const k = Math.round(i * step / C.step);
          t[i] = k < C.path.length ? C.path[k] * C.unit / 1.5 : 0; // (the fall to the left, + = the left lower)
        }
        this.tilt = t;
      }
    }
    this.z = z;
    this.grades = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const a = Math.max(0, i - 3), b = Math.min(n - 1, i + 3);
      this.grades[i] = (z[b] - z[a]) / ((b - a) * step || 1);
    }
  }

  _interp(arr, s) {
    const f = Math.max(0, Math.min(this.n - 1.001, s / this.step));
    const i = Math.floor(f), t = f - i;
    return arr[i] * (1 - t) + arr[i + 1] * t;
  }

  height(s) { return this._interp(this.z, s); }
  // top of rail `lateral` m across from our track (left > 0): ours, the opposite track's where the build gave its
  // cross-section, linear between the two (#197), level beyond, or the rails' tilt to the edge of the track zone
  // where they tilt with the street (#538)
  heightAt(s, lateral = 0) {
    const z = this._interp(this.z, s);
    if (!this.backOff || !lateral) return z;
    const o = this.backOff[Math.max(0, Math.min(this.n - 1, Math.round(s / this.step)))];
    if (!(Math.abs(o) > 0.5)) return z;
    const dz = this._interp(this.backDz, s), u = lateral / o;
    const t = this.tilt ? this._interp(this.tilt, s) : 0;
    // (past the outer track: level, or the rails' tilt up to TRACK_ZONE m where they tilt with the street)
    const past = u < 0 ? lateral : u > 1 ? lateral - o : 0;
    const beyond = t && past ? -t * Math.sign(past) * Math.min(Math.abs(past), TRACK_ZONE) : 0;
    return z + dz * Math.max(0, Math.min(1, u)) + beyond;
  }
  lift(s, lateral = 0) {
    const a = this._lift(s);
    if (!lateral || !this.backOff || this._liftBack === this._lift) return a;
    const o = this.backOff[Math.max(0, Math.min(this.n - 1, Math.round(s / this.step)))];
    if (!(Math.abs(o) > 0.5)) return a;
    return a + (this._liftBack(s) - a) * Math.max(0, Math.min(1, lateral / o));
  }
  // the opposite track's offset across from ours at s (left > 0), 0 where the build gave none
  backOffset(s) {
    const o = this.backOff ? this.backOff[Math.max(0, Math.min(this.n - 1, Math.round(s / this.step)))] : 0;
    return Math.abs(o) > 0.5 ? o : 0;
  }
  // which track `lateral` m across from ours lies nearer: the other direction's (true) or ours (#584)
  onBack(s, lateral) {
    if (!this.backOff || !lateral) return false;
    const o = this.backOff[Math.max(0, Math.min(this.n - 1, Math.round(s / this.step)))];
    return Math.abs(o) > 0.5 && lateral / o > 0.5;
  }
  grade(s) { return this._interp(this.grades, s); }
  // the street's fall to the left in the track zone where the rails tilt with it (#538), else 0
  tiltAt(s) { return this.tilt ? this._interp(this.tilt, s) : 0; }

  onBridge(s) {
    return this.bridges.some(([a, b]) => s > a - 4 && s < b + 4);
  }
  // on a ramp of a span (onBridge's 4 m past a span's end included where the ramp reaches it)
  onRamp(s) {
    return this.ramps.some(([a, b]) => s > a - (this.bridges.some(([x]) => Math.abs(x - a) < 0.5) ? 4 : 0) && s < b + (this.bridges.some(([, y]) => Math.abs(y - b) < 0.5) ? 4 : 0));
  }
  // well inside a bridge span (more than 8 m from its ends) and at least 3 m above the ground under
  // it: what lies here in 2D is on the road underneath (a junction at a bridge end is a real one for
  // the tram, and so is a road crossing a culvert "bridge" 1.2 m below the rails, s 5816 on line 17)
  overBridge(s) {
    if (!this.bridges.some(([a, b]) => s > a + 8 && s < b - 8)) return false;
    const p = this.route.at(s), zg = (this.dtm ? this.dtm.heightAt(p.x, p.y) : null) ?? this.terrain.height(p.x, p.y);
    return this.height(s) - zg > 3;
  }
}

// Our route's tunnels through rock, judged on the terrain grid (10 x 15 m): an OSM tunnel with the lidar ground more
// than 8 m over the track on average (the Vyšehrad tunnel; not a covered stretch under a station or a bridge). The
// hill stays whole over the track there and src/structures.js draws the vault and the portals. (Retaining walls were
// invented here too, where the grid rose over 1.5 m beside the track: up to 21.5 m at the Vyšehrad tunnel's mouths.
// The ground file has the survey's and Geoportál's walls, tools/wall_lines.py, and they went, #765.)
export function rockTunnels(T, route, profile) {
  // (the grid itself, not T.height: the ground file's lookup answers that near the route, useGroundLookup below)
  const grid = new Grid(T.x0, T.y0, T.dx, T.dy, T.nx, T.ny, T.h);
  return (profile.tunnels || []).filter(([a, b]) => {
    let acc = 0, n = 0;
    for (let s = a; s <= b; s += 4) { const q = route.at(s); acc += grid.height(q.x, q.y) - profile.height(s); n++; }
    return n && acc / n > 8;
  });
}

// Combined ground function used by all scenery: near the route (and on its bridges)
// the track profile wins, so rails, platforms and poles sit exactly on the track.
// Surveyed street surfaces from the Prague DTM (tools/dtm.py): areas with a height on every
// vertex. Triangulated once; `heightAt(x, y)` returns the ground-level (level 0) surface height
// where an area covers the point (roads and tram areas win over the rest), else null.
// `covered(x, y)` tells whether the DTM describes the street there at all.
// drawn DTM surfaces stand this much above their surveyed height (no z-fighting between classes)
import { ROAD_BELOW, BED_BELOW, resampleHeights } from './heights.js';

export const DTM_LIFT = { road: 0.03, parking: 0.03, cycle: 0.035, tram: 0.035, sidewalk: 0.05, island: 0.05, median: 0.05, platform: 0.06, paved: 0.04, stairs: 0.05, green: 0.02, rail: 0.02, water: 0.01 };
// m between the points of a deck's outline its inside takes its heights from (DtmSurface: ringZ)
const RING_STEP = 2;
// level 1+ surfaces that carry traffic: what cars and walkers on a bridge stand on
const DECK = new Set(['deck', 'road', 'tram', 'paved', 'sidewalk', 'cycle', 'island', 'parking']);
// `lookup`: the prebuilt ground's (src/groundFile.js, #509). The ground level is not triangulated here: its heights,
// classes and cover are the drawn ground's; its areas keep their outlines (kerbs, crossings, review). The structures'
// surfaces (level 1+: bridge decks and the streets on them) are triangulated: the decks are laid to the track profile.
// (The ground level's own triangulation, Delaunay flips and the finer mesh near the tracks went with the layers, #510.)
export class DtmSurface {
  constructor(dtm, terrain, THREE, lookup) {
    this.terrain = terrain;
    this.lookup = lookup;
    this.deckGrid = new TriIndex(); // level 1: bridge decks and the streets on them
    this.areas = [];
    // underground areas (a road tunnel's floor: the Vyšehrad tunnel) are not drawn, but their outlines
    // tell the tunnel's width and where its road and footway are
    this.under = dtm.areas.filter((a) => a.l < 0 && a.r?.length > 2).map((a) => ({ c: a.c, ring: a.r }));
    for (const [sourceId, a] of dtm.areas.entries()) {
      if (a.l < 0) continue; // metro and other underground levels
      const fill = (ring) => {
        // missing heights: neighbours on the ring, else the terrain
        for (let i = 0; i < ring.length; i++) {
          if (ring[i][2] !== null) continue;
          let z = null;
          for (let k = 1; k < ring.length && z === null; k++) z = ring[(i + k) % ring.length][2] ?? ring[(i - k + ring.length) % ring.length][2];
          ring[i][2] = z ?? terrain.height(ring[i][0], ring[i][1]);
        }
        return ring;
      };
      // ground-level outlines cut into equal pieces of at most 4 m: neighbours share an edge's ends, so
      // they get the same points on it, and the 5 m split below never adds a point on one side only
      // (one area's midpoint, moved to the track profile by flushDtm, opened a seam to the other:
      // line 17's street seams over 3 cm 415 with the street model's shared 4 m grid, 675 without, #21)
      // (each piece keeps its edge's kerb flag, tools/kerbs.py)
      const cut = (ring, k) => {
        if (a.l !== 0) return [ring, k];
        const out = [], ko = [];
        ring.forEach((p, i) => {
          const q = ring[(i + 1) % ring.length], n = Math.max(1, Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) / 4));
          const at = (u) => [p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, p[2] + (q[2] - p[2]) * u];
          for (let j = 0; j < n; j++) { out.push(j ? at(j / n) : p); ko.push(k?.[i] ?? 0); }
        });
        return [out, k ? ko : null];
      };
      const [outer, k0] = cut(fill(a.r), a.k?.[0]), hk = (a.h || []).map((h, j) => cut(fill(h), a.k?.[j + 1]));
      const holes = hk.map((h) => h[0]), kerbs = a.k ? [k0, ...hk.map((h) => h[1])] : null;
      if (outer.length < 3) continue;
      // a river or pond is level: its outline takes the heights of both banks (the embankment's top)
      if (a.c === 'water') {
        const zs = outer.map((p) => p[2]).sort((u, v) => u - v), zw = zs[Math.floor(zs.length * 0.1)];
        for (const p of [...outer, ...holes.flat()]) p[2] = zw;
      }
      if (a.l === 0) {
        this.areas.push({ c: a.c, l: a.l, ring: outer, holes, mesh: [], kerbs, sourceId, t: a.t, g: a.g, s: a.s });
        continue;
      }
      const v2 = (r) => r.map((p) => new THREE.Vector2(p[0], p[1]));
      const all = [...outer, ...holes.flat(), ...(a.trk && a.tri && a.p ? a.p : [])];
      // A deck a track drives (`trk`: its strip of a deck, its own body; tools/zps_decks.py _strips) comes with the
      // triangles of its outline's corners and of the points on the rails along each track's axis (`tri`, numbers into
      // `all`; `p`, the points) and is linear in them: its corners lie on the rails every 3 m, and read from every point of the outline (ringZ, below) its end's points outweighed its sides' within
      // 2 m of an end on a grade, the surface off the rails by the grade times the distance (Libeňský most, 6.2 %: 7 cm
      // under and then 7 cm over at each joint, #1134). The triangulation here drops a corner on a line between its
      // neighbours, which those corners are: the build's are constrained Delaunay.
      let tri = null;
      if (a.trk && a.tri?.length >= 3 && a.tri.every((i) => i >= 0 && i < all.length)) {
        tri = [];
        for (let i = 0; i + 2 < a.tri.length; i += 3) tri.push([a.tri[i], a.tri[i + 1], a.tri[i + 2]]);
      }
      const lin = tri !== null;
      if (!lin) try { tri = THREE.ShapeUtils.triangulateShape(v2(outer), holes.map(v2)); } catch { continue; }
      const area = { c: a.c, l: a.l, ring: outer, holes, mesh: [], kerbs, sourceId, t: a.t, g: a.g, s: a.s, trk: lin };
      // on a structure: a long deck outline (the Modřany estakáda's track bed runs from the foot of
      // one ramp to the other) must not be spanned by long triangles; inner points take the height
      // of the outline nearby: its points every RING_STEP m, linear along each edge between its corners. (Of the
      // corners alone, a long sloping deck stood flat round each pair of them and stepped between: the Magistrála's
      // ramp by Hlavní nádraží, line 9, 149 m with corners 11.5 m apart, climbed in steps of 0-12 %, #1018)
      const dense = [];
      for (const r of [outer, ...holes]) {
        r.forEach((p, i) => {
          const q = r[(i + 1) % r.length], n = Math.max(1, Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) / RING_STEP));
          for (let j = 0; j < n; j++) dense.push([p[0] + (q[0] - p[0]) * j / n, p[1] + (q[1] - p[1]) * j / n, p[2] + (q[2] - p[2]) * j / n]);
        });
      }
      const ringZ = (x, y) => {
        let sw = 0, sz = 0;
        for (const v of dense) { const d2 = (v[0] - x) ** 2 + (v[1] - y) ** 2, w = 1 / (d2 * d2 + 1e-3); sw += w; sz += w * v[2]; }
        return sz / sw;
      };
      for (const [i, j, k] of tri) {
        const p = all[i], q = all[j], r = all[k];
        // render mesh: split to <= 5 m edges, linear between the surveyed vertices (the survey's own
        // meaning; averaging the surveyed points inside roads doubled their bumps, #21)
        const n0 = area.mesh.length;
        if (a.c !== 'roof') this._split(p, q, r, lin ? false : ringZ, area.mesh);
        else area.mesh.push([p, q, r]);
        // (decks by reference: src/groundDraw.js flushDtm lays the decks of our bridges to the track profile afterwards)
        if (a.l >= 1 && DECK.has(a.c)) for (let m = n0; m < area.mesh.length; m++) this.deckGrid.add(area.mesh[m], a.l, a.c);
      }
      this.areas.push(area);
    }
    this.deckGrid.freeze();
  }
  // Crossings may gain vertices after track heights are known; lookups must use the drawn mesh.
  // (the decks': the ground level has no triangles here, #510)
  reindexGround() {
    const decks = new TriIndex();
    for (const a of this.areas) for (const tri of a.mesh) if (a.l >= 1 && DECK.has(a.c)) decks.add(tri, a.l, a.c);
    decks.freeze();
    if (this.sealed) decks.seal();
    this.deckGrid = decks;
  }

  // The load is done and the survey's vertices final (flushDtm, the deck moves and fitDtmToMouths change
  // their heights after the index is built, and lookups read them live until then): the triangles' terms
  // copied into typed arrays for the lookups of the simulation (#245: the ground level's lookup, the file's since
  // #510, was ~22 % of a seeded run).
  seal() {
    if (this.sealed) return;
    this.deckGrid.seal();
    this.sealed = true;
  }
  _hit(x, y) {
    const t = this._hitTri(x, y);
    return t ? t.z : null;
  }
  // DTM area class at (x, y) ('road', 'sidewalk', ...), or null
  classAt(x, y) {
    const t = this._hitTri(x, y);
    return t ? t.c : null;
  }
  // (the ground level: one level 0 in the file's partition, no overlaps to choose from)
  _hitTri(x, y) { return this.lookup.survey(x, y); }
  // longest-edge bisection down to maxEdge m edges (thin carriageway slivers stay cheap)
  _split(p, q, r, ground, out, depth = 0, maxEdge = 5) {
    const len = (a, b) => {
      const l = Math.hypot(a[0] - b[0], a[1] - b[1]);
      return l > maxEdge ? l : 0;
    };
    const l0 = len(p, q), l1 = len(q, r), l2 = len(r, p);
    const e = Math.max(l0, l1, l2);
    if (e === 0 || depth >= 16) { out.push([p, q, r]); return; }
    if (l1 === e) [p, q, r] = [q, r, p];
    else if (l2 === e) [p, q, r] = [r, p, q];
    // now p-q is the longest edge
    const x = (p[0] + q[0]) / 2, y = (p[1] + q[1]) / 2;
    const zl = (p[2] + q[2]) / 2;
    // (ground: a function = its height, false = linear)
    const m = [x, y, (typeof ground === 'function' ? ground(x, y) : null) ?? zl];
    this._split(p, m, r, ground, out, depth + 1, maxEdge);
    this._split(m, q, r, ground, out, depth + 1, maxEdge);
  }
  // top of a surveyed surface on a structure (bridge deck, level 1+) over (x, y), or null: the one
  // nearest to `ref` (within `tol`) when given, else the highest level-1 surface (then any level); with `min`, only
  // a surface at or over it that is no roof (the deck a way on a bridge lies on, makeGround().way)
  deckAt(x, y, ref = null, tol = Infinity, cls = null, min = null) {
    const ix = this.deckGrid, k = ix.at(x, y);
    if (k < 0) return null;
    let best = null, score = Infinity;
    const f = ix.flat;
    if (f) {
      // (sealed: the same terms from typed arrays, the same arithmetic in the same order; #245)
      for (let n = ix.start[k], end = ix.start[k + 1]; n < end; n++) {
        const id = ix.ids[n], o = id * 10, l = ix.val[id];
        if (cls && ix.classOf(id) !== cls) continue;
        const d = f[o + 9];
        if (Math.abs(d) < 1e-9) continue;
        const dx = x - f[o + 4], dy = y - f[o + 5];
        const w1 = (f[o] * dx + f[o + 1] * dy) / d;
        const w2 = (f[o + 2] * dx + f[o + 3] * dy) / d;
        const w3 = 1 - w1 - w2;
        if (w1 < -1e-6 || w2 < -1e-6 || w3 < -1e-6) continue;
        const z = w1 * f[o + 6] + w2 * f[o + 7] + w3 * f[o + 8];
        if (min !== null && (z < min || ix.classOf(id) === 'roof')) continue;
        const sc = ref !== null ? Math.abs(z - ref) : (l === 1 ? 0 : 1e4) - z;
        if (sc < score && (ref === null || sc <= tol)) { best = z; score = sc; }
      }
      return best;
    }
    for (let n = ix.start[k], end = ix.start[k + 1]; n < end; n++) {
      const id = ix.ids[n], t = ix.tris[id], p = t[0], q = t[1], r = t[2], l = ix.val[id];
      if (cls && ix.classOf(id) !== cls) continue;
      const d = (q[1] - r[1]) * (p[0] - r[0]) + (r[0] - q[0]) * (p[1] - r[1]);
      if (Math.abs(d) < 1e-9) continue;
      const w1 = ((q[1] - r[1]) * (x - r[0]) + (r[0] - q[0]) * (y - r[1])) / d;
      const w2 = ((r[1] - p[1]) * (x - r[0]) + (p[0] - r[0]) * (y - r[1])) / d;
      const w3 = 1 - w1 - w2;
      if (w1 < -1e-6 || w2 < -1e-6 || w3 < -1e-6) continue;
      const z = w1 * p[2] + w2 * q[2] + w3 * r[2];
      if (min !== null && (z < min || ix.classOf(id) === 'roof')) continue;
      const sc = ref !== null ? Math.abs(z - ref) : (l === 1 ? 0 : 1e4) - z;
      if (sc < score && (ref === null || sc <= tol)) { best = z; score = sc; }
    }
    return best;
  }
  heightAt(x, y) {
    const t = this._hitTri(x, y);
    return t ? t.z : null;
  }
  surfaceAt(x, y) { return this._hitTri(x, y); }
  // class of the underground (level < 0) area at (x, y), or null
  classUnder(x, y) {
    for (const a of this.under) {
      let inside = false;
      const r = a.ring;
      for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
        if ((r[i][1] > y) !== (r[j][1] > y) && x < ((r[j][0] - r[i][0]) * (y - r[i][1])) / (r[j][1] - r[i][1]) + r[i][0]) inside = !inside;
      }
      if (inside) return a.c;
    }
    return null;
  }
  covered(x, y) { return this.lookup.covered(x, y); }
}

// Triangles of the surveyed areas by 3 m cell, for the height and deck lookups. The triangles are
// the areas' own mesh triangles by reference (src/groundDraw.js flushDtm moves their heights afterwards: flush with
// the tracks, bridge decks, tunnel mouths; the lookups see that), numbered in one list, each with a
// value (rank or level) and a class. The cells' triangle numbers lie in one Int32Array (`ids`), cell
// k's from start[k] to start[k + 1]. (It was 10 m cells, each entry a new [p, q, r, value, class]
// array: 4.8 M of them on line 17, ~250 MB, and ~100 triangles tested per lookup; now ~20.)
// (Only the decks' index is one since #510; whether the survey is about at all is the ground file's lookup's `covered`, its own
// 10 m cells, src/groundWorker.js: the 10 m cover set this kept went unread, #707.)
const TRI_CELL = 3;
class TriIndex {
  constructor() {
    this.tris = [];
    this.vals = [];
    this.clsIds = [];
    this.classes = [];
    this.classId = new Map();
    this.box = []; // per triangle its cells' range ix0, ix1, iy0, iy1, while building
  }

  add(t, val, c) {
    const id = this.tris.length;
    this.tris.push(t);
    this.vals.push(val);
    if (!this.classId.has(c)) { this.classId.set(c, this.classes.length); this.classes.push(c); }
    this.clsIds.push(this.classId.get(c));
    const ax = t[0][0], ay = t[0][1], bx = t[1][0], by = t[1][1], cx = t[2][0], cy = t[2][1];
    const x0 = Math.min(ax, bx, cx), x1 = Math.max(ax, bx, cx), y0 = Math.min(ay, by, cy), y1 = Math.max(ay, by, cy);
    this.box.push(Math.floor(x0 / TRI_CELL), Math.floor(x1 / TRI_CELL), Math.floor(y0 / TRI_CELL), Math.floor(y1 / TRI_CELL));
  }

  // after the last add: the compact form. The cells' triangles are counted and placed on a grid over all
  // the triangles' cells (typed arrays, dropped after), each cell's in the order added, as a list per cell
  // did (a Map of growing lists: ~1 s per index on line 17, built twice at load, #244)
  freeze() {
    const b = this.box, nt = b.length / 4;
    let gx0 = Infinity, gx1 = -Infinity, gy0 = Infinity, gy1 = -Infinity;
    for (let i = 0; i < b.length; i += 4) {
      if (b[i] < gx0) gx0 = b[i]; if (b[i + 1] > gx1) gx1 = b[i + 1];
      if (b[i + 2] < gy0) gy0 = b[i + 2]; if (b[i + 3] > gy1) gy1 = b[i + 3];
    }
    const W = nt ? gx1 - gx0 + 1 : 0, H = nt ? gy1 - gy0 + 1 : 0, at = new Int32Array(W * H + 1);
    let n = 0;
    for (let i = 0; i < b.length; i += 4) {
      for (let ix = b[i]; ix <= b[i + 1]; ix++) for (let iy = b[i + 2]; iy <= b[i + 3]; iy++) at[(ix - gx0) * H + iy - gy0]++;
      n += (b[i + 1] - b[i] + 1) * (b[i + 3] - b[i + 2] + 1);
    }
    // (cell numbers by grid order; at[] becomes each cell's fill position)
    this.cells = new Map(); // key -> cell number
    const starts = [];
    let o = 0;
    for (let g = 0; g < W * H; g++) {
      const c = at[g];
      if (!c) continue;
      this.cells.set((Math.floor(g / H) + gx0) * 100003 + (g % H) + gy0, starts.length);
      starts.push(o);
      at[g] = o;
      o += c;
    }
    starts.push(o);
    this.start = Int32Array.from(starts);
    this.ids = new Int32Array(n);
    for (let i = 0, id = 0; id < nt; i += 4, id++) {
      for (let ix = b[i]; ix <= b[i + 1]; ix++) for (let iy = b[i + 2]; iy <= b[i + 3]; iy++) this.ids[at[(ix - gx0) * H + iy - gy0]++] = id;
    }
    this.val = Float32Array.from(this.vals);
    this.cls = Uint8Array.from(this.clsIds);
    this.box = this.vals = this.clsIds = null;
  }

  // per triangle: q1-r1, r0-q0, r1-p1, p0-r0, r0, r1, pz, qz, rz and the determinant, as the lookups compute them
  seal() {
    const n = this.tris.length, f = new Float64Array(n * 10);
    for (let i = 0; i < n; i++) {
      const [p, q, r] = this.tris[i], o = i * 10;
      f[o] = q[1] - r[1]; f[o + 1] = r[0] - q[0]; f[o + 2] = r[1] - p[1]; f[o + 3] = p[0] - r[0];
      f[o + 4] = r[0]; f[o + 5] = r[1]; f[o + 6] = p[2]; f[o + 7] = q[2]; f[o + 8] = r[2];
      f[o + 9] = (q[1] - r[1]) * (p[0] - r[0]) + (r[0] - q[0]) * (p[1] - r[1]);
    }
    this.flat = f;
  }

  // the cell number at (x, y), or -1
  at(x, y) { return this.cells.get(Math.floor(x / TRI_CELL) * 100003 + Math.floor(y / TRI_CELL)) ?? -1; }

  classOf(id) { return this.classes[this.cls[id]]; }
}

export function makeGround(route, terrain, profile, dtm = null) {
  // nearest route position, refined from the 4 m samples by projecting onto the tangent
  // (without this, heights read from the profile step by 4 m x gradient)
  const near = (x, y) => {
    const n = route.nearest(x, y);
    if (!n) return null;
    const p = route.at(n.s);
    const s = Math.max(0, Math.min(route.length, n.s + (x - p.x) * p.hx + (y - p.y) * p.hy));
    const q = route.at(s);
    return { s, d: Math.hypot(x - q.x, y - q.y), l: (y - q.y) * q.hx - (x - q.x) * q.hy }; // (l: left > 0)
  };
  return {
    terrain,
    profile,
    route,
    dtm,
    // ground height at an arbitrary point; `deck` marks things that are part of a bridge of our
    // route (on it: the deck; without the flag: the ground under the bridge, where the roads below are)
    // (next to the track: the ground under the OSM road ribbons, which are drawn 0.12 m over it, so the
    // road meets the rail heads at the track's surface level: src/heights.js)
    at(x, y, deck = false) {
      const n = near(x, y), under = (n) => profile.heightAt(n.s, n.l) - profile.lift(n.s, n.l) - ROAD_BELOW;
      if (n && profile.onBridge(n.s)) {
        if (deck && n.d < 22) return under(n);
        return (dtm ? dtm.heightAt(x, y) : null) ?? terrain.height(x, y);
      }
      if (n && n.d < 4) return under(n);
      // surveyed street surface (DTM) where it exists
      const zd = dtm ? dtm.heightAt(x, y) : null;
      if (zd !== null) return zd;
      if (n && n.d < 9) {
        const zt = under(n);
        // blend from track level to terrain over 4..9 m
        const k = (n.d - 4) / 5;
        return zt * (1 - k) + terrain.height(x, y) * k;
      }
      return terrain.height(x, y);
    },
    // (surface(x, y), the top of the street as drawn at ground level, where cars and walkers stand:
    // useGroundLookup below gives it, from the ground file's lookup)
    // top of a bridge surface as drawn (a surveyed deck nearest to `ref`, else the deck of our
    // route's bridge), or null
    deckSurface(x, y, ref = null) {
      const z = dtm ? dtm.deckAt(x, y, ref, ref === null ? Infinity : 4) : null;
      if (z !== null) return z + 0.02;
      const n = near(x, y);
      return n && n.d < 22 && profile.onBridge(n.s) ? profile.heightAt(n.s, n.l) - profile.lift(n.s, n.l) - 0.012 : null;
    },
    // height function of an OSM way (its ribbon is drawn 0.12 above): ground level, or on a bridge
    // the deck it lies on, else a straight span between the ground at its two ends. Its chain's ends: the build's from the
    // end of the load (wayEnds, tools/network.py heights, #682), so Start's traffic reads no lookup past the window
    // (#658); during the load each call reads its own, as the world is built
    way(line, isBridge, isTunnel = false) {
      if (isTunnel) {
        // a road tunnel (line: the whole chain of its ways, chainTunnels): graded along its length
        // between its two portals (below the hill in between). A portal's height is the approach
        // road's: the lowest ground within 12 m out of the mouth (the lidar at the mouth itself is
        // often the hill face above it; per way, the inner ends took the hill top: Letenský tunel)
        const acc = [0];
        for (let i = 1; i < line.length; i++) acc.push(acc[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
        const L = acc[acc.length - 1] || 1;
        const portal = (p, q) => {
          const dx = p[0] - q[0], dy = p[1] - q[1], l = Math.hypot(dx, dy) || 1;
          let z = Infinity;
          for (let d = 0; d <= 12; d += 3) z = Math.min(z, this.at(p[0] + (dx / l) * d, p[1] + (dy / l) * d));
          return z;
        };
        // (an end cut off by the edge of the imported roads (line.open false) is deep under the hill)
        const deep = (p) => this.at(p[0], p[1]) - 8;
        const [oa, ob] = line.open || [true, true];
        const [ha, hb] = this._ends(line, () => [oa ? portal(line[0], line[1]) : deep(line[0]), ob ? portal(line[line.length - 1], line[line.length - 2]) : deep(line[line.length - 1])]);
        return (x, y) => {
          let best = Infinity, s = 0;
          for (let i = 1; i < line.length; i++) {
            const a = line[i - 1], b = line[i], ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey || 1e-9;
            const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / l2));
            const d = (a[0] + ex * t - x) ** 2 + (a[1] + ey * t - y) ** 2;
            if (d < best) { best = d; s = acc[i - 1] + (acc[i] - acc[i - 1]) * t; }
          }
          return ha + ((hb - ha) * s) / L;
        };
      }
      if (!isBridge) return (x, y) => this.at(x, y);
      // a bridge (line: the whole chain of its ways): a span along its length between the ground at
      // its abutments, and on it the surveyed deck near that height, else the Mosty 3D model's top
      // (footways on bridge pieces sagged towards the river: the span of the piece ended mid-river).
      // A line that reads no models (the tiles draw them, #1145) takes the decks the build found on the tiles' models
      // (builtWays), and where they carry nothing the survey's own deck by the models' rule: the lowest from 3 m under
      // the span to 15 m over it, 1.5 m or more over the ground (a road lay 2 m over the tracks under its bridge on line
      // 9, s 21032: the span between its ends, 4.6 m under the deck the survey has there)
      const acc = [0];
      for (let i = 1; i < line.length; i++) acc.push(acc[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
      const L = acc[acc.length - 1] || 1, a = line[0], b = line[line.length - 1];
      // (an end cut off by the edge of the imported roads (line.open false, mid-river) takes the other's)
      const [oa, ob] = line.open || [true, true];
      const [ha, hb] = this._ends(line, () => {
        let ha = this.at(a[0], a[1]), hb = this.at(b[0], b[1]);
        if (!oa && ob) ha = hb;
        else if (oa && !ob) hb = ha;
        else if (!oa && !ob) ha = hb = Math.max(ha, hb); // (both: one of them is likely mid-river)
        return [ha, hb];
      });
      // (the build's decks, builtWays: this chain's own points)
      const built = !!this.model?.fromBuild, model = built ? this.model.along(line) : this.model;
      return (x, y) => {
        let best = Infinity, s = 0;
        for (let i = 1; i < line.length; i++) {
          const p = line[i - 1], q = line[i], ex = q[0] - p[0], ey = q[1] - p[1], l2 = ex * ex + ey * ey || 1e-9;
          const t = Math.max(0, Math.min(1, ((x - p[0]) * ex + (y - p[1]) * ey) / l2));
          const d = (p[0] + ex * t - x) ** 2 + (p[1] + ey * t - y) ** 2;
          if (d < best) { best = d; s = acc[i - 1] + (acc[i] - acc[i - 1]) * t; }
        }
        const span = ha + ((hb - ha) * s) / L, zg = this.at(x, y);
        const lo = Math.max(span - 3, zg + 1.5);
        // (the build's decks where the models carry the way; past them the survey's)
        let m = model?.size ? model.deckAt(x, y, span, zg + 1.5) : null;
        if (m === null && (built || !model?.size)) m = dtm?.deckAt(x, y, lo, 18, null, lo) ?? null;
        const d = this.deckSurface(x, y, (m ?? span) + 0.12);
        if (d !== null) return d - 0.12;
        return m !== null ? m : Math.max(span, zg); // (never under the ground)
      };
    },
    wayEnds: new Map(), // (a bridge's or road tunnel's chain -> the heights at its two ends: the build's, src/main.js)
    _ends(line, read) { return this.wayEnds.get(line) ?? read(); },
    // height of a track (its rails' foot) at (x, y): within 6 m of our route, ours and the opposite
    // one (4.5 m apart on the Modřany corridor), the track profile across the street (heightAt, #197: the
    // opposite track's own heights where the build gives them); elsewhere the ground or deck. The
    // drawn tracks and the trams on them both use it (the oncoming trams read the raw survey 4.2-4.8 m
    // off our track and jumped up to 3.4 m between Nádraží Braník and Čechova čtvrť). Once the world is built, near a
    // drawn track the track's own height answers instead (src/world.js, #655: this one stepped where the opposite track
    // leaves our route by 6 m)
    trackAt(x, y) {
      const n = near(x, y);
      return n && n.d < 6 ? profile.heightAt(n.s, n.l) : this.at(x, y, true);
    },
    // deck height if (x, y) is on one of the route's bridges, else null
    deckAt(x, y) {
      const n = near(x, y);
      return n && n.d < 22 && profile.onBridge(n.s) ? profile.heightAt(n.s, n.l) : null;
    },
    // ground at a route position with lateral offset (left > 0)
    atRoute(s, lateral) {
      if (Math.abs(lateral) < 9 || profile.onBridge(s)) return profile.heightAt(s, lateral);
      const o = route.offset(s, lateral);
      return this.at(o.x, o.y);
    },
  };
}

// The prebuilt ground's lookup answers the ground's height reads (#509): the survey's (DtmSurface's lookup) and the
// terrain's, so ground.at is the drawn ground, but at a track: next to our tracks it keeps the track's surface level that
// the OSM road ribbons meet the rail heads at (src/heights.js ROAD_BELOW), and at another track's bed off the survey it
// is the same, from the file's bed (BED_BELOW under that level): main lowered the terrain under every track for this,
// and the file's bed under a ribbon put it 0.11 m over the rail heads (line 37: 31 -> 55 places). Cars and walkers
// (ground.surface) stand on the survey as drawn (the file's is not lifted: no DTM_LIFT), else on an OSM ribbon's top as
// before. The terrain grid's and the layers' answers where the file has no ground (past its box).
export function useGroundLookup(ground, lk) {
  const at = ground.at.bind(ground), th = ground.terrain.height.bind(ground.terrain);
  ground.lookup = lk;
  ground.terrain.height = (x, y) => lk.height(x, y) ?? th(x, y);
  ground.at = (x, y, deck = false) => {
    const zb = deck ? null : lk.bedOffSurvey(x, y);
    return zb !== null ? zb + BED_BELOW - ROAD_BELOW : at(x, y, deck);
  };
  ground.surface = (x, y) => { const t = ground.dtm?.surfaceAt(x, y); return t ? t.z : ground.at(x, y) + 0.12; };
  // (the surveyed deck as drawn over (x, y) where the ground under it is no place for a cover or a hydrant, the water or
  // ground the survey has no surface of; null elsewhere: under a viaduct over a street the point stays on the street,
  // the survey's points have no height to tell by, #1138)
  ground.deckOver = (x, y) => {
    const d = ground.dtm, t = d?.surfaceAt(x, y);
    if (!d || (t && t.c !== 'water')) return null;
    const z = d.deckAt(x, y);
    return z === null ? null : z + 0.02;
  };
  ground.later = (x, y, fn) => lk.g.later(x, y, fn); // (once (x, y)'s tile holds its lookup: src/groundFile.js)
}
