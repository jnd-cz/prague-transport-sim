// SPDX-License-Identifier: AGPL-3.0-or-later
// Mint street rigs and rigid transit poses (#1342). One batch per body, pose and frame (the street or
// a car). The animation texture has one row of 15 joint matrices per instance. Sampling the loops once
// keeps mixers out of the frame loop and leaves room for the core's individual foot targets on stairs.
import * as THREE from 'three';

const FILES = ['woman-street', 'man-street', 'woman-seated', 'man-seated', 'woman-pole', 'man-pole', 'stroller-street'];
export const MINT_FILES = FILES.map((f) => 'assets/people/mint/' + f + '.glb');
const FORWARD = new THREE.Matrix4().makeRotationY(Math.PI / 2); // +Z to the saloon's +X
const BAR = new THREE.Matrix4().makeTranslation(0, 0, 0.865);
const tmp = new THREE.Matrix4();
const HATS = [0x202c40, 0x54352e, 0x32463b, 0x713439, 0x29272b, 0x67636a].map((c) => new THREE.Color(c));
const HAIR = [0x43251b, 0x261815, 0x704128, 0x846045, 0x37302d, 0x5c3022].map((c) => new THREE.Color(c));

function rigOf(gltf, body, max) {
  const root = gltf.scene, sk = body.skeleton, bone = (name) => root.getObjectByName(name);
  const hips = bone('Pelvis'), rest = hips.position.clone();
  const legs = ['L', 'R'].map((side) => {
    const hip = bone(side + 'Hip'), knee = bone(side + 'Knee'), ankle = bone(side + 'Ankle');
    const a = knee.position, b = ankle.position;
    return { hip, knee, ankle, A: Math.hypot(a.y, a.z), B: Math.hypot(b.y, b.z),
      u0: Math.atan2(a.z, -a.y), v0: Math.atan2(b.z, -b.y), sole: rest.y + hip.position.y + a.y + b.y };
  });
  const mixer = new THREE.AnimationMixer(root), clips = {};
  const sample = () => { root.updateMatrixWorld(true); sk.update(); return sk.boneMatrices; };
  for (const [name, frames] of [['Idle', 12], ['Walk', 32], ['Run', 32], ['Push', 32], ['Sit', 1]]) {
    const clip = gltf.animations.find((c) => c.name === (name === 'Run' ? 'Walk' : name)), action = mixer.clipAction(clip).play();
    const rows = clips[name] = [];
    for (let i = 0; i < frames; i++) {
      mixer.setTime(clip.duration * i / frames);
      // Mint supplies a walk. Extend its stride and flex the elbows for the game's hurried runners.
      if (name === 'Run') {
        for (const side of ['L', 'R']) {
          const hip = bone(side + 'Hip');
          hip.rotation.x *= 1.45;
          bone(side + 'Arm').rotation.x *= 1.6;
          bone(side + 'Elbow').rotation.x -= 0.8;
        }
      }
      rows.push(sample().slice());
    }
    action.stop();
  }
  // Blend rotations before skinning. Interpolating directly between standing and seated matrices
  // would shorten a thigh by nearly a third halfway through sitting down.
  const idle = mixer.clipAction(gltf.animations.find((c) => c.name === 'Idle')).play();
  const sit = mixer.clipAction(gltf.animations.find((c) => c.name === 'Sit')).play();
  clips.lower = [];
  for (let i = 0; i <= 16; i++) {
    idle.setEffectiveWeight(1 - i / 16);
    sit.setEffectiveWeight(i / 16);
    mixer.update(0);
    clips.lower.push(sample().slice());
  }
  mixer.stopAllAction();
  mixer.uncacheRoot(root);
  // Feet come in the lab figure's frame (ankles 107 mm above their treads). Solve in Mint's YZ plane
  // with each rig's own shin, thigh and rest angles. Lower the pelvis until both feet can reach.
  function stairs(pose) {
    hips.position.copy(rest);
    hips.position.y = Math.min(rest.y, pose.hipsHeight);
    for (const [i, l] of legs.entries()) {
      const { x, y } = pose.feet[i];
      const reach = Math.sqrt(Math.max(0, (l.A + l.B) ** 2 - x * x));
      hips.position.y = Math.min(hips.position.y, y - 0.107 + l.sole - l.hip.position.y + reach);
    }
    legs.forEach(({ hip, knee, ankle, A, B, u0, v0, sole }, i) => {
      const { x, y } = pose.feet[i], down = hips.position.y + hip.position.y - (y - 0.107 + sole);
      const k = -Math.acos(THREE.MathUtils.clamp((x * x + down * down - A * A - B * B) / (2 * A * B), -1, 1));
      const u = Math.atan2(x, down) - Math.atan2(B * Math.sin(k), A + B * Math.cos(k));
      hip.rotation.set(u0 - u, 0, 0);
      knee.rotation.set(v0 - u0 - k, 0, 0);
      ankle.rotation.set(u + k - v0, 0, 0);
    });
    return sample();
  }
  const stride = sk.bones.length * 16;
  const data = new Float32Array(stride * max);
  const map = new THREE.DataTexture(data, stride / 4, max, THREE.RGBAFormat, THREE.FloatType);
  return { map, row: 0, write(motion, phase, p) {
    const row = this.row++, offset = stride * row;
    if (p?.legPose) data.set(stairs(p.legPose), offset);
    else {
      const frames = p?.blend ? clips.lower : clips[motion] || clips.Idle;
      const t = p?.blend ? sitWeight(p) * (frames.length - 1) : (phase - Math.floor(phase)) * frames.length;
      const i = Math.floor(t), w = t - i, a = frames[i], b = frames[(i + 1) % frames.length];
      for (let j = 0; j < stride; j++) data[offset + j] = a[j] + w * (b[j] - a[j]);
    }
    return (row + 0.5) / max;
  } };
}

