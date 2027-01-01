// SPDX-License-Identifier: AGPL-3.0-or-later
// The track pattern of a ground tile (tools/track_pattern.py, #1407) read and laid out for the beds' material, in the
// ground's worker (src/groundWorker.js) and only where the page asks for it (?bed=, src/trackSurface.js). The build has
// cut the pattern's borders into the triangles and says of each what it shows (its kind) and where its corners lie on
// their tracks, (d, s) m across and along: here nothing is searched for, only read. The section's format is in the
// tool's text; the two readers are held together by tools/test_track_pattern_page.py.
export const PLAIN = 1, JUNCTION = 2, AREA = 3; // a kind's mode: its own track's rows; those in a junction's setts; an area's field
const CLASSES = ['survey', 'bed', 'wall'];
export const NONE = 255;    // a bed vertex's layer: its colour alone
export const ASPHALT = 254; // the road's surface: its colour alone, as dark in the wet as the road
export const NO_RAIL = 99;  // m: a place with no (second) rail near it

const unzig = (u) => (u % 2 ? -(u + 1) / 2 : u / 2);

// { kind: { class: per triangle its kind, 0 none }, kinds: [null, { mode, run, rails: [rail or -1, rail or -1] }], place(run, vertex): the index of
// its place, d, s (mm) } of a tile's blob, or null without a section. classes: { name: { tris } } as decoded; X, Y: the vertices' mm from
// the tile's north-west corner, north up (tools/ground_mesh.py encode: x and minus the second number)
export function readPattern(bytes, layout, classes, X, Y) {
  const about = layout.track;
  if (!about) return null;
  if (about.format !== 1) throw new Error(`track pattern of format ${about.format}, this page reads 1`);
  let off = bytes.length - about.bytes;
  const next = () => { let v = 0, mul = 1, b; do { b = bytes[off++]; v += (b & 0x7f) * mul; mul *= 128; } while (b >= 0x80); return v; };
  const kinds = [null], asks = [null];
  for (let i = 0; i < about.kinds; i++) {
    const mode = next(), run = next(), rails = mode === AREA ? [next() - 1, next() - 1] : [-1, -1], runs = [run];
    for (const r of rails) if (r >= 0 && !runs.includes(r >> 1)) runs.push(r >> 1);
    kinds.push({ mode, run, rails });
    asks.push(runs);
  }
  const kind = {};
  for (const c of CLASSES) {
    const n = layout.classes[c] || 0;
    if (!n) continue;
    const per = (kind[c] = new Uint16Array(n));
    for (let k = 0; k < n;) { const v = next(), m = next(); if (v) per.fill(v, k, k + m); k += m; }
  }
  // the places, each told from its triangle's other corners (the tool's predict(): the same sums in the same order)
  const nv = X.length, d = new Float64Array(about.places), s = new Float64Array(about.places);
  const at = Array.from({ length: about.runs }, () => new Map()), cos = new Float64Array(about.runs).fill(1), sin = new Float64Array(about.runs), last = new Int32Array(about.runs).fill(-1);
  let made = 0;
  for (const c of CLASSES) {
    const per = kind[c], tris = classes[c]?.tris;
    if (!per) continue;
    for (let t = 0; t < per.length; t++) {
      if (!per[t]) continue;
      for (const r of asks[per[t]]) {
        const own = at[r];
        let v0 = -1, v1 = -1, p0 = -1, p1 = -1; // (the first two corners that have a place)
        for (let e = 0; e < 3; e++) {
          const v = tris[3 * t + e], p = own.get(v);
          if (p === undefined) continue;
          if (v0 < 0) { v0 = v; p0 = p; } else if (v1 < 0) { v1 = v; p1 = p; }
        }
        for (let e = 0; e < 3; e++) {
          const v = tris[3 * t + e];
          if (own.has(v)) continue;
          let dv = 0, sv = 0;
          if (v0 >= 0) {
            if (v1 >= 0) {
              const ex = X[v1] - X[v0], ey = Y[v1] - Y[v0], fx = s[p1] - s[p0], fy = d[p1] - d[p0], a = ex * fx + ey * fy, b = ex * fy - ey * fx, h = Math.sqrt(a * a + b * b);
              if (h > 0) { cos[r] = a / h; sin[r] = b / h; }
            }
            const ex = X[v] - X[v0], ey = Y[v] - Y[v0];
            dv = d[p0] + Math.floor(sin[r] * ex + cos[r] * ey + 0.5);
            sv = s[p0] + Math.floor(cos[r] * ex - sin[r] * ey + 0.5);
          } else if (last[r] >= 0) { dv = d[last[r]]; sv = s[last[r]]; }
          d[made] = dv + unzig(next());
          s[made] = sv + unzig(next());
          own.set(v, made);
          last[r] = made;
          if (v0 < 0) { v0 = v; p0 = made; } else if (v1 < 0) { v1 = v; p1 = made; }
          made++;
        }
      }
    }
  }
  if (made !== about.places || off !== bytes.length) throw new Error(`track pattern: ${made} places of ${about.places}, ${bytes.length - off} bytes over`);
  return { kind, kinds, at, d, s, nv };
}

