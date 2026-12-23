# SPDX-License-Identifier: AGPL-3.0-or-later
"""One controller per junction area (#33, a prototype): tools/junction_plan.py's intergreens against TP 81's own worked
example, its stages against every other way to make them, one junction against the plan it really runs (SSZ 5.068), and
src/junctionCore.js over every plan of the city in a page: today's records one by one and the areas, at the timetable's
trams and flooded with calls, each step checked against the plan by tools/bench/junction_core.js, which cores broken on
purpose must not pass:
    python -P -E tools/test_junction_core.py (own free-port server; the city's plans need data/, else skipped)."""
import faulthandler
import itertools
import json
from pathlib import Path
import random
import sys
import unittest

import numpy as np
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402
import junction_plan as jp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FILES = ("city.junctions.json", "city.graph.json", "city.roads.json", "city.heads.json", "city.routes.json", "city.lanes.json", "city.limits.json")
CITY = all((ROOT / "data" / f).exists() for f in FILES)
SECS = 900          # s each plan runs
LIDICKA = (-1138.0, -1508.0)    # Lidická and Zborovská in the city's frame

# (TP 81, 12/2015, table J4, p. 163-164: m cleared and entered, m/s, the seconds worked out)
TP81 = [(28.3, 46.8, 7.0, 9.7, 1.93), (32.8, 14.1, 9.7, 7.0, 3.88), (20.4, 42.3, 7.0, 7.0, -0.41), (42.3, 20.4, 7.0, 7.0, 5.84),
        (32.8, 14.6, 9.7, 9.7, 4.39), (22.3, 24.8, 9.7, 7.0, 1.27), (28.9, 24.8, 9.7, 7.0, 1.95), (37.2, 18.9, 7.0, 9.7, 6.08)]

DRIVE = """async ([plans, opts, broken]) => {
  const { drive } = await import('/tools/bench/junction_core.js');
  const { JunctionCore } = await import('/src/junctionCore.js');
  const P = JunctionCore.prototype, was = {};
  const cut = { early: ['eta', (o) => function (b) { return o.call(this, b) - 1; }], greedy: ['_fits', () => () => true],
    short: ['_ripe', () => () => true] }[broken];
  if (cut) { was.f = P[cut[0]]; P[cut[0]] = cut[1](was.f); }
  const out = { bad: [], n: 0, over: 0, puts: 0, waits: { car: 0, walk: 0, tram: 0 }, worst: {} };
  try {
    for (const p of plans) {
      const trams = Object.fromEntries(p.groups.filter((g) => g.kind === 'tram').map((g) => [g.id, (p.trips?.[g.id] ?? 200) * 0.07]));
      const r = drive(p, { ...opts, trams });
      out.n++;
      out.bad.push(...r.bad.slice(0, 2));
      out.over = Math.max(out.over, r.over);
      out.puts += r.puts;
      for (const k in r.waits) out.waits[k] += r.waits[k].length;
      for (const k in r.worst) if (r.worst[k][0] > (out.worst[k]?.[0] ?? -1)) out.worst[k] = [...r.worst[k], p.ctl];
    }
  } finally { if (cut) P[cut[0]] = was.f; }
  return out;
}"""

# One plan stepped by hand: `asks` [[t, id, ready, who]], `leaves` [[t, id, who]], `blocks` [[t, id, on]], `holds`
# [[from, to, id]]; every change of a group's aspect, the log, the aspects at `probes`.
STEPS = """async ([plan, { t, dt = 0.1, asks = [], leaves = [], blocks = [], holds = [], probes = [], distant = null, ...opts }]) => {
  const { JunctionCore } = await import('/src/junctionCore.js');
  const J = new JunctionCore(plan, opts), out = { goes: {}, ends: {}, log: [], probes: [], distant: [] };
  const was = new Map(J.groups.map((g) => [g.id, g.on]));
  let now = 0, dist = null;
  const due = (xs) => { const r = []; while (xs.length && xs[0][0] <= now + 1e-9) r.push(xs.shift()); return r; };
  while (now < t - 1e-9) {
    for (const [, id, ready, who] of due(asks)) J.request(id, ready ?? J.now, who ?? null);
    for (const [, id, who] of due(leaves)) J.leave(id, who ?? null);
    for (const [, id, on] of due(blocks)) J.block(id, on);
    for (const [a, b, id] of holds) if (now >= a && now < b) J.hold(id);
    J.update(dt); now += dt;
    for (const g of J.groups) if (g.on !== was.get(g.id)) { (out[g.on ? 'goes' : 'ends'][g.id] ||= []).push(g.at); was.set(g.id, g.on); }
    for (const x of J.log) if (!out.log.includes(x)) out.log.push(x);
    if (distant) { const d = J.distant(...distant); if (d !== dist) out.distant.push([J.now, dist = d]); }
    if (probes.length && now >= probes[0] - 1e-9) { probes.shift(); out.probes.push(Object.fromEntries(J.groups.map((g) => [g.id, J.aspect(g.id)]))); }
  }
  out.bounds = Object.fromEntries(J.groups.map((g) => [g.id, g.bound]));
  out.report = J.report();
  return out;
}"""


