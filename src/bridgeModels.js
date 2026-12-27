// SPDX-License-Identifier: AGPL-3.0-or-later
// Bridge edges (#1573). Work along each complete pavement boundary, in its own direction, before
// assigning bays by their centres and posts by their feet. The tile on the other side of a seam
// need not be held. Local x follows the path, y is up. Dimensions in metres, estimated from photos.
import * as THREE from 'three';
import { Solid } from './solids.js';
import { LampSolid, register, COLD, lampMaterial } from './lampModels.js';

const UP = [0, 1, 0], Z = [0, 0, 1], O = [0, 0, 0];
const IRON = 0x507264, CAP = 0x789688, BRONZE = 0x37534c;
const STONE = 0xa18b7e, BASE = 0x665954, LIGHT = 0xc4b3a5;
const STEEL = 0x8c9798, WHITE = 0xe9e9e6;
const circle = (x, y, r, n) => Array.from({ length: n + 1 }, (_, i) =>
  [x + r * Math.cos(i * 2 * Math.PI / n), y + r * Math.sin(i * 2 * Math.PI / n)]);

function star(s, x, y, r) {
  const rim = Array.from({ length: 10 }, (_, j) => {
    const a = j * Math.PI / 5, d = j % 2 ? r * 0.42 : r;
    return [x + d * Math.sin(a), y + d * Math.cos(a), 0];
  });
  for (let j = 0; j < rim.length; j++) {
    const a = rim[j], b = rim[(j + 1) % rim.length];
    s.tri(a, b, [x, y, -0.07]).tri(b, a, [x, y, 0.07]);
  }
}

// The pipe starts inside the existing overhead mast. The two hooks face along the pavement.
function pendants(far) {
  const s = new LampSolid(), n = far ? 4 : 8;
  s.paint(0xffffff).tube([0, -1.6, 0], [0, 2.85, 0], 0.105, 0.057, n, 1);
  if (!far) {
    for (const y of [-1.25, -0.5, 0.68, 0.95, 1.94, 2.36, 2.57])
      s.turned(O, UP, [[0.08, y - 0.08], [0.16, y], [0.16, y + 0.05], [0.08, y + 0.09]], 6, 0);
    s.paint(0xffedb5);
    star(s, 0, 2.99, 0.24);
  }
  for (const k of [-1, 1]) {
    const x = k * 1.1;
    s.paint(0xffffff).pipe((far ? [[0, 0.77], [0.45, 1.51], [1.1, 1.57], [1.1, 0.74]] :
      [[0, 0.77], [0.09, 1.06], [0.24, 1.32], [0.44, 1.51], [0.75, 1.63], [1.1, 1.65], [1.1, 0.74]])
      .map(([u, v]) => [u * k, v]), 0.043, far ? 3 : 6);
    if (!far) {
      s.pipe(circle(k * 0.7, 1.46, 0.125, 9), 0.018, 4);
      s.turned([x, 0, 0], UP, [[0.14, 0.6], [0.23, 0.68], [0.09, 0.77], [0.12, 0.97], [0.045, 1.2]], n);
    } else s.tube([x, 0.59, 0], [x, 0.8, 0], 0.2, 0.07, n);
    s.shining([x, 0.43, 0], () => s.paint(0xf6edd5).turned([x, 0, 0], UP, far ?
      [[0, 0.19], [0.24, 0.43], [0.14, 0.64]] : [[0, 0.19], [0.17, 0.25], [0.24, 0.41], [0.22, 0.55], [0.14, 0.64]], n, 0));
  }
  return s;
}

function column(far) {
  const s = new LampSolid(), n = far ? 4 : 8;
  s.tube([0, -1.6, 0], [0, 0.42, 0], 0.18, 0.18, n)
    .tube([0, 1.05, 0], [0, 1.25, 0], 0.25, 0.16, n, 3);
  if (!far) for (const k of [-1, 1]) s.box([k * 0.16, 0.73, 0], [0.042, 0.67, 0.08]);
  return s.shining([0, 0.73, 0], () => s.paint(0xf3edda).tube([0, 0.42, 0], [0, 1.05, 0], 0.15, 0.15, n));
}

