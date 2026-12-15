// SPDX-License-Identifier: AGPL-3.0-or-later
// Bake the ten street vehicles offline (#864) with python -P -E tools/test_cars.py --bake.
// Check with python -I tools/test_cartypes.py. Based on street-life-boarding v14's prepare-traffic-assets.mjs (#250).
import * as T from 'three';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { CAR_TYPES } from '../src/carTypes.js';

const material = (name, color, extra) => new T.MeshStandardMaterial({ name, color, roughness: 0.65, ...extra });
const paint = material('paint', 0x467c83), glass = material('glass', 0x203946);
const trim = material('trim', 0x20262c), alloy = material('alloy', 0xaab3ba);
const front = material('headlamp', 0xe8efdc), brake = material('brake', 0x9b1e23);
const blink = [-1, 1].map((s) => material(s < 0 ? 'indicator_left' : 'indicator_right', 0xd17628));
const cargo = material('cargo_door', 0xc4c9c5), plate = material('plate_text', 0xffffff);
const wheel = material('wheel_vertex', 0xffffff, { vertexColors: true });
const distant = material('distant_vertex', 0xffffff, { vertexColors: true });
const sides = [-1, 1];

function mesh(parent, geo, mat, pos, rotation) {
  const m = new T.Mesh(geo, mat);
  if (pos) m.position.set(...pos);
  if (rotation) m.rotation.set(...rotation);
  parent.add(m);
  return m;
}

function box(parent, size, mat, pos, rotation) {
  mesh(parent, new T.BoxGeometry(...size), mat, pos, rotation);
}

function quad(root, points, mat) {
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute([...points].reverse().flat(), 3));
  g.setIndex([0, 1, 2, 0, 2, 3]);
  g.computeVertexNormals();
  mesh(root, g, mat);
}

function bar(root, a, b, radius, mat) {
  const line = new T.LineCurve3(new T.Vector3(...a), new T.Vector3(...b));
  const g = new T.TubeGeometry(line, 1, radius, 6, false);
  // Cut window surrounds flush with the roof.
  const p = g.attributes.position, roof = Math.max(a[1], b[1]);
  for (let i = 0; i < p.count; i++) p.setY(i, Math.min(p.getY(i), roof));
  mesh(root, g, mat);
}

// Keep the near body's materials separate for lights, plates and paint. The wheel and the entire far model
// each bake to one vertex-coloured primitive. At this point all parts are direct children.
function batch(root, baked) {
  const groups = new Map();
  for (const m of root.children) {
    m.updateMatrix();
    const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry;
    g.applyMatrix4(m.matrix);
    g.deleteAttribute('uv');
    if (baked) {
      const col = new Float32Array(g.attributes.position.count * 3);
      for (let i = 0; i < col.length; i += 3) m.material.color.toArray(col, i);
      g.setAttribute('color', new T.BufferAttribute(col, 3));
    }
    const mat = baked || m.material;
    if (!groups.has(mat)) groups.set(mat, []);
    groups.get(mat).push(g);
  }
  root.clear();
  for (const [mat, gs] of groups) {
    const g = mergeGeometries(gs);
    g.normalizeNormals();
    mesh(root, mergeVertices(g, 1e-6), mat).name = mat.name;
  }
}

// +X forward, +Y up, +Z right. Belt height, rear glass foot, roof ends and windscreen foot.
// The two trucks have a separate cab. The heavier one has a nearly vertical cab front.
const cabins = {
  compact:  [0.98, -1.99, -1.36, 0.21, 1.03],
  sedan:    [0.95, -1.93, -0.95, 0.27, 1.12],
  estate:   [0.96, -2.19, -1.89, 0.27, 1.12],
  small:    [0.92, -1.80, -1.54, 0.24, 1.01],
  suv:      [1.04, -2.09, -1.61, 0.31, 1.12],
  mpv:      [1.02, -2.15, -2.04, 0.47, 1.32],
  van:      [1.10, -2.48, -2.39, 1.30, 2.19],
  largeVan: [1.15, -2.85, -2.75, 1.68, 2.62],
  box:      [1.15,  1.08,  1.09, 2.15, 3.13],
  truck:    [1.36,  2.05,  2.07, 3.81, 4.12],
};

