# SPDX-License-Identifier: AGPL-3.0-or-later
"""The controller core as the city's page runs it (#33, step 1; src/coreProgram.js, data/city.plans.json):
    python -P -E tools/test_core_program.py (own free-port server).

- **The plans** (tools/junction_plan.py `records`): one for every record, of its groups and conflicts, the on-demand
  crossing's walkers, the shared section's entries, the facts of whole junctions. No page.
- **Today's scenes on the core:** those of tools/test_junction.py, each run by both programs. Where today's own order of
  stages or its times are stated there, the core's are here.
- **What only the page asks of it:** a tram's calls by its collectors, a shared section taken in turns, walkers who give
  way, the way back to today's program when the plans do not fit.
- **Every record of the city** on the core, each tram group calling: nobody past their limit."""
import faulthandler
import json
from pathlib import Path
import sys
import unittest
import zlib

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import junction_plan as jp  # noqa: E402
import test_junction as today  # noqa: E402
import gpu  # noqa: E402
from headless import serve  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CITY = all((ROOT / "data" / f"city.{n}.json").exists() for n in ("junctions", "placement", "heads", "routes", "graph"))

# (the scenes' page side with the core in place of today's controller, and the few fields of it the scenes read)
SIM = today.SIM.replace("""  const { Junction } = await import('/src/junction.js');
  const J = new Junction(rec, { cycle: plan.cycle ?? 75, checkout: plan.checkout ?? true });""", """  const { CoreProgram } = await import('/src/coreProgram.js');
  class Read extends CoreProgram {
    get green() { return { has: (id) => this.byId.get(id).on }; }
    get starting() { return new Map(this.groups.filter((g) => g.starting).map((g) => [g.id, Math.min(this.eta(g), this.now + 60)])); }
    get next() { return this.going ? this.stage : null; }
    intergreen(a, b) { return this.byId.get(b).foes.find((f) => f.g.id === a)?.s ?? null; }
  }
  const J = new Read(plan.core, rec);""").replace("J.stages.map((s) => s.groups)", "J.stages.map((s) => s.gs.map((g) => g.id))").replace(
    "  return out;\n}", "  out.bounds = Object.fromEntries(J.groups.map((g) => [g.id, g.bound])); out.log = J.log;\n  return out;\n}")
assert "CoreProgram" in SIM and "s.gs.map" in SIM and "out.bounds" in SIM


def record(kinds, conflicts, **more):
    return {"ctl": "jtest", "groups": [{"id": i, "kind": k.rstrip("!"), "heads": [i], **({"button": True} if k.endswith("!") else {})} for i, k in kinds.items()],
            "conflicts": [[a, b, 10.0, 10.0] for a, b in conflicts], **more}


LATE = 20      # s (src/junctionCore.js): from there on the wait of a tram with cars before it counts
SECOND = 90    # s from a tram's unused go to its next: a turn of the core's three stages at their usual greens, 60 today


