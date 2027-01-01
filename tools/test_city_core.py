# SPDX-License-Identifier: AGPL-3.0-or-later
"""The controller core on the city's page (#33, step 1; `?core=1`, src/coreProgram.js, src/cityJunctions.js):
    python -P -E tools/test_city_core.py (own free-port server; skipped without data/city.plans.json or the city's files).

- **Without the switch** every junction runs src/junction.js as before: the plans are not asked for, and each controller
  shows second by second what that program alone shows from the same seed.
- **With it** every junction runs the core, the same twice from one seed. Two are followed through a full cycle: one where a
  tram calls by its pantograph, gets its go and checks out, one with no tram. Every group goes, no two that conflict
  together. Then a run is driven 4 min among the day's trams: no head passed at stop, the next signal told in full.
- **Plans missing, or of another junction file:** today's program, and one line in the console that says why."""
import faulthandler
import json
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "bench"))
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402
import city_signals as bench  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NEEDS = ["city.plans.json", "city.junctions.json", "city.placement.json", "city.routes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip", "tiles.json", "line37.json"]
AT = 8 * 3600

# the ride's controllers: how many of each program, and (off) whether each shows what src/junction.js alone shows
OFF = """async () => {
  const { CityJunctions, alone } = await import('/src/cityJunctions.js');
  const { Junction } = await import('/src/junction.js');
  const { rng } = await import('/src/random.js');
  const A = window.ride, X = new CityJunctions(A.junctions.file, A.junctions.placement, A.junctions.graph, 7);
  const hash = (s) => { let h = 0x811c9dc5; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193); return h | 0; };
  const pairs = X.recs.slice(0, 60).map(({ rec }) => {
    const rand = rng(7 ^ hash(rec.ctl)), J = new Junction(alone(rec, X.demand.has(rec.ctl)));
    for (let t = rand() * 75; t > 0; t -= 0.5) J.update(0.5);
    return [X._make(rec).J, J];
  });
  X.walkersPress = true;
  let wrong = 0, looks = 0;
  for (let k = 0; k < 1200; k++) { X.step(0.1); for (const [a, b] of pairs) { b.update(0.1); for (const g of b.groups) { looks++; if (a.aspect(g.id) !== b.aspect(g.id)) wrong++; } } }
  return { program: A.junctions.program, today: [...A.junctions.ctl.values()].every((c) => c.J instanceof Junction), n: A.junctions.ctl.size, looks, wrong };
}"""

ON = """async () => {
  const { CityJunctions } = await import('/src/cityJunctions.js');
  const { CoreProgram } = await import('/src/coreProgram.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const A = window.ride, P = A.junctions, out = { program: P.program, core: [...P.ctl.values()].every((c) => c.J instanceof CoreProgram), n: P.ctl.size };
  const bytes = new Uint8Array(await (await fetch('/data/city.junctions.json')).arrayBuffer()), plans = await (await fetch('/data/city.plans.json')).json();
  const routes = await (await fetch('/data/city.routes.json')).json();
  const mk = (seed) => new CityJunctions(P.file, P.placement, P.graph, seed, {}, { plans, bytes });
  // one seed, made in another order: the same, second by second
  const a = mk(7), b = mk(7), some = a.recs.slice(0, 40).map((r) => r.rec);
  for (const r of some) a._make(r);
  for (const r of [...some].reverse()) b._make(r);
  const shows = (X) => some.map((r) => { const { J } = X.ctl.get(r.ctl); return J.groups.map((g) => J.aspect(g.id)[0]).join(''); }).join('|');
  out.differ = 0;
  for (let t = 0; t < 1200; t++) { a.step(0.1); b.step(0.1); if (t % 10 === 0 && shows(a) !== shows(b)) out.differ++; }
  // through a full cycle: every stage once more after the first, watched against the record's own conflicts
  const follow = (X, rec, each) => {
    const { J } = X._make(rec), seen = new Set(), went = new Set(), r = { ctl: rec.ctl, stages: J.stages.length, both: 0, groups: J.groups.length };
    let first = J.stage, left = false;
    for (let t = 0; t < 4000; t++) {
      X.step(0.1);
      for (const g of J.groups) { if (g.button && t % 300 === 0) J.request(g.id); if (g.on) went.add(g.id); }
      for (const [p, q] of rec.conflicts) if (J.open(p) && J.open(q)) r.both++;
      seen.add(J.stage);
      if (J.stage !== first) left = true;
      each?.(t / 10, J);
      if (left && J.stage === first && seen.size === J.stages.length && !r.cycle) r.cycle = t / 10;
    }
    return { ...r, went: went.size };
  };
  // a junction whose trams go only when they call: a tram drives up along a route of the timetable, waits, goes, checks out
  const T = mk(1);
  outer: for (const r of routes.routes) {
    if (r.status !== 'covered') continue;
    const R = new GraphRoute(P.graph, r.edges.map((e) => e.slice(0, 4)));
    for (const sig of T.bind(R).signals) {
      if (sig.s < 260 || sig.contact === null || sig.s > R.length - 200) continue;
      const [rec] = T.byHead.get(sig.key), plan = T.plans.get(rec.ctl);
      if (plan.stages.length < 3 || plan.stages.some((s) => s.groups.includes(sig.g) && s.groups.some((i) => i.startsWith('car@')))) continue;
      const pos = { s: sig.s - 250, called: null, go: null, out: null };
      out.tram = follow(T, rec, (t, J) => {
        if (t < 30) return;
        const line = sig.s - 3, open = T.aspect(sig) === 'go';
        pos.s = open || pos.s > line + 0.5 ? pos.s + 1 : Math.min(pos.s + 1, line);
        T.pass('a', R, pos.s);
        if (pos.called === null && T.called(sig)) pos.called = t;
        if (pos.go === null && open) { pos.go = t; pos.text = T.describe(sig); }
        if (pos.called !== null && pos.out === null && !T.called(sig)) pos.out = t;
      });
      Object.assign(out.tram, { call: pos, bound: T.ctl.get(rec.ctl).J.byId.get(sig.g).bound });
      break outer;
    }
  }
  // and one of cars and walkers alone
  const C = mk(1), rec = P.file.junctions.find((r) => !r.groups.some((g) => g.kind === 'tram') && r.groups.filter((g) => g.kind === 'car').length > 2 && C.plans.get(r.ctl).stages.length > 2);
  C.walkersPress = true;
  out.cars = follow(C, rec);
  return out;
}"""


