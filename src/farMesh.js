// SPDX-License-Identifier: AGPL-3.0-or-later
// A tile's far ground (#30) as a mesh, from its grid: `n` x `n` points `step` m apart from the tile's corner, row by
// row from the south-west, each with its height (NaN off the ground), colour and land class. A cell is drawn where all
// four corners lie on the ground, and a skirt FAR_SKIRT m down the tile's border (a detailed tile beside it meets it
// at its own vertices, not at the grid's: the skirt covers what is between). The grid comes from the city's far file
// (src/farGround.js, data/tiles/far.bin) or, without it, from a tile's lookup in the worker (src/groundWorker.js).
export const FAR_SKIRT = 5; // m

// z: Float64Array(n * n), C: Float32Array(3 n n) r, g, b, L: Uint8Array(n * n) land classes.
// Out: { pos, nor, col, cls, idx }, positions from the tile's corner as three.js takes them (x, z, -y).
export function farMesh(z, C, L, n, step) {
  const ok = (i, j) => i >= 0 && j >= 0 && i < n && j < n && !Number.isNaN(z[j * n + i]);
  const pos = [], nor = [], cols = [], cls = [], idx = [], at = new Int32Array(n * n).fill(-1);
  const add = (i, j, dz) => {
    const k = j * n + i;
    // (the normal from the grid's differences, as three.js takes it: x, up, -y)
    const l = ok(i - 1, j) ? i - 1 : i, r = ok(i + 1, j) ? i + 1 : i, b = ok(i, j - 1) ? j - 1 : j, f = ok(i, j + 1) ? j + 1 : j;
    const dx = r > l ? (z[j * n + r] - z[j * n + l]) / ((r - l) * step) : 0, dy = f > b ? (z[f * n + i] - z[b * n + i]) / ((f - b) * step) : 0;
    const len = Math.hypot(dx, 1, dy);
    pos.push(i * step, z[k] - dz, -j * step);
    nor.push(-dx / len, 1 / len, dy / len);
    cols.push(C[3 * k], C[3 * k + 1], C[3 * k + 2]);
    cls.push(L[k]);
    return pos.length / 3 - 1;
  };
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) if (ok(i, j)) at[j * n + i] = add(i, j, 0);
  for (let j = 0; j + 1 < n; j++) for (let i = 0; i + 1 < n; i++) {
    const a = at[j * n + i], b = at[j * n + i + 1], c = at[(j + 1) * n + i + 1], d = at[(j + 1) * n + i];
    if (a < 0 || b < 0 || c < 0 || d < 0) continue;
    idx.push(a, b, c, a, c, d); // (counter-clockwise from above, as the ground file's)
  }
  // the skirt: each border edge with both ends on the ground, down FAR_SKIRT m
  const edge = (i0, j0, i1, j1) => {
    if (!ok(i0, j0) || !ok(i1, j1)) return;
    const a = at[j0 * n + i0], b = at[j1 * n + i1], a2 = add(i0, j0, FAR_SKIRT), b2 = add(i1, j1, FAR_SKIRT);
    idx.push(a, a2, b2, a, b2, b);
  };
  for (let k = 0; k + 1 < n; k++) { edge(k, 0, k + 1, 0); edge(k + 1, n - 1, k, n - 1); edge(0, k + 1, 0, k); edge(n - 1, k, n - 1, k + 1); }
  return { pos: new Float32Array(pos), nor: new Float32Array(nor), col: new Float32Array(cols), cls: new Uint8Array(cls), idx: new Uint32Array(idx) };
}