class Plans(unittest.TestCase):
    def test_a_record_s_plan(self):
        p = jp.from_record(record({"t": "tram", "c": "car", "w": "walk!"}, [("t", "c"), ("c", "w")]))
        self.assertEqual({g["id"] for g in p["groups"]}, {"t", "c", "w"})
        self.assertEqual({(a, b) for a, b, *_ in p["ig"]}, {("c", "t"), ("c", "w")})
        self.assertEqual({frozenset(s["groups"]) for s in p["stages"]}, {frozenset("tw"), frozenset("c")})

    def test_a_lone_head(self):
        # (a cross street nobody drew; the on-demand crossing's walkers instead, who give way to the trams)
        rec = record({"a": "tram", "b": "tram"}, [])
        cross, walk = jp.from_record(rec), jp.from_record(rec, demand=True)
        self.assertEqual([g for g in cross["groups"] if g.get("assumed")], [{"id": "jtest~cross", "kind": "car", "min": 5, "assumed": True}])
        self.assertEqual([g for g in walk["groups"] if g.get("assumed")], [{"id": "jtest~walk", "kind": "walk", "min": 5, "button": True, "yields": True, "assumed": True}])
        self.assertEqual({(a, b) for a, b, *_ in walk["ig"]}, {("a", "jtest~walk"), ("b", "jtest~walk")})

    def test_a_shared_section(self):
        # (its entries never together, each asked for, each with the conflicts of the head on its way through)
        rec, _ = today.interlaced()
        rec = {**rec, "groups": [*rec["groups"], {"id": "c", "kind": "car", "heads": ["c"]}], "conflicts": [["c", "tW2", 9.0, 7.0]]}
        p = jp.from_record(rec)
        ig = {frozenset((a, b)): (ab, ba) for a, b, ab, ba in p["ig"]}
        self.assertEqual(ig[frozenset(("tE", "tW"))], (6, 6))
        self.assertIn(frozenset(("tW", "c")), ig)
        self.assertNotIn(frozenset(("tE", "c")), ig)
        self.assertEqual({g["id"] for g in p["groups"] if g.get("asks")}, {"tE", "tW"})
        self.assertFalse(any({"tE", "tW"} <= set(s["groups"]) for s in p["stages"]))

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_the_city_s(self):
        plans, J, crc = jp.records()
        by = {p["ctl"]: p for p in plans}
        self.assertEqual(crc, f"{zlib.crc32((ROOT / 'data' / 'city.junctions.json').read_bytes()):08x}")
        self.assertEqual(list(by), [r["ctl"] for r in J["junctions"]])
        yields = 0
        for r in J["junctions"]:
            p = by[r["ctl"]]
            mine, theirs = {g["id"]: g for g in p["groups"]}, {g["id"] for g in r["groups"]}
            self.assertEqual({i for i, g in mine.items() if not g.get("assumed")}, theirs, r["ctl"])
            pairs = {frozenset(x[:2]) for x in p["ig"]}
            self.assertLessEqual({frozenset(x[:2]) for x in r["conflicts"]}, pairs, r["ctl"])
            for s in p["stages"]:
                self.assertFalse([x for x in pairs if x <= set(s["groups"])], r["ctl"])
            self.assertEqual(set().union(*(s["groups"] for s in p["stages"])), set(mine), r["ctl"])
            # (a head of trams alone: today's program gives it the same cross street or walkers, src/cityJunctions.js alone)
            alone = not r["conflicts"] and not r.get("sections") and all(g["kind"] == "tram" for g in r["groups"])
            self.assertEqual(bool(set(mine) - theirs), alone, r["ctl"])
            yields += any(g.get("yields") for g in p["groups"])
        with open(ROOT / "data" / "city.placement.json", encoding="utf-8") as f:
            self.assertEqual(yields > 0, any(d.get("demand") for d in json.load(f)["signals"]))
        # (the facts of whole junctions, and no others: those of a street's left turn are the areas')
        facts = jp.programs()
        none = {c for f in facts if f.get("prefer") == 0 for c in f["controllers"]}
        self.assertEqual({p["ctl"] for p in plans if p.get("prefer") == 0}, none)
        self.assertEqual(sorted([a, b] for p in plans for a, _, b, _ in p.get("leads", ())), sorted([a, b] for f in facts for a, b in f.get("lead", ())))
        with self.assertRaises(ValueError):
            jp.records(facts=[{"id": "x", "prefer": 0, "controllers": ["j0"]}])


