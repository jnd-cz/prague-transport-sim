// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev helper (not part of the game): one place watched over a run (#1338). Every `every` s of the game's clock, each
// car, walker and tram within `r` m of (x, y): where it is, on which lane and how far before the lane's end, its speed,
// why it stands and for whom, and the head of the chain it stands in; and the aspect of each light of a lane ending
// there. A watcher of the drive (tools/bench/u3.js `also`): it only reads, so the run is the check's (a replay's state
// holds, tools/test_repeat.py). tools/place_watch.py runs it headless and draws the record; the page's F8 starts it
// live with a click (src/debugOverlay.js).
//
// The record: { at: [x, y], r, every, samples: [{ t, s, cars, walkers, trams, lights }] }, t the run's game seconds,
// s our tram's place along the route; cars [id, lane, toEnd, v, why, for, head kind, head why, chain length] with lane
// the lane's id (-1 inside a junction), toEnd the metres before the lane's end; walkers [slot, x, y, v, why];
// trams [id, x, y, v, why] (ours 'ours'); lights { 'lane id': aspect }.
import { chainHead, kindOf, whyOf, speedOf } from '../../src/waits.js';

const r1 = (v) => Math.round(v * 10) / 10;

// the name of an agent as the waits' reports give it (src/traffic.js)
function nameOf(a, ours, T) {
  if (!a) return null;
  const k = kindOf(a, ours);
  return k === 'car' ? `car${a.id}` : k === 'walker' ? `walker${T.slots.indexOf(a)}` : k === 'tram' ? `tram${a.id}` : k;
}

export function placeWatch({ x, y, r = 60, every = 0.5, from = -Infinity, to = Infinity } = {}) {
  return (game, T) => {
    const out = { at: [x, y], r, every, samples: [] }, r2 = r * r, ours = game.tram;
    let t0 = null, next = -Infinity;
    const near = (px, py) => (px - x) * (px - x) + (py - y) * (py - y) <= r2;
    const tramAt = (route, s) => { const q = route?.at?.(s); return q ? [q.x, q.y] : null; };
    return {
      before() { return null; },
      after() {
        if (t0 === null) t0 = game.clock;
        const t = game.clock - t0;
        if (t < next || ours.s < from || ours.s > to) return;
        next = t + every;
        const S = { t: r1(t), s: Math.round(ours.s), cars: [], walkers: [], trams: [], lights: {} };
        for (const c of T.cars) {
          if (!c.active || c.kind !== 'road' || !c.pose || !near(c.pose.x, c.pose.y)) continue;
          const h = c.waitFor ? chainHead(c, ours) : null;
          S.cars.push([c.id, c.conn ? -1 : c.lane?.id ?? -1, r1(c.toEnd ?? 0), r1(speedOf(c, ours)), whyOf(c, ours), nameOf(c.waitFor, ours, T),
            h ? (h.circle ? 'circle' : h.kind) : null, h ? h.why : null, h ? h.length : 0]);
        }
        (T.slots || []).forEach((w, i) => {
          if (w && w.x !== undefined && near(w.x, w.y)) S.walkers.push([i, r1(w.x), r1(w.y), r1(speedOf(w, ours)), whyOf(w, ours)]);
        });
        const trams = [[ours, game.route, 'ours'], ...(T.ahead || []).map((a) => [a, T.route]), ...(T.oncoming || []).map((a) => [a, T.back])];
        for (const [a, route, id] of trams) {
          const p = tramAt(route, a.s);
          if (p && near(p[0], p[1])) S.trams.push([id ?? a.id, r1(p[0]), r1(p[1]), r1(speedOf(a, ours)), whyOf(a, ours)]);
        }
        for (const l of T.lightLanes || []) {
          const q = l.path.at(Math.max(0, l.path.length - (l.light.back || 0)));
          if (near(q.x, q.y)) S.lights[l.id] = T.lightAspect(l.light);
        }
        out.samples.push(S);
      },
      result() { return out; },
    };
  };
}

// the lanes through the place: for each, its id, its road's name where it has one and its end (x, y), from the traffic
export function lanesOf(T, ids) {
  return [...ids].map((id) => {
    const l = T.laneList[id], q = l?.path.at(l.path.length);
    return l ? { id, road: l.road?.name ?? l.road?.id ?? null, end: q ? [r1(q.x), r1(q.y)] : null, length: r1(l.path.length), light: !!l.light } : { id };
  });
}

// ------------------------------------------------------------------------------------------------- the picture
// The record as an SVG picture (tools/place_watch.py writes it; F8's place watch shows it): per lane ending in the place,
// the most used first, a time-distance strip (each car a dot at its metres before the lane's end, coloured by its speed:
// red standing, orange crawling, yellow slow, green going), a bar under it by what heads the queue standing nearest the
// lane's end, and over it the lane's light where it has one; then the cars in the junction, the walkers and the trams
// over time.
const SPEED = [[0.3, '#d62728'], [3, '#ff7f0e'], [8, '#e5c400'], [1e9, '#2ca02c']];
const HEAD = { light: '#d62728', car: '#7f7f7f', walker: '#1f77b4', tram: '#9467bd', 'our tram': '#000000', circle: '#e377c2' };
const ASPECT = { green: '#2ca02c', amber: '#ff7f0e', redamber: '#ff7f0e', red: '#d62728' };
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// per lane id: [t, standing cars, what heads the one standing nearest the lane's end] per sample
export function queues(rec) {
  const out = new Map();
  for (const S of rec.samples) {
    const per = new Map();
    for (const c of S.cars) if (c[1] >= 0) { if (!per.has(c[1])) per.set(c[1], []); per.get(c[1]).push(c); }
    for (const [lane, cs] of per) {
      const st = cs.filter((c) => c[3] < STAND), first = st.length ? st.reduce((a, b) => (a[2] <= b[2] ? a : b)) : null;
      if (!out.has(lane)) out.set(lane, []);
      out.get(lane).push([S.t, st.length, first ? first[6] || first[4] : null]);
    }
  }
  return out;
}
const STAND = 0.3;