function shortHead(far, length) {
  const s = new LampSolid();
  s.tube([0, -1.6, 0], [0, 0.25, 0], 0.097, 0.088, far ? 4 : 7, 1);
  s.box([length / 2, 0.18, 0], [length, 0.085, 0.18]);
  return s.shining([length - 0.19, 0.12, 0], () => s.paint(0xf7f5eb).box([length - 0.19, 0.12, 0], [0.38, 0.05, 0.17], 'y+'));
}

register({ pendants, column, short: (far) => shortHead(far, 0.85), flat: (far) => shortHead(far, 0.5) });

// A repeat between two posts. Lower edges sit a little into the paving. Drop the fine tracery
// at distance but keep the open backing, the outline of each circle and the shadow under the coping.
function bay(style, far) {
  const s = new Solid();
  const rail = (y, h, depth, colour) => s.paint(colour).box([0, y, 0], [1, h, depth], 'x- x+');
  const bar = (x, from, to, w, d, colour) => s.paint(colour).box([x, (from + to) / 2, 0], [w, to - from, d], 'y+ y-');
  if (style === 'iron') {
    rail(0.13, 0.1, 0.14, IRON); rail(1.09, 0.09, 0.16, CAP);
    bar(-0.49, -0.04, 1.1, 0.045, 0.18, BRONZE);
    // Flatten the iron straps on the face. The instance is stretched to roughly three metres.
    const n = far ? 10 : 24;
    const ring = (rx, ry) => circle(0, 0.61, ry, n).slice(0, -1).map(([x, y]) => [x * rx / ry, y, 0]);
    s.paint(BRONZE).band(ring(0.153, 0.445), ring(0.131, 0.382));
    for (const k of [-1, 1]) {
      bar(k * 0.38, 0.17, 1.06, 0.022, 0.065, IRON);
      if (far) continue;
      for (let j = 0; j < 5; j++) bar(k * (0.18 + j * 0.044), 0.17, 1.06, 0.009, 0.034, IRON);
      for (const h of [-1, 1]) {
        const path = [[0.45, 0.02], [0.39, 0.21], [0.25, 0.36], [0.17, 0.34], [0.13, 0.23], [0.18, 0.16], [0.23, 0.21]];
        for (let j = 1; j < path.length; j++) {
          const at = ([x, y]) => [k * x, 0.61 + h * y];
          s.paint(CAP).bar(at(path[j - 1]), at(path[j]), 0.023);
        }
      }
    }
    if (!far) {
      rail(0.23, 0.032, 0.08, CAP); rail(0.995, 0.034, 0.08, CAP);
      s.paint(IRON).band(ring(0.12, 0.35), ring(0.111, 0.325));
      for (let i = 0; i < 12; i++) {
        const a = i * Math.PI / 6;
        s.bar([0, 0.61], [0.115 * Math.sin(a), 0.61 + 0.34 * Math.cos(a)], 0.011);
      }
    }
  } else if (style === 'balusters') {
    rail(0.08, 0.23, 0.39, BASE); rail(1.04, 0.14, 0.41, STONE);
    if (!far) {
      rail(0.2, 0.07, 0.34, STONE); rail(0.94, 0.08, 0.32, BASE);
      rail(1.11, 0.035, 0.43, LIGHT);
    }
    for (let j = 0; j < 6; j++) {
      const x = (j + 0.5) / 6 - 0.5;
      if (far) s.paint(STONE).quad([x - 0.048, 0.18, 0], [x + 0.048, 0.18, 0], [x + 0.05, 1, 0], [x - 0.05, 1, 0]);
      else {
        const baluster = new Solid().paint(j % 3 === 1 ? 0x998276 : STONE).turned(O, UP,
          [[0.143, 0.23], [0.095, 0.31], [0.075, 0.4], [0.144, 0.56], [0.152, 0.7], [0.092, 0.79], [0.148, 0.91]], 6, 0);
        // Keep the turned baluster round at the usual bay pitch.
        for (let i = 0; i < baluster.pos.length; i += 3) baluster.pos[i] = x + baluster.pos[i] / 2.35;
        const offset = s.pos.length / 3;
        s.pos.push(...baluster.pos); s.nor.push(...baluster.nor); s.col.push(...baluster.col);
        for (const i of baluster.idx) s.idx.push(i + offset);
      }
    }
  } else if (style === 'panels' || style === 'inserts' || style === 'lattice') {
    const c = style === 'panels' ? 0x968c7e : style === 'lattice' ? 0x947f72 : 0xb7ac9f;
    rail(1.05, 0.16, 0.4, c); rail(0.055, 0.21, 0.33, BASE);
    if (style === 'panels') {
      rail(0.55, 0.9, 0.24, c);
      bar(-0.47, 0.12, 1, 0.068, 0.36, BASE);
    } else if (style === 'inserts') {
      bar(-0.29, 0.14, 1, 0.42, 0.3, c);
      for (const y of [0.42, 0.72]) s.paint(BASE).box([0.21, y, 0], [0.58, 0.07, 0.09]);
      if (!far) for (const x of [0.02, 0.2, 0.38]) bar(x, 0.14, 1, 0.014, 0.045, BASE);
    } else {
      bar(-0.46, 0.14, 1, 0.08, 0.33, c);
      for (let i = 0; i < 4; i++) {
        const x = -0.31 + i * 0.23;
        for (const k of [-1, 1]) s.paint(c).bar([x - k * 0.1, 0.15], [x + k * 0.1, 0.98], 0.052);
      }
    }
    if (!far) rail(1.13, 0.037, 0.43, LIGHT);
  } else if (style === 'recesses') {
    // The survey already has the wall body. A bevel with a recessed centre masks only its inner face.
    rail(1.24, 0.07, 0.08, STEEL);
    bar(-0.46, 1, 1.23, 0.05, 0.045, STEEL);
    if (!far) {
      rail(1.075, 0.04, 0.04, STEEL);
      const rim = (w, h, z) => [[-w, -h + 0.1], [-w + 0.1, -h], [w - 0.1, -h], [w, -h + 0.1],
        [w, h - 0.1], [w - 0.1, h], [-w + 0.1, h], [-w, h - 0.1]].map(([x, y]) => [x, y + 0.51, z]);
      s.paint(0xcbc1aa).band(rim(0.46, 0.4, 0.18), rim(0.385, 0.355, 0.158));
      s.paint(0x918a7c).fan(rim(0.385, 0.355, 0.158));
    }
  } else {
    const c = style === 'white' ? WHITE : style === 'bars' ? 0xa5a695 : STEEL;
    const h = style === 'white' ? 1.3 : 1.1;
    if (far) rail(h, 0.08, 0.075, c);
    else s.paint(c).tube([-0.5, h, 0], [0.5, h, 0], 0.045, 0.045, 8);
    rail(0.13, 0.065, 0.055, c);
    if (style === 'bars') rail(0.89, 0.06, 0.055, c);
    bar(-0.48, -0.04, h, 0.035, 0.072, c);
    const n = far ? 5 : style === 'white' ? 17 : 12;
    for (let i = 1; i < n; i++) {
      const x = i / n - 0.48;
      if (far) s.paint(c).bar([x, 0.13], [x, h], 0.022);
      else bar(x, 0.13, h, 0.012, 0.032, c);
    }
  }
  return s;
}

