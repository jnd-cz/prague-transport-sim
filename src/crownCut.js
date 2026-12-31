// SPDX-License-Identifier: AGPL-3.0-or-later
// The outside view (V) sees our tram through the trees (#1665): the leaves between the camera and our set, and those
// over the street close beside it, are left out; the rest of each crown stays. The camera orbits the tram at a height
// where an avenue's crowns stand (a pair's 14 m over the rail), and they hid the tram whole for hundreds of metres.
// The crowns opened and not the camera moved: the view stays where the player put it. A camera pushed aside by what stands
// in its way would clear most of it too (a trial, 2026-12-31), and is the maintainer's proposal for an issue of its own.
// Cut by the fragment, not by the tree: a crown fades at the opening's edge as the tram goes by, none pops in or out.
// The opening is a cone from the camera round the set (CUT.dir its axis, CUT.at its half-angle's tangent, how far it
// goes and whether it is open), blunt at the camera, so that a crown the camera stands in is open round it too.
// The crowns wear the material with this code only while the view is outside (src/tileObjects.js sight): in the cab, in
// its mirror and while inspecting they are drawn as before, by the same program.
import * as THREE from 'three';
import { T3 } from './tram.js';

const BESIDE = 7;     // m: the street kept in sight beside the set
const PAST = 4;       // m: the opening goes on past the set's far end
const BLUNT = 3;      // m: the opening's radius at the camera
const SOFT = 0.18;    // the share of the opening's radius over which the leaves come back
const WIDEST = 1.2;   // (tangent: a camera close to the set, the wheel turned in)

export const CUT = { uCutDir: { value: new THREE.Vector3(0, 0, 1) }, uCutAt: { value: new THREE.Vector3() } }; // (at: tangent, reach m, -)

// the code of the crowns' material in the outside view (src/weather.js weatherize `more`): a leaf inside the opening is
// not drawn, one at its edge in a 4 x 4 pattern of pixels
export const CUT_CODE = {
  key: 'cut', uniforms: CUT,
  declare: `
        uniform vec3 uCutDir; uniform vec3 uCutAt;
        float cutStep(vec2 p) { // (Bayer's 4 x 4 order, 1/32 to 31/32)
          vec2 a = mod(floor(p), 2.0), b = mod(floor(p * 0.5), 2.0);
          return (4.0 * mod(2.0 * a.x + 3.0 * a.y, 4.0) + mod(2.0 * b.x + 3.0 * b.y, 4.0) + 0.5) / 16.0;
        }`,
  color: `
        {
          vec3 d = vWPos - cameraPosition;
          float along = dot(d, uCutDir), off = length(d - along * uCutDir);
          float open = ${BLUNT.toFixed(1)} + uCutAt.x * max(along, 0.0);
          float keep = max(smoothstep(open, open * ${(1 + SOFT).toFixed(2)}, off), smoothstep(uCutAt.y, uCutAt.y + 5.0, along));
          if (keep < cutStep(gl_FragCoord.xy)) discard;
        }`,
};

const a = new THREE.Vector3(), b = new THREE.Vector3(), fwd = new THREE.Vector3();

// the opening for this frame: from `camera` to our set (`model`, src/models.js: its cars in their places)
export function aimCut(camera, model) {
  const cars = model.userData.cars, first = cars[0], last = cars[cars.length - 1], c = camera.position;
  fwd.set(0, 0, 1).applyQuaternion(first.quaternion);
  a.copy(first.position).addScaledVector(fwd, T3.length / 2).sub(c);
  fwd.set(0, 0, 1).applyQuaternion(last.quaternion);
  b.copy(last.position).addScaledVector(fwd, -T3.length / 2).sub(c);
  const la = a.length(), lb = b.length(), near = Math.max(1, Math.min(la, lb));
  a.divideScalar(la || 1); b.divideScalar(lb || 1);
  const dir = CUT.uCutDir.value.copy(a).add(b);
  if (dir.lengthSq() < 1e-6) dir.copy(a); // (the camera between the set's ends)
  dir.normalize();
  const tan = Math.tan(Math.min(1.4, dir.angleTo(a)));
  CUT.uCutAt.value.set(Math.min(WIDEST, tan + BESIDE / near), Math.max(la, lb) + PAST, 0);
}
