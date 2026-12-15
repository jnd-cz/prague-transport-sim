// SPDX-License-Identifier: AGPL-3.0-or-later
// The page's cameras (src/main.js's until #421): the driver's eye in the cab, the outside view orbiting the tram (V),
// the right mirror's camera and the menu's preview over the route. Functions of the camera, our tram's model and the
// view: where the head is turned, the zoom and the orbit, which the controls set (src/input.js) and the cameras ease
// towards.
import * as THREE from 'three';
import { T3, CAR_PITCH } from './tram.js';
import { EYE, lookLimits, leanFor } from './cabframe.js';

// The cab view's field of view, and the held zoom key's (G, #382): 3x is what brings a sign at SIGN_SCALE 2 to readable
// figures (8 px at 1080p) 75 m ahead, as an eye reads the real ones (docs/decisions/2026-11-07-speed-limits-and-signs.md,
// the size experiment).
export const CAB_FOV = 62, ZOOM = 3;
const zoomFov = (z) => (2 * Math.atan(Math.tan((CAB_FOV / 2) * Math.PI / 180) / z) * 180) / Math.PI;
// the head turned out of a side window, until the screen's edge shows the cab's rear wall past the cab window on the left
// and reaches the front door's end on the right (src/cabframe.js, #246; it was 1.3 rad both ways)
export const lookMax = (camera) => lookLimits(CAB_FOV, camera.aspect);
// the outside view (V) orbits the tram: drag turns and tilts, the wheel or two fingers zoom, a double
// click or tap brings it back behind the tram (#79, src/input.js). Any button turns: tied to the tram, it has nowhere to
// move (#342). It turns about the lead car's centre, 2 m over the rail, as inspect's orbit does (#541): by default 16 m
// behind the set's rear and 17 degrees up (pitch is added to that)
export const ORBIT_EL = 0.3;

// The view: the outside one (chase) or the cab's; the head turned left (+) / right (-), eased towards lookTarget; the
// right mirror shown; the cab's load transfer, eased; the cab view's magnification, eased towards the target (G held:
// ZOOM); the outside view's orbit
export function makeView() {
  return { chase: false, look: 0, lookTarget: 0, mirrorOn: true, camAcc: 0, zoom: 1, zoomTarget: 1,
    orbit: { yaw: 0, pitch: 0, k: 1, drag: 0 } };
}

const camPos = new THREE.Vector3(), camLook = new THREE.Vector3();
const EYE_AT = new THREE.Vector3(), FWD = new THREE.Vector3();

