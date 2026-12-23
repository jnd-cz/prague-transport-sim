// SPDX-License-Identifier: AGPL-3.0-or-later
// The cab's frame in the cab view (#246): the T3's windscreen posts, the pillars where the windscreen's wrap ends, the cab
// window on the left up to the cab's rear wall and the front door on the right, drawn where the driver's eye sees them.
// They turn with the head (Q / E), the zoom (G) and the cab's pitch, so the view ends where the car's windows
// end, the real pillars kept and the door in view on the right (maintainer, 2026-11-17). The geometry is the T3 model's (src/t3simple.js CAB); the ceiling band over it stays the screen's
// (index.html #cab .roof) and is the top of every opening. A 2D canvas under the panel: a few polygons, each clipped at
// the eye's near plane.
import * as THREE from 'three';
import { rectOf } from './boxes.js';
import { CAB } from './t3simple.js';

const NEAR = 0.05;
const LEAN = 0.25, LEAN_TO = 1.3; // the eye leans towards the window it looks out of: 0.25 m a radian, up to 1.3 rad
// The driver's eye, over the seat of the T3's general arrangement (drawingdatabase.com Tatra-T3-1.gif, its plan view at
// 20 mm a pixel): the seat 0.32 m left of the centre line, its backrest 1.4 m and its front edge 1.0 m behind the nose,
// the eye over its middle, left of the centre as a real driver sits (maintainer, 2026-11-17). It was on the centre line 0.8 m behind the nose, about over the desk. Its
// height is the old one: the drawing's side view has no seat. x left of the centre line, h over the rail, back from the
// body's front; src/cameras.js places the camera there
export const EYE = { x: 0.32, h: 2.39, back: 1.2 };
// z from the body's front (negative), x left of the centre line, h over the rail
const dz = (z) => z - CAB.front;
const SIDE = { window: CAB.window.map(dz), door: CAB.door.map(dz), wrap: dz(CAB.wrap) };
const half = (d) => CAB.half(CAB.front + d);
// The cab's rear wall, 1.62 m behind the nose on the general arrangement's plan view (docs/knowledge.md): it crosses the
// cab window, so the cab has the window's front 0.57 m of 1.3 and then its back wall (maintainer, 2026-11-17). It runs from the left side to the
// middle, where the drawing's partition turns diagonally to the front door's front jamb; that one is left out: the
// door is in view from the seat ("door view").
const REAR = -1.62;
const WALL_SHOWN = 0.12; // rad of the rear wall in view past the window's cut, the head turned all the way left
const R = 0.08; // the openings' top corners: their radius (m)
const COL = { post: '#59605c', postEdge: '#2b2f2d', rubber: '#151616', wall: '#6c726e', partition: '#5f6562', door: '#b8b3a3', doorEdge: '#3a3a36' };

// A quad in a side's plane (sign +1 the left, -1 the right) from d0 to d1 along the car, h0 to h1 high
function side(sign, d0, d1, h0, h1) {
  return [[sign * half(d0), h0, d0], [sign * half(d1), h0, d1], [sign * half(d1), h1, d1], [sign * half(d0), h1, d0]];
}
// a quad standing between two points of the plan ([x, d]), h0 to h1 high
const upright = ([x0, d0], [x1, d1], h0, h1) => [[x0, h0, d0], [x1, h0, d1], [x1, h1, d1], [x0, h1, d0]];

