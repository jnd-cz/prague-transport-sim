// SPDX-License-Identifier: AGPL-3.0-or-later
// The track beds' surface and the rails' shine (#1407), a prototype behind the address's `?bed=`: without it nothing here
// runs or is fetched. On the city's page and its review mode (src/cityMain.js); docs/decisions/2026-12-23-track-surface.md.
//
//   ?bed=1        the beds' detail and the rails' shine
//   ?bed=1,plain  the beds' detail alone (the rails as they were)
//   ?bed=1,brown  every sett in the brown it has today, not in the two greys measured
//
// The bed stays the fused ground's own surface (tools/ground_mesh.py): no strip is laid over it, so nothing overlaps at a
// junction and nothing flickers. Each bed vertex gets its place in its track's frame, (d, s) m across and along the nearest
// track, and its style's layer of one small sheet (assets/track/bed.webp, tools/track_textures.py): the setts lie across the
// rails, a panel's joints cross them, the seals run beside them, in curves too. A layer is a factor on the bed's own colour
// with a mean of 1, so far off, where its mipmaps average it, the bed is its plain colour. The setts are of two kinds: a
// junction's, worn grey, where data/city.styles.json has them for one
// (`junction`, `surface`: tools/track_styles.py), and the street's, of mixed stones.
//
// (d, s) are worked out here from the graph's edges as a tile's mesh is made. Were this the game's own, the build would
// write them into the tile's ground file (the decision's "What the build takes over").
import * as THREE from 'three';
import { STYLE_BED_HEX } from './groundDraw.js';
import { weatherize, wetFactor } from './weather.js';
import { STREET_SNOW } from './worldMesh.js';
import { GFX } from './gfx.js';

const asked = (new URLSearchParams(location.search).get('bed') || '').split(',').filter(Boolean);
export const BED_LOOK = asked.length ? { shine: !asked.includes('plain'), brown: asked.includes('brown') } : null;

const HUE = 1.2;           // the widest ln(red / blue) a texel's alpha holds, from -0.6 to 0.6
const ROAD_WET = 0.8;      // the road's darkening in the wet (src/groundDraw.js attachGround's `street`)
const NONE = 255;          // a bed vertex of no style: its colour alone
const CELL = 5;            // m: the grid the tracks' segments are found by; a bed reaches less than this from its track
const AROUND = 8;          // segments each way of a triangle's own that its corners may lie nearest to

// The tracks' frame: at(x, y) the nearest track's edge and segment, place(edge, segment, x, y) a point's [d, s] on that
// edge (d + to the left as the edge is drawn).
export class TrackFrame {
  // tracks: [{ p: [[x, y], ...], styles: [[from m, to m, style, why], ...] }] (src/cityTracks.js)
  constructor(tracks) {
    this.edges = tracks.map((t) => {
      const acc = [0];
      for (let i = 1; i < t.p.length; i++) acc.push(acc[i - 1] + Math.hypot(t.p[i][0] - t.p[i - 1][0], t.p[i][1] - t.p[i - 1][1]));
      return { p: t.p, acc, junctions: (t.styles || []).filter((r) => r[2] === 'setts' && (r[3] === 'junction' || r[3] === 'surface')) };
    });
    this.cells = new Map();
    this.edges.forEach(({ p }, e) => {
      for (let i = 1; i < p.length; i++) {
        const [ax, ay] = p[i - 1], [bx, by] = p[i], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / CELL));
        let last = null;
        for (let k = 0; k <= n; k++) {
          const c = this._cell(ax + (bx - ax) * k / n, ay + (by - ay) * k / n);
          if (c === last) continue;
          last = c;
          if (!this.cells.has(c)) this.cells.set(c, []);
          this.cells.get(c).push(e, i);
        }
      }
    });
  }
  _cell(x, y) { return Math.floor(x / CELL) * 65536 + Math.floor(y / CELL); }

  at(x, y) {
    const seen = this._cell(x, y);
    let best = Infinity, edge = -1, seg = 0;
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
      const list = this.cells.get(seen + i * 65536 + j);
      if (!list) continue;
      for (let k = 0; k < list.length; k += 2) {
        const p = this.edges[list[k]].p, a = p[list[k + 1] - 1], b = p[list[k + 1]];
        const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1e-9)));
        const d = (a[0] + dx * t - x) ** 2 + (a[1] + dy * t - y) ** 2;
        if (d < best) { best = d; edge = list[k]; seg = list[k + 1]; }
      }
    }
    return edge < 0 ? null : { edge, seg };
  }

  // whether the setts at (x, y) are a junction's
  junction(edge, seg, x, y) {
    const { junctions } = this.edges[edge];
    if (!junctions.length) return false;
    const s = this.place(edge, seg, x, y)[1];
    return junctions.some((r) => s >= r[0] && s <= r[1]);
  }

  place(edge, seg, x, y, out = [0, 0]) {
    const { p, acc } = this.edges[edge];
    let best = Infinity;
    for (let i = Math.max(1, seg - AROUND); i <= Math.min(p.length - 1, seg + AROUND); i++) {
      const a = p[i - 1], b = p[i], dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1e-9;
      let t = ((x - a[0]) * dx + (y - a[1]) * dy) / (l * l);
      // (past an edge's end the frame runs straight on)
      if (t < 0 && i > 1) t = 0;
      if (t > 1 && i < p.length - 1) t = 1;
      const ex = x - a[0] - dx * t, ey = y - a[1] - dy * t, d = ex * ex + ey * ey;
      if (d >= best) continue;
      best = d;
      out[0] = (dx * ey - dy * ex >= 0 ? 1 : -1) * Math.sqrt(d);
      out[1] = acc[i - 1] + t * l;
    }
    return out;
  }
}

