// SPDX-License-Identifier: AGPL-3.0-or-later
// Mint street rigs and rigid transit poses (#1342). One batch per body, mesh level, pose and frame (the street or
// a car). The animation texture has one row of joint matrices per instance. Sampling the loops once
// keeps mixers out of the frame loop and leaves room for the core's individual foot targets on stairs.
import * as THREE from 'three';
import { hyp } from './hypot.js';

const BODIES = ['woman', 'man', 'grey', 'knit', 'boy', 'white', 'tie', 'auburn', 'braid', 'bomber',
  'rain', 'coat', 'cane', 'glasses'];
const BOY = BODIES.indexOf('boy');
const CAST = [0, 5, 6, 7, 8, BOY, 1, 9, 10, 11, 2, 12, 13, 3, 1, 0];
// Mix high and low bits. The shirt palette and paired seats both repeat on even indices.
function look(n) {
  const seed = Math.imul(n ^ (n >>> 16), 0x85ebca6b);
  return Math.imul(seed ^ (seed >>> 13), 0xc2b2ae35) >>> 0;
}

// The two most common bodies also ship rigid poses. Less frequent riders share
// their street batch for every pose, avoiding two extra draws per body per car.
const SIT = BODIES.length, POLE = SIT + 2, STROLLER = POLE + 2;
const BABY = STROLLER + 1, CHAIR = BABY + 1;
const FILES = [...BODIES.map((name) => name + '-street'), 'woman-seated', 'man-seated', 'woman-pole', 'man-pole',
  'stroller-street', 'baby-street', 'wheelchair-street'];