// The camera for the frame, from our tram's model (posed at s) and the view (dt: the frame's step, s; t: the page's time,
// s); tram: the simulation's tram (its speed and acceleration)
export function poseCamera(camera, view, { model, s, tram, route, profile, dt }) {
  // the zoom is the cab view's: eased over about 0.2 s, and none outside
  view.zoom += ((view.chase ? 1 : view.zoomTarget) - view.zoom) * Math.min(1, dt * 12);
  if (Math.abs(view.zoom - 1) < 1e-3 && view.zoomTarget === 1) view.zoom = 1;
  const fov = zoomFov(view.zoom);
  if (Math.abs(camera.fov - fov) > 1e-3) { camera.fov = fov; camera.updateProjectionMatrix(); }
  if (view.chase) {
    // around the lead car's centre (#541; it turned about a point 10 m ahead of the front before)
    const orbit = view.orbit, lead = model.userData.cars[0], c = lead.position;
    camLook.set(c.x, c.y + 2, c.z);
    const back = T3.length / 2 + (model.userData.cars.length - 1) * CAR_PITCH + 16, el = ORBIT_EL + orbit.pitch;
    const a = lead.rotation.y + orbit.yaw, R = back / Math.cos(ORBIT_EL) * orbit.k;
    camPos.set(camLook.x - Math.sin(a) * Math.cos(el) * R, camLook.y + Math.sin(el) * R, camLook.z - Math.cos(a) * Math.cos(el) * R);
    // (while the reviewer turns it, the camera follows at once; else it trails the tram smoothly)
    orbit.drag -= dt;
    camera.position.lerp(camPos, orbit.drag > 0 ? 1 : Math.min(1, dt * 4));
    camera.lookAt(camLook);
    return;
  }
  // the driver's eye is a point of the lead car (#597), over the driver's seat (src/cabframe.js EYE): 1.2 m behind the body's
  // front, 0.32 m left of the centre line, 2.39 m over the rail; it turns with the body and swings out with its front in a
  // curve. (It stood on the track's centre line and looked along the track 4 m ahead of the tram, eased: 33 degrees ahead
  // of the body in a 20 m curve: it turned ahead of the tram's body, maintainer, 2026-11-14)
  const lead = model.userData.cars[0];
  lead.updateWorldMatrix(true, false);
  const eye = EYE_AT.set(EYE.x, EYE.h, leadFront(model) - EYE.back).applyMatrix4(lead.matrixWorld);
  const fwd = FWD.set(0, 0, 1).transformDirection(lead.matrixWorld);
  const yaw = Math.atan2(fwd.x, -fwd.z); // the lead car's heading (route frame: atan2 of east, north)
  view.look += (view.lookTarget - view.look) * Math.min(1, dt * 6);
  // (the eased head and load transfer settle where they go: the cab frame is drawn again only when it moves, src/cabframe.js)
  if (Math.abs(view.lookTarget - view.look) < 1e-4) view.look = view.lookTarget;
  // the cab pitches with the track (bogie-to-bogie slope) plus a little load transfer
  const slope = Math.atan2(profile.height(s - 3.2) - profile.height(s - 10.8), 7.6);
  // load transfer follows the acceleration smoothly (it drops to 0 in one frame when the tram
  // comes to a dead stop, which made the view jump)
  view.camAcc += (tram.a - view.camAcc) * Math.min(1, dt * 3);
  if (Math.abs(tram.a - view.camAcc) < 1e-3) view.camAcc = tram.a;
  const pitch = -0.035 - view.camAcc * 0.006 + slope;
  // turning the head also leans towards that side window
  const lean = leanFor(view.look), lx = -Math.cos(yaw) * lean, ly = Math.sin(yaw) * lean;
  // (no head bob and no sway: the desk stood still while the window frame moved behind it, which distracts; the pitch
  // and the cant stay, maintainer, 2026-12-15)
  camera.position.set(eye.x + lx, eye.y, eye.z - ly);
  camera.rotation.set(0, 0, 0);
  camera.rotation.order = 'YXZ';
  camera.rotation.y = -yaw + view.look;
  camera.rotation.x = pitch;
  // the lean into a canted curve
  camera.rotation.z = route.rollAt(s - 3);
}

// the lead car's body front in its frame (x left, y up, z forward from its centre between the bogies, src/consist.js):
// 0.6 m behind the coupler's face
export function leadFront(model) {
  const u = model.userData;
  return u.kind === 'classic' || u.kind === 'gltf' ? u.bodyFront : T3.length / 2 - 0.6;
}

// Right-hand rear-view mirror (by the front door, src/mirror.js): a small camera outside the cab looking back along the
// side of the set. It is fixed to the lead car's body (#541): in a curve the body is the chord between its bogies, its
// front over the outside of the track, and it leans in a canted one, so a camera posed from the track turned against it.
const mirrorTurn = new THREE.Quaternion().setFromEuler(new THREE.Euler(-0.04, 0.1, 0, 'YXZ'));
export function poseMirror(mirrorCam, model) {
  const lead = model.userData.cars[0];
  // at the model's mirror where it says (the built-in car: its glass, #600), else 1.55 m right of the centre line, 2.09 m
  // over the rail, at the body's front
  const e = model.userData.mirrorEye;
  lead.updateWorldMatrix(true, false);
  (e ? mirrorCam.position.set(...e) : mirrorCam.position.set(-1.55, 2.09, leadFront(model))).applyMatrix4(lead.matrixWorld);
  // looking back (a camera looks down its -z, the car's rear), turned a little outwards so the side of the tram
  // fills the inner edge, and a little down
  lead.getWorldQuaternion(mirrorCam.quaternion).multiply(mirrorTurn);
}

// the menu's preview camera over the route (x, y): 40 m back of s and 6 m to the side
export function previewSpot(route, s) {
  const p = route.at(s - 40), h = route.heading(s);
  return [p.x - h.hy * 6, p.y + h.hx * 6];
}
// the preview camera there, 12 m up, looking at the track 20 m ahead of s
export function previewCamera(camera, route, profile, s) {
  const [x, y] = previewSpot(route, s);
  camera.position.set(x, profile.height(s - 40) + 12, -y);
  const q = route.at(s + 20);
  camera.lookAt(q.x, profile.height(s + 20), -q.y);
}
