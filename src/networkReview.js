// SPDX-License-Identifier: AGPL-3.0-or-later
// ?line=city&review&network. A plan and a see-through overlay on the review camera's scene or photo.
// Only this view reads the graphs and subscribes to the objects' streamed walking layers.
import * as THREE from 'three';
import { ReviewNetwork, inspectNetwork, nearest } from './networkChecks.js';

const layers = {
  road: ['Roads', '#f4f3eb'], lane: ['Lanes', '#5bcaff'], parking: ['Parking', '#ffad43'], turn: ['Turns', '#ae9bff'],
  walk: ['Walks', '#63edab'], rail: ['Tram', '#fc9fb8'], objects: ['Objects', '#ffcf88'],
  absent: ['Graph only', '#c4b8aa'],
};
const checks = {
  gap: ['Missing link?', '#ff696c'], end: ['Dead end', '#ffbd58'], bend: ['Sharp turn', '#c598ff'],
  object: ['Object conflict', '#ff79bc'], overlap: ['Corridor overlap', '#f3ed65'],
  road: ['Walk on road?', '#52dbff'], shared: ['Carriageway walk', '#7fe1ae'], absent: ['No loaded walk', '#c4b8aa'],
};
const RADIUS = 120;
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const element = (parent, tag, text, cls = '') => {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  parent.appendChild(node);
  return node;
};
const button = (parent, text, action) => {
  const b = element(parent, 'button', text);
  b.onclick = action;
  return b;
};