// Capped corner, straight stone post, concrete lamp block, pier end and mast fittings.
function detail(kind, far) {
  const s = new Solid();
  if (kind === 'hanger') {
    s.paint(0xbac0c0).tube([0, -0.5, 0], [0, 0.5, 0], 0.065, 0.065, far ? 3 : 6);
  } else if (kind === 'plate') {
    s.paint(WHITE).box([0, -0.21, 0], [0.78, 0.53, 0.36]);
    if (!far) {
      s.tube([0, -0.15, 0], [0, 0.12, 0], 0.18, 0.12, 6, 1);
      for (const x of [-0.28, 0.28]) s.paint(STEEL).tube([x, -0.18, -0.2], [x, -0.18, 0.2], 0.049, 0.049, 6, 3);
    }
  } else if (kind === 'post' || kind === 'cap') {
    const cap = kind === 'cap', w = cap ? 0.53 : 0.27;
    s.paint(STONE).box([0, 0.52, 0], [w, 1.16, 0.46]).paint(BASE).box([0, 1.07, 0], [w + 0.09, 0.14, 0.55]);
    if (!far) s.paint(BASE).box([0, 0.1, 0], [w + 0.12, 0.24, 0.56]);
    if (cap) {
      s.paint(LIGHT).box([0, 1.2, 0], [w, 0.13, 0.44]);
      s.paint(STONE).tube([0, 1.25, -0.22], [0, 1.25, 0.22], 0.255, 0.255, far ? 6 : 12, 3);
    }
  } else if (kind === 'pier') {
    s.paint(0xb7ac9f).box([0, 0, 0], [3.6, 2.26, 1.19]);
    if (!far) for (const k of [-1, 1]) {
      s.paint(STONE).box([2.35 * k, -0.75, 0], [1.1, 1, 0.8]);
      s.paint(BASE).ring([2.35 * k, -0.75, 0.405], Z, 0.41, 0.33, 18);
    }
  } else if (kind === 'block') {
    s.paint(0xbcb7aa).box([0, 0.55, 0], [1, 1.25, 0.95]);
    s.paint(0x958f82).box([0, 1.16, 0], [1.05, 0.11, 1]);
  } else if (kind === 'crest') {
    s.paint(BRONZE).tube([0, -0.6, 0], [0, 0.95, 0], 0.046, 0.02, 6, 1);
    s.pipe(circle(0, 0.41, 0.37, far ? 8 : 20), 0.043, far ? 3 : 5);
    if (!far) star(s.paint(0xb59555), 0, 0.42, 0.29);
  } else if (kind === 'foot') {
    s.paint(BRONZE).turned(O, UP, far ? [[0.28, 0], [0.17, 1.2]] :
      [[0.31, -0.05], [0.31, 0.13], [0.24, 0.21], [0.23, 0.7], [0.3, 0.85], [0.22, 0.95], [0.18, 1.2]], far ? 5 : 10, 1);
    if (!far) for (const h of [2.4, 4.7, 5.9, 6.35]) s.tube([0, h, 0], [0, h + 0.08, 0], 0.193, 0.185, 8, 3);
  } else if (kind === 'flare') {
    s.paint(STEEL).turned(O, UP, [[0.29, -0.03], [0.27, 0.11], [0.16, 0.27]], far ? 5 : 10, 1);
  } else return bay(kind, far);
  return s;
}

