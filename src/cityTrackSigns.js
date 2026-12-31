// SPDX-License-Identifier: AGPL-3.0-or-later
// The track signs in the city (#1314): what the line game draws along its route (src/gameView.js), from the city's
// files, drawn within NEAR m of the tram and taken away past AWAY m as the switch lamps are (src/cityLamps.js):
// - the speed and gradient boards of D 1/2 (data/city.limits.json `signs`, tools/edge_limits.py, #1056), each where the
//   build put it, on the right of its track the way it is read, on every track: a board stands for any tram passing it;
// - at each facing switch (data/city.placement.json `switches`, tools/city_placement.py walk_switches, #1057) the contact
//   sign at its contact and the contact's marker on the wire, or with the radio (the menu's automatic switches) the
//   radio switch sign RADIO_BACK m before the fork and no marker (the line game's rule, src/gameView.js);
// - a speed switch's number plate, call signal and entry sleeper signal where the build put them (`speed`: plate,
//   call, entry; its switch signal at the frog is src/cityLamps.js's); the call lit the way registered while the game
//   says so (src/rideGame.js `fast`, #380), the entry signal always "enter" (no other tram in its circuits yet, #380);
// - the distant signals of the ride's route (src/placementAlong.js `distant`: DISTANT_BACK m before its main signal
//   the way the route came), showing their main signal's go or stop; made again with the route;
// - the diagnostic boards of the ride's route under F8 (src/edgeLimits.js diagnosticBoards: a curve's limit with no
//   real sign, the posted speeds of data/city.speeds.json), none within DIAG_CLEAR m of a real board; made again with
//   the route.
// Hung from the overhead line's span (data/city.placement.json `supports`: each support's spans, the edge and metre where
// a span crosses the track) within SPAN_REACH m of its place, as the line game hangs its own (src/gameView.js _mount):
// a cross-span (supports both sides) or an arm from the right; before the place, past it for a sign that lifts a limit
// (an end, a higher speed: not one telling the driver to speed up early), a board up to BOARD_REACH m so, and past the
// end of its edge on the one track that goes on there (_spanPast); right of the tram's clearance (src/tram.js
// tramClearance, the track's radius there from its own line) and its half width, out of the current collector's path,
// its top HANG_TOP m over the rails, on a rod up to the span, its pole hidden; there it is seen over the trees that stand
// beside the street (the user, 2026-12-14: "hang them from wire"). With no span near, on its pole STAND m right of the
// track. The distant signals hang alike. The entry signal stands low by the rail, the marker on the wire. Not as the line
// game: no kerb is looked for (the city's ride has no kerb line), nor a structure the span hangs under (the line game's
// `under`), and a board on a platform is not moved off it (the build's places do not step off platforms yet: #1057).
// But for `?gfx=nosigns` (#1521) the boards, the contact and radio signs and the number plates are src/signPlates.js's instead
// (`plates`), in two draw calls: a record it takes over is `plated`, and `face` is what its plate shows.
import * as THREE from 'three';
import { settle, still } from './settle.js';
import { T3, tramClearance } from './tram.js';
import { endKey } from './trackGraph.js';
import { diagnosticBoards, signsAlong } from './edgeLimits.js';
import { speeds as postedAlong } from './edgeLists.js';
import {
  makeSpeedBoard, makeSpeedSign, makeContactSign, makeRadioSwitchSign, makeContactMarker, makeTramSignal,
  makeSwitchNumberPlate, makeCallSignal, makeEntrySignal, disposeModel, onePiece,
} from './models.js';

// m from the tram: a sign drawn within NEAR, taken away past AWAY (a 0.6 m board is 4 px wide 300 m off at 1080p)
const NEAR = 300, AWAY = 360;
const STAND = 2.6;      // m right of the track a sign stands (src/gameView.js _mount, where it finds no kerb nor span)
const ENTRY = 1.1;      // m right of the track the entry sleeper signal stands (src/gameView.js _speedSwitch)
const HEAD = 2.4;       // m right of the track a signal's head stands (src/cityDrive.js lookHeads)
const RADIO_BACK = 40;  // m before the fork the radio switch sign stands (src/gameView.js)
const DIAG_CLEAR = 20;  // m from a real board no diagnostic one stands (src/gameView.js _signs)
const SPAN_REACH = 16;  // m from its place a span a sign hangs from may cross (src/gameView.js _mount)
const BOARD_REACH = 30; // m a board may hang on the safe side of its place: a limit's board before its start, one that
                        // lifts a limit past it (as the line game's signal that must hang reaches, src/gameView.js); 246
                        // of the 294 boards hang so (2026-12-28: 228 over their own edge, 18 past its end), 206 within
                        // SPAN_REACH
