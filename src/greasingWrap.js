// SPDX-License-Identifier: AGPL-3.0-or-later
// The picture on the greasing car's body (#1554): Prague under snow, painted here by code. The real car 5572 wears a
// printed wrap of a snowy town; this one is our own, neither copied from it nor traced from a photo (the maintainer,
// 25 December 2026: the original's pictures, or our own snowy Prague). Round the cabin a street of gabled houses with
// lit windows, church towers and firs, a tall fir under the lit star on each side; along the deck Charles Bridge over the
// river with its tower and lamps, the castle behind it; a greeting on both ends.
//
// `wrap(g, frame)` paints on the livery's canvas (src/t3simple.js `livery`) before its windows and doors. The picture is
// laid out in metres: s round the body at the texture's own outline, y over the rail.
import { rng } from './random.js';

const SKY = [[0.35, '#f7e9e2'], [0.95, '#f3e6e4'], [1.35, '#d6e2f1'], [2.0, '#b5cbe5'], [2.6, '#a3bcdc']];
const WALLS = ['#f1dfba', '#e7c793', '#e3b8a6', '#c9d6bd', '#bccfdf', '#d8a68c', '#f0e7d8', '#dcc3d2'], ROOFS = ['#a8593f', '#8d4a3a', '#7b5a56'];
const LINE = '#6f6577', LIT = '#ffd37a', PANE = '#7f93ad', SNOW = '#ffffff', SHADE = '#d9e4f1', STONE = '#b8a48c', DARK = '#8b7a6b', GOLD = '#c99a3f';
const FIR = ['#2f5f4c', '#3b7059', '#2a5446'], BALL = ['#c8372f', '#e2b33c', '#e9eef6', '#3f77b5'];
const GROUND = 0.62; // the street's foot: the drifts lie before it