const shapes = new Map(), split = 42;
// Shared geometry and the deck's own weather material. NearBatches removes each set with its tile.
function instances(rows, material, near) {
  const out = [];
  for (const [kind, transforms] of rows) for (const far of [false, true]) {
    const name = `bridge:${kind}/${far ? 'far' : 'near'}`;
    if (!shapes.has(name)) shapes.set(name, detail(kind, far).geometry(name));
    const mesh = new THREE.InstancedMesh(shapes.get(name), material, transforms.length);
    mesh.name = name;
    mesh.userData.part = 'decks';
    transforms.forEach((matrix, i) => mesh.setMatrixAt(i, matrix));
    near.add(mesh, name, 1.1, false, far ? { from: split } : { to: split });
    out.push(mesh);
  }
  return out;
}

// Axis distance s, l positive to the left. Keep a single grade at tile boundaries, even if a
// triangle straddles the boundary and only the other tile owns its centre.
function frame(r) {
  const [x, y, x1, y1] = r.axis, d = Math.hypot(x1 - x, y1 - y), u = (x1 - x) / d, v = (y1 - y) / d;
  const grade = (s) => {
    let i = 1;
    while (i < r.level.length - 1 && s > r.level[i][0]) i++;
    const [a, z] = r.level[i - 1], [b, w] = r.level[i];
    return z + (s - a) * (w - z) / (b - a);
  };
  return { ...r, u, v, grade, at: (s, l, z = grade(s)) => [x + u * s - v * l, y + v * s + u * l, z],
    local: (a, b) => [(a - x) * u + (b - y) * v, (b - y) * u - (a - x) * v] };
}