const SPAN_SAME = 1.0;  // m along the track within which two supports' spans are one span (its two ends)
const HANG_TOP = 5.04;  // m over the rails a hung sign's top (src/gameView.js _mount)
const ROD = 1.25;       // m: the rod up to the span (src/gameView.js _mount), where the tile's own rope is not known
const ROD_MIN = 0.3;    // m of rod at least: under a lower rope (a structure's) the sign hangs lower
const RADIUS_SPAN = 6;  // m either side of a place its track's radius is read over
const HUNG = new Set(['board', 'contact', 'radio', 'plate', 'call', 'distant']);
const RELEASE = new Set(['end', 'higher', 'climbEnd', 'descentEnd', 'zoneEnd']); // (src/gameView.js)
const POSTED_STEP = 5;  // m between the posted speeds read along the route (src/edgeLists.js speeds)

// a sign taken away: its own geometry and materials freed (the faces' textures are shared: src/models.js cached, disposeModel)
const drop = disposeModel;

export class CityTrackSigns {
  // `graph`: src/trackGraph.js; `z(edge, m)`: the track's height (NaN where not known yet: the sign waits for the next
  // look); `limits`: data/city.limits.json; `switches`: data/city.placement.json `switches`; `radio`: the radio sets
  // the switches (the menu's automatic switches); `rope(x, y)`: the height of the
  // rope drawn there (src/tileObjects.js ropeOver); `top`: km/h, the car's top speed (a `higher` board's under it, as
  // src/edgeLimits.js signsAlong); `speeds`: data/city.speeds.json, or a promise of it (the diagnostic boards' posted
  // speeds; none without)
  constructor(graph, { z, limits = null, switches = [], radio = false, top = Math.round(T3.vMax * 3.6), speeds = null, supports = [], rope = () => null } = {}) {
    Object.assign(this, { graph, z, rope, radio, top, limits, runs: null });
    // the spans by edge: [{ m, left, right }], left and right of the edge's own way (a support's `side` +1: left)
    this.spans = new Map();
    for (const [, , , spans] of supports || []) {
      for (const [e, m, side] of spans) {
        const list = this.spans.get(e) ?? [];
        let sp = list.find((q) => Math.abs(q.m - m) <= SPAN_SAME);
        if (!sp) list.push((sp = { m, left: false, right: false }));
        if (side > 0) sp.left = true; else sp.right = true;
        this.spans.set(e, list);
      }
    }
    this.hung = 0; // (signs hung from a span, the rest on their poles: counts())
    this.posted = 0;
    Promise.resolve(speeds).then((f) => { if (f && f.graph === graph.build) this.runs = f.runs; }).catch(() => {});
    this.group = still(new THREE.Group());
    this.recs = []; // { id, kind, edge, m, dir, x, y, make }
    this.drawn = new Map(); // id -> its model
    this.plates = null; // (src/signPlates.js, but for gfx=nosigns)
    const add = (id, kind, at, dir, make, after = false, face = null) => {
      if (!at) return;
      const [x, y] = graph.pointAlong(at[0], 0, at[1]);
      this.recs.push({ id, kind, edge: at[0], m: at[1], dir, x, y, make, after, face });
    };
    // (the boards: their faces as src/edgeLimits.js signsAlong gives them)
    (limits?.signs || []).forEach((r, i) => {
      const face = { kind: r.kind };
      for (const k of ['v', 'digit', 'arrow', 'curve', 'permille']) if (r[k] !== undefined) face[k] = r[k];
      if (face.v !== undefined && face.kind === 'higher') face.v = Math.min(face.v, top);
      add(`sign:${i}`, 'board', r.at, r.dir, () => makeSpeedBoard({ s: 0, ...face }), RELEASE.has(r.kind), { ...face, fact: r.fact });
    });
    for (const rec of switches || []) {
      // (an element's way: the record's on its own edge; on an edge before it, the way towards the fork, the record
      // giving none: tools/city_placement.py walk_switches keeps [edge, m] alone)
      const way = (at) => (at && at[0] !== rec.at[0] ? this._toward(at, rec.at) : rec.dir);
      if (radio) { const at = this._back(rec.at, rec.dir, RADIO_BACK) ?? rec.contact; add(`${rec.id}:radio`, 'radio', at, way(at), makeRadioSwitchSign); }
      else if (rec.contact) {
        add(`${rec.id}:contact`, 'contact', rec.contact, way(rec.contact), makeContactSign);
        add(`${rec.id}:marker`, 'marker', rec.contact, way(rec.contact), makeContactMarker);
      }
      const sp = rec.speed;
      if (!sp) continue;
      add(`${rec.id}:plate`, 'plate', sp.plate, way(sp.plate), () => makeSwitchNumberPlate(sp.number), false, sp.number);
      add(`${rec.id}:call`, 'call', sp.call, way(sp.call), () => { const o = makeCallSignal(); o.userData.trunk = rec.trunk; return o; });
      add(`${rec.id}:entry`, 'entry', sp.entry, way(sp.entry), () => makeEntrySignal('go'));
    }
    this.distants = still(new THREE.Group()); // the route's distant signals: { sig, mesh } in `dist`
    this.dist = [];
    this.routeSigs = null;
    // the route's diagnostic boards, in the world only with F8's overlay: hidden there, a run's 700 boards were walked every
    // frame for their matrices all the same, most of the scene's nodes on an open stretch (#908)
    this.diag = still(new THREE.Group());
    this.diag.visible = false;
    this.diagMade = null; // (the lists' `made` they were made for)
    this.diagBoards = []; // { s, v } along the route
    this.group.add(this.distants);
  }