const skin = `
attribute vec4 skinIndex;
attribute vec4 skinWeight;
attribute float poseRow;
uniform highp sampler2D poses;
uniform float column;
mat4 joint(float j) {
  vec2 uv = vec2((4.0 * j + 0.5) * column, poseRow);
  vec2 dx = vec2(column, 0.);
  return mat4(texture2D(poses, uv), texture2D(poses, uv + dx),
              texture2D(poses, uv + 2. * dx), texture2D(poses, uv + 3. * dx));
}`;

// Keep the cloth weave, seams and shading. The colour key is different for the gold knit and red
// jacket. Work in linear light after map_fragment and leave the rest of the atlas alone.
function clothes(body, woman, rig) {
  const mat = body.material;
  mat.onBeforeCompile = (sh) => {
    const varyings = 'varying vec3 vCoat; varying vec3 vAccent; varying float vHeight;\n';
    sh.vertexShader = varyings + 'attribute vec3 coat; attribute vec3 accent;\n' + sh.vertexShader
      .replace('#include <color_vertex>', '#include <color_vertex>\n vCoat = coat; vAccent = accent; vHeight = position.y;');
    if (rig) {
      sh.uniforms.poses = { value: rig.map };
      sh.uniforms.column = { value: 1 / rig.map.image.width };
      sh.vertexShader = skin + '\n' + sh.vertexShader
        .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
          mat4 pose = joint(skinIndex.x) * skinWeight.x + joint(skinIndex.y) * skinWeight.y
                    + joint(skinIndex.z) * skinWeight.z + joint(skinIndex.w) * skinWeight.w;
          objectNormal = mat3(pose) * objectNormal;`)
        .replace('#include <begin_vertex>', 'vec3 transformed = (pose * vec4(position, 1.)).xyz;');
    }
    sh.fragmentShader = varyings + sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
      vec3 c = diffuseColor.rgb;
      float cloth = ${woman ? 'smoothstep(0.10, 0.27, c.g - c.b) * smoothstep(0.03, 0.12, c.r - c.g)'
        : 'smoothstep(0.16, 0.36, c.r - 3.0 * max(c.g, c.b))'};
      diffuseColor.rgb = mix(c, vCoat * c.r * 1.65, cloth);
      // Hair is the dark brown region above the shoulders. The cap is navy, like the trousers.
      float detail = ${woman ? 'smoothstep(0.005, 0.021, c.r - c.b) * (1. - smoothstep(0.08, 0.16, c.r))'
        : 'smoothstep(0.005, 0.023, c.b - c.r)'};
      diffuseColor.rgb = mix(diffuseColor.rgb, vAccent * ${woman ? 'c.r * 20.' : 'c.b * 23.'},
                             detail * smoothstep(0.92, 1.08, vHeight));`);
  };
  mat.customProgramCacheKey = () => 'mint-' + woman + '-' + !!rig;
}