function car(t, low) {
  const root = new T.Group(), { id, wheelRadius: R } = t;
  const L = t.length / 2 - 0.065, W = t.width / 2, A = t.wheelbase / 2, arch = R + 0.066;
  const truck = id === 'truck', goods = id === 'box' || truck, panel = goods || id === 'van' || id === 'largeVan';
  const [deck, rear, back, top, nose] = cabins[id];
  const H = truck ? 2.85 : goods ? 2.30 : t.height, base = R - 0.095;
  const B = goods ? t.track / 2 + 0.14 : W, inset = panel || id === 'mpv' ? 0.074 : 0.133;
  const crossover = id === 'suv', short = id === 'small', slider = id === 'mpv' || (panel && !goods);
  const shape = new T.Shape();
  shape.moveTo(-L, base);
  for (const x of [-A, A]) {
    shape.lineTo(x - arch, base);
    const n = low ? 6 : 14;
    for (let i = 0; i <= n; i++) {
      const angle = Math.PI * i / n;
      shape.lineTo(x - arch * Math.cos(angle), R + arch * Math.sin(angle));
    }
    shape.lineTo(x + arch, base);
  }
  shape.lineTo(L - 0.09, base);
  shape.lineTo(L, base + 0.10);
  shape.lineTo(L + 0.015, deck - 0.18);
  if (!panel) shape.lineTo(L - 0.10, deck - 0.065);
  shape.lineTo(panel ? L - 0.08 : nose, deck);
  shape.lineTo(-L + 0.045, deck);
  shape.lineTo(-L, deck - 0.17);
  shape.lineTo(-L, base + 0.09);
  shape.closePath();
  const bevel = low ? 0 : 0.025;
  const body = new T.ExtrudeGeometry(shape, { depth: (B - bevel) * 2, bevelEnabled: !low,
    bevelSize: bevel, bevelThickness: bevel, bevelSegments: 2 });
  mesh(root, body, paint, [0, 0, bevel - B]);
  if (!low) box(root, [2 * A + R, R, t.track - 0.27], trim, [0, base + R / 2, 0]);

  const edge = (s) => [[rear, deck, s * (B - 0.035)], [back, H, s * (B - inset)],
    [top, H, s * (B - inset)], [nose, deck, s * (B - 0.035)]];
  const left = edge(-1), right = edge(1);
  for (let i = 0; i < 3; i++) {
    quad(root, [left[i], left[i + 1], right[i + 1], right[i]], i === 1 || (panel && !i) ? paint : glass);
  }
  for (const s of sides) {
    const e = edge(s);
    const side = (points, mat) => quad(root, s === 1 ? points : points.reverse(), mat);
    const point = (x, y) => [x, y, s * (B - 0.035 - (inset - 0.035) * (y - deck) / (H - deck))];
    if (panel) {
      // Divide the cab side around a glazed opening, keeping all the outer edges shared.
      const windowBack = goods ? rear + 0.2 : top - 0.62, y = Math.min(H - 0.09, deck + 0.98);
      const windshield = (h) => nose + (top - nose) * (h - deck) / (H - deck);
      const q = [point(windowBack, deck + 0.07), point(windowBack, y),
        point(windshield(y) - 0.09, y), point(windshield(deck + 0.07) - 0.09, deck + 0.07)];
      side([...q], glass);
      for (let i = 0; i < 4; i++) {
        const j = (i + 1) % 4;
        side([e[i], e[j], q[j], q[i]], paint);
      }
    } else {
      side([...e], glass);
    }
    if (!low) {
      for (let i = 0; i < 3; i++) bar(root, e[i], e[i + 1], i === 1 ? 0.018 : 0.035, paint);
      if (!panel) {
        const pillars = id === 'estate' || id === 'mpv' || id === 'suv' ? [-0.24, -1.24] : [-0.24];
        for (const x of pillars) bar(root, point(x, deck), point(x - 0.06, H), 0.047, trim);
      }
      const door = panel ? (goods ? rear + 0.13 : top - 0.7) : -0.25;
      const seam = (x) => {
        // The sliding door and the cab-over door can end over an arch.
        const dx = Math.abs(x) - A;
        const bottom = Math.abs(dx) < arch ? R + Math.sqrt(arch * arch - dx * dx) : base + 0.105;
        box(root, [0.011, deck - bottom - 0.025, 0.008], trim, [x, (deck + bottom - 0.025) / 2, s * (B - 0.003)]);
      };
      seam(door);
      if (!panel) seam(Math.min(A - arch - 0.055, nose - 0.29));
      for (const x of panel || slider ? [door + 0.16] : [-1.03, door + 0.16]) {
        box(root, [0.16, 0.026, 0.024], alloy, [x, deck - 0.064, s * (B - 0.010)]);
      }
      if (slider) {
        const x = door - 1.27;
        seam(x);
        box(root, [x + L - 0.14, 0.043, 0.02], trim, [(x - L + 0.14) / 2, deck - 0.064, s * (B - 0.008)]);
        box(root, [0.17, 0.036, 0.025], trim, [door - 0.16, deck - 0.064, s * (B - 0.011)]);
        if (panel) {
          for (const joint of [door, x]) bar(root, point(joint, deck), point(joint, H - 0.08), 0.009, trim);
        }
      }
      if (short || id === 'mpv' || panel) {
        box(root, [2 * (A - arch - 0.09), panel ? 0.116 : 0.052, 0.023], trim, [0, base + 0.21, s * (B - 0.01)]);
      }
      if (crossover) {
        for (const x of [-A, A]) {
          const g = new T.RingGeometry(arch - 0.027, arch + 0.041, 16, 1, 0, Math.PI);
          mesh(root, g, trim, [x, R, s * (B + 0.002)], [0, s < 0 ? Math.PI : 0, 0]);
        }
      }
      const mx = nose - 0.24, my = deck + (panel ? 0.21 : 0.105), mz = t.mirrors / 2 - 0.09;
      box(root, [0.10, 0.04, mz - B + 0.09], trim, [mx, my, s * ((mz + B - 0.09) / 2)]);
      const mirror = new T.SphereGeometry(1, 8, 6).scale(0.115, panel ? 0.16 : 0.063, 0.09);
      mesh(root, mirror, trim, [mx, my, s * mz]);
      box(root, [0.012, panel ? 0.21 : 0.073, 0.126], alloy, [mx - 0.095, my, s * mz]);
      const d = arch + 0.06;
      for (const [a, b] of [[-L + 0.04, -A - d], [-A + d, A - d], [A + d, L - 0.04]]) {
        box(root, [b - a, id === 'suv' ? 0.115 : 0.061, 0.03], trim, [(a + b) / 2, base + 0.022, s * (B - 0.013)]);
      }
    }
    const turn = blink[s > 0 ? 1 : 0], lampY = deck - 0.225;
    const lens = new T.BoxGeometry(0.083, panel ? 0.159 : 0.13, short ? 0.26 : 0.33);
    const v = lens.attributes.position;
    if (!panel) for (let i = 0; i < v.count; i++) {
      const out = s * v.getZ(i) > 0;
      if (out) v.setY(i, v.getY(i) + (short ? 0.035 : 0.051));
      else if (v.getY(i) > 0) v.setY(i, v.getY(i) - 0.036);
    }
    lens.computeVertexNormals();
    mesh(root, lens, front, [L + 0.015, lampY, s * (B - (short ? 0.28 : 0.315))]);
    const tall = short || slider;
    box(root, [0.08, tall ? 0.28 : 0.124, tall ? 0.135 : 0.30], brake,
      [-L - 0.012, lampY, s * (B - (tall ? 0.22 : 0.30))]);
    for (const x of [-L - 0.012, L + 0.024]) box(root, [0.076, 0.097, 0.11], turn, [x, lampY, s * (B - 0.077)]);
    if (!low) {
      box(root, [0.13, 0.055, 0.014], turn, [A - 0.29, deck - 0.105, s * (B - 0.006)]);
      if (!panel) box(root, [0.19, 0.09, 0.02], brake, [-L + 0.078, lampY, s * (B - 0.008)]);
      if (goods) {
        box(root, [rear + L - 0.055, 0.073, 0.024], alloy, [(rear - L - 0.045) / 2, deck + 0.06, s * (W - 0.01)]);
        box(root, [0.065, t.height - deck, 0.024], alloy, [-L + 0.04, (t.height + deck) / 2, s * (W - 0.01)]);
      }
    }
  }
  if (goods) {
    const end = rear - 0.045, y = (t.height + deck) / 2;
    box(root, [end + L, t.height - deck, W * 2], paint, [(end - L) / 2, y, 0]);
    box(root, [0.026, t.height - deck - 0.12, W * 2 - 0.09], cargo, [-L - 0.014, y, 0]);
    if (!low) {
      box(root, [0.02, t.height - deck - 0.12, 0.019], trim, [-L - 0.019, y, 0]);
      for (const s of sides) box(root, [0.033, 1.36, 0.033], alloy, [-L - 0.036, y, s * 0.43]);
    }
  }
  box(root, [0.063, 0.105, B * (panel ? 1.47 : 1.16)], trim, [L + 0.025, base + 0.126, 0]);
  if (!low) {
    const grille = short ? 0.62 : truck ? 1.22 : 0.81;
    box(root, [0.062, truck ? 0.33 : panel || crossover ? 0.18 : 0.11, grille], trim, [L + 0.025, deck - 0.225, 0]);
    box(root, [0.014, 0.018, grille - 0.04], alloy, [L + 0.054, deck - 0.204, 0]);
    box(root, [0.071, 0.071, B * 1.87], trim, [-L - 0.017, base + 0.10, 0]);
    if (panel && !goods) {
      bar(root, [rear - 0.006, deck, 0], [back - 0.006, H - 0.03, 0], 0.013, trim);
      box(root, [0.044, 0.038, 0.17], trim, [-L - 0.016, deck - 0.11, -0.11]);
    }
    if (truck) for (const y of [0.83, 0.93, 1.03]) {
      box(root, [0.018, 0.019, 1.12], alloy, [L + 0.046, y, 0]);
    }
    for (const s of sides) box(root, [0.035, 0.14, 0.51], trim, [s * (L + 0.042), base + 0.269, 0]);
    batch(root);
    const plates = sides.map((s) => new T.PlaneGeometry(0.47, 0.115)
      .rotateY(s * Math.PI / 2).translate(s * (L + 0.065), base + 0.269, 0));
    mesh(root, mergeGeometries(plates), plate);
  }
  // One shared wheel geometry. Only X/Y scale with radius in Cars.sync, so keep its axial width fixed.
  const parts = new T.Group();
  const disc = (r, width, n, mat, z) => mesh(parts, new T.CylinderGeometry(r, r, width, low ? 8 : n),
    mat, [0, 0, z], [Math.PI / 2, 0, 0]);
  disc(R, 0.19, 20, trim, 0);
  for (const s of sides) {
    disc(R * 0.65, 0.012, 16, alloy, s * 0.101);
    if (!low) for (let i = 0; i < 5; i++) {
      const a = i * Math.PI * 2 / 5;
      box(parts, [R * 0.22, R * 0.41, 0.013], trim, [Math.sin(a) * R * 0.38, Math.cos(a) * R * 0.38, s * 0.11], [0, 0, -a]);
    }
  }
  if (!low) batch(parts, wheel);
  for (const x of [A, -A]) for (const s of sides) {
    const z = s * t.track / 2;
    if (low) {
      for (const m of parts.children) {
        const part = m.clone();
        part.position.add(new T.Vector3(x, R, z));
        root.add(part);
      }
    } else {
      const name = (x > 0 ? 'F' : 'R') + (s > 0 ? 'R' : 'L');
      const steer = new T.Group(), spin = parts.clone();
      steer.name = 'steer_' + name;
      steer.position.set(x, R, z);
      spin.name = 'wheel_' + name;
      steer.add(spin);
      root.add(steer);
    }
  }
  if (low) batch(root, distant);
  return root;
}

export async function bake() {
  const files = {};
  for (const t of CAR_TYPES) for (const level of ['near', 'far']) {
    const root = car(t, level === 'far');
    root.name = t.id + '_' + level;
    const glb = await new GLTFExporter().parseAsync(root, { binary: true, trs: true });
    const data = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(new Blob([glb]));
    });
    files[t.id + '-' + level + '.glb'] = data.split(',')[1];
  }
  return files;
}