  // [edge, m] `back` m before `at` along its edge the way `dir`, or null off the edge
  _back(at, dir, back) {
    const m = at[1] - back * dir;
    return m >= 0 && m <= this.graph.length[at[0]] ? [at[0], m] : null;
  }

  // the way (1 or -1) along `at`'s edge that leads nearer the place `to` ([edge, m])
  _toward(at, to) {
    const g = this.graph, L = g.length[at[0]], [tx, ty] = g.pointAlong(to[0], 0, to[1]);
    const d = (m) => { const p = g.pointAlong(at[0], 0, Math.max(0, Math.min(L, m))); return Math.hypot(p[0] - tx, p[1] - ty); };
    return d(at[1] + 5) <= d(at[1] - 5) ? 1 : -1;
  }

  // the signs within NEAR m of (x, y) made, those past AWAY m taken away
  look(x, y) {
    this.plates?.look(x, y);
    for (const r of this.recs) {
      if (r.plated && !this.drawn.has(r.id)) continue;
      const d = Math.hypot(r.x - x, r.y - y), have = this.drawn.get(r.id);
      // (one hung before its tile was held: again, from the rope the tile draws)
      const again = !r.plated && have?.userData.ropeless && this.rope(have.position.x, -have.position.z) !== undefined;
      if (again) this.hung--;
      if (have && (r.plated || d > AWAY || again)) { this.group.remove(have); drop(have); this.drawn.delete(r.id); }
      if (have && !again || r.plated || d > NEAR) continue;
      const o = this._make(r);
      if (o) { onePiece(o); this.group.add(settle(o)); this.drawn.set(r.id, o); }
    }
  }

  _make(r) {
    const o = r.make();
    o.userData.trackSign = r.kind;
    return this._stand(o, r.edge, r.m, r.dir, r.kind, r.after) ? o : null;
  }

  // the point and heading (the way `dir`) of the track at [edge, m]
  _at(e, m, dir) {
    const g = this.graph, L = g.length[e], p = g.pointAlong(e, 0, Math.max(0, Math.min(L, m)));
    const a = g.pointAlong(e, 0, Math.max(0, Math.min(L, m - 1))), b = g.pointAlong(e, 0, Math.max(0, Math.min(L, m + 1)));
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return { x: p[0], y: p[1], hx: (b[0] - a[0]) / l * dir, hy: (b[1] - a[1]) / l * dir };
  }

  // the track's radius at [edge, m] (m), from its line RADIUS_SPAN m either side (a straight: Infinity)
  _radius(e, m) {
    const g = this.graph, L = g.length[e], at = (t) => g.pointAlong(e, 0, Math.max(0, Math.min(L, t)));
    const [a, b, c] = [at(m - RADIUS_SPAN), at(m), at(m + RADIUS_SPAN)];
    const ab = Math.hypot(b[0] - a[0], b[1] - a[1]), bc = Math.hypot(c[0] - b[0], c[1] - b[1]), ca = Math.hypot(a[0] - c[0], a[1] - c[1]);
    const cross = Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
    return cross < 1e-6 ? Infinity : (ab * bc * ca) / (2 * cross);
  }