def made(groups, conflicts, soft=()):
    """A plan from {id: kind} and {(a, b): (s a then b, s b then a)}."""
    gs = [{"id": i, "kind": k.rstrip("!"), "walk": 7.0, "button": k.endswith("!")} for i, k in groups.items()]
    prs = {k: {"ig": v} for k, v in conflicts.items()}
    prs.update({k: {"ig": None, "give": v} for k, v in soft})
    return jp.plan("jtest", gs, prs)


def crossing():
    """A tram turning over two streets that cross; walkers over the first street's far arm, which the second's turning
    cars give way to."""
    return made({"t": "tram", "c1": "car", "c2": "car", "w": "walk"},
                {("c1", "t"): (4, 6), ("c2", "t"): (4, 5), ("c1", "c2"): (5, 5), ("c1", "w"): (5, 6), ("t", "w"): (7, 4)},
                [(("c2", "w"), (5, 4))])


class Plan(unittest.TestCase):
    """The build's side."""

    def test_the_norm_s_own_example(self):
        for clear, enter, vc, ve, want in TP81:
            v = (clear + jp.LENGTH["car"]) / vc + jp.CAR_SAFE - enter / ve
            self.assertAlmostEqual(v, want, delta=0.02)
        # (J.1.4: up from 0.3 s over, negative ones none)
        self.assertEqual([jp.seconds(x) for x in (-1.4, 0.0, 0.3, 0.31, 1.93, 5.84)], [0, 0, 0, 1, 2, 6])

    def test_intergreens_on_a_crossing(self):
        # (a car straight on along y and a tram along x, each 20 m from its line to the crossing, the tram at 7 m/s in and
        # 9.7 out: the car's rear is 27 m on when clear of the tram's 2.3 m, the tram there at 17.7)
        car = {"id": "c", "kind": "car", "ctl": "x", "paths": [jp.sampled([(0, -20), (0, 40)])]}
        path = jp.sampled([(-20, 0), (40, 0)])
        tram = {"id": "t", "kind": "tram", "ctl": "x", "paths": [path], "limits": [np.full(len(path), 99.0)], "ways": [((0, 1),)]}
        got = jp.pairs({"c": car, "t": tram}, log=lambda *a: None)[("c", "t")]["ig"]
        self.assertAlmostEqual(got[0], (22 + 5) / 9.7 + 2 - 18 / 7, delta=1)
        self.assertAlmostEqual(got[1], (22 + 15) / 9.7 + 3 - 18 / 9.7, delta=1)
        # (a limit of 15 km/h there: slower off, and no safety seconds)
        tram["limits"] = [np.full(len(path), 15 / 3.6)]
        slow = jp.pairs({"c": car, "t": tram}, log=lambda *a: None)[("c", "t")]["ig"]
        self.assertAlmostEqual(slow[1], (22 + 15) / (15 / 3.6) - 18 / 9.7, delta=1)

    def test_what_goes_together_giving_way(self):
        def way(kind, *pts):
            q = jp.sampled(pts)
            return {"id": kind + str(pts[0]), "kind": "walk" if kind == "w" else "car", "ctl": "x", "paths": [q]}

        def ig(a, b):
            v = jp.pairs({a["id"]: a, b["id"]: b}, log=lambda *a: None)
            return v and next(iter(v.values()))["ig"]
        left = way("c", (2, -20), (2, -4), (0, 1), (-4, 2), (-30, 2))
        ahead, oncoming = way("c", (2, -20), (2, 40)), way("c", (-2, 20), (-2, -40))
        cross = way("c", (-20, -2), (40, -2))
        over_left, over_near = way("w", (-12, -5), (-12, 5)), way("w", (-5, -12), (5, -12))
        self.assertIsNone(ig(left, over_left))        # (turned into the street the walkers cross)
        self.assertIsNone(ig(left, oncoming))         # (left before the street opposite)
        self.assertIsNotNone(ig(left, over_near))     # (the crossing before its own junction, straight on)
        self.assertIsNotNone(ig(left, cross))
        self.assertEqual(ig(ahead, oncoming), {})     # (side by side: they never meet)
        # (two lanes of one approach that join past the junction)
        self.assertIsNone(ig(ahead, way("c", (5, -20), (5, 0), (2, 20), (2, 40))))

    def test_the_stages_are_the_fewest_and_their_order_the_shortest(self):
        rand = random.Random(33)
        for _ in range(40):
            ids = [f"g{i}" for i in range(rand.randint(3, 7))]
            ig = {}
            for a, b in itertools.combinations(ids, 2):
                if rand.random() < 0.55:
                    ig[(a, b)], ig[(b, a)] = rand.randint(3, 9), rand.randint(0, 9)
            sets = jp.cliques(ids, ig)
            for s in sets:
                self.assertFalse([p for p in itertools.permutations(s, 2) if p in ig])
                self.assertFalse([i for i in ids if i not in s and all((i, j) not in ig for j in s)], "not filled up")
            free = [set(c) for n in range(1, len(ids) + 1) for c in itertools.combinations(ids, n)
                    if not any(p in ig for p in itertools.permutations(c, 2))]
            least = next(n for n in range(1, len(ids) + 1)
                         if any(set().union(*c) == set(ids) for c in itertools.combinations(free, n)))
            cov = jp.covers(ids, sets)
            self.assertTrue(cov and all(len(c) == least and set().union(*c) == set(ids) for c in cov), (least, cov))
            order, lost = jp.ordered(cov[0], ig, {})
            for o in itertools.permutations(cov[0]):
                self.assertLessEqual(lost, sum(jp.change(a, b, ig, {}) for a, b in zip(o, o[1:] + o[:1])) if len(o) > 1 else 0)

    def test_a_lone_tram_head_gets_a_street_nobody_drew(self):
        p = made({"t": "tram"}, {})
        self.assertEqual([g for g in p["groups"] if g.get("assumed")], [{"id": "jtest~cross", "kind": "car", "min": 5, "assumed": True}])
        self.assertEqual(len(p["stages"]), 2)


