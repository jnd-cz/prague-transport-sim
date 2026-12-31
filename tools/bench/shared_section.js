// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev check (not part of the game): the day's timetable trams round a shared section (a track two directions share,
// #1218: Letenská's at Malostranské náměstí), run for hours without drawing, and what its controller cost them. In the
// city's page (`?line=city`, after loading; the page's own trams are put away):
//   const { run } = await import('/tools/bench/shared_section.js'); await run({ from: 7 * 3600, to: 9 * 3600 })
// opts: `from`, `to` (s of the service day), `seed`, `junction` (src/junction.js Junction's options: `sections: false`
// runs the place without its controller, on the trams' right of way alone), `section` (its id; the first by default).
// Per way through the section (`ways`, each named by its entry head): `trams` that went through, their `added` s
// behind the timetable between ZONE m before the section and its far end (mean, the worst), `stood` s under 0.1 m/s
// there by what held them (signal, tram, cross, switch), `queue` the most trams standing before the entry at once,
// `waits` the s they stood at the entry head by what the controller did then: `taken` (the other way's tram in the
// section), `otherOpen` (the other way's go or warning, nobody in), `changing` (its own go on the way), else the
// stage that ran (`stage N`); `inSection` the s they stood in the section at a head past it, `headBefore` at a head of the junction before (more
// than 120 m back), `otherHead` at any other.
// Besides: `both` the s trams of the two ways had their bodies in the section together (the controller's whole point:
// 0), `busy` the share of the time a tram was in it, `lateMax` the most a tram near was behind its timetable and
// `stuck` the longest any stood still (not at a stop of its timetable), `goes` each entry group's goes and their mean
// length, `redRuns` heads passed at stop.
import { CityJunctions } from '../../src/cityJunctions.js';
import { CityTrams } from '../../src/cityTrams.js';

const ZONE = 400;   // m before the section a tram's time is read from
const DT = 0.1;