// A tile's bed mesh (src/groundWorker.js meshes) with each vertex's place in its triangle's track: { pos, nor, col, idx,
// track (d, s), layer }. A vertex whose triangles lie by two tracks, or in setts of two kinds, is there once for each. box: the
// tile's corner; layerOf(r, g, b, junction) the style's layer by the bed's colour.
export function dressBed(m, [bx, by], frame, layerOf) {
  const { pos, nor, col, idx } = m, first = new Map(), from = [], own = [], kind = [], out = new Uint32Array(idx.length);
  for (let t = 0; t < idx.length; t += 3) {
    let x = 0, y = 0;
    for (let k = 0; k < 3; k++) { x += pos[3 * idx[t + k]]; y -= pos[3 * idx[t + k] + 2]; }
    const at = frame.at(bx + x / 3, by + y / 3), edge = at ? at.edge : -1, j = at && frame.junction(edge, at.seg, bx + x / 3, by + y / 3) ? 1 : 0;
    for (let k = 0; k < 3; k++) {
      const v = idx[t + k], key = v * 8192 + 2 * (edge + 1) + j; // (the city has under 4096 edges)
      let n = first.get(key);
      if (n === undefined) { n = from.length; first.set(key, n); from.push(v); own.push(at); kind.push(j); }
      out[t + k] = n;
    }
  }
  const N = from.length, P = new Float32Array(3 * N), Q = new Float32Array(3 * N), C = new Float32Array(3 * N), T = new Float32Array(2 * N), L = new Uint8Array(N), ds = [0, 0];
  for (let i = 0; i < N; i++) {
    const v = 3 * from[i], at = own[i];
    for (let k = 0; k < 3; k++) { P[3 * i + k] = pos[v + k]; Q[3 * i + k] = nor[v + k]; C[3 * i + k] = col[v + k]; }
    L[i] = at ? layerOf(col[v], col[v + 1], col[v + 2], kind[i]) : NONE;
    if (at) { frame.place(at.edge, at.seg, bx + pos[v], by - pos[v + 2], ds); T[2 * i] = ds[0]; T[2 * i + 1] = ds[1]; }
  }
  return { ...m, pos: P, nor: Q, col: C, idx: out, track: T, layer: L };
}

