// SPDX-License-Identifier: AGPL-3.0-or-later
// The review page's views from its address (#1020): the browser, tools/shot.py and a link in a PR give the same view.
//   &from=x,y,z&at=x,y[,z]        stand at `from`, look at `at` (its height given, else the ground's): under a deck
//   &hide=decks,buildings         the world's parts left out (PARTS); &xray=decks: drawn see-through
//   &section=x1,y1,x2,y2[,w]      a slab w m wide (default 2) along the line, seen from its side, square on
//                                 (orthographic), with a grid of heights in metres
//   &mark=x,y[,z]:label           a pin with its label (repeatable); &path=x1,y1;x2,y2;…  a line laid on the ground
//   &heights[=z|dem|survey]       the ground coloured by its height, or by its height over the line's bare-earth grid
//                                 (data/lineN.json terrain: DMR 5G, 2009-2013, every 10 m; not IPR's 1 m raster of 2023,
//                                 which the ground is built from and the page does not load) or over the survey's
//                                 surface, with a legend
// Every height is the game's (m above sea level), every x, y the local frame's (m east, north).
import * as THREE from 'three';
import { Grid } from './terrain.js';

// the world's meshes by their build part (src/world.js buildWorld). On a review page with the ground file the survey's
// surfaces drawn by buildDtm ('DTM streets') are those over the ground: the decks, the roofs, the raised ways
// The tiles' objects name theirs too (src/tileObjects.js): 'decks', 'tunnels' with the line's decks and tunnels.
export const PARTS = {
  decks: ['DTM streets', 'bridges + tunnels', 'decks', 'tunnels'], buildings: ['buildings'], trees: ['trees'], wires: ['catenary'],
  roads: ['OSM roads', 'zebras'], tracks: ['tracks + tunnel roads', 'track bed + rails', 'track support'],
  ground: ['terrain mesh'],
};
export const HEIGHT_MODES = ['z', 'dem', 'survey'];

// the world's meshes that carry their build part (src/world.js buildWorld), with the tiles' objects' (a group whose own
// meshes carry theirs, src/tileObjects.js: on a line's page by default since #1145)
export function partsOf(world) {
  const out = [];
  for (const o of world?.children || []) if (o.userData.parts) out.push(...o.children); else out.push(o);
  return out;
}
const MARK = '#ff2bd6', PATH = '#00e5ff', GRID = '#ffffff';
const XRAY = 0.22; // the opacity of a part seen through
const HEIGHT_R = 60, HEIGHT_STEP = 1; // m: the height layer round the target, its cells
const DIFF = 0.5; // m: a difference's colour ramp ends at ±DIFF

const nums = (v) => (v || '').split(',').map((s) => (s.trim() === '' ? NaN : Number(s)));
const ok = (a, n) => a.length >= n && a.slice(0, n).every(Number.isFinite);

// The address's view parameters as {from, look, hide, xray, section, marks, paths, heights}; what is not well formed
// is left out (a part's name outside PARTS, a mark without two numbers)
export function parseView(search) {
  const p = new URLSearchParams(search);
  const out = { from: null, look: null, hide: [], xray: [], section: null, marks: [], paths: [], heights: null };
  if (p.has('from')) {
    const f = nums(p.get('from')), a = nums(p.get('at'));
    if (ok(f, 3) && ok(a, 2)) { out.from = f.slice(0, 3); out.look = [a[0], a[1], Number.isFinite(a[2]) && a.length === 3 ? a[2] : null]; }
  }
  for (const k of ['hide', 'xray']) out[k] = (p.get(k) || '').split(',').map((s) => s.trim()).filter((n) => n in PARTS);
  if (p.has('section')) {
    const s = nums(p.get('section'));
    if (ok(s, 4) && Math.hypot(s[2] - s[0], s[3] - s[1]) > 0.5) out.section = { a: [s[0], s[1]], b: [s[2], s[3]], w: s[4] > 0 ? s[4] : 2 };
  }
  for (const m of p.getAll('mark')) {
    const i = m.indexOf(':'), v = nums(i < 0 ? m : m.slice(0, i));
    if (ok(v, 2)) out.marks.push({ x: v[0], y: v[1], z: Number.isFinite(v[2]) ? v[2] : null, label: i < 0 ? '' : m.slice(i + 1) });
  }
  for (const q of p.getAll('path')) {
    const pts = q.split(';').map(nums).filter((v) => ok(v, 2)).map((v) => [v[0], v[1]]);
    if (pts.length > 1) out.paths.push(pts);
  }
  if (p.has('heights')) out.heights = HEIGHT_MODES.includes(p.get('heights')) ? p.get('heights') : 'z';
  return out;
}