export async function run({ from = 7 * 3600, to = 9 * 3600, seed = 1, junction = {}, section = null, warm = 300 } = {}) {
  const A = window.ride, g = A.ride.graph;
  if (!A.trams) throw new Error('no timetable trams on this page');
  A.paused = true;
  for (const [v, n] of [...A.trams.near]) A.trams._drop(v, n);   // (their switch locks let go)
  const j = async (u) => (await fetch(u)).json();
  const [file, placement] = await Promise.all(['junctions', 'placement'].map((n) => j(`/data/city.${n}.json`)));
  const rec = file.junctions.find((r) => r.sections?.some((s) => !section || s.id === section));
  if (!rec) throw new Error('no shared section in data/city.junctions.json');
  const sec = rec.sections.find((s) => !section || s.id === section);
  const J = new CityJunctions(file, placement, g, seed, junction);
  const T = new CityTrams(A.trams.fleet, g, () => 0, { add() {}, remove() {} }, A.trams.length, { junctions: J, player: null });
  // (the middle of the section: the place the trams are kept round)
  const [e0, , m0, m1] = sec.ways[0], [cx, cy] = g.pointAlong(e0, 0, (m0 + m1) / 2);
  const ways = sec.ways.map((w, k) => ({ w, g: sec.groups[k], trams: 0, added: [], stood: {}, waits: {}, queue: 0, goes: 0, goS: 0, open: null }));
  const seen = new Map();   // vehicle -> { k, sIn, sOut, R, late0, done }
  const res = { section: sec.id, ctl: rec.ctl, from, to, both: 0, busy: 0, lateMax: 0, latest: null, stuck: 0, stuckWho: null, nearMax: 0, secs: 0 };
  const where = (v, n) => {
    let m = seen.get(v);
    if (m && m.R === n.R) return m;
    const along = J.bind(n.R).along;
    m = { R: n.R, k: -1 };
    ways.forEach(({ w }, k) => {
      const a = along.sOf(w[0], w[2], w[1]), b = along.sOf(w[0], w[3], w[1]);
      if (a !== null && b !== null && b > a) Object.assign(m, { k, sIn: a, sOut: b, late0: null, done: false });
    });
    seen.set(v, m);
    return m;
  };
  const still = new Map();
  let t = from - warm;
  J.look(cx, cy);
  for (; t < to; t += DT) {
    if (Math.round(t / DT) % 5 === 0) J.look(cx, cy);
    J.step(DT);
    T.step(t, cx, cy);
    if (t < from) continue;
    res.secs += DT;
    const inside = [0, 0], queue = [0, 0];
    res.nearMax = Math.max(res.nearMax, T.near.size);
    for (const [v, n] of T.near) {
      const m = where(v, n), s = n.place.s, l = n.place.length, name = `${v.line}/${v.run}`;
      if (n.late > res.lateMax) { res.lateMax = n.late; res.latest = `${name} ${n.move.kind}, held by ${n.why}`; }
      // (standing with nothing of its timetable to wait for)
      if (n.v < 0.05 && n.why) { const x = (still.get(v) ?? 0) + DT; still.set(v, x); if (x > res.stuck) { res.stuck = x; res.stuckWho = `${name} by ${n.why} at ${Math.round(t)}`; } } else still.delete(v);
      if (m.k < 0) continue;
      const W = ways[m.k];
      if (s > m.sIn && s - l < m.sOut) inside[m.k]++;
      if (m.done || s < m.sIn - ZONE) continue;
      if (m.late0 === null) m.late0 = n.late;
      if (s - l >= m.sOut) { m.done = true; W.trams++; W.added.push(n.late - m.late0); continue; }
      if (n.v < 0.1 && n.why) {
        W.stood[n.why] = (W.stood[n.why] ?? 0) + DT;
        if (s <= m.sIn) queue[m.k]++;
        const c = J.ctl.get(rec.ctl);
        if (n.why === 'signal' && n.by?.g !== W.g) { const k2 = s > m.sIn ? 'inSection' : s > m.sIn - 120 ? 'otherHead' : 'headBefore'; W.waits[k2] = (W.waits[k2] ?? 0) + DT; }
        if (n.why === 'signal' && n.by?.g === W.g && c) {
          const C = c.J, o = C.sect.get(W.g);
          const what = o === undefined ? 'none' : C.inside.get(o).length ? 'taken' : C.open(o) ? 'otherOpen' : C.starting.has(W.g) ? 'changing' : `stage ${C.stage + 1}${C.next !== null ? `>${C.next + 1}` : ''}`;
          W.waits[what] = (W.waits[what] ?? 0) + DT;
        }
      }
    }
    if (inside[0] && inside[1]) res.both += DT;
    if (inside[0] || inside[1]) res.busy += DT;
    const c = J.ctl.get(rec.ctl);
    ways.forEach((W, k) => {
      W.queue = Math.max(W.queue, queue[k]);
      const open = !!c && c.J.toGo(W.g) === 0;
      if (open && W.open === null) { W.open = t; W.goes++; }
      if (!open && W.open !== null) { W.goS += t - W.open; W.open = null; }
    });
  }
  for (const [v, n] of [...T.near]) T._drop(v, n);
  const r1 = (x) => Math.round(x * 10) / 10;
  res.ways = ways.map((W) => ({ head: W.g, trams: W.trams, addedMean: r1(W.added.reduce((a, b) => a + b, 0) / (W.added.length || 1)),
    addedMax: r1(Math.max(0, ...W.added)), addedSum: r1(W.added.reduce((a, b) => a + b, 0)),
    stood: Object.fromEntries(Object.entries(W.stood).map(([k, x]) => [k, Math.round(x)])),
    waits: Object.fromEntries(Object.entries(W.waits).map(([k, x]) => [k, Math.round(x)])), queue: W.queue, goes: W.goes, goMean: r1(W.goS / (W.goes || 1)) }));
  const C0 = J.ctl.get(rec.ctl)?.J;
  if (C0) res.stages = C0.stages.map((st) => st.groups.map((id) => (C0.sect.has(id) ? `ENTRY ${id}` : id.split('@')[0].slice(0, 14))).join(', '));
  Object.assign(res, { both: r1(res.both), busy: r1(res.busy / res.secs), lateMax: Math.round(res.lateMax), stuck: Math.round(res.stuck), secs: Math.round(res.secs), redRuns: T.redRuns.length });
  return res;
}
