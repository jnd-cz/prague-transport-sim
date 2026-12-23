// SPDX-License-Identifier: AGPL-3.0-or-later
// Small solids gathered into one indexed geometry with a colour per vertex (#1234): the street's models built in code
// (src/supportModels.js, src/signalModels.js) are each one draw call, however many tubes and boxes they are made of.
// Metres, y up. A colour is a shade the material's or the instance's own colour multiplies; white takes it whole.
import * as THREE from 'three';

const V = (p) => (p.isVector3 ? p : new THREE.Vector3(p[0], p[1], p[2]));
const _c = new THREE.Color();

export class Solid {
  constructor() { this.pos = []; this.nor = []; this.col = []; this.idx = []; this.rgb = [1, 1, 1]; }

  // the colour of what is added next (0xrrggbb, sRGB)
  paint(hex) { _c.set(hex); this.rgb = [_c.r, _c.g, _c.b]; return this; }

  vertex(p, n) {
    this.pos.push(p.x, p.y, p.z); this.nor.push(n.x, n.y, n.z); this.col.push(...this.rgb);
    return this.pos.length / 3 - 1;
  }

  // corners anticlockwise as seen from the side it faces
  quad(a, b, c, d) {
    const A = V(a), B = V(b), C = V(c), D = V(d), n = C.clone().sub(A).cross(D.clone().sub(B)).normalize();
    const i = this.vertex(A, n);
    this.vertex(B, n); this.vertex(C, n); this.vertex(D, n);
    this.idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
    return this;
  }

  tri(a, b, c) { return this.fan([a, b, c]); }

  // a flat convex face, its corners anticlockwise as seen from the side it faces
  fan(points) {
    const P = points.map(V), n = P[1].clone().sub(P[0]).cross(P[2].clone().sub(P[0])).normalize(), i0 = this.pos.length / 3;
    for (const p of P) this.vertex(p, n);
    for (let i = 1; i + 1 < P.length; i++) this.idx.push(i0, i0 + i, i0 + i + 1);
    return this;
  }

  // a flat band between two outlines of as many corners each, the outer first, anticlockwise as seen
  band(outer, inner) {
    for (let i = 0; i < outer.length; i++) {
      const j = (i + 1) % outer.length;
      this.quad(outer[i], outer[j], inner[j], inner[i]);
    }
    return this;
  }

  // a round tube or a cone from a to b, radii ra and rb, n sides; `ends`: 0 open, 1 the end at b closed, 2 at a, 3 both
  tube(a, b, ra, rb = ra, n = 8, ends = 0) {
    const A = V(a), B = V(b), axis = B.clone().sub(A), l = axis.length(), u = axis.divideScalar(l), [s, t] = basis(u);
    const dir = [], tilt = (ra - rb) / l, k = 1 / Math.hypot(1, tilt);
    for (let i = 0; i <= n; i++) {
      const f = 2 * Math.PI * (i % n) / n;
      dir.push(s.clone().multiplyScalar(Math.cos(f)).addScaledVector(t, Math.sin(f)));
    }
    const i0 = this.pos.length / 3;
    for (const d of dir) {
      const nor = d.clone().addScaledVector(u, tilt).multiplyScalar(k);
      this.vertex(A.clone().addScaledVector(d, ra), nor);
      this.vertex(B.clone().addScaledVector(d, rb), nor);
    }
    for (let i = 0; i < n; i++) {
      const p = i0 + 2 * i;
      if (ra > 0) this.idx.push(p, p + 2, p + 1);
      if (rb > 0) this.idx.push(p + 1, p + 2, p + 3);
    }
    if (ends & 1 && rb > 0) this.disc(B, u, rb, n);
    if (ends & 2 && ra > 0) this.disc(A, u.clone().negate(), ra, n);
    return this;
  }

  // stacked tubes about the axis from `at` along `u`: profile [[r, h], ...] from the foot up; both ends closed where
  // their radius is not 0
  turned(at, u, profile, n = 8, ends = 3) {
    const A = V(at), U = V(u).clone().normalize();
    for (let i = 0; i + 1 < profile.length; i++) {
      const [r0, h0] = profile[i], [r1, h1] = profile[i + 1], a = A.clone().addScaledVector(U, h0);
      if (h1 - h0 < 1e-6) this.ring(a, U.clone().multiplyScalar(r0 > r1 ? 1 : -1), Math.max(r0, r1), Math.min(r0, r1), n);
      else this.tube(a, A.clone().addScaledVector(U, h1), r0, r1, n, (i === 0 ? ends & 2 : 0) | (i === profile.length - 2 ? ends & 1 : 0));
    }
    return this;
  }

  // a round pipe of radius r along `line`, [x, y] points on z 0, up on the left, over and down on the right: its joints
  // mitred, so that every piece keeps its thickness; both ends open. A joint of over 30 degrees shows as an edge.
  pipe(line, r, n = 8, z = 0) {
    const dir = line.slice(1).map((p, i) => { const l = Math.hypot(p[0] - line[i][0], p[1] - line[i][1]); return [(p[0] - line[i][0]) / l, (p[1] - line[i][1]) / l]; });
    const ring = (i, own) => {
      const a = dir[Math.max(0, i - 1)], b = dir[Math.min(dir.length - 1, i)], l = Math.hypot(a[0] + b[0], a[1] + b[1]), u = [(a[0] + b[0]) / l, (a[1] + b[1]) / l];
      const c = u[0] * a[0] + u[1] * a[1], k = r / c, d = c < Math.cos(Math.PI / 12) ? own : u;
      return Array.from({ length: n + 1 }, (_, j) => {
        const f = 2 * Math.PI * (j % n) / n, cos = Math.cos(f), sin = Math.sin(f);
        return this.vertex(new THREE.Vector3(line[i][0] - u[1] * k * cos, line[i][1] + u[0] * k * cos, z + r * sin), new THREE.Vector3(-d[1] * cos, d[0] * cos, sin));
      });
    };
    dir.forEach((d, i) => {
      const p = ring(i, d), q = ring(i + 1, d);
      for (let j = 0; j < n; j++) this.idx.push(p[j], p[j + 1], q[j], p[j + 1], q[j + 1], q[j]);
    });
    return this;
  }