export function drawSvg(rec, title, { width = 1200, lanes: most = 10 } = {}) {
  const W = width, LEFT = 170, STRIP = 90, BAR = 6, GAP = 26, S0 = rec.samples;
  if (!S0.length) return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="60" font-family="sans-serif"><text x="10" y="30">${esc(title)}: nothing came within ${rec.r} m</text></svg>`;
  const t0 = S0[0].t, t1 = Math.max(S0[S0.length - 1].t, t0 + 1), X = (t) => LEFT + ((t - t0) / (t1 - t0)) * (W - LEFT - 20);
  const wide = (t) => Math.max(1, X(t + rec.every) - X(t)).toFixed(1);
  const counts = new Map();
  for (const S of S0) for (const c of S.cars) if (c[1] >= 0) counts.set(c[1], (counts.get(c[1]) || 0) + 1);
  const info = new Map((rec.lanes || []).map((L) => [L.id, L])), order = [...counts.keys()].sort((a, b) => counts.get(b) - counts.get(a)).slice(0, most);
  const Q = queues(rec), parts = [];
  let y = 50;
  parts.push(`<text x="10" y="20" font-size="15" font-weight="bold">${esc(title)}</text>`);
  parts.push(`<text x="10" y="38" font-size="11">t ${t0.toFixed(0)}-${t1.toFixed(0)} s of the run; our tram s ${S0[0].s}-${S0[S0.length - 1].s}; dots: red standing, orange &lt; 3 m/s, yellow &lt; 8, green; bar: what heads the queue (red light, grey car, blue walker, purple tram, black ours, pink circle); top bar: the lane's light</text>`);
  for (const lane of order) {
    const L = info.get(lane) || {};
    let top = 10;
    for (const S of S0) for (const c of S.cars) if (c[1] === lane && c[2] > top) top = c[2];
    top = Math.min(top, 200);
    const Y = (d) => (y + STRIP - (Math.min(d, top) / top) * STRIP).toFixed(1);
    parts.push(`<text x="10" y="${y + 14}" font-size="11">${esc(`lane ${lane}` + (L.road != null ? ` (${L.road})` : ''))}</text>`);
    parts.push(`<text x="10" y="${y + 28}" font-size="10" fill="#555">${top.toFixed(0)} m before its end</text>`);
    parts.push(`<rect x="${LEFT}" y="${y}" width="${W - LEFT - 20}" height="${STRIP}" fill="none" stroke="#bbb"/>`);
    for (const S of S0) {
      const a = S.lights[lane];
      if (a) parts.push(`<rect x="${X(S.t).toFixed(1)}" y="${y - BAR - 1}" width="${wide(S.t)}" height="${BAR}" fill="${ASPECT[a] || '#999'}"/>`);
      for (const c of S.cars) if (c[1] === lane) parts.push(`<circle cx="${X(S.t).toFixed(1)}" cy="${Y(c[2])}" r="1.6" fill="${SPEED.find(([lim]) => c[3] < lim)[1]}"/>`);
    }
    for (const [t, n, head] of Q.get(lane) || []) if (n && head) parts.push(`<rect x="${X(t).toFixed(1)}" y="${y + STRIP + 1}" width="${wide(t)}" height="${BAR}" fill="${HEAD[head] || '#bcbd22'}"/>`);
    y += STRIP + BAR + GAP;
  }
  const rows = [
    ['cars standing in the junction', (S) => S.cars.filter((c) => c[1] < 0 && c[3] < STAND).length, '#d62728'],
    ['cars in the junction', (S) => S.cars.filter((c) => c[1] < 0).length, '#7f7f7f'],
    ['walkers', (S) => S.walkers.length, '#1f77b4'],
    ['walkers standing', (S) => S.walkers.filter((w) => w[3] < STAND).length, '#17becf'],
    ["trams (ours, the timetable's)", (S) => S.trams.length, '#9467bd'],
  ];
  for (const [name, f, col] of rows) {
    const vals = S0.map((S) => [S.t, f(S)]), top = Math.max(1, ...vals.map((v) => v[1]));
    parts.push(`<text x="10" y="${y + 14}" font-size="11">${esc(name)}</text><text x="10" y="${y + 28}" font-size="10" fill="#555">up to ${top}</text>`);
    parts.push(`<rect x="${LEFT}" y="${y}" width="${W - LEFT - 20}" height="40" fill="none" stroke="#bbb"/>`);
    parts.push(`<polyline points="${vals.map(([t, v]) => `${X(t).toFixed(1)},${(y + 40 - (v / top) * 38).toFixed(1)}`).join(' ')}" fill="none" stroke="${col}" stroke-width="1.2"/>`);
    y += 40 + GAP;
  }
  for (let k = 0; k <= 5; k++) { const t = t0 + ((t1 - t0) * k) / 5; parts.push(`<text x="${X(t).toFixed(1)}" y="${y}" font-size="10" text-anchor="middle">${t.toFixed(0)} s</text>`); }
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${y + 20}" font-family="sans-serif">${parts.join('')}</svg>`;
}