class Scenes(today.Controller):
    """tools/test_junction.py's scenes on the core."""

    def run_plan(self, rec, **plan):
        return self.page.evaluate(SIM, [rec, {**plan, "core": jp.from_record(rec)}])

    def kept(self, r):
        self.assertEqual(r["overlap"][:5], [], "two conflicting groups open at once")
        self.assertEqual(r["ig"][:5], [], "a group green sooner than its intergreen after one it conflicts with")

    def test_a_call_with_no_check_out_is_offered_again(self):
        rec, ask = today.crossroads(), [{"t": 60, "id": "tSW"}]
        go = next(x for x in self.run_plan(rec, t=400, asks=ask, leaves=[])["served"] if x["id"] == "tSW")["go"]
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 8, "id": "tSW"}])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 1)
        self.assertAlmostEqual(r["called"]["tSW"], go + 8 - 60, delta=0.6)
        r = self.run_plan(rec, t=600, asks=ask, leaves=[])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 3)
        self.assertLess(r["called"]["tSW"], 300)

    def test_two_trams_one_after_the_other(self):
        rec, ask = today.crossroads(), [{"t": 60, "id": "tSW"}, {"t": 70, "id": "tSW"}]
        go = self.run_plan(rec, t=400, asks=ask, leaves=[])["goes"]["tSW"][0]
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 6, "id": "tSW"}, {"t": go + 12, "id": "tSW"}])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 1)
        self.assertAlmostEqual(r["called"]["tSW"], go + 12 - 60, delta=0.6)
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 6, "id": "tSW"}])
        self.safe(r)
        go2 = r["goes"]["tSW"][1]
        self.assertLess(go2 - go, SECOND, "the turn's length is the core's own")
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 6, "id": "tSW"}, {"t": go2 + 6, "id": "tSW"}])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 2)
        self.assertAlmostEqual(r["called"]["tSW"], go2 + 6 - 60, delta=0.6)

    def test_the_cars_queued_before_a_tram_go_first(self):
        # (today's scene, #1190: the cars go at first, stay while they are said to stand there, no go of the tram's in between,
        # and it comes after them, within the least green and the change. A queue that lasts longer is cut where the tram's
        # limit needs it, with room for the other street's turn (83.5 s here): today's program holds the tram for good. The limit runs
        # from LATE s after the call)
        ids = ["t", "c1", "c2"]
        rec = record({"t": "tram", "c1": "car", "c2": "car"}, [("t", "c1"), ("t", "c2"), ("c1", "c2")])
        asks = [{"t": t, "id": "t"} for t in range(60, 300, 10)]
        for g in ids[1:]:
          for till in (80, 200):
            r = self.run_plan(rec, t=300, asks=asks, leaves=[], flushes=[{"from": 60, "to": till, "id": "t", "g": g}])
            self.kept(r)
            goes, ends = r["goes"].get(g, []), r["ends"].get(g, [])
            go = max([0] + [t for t in goes if t <= 60]) if any(a <= 60 < b for a, b in zip([0] + goes, ends)) else next(t for t in goes if t > 60)
            self.assertLess(go, 60 + 8 + 10, (g, r["goes"]))
            end, tram = next(t for t in ends if t > max(go, 60)), next(t for t in r["goes"]["t"] if t > 60)
            if till == 80:
                self.assertGreaterEqual(end, till, (g, r["goes"], r["ends"]))
                self.assertTrue(till < tram < till + 8 + 10 + 10, (g, r["goes"]))
            else:
                self.assertGreaterEqual(end, 80, (g, r["goes"], r["ends"]))
                self.assertTrue(60 + LATE < tram <= 60 + LATE + r["bounds"]["t"] + 0.6, (g, r["goes"], r["bounds"]))

    def test_a_shared_section_is_one_way_at_a_time(self):
        rec, _ = today.interlaced()
        cid = {(c["kind"], c["groups"][0]): c["id"] for c in rec["contacts"]}
        r = self.run_plan(rec, t=120)
        self.safe(r)
        self.assertEqual((r["aspects"]["tE"], r["aspects"]["tW"]), (["stop"], ["stop"]))
        self.assertIn("go", r["aspects"]["tW2"])
        base = [{"t": 50, "c": cid[("in", "tE")]}]
        gE = next(t for t in self.run_plan(rec, t=200, pulses=base, leaves=[])["goes"]["tE"] if t >= 50)
        self.assertLess(gE - 50, 12)
        plan = base + [{"t": gE + 2, "c": cid[("in", "tW")]}, {"t": gE + 4, "c": cid[("enter", "tE")]}, {"t": gE + 34, "c": cid[("out", "tE")]}]
        r = self.run_plan(rec, t=300, pulses=plan, leaves=[])
        self.assertEqual(r["overlap"][:5], [])
        gW = next(t for t in r["goes"]["tW"] if t >= gE)
        self.assertGreaterEqual(gW, gE + 34)
        self.assertLess(gW, gE + 37)
        self.assertEqual([t for t in r["goes"]["tE"] if t > gE], [], "the eastbound's go came again with nobody calling")
        # (its go ended behind the tram that entered, GAP s on)
        self.assertLess(r["ends"]["tE"][0], gE + 4 + 3 + 1)
        r = self.run_plan(rec, t=200, pulses=plan[:-1], leaves=[])
        self.assertEqual([t for t in r["goes"].get("tW", []) if t >= gE], [])
        # (eastbound trams one after another, each calling before the last is out: the westbound one that waits comes next.
        # Today they keep it out for good)
        more = [{"t": t, "c": cid[(k, "tE")]} for i in range(12) for k, t in (("in", 50 + 20 * i), ("enter", 62 + 20 * i), ("out", 90 + 20 * i))]
        r = self.run_plan(rec, t=330, pulses=[*more, {"t": 70, "c": cid[("in", "tW")]}], leaves=[])
        self.assertEqual(r["overlap"][:5], [])
        self.assertTrue(r["goes"].get("tW"), "kept out by the trams of the other way")

    def test_every_controller(self):
        self.skipTest("on the core: Program.test_every_record")

    def test_jiraskovo_namesti(self):
        self.skipTest("on the core: Program.test_every_record, on the built file")