// Read only deck surfaces. A sparse metre index of their top edges lets a foot take the
// nearest segment's interpolated height. A path under the bridge never counts as its top.
function pavement(deck, box, paths) {
  const { header: h, at, end, buf } = deck, A = new Float32Array(buf, at, (end - at) >> 2);
  const from = (i) => [A[i] + h.o[0], A[i + 1] + h.o[1], A[i + 2] + h.o[2]];
  const edges = new Map(), walls = [], key = (x, y) => Math.floor(x / 4) * 65536 + Math.floor(y / 4);
  let i = 0;
  h.runs.forEach(([n], k) => {
    const stop = i + n * 3, cls = h.classes?.[k];
    if ((cls === 'sidewalk' || cls === 'paved') && paths.some((p) => p.left)) {
      for (; i < stop; i += 9) {
        const points = [from(i), from(i + 3), from(i + 6)];
        for (let j = 0; j < 3; j++) {
          const a = points[j], b = points[(j + 1) % 3], index = key(a[0], a[1]);
          if (!edges.has(index)) edges.set(index, []);
          edges.get(index).push([a, b]);
        }
      }
    } else if (cls === 'wall' && paths.some((p) => p.profile === 'recesses')) {
      // Only the horizontal top faces of a generic parapet: one pair per edge, from
      // tools/tile_decks.py parapet_tris. Read the actual corners even where a tile splits a pair.
      for (; i < stop; i += 9) {
        const a = from(i), b = from(i + 3), c = from(i + 6);
        if (Math.abs(b[2] - c[2]) < 0.002 && Math.abs(a[2] - b[2]) < 0.25 &&
            Math.abs(Math.hypot(b[0] - c[0], b[1] - c[1]) - 0.3) < 0.002) walls.push([a, b, c]);
      }
    }
    i = stop;
  });
  const foot = ([x, y, z]) => {
    if (Math.min(x - box[0], box[2] - x, y - box[1], box[3] - y) < 3) return z;
    let best = 0.6 ** 2, height = null;
    const k = key(x, y);
    for (const col of [-65536, 0, 65536]) for (const row of [-1, 0, 1]) {
      for (const [a, b] of edges.get(k + col + row) || []) {
        const dx = b[0] - a[0], dy = b[1] - a[1], t = THREE.MathUtils.clamp(((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1);
        const d = (a[0] + t * dx - x) ** 2 + (a[1] + t * dy - y) ** 2;
        if (d >= best) continue;
        const h = a[2] + (b[2] - a[2]) * t;
        if (Math.abs(h - z) < 0.4) { best = d; height = h; }
      }
    }
    return height;
  };
  return { foot, walls };
}

const mid = (a, b, t = 0.5) => a.map((v, i) => v + (b[i] - v) * t);
const distance = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);

// The arch's outer chord, the paired circular bosses and the cooler strip along the truss.
// A separate layer on the existing concrete silhouette. No point lights.
function arches(r, own, out) {
  if (!r.arches) return;
  const s = new LampSolid();
  for (const k of [-1, 1]) for (const [lo, hi, depth] of r.arches) {
    const run = k > 0 ? r.left[0] : r.right[0];
    const pos = (t, top = false) => {
      const m = lo + t * (hi - lo), j = run.findIndex(([a]) => a >= m);
      const [a, l] = run[j - 1], [b, w] = run[j];
      return r.at(m, l + (w - l) * (m - a) / (b - a) + k * 0.39, r.grade(m) - (top ? 0.46 : 0.97 + depth * (2 * t - 1) ** 2));
    };
    const vec = (p) => [p[0], p[2], -p[1]], normal = [-k * r.v, 0, -k * r.u];
    const n = Math.round((hi - lo) / r.pitch);
    for (let i = 0; i < n; i++) {
      const a = pos(i / n), b = pos((i + 1) / n), c = pos(i / n, true), d = pos((i + 1) / n, true);
      if (!own(mid(a, b))) continue;
      s.paint(IRON).tube(vec(a), vec(b), 0.27, 0.27, 6).tube(vec(c), vec(d), 0.21, 0.21, 5);
      s.paint(BRONZE).tube(vec(a), vec(c), 0.09, 0.09, 4).tube(vec(i % 2 ? a : b), vec(i % 2 ? d : c), 0.08, 0.08, 4);
      const lit = (a) => new THREE.Vector3(...vec(a)).addScaledVector(new THREE.Vector3(...normal), 0.215);
      s.shining([], () => s.paint(CAP).tube(lit(c), lit(d), 0.025, 0.025, 3), COLD);
      for (const t of [0.39, 0.61]) {
        const p = new THREE.Vector3(...vec(mid(a, b, t))).addScaledVector(new THREE.Vector3(...normal), 0.28);
        s.paint(BRONZE).ring(p, normal, 0.16, 0.087, 9);
      }
    }
  }
  if (s.triangles) {
    const mesh = new THREE.Mesh(s.geometry('bridge:arch'), lampMaterial());
    mesh.name = 'bridge:arch'; mesh.userData = { part: 'decks', own: true };
    out.push(mesh);
  }
}

// The upper chord is already in the cut shell. Fit just the network of tension rods,
// descending to the strip between the two clearance envelopes (road and rail). Each
// crosses its neighbour in elevation, with the plates and bolts only at the near level.
function hangers(r, own, put, place) {
  if (!r.hangers) return;
  const { ends: [a, b], pairs, lateral, crown } = r.hangers, pitch = (b - a) / (pairs - 1);
  const gap = (s) => r.hangers.origin + r.hangers.drift * s;
  for (const k of [-1, 1]) for (let j = 0; j < pairs; j++) {
    const s = a + pitch * j;
    // Alternate the rake. The first and last stay turn into the arch, never beyond its ends.
    const delta = Math.min(4, j + 1, pairs - j);
    const i = j + (j + delta >= pairs || (j % 2 && j >= delta) ? -delta : delta);
    const t = a + pitch * i;
    const end = crown.findIndex(([d]) => d >= t), p = crown[end - 1], q = crown[end];
    const [, half, top] = mid(p, q, (t - p[0]) / (q[0] - p[0]));
    const A = r.at(s, gap(s) + k * lateral, r.grade(s) + 0.29);
    const B = r.at(t, gap(t) + k * half, top);
    if (own(A)) put('plate', A, r.u, r.v);
    if (!own(mid(A, B))) continue;
    const start = new THREE.Vector3(A[0], A[2], -A[1]), stop = new THREE.Vector3(B[0], B[2], -B[1]);
    const d = stop.clone().sub(start), scale = new THREE.Vector3(1, d.length(), 1);
    place('hanger', new THREE.Matrix4().compose(start.lerp(stop, 0.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()), scale));
  }
}

// Attach to the actual masts, including supports placed where there was no archive light record.
// Keep the survey's arms and ropes in buildOverhead. A lamp from the quay below stays on that quay.
export function bridgeLights(paths, lamps, masts, put) {
  const claimed = new Set(), heads = [], sources = [];
  for (const r of paths) {
    if (!r.head) continue;
    const inside = (x, y, z) => {
      const [s, l] = r.local(x, y);
      if (r.mastRange && (s < r.mastRange[0] || s > r.mastRange[1])) return false;
      if (s < r.level[0][0] - 1 || s > r.level.at(-1)[0] + 1 || Math.abs(z - r.grade(s)) > 1.5) return false;
      const runs = l > 0 ? r.left : r.right;
      return runs.some((run) => s >= run[0][0] - 1 && s <= run.at(-1)[0] + 1 &&
        Math.abs(l) <= Math.max(...run.map((q) => Math.abs(q[1]))) + 1);
    };
    for (const p of masts.values()) {
      if (!inside(p.x, p.y, p.zg)) continue;
      const [s, l] = r.local(p.x, p.y), along = Math.atan2(r.u, r.v) * 180 / Math.PI;
      if (Math.abs(l) < 3.5) continue;
      const matches = lamps.filter((q) => Math.hypot(q.x - p.x, q.y - p.y) < 1.7 && Math.abs(q.gz - p.zg) < 1.6);
      if (r.head === 'column' && !matches.length) continue;
      if (r.minOffset && Math.abs(l) < r.minOffset) continue;
      for (const q of matches) claimed.add(q);
      const heading = along + (r.head === 'pendants' ? 0 : Math.sign(l) * 90);
      const paint = { pendants: BRONZE, lantern: BRONZE, flat: WHITE, short: 0x383c41, column: 0x525b50 }[r.head];
      heads.push({ ...matches[0], mast: [p.x, p.y], gz: p.zg, heading, lamp: r.head, lampBy: 'bridge', paint, day: true });
      sources.push({ crossing: r.id, mast: [p.x, p.y], lamp: r.head, records: matches.map((q) => q.id) });
      const base = [p.x, p.y, r.grade(s)];
      if (r.head === 'lantern' || r.head === 'pendants') put('foot', base, r.u, r.v);
      if (r.head === 'lantern') put('crest', [p.x, p.y, p.zg + Math.max(8.5, p.stood) + 2.98], r.u, r.v);
      if (r.head === 'twin' || r.head === 'quad') {
        const pier = (l > 0 ? r.left : r.right).some((run) => run.some(([m, , kind]) => kind === 'pier' && Math.abs(m - s) < 1.8));
        put('flare', [p.x, p.y, base[2] + (r.head === 'twin' ? 1.2 : pier ? 1.1 : 0)], r.u, r.v);
      }
    }
    for (const q of lamps) {
      if (claimed.has(q) || !inside(q.x, q.y, q.gz)) continue;
      const [s, l] = r.local(q.x, q.y);
      // A dense row of points classified as pole lights converges into the track envelope.
      // Keep the hanger rhythm there, never stand unverified street columns in the tram's path.
      if (r.hangers && s > r.hangers.ends[0] - 1 && s < r.hangers.ends[1] + 1 && Math.abs(l) < r.hangers.lateral) claimed.add(q);
      else if (r.standalone && s >= r.standalone[0] && s <= r.standalone[1] && q.lamp !== 'none') {
        claimed.add(q);
        heads.push({ ...q, lamp: r.head, lampBy: 'bridge', day: true, heading: Math.atan2(r.u, r.v) * 180 / Math.PI + Math.sign(l) * 90 });
      }
    }
  }
  return { lamps: [...lamps.filter((r) => !claimed.has(r)), ...heads], sources };
}

export function bridgeModels(records, deck, box, material, near, lamps, masts) {
  const rows = new Map(), runs = [], gaps = [], meshes = [], paths = records.map(frame);
  const own = ([x, y]) => x >= box[0] && y >= box[1] && x < box[2] && y < box[3];
  const place = (kind, matrix) => {
    if (!rows.has(kind)) rows.set(kind, []);
    rows.get(kind).push(matrix);
  };
  const put = (kind, [x, y, z], u, v, rise = 0) => {
    const d = Math.hypot(u, v);
    place(kind, new THREE.Matrix4().set(u, 0, v / d, x, rise, 1, 0, z, -v, 0, u / d, -y, 0, 0, 0, 1));
  };
  const { foot, walls } = pavement(deck, box, paths);
  const post = (kind, point, r) => {
    const z = foot(point);
    if (z === null) return;
    if (kind === 'block') {
      // The handrail ends against a block centred on the mast, even where the survey
      // has a short widening of the pavement under it.
      for (const p of masts.values()) {
        if (Math.hypot(p.x - point[0], p.y - point[1]) < 1.15 && Math.abs(p.zg - z) < 1.4) {
          put(kind, [p.x, p.y, r.grade(r.local(p.x, p.y)[0])], r.u, r.v);
          return;
        }
      }
    }
    put(kind, [point[0], point[1], z], r.u, r.v);
  };
  const span = (style, a, b) => put(style, mid(a, b), b[0] - a[0], b[1] - a[1], b[2] - a[2]);
  for (const r of paths) {
    const { profile, pitch } = r;
    if (profile === 'recesses') {
      // The owner of the horizontal triangle draws its handrail. Inward is positive local z.
      for (const [a, b, c] of walls) {
        const [s, l] = r.local(...mid(a, b));
        if (s < r.level[0][0] - 1 || s > r.level.at(-1)[0] + 2 || Math.abs(l) > 85 || Math.abs(a[2] - 1 - r.grade(s)) > 0.6) continue;
        const dx = (c[0] - b[0]) / 2, dy = (c[1] - b[1]) / 2;
        const p = [a[0] + dx, a[1] + dy, a[2] - 1], q = [b[0] + dx, b[1] + dy, b[2] - 1];
        const d = distance(p, q);
        if (d < 0.05) continue;
        const reverse = (q[1] - p[1]) * dx < (q[0] - p[0]) * dy;
        const n = Math.max(1, Math.round(d / pitch));
        for (let j = 0; j < n; j++) span(profile, mid(p, q, reverse ? (j + 1) / n : j / n), mid(p, q, reverse ? j / n : (j + 1) / n));
      }
      continue;
    }
    for (const side of ['left', 'right']) for (const run of r[side]) {
      const offset = (side === 'left' ? -1 : 1) * (['white', 'bars', 'steel', 'iron'].includes(profile) ? 0.075 : 0.17);
      const points = run.map(([s, l]) => r.at(s, l + offset));
      for (let j = 1; j < points.length; j++) {
        const a = points[j - 1], b = points[j], d = distance(a, b), n = Math.max(1, Math.round(d / pitch));
        let count = 0;
        for (let i = 0; i < n; i++) {
          const p = mid(a, b, i / n), q = mid(a, b, (i + 1) / n);
          p[2] = r.grade(r.local(...p)[0]); q[2] = r.grade(r.local(...q)[0]);
          const start = i === 0 && run[j - 1][2], end = i === n - 1 && run[j][2];
          if (own(mid(p, q))) {
            const h = foot(p), z = foot(q);
            if (h === null || z === null) { gaps.push({ id: r.id, side, at: p, reason: 'outside fitted pavement' }); continue; }
            p[2] = h; q[2] = z;
            span(profile, p, q);
            count++;
          }
          if (own(p) && (start || profile === 'balusters')) post(start || 'post', p, r);
          if (j === points.length - 1 && i === n - 1 && own(q) && (end || profile === 'balusters')) post(end || 'post', q, r);
        }
        if (count) runs.push({ id: r.id, side, from: run[j - 1][0], to: run[j][0], profile, count });
      }
    }
    arches(r, own, meshes);
    hangers(r, own, put, place);
  }
  const lights = bridgeLights(paths, lamps, masts, put);
  meshes.push(...instances(rows, material, near));
  const path = paths.find((p) => p.path);
  const surface = path && ((x, y, z) => {
    const [s, l] = path.local(x, y);
    const runs = l > 0 ? path.left : path.right;
    return Math.abs(l) < 9 && Math.abs(z - path.grade(s)) < 0.35 &&
      runs.some((run) => s >= run[0][0] && s <= run.at(-1)[0]) ? path.path : null;
  });
  return { meshes, lamps: lights.lamps, surface, review: { records, runs, gaps, sources: lights.sources } };
}

export function paintRecords(records, lamps, supports) {
  const anchors = new Map(supports.filter((a) => a.kind === 'catenary_pole').map((a) => [a.id, { x: a.x, y: a.y, zg: a.gz }]));
  return bridgeLights(records.map(frame), lamps, anchors, () => {}).lamps.filter((r) => r.day);
}
