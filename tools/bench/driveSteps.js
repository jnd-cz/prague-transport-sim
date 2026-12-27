// SPDX-License-Identifier: AGPL-3.0-or-later
// Dev helper (not part of the game): a drive's state step by step, so that two versions' drives of one seed can be laid
// side by side (#1442). A watcher of the drive (tools/bench/u3.js `also`): it only reads, so the run is the check's.
// tools/first_difference.py serves this very file to both versions' pages (an older one has none) and compares the records.
//
// What it keeps:
// - of every step, one number per kind (KINDS): a hash of the kind's rows. Two drives alike have the same numbers; the first
//   step where one differs is where they part;
// - of every stop our tram stands at how far short of its point, and what stands before it then (as tools/bench/stops.js);
// - of every TRACE-th step our tram and the autopilot as they are: { k, s, v, notch, why, stopAt, vt, aNeed };
// - of the steps in `windows` ([[from, to], ...]) the rows themselves, and each draw from the two streams of random numbers
//   (the traffic's, the game's) with its value and who drew;
// - every `every` steps (0: none) the rows too, for drives whose data differ (compared with a tolerance).
//
// A row is an array: its key first, then the kind's FIELDS (tools/first_difference.py names them). Lengths in m, speeds in m/s.
export const KINDS = ['draws', 'walkers', 'cars', 'trams', 'signals', 'passengers', 'pilot', 'tram'];
const TRACE = 3;
const r4 = (v) => (typeof v === 'number' && Number.isFinite(v) ? Math.round(v * 1e4) / 1e4 : v ?? null);

// FNV-1a over 32-bit words; a word of a text from its characters, once per text
const texts = new Map();
const text = (t) => {
  let h = texts.get(t);
  if (h === undefined) {
    h = 0x811c9dc5;
    for (let i = 0; i < t.length; i++) h = Math.imul(h ^ t.charCodeAt(i), 0x01000193);
    texts.set(t, h);
  }
  return h;
};
const word = (v) => (typeof v === 'number' ? Math.round(v * 1e4) | 0 : v === null || v === undefined ? 0x5bd1e995 : v === true ? 1 : v === false ? 2 : text(String(v)));
const hash = (rows) => {
  let h = 0x811c9dc5;
  for (const r of rows) for (const v of r) h = Math.imul(h ^ word(v), 0x01000193);
  return h >>> 0;
};

// who drew: the functions on the stack above the stream, the nearest three (names, not lines: a line moves with any edit)
const drawer = () => (new Error().stack || '').split('\n').slice(3, 6).map((l) => (l.match(/at (?:async )?(?:new )?([\w$.<>]+) /)?.[1] ?? '?').replace(/^.*\./, '')).join(' < ');

export function driveSteps({ windows = [], every = 0, poke = -1 } = {}) {
  return (game, T) => {
    const ours = game.tram, pilot = game.pilot, out = { kinds: KINDS, clock0: game.clock, steps: KINDS.map(() => []), trace: [], stops: [], windows: {}, samples: [] };
    const stood = new Set();
    let k = 0, last = null, draws = [], counts = [0, 0];
    const inside = () => windows.some(([a, b]) => k >= a && k <= b);
    const wrap = (o, name, i) => {
      const f = o[name];
      if (typeof f !== 'function') return;
      o[name] = () => { const v = f(); counts[i]++; if (inside()) draws.push([`${name === 'rand' && o === T ? 'traffic' : 'game'}`, r4(v), drawer()]); return v; };
    };
    wrap(T, 'rand', 0);
    if (game.rand) wrap(game, 'rand', 1);
    if (pilot) { const step = pilot.step.bind(pilot); pilot.step = (g, dt) => (last = step(g, dt)); }

    const walkName = (w) => (w ? (w.edge !== undefined ? `${w.edge}@${w.p0 ?? 0}${w.tile ? `/${w.tile}` : ''}` : `${w.id ?? w.name ?? '?'}`) : null);
    const name = (a) => {
      if (!a) return null;
      if (a === ours) return 'our tram';
      if (a.kind === 'road') return `car ${a.id}`;
      if (a.walk !== undefined) return `walker ${T.slots.indexOf(a)}`;
      return `tram ${a.id ?? '?'}`;
    };
    const read = {
      draws: () => [['draws', counts[0], counts[1]]],
      walkers: () => {
        const rows = [], slots = T.slots || [];
        for (let i = 0; i < slots.length; i++) {
          const w = slots[i];
          if (w) rows.push([i, r4(w.x), r4(w.y), r4(w.s), r4(w.v), w.dir ?? null, walkName(w.walk), w.why ?? null, name(w.waitFor), !!w.waitKerb]);
        }
        return rows;
      },
      cars: () => {
        const rows = [];
        for (let i = 0; i < T.cars.length; i++) { // (a car just made has no number until the traffic's next step)
          const c = T.cars[i];
          if (c.active) rows.push([c.id ?? `new ${i}`, r4(c.pose?.x), r4(c.pose?.y), r4(c.s), r4(c.vNow ?? 0), c.conn ? `${c.conn.from?.id}>${c.conn.to?.id}` : c.lane?.id ?? null, c.why ?? null, name(c.waitFor), !!c.yielding]);
        }
        return rows;
      },
      trams: () => [...(T.ahead || []).map((a, i) => [`ahead ${a.id ?? i}`, a]), ...(T.oncoming || []).map((a, i) => [`oncoming ${a.id ?? i}`, a])]
        .map(([id, a]) => [id, r4(a.s), r4(a.v ?? 0), a.stop?.why ?? null, name(a.waitFor)]),
      signals: () => (game.signals || []).map((x) => [Math.round(x.s * 10) / 10, x.state ?? null, r4(x.t)]),
      passengers: () => {
        const st = game.stops?.[game.nextStop];
        return [['passengers', game.nextStop ?? null, st?.waiting ?? null, st?.alight ?? null, game.pax?.aboard ?? null, game.doorState ?? null]];
      },
      pilot: () => [['pilot', pilot?.stopWhy ?? null, r4(pilot?.stopAtS), r4(last?.vt), r4(last?.aNeed), !!pilot?.input?.sand]],
      tram: () => [['our tram', r4(ours.s), r4(ours.v), ours.notch ?? null]],
    };
    const all = () => Object.fromEntries(KINDS.map((kind) => [kind, read[kind]()]));
    return {
      before() { draws = []; if (k === poke) T.rand(); return null; },
      after() {
        KINDS.forEach((kind, i) => out.steps[i].push(hash(read[kind]())));
        if (k % TRACE === 0) out.trace.push([k, r4(ours.s), r4(ours.v), ours.notch ?? null, pilot?.stopWhy ?? null, r4(pilot?.stopAtS), r4(last?.vt), r4(last?.aNeed)]);
        const st = game.stops?.[game.nextStop];
        if (st && !stood.has(st) && ours.v < 0.05 && game._atStop?.(st)) { // (as it comes to stand: a tram before it may go before the doors open)
          stood.add(st);
          const gap = game.tramAheadGap?.(), near = (c) => c.s > ours.s && c.s - ours.s < 12;
          out.stops.push({ stop: st.name, s: Math.round(st.target), err: Math.round((st.target - ours.s) * 100) / 100,
            behind: gap != null && gap < 12 ? 'tram' : [...(game.carsOnTrack || []), ...(game.carsCrossing || [])].some(near) ? 'car' : null });
        }
        if (inside()) out.windows[k] = { ...all(), drawn: draws };
        if (every && k % every === 0) out.samples.push([k, all()]);
        k++;
      },
      result() { return out; },
    };
  };
}