export class NetworkReview {
  constructor(r, objects) {
    if (!objects) throw new Error('Open the city with its objects (remove &bare).');
    this.r = r;
    this.objects = objects;
    this.enabled = new Set(Object.keys(layers));
    this.hits = [];
    this.pins = [];
    this.results = [];
    this.dirty = true;
    this.box = element(r.box, 'section', '');
    this.box.id = 'networkReview';
    r.box.classList.add('network');
    this.canvas = element(document.body, 'canvas', '');
    this.canvas.id = 'networkMap';
    const style = element(document.head, 'style', '');
    style.textContent = `
#networkMap { pointer-events:none; position:fixed; inset:0; width:100%; height:100%; z-index:52 }
#review.network > :not(#networkReview):not(.rvHead), #review.network #rvLay, #review.network #rvCount { display:none }
#review.network { background:#151e29; color:#f1f5fa }
#review.network .rvHead { border-color:#354252 }
#review.network .rvHead b { font-size:15px }
#networkReview { display:flex; flex-direction:column; min-height:0; gap:10px; padding:12px; overflow:auto }
#review.min #networkReview { display:none }
#networkReview .netRow { display:flex; gap:6px; flex-wrap:wrap; align-items:center }
#review.network .netModes button { flex:1; justify-content:center }
#review.network button { background:#202d3c; border-color:#3a495a }
#review.network button.on { background:#254663; border-color:#5e9fdb }
#review.network button:hover { border-color:#b3c9df }
#review.network .netLayers button { padding:3px 8px; min-height:29px; font-size:12px; opacity:.5 }
#review.network .netLayers .on { opacity:1; background:#243342; border-color:#425469 }
#networkReview i { width:12px; height:3px; margin-right:6px; background:var(--ink); display:inline-block; border-radius:3px }
#networkReview .netPlace { font-weight:600; font-size:15px }
#networkReview .netDetail { color:#bcd3e9; padding:8px 10px; background:#203043; border-radius:6px; white-space:pre-line }
#networkReview .netList { overflow:auto; min-height:110px; overscroll-behavior:contain }
#review.network .netList button { width:100%; text-align:left; display:block; border:0; border-top:1px solid #354354; border-radius:0; background:none; padding:8px 6px }
#review.network .netList button:is(:hover,.on) { background:#29415b }
#networkReview .netList b { color:var(--ink); font-size:13px }
#networkReview .netList span { float:right; color:#bac9d8; font-variant-numeric:tabular-nums }
#networkReview small { display:block; color:#b5c5d5; font-size:12px }
#networkReview a { color:#9ad5ff }
#networkReview .netStatus { font-size:12px; color:#c6d6e5 }
@media(max-width:700px), (max-height:500px) and (pointer:coarse) {
  #networkReview { display:block; padding:8px }
  #networkReview > * { margin-bottom:6px }
  #networkReview .netList { overflow:visible }
}`;
    r.box.querySelector('.rvHead b').textContent = 'Street network';
    const modes = element(this.box, 'div', '', 'netRow netModes');
    this.modes = {};
    for (const [k, label] of [['plan', 'Plan'], ['scene', 'Scene'], ['photo', 'Orthophoto']])
      this.modes[k] = button(modes, label, () => this.view(k));
    const search = element(this.box, 'form', '', 'netRow');
    const input = element(search, 'input', '');
    input.type = 'search';
    input.placeholder = 'Street, quarter or x, y';
    input.setAttribute('aria-label', input.placeholder);
    input.setAttribute('list', 'netNames');
    input.style.cssText = 'min-width:0; flex:1; color:inherit; font:inherit; background:#101923; border:1px solid #3a495a; border-radius:6px; padding:8px';
    const names = element(search, 'datalist', '');
    names.id = 'netNames';
    const places = new Map(r.data.places.map((a) => [a.n, [a.x, a.y]]));
    for (const { n, p } of r.data.roads) if (!places.has(n)) places.set(n, p[Math.floor(p.length / 2)]);
    for (const name of places.keys()) names.append(new Option(name));
    element(search, 'button', 'Go');
    input.oninput = () => input.setCustomValidity('');
    search.onsubmit = (e) => {
      e.preventDefault();
      const value = input.value.trim(), xy = value.split(',').map(Number);
      const p = places.get(value) || (/^-?[\d.]+\s*,\s*-?[\d.]+$/.test(value) && xy.every(Number.isFinite) && xy);
      if (!p || !r.ground.tiles.tiles.has(r.ground.tiles.keyAt(...p))) {
        input.setCustomValidity('Choose a listed place or x, y on a city tile.');
        input.reportValidity();
        return;
      }
      input.blur();
      this.selected = this.center = this.picked = null;
      r.T = { x: p[0], y: p[1], z: r.ground.at(...p) };
      this.view('plan');
    };
    const place = element(this.box, 'div', '');
    this.place = element(place, 'div', '', 'netPlace');
    this.position = element(place, 'small', '');
    const switches = element(this.box, 'div', '', 'netRow netLayers');
    for (const [k, [title, color]] of Object.entries(layers)) {
      const b = button(switches, '', () => {
        if (this.enabled.has(k)) this.enabled.delete(k); else this.enabled.add(k);
        b.classList.toggle('on', this.enabled.has(k));
        b.setAttribute('aria-pressed', this.enabled.has(k));
        this.invalidate();
      });
      const key = element(b, 'i', '');
      key.style.setProperty('--ink', color);
      if (k === 'parking') {
        key.style.cssText = 'background:transparent; border-top:3px dashed ' + color + '; border-radius:0';
        b.title = 'Parking strips end where parking stops. They have no through connections.';
      }
      b.append(title);
      b.className = 'on';
      b.setAttribute('aria-pressed', true);
    }
    const buildings = button(switches, 'Buildings', () => {
      r.$('rvLayers').querySelector('[data-layer="buildings"]').click();
      buildings.classList.toggle('on', r.layers.buildings);
    });
    this.buildings = buildings;
    buildings.className = 'on';
    this.detail = element(this.box, 'div', '', 'netDetail');
    this.status = element(this.box, 'div', 'Loading city graphs…', 'netStatus');
    const row = element(this.box, 'div', '', 'netRow');
    this.filter = element(row, 'select', '');
    this.filter.setAttribute('aria-label', 'Candidate type');
    const check = new URLSearchParams(location.search).get('check');
    this.check = Object.hasOwn(checks, check) || check === 'none' ? check : '';
    this.filter.onchange = () => {
      this.selected = this.picked = null;
      this.check = this.filter.value;
      const url = new URL(location.href);
      if (this.check) url.searchParams.set('check', this.check); else url.searchParams.delete('check');
      history.replaceState(null, '', url);
      this.list();
    };
    button(row, 'Scan here', () => { this.selected = this.picked = this.center = null; this.invalidate(); });
    this.rows = element(this.box, 'div', '', 'netList');
    const links = element(this.box, 'small', '');
    this.osm = element(links, 'a', 'Open in OSM');
    this.osm.target = '_blank';
    links.append(' · © OpenStreetMap contributors · IPR Praha');
    const back = element(links, 'a', 'Return to review');
    back.style.display = 'block';
    back.onclick = (event) => {
      event.preventDefault();
      location.href = '?line=city&review&at=' + [r.T.x, r.T.y].join(',');
    };
    back.href = '?line=city&review';
    const mode = new URLSearchParams(location.search).get('network');
    this.view(Object.hasOwn(this.modes, mode) ? mode : 'plan', true);

    // Registration precedes the first objects tick. Buffer incoming tiles until the graphs arrive.
    const pending = new Map();
    objects.network = { set: (key, net) => {
      if (!this.model) { if (net) pending.set(key, net); else pending.delete(key); return; }
      if (net && ['footways', 'roads', 'lanes'].some((k) => net.header[k] !== this.model[k].build)) {
        this.error = 'Tile ' + key + ' belongs to a different build.';
        return;
      }
      this.model.walks.set(key, net);
    } };
    this.ready = Promise.all(['city.roads', 'city.lanes', 'city.footways', 'city.placement', 'tiles'].map(async (name) => {
      const res = await fetch('data/' + name + '.json');
      if (!res.ok) throw new Error(name + ' · HTTP ' + res.status);
      return res.json();
    })).then(([roads, lanes, footways, placement, tiles]) => {
      this.model = new ReviewNetwork(roads, lanes, footways, placement, tiles.layers.network);
      for (const [key, net] of pending) objects.network.set(key, net);
      pending.clear();
      this.invalidate();
    }).catch((e) => { objects.network = null; this.error = e.message; });
  }