// the review's orbit camera (its target, yaw, pitch and dist, src/review.js _render) that stands at `from` and looks at
// `look`, both [x, y, z]: [x, y, yaw, pitch, dist] in radians, as parseAt gives it. A pitch under 0 looks up.
export function orbitOf(from, look) {
  const dx = look[0] - from[0], dy = look[1] - from[1], dz = from[2] - look[2], h = Math.hypot(dx, dy);
  return [look[0], look[1], Math.atan2(dx, dy), Math.atan2(dz, h), Math.max(0.1, Math.hypot(h, dz))];
}

// a label as a sprite of a fixed size on the screen (`px` high, sizeAttenuation off), drawn over everything
function label(text, color = '#ffffff', px = 18) {
  const c = document.createElement('canvas'), g = c.getContext('2d'), f = `600 ${px * 2}px Arial, sans-serif`;
  g.font = f;
  c.width = Math.ceil(g.measureText(text).width + px * 1.2);
  c.height = Math.ceil(px * 2.8);
  g.font = f;
  g.fillStyle = 'rgba(16,20,24,0.78)';
  g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = color;
  g.textBaseline = 'middle';
  g.fillText(text, px * 0.6, c.height / 2);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, depthTest: false, sizeAttenuation: false }));
  s.userData.aspect = c.width / c.height;
  s.renderOrder = 20;
  return s;
}

// a colour on a ramp: blue (−1), green (0), red (+1) for a difference (white at 0 was lost on the grey streets); dark
// blue … yellow over 0..1 for a height
function diffColor(v, c) { return c.setHSL(0.33 - 0.33 * Math.max(-1, Math.min(1, v)), 0.9, 0.5); }
function heightColor(t, c) { return c.setHSL(0.66 - 0.5 * Math.max(0, Math.min(1, t)), 0.85, 0.35 + 0.25 * t); }

export class ReviewView {
  // review: src/review.js's Review (its scene, camera, ground, world, T); renderer: the page's (a section clips with it)
  constructor(review, renderer, view) {
    Object.assign(this, { R: review, renderer, view });
    this.group = new THREE.Group();
    this.group.renderOrder = 20;
    review.scene.add(this.group);
    this.ortho = null; // (a section's camera: src/main.js draws through it)
    this.heightAt = null;
  }

  // the parts hidden or seen through (src/review.js _applyLayers calls it after its own layers)
  applyParts() {
    // (a section cuts the parts: they are drawn solid in it, seen through or not)
    const { hide } = this.view, xray = this.section ? [] : this.view.xray;
    const of = (o, names) => names.some((n) => PARTS[n].includes(o.userData.part));
    for (const o of partsOf(this.R.world)) {
      if (of(o, hide)) o.visible = false;
      const see = of(o, xray);
      o.traverse((m) => {
        if (!m.isMesh) return;
        if (see && !m.userData.xray) {
          m.userData.solid = m.material;
          m.userData.xray = (Array.isArray(m.material) ? m.material : [m.material]).map((x) => {
            const y = x.clone();
            Object.assign(y, { transparent: true, opacity: XRAY, depthWrite: false });
            return y;
          });
          m.material = Array.isArray(m.material) ? m.userData.xray : m.userData.xray[0];
        } else if (!see && m.userData.xray) { m.material = m.userData.solid; delete m.userData.xray; }
      });
    }
  }