export function wrap(g, { X, Y, L, uAt, sideU }) {
  const kx = X(1) / L, ky = Y(0) - Y(1);
  const between = (a, b) => a + (b - a) * r(), one = (list) => list[Math.floor(r() * list.length)];
  let r = null; // (the picture's own random numbers, begun again for each pass below)
  // --- strokes, in metres
  const path = (p) => { g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); };
  const fill = (p, c, edge = null, w = 0.008) => { path(p); g.closePath(); g.fillStyle = c; g.fill(); if (edge) { g.strokeStyle = edge; g.lineWidth = w; g.stroke(); } };
  const line = (p, c, w) => { path(p); g.strokeStyle = c; g.lineWidth = w; g.lineCap = g.lineJoin = 'round'; g.stroke(); };
  const rect = (x, y, w, h, c, edge = null) => fill([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], c, edge);
  const disc = (x, y, a, c, b = a) => { g.beginPath(); g.ellipse(x, y, a, b, 0, 0, 7); g.fillStyle = c; g.fill(); };
  const arch = (x, y, w, h, c) => { g.beginPath(); g.moveTo(x - w / 2, y); g.lineTo(x - w / 2, y + h - w / 2); g.arc(x, y + h - w / 2, w / 2, Math.PI, 0, true); g.lineTo(x + w / 2, y); g.closePath(); g.fillStyle = c; g.fill(); };

  // --- what stands in the picture
  const pane = (x, y, w, h, lit = r() < 0.62) => { rect(x - w / 2, y, w, h, lit ? LIT : PANE, LINE); line([[x, y], [x, y + h]], LINE, 0.004); rect(x - w * 0.65, y - 0.012, w * 1.3, 0.014, SNOW); };
  const house = (x, w, h, y0 = GROUND) => {
    const kind = Math.floor(r() * 4), wall = one(WALLS), top = y0 + h, m = x + w / 2, up = Math.min(0.3, w * 0.62);
    rect(x, y0 - 0.15, w, h + 0.15, wall, LINE);
    const gable = [
      [[x, top], [m, top + up], [x + w, top]],
      [[x, top], [x, top + up * 0.3], [x + w * 0.18, top + up * 0.3], [x + w * 0.18, top + up * 0.62], [x + w * 0.36, top + up * 0.62], [x + w * 0.36, top + up * 0.95],
        [x + w * 0.64, top + up * 0.95], [x + w * 0.64, top + up * 0.62], [x + w * 0.82, top + up * 0.62], [x + w * 0.82, top + up * 0.3], [x + w, top + up * 0.3], [x + w, top]],
      [[x, top], ...Array.from({ length: 13 }, (_, i) => { const t = i / 12, q = Math.sin(Math.PI * t); return [x + w * t, top + up * (0.25 + 0.55 * q ** 3 + 0.2 * Math.sqrt(q))]; }), [x + w, top]],
      [[x - 0.02, top], [x + w * 0.16, top + up * 0.75], [x + w * 0.84, top + up * 0.75], [x + w + 0.02, top]],
    ][kind];
    fill(gable, kind === 3 ? one(ROOFS) : wall, LINE);
    if (kind === 3) { fill([[x + w * 0.05, top + up * 0.2], ...[0.16, 0.84].map((t) => [x + w * t, top + up * 0.75]), [x + w * 0.95, top + up * 0.2], [x + w * 0.7, top + up * 0.33], [x + w * 0.45, top + up * 0.18], [x + w * 0.25, top + up * 0.36]], SNOW);
      rect(x + w * 0.62, top + up * 0.6, 0.05, 0.13, '#9a6a58', LINE); rect(x + w * 0.62 - 0.006, top + up * 0.6 + 0.13, 0.062, 0.02, SNOW); }
    else { line(gable, SNOW, 0.03); disc(m, top + up * 0.38, 0.026, LIT); }
    line([[x, top], [x + w, top]], SNOW, 0.018);
    const cols = Math.max(2, Math.round(w / 0.14)), rows = Math.max(1, Math.round((h - 0.2) / 0.17));
    for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) pane(x + w * (i + 0.5) / cols, y0 + 0.24 + j * (h - 0.24) / rows, 0.055, 0.095);
    arch(m, y0 - 0.1, 0.09, 0.27, '#6b4a3c');
  };
  const spire = (x, w, y, h, c = '#59616f') => { fill([[x - w / 2, y], [x, y + h], [x + w / 2, y]], c, LINE); line([[x - w * 0.42, y + h * 0.1], [x, y + h]], SNOW, 0.016); disc(x, y + h, 0.012, GOLD); };
  // the church before Tyn: two towers, each a spire among four small ones, a gable between
  const church = (x) => {
    fill([[x - 0.16, GROUND], [x - 0.16, 1.12], [x, 1.32], [x + 0.16, 1.12], [x + 0.16, GROUND]], '#a99c92', LINE); line([[x - 0.16, 1.12], [x, 1.32], [x + 0.16, 1.12]], SNOW, 0.022);
    arch(x, 0.8, 0.13, 0.26, LIT);
    for (const s of [-1, 1]) {
      const c = x + s * 0.25;
      rect(c - 0.095, GROUND - 0.1, 0.19, 0.74, '#9c8f87', LINE);
      for (const y of [0.82, 1.02]) arch(c, y, 0.05, 0.12, r() < 0.5 ? LIT : '#4c4a58');
      for (const d of [-0.075, 0.075]) spire(c + d, 0.05, 1.26, 0.17);
      spire(c, 0.15, 1.26, 0.34);
      for (const d of [-0.04, 0.04]) spire(c + d, 0.035, 1.35, 0.12);
      line([[c - 0.1, 1.26], [c + 0.1, 1.26]], SNOW, 0.02);
    }
  };
  // Saint Nicholas in the Lesser Town: a green dome beside its slim belfry
  const dome = (x) => {
    rect(x - 0.24, GROUND - 0.1, 0.48, 0.5, '#efe2c4', LINE);
    for (const d of [-0.14, 0, 0.14]) arch(x + d, 0.72, 0.06, 0.2, LIT);
    rect(x - 0.17, 1.0, 0.34, 0.14, '#e6d5b0', LINE);
    for (const d of [-0.1, 0, 0.1]) arch(x + d, 1.02, 0.045, 0.1, PANE);
    g.beginPath(); g.ellipse(x, 1.14, 0.18, 0.24, 0, 0, Math.PI); g.closePath(); g.fillStyle = '#7fb09c'; g.fill(); g.strokeStyle = LINE; g.lineWidth = 0.008; g.stroke();
    g.beginPath(); g.ellipse(x - 0.03, 1.2, 0.12, 0.17, 0, 0.5, Math.PI * 0.95); g.strokeStyle = SNOW; g.lineWidth = 0.03; g.stroke();
    rect(x - 0.035, 1.37, 0.07, 0.07, '#e6d5b0', LINE); spire(x, 0.08, 1.44, 0.13, '#7fb09c');
    rect(x + 0.29, GROUND - 0.1, 0.13, 0.72, '#efe2c4', LINE); arch(x + 0.355, 1.03, 0.05, 0.13, LIT); disc(x + 0.355, 1.28, 0.065, '#7fb09c'); spire(x + 0.355, 0.05, 1.33, 0.2, '#7fb09c'); line([[x + 0.29, 1.24], [x + 0.42, 1.24]], SNOW, 0.02);
  };
  // a Gothic tower with a steep roof and four turrets: the bridge's
  const gothic = (x, w, y0, h) => {
    rect(x - w / 2, y0, w, h, '#8f8377', LINE);
    arch(x, y0, w * 0.5, h * 0.42, '#4e4850'); arch(x, y0 + h * 0.55, w * 0.22, h * 0.2, LIT);
    for (const d of [-0.3, 0.3]) arch(x + d * w, y0 + h * 0.56, w * 0.14, h * 0.17, LIT);
    line([[x - w / 2, y0 + h * 0.5], [x + w / 2, y0 + h * 0.5]], SNOW, 0.018);
    fill([[x - w * 0.42, y0 + h], [x - w * 0.16, y0 + h + 0.34], [x + w * 0.16, y0 + h + 0.34], [x + w * 0.42, y0 + h]], '#5b5a68', LINE);
    fill([[x - w * 0.36, y0 + h + 0.05], [x - w * 0.16, y0 + h + 0.34], [x + w * 0.16, y0 + h + 0.34], [x + w * 0.02, y0 + h + 0.12]], SNOW);
    for (const d of [-0.46, 0.46]) spire(x + d * w, w * 0.2, y0 + h - 0.01, 0.26);
    line([[x - w * 0.55, y0 + h], [x + w * 0.55, y0 + h]], SNOW, 0.025);
  };
  const fir = (x, y0, h, w = h * 0.55, balls = false) => {
    rect(x - w * 0.05, y0 - 0.04, w * 0.1, h * 0.14, '#6b4a3c');
    const n = Math.max(3, Math.round(h / 0.17)), c = one(FIR);
    for (let k = 0; k < n; k++) {
      const a = y0 + h * (0.08 + 0.8 * k / n), b = Math.min(y0 + h, a + h * 1.7 / n), half = w / 2 * (1 - k / n) ** 0.85, m = 7, foot = [];
      for (let i = 0; i <= m; i++) foot.push([x - half + 2 * half * i / m, a + (i % 2 ? 0.0 : -0.022 * (half / 0.2 + 0.4))]);
      fill([...foot, [x, b]], c);
      line(foot.slice(0, Math.ceil(m * 0.7)), SNOW, 0.014 + h * 0.008); line([[x - half * 0.7, a + (b - a) * 0.28], [x - half * 0.12, a + (b - a) * 0.86]], SHADE, 0.01 + h * 0.006);
      if (balls) for (let i = 0; i < 2 + Math.round(half * 9); i++) disc(x + between(-0.8, 0.8) * half, a + between(0.02, 0.07), 0.017, one(BALL), 0.017 * kx / ky);
    }
    if (balls) for (let k = 0; k < 46; k++) { const t = r(); disc(x + between(-0.42, 0.42) * w * (1 - t), y0 + h * (0.1 + 0.82 * t), 0.008, '#ffe9a8'); }
  };
  const lamp = (x, y0, h) => { line([[x, y0], [x, y0 + h]], '#3c3f4a', 0.012); disc(x, y0 + h + 0.03, 0.05, 'rgba(255,220,130,0.45)'); disc(x, y0 + h + 0.025, 0.02, '#fff0b8', 0.026); line([[x - 0.022, y0 + h + 0.055], [x + 0.022, y0 + h + 0.055]], SNOW, 0.012); };
  // a snowdrift along the foot from a to b, its top round y
  const drift = (a, b, y, h, c) => { const p = [[a, 0.2]], f = r() * 7; for (let x = a; x < b + 0.05; x += 0.05) p.push([Math.min(x, b), y + h * (Math.sin(x * 2.3 + f) + 0.5 * Math.sin(x * 5.1 + 2 * f))]); fill([...p, [b, 0.2]], c); };
  const flake = (x, y, a) => { for (let k = 0; k < 3; k++) { const f = k * Math.PI / 3 + 0.2; line([[x - a * Math.cos(f), y - a * Math.sin(f)], [x + a * Math.cos(f), y + a * Math.sin(f)]], SNOW, a * 0.16); } };
  // the castle on its hill, pale behind the bridge: the palace's long front, the cathedral's two west spires and its tower
  const castle = (x) => {
    const far = '#93a9c8', roof = '#7f96b8';
    fill([[x - 2.3, 0.6], [x - 1.9, 0.98], [x - 1.2, 1.14], [x + 1.2, 1.16], [x + 1.9, 1.0], [x + 2.3, 0.6]], '#c4d3e6');
    rect(x - 1.25, 1.12, 2.45, 0.15, far); fill([[x - 1.28, 1.27], [x - 1.2, 1.33], [x + 1.15, 1.33], [x + 1.23, 1.27]], roof); line([[x - 1.2, 1.33], [x + 1.15, 1.33]], SNOW, 0.018);
    for (let k = 0; k < 24; k++) rect(x - 1.19 + k * 0.1, 1.17, 0.035, 0.05, r() < 0.45 ? LIT : '#c9d6e8');
    rect(x - 0.32, 1.27, 0.72, 0.16, far); fill([[x - 0.3, 1.43], [x - 0.24, 1.5], [x + 0.38, 1.5], [x + 0.42, 1.43]], roof); line([[x - 0.24, 1.5], [x + 0.38, 1.5]], SNOW, 0.016);
    for (const d of [-0.36, -0.25]) { rect(x + d - 0.04, 1.27, 0.08, 0.2, far); fill([[x + d - 0.04, 1.47], [x + d, 1.67], [x + d + 0.04, 1.47]], roof); }
    rect(x + 0.0, 1.3, 0.12, 0.24, far); disc(x + 0.06, 1.56, 0.055, roof); fill([[x + 0.03, 1.59], [x + 0.06, 1.69], [x + 0.09, 1.59]], roof);
  };
  // Charles Bridge from a to b: arches over the river, saints on its parapet, lamps between them
  const bridge = (a, b) => {
    rect(a, 0.3, b - a, 0.5, '#a9c3da');
    for (let k = 0; k < (b - a) * 26; k++) { const x = between(a, b), w = between(0.05, 0.2); line([[x, between(0.36, 0.76)], [x + w, 0]].map(([p], i, q) => [p, q[0][1]]), r() < 0.5 ? '#c9dbea' : '#8fb0cc', 0.008); }
    const n = Math.max(2, Math.round((b - a) / 0.78)), w = (b - a) / n;
    rect(a, 0.86, b - a, 0.2, STONE, LINE);
    for (let k = 0; k <= n; k++) { const x = a + k * w; fill([[x - 0.12, 0.5], [x - 0.08, 0.9], [x + 0.08, 0.9], [x + 0.12, 0.5]], STONE, LINE); }
    for (let k = 0; k < n; k++) { // (the stone over each arch, down to its curve)
      const x = a + (k + 0.5) * w, R = w / 2 - 0.08, p = [[x - w / 2, 0.92], [x - w / 2, 0.62]];
      for (let i = 0; i <= 12; i++) { const f = Math.PI * (1 - i / 12); p.push([x + R * Math.cos(f), 0.6 + 0.25 * Math.sin(f)]); }
      fill([...p, [x + w / 2, 0.62], [x + w / 2, 0.92]], STONE); line(p.slice(2), DARK, 0.012);
      for (let i = 0; i < 9; i++) line([[x - w / 2 + between(0, w - 0.06), 0.9 + 0.05 * (i % 3)], [0, 0]].map((q, j, all) => [all[0][0] + j * 0.05, all[0][1]]), DARK, 0.004);
    }
    line([[a, 1.075], [b, 1.075]], SNOW, 0.035);
    for (let k = 0; k <= n; k++) { // a saint over each pier, snow on their shoulders
      const x = a + k * w, h = between(0.13, 0.17);
      if (x < a + 0.1 || x > b - 0.1) continue;
      rect(x - 0.035, 1.08, 0.07, 0.05, DARK); fill([[x - 0.034, 1.13], [x - 0.02, 1.13 + h * 0.72], [x + 0.02, 1.13 + h * 0.72], [x + 0.034, 1.13]], '#5e5a64'); disc(x, 1.13 + h * 0.86, 0.017, '#5e5a64', 0.02); line([[x - 0.02, 1.13 + h * 0.74], [x + 0.02, 1.13 + h * 0.74]], SNOW, 0.01);
      if (k < n) lamp(x + w / 2, 1.08, 0.15);
    }
    for (let k = 0; k <= n; k++) disc(a + k * w, 0.5, 0.17, SNOW, 0.05); // (ice at the piers)
  };

  // --- where it all goes: s of a place on the body, the ends' middles, each side's nearest them
  const F = uAt(0, 7) * L, B = uAt(0, -7) * L, at = (sign, z, o) => { const q = sideU(sign, z) * L; return q + L * Math.round((o - q) / L); };
  const span = (sign, z0, z1, o) => [at(sign, z0, o), at(sign, z1, o)].sort((a, b) => a - b);
  const street = (a, b) => { const n = Math.max(1, Math.round((b - a) / 0.46)), cut = [0, ...Array.from({ length: n - 1 }, (_, k) => (k + 1 + between(-0.22, 0.22)) / n), 1];
    for (let k = 0; k < n; k++) house(a + (b - a) * cut[k], (b - a) * (cut[k + 1] - cut[k]), between(0.4, 0.62)); };
  const roofs = (a, b) => { for (let x = a; x < b; x += 0.3) { const h = between(1.2, 1.5); fill([[x - 0.05, 0.6], [x - 0.05, h], [x + 0.02, h + 0.1], [x + 0.26, h + 0.1], [x + 0.33, h], [x + 0.33, 0.6]], '#bccbe0'); line([[x + 0.02, h + 0.1], [x + 0.26, h + 0.1]], '#eef3fa', 0.02); } };
  const scene = () => {
    // along the deck: the castle, the river and the bridge, its tower by the cabin
    for (const sign of [-1, 1]) {
      const [a, b] = span(sign, -6.05, -1.6, B), end = Math.abs(a - B) < Math.abs(b - B) ? b : a, d = end === b ? -1 : 1;
      castle((a + b) / 2);
      bridge(a, b);
      gothic(end + d * 0.3, 0.36, 0.9, 0.4);
    }
    // round the rear: a village edge under the greeting
    drift(B - 1.75, B + 1.75, 0.98, 0.05, '#e4ecf6');
    for (const d of [-1, 1]) { fir(B + d * 1.5, 0.8, 0.72); fir(B + d * 1.16, 0.74, 0.5); fir(B + d * 1.78, 0.72, 0.5); }
    // the street round the cabin, its landmarks between the houses
    roofs(at(-1, 0.1, F) < F ? at(-1, 0.1, F) : at(1, 0.1, F), at(-1, 0.1, F) < F ? at(1, 0.1, F) : at(-1, 0.1, F));
    street(...span(1, -0.15, 1.7, F)); street(...span(1, 2.45, 4.6, F)); street(...span(1, 5.3, 6.4, F));
    street(...span(-1, -0.15, 0.9, F)); street(...span(-1, 1.75, 4.7, F));
    church(at(1, 2.07, F)); dome(at(1, 4.95, F)); dome(at(-1, 1.3, F));
    // the tall firs under the stars
    for (const sign of [-1, 1]) { const o = at(sign, -0.8, F); fir(o - 0.62, 0.62, 0.62); fir(o + 0.62, 0.62, 0.7); fir(o, 0.56, 1.34, 0.98, true); }
    // the street's own firs and lamps, and the drifts before it all
    for (const sign of [-1, 1]) for (const z of [0.45, 1.65, 2.9, 3.7, 5.6]) { const x = at(sign, z + between(-0.12, 0.12), F); if (r() < 0.5) lamp(x, 0.6, 0.34); else fir(x, 0.6, between(0.26, 0.4)); }
    drift(F - 1.7, F + 1.7, 0.96, 0.05, '#e4ecf6');
    for (const d of [-1, 1]) { fir(F + d * 1.38, 0.76, 0.56); fir(F + d * 1.08, 0.74, 0.34); }
    for (const [a, b] of [span(1, -1.65, 6.6, F), span(-1, -1.65, 6.6, F)]) { drift(a, b, 0.62, 0.035, SHADE); drift(a, b, 0.54, 0.04, SNOW); }
    drift(F - 1.6, F + 1.6, 0.84, 0.03, SNOW); drift(B - 1.6, B + 1.6, 0.84, 0.03, SNOW);
    // the snow in the air
    for (let k = 0; k < 1500; k++) disc(between(0, L), between(0.6, 2.56), between(0.004, 0.012), SNOW, 0.012 * kx / ky);
    for (let k = 0; k < 70; k++) flake(between(0, L), between(1.45, 2.5), between(0.03, 0.07));
    // the numbers' plates (the numbers are the car's own, src/t3simple.js FLEET)
    for (const [x, y] of [[at(1, 4.17, F), 1.43], [at(-1, 4.17, F), 1.43], [F, 1.11], [B, 1.105]]) rect(x - 0.27, y - 0.095, 0.54, 0.19, '#f6f8fb', '#c3ccd8');
  };
  g.save();
  g.beginPath(); g.rect(0, Y(2.56), X(1), Y(0.3) - Y(2.56)); g.clip();
  const [low, high] = [SKY[0][0], SKY[SKY.length - 1][0]], sky = g.createLinearGradient(0, Y(low), 0, Y(high));
  for (const [y, c] of SKY) sky.addColorStop((y - low) / (high - low), c);
  g.fillStyle = sky; g.fillRect(0, 0, X(1), Y(0.3));
  // (the outline closes on itself: what lies over its seam is painted at both of its ends, by the same numbers)
  for (const d of [-1, 0, 1]) { r = rng(5572); g.setTransform(kx, 0, 0, -ky, d * X(1), Y(0)); scene(); }
  // the greeting on both ends, read from outside
  for (const [o, end] of [[F, 1], [B, -1]]) {
    const way = Math.sign(uAt(0.25 * end, 7 * end) - uAt(-0.25 * end, 7 * end));
    g.setTransform(way * kx / 100, 0, 0, ky / 100, X(o / L), Y(end > 0 ? 1.315 : 1.33));
    g.font = 'italic 700 20px "Segoe Script", "Brush Script MT", "Snell Roundhand", Georgia, "Times New Roman", serif'; g.textAlign = 'center';
    g.lineJoin = 'round'; g.lineWidth = 3.5; g.strokeStyle = SNOW; g.strokeText('Veselé Vánoce', 0, 0, 150); g.fillStyle = '#8a4b2f'; g.fillText('Veselé Vánoce', 0, 0, 150);
  }
  g.restore();
}