// The frame's fixed members, back to front; [polygon, fill, edge]. Above the openings the screen's ceiling band stands
// for the cab's roof, as it does over the windscreen (the eye is 0.13 m under the windows' top: their wall over them
// filled the upper half of a side view), so the members reach up under it.
function members() {
  const L = [], d = SIDE.door, back = -7;
  // the left: the cab's rear wall, which hides the window and the side behind it
  L.push([[[half(REAR) + 0.05, 0.5, REAR], [0, 0.5, REAR], [0, 3.4, REAR], [half(REAR) + 0.05, 3.4, REAR]], COL.partition, COL.postEdge]);
  // the right: the wall behind the front door
  L.push([side(-1, back, d[0], 0.5, 3.4), COL.wall]);
  return L;
}
// The pillars in front of the door: where the windscreen's wrap ends, between it and the cab window (left) or the door
// (right), the glass's rubber along their edges; and the windscreen's two posts, leaning back with the face. Those two
// join its panes: 3 cm, the rubber gasket's black stripe down their middle (maintainer,
// 2026-11-17; they were 6 cm, plain)
function posts() {
  const L = [], w = SIDE.window, d = SIDE.door, wrap = SIDE.wrap, g = 0.012;
  L.push([side(1, w[1], wrap, 0.5, 3.4), COL.post, COL.postEdge]);
  L.push([side(-1, d[1], wrap, 0.5, 3.4), COL.post, COL.postEdge]);
  for (const [sign, d0, d1] of [[1, wrap - g, wrap], [1, w[1], w[1] + g], [-1, wrap - g, wrap]]) L.push([side(sign, d0, d1, 0.5, 3.4), COL.rubber]);
  // a strip of the face, x ± w
  const strip = (x, w) => [1.3, 1.9, 2.5, 3.1].map((h) => [x - w, h, dz(CAB.face(x - w, h))])
    .concat([3.1, 2.5, 1.9, 1.3].map((h) => [x + w, h, dz(CAB.face(x + w, h))]));
  for (const x of [-CAB.post, CAB.post]) {
    L.push([strip(x, 0.015), COL.post, COL.postEdge]);
    L.push([strip(x, 0.006), COL.rubber]);
  }
  return L;
}
// The rounded top corners of the openings by the pillars: the windscreen's ends, the cab window's front and the door's
// (maintainer, 2026-11-17): [side, d of the pillar's edge, the opening's way
// along the car (+1 forward)]
const CORNERS = [[1, SIDE.wrap, 1], [1, SIDE.window[1], -1], [-1, SIDE.wrap, 1], [-1, SIDE.door[1], -1]];
// The front door's four leaves (a tall pane over a lower one: src/t3simple.js draws them so from outside), two folding
// to each jamb as it opens: open (0..1) folds each pair into a V standing into the cab, 80° at its most. They reach up
// under the ceiling band, so the door's top is the windscreen's (maintainer, 2026-11-17).
function door(open) {
  const L = [], [d0, d1] = SIDE.door, lw = (d1 - d0) / 4, th = open * 1.4, x0 = -half((d0 + d1) / 2);
  for (const [jamb, dir] of [[d0, 1], [d1, -1]]) {
    const p0 = [x0, jamb], p1 = [x0 + lw * Math.sin(th), jamb + dir * lw * Math.cos(th)], p2 = [x0, jamb + dir * 2 * lw * Math.cos(th)];
    for (const [a, b] of [[p0, p1], [p1, p2]]) {
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, ux = (b[0] - a[0]) / len, ud = (b[1] - a[1]) / len, st = 0.05;
      const at = (k) => [a[0] + ux * k, a[1] + ud * k];
      L.push([upright(a, at(st), 0.5, 3.4), COL.door, COL.doorEdge]);
      L.push([upright(at(len - st), b, 0.5, 3.4), COL.door, COL.doorEdge]);
      L.push([upright(a, b, 1.40, 1.50), COL.door, COL.doorEdge]);
    }
  }
  return L;
}

// The members as the drawing reads them: each its points in one array ([x, h, d, ...]), their number, fill and edge
const flat = (L) => L.map(([poly, fill, edge]) => ({ at: Float64Array.from(poly.flat()), n: poly.length, fill, edge: edge ?? null }));
const IN = new Float64Array(3 * 16), CUT = new Float64Array(3 * 32); // (a member's points in the camera's space, and cut)

// How far the head turns each way: until the screen's edge shows a little of the cab's rear wall past the cab window
// (left) or reaches the front door's rear jamb (right), with the eye leant towards it (src/cameras.js); fov: the camera's
// vertical one (degrees), aspect: width / height
export function lookLimits(fov, aspect) {
  const halfH = Math.atan(Math.tan((fov / 2) * Math.PI / 180) * aspect), lean = LEAN * LEAN_TO;
  // the angle from ahead to a point x off the centre line towards a side (sign: +1 the left, -1 the right), d along the car
  const at = (x, d, sign) => Math.PI - Math.atan2(x - sign * EYE.x - lean, -EYE.back - d);
  return { left: at(half(REAR), REAR, 1) + WALL_SHOWN - halfH, right: at(half(SIDE.door[0]), SIDE.door[0], -1) - halfH };
}
// the eye's lean towards a side window for a head turned by look (rad)
export const leanFor = (look) => Math.sign(look) * Math.min(Math.abs(look), LEAN_TO) * LEAN;