  // The span a sign at [e, m] read the way `dir` hangs from (src/gameView.js _mount), or null: a cross-span or one from
  // a support on its right, the nearest before it within `reach` m (past it for one that lifts a limit, `after`) or
  // within 2 m the other way; with none over its own edge, the first past the edge's end (_spanPast: { e, m, dir })
  _span(e, m, dir, after, reach = SPAN_REACH) {
    const ok = (q) => { const d = (q.m - m) * dir; return after ? d >= -2 && d <= reach : d <= 2 && d >= -reach; };
    const list = (this.spans.get(e) || []).filter((q) => (q.left && q.right || (dir > 0 ? q.right : q.left)) && ok(q));
    return list.reduce((best, q) => (!best || Math.abs(q.m - m) < Math.abs(best.m - m) ? q : best), null)
      ?? this._spanPast(e, m, dir, after, reach);
  }

  // The span past the end of the place's edge, on the side a sign may hang (before it, past it for `after`): over what is
  // left of `reach` there, on the one track that goes on from that end (src/trackGraph.js next: a fork's trunk before
  // its legs, the track two legs become; null where the tracks part that way: no telling whose sign it would be), the
  // first from the node, as { e, m, dir: the way the sign is read on that edge }. Before, a sign looked along its own
  // edge alone: a board 0.6 m past a fork found only the span the rule stood at the fork itself, and none where a
  // junction's web (tools/overhead_webs.py) has its ropes over the trunk and over the legs, 3 to 8 m either side
  // (Prašný most, Nádraží Holešovice, Balabenka: 228 of 294 boards hung, 232 of 289 before the webs)
  _spanPast(e, m, dir, after, reach) {
    const g = this.graph, end = (after ? dir : -dir) > 0 ? 1 : 0, left = reach - (end ? g.length[e] - m : m);
    const on = left > 0 ? g.next(endKey(e, end)) : [];
    if (on.length !== 1 || on[0] >> 1 === e) return null;
    const f = on[0] >> 1, fromB = on[0] & 1, way = (fromB ? -1 : 1) * (after ? 1 : -1);
    let best = null;
    for (const q of this.spans.get(f) || []) {
      const far = fromB ? g.length[f] - q.m : q.m;
      if (far > left || !(q.left && q.right || (way > 0 ? q.right : q.left)) || (best && far >= best.far)) continue;
      best = { e: f, m: q.m, dir: way, far };
    }
    return best;
  }