  get topDown() { return this.mode !== 'scene'; }
  invalidate() { this.dirty = true; }

  view(mode, initial = false) {
    const r = this.r;
    this.mode = mode;
    this.buildings.style.display = this.topDown ? 'none' : '';
    for (const [k, b] of Object.entries(this.modes)) b.classList.toggle('on', k === mode);
    r.fixedView = false;
    if (this.topDown) { r.yaw = 0; r.pitch = Math.PI / 2; }
    else if (!initial || r.pitch > 1.5) r.pitch = 0.9;
    if (mode === 'plan') r.dist = initial ? Math.min(450, r.dist) : 185;
    else if (!initial || mode === 'photo') r.dist = Math.min(65, r.dist);
    const photo = mode === 'photo';
    // Switch the two photo settings together, so only one image is requested.
    Object.assign(r.layers, { track: false, classes: false, flat: photo, ortho: photo });
    r.orthoAt = null;
    r._applyLayers();
    const url = new URL(location.href);
    url.searchParams.set('network', mode);
    history.replaceState(null, '', url);
    this.help();
    r._render();
    this.invalidate();
  }

  help() {
    if (this.picked) {
      const l = this.picked;
      this.detail.textContent = l.id + ' · ' + (l.info || 'tram corridor') + (l.level ? ' · level ' + l.level : '');
      return;
    }
    this.detail.textContent = this.selected ? this.selected.id + ' · ' + checks[this.selected.kind][0] + '\n' + this.selected.info :
      (this.topDown ? 'Drag to pan' : 'Drag to orbit · Shift-drag to pan') + ' · scroll to zoom\nPick a line or marker to inspect it.';
  }

  update() {
    if (this.error) {
      this.status.textContent = 'Network review unavailable · ' + this.error;
      this.canvas.hidden = true;
      return;
    }
    if (!this.model || !this.r.opened) return;
    const r = this.r, t = [r.T.x, r.T.y], g = r.ground.tiles;
    const version = [this.model.walks.version, g.times.jobs, this.objects.settled].join('/');
    const change = version !== this.version;
    // Many neighbouring tiles can arrive in one burst. Always draw the settled set.
    if (change && this.area && !this.objects.settled && !this.dirty && performance.now() - this.refreshed < 350) return;
    if (!this.dirty && !change) return;
    // Keep an inspected neighbourhood fixed while jumping among its cases. Pan out to scan the next one.
    if (!this.center || distance(this.center, t) > (this.selected ? RADIUS + 5 : 45)) {
      this.center = t; this.selected = this.picked = null; this.scan = true;
    }
    if (change || this.scan || !this.area || distance(this.areaAt, t) > 60) {
      this.areaAt = t;
      this.area = this.model.around(t, 400, r.data.tracks, this.objects);
      this.version = version;
      this.refreshed = performance.now();
      this.heights = null;
    }
    if (change || this.scan) {
      this.scan = false;
      this.results = inspectNetwork(this.area, this.center, RADIUS, r.ground.lookup);
      if (this.selected) {
        const f = this.selected;
        this.selected = this.results.find((o) => o.id === f.id && o.kind === f.kind && distance(o.p, f.p) < 1);
      }
      this.filter.replaceChildren(new Option('All candidates (' + this.results.length + ')', ''));
      for (const [k, [label]] of Object.entries(checks))
        this.filter.add(new Option(label + ' (' + this.results.filter((f) => f.kind === k).length + ')', k));
      this.filter.add(new Option('Hide markers', 'none'));
      this.filter.value = this.check;
      this.list();
    }
    const z = r.ground.lookup.height(...t);
    if (change && z != null && Math.abs(z - r.T.z) > 0.1) { r.T.z = z; r._render(); }
    this.dirty = false;
    this.draw();
  }