// The sheet's picture as an array's texels, a layer each style: the slope across, the slope along (0.5 none), the light's
// factor / 2, ln(red / blue) / HUE + 0.5. rgba: size x size x layers, 0-255; layers: [{ along, relief }] m
export function bedTexels(rgba, size, across, layers) {
  const grey = new Uint8Array(size * size * layers.length);
  for (let i = 0; i < grey.length; i++) grey[i] = rgba[4 * i + 1];
  const out = new Uint8Array(size * size * layers.length * 4);
  layers.forEach(({ along, relief }, l) => {
    const o = l * size * size, kx = relief / 255 * 2 / (2 * across / size), ky = relief / 255 * 2 / (2 * along / size);
    for (let j = 0; j < size; j++) {
      const up = o + ((j + size - 1) % size) * size, dn = o + ((j + 1) % size) * size, row = o + j * size;
      for (let i = 0; i < size; i++) {
        const gx = (grey[row + (i + 1) % size] - grey[row + (i + size - 1) % size]) * kx, gy = (grey[dn + i] - grey[up + i]) * ky, q = 4 * (row + i);
        out[q] = Math.max(0, Math.min(255, Math.round(127.5 + 127.5 * gx)));
        out[q + 1] = Math.max(0, Math.min(255, Math.round(127.5 + 127.5 * gy)));
        out[q + 2] = grey[row + i];
        out[q + 3] = Math.max(0, Math.min(255, Math.round(127.5 + 255 / HUE * Math.log(Math.max(1, rgba[q]) / Math.max(1, rgba[q + 2])))));
      }
    }
  });
  return out;
}

async function fetchSheet(name = 'bed') {
  const [about, blob] = await Promise.all([fetch(`assets/track/${name}.json`).then((r) => r.json()), fetch(`assets/track/${name}.webp`).then((r) => r.blob())]);
  const names = Object.keys(about.layers), size = about.size, img = await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  if (about.format !== 2 || img.width !== size || img.height !== size * names.length) throw new Error(`assets/track/${name}.webp and .json do not belong together`);
  const cv = document.createElement('canvas');
  cv.width = img.width; cv.height = img.height;
  const c = cv.getContext('2d', { willReadFrequently: true });
  c.drawImage(img, 0, 0);
  return { names, size, across: about.across, layers: names.map((n) => about.layers[n]), rgba: c.getImageData(0, 0, cv.width, cv.height).data };
}

// a material's shader patched after the patch it has (src/weather.js weatherize's)
function patch(material, key, change) {
  const before = material.onBeforeCompile, was = material.customProgramCacheKey;
  material.onBeforeCompile = (sh, r) => { before.call(material, sh, r); change(sh); };
  material.customProgramCacheKey = () => `${was.call(material)}|${key}`;
  material.needsUpdate = true;
  return material;
}

function bedMaterial(uniforms, layers, asphalt) {
  const wet = wetFactor('#77736a', '#5f5c56'), m = weatherize(new THREE.MeshLambertMaterial({ vertexColors: true, side: GFX.side }), { wet, snow: STREET_SNOW, slush: true });
  return patch(m, 'bed', (sh) => {
    Object.assign(sh.uniforms, uniforms);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>
        attribute vec2 track; attribute float layer; varying vec3 vTrack;`)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vTrack = vec3(track, layer);');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
        uniform mediump sampler2DArray uBed; uniform vec3 uBedTile[${layers}]; varying vec3 vTrack;`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec4 bedAt = vec4(0.5);
        vec2 bedDx = dFdx(vTrack.xy), bedDy = dFdy(vTrack.xy); // (taken outside the branch, where they are defined)
        int bedLayer = int(vTrack.z + 0.5);
        if (bedLayer < ${layers}) {
          vec2 bedPer = uBedTile[bedLayer].xy;
          bedAt = textureGrad(uBed, vec3(vTrack.xy * bedPer + vec2(0.5, 0.0), float(bedLayer)), bedDx * bedPer, bedDy * bedPer);
          float bedHue = (bedAt.a - 0.5) * ${(HUE / 2).toFixed(2)};
          diffuseColor.rgb *= 2.0 * bedAt.b * vec3(1.0 + bedHue, 1.0, 1.0 - bedHue);
          // (asphalt is the road's own surface: it darkens in the wet as the road beside it, not as the other beds)
          if (bedLayer == ${asphalt}) diffuseColor.rgb *= mix(1.0, ${(ROAD_WET / wet).toFixed(4)}, uWet);
        }`)
      // (the slopes in the track's frame, whose two directions follow from how (d, s) runs over the picture)
      .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>
        {
          vec3 p1 = dFdx(-vViewPosition), p2 = dFdy(-vViewPosition);
          vec2 t1 = bedDx, t2 = bedDy;
          float det = t1.x * t2.y - t2.x * t1.y;
          if (abs(det) > 1e-12) {
            vec3 across = (p1 * t2.y - p2 * t1.y) / det, along = (p2 * t1.x - p1 * t2.x) / det;
            normal = normalize(normal - (2.0 * bedAt.r - 1.0) * across - (2.0 * bedAt.g - 1.0) * along);
          }
        }`);
  });
}

