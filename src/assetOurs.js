// SPDX-License-Identifier: AGPL-3.0-or-later
// The game's own street models that the asset viewer sets beside a contributor's (#726, src/assetViewer.js): every lamp type
// of src/lampModels.js, the signal units of src/signalModels.js and the supports of src/supportModels.js, each put together
// as the game does it and as tools/bench/street_models.js and street_lamps.js draw it. Their names are in src/assetText.js.
//
// The signals stand here in two sizes. src/signalModels.js has the heads as large as they are; the game does not draw those
// yet (#1234) but its own simpler and larger ones, src/models.js makeTramSignal and src/streetLights.js. Those are "as in the
// game": the very objects the city stands in its streets, not ours enlarged.
//
// Each stands on its own origin with its own axes: a lamp's arm along +x, a signal facing +z.
import * as THREE from 'three';
import * as lamps from './lampModels.js';
import * as signals from './signalModels.js';
import * as supports from './supportModels.js';
import { bounds } from './assetReport.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), H = supports.DIM.mastHeight;

// a unit, the aspects it can show ([aspect, options] of src/signalModels.js SignalKit.set), and which of the game's own heads
// stands in its place, if any does
const CAR = [['red'], ['redamber'], ['amber'], ['green'], ['dark']];
const TRAM = [['stop'], ['straight'], ['left'], ['right'], ['stop', { call: ['straight'] }]];
const SIGNALS = {
  'tram-new': [() => signals.tramPost({ board: 'new' }), TRAM, 'tram'],
  'tram-old': [() => signals.tramPost({ board: 'old', bulb: true }), TRAM, 'tram'],
  distant: [() => signals.tramPost({ distant: true }), TRAM.slice(0, 2), 'distant'],
  car: [() => signals.carPost(), CAR, 'car'],
  'car-arrow': [() => signals.carPost({ arrow: 'right', walker: true, back: 'grey' }), [['red', { arrow: true }], ['green', { walker: true }], ['dark']]],
  'car-arm': [() => signals.carMast({}), CAR],
  shared: [() => signals.carMast({ tram: 'new' }), [['red'], ['green'], ['straight'], ['stop', { call: ['straight'] }]]],
  walk: [() => signals.walkPost(), [['red'], ['green'], ['dark']], 'walk'],
  cycle: [() => signals.walkPost({ cyclists: true, button: false }), CAR],
};
const DARK = ['three-step-light', 'octagon', 'gate:portal']; // (as in the bench: the city's colour for new masts)
const GATES = supports.PARTS.filter((k) => k.startsWith('gate:'));

export const OURS = {
  lamp: lamps.PARTS,
  signal: Object.keys(SIGNALS),
  support: [...supports.MASTS, 'arm', ...GATES, 'rosette'],
};
export const aspectsOf = (kind, key) => (kind === 'signal' ? SIGNALS[key][1] : []);
// the sizes one of ours can stand in: 'game' as the game draws it, 'real' as large as it is; none where there is one alone
export const sizesOf = (kind, key) => (kind !== 'signal' ? [] : SIGNALS[key][2] ? ['game', 'real'] : ['real']);

// the head the city stands there, and how it takes an aspect of the lists above
async function drawnByGame(which) {
  if (which === 'car' || which === 'walk') {
    const { StreetLights } = await import('./streetLights.js'), L = new StreetLights([{ x: 0, z: 0, h: 0, face: 0 }], which);
    L.near(0, 0);
    return { object: L.group, set: (aspect) => L.set(0, aspect) };
  }
  const { makeTramSignal } = await import('./models.js'), g = makeTramSignal({ distant: which === 'distant', whole: true }); // (as src/cityDrive.js)
  return { object: g, set: (aspect, { call } = {}) => g.userData.set(aspect === 'stop' ? 'stop' : 'go', { goDir: aspect === 'stop' ? call?.[0] : aspect, call: call ? 'on' : 'off' }) };
}
const realSignal = (key) => { const kit = new signals.SignalKit(), i = kit.add(SIGNALS[key][0](), { x: 0, z: 0, h: 0, face: 0 }); return { meshes: kit.meshes(), set: (aspect, options) => kit.set(i, aspect, options) }; };

