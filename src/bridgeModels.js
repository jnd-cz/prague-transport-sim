// SPDX-License-Identifier: AGPL-3.0-or-later
// Bridge edges (#1573). Work along each complete pavement boundary, in its own direction, before
// assigning bays by their centres and posts by their feet. The tile on the other side of a seam
// need not be held. Local x follows the path, y is up. Dimensions in metres, estimated from photos.
import * as THREE from 'three';
import { Solid } from './solids.js';
import { LampSolid, register, ROPE, COLD, lampLevel, headAt, lampMaterial, lampPart, LampField } from './lampModels.js';
import { weatherize } from './weather.js';

const UP = [0, 1, 0], Z = [0, 0, 1], O = [0, 0, 0];
const IRON = 0x507264, CAP = 0x789688, BRONZE = 0x37534c;
const STONE = 0xa18b7e, BASE = 0x665954, LIGHT = 0xc4b3a5;
const STEEL = 0x8c9798, WHITE = 0xe9e9e6;
const circle = (x, y, r, n) => Array.from({ length: n + 1 }, (_, i) =>
  [x + r * Math.cos(i * 2 * Math.PI / n), y + r * Math.sin(i * 2 * Math.PI / n)]);

function star(s, x, y, r, rays) {
  const rim = Array.from({ length: 2 * rays }, (_, j) => {
    const a = j * Math.PI / rays, d = j % 2 ? r * 0.34 : r;
    return [x + d * Math.sin(a), y + d * Math.cos(a), 0];
  });
  for (let j = 0; j < rim.length; j++) {
    const a = rim[j], b = rim[(j + 1) % rim.length];
    s.tri(a, b, [x, y, -0.07]).tri(b, a, [x, y, 0.07]);
  }
}