  list() {
    this.rows.replaceChildren();
    this.filtered = this.results.filter((f) => !this.filter.value || f.kind === this.filter.value);
    const coverage = this.model.walks.byTile.has(this.r.ground.tiles.keyAt(...this.center));
    this.status.textContent = 'Candidates within ' + RADIUS + ' m · ' + (!this.objects.settled ? 'streaming tiles…' :
      !coverage ? 'no walk tile at centre' : 'check in context');
    for (const f of this.filtered) {
      const b = button(this.rows, '', () => this.choose(f));
      b.style.setProperty('--ink', checks[f.kind][1]);
      b.classList.toggle('on', f === this.selected);
      element(b, 'span', Math.round(distance(f.p, this.center)) + ' m');
      element(b, 'b', checks[f.kind][0]);
      b.append('   ' + f.id);
      element(b, 'small', f.info);
    }
    if (!this.filtered.length) element(this.rows, 'small', this.filter.value === 'none' ? 'Markers hidden' : 'No candidates of this type here.');
    this.help();
    this.invalidate();
  }

  choose(f) {
    this.picked = null;
    this.selected = f;
    const r = this.r, [x, y] = f.p;
    r.T = { x, y, z: r.ground.at(x, y) };
    r.dist = Math.min(r.dist, 52);
    this.list();
    if (getComputedStyle(this.rows).overflowY === 'auto') this.rows.querySelector('.on')?.scrollIntoView({ block: 'nearest' });
    else r.box.scrollTop = 0;
    r._render();
  }

  pick(x, y) {
    const q = [x, y];
    const hit = this.pins.filter(([a]) => distance(a, q) < 14).sort(([a], [b]) => distance(a, q) - distance(b, q))[0];
    if (hit) { this.choose(hit[1]); return; }
    let best = 9, line;
    for (const [p, l] of this.hits) for (let i = 1; i < p.length; i++) {
      const d = distance(q, nearest(q, p[i - 1], p[i]));
      if (d < best) { best = d; line = l; }
    }
    this.picked = line;
    this.selected = null;
    this.list();
  }

  // Use the very triangles the review stands on for the map. Rasterise once per held tile.
  groundMap(lk) {
    this.maps ??= new WeakMap();
    if (this.maps.has(lk)) return this.maps.get(lk);
    const map = document.createElement('canvas'), size = this.r.ground.tiles.T;
    map.width = map.height = size * 3;
    const c = map.getContext('2d'), paths = new Map();
    const colors = { plot: '#354455', road: '#465363', parking: '#394654', green: '#203d39',
      sidewalk: '#2c3c4a', platform: '#384456', water: '#153c59', bed: '#403644', tram: '#433948' };
    for (let i = 0; i < lk.tk.length; i++) {
      const col = colors[lk.areas[lk.ta[i]]] || colors[lk.kinds[lk.tk[i]]];
      if (!col) continue;
      if (!paths.has(col)) paths.set(col, new Path2D());
      const p = paths.get(col), a = lk.tv[3 * i], b = lk.tv[3 * i + 1], d = lk.tv[3 * i + 2];
      p.moveTo(lk.vx[a], lk.vy[a]); p.lineTo(lk.vx[b], lk.vy[b]); p.lineTo(lk.vx[d], lk.vy[d]); p.closePath();
    }
    c.setTransform(3, 0, 0, -3, 0, map.height);
    for (const [col, path] of paths) { c.fillStyle = col; c.fill(path); }
    this.maps.set(lk, map);
    return map;
  }