function still(a, b) {
  for (let i = 0; i < 16; i++) if (!(Math.abs(a[i] - b[i]) < 1e-7)) return false;
  return true;
}

export class CabFrame {
  constructor(canvas) {
    this.cv = canvas;
    this.g = canvas.getContext('2d');
    this.roof = canvas.parentElement?.querySelector('.roof');
    this.fixed = flat(members());
    this.posts = flat(posts());
    this.door = [];
    this.doorAt = null;
    this.m = new THREE.Matrix4();
    this.painted = new THREE.Matrix4();
    this.projection = new THREE.Matrix4();
    this.last = null;
    this.v = new THREE.Vector3();
    this.w = this.h = 0;
    this.sx = this.sy = 0;
  }

  // car: the lead car's object; front: its body's front in its frame (src/cameras.js leadFront); open: the doors (0..1);
  // hole: the mirror's frame while it is shown (its picture is in the scene's canvas, under this one)
  draw(camera, car, front, open = 0, hole = null) {
    const cv = this.cv, dpr = Math.min(2, window.devicePixelRatio || 1);
    const W = Math.round(innerWidth * dpr), H = Math.round(innerHeight * dpr);
    if (W !== this.w || H !== this.h) { cv.width = this.w = W; cv.height = this.h = H; }
    camera.updateMatrixWorld();
    car.updateWorldMatrix(true, false);
    this.m.multiplyMatrices(camera.matrixWorldInverse, car.matrixWorld);
    this.P = camera.projectionMatrix;
    this.front = front;
    const o = Math.round(open * 40) / 40;
    // At rest and in steady running the eye stays in the car. Reuse the canvas until the relative
    // pose or a cutout changes (#705). Compare to the last paint so small movements accumulate.
    const yb = this.roof ? rectOf(this.roof).bottom * dpr : 0, b = hole ? rectOf(hole) : null;
    const last = this.last;
    if (last && last.W === W && last.H === H && last.dpr === dpr && last.front === front &&
        o === this.doorAt && last.yb === yb && last.b === b && this.projection.equals(this.P) &&
        still(this.m.elements, this.painted.elements)) return;
    if (last) { last.W = W; last.H = H; last.dpr = dpr; last.front = front; last.yb = yb; last.b = b; } else this.last = { W, H, dpr, front, yb, b };
    this.painted.copy(this.m);
    this.projection.copy(this.P);
    const g = this.g;
    g.clearRect(0, 0, W, H);
    if (o !== this.doorAt) { this.doorAt = o; this.door = flat(door(o)); }
    this._paint(this.fixed, dpr);
    this._paint(this.door, dpr);
    this._paint(this.posts, dpr);
    if (yb > 0) for (let i = 0; i < CORNERS.length; i++) this.corner(CORNERS[i][0], CORNERS[i][1], CORNERS[i][2], yb, dpr);
    // the mirror's picture stays on top of the frame and everything but the menu (maintainer, 2026-11-17; index.html
    // #mirror is over the rest)
    if (b && b.width > 12 && b.height > 12) g.clearRect((b.left + 6) * dpr, (b.top + 6) * dpr, (b.width - 12) * dpr, (b.height - 12) * dpr);
  }

