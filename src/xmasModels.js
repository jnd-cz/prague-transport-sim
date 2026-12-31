// SPDX-License-Identifier: AGPL-3.0-or-later
// The Christmas lights on Prague's lamp masts (#1089): a star with two tails, a comet with a face, a flying angel, a girl
// angel and a bell, each of light rope on a frame of grey tube clamped to the mast. Drawn here afresh in the same kind and
// size as the maintainer's photos of 2026-11-10 to 2026-12-12 show (docs/research/street-lamps.md), not traced from them.
// Fetched on a day of the season alone, once lamps stand (src/tileObjects.js dress, standLamps). Which
// lamp carries which is the records' `xmas` (tools/lamp_types.py).
//
// A figure stands on y 0 at its mast's foot and hangs out along +x, the way the lamp's arm goes, flat on z 0. DIM gives its
// lowest and highest point and how far out it goes; the drawing below is in rough metres and stretched to that.
import { DIM, LampSolid, register, ROPE, COLD } from './lampModels.js';

const RAD = Math.PI / 180, TUBE = 0xa9adad, DAY = 0xc9c8bd, FROM = 0.24; // (the frame's upright 0.20 m from the mast's axis)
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
const face = (x, y, k) => [arc(x - 0.17 * k, y, 0.08 * k, 20, 160, 4), arc(x + 0.17 * k, y, 0.08 * k, 20, 160, 4), arc(x, y - 0.06 * k, 0.24 * k, 212, 328, 6)];

// each: `rope` its lines of light, `small` those the far level leaves out, `cold` the places of small white lamps
const DRAW = {
  star(n) {
    const x = 0.5, y = 1.35, turn = (P) => P.map(([a, b]) => [2 * x - a, 2 * y - b]);
    const outer = arc(x - 0.27, y + 0.72, 0.58, 80, -38, n), inner = arc(x - 0.27, y + 0.62, 0.38, 80, -20, n), chain = arc(x - 0.27, y + 0.67, 0.48, 76, -30, 12);
    // (the lamps between the two stars: a ring of them at three depths)
    const fill = Array.from({ length: 42 }, (_, i) => { const a = i * 137.5 * RAD, lobe = 0.5 + 0.5 * Math.cos(6 * a - 90 * 6 * RAD), r = 0.23 + (0.05 + 0.2 * lobe) * ((i % 3 + 0.5) / 3); return [x + r * Math.cos(a), y + r * Math.sin(a)]; });
    return { rope: [star(x, y, 0.56, 0.323, 6, 90), outer, inner, turn(outer), turn(inner)], small: [star(x, y, 0.19, 0.11, 6, 90)], cold: [...fill, ...chain, ...turn(chain)] };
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
};
export const FIGURES = Object.keys(DRAW);

// a flat strip along a line, seen from both sides: the far level's rope, wide enough to stay a line at 60 m and more
function strip(s, P, w) {
  for (let i = 0; i + 1 < P.length; i++) { s.bar(P[i], P[i + 1], w); s.quad(...[[P[i + 1], 1], [P[i], 1], [P[i], -1], [P[i + 1], -1]].map(([p, k]) => { const [a, b] = [P[i], P[i + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [p[0] + k * (b[1] - a[1]) / l * w / 2, p[1] - k * (b[0] - a[0]) / l * w / 2, 0]; })); }
}

function figure(key, far) {
  const [lo, hi, out] = DIM[key], d = DRAW[key](far ? 3 : 8), full = DRAW[key](8), all = [...full.rope, ...full.small].flat(), s = new LampSolid();
  const [x0, x1, y0, y1] = [Math.min(...all.map((p) => p[0])), Math.max(...all.map((p) => p[0])), Math.min(...all.map((p) => p[1])), Math.max(...all.map((p) => p[1]))];
  const e = 0.018, put = ([x, y]) => [FROM + e + (x - x0) / (x1 - x0) * (out - FROM - 2 * e), lo + e + (y - y0) / (y1 - y0) * (hi - lo - 2 * e)];
  // the frame: an upright by the mast with a bar out at its top and foot, two rails across, two clamps
  s.paint(TUBE);
  if (!far) {
    const w = (out - FROM) * 0.5, h = hi - lo;
    s.rod([[FROM + w, lo + 0.012], [0.26, lo + 0.012], [0.20, lo + 0.07], [0.20, hi - 0.07], [0.26, hi - 0.012], [FROM + w, hi - 0.012]], 0.012, 4);
    for (const k of [0.3, 0.72]) s.tube([0.20, lo + h * k, 0], [FROM + w * 1.5, lo + h * k, 0], 0.008, 0.008, 3, 1).box([0.12, lo + h * (0.5 + (k - 0.5) * 0.9), 0], [0.16, 0.06, 0.05]);
  }
  s.paint(DAY);
  const lines = (far ? d.rope : [...d.rope, ...d.small]).map((P) => P.map(put)), glow = [];
  // (a soft light every 0.4 m of rope, and one for the whole figure, which the street under it takes a little of)
  for (const P of lines) for (let i = 0, left = 0.2; i + 1 < P.length; i++) {
    const [a, b] = [P[i], P[i + 1]], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
    for (; left < l; left += 0.4) glow.push([a[0] + (b[0] - a[0]) * left / l, a[1] + (b[1] - a[1]) * left / l, 0, 'rope']);
    left -= l;
  }
  s.shining([...glow, [(FROM + out) / 2, (lo + hi) / 2, 0, 'figure']], () => { for (const P of lines) if (far) strip(s, P, 0.055); else s.rod(P, e, 3); }, ROPE);
  if (!far && d.cold) s.shining([], () => { for (const p of d.cold.map(put)) s.paint(DAY).box([p[0], p[1], 0], [0.016, 0.03, 0.016]); }, COLD);
  return s;
}

register(Object.fromEntries(FIGURES.map((k) => [k, (far) => figure(k, far)])));
