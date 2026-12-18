// SPDX-License-Identifier: AGPL-3.0-or-later
// A rail as the track's top shows it (#1407; the grooved rail of #86): a strip per rail with the rail's profile across
// it, from one small texture, laid over the bed in its style at the rail head's height: the track's last layer, over
// the fused ground. It stands in for a plain light ribbon 10 cm wide, which read as a lane line from the cab where the
// bed is asphalt (Plzeňská, fb-20261217-190840).
// - paved track (the rails' lift over their bed at most SIDES_FROM: embedded, setts, panels; truth.json railAboveDeck
//   0 m): a grooved rail, from the outside in a seal, the head, the groove on the gauge side, the lip, a seal. Head,
//   groove and lip are the 11.75 cm a rail leaves unpaved in IPR's drawing (docs/research/ipr-katalog/drawings.md);
// - open track (grass 4 cm, ballast 17 cm over the bed): the plain head of a 49E1 (`HEAD`) and its sides down to the bed.
// Far off the mipmaps average a paved strip to a mid grey, so it does not shimmer; open track samples one colour.
import * as THREE from 'three';
import { W } from './worldMesh.js';

export const SIDES_FROM = 0.03; // m: rails this far over their bed are open track's: a plain head with its sides
const MM = 2.5; // mm across a texel
// the paved strip from the outside in: [colour, mm]
const PAVED = [['#2b2b2e', 12.5], ['#c4c7cc', 55], ['#18181a', 40], ['#8c8882', 22.5], ['#2b2b2e', 12.5]];
const HEAD_HEX = '#c4c7cc', SIDE_HEX = '#6b5546'; // a head's polished top; a rail's rusty web
export const HEAD = 0.07; // m: an open track's rail head across
const PX = 128; // texels: the paved profile from 0, the open head's colour from 64, the sides' from 96
const WIDE = PAVED.reduce((a, [, mm]) => a + mm, 0) / 1000; // m: the paved strip across
const INSET = (WIDE / 2 - (PAVED[0][1] + PAVED[1][1] / 2) / 1000); // m: the strip's middle inside the head's
const U0 = 0.5 / PX, U1 = (WIDE * 1000 / MM - 0.5) / PX; // the paved strip's outer and inner edges, at texel centres
const U_HEAD = 80 / PX, U_SIDE = 112 / PX;

let tex = null;
function texture() {
  if (tex) return tex;
  // (the colours' sRGB bytes as written, the texture marked sRGB)
  const data = new Uint8Array(PX * 4), put = (i, hex) => {
    const v = parseInt(hex.slice(1), 16);
    data.set([v >> 16, (v >> 8) & 255, v & 255, 255], i * 4);
  };
  let i = 0;
  for (const [hex, mm] of PAVED) for (let k = 0; k < Math.round(mm / MM); k++) put(i++, hex);
  while (i < 64) put(i++, PAVED[PAVED.length - 1][0]);
  while (i < 96) put(i++, HEAD_HEX);
  while (i < PX) put(i++, SIDE_HEX);
  tex = new THREE.DataTexture(data, PX, 1, THREE.RGBAFormat);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}

// the rails' material (glossy when wet: its roughness is the weather's, src/world.js); a ChunkedGeometry of it takes
// `{ uv: true }`
export const railStripMaterial = () => new THREE.MeshStandardMaterial({ map: texture(), metalness: 0.6, roughness: 0.4 });

// each point's unit normal to its left and the miter's scale, as src/worldMesh.js addRibbon lays a ribbon
function normals(line) {
  return line.map((p, i) => {
    const prev = line[Math.max(0, i - 1)], next = line[Math.min(line.length - 1, i + 1)];
    let dx = next[0] - prev[0], dy = next[1] - prev[1];
    const l = Math.hypot(dx, dy) || 1;
    dx /= l; dy /= l;
    let scale = 1;
    if (i > 0 && i < line.length - 1) {
      const ax = p[0] - prev[0], ay = p[1] - prev[1], al = Math.hypot(ax, ay) || 1;
      scale = Math.min(2, 1 / Math.max(0.5, (ax / al) * dx + (ay / al) * dy));
    }
    return [-dy, dx, scale];
  });
}

// One rail along `line` ([[x, y]]), `side` 1 its left, -1 its right, `half` m from the line: its top `top[i]` (the top
// of rail with the lean, + RAIL_HEAD) and `lift[i]` (m over its bed: paved track to SIDES_FROM). `bottom(i, face)`: where
// open track's sides end under the head, `face` m out from the rail's middle. A run of paved segments is a grooved
// strip, a run of open ones a head with its sides; a segment is open where either end is.
export function addRail(cg, line, side, half, top, lift, bottom) {
  if (line.length < 2) return;
  const N = normals(line), c = cg._chunk(line[0][0], line[0][1]);
  const open = (i) => lift[i] > SIDES_FROM || lift[i + 1] > SIDES_FROM;
  // (a point `mid` + `d` m to the line's left at its height: the half width `d` takes the miter, as addRibbon's)
  const at = (i, mid, d, z) => {
    const o = mid + d * N[i][2];
    return W(line[i][0] + N[i][0] * o, line[i][1] + N[i][1] * o, z);
  };
  for (let i = 0; i < line.length - 1; i++) {
    if (open(i)) {
      const mid = side * half, uv = [U_HEAD, 0.5, U_HEAD, 0.5, U_HEAD, 0.5];
      const R0 = at(i, mid, -HEAD / 2, top[i]), R1 = at(i + 1, mid, -HEAD / 2, top[i + 1]);
      const L1 = at(i + 1, mid, HEAD / 2, top[i + 1]), L0 = at(i, mid, HEAD / 2, top[i]);
      cg.tri(c, R0, R1, L1, uv);
      cg.tri(c, R0, L1, L0, uv);
      // (the head's two sides down to the bed, each facing out: the left one wound the other way)
      const su = [U_SIDE, 0.5, U_SIDE, 0.5, U_SIDE, 0.5];
      for (const face of [-HEAD / 2, HEAD / 2]) {
        const B0 = at(i, mid, face, bottom(i, face)), B1 = at(i + 1, mid, face, bottom(i + 1, face));
        const T0 = at(i, mid, face, top[i]), T1 = at(i + 1, mid, face, top[i + 1]);
        if (face < 0) { cg.tri(c, B0, B1, T1, su); cg.tri(c, B0, T1, T0, su); } else { cg.tri(c, B0, T1, B1, su); cg.tri(c, B0, T0, T1, su); }
      }
    } else {
      // (the strip's middle INSET m inside the head's; its outer edge on the far side from the track's line)
      const mid = side * (half - INSET);
      const uL = side > 0 ? U0 : U1, uR = side > 0 ? U1 : U0;
      const R0 = at(i, mid, -WIDE / 2, top[i]), R1 = at(i + 1, mid, -WIDE / 2, top[i + 1]);
      const L1 = at(i + 1, mid, WIDE / 2, top[i + 1]), L0 = at(i, mid, WIDE / 2, top[i]);
      cg.tri(c, R0, R1, L1, [uR, 0.5, uR, 0.5, uL, 0.5]);
      cg.tri(c, R0, L1, L0, [uR, 0.5, uL, 0.5, uL, 0.5]);
    }
  }
}
