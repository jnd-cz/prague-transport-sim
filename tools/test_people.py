# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pedestrians' figures (#251): python -P -E tools/test_people.py [--line 17] [--synthetic]
(its own server on a free port). Part 1, without world data: the figures (src/people.js, assets/people/)
load with their skeleton and clips. The lab fallback is checked separately from the Mint batches, and on a synthetic crowd of 100 walkers in a row the nearest ones
become animated figures (at most 64, in within 80 m, out beyond 88 m; the full figure within 40 m, the
simplified one further out, which must be the far figure's body unbaked), walk or run by their speed and
keep the crowd's shirt colours, with hair colours and styles of their own; the rest go to the far batch and
the box crowd is hidden. Each animated lab figure is one draw call, and only people in view are animated: with
the camera turned away from the row, none; with the right mirror's camera looking along it, those within 50 m of
the mirror, as the simplified figure, one draw call each in its picture. Part 2, in the game (needs data/lineN.json; skipped without): after a short autopilot drive the
walkers and the stop crowd are drawn by figures, the box meshes are on the hidden layer, and ?boxpeople
leaves the box figures. Our set's passengers (#249 step 3, src/passengerView.js): every one the passenger core has
drawn (the counted ones only on the steps and outside), those on a car as its node's children (the animated ones) or
in its own batches (the distant ones, standing and seated); and the same seeded drive, drawn once a second, ends the
same with the figures and with ?boxpeople (nothing drawn feeds back into the run). The run, from the line's first stop,
starts with nobody aboard and nobody to alight there, and nobody waits for other lines at a stop of our line only (#249).
At the next stop, the departure 12 s off, one walking in from the platform's front end and one from its back end who runs (a walk
would not make it) are each one figure from the platform into the car (the same key, look and shirt in every drawn step, none
missing, no jump); meanwhile no passenger drawn jumps, and those outside the cars stay inside the stop's band (#249); the doors closed on four at them and opened again, they wait at the doors and get on, 15 points off each
once; with the doors shut the switch iron opens the front door alone by itself, the driver goes out and back and it shuts; six
queued at the shut doors of both cars walk to the front door alone, each one figure, and get on there with one walking in, nobody
into the second car, that door alone drawn open, then Dveře II opens all; then the departure time come, one running 25 m from
their door is waited for and gets on (the points for waiting), one 45 m off is not waited for, left without a penalty (#249)."""
import argparse
import faulthandler
import functools
import hashlib
import http.server
import json
import os
import re
import sys
import threading
import zipfile

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import serve  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SYNTHETIC = """async () => {
  const THREE = await import('three');
  const { People, PEOPLE_FILES, loadPeople } = await import('/src/people.js');
  const [lab, pack] = await Promise.all(PEOPLE_FILES.map((f) => fetch('/' + f)));
  const assets = await loadPeople([lab.clone()]);
  const missing = await loadPeople([lab.clone(), { ok: false }]);
  const broken = await loadPeople([lab.clone(), new Response(new Uint8Array(24))]);
  let bones = 0, tris = 0, farTris = 0;
  assets.near.scene.traverse((o) => { if (o.isSkinnedMesh) bones = Math.max(bones, o.skeleton.bones.length); if (o.isMesh) tris += o.geometry.index.count / 3; });
  assets.far.scene.traverse((o) => { if (o.isMesh) farTris += o.geometry.index.count / 3; });
  const scene = new THREE.Scene(), people = new People(scene, assets);
  const N = 100, crowd = new THREE.InstancedMesh(new THREE.BoxGeometry(0.4, 1.7, 0.3), new THREE.MeshBasicMaterial(), N);
  const slots = [], m = new THREE.Matrix4(), red = new THREE.Color(0xc03020);
  const row = (x0, gap, dx = 0) => { for (let i = 0; i < N; i++) { m.makeTranslation(x0 + gap * i + dx, 0, 0); crowd.setMatrixAt(i, m); } };
  for (let i = 0; i < N; i++) { crowd.setColorAt(i, red); slots.push({ i }); }
  const game = { clock: 0, runners: [], obstacles: [], action: null }, gameView = { game, crowd: null, driver: null, meshOf: () => null };
  // (the game's field, looking along +X at the row: only people in view are animated)
  const cam = new THREE.PerspectiveCamera(62, 16 / 9, 0.1, 2000);
  cam.rotation.set(0, -Math.PI / 2, 0);
  const look = (x, clock) => { cam.position.set(x, 1.6, 0); cam.updateMatrixWorld(); game.clock = clock; people.sync(cam, { crowd, traffic: { slots } }, gameView); };
  const motions = () => { const k = {}; for (const f of people.near.values()) k[f.motion] = (k[f.motion] || 0) + 1; return k; };
  const out = { bones, tris, farTris, clips: assets.near.animations.map((c) => c.name).sort() };
  row(1, 2);                 // walkers at x = 1, 3, ..., 199 m
  look(0, 0); out.at0 = { ...people.stats, hidden: crowd.layers.mask };
  look(-6, 0.5); out.back6 = { ...people.stats };     // the far ones near: still near up to 88 m
  look(-10, 1); out.back10 = { ...people.stats };     // the one at 79 m is now 89 m away: far
  look(0, 1.5); out.again = { ...people.stats };      // and near again within 80 m
  row(1, 2, 0.6); look(0, 2.0); out.walk = motions(); // 0.6 m in 0.5 s: walking
  row(1, 2, 2.1); look(0, 2.5); out.run = motions();  // 1.5 m in 0.5 s: running
  const f = people.near.values().next().value;
  out.shirt = f.u.shirt.value.getHex() === red.getHex();
  row(1, 0.5); look(0, 3.0); out.cap = { ...people.stats }; // all 100 within 51 m: the cap
  out.hairColours = new Set([...people.near.values()].map((f) => f.u.hair.value.getHex())).size;
  // one draw call a figure, one for the far batch (three a figure before: the shirt, the trousers, the rest)
  const ren = new THREE.WebGLRenderer(); ren.setSize(320, 180);
  ren.info.reset(); ren.render(scene, cam); out.capCalls = ren.info.render.calls;
  ren.dispose();
  // turned away from the row: none animated but within the margin behind the camera; and back
  cam.rotation.set(0, Math.PI / 2, 0); look(0, 3.5); out.away = { ...people.stats };
  cam.rotation.set(0, -Math.PI / 2, 0); look(0, 4.0); out.back = { ...people.stats };
  const count = (a) => a.array.reduce((s, v) => s + v, 0);
  let nearHair = 0;
  assets.near.scene.traverse((o) => { if (o.isMesh && o.geometry.attributes.hairMask) nearHair = count(o.geometry.attributes.hairMask); });
  out.hairVertices = [nearHair, count(people.far.geometry.attributes.hairMask)];
  out.styles = new Set([...people.near.values()].map((f) => f.style)).size;
  // each person's own height (the figure's y axis), within 0.88-1.05
  const hs = [...people.near.values()].map((f) => { const e = f.root.matrix.elements; return Math.hypot(e[4], e[5], e[6]); });
  out.heights = [Math.min(...hs), Math.max(...hs), new Set(hs.map((h) => h.toFixed(3))).size];
  // the middle level is the far figure's body unbaked: the same triangles, the same bounds standing
  const mid = people.levels.middle, parts = [mid.shirt, mid.trousers, mid.citizen_detail.short];
  out.middleTris = parts.reduce((s, g) => s + g.index.count / 3, 0);
  const box = new THREE.Box3();
  for (const g of parts) { g.computeBoundingBox(); box.union(g.boundingBox); }
  people.far.geometry.computeBoundingBox();
  out.middleBoxGap = Math.max(box.min.distanceTo(people.far.geometry.boundingBox.min), box.max.distanceTo(people.far.geometry.boundingBox.max));
  // the mirror (src/mirror.js's camera: 30 deg, 150:190) at the camera's place looking along the row, the camera turned
  // away: the row every 2 m from x = 1; first without the mirror (only the camera's margin: x 1, 3, 5), then with it
  const mirror = new THREE.PerspectiveCamera(30, 150 / 190, 0.3, 300);
  mirror.position.set(0, 2.1, 0); mirror.rotation.set(0, -Math.PI / 2, 0);
  row(1, 2); cam.rotation.set(0, Math.PI / 2, 0); cam.position.set(0, 1.6, 0); cam.updateMatrixWorld();
  const sync = (m) => { game.clock += 0.5; people.sync(cam, { crowd, traffic: { slots } }, gameView, m); };
  sync(null); sync(null); out.noMirror = { ...people.stats };
  sync(mirror); sync(mirror); out.mirror = { ...people.stats };
  const ren2 = new THREE.WebGLRenderer(); ren2.setSize(150, 190);
  ren2.info.reset(); ren2.render(scene, mirror); out.mirrorCalls = ren2.info.render.calls;
  ren2.dispose();
  // Two levels per street rig, plus stroller and baby.
  const street = new THREE.Scene(), mint = new People(street, await loadPeople([lab, pack]));
  const draw = () => mint.sync(cam, { crowd, traffic: { slots } }, gameView);
  const pram = slots[3]; pram.walk = {};
  cam.rotation.set(0, -Math.PI / 2, 0);
  row(1, 0.5); draw();
  row(1, 0.5, 0.55); game.clock += 0.5; draw();
  const gl = new THREE.WebGLRenderer(); gl.setSize(320, 180);
  gl.render(street, cam);
  const mother = mint.near.get(pram), buggy = mint.group.getObjectByName('mint-stroller-street');
  const at = new THREE.Matrix4(), expected = new THREE.Matrix4();
  mother.batch.getMatrixAt(mother.index, expected);
  expected.multiply(new THREE.Matrix4().makeTranslation(0, 0, 0.865));
  buggy.getMatrixAt(0, at);
  const baby = mint.group.getObjectByName('mint-baby-street'), seat = new THREE.Matrix4();
  baby.getMatrixAt(0, seat);
  const rows = mint.mint.rigs.map((rig) => rig.map.image.data.slice());
  const outfits = () => [...mint.near.values()].map(({ batch, index }) => {
    const colour = (key) => new THREE.Color().fromBufferAttribute(batch.geometry.attributes[key], index).getHex();
    return [batch.name, colour('accent'), colour('legs'), colour('shoes')].join('/');
  });
  const looks = outfits();
  out.mint = { ...mint.stats, calls: gl.info.render.calls, tris: gl.info.render.triangles, push: mother.motion,
    babyFits: at.equals(seat),
    looks: new Set(looks).size, bodies: new Set(looks.map((s) => s.split('/')[0])).size,
    offset: Math.max(...at.elements.map((x, i) => Math.abs(x - expected.elements[i]))),
    walking: [...mint.near.values()].filter((f) => f.motion === 'Walk').length };
  draw();
  out.mint.stable = JSON.stringify(looks) === JSON.stringify(outfits());
  out.mint.paused = rows.every((a, i) => a.every((x, j) => x === mint.mint.rigs[i].map.image.data[j]));
  // Move only the camera. The two thresholds must use actual distance, not the
  // five-metre ranking bonus for a returning actor. Zoom in from the same spot.
  const shirtMap = mother.batch.material.map;
  out.mint.detailViews = [];
  const approach = (distance, zoom = 1) => {
    cam.position.x = 3.05 - distance;
    cam.zoom = zoom; cam.updateProjectionMatrix(); draw();
    const f = mint.near.get(pram);
    out.mint.detailViews.push([f.detail, !!shirtMap && f.batch.material.map === shirtMap]);
    return f.batch.geometry.index.count / 3;
  };
  out.mint.detailSteps = [approach(10.6), approach(14), approach(10.6), approach(8), approach(16), approach(16, 2)];
  out.mint.same = JSON.stringify(looks) === JSON.stringify(outfits()) &&
    rows.every((a, i) => a.every((x, j) => x === mint.mint.rigs[i].map.image.data[j]));
  cam.zoom = 1; cam.updateProjectionMatrix();
  cam.position.x = -100; cam.rotation.y = Math.PI / 2;
  mint.sync(cam, { crowd, traffic: { slots } }, gameView, mirror);
  out.mint.mirrorOnly = [mint.stats.detailed, mint.stats.simplified];
  cam.rotation.y = -Math.PI / 2;
  cam.position.x = -48; draw();
  out.mint.beyond = mint.stats.mint;
  // Only free footway slots can take the wheeled roles. A stop crowd at the same
  // indices must remain available to walk up the T3 steps.
  const rider = slots[11]; rider.walk = {};
  cam.position.x = 4; draw(); gl.render(street, cam);
  const wheel = () => mint.near.get(rider).batch;
  const wheelMap = wheel().material.map;
  const dist = () => wheel().geometry.attributes.travel.getX(mint.near.get(rider).index);
  const d0 = dist(), full = wheel().geometry.index.count;
  const radii = new Set(wheel().geometry.attributes._axle.array.filter((_, i) => i % 2 === 0));
  const separate = () => {
    const g = wheel().geometry, a = g.attributes._axle, ix = g.index.array;
    return ix.every((v, i) => a.getX(v) === a.getX(ix[i - i % 3]));
  };
  const hubs = separate();
  row(1, 0.5, 1.05); game.clock += 0.5; draw();
  const d1 = dist(); draw();
  out.mint.rolling = radii.size === 3 && radii.has(0) && Math.abs(d1 - d0 - 0.5) < 1e-5 && dist() === d1;
  cam.position.x = -8; draw();
  out.mint.wheelLOD = [full / 3, wheel().geometry.index.count / 3];
  out.mint.wheelTexture = !!wheelMap && wheel().material.map === wheelMap;
  out.mint.hubs = hubs && separate();
  cam.position.x = -100; draw();
  out.mint.wheelFar = wheel().geometry.index.count / 3;
  out.mint.wheelTexture &&= wheel().material.map === wheelMap;
  cam.position.x = 0;
  mint.sync(cam, null, { ...gameView, crowd });
  out.mint.atStop = [mint.stats.babies, mint.stats.strollers, mint.stats.chairs, mint.stats.mint];
  // A camera cut can miss the whole queue. An actor already inside the
  // hidden car must not also stand in their former crowd slot.
  const spot = mint.recs[0], inside = { ...spot, shown: false, m: spot.m.clone() };
  mint.sync(cam, null, { ...gameView, crowd }, null, { recs: [inside] });
  out.mint.claimed = mint.recs.length === 100 && !mint.near.has(spot.key) && mint.stats.mint === 99;
  // One build, one outfit and the same pose as a walker changes instance
  // slots and is seen only in the mirror. Include a row larger than the
  // original 64 slots with everyone using one street rig.
  const peopleByKey = slots.map((_, i) => ({ key: 'actor' + i, n: 37 }));
  slots.forEach((s, i) => { s.person = peopleByKey[i]; s.walk = {}; });
  row(1, 0.5); draw();
  const identity = () => {
    const f = mint.near.get('actor0'), a = f.batch.geometry.attributes;
    return [f.batch.name, ...['coat', 'legs', 'accent', 'shoes'].map((k) =>
      new THREE.Color().fromBufferAttribute(a[k], f.index).getHex())];
  };
  const before = identity();
  const last = mint.near.get('actor99');
  out.mint.capacity = [last.batch.count, last.batch.instanceMatrix.count,
    last.batch.geometry.attributes.poseRow.getX(last.index), mint.stats.strollers, mint.stats.chairs];
  gl.render(street, cam);
  slots[0].person = peopleByKey[99]; slots[99].person = peopleByKey[0];
  crowd.setColorAt(99, new THREE.Color(0x00ff00));
  cam.rotation.y = Math.PI / 2; cam.position.x = -20;
  mint.sync(cam, { crowd, traffic: { slots } }, gameView, mirror);
  const moved = mint.near.get('actor0');
  out.mint.continuity = JSON.stringify(before) === JSON.stringify(identity()) && moved.mint &&
    !moved.detail && !!moved.batch.material.map && mint.stats.mirror === 100 &&
    !mint.far?.count && mint.stats.figures === 0;
  gl.render(street, mirror);
  // A turn across ±pi, a second change during a fade and a repeat draw while
  // paused. Check the texture, not just the requested motion.
  const cast = mint.mint, colour = new THREE.Color(), r = { n: 0, m: new THREE.Matrix4(), shirt: colour,
    pax: { motion: 'Walk', phase: 0.3 } };
  // GLTFLoader can still return a mesh when its embedded image fails to decode.
  // Check real browser textures and sharing with both sets of fixed poses.
  const { MINT_FILES } = await import('/src/mintPeople.js');
  const maps = new Map(MINT_FILES.map((name, i) => [name, cast.bodies[i].material.map]));
  out.mint.packs = PEOPLE_FILES.length === 2 && [assets, missing, broken].every((a) =>
    !a.mint && a.near.animations.length && a.far.scene.children.length && a.seated.scene.children.length);
  out.mint.textures = [...maps.values()].every((tex) => tex?.image?.width > 0 && tex.image.height > 0) &&
    new Set(maps.values()).size === cast.rigs.length + 3 && ['man', 'woman'].every((name) =>
      ['seated', 'pole'].every((pose) => maps.get(name + '-' + pose + '.glb') === maps.get(name + '-street.glb')));
  let actor;
  function frame(t, yaw, motion) {
    cast.begin();
    r.m.makeRotationY(yaw);
    r.pax.motion = motion;
    actor = cast.add(r, t, colour, colour, true, actor);
    actor.batch.getMatrixAt(actor.index, at);
    return cast.rigs[actor.id].map.image.data.slice(0, 19 * 16);
  }
  const walking = frame(0, 3, 'Walk'), changing = frame(0.02, -3, 'Idle');
  const heading = Math.atan2(at.elements[8], at.elements[10]);
  const paused = frame(0.02, -3, 'Idle'), interrupted = frame(0.02, -3, 'Run');
  const gap = (a, b) => Math.max(...a.map((v, i) => Math.abs(v - b[i])));
  const running = frame(0.24, -3, 'Run');
  out.mint.blend = Math.abs(heading - 3.12) < 1e-5 && gap(walking, changing) > 0 &&
    gap(changing, paused) === 0 && gap(changing, interrupted) < 1e-5 && gap(interrupted, running) > 0.1;
  // Halfway down the thigh has rotated but the knee is still bent. A linear
  // pelvis drop used to put the ankle 8 cm below its standing height.
  const sk = cast.bodies[actor.id].skeleton, ankle = sk.bones.findIndex((b) => b.name === 'RAnkle');
  const rest = new THREE.Vector3().setFromMatrixPosition(sk.boneInverses[ankle].clone().invert());
  r.pax.fit = { scale: { x: 0.88 }, backwardOffsetMetres: 0.045, localSeatHeight: 0.42 };
  r.pax.blend = { from: 'Idle', to: 'Sit', weight: 0.5 };
  const half = new THREE.Matrix4().fromArray(frame(0.7, 0, 'Sit'), 16 * ankle);
  out.mint.seatDip = rest.y - rest.clone().applyMatrix4(half).applyMatrix4(at).y;
  r.pax.blend = null;
  r.n = 1;
  frame(1, 0, 'Walk');
  const child = actor.batch;
  cast.begin();
  actor = cast.add(r, 1, colour, colour, false, actor);
  actor.batch.getMatrixAt(actor.index, expected);
  out.mint.child = child.name === 'mint-boy-street' && child !== actor.batch &&
    child.geometry.attributes.position === actor.batch.geometry.attributes.position && at.equals(expected);
  // Exercise the same seat samples in both directions for every rig, including
  // the change between fixed and animated batches. Read back the GPU rows.
  const seen = new Set();
  out.mint.reverse = 0;
  for (r.n = 0; r.n < 128 && seen.size < cast.rigs.length; r.n++) {
    actor = null;
    r.pax.blend = null;
    frame(0, 0, 'Idle');
    if (seen.has(actor.id)) continue;
    seen.add(actor.id);
    const lower = (weight, up) => {
      r.pax.blend = up ? { from: 'Sit', to: 'Idle', weight: 1 - weight } : { from: 'Idle', to: 'Sit', weight };
      return frame(up ? 0.3 - weight * 0.1 : weight * 0.1, 0, up ? 'Idle' : 'Sit');
    };
    const down = Array.from({ length: 17 }, (_, i) => lower(i / 16, false));
    for (let i = 16; i >= 0; i--) {
      out.mint.reverse = Math.max(out.mint.reverse, gap(down[i], lower(i / 16, true)));
    }
    const rig = cast.rigs[actor.id];
    if (!rig.tip) continue;
    const sk = cast.bodies[actor.id].skeleton, joint = (name) => sk.bones.findIndex((b) => b.name === name);
    const cane = joint('Cane'), hand = joint('RHand'), elbow = joint('RElbow');
    const point = new THREE.Vector3(...rig.tip).applyMatrix4(sk.boneInverses[cane].clone().invert());
    // Skin transforms for the fist and forearm must agree even at full elbow
    // flexion. A planted tip alone didn't catch a sideways bend at the wrist.
    const aligned = (row) => gap(row.slice(16 * hand, 16 * hand + 12), row.slice(16 * elbow, 16 * elbow + 12));
    out.mint.wrist = Math.max(...down.map(aligned));
    const check = (t, motion, y) => {
      const row = frame(t, 0, motion);
      out.mint.wrist = Math.max(out.mint.wrist, aligned(row));
      const m = new THREE.Matrix4().fromArray(row, 16 * cane);
      return Math.abs(point.clone().applyMatrix4(m).applyMatrix4(at).y - y);
    };
    r.pax.floor = 0;
    r.pax.blend = { from: 'Idle', to: 'Sit', weight: 1 };
    out.mint.cane = [rig.pole[0] > 0, check(1, 'Sit', 0)];
    r.pax.blend = null;
    for (const dy of [0.105, -0.105]) {
      r.pax.legPose = { hipsHeight: 0.82, feet: [{ x: 0.16, y: 0.107 + dy }, { x: -0.16, y: 0.107 - dy }] };
      out.mint.cane.push(check(dy > 0 ? 2 : 3, dy > 0 ? 'TramStepUp' : 'TramStepDown', dy));
    }
    delete r.pax.legPose; delete r.pax.floor;
  }
  out.mint.tested = seen.size;
  gl.dispose();
  return out;
}"""

GAME = """async () => {
  window.headless = true;
  const { Autopilot } = await import('/src/autopilot.js');
  const g = window.game, traffic = window.traffic, view = window.run.trafficView, ap = new Autopilot(), dt = 1 / 30;
  const gv = window.run.gameView, people = window.people;
  // (drawn once a simulated second, as a page draws; with ?boxpeople nothing to draw)
  const draw = () => { gv.sync(); gv.syncCrowd(); if (people) people.sync(window.camera, view, gv, null, window.paxView.sync(g, window.tramModel, gv)); };
  g.audio.setMuted?.(true);
  // (#249: the run from the line's first stop has nobody aboard and nobody to alight there; those waiting for other lines are
  // only where other lines stop, by the platforms' lines)
  const start = { first: g.opts.startStop === 0, aboard: g.pax.aboard, alightFrac: g.stops[g.nextStop].alightFrac,
    lone: g.stops.filter((st, i) => g.data.stops[i].lines?.every((l) => g.segments.some((s) => s.line === l))).map((st) => st.ambient) };
  let k = 0;
  for (let t = 0; t < 90; t += dt) { ap.step(g, dt); g.update(dt, ap.input); traffic.update(dt); view.sync(window.camera); if (++k % 30 === 0) draw(); }
  // (the run's state: equal with and without the figures)
  const state = { s: +g.tram.s.toFixed(4), clock: +g.clock.toFixed(3), score: +g.score.toFixed(3), passengers: g.tram.passengers,
    stops: g.stops.map((st) => [st.waiting, st.alight, !!st.served]).join(';'),
    actors: g.pax.cars.map((c) => [...c.c.actors.values()].map((a) => `${a.id}@${a.x.toFixed(3)},${a.z.toFixed(3)}`).join('|')).join('/') };
  if (!people) return { state };
  draw();
  const walkers = (traffic.slots || []).filter(Boolean).length;
  let animated = 0;
  people.group.traverseVisible((o) => {
    if (o.isSkinnedMesh) animated++;
    if (o.name.startsWith('mint-') && !o.name.includes('stroller') && !o.name.includes('baby')) animated += o.count;
  });
  const stats = { ...people.stats };
  const streetCount = people.recs.filter((r) => !r.parent && r.view).length;
  // (then the tram shown and the camera 7 m beside the first car's middle door, looking at it: its passengers near)
  const model = window.tramModel, node = model.userData.cars[0].userData.rig.full, cam = window.camera, V = cam.position.constructor;
  model.visible = true; node.updateMatrixWorld(true);
  cam.position.copy(new V(-0.8, 1.7, 7).applyMatrix4(node.matrixWorld)); cam.lookAt(new V(-0.8, 1.3, 0).applyMatrix4(node.matrixWorld));
  const pax = window.paxView.sync(g, model, gv);
  people.sync(cam, view, gv, null, pax);
  // the passengers drawn: every one the core has (the counted ones on the steps and outside only), those on a car on it
  const drawable = g.pax.cars.reduce((n, c) => n + [...c.c.actors.values()].filter((a) => !(a.counted && a.aboard && !a.legPose)).length, 0);
  const unique = new Set(people.recs.map((r) => r.key)).size === people.recs.length;
  const cars = new Set(pax.cars), onCar = pax.recs.filter((r) => r.parent && r.view).length;
  let nearOnCar = 0, carDrawn = 0, mintSeats = 0;
  for (const f of people.near.values()) if (cars.has((f.batch || f.root).parent)) {
    nearOnCar++;
    // The additional bodies sit in the street batch. Check the pelvis drop in their
    // actual animation texture row as well as counting the two rigid seat exports.
    if (f.motion === 'Sit' && f.batch?.geometry.attributes.poseRow) {
      const rig = people.mint.rigs[f.id];
      const { data, width, height } = rig.map.image;
      const row = Math.floor(f.batch.geometry.attributes.poseRow.getX(f.index) * height);
      const drop = f.batch.name === 'mint-boy-street' ? 0.2 : 0.3;
      if (data[row * width * 4 + 13] < -drop) mintSeats++;
    }
  }
  for (const c of pax.cars) c.traverse((o) => {
    if (o.isSkinnedMesh) carDrawn++;
    if (o.name.startsWith('mint-')) carDrawn += o.count;
    if (o.name.startsWith('mint-') && o.name.endsWith('-seated')) mintSeats += o.count;
  });
  const rails = node.userData.grabPoles?.length;
  const farOnCar = pax.cars.reduce((n, c) => n + (c.userData.paxFar ? c.userData.paxFar.standing.count + c.userData.paxFar.seated.count : 0), 0);
  const seated = pax.recs.filter((r) => r.view && r.pax.seated).length;
  const farSeated = pax.cars.reduce((n, c) => n + (c.userData.paxFar?.seated.count ?? 0), 0);
  return { ...stats, walkers, animated, streetCount, stopCrowd: gv.crowd.count, hidden: [view.crowd.layers.mask, gv.crowd.layers.mask], state, start,
    unique, mintSeats, rails, paxRecs: pax.recs.length, drawable, onCar, nearOnCar, farOnCar, carDrawn, seated, farSeated, paxCars: pax.cars.length, cars: g.pax.cars.length };
}"""


# (#249) after GAME's drive, on to the next stop, the departure 12 s off: one walking in from the platform's front end, and one
# from its back end who runs (a walk would not make it), each one figure from the platform into the car (the same key, number and
# shirt in every drawn step, no step missing, no jump); then the departure time a second off: one 25 m from their door runs and
# is waited for (points), one 45 m off walks and is not, nor penalised
SCENE = """async () => {
  const { Autopilot } = await import('/src/autopilot.js');
  const g = window.game, traffic = window.traffic, view = window.run.trafficView, ap = new Autopilot(), dt = 1 / 30;
  const gv = window.run.gameView, people = window.people, model = window.tramModel, { placeConsist } = await import('/src/models.js');
  model.visible = true;
  const step = () => { ap.step(g, dt); g.update(dt, ap.input); traffic.update(dt); view.sync(window.camera); };
  // (the model where the tram is, as the page places it each frame, src/main.js placeTram: the passengers on its cars go with it)
  const place = () => placeConsist(model, g.tram.s, (q) => { const p = g.route.at(q); return [p.x, p.y, g.profile.height(q), g.route.rollAt(q)]; });
  const draw = () => { place(); gv.sync(); gv.syncCrowd(); people.sync(window.camera, view, gv, null, window.paxView.sync(g, model, gv)); };
  for (let t = 0; t < 900 && !(g.stops[g.nextStop].arrived && g.doorState === 'open'); t += dt) step();
  const st = g.stops[g.nextStop], [lo, hi] = g.platformEnds(st);
  st.nextCome = Infinity; // (the stream off: the test's only)
  st.sched = g.clock + 12;
  g._spawnWalker(st, 'front'); g._spawnWalker(st, 'back');
  const who = g.runners.slice(-2), out = { stop: st.name, ends: [lo, hi].map((x) => +x.toFixed(1)), tram: +g.tram.s.toFixed(1), who: [] };
  const start = who.map((r) => ({ s: +r.s.toFixed(1), car: r.car, door: r.door }));
  const tracks = who.map(() => []);
  const actorOf = (r) => { for (const c of g.pax.cars) for (const a of c.c.actors.values()) if (a.who === r) return a; return null; };
  const aboard = who.map(() => null);
  // (#249, 2026-11-29) every passenger drawn meanwhile: no jump between two drawn steps (onto the entry steps too), and those
  // outside the cars inside the stop's band (m right of the track, src/platformRules.js stop.band: its outer edge)
  const lat = (x, z) => { const q = g.route.nearest(x, -z); if (!q || q.d > 12) return null; const o = g.route.at(q.s); return o.hy * (x - o.x) - o.hx * (-z - o.y); };
  const paxSeen = new Map(), pax = { jump: 0, key: null, past: -Infinity, outside: 0 };
  const watch = () => {
    const now = new Set();
    for (const r of people.recs) {
      if (!r.pax) continue;
      const q = paxSeen.get(r.key);
      now.add(r.key);
      if (q) { const j = Math.hypot(r.x - q.x, r.y - q.y, r.z - q.z); if (j > pax.jump) { pax.jump = j; pax.key = String(r.key.look ?? r.key).slice(0, 24); } }
      paxSeen.set(r.key, { x: r.x, y: r.y, z: r.z });
      const l = r.parent ? null : lat(r.x, r.z);
      if (l !== null) { pax.past = Math.max(pax.past, l - st.band[1]); pax.outside++; }
    }
    for (const k of [...paxSeen.keys()]) if (!now.has(k)) paxSeen.delete(k); // (one who went out of sight, inside: a new look)
  };
  step(); draw(); st.sched = g.clock + 60; // (once they chose to walk or to run, the departure later: time for both to settle)
  for (let t = 0; t < 80 && aboard.some((x) => x === null || g.clock - x < 3); t += dt) {
    step(); draw(); watch();
    who.forEach((r, i) => {
      const rec = people.recs.find((x) => x.key === r), a = actorOf(r);
      if (a?.aboard && aboard[i] === null) aboard[i] = g.clock;
      tracks[i].push(rec ? { x: rec.x, y: rec.y, z: rec.z, n: rec.n, shirt: rec.shirt.getHex(), pax: !!rec.pax } : null);
    });
  }
  who.forEach((r, i) => {
    const tr = tracks[i], first = tr.findIndex(Boolean);
    let gaps = 0, jump = 0, box = false, pax = false;
    const looks = new Set();
    for (let k = first; k >= 0 && k < tr.length; k++) {
      const p = tr[k];
      if (!p) { gaps++; continue; }
      looks.add(`${p.n}/${p.shirt}`);
      if (p.pax) pax = true; else if (!pax) box = true;
      const q = tr[k - 1];
      if (q && k > first) jump = Math.max(jump, Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z));
    }
    out.who.push({ ...start[i], ran: r.ran, seen: first >= 0, gaps, looks: [...looks], jump: +jump.toFixed(3), boxThenPax: box && pax, aboard: aboard[i] !== null });
  });
  out.pax = { jump: +pax.jump.toFixed(3), key: pax.key, past: +pax.past.toFixed(2), outside: pax.outside, band: st.band.map((x) => +x.toFixed(2)), vienna: st.vienna };
  // the doors closed on four at them, opened and at once closed again, then opened: they wait at the doors, cost 15 each once,
  // and all get on (maintainer, #249); the tram held by the input of a standing step, the autopilot not asked meanwhile
  g.pax.board(4, st.i); st.waiting += 4;
  step();
  const hold = { ...ap.input }, pen0 = g.penalties.leftBehind || 0, out0 = g.pax.outside(st.i).length, w0 = st.waiting;
  const still = (secs) => { for (let t = 0; t < secs; t += dt) { g.update(dt, hold); traffic.update(dt); } };
  g.toggleDoors(); still(6);
  const closed = { outside: g.pax.outside(st.i).length, waiting: st.waiting, penalty: (g.penalties.leftBehind || 0) - pen0, doors: g.doorState };
  g.toggleDoors(); still(0.4); g.toggleDoors(); still(4);
  const again = (g.penalties.leftBehind || 0) - pen0;
  g.toggleDoors();
  for (let t = 0; t < 40 && st.waiting > 0; t += dt) still(dt);
  out.shut = { out0, w0, closed, again, after: st.waiting, aboard: g.pax.aboard };
  // (Dveře I, #249: only the first car's front door, by the driver; the driver gets out by it, as for a switch)
  // the doors shut, the switch iron (the front door opens and shuts by itself for it): the front door alone
  // opens by itself, the driver gets out once it is open, throws the switch and is back, and it shuts; six more queued at the shut
  // doors of both cars and the front door alone opened (U): they walk to it, each one figure, and get on there, as does one walking
  // in from the back end; nobody gets into the second car; the drawn doors: that one open, the others shut; then Dveře II (D): all
  const { poseT3 } = await import('/src/models.js');
  const rigs = () => model.userData.cars.map((c) => c.userData.rig.doorClips.map((a, i) => `${c.userData.rig.doorNames[i]}:${(a.time / a.getClip().duration).toFixed(2)}`).join(' '));
  const drawn = () => { poseT3(model, { doors: g.otherDoorsOpenness, front: g.frontDoorOpenness }); return rigs(); };
  const car1 = () => { const c = g.pax.cars[1]; let n = c.counted; for (const a of c.c.actors.values()) if (a.aboard) n++; return n; };
  st.sched = g.clock + 300; // (the tram not ready to leave meanwhile: nobody marked as waited for, src/game.js readyAt)
  g.toggleDoors(); still(3.5);
  const iron = {}, sw = { s: g.tram.s + 20, passed: false, pos: 'straight', divSide: 'left', test: true };
  g.switches.push(sw);
  g.crowbar(); iron.asked = { action: !!g.action, front: g.frontOnly, doors: g.doorState };
  still(2.5); iron.out = { action: !!g.action, doors: drawn() };
  for (let t = 0; t < 60 && g.action; t += dt) still(dt);
  iron.back = { action: !!g.action, pos: sw.pos, doors: g.doorState };
  still(3.5); iron.shut = { doors: g.doorState, drawn: drawn() };
  g.switches.pop();
  g.pax.board(6, st.i); st.waiting += 6;
  for (let t = 0; t < 2; t += dt) { g.update(dt, hold); traffic.update(dt); draw(); }
  const keys = g.pax.cars.flatMap((c, k) => c.c.outside((a) => a.tag === st.i).map((a) => ({ key: a.person?.key ?? a.who ?? a.id, car: k })));
  const tr2 = keys.map(() => []), in1 = car1();
  g.toggleFrontDoor();
  g._spawnWalker(st, 'back');
  const w = g.runners[g.runners.length - 1], only = { front: g.frontOnly, walker: [w.car, w.door] };
  let doors1 = null;
  for (let t = 0; t < 90 && (st.waiting > 0 || w.state !== 'aboard'); t += dt) {
    g.update(dt, hold); traffic.update(dt); draw();
    if (doors1 === null && t > 2.5) doors1 = drawn();
    keys.forEach(({ key }, i) => { const rec = people.recs.find((x) => x.key === key); tr2[i].push(rec ? { x: rec.x, y: rec.y, z: rec.z, n: rec.n, shirt: rec.shirt.getHex() } : null); });
  }
  only.left = st.waiting; only.walkerState = w.state; only.car1 = [in1, car1()]; only.doors = doors1;
  only.who = keys.map(({ car }, i) => {
    const tr = tr2[i], first = tr.findIndex(Boolean), looks = new Set();
    let gaps = 0, jump = 0;
    for (let k = first; k >= 0 && k < tr.length; k++) {
      const p = tr[k], q = tr[k - 1];
      if (!p) { gaps++; continue; }
      looks.add(`${p.n}/${p.shirt}`);
      if (q && k > first) jump = Math.max(jump, Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z));
    }
    return { car, seen: first >= 0, gaps, looks: looks.size, jump: +jump.toFixed(3) };
  });
  // (gaps: steps after the first drawn one without the figure, the last ones aboard out of view counted too: they are inside)
  g.toggleDoors(); still(2.5);
  only.all = { front: g.frontOnly, doors: drawn() };
  out.only = { iron, ...only };
  // the departure time a second off: one 25 m from their door, one 45 m
  g._spawnWalker(st, 'back'); g._spawnWalker(st, 'back');
  const [near, far] = g.runners.slice(-2);
  near.s = g.doorS(near.car, near.door) - 25; far.s = g.doorS(far.car, far.door) - 45;
  const pen = g.penalties.leftBehind || 0, waited = g.came.waited, score = g.score, sched = (st.sched = g.clock + 1);
  let closing = null;
  for (let t = 0; t < 60 && st.departClock === null; t += dt) { step(); if (closing === null && g.doorState !== 'open') closing = g.clock; }
  for (let t = 0; t < 8; t += dt) step(); // (on its way: those left behind are left; the stop's points given)
  out.dep = { closingAfter: closing === null ? null : +(closing - sched).toFixed(2), penalty: (g.penalties.leftBehind || 0) - pen,
    waited: g.came.waited - waited, waitedStop: st.waited ?? 0,
    near: { ran: near.ran, waitedFor: !!near.waitedFor, boarded: !!actorOf(near) },
    far: { ran: far.ran, waitedFor: !!far.waitedFor, boarded: !!actorOf(far), state: far.state } };
  // After the drive, put riders at every standing place and check the palm against the actual
  // hybrid poles. Use the same camera and actor limit the game uses, so only some are in reach.
  const T = await import('three'), node = model.userData.cars[0].userData.rig.full;
  g.pax.cars[0].c.preload(0, 81);
  place(); model.updateMatrixWorld(true);
  const car = (x, y, z) => new T.Vector3(x, y, z).applyMatrix4(node.matrixWorld);
  window.camera.position.copy(car(4, 2, 4));
  window.camera.lookAt(car(4, 2, 0));
  draw();
  out.grip = []; out.overhead = [];
  for (const f of people.near.values()) if (f.batch?.parent === node && ['Hold Pole', 'Hold Rail'].includes(f.motion)) {
    const m = new T.Matrix4();
    f.batch.getMatrixAt(f.index, m);
    if (f.motion === 'Hold Rail') {
      const hand = new T.Vector3(...people.mint.rigs[f.id].rail).applyMatrix4(m);
      out.overhead.push(Math.min(...node.userData.overheadBars.map((b) =>
        Math.hypot(Math.max(0, b.lo - hand.x, hand.x - b.hi), b.y - hand.y, b.z - hand.z))));
      continue;
    }
    const hand = new T.Vector3(...people.mint.rigs[f.id].pole).applyMatrix4(m);
    out.grip.push(Math.min(...node.userData.grabPoles.map((p) => Math.hypot(p.x - hand.x, p.z - hand.z))));
  }
  // Board through the measured middle steps, then leave the same seat. Compare
  // the boy's drawn root at both upright endpoints, not just the joint angles.
  const c = g.pax.cars[0].c;
  c.preload(3, 0); c.enqueue(1, null, 'Middle'); draw();
  const rider = [...c.actors.values()].find((a) => !a.aboard);
  window.paxView.seen.get(rider.id).n = 1;
  let approach, end, last, jump = 0, released = false;
  for (let i = 0; i < 600; i++) {
    c.update(dt); g.clock += dt;
    if (rider.stage === 'seated' && !released) {
      c.alight(1, { ids: new Set([rider.id]) }); released = true;
    }
    if (rider.stage === 'alighting') break;
    if (!['aligning with place', 'standing up'].includes(rider.stage)) continue;
    const pax = window.paxView.sync(g, model, gv);
    const rec = pax.recs.find((r) => r.key === rider.id);
    const pos = new T.Vector3().setFromMatrixPosition(rec.local);
    if (rider.stage === 'aligning with place') approach = pos;
    else {
      if (last) jump = Math.max(jump, pos.distanceTo(last));
      end = last = pos;
    }
  }
  out.rise = approach && end ? [approach.distanceTo(end), jump] : null;
  return out;
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def log_request(self, code="-", size="-"):
        if isinstance(code, int) and code >= 400:
            print(f"{self.server.phase}: HTTP {code} {getattr(self, 'path', '?')}", file=sys.stderr, flush=True)

    def handle(self):
        try:
            super().handle()
        except Exception as exc:
            print(f"{self.server.phase}: server {getattr(self, 'path', '?')}: {exc!r}", file=sys.stderr, flush=True)
            raise


def doors_open(cars, front_only):
    """The drawn doors ("Front:1.00 ..." a car, its clips' share of their way): all open, or the first car's front door alone."""
    for k, s in enumerate(cars or []):
        for part in s.split():
            name, v = part.split(":")
            if abs(float(v) - (1.0 if not front_only or (k == 0 and name == "Front") else 0.0)) > 0.02:
                return False
    return bool(cars)


def importmap():
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    return re.search(r'<script type="importmap">.*?</script>', html, re.S).group(0)


def check_packs():
    """Catch stale packed poses and stray kit files even when every requested model loads."""
    folder = os.path.join(ROOT, "assets", "people")
    with open(os.path.join(folder, "mint", "manifest.json"), encoding="utf-8") as f:
        assets = json.load(f)["assets"]
    with zipfile.ZipFile(os.path.join(folder, "mint", "mint.bin")) as pack:
        if sorted(pack.namelist()) != sorted(a["file"] for a in assets):
            sys.exit("Mint pack members differ from manifest.json")
        for a in assets:
            if hashlib.sha256(pack.read(a["file"])).hexdigest() != a["sha256"]:
                sys.exit(f"Mint pack: {a['file']} differs from manifest.json")
    with zipfile.ZipFile(os.path.join(folder, "fallback.bin")) as pack:
        if sorted(pack.namelist()) != ["person-far.glb", "person-near.glb", "person-seated-far.glb"] or pack.testzip():
            sys.exit("Expected the three lab GLBs in fallback.bin")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--line", default="17")
    ap.add_argument("--synthetic", action="store_true", help="part 1 only (no world data needed)")
    args = ap.parse_args()
    check_packs()
    faulthandler.dump_traceback_later(900, exit=True)  # the whole test: page.evaluate has no time limit
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    errors = []

    # A stuck evaluate() can end in faulthandler's hard exit. Flush the last
    # phase and any connection failures immediately, before that can happen.
    def phase(name):
        server.phase = name
        print(f"people: {name}", file=sys.stderr, flush=True)

    def page_error(error):
        errors.append(str(error))
        print(f"{server.phase}: page error: {error}", file=sys.stderr, flush=True)

    def request_failed(req):
        print(f"{server.phase}: {req.method} {req.url}: {req.failure}", file=sys.stderr, flush=True)

    phase("synthetic")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    data = os.path.exists(os.path.join(ROOT, "data", f"line{args.line}.json"))
    fails, r = [], {}
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page(viewport={"width": 960, "height": 540})
            page.on("pageerror", page_error)
            page.on("requestfailed", request_failed)
            page.on("console", lambda m: errors.append(m.text) if "Shader Error" in m.text else None)
            page.route(base + "/__people.html", lambda route: route.fulfill(
                content_type="text/html", body=f"<!doctype html><html><head>{importmap()}</head><body></body></html>"))
            page.goto(base + "/__people.html")
            r["synthetic"] = s = page.evaluate(SYNTHETIC)
            # Compare behavior alongside the mesh snapshots during the #1385
            # pilot. At 10.6 m the level depends on the direction of approach.
            detailed, simple, *steps = s["mint"]["detailSteps"]
            chair, reduced = s["mint"]["wheelLOD"]
            want = {
                "Mint street batches": (s["mint"]["mint"], s["mint"]["walking"]) == (100, 99) and s["mint"]["calls"] <= 30,
                "Mint reversible seats": s["mint"]["tested"] == 14 and s["mint"]["reverse"] < 1e-5,
                "Mint cane on floor and steps": s["mint"]["cane"][0] and max(s["mint"]["cane"][1:]) < 0.003,
                "Mint cane wrist follows the forearm": s["mint"]["wrist"] < 1e-5,
                "Mint short turn and interrupted blend": s["mint"]["blend"],
                "Mint ankle height halfway down": abs(s["mint"]["seatDip"]) < 0.01,
                "Mint boy keeps his height": s["mint"]["child"],
                "Mint mixed detail": 0 < s["mint"]["detailed"] < s["mint"]["simplified"] and 0 < s["mint"]["tris"] < 330000,
                "Mint hand and face detail, hysteresis, zoom": s["mint"]["detailSteps"] == [5800, 2200, 2200, 5800, 2200, 5800],
                "Mint keeps the texture through hysteresis and zoom":
                    s["mint"]["detailViews"] == [[detail, True] for detail in (True, False, False, True, False, True)],
                "Mint reduces geometry and restores it on approach and zoom":
                    0 < simple < detailed and steps == [simple, detailed, simple, detailed],
                "Mint stable pose and clothes": s["mint"]["same"],
                "Two packs, lab survives missing or corrupt Mint": s["mint"]["packs"],
                "Mint textures decoded and shared": s["mint"]["textures"],
                "Mint mirror only": s["mint"]["mirrorOnly"][0] == 0 < s["mint"]["mirrorOnly"][1],
                "Mint outfits": s["mint"]["bodies"] == 14 and s["mint"]["looks"] >= 40 and s["mint"]["stable"],
                "Mint stroller": s["mint"]["push"] == "Push" and s["mint"]["strollers"] == 1 and s["mint"]["offset"] < 1e-5,
                "Mint baby follows seat": s["mint"]["babies"] == 1 and s["mint"]["babyFits"],
                "Mint wheelchair rolls and pauses": s["mint"]["rolling"] and s["mint"]["wheelLOD"] == [6507, 1811],
                "Mint wheels independent of forks": s["mint"]["hubs"],
                "Mint distant wheelchair": s["mint"]["wheelFar"] == 1811,
                "Mint wheelchair retains reduced textured geometry at distance":
                    s["mint"]["wheelTexture"] and 0 < s["mint"]["wheelFar"] == reduced < chair,
                "Mint step boarding only on foot": s["mint"]["atStop"] == [0, 0, 0, 100],
                "Mint pause and LOD": s["mint"]["paused"] and s["mint"]["beyond"] == 100,
                "A hidden passenger no longer stands on the platform": s["mint"]["claimed"],
                "Mint actor keeps body and clothing across slots and mirror": s["mint"]["continuity"],
                "Mint rows grow for a crowded platform": s["mint"]["capacity"][0] >= 80 and s["mint"]["capacity"][1] >= 100
                    and 0 < s["mint"]["capacity"][2] < 1 and s["mint"]["capacity"][3:] == [0, 0],
                "17 bones": s["bones"] == 17,
                "the 8 clips": s["clips"] == sorted(["Walk", "Idle", "Run", "StairUp", "StairDown", "TramStepUp", "TramStepDown", "Sit"]),
                "4228 / 840 triangles": (s["tris"], s["farTris"]) == (4228, 840),
                "40 near within 80 m, 60 far": (s["at0"]["near"], s["at0"]["far"]) == (40, 60),
                "of them 20 full within 40 m, 20 middle": (s["at0"]["full"], s["at0"]["middle"]) == (20, 20),
                "full kept up to 46 m": (s["back6"]["full"], s["back10"]["full"]) == (20, 18),
                "the middle level: the far figure's 840 triangles": s["middleTris"] == 840,
                "the middle level: the far figure's bounds (2 mm)": s["middleBoxGap"] < 0.002,
                "hair styles vary": s["styles"] >= 4,
                "heights 0.88-1.05, varied": s["heights"][0] >= 0.879 and s["heights"][1] <= 1.051 and s["heights"][2] >= 20,
                "the box crowd hidden (layer 1)": s["at0"]["hidden"] == 2,
                "kept near up to 88 m": s["back6"]["near"] == 40,
                "far beyond 88 m": s["back10"]["near"] == 39,
                "near again within 80 m": s["again"]["near"] == 40,
                "walking at 1.2 m/s": s["walk"] == {"Walk": 40},
                "running at 3 m/s": s["run"] == {"Run": 40},
                "the crowd's shirt colour": s["shirt"],
                "at most 64 near": (s["cap"]["near"], s["cap"]["far"]) == (64, 36),
                "the hair regions (86 near, 20 far vertices)": s["hairVertices"] == [86, 20],
                "hair colours vary": s["hairColours"] >= 4,
                "one draw call a figure (64 near + the far batch: 65)": s["capCalls"] == 65,
                # (the figure's sphere, 1.45 m, and the 4 m kept: those within 5.45 m behind the camera stay, 9 of the row)
                "none animated out of view (beyond the 5.45 m margin)": (s["away"]["near"], s["away"]["far"]) == (9, 91),
                "animated again in view": s["back"]["near"] == 64,
                "turned away, no mirror: the camera's margin only (3)": (s["noMirror"]["near"], s["noMirror"]["mirror"]) == (3, 0),
                "the mirror: those within 50 m of it animated (3 + 22), the simplified figure":
                    (s["mirror"]["near"], s["mirror"]["mirror"]) == (25, 22) and s["mirror"]["full"] <= 3,
                "the mirror's picture: one draw call a figure (25 + the far batch)": s["mirrorCalls"] == 26,
            }
            fails += [f"synthetic: {k}" for k, ok in want.items() if not ok]
            if data and not args.synthetic:
                requests = []
                page.on("request", lambda req: requests.append(req.url) if "/assets/people/" in req.url else None)
                for mode in ("", "&boxpeople"):
                    requests.clear()
                    # (one seed for both, so the two drives are the same run)
                    route = f"?line={args.line}&seed=7{mode}"
                    phase(f"{route} menu")
                    page.goto(f"{base}/{route}", timeout=300000)
                    page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=300000)
                    phase(f"{route} start")
                    expected = [] if mode else [base + "/assets/people/fallback.bin", base + "/assets/people/mint/mint.bin"]
                    if sorted(requests) != expected:
                        fails.append(f"people requests {mode}: {requests}")
                    # (the page steps no game of its own: both drives are the test's steps only)
                    page.evaluate("document.getElementById('optAuto').checked = false; window.headless = true")
                    if mode:
                        r["boxpeople"] = b = page.evaluate("({ people: window.people })")
                        if b["people"] is not None:
                            fails.append("?boxpeople: the figures loaded anyway")
                        page.click("#btnStart")
                        page.wait_for_function("() => window.game && window.traffic && window.camera", timeout=60000)
                        phase(f"{route} drive")
                        box = page.evaluate(GAME)["state"]
                        if box != r["game"]["state"]:
                            diff = [k for k in box if box[k] != r["game"]["state"].get(k)]
                            fails.append(f"game: the run differs with the figures and without them ({diff})")
                        continue
                    page.click("#btnStart")
                    page.wait_for_function("() => window.game && window.traffic && window.camera", timeout=60000)
                    phase(f"{route} drive")
                    r["game"] = gm = page.evaluate(GAME)
                    want = {
                        "One record per passenger after switching from cab to exterior": gm["unique"],
                        "Mint riders on the hybrid's seats, six grab poles":
                            gm["mintSeats"] == gm["seated"] > 0 and gm.get("rails") == 6,
                        f"passengers: {gm['paxRecs']} drawn of {gm['drawable']}": gm["paxRecs"] >= gm["drawable"] > 0,
                        f"passengers: our {gm['paxCars']} cars": gm["paxCars"] == gm["cars"] > 0,
                        f"passengers on a car: {gm['nearOnCar']} animated + {gm['farOnCar']} distant of {gm['onCar']}":
                            gm["nearOnCar"] > 0 and gm["nearOnCar"] + gm["farOnCar"] == gm["onCar"] and gm["carDrawn"] == gm["nearOnCar"],
                        f"passengers seated: {gm['seated']}, of them distant on the seated figure {gm['farSeated']}": gm["seated"] > 0 and gm["farSeated"] <= gm["seated"],
                        f"from the line's first stop: {gm['start']['aboard']} aboard at the start, alighting share {gm['start']['alightFrac']}":
                            gm["start"]["first"] and gm["start"]["aboard"] == 0 and gm["start"]["alightFrac"] == 0,
                        f"waiting for other lines at the {len(gm['start']['lone'])} stops of our line only: {gm['start']['lone']}":
                            len(gm["start"]["lone"]) > 0 and not any(gm["start"]["lone"]),
                    }
                    fails += [f"game: {k}" for k, ok in want.items() if not ok]
                    # (#249: those walking in and the runner, one figure each into the car; the late one not waited for)
                    phase(f"{route} boarding")
                    r["scene"] = sc = page.evaluate(SCENE)
                    if not sc["rise"] or sc["rise"][0] > 0.001 or not 0 < sc["rise"][1] < 0.06:
                        fails.append(f"Mint rise endpoint and largest step in metres {sc['rise']}")
                    if not sc["grip"] or max(sc["grip"]) > 0.001:
                        fails.append(f"Mint hand anchor distances to the hybrid poles: {sc['grip']}")
                    if not sc["overhead"] or max(sc["overhead"]) > 0.001:
                        fails.append(f"Mint hand anchor distances to the overhead bars: {sc['overhead']}")
                    lo, hi = sc["ends"]
                    for i, w in enumerate(sc["who"]):
                        name = f"{'runner' if w['ran'] else 'walker'} {i + 1} at {sc['stop']}"
                        want = {
                            f"{name}: boarded": w["aboard"],
                            f"{name}: one figure, no drawn step without it ({w['gaps']})": w["seen"] and w["gaps"] == 0,
                            f"{name}: one look, number and shirt ({w['looks']})": len(w["looks"]) == 1,
                            f"{name}: from their own figure on into the core's boarder": w["boxThenPax"],
                            f"{name}: no jump between drawn steps ({w['jump']} m)": w["jump"] < 0.6,
                        }
                        want[f"{name}: in from a platform end ({w['s']}; ends {lo}, {hi})"] = min(abs(w["s"] - (lo - 1)), abs(w["s"] - (hi + 1))) < 0.15
                        # (the departure 12 s off: from the front end a walk; from the back end, 30-40 m, a run)
                        want[f"{name}: {'ran' if w['ran'] else 'walked'} from the {'back' if i else 'front'} end"] = w["ran"] == (i == 1)
                        fails += [f"scene: {k}" for k, ok in want.items() if not ok]
                    px = sc["pax"]
                    want = {
                        f"the passengers drawn at {sc['stop']}: no jump between drawn steps ({px['jump']} m, {px['key']})": px["jump"] < 0.6,
                        f"those outside the cars inside the stop's band {px['band']} ({px['past']} m past its outer edge at most, "
                        f"{px['outside']} looks)": px["outside"] > 0 and px["past"] <= 0,
                    }
                    fails += [f"scene: {k}" for k, ok in want.items() if not ok]
                    sh = sc["shut"]
                    want = {
                        f"the doors closed on {sh['out0']} at them: they wait there ({sh['closed']})":
                            sh["out0"] > 0 and sh["closed"]["outside"] == sh["out0"] and sh["closed"]["waiting"] == sh["w0"] and sh["closed"]["doors"] == "closed",
                        f"15 points each, once a person ({sh['closed']['penalty']}, after closing again {sh['again']})":
                            sh["closed"]["penalty"] == 15 * sh["out0"] == sh["again"],
                        f"opened again, all of them got on (still waiting {sh['after']})": sh["after"] == 0,
                    }
                    fails += [f"scene: {k}" for k, ok in want.items() if not ok]
                    on, ir = sc["only"], sc["only"]["iron"]
                    on2 = [x for x in on["who"] if x["car"] == 1]
                    want = {
                        f"the switch iron with the doors shut: the front door alone opens by itself, the driver waits for it ({ir['asked']})":
                            not ir["asked"]["action"] and ir["asked"]["front"] and ir["asked"]["doors"] == "opening",
                        f"the switch iron: out once it is open, the doors drawn {ir['out']['doors']}": ir["out"]["action"] and doors_open(ir["out"]["doors"], front_only=True),
                        f"the switch iron: back, the switch thrown, the front door shutting and shut ({ir['back']}, {ir['shut']})":
                            not ir["back"]["action"] and ir["back"]["pos"] == "diverging" and ir["back"]["doors"] == "closing"
                            and ir["shut"]["doors"] == "closed" and all(float(v.split(":")[1]) == 0 for c in ir["shut"]["drawn"] for v in c.split()),
                        f"Doors I drawn while they board: the first car's front door alone open ({on['doors']})": doors_open(on["doors"], front_only=True),
                        f"Doors I: those at the shut doors and one walking in get on through it ({on['left']} left; the walker by "
                        f"{on['walker']}, {on['walkerState']})": on["front"] and on["left"] == 0 and on["walkerState"] == "aboard" and on["walker"] == [0, "Front"],
                        f"Doors I: nobody into the second car ({on['car1']})": on["car1"][0] == on["car1"][1],
                        f"Doors I: the {len(on['who'])} at the shut doors ({len(on2)} at the second car's) each one figure on into the first car ({on['who']})":
                            len(on["who"]) == 6 and on2 and all(x["seen"] and x["gaps"] == 0 and x["looks"] == 1 and x["jump"] < 0.6 for x in on["who"]),
                        f"Doors II after it: all open ({on['all']})": not on["all"]["front"] and doors_open(on["all"]["doors"], front_only=False),
                    }
                    fails += [f"scene: {k}" for k, ok in want.items() if not ok]
                    dep = sc["dep"]
                    want = {
                        f"the departure time come, the doors wait for the one running 25 m off ({dep['closingAfter']} s)":
                            dep["closingAfter"] is not None and 3 < dep["closingAfter"] < 12,
                        f"the one 25 m off ran, was waited for and got on ({dep['near']}), the stop's points for one ({dep['waitedStop']})":
                            dep["near"]["ran"] and dep["near"]["waitedFor"] and dep["near"]["boarded"] and dep["waited"] == 1 == dep["waitedStop"],
                        f"the one 45 m off not waited for, left ({dep['far']})": not dep["far"]["waitedFor"] and not dep["far"]["boarded"] and dep["far"]["state"] == "left",
                        f"no penalty for those left ({dep['penalty']})": dep["penalty"] == 0,
                    }
                    fails += [f"scene: {k}" for k, ok in want.items() if not ok]
                    if gm["people"] < gm["walkers"] or gm["walkers"] == 0:
                        fails.append(f"game: {gm['walkers']} walkers, {gm['people']} drawn as figures")
                    if gm["near"] == 0 or gm["near"] != gm["mint"] or gm["far"] != 0:
                        fails.append(f"game: {gm['near']} near figures")
                    if gm["animated"] != gm["streetCount"]:
                        fails.append(f"game: {gm['animated']} animated or instanced figures shown for {gm['streetCount']} street figures (one each)")
                    if gm["hidden"] != [2, 2]:
                        fails.append(f"game: the box crowds' layers {gm['hidden']}, should be the hidden one (2)")
            elif not args.synthetic:
                print(f"(part 2 skipped: no data/line{args.line}.json; python -I tools/snapshot.py data-fetch)")
            if errors:
                fails.append(f"page errors: {errors[:3]}")
            browser.close()
    finally:
        server.shutdown()
        faulthandler.cancel_dump_traceback_later()
    print(json.dumps(r))
    if fails:
        sys.exit("; ".join(fails))
    print("pedestrian figures: load, near/far by distance (64, 80 / 88 m) and view, Mint batches and lab fallback, walk and run by "
          "speed, box figures hidden: pass")


if __name__ == "__main__":
    main()