export const MINT_FILES = FILES.map((f) => f + '.glb');
const FORWARD = new THREE.Matrix4().makeRotationY(Math.PI / 2); // +Z to the saloon's +X
const BAR = new THREE.Matrix4().makeTranslation(0, 0, 0.865);
const tmp = new THREE.Matrix4(), size3 = new THREE.Vector3();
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
  // Keep the local joint angles alongside the baked rows. Only an actor changing
  // motion or climbing steps needs to evaluate the skeleton at draw time.
  const size = 3 + sk.bones.length * 4;
  function read(out) {
    hips.position.toArray(out);
    for (let i = 0; i < sk.bones.length; i++) sk.bones[i].quaternion.toArray(out, 3 + i * 4);
    return out;
  }
  function apply(pose) {
    hips.position.fromArray(pose);
    for (let i = 0; i < sk.bones.length; i++) sk.bones[i].quaternion.fromArray(pose, 3 + i * 4);
  }
  function blend(out, a, b, w) {
    for (let i = 0; i < 3; i++) out[i] = a[i] + (b[i] - a[i]) * w;
    for (let i = 3; i < size; i += 4) THREE.Quaternion.slerpFlat(out, i, a, i, b, i, w);
  }
  const bake = () => ({ skin: sample().slice(), pose: read(new Float32Array(size)) });
  const chest = bone('Chest'), left = bone('LArm'), right = bone('RArm');
  const cane = bone('Cane'), tip = cane && gltf.userData.tip;
  // Solve shoulder to grip. The closed hand continues the forearm, so the
  // second segment includes the offset from the cuff to the centre of the fist.
  const plant = tip && (() => {
    const elbow = bone('RElbow'), roll = bone('RRoll'), hand = bone('RHand');
    const upper = elbow.position.clone().normalize(), lower = roll.position.clone().add(cane.position);
    const a = elbow.position.length(), b = lower.length(), end = new THREE.Vector3(...tip);
    lower.normalize();
    const origin = new THREE.Vector3(), aim = origin.clone(), bend = origin.clone(), fore = origin.clone();
    const parent = new THREE.Quaternion(), arm = parent.clone(), sleeve = parent.clone();
    return (y, z) => {
      right.getWorldPosition(origin);
      chest.getWorldQuaternion(parent);
      aim.set(-0.259, y, z).sub(end).sub(origin);
      const d = THREE.MathUtils.clamp(aim.length(), Math.abs(a - b) + 0.002, a + b - 0.0003);
      const u = (a * a + d * d - b * b) / (2 * d);
      aim.normalize();
      bend.set(-0.32, -0.15, -1);
      bend.addScaledVector(aim, -bend.dot(aim)).setLength(Math.sqrt(Math.max(0, a * a - u * u))).addScaledVector(aim, u);
      fore.copy(aim).multiplyScalar(d).sub(bend);
      arm.setFromUnitVectors(upper, bend.normalize());
      sleeve.setFromUnitVectors(lower, fore.normalize());
      right.quaternion.copy(parent.invert()).multiply(arm);
      elbow.quaternion.copy(arm.invert()).multiply(sleeve);
      roll.quaternion.identity();
      hand.quaternion.identity();
      // Counter-rotate only the stick to keep its tip under the grip.
      cane.quaternion.copy(sleeve).invert();
    };
  })();
  const loops = [['Idle', 12], ['Walk', 32], ['Run', 32], ['Sit', 1], ['Hold Pole', 1]];
  if (gltf.animations.some((c) => c.name === 'Push')) loops.push(['Push', 32]);
  const rail = gltf.userData.rail;
  if (rail) loops.push(['Hold Rail', 1]);
  for (const [name, frames] of loops) {
    const clip = gltf.animations.find((c) => c.name === (name === 'Run' ? 'Walk' : name)), action = mixer.clipAction(clip).play();
    const rows = clips[name] = [];
    for (let i = 0; i < frames; i++) {
      mixer.setTime(clip.duration * i / frames);
      // Mint supplies a walk. Extend its stride and flex the elbows for the game's hurried runners.
      if (name === 'Run' && !tip) {
        for (const side of ['L', 'R']) {
          const hip = bone(side + 'Hip');
          hip.rotation.x *= 1.45;
          bone(side + 'Arm').rotation.x *= 1.6;
          bone(side + 'Elbow').rotation.x -= 0.8;
        }
      }
      rows.push(bake());
    }
    action.stop();
  }
  // Blend rotations before skinning. Interpolating directly between standing and seated matrices
  // would shorten a thigh by nearly a third halfway through sitting down.
  const idle = mixer.clipAction(gltf.animations.find((c) => c.name === 'Idle')).play();
  const sit = mixer.clipAction(gltf.animations.find((c) => c.name === 'Sit')).play();
  const ankle = legs[0].ankle, foot = new THREE.Vector3();
  clips.lower = [];
  for (let i = 0; i <= 16; i++) {
    idle.setEffectiveWeight(1 - i / 16);
    sit.setEffectiveWeight(i / 16);
    mixer.update(0);
    // Shift the weight over the knees on the way down and back up.
    const lean = chest.rotation.x, height = hips.position.y;
    chest.rotation.x += 0.2 * Math.sin(Math.PI * i / 16);
    // The leg arcs below the floor if the pelvis descends linearly while the
    // thigh rotates. Follow the ankle, allowing dangling feet on shorter legs.
    hips.position.y += Math.max(0, legs[0].sole - ankle.getWorldPosition(foot).y);
    if (plant) plant(0, 0.113 + (0.39 - 0.113) * i / 16);
    clips.lower.push(bake());
    hips.position.y = height;
    chest.rotation.x = lean;
  }
  mixer.stopAllAction();
  mixer.uncacheRoot(root);
  // Feet come in the lab figure's frame (ankles 107 mm above their treads). Solve in Mint's YZ plane
  // with each rig's own shin, thigh and rest angles. Lower the pelvis until both feet can reach.
  function stairs(pose) {
    apply(clips.Idle[0].pose);
    const swing = 0.48 * (pose.feet[0].x - pose.feet[1].x);
    left.rotation.x -= swing;
    right.rotation.x += swing;
    chest.rotation.x += 0.12 * Math.abs(pose.feet[0].y - pose.feet[1].y) / 0.3;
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
  }
  const stride = sk.bones.length * 16;
  let data = new Float32Array(stride * max);
  const map = new THREE.DataTexture(data, stride / 4, max, THREE.RGBAFormat, THREE.FloatType);
  function reserve(count) {
    if (count <= max) return;
    max = THREE.MathUtils.ceilPowerOfTwo(count);
    map.dispose();
    data = new Float32Array(stride * max);
    map.image = { data, width: stride / 4, height: max };
  }
  return { map, rail, tip, pole: gltf.userData.pole, seatTop: gltf.userData.seatTop, row: 0, reserve, write(f, phase, p, rigid) {
    const frames = p?.blend ? clips.lower : clips[f.motion] || clips.Idle;
    const t = p?.blend ? sitWeight(p) * (frames.length - 1) : (phase - Math.floor(phase)) * frames.length;
    const i = Math.floor(t), w = t - i, a = frames[i], b = frames[(i + 1) % frames.length];
    if (f.changed) {
      f.from ??= new Float32Array(size);
      if (f.live) f.from.set(f.pose);
      else blend(f.from, f.a, f.b, f.w);
    }
    f.a = a.pose; f.b = b.pose; f.w = w;
    const park = plant && p?.floor != null && (p.blend || p.seated);
    f.live = !!p?.legPose || f.fade < 1 || !!park;
    if (rigid) return;
    const row = this.row++, offset = stride * row;
    if (f.live) {
      f.pose ??= new Float32Array(size);
      if (p?.legPose) {
        stairs(p.legPose);
        read(f.pose);
      } else blend(f.pose, a.pose, b.pose, w);
      if (f.fade < 1) blend(f.pose, f.from, f.pose, f.fade);
      if (f.fade < 1 || park) apply(f.pose);
      // Re-solve after the fade and the cushion correction. Both can lift the tip.
      if (park) plant((p.floor - tmp.elements[13]) / tmp.elements[5], 0.113 + 0.277 * sitWeight(p));
      // The opposite foot carries the cane to each tread in either direction.
      if (plant && p?.legPose) plant(p.legPose.feet[0].y - 0.107, p.legPose.feet[0].x + 0.035);
      if (park || (plant && p?.legPose)) read(f.pose);
      data.set(sample(), offset);
    } else {
      for (let j = 0; j < stride; j++) data[offset + j] = a.skin[j] + w * (b.skin[j] - a.skin[j]);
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
  boy: { key: 'smoothstep(.2,.35,c.r-c.g)*(1.-smoothstep(.13,.21,c.b))', top: 'c.r*1.65', legs: 'c.g*27.', shoe: 'c.g*6.' },
  woman: { key: 'smoothstep(.10,.27,c.g-c.b)*smoothstep(.03,.12,c.r-c.g)', top: 'c.r*1.65', legs: 'c.g*10.', shoe: 'c.g*1.28' },
  man: { key: 'smoothstep(.16,.36,c.r-3.*max(c.g,c.b))', top: 'c.r*1.65', legs: 'c.g*35.', shoe: 'c.g*14.' },
  grey: { key: 'smoothstep(-.002,.008,c.b-c.r)*(1.-smoothstep(.05,.13,c.g))', top: 'c.g*42.', legs: 'c.g*2.6', shoe: 'c.g*31.' },
  knit: { key: 'smoothstep(.02,.07,c.r-3.*c.g)', top: 'c.r*8.', legs: 'c.g*39.', shoe: 'c.g*21.' },
  white: { key: 'smoothstep(.35,.68,c.b)', top: 'c.g*1.25', legs: 'c.g*7.', shoe: 'c.g*1.2' },
  tie: { key: 'smoothstep(.45,.78,c.b)', top: 'c.g*1.1', legs: 'c.g*15.', shoe: 'c.g*40.' },
  auburn: { key: 'smoothstep(.005,.02,c.b-c.r)', top: 'c.g*54.', legs: 'c.g*2.5', shoe: 'c.g*20.' },
  braid: { key: 'smoothstep(.035,.1,c.b-c.g)*smoothstep(.12,.34,c.r)', top: 'c.r*1.6', legs: 'c.g*3.', shoe: 'c.g*3.' },
  bomber: { key: 'smoothstep(.04,.08,c.g)*(1.-smoothstep(.48,.65,c.g))*(1.-smoothstep(.01,.06,c.r-c.b))', top: 'c.g*2.6', legs: 'c.g*38.', shoe: 'c.g*50.' },
  rain: { key: 'smoothstep(.005,.02,c.g-c.r)', top: 'c.g*19.', legs: 'c.g*50.', shoe: 'c.g*40.' },
  coat: { key: '1.-smoothstep(.025,.055,abs(c.r-c.b))', top: 'c.g*11.', legs: 'c.g*85.', shoe: 'c.g*40.' },
  cane: { key: 'smoothstep(.01,.04,c.g-c.b)*(1.-smoothstep(.16,.29,c.r))', top: 'c.g*14.', legs: 'c.g*3.', shoe: 'c.g*17.' },
  glasses: { key: 'smoothstep(.004,.015,c.b-c.r)', top: 'c.b*32.', legs: 'c.g*18.', shoe: 'c.g*40.' },
};
function clothes(body, name, rig) {
  const fabric = FABRIC[name], woman = name === 'woman', jeans = woman || name === 'man';
  const extra = BODIES.indexOf(name) >= 5 || name === 'knit';
  const short = ['woman', 'white', 'auburn', 'braid', 'bomber', 'glasses'].includes(name);
  const mat = body.material;
  mat.onBeforeCompile = (sh) => {
    const varyings = 'varying vec3 vCoat, vAccent, vLegs, vShoes, vRest;\n';
    sh.vertexShader = varyings + 'attribute vec3 coat, accent, legs, shoes, restPoint;\n' + sh.vertexShader
      .replace('#include <color_vertex>', `#include <color_vertex>
        vCoat = coat; vAccent = accent; vLegs = legs; vShoes = shoes;
        vRest = restPoint / ${short ? '1.69' : name === 'boy' ? '1.38' : '1.8'};`);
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
      ${extra ? name === 'coat' ? 'cloth *= smoothstep(.016,.039,c.g);' :
        name === 'cane' ? 'cloth *= smoothstep(.46,.51,y)*(1.-smoothstep(.80,.84,y));' :
        name === 'white' || name === 'tie' ? 'cloth *= smoothstep(.46,.52,y);' :
        'cloth *= smoothstep(.40,.48,y);' : ''}
      // The child's orange sweater shares a colour key with his lips.
      diffuseColor.rgb = mix(c, vCoat * min(1.45, ${fabric.top}), cloth *
        (1. - smoothstep(${name === 'boy' ? '.828, .847' : '.872, .886'}, y)));
      // Use bind positions even on the rigid poses. A seated knee and a hanging hand can
      // land at the same height as the jacket and jeans respectively.
      if (y < .56 && abs(vRest.x) < .13) {
        float legs = ${jeans ? 'smoothstep(.0, .018, c.b - c.r)' : name === 'boy' ?
          '(1.-smoothstep(.06,.12,c.r))*(1.-smoothstep(.04,.1,c.b-c.r))' : extra ?
          (name === 'coat' ? '1.-smoothstep(.014,.028,c.g)' : '1.-cloth') : 'smoothstep(.07, .20, c.g)'} * smoothstep(.045, .07, y);
        diffuseColor.rgb = mix(diffuseColor.rgb, vLegs * min(1.5, ${fabric.legs}), legs);
        float shoe = (1. - smoothstep(.06, .08, y)) * (1. - legs);
        diffuseColor.rgb = mix(diffuseColor.rgb, vShoes * min(2., ${fabric.shoe}), shoe);
      }
      // Hair is the dark brown region above the shoulders. The cap is navy, like the trousers.
      float detail = ${woman ? 'smoothstep(.005, .021, c.r - c.b) * (1. - smoothstep(.08, .16, c.r))'
        : name === 'boy' ? 'smoothstep(.91,.935,y)*(1.-smoothstep(.08,.2,c.r))'
        : name === 'man' ? 'max(smoothstep(.935,.955,y), smoothstep(.005,.023,c.b-c.r))'
        : ['knit','tie','rain','coat','bomber','glasses'].includes(name) ?
          'smoothstep(.855,.91,y)*(1.-smoothstep(.07,.17,c.r))*max(smoothstep(.925,.966,y),1.-smoothstep(-.003,.018,vRest.z))' : '0.'};
      if (${woman ? 'true' : 'false'}) {
        float face = smoothstep(.012,.036,vRest.z) * (1. - smoothstep(.03,.055,abs(vRest.x)));
        detail *= 1. - face * smoothstep(.82,.86,y) * (1. - smoothstep(.935,.96,y));
      }
      diffuseColor.rgb = mix(diffuseColor.rgb, vAccent * ${woman ? 'c.r * 20.' : extra ? 'min(1.25, c.r * 24.)' : 'c.b * 23.'},
                             detail * smoothstep(.67, .78, y));`);
  };
  mat.customProgramCacheKey = () => 'mint-' + name + '-' + !!rig;
}

function sitWeight(p) {
  return p?.blend ? (p.blend.to === 'Sit' ? p.blend.weight : 1 - p.blend.weight) : p?.seated ? 1 : 0;
}

// Only hold a real rail. Turn towards it and allow at most 8.5 cm of radial adjustment within the
// assigned place. Each rig supplies the centre of its right grip.
function grip(m, poles, anchor) {
  if (!poles?.length) return false;
  const e = m.elements, sx = hyp(e[0], e[2]), sz = hyp(e[8], e[10]);
  const x = anchor[0] * sx, z = anchor[2] * sz, reach = hyp(x, z);
  let best = 0.085, angle, dx, dz;
  for (const pole of poles) {
    const a = pole.x - e[12], b = pole.z - e[14], d = hyp(a, b), error = Math.abs(d - reach);
    if (error >= best) continue;
    angle = Math.atan2(a, b) - Math.atan2(x, z);
    dx = a * (1 - reach / d); dz = b * (1 - reach / d); best = error;
  }
  if (angle === undefined) return false;
  const px = e[12] + dx, py = e[13], pz = e[14] + dz, sy = e[5];
  m.makeRotationY(angle).scale(size3.set(sx, sy, sz)).setPosition(px, py, pz);
  return true;
}

// Face across the aisle to keep the knuckles parallel to the tube. Turning obliquely
// put the fingertips through it. Allow a lateral shift of up to 5 cm within the place.
function overhead(m, bars, anchor) {
  if (!anchor || !bars?.length) return false;
  const e = m.elements, sx = hyp(e[0], e[2]), sz = hyp(e[8], e[10]);
  const x = anchor[0] * sx, z = anchor[2] * sz;
  for (const bar of bars) {
    const side = bar.z > e[14] ? 1 : -1;
    const pz = bar.z - side * z, handX = e[12] + side * x;
    if (Math.abs(pz - e[14]) > 0.05 || Math.abs(bar.y - e[13] - anchor[1] * e[5]) > 0.015) continue;
    if (handX < bar.lo + 0.08 || handX > bar.hi - 0.08) continue;
    const px = e[12], py = e[13], sy = e[5];
    m.makeRotationY(side > 0 ? 0 : Math.PI).scale(size3.set(sx, sy, sz)).setPosition(px, py, pz);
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

// A figure's state, every field from the start (docs/performance.md): NaN and null until its first transition and write
const figure = (id, n) => ({ mint: true, level: 'full', id, n, motion: null, time: NaN, yaw: NaN, car: NaN, start: -Infinity, duration: NaN,
  dx: NaN, dz: NaN, dx0: NaN, dz0: NaN, fade: 1, changed: false, live: false, from: null, pose: null, a: null, b: null, w: NaN,
  detail: false, batch: null, index: -1, seen: 0 });

// Store only the displayed pose and turn on the near figure. On crossing the
// threshold, carry its heading from world to car coordinates (or back).
function transition(f, t, parent, motion, x, z, entryYaw) {
  const e = tmp.elements, current = Math.atan2(e[8], e[10]), yaw = entryYaw ?? current;
  const car = parent.userData.paxLevel?.yaw || 0;
  const dt = t - f.time, continuous = dt >= 0 && dt < 0.3;
  const last = f.yaw + (parent === f.batch?.parent ? 0 : f.car - car);
  const delta = continuous ? Math.atan2(Math.sin(last - yaw), Math.cos(last - yaw)) : 0;
  f.changed = continuous && f.motion !== motion;
  if (!continuous) f.start = -Infinity;
  if (f.changed) {
    f.start = f.time;
    f.duration = motion.startsWith('Hold') ? Math.max(0.28, Math.abs(delta) / 6) : motion.startsWith('TramStep') ? 0.1 : 0.2;
    f.dx0 = f.dx; f.dz0 = f.dz;
  }
  f.fade = f.start === -Infinity ? 1 : THREE.MathUtils.smoothstep(t - f.start, 0, f.duration);
  f.dx = e[12] - x; f.dz = e[14] - z;
  if (f.fade < 1) {
    f.dx = THREE.MathUtils.lerp(f.dx0, f.dx, f.fade);
    f.dz = THREE.MathUtils.lerp(f.dz0, f.dz, f.fade);
    e[12] = x + f.dx; e[14] = z + f.dz;
  }
  const lag = continuous ? delta - THREE.MathUtils.clamp(delta, -6 * dt, 6 * dt) : 0;
  const turn = yaw - current + lag;
  if (turn) {
    const c = Math.cos(turn), s = Math.sin(turn);
    for (let i = 0; i <= 8; i += 8) {
      const a = e[i], b = e[i + 2];
      e[i] = c * a + s * b; e[i + 2] = c * b - s * a;
    }
  }
  f.time = t; f.yaw = yaw + lag; f.car = car; f.motion = motion;
}

export class MintPeople {
  constructor(group, gltfs, max = 16) {
    this.group = group;
    this.capacity = new Array(FILES.length).fill(max);
    this.counts = new Array(FILES.length).fill(0);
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

  // a mesh of each body, for the programs' compile ahead (src/compileAhead.js): the batches are made as their first walker
  // or passenger comes, and 14 programs were compiled in one frame of the drive, half a second of it (#908)
  samples() { return this.bodies.map((b) => new THREE.InstancedMesh(b.geometry, b.material, 1)); }

  begin(visible = []) {
    // Reserve by body before writing the first row. Growing midway would change
    // the normalized texture coordinates of actors already in the batch.
    const counts = this.counts.fill(0);
    for (let k = 0; k < visible.length; k++) {
      const r = visible[k];
      const id = r.chair ? CHAIR : r.stroller ? 0 : CAST[look(r.n) >>> 28];
      counts[id]++;
      if (r.stroller) { counts[STROLLER]++; counts[BABY]++; }
    }
    for (let i = 0; i < counts.length; i++) {
      if (counts[i] <= this.capacity[i]) continue;
      this.capacity[i] = THREE.MathUtils.ceilPowerOfTwo(counts[i]);
      this.rigs[i]?.reserve(counts[i]);
      if (i < 2) this.capacity[SIT + i] = this.capacity[POLE + i] = this.capacity[i];
    }
    this.overhead = this.poles = this.seated = this.detailed = 0;
    this.babies = this.chairs = 0;
    for (const rig of this.rigs) rig.row = 0;
    for (const list of this.batches.values()) for (const b of list.values()) b.count = 0;
  }

  batch(parent, id, simple = false) {
    const key = simple ? id + FILES.length : id;
    let list = this.batches.get(parent);
    if (!list) this.batches.set(parent, list = new Map());
    const max = this.capacity[id], old = list.get(key);
    if (old) {
      if (old.instanceMatrix.count >= max) return old;
      parent.remove(old);
      old.dispose();
      old.geometry.dispose();
    }
    const src = this.bodies[id], geo = new THREE.BufferGeometry();
    geo.setIndex(simple ? this.simple[id] : src.geometry.index);
    Object.assign(geo.attributes, src.geometry.attributes);
    const attr = (name, size) => geo.setAttribute(name,
      new THREE.InstancedBufferAttribute(new Float32Array(max * size), size).setUsage(THREE.DynamicDrawUsage));
    if (id < STROLLER) for (const name of ['coat', 'accent', 'legs', 'shoes']) attr(name, 3);
    if (id < SIT) attr('poseRow', 1);
    if (id === CHAIR) attr('travel', 1);
    const b = new THREE.InstancedMesh(geo, src.material, max);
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

  chair(r, detail, old) {
    const b = this.batch(this.group, CHAIR, !detail);
    const i = b.count++;
    b.setMatrixAt(i, r.m);
    b.geometry.attributes.travel.setX(i, r.s.dist);
    if (detail) this.detailed++;
    this.chairs++;
    const f = old?.id === CHAIR ? old : figure(CHAIR, r.n);
    f.detail = detail; f.motion = 'Roll'; f.batch = b; f.index = i;
    return f;
  }

  add(r, t, trousers, hair, detail, old) {
    if (r.chair) return this.chair(r, detail, old);
    const p = r.pax, parent = r.parent || this.group;
    const hash = look(r.n);
    const push = r.stroller, id = push ? 0 : CAST[hash >>> 28];
    const rig = this.rigs[id], f = old?.id === id && old.n === r.n ? old : figure(id, r.n);
    if (r.parent) tmp.multiplyMatrices(r.local, FORWARD);
    else tmp.copy(r.m);
    const sit = sitWeight(p);
    if (sit) {
      // The core positions the lab figure's seat reference. Align Mint's cushion to the same anchor.
      // The kit's 9 cm longitudinal reference put the coat through the curved T3 backrest.
      const top = this.rigs[id].seatTop, height = top[1], forward = top[2];
      const e = tmp.elements, offset = sit * (p.fit.backwardOffsetMetres / p.fit.scale.x - forward);
      e[12] += offset * e[8]; e[14] += offset * e[10];
      // Lift shorter legs clear only once the knees have bent.
      const rise = p.fit.localSeatHeight - height * e[5];
      e[13] += (rise > 0 ? sit * sit : sit) * rise;
    }
    const x = tmp.elements[12], z = tmp.elements[14];
    const pole = p?.standing && grip(tmp, parent.userData.grabPoles, rig.pole);
    const rail = p?.standing && !pole && overhead(tmp, parent.userData.overheadBars, rig.rail);
    if (rail) this.overhead++;
    if (pole) this.poles++;
    if (p?.seated) this.seated++;
    // The last stair frame can still name the motion after releasing its foot targets.
    const gathering = p?.entryYaw != null || (!p?.legPose && p?.motion?.startsWith('TramStep'));
    const motion = push ? 'Push' : p?.seated ? 'Sit' : pole ? 'Hold Pole' : rail ? 'Hold Rail' : gathering ? 'Idle' : p?.motion ||
      (r.s.speed > 2.4 ? 'Run' : r.s.speed > 0.25 ? 'Walk' : 'Idle');
    // The reversible seat sequence already starts and ends at the neighbouring
    // poses. A second transition would delay the joints relative to the root.
    if (p?.blend && (f.motion === 'Idle' || f.motion === 'Sit')) f.motion = motion;
    transition(f, t, parent, motion, x, z, p?.entryYaw);
    const kind = id >= 2 || f.fade < 1 ? id : p?.seated ? id + SIT : pole ? id + POLE : id;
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
    let phase = motion === 'Idle' ? t / 3.5 + (r.n % 97) / 97
      : p ? p.phase : r.s.dist / ((push ? 1.06 : motion === 'Run' ? 2.15 : 16 / 15) * r.w);
    if (motion === 'Walk' || motion === 'Run') {
      if (id === BOY) phase /= 0.75;
      else if (rig.tip) phase *= (motion === 'Run' ? 2.15 : 16 / 15) / 0.672;
      else if (id >= 5 || id === 3) phase /= BODIES[id] === 'coat' ? 0.675 : 0.84;
    }
    const row = rig.write(f, phase, p, kind >= SIT);
    if (kind < SIT) attrs.poseRow.setX(i, row);
    if (push) {
      const stroller = this.batch(parent, STROLLER);
      stroller.setMatrixAt(stroller.count++, tmp.multiply(BAR));
      const baby = this.batch(parent, BABY, !detail);
      baby.setMatrixAt(baby.count++, tmp);
      this.babies++;
    }
    f.detail = detail; f.batch = b; f.index = i;
    return f;
  }

  finish(stats) {
    for (const rig of this.rigs) if (rig.row) rig.map.needsUpdate = true;
    let mint = 0, batches = 0, strollers = 0;
    for (const list of this.batches.values()) for (const id of list.keys()) {
      const b = list.get(id);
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
    stats.mint = mint; stats.detailed = this.detailed; stats.simplified = mint - this.detailed; stats.batches = batches;
    stats.babies = this.babies; stats.chairs = this.chairs; stats.seated = this.seated; stats.poles = this.poles;
    stats.overhead = this.overhead; stats.strollers = strollers;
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
