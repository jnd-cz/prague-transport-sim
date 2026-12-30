// SPDX-License-Identifier: AGPL-3.0-or-later
// Where a building's windows run along its walls (#732): one direction and one origin for all the faces of a wall, so
// its windows go unbroken over the triangles it is drawn of, also where a build step cut it into many small ones.
//
// A tile's corners lie on a 5 cm grid, so a face alone does not know its wall's direction: over a face 1 m long the
// rounding turns it by up to 4 degrees, and measured from the tile's middle, up to 350 m away, that moved its windows
// by metres (at 16 % of the edges two faces of a wall share they were over 0.5 m apart).
//
// A wall is found by its longest faces first: a face whose ends lie within LINE of a wall's line and that runs along
// it (within TURN) is that wall's, of one it touches before one it does not. The walls of a front that bends gently
// (within BEND, a bay or a round tower) follow each other: the next goes on where the last one ends. A face that leans
// (a spire's, a buttress') covers more than a line in plan and takes the level direction in it. What cannot meet is a
// round tower whose girth is no whole number of windows: one of its edges stays out.
//
// The arrays are kept for the next building.
const LINE = 0.12; // m
const SHORT = 0.1; // m: a face no longer than this has no direction of its own
const TURN = Math.cos(15 * Math.PI / 180), BEND = Math.cos(35 * Math.PI / 180);

const ints = (n) => new Int32Array(n), reals = (n) => new Float64Array(n);
let room = 0;     // (the faces the arrays below hold)
let X, Y, atHead; // a corner in plan: its place, the first of its walls' notes (-1: none)
let A, B, D, wallOf, leans, SX, SY; // a stretch of wall in plan: its two ends, its length, its wall, a leaning face's direction
let stretch, third;    // a face's stretch, and its third corner where that is neither end (-1)
let WX, WY, TX, TY, C, faced, whole, run, next, size, leaning; // a wall: a point of it, its direction, its offset, which way it faces, whole repeats added to its run; its run, the run's next wall and their number
let noteWall, noteNext;  // a corner's notes: a wall that touches it
let corners, stretches; // the two tables corners and stretches are found by

function grow(n) {
  room = Math.max(n, 2 * room, 1024);
  [X, Y, atHead] = [1, 2, 3].map(() => ints(3 * room));
  [A, B, wallOf, leans, stretch, third, run, next, size, leaning] = [...Array(10)].map(() => ints(room));
  [D, SX, SY, WX, WY, TX, TY, C, faced, whole] = [...Array(10)].map(() => reals(room));
  [noteWall, noteNext] = [ints(3 * room), ints(3 * room)];
  let slots = 1;
  while (slots < 6 * room) slots *= 2;
  [corners, stretches] = [ints(slots), ints(slots)];
}

let nCorner = 0, nStretch = 0, nWall = 0, nNote = 0, mask = 0;
function cornerAt(x, y) {
  let h = (Math.imul(x, 73856093) ^ Math.imul(y, 19349663));
  for (h = (h ^ (h >>> 15)) & mask; corners[h] >= 0; h = (h + 1) & mask) if (X[corners[h]] === x && Y[corners[h]] === y) return corners[h];
  X[nCorner] = x; Y[nCorner] = y; atHead[nCorner] = -1;
  return corners[h] = nCorner++;
}
function stretchOf(a, b, d) {
  let h = (Math.imul(a, 73856093) ^ Math.imul(b, 19349663));
  for (h = (h ^ (h >>> 15)) & mask; stretches[h] >= 0; h = (h + 1) & mask) if (A[stretches[h]] === a && B[stretches[h]] === b) return stretches[h];
  return stretches[h] = newStretch(a, b, d);
}
function newStretch(a, b, d) { A[nStretch] = a; B[nStretch] = b; D[nStretch] = d; leans[nStretch] = 0; return nStretch++; }
function newWall(x, y, tx, ty) {
  const w = nWall++;
  WX[w] = x; WY[w] = y; TX[w] = tx; TY[w] = ty; C[w] = 0; faced[w] = 0; run[w] = w; next[w] = -1; size[w] = 1; leaning[w] = 0;
  return w;
}
function note(c, w) {
  for (let k = atHead[c]; k >= 0; k = noteNext[k]) if (noteWall[k] === w) return;
  noteWall[nNote] = w; noteNext[nNote] = atHead[c]; atHead[c] = nNote++;
}
// how far a stretch from corner a to b, along (tx, ty), lies off wall w; `least` where it is no nearer than that or none of that wall's
function off(w, a, b, tx, ty, short, least) {
  const x = WX[w], y = WY[w], wx = TX[w], wy = TY[w], p = Math.abs((X[a] - x) * wy - (Y[a] - y) * wx);
  if (p >= least) return least;
  const r = Math.abs((X[b] - x) * wy - (Y[b] - y) * wx);
  return r >= least || leaning[w] || (!short && Math.abs(wx * tx + wy * ty) < TURN) ? least : Math.max(p, r);
}
// walls a and b go on into each other at corner c: the smaller run is turned and moved to the other's measure
function join(a, b, c) {
  if (size[run[a]] < size[run[b]]) [a, b] = [b, a];
  const s = TX[a] * TX[b] + TY[a] * TY[b] < 0 ? -1 : 1, into = run[a];
  const d = X[c] * TX[a] + Y[c] * TY[a] + C[a] - s * (X[c] * TX[b] + Y[c] * TY[b] + C[b]);
  size[into] += size[run[b]];
  for (let w = run[b], after; w >= 0; w = after) {
    TX[w] *= s; TY[w] *= s; faced[w] *= s; C[w] = s * C[w] + d;
    after = next[w]; run[w] = into; next[w] = next[into]; next[into] = w;
  }
}

