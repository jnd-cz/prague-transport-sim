// SPDX-License-Identifier: AGPL-3.0-or-later
// The Christmas lights on Prague's lamp masts (#1089), each of light rope on a frame of grey tube clamped to the mast: stars,
// fountains and ribbons, and the figures of Hartigova and Seifertova, which look like children's drawings. Drawn here afresh
// in the same kind and size as the maintainer's photos of the winters 2025 and 2026 show (docs/research/street-lamps.md), not
// traced from them.
// Fetched on a day of the season alone, once lamps stand (src/tileObjects.js dress, standLamps). Which
// lamp carries which is the records' `xmas` (tools/lamp_types.py).
//
// A figure stands on y 0 at its mast's foot and hangs out along +x, the way the lamp's arm goes, flat on z 0. DIM gives its
// lowest and highest point and how far out it goes; the drawing below is in rough metres and stretched to that.
import { DIM, LampSolid, register, ROPE, CREAM, COLD, BLUE } from './lampModels.js';

const RAD = Math.PI / 180, TUBE = 0xa9adad, DAY = 0xc9c8bd, DAY_BLUE = 0x3a4f9a, FROM = 0.24; // (the frame's upright 0.20 m from the mast's axis)
const arc = (x, y, r, a, b, n, ry = r) => Array.from({ length: n + 1 }, (_, i) => { const f = (a + (b - a) * i / n) * RAD; return [x + r * Math.cos(f), y + ry * Math.sin(f)]; });
// a smooth line through the points, n pieces between two
function curve(P, n) {
  const out = [P[0]], at = (i) => P[Math.max(0, Math.min(P.length - 1, i))];
  for (let i = 0; i + 1 < P.length; i++) for (let k = 1; k <= n; k++) {
    const t = k / n, [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    out.push([0, 1].map((q) => 0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t ** 3)));
  }
  return out;
}
const mirror = (P, x) => P.map(([a, b]) => [2 * x - a, b]);
const star = (x, y, R, r, n, a0) => Array.from({ length: 2 * n + 1 }, (_, i) => { const f = (a0 + i * 180 / n) * RAD, q = i % 2 ? r : R; return [x + q * Math.cos(f), y + q * Math.sin(f)]; });
// two closed eyes and a smile
const ring = (x, y, r, n, ry = r) => arc(x, y, r, 90, 450, n, ry);
// a small star: from afar three lines through its middle
const spark = (n, x, y, R, r, k, a0) => (n > 4 ? [star(x, y, R, r, k, a0)] : [0, 60, 120].map((a) => arc(x, y, R * 0.9, a0 + a, a0 + a + 180, 1)));
// a snowflake of six arms, near with two twigs on each
const flake = (n, x, y, R) => [0, 60, 120].map((a) => arc(x, y, R, a, a + 180, 1)).concat(n > 4 ? [0, 1, 2, 3, 4, 5].map((i) => [-38, 0, 38].map((d) => { const f = i * 60 * RAD, g = (i * 60 + d) * RAD, r = R * 0.45; return [x + r * Math.cos(f) + (d ? r * 0.75 * Math.cos(g) : 0), y + r * Math.sin(f) + (d ? r * 0.75 * Math.sin(g) : 0)]; })) : []);
const spiral = (x, y, R, a, b, n, r = R * 0.25) => Array.from({ length: n + 1 }, (_, i) => { const t = i / n, f = (a + (b - a) * t) * RAD, q = R + (r - R) * t; return [x + q * Math.cos(f), y + q * Math.sin(f)]; });
// the line `d` to the left of another
const beside = (P, d) => P.map((p, i) => { const a = P[Math.max(0, i - 1)], b = P[Math.min(P.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [p[0] - (b[1] - a[1]) / l * d, p[1] + (b[0] - a[0]) / l * d]; });
// n small lamps along a line, zigzag `w` to its sides; and `m` across at each, between two lines
const along = (P, n, w = 0) => Array.from({ length: n }, (_, i) => { const t = (i + 0.5) / n * (P.length - 1), k = Math.floor(t), f = t - k, [a, b] = [P[k], P[k + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]), q = (i % 2 ? w : -w) / l; return [a[0] + (b[0] - a[0]) * f - (b[1] - a[1]) * q, a[1] + (b[1] - a[1]) * f + (b[0] - a[0]) * q]; });
const between = (A, B, n, m) => { const a = along(A, n), b = along(B, n); return a.flatMap((p, i) => Array.from({ length: m }, (_, j) => { const f = (j + (i % 2 ? 0.3 : 0.7)) / m; return [p[0] + (b[i][0] - p[0]) * f, p[1] + (b[i][1] - p[1]) * f]; })); };
// what gives another light than the figure's own
const of = (light, ...P) => P.map((p) => Object.assign(p, { light }));
const face = (x, y, k) => [arc(x - 0.17 * k, y, 0.08 * k, 20, 160, 4), arc(x + 0.17 * k, y, 0.08 * k, 20, 160, 4), arc(x, y - 0.06 * k, 0.24 * k, 212, 328, 6)];

// The lights: the byte their faces shine by (src/lampMaterials.js), the kinds of the glow round the rope and round it all
const LIGHTS = { gold: [ROPE, 'rope', 'figure'], cream: [CREAM, 'ropeCream', 'figureCream'], white: [COLD, 'ropeWhite', 'figureWhite'], blue: [BLUE, 'ropeBlue', 'figureBlue'] };
// each: `light` of its rope, gold unless named; `rope` its lines, `small` those the far level leaves out (`of` gives a line
// another light), `dots` the places of small lamps by their light; `both`: the same again on the mast's other side
const DRAW = {
  star(n) {
    const x = 0.5, y = 1.35, turn = (P) => P.map(([a, b]) => [2 * x - a, 2 * y - b]);
    const outer = arc(x - 0.27, y + 0.72, 0.58, 80, -38, n), inner = arc(x - 0.27, y + 0.62, 0.38, 80, -20, n), chain = arc(x - 0.27, y + 0.67, 0.48, 76, -30, 12);
    // (the lamps between the two stars: a ring of them at three depths)
    const fill = Array.from({ length: 42 }, (_, i) => { const a = i * 137.5 * RAD, lobe = 0.5 + 0.5 * Math.cos(6 * a - 90 * 6 * RAD), r = 0.23 + (0.05 + 0.2 * lobe) * ((i % 3 + 0.5) / 3); return [x + r * Math.cos(a), y + r * Math.sin(a)]; });
    return { rope: [star(x, y, 0.56, 0.323, 6, 90), outer, inner, turn(outer), turn(inner)], small: [star(x, y, 0.19, 0.11, 6, 90)], dots: { white: [...fill, ...chain, ...turn(chain)] } };
  },
  comet(n) {
    const x = 0.95, y = 1.65, p = (deg, r) => [x + r * Math.cos(deg * RAD), y + r * Math.sin(deg * RAD)], R = 0.72, r = 0.36;
    const tail = curve([p(172, r), [0.30, 1.05], [0.12, 0.15]], n), back = curve([[0.62, 0.15], [0.74, 0.85], p(244, r)], n);
    return { rope: [[...tail, [0.21, 0], [0.29, 0.2], [0.37, 0], [0.45, 0.2], [0.53, 0], ...back, p(280, R), p(316, r), p(352, R), p(28, r), p(64, R), p(100, r), p(136, R), p(172, r)]],
      small: face(x, y + 0.08, 1) };
  },
  angel(n) {
    const rays = [[0.62, 1.36, 0.05, 0], [0.98, 1.35, 0.70, 0], [1.32, 1.34, 1.38, 0], [1.66, 1.33, 2.05, 0]].map(([a, b, c, d]) => [[a, b], [c, d]]);
    return { rope: [arc(1.45, 1.75, 0.27, 0, 360, 2 * n), curve([[1.80, 1.80], [1.62, 2.10], [1.30, 2.10], [1.08, 1.86], [0.90, 1.88]], n), curve([[1.22, 1.62], [0.80, 1.70], [0.42, 1.86]], n), [[0.42, 1.86], [0.36, 1.56]],
      curve([[0.36, 1.56], [0.80, 1.46], [1.32, 1.47], [1.75, 1.42], [2.02, 1.52]], n), curve([[0.30, 1.37], [1.10, 1.35], [1.95, 1.32]], n), ...rays],
    small: [...face(1.46, 1.79, 0.62), curve([[1.00, 1.70], [0.74, 2.02], [0.80, 2.18], [1.02, 2.06], [1.12, 1.68]], 4), [[0.40, 1.78], [0.12, 1.84]], [[0.38, 1.66], [0.10, 1.66]]] };
  },
  girl(n) {
    const x = 0.625, both = (P) => [P, mirror(P, x)];
    return { rope: [arc(x, 1.85, 0.27, 0, 360, 2 * n), ...both(curve([[x, 2.20], [0.34, 2.06], [0.24, 1.60], [0.13, 0.85]], n)), [[0.50, 1.58], [0.42, 1.15], [0.30, 0], [0.95, 0], [0.83, 1.15], [0.75, 1.58]],
      ...both(curve([[0.42, 1.16], [0.14, 1.42], [0, 1.18], [0.12, 0.92], [0.38, 0.82]], n))],
    small: [arc(x, 2.33, 0.20, 0, 360, 10, 0.07), ...both([[0.31, 1.62], [0.25, 0.95]]), ...both([[0.38, 1.60], [0.35, 1.02]]), ...face(x, 1.90, 0.8)] };
  },
  bell(n) {
    const zig = (y, h, k) => Array.from({ length: k + 1 }, (_, i) => [0.37 + 0.76 * i / k, y + (i % 2 ? h : 0)]);
    return { rope: [curve([[0, 0.22], [0.24, 0.50], [0.33, 1.15], [0.37, 1.62], [0.52, 1.88], [0.75, 1.97], [0.98, 1.88], [1.13, 1.62], [1.17, 1.15], [1.26, 0.50], [1.50, 0.22]], n > 4 ? 4 : 1), curve([[1.50, 0.22], [0.75, 0.12], [0, 0.22]], n), [[0.24, 0.50], [1.26, 0.50]], zig(1.42, 0.16, 8), zig(1.12, 0.16, 8)],
      small: [arc(0.75, 2.12, 0.17, -25, 205, 8), arc(0.75, 0.13, 0.13, 180, 360, 6)] };
  },
  tree(n) {
    const row = (y, x0, x1, k) => Array.from({ length: k }, (_, i) => ring(x0 + (x1 - x0) * i / (k - 1 || 1), y + 0.03 * (i % 2), 0.085, 6));
    return { rope: [star(0.63, 2.32, 0.29, 0.12, 5, 84), [[0.63, 2.06], [0.04, 0.60], [1.27, 0.66], [0.63, 2.06]], [[0.50, 0.62], [0.47, 0], [0.80, 0], [0.79, 0.63]]],
      small: [...row(0.77, 0.22, 1.08, 5), ...row(1.01, 0.32, 0.97, 4), ...row(1.27, 0.43, 0.84, 3), ...row(1.52, 0.56, 0.74, 2), ...row(1.74, 0.63, 0.63, 1)] };
  },
  gift(n) {
    const loop = (x, y, a, l) => { const c = Math.cos(a * RAD) * l, s = Math.sin(a * RAD) * l; return curve([[x, y], [x + c * 0.6 - s * 0.28, y + s * 0.6 + c * 0.28], [x + c, y + s], [x + c * 0.6 + s * 0.28, y + s * 0.6 - c * 0.28], [x, y]], n > 4 ? 3 : 1); };
    return { rope: [[[0.02, 0], [0, 1.78], [1.20, 1.82], [1.24, 0.03], [0.02, 0]], [[0.64, 0.02], [0.60, 0.92], [0.57, 1.80]], [[0.01, 0.86], [0.60, 0.92], [1.22, 0.95]], loop(0.57, 1.82, 125, 0.56), loop(0.57, 1.82, 52, 0.60)],
      small: [loop(0.60, 0.92, 148, 0.44), loop(0.60, 0.92, 84, 0.46), loop(0.60, 0.92, 30, 0.44), [[0.60, 0.92], [0.44, 0.62]], [[0.60, 0.92], [0.80, 0.64]]] };
  },
  reindeer(n) {
    const k = n > 4 ? 4 : 1, leg = (x, w) => [[x + 0.10, 0.88], [x + 0.03, 0.34], [x, 0.10], [x + 0.06, 0], [x + w, 0], [x + w + 0.03, 0.12], [x + w + 0.02, 0.34], [x + w + 0.10, 0.84]];
    return { rope: [ring(1.36, 1.20, 0.46, 2 * n), curve([[0.98, 1.47], [0.62, 1.46], [0.30, 1.50], [0.24, 1.18], [0.42, 0.88], [0.70, 0.82], [0.95, 0.98]], k), leg(0.16, 0.20), leg(0.56, 0.20), [[1.18, 1.62], [1.02, 2.24]], [[1.54, 1.62], [1.66, 2.30]]],
      small: [curve([[0.27, 1.48], [0.14, 1.62], [0.06, 1.84]], 2), ring(0.06, 1.91, 0.06, 6), [[1.12, 1.85], [0.84, 2.02]], [[1.07, 2.06], [1.24, 2.24]], [[1.60, 1.94], [1.86, 2.10]], [[1.63, 2.10], [1.46, 2.28]],
        ring(1.28, 1.38, 0.06, 6), ring(1.46, 1.38, 0.06, 6), ring(1.37, 1.17, 0.08, 8), [[1.37, 1.09], [1.37, 0.98]], arc(1.37, 1.14, 0.24, 205, 335, 6)] };
  },
  snowman(n) {
    return { rope: [ring(0.98, 0.84, 0.44, 2 * n), ring(0.90, 1.52, 0.32, 2 * n), ring(0.86, 2.03, 0.22, 2 * n), [[0.58, 2.20], [1.14, 2.24]], [[0.70, 2.21], [0.74, 2.54], [1.00, 2.56], [1.03, 2.23]], [[1.20, 1.60], [1.68, 2.00]], [[0.60, 1.50], [0.12, 1.24]], [[0.84, 0.43], [0.80, 0.04], [0.62, 0]], [[1.12, 0.43], [1.20, 0.04], [1.38, 0.02]]],
      small: [[[1.50, 1.85], [1.74, 1.83]], [[1.50, 1.85], [1.50, 2.08]], [[0.28, 1.33], [0.04, 1.42]], [[0.28, 1.33], [0.20, 1.06]], ring(0.90, 1.62, 0.04, 5), ring(0.91, 1.42, 0.04, 5), ring(0.96, 1.02, 0.04, 5), ring(0.98, 0.80, 0.04, 5), ...face(0.86, 2.07, 0.62)] };
  },
  nicholas(n) {
    const k = n > 4 ? 3 : 1;
    return { rope: [[[0.38, 1.86], [0.59, 2.40], [0.66, 2.40], [0.92, 1.92], [0.38, 1.86]], curve([[0.39, 1.86], [0.38, 1.66], [0.64, 1.50], [0.90, 1.68], [0.91, 1.92]], k), [[0.48, 1.55], [0.36, 0.28], [0.98, 0.20], [0.82, 1.56]],
      [[0.16, 0.52], [0.13, 1.42], ...spiral(0.24, 1.44, 0.11, 180, -250, n > 4 ? 10 : 4, 0.03)], [[0.44, 1.20], [0.15, 1.12]], [[0.86, 1.24], [1.14, 0.98]]],
    small: [[[0.64, 1.38], [0.66, 0.56]], [[0.50, 1.22], [0.80, 1.20]], [[0.64, 1.98], [0.64, 2.24]], [[0.56, 2.12], [0.72, 2.12]], ring(1.17, 0.93, 0.055, 6), [[0.52, 0.26], [0.50, 0.03], [0.38, 0.01]], [[0.80, 0.22], [0.82, 0.01], [0.94, 0]], ...face(0.64, 1.76, 0.62)] };
  },
  church(n) {
    return { rope: [[[0.52, 0.94], [0.46, 1.74], [0.06, 1.72], [0.02, 0], [1.44, 0.02], [1.40, 0.92], [0.52, 0.94], [0.96, 1.30], [1.40, 0.92]], [[0, 1.72], [0.26, 2.14], [0.54, 1.74]], [[0.26, 2.14], [0.27, 2.60]], [[0.12, 2.42], [0.42, 2.42]]],
      small: [[[0.14, 1.20], ...arc(0.26, 1.38, 0.12, 180, 0, 6), [0.38, 1.20], [0.14, 1.20]], [[0.26, 1.20], [0.26, 1.50]], [[0.14, 1.34], [0.38, 1.34]], [[0.80, 0.02], ...arc(0.97, 0.42, 0.17, 180, 0, 6), [1.14, 0.02]], ring(0.96, 1.08, 0.07, 6)] };
  },
  carp(n) {
    const x = 0.55, both = (P) => [P, mirror(P, x)], side = curve([[0.42, 0.38], [0.18, 0.90], [0.10, 1.40], [0.22, 1.84], [x, 2.02]], n > 4 ? 4 : 2);
    return { rope: [...both(side), [[0.42, 0.38], [0.10, 0], [x, 0.13], [1.00, 0], [0.68, 0.38]], [[0.30, 1.94], [0.24, 2.34], [0.42, 2.16], [x, 2.36], [0.68, 2.16], [0.86, 2.34], [0.80, 1.94]], curve([[0.13, 1.62], [x, 1.46], [0.97, 1.62]], n > 4 ? 4 : 1)],
      small: [...both([[0.11, 1.42], [-0.02, 1.34], [0, 1.04], [0.15, 1.06]]), ring(0.72, 1.76, 0.07, 8), ...[[0.33, 1.26], [x, 1.26], [0.77, 1.26], [0.44, 1.06], [0.66, 1.06], [x, 0.86]].map(([a, b]) => arc(a, b, 0.11, 200, 340, 3))] };
  },
  ribbon(n) {
    const k = n > 4 ? 4 : 1, out = curve([[0.04, 2.95], [0.44, 2.70], [0.60, 2.24], [0.44, 1.74], [0.24, 1.30], [0.22, 0.88], [0.40, 0.42], [0.70, 0]], k), up = curve([[0.02, 2.46], [0.28, 2.36], [0.41, 2.08], [0.44, 1.74]], k), low = curve([[0.24, 1.30], [0.42, 0.98], [0.60, 0.66], [0.72, 0.48]], k);
    return { rope: [out, [[0.04, 2.95], ...up], [...low, [0.70, 0]], ...of('white', curve([[0.02, 2.08], [0.20, 1.98], [0.26, 1.64], [0.25, 1.28], [0.44, 1.10], [0.66, 1.06]], k), ...flake(n, 0.86, 1.04, 0.33))],
      small: [], dots: { white: [...between(out.slice(0, 3 * k + 1), up, 9, 2), ...between(out.slice(4 * k), low, 8, 2)] } };
  },
  wave(n) {
    const k = n > 4 ? 4 : 1, a = curve([[0.50, 2.95], [0.78, 2.66], [0.84, 2.24], [0.52, 1.82], [0.30, 1.44], [0.46, 0.96], [0.72, 0.56], [0.52, 0.02]], k), b = curve([[0.50, 2.95], [0.60, 2.60], [0.60, 2.26], [0.32, 1.90], [0.08, 1.44], [0.26, 0.90], [0.52, 0.52], [0.52, 0.02]], k);
    return { light: 'white', rope: [a, b, ...flake(n, 0.28, 2.58, 0.24), ...flake(n, 0.66, 1.42, 0.36), ...flake(n, 0.24, 0.36, 0.24)], small: [], dots: { white: between(a, b, 24, 2) } };
  },
  sheaf(n) {
    const k = n > 4 ? 3 : 1, rods = [[[0.27, 0], [0.13, 0.95], [0.12, 1.75], [0.24, 2.44]], [[0.28, 0], [0.24, 0.90], [0.34, 1.80], [0.60, 2.72]], [[0.29, 0], [0.32, 0.68], [0.50, 1.28], [0.72, 1.76]], [[0.30, 0], [0.38, 0.42], [0.52, 0.76], [0.68, 1.00]]].map((P) => curve(P, k));
    const stars = [[0.27, 2.66], [0.67, 2.95], [0.78, 1.94], [0.75, 1.17]], twigs = [[[0.23, 0.30], [0.19, 1.20], [0.34, 2.24]], [[0.28, 0.40], [0.38, 1.40], [0.72, 2.40]], [[0.34, 0.42], [0.44, 0.90], [0.60, 1.36]]].map((P) => curve(P, 3));
    return { light: 'cream', rope: [...(n > 4 ? rods.flatMap((P) => [beside(P, 0.028), beside(P, -0.028)]) : rods), ...stars.flatMap(([x, y]) => spark(n, x, y, 0.20, 0.10, 8, 78))], small: [],
      dots: { cream: twigs.flatMap((P, i) => along(P, [15, 15, 8][i], 0.025)) } };
  },
  fountain(n) {
    const k = n > 4 ? 3 : 1, S = [[0.46, 1.74, 0.17], [0.52, 1.43, 0.17], [0.43, 1.14, 0.13], [0.93, 0.92, 0.17], [1.14, 0.74, 0.16], [1.20, 0.47, 0.13], [0.66, 0.50, 0.13], [0.73, 0.22, 0.17]];
    return { light: 'cream', rope: [[[0.04, 0.04], [0.09, 0.46], [0.30, 0.80], [0.42, 1.01]], [[0.07, 0.02], [0.13, 0.44], [0.42, 0.84], [0.66, 1.14], [0.74, 1.54]], [[0.11, 0], [0.17, 0.42], [0.50, 0.86], [0.84, 1.08], [1.28, 1.16]], [[0.14, 0], [0.20, 0.38], [0.46, 0.78], [0.78, 0.95]], [[0.18, 0.02], [0.24, 0.34], [0.48, 0.60], [0.76, 0.66], [1.00, 0.48], [1.08, 0.26]]].map((P) => curve(P, k))
      .concat(S.flatMap(([x, y, r]) => spark(n, x, y, r, r * 0.45, 5, 82))), small: [[[0.50, 1.57], [0.48, 1.60]], [[0.46, 1.27], [0.49, 1.30]], [[1.02, 0.84], [1.05, 0.81]], [[1.17, 0.60], [1.18, 0.58]], [[0.69, 0.38], [0.70, 0.36]], curve([[0.28, 0.44], [0.44, 0.58], [0.58, 0.58]], 2)] };
  },
  arc(n) {
    const k = n > 4 ? 4 : 2, one = curve([[0.42, 2.62], [0.16, 2.00], [0.06, 1.38], [0.16, 0.78], [0.46, 0.22]], k), two = curve([[0.88, 2.56], [0.40, 2.02], [0.13, 1.40], [0.34, 0.80], [0.82, 0.36]], k);
    return { light: 'white', rope: [one, two, star(0.60, 1.46, 0.48, 0.22, 8, 90), ...[[0.50, 2.67, 0.18], [0.74, 2.14, 0.25], [0.80, 0.78, 0.25], [0.57, 0.17, 0.18, 90]].flatMap(([x, y, r, a = 78]) => spark(n, x, y, r, r * 0.5, 7, a))], small: [beside(one, 0.07), beside(two, 0.07)] };
  },
  trio(n) {
    const k = n > 4 ? 4 : 2, net = Array.from({ length: 30 }, (_, i) => { const a = i * 137.5 * RAD, r = 0.25 * Math.sqrt((i + 0.5) / 30); return [0.46 + r * Math.cos(a), 0.92 + r * Math.sin(a)]; });
    return { light: 'white', rope: [curve([[0.50, 1.72], [0.20, 1.34], [0.06, 0.88], [0.12, 0.42], [0.30, 0.02]], k), curve([[0.22, 1.66], [0.10, 1.26], [0.09, 0.82], [0.22, 0.42], [0.42, 0.20]], k), star(0.46, 0.92, 0.38, 0.19, 8, 90), ...spark(n, 0.52, 1.46, 0.17, 0.085, 7, 84), ...spark(n, 0.50, 0.36, 0.17, 0.085, 7, 84)], small: [], dots: { white: net } };
  },
  band(n) {
    const k = n > 4 ? 4 : 1, a = curve([[0.52, 1.90], [0.47, 1.56], [0.33, 1.30], [0.19, 1.06], [0.28, 0.74], [0.38, 0.42], [0.30, 0.17], [0.13, 0]], k), b = curve([[0.16, 1.82], [0.19, 1.48], [0.08, 1.16], [0.07, 0.80], [0.17, 0.52], [0.20, 0.24], [0.13, 0]], k);
    return { rope: [a, b, ...(n > 4 ? [star(0.31, 1.98, 0.32, 0.12, 8, 82)] : spark(n, 0.31, 1.98, 0.32, 0.12, 8, 82)), ...of('white', curve([[0.57, 1.02], [0.51, 0.76], [0.26, 0.55], [0.07, 0.40], [0.05, 0.22], [0.13, 0]], k), ...spark(n, 0.58, 1.26, 0.25, 0.10, 8, 80))],
      small: [star(0.31, 1.98, 0.20, 0.09, 8, 82)], dots: { white: between(a, b, 17, 2) } };
  },
  kite(n) {
    const far = n < 5, edge = [[0.12, 2.68], [0.98, 1.72], [0.12, 0]];
    return { light: 'white', both: true, rope: [[[0.17, 0.02], [0.10, 0.02], [0.10, 2.66], [0.17, 2.66]], spiral(0.56, 1.80, 0.36, 60, -400, far ? 7 : 16), spiral(0.46, 1.24, 0.24, 120, -330, far ? 5 : 12), ring(0.36, 2.22, 0.17, far ? 5 : 10), ring(0.34, 0.74, 0.14, far ? 5 : 10)], small: [],
      dots: { blue: [...along(edge, 26), ...along([[0.20, 2.40], [0.80, 1.70], [0.20, 0.36]], 14, 0.03)] } };
  },
  butterfly(n) {
    const far = n < 5, k = far ? 1 : 3;
    return { light: 'blue', both: true, rope: [curve([[0.10, 0.10], [0.17, 1.30], [0.10, 2.20]], k), curve([[0.14, 1.60], [0.34, 2.14], [0.84, 2.56]], k), curve([[0.14, 1.10], [0.36, 0.52], [0.78, 0.18]], k), ring(0.62, 1.30, 0.38, far ? 6 : 14), ring(0.52, 1.98, 0.19, far ? 5 : 10), ring(0.48, 0.66, 0.17, far ? 5 : 10)],
      small: [ring(0.62, 1.30, 0.16, 8), ring(0.89, 2.62, 0.07, 6), ring(0.84, 0.12, 0.07, 6)], dots: { white: [[0.62, 1.30], [0.89, 2.62], [0.84, 0.12]] } };
  },
};
export const FIGURES = Object.keys(DRAW);

// a flat strip along a line, seen from both sides: the far level's rope, wide enough to stay a line at 60 m and more
function strip(s, P, w) {
  for (let i = 0; i + 1 < P.length; i++) { s.bar(P[i], P[i + 1], w); s.quad(...[[P[i + 1], 1], [P[i], 1], [P[i], -1], [P[i + 1], -1]].map(([p, k]) => { const [a, b] = [P[i], P[i + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [p[0] + k * (b[1] - a[1]) / l * w / 2, p[1] - k * (b[0] - a[0]) / l * w / 2, 0]; })); }
}

function figure(key, far) {
  const [lo, hi, out] = DIM[key], d = DRAW[key](far ? 3 : 8), full = DRAW[key](8), all = [...full.rope, ...full.small, ...Object.values(full.dots ?? {})].flat(), s = new LampSolid(), own = d.light ?? 'gold';
  const [x0, x1, y0, y1] = [Math.min(...all.map((p) => p[0])), Math.max(...all.map((p) => p[0])), Math.min(...all.map((p) => p[1])), Math.max(...all.map((p) => p[1]))];
  const e = 0.018, put = ([x, y]) => [FROM + e + (x - x0) / (x1 - x0) * (out - FROM - 2 * e), lo + e + (y - y0) / (y1 - y0) * (hi - lo - 2 * e)];
  const sides = (P) => (d.both ? [P, P.map(([x, y]) => [-x, y]).reverse()] : [P]), h = hi - lo;
  // the frame: an upright by the mast with a bar out at its top and foot, two rails across, two clamps; of one on both sides
  // the rails alone
  s.paint(TUBE);
  if (!far && d.both) for (const k of [0.3, 0.72]) s.tube([-out * 0.55, lo + h * k, 0], [out * 0.55, lo + h * k, 0], 0.012, 0.012, 3, 3);
  else if (!far) {
    const w = (out - FROM) * 0.5;
    s.rod([[FROM + w, lo + 0.012], [0.26, lo + 0.012], [0.20, lo + 0.07], [0.20, hi - 0.07], [0.26, hi - 0.012], [FROM + w, hi - 0.012]], 0.012, 4);
    for (const k of [0.3, 0.72]) s.tube([0.20, lo + h * k, 0], [FROM + w * 1.5, lo + h * k, 0], 0.008, 0.008, 3, 1).box([0.12, lo + h * (0.5 + (k - 0.5) * 0.9), 0], [0.16, 0.06, 0.05]);
  }
  const lines = (far ? d.rope : [...d.rope, ...d.small]).map((P) => [P.light ?? own, sides(P.map(put))]);
  for (const light of Object.keys(LIGHTS)) {
    const [shines, rope, whole] = LIGHTS[light], mine = lines.filter((q) => q[0] === light).flatMap((q) => q[1]), glow = [];
    if (!mine.length) continue;
    s.paint(light === 'blue' ? DAY_BLUE : DAY); // (a pale tube under a gold lamp would turn blue to violet)
    // (a soft light every 0.4 m of rope, and one for the whole figure, which the street under it takes a little of)
    for (const P of mine) for (let i = 0, left = 0.2; i + 1 < P.length; i++) {
      const [a, b] = [P[i], P[i + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      for (; left < l; left += 0.4) glow.push([a[0] + (b[0] - a[0]) * left / l, a[1] + (b[1] - a[1]) * left / l, 0, rope]);
      left -= l;
    }
    if (light === own) glow.push([d.both ? 0 : (FROM + out) / 2, (lo + hi) / 2, 0, whole]);
    s.shining(glow, () => { for (const P of mine) if (far) strip(s, P, 0.055); else s.rod(P, e, 3); }, shines);
  }
  // (a small lamp: a cone of three sides)
  if (!far) for (const [light, P] of Object.entries(d.dots ?? {})) s.shining([], () => { for (const [x, y] of sides(P.map(put)).flat()) s.tube([x, y - 0.016, 0], [x, y + 0.02, 0], 0.014, 0, 3, 2); }, LIGHTS[light][0]);
  return s;
}

register(Object.fromEntries(FIGURES.map((k) => [k, (far) => figure(k, far)])));