  // (the members of a list, each cut at the near plane and filled. Their points go through the two kept arrays and `sx`,
  // `sy`: as arrays a point they made 1.3 MB of garbage a second, #1495)
  _paint(list, dpr) {
    const g = this.g, v = this.v;
    for (let k = 0; k < list.length; k++) {
      const { at, n: N, fill, edge } = list[k];
      // into the camera's space, cut at the near plane (z < -NEAR is in front of the eye)
      for (let i = 0; i < N; i++) {
        v.set(at[3 * i], at[3 * i + 1], this.front + at[3 * i + 2]).applyMatrix4(this.m);
        IN[3 * i] = v.x; IN[3 * i + 1] = v.y; IN[3 * i + 2] = v.z;
      }
      const n = clipNear(N);
      if (n < 3) continue;
      g.beginPath();
      for (let i = 0; i < n; i++) {
        this.screen(CUT[3 * i], CUT[3 * i + 1], CUT[3 * i + 2]);
        if (i) g.lineTo(this.sx, this.sy); else g.moveTo(this.sx, this.sy);
      }
      g.closePath();
      g.fillStyle = fill;
      g.fill();
      if (edge) { g.strokeStyle = edge; g.lineWidth = 1.5 * dpr; g.stroke(); }
    }
  }

  // a point in the camera's space on the canvas, into sx, sy
  screen(x, y, z) {
    const v = this.v.set(x, y, z).applyMatrix4(this.P);
    this.sx = (v.x + 1) * this.w / 2; this.sy = (1 - v.y) * this.h / 2;
  }

  // One opening's top corner: where the pillar's edge (sign, d) crosses the ceiling band's bottom (yb, canvas px), the
  // frame's colour fills the corner round to R at the edge's distance. The band is the screen's, so the corner is found
  // on the screen: down the edge from under the band to where it comes out of it.
  corner(sign, d, way, yb, dpr) {
    const x = sign * half(d), v = this.v;
    let had = false, pz = 0, px = 0, py = 0; // (the point before: its depth, its place on the screen)
    for (let h = 3.4; h >= 1.0; h -= 0.05) {
      v.set(x, h, this.front + d).applyMatrix4(this.m);
      const z = v.z;
      if (z > -NEAR) { had = false; continue; }
      this.screen(v.x, v.y, v.z);
      const sx = this.sx, sy = this.sy;
      if (had && py < yb && sy >= yb) {
        const t = (yb - py) / (sy - py), ex = px + (sx - px) * t;
        const depth = -(pz + (z - pz) * t);
        const r = Math.min(0.15 * this.h, (R * this.P.elements[5] * this.h) / 2 / depth);
        if (ex < -r || ex > this.w + r) return;
        // down the edge, and the opening's side on the screen
        const ux = sx - px, uy = sy - py, ul = Math.hypot(ux, uy) || 1;
        v.set(sign * half(d + way * 0.05), h, this.front + (d + way * 0.05)).applyMatrix4(this.m);
        if (v.z > -NEAR) return;
        this.screen(v.x, v.y, v.z);
        const toward = Math.sign(this.sx - sx) || 1;
        const g = this.g, ax = ex + (ux / ul) * r, ay = yb + (uy / ul) * r, bx = ex + toward * r;
        g.beginPath();
        g.moveTo(ex, yb);
        g.lineTo(ax, ay);
        g.quadraticCurveTo(ex, yb, bx, yb);
        g.closePath();
        g.fillStyle = COL.post;
        g.fill();
        g.beginPath();
        g.moveTo(ax, ay);
        g.quadraticCurveTo(ex, yb, bx, yb);
        g.strokeStyle = COL.rubber;
        g.lineWidth = 1.5 * dpr;
        g.stroke();
        return;
      }
      had = true; pz = z; px = sx; py = sy;
    }
  }

  clear() { this.g.clearRect(0, 0, this.w, this.h); }
}

// Sutherland–Hodgman against the plane z = -NEAR: the n points of IN, cut, into CUT; how many
function clipNear(n) {
  let m = 0;
  for (let i = 0; i < n; i++) {
    const a = 3 * i, b = 3 * ((i + 1) % n), ia = IN[a + 2] < -NEAR, ib = IN[b + 2] < -NEAR;
    if (ia) { CUT[m++] = IN[a]; CUT[m++] = IN[a + 1]; CUT[m++] = IN[a + 2]; }
    if (ia !== ib) {
      const t = (-NEAR - IN[a + 2]) / (IN[b + 2] - IN[a + 2]);
      CUT[m++] = IN[a] + (IN[b] - IN[a]) * t; CUT[m++] = IN[a + 1] + (IN[b + 1] - IN[a + 1]) * t; CUT[m++] = -NEAR;
    }
  }
  return m / 3;
}
