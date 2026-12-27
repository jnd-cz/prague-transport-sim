// SPDX-License-Identifier: AGPL-3.0-or-later
// The length of a vector for the steps' inner loops (#1481): Math.hypot's own value with none of its garbage. V8's Math.hypot
// allocates an array of its arguments at every call (4.8 MB/s of the city's drive); these make its very sums (each
// part over the largest, their squares added with Kahan's correction, the root times the largest: src/builtins/math.tq),
// so a seeded run reads the same bits either way (tools/test_hypot.py). For finite numbers.
export function hyp(x, y) {
  x = Math.abs(x); y = Math.abs(y);
  if (x < y) { const t = x; x = y; y = t; }
  if (!(x > 0)) return x + y; // (0, or NaN)
  const r = y / x;
  return Math.sqrt(1 + r * r) * x;
}

export function hyp3(x, y, z) {
  x = Math.abs(x); y = Math.abs(y); z = Math.abs(z);
  const m = Math.max(x, y, z);
  if (!(m > 0)) return m;
  const a = x / m, b = y / m, c = z / m, a2 = a * a, b2 = b * b, sum = a2 + b2, d = c * c - ((sum - a2) - b2);
  return Math.sqrt(sum + d) * m;
}
