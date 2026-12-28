// SPDX-License-Identifier: AGPL-3.0-or-later
// The feature layer (#14): a line's placed objects as records, from data/lineN.features.json (tools/features.py; the
// design: docs/decisions/2026-11-28-feature-layer.md). A record has the source's `id`, its `kind`, `x`, `y` (the city
// frame, m; the world's z is -y), `mount` (ground, wall) and `source`; where known a `heading` (compass degrees,
// clockwise from north, the way the object's front, its model's +Z, faces) with `headingFrom`, and what its source
// knows beside (a shelter's `length`, `width`, `z` and `stop`, on a city tile its stop's `name`, a bicycle parking's
// `capacity`), and `fixed`: what a fact of
// data/truth.json set over the source (`place`, `heading`, `drop`, `variant`, `bench`; `added` for an object the
// sources lack). A shelter's `bench` is the seat its model takes (`compact`: src/shelters.js compactBench).
// A street lamp has its type `lamp`, the rule that chose it `lampBy`, and `mast`, the overhead mast it hangs on, [x, y]
// (tools/lamp_types.py, src/lampModels.js), or `wire`, the wire it hangs on over the street (tools/lamp_wires.py); its type `light` is
// no lamp drawn and its light kept; `xmas` the Christmas figure on it (src/xmasModels.js).
// The file holds them in groups (kind, source, mount), column by column.
// What draws a kind reads it here (`of`): the covers and inlets in src/streets.js, the catenary's supports in
// src/catenary.js. A kind with no model yet has a
// placeholder, a post or a box of its usual size, which the dev overlay shows (src/debugOverlay.js).

export const VERSION = 1; // (the file's; tools/features.py)
const COLUMNS = ['heading', 'z', 'length', 'width', 'stop', 'variant', 'bench', 'capacity', 'fixed', 'span', 'side', 'lat', 'also', 'label', 'on', 'gz', 'edge', 'name', 'ties', 'hz', 'style', 'stands', 'lamp', 'lampBy', 'mast', 'wire', 'xmas', 'p', 'hung', 'tied', 'rope'];
// kinds a module of their own draws from the layer (no placeholder): the catenary's supports, with the span each carries
// (`span` its route position, `side` +1 left of the line's direction, `lat` m off the route)
export const MODELLED = { catenary_pole: 'src/catenary.js', wall_rosette: 'src/catenary.js', catenary_node: 'src/tileOverhead.js', catenary_rope: 'src/tileOverhead.js' };

// the rotation about +Y that turns a model's +Z to a compass heading (degrees)
export const yaw = (heading) => Math.PI - (heading * Math.PI) / 180;

// kinds no model draws yet: the placeholder's height (m), half width (m) and colour. A shelter's is its footprint.
export const PLACEHOLDER = {
  light_on_pole: { h: 9, r: 0.09, color: 0xffe066 }, decorative_light_on_pole: { h: 5, r: 0.09, color: 0xffc040 },
  light_on_building: { h: 7, r: 0.09, color: 0xffe066 },
  pole: { h: 8, r: 0.12, color: 0x9aa0a6 }, pole_low_voltage: { h: 8, r: 0.1, color: 0x8d6e4f }, lattice_mast: { h: 14, r: 0.3, color: 0x9aa0a6 },
  signal: { h: 3.3, r: 0.1, color: 0xff4040 }, signal_on_building: { h: 5, r: 0.1, color: 0xff4040 }, light_signal: { h: 3.3, r: 0.1, color: 0xff8040 },
  traffic_sign: { h: 2.6, r: 0.06, color: 0x4080ff }, stop_sign: { h: 2.9, r: 0.08, color: 0x22cc55 }, stop_sign_on_building: { h: 2.9, r: 0.08, color: 0x22cc55 },
  warning_beacon: { h: 1.2, r: 0.1, color: 0xffa000 }, clock: { h: 4.5, r: 0.12, color: 0xffffff }, phone_booth: { h: 2.2, r: 0.45, color: 0xc060ff },
  transformer: { h: 1.6, r: 0.5, color: 0x808890 }, fountain: { h: 1, r: 0.6, color: 0x40c0ff },
  // (OSM's kinds the survey lacks: benches and bicycle stands as boxes, length across the front)
  bench: { h: 0.8, l: 1.8, w: 0.6, color: 0xa0522d }, waste_basket: { h: 0.9, r: 0.2, color: 0x2e8b57 },
  bicycle_parking: { h: 0.8, l: 2, w: 0.3, color: 0x7b68ee }, bollard: { h: 0.9, r: 0.07, color: 0x555555 },
  post_box: { h: 1.2, r: 0.25, color: 0xff8c00 }, advertising_column: { h: 3, r: 0.6, color: 0xdddd88 },
  railing: { h: 1.1, l: 2, w: 0.06, color: 0xc0c0c0 }, // (the survey's, as IPR's modules: src/furniture.js)
  shelter: { h: 2.46, color: 0x00e5ff },
};

export class Features {
  // file: the parsed data/lineN.features.json
  constructor(file) {
    this.file = file;
    this.groups = new Map(); // kind -> its groups
    for (const g of file.groups) {
      if (!this.groups.has(g.kind)) this.groups.set(g.kind, []);
      this.groups.get(g.kind).push(g);
    }
  }

  kinds() { return [...this.groups.keys()]; }

  count(kind) { return (this.groups.get(kind) || []).reduce((n, g) => n + g.id.length, 0); }

  // a kind's records
  of(kind) {
    const out = [];
    for (const g of this.groups.get(kind) || []) {
      for (let i = 0; i < g.id.length; i++) {
        const o = { id: g.id[i], kind, x: g.xy[2 * i], y: g.xy[2 * i + 1], mount: g.mount, source: g.source };
        for (const c of COLUMNS) if (g[c] && g[c][i] !== null) o[c] = g[c][i];
        // (one way for the whole group, or a column where its headings came several ways)
        if (o.heading !== undefined) o.headingFrom = Array.isArray(g.headingFrom) ? g.headingFrom[i] : g.headingFrom;
        out.push(o);
      }
    }
    return out;
  }

  // per kind and source: how many (the dev overlay's list, window.game.data.features.counts())
  counts() {
    const out = {};
    for (const [kind, gs] of this.groups) for (const g of gs) (out[kind] ||= {})[g.source] = (out[kind][g.source] || 0) + g.id.length;
    return out;
  }
}