@unittest.skipUnless(all((ROOT / "data" / f).exists() for f in NEEDS), "no data/city.plans.json (python -P -E tools/junction_plan.py --records) or the city's files (python -I tools/snapshot.py data-fetch)")
class CityCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(600, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)
        faulthandler.cancel_dump_traceback_later()

    def open(self, core):
        """A run over line 37's route, stepped a second (the first look makes the controllers round the tram), and whether it is
        the whole route."""
        page = self.browser.new_page(viewport={"width": 960, "height": 600}, locale="en-US")
        self.addCleanup(page.close)
        page.set_default_timeout(300000)
        self.asked, self.said, self.errors = [], [], []
        page.on("request", lambda r: self.asked.append(r.url))
        page.on("console", lambda m: self.said.append(m.text))
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.goto(self.url + "/tools/bench/batch.html")
        trip, whole = bench.open_run(page, self.url, page.evaluate(bench.TRIPS), "37", 1, AT, core=core)
        self.assertTrue(trip, whole)
        page.evaluate("() => window.ride.step(1 / 30, 30)")
        return page, whole

    def test_1_without_the_switch(self):
        page, _ = self.open(False)
        r = page.evaluate(OFF)
        self.assertEqual(self.errors, [])
        self.assertEqual(r["program"], {"runs": "today", "asked": False, "why": None})
        self.assertTrue(r["today"] and r["n"] > 5, r)
        self.assertGreater(r["looks"], 100000)
        self.assertEqual(r["wrong"], 0, "a controller shows what src/junction.js alone does not")
        self.assertFalse([u for u in self.asked if "city.plans" in u], "the plans were asked for without the switch")
        self.assertFalse([s for s in self.said if "core=1" in s])
        self.assertIsNone(page.evaluate("() => window.ride.signal?.core ?? null"))

    def test_2_with_it(self):
        page, whole = self.open(True)
        r = page.evaluate(ON)
        print(f"\n  {r['n']} controllers on the core; with a tram: {r['tram']}; without: {r['cars']}", file=sys.stderr)
        self.assertEqual(r["program"], {"runs": "core", "asked": True, "why": None})
        self.assertTrue(r["core"] and r["n"] > 5, r)
        self.assertEqual(r["differ"], 0, "one seed, two runs")
        for k in ("tram", "cars"):
            x = r[k]
            self.assertGreater(x["cycle"], 20, k)
            self.assertEqual(x["both"], 0, f"{k}: two conflicting groups open together")
            self.assertEqual(x["went"], x["groups"], f"{k}: a group never went")
        call = r["tram"]["call"]
        self.assertGreater(call["go"], call["called"], call)
        self.assertLess(call["go"] - call["called"], r["tram"]["bound"] + 20, call)
        self.assertGreater(call["out"], call["go"], call)
        self.assertIn("core stage", call["text"])
        self.assertTrue([s for s in self.said if "run by the controller core" in s])
        # among the day's trams
        d = page.evaluate("async () => { const { run } = await import('/tools/bench/city_signals.js'); return await run({ secs: 240 }); }")
        s = page.evaluate("() => window.ride.signal")
        print(f"  {bench.row({**d, 'gameLine': '37', 'seed': 1, 'whole': whole})}\n  the next signal: {s['text']}", file=sys.stderr)
        self.assertEqual(self.errors, [])
        self.assertGreater(d["km"], 0.5)
        self.assertEqual((d["passedAtStop"], d["othersAtStop"], d["conflictsOpen"], d["overlaps"], d["collisions"]), (0, 0, 0, 0, 0), d)
        self.assertEqual((s["runs"], s["ctl"], s["core"]["id"]), ("core", s["ctl"], s["ctl"]))
        self.assertTrue(all({"aspect", "waits", "bound", "assumed", "blocked"} <= set(g) for g in s["core"]["groups"]), s)

    def test_3_plans_that_do_not_fit(self):
        body = json.loads((ROOT / "data" / "city.plans.json").read_text(encoding="utf-8"))
        for plans, why in (((404, ""), "there is no data/city.plans.json"), ((200, json.dumps({**body, "junctions": "00000000"})), "made from another data/city.junctions.json")):
            page = self.browser.new_page(viewport={"width": 960, "height": 600}, locale="en-US")
            page.set_default_timeout(300000)
            said, errors = [], []
            page.on("console", lambda m, said=said: said.append(m.text))
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.route("**/data/city.plans.json*", lambda r, _, plans=plans: r.fulfill(status=plans[0], body=plans[1], content_type="application/json"))
            page.goto(f"{self.url}/?line=city&seed=1&core=1&trams=0&traffic=off")
            page.wait_for_function("() => window.ride?.junctions")
            r = page.evaluate("() => ({ program: window.ride.junctions.program, text: window.ride.signal?.text ?? null })")
            self.assertEqual(errors, [])
            self.assertEqual((r["program"]["runs"], r["program"]["asked"]), ("today", True))
            self.assertIn(why, r["program"]["why"])
            told = [s for s in said if "core=1" in s]
            self.assertEqual(len(told), 1, told)
            self.assertIn("today's signal program runs", told[0])
            if r["text"]:
                self.assertIn("the core asked for and not run", r["text"])
            page.close()


    def test_4_the_menu_s_options(self):
        """Shown with `?core=1` alone: preference at every junction. On every page: the end of go on the call bar. Both off unless ticked."""
        facts = [p["ctl"] for p in json.loads((ROOT / "data" / "city.plans.json").read_text(encoding="utf-8"))["plans"] if p.get("prefer") == 0]
        self.assertTrue(facts)
        look = """(none) => { const J = window.ride.junctions, row = (id) => !document.getElementById(id).closest('label').hidden, X = Object.create(J);
          X.ctl = new Map(); X.walks = new Map();
          const at = none.map((c) => J.file.junctions.find((r) => r.ctl === c)).filter(Boolean).map((r) => X._make(r).J.prefer);
          return { shown: [row('optCallBar'), row('optPreferAll')], bar: J.callBar, all: J.program.preferAll ?? false, runs: J.program.runs, at: [...new Set(at)],
            rest: [...new Set([...J.ctl.values()].map((c) => c.J.prefer))] }; }"""
        for query, ticked, want in (("", True, {"shown": [True, False], "bar": True, "all": False, "runs": "today"}),
                                    ("&core=1", False, {"shown": [True, True], "bar": False, "all": False, "runs": "core", "at": [0]}),
                                    ("&core=1", True, {"shown": [True, True], "bar": True, "all": True, "runs": "core", "at": [2], "rest": [2]})):
            with self.subTest(query=query, ticked=ticked):
                ctx = self.browser.new_context(viewport={"width": 960, "height": 600}, locale="en-US")
                page, errors = ctx.new_page(), []
                page.set_default_timeout(300000)
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                if ticked:
                    page.add_init_script("localStorage.setItem('tram.settings', JSON.stringify({ trafficAuto: 1, values: { optCallBar: true, optPreferAll: true } }))")
                page.goto(f"{self.url}/?line=city&seed=1&trams=0&traffic=off{query}")
                page.wait_for_function("() => window.ride?.junctions && window.menu")
                page.evaluate("() => window.ride.step(1 / 30, 30)")
                r = page.evaluate(look, facts)
                self.assertEqual(errors, [])
                self.assertEqual({k: r[k] for k in want}, want)
                ctx.close()


if __name__ == "__main__":
    unittest.main()