// The pipe starts inside the existing overhead mast. The springing, curved arms, hooks
// and long lantern caps follow the side elevation. Keep the two globes round at distance.
function pendants(far) {
  const s = new LampSolid(), n = far ? 6 : 9;
  s.paint(0xffffff).tube([0, -1.6, 0], [0, 3.13, 0], 0.118, 0.052, n, 1)
    .turned(O, UP, [[0.106, 0.04], [0.2, 0.2], [0.355, 0.27], [0.115, 0.34]], n, 0);
  for (const y of (far ? [0.5, 1.94, 2.71] : [-1.25, -0.6, -0.31, 0.52, 0.79, 1.92, 2.47, 2.71])) {
    s.turned(O, UP, [[0.08, y - 0.07], [0.16, y], [0.16, y + 0.04], [0.073, y + 0.085]], n, 0);
  }
  // The head is painted by the mast's instance colour. This inset keeps its own gilding.
  s.shining([], () => star(s.paint(0xd0a250), 0, 3.31, 0.32, far ? 7 : 12), ROPE);
  for (const k of [-1, 1]) {
    const x = k * 1.05;
    const arm = far ? [[0.055, 0.64], [0.145, 1.08], [0.39, 1.41], [0.71, 1.55], [1.18, 1.53]] :
      [[0.055, 0.64], [0.09, 0.96], [0.17, 1.16], [0.29, 1.32], [0.44, 1.46], [0.65, 1.55], [0.89, 1.58], [1.18, 1.53]];
    s.paint(0xffffff).rod(arm.map(([u, v]) => [u * k, v]), 0.062, far ? 4 : 6);
    s.tube([x, 0.71, 0], [x, 1.54, 0], 0.055, 0.035, n);
    if (!far) {
      for (const side of [-1, 1]) {
        s.pipe(circle(x + 0.102 * side, 1.44, 0.083, 9), 0.02, 4);
      }
      s.turned([x, 0, 0], UP, [[0.138, 0.57], [0.204, 0.66], [0.196, 0.72], [0.137, 0.82],
        [0.215, 0.9], [0.105, 0.94], [0.096, 1.17], [0.14, 1.21], [0.054, 1.26]], n);
    } else s.turned([x, 0, 0], UP, [[0.145, 0.57], [0.21, 0.86], [0.102, 0.95], [0.087, 1.23]], n);
    s.shining([x, 0.405, 0], () => s.paint(0xf6edd5).turned([x, 0, 0], UP, far ?
      [[0, 0.157], [0.195, 0.25], [0.25, 0.43], [0.16, 0.608]] :
      [[0, 0.157], [0.14, 0.195], [0.224, 0.287], [0.25, 0.405], [0.224, 0.517], [0.16, 0.608]], n, 0));
    if (!far) s.paint(0xffffff).tube([x, 0.07, 0], [x, 0.185, 0], 0.022, 0.063, 6, 3);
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

// Dvorecký. A blade on the inboard face with a dark cross pin, just below the top cap.
function flat(far) {
  const s = new LampSolid(), lens = [0.47, 0.051, 0, 'led'];
  if (far) {
    s.hull([[0.09, 0.13, 0.075, 0.22], [0.7, 0.074, 0.092, 0.16]]);
    return s.shining(lens, () => s.paint(0xe6edf3).quad([0.28, 0.069, -0.09], [0.66, 0.086, -0.064],
      [0.66, 0.086, 0.064], [0.28, 0.069, 0.09]), COLD);
  }
  s.hull([[0.08, 0.085, 0.11, 0.18], [0.205, 0.086, 0.09, 0.2], [0.33, 0.158, 0.078, 0.21],
    [0.51, 0.145, 0.079, 0.199], [0.67, 0.085, 0.096, 0.175], [0.715, 0.042, 0.11, 0.15]]);
  s.tube([0.244, 0.155, -0.162], [0.244, 0.155, 0.162], 0.082, 0.082, 10, 3);
  for (const k of [-1, 1]) s.paint(0x282e33).disc([0.244, 0.155, 0.164 * k], [0, 0, k], 0.064, 10);
  return s.shining(lens, () => s.paint(0xe6edf3).hull([[0.31, 0.106, 0.065, 0.085],
    [0.51, 0.104, 0.055, 0.086], [0.65, 0.059, 0.084, 0.099]]), COLD);
}

// Troja. The ropes still meet the original shaft. Only the extension above its collar
// rakes inwards. The short spigot turns back out over the carriageway.
function short(far) {
  const s = new LampSolid(), n = far ? 5 : 10;
  s.tube([0, -1.6, 0], [0, -0.76, 0], 0.124, 0.129, n);
  s.tube([0, -0.8, 0], [-0.74, 4.84, 0], 0.13, 0.069, n, 1);
  if (!far) s.turned(O, UP, [[0.134, -0.92], [0.18, -0.84], [0.18, -0.76], [0.134, -0.73]], n);
  s.tube([-0.735, 4.75, 0], [0.055, 4.84, 0], 0.031, 0.029, n);
  s.hull(far ? [[-0.058, 0.121, 4.78, 4.93], [0.48, 0.094, 4.79, 4.92]] :
    [[-0.058, 0.04, 4.805, 4.884], [0.057, 0.135, 4.77, 4.938], [0.276, 0.164, 4.765, 4.962],
      [0.435, 0.099, 4.788, 4.926], [0.49, 0.036, 4.81, 4.89]]);
  return s.shining([0.226, 4.731, 0], () => s.paint(0xe8e8dc).hull([[0.028, 0.082, 4.762, 4.783],
    [0.235, 0.123, 4.731, 4.784], [0.427, 0.074, 4.767, 4.796]]));
}

register({ pendants, column, short, flat });

// The return is a bowed half of a lookout, oriented outwards on either pavement. Its measured
// mid-chord offset scales the bow. Follow its tangent when setting each square-cut baluster.
const BOW = 0.6;
function stoneBay(kind, far) {
  const s = new Solid(), bowed = kind === 'lookout', short = kind === 'shortStone';
  const n = bowed ? 4 : short ? 2 : 6, pitch = bowed ? 2.75 : short ? 1.15 : 2.35;
  const point = (t, dx, y, z) => {
    if (!bowed) return [t + dx / pitch, y, z];
    const slope = -8 * BOW * t / pitch, c = 1 / Math.hypot(1, slope);
    return [t + c * (dx - slope * z) / pitch, y, BOW * (1 - 4 * t * t) + c * (slope * dx + z)];
  };
  const beam = (y, h, depth, colour) => {
    s.paint(colour);
    const a = y - h / 2, b = y + h / 2, d = depth / 2;
    if (!bowed && far) {
      s.bar([-0.5, y], [0.5, y], h);
      if (y > 1) s.quad([-0.5, b, d], [0.5, b, d], [0.5, b, -d], [-0.5, b, -d]);
      return;
    }
    const ends = (t) => [point(t, 0, a, d), point(t, 0, a, -d), point(t, 0, b, -d), point(t, 0, b, d)];
    const steps = bowed ? (far ? 4 : 8) : 1;
    for (let j = 0; j < steps; j++) s.band(ends(j / steps - 0.5), ends((j + 1) / steps - 0.5));
  };
  beam(0.08, 0.23, 0.39, BASE);
  beam(1.04, 0.14, 0.41, STONE);
  if (!far) {
    beam(0.2, 0.07, 0.34, STONE);
    beam(0.94, 0.08, 0.32, BASE);
    beam(1.11, 0.035, 0.43, LIGHT);
  }
  for (let j = 0; j < n; j++) {
    const t = (j - (n - 1) / 2) * (bowed ? 0.21 : short ? 0.36 : 0.15);
    s.paint(j % 3 === 1 ? 0x8e796d : STONE);
    if (far) {
      s.quad(point(t, -0.115, 0.195, 0), point(t, 0.115, 0.195, 0), point(t, 0.122, 0.97, 0), point(t, -0.122, 0.97, 0));
      continue;
    }
    const section = (r, y) => [point(t, -r, y, r), point(t, r, y, r), point(t, r, y, -r), point(t, -r, y, -r)];
    let bottom = section(0.135, 0.23);
    for (const [r, y] of [[0.135, 0.28], [0.062, 0.35], [0.101, 0.42], [0.135, 0.66],
      [0.14, 0.69], [0.068, 0.765], [0.131, 0.83], [0.131, 0.91]]) {
      const top = section(r, y);
      s.band(bottom, top);
      bottom = top;
    }
  }
  return s;
}

// Four pairs of crossed rings on a single iron spine. The bay stretches along x to fit
// the run. Draw circles at the nominal three metre pitch before stretching.
function grille(s, far) {
  const rust = 0x865237, n = far ? 8 : 12;
  s.paint(0x653f2e).box([0, 0.55, 0], [0.012, 0.98, 0.073], 'y+ y-');
  for (let j = 0; j <= 4; j++) {
    const h = 0.09 + 0.23 * j;
    s.paint(rust).box([0, h, 0], [0.58, 0.042, 0.063], 'x+ x-');
    if (j === 4) break;
    for (const x of [-0.038, 0.038]) {
      const y = h + 0.115;
      const ring = (r) => circle(0, y, r, n).slice(0, -1).map(([u, v]) => [x + u / 3, v, 0]);
      s.paint(0x995f40).band(ring(0.103), ring(far ? 0.055 : 0.08));
      if (!far) for (const k of [-1, 1]) {
        const point = (a, b) => [x + (a - b * k) / 3, y + a * k + b, k * 0.004];
        s.paint(rust).quad(point(-0.063, -0.01), point(0.063, -0.01), point(0.063, 0.01), point(-0.063, 0.01));
      }
    }
  }
}

// The face between the projecting ribs is solid. Fold the top and bottom margins
// into four shallow chevrons and raise a long, narrow diamond at the centre.
function panelRelief(s, side, far) {
  const point = (x, y, z) => [x, y, side * z];
  for (const k of [-1, 1]) {
    const rim = (i, d, z) => point((i - 4) * 0.095, 0.5 + k * (0.306 + (i % 2) * 0.04 + d), z);
    const edge = (i) => point((i - 4) * 0.095, k < 0 ? -0.05 : 1, 0.15);
    const step = far ? 8 : 1;
    for (let i = 0; i < 8; i += step) {
      const j = i + step;
      s.paint(k < 0 ? 0xa39a8b : 0x776e64).quad(rim(i, 0, 0.12), rim(j, 0, 0.12),
        rim(j, 0.027, 0.15), rim(i, 0.027, 0.15));
      s.paint(0xa0988d).quad(rim(i, 0.027, 0.15), rim(j, 0.027, 0.15), edge(j), edge(i));
    }
  }
  const rim = [point(0, 0.255, 0.12), point(0.047, 0.5, 0.12), point(0, 0.745, 0.12), point(-0.047, 0.5, 0.12)];
  for (let i = 0; i < 4; i++) s.paint(0x928a80).tri(rim[i], rim[(i + 1) % 4], point(0, 0.5, 0.154));
  if (!far) for (const k of [-1, 1]) {
    const p = point(0.057 * k, 0.5, 0.12), tip = point(0, 0.5, 0.19);
    s.paint(0xa59e94).tri(p, point(0, 0.559, 0.138), tip);
    s.paint(0x6a645c).tri(p, tip, point(0, 0.441, 0.138));
  }
}

// Square balusters with a narrow neck at each end. The deep taper on each face
// projects towards the pavement and river, leaving slim vertical slots between stones.
function carvedStone(s, x, far) {
  const section = (y, w, d) => [[x - w, y, d], [x + w, y, d], [x + w, y, -d], [x - w, y, -d]];
  let base = section(0.13, 0.059, 0.136);
  const profile = far ? [[0.23, 0.026, 0.062], [0.31, 0.05, 0.1], [0.8, 0.054, 0.13],
    [0.89, 0.03, 0.065], [0.97, 0.058, 0.126]] :
    [[0.18, 0.059, 0.136], [0.218, 0.026, 0.062], [0.263, 0.026, 0.062],
      [0.3, 0.05, 0.1], [0.33, 0.05, 0.1], [0.77, 0.054, 0.13],
      [0.81, 0.056, 0.13], [0.86, 0.03, 0.065], [0.916, 0.03, 0.065], [0.97, 0.058, 0.126]];
  for (const [y, w, d] of profile) {
    const top = section(y, w, d);
    s.paint(w < 0.035 ? 0x79695d : 0xa59584).band(base, top);
    base = top;
  }
  if (!far) for (const side of [-1, 1]) {
    const face = (w, y, z) => [[x - w, y, z * side], [x + w, y, z * side],
      [x + w + 0.009, 1.1 - y, (z + 0.03) * side], [x - w - 0.009, 1.1 - y, (z + 0.03) * side]];
    const inset = face(0.022, 0.397, 0.124);
    s.paint(0xb8a693).band(face(0.036, 0.35, 0.098), inset);
    s.paint(0x998474);
    for (let i = 0; i < 4; i++) s.tri(inset[i], inset[(i + 1) % 4], [x, 0.555, 0.16 * side]);
  }
}

// A repeat between two posts. Lower edges sit a little into the paving. Drop the fine tracery
// at distance but keep the open backing, the outline of each circle and the shadow under the coping.
function bay(style, far) {
  if (style === 'balusters' || style === 'lookout' || style === 'shortStone') return stoneBay(style, far);
  const s = new Solid();
  const rail = (y, h, depth, colour) => {
    s.paint(colour);
    if (far && style === 'iron') {
      // The material is double-sided. Keep the coping's top in the view along the bridge.
      s.bar([-0.5, y], [0.5, y], h);
      if (y > 1) {
        const t = y + h / 2, d = depth / 2;
        s.quad([-0.5, t, d], [0.5, t, d], [0.5, t, -d], [-0.5, t, -d]);
      }
    } else s.box([0, y, 0], [1, h, depth], 'x- x+');
  };
  const bar = (x, from, to, w, d, colour) => s.paint(colour).box([x, (from + to) / 2, 0], [w, to - from, d], 'y+ y-');
  if (style === 'iron' || style === 'return') {
    rail(0.13, 0.1, 0.14, IRON); rail(1.09, 0.09, 0.16, CAP);
    if (style === 'return') {
      // At a pier the short turn is too narrow for a medallion. Continue just the rail and pickets.
      bar(-0.45, -0.04, 1.1, 0.15, 0.18, BRONZE);
      for (const x of [-0.2, 0.03, 0.26]) bar(x, 0.17, 1.06, 0.05, 0.05, IRON);
      return s;
    }
    bar(-0.49, -0.035, 1.1, 0.044, 0.19, IRON);
    const n = far ? 12 : 24;
    const ring = (rx, ry, z = 0) => circle(0, 0.61, ry, n).slice(0, -1).map(([x, y]) => [x * rx / ry, y, z]);
    // A dark cast medallion within an open fan of swept strips.
    s.paint(BRONZE).band(ring(0.148, 0.43), ring(0.125, 0.36));
    s.paint(0x293d39).fan(ring(0.108, 0.325));
    for (const k of [-1, 1]) {
      bar(k * 0.124, 0.18, 1.045, 0.014, 0.058, IRON);
      s.paint(BRONZE).box([k * 0.107, 0.6, 0], [0.037, 0.058, 0.023], 'x- x+');
      if (far) {
        s.paint(CAP).bar([k * 0.15, 0.19], [k * 0.405, 1.035], 0.035);
        s.bar([k * 0.245, 0.19], [k * 0.42, 0.69], 0.03);
        continue;
      }
      bar(k * 0.39, 0.17, 1.06, 0.024, 0.1, BRONZE);
      bar(k * 0.425, 0.17, 1.06, 0.013, 0.073, IRON);
      // Three parallel sweeps. Cut perpendicular to the curve in metres, then normalise x.
      for (let j = 0; j < 3; j++) {
        const x = 0.48 + 0.238 * j, a = 1.15 - x, b = 0.77 - 0.16 * j;
        const strip = (i, w) => {
          const t = i * Math.PI / 14;
          return [k * (x + (a + w) * Math.sin(t)) / 2.95, 0.95 - (b + w) * Math.cos(t), 0.005];
        };
        s.paint(j === 1 ? IRON : CAP);
        for (let i = 0; i < 7; i++) s.quad(strip(i, -0.025), strip(i + 1, -0.025), strip(i + 1, 0.025), strip(i, 0.025));
      }
      for (const x of [0.19, 0.27, 0.345]) bar(k * x, 0.18, 1.035, 0.009, 0.043, IRON);
    }
    if (!far) {
      rail(0.227, 0.034, 0.08, CAP); rail(0.968, 0.04, 0.08, CAP);
      rail(1.14, 0.03, 0.204, 0x93aa97);
      for (const side of [-1, 1]) {
        s.paint(IRON).band(ring(0.111, 0.335, side * 0.01), ring(0.097, 0.298, side * 0.024));
        s.paint(0x3f554d).band(ring(0.086, 0.266, side * 0.01), ring(0.079, 0.243, side * 0.015));
        s.paint(BRONZE).fan(ring(0.035, 0.111, side * 0.019));
      }
      s.paint(CAP).box([-0.49, 0.115, 0], [0.072, 0.23, 0.25], 'y-');
    }
  } else if (style === 'panels') {
    rail(1.065, 0.13, 0.42, 0x77716b);
    rail(0.475, 1.05, 0.24, 0x8c857b);
    rail(0.985, 0.03, 0.304, 0x5e5952);
    for (const k of [-1, 1]) {
      bar(k * 0.44, -0.05, 1, 0.12, 0.36, 0x9d9588);
      panelRelief(s, k, far);
    }
  } else if (style === 'inserts') {
    rail(1.085, 0.09, 0.36, 0xb7ac9f);
    rail(0.01, 0.12, 0.34, 0x998e81);
    for (const k of [-1, 1]) bar(k * 0.395, 0.07, 1.04, 0.21, 0.35, 0xb7ac9f);
    grille(s, far);
  } else if (style === 'lattice') {
    // Close the ends of the coping and plinth where the bays turn sharply at a lookout.
    s.paint(0x827265).box([0, 0.04, 0], [1, 0.18, 0.35]);
    s.paint(0x79685d).box([0, 1.04, 0], [1, 0.14, 0.42], 'y+');
    for (const k of [-1, 1]) {
      bar(k * 0.44, 0.13, 0.97, 0.12, 0.38, 0x917d6c);
      s.paint(0x988678).quad([-0.5, 1.11, k * 0.21], [0.5, 1.11, k * 0.21], [0.5, 1.14, 0], [-0.5, 1.14, 0]);
      s.paint(0x79685d).tri([k * 0.5, 1.11, 0.21], [k * 0.5, 1.11, -0.21], [k * 0.5, 1.14, 0]);
    }
    if (!far) rail(0.957, 0.036, 0.306, BASE);
    for (let i = 0; i < 6; i++) carvedStone(s, (i - 2.5) * 0.76 / 6, far);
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
  } else if (style === 'white') {
    // At a grazing angle the depth of the flat pickets reads as an almost continuous
    // white screen. Keep the edges in the distant level too.
    rail(1.307, 0.055, 0.121, WHITE);
    rail(0.06, 0.079, 0.102, WHITE);
    bar(-0.49, -0.035, 1.29, 0.02, 0.096, WHITE);
    const n = far ? 12 : 17;
    for (let i = 1; i < n; i++) {
      const x = i / n - 0.49;
      if (far) s.bar([x, 0.097], [x, 1.28], 0.013)
        .quad([x, 0.097, -0.04], [x, 1.28, -0.04], [x, 1.28, 0.04], [x, 0.097, 0.04]);
      else bar(x, 0.097, 1.28, 0.009, 0.073, WHITE);
    }
  } else {
    const c = style === 'bars' ? 0xa5a695 : STEEL, h = 1.1;
    if (far) rail(h, 0.08, 0.075, c);
    else s.paint(c).tube([-0.5, h, 0], [0.5, h, 0], 0.045, 0.045, 8);
    rail(0.13, 0.065, 0.055, c);
    if (style === 'bars') rail(0.89, 0.06, 0.055, c);
    bar(-0.48, -0.04, h, 0.035, 0.072, c);
    const n = far ? 5 : 12;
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
    // The thin central rod broadens into forged sleeves at both pins.
    const n = far ? 4 : 7;
    s.paint(0xcfd4d2);
    if (far) s.tube([0, -0.5, 0], [0, 0.5, 0], 0.057, 0.057, n);
    else {
      s.tube([0, -0.452, 0], [0, 0.453, 0], 0.05, 0.05, n);
      for (const k of [-1, 1]) {
        s.tube([0, k * 0.452, 0], [0, k * 0.49, 0], 0.05, 0.1, n)
          .tube([0, k * 0.49, 0], [0, k * 0.5, 0], 0.1, 0.1, n, 1);
      }
    }
  } else if (kind === 'median') {
    // Concrete barrier, recessed dark toe and an exposed top edge.
    s.paint(0x807d72).box([0, 0.266, 0], [1, 0.53, 0.64], 'x- x+ y+ y-');
    s.paint(0x665f55).box([0, -0.052, 0], [1, 0.319, 0.77], 'x- x+ y-');
    s.paint(0xaeaba0).box([0, 0.544, 0], [1, 0.046, 0.656], 'x- x+');
    if (!far) s.paint(0x55514c).box([-0.498, 0.314, 0], [0.004, 0.411, 0.646]);
  } else if (kind === 'plate') {
    // A pin between two welded cheeks, mirrored upside down under the crown.
    const cheek = (z) => [[-0.372, -0.384, z], [0.19, -0.384, z], [0.151, 0.053, z],
      [0.051, 0.144, z], [-0.08, 0.144, z], [-0.181, 0.031, z]];
    s.paint(WHITE).band(cheek(-0.109), cheek(0.109)).fan(cheek(0.109)).fan(cheek(-0.109).reverse());
    if (!far) {
      s.paint(0x929599).tube([0, 0, -0.15], [0, 0, 0.15], 0.133, 0.133, 10, 3);
      for (const k of [-1, 1]) {
        s.paint(WHITE).disc([0, 0, k * 0.151], [0, 0, k], 0.121, 10);
        s.tube([0, 0, k * 0.152], [0, 0, k * 0.193], 0.049, 0.046, 6, 1);
      }
    }
  } else if (kind === 'recess') {
    s.paint(0x454947).tube([0, -0.083, 0], [0, 0.128, 0], 0.162, 0.174, far ? 6 : 12, 2);
    if (!far) s.paint(0x242827).disc([0, -0.085, 0], [0, -1, 0], 0.121, 12);
  } else if (kind === 'post' || kind === 'cap') {
    const cap = kind === 'cap', w = cap ? 0.53 : 0.27;
    if (far) {
      // The cross face keeps the pier visible at the cab's grazing angle.
      s.paint(STONE).bar([0, 0.195], [0, 0.97], w)
        .quad([0, 0.18, 0.23], [0, 0.18, -0.23], [0, 1.01, -0.23], [0, 1.01, 0.23]);
      s.paint(BASE).box([0, 1.07, 0], [w + 0.09, 0.14, 0.55], 'y+ y- x+ x-');
    } else {
      s.paint(STONE).box([0, 0.52, 0], [w, 1.16, 0.46], 'y+ y-');
      s.paint(BASE).box([0, 1.07, 0], [w + 0.09, 0.14, 0.55]).box([0, 0.1, 0], [w + 0.12, 0.24, 0.56], 'y-');
    }
    if (cap) {
      s.paint(LIGHT).box([0, 1.2, 0], [w, 0.13, 0.44], 'y+ y-');
      const rim = (z) => Array.from({ length: 7 }, (_, j) =>
        [0.265 * Math.cos(j * Math.PI / 6), 1.265 + 0.24 * Math.sin(j * Math.PI / 6), z]);
      const a = rim(0.22), b = rim(-0.22);
      s.paint(STONE).fan(a).fan([...b].reverse());
      for (let j = 0; j < 6; j++) s.quad(a[j], b[j], b[j + 1], a[j + 1]);
    }
  } else if (kind === 'pier') {
    s.paint(0xb7ac9f).box([0, 0, 0], [3.6, 2.26, 1.19]);
    if (!far) for (const k of [-1, 1]) {
      s.paint(STONE).box([2.35 * k, -0.75, 0], [1.1, 1, 0.8]);
      s.paint(BASE).ring([2.35 * k, -0.75, 0.405], Z, 0.41, 0.33, 18);
    }
  } else if (kind === 'blade') {
    // One white rectangular shaft, tapered up to the cap. The surveyed left
    // and right offsets are independent. Local +z faces the sidewalk.
    const corners = (w, d, y) => [[-w, y, -d], [-w, y, d], [w, y, d], [w, y, -d]];
    const top = corners(0.094, 0.103, 8.24);
    s.paint(WHITE).band(corners(0.158, 0.201, -0.12), top).fan(top);
    if (!far) {
      s.paint(0x444749).box([0, 0.57, 0.193], [0.207, 0.437, 0.026]);
      s.paint(0x92979a).box([0, 0.57, 0.209], [0.16, 0.372, 0.009]);
      for (const y of [0.418, 0.739]) s.paint(0x474948).disc([0.043, y, 0.215], Z, 0.017, 6);
      s.paint(0x363636).tri([-0.12, 1.65, 0.183], [0.12, 1.65, 0.183], [0, 1.86, 0.183]);
      s.paint(0xedc043).tri([-0.101, 1.66, 0.185], [0.101, 1.66, 0.185], [0, 1.84, 0.185]);
      s.paint(0x363636).tri([-0.026, 1.727, 0.186], [0.018, 1.727, 0.186], [0.017, 1.804, 0.186])
        .tri([-0.021, 1.73, 0.186], [0, 1.676, 0.186], [0.029, 1.73, 0.186]);
    }
  } else if (kind === 'block') {
    s.paint(0xbcb7aa).box([0, 0.55, 0], [1, 1.25, 0.95]);
    s.paint(0x958f82).box([0, 1.16, 0], [1.05, 0.11, 1]);
  } else if (kind === 'foot' || kind === 'finial') {
    if (kind === 'finial') {
      // Draw the crest in the same instance as the plinth. The placement ties it to the lamp head.
      s.paint(BRONZE).tube([0, 10.23, 0], [0, 10.9, 0], 0.046, 0.05, 4)
        .ring([0, 11.24, 0], Z, 0.413, 0.327, 16)
        .tube([0, 11.63, 0], [0, 12.06, 0], 0.065, 0, 5);
      // The gilded relief reads as a silhouette inside the ring.
      s.paint(0xb59555).bar([-0.07, 11.12], [0.07, 11.38], 0.14)
        .bar([0.04, 11.25], [0.2, 11.36], 0.053).bar([0.02, 11.28], [0.19, 11.2], 0.052)
        .bar([-0.05, 11.16], [-0.2, 11.06], 0.06).bar([-0.06, 11.16], [0.07, 11.01], 0.052)
        .ring([-0.14, 11.33, 0], Z, 0.108, 0.063, 8);
      s.paint(STONE).box([0, 0.52, 0], [0.57, 1.14, 0.57], 'y-');
      s.paint(BASE).box([0, 1.1, 0], [0.62, 0.15, 0.62]);
      s.paint(BRONZE).turned(O, UP, [[0.27, 1.16], [0.18, 1.64], [0.24, 1.75], [0.16, 1.91]], 6, 1);
    } else {
      s.paint(BASE).tube([0, -0.05, 0], [0, 0.25, 0], 0.31, 0.31, 10, 1);
      s.paint(IRON).turned(O, UP, [[0.31, 0.23], [0.24, 0.35], [0.23, 1.17], [0.29, 1.31],
        [0.2, 1.44], [0.18, 1.81], [0.25, 1.89], [0.158, 2.08]], 10, 1);
      // A fluted base and the open cage halfway up the shaft.
      for (let j = 0; j < 8; j++) {
        const a = j * Math.PI / 4, slice = (r, y) => [r * Math.cos(a), y, r * Math.sin(a)];
        s.paint(BRONZE).tube(slice(0.23, 0.42), slice(0.23, 1.16), 0.036, 0.046, 5);
        s.paint(CAP).tube(slice(0.414, 3.46), slice(0.365, 3.88), 0.023, 0.023, 4);
      }
      s.paint(IRON).turned(O, UP, [[0.17, 3.09], [0.33, 3.22], [0.424, 3.38], [0.424, 3.48],
        [0.194, 3.5], [0.16, 3.91]], 12, 1);
      s.paint(CAP).tube([0, 3.856, 0], [0, 3.908, 0], 0.375, 0.375, 12).ring([0, 3.908, 0], UP, 0.375, 0.331, 12);
      for (const x of [-0.19, 0.19]) s.paint(IRON).pipe(circle(x, 6.14, 0.154, 12), 0.028, 4);
    }
    for (const h of [2.4, 4.45, 5.9, 6.35]) {
      s.paint(BRONZE).turned(O, UP, [[0.16, h - 0.09], [0.26, h], [0.26, h + 0.065], [0.16, h + 0.105]], 8, 0);
    }
  } else if (kind === 'flare') {
    s.paint(STEEL).turned(O, UP, [[0.29, -0.03], [0.27, 0.11], [0.16, 0.27]], far ? 5 : 10, 1);
  } else return bay(kind, far);
  return s;
}

const shapes = new Map();
// Shared geometry and the deck's own weather material. NearBatches removes each set with its tile.
function instances(rows, material, near) {
  const out = [];
  for (const [kind, transforms] of rows) for (const far of [false, true]) {
    // Keep detail where it reads. Thin collars and finials can fade with screen size as one batch.
    const size = { foot: 0.23, finial: 0.225, return: 1.1, cap: 1.1 }[kind];
    if (size && far) continue;
    const split = kind === 'iron' ? 70 : kind === 'blade' ? 60 : 42;
    const name = `bridge:${kind}/${far ? 'far' : 'near'}`;
    if (!shapes.has(name)) shapes.set(name, detail(kind, far).geometry(name));
    const mesh = new THREE.InstancedMesh(shapes.get(name), material, transforms.length);
    mesh.name = name;
    mesh.userData.part = 'decks';
    transforms.forEach((matrix, i) => mesh.setMatrixAt(i, matrix));
    // A small viewport can still draw the lamp heads at 500 m. Keep their shafts
    // and the full-height hangers in range even after the railings disappear.
    const height = kind === 'blade' ? 8 : kind === 'hanger' ? 5 : size ?? 1.1;
    near.add(mesh, name, height, false, size ? null : far ? { from: split } : { to: split });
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

// A cut bridge shell can still poke up along its outer edge. Sink only these measured bands
// of shell vertices to just below the paving, before computing the face normals. Keep the
// input tile intact. Repeated corners get the same height on every face.
function shellTrim(paths) {
  const edges = paths.filter((p) => p.shellTrim).map((r) => {
    const z = r.level.map((p) => p[1]);
    return { r, low: Math.min(...z) - 0.02, high: Math.max(...z) + 0.5 };
  });
  if (!edges.length) return null;
  return ({ b, k, q, o: [x, y, z] }, raw) => {
    let v = 0, out = raw;
    for (let i = 0; i < b.length; i++) {
      const start = v;
      v += 3 * b[i];
      if (k?.[i] !== 1) continue; // Mosty 3D only
      for (const { r, low, high } of edges) for (let t = start; t < v; t += 3) {
        const h = z + raw[t + 2] * q;
        if (h < low || h > high) continue;
        const [s, l] = r.local(x + raw[t] * q, y + raw[t + 1] * q);
        if (!r.shellTrim.some(([a, b, lo, hi]) => s >= a && s <= b && l >= lo && l <= hi)) continue;
        const top = r.grade(s);
        if (h < top - 0.02 || h > top + 0.5) continue;
        if (out === raw) out = raw.slice();
        out[t + 2] = Math.floor((top - 0.035 - z) / q);
      }
    }
    return out;
  };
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

// One material for all tiles. The lamp field already tracks dusk. The fourth vertex byte here
// represents reflected light on each surface, so there is no renderer light per bay or roundel.
// City startup samples both render targets, even when the first tile has
// no bridge. The lamp body uses per-instance colours, the railings do not.
export function bridgeSamples(geometry, deck) {
  const lamp = new THREE.InstancedMesh(lampPart('post', 'far'), lampMaterial(), 1);
  lamp.setColorAt(0, new THREE.Color());
  return [lamp, new THREE.InstancedMesh(geometry, deck, 1), new THREE.Mesh(geometry, trussMaterial())];
}

// Only structural heads belong in the daytime scene. A first bridge can
// also be reached at night, while the street field owns the current level.
export function daylightHeads(parent) {
  const group = new THREE.Group(), level = lampLevel.value;
  const heads = new LampField(group, { days: false });
  lampLevel.value = level;
  parent.add(group);
  return heads;
}

let truss = null;
function trussMaterial() {
  if (truss) return truss;
  const m = weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }),
    { wet: 0.81, snow: 0.48 });
  const base = m.onBeforeCompile.bind(m), key = m.customProgramCacheKey.bind(m);
  m.customProgramCacheKey = () => `${key()}-truss`;
  m.onBeforeCompile = (sh, renderer) => {
    base(sh, renderer);
    sh.uniforms.uTruss = lampLevel;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float lit; varying float vWash;')
      .replace('#include <color_vertex>', '#include <color_vertex>\nvWash = lit;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uTruss; varying float vWash;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += uTruss * vWash * vec3(0.82, 0.97, 1.12) * (vec3(0.07) + 2.7 * diffuseColor.rgb);`);
  };
  return (truss = m);
}

// The old bridge's cut shell still forms the soffit. Stand the outer girder, its flanges and the
// steelwork in front of it. One strip of web per railing bay and two small lights in each strip.
function arches(r, own, out) {
  if (!r.arches) return;
  const s = new LampSolid();
  const paint = (c, wash) => { s.shines = Math.round(255 * wash); return s.paint(c); };
  for (const k of [-1, 1]) {
    const run = k > 0 ? r.left[0] : r.right[0];
    const normal = new THREE.Vector3(-k * r.v, 0, -k * r.u);
    const edge = (m) => {
      const j = run.findIndex(([a]) => a >= m);
      const [a, l] = run[j - 1], [b, w] = run[j];
      return r.at(m, l + (w - l) * (m - a) / (b - a) + k * 0.32);
    };
    const vec = ([x, y, z], h, d) => new THREE.Vector3(x, z + h, -y).addScaledVector(normal, d);
    const face = (a, b, c, d) => k < 0 ? s.quad(a, b, c, d) : s.quad(d, c, b, a);
    // The stone facing returns round each river pier. Its top follows the surveyed nose,
    // with broad ashlar courses below the projecting ledge.
    for (let j = 1; j < r.arches.length; j++) {
      const lo = r.arches[j - 1][1], hi = r.arches[j][0];
      if (!own(edge((lo + hi) / 2))) continue;
      const a = edge(lo), b = edge(hi), z = (a[2] + b[2]) / 2;
      a[2] = b[2] = z;
      const nose = [[0, 0.12], [0.23, 0.98], [0.77, 0.98], [1, 0.12]];
      for (let i = 1; i < nose.length; i++) {
        const [u, d] = nose[i - 1], [v, e] = nose[i], p = mid(a, b, u), q = mid(a, b, v);
        const point = (t, h, out) => vec(mid(p, q, t), h, d + (e - d) * t + out);
        const band = (h, top, out, left = 0, right = 1) =>
          face(point(left, h, out), point(right, h, out), point(right, top, out), point(left, top, out));
        paint(0x514b44, 0.02);
        band(-12.2, -0.5, 0);
        for (let n = 0; n < 21; n++) {
          const top = -0.55 - n * 0.55, width = i === 2 ? 0.36 : 0.67;
          paint(n % 3 === 0 ? 0x918479 : 0x978c81, i === 2 ? 0.01 : 0.35 * Math.max(0, 1 - n / 14));
          for (let t = n % 2 ? -width / 2 : 0; t < 0.99; t += width) {
            band(top - 0.532, top, 0.02, Math.max(0, t), Math.min(t + width - 0.009, 1));
          }
        }
        paint(0x766961, 0.06);
        band(-0.57, -0.19, 0.08);
        paint(0xa39687, 0.05);
        band(-0.19, -0.035, 0.16);
        face(point(0, -0.035, 0.16), point(1, -0.035, 0.16), point(1, -0.035, -1.3), point(0, -0.035, -1.3));
      }
    }
    for (const [lo, hi, depth] of r.arches) {
      const n = Math.round((hi - lo) / r.pitch), start = s.lit.length;
      const chord = (t) => -1.01 - depth * (2 * t - 1) ** 2;
      for (let i = 0; i < n; i++) {
        const a = edge(lo + (hi - lo) * i / n), b = edge(lo + (hi - lo) * (i + 1) / n);
        if (!own(mid(a, b))) continue;
        const h = chord(i / n), g = chord((i + 1) / n);
        const at = (t, y, d, curved = true) => vec(mid(a, b, t), y + (curved ? h + (g - h) * t : 0), d);
        const strip = (y, z, depth, curved = true, p = 0, q = 1) => {
          face(at(p, y, depth, curved), at(q, y, depth, curved), at(q, z, depth, curved), at(p, z, depth, curved));
        };
        // Shadow behind the open braces. Two planes of lattice give depth at an oblique angle.
        paint(0x172b29, 0.23);
        face(at(0, 0.22, -0.02), at(1, 0.22, -0.02), at(1, -0.3, -0.02, false), at(0, -0.3, -0.02, false));
        const brace = (p, q, d, width, colour, light) => {
          const u = at(p, 0.19, d), v = at(q, -0.36, d, false);
          const w = new THREE.Vector3().crossVectors(normal, v.clone().sub(u)).normalize().multiplyScalar(width);
          paint(colour, light).quad(u.clone().sub(w), v.clone().sub(w), v.clone().add(w), u.clone().add(w));
        };
        if (Math.min(h, g) < -1.28) {
          const p = i < n / 2 ? 0 : 1;
          brace(1 - p, p, 0.036, 0.064, 0x566e66, 0.85);
          brace(0.52, 0.52, 0.046, 0.048, 0x42594e, 0.64);
          for (const [f, t] of [[p, 1 - p], [0, 0]]) {
            brace(f, t, 0.075, 0.097, 0x4a655d, 0.76);
            brace(f, t, 0.092, 0.052, 0x85a69a, 0.99);
          }
        }
        // The level fascia and the feet of the uprights.
        paint(IRON, 0.15);
        strip(-0.63, -0.035, 0.14, false);
        face(at(0, -0.035, 0.14, false), at(1, -0.035, 0.14, false),
          at(1, -0.035, -0.56, false), at(0, -0.035, -0.56, false));
        paint(BRONZE, 0.09);
        strip(-0.18, -0.118, 0.16, false);
        for (let j = 0; j < 5; j++) strip(-0.54, -0.18, 0.165, false, j / 5, j / 5 + (j ? 0.022 : 0.064));
        paint(CAP, 0.44);
        strip(-0.63, -0.555, 0.18, false);
        // Flat web between two flanges. A darker plate and paired rows of rivets at the joint.
        paint(0x8eafa5, 0.14);
        strip(-0.39, 0.39, 0.2);
        paint(0x526c64, 0.13);
        strip(-0.39, 0.39, 0.215, true, 0, 0.026);
        for (const sign of [-1, 1]) {
          const y = sign * 0.39;
          paint(IRON, 0.21);
          strip(y - 0.041, y + 0.041, 0.28);
          face(at(0, y, 0.28), at(1, y, 0.28), at(1, y, -0.4), at(0, y, -0.4));
          paint(0x456259, 0.15);
          for (const t of [0.06, 0.24, 0.76, 0.94]) s.disc(at(t, sign * 0.273, 0.212), normal, 0.027, 5);
        }
        for (const t of [0.383, 0.617]) {
          paint(0x233d37, 0.053).disc(at(t, 0, 0.227), normal, 0.224, 16);
          paint(0x43615b, 0.13).disc(at(t, 0.012, 0.239), normal, 0.152, 12);
          paint(0xa8c1bc, 1).disc(at(t, 0.012, 0.254), normal, 0.101, 12);
        }
      }
      // A cool wash concentrated at the springings. The lenses keep their own white cores.
      for (let i = start; i < s.lit.length; i++) {
        const m = (s.pos[3 * i] - r.axis[0]) * r.u + (-s.pos[3 * i + 2] - r.axis[1]) * r.v;
        const d = Math.min(m - lo, hi - m);
        if (s.lit[i] === 255) continue;
        s.lit[i] = Math.round(s.lit[i] * (0.055 + 0.945 * Math.exp(-(((d - 2) / 10) ** 2))));
      }
    }
  }
  if (s.triangles) {
    const mesh = new THREE.Mesh(s.geometry('bridge:arch'), trussMaterial());
    mesh.name = 'bridge:arch'; mesh.userData = { part: 'decks', own: true };
    out.push(mesh);
  }
}

// Follow the centre of the fitted track bed and the actual inner sidewalk edges, including
// the widening at the stop. These are narrow strips of paint, never changes to a running height.
function roadPaint(r, deck, meshes, material) {
  if (!r.markings) return;
  const { header: h, at, end, buf } = deck, A = new Float32Array(buf, at, (end - at) >> 2);
  const { origin, drift, kerbs: [lo, hi] } = r.markings;
  const s = new Solid();
  const point = (i) => {
    const [d, l] = r.local(A[i] + h.o[0], A[i + 1] + h.o[1]);
    return [d, l - (origin + drift * d), A[i + 2] + h.o[2]];
  };
  const top = ([d, l, z], offset) => {
    const [x, y] = r.at(d, l + origin + drift * d + offset);
    return [x, z + 0.012, -y];
  };
  let i = 0;
  h.runs.forEach(([n], k) => {
    const stop = i + n * 3, cls = h.classes?.[k];
    if (cls === 'sidewalk' || cls === 'bed:embedded') for (; i < stop; i += 9) {
      const tri = [point(i), point(i + 3), point(i + 6)];
      if (tri.some(([d, , z]) => d < r.level[0][0] || d > r.level.at(-1)[0] || Math.abs(z - r.grade(d)) > 0.35)) continue;
      const edge = [];
      if (cls === 'sidewalk') {
        for (const p of tri) if (Math.abs(p[1]) >= lo && Math.abs(p[1]) <= hi) edge.push(p);
      } else {
        for (let j = 0; j < 3; j++) {
          const a = tri[j], b = tri[(j + 1) % 3];
          if ((a[1] > 0) !== (b[1] > 0)) edge.push(mid(a, b, a[1] / (a[1] - b[1])));
        }
      }
      if (edge.length !== 2) continue;
      const [a, b] = edge.sort((a, b) => a[0] - b[0]);
      if (b[0] - a[0] < 0.002) continue;
      const kerb = cls === 'sidewalk', x = kerb ? Math.min(0, Math.sign(a[1]) * 0.13) : -0.063;
      const y = x + (kerb ? 0.13 : 0.126);
      s.paint(kerb ? 0xcececa : 0xe9e5d7).quad(top(a, x), top(b, x), top(b, y), top(a, y));
    }
    i = stop;
  });
  if (!s.idx.length) return;
  const mesh = new THREE.Mesh(s.geometry('bridge:markings'), material);
  mesh.name = 'bridge:markings'; mesh.userData = { part: 'decks', own: true };
  meshes.push(mesh);
}

// The right sidewalk is missing between a road and a narrow outer strip. Follow their own
// edges at the opposite sidewalk's elevation. Its raised kerb covers the cut edge of the shell.
function rightPath(r, own, meshes, material) {
  if (!r.rightPath) return;
  const s = new Solid();
  const section = ([d, inside, outside, z]) => {
    const point = (l, h) => {
      const [x, y] = r.at(d, l);
      return [x, z + h, -y];
    };
    return [point(inside, -0.22), point(inside, 0), point(inside - 0.18, 0),
      point(outside, 0), point(outside, -0.22)];
  };
  for (let j = 1; j < r.rightPath.length; j++) {
    const p = r.rightPath[j - 1], q = r.rightPath[j];
    if (!own(r.at((p[0] + q[0]) / 2, (p[1] + p[2]) / 2))) continue;
    const a = section(p), b = section(q);
    for (let i = 0; i < 4; i++) {
      s.paint([0x968e83, 0xbab5ac, 0xaaa49c, 0x918b82][i]).quad(a[i], a[i + 1], b[i + 1], b[i]);
    }
    if (j === 1) s.fan([a[4], a[3], a[1], a[0]]);
    if (j === r.rightPath.length - 1) s.fan([b[0], b[1], b[3], b[4]]);
  }
  if (!s.idx.length) return;
  const mesh = new THREE.Mesh(s.geometry('bridge:footway'), material);
  mesh.name = 'bridge:footway'; mesh.userData = { part: 'decks', own: true };
  meshes.push(mesh);
}

// Assign a different crown pin to every rod. Order the two staggered rows by their
// intended rake, then use their ranks as stations on the actual arch. This turns the
// first and last diagonals progressively upright without stacking pins at the ends.
function hangers(r, own, put, place, span) {
  if (!r.hangers) return;
  const { ends: [a, b], pairs, lateral, crown, median } = r.hangers, pitch = (b - a) / (pairs - 1);
  const gap = (s) => r.hangers.origin + r.hangers.drift * s;
  const stagger = (j) => j % 2 ? 1 : -1;
  const rake = (j) => j + stagger(j) * Math.min(j, pairs - j - 1, 4);
  const pins = Array.from({ length: pairs }, (_, j) => j).sort((i, j) => rake(i) - rake(j));
  for (const k of [-1, 1]) {
    const foot = (s) => r.at(s, gap(s) + k * lateral);
    const [from, to] = median ?? [a, b], n = Math.max(1, Math.round((to - from) / (pitch * 2)));
    for (let j = 0; j < n; j++) {
      const p = foot(from + (to - from) * j / n), q = foot(from + (to - from) * (j + 1) / n);
      if (own(mid(p, q))) span('median', p, q);
    }
    const arch = (t, shift, drop) => {
      const end = Math.max(1, crown.findIndex(([d]) => d >= t)), p = crown[end - 1], q = crown[end];
      const [, half, right, left = right] = mid(p, q, (t - p[0]) / (q[0] - p[0]));
      return r.at(t, gap(t) + k * (half + shift), (k > 0 ? left : right) - drop);
    };
    for (let i = 0; i < pairs; i++) {
      const j = pins[i], side = stagger(j);
      const s = a + pitch * j - (j === pairs - 1 ? 0 : side * (pitch / 2 - 0.405));
      const t = a + pitch * i, sign = Math.sign(t - s) || 1;
      // Separate planes keep the two rods apart at each crossing.
      const offset = side * 0.145;
      const A = r.at(s, gap(s) + k * (lateral + offset), r.grade(s) + 0.874);
      const B = arch(t, offset, 0.249);
      if (own(A)) put('plate', A, sign * r.u, sign * r.v);
      if (own(B)) put('plate', B, -sign * r.u, -sign * r.v, 0, -1, -1);
      if (i % 2) {
        const recess = arch(t - pitch / 2, 0, 0);
        if (own(recess)) put('recess', recess, r.u, r.v);
      }
      if (!own(mid(A, B))) continue;
      const start = new THREE.Vector3(A[0], A[2], -A[1]), stop = new THREE.Vector3(B[0], B[2], -B[1]);
      const d = stop.clone().sub(start), scale = new THREE.Vector3(1, d.length(), 1);
      place('hanger', new THREE.Matrix4().compose(start.lerp(stop, 0.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()), scale));
    }
  }
}

function onBridge(r, x, y, z) {
  const [s, l] = r.local(x, y);
  if (r.mastRange && (s < r.mastRange[0] || s > r.mastRange[1])) return false;
  if (s < r.level[0][0] - 1 || s > r.level.at(-1)[0] + 1 || Math.abs(z - r.grade(s)) > 1.5) return false;
  const runs = l > 0 ? r.left : r.right;
  return runs.some((run) => s >= run[0][0] - 1 && s <= run.at(-1)[0] + 1 &&
    Math.abs(l) <= Math.max(...run.map((q) => Math.abs(q[1]))) + 1);
}

// The wire builder and the bridge use the same test to exchange just the shaft.
function carriesHead(r, p) {
  if (!Number.isFinite(p.zg) || !onBridge(r, p.x, p.y, p.zg)) return false;
  const [s, l] = r.local(p.x, p.y);
  if (Math.abs(l) < (r.minOffset ?? 3.5)) return false;
  const arch = r.hangers?.median ?? r.hangers?.ends;
  return !arch || s < arch[0] || s > arch[1];
}

export function replacesShaft(records) {
  const white = records.filter((r) => r.head === 'flat').map(frame);
  return white.length ? (p) => white.some((r) => carriesHead(r, p)) : null;
}

// Attach to the actual masts, including supports placed where there was no archive light record.
// Keep the survey's arms and ropes in buildOverhead. A lamp from the quay below stays on that quay.
export function bridgeLights(paths, lamps, masts, put) {
  const claimed = new Set(), heads = [], sources = [];
  for (const r of paths) {
    if (!r.head) continue;
    for (const p of masts.values()) {
      if (!carriesHead(r, p)) continue;
      const [s, l] = r.local(p.x, p.y), along = Math.atan2(r.u, r.v) * 180 / Math.PI;
      const matches = lamps.filter((q) => Math.hypot(q.x - p.x, q.y - p.y) < 1.7 && Math.abs(q.gz - p.zg) < 1.6);
      if (r.head === 'column' && !matches.length) continue;
      for (const q of matches) claimed.add(q);
      const heading = along + (r.head === 'pendants' ? 0 : Math.sign(l) * (r.head === 'short' ? -90 : 90));
      const paint = { pendants: BRONZE, lantern: BRONZE, flat: WHITE, short: 0x383c41, column: 0x525b50 }[r.head];
      heads.push({ ...matches[0], mast: [p.x, p.y], gz: p.zg, heading, lamp: r.head, lampBy: 'bridge', paint, day: true });
      sources.push({ crossing: r.id, mast: [p.x, p.y], lamp: r.head, records: matches.map((q) => q.id) });
      const base = [p.x, p.y, r.grade(s)];
      if (r.head === 'flat') put('blade', base, Math.sign(l) * r.u, Math.sign(l) * r.v, 0, (p.zg + headAt(p) - base[2]) / 8);
      if (r.head === 'pendants') put('foot', base, r.u, r.v);
      if (r.head === 'lantern') put('finial', base, r.v, -r.u, 0, (p.zg + headAt(p) + 2.98 - base[2]) / 10.83);
      if (r.head === 'twin' || r.head === 'quad') {
        const pier = (l > 0 ? r.left : r.right).some((run) => run.some(([m, , kind]) => kind === 'pier' && Math.abs(m - s) < 1.8));
        put('flare', [p.x, p.y, base[2] + (r.head === 'twin' ? 1.2 : pier ? 1.1 : 0)], r.u, r.v);
      }
    }
    for (const q of lamps) {
      if (claimed.has(q) || !onBridge(r, q.x, q.y, q.gz)) continue;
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
  const put = (kind, [x, y, z], u, v, rise = 0, height = 1, depth = 1) => {
    const d = Math.hypot(u, v);
    place(kind, new THREE.Matrix4().set(u, 0, depth * v / d, x, rise, height, 0, z, -v, 0, depth * u / d, -y, 0, 0, 0, 1));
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
  const span = (style, a, b, depth = 1) => put(style, mid(a, b), b[0] - a[0], b[1] - a[1], b[2] - a[2], 1, depth);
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
      const points = run.map(([s, l, , bow], i) => {
        // The two outer posts of a lookout need the same inset along the street as
        // across it. At the middle post the returns meet and these insets cancel.
        const inward = (bow ? 1 : 0) - (run[i - 1]?.[3] ? 1 : 0);
        return r.at(s + inward * Math.abs(offset), l + offset);
      });
      for (let j = 1; j < points.length; j++) {
        const a = points[j - 1], b = points[j], d = distance(a, b), n = run[j - 1][3] ? 1 : Math.max(1, Math.round(d / pitch));
        let count = 0;
        for (let i = 0; i < n; i++) {
          const p = mid(a, b, i / n), q = mid(a, b, (i + 1) / n);
          p[2] = r.grade(r.local(...p)[0]); q[2] = r.grade(r.local(...q)[0]);
          const start = i === 0 && run[j - 1][2], end = i === n - 1 && run[j][2];
          if (own(mid(p, q))) {
            const h = foot(p), z = foot(q);
            if (h === null || z === null) { gaps.push({ id: r.id, side, at: p, reason: 'outside fitted pavement' }); continue; }
            p[2] = h; q[2] = z;
            const bow = run[j - 1][3];
            if (bow) {
              const reverse = side === 'left'; // local z points to the right of the oriented bay
              span('lookout', reverse ? q : p, reverse ? p : q, bow / BOW);
            } else if (d < 1.6 && profile === 'balusters') span('shortStone', p, q);
            else span(profile === 'iron' && d < 1.6 ? 'return' : profile, p, q);
            count++;
          }
          if (own(p) && (start || profile === 'balusters')) post(start || 'post', p, r);
          if (j === points.length - 1 && i === n - 1 && own(q) && (end || profile === 'balusters')) post(end || 'post', q, r);
        }
        if (count) runs.push({ id: r.id, side, from: run[j - 1][0], to: run[j][0], profile, count });
      }
    }
    roadPaint(r, deck, meshes, material);
    rightPath(r, own, meshes, material);
    arches(r, own, meshes);
    hangers(r, own, put, place, span);
  }
  const lights = bridgeLights(paths, lamps, masts, put);
  meshes.push(...instances(rows, material, near));
  const path = paths.find((p) => p.path);
  const surface = path && ((x, y, z, cls) => {
    const [s, l] = path.local(x, y);
    if (cls === 'deck' && !path.pathInfill?.some(([lo, hi]) => l >= lo && l <= hi)) return null;
    const runs = l > 0 ? path.left : path.right;
    return Math.abs(l) < 9 && Math.abs(z - path.grade(s)) < 0.35 &&
      runs.some((run) => s >= run[0][0] && s <= run.at(-1)[0]) ? path.path : null;
  });
  return { meshes, lamps: lights.lamps, surface, trim: shellTrim(paths), review: { records, runs, gaps, sources: lights.sources } };
}

export function paintRecords(records, lamps, supports) {
  const anchors = new Map(supports.filter((a) => a.kind === 'catenary_pole').map((a) => [a.id, { x: a.x, y: a.y, zg: a.gz }]));
  return bridgeLights(records.map(frame), lamps, anchors, () => {}).lamps.filter((r) => r.day);
}