  draw() {
    const { r, canvas, area } = this, { x, y } = r.T, W = innerWidth, H = innerHeight;
    const pixel = Math.min(devicePixelRatio, 2), ctx = canvas.getContext('2d');
    if (canvas.width !== Math.round(W * pixel) || canvas.height !== Math.round(H * pixel)) {
      canvas.width = Math.round(W * pixel); canvas.height = Math.round(H * pixel);
    }
    ctx.setTransform(pixel, 0, 0, pixel, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const plan = this.mode === 'plan', scale = H / (2 * r.dist * Math.tan(r.camera.fov * Math.PI / 360));
    const box = r.box.getBoundingClientRect(), width = box.left > W / 3 ? box.left : W, height = width < W ? H : box.top;
    const cx = width / 2, cy = height / 2, target = [x, y];
    const flat = ([a, b]) => [cx + (a - x) * scale, cy - (b - y) * scale];
    const { street, quarter } = r.where(x, y), { lat, lon } = r.links(x, y);
    this.place.textContent = [street, quarter].filter(Boolean).join(' · ') || 'Prague';
    this.position.textContent = lat.toFixed(5) + '° N   ' + lon.toFixed(5) + '° E    ·    ' + x.toFixed(1) + ', ' + y.toFixed(1) + ' m';
    this.osm.href = 'https://www.openstreetmap.org/#map=19/' + lat + '/' + lon;
    if (plan) {
      ctx.fillStyle = '#192632'; ctx.fillRect(0, 0, W, H);
      const size = r.ground.tiles.T * scale;
      for (const lk of r.ground.lookup.parts()) {
        const [left, bottom] = flat([lk.x0, lk.y0]);
        if (left > width || left + size < 0 || bottom < 0 || bottom - size > height) continue;
        ctx.drawImage(this.groundMap(lk), left, bottom - size, size, size);
      }
    }
    // Approximate the same drape as the review photograph, including decks and rail heights.
    const v = new THREE.Vector3();
    r.camera.updateMatrixWorld();
    if (!this.topDown && (!this.heights || distance(this.gridAt, target) > 25)) {
      this.gridAt = target;
      this.heights = r._surfaceGrid(x - 160, y - 160, 161, 2);
    }
    const project = this.topDown ? flat : ([a, b]) => {
      const i = Math.round((a - this.gridAt[0]) / 2) + 80, j = Math.round((b - this.gridAt[1]) / 2) + 80;
      const z = i < 0 || j < 0 || i > 160 || j > 160 ? r.ground.lookup.height(a, b) : this.heights[j * 161 + i];
      v.set(a, (z ?? r.T.z) + 0.1, -b).project(r.camera);
      return v.z > 1 || v.z < -1 ? null : [(v.x + 1) * W / 2, (1 - v.y) * H / 2];
    };
    const stroke = (p, color, w, dash = []) => {
      ctx.beginPath(); ctx.moveTo(...p[0]);
      for (let i = 1; i < p.length; i++) ctx.lineTo(...p[i]);
      ctx.strokeStyle = color; ctx.lineWidth = w; ctx.setLineDash(dash); ctx.stroke();
    };
    const dot = (q, radius, fill, border = '#121c27') => {
      ctx.beginPath(); ctx.arc(...q, radius, 0, Math.PI * 2);
      ctx.fillStyle = fill; ctx.fill(); ctx.setLineDash([]); ctx.strokeStyle = border; ctx.lineWidth = 1.5; ctx.stroke();
    };
    const arrow = (a, b, ink) => {
      const d = distance(a, b);
      if (d < 21) return;
      const u = (b[0] - a[0]) / d, v = (b[1] - a[1]) / d;
      const x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
      stroke([[x - u * 4 - v * 3, y - v * 4 + u * 3], [x + 2 * u, y + 2 * v],
        [x - u * 4 + v * 3, y - v * 4 - u * 3]], ink, 2);
    };
    ctx.lineCap = ctx.lineJoin = 'round';
    this.hits = [];
    const margin = this.topDown ? Math.hypot(width, height) / (2 * scale) + 5 : Math.min(350, r.dist * 3);
    for (const l of area.lines) {
      if (!this.enabled.has(l.type)) continue;
      let p = [];
      const finish = () => {
        if (p.length > 1) this.hits.push([p, l]);
        p = [];
      };
      for (let i = 1; i < l.p.length; i++) {
        const a = l.p[i - 1], b = l.p[i];
        if (distance(nearest(target, a, b), target) > margin) { finish(); continue; }
        const n = this.topDown ? 1 : Math.max(1, Math.ceil(distance(a, b) / 3));
        for (let k = p.length ? 1 : 0; k <= n; k++) {
          const q = project([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n]);
          if (q) p.push(q); else finish();
        }
      }
      finish();
    }
    if (plan) for (const [p, l] of this.hits) if (l.type === 'road') stroke(p, '#53606d', Math.max(4, 5 * scale));
    for (const [p, l] of this.hits) {
      const k = l.type, color = layers[k][1], active = l.id === this.selected?.id || l.id === this.picked?.id;
      const w = active ? 4 : k === 'turn' || k === 'road' ? 1.3 : 2;
      if (active || !plan) stroke(p, '#0c182bba', w + 2);
      if (k === 'parking') {
        // The build stores parking as strips, without directions or junction movements.
        stroke(p, '#ffad4355', active ? 9 : 6);
        stroke(p, color, active ? 4 : 2.5, [7, 4]);
        if (distance(p[0], p.at(-1)) > 35) {
          const [x, y] = p.length > 2 ? p[Math.floor(p.length / 2)] :
            [(p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2];
          ctx.fillStyle = '#322712'; ctx.fillRect(x - 6, y - 7, 12, 14);
          ctx.fillStyle = color; ctx.font = 'bold 11px system-ui'; ctx.textAlign = 'center'; ctx.fillText('P', x, y + 4);
        }
        continue;
      }
      if (k === 'rail' && plan) stroke(p, '#fc9fb82b', 3.2 * scale);
      stroke(p, color, w, k === 'road' || k === 'absent' || l.on === 2 ? [5, 5] : []);
      if (k === 'lane' || k === 'turn') {
        let start = 0;
        for (let i = 1; i < p.length; i++) if (i === p.length - 1 || distance(p[start], p[i]) > 50) {
          if (l.dir === 0) {
            const mid = [(p[start][0] + p[i][0]) / 2, (p[start][1] + p[i][1]) / 2];
            arrow(mid, p[i], color); arrow(mid, p[start], color);
          } else if (l.dir > 0) arrow(p[start], p[i], color);
          else arrow(p[i], p[start], color);
          start = i;
        }
      }
    }
    if (this.enabled.has('objects')) for (const o of area.obstacles) {
      if (distance(o.p, target) > margin) continue;
      const q = project(o.p);
      if (q) dot(q, Math.min(5, Math.max(2, scale * 0.18)), layers.objects[1]);
    }
    if (plan) {
      ctx.setLineDash([]); ctx.font = '600 13px system-ui'; ctx.textAlign = 'center';
      const labels = new Set(), occupied = [];
      for (const street of r.data.roads) {
        if (labels.has(street.n)) continue;
        const p = street.p.find((a) => distance(a, target) < margin && Math.abs(a[0] - x) * scale < cx - 65 && Math.abs(a[1] - y) * scale < cy - 35);
        if (!p) continue;
        const q = flat(p);
        if (occupied.some((a) => distance(q, a) < 110)) continue;
        labels.add(street.n); occupied.push(q);
        ctx.strokeStyle = '#14202c'; ctx.lineWidth = 4;
        ctx.strokeText(street.n, ...q); ctx.fillStyle = '#e0e5ec'; ctx.fillText(street.n, ...q);
      }
      const m = [1, 2, 5, 10, 20, 50, 100].find((d) => d * scale >= 45) || 100;
      stroke([[18, height - 19], [18 + m * scale, height - 19]], 'white', 3);
      ctx.textAlign = 'left'; ctx.fillStyle = 'white'; ctx.fillText(m + ' m', 18, height - 27);
      ctx.fillText('↑ N', 18, 30);
    }
    if (plan && this.filter.value !== 'none') {
      ctx.beginPath(); ctx.arc(...flat(this.center), RADIUS * scale, 0, Math.PI * 2);
      ctx.strokeStyle = '#ffffff6b'; ctx.lineWidth = 1; ctx.setLineDash([6, 6]); ctx.stroke();
    }
    this.pins = [];
    // Draw suspected gaps last so their markers are visible above the coincident dead ends.
    for (const f of [...this.filtered].reverse().sort((a, b) => Number(a.kind === 'gap') - Number(b.kind === 'gap'))) {
      const q = project(f.p);
      if (!q) continue;
      this.pins.push([q, f]);
      const ink = checks[f.kind][1], to = f.to && project(f.to);
      if (to) stroke([q, to], ink, 3, [3, 3]);
      dot(q, f.kind === 'end' ? 4 : 5.5, ink);
      if (f.kind === 'end') dot(q, 1, '#121c27');
    }
    this.pins.reverse();
    if (this.selected) {
      const q = project(this.selected.p);
      if (q) dot(q, 12, '#ffffff15', '#fff');
    }
  }
}