function sitWeight(p) {
  return p?.blend ? (p.blend.to === 'Sit' ? p.blend.weight : 1 - p.blend.weight) : p?.seated ? 1 : 0;
}

// Only hold a real rail. Turn towards it and allow at most 8.5 cm of radial adjustment within the
// assigned place. The right palm is at (-.257, .409) in the model's XZ plane.
function grip(m, poles) {
  if (!poles?.length) return false;
  const e = m.elements, sx = Math.hypot(e[0], e[2]), sz = Math.hypot(e[8], e[10]);
  const x = -0.257 * sx, z = 0.409 * sz, reach = Math.hypot(x, z);
  let best = 0.085, angle, dx, dz;
  for (const pole of poles) {
    const a = pole.x - e[12], b = pole.z - e[14], d = Math.hypot(a, b), error = Math.abs(d - reach);
    if (error >= best) continue;
    angle = Math.atan2(a, b) - Math.atan2(x, z);
    dx = a * (1 - reach / d); dz = b * (1 - reach / d); best = error;
  }
  if (angle === undefined) return false;
  const px = e[12] + dx, py = e[13], pz = e[14] + dz, sy = e[5];
  m.makeRotationY(angle).scale({ x: sx, y: sy, z: sz }).setPosition(px, py, pz);
  return true;
}

export class MintPeople {
  constructor(group, gltfs, max) {
    this.group = group;
    this.max = max;
    this.batches = new Map();
    this.rigs = [];
    this.bodies = gltfs.map((g, i) => {
      const body = g.scene.getObjectByProperty('isMesh', true);
      if (i < 2) this.rigs.push(rigOf(g, body, max));
      if (i < 6) {
        // The rigid exports embed the same atlas. Only upload one per character.
        if (i >= 2) body.material.map = gltfs[i % 2].scene.getObjectByProperty('isMesh', true).material.map;
        clothes(body, i % 2 === 0, this.rigs[i]);
      }
      return body;
    });
  }

  begin() {
    for (const rig of this.rigs) rig.row = 0;
    for (const list of this.batches.values()) for (const b of list.values()) b.count = 0;
  }