class Core(unittest.TestCase):
    """The page's side: src/junctionCore.js."""

    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(420, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.route("**/junction-test", lambda r: r.fulfill(body="<!doctype html>", content_type="text/html"))
        cls.page.goto(cls.url + "/junction-test")
        cls.plans = jp.city(log=lambda *a: None)[0] if CITY else None

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)
        faulthandler.cancel_dump_traceback_later()

    def steps(self, plan, **o):
        return self.page.evaluate(STEPS, [plan, o])

    def drive(self, plans, broken=None, **o):
        return self.page.evaluate(DRIVE, [plans, {"t": SECS, "seed": 33, **o}, broken])

    def test_a_tram_is_put_in_and_the_turn_goes_on(self):
        p = crossing()
        idle = self.steps(p, t=300)
        self.assertNotIn("t", idle["goes"])      # (nobody called)
        r = self.steps(p, t=300, asks=[[100, "t", 100, "a"]], leaves=[[125, "t", "a"]])
        go = r["goes"]["t"][0]
        self.assertLessEqual(go - 100, r["bounds"]["t"])
        self.assertLess(go - 100, 20)
        self.assertAlmostEqual(r["ends"]["t"][0], max(125, go + 5), delta=0.5)    # (its go ends as it checks out)
        for g in ("c1", "c2", "w"):
            goes, ends = r["goes"][g], r["ends"][g]
            reds = zip(ends if ends[0] < goes[0] else [0, *ends], goes)    # (green from the start, or red)
            self.assertLessEqual(max(b - a for a, b in reds), r["bounds"][g], (g, goes, ends))

    def test_a_tram_ready_later(self):
        # (called at 100 s for 130 s, its departure: the go comes then, the streets keep theirs till the change is due)
        r = self.steps(crossing(), t=200, asks=[[100, "t", 130, "a"]], leaves=[[140, "t", "a"]])
        self.assertTrue(128 <= r["goes"]["t"][0] <= 140, r["goes"]["t"])

    def test_two_trams_that_meet_go_in_the_order_they_came(self):
        p = made({"a": "tram", "b": "tram", "c": "car"}, {("a", "b"): (6, 6), ("a", "c"): (5, 4), ("b", "c"): (5, 4)})
        for one, two in (("a", "b"), ("b", "a")):
            r = self.steps(p, t=200, asks=[[60, one, 60, "x"], [61, two, 61, "y"]], leaves=[[80, one, "x"], [110, two, "y"]])
            self.assertLess(r["goes"][one][0], r["goes"][two][0])
            self.assertLessEqual(r["goes"][two][0] - 61, r["bounds"][two])

    def test_a_tram_that_does_not_check_out(self):
        # (offered RETRIES goes more, each cut STAY s past its stage's green, the streets served between; then its call is dropped, till the
        # driver asks again)
        p = crossing()
        own = max(s["green"] for s in p["stages"] if "t" in s["groups"])
        r = self.steps(p, t=500, asks=[[60, "t", 60, "a"], [420, "t", 420, "a"]])
        self.assertEqual(len([t for t in r["goes"]["t"] if t < 420]), 3)
        self.assertTrue([t for t in r["goes"]["t"] if t >= 420])
        for a, b in zip(r["goes"]["t"], r["ends"]["t"]):
            self.assertLessEqual(b - a, own + 20 + 0.5)
        self.assertGreaterEqual(len([t for t in r["goes"]["c1"] if 60 < t < 420]), 3)

    def test_walkers_never_start_under_turning_cars(self):
        p = made({"c": "car", "x": "car", "w": "walk!"}, {("c", "x"): (5, 5), ("w", "x"): (4, 4)}, [(("c", "w"), (6, 3))])
        r = self.steps(p, t=300, asks=[[100, "w"]])
        go = next(t for t in r["goes"]["w"] if t >= 100)
        stop = max(t for t in r["ends"]["c"] if t <= go)
        self.assertGreaterEqual(go - stop, 6)
        self.assertGreaterEqual(next(t for t in r["goes"]["c"] if t > stop), go + 1)

    def test_a_way_on_that_is_taken(self):
        r = self.steps(crossing(), t=300, asks=[[50, "t", 50, "a"]], blocks=[[40, "t", True], [150, "t", False]], leaves=[[190, "t", "a"]])
        self.assertTrue(150 <= r["goes"]["t"][0] <= 150 + r["bounds"]["t"], r["goes"]["t"])

    def test_a_tram_still_in_the_junction(self):
        # (said for 30 s past its go: its warning lasts HOLD s more and AMBER, nobody who meets it starts sooner)
        ask, out = [[60, "t", 60, "a"]], [[70, "t", "a"]]
        a = self.steps(crossing(), t=200, asks=list(ask), leaves=list(out))
        end = a["ends"]["t"][0]
        b = self.steps(crossing(), t=200, asks=list(ask), leaves=list(out), holds=[[end, end + 30, "t"]], probes=[end + 9])
        first = lambda r: min(t for g in ("c1", "c2") for t in r["goes"][g] if t > end)  # noqa: E731
        self.assertEqual(first(b) - first(a), 10)
        self.assertEqual(b["probes"][0]["t"], "warn")

    def test_a_distant_signal_follows_its_junction(self):
        # (12 s of run before the head: go is to be expected as soon as the program knows the tram will find it)
        r = self.steps(crossing(), t=200, asks=[[60, "t", 60, "a"]], leaves=[[85, "t", "a"]], distant=["t", 12])
        go, end = r["goes"]["t"][0], r["ends"]["t"][0]
        self.assertEqual([d[1] for d in r["distant"]], ["stop", "go", "stop"])
        self.assertTrue(go - 12 <= r["distant"][1][0] < go, (r["distant"], go))
        self.assertAlmostEqual(r["distant"][2][0], end, delta=0.6)

    def test_the_frame_rate_changes_nothing(self):
        runs = [self.steps(crossing(), t=300, dt=dt, asks=[[60, "t", 60, "a"], [150, "t", 170, "b"]], leaves=[[90, "t", "a"], [185, "t", "b"]])
                for dt in (1 / 60, 0.1, 0.25, 0.5)]
        for r in runs[1:]:
            self.assertEqual(r["goes"], runs[0]["goes"])
            self.assertEqual(r["ends"], runs[0]["ends"])

    def test_what_it_says_of_itself(self):
        r = self.steps(crossing(), t=100, asks=[[90, "t", 90, "a"]])["report"]
        self.assertEqual({g["id"] for g in r["groups"]}, {"t", "c1", "c2", "w"})
        t = next(g for g in r["groups"] if g["id"] == "t")
        self.assertEqual(t["calls"], 1)
        self.assertTrue(r["log"] and {"t", "why", "stage", "for"} == set(r["log"][-1]))

    def clean(self, r, what, n):
        print(f"\n  {what}: {r['n']} plans, waits {r['waits']}, the longest {r['worst']}, {r['over']:.0%} of the limit at most, "
              f"{r['puts']} stages put in", file=sys.stderr)
        self.assertEqual(r["bad"][:3], [])
        self.assertEqual(r["n"], n)
        self.assertTrue(all(r["waits"].values()))

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_every_junction_of_the_file(self):
        with open(ROOT / "data" / "city.junctions.json", encoding="utf-8") as f:
            recs = json.load(f)["junctions"]
        plans = [jp.from_record(r) for r in recs]
        self.assertGreater(len(plans), 1000)
        for flood in (False, True):
            self.clean(self.drive(plans, flood=flood), f"today's records{', flooded' if flood else ''}", len(plans))

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_every_area(self):
        self.assertEqual(sum(len(p["groups"]) - sum(1 for g in p["groups"] if g.get("assumed")) for p in self.plans),
                         len({g["id"] for p in self.plans for g in p["groups"] if not g.get("assumed")}), "a group in two areas")
        for prefer, flood in ((2, False), (2, True), (1, True), (0, True)):
            self.clean(self.drive(self.plans, flood=flood, prefer=prefer), f"areas, preference {prefer}{', flooded' if flood else ''}", len(self.plans))

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_a_broken_core_is_caught(self):
        some = [p for p in self.plans if len(p["stages"]) > 2 and p["trips"]][:40]
        for broken, said in (("early", "started too soon"), ("greedy", "waited past its limit"), ("short", "green too short")):
            r = self.drive(some, broken, flood=True, t=1800)
            self.assertIn(said, {b[3] for b in r["bad"]}, broken)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_lidicka_zborovska_as_it_runs(self):
        # (SSZ 5.068's documentation, ELTODO 11 December 2015, stages F1, F3 and F5: Zborovská's cars with the crossings
        # over Lidická; both trams with Lidická's cars beside them and the crossings over Zborovská; Lidická's left turns)
        G = jp.movements(log=lambda *a: None)
        near = {i for i, g in G.items() if g["paths"] and np.hypot(*(g["paths"][0][0, :2] - LIDICKA)) < 45}
        p = max(self.plans, key=lambda p: len(near & {g["id"] for g in p["groups"]}))
        self.assertEqual(len(p["stages"]), 3, p["stages"])
        both = [s for s in p["stages"] if sum(G[i]["kind"] == "tram" for i in s["groups"]) == 2]
        self.assertEqual(len(both), 1)
        kinds = {G[i]["kind"] for i in both[0]["groups"]}
        self.assertEqual(kinds, {"tram", "car", "walk"})
        # (the table of intergreens, p. 4: from tram to car 3-7, car to tram 3-4, each here within 2 s of that range)
        kind = {g["id"]: g["kind"] for g in p["groups"]}
        for a, b, ab, ba in p["ig"]:
            for x, y, s in ((a, b, ab), (b, a, ba)):
                lo, hi = {("tram", "car"): (3, 7), ("car", "tram"): (3, 4), ("walk", "car"): (4, 9), ("car", "walk"): (4, 8),
                          ("car", "car"): (4, 6), ("tram", "walk"): (7, 9), ("walk", "tram"): (6, 9)}[(kind[x], kind[y])]
                self.assertTrue(lo - 3 <= s <= hi + 2, (x, y, s))


if __name__ == "__main__":
    unittest.main()