const ropes = (kit) => new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(kit.ropes), new THREE.LineBasicMaterial({ color: 0x222222 }));

// a mast with an arm over one track, at the contact wire's height
async function armed(kit) {
  const { CONTACT_WIRE } = await import('./models.js'), y = CONTACT_WIRE + supports.DIM.armOver;
  kit.mast('three-step-light', V(0, 0, 0), H, supports.PAINTS.black);
  kit.arm(V(0, y, 0), V(3.2, y, 0), y + supports.DIM.stayUp);
}

// One of ours: { group: what to add to the scene, lamp: the record src/lampModels.js LampField draws it from, else null (the
// lamps are the field's, which lights them), counted: its meshes for the numbers, box, set(aspect, options), size: which of
// sizesOf() it stands in, or null, widths: { game, real } of a head that has both, m }.
// `field`: the page's LampField, for the paint of a lamp's mast; `size`: the one asked for
export async function build(kind, key, field, size = 'game') {
  const group = new THREE.Group(), kit = new supports.SupportKit(), out = { group, lamp: null, set: () => {}, size: null, widths: null }, counted = [], box = new THREE.Box3();
  let beside = null; // (what it is fixed to: drawn, not counted)
  if (kind === 'lamp') {
    const head = lamps.HEADS.includes(key), geometry = lamps.lampPart(key), up = head ? H : 0;
    out.lamp = { lamp: { head: 'crook', 'lantern-head': 'lantern' }[key] ?? key, lampBy: 'viewer', x: 0, y: 0, gz: 0, heading: 90, ...(head && { mast: [0, 0] }), ...(key === 'span' && { wire: [-6, 0, 6, 0, 0.5] }) };
    if (head) kit.mast('three-step', V(0, 0, 0), H, [...field.paints([out.lamp]).values()][0]);
    counted.push({ geometry, material: lamps.lampMaterial() });
    geometry.computeBoundingBox();
    box.copy(geometry.boundingBox).translate(V(0, up, 0));
  } else if (kind === 'signal') {
    const real = realSignal(key), own = SIGNALS[key][2] ? await drawnByGame(SIGNALS[key][2]) : null, wide = (o) => { const b = bounds(o); return b.max.x - b.min.x; };
    out.size = own && size === 'game' ? 'game' : 'real';
    if (own) out.widths = { game: wide(own.object), real: wide(new THREE.Group().add(...real.meshes)) }; // (a head is wider than its post)
    if (out.size === 'game') group.add(own.object); else group.add(...real.meshes);
    out.set = (out.size === 'game' ? own : real).set;
  } else if (key === 'arm') {
    await armed(kit);
    group.add(ropes(kit));
  } else if (key === 'rosette') {
    kit.rosette(V(0, 1.5, 0), V(1, 0, 0));
    beside = new THREE.Mesh(new THREE.BoxGeometry(0.2, 2.1, 1).translate(-0.1, 1.05, 0), new THREE.MeshLambertMaterial({ color: 0xb9ab93 }));
  } else if (GATES.includes(key)) {
    const [w, h] = key === 'gate:portal' ? [supports.DIM.portalSpan, supports.DIM.portalHeight] : [supports.DIM.archSpan, supports.DIM.archHeight];
    kit.gate(key.slice(5), V(-w / 2, 0, 0), V(w / 2, 0, 0), h, supports.PAINTS[DARK.includes(key) ? 'black' : 'grey']);
  } else kit.mast(key, V(0, 0, 0), H, supports.PAINTS[DARK.includes(key) ? 'black' : 'grey']);
  if (kit.parts.size) group.add(...kit.meshes());
  if (group.children.length) box.union(bounds(group));
  group.traverse((m) => { if (m.geometry) counted.push({ geometry: m.geometry, material: m.material, count: m.count ?? 1, lines: !m.isMesh }); });
  if (beside) group.add(beside);
  return Object.assign(out, { counted, box });
}