  // the marks and the paths of the address; on the city's tiles each on its tile's ground, drawn again as its tile
  // comes (until then at the view's height: they were drawn before the tiles came, #1168)
  marks() {
    const R = this.R;
    if (this.markGroup) {
      this.markGroup.traverse((o) => { o.geometry?.dispose(); o.material?.map?.dispose(); o.material?.dispose?.(); });
      this.group.remove(this.markGroup);
    }
    this.markGroup = new THREE.Group();
    this.markGroup.renderOrder = this.group.renderOrder; // (a group's order is its contents': 0 drew them under the height layer)
    this.group.add(this.markGroup);
    const redo = () => {
      if (this.marksSoon) return;
      this.marksSoon = setTimeout(() => { this.marksSoon = null; this.marks(); R._render?.(); R.dirty = true; }, 50);
    };
    const at = (x, y) => (R.groundOr ? R.groundOr(x, y, R.T?.z, 'view', redo) : R.ground.at(x, y));
    for (const m of this.view.marks) {
      const z0 = m.z ?? at(m.x, m.y), top = z0 + 4;
      // (transparent, as the height layer: in its list, drawn after it by renderOrder; an opaque mark was drawn first and
      // the layer over it)
      const mat = new THREE.MeshBasicMaterial({ color: MARK, depthTest: false, transparent: true });
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, top - z0, 6), mat);
      stem.position.set(m.x, (z0 + top) / 2, -m.y);
      // (the point itself: a dot of a fixed size on the screen)
      const head = new THREE.Points(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(m.x, z0, -m.y)]),
        new THREE.PointsMaterial({ color: MARK, size: 12, sizeAttenuation: false, depthTest: false, transparent: true }));
      stem.renderOrder = head.renderOrder = 19;
      this.markGroup.add(stem, head);
      if (m.label) {
        const s = label(m.label, MARK);
        s.position.set(m.x, top, -m.y);
        s.center.set(0, 0);
        s.scale.set(0.045 * s.userData.aspect, 0.045, 1);
        this.markGroup.add(s);
      }
    }
    for (const pts of this.view.paths) {
      const pos = [];
      for (let i = 1; i < pts.length; i++) {
        const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], n = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 0.5));
        for (let k = i === 1 ? 0 : 1; k <= n; k++) {
          const x = x0 + ((x1 - x0) * k) / n, y = y0 + ((y1 - y0) * k) / n;
          pos.push(x, at(x, y) + 0.12, -y);
        }
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      const line = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: PATH, depthTest: false, transparent: true }));
      line.renderOrder = 19;
      // (a line is one pixel wide in WebGL: dots at its points make it read in a picture)
      const dots = new THREE.Points(geo, new THREE.PointsMaterial({ color: PATH, size: 4, sizeAttenuation: false, depthTest: false, transparent: true }));
      dots.renderOrder = 19;
      this.markGroup.add(line, dots);
    }
  }

  // A section: two planes w m apart along the line clip the world, an orthographic camera looks at the slab from its
  // side, square on (the line's start on the left), and a grid gives the heights in metres; null takes it away
  setSection(sec) {
    const { R } = this;
    this.section = sec;
    this.applyParts();
    if (this.sectionGroup) { this.group.remove(this.sectionGroup); this.sectionGroup = null; }
    if (!sec) {
      this.renderer.clippingPlanes = [];
      this.ortho = null;
      return null;
    }
    const [x1, y1] = sec.a, [x2, y2] = sec.b, L = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / L, uy = (y2 - y1) / L;
    const nx = -uy, ny = ux, mx = (x1 + x2) / 2, my = (y1 + y2) / 2, nm = nx * mx + ny * my, w = sec.w;
    // (three's frame is the game's (x, z, -y); a plane keeps the side its normal points to)
    const n3 = new THREE.Vector3(nx, 0, -ny);
    this.renderer.clippingPlanes = [new THREE.Plane(n3.clone().negate(), nm + w / 2), new THREE.Plane(n3.clone(), -(nm - w / 2))];
    // the heights it frames: the ground along the line and what stands over it in the slab (the survey's decks)
    let lo = Infinity, hi = -Infinity;
    for (let d = 0; d <= L; d += 1) {
      const x = x1 + ux * d, y = y1 + uy * d, z = R.ground.at(x, y);
      if (Number.isFinite(z)) { lo = Math.min(lo, z); hi = Math.max(hi, z); }
      for (const deck of [R.ground.dtm?.deckAt?.(x, y), R.ground.deckAt?.(x, y)]) if (Number.isFinite(deck)) hi = Math.max(hi, deck);
    }
    if (!Number.isFinite(lo)) { lo = R.T.z - 5; hi = R.T.z + 5; }
    const cv = R.canvas, aspect = (cv.clientWidth || 1280) / (cv.clientHeight || 720);
    const halfW = L / 2 + Math.max(3, L * 0.06), halfH = Math.max(halfW / aspect, (hi - lo) / 2 + 4);
    const fw = halfH * aspect, zc = (lo + hi) / 2 + 1;
    // (just outside the slab: what stands between it and the slab is clipped, and the fog, by distance, stays off it)
    const D = w / 2 + 3;
    const cam = this.ortho = new THREE.OrthographicCamera(-fw, fw, halfH, -halfH, 0.5, D + w + 3);
    cam.position.set(mx - nx * D, zc, -(my - ny * D));
    cam.up.set(0, 1, 0);
    cam.lookAt(mx, zc, -my);
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();
    // (the review's own camera follows to the same side, so that the ground's tiles and the near things load there)
    R.camera.position.copy(cam.position).add(new THREE.Vector3(-nx, 0, ny).multiplyScalar(40));
    R.camera.lookAt(mx, zc, -my);
    R.T = { x: mx, y: my, z: zc };
    // the grid: a line every metre of height (every 5 m brighter, labelled), on the slab's far face, and the distance
    // along the line every 5 m
    const g = this.sectionGroup = new THREE.Group(), far = nm + w / 2 - 0.02, pos = [], strong = [];
    const at = (d, z) => [mx + ux * d + nx * (far - nm), z, -(my + uy * d + ny * (far - nm))];
    const z0 = Math.floor(zc - halfH), z1 = Math.ceil(zc + halfH), px = (2 * halfH) / (cv.clientHeight || 720); // (m a pixel)
    for (let z = z0; z <= z1; z++) (z % 5 === 0 ? strong : pos).push(...at(-fw * 2, z), ...at(fw * 2, z));
    for (let d = 0; d <= L + 0.01; d += 5) strong.push(...at(d - L / 2, z0), ...at(d - L / 2, z1));
    const lines = (p, o) => {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
      const l = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: GRID, transparent: true, opacity: o, depthTest: false }));
      l.renderOrder = 18;
      return l;
    };
    g.add(lines(pos, 0.18), lines(strong, 0.45));
    for (let z = Math.ceil(z0 / 5) * 5; z <= z1; z += 5) {
      const s = label(`${z} m`, GRID, 14);
      s.position.set(...at(-fw * 0.97, z));
      s.center.set(0, 0.5);
      s.scale.set(px * 16 * s.userData.aspect, px * 16, 1); // (an orthographic camera sizes a sprite in metres)
      g.add(s);
    }
    for (let d = 0; d <= L + 0.01; d += d + 5 > L ? Math.max(0.01, L - d) : 5) {
      const s = label(`${Math.round(d)} m`, GRID, 12);
      s.position.set(...at(d - L / 2, z0 + 0.4));
      s.center.set(0.5, 0);
      s.scale.set(px * 14 * s.userData.aspect, px * 14, 1);
      g.add(s);
      if (d >= L) break;
    }
    this.group.add(g);
    return { lo, hi, width: 2 * fw, height: 2 * halfH };
  }

  // The height layer round the target: the drawn ground's height coloured over the window ('z'), or its height over
  // the line's bare-earth grid ('dem') or over the survey's surface ('survey'), with its legend on the page
  heights(mode) {
    const { R } = this, g = R.ground, lk = g.lookup;
    if (this.heightMesh) { this.group.remove(this.heightMesh); this.heightMesh.geometry.dispose(); this.heightMesh = null; }
    this.heightMode = mode;
    if (!mode) { this.legend?.remove(); this.legend = null; return; }
    const top = (x, y) => (lk ? lk.height(x, y) : null) ?? g.at(x, y);
    // ('dem': the grid's own height, not g.terrain.height, which the page points at the ground file's lookup where a
    // tile is held, src/terrain.js useGroundLookup: that read 0 everywhere)
    const value = mode === 'dem' ? (x, y, z) => z - Grid.prototype.height.call(g.terrain, x, y)
      : mode === 'survey' ? (x, y, z) => { const s = g.dtm?.heightAt?.(x, y) ?? lk?.survey?.(x, y)?.z; return Number.isFinite(s) ? z - s : null; }
        : (x, y, z) => z;
    const { x: cx, y: cy } = R.T, n = Math.round((2 * HEIGHT_R) / HEIGHT_STEP) + 1, pts = [], vals = [];
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const x = cx - HEIGHT_R + i * HEIGHT_STEP, y = cy - HEIGHT_R + j * HEIGHT_STEP, z = top(x, y);
      const v = Number.isFinite(z) ? value(x, y, z) : null;
      pts.push(x, Number.isFinite(z) ? z + 0.08 : 0, -y);
      vals.push(Number.isFinite(v) ? v : null);
    }
    const got = vals.filter((v) => v !== null);
    const lo = mode === 'z' ? Math.min(...got) : -DIFF, hi = mode === 'z' ? Math.max(...got) : DIFF;
    const col = [], c = new THREE.Color(), idx = [];
    for (const v of vals) {
      if (v === null) c.setRGB(0, 0, 0);
      else if (mode === 'z') heightColor((v - lo) / Math.max(0.01, hi - lo), c);
      else diffColor(v / DIFF, c);
      col.push(c.r, c.g, c.b);
    }
    for (let j = 1; j < n; j++) for (let i = 1; i < n; i++) {
      const a = (j - 1) * n + i - 1, b = a + 1, d = j * n + i - 1, e = d + 1;
      if ([a, b, d, e].some((k) => vals[k] === null)) continue;
      idx.push(a, b, e, a, e, d);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    geo.setIndex(idx);
    this.heightMesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.85, side: THREE.DoubleSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }));
    this.heightMesh.renderOrder = 6;
    this.group.add(this.heightMesh);
    this.heightAt = { mode, lo, hi, cells: got.length, min: Math.min(...got), max: Math.max(...got) }; // (lo, hi: the colours')
    this._legend(mode, lo, hi);
    return this.heightAt;
  }

  // the legend inside #view (the page's picture keeps it: tools/shot.py hides the page's other panels)
  _legend(mode, lo, hi) {
    this.legend?.remove();
    const el = this.legend = document.createElement('div');
    el.id = 'rvHeightLegend';
    el.style.cssText = 'position:absolute;right:12px;bottom:12px;padding:6px 10px;background:rgba(16,20,24,.8);color:#fff;'
      + 'font:12px Arial,sans-serif;border-radius:4px;pointer-events:none;z-index:5';
    const what = { z: 'height (m)', dem: 'over the 10 m bare-earth grid (m)', survey: 'over the survey (m)' }[mode];
    const stops = [0, 0.25, 0.5, 0.75, 1], c = new THREE.Color();
    const grad = stops.map((t) => `#${(mode === 'z' ? heightColor(t, c) : diffColor(2 * t - 1, c)).getHexString()} ${t * 100}%`).join(',');
    const ends = mode === 'z' ? [lo.toFixed(1), hi.toFixed(1)] : [`−${DIFF}`, `+${DIFF}`];
    el.innerHTML = `<div>${what}</div><div style="height:10px;width:180px;margin:4px 0;background:linear-gradient(90deg,${grad})"></div>`
      + `<div style="display:flex;justify-content:space-between"><span>${ends[0]}</span><span>${ends[1]}</span></div>`;
    document.getElementById('view')?.append(el);
  }

  // where the picture's north and 10 m lie on the screen (tools/shot.py's caption): the target and the points 10 m north
  // and east of it, in canvas pixels, through the camera the page draws with
  scale() {
    const { R } = this, cam = this.ortho || R.camera, cv = R.canvas, T = R.T;
    const px = (x, y, z) => {
      const v = new THREE.Vector3(x, z, -y).project(cam);
      return [((v.x + 1) / 2) * cv.clientWidth, ((1 - v.y) / 2) * cv.clientHeight];
    };
    if (this.ortho) { // (a side view: 10 m along the line and 10 m up)
      const s = this.section, [x1, y1] = s.a, [x2, y2] = s.b, L = Math.hypot(x2 - x1, y2 - y1);
      const ux = (x2 - x1) / L, uy = (y2 - y1) / L;
      return { section: true, at: px(T.x, T.y, T.z), along: px(T.x + 10 * ux, T.y + 10 * uy, T.z), up: px(T.x, T.y, T.z + 10),
        heading: Math.round(((Math.atan2(ux, uy) * 180) / Math.PI + 360) % 360) }; // (the line's bearing from north)
    }
    return { at: px(T.x, T.y, T.z), north: px(T.x, T.y + 10, T.z), east: px(T.x + 10, T.y, T.z) };
  }
}