class Program(unittest.TestCase):
    """src/coreProgram.js: what the page asks of the core and today's controller does not have."""

    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(240, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.route("**/junction-test", lambda r: r.fulfill(body="<!doctype html>", content_type="text/html"))
        cls.page.goto(cls.url + "/junction-test")

    tearDownClass = classmethod(today.Controller.tearDownClass.__func__)

    def ask(self, rec, script, demand=False, **more):
        """script(J, out, to(t)) on the record's core; to(t): run on to t, `each` before every 0.1 s."""
        return self.page.evaluate("""async ([rec, plan, more]) => {
          const { CoreProgram } = await import('/src/coreProgram.js');
          const J = new CoreProgram(plan, rec), out = {};   // (rec: the script's too)
          const to = (t, each = null) => { while (J.clock < t - 1e-9) { each?.(); J.update(0.1); } };
          (""" + script + """)(J, out, to, more);
          return out;
        }""", [rec, jp.from_record(rec, demand), more])

    def test_a_named_tram_checks_itself_out(self):
        # (the first tram's calls were dropped, its goes unused: its check-out takes nothing of the second's)
        rec = record({"t": "tram", "c": "car"}, [("t", "c")], contacts=[{"id": "in", "kind": "in", "groups": ["t"], "at": [0, 0, 1]}, {"id": "out", "kind": "out", "groups": ["t"], "at": [0, 0, 1]}])
        r = self.ask(rec, """(J, out, to) => {
          J.pulse('in', J.clock, 'a'); J.pulse('in', J.clock, 'a'); out.two = J.waiting('t');
          J.request('t', J.clock, 'a'); out.again = J.waiting('t');
          J.pulse('in', J.clock, 'b'); J.pulse('out', J.clock, 'a'); out.one = J.waiting('t');
          J.pulse('out', J.clock, 'a'); out.b = J.waiting('t');
          out.none = J.pulse('out', J.clock, 'a'); out.still = J.waiting('t'); J.gone('b'); out.gone = J.waiting('t'); }""")
        self.assertEqual(r, {"two": 2, "again": 2, "one": 2, "b": 1, "none": None, "still": 1, "gone": 0})

    def test_a_check_in_of_two_groups(self):
        rec = record({"t": "tram", "s": "tram", "c": "car"}, [("t", "s"), ("t", "c"), ("s", "c")],
                     contacts=[{"id": "in", "kind": "in", "groups": ["t", "s"], "at": [0, 0, 1]}, {"id": "outT", "kind": "out", "groups": ["t"], "at": [0, 0, 1]}])
        r = self.ask(rec, """(J, out, to) => { to(20); J.pulse('in', J.clock + 5, 'a'); out.both = [J.waiting('t'), J.waiting('s')];
          J.move('a', J.clock + 9); out.ready = ['t', 's'].map((i) => J.byId.get(i).calls[0].ready - J.clock);
          to(60); J.pulse('outT', J.clock, 'a'); out.after = [J.waiting('t'), J.waiting('s'), J.called('s')]; }""")
        self.assertEqual((r["both"], r["after"]), ([1, 1], [0, 0, False]))
        self.assertEqual([round(x, 6) for x in r["ready"]], [9, 9])

    def test_one_check_out_of_two_heads(self):
        # (ct2203514435: two heads one after the other on one track, each with its check-in, one check-out past both. The tram's
        # calls of both go, its second collector's stay)
        rec = record({"t": "tram", "s": "tram", "c": "car"}, [("t", "c"), ("s", "c")],
                     contacts=[{"id": f"in{g}", "kind": "in", "groups": [g], "at": [0, 0, 1]} for g in "ts"] + [{"id": "out", "kind": "out", "groups": ["s", "t"], "at": [0, 0, 1]}])
        r = self.ask(rec, """(J, out, to) => { const n = () => [J.waiting('t'), J.waiting('s')];
          for (const k of [1, 2]) { J.pulse('int', J.clock, 'a'); J.pulse('ins', J.clock, 'a'); } J.pulse('ins', J.clock, 'b'); to(60);
          out.all = n(); J.pulse('out', J.clock, 'a'); out.one = n(); J.pulse('out', J.clock, 'a'); out.two = n(); }""")
        self.assertEqual(r, {"all": [2, 3], "one": [1, 2], "two": [0, 1]})

    def test_a_section_s_ends_take_turns_in_a_stream(self):
        # (eastbound trams one every 10 s, each calling before the one before it is in: their go would never end by itself, and
        # nobody else here asks. It ends once the westbound one has waited its limit, which goes when they are out; never both in)
        rec, _ = today.interlaced()
        r = self.ask(rec, """(J, out, to) => { const by = (k, g) => rec.contacts.find((c) => c.kind === k && c.groups.includes(g)).id;
          const E = [], W = { from: 70 }; let n = 0; out.both = 0; out.bound = J.byId.get('tW').bound;
          to(400, () => { const t = J.clock;
            if (t >= 50 + 10 * n) { E.push({ who: `e${n++}`, at: t + 12 }); J.pulse(by('in', 'tE'), t, E.at(-1).who); }
            const q = E.find((x) => !x.in);
            if (q && t >= q.at && J.open('tE') && t >= (out.last ?? 0) + 5) { q.in = t; out.last = t; J.pulse(by('enter', 'tE'), t, q.who); }
            for (const x of E) if (x.in && !x.out && t >= x.in + 28) { x.out = t; J.pulse(by('out', 'tE'), t, x.who); }
            if (t >= 70 && !W.called) { W.called = true; J.pulse(by('in', 'tW'), t, 'w'); }
            if (W.called && !W.in && J.aspect('tW') === 'go') { W.in = t; J.pulse(by('enter', 'tW'), t, 'w'); }
            if (W.in && !W.out && t >= W.in + 28) { W.out = t; J.pulse(by('out', 'tW'), t, 'w'); }
            if (W.in && !W.out && E.some((x) => x.in && !x.out)) out.both++; });
          out.west = W.in ?? null; out.after = E.filter((x) => x.in > W.out).length; }""")
        self.assertEqual(r["both"], 0)
        self.assertIsNotNone(r["west"], "kept out for good")
        self.assertLess(r["west"] - 70, r["bound"] + 28 + 3 + 8, r)
        self.assertGreater(r["after"], 3, "the eastbound ones after it")

    def test_walkers_wait_for_a_gap_between_the_trams(self):
        # (#1309: with no tram about, at once; while trams call one after another, till their limit and no longer)
        rec = record({"t": "tram"}, [])
        r = self.ask(rec, """(J, out, to) => { const w = 'jtest~walk';
          const press = () => { const at = J.clock; J.request(w); return at; };
          to(30); let at = press(); to(60, () => { if (J.aspect(w) === 'green' && !out.free) out.free = J.clock - at; });
          J.request('t', J.clock, 'a'); at = press(); to(80, () => { if (J.aspect(w) === 'green') out.under = true; });
          J.leave('t', 'a'); const left = J.clock; to(110, () => { if (J.aspect(w) === 'green' && !out.gap) out.gap = J.clock - left; });
          to(140); at = press(); let n = 0;
          to(400, () => { if (Math.floor(J.clock / 10) > n) { n = Math.floor(J.clock / 10); J.leave('t', n - 1); J.request('t', J.clock, n); } if (J.aspect(w) === 'green' && !out.most) out.most = J.clock - at; });
          out.bound = J.byId.get(w).bound; }""", demand=True)
        self.assertLess(r["free"], 12)
        self.assertNotIn("under", r)
        self.assertLess(r["gap"], 12)
        self.assertGreater(r["most"], r["bound"] - 20)
        self.assertLessEqual(r["most"], r["bound"] + 0.6)

    def test_what_a_driver_reads(self):
        rec = record({"t": "tram", "c": "car"}, [("t", "c")])
        r = self.ask(rec, """(J, out, to) => { to(40); J.request('t', J.clock, 'a'); out.seen = []; let was = null;
          to(90, () => { const a = J.aspect('t'); if (a !== was) { was = a; out.seen.push(a); }
            if (a === 'stop' && J.toGo('t') < Infinity) out.count = Math.max(out.count ?? 0, J.toGo('t'));
            if (a === 'warn') { out.warn = Math.max(out.warn ?? 0, J.warnLeft('t')); out.least = Math.min(out.least ?? 9, J.warnLeft('t')); }
            if (a === 'go' && J.toGo('t') !== 0) out.wrong = true; });
          out.hold = J.holdLeft('t'); out.text = J.describe('t'); out.shared = J.shared('t'); }""")
        self.assertEqual(r["seen"][:4], ["stop", "go", "warn", "stop"])
        self.assertNotIn("wrong", r)
        self.assertGreater(r["count"], 1)
        self.assertAlmostEqual(r["warn"], 3, delta=0.6)
        self.assertLess(r["least"], 0.6)
        self.assertTrue(0 <= r["hold"] <= 10)
        self.assertEqual(r["shared"], "")
        self.assertRegex(r["text"], r"^core stage \d/2")

    def test_preference_by_the_option(self):
        """A place with no preference on record keeps its tram for its turn; the menu's option puts the tram in at once."""
        rec = record({"t": "tram", "a": "car", "b": "car"}, [("t", "a"), ("t", "b"), ("a", "b")])
        r = self.page.evaluate("""async ([rec, plan]) => {
          const { CoreProgram } = await import('/src/coreProgram.js'), out = [];
          for (const options of [{}, { prefer: 2 }]) {
            const waits = [];
            let text = '';
            for (let at = 100; at < 200; at += 5) {
              const J = new CoreProgram(plan, rec, options);
              while (J.clock < at) J.update(0.1);
              if (J.aspect('t') !== 'stop') continue;
              J.request('t', J.clock, 'a');
              const from = J.clock;
              while (J.aspect('t') !== 'go' && J.clock < from + 300) J.update(0.1);
              waits.push(J.clock - from);
              text = J.describe('t');
            }
            out.push({ n: waits.length, mean: waits.reduce((a, b) => a + b, 0) / waits.length, most: Math.max(...waits), text });
          }
          return out;
        }""", [rec, {**jp.from_record(rec), "prefer": 0}])
        told, option = r
        self.assertGreater(told["n"], 5)
        self.assertLess(option["mean"], told["mean"], r)
        self.assertLessEqual(option["most"], 90, r)
        self.assertIn("no preference here", told["text"])
        self.assertIn("preference by the option", option["text"])

    def test_what_a_head_shows(self):
        """The call bar before the go, and the end of go: told by the go itself, or with the menu's option by the bar."""
        r = self.page.evaluate("""async () => { const { headShow } = await import('/src/junction.js');
          const see = (...a) => { const s = new Set(); for (let t = 0; t < 4; t += 0.05) { const h = headShow(a[0], 'left', t, a[1], a[2], a[3]); s.add(`${h.blink ? 'dark' : 'lit'} ${h.call}`); } return [...s].sort(); };
          return { called: see('stop', true, 20), soon: see('stop', true, 2), none: see('stop', false, 2), go: see('go', true, 0), goBar: see('go', true, 0, true),
            soonBar: see('stop', true, 2, true), end: see('warn', true, 5), endBar: see('warn', false, 5, true), way: headShow('go', 'left', 0, true, 0) }; }""")
        self.assertEqual(r["called"], ["lit on"])
        self.assertEqual(r["soon"], ["lit off", "lit on"])
        self.assertEqual(r["soonBar"], r["soon"])
        self.assertEqual(r["none"], ["lit off"])
        self.assertEqual((r["go"], r["goBar"]), (["lit off"], ["lit off"]))
        self.assertEqual(r["end"], ["dark off", "lit off"])
        self.assertEqual(r["endBar"], ["lit off", "lit on"])
        self.assertEqual(r["way"], {"aspect": "go", "goDir": "left", "blink": False, "call": "off"})

    def test_plans_that_do_not_fit_are_not_run(self):
        rec = record({"t": "tram", "c": "car"}, [("t", "c")])
        J = {"graph": "g", "junctions": [rec]}
        body = json.dumps(J)
        good = {"format": 1, "graph": "g", "junctions": f"{zlib.crc32(body.encode()):08x}", "plans": [jp.from_record(rec)]}
        other = jp.from_record(record({"t": "tram", "x": "car"}, [("t", "x")]))
        cases = {"good": good, "none": None, "graph": {**good, "graph": "h"}, "build": {**good, "junctions": "00000000"}, "groups": {**good, "plans": [other]}, "short": {**good, "plans": []},
                 "unread": {}, "format": {**good, "format": 2}, "no plans": {k: v for k, v in good.items() if k != "plans"}}
        r = self.page.evaluate("""async ([J, body, cases]) => { const { readPlans } = await import('/src/coreProgram.js'), bytes = new TextEncoder().encode(body);
          return Object.fromEntries(Object.entries(cases).map(([k, f]) => { const r = readPlans(f, J, bytes, new Set()); return [k, [r.plans?.size ?? null, r.why]]; })); }""", [J, body, cases])
        self.assertEqual(r.pop("good"), [1, None])
        for k, (plans, why) in r.items():
            self.assertIsNone(plans, k)
            self.assertIn("city.plans.json", why, k)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_every_record(self):
        # (every record of the city 600 s, a tram for each tram group every 90 s, called and checked out by its wire contacts where
        # the record has them, 6 s into its go. Watched from outside, by the plan's seconds: no two conflicting groups open, no
        # intergreen or least green cut, nobody waits past their limit and the half second to the next decision, every
        # group gets its go. A shared section's way that is taken is outside the limit)
        plans, J, _ = jp.records()
        res = self.page.evaluate("""async ([recs, plans]) => {
          const { CoreProgram } = await import('/src/coreProgram.js'), out = { bad: [], worst: { tram: 0, car: 0, walk: 0 }, trams: [], wired: 0 };
          recs.forEach((rec, n) => {
            const P = new CoreProgram(plans[n], rec), G = P.groups, trams = P.trams.map((g) => g.id), went = new Set(), run = [];
            const wire = (kind, id) => (rec.contacts ?? []).find((c) => c.kind === kind && c.groups.includes(id))?.id ?? null;
            const was = new Map(G.map((g) => [g.id, g.on])), at = new Map(G.map((g) => [g.id, -1e6])), red = new Map();
            const waited = (g, w, what) => { out.worst[g.kind] = Math.max(out.worst[g.kind], w); if (w > g.bound + 0.5 + 1e-6) out.bad.push([rec.ctl, g.id, what, w, g.bound]); };
            for (const g of G) if (g.always && !g.on) red.set(g.id, 0);
            for (let k = 0; k < 1200; k++) {
              const t = k / 2;
              trams.forEach((id, i) => {
                if (t < 30 || (t - 30 - 13 * i) % 90 !== 0) return;
                const x = { id, who: `${id}#${t}`, from: t, go: null, in: wire('in', id), enter: wire('enter', id), out: wire('out', id) };
                if (x.in) { P.pulse(x.in, P.clock, x.who); out.wired++; } else P.request(id, P.clock, x.who);
                run.push(x);
              });
              for (const g of G) if (g.button && k % 60 === 0) { P.request(g.id); if (!g.on && !red.has(g.id)) red.set(g.id, t); }
              P.update(0.5);
              const now = P.clock;
              for (const x of run) {
                const g = P.byId.get(x.id);
                if (x.go === null && g.blocked) x.from = now;
                if (x.go === null && g.on) { x.go = now; waited(g, now - x.from, 'tram'); out.trams.push(now - x.from); }
                if (x.go !== null && x.enter && !x.entered && now >= x.go + 3) { x.entered = true; P.pulse(x.enter, now, x.who); }
                if (x.go !== null && !x.gone && now >= x.go + 6) { x.gone = true; if (x.out) P.pulse(x.out, now, x.who); else P.leave(x.id, x.who); }
                if (x.go === null) waited(g, now - x.from, 'tram, still');
              }
              for (const [a, b, ab, ba] of plans[n].ig) for (const [f, g, s] of [[a, b, ab], [b, a, ba]]) {
                if (f < g && P.open(f) && P.open(g)) out.bad.push([rec.ctl, f, g, 'both open', now]);
                if (P.byId.get(g).on && !was.get(g)) {
                  const ran = P.byId.get(f).on ? -1 : was.get(f) ? 0 : now - at.get(f);   // (s since the other's end)
                  if (ran < s - 1e-6) out.bad.push([rec.ctl, f, g, 'too soon', ran, s]);
                }
              }
              for (const g of G) {
                if (g.on && !was.get(g.id)) { went.add(g.id); at.set(g.id, now); if (red.has(g.id)) { waited(g, now - red.get(g.id), 'waited'); red.delete(g.id); } }
                if (!g.on && was.get(g.id)) { if (at.get(g.id) > 0 && now - at.get(g.id) < g.min - 1e-6) out.bad.push([rec.ctl, g.id, 'short', now - at.get(g.id), g.min]); at.set(g.id, now); if (g.always) red.set(g.id, now); }
                if (g.on) went.add(g.id);
                if (red.has(g.id)) waited(g, now - red.get(g.id), 'waits');
                was.set(g.id, g.on);
              }
            }
            for (const g of G) if (!went.has(g.id)) out.bad.push([rec.ctl, g.id, 'never']);
          });
          out.n = out.bad.length; out.bad = out.bad.slice(0, 12);
          out.mean = out.trams.reduce((a, b) => a + b, 0) / out.trams.length; delete out.trams;
          return out; }""", [J["junctions"], plans])
        print(f"\n  every record on the core: the longest waits {res['worst']}, a tram's mean {res['mean']:.1f} s; {res['wired']} called by wire contact", file=sys.stderr)
        self.assertEqual(res["bad"], [], res["n"])
        self.assertGreater(res["wired"], 1000)


if __name__ == "__main__":
    faulthandler.enable()
    unittest.main()