// `xyz`: the tile's corners; `faces`: the first corner of each of the building's `n` wall faces; `normals`: four numbers
// a face, its unit normal and its size; `q`: m a number of the file's;
// `repeat`: the texture's width (m). Into `out`, three numbers a face: its wall's direction (east, north),
// left to right as seen from outside, and its offset (m): a corner at (x, y) m lies x * out[0] + y * out[1] + out[2] along it.
export function wallRuns(xyz, faces, normals, n, q, repeat, out) {
  if (!n) return;   // (a building of roofs alone, met before any wall: the tables are not made yet)
  if (n > room) grow(n);
  const line = LINE / q, short = SHORT / q;
  nCorner = nStretch = nWall = nNote = 0;
  for (mask = 1; mask < 6 * n; mask *= 2);
  corners.fill(-1, 0, mask); stretches.fill(-1, 0, mask);
  mask--;
  for (let f = 0; f < n; f++) {
    const i = 3 * faces[f], a = cornerAt(xyz[i], xyz[i + 1]), b = cornerAt(xyz[i + 3], xyz[i + 4]), c = cornerAt(xyz[i + 6], xyz[i + 7]);
    const ab = (X[a] - X[b]) ** 2 + (Y[a] - Y[b]) ** 2, bc = (X[b] - X[c]) ** 2 + (Y[b] - Y[c]) ** 2, ca = (X[c] - X[a]) ** 2 + (Y[c] - Y[a]) ** 2;
    let e = a, g = b, m = c, d = ab;
    if (bc > d) { e = b; g = c; m = a; d = bc; }
    if (ca > d) { e = c; g = a; m = b; d = ca; }
    d = Math.sqrt(d);
    third[f] = m === e || m === g ? -1 : m;
    if (m !== e && m !== g && Math.abs((X[m] - X[e]) * (Y[g] - Y[e]) - (Y[m] - Y[e]) * (X[g] - X[e])) > line * d) {
      const s = stretch[f] = newStretch(e, g, d), nx = normals[4 * f], ny = normals[4 * f + 1], l = Math.hypot(nx, ny);
      leans[s] = 1; SX[s] = -ny / l; SY[s] = nx / l;
    } else stretch[f] = e < g ? stretchOf(e, g, d) : stretchOf(g, e, d);
  }
  const longest = ints(nStretch);
  for (let s = 0; s < nStretch; s++) longest[s] = s;
  longest.sort((s, t) => D[t] - D[s] || s - t);
  for (const s of longest) {
    const a = A[s], b = B[s], d = D[s];
    let best = -1;
    if (leans[s]) { best = newWall(X[a], Y[a], SX[s], SY[s]); leaning[best] = 1; }
    else {
      const tx = d ? (X[b] - X[a]) / d : 1, ty = d ? (Y[b] - Y[a]) / d : 0;
      let least = line;
      for (const c of [a, b]) for (let k = atHead[c]; k >= 0; k = noteNext[k]) { const o = off(noteWall[k], a, b, tx, ty, d <= short, least); if (o < least) { least = o; best = noteWall[k]; } }
      if (best < 0) for (let w = 0; w < nWall; w++) { const o = off(w, a, b, tx, ty, d <= short, least); if (o < least) { least = o; best = w; } }
      if (best < 0) best = newWall(X[a], Y[a], tx, ty);
    }
    wallOf[s] = best;
    note(a, best); note(b, best);
  }
  for (let f = 0; f < n; f++) {
    const w = wallOf[stretch[f]];
    if (third[f] >= 0) note(third[f], w);
    faced[w] += (normals[4 * f] * TY[w] - normals[4 * f + 1] * TX[w]) * normals[4 * f + 3];
  }
  // (measured from the building's middle)
  let mx = 0, my = 0;
  for (let c = 0; c < nCorner; c++) { mx += X[c]; my += Y[c]; }
  mx /= nCorner; my /= nCorner;
  for (let w = 0; w < nWall; w++) C[w] = -mx * TX[w] - my * TY[w];
  for (let c = 0; c < nCorner; c++) {
    for (let k = atHead[c]; k >= 0; k = noteNext[k]) for (let l = noteNext[k]; l >= 0; l = noteNext[l]) {
      const a = noteWall[k], b = noteWall[l];
      if (run[a] !== run[b] && Math.abs(TX[a] * TX[b] + TY[a] * TY[b]) > BEND) join(a, b, c);
    }
  }
  // (a texture is not left and right alike: it is laid as most of the run's faces are seen from outside)
  for (let w = 0; w < nWall; w++) if (run[w] !== w) faced[run[w]] += faced[w];
  // (and by whole repeats as far along as the building is from the tile's middle: which windows are lit goes by the
  // repeat's number and the house's colour, src/nightLight.js, so two houses of a colour do not light the same ones)
  for (let w = 0; w < nWall; w++) if (run[w] === w) whole[w] = Math.round((mx * TX[w] + my * TY[w]) * q / repeat) * repeat;
  for (let f = 0; f < n; f++) {
    const w = wallOf[stretch[f]], r = run[w], s = faced[r] < 0 ? -1 : 1;
    out[3 * f] = s * TX[w]; out[3 * f + 1] = s * TY[w]; out[3 * f + 2] = s * (C[w] * q + whole[r]);
  }
}