  // a flat round face of n sides, seen from where u points
  disc(at, u, r, n = 12) {
    const C = V(at), U = V(u).clone().normalize(), [s, t] = basis(U), i0 = this.pos.length / 3;
    for (let i = 0; i < n; i++) {
      const f = 2 * Math.PI * i / n;
      this.vertex(C.clone().addScaledVector(s, r * Math.cos(f)).addScaledVector(t, r * Math.sin(f)), U);
    }
    for (let i = 1; i + 1 < n; i++) this.idx.push(i0, i0 + i, i0 + i + 1);
    return this;
  }

  // a flat ring between two radii, seen from where u points
  ring(at, u, r1, r0, n = 12) {
    if (r0 < 1e-6) return this.disc(at, u, r1, n);
    const C = V(at), U = V(u).clone().normalize(), [s, t] = basis(U), i0 = this.pos.length / 3;
    for (let i = 0; i <= n; i++) {
      const f = 2 * Math.PI * (i % n) / n, d = s.clone().multiplyScalar(Math.cos(f)).addScaledVector(t, Math.sin(f));
      this.vertex(C.clone().addScaledVector(d, r1), U); this.vertex(C.clone().addScaledVector(d, r0), U);
    }
    for (let i = 0; i < n; i++) { const p = i0 + 2 * i; this.idx.push(p, p + 2, p + 1, p + 1, p + 2, p + 3); }
    return this;
  }

  // a box about `at`, its size along x, y and z; `skip`: the faces left out, of 'x+ x- y+ y- z+ z-'
  box(at, size, skip = '') {
    const [x, y, z] = V(at).toArray(), [w, h, d] = size.map((v) => v / 2);
    const P = (i, j, k) => [x + i * w, y + j * h, z + k * d];
    if (!skip.includes('x+')) this.quad(P(1, -1, 1), P(1, -1, -1), P(1, 1, -1), P(1, 1, 1));
    if (!skip.includes('x-')) this.quad(P(-1, -1, -1), P(-1, -1, 1), P(-1, 1, 1), P(-1, 1, -1));
    if (!skip.includes('y+')) this.quad(P(-1, 1, 1), P(1, 1, 1), P(1, 1, -1), P(-1, 1, -1));
    if (!skip.includes('y-')) this.quad(P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1), P(-1, -1, 1));
    if (!skip.includes('z+')) this.quad(P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1));
    if (!skip.includes('z-')) this.quad(P(1, -1, -1), P(-1, -1, -1), P(-1, 1, -1), P(1, 1, -1));
    return this;
  }

  // a flat bar from a to b, [x, y] each, w wide, on z 0 and facing +z: a figure's limb
  bar(a, b, w) {
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]), x = (b[1] - a[1]) / l * w / 2, y = -(b[0] - a[0]) / l * w / 2;
    return this.quad([a[0] + x, a[1] + y, 0], [b[0] + x, b[1] + y, 0], [b[0] - x, b[1] - y, 0], [a[0] - x, a[1] - y, 0]);
  }

  // a visor over a round lens facing +z at `at`: part of a tube of radius r standing `d` out, open below over `gap`
  // radians, cut back by `slope` (0..1 of d) at its lower edges; both sides
  visor(at, r, d, gap, slope = 0.5, n = 8) {
    const C = V(at), a0 = -Math.PI / 2 + gap / 2, span = 2 * Math.PI - gap, p = [];
    for (let i = 0; i <= n; i++) {
      const f = a0 + span * i / n, cut = 1 - slope * Math.abs(2 * i / n - 1) ** 2, c = Math.cos(f), s = Math.sin(f);
      p.push([[C.x + r * c, C.y + r * s, C.z], [C.x + r * c, C.y + r * s, C.z + d * cut]]);
    }
    for (let i = 0; i < n; i++) {
      this.quad(p[i][0], p[i + 1][0], p[i + 1][1], p[i][1]);
      this.quad(p[i][1], p[i + 1][1], p[i + 1][0], p[i][0]);
    }
    return this;
  }

  get triangles() { return this.idx.length / 3; }

  geometry(name = '') {
    const g = new THREE.BufferGeometry(), n = this.pos.length / 3;
    g.name = name;
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(this.pos), 3));
    // (a byte a component, as the lamps and the paint need no more: 20 bytes a vertex; the fourth byte keeps the
    // attributes on multiples of 4)
    const N = new Int8Array(n * 4), C = new Uint8Array(n * 4);
    for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) {
      N[i * 4 + k] = Math.round(this.nor[i * 3 + k] * 127);
      C[i * 4 + k] = Math.round(this.col[i * 3 + k] * 255);
    }
    for (let i = 0; i < n; i++) C[i * 4 + 3] = 255;
    g.setAttribute('normal', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(N, 4), 3, 0, true));
    g.setAttribute('color', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(C, 4), 3, 0, true));
    g.setIndex(new THREE.BufferAttribute(new Uint16Array(this.idx), 1));
    g.computeBoundingSphere();
    return g;
  }
}

// two unit vectors square to u and to each other, s x t = u; about a level or an upright axis they lie on the axes
function basis(u) {
  const s = Math.abs(u.y) > 0.9 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 1, 0);
  s.addScaledVector(u, -s.dot(u)).normalize();
  return [s, u.clone().cross(s)];
}