  // Stand `o` for a place [e, m] read the way `dir` (a sign of `kind`): hung from a span where one is near (HUNG kinds),
  // else beside the track. False where the track's height is not known yet (the next look makes it)
  _stand(o, e, m, dir, kind, after = false) {
    const ud = o.userData, reach = kind === 'board' ? BOARD_REACH : SPAN_REACH;
    const span = HUNG.has(kind) && ud.boardTop !== undefined ? this._span(e, m, dir, after, reach) : null;
    if (span?.e !== undefined) ({ e, dir } = span); // (a span past its edge's end: on that edge, the way read there)
    const at = span ? span.m : m, zt = this.z(e, at);
    if (!Number.isFinite(zt)) return false;
    const q = this._at(e, at, dir);
    o.rotation.y = Math.atan2(-q.hx, q.hy);
    if (span) {
      // (right of the tram's clearance in the curve there and of its own half width: out of the collector's path)
      if (ud.pole) ud.pole.visible = false;
      const box = new THREE.Box3().setFromObject(o), half = Math.max(0.2, (box.max.x - box.min.x) / 2);
      const lat = -(tramClearance({ radiusAt: () => this._radius(e, at) }, 0) + half);
      const x = q.x - q.hy * lat, y = q.y + q.hx * lat, rope = this.rope(x, y);
      const top = Math.min(HANG_TOP, (rope ?? Infinity) - zt - ROD_MIN), h = rope ? rope - zt - top : ROD;
      o.position.set(x, zt + top - ud.boardTop, -y);
      const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, h, 4), new THREE.MeshLambertMaterial({ color: 0x333333 }));
      rod.position.y = ud.boardTop + h / 2;
      o.add(rod);
      Object.assign(ud, { hung: true, ropeless: rope === undefined, rod: h });
      this.hung++;
      return true;
    }
    const lat = kind === 'marker' ? 0 : kind === 'entry' ? -ENTRY : kind === 'distant' ? -HEAD : -STAND;
    // (a marker's own height is over the rails: src/models.js makeContactMarker)
    o.position.set(q.x - q.hy * lat, zt + (kind === 'marker' ? o.position.y : 0), -(q.y + q.hx * lat));
    if (HUNG.has(kind)) this.posted++;
    return true;
  }

  // The ride's route's distant signals (made again where its signals are another list: src/rideGame.js _signals), each
  // showing its main signal's go or stop; and the speed switches' call signals lit the way registered (`fast`: by
  // trunk, { call, callUntil }, src/rideGame.js; none before #380)
  update(game, ride, lists = null, debug = false) {
    this._diag(ride, lists, debug);
    this.plates?.update(ride, debug);
    const sigs = game?.signals || [];
    if (sigs !== this.routeSigs) {
      this.routeSigs = sigs;
      for (const { mesh } of this.dist) { this.distants.remove(mesh); drop(mesh); }
      this.dist = [];
      const seen = new Set();
      for (const sig of sigs) {
        if (sig.distant == null || seen.has(sig.key)) continue;
        seen.add(sig.key);
        const mesh = makeTramSignal({ distant: true }), at = this._onEdge(ride.route.pieces, sig.distant);
        if (!at || !this._stand(mesh, at[0], at[1], at[2], 'distant')) {
          const o = ride.offset(sig.distant, -HEAD);
          mesh.position.set(o.x, o.z, -o.y);
          mesh.rotation.y = Math.atan2(-o.hx, o.hy);
        }
        onePiece(mesh);
        this.distants.add(settle(mesh));
        this.dist.push({ sig, mesh });
      }
    }
    for (const { sig, mesh } of this.dist) mesh.userData.set(sig.state === 'go' ? 'go' : 'stop', { goDir: 'straight' });
    const fast = game?.fast;
    for (const o of this.drawn.values()) {
      if (o.userData.trackSign !== 'call' || !o.userData.set) continue;
      const st = fast?.get(o.userData.trunk);
      o.userData.set(st && st.callUntil > game.clock ? st.call : 'none');
    }
  }

  // [edge, m, dir] of route s on the route's pieces ({ edge, dir, from, to, s0, s1 }), or null
  _onEdge(pieces, s) {
    for (const p of pieces) {
      if (s < p.s0 || s > p.s1) continue;
      const k = p.s1 > p.s0 ? (s - p.s0) / (p.s1 - p.s0) : 0;
      return [p.edge, p.from + (p.to - p.from) * k, p.dir > 0 ? 1 : -1];
    }
    return null;
  }

  // the route's diagnostic boards, made again where its lists are (src/rideLists.js `made`), shown while `debug`
  _diag(ride, lists, debug) {
    if (this.diag.visible !== !!debug) { this.diag.visible = !!debug; if (debug) this.group.add(this.diag); else this.group.remove(this.diag); }
    if (!lists?.lim || !this.runs || !this.limits || lists.made !== ride.made || this.diagMade === lists.made) return;
    this.diagMade = lists.made;
    for (const o of [...this.diag.children]) { this.diag.remove(o); drop(o); }
    const pieces = ride.route.pieces, top = this.top;
    const posted = postedAlong(pieces, this.runs, Math.ceil(ride.route.length / POSTED_STEP) + 1, POSTED_STEP);
    const plan = signsAlong(this.limits.signs, pieces, { top });
    this.diagBoards = diagnosticBoards(lists.lim, (s) => Math.min(posted[Math.floor(s / POSTED_STEP)] || 50, top), plan)
      .filter((b) => !plan.some((g) => Math.abs(g.s - b.s) < DIAG_CLEAR));
    for (const b of this.diagBoards) {
      const o = makeSpeedSign(b.v), q = ride.offset(b.s, -STAND);
      o.position.set(q.x, q.z, -q.y);
      o.rotation.y = Math.atan2(-q.hx, q.hy);
      o.userData.diagnostic = true;
      this.diag.add(settle(o));
    }
  }

  // of each hung kind's records, how many find a span to hang from (for the page's test): { kind: [hung, records] }
  spanned() {
    const out = {};
    for (const r of this.recs) {
      if (!HUNG.has(r.kind)) continue;
      const c = (out[r.kind] ||= [0, 0]);
      c[1]++;
      if (this._span(r.edge, r.m, r.dir, r.after, r.kind === 'board' ? BOARD_REACH : SPAN_REACH)) c[0]++;
    }
    return out;
  }

  // what is drawn, by kind, and the records by kind (for the page's test): { drawn: {kind: n}, records: {kind: n},
  // distants, diagnostic: the route's diagnostic boards, diagShown }
  counts() {
    const drawn = {}, records = {};
    for (const r of this.recs) records[r.kind] = (records[r.kind] || 0) + 1;
    for (const o of this.drawn.values()) drawn[o.userData.trackSign] = (drawn[o.userData.trackSign] || 0) + 1;
    return { drawn, records, distants: this.dist.length, diagnostic: this.diag.children.length, diagShown: this.diag.visible, hung: this.hung, posted: this.posted };
  }
}
