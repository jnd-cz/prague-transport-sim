// SPDX-License-Identifier: AGPL-3.0-or-later
// Class centres in metres (#864, docs/research/prague-traffic-2025.md §§1–3). Length bumper to bumper, body
// width without mirrors (tyres inside), height to the roof, wheelbase and track between wheel centres. Ground
// origin midway between axles. tools/test_cartypes.py measures the near, street and far models against this table.
// TSK Ročenka 2025 §2.3 counts trucks above 3.5 t at 1.4% on the central cordon. The car/van split is an
// estimate. Divide the unmodelled motorcycles and coaches (2.6 points in #864) among the five passenger classes.
export const CAR_TYPES = [
  { id: 'compact', weight: 15.5, length: 4.30, width: 1.79, mirrors: 2.03, height: 1.46, wheelbase: 2.63, track: 1.54, wheelRadius: 0.315 },
  { id: 'sedan', weight: 14.5, length: 4.70, width: 1.82, mirrors: 2.02, height: 1.46, wheelbase: 2.69, track: 1.54, wheelRadius: 0.325 },
  { id: 'estate', weight: 14.5, length: 4.70, width: 1.82, mirrors: 2.02, height: 1.48, wheelbase: 2.69, track: 1.54, wheelRadius: 0.325 },
  { id: 'small', weight: 13.5, length: 3.95, width: 1.72, mirrors: 1.92, height: 1.47, wheelbase: 2.50, track: 1.47, wheelRadius: 0.295 },
  { id: 'suv', weight: 23.6, length: 4.45, width: 1.84, mirrors: 2.08, height: 1.61, wheelbase: 2.68, track: 1.58, wheelRadius: 0.35 },
  { id: 'mpv', weight: 6, length: 4.55, width: 1.85, mirrors: 2.10, height: 1.82, wheelbase: 2.80, track: 1.56, wheelRadius: 0.33 },
  { id: 'van', weight: 5.5, length: 5.20, width: 1.97, mirrors: 2.28, height: 1.97, wheelbase: 3.20, track: 1.70, wheelRadius: 0.35 },
  { id: 'largeVan', weight: 3.5, length: 5.95, width: 2.05, mirrors: 2.48, height: 2.55, wheelbase: 3.70, track: 1.78, wheelRadius: 0.365 },
  { id: 'box', weight: 2, length: 7.00, width: 2.25, mirrors: 2.55, height: 3.25, wheelbase: 4.10, track: 1.75, wheelRadius: 0.39 },
  { id: 'truck', weight: 1.4, length: 8.50, width: 2.55, mirrors: 2.90, height: 3.60, wheelbase: 4.50, track: 2.00, wheelRadius: 0.45 },
];

// At a scripted crossing leave the 1.25 m tram half-width and 5 cm clear.
// The cross-street driver and the tram's autopilot use the same boundary.
export const CROSS_CLEAR = 1.3;
export const CAR_PACK = 'assets/cars/traffic.glb';
export const carModel = (id, level) => `${id}--${level}`;

// A crossover to a family SUV on the same chassis width. Five equally likely sizes, cached so that
// traffic's clearance tables see a finite set. The same scale along X and Y keeps even the far wheels round.
const suv = CAR_TYPES.find((t) => t.id === 'suv');
const sizes = [4.23, 4.38, 4.54, 4.63, 4.71].map((length) => {
  const scale = length / suv.length;
  return { ...suv, base: suv, scale, length, height: suv.height * scale,
    wheelbase: suv.wheelbase * scale, wheelRadius: suv.wheelRadius * scale };
});

const TOTAL = CAR_TYPES.reduce((s, t) => s + t.weight, 0);
// the type for a draw u in [0, 1) (from the run's seeded random, src/random.js), by the weights
export function pickCarType(u) {
  let w = u * TOTAL;
  for (const t of CAR_TYPES) {
    if (w < t.weight) return t === suv ? sizes[Math.floor(w / t.weight * sizes.length)] : t;
    w -= t.weight;
  }
  return CAR_TYPES[CAR_TYPES.length - 1];
}

// the type of car number n (a car's id, a parked car's or a signal scene's number): from a hash of n, as a driver's
// boldness comes from the id (src/traffic.js), not a draw from the run's stream: adding the types left every seeded
// run's draws where they were. (Each caller numbers its cars in its own range.)
export function carTypeOf(n) {
  let h = Math.imul((n | 0) ^ 0x9e3779b9, 0x85ebca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35);
  h ^= h >>> 16;
  return pickCarType((h >>> 0) / 4294967296);
}
