// SPDX-License-Identifier: AGPL-3.0-or-later
// Only served in place of src/carTypes.js by the local research server.
import { carTypeOf as stock } from '/src/carTypes.js?original';
export * from '/src/carTypes.js?original';

// Body width without mirrors. The GLBs are centred between bumpers. The traffic rules
// and the box fallback get the actual preview vehicle's size before it enters the lane.
// carPose samples the road at the tyres. Use the axle spacing and contact strip
// centres of the converted meshes. The C 734 has flat wheel cutouts, use a 2 m track.
function road(id, length, width, height, wheelbase, track) {
  return { id, length, width, height, wheelbase, track, textured: true };
}
const fabia = road('fabia', 3.96, 1.65, 1.45, 2.47, 1.43);
const octavia = road('octavia', 4.57, 1.80, 1.47, 2.57, 1.52);
const old = road('skoda120', 4.20, 1.61, 1.46, 2.40, 1.25);
const coaches = [
  ...['c734', 'c734-red'].map(id => road(id, 11.055, 2.50, 3.08, 5.47, 2.00)),
  ...['c954', 'c954-red', 'c954-region'].map(id => road(id, 11.99, 2.50, 3.17, 6.17, 2.03)),
];
export const prototypes = [fabia, octavia, old, ...coaches];

export function carTypeOf(n) {
  const t = stock(n);
  // Deliberately frequent for visual review. Never put a coach into a parked or scripted crossing slot.
  if (n < 0x40000000 && n % 23 === 7) return coaches[Math.floor(n / 23) % coaches.length];
  if (t.id === 'small') return fabia;
  if (t.id === 'sedan') return octavia;
  if (t.id === 'compact' && n % 3 === 0) return old;
  return t;
}