// The rails' polished heads mirror the sky, more the flatter one looks along them: from the cab the head stands out
// light, near and far. By night the sky is dark and only the lamps' light shows on them. Their gloss stays the dry one in the
// wet: glossier, as the line game has them (src/world.js setWeather), a lamp's glint narrows and the head is darker than
// before from 10 m on. sky: the scene's own colour object
const SHINE = 0.55; // of the sky's light seen from above (steel's reflectance); all of it at a grazing look
const SKY = 0.5;    // the sky's colour against its light: the head 1.4 of a panel's light, 6 of dark asphalt's by day
export function shineRails(material, sky) {
  return patch(material, 'shine', (sh) => {
    sh.uniforms.uSky = { value: sky };
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n uniform vec3 uSky;')
      .replace('#include <opaque_fragment>', `{
          // (the strip's colour says how much of the head a fragment holds: the head is its lightest part)
          float head = smoothstep(0.12, 0.5, diffuseColor.g), look = 1.0 - saturate(dot(normal, normalize(vViewPosition)));
          outgoingLight += uSky * head * mix(${SHINE.toFixed(2)}, 1.0, look * look * look * look * look) * ${SKY.toFixed(2)};
        }
        #include <opaque_fragment>`);
  });
}

// The beds of the ground's tiles from now on (tiles: src/groundFile.js GroundTiles; src/groundDraw.js attachGround reads
// its `trackSurface`) and the rails' material. Asked before any tile is made.
export async function dressTracks(tiles, tracks, objects, sky) {
  const t0 = performance.now(), sheet = await fetchSheet(), t1 = performance.now();
  const tex = new THREE.DataArrayTexture(bedTexels(sheet.rgba, sheet.size, sheet.across, sheet.layers), sheet.size, sheet.size, sheet.names.length);
  tex.format = THREE.RGBAFormat;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.generateMipmaps = true;
  tex.anisotropy = 8;
  tex.needsUpdate = true;
  const t2 = performance.now(), frame = new TrackFrame(tracks), t3 = performance.now();
  const colours = sheet.names.map((n) => (STYLE_BED_HEX[n] ? new THREE.Color(STYLE_BED_HEX[n]).toArray() : [9, 9, 9]));
  const near = (c, r, g, b) => Math.abs(c[0] - r) + Math.abs(c[1] - g) + Math.abs(c[2] - b) < 1e-4;
  const setts = sheet.names.indexOf('setts'), grey = sheet.names.indexOf('setts_grey');
  const layerOf = (r, g, b, junction) => { const l = colours.findIndex((c) => near(c, r, g, b)); return l < 0 ? NONE : l === setts && junction ? grey : l; };
  // (the colours the sheet states for its beds, in place of the city's)
  const own = sheet.layers.map((l) => (l.colour && !BED_LOOK.brown ? new THREE.Color(l.colour).toArray() : null));
  const uniforms = { uBed: { value: tex }, uBedTile: { value: sheet.layers.map((l) => new THREE.Vector3(1 / sheet.across, 1 / l.along, 0)) } };
  const times = { fetch: t1 - t0, texels: t2 - t1, frame: t3 - t2, dress: 0, tiles: 0, vertices: 0, added: 0 };
  tiles.trackSurface = {
    material: bedMaterial(uniforms, sheet.names.length, sheet.names.indexOf('embedded')),
    dress(m, box) {
      const t = performance.now(), out = dressBed(m, box, frame, layerOf);
      for (let i = 0; i < out.layer.length; i++) if (own[out.layer[i]]) out.col.set(own[out.layer[i]], 3 * i);
      times.dress += performance.now() - t;
      times.tiles++;
      times.vertices += out.layer.length;
      times.added += out.layer.length - m.pos.length / 3;
      return out;
    },
    times,
  };
  if (BED_LOOK.shine && objects?.railMat) shineRails(objects.railMat, sky);
  return times;
}
