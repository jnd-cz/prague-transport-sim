// SPDX-License-Identifier: AGPL-3.0-or-later
// Mint street rigs and rigid transit poses (#1342). One batch per body, mesh level, pose and frame (the street or
// a car). The animation texture has one row of joint matrices per instance. Sampling the loops once
// keeps mixers out of the frame loop and leaves room for the core's individual foot targets on stairs.
import * as THREE from 'three';

const BODIES = ['woman', 'man', 'grey', 'bald'];
const CAST = [0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 3, 3, 3];
// The two most common bodies also ship rigid poses. Less frequent riders share
// their street batch for every pose, avoiding two extra draws per body per car.
const SIT = BODIES.length, POLE = SIT + 2, STROLLER = POLE + 2;
const BABY = STROLLER + 1, CHAIR = BABY + 1;
const FILES = [...BODIES.map((name) => name + '-street'), 'woman-seated', 'man-seated', 'woman-pole', 'man-pole',
  'stroller-street', 'baby-street', 'wheelchair-street'];
export const MINT_FILES = FILES.map((f) => 'assets/people/mint/' + f + '.glb');
const FORWARD = new THREE.Matrix4().makeRotationY(Math.PI / 2); // +Z to the saloon's +X
const BAR = new THREE.Matrix4().makeTranslation(0, 0, 0.865);
const tmp = new THREE.Matrix4();
const HATS = [0x202c40, 0x54352e, 0x32463b, 0x713439, 0x29272b, 0x67636a].map((c) => new THREE.Color(c));
const SHOES = [0x342c28, 0x272935, 0x785038, 0x9f8465, 0x663333, 0x47535d].map((c) => new THREE.Color(c));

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
  const loops = [['Idle', 12], ['Walk', 32], ['Run', 32], ['Push', 32], ['Sit', 1], ['Hold Pole', 1]];
  const rail = gltf.userData.rail;
  if (rail) loops.push(['Hold Rail', 1]);
  for (const [name, frames] of loops) {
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
  return { map, rail, seatTop: gltf.userData.seatTop, row: 0, write(motion, phase, p) {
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

// Colour keys and lightness relative to the original cloth, in linear light.
const FABRIC = {
  woman: { key: 'smoothstep(.10,.27,c.g-c.b)*smoothstep(.03,.12,c.r-c.g)', top: 'c.r*1.65', legs: 'c.g*10.', shoe: 'c.g*1.28' },
  man: { key: 'smoothstep(.16,.36,c.r-3.*max(c.g,c.b))', top: 'c.r*1.65', legs: 'c.g*35.', shoe: 'c.g*14.' },
  grey: { key: 'smoothstep(.002,.012,c.b-c.r)*(1.-smoothstep(.05,.13,c.g))', top: 'c.g*42.', legs: 'c.g*2.6', shoe: 'c.g*31.' },
  bald: { key: 'smoothstep(.008,.04,c.g-c.r)', top: 'c.g*17.', legs: 'c.g*2.7', shoe: 'c.g*22.' },
};
function clothes(body, name, rig) {
  const fabric = FABRIC[name], woman = name === 'woman', jeans = woman || name === 'man';
  const mat = body.material;
  mat.onBeforeCompile = (sh) => {
    const varyings = 'varying vec3 vCoat, vAccent, vLegs, vShoes, vRest;\n';
    sh.vertexShader = varyings + 'attribute vec3 coat, accent, legs, shoes, restPoint;\n' + sh.vertexShader
      .replace('#include <color_vertex>', `#include <color_vertex>
        vCoat = coat; vAccent = accent; vLegs = legs; vShoes = shoes;
        vRest = restPoint / ${woman ? '1.69' : '1.8'};`);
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
      float cloth = ${fabric.key};
      float y = vRest.y;
      diffuseColor.rgb = mix(c, vCoat * min(1.45, ${fabric.top}), cloth * (1. - smoothstep(.872, .886, y)));
      // Use bind positions even on the rigid poses. A seated knee and a hanging hand can
      // land at the same height as the jacket and jeans respectively.
      if (y < .56 && abs(vRest.x) < .13) {
        float legs = ${jeans ? 'smoothstep(.0, .018, c.b - c.r)' : 'smoothstep(.07, .20, c.g)'} * smoothstep(.045, .07, y);
        diffuseColor.rgb = mix(diffuseColor.rgb, vLegs * (${fabric.legs}), legs);
        float shoe = (1. - smoothstep(.06, .08, y)) * (1. - legs);
        diffuseColor.rgb = mix(diffuseColor.rgb, vShoes * min(2., ${fabric.shoe}), shoe);
      }
      // Hair is the dark brown region above the shoulders. The cap is navy, like the trousers.
      float detail = ${woman ? 'smoothstep(.005, .021, c.r - c.b) * (1. - smoothstep(.08, .16, c.r))'
        : name === 'man' ? 'smoothstep(.005, .023, c.b - c.r)' : '0.'};
      if (${woman ? 'true' : 'false'} && y > .85 && vRest.z > .024 && abs(vRest.x) < .04 && y < .94) detail = 0.;
      diffuseColor.rgb = mix(diffuseColor.rgb, vAccent * ${woman ? 'c.r * 20.' : 'c.b * 23.'},
                             detail * smoothstep(.67, .78, y));`);
  };
  mat.customProgramCacheKey = () => 'mint-' + name + '-' + !!rig;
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

// Face across the aisle to keep the knuckles parallel to the tube. Turning obliquely
// put the fingertips through it. Allow a lateral shift of up to 5 cm within the place.
function overhead(m, bars, anchor) {
  if (!anchor || !bars?.length) return false;
  const e = m.elements, sx = Math.hypot(e[0], e[2]), sz = Math.hypot(e[8], e[10]);
  const x = anchor[0] * sx, z = anchor[2] * sz;
  for (const bar of bars) {
    const side = bar.z > e[14] ? 1 : -1;
    const pz = bar.z - side * z, handX = e[12] + side * x;
    if (Math.abs(pz - e[14]) > 0.05 || Math.abs(bar.y - e[13] - anchor[1] * e[5]) > 0.015) continue;
    if (handX < bar.lo + 0.08 || handX > bar.hi - 0.08) continue;
    const px = e[12], py = e[13], sy = e[5];
    m.makeRotationY(side > 0 ? 0 : Math.PI).scale({ x: sx, y: sy, z: sz }).setPosition(px, py, pz);
    return true;
  }
  return false;
}

// +Z is forward. Each moving vertex carries its wheel centre in YZ, with Y equal
// to the rolling radius. Rotate around X. A zero radius leaves the frame alone.
function wheels(material) {
  material.onBeforeCompile = (sh) => {
    sh.vertexShader = 'attribute vec2 _axle; attribute float travel;\n' + sh.vertexShader
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
        float angle = _axle.x > 0.0 ? travel / _axle.x : 0.0;
        mat2 roll = mat2(cos(angle), sin(angle), -sin(angle), cos(angle));
        objectNormal.yz = roll * objectNormal.yz;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        transformed.yz = _axle + roll * (position.yz - _axle);`);
  };
}

export class MintPeople {
  constructor(group, gltfs, max) {
    this.group = group;
    this.max = max;
    this.batches = new Map();
    this.rigs = [];
    this.simple = [];
    this.bodies = gltfs.map((g, i) => {
      const body = g.scene.getObjectByProperty('isMesh', true);
      if (i === BABY || i === CHAIR) this.simple[i] = g.simpleIndex;
      if (i === CHAIR) wheels(body.material);
      if (i < SIT) this.rigs.push(rigOf(g, body, max));
      if (i < STROLLER) {
        // The rigid poses share vertex order and atlas with the street rig.
        const id = i < SIT ? i : (i - SIT) % 2;
        const street = gltfs[id].scene.getObjectByProperty('isMesh', true);
        this.simple[i] = gltfs[id].simpleIndex;
        body.material.map = street.material.map;
        body.geometry.setAttribute('restPoint', street.geometry.attributes.position);
        clothes(body, BODIES[id], this.rigs[i]);
      }
      return body;
    });
  }

  begin() {
    this.overhead = this.poles = this.seated = this.detailed = 0;
    this.babies = this.chairs = this.distantChairs = 0;
    for (const rig of this.rigs) rig.row = 0;
    for (const list of this.batches.values()) for (const b of list.values()) b.count = 0;
  }

  batch(parent, id, simple = false) {
    const key = simple ? id + FILES.length : id;
    let list = this.batches.get(parent);
    if (!list) this.batches.set(parent, list = new Map());
    if (list.has(key)) return list.get(key);
    const src = this.bodies[id], geo = new THREE.BufferGeometry();
    geo.setIndex(simple ? this.simple[id] : src.geometry.index);
    Object.assign(geo.attributes, src.geometry.attributes);
    const attr = (name, size) => geo.setAttribute(name,
      new THREE.InstancedBufferAttribute(new Float32Array(this.max * size), size).setUsage(THREE.DynamicDrawUsage));
    if (id < STROLLER) for (const name of ['coat', 'accent', 'legs', 'shoes']) attr(name, 3);
    if (id < SIT) attr('poseRow', 1);
    if (id === CHAIR) attr('travel', 1);
    const b = new THREE.InstancedMesh(geo, src.material, this.max);
    b.name = 'mint-' + FILES[id];
    b.count = 0;
    // Keep room for the swing of the limbs. People.sync keeps actors several metres outside the
    // picture for LOD stability, but a whole batch outside the actual view can skip the draw.
    if (id < SIT) geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0.9, 0), 1.25);
    b.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    parent.add(b);
    list.set(key, b);
    return b;
  }

  chair(r, detail, distant = false) {
    const b = this.batch(this.group, CHAIR, !detail);
    if (b.count === this.max) return null;
    const i = b.count++;
    b.setMatrixAt(i, r.m);
    b.geometry.attributes.travel.setX(i, r.s.dist);
    if (distant) this.distantChairs++;
    if (detail) this.detailed++;
    this.chairs++;
    return { mint: true, level: 'full', detail, motion: 'Roll', batch: b, index: i };
  }

  add(r, t, trousers, hair, detail) {
    if (r.chair) return this.chair(r, detail);
    const p = r.pax, parent = r.parent || this.group;
    // Mix high and low bits. The shirt palette and paired seats both repeat on even indices.
    const seed = Math.imul(r.n ^ (r.n >>> 16), 0x85ebca6b);
    const hash = Math.imul(seed ^ (seed >>> 13), 0xc2b2ae35) >>> 0;
    const push = r.stroller, id = push ? 0 : CAST[hash >>> 28];
    if (r.parent) tmp.multiplyMatrices(r.local, FORWARD);
    else tmp.copy(r.m);
    const sit = sitWeight(p);
    if (sit) {
      // The core positions the lab figure's seat reference. Align Mint's cushion to the same anchor.
      // The kit's 9 cm longitudinal reference put the coat through the curved T3 backrest.
      const [, height, forward] = this.rigs[id].seatTop;
      const e = tmp.elements, offset = sit * (p.fit.backwardOffsetMetres / p.fit.scale.x - forward);
      e[12] += offset * e[8]; e[14] += offset * e[10];
      e[13] += sit * (p.fit.localSeatHeight - height * e[5]);
    }
    const pole = p?.standing && grip(tmp, parent.userData.grabPoles);
    const rail = p?.standing && !pole && overhead(tmp, parent.userData.overheadBars, this.rigs[id].rail);
    if (rail) this.overhead++;
    if (pole) this.poles++;
    if (p?.seated) this.seated++;
    const kind = id >= 2 ? id : p?.seated ? id + SIT : pole ? id + POLE : id;
    // Old cached GLBs have only the full index. Both levels share the pose texture.
    detail = detail || !this.simple[kind];
    if (detail) this.detailed++;
    const b = this.batch(parent, kind, !detail), i = b.count++, attrs = b.geometry.attributes;
    b.setMatrixAt(i, tmp);
    attrs.coat.setXYZ(i, r.shirt.r, r.shirt.g, r.shirt.b);
    const accent = id === 1 ? HATS[(hash >>> 8) % HATS.length] : hair;
    attrs.accent.setXYZ(i, accent.r, accent.g, accent.b);
    attrs.legs.setXYZ(i, trousers.r, trousers.g, trousers.b);
    const shoe = SHOES[(hash >>> 17) % SHOES.length];
    attrs.shoes.setXYZ(i, shoe.r, shoe.g, shoe.b);
    const motion = push ? 'Push' : p?.seated ? 'Sit' : pole ? 'Hold Pole' : rail ? 'Hold Rail' : p?.motion ||
      (r.s.speed > 2.4 ? 'Run' : r.s.speed > 0.25 ? 'Walk' : 'Idle');
    if (kind < SIT) {
      const phase = motion === 'Idle' ? t / 3.5 + (r.n % 97) / 97
        : p ? p.phase : r.s.dist / ((push ? 1.06 : motion === 'Run' ? 2.15 : 16 / 15) * r.w);
      attrs.poseRow.setX(i, this.rigs[id].write(motion, phase, p));
    }
    if (push) {
      const stroller = this.batch(parent, STROLLER);
      stroller.setMatrixAt(stroller.count++, tmp.multiply(BAR));
      const baby = this.batch(parent, BABY, !detail);
      baby.setMatrixAt(baby.count++, tmp);
      this.babies++;
    }
    return { mint: true, level: 'full', detail, motion, batch: b, index: i };
  }

  finish(stats) {
    for (const rig of this.rigs) if (rig.row) rig.map.needsUpdate = true;
    let mint = 0, batches = 0, strollers = 0;
    for (const list of this.batches.values()) for (const [id, b] of list) {
      b.visible = b.count > 0;
      if (!b.visible) continue;
      batches++;
      if (id === STROLLER) strollers += b.count;
      else if (id % FILES.length !== BABY) mint += b.count;
      b.instanceMatrix.needsUpdate = true;
      b.computeBoundingSphere();
      const a = b.geometry.attributes;
      if (a.coat) a.coat.needsUpdate = a.accent.needsUpdate = a.legs.needsUpdate = a.shoes.needsUpdate = true;
      if (a.poseRow) a.poseRow.needsUpdate = true;
      if (a.travel) a.travel.needsUpdate = true;
    }
    mint -= this.distantChairs;
    Object.assign(stats, { mint, detailed: this.detailed, simplified: mint - this.detailed, batches,
      babies: this.babies, chairs: this.chairs, distantChairs: this.distantChairs,
      seated: this.seated, poles: this.poles, overhead: this.overhead, strollers });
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
