# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands on the track read along a route on the page (src/placementAlong.js, #32 step 2) against the tools'
reading and against the line files:

    python -P -E tools/test_placement_along.py           # the five lines, both directions
    python -P -E tools/test_placement_along.py 17

data/city.placement.json (tools/city_placement.py, #1025) is read along each line's route and opposite route
(data/lineN.json `route.path`, `.pathBack`):
- **the same as the tools:** the signal records the page reads (each with the way out or in its route takes) are
  tools/city_placement_check.py `walk_signals`'s on the same pieces, in the same order: id, rule and stop line; the
  facing switches' records (#1057) `walk_switches`'s: id and contact;
- **against the line file** (its own direction, printed, as #1026's check): the signals by their stop line within
  3 m and rule, the stops by name and stop point within 3 m (the line's beside its sign, else 6 m past its timetable point), the crossings within 1 m; the second direction's counts.

- **every head from every way it is passed (#1607):** each head in use of the file, on every way over the graph from
  its stop line (or one on a track that joins at its fork, `lines`), is on the route's list once, under the name its
  junction knows (data/city.junctions.json), the same records as the tools' again; a leg the build says has none
  (`none`) reads none;
- **every pass on a lap:** a route that comes round to a head again reads it at each pass as that stretch alone does.

Skipped where data/city.placement.json is not there (it is published with the batch's rebuild, #757).
"""
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading
import unittest
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves tools/ out)
from game_lines import LINES  # noqa: E402
PLACEMENT = os.path.join(ROOT, "data", "city.placement.json")

RUN = """async ([line, key]) => {
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const { PlacementAlong } = await import('/src/placementAlong.js');
  const graph = window.__graph ||= new TrackGraph(await (await fetch('/data/city.graph.json')).json());
  const pl = window.__placement ||= await (await fetch('/data/city.placement.json')).json();
  const data = await (await fetch(`/data/line${line}.json`)).json();
  const along = new PlacementAlong(new GraphRoute(graph, data.route[key]));
  return {
    records: along.signalRecords(pl.signals).map(({ r }) => [r.id, r.rule, r.at]),
    switches: along.switches(pl.switches || []).map((w) => [w.id, w.s, w.contact]),
    signals: along.signals(pl.signals), stops: along.stops(pl.stops), crossings: along.crossings(pl.crossings),
    roads: along.roads(pl.roads).length,
  };
}"""

# every head in use, on each way over the graph from 60 m before its stop line to 60 m or AHEAD pieces past it
WAYS = """async () => {
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const { PlacementAlong, AHEAD } = await import('/src/placementAlong.js');
  const j = async (u) => (await fetch(u)).json();
  const graph = new TrackGraph(await j('/data/city.graph.json'));
  const pl = await j('/data/city.placement.json'), file = await j('/data/city.junctions.json');
  const names = new Set(file.junctions.flatMap((r) => r.groups.filter((g) => g.kind === 'tram').flatMap((g) => g.heads)));
  const out = { heads: 0, ways: 0, byLine: 0, unlisted: 0, none: 0, missed: [], twice: [], unknown: [], routes: [] };
  for (const rec of pl.signals) {
    const key = `${String(rec.id).split('/').pop()}@${rec.at[0]}${rec.dir > 0 ? '+' : '-'}`;
    if (rec.drop || !names.has(key)) continue;
    out.heads++;
    for (const [e, m, d] of [[...rec.at, rec.dir], ...(rec.lines || [])]) {
      const L = graph.length[e], way = [[e, d, d > 0 ? Math.max(0, m - 60) : Math.min(L, m + 60), d > 0 ? L : 0]];
      const todo = [[way, d > 0 ? L - m : m]];
      while (todo.length) {
        const [w, r] = todo.pop(), last = w[w.length - 1], on = graph.next(last[0] * 2 + (last[1] > 0 ? 1 : 0));
        if (r < 60 && on.length && w.length <= AHEAD) {
          for (const k of on) { const x = k >> 1, l = graph.length[x]; todo.push([[...w, (k & 1) ? [x, -1, l, 0] : [x, 1, 0, l]], r + l]); }
          continue;
        }
        out.ways++;
        const along = new PlacementAlong(new GraphRoute(graph, w), { passes: true });
        const s = along.sOf(e, m, d), mine = along.signals([rec]);
        const entries = new Set(w.slice(1).map((p) => p[0] * 2 + (p[1] > 0 ? 0 : 1)));
        const none = (rec.ways || []).some((x) => x.none && entries.has(x.leg));
        if (!mine.length) { if (none) out.none++; else out.missed.push([key, w.map((p) => p[0])]); continue; }
        // (a way's own stop line may stand on: on the same track within the 60 m walked)
        if (mine.length > 1) out.twice.push([key, mine.map((x) => x.s), w.map((p) => p[0])]);
        if (mine.some((x) => !(x.s >= s - 25))) out.missed.push([key, 'behind', w.map((p) => p[0])]);
        if (mine.some((x) => !names.has(x.key))) out.unknown.push([key, mine[0].key]);
        if (mine[0].by === 'line') { out.byLine++; out.routes.push([w, along.signalRecords([rec]).map(({ r }) => [r.id, r.rule, r.at]), pl.signals.indexOf(rec)]); }
        if (mine[0].leg === 'unlisted') out.unlisted++;
      }
    }
  }
  return out;
}"""


# every head driven round and past its stop line again, by the shortest way back to it: straight round, and by each other
# track onto its s0's edge (that s0 passed without the line, the review of PR #1613); and its track the other way before
# or after it; then out by each way there is. Each
# pass of the line reads the head as that stretch of the route alone does
LAPS = """async () => {
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const { PlacementAlong } = await import('/src/placementAlong.js');
  const j = async (u) => (await fetch(u)).json();
  const graph = new TrackGraph(await j('/data/city.graph.json')), pl = await j('/data/city.placement.json');
  // (a track driven one way, by the edge end it is left at: edge * 2, and 1 from the edge's first node on)
  const end = (e, d) => e * 2 + (d > 0 ? 1 : 0), next = (k) => graph.next(k).map((q) => q ^ 1), long = (k) => graph.length[k >> 1];
  const piece = (k) => ((k & 1) ? [k >> 1, 1, 0, long(k)] : [k >> 1, -1, long(k), 0]);
  const before = new Map();
  for (let k = 0; k < graph.length.length * 2; k++) for (const q of next(k)) before.set(q, [...(before.get(q) || []), k]);
  const way = (a, b, most = 3000) => { // (the tracks after a, to b, the shortest)
    const got = new Map([[a, 0]]), from = new Map(), todo = [[0, a]];
    while (todo.length) {
      let i = 0; for (let n = 1; n < todo.length; n++) if (todo[n][0] < todo[i][0]) i = n;
      const [m, k] = todo.splice(i, 1)[0];
      if (m > most || (k !== a && m > got.get(k))) continue;
      for (const q of next(k)) {
        if (q === b) { const out = [b]; for (let x = k; x !== a; x = from.get(x)) out.unshift(x); return out; }
        if (!got.has(q) || m + long(q) < got.get(q)) { got.set(q, m + long(q)); from.set(q, k); todo.push([m + long(q), q]); }
      }
    }
    return null;
  };
  const on = (k, n) => { const out = []; while (out.length < n && next(k).length) out.push((k = next(k)[0])); return out; };
  const read = (ks, rec) => {
    const along = new PlacementAlong(new GraphRoute(graph, ks.map(piece)), { passes: true });
    return { along, sig: along.signals([rec]), at: [[...rec.at, rec.dir], ...(rec.lines || [])].flatMap(([e, m, d]) => along.passes(e, m, d)).sort((a, b) => a - b) };
  };
  const out = { heads: 0, laps: 0, detours: 0, back: 0, passes: 0, none: 0, bad: [] };
  for (const rec of pl.signals) {
    if (rec.drop) continue;
    const A = end(rec.at[0], rec.dir), round = way(A, A);
    const from = way(A ^ 1, A), to = way(A, A ^ 1); // (its track the other way before it, and after)
    const laps = [...(round ? [[A, ...round]] : []), ...(from ? [[A ^ 1, ...from]] : []), ...(to ? [[A, ...to]] : [])];
    if (laps.length) out.heads++;
    out.back += (from ? 1 : 0) + (to ? 1 : 0);
    if (round) for (const S of [end(rec.s0[0], 1), end(rec.s0[0], -1)]) {
      const home = S === A ? null : way(S, A);
      if (home) for (const P of before.get(S) || []) { const to = P === A ? null : way(A, P); if (to) { laps.push([A, ...to, S, ...home]); out.detours++; } }
    }
    for (const lap of laps) for (const q of next(lap[lap.length - 1])) {
      out.laps++;
      const ks = [...lap, q, ...on(q, 12)], all = read(ks, rec);
      for (const s of all.at) {
        out.passes++;
        // (the same stretch alone: from 6 tracks back, no further than the line's own passes before and after)
        const k = all.along.route.pieces.findIndex((p) => p.s0 - 1e-6 <= s && s <= p.s1 + 1e-6), own = ks[k];
        let a = k, b = k + 1; while (a > 0 && k - a < 6 && ks[a - 1] !== own) a--; while (b < ks.length && b - k <= 12 && ks[b] !== own) b++;
        const one = read(ks.slice(a, b), rec), off = all.along.route.pieces[a].s0, near = (l, x) => l.filter((y) => Math.abs(y.s - x) <= 100);
        const want = near(one.sig, s - off), have = near(all.sig, s);
        if (!want.length) out.none++;
        const say = (l, o) => l.map((x) => `${(x.s - o).toFixed(1)} ${x.goDir}`).join();
        if (say(want, 0) !== say(have, off)) out.bad.push([`${rec.id}@${rec.at[0]}`, s.toFixed(0), say(want, 0), say(have, off), ks.map((x) => x >> 1).join(' ')]);
      }
    }
  }
  return out;
}"""


def read(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def tool_records(pieces, signals):
    """tools/city_placement_check.py walk_signals on the route's pieces (s in the graph's metres: only the order and
    the records are compared)."""
    import city_placement as cp
    import city_placement_check as cpc
    w = cp.Walk.__new__(cp.Walk)
    w.pieces, s = [], 0.0
    for e, d, f, t, _, _ in pieces:
        w.pieces.append((e, d, f, t, s, s + abs(t - f)))
        s += abs(t - f)
    w.starts = [p[4] for p in w.pieces]
    w.on = defaultdict(list)
    for k, p in enumerate(w.pieces):
        w.on[(p[0], p[1])].append(k)
    return [[r["id"], r["rule"], list(r["at"])] for _, _, r in cpc.walk_signals(w, signals)]


def tool_switches(pieces, switches):
    """tools/city_placement_check.py walk_switches on the route's pieces: [id, s, contact's s] (s in the graph's metres,
    as the page's GraphRoute measures them)."""
    import city_placement_check as cpc
    w = walk_of(pieces)
    return [[r["id"], scaled(w, s), scaled(w, cpc.on_walk(w, r["contact"]))] for s, r in cpc.walk_switches(w, switches)]


def scaled(w, s):
    """A walk's s (its piece's s0 plus the edge metres in) as the page's GraphRoute gives it: the metres in scaled by
    the piece's (s1 - s0) / |to - from|, which the file's rounding leaves off 1 (0.04 m on a long piece of line 23)."""
    if s is None:
        return None
    for _, _, f, t, s0, s1 in w.pieces:
        if s0 - 1e-6 <= s <= s0 + abs(t - f) + 1e-6:
            return s0 + (s - s0) * ((s1 - s0) / abs(t - f) if abs(t - f) > 1e-9 else 1.0)
    return s


def walk_of(pieces):
    """The route's pieces as a walk, measured as the page's GraphRoute measures them: by the line file's s0/s1 where
    it has them (|to - from| summed drifts from those by the file's rounding, 0.1 m over line 9's 20 km)."""
    import city_placement as cp
    w = cp.Walk.__new__(cp.Walk)
    w.pieces, s = [], 0.0
    for e, d, f, t, s0, s1 in pieces:
        if s0 is None:
            s0, s1 = s, s + abs(t - f)
        w.pieces.append((e, d, f, t, s0, s1))
        s = s1
    w.starts = [p[4] for p in w.pieces]
    w.on = defaultdict(list)
    for k, p in enumerate(w.pieces):
        w.on[(p[0], p[1])].append(k)
    return w


def pairs(a, b, tol):
    """How many of the sorted numbers a and b pair within tol, nearest first."""
    cand = sorted((abs(x - y), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if abs(x - y) <= tol)
    ua, ub, n = set(), set(), 0
    for _, i, j in cand:
        if i not in ua and j not in ub:
            ua.add(i)
            ub.add(j)
            n += 1
    return n


@unittest.skipUnless(os.path.exists(PLACEMENT), "needs data/city.placement.json (tools/city_placement.py; published with the batch's rebuild)")
class Along(unittest.TestCase):
    def test_the_page_reads_the_tools_records_and_the_line_files_places(self):
        from playwright.sync_api import sync_playwright
        import gpu  # (Chromium on the GPU where it has one, #463)
        import serve
        lines = [a for a in sys.argv[1:] if a in LINES] or list(LINES)
        pl = read("city.placement.json")
        faulthandler.dump_traceback_later(600, exit=True)
        server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        rows, fails = [], []
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
                for line in lines:
                    d = read(f"line{line}.json")
                    got = {k: page.evaluate(RUN, [line, k]) for k in ("path", "pathBack") if d["route"].get(k)}
                    for k, g in got.items():
                        want_sw = tool_switches(d["route"][k], pl.get("switches") or [])
                        got_sw = g["switches"]
                        def off(x, y):
                            return x is None or y is None or x[0] != y[0] or abs(x[1] - y[1]) > 0.01 or (
                                (x[2] is None) != (y[2] is None)) or (x[2] is not None and abs(x[2] - y[2]) > 0.01)
                        bad = [(x, y) for x, y in zip(got_sw + [None], want_sw + [None]) if (x or y) and off(x, y)]
                        if bad:
                            fails.append(f"line {line} {k}: the page's switches differ from the tool's: {len(got_sw)} / "
                                         f"{len(want_sw)}, {len(bad)} apart, first {bad[0]}")
                        want = tool_records(d["route"][k], pl["signals"])
                        if g["records"] != want:
                            i = next((i for i, (x, y) in enumerate(zip(g["records"], want)) if x != y), min(len(want), len(g["records"])))
                            fails.append(f"line {line} {k}: the page's signal records differ from the tool's at {i} of "
                                         f"{len(g['records'])} / {len(want)}: {g['records'][i:i + 1]} / {want[i:i + 1]}")
                    # (a stop's platform as the build measured it, #1058: each stop read has it, its pole by its stop point)
                    if any("band" in st for st in pl["stops"]):
                        for k, g in got.items():
                            bad = [st["name"] for st in g["stops"] if len(st.get("band") or ()) != 2
                                   or ("post" in st and abs(st["post"][0] - st.get("sign", st["s"])) > 2)
                                   or ("shelter" in st and not -40 < st["shelter"][0] - st["s"] < 0)]
                            if bad:
                                fails.append(f"line {line} {k}: stops read without their platform's fields or with them off their stop point: {bad[:5]}")
                    g = got["path"]
                    ls, cs = d["signals"], [x for x in g["signals"]]
                    same_sig = sum(1 for x in ls if any(abs(x["s"] - y["s"]) <= 3 and x.get("rule") == y["rule"] for y in cs))
                    lst = d["stops"]
                    # (the line's stop point: beside its sign, else STOP_AHEAD past the timetable's point, as the city's)
                    same_stop = sum(1 for x in lst if any(x["name"] == y["name"] and abs(x.get("sign", x["s"] + 6.0) - y["s"]) <= 3
                                                          for y in g["stops"]))
                    same_x = pairs(sorted(d["crossings"]), g["crossings"], 1.0)
                    b = got.get("pathBack")
                    rows.append((line, len(ls), len(cs), same_sig, len(lst), len(g["stops"]), same_stop,
                                 len(d["crossings"]), len(g["crossings"]), same_x,
                                 (len(b["signals"]), len(b["stops"]), len(b["crossings"])) if b else None))
                browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()
        print("\n| line | signals line / city | same (3 m, rule) | stops line / city | same (name, 3 m) | crossings line / city "
              "| same (1 m) | 2nd direction: signals, stops, crossings |")
        print("|---|---|---|---|---|---|---|---|")
        for r in rows:
            print(f"| {r[0]} | {r[1]} / {r[2]} | {r[3]} | {r[4]} / {r[5]} | {r[6]} | {r[7]} / {r[8]} | {r[9]} | "
                  f"{', '.join(map(str, r[10])) if r[10] else '-'} |")
        self.assertEqual(errors, [])
        self.assertEqual(fails, [], "\n".join(fails[:20]))

    def test_every_head_stands_for_every_way_past_it(self):
        r = self.evaluate(WAYS)
        print(f"\n{r['heads']} heads on {r['ways']} ways past them: {r['byLine']} read by the stop line alone, {r['unlisted']} of "
              f"them on a leg the build lists no way for, {r['none']} none by the build's word")
        self.assertGreater(r["heads"], 400)
        self.assertGreater(r["byLine"], 30)
        self.assertEqual(r["missed"], [], "a way past a head's stop line that is given no head")
        self.assertEqual(r["unknown"], [], "a head read under a name no junction knows")
        self.assertEqual(r["twice"], [], "one head twice on one way")
        signals = read("city.placement.json")["signals"]
        bad = [(w, got, want) for w, got, i in r["routes"]
               if got != (want := tool_records([[*p, None, None] for p in w], signals[i:i + 1]))]
        self.assertEqual(bad[:3], [], f"the page's records differ from the tools' on {len(bad)} of {len(r['routes'])} ways")


    def test_a_lap_reads_each_pass_of_a_head(self):
        r = self.evaluate(LAPS)
        print(f"\n{r['heads']} heads driven round to again, {r['laps']} laps ({r['detours']} onto the s0 by another track, {r['back']} its track the other way): "
              f"{r['passes']} passes of their stop lines, {r['none']} none by the build's word, {len(r['bad'])} read otherwise than alone")
        # (within 3 km; two of the heads have a way back by another track onto the s0)
        self.assertGreater(r["heads"], 150)
        self.assertGreaterEqual(r["detours"], 2)
        self.maxDiff = None
        self.assertEqual(r["bad"], [], f"{len(r['bad'])} passes of a stop line that a lap reads otherwise")

    def evaluate(self, script):
        from playwright.sync_api import sync_playwright
        import gpu
        import serve
        faulthandler.dump_traceback_later(600, exit=True)
        server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
                r = page.evaluate(script)
                browser.close()
            return r
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