  batch(parent, id) {
    let list = this.batches.get(parent);
    if (!list) this.batches.set(parent, list = new Map());
    if (list.has(id)) return list.get(id);
    const src = this.bodies[id], geo = new THREE.BufferGeometry();
    geo.setIndex(src.geometry.index);
    Object.assign(geo.attributes, src.geometry.attributes);
    const attr = (name, size) => geo.setAttribute(name,
      new THREE.InstancedBufferAttribute(new Float32Array(this.max * size), size).setUsage(THREE.DynamicDrawUsage));
    if (id < 6) { attr('coat', 3); attr('accent', 3); }
    if (id < 2) attr('poseRow', 1);
    const b = new THREE.InstancedMesh(geo, src.material, this.max);
    b.name = 'mint-' + FILES[id];
    b.count = 0;
    // Keep room for the swing of the limbs. People.sync keeps actors several metres outside the
    // picture for LOD stability, but a whole batch outside the actual view can skip the draw.
    if (id < 2) geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0.9, 0), 1.25);
    b.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    parent.add(b);
    list.set(id, b);
    return b;
  }

  add(r, t) {
    const p = r.pax, parent = r.parent || this.group;
    // Mix high and low bits. The shirt palette and paired seats both repeat on even indices.
    const hash = Math.imul(r.n ^ (r.n >>> 16), 0x85ebca6b) >>> 0;
    const push = r.stroller, id = push ? 0 : hash >>> 31;
    if (r.parent) tmp.multiplyMatrices(r.local, FORWARD);
    else tmp.copy(r.m);
    const sit = sitWeight(p);
    if (sit) {
      // The core positions the lab figure's seat reference. Align Mint's cushion to the same anchor.
      const e = tmp.elements, offset = sit * (p.fit.backwardOffsetMetres / p.fit.scale.x - 0.09);
      e[12] += offset * e[8]; e[14] += offset * e[10];
      // The baked meshes touch a flat cushion at 419 / 427 mm, below the kit's nominal 450 mm.
      // On the hybrid the cushion is 415 mm above the floor. Keep the shoes on the floor.
      e[13] += sit * (p.fit.localSeatHeight - 0.42 * e[5]);
    }
    const pole = p?.standing && grip(tmp, parent.userData.grabPoles);
    const kind = p?.seated ? id + 2 : pole ? id + 4 : id;
    const b = this.batch(parent, kind), i = b.count++, attrs = b.geometry.attributes;
    b.setMatrixAt(i, tmp);
    attrs.coat.setXYZ(i, r.shirt.r, r.shirt.g, r.shirt.b);
    const palette = id ? HATS : HAIR, accent = palette[(hash >>> 8) % palette.length];
    attrs.accent.setXYZ(i, accent.r, accent.g, accent.b);
    const motion = push ? 'Push' : pole ? 'Hold Pole' : p?.motion || (r.s.speed > 2.4 ? 'Run' : r.s.speed > 0.25 ? 'Walk' : 'Idle');
    if (kind < 2) {
      const phase = motion === 'Idle' ? t / 3.5 + (r.n % 97) / 97
        : p ? p.phase : r.s.dist / ((push ? 1.06 : motion === 'Run' ? 2.15 : 16 / 15) * r.w);
      attrs.poseRow.setX(i, this.rigs[id].write(motion, phase, p));
    }
    if (push) {
      const stroller = this.batch(parent, 6);
      stroller.setMatrixAt(stroller.count++, tmp.multiply(BAR));
    }
    return { mint: true, level: 'full', motion, batch: b, index: i };
  }

  finish(stats) {
    for (const rig of this.rigs) if (rig.row) rig.map.needsUpdate = true;
    let mint = 0, batches = 0, seated = 0, poles = 0, strollers = 0;
    for (const list of this.batches.values()) for (const [id, b] of list) {
      b.visible = b.count > 0;
      if (!b.visible) continue;
      batches++;
      if (id < 6) mint += b.count;
      if (id === 6) strollers += b.count;
      else if (id >= 4) poles += b.count;
      else if (id >= 2) seated += b.count;
      b.instanceMatrix.needsUpdate = true;
      b.computeBoundingSphere();
      const a = b.geometry.attributes;
      if (a.coat) a.coat.needsUpdate = a.accent.needsUpdate = true;
      if (a.poseRow) a.poseRow.needsUpdate = true;
    }
    Object.assign(stats, { mint, batches, seated, poles, strollers });
  }

  detach(model) {
    model.traverse((node) => {
      const list = this.batches.get(node);
      if (!list) return;
      for (const b of list.values()) {
        node.remove(b);
        b.dispose();
        b.geometry.dispose();
      }
      this.batches.delete(node);
    });
  }
}