// The tile's meshes (src/groundWorker.js meshes) with the beds' laid out for their material: each bed vertex once for each kind of triangle round it, with
// `track` (d, s), `layer` and `rails` (its (d, s) from the two rails its triangle has, each as the left one of its track; NO_RAIL for none), and the street of a
// junction's area taken into the bed's mesh as setts. m.tri: per triangle its place in `of`; m.from: per vertex the tile's own. of: { cls, t, name } per triangle.
// look: { layers: { style: layer }, colours: per layer [r, g, b] or null for the ground's, setts: [r, g, b], street, bed: the groups' numbers }
export function layPattern(ms, pattern, of, look) {
  const out = [], take = [];
  const grey = look.layers.setts_grey;
  const add = (to, m, tris) => {
    for (const k of tris) {
      const t = m.tri[k], n = pattern.kind[of.cls[t]]?.[of.t[t]] || 0, q = pattern.kinds[n], area = q?.mode === AREA;
      const style = m.group === look.street ? 'setts' : of.name[t];
      let layer = q ? look.layers[style] ?? NONE : style === 'embedded' ? ASPHALT : NONE;
      if (q && (style === 'setts' ? q.mode !== PLAIN : area && style === 'embedded')) layer = grey;
      const base = (n * 256 + layer) * 2 + (m.group === look.street ? 1 : 0), own = layer < ASPHALT ? look.colours[layer] : null;
      for (let e = 0; e < 3; e++) {
        const v = m.idx[3 * k + e], key = base * 0x2000000 + v;
        let i = to.made.get(key);
        if (i === undefined) {
          to.made.set(key, i = to.layer.length);
          to.pos.push(m.pos[3 * v], m.pos[3 * v + 1], m.pos[3 * v + 2]);
          to.nor.push(m.nor[3 * v], m.nor[3 * v + 1], m.nor[3 * v + 2]);
          const c = own || (m.group === look.street ? look.setts : null);
          if (c) to.col.push(c[0], c[1], c[2]); else to.col.push(m.col[3 * v], m.col[3 * v + 1], m.col[3 * v + 2]);
          to.layer.push(layer);
          const w = m.from[v], p = q ? pattern.at[q.run].get(w) : -1;
          if (q) to.track.push(pattern.d[p] / 1000, pattern.s[p] / 1000); else to.track.push(0, 0);
          for (const r of q ? q.rails : [-1, -1]) {
            if (r < 0) { to.rails.push(area ? NO_RAIL : 0, 0); continue; }
            const g = pattern.at[r >> 1].get(w);
            to.rails.push(pattern.d[g] / 1000 * (r & 1 ? 1 : -1), pattern.s[g] / 1000);
          }
        }
        to.idx.push(i);
      }
    }
  };
  let bed = null;
  for (const m of ms) {
    if (m.group === look.bed) { bed = m; continue; }
    if (m.group === look.street) {
      const stay = [], go = [];
      for (let k = 0; k < m.tri.length; k++) { const n = pattern.kind[of.cls[m.tri[k]]]?.[of.t[m.tri[k]]] || 0; (n ? go : stay).push(k); }
      if (go.length) {
        take.push([m, go]);
        const idx = new Uint32Array(3 * stay.length);
        stay.forEach((k, i) => { idx[3 * i] = m.idx[3 * k]; idx[3 * i + 1] = m.idx[3 * k + 1]; idx[3 * i + 2] = m.idx[3 * k + 2]; });
        out.push({ ...m, idx });
        continue;
      }
    }
    out.push(m);
  }
  if (bed || take.length) {
    const to = { pos: [], nor: [], col: [], layer: [], track: [], rails: [], idx: [], made: new Map() };
    if (bed) add(to, bed, bed.tri.keys());
    for (const [m, go] of take) add(to, m, go);
    out.push({ group: look.bed, pos: new Float32Array(to.pos), nor: new Float32Array(to.nor), col: new Float32Array(to.col), cls: null, idx: new Uint32Array(to.idx),
      track: new Float32Array(to.track), layer: new Uint8Array(to.layer), rails: new Float32Array(to.rails) });
  }
  return out;
}
