# SPDX-License-Identifier: AGPL-3.0-or-later
"""The junction controller (#33): junctions built in code through tools/junctions.py's paths and conflicts (a T
junction, a crossroads with a tram turning, a signalled crossing alone), one real junction of line 17 from the
built records (Jiráskovo náměstí, skipped without data/city.heads.json) and every junction of the city
(data/city.junctions.json, skipped without it), each run on src/junction.js in a page:
    python -P -E tools/test_junction.py (own free-port server)."""
import faulthandler
import json
import math
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402
import junctions as jn  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REAL = "j4696978825"    # Jiráskovo náměstí (lines 5 and 17), #33's note of 2026-12-06

# A controller run for plan.t s at 0.1 s steps, the requests at their times: every step, each pair of conflicting groups
# both open (`overlap`); each group's green that came sooner after a conflicting group's ended than their intergreen
# (`ig`); each group's greens; each request and when its group went; the seconds each group's call was lit
# (`called`). Check-out is on unless `checkout` is false: the trams check out at the given times (`leaves`), or where
# none are given, each `pass` s (6 by default) after its group's go.
SIM = """async ([rec, plan]) => {
  const { Junction } = await import('/src/junction.js');
  const J = new Junction(rec, { cycle: plan.cycle ?? 75, checkout: plan.checkout ?? true });
  const auto = plan.checkout !== false && !plan.leaves, pass = plan.pass ?? 6;
  const tram = new Set(rec.groups.filter((g) => g.kind === 'tram').map((g) => g.id));
  const dt = 0.1, out = { overlap: [], ig: [], greens: {}, goes: {}, ends: {}, served: [], aspects: {}, called: {} };
  const lastEnd = new Map(), was = new Map(rec.groups.map((g) => [g.id, J.green.has(g.id)]));
  const asks = [...(plan.asks || [])].sort((a, b) => a.t - b.t), pending = [];
  let leaves = [...(plan.leaves || [])], ai = 0;
  const pulses = [...(plan.pulses || [])].sort((a, b) => a.t - b.t), probes = [...(plan.probes || [])].sort((a, b) => a - b);
  let pi = 0, qi = 0;
  out.probes = [];
  out.pulsed = [];
  const went = (id, go) => { if (auto && tram.has(id)) leaves.push({ t: go + pass, id }); };
  for (let k = 0; k * dt < plan.t; k++) {
    for (const l of leaves.filter((l) => l.t <= J.clock + 1e-9).sort((a, b) => a.t - b.t)) J.leave(l.id);
    leaves = leaves.filter((l) => l.t > J.clock + 1e-9);
    while (ai < asks.length && asks[ai].t <= J.clock + 1e-9) {
      const a = asks[ai++];
      J.request(a.id, a.ready ?? J.clock);
      // (change: the s a change of stage under way at the call still takes, until the last group it starts goes)
      const x = { id: a.id, asked: +J.clock.toFixed(2), ready: a.ready ?? +J.clock.toFixed(2),
        change: J.next === null ? 0 : +Math.max(0, ...[...J.starting.values()].map((v) => v - J.clock)).toFixed(2) };
      if (J.green.has(a.id)) { out.served.push({ ...x, go: x.asked }); went(a.id, x.asked); } // (asked while it goes)
      else pending.push(x);
    }
    while (pi < pulses.length && pulses[pi].t <= J.clock + 1e-9) {
      const x = pulses[pi++];
      out.pulsed.push([x.c, J.pulse(x.c, x.ready ?? J.clock)]);
    }
    while (qi < probes.length && probes[qi] <= J.clock + 1e-9) {
      qi++;
      out.probes.push(Object.fromEntries([...tram].map((id) => [id, J.waiting(id)])));
    }
    // (cars queued on a tram's track before its stop line, said each step from `from` to `to`: Junction.flush)
    for (const f of plan.flushes || []) if (J.clock >= f.from - 1e-9 && J.clock < f.to) J.flush(f.id, f.g);
    J.update(dt);
    for (const g of rec.groups) {
      const gr = J.green.has(g.id);
      if (gr && !was.get(g.id)) {
        out.greens[g.id] = (out.greens[g.id] || 0) + 1;
        (out.goes[g.id] ||= []).push(+J.clock.toFixed(2));
        for (const [o, t] of lastEnd) {
          const ig = J.intergreen(o, g.id);
          if (ig !== null && J.clock - t < ig - 1e-6) out.ig.push([o, g.id, +(J.clock - t).toFixed(2), +ig.toFixed(2)]);
        }
        for (let i = pending.length - 1; i >= 0; i--) if (pending[i].id === g.id) {
          out.served.push({ ...pending[i], go: +J.clock.toFixed(2) });
          went(g.id, J.clock);
          pending.splice(i, 1);
        }
      }
      if (!gr && was.get(g.id)) { lastEnd.set(g.id, J.clock); (out.ends[g.id] ||= []).push(+J.clock.toFixed(2)); }
      was.set(g.id, gr);
      (out.aspects[g.id] ||= new Set()).add(J.aspect(g.id));
      if (J.called(g.id)) out.called[g.id] = +((out.called[g.id] || 0) + dt).toFixed(1);
    }
    for (const [a, m] of J.conf) for (const b of m.keys()) {
      if (a < b && J.open(a) && J.open(b)) out.overlap.push([+J.clock.toFixed(1), a, b]);
    }
  }
  for (const k in out.aspects) out.aspects[k] = [...out.aspects[k]].sort();
  out.unserved = pending;
  out.stages = J.stages.map((s) => s.groups);
  out.igIn = {};   // (each group's longest intergreen from a group it conflicts with)
  for (const [b, m] of J.conf) out.igIn[b] = Math.max(0, ...[...m.keys()].map((a) => J.intergreen(a, b)));
  return out;
}"""


def head(kind, gid, stop, exits=None, **kw):
    h = {"id": gid, "kind": kind, "ctl": "jtest", "group": gid, "stop": stop}
    if exits is not None:
        h["exits"] = exits
    h.update(kw)
    return h


def walker(gid, a, b, button=False):
    return [head("walk", f"{gid}>0", list(a), faces=list(b), button=button) | {"group": gid},
            head("walk", f"{gid}>1", list(b), faces=list(a), button=button) | {"group": gid}]


def scene(heads, track, roads, routes=()):
    return jn.record("jtest", heads, track, roads, lambda h: None, list(routes))


def straight(*segs):
    """Edges from [(a node, b node, [(x, y)...])]."""
    return jn.Edges([s[2] for s in segs], [s[0] for s in segs], [s[1] for s in segs])


def t_junction():
    """A street along x with both tracks on it (eastbound y 1.5, westbound y -1.5) and a side street from the south at x
    0; a car head on the side street 10 m before the junction, two on the street from the west (straight on along the
    tracks, and right into the side street over them); a walkers' crossing over the side street 8 m south of it."""
    track = straight((0, 1, [(-100, 1.5), (100, 1.5)]), (2, 3, [(100, -1.5), (-100, -1.5)]))
    # road nodes: 0 west, 1 the junction, 2 east, 3 south
    roads = straight((0, 1, [(-100, 0), (0, 0)]), (1, 2, [(0, 0), (100, 0)]), (3, 1, [(0, -60), (0, 0)]))
    heads = [head("tram", "tE", [0, 90000, 1], [[0, 1]]), head("tram", "tW", [1, 90000, 1], [[1, 1]]),
             head("car", "cS", [2, 50000, 1], [[0, -1], [1, 1]]), head("car", "cW", [0, 90000, 1], [[1, 1]]),
             head("car", "cWr", [0, 90000, 1], [[2, -1]])]
    heads += walker("wS", (-4, -8), (4, -8))
    return scene(heads, track, roads)


def crossroads():
    """Two streets crossing at (0, 0); the track comes from the south and turns west there; car heads on the streets from
    the north and the east, 10 m before the crossing; a walkers' crossing over the north street."""
    track = straight((0, 1, [(0, -100), (0, 0)]), (1, 2, [(0, 0), (-100, 0)]))
    # road nodes: 0 north, 1 the crossing, 2 south, 3 east, 4 west
    roads = straight((0, 1, [(0, 100), (0, 0)]), (1, 2, [(0, 0), (0, -100)]), (3, 1, [(100, 0), (0, 0)]),
                     (1, 4, [(0, 0), (-100, 0)]))
    heads = [head("tram", "tSW", [0, 90000, 1], [[1, 1]]),
             head("car", "cN", [0, 90000, 1], [[1, 1], [2, -1], [3, 1]]),
             head("car", "cE", [2, 90000, 1], [[0, -1], [1, 1], [3, 1]])]
    heads += walker("wN", (-5, 8), (5, 8))
    return scene(heads, track, roads)


def crossing_alone():
    """Both tracks along x and a walkers' crossing over them at x 0, with a button; nothing else."""
    track = straight((0, 1, [(-100, 1.5), (100, 1.5)]), (2, 3, [(100, -1.5), (-100, -1.5)]))
    heads = [head("tram", "tE", [0, 90000, 1], [[0, 1]]), head("tram", "tW", [1, 90000, 1], [[1, 1]])]
    heads += walker("wX", (0, -5), (0, 5), button=True)
    return scene(heads, track, straight())


def merge(routes=True, parts=False):
    """Two tracks merging at (0, 0) into one going west: one from the south (its head tS 10 m before the switch, a stop
    40 m before the head on its route), one from the east (tE, 10 m before it, a free track on its route). parts: the
    record with what it was made of, (record, track, roads, heads, routes)."""
    track = straight((0, 1, [(0, -200), (0, 0)]), (1, 2, [(0, 0), (-200, 0)]), (3, 1, [(200, 0), (0, 0)]))
    heads = [head("tram", "tS", [0, 190000, 1], [[1, 1]]), head("tram", "tE", [2, 190000, 1], [[1, 1]])]
    rs = [{"edges": [[0, 1, 0.0, 200.0], [1, 1, 0.0, 200.0]], "stops": [["U1Z1P", 150.0, 0]]},
          {"edges": [[2, 1, 0.0, 200.0], [1, 1, 0.0, 200.0]], "stops": []}]
    rec = scene(heads, track, straight(), rs if routes else ())
    return (rec, track, straight(), heads, rs) if parts else rec


def interlaced():
    """Two tracks along x, 3 m apart, that run 0.4 m apart from x -30 to 30 (an interlaced track): eastbound edge 0 with
    its head tE 20 m before the tracks close up, westbound edge 1 with tW as far before its end and a second head tW2
    just past the section on its way. One controller for tE and tW2, another for tW, as two junctions' heads come."""
    track = straight((0, 1, [(-200, 1.5), (-40, 1.5), (-30, 0.2), (30, 0.2), (40, 1.5), (200, 1.5)]),
                     (2, 3, [(200, -1.5), (40, -1.5), (30, -0.2), (-30, -0.2), (-40, -1.5), (-200, -1.5)]))
    heads = [head("tram", "tE", [0, 140000, 1], [[0, 1]]), head("tram", "tW", [1, 140000, 1], [[1, 1]]) | {"ctl": "jfar"},
             head("tram", "tW2", [1, 242000, 1], [[1, 1]])]
    L = track.length(0)
    routes = [{"edges": [[0, 1, 0.0, L]], "stops": []}, {"edges": [[1, 1, 0.0, L]], "stops": []}]
    secs = jn.sections_of(track, routes, heads, log=lambda *a: None)
    return jn.record("jtest", heads, track, straight(), lambda h: None, routes, secs), secs


def pairs(rec):
    return {frozenset(c[:2]) for c in rec["conflicts"]}


class Paths(unittest.TestCase):
    """The build's side: tools/junctions.py's paths and conflicts on the scenes."""

    def test_t_junction_conflicts(self):
        p = pairs(t_junction())
        self.assertIn(frozenset(("tW", "cS")), p)      # (the side street crosses the westbound track)
        self.assertIn(frozenset(("cS", "wS")), p)
        self.assertIn(frozenset(("cWr", "wS")), p)     # (the right turn into the side street)
        self.assertIn(frozenset(("cWr", "tW")), p)
        self.assertIn(frozenset(("cS", "cW")), p)
        self.assertNotIn(frozenset(("cW", "tE")), p)   # (straight on along the tracks)
        self.assertNotIn(frozenset(("tE", "tW")), p)   # (side by side, either way: no meeting)
        self.assertNotIn(frozenset(("tE", "wS")), p)

    def test_a_tram_turning_meets_the_cross_street(self):
        p = pairs(crossroads())
        self.assertIn(frozenset(("tSW", "cE")), p)
        self.assertIn(frozenset(("tSW", "cN")), p)
        self.assertIn(frozenset(("cN", "wN")), p)

    def test_a_head_at_a_fork_looks_as_far_on_every_leg(self):
        # (Výtoň under the bridge, #1487: the stop line 1.7 m before the fork, a zebra 32 m past it on one leg; from a
        # stop line further back a path still ends EXIT_IN m into the exit)
        E = jn.Edges([[(0, 0), (100, 0)], [(100, 0), (200, 0)], [(100, 0), (100, 80)]], [0, 1, 1], [1, 2, 3])
        far = lambda m: {k: round(sum(math.dist(p, q) for p, q in zip(v, v[1:])), 1)  # noqa: E731
                         for k, v in E.path((0, m, 1), [(1, 1), (2, 1)], at_fork=jn.AT_FORK).items()}
        self.assertEqual(far(98.3), {(1, 1): jn.STRAIGHT, (2, 1): jn.STRAIGHT})
        self.assertEqual(far(90.0), {(1, 1): 10 + jn.EXIT_IN, (2, 1): 10 + jn.EXIT_IN})

    def test_a_crossing_alone(self):
        rec = crossing_alone()
        p = pairs(rec)
        self.assertEqual(p, {frozenset(("tE", "wX")), frozenset(("tW", "wX"))})
        self.assertTrue(next(g for g in rec["groups"] if g["id"] == "wX")["button"])

    def test_the_distances_are_from_the_stop_line(self):
        # (cS stops 10 m before the junction's node, the westbound track at y -1.5 8.5 m on; tW stops at x 10, the side
        # street 10 m on; they meet within the two half widths, 2.3 m, of that point, at the least sum)
        c = next(c for c in t_junction()["conflicts"] if set(c[:2]) == {"tW", "cS"})
        d = dict(zip(c[:2], c[2:]))
        self.assertTrue(8.5 - 2.4 <= d["cS"] <= 8.5 + 0.1, d)
        self.assertTrue(10 - 2.4 <= d["tW"] <= 10 + 0.1, d)
        self.assertLess(abs(d["cS"] + d["tW"] - (18.5 - 2.3 * 2 ** 0.5)), 0.6, d)

    def test_the_stop_before_a_tram_head(self):
        track = straight((0, 1, [(-200, 0), (200, 0)]))
        routes = [{"edges": [[0, 1, 0.0, 400.0]], "stops": [["U1Z1P", 120.0, 0], ["U2Z1P", 300.0, 0]]}]
        h = head("tram", "t", [0, 200000, 1], [[0, 1]])
        self.assertEqual(jn.stops_before(h, routes, track), [["U1Z1P", 80.0]])


    def test_the_wire_contacts(self):
        rec = merge()
        self.assertIn(frozenset(("tS", "tE")), pairs(rec))
        cs = {(c["kind"], tuple(c["groups"])): c for c in rec["contacts"]}
        # (check-in IN_BACK m before the stop sign 40 m before tS's head: a tram at the sign has its first collector,
        # 4.5 m behind its front, past it and its second, 15 m on, before it; on tE's free track FREE_IN m out)
        self.assertEqual(cs[("in", ("tS",))]["at"], [0, round((150 - jn.IN_BACK) * 1000), 1])
        self.assertTrue(4.5 < jn.IN_BACK < 4.5 + 15)
        self.assertEqual(cs[("in", ("tE",))]["at"], [2, round((190 - jn.FREE_IN) * 1000), 1])
        # (past the merging switch one check-out for both ways in, OUT_PAST m past where they meet at least)
        out = cs[("out", ("tE", "tS"))]
        self.assertEqual(out["at"][0], 1)
        self.assertGreaterEqual(out["at"][1] / 1000 + 10, jn.OUT_MIN)
        self.assertEqual(len(rec["contacts"]), 3)
        self.assertNotIn("contacts", merge(routes=False))

    def test_a_route_from_the_stop_before(self):
        # (a trip that begins at the stop sign 40 m before tS's head: its check-in, IN_BACK m before the sign, lies before
        # its start. The route through puts it there; the trip puts none, so a tram standing at the sign has one contact
        # behind its first collector and none before it. Only where no route runs there, it is at the trip's start)
        _, track, roads, heads, (through, _) = merge(parts=True)
        start = {"edges": [[0, 1, 150.0, 200.0], [1, 1, 0.0, 200.0]], "stops": [["U1Z1P", 0.0, 0]]}
        def ins(rs):
            return [c["at"] for c in scene(heads, track, roads, rs).get("contacts", ()) if c["kind"] == "in" and c["groups"] == ["tS"]]
        self.assertEqual(ins([through, start]), [[0, round((150 - jn.IN_BACK) * 1000), 1]])
        self.assertEqual(ins([start, through]), [[0, round((150 - jn.IN_BACK) * 1000), 1]])
        self.assertEqual(ins([start]), [[0, 150000, 1]])


    def test_a_shared_section(self):
        rec, secs = interlaced()
        self.assertEqual(len(secs), 1)
        sec = rec["sections"][0]
        self.assertEqual(sec["groups"], ["tE", "tW"])
        self.assertEqual(rec["of"], ["jfar", "jtest"])
        # (the tracks close up over 10 m from x -40: under SHARE apart about 1.5 m in, 20 m and that past each head;
        # the section about 77 m)
        for k in (0, 1):
            self.assertAlmostEqual(sec["enter"][k], 21.6, delta=1.5)
            self.assertAlmostEqual(sec["leave"][k] - sec["enter"][k], 77, delta=3)
        # (tW2, 102 m past tW on its way, within WITH_PAST of the section's far end: a tram held there stands in it)
        self.assertEqual(sec["with"], [[], [["tW2", 102.0]]])
        cs = {(c["kind"], tuple(c["groups"])): c["at"] for c in rec["contacts"]}
        self.assertEqual(cs[("enter", ("tE",))], [0, round((140 + jn.ENTER_PAST) * 1000), 1])
        self.assertAlmostEqual(cs[("out", ("tE",))][1] / 1000, 140 + sec["leave"][0] + jn.OUT_PAST, delta=0.1)
        # (two tracks that only cross, or run side by side 3 m apart, share nothing)
        x = straight((0, 1, [(-100, 0), (100, 0)]), (2, 3, [(100, 30), (-100, -30)]), (4, 5, [(100, 3), (-100, 3)]))
        rs = [{"edges": [[k, 1, 0.0, x.length(k)]]} for k in range(3)]
        self.assertEqual(jn.shared_sections(x, rs), [])

    @unittest.skipUnless((ROOT / "data" / "city.heads.json").exists() and (ROOT / "data" / "city.roads.json").exists(),
                         "no data/city.heads.json or city.roads.json (tools/street_graph.py, tools/city_heads.py)")
    def test_malostranske_namesti_s_shared_track(self):
        g, R, H, RT, track, roads, junction_nodes = jn.load()
        said = []
        secs = jn.sections_of(track, RT["routes"], H["heads"], log=said.append)
        # (Letenská's interlaced track: the one section with a head before each end, #1218; its heads are OSM's)
        self.assertEqual([s["heads"] for s in secs], [["5320970452@639-", "4763715025@645+"]], said)
        self.assertTrue(60 < secs[0]["length"] < 90, secs[0])
        self.assertEqual([[w[0] for w in ws] for ws in secs[0]["with"]], [["4763711119@639-"], []])


class Controller(unittest.TestCase):
    """src/junction.js on the scenes and on Jiráskovo náměstí."""

    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(240, exit=True)
        cls.server, cls.url = serve(0)
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.route('**/junction-test', lambda r: r.fulfill(body='<!doctype html>', content_type='text/html'))
        cls.page.goto(cls.url + '/junction-test')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        stop_server(cls.server)
        faulthandler.cancel_dump_traceback_later()

    def run_plan(self, rec, **plan):
        return self.page.evaluate(SIM, [rec, plan])

    def safe(self, r):
        self.assertEqual(r["overlap"][:5], [], "two conflicting groups open at once")
        self.assertEqual(r["ig"][:5], [], "a group green sooner than its intergreen after one it conflicts with")
        self.assertEqual(r["unserved"], [], "a request never served")

    def test_t_junction(self):
        rec = t_junction()
        # (nobody calls: both tram heads go beside the street's straight cars, to an empty track, and stop for the side
        # street's cars and the right turn)
        r = self.run_plan(rec, t=600)
        self.safe(r)
        for g in ("tE", "tW"):
            self.assertGreaterEqual(r["greens"].get(g, 0), 4, g)
            self.assertIn("warn", r["aspects"][g])
        for g in ("cS", "cW", "cWr", "wS"):
            self.assertGreaterEqual(r["greens"].get(g, 0), 4, g)
        self.assertIn("redamber", r["aspects"]["cS"])
        # (the westbound tram calls through the cycle: within a change under way, the stage it led to's minimum and the
        # change to the tram)
        r = self.run_plan(rec, t=600, asks=[{"t": t, "id": "tW"} for t in range(50, 600, 37)])
        self.safe(r)
        for x in r["served"]:
            self.assertLess(x["go"] - x["asked"], 20, x)

    def test_crossroads_with_a_tram_turning(self):
        rec = crossroads()
        asks = [{"t": t, "id": "tSW"} for t in range(60, 600, 120)]
        r = self.run_plan(rec, t=650, asks=asks)
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], len(asks))
        for x in r["served"]:
            self.assertLess(x["go"] - x["asked"], 25)
        for g in ("cN", "cE"):
            self.assertGreaterEqual(r["greens"][g], 5, g)

    def test_a_tram_ready_at_the_stop_before(self):
        # (the turning tram meets every car flow, so goes on demand; it waits at the stop before from 240 s, ready at
        # 260 s: its go not before it is ready, and soon after)
        r = self.run_plan(crossroads(), t=400, asks=[{"t": 240, "id": "tSW", "ready": 260}])
        self.safe(r)
        x = next(x for x in r["served"] if x["id"] == "tSW")
        self.assertGreaterEqual(x["go"], 260 - 0.05)
        self.assertLess(x["go"], 260 + 15)

    def test_a_call_with_no_check_out_is_offered_again(self):
        rec = crossroads()
        # (the tram checks out 8 s into its go: one green, its call lit from the call to the check-out)
        ask = [{"t": 60, "id": "tSW"}]
        r = self.run_plan(rec, t=400, asks=ask, leaves=[])
        go = next(x for x in r["served"] if x["id"] == "tSW")["go"]
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 8, "id": "tSW"}])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 1)
        self.assertAlmostEqual(r["called"]["tSW"], go + 8 - 60, delta=0.3)
        # (it never checks out: its go offered RETRIES times more, then the call dropped)
        r = self.run_plan(rec, t=600, asks=ask, leaves=[])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 3)
        self.assertLess(r["called"]["tSW"], 300)
        # (no check-out detector: one green to a call)
        r = self.run_plan(rec, t=600, asks=ask, checkout=False)
        self.assertEqual(r["greens"]["tSW"], 1)

    def test_a_tram_calling_on_and_on_starves_no_stage(self):
        # (#1160, line 9 s 20296, seed 2: a tram that cannot use its go, behind a car held at its stop line, calls again
        # every 10 s by hand and never checks out. A tram stage and three car stages, every two groups meeting: the turn
        # goes on after the stage each call cut, so every car group goes within two cycles all through; before, from the
        # tram's stage, only the first car stage ran)
        ids = ["t", "c1", "c2", "c3"]
        rec = {"ctl": "jtest", "groups": [{"id": g, "kind": "tram" if g == "t" else "car", "heads": [g]} for g in ids],
               "conflicts": [[a, b, 10.0, 10.0] for i, a in enumerate(ids) for b in ids[i + 1:]]}
        r = self.run_plan(rec, t=600, asks=[{"t": t, "id": "t"} for t in range(30, 600, 10)], leaves=[])
        self.assertEqual(r["overlap"][:5], [])
        self.assertEqual(r["ig"][:5], [])
        self.assertEqual(len(r["stages"]), 4)
        for g in ids[1:]:
            goes = [30] + [t for t in r["goes"].get(g, []) if t > 30] + [600]
            self.assertLess(max(b - a for a, b in zip(goes, goes[1:])), 2 * 75, (g, goes))
        # (and the tram keeps its priority: a go to each call within the running stage's minimum and the change)
        self.assertGreaterEqual(r["greens"]["t"], 10)

    def test_the_cars_queued_before_a_tram_go_first(self):
        # (#1190, line 22 seed 4: five cars on the tram's track before its stop line in Karmelitská, at Újezd's light that
        # meets the tram's group. The tram's call cut the cars' stage to its minimum each cycle, and its own go came with
        # them still at red: it stood 183 s. One queue, the cars first: their stage is cut in for the tram as its own would
        # be, held while they go, and the tram's go comes once they are gone)
        ids = ["t", "c1", "c2"]
        rec = {"ctl": "jtest", "groups": [{"id": g, "kind": "tram" if g == "t" else "car", "heads": [g]} for g in ids],
               "conflicts": [[a, b, 10.0, 10.0] for i, a in enumerate(ids) for b in ids[i + 1:]]}
        asks = [{"t": t, "id": "t"} for t in range(20, 300, 10)]
        r = self.run_plan(rec, t=300, asks=asks, leaves=[], flushes=[{"from": 20, "to": 70, "id": "t", "g": "c1"}])
        self.assertEqual(r["overlap"][:5], [])
        self.assertEqual(r["ig"][:5], [])
        # (c1 goes within a stage's minimum and the change after the queue is said, and stays green while it lasts)
        go = next(t for t in r["goes"]["c1"] if t >= 20)
        self.assertLess(go, 20 + 8 + 10, r["goes"])
        end = next(t for t in r["ends"]["c1"] if t > go)
        self.assertGreaterEqual(end, 70, (go, r["ends"]))
        # (the tram goes only after: none of its goes while the cars are before it, and one soon after they are gone)
        self.assertFalse([t for t in r["goes"].get("t", []) if 20 < t < 70], r["goes"])
        self.assertLess(next(t for t in r["goes"]["t"] if t >= 70), 70 + 8 + 10 + 10, r["goes"])
        # (without the queue said, the tram's own stage is cut in at once, as before)
        r = self.run_plan(rec, t=300, asks=asks, leaves=[])
        self.assertLess(next(t for t in r["goes"]["t"] if t >= 20), 20 + 8 + 10, r["goes"])

    def test_two_trams_one_after_the_other(self):
        rec = crossroads()
        # (a second tram checks in 10 s after the first, before the first has checked out)
        ask = [{"t": 60, "id": "tSW"}, {"t": 70, "id": "tSW"}]
        go = self.run_plan(rec, t=400, asks=ask, leaves=[])["goes"]["tSW"][0]
        # (both pass in one green, 6 s apart: one green, the call lit until the second checks out)
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 6, "id": "tSW"}, {"t": go + 12, "id": "tSW"}])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 1)
        self.assertAlmostEqual(r["called"]["tSW"], go + 12 - 60, delta=0.3)
        # (the second misses that green: the first's check-out leaves its call lit, and it is offered the next)
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 6, "id": "tSW"}])
        self.safe(r)
        go2 = r["goes"]["tSW"][1]
        self.assertLess(go2 - go, 60)
        r = self.run_plan(rec, t=400, asks=ask, leaves=[{"t": go + 6, "id": "tSW"}, {"t": go2 + 6, "id": "tSW"}])
        self.safe(r)
        self.assertEqual(r["greens"]["tSW"], 2)
        self.assertAlmostEqual(r["called"]["tSW"], go2 + 6 - 60, delta=0.3)
        # (with no check-out detector, the two calls are one: one green)
        r = self.run_plan(rec, t=400, asks=ask, checkout=False)
        self.assertEqual(r["greens"]["tSW"], 1)

    def test_wire_contacts(self):
        rec = merge()
        cid = {(c["kind"], tuple(c["groups"])): c["id"] for c in rec["contacts"]}
        inS, inE, out = cid[("in", ("tS",))], cid[("in", ("tE",))], cid[("out", ("tE", "tS"))]
        # (a 2×T3 stops at tS's stop at 50 s, its first collector past the check-in, leaves at 70 s, its second
        # passing it then; a single T3 reaches the stop sign behind it at 72 s; tE's tram at 60 s)
        ins = [{"t": 50, "c": inS, "ready": 70}, {"t": 70, "c": inS}, {"t": 72, "c": inS}, {"t": 60, "c": inE}]
        r = self.run_plan(rec, t=400, pulses=ins, leaves=[])
        self.safe(r)
        g1 = next(t for t in r["goes"]["tS"] if t >= 70)
        # (the 2×T3's collectors check out 1 s apart in its go: the single T3 behind still called, tE's untouched;
        # the shared check-out is tS's, which goes)
        two = [{"t": g1 + 6, "c": out}, {"t": g1 + 7, "c": out}]
        r = self.run_plan(rec, t=400, pulses=ins + two, leaves=[], probes=[g1 + 5, g1 + 8])
        self.safe(r)
        self.assertEqual([x for x in r["pulsed"] if x[0] == out], [[out, "tS"], [out, "tS"]])
        self.assertEqual(r["probes"][0], {"tS": 3, "tE": 1})
        self.assertEqual(r["probes"][1], {"tS": 1, "tE": 1})
        # (tE's tram checks out in its go, after tS's ended: the shared check-out is tE's now)
        gE = next(t for t in r["goes"]["tE"] if t > g1)
        r = self.run_plan(rec, t=400, pulses=ins + two + [{"t": gE + 6, "c": out}], leaves=[], probes=[gE + 7])
        self.assertEqual(r["pulsed"][-1], [out, "tE"])
        self.assertEqual(r["probes"][0]["tE"], 0)
        # (a check-in of both heads: a call to each, the other's withdrawn when the tram checks out)
        rec["contacts"].append({"id": "inBoth", "kind": "in", "at": [1, 0, 1], "groups": ["tE", "tS"]})
        r = self.run_plan(rec, t=400, pulses=[{"t": 100, "c": "inBoth"}], leaves=[], probes=[101])
        g = min((t, k) for k in ("tE", "tS") for t in r["goes"].get(k, []) if t >= 100)
        r = self.run_plan(rec, t=400, pulses=[{"t": 100, "c": "inBoth"}, {"t": g[0] + 6, "c": out}], leaves=[],
                          probes=[101, g[0] + 7])
        self.assertEqual(r["probes"][0], {"tS": 1, "tE": 1})
        self.assertEqual(r["pulsed"][-1], [out, g[1]])
        self.assertEqual(r["probes"][1], {"tS": 0, "tE": 0})

    def test_a_shared_section_is_one_way_at_a_time(self):
        rec, _ = interlaced()
        cid = {(c["kind"], c["groups"][0]): c["id"] for c in rec["contacts"]}
        # (nobody about: neither entry goes, the head past the section rests at go)
        r = self.run_plan(rec, t=120)
        self.safe(r)
        self.assertEqual(r["aspects"]["tE"], ["stop"])
        self.assertEqual(r["aspects"]["tW"], ["stop"])
        self.assertIn("go", r["aspects"]["tW2"])
        # (an eastbound T3 checks in at 50 s and is given its go; a westbound one checks in 2 s after that)
        base = [{"t": 50, "c": cid[("in", "tE")]}]
        r = self.run_plan(rec, t=200, pulses=base, leaves=[])
        gE = next(t for t in r["goes"]["tE"] if t >= 50)
        self.assertLess(gE - 50, 12)
        # (it enters 4 s into its go and is out 30 s after that: the westbound's go comes only then, at once, though its
        # stage came long before; the eastbound's go ended behind it)
        plan = base + [{"t": gE + 2, "c": cid[("in", "tW")]}, {"t": gE + 4, "c": cid[("enter", "tE")]},
                       {"t": gE + 34, "c": cid[("out", "tE")]}]
        r = self.run_plan(rec, t=300, pulses=plan, leaves=[])
        self.assertEqual(r["overlap"][:5], [])
        gW = next(t for t in r["goes"]["tW"] if t >= gE)
        self.assertGreaterEqual(gW, gE + 34)
        self.assertLess(gW, gE + 36)
        self.assertEqual([t for t in r["goes"]["tE"] if t > gE], [], "the eastbound's go came again with nobody calling")
        # (without the check-out the westbound waits: till the count is forgotten, 240 s)
        r = self.run_plan(rec, t=200, pulses=plan[:-1], leaves=[])
        self.assertEqual([t for t in r["goes"].get("tW", []) if t >= gE], [])

    def test_a_crossing_alone_rests_on_the_trams(self):
        rec = crossing_alone()
        # (nobody asks for 100 s: the trams' stage rests, the walkers red)
        r = self.run_plan(rec, t=100)
        self.safe(r)
        self.assertEqual(r["greens"], {})
        self.assertEqual(r["aspects"]["wX"], ["red"])
        # (a walker asks at 30 s: green within a minimum and the change; then back to the trams', who call later)
        r = self.run_plan(rec, t=300, asks=[{"t": 30, "id": "wX"}, {"t": 150, "id": "tE"}])
        self.safe(r)
        w = next(x for x in r["served"] if x["id"] == "wX")
        self.assertLess(w["go"] - w["asked"], 15)
        self.assertEqual(r["greens"].get("wX"), 1)

    @unittest.skipUnless((ROOT / "data" / "city.heads.json").exists() and (ROOT / "data" / "city.roads.json").exists(),
                         "no data/city.heads.json or city.roads.json (tools/street_graph.py, tools/city_heads.py)")
    def test_jiraskovo_namesti(self):
        res = jn.build(only=REAL, log=lambda *a: None)
        if not res["junctions"]:
            self.skipTest(f"no {REAL} in data/city.heads.json: heads built before #1093 (python -P -E tools/city_heads.py)")
        rec = res["junctions"][0]
        trams = [g["id"] for g in rec["groups"] if g["kind"] == "tram"]
        self.assertEqual(len(trams), 2)
        # (the southbound tram's stop before: Jiráskovo náměstí's platform, about 60 m before its head)
        before = {g["id"]: g.get("before") for g in rec["groups"] if g["kind"] == "tram"}
        self.assertTrue(any(b and b[0][0].startswith("U208Z") for b in before.values()), before)
        asks = [{"t": t, "id": trams[i % 2]} for i, t in enumerate(range(40, 900, 90))]
        r = self.run_plan(rec, t=950, asks=asks)
        self.safe(r)
        for g in rec["groups"]:
            self.assertGreaterEqual(r["greens"].get(g["id"], 0) + (1 if g["id"] in r["stages"][0] else 0), 1, g["id"])
        for x in r["served"]:
            self.assertLess(x["go"] - x["asked"], 30, x)

    @unittest.skipUnless((ROOT / "data" / "city.junctions.json").exists(),
                         "no data/city.junctions.json (python -P -E tools/junctions.py)")
    def test_every_controller(self):
        # (every junction of the city 600 s, each tram group calling every 90 s, each a few seconds after the last)
        with open(ROOT / "data" / "city.junctions.json", encoding="utf-8") as f:
            recs = json.load(f)["junctions"]
        # (a call waits at most for the running stage's minimum and a committed tram's hold, then the change: its
        # longest intergreen; under BOUND s besides that. A call during a change of stage waits for that to end first,
        # its stage's minimum counted from there: j2525014052's call 0.1 s into a change whose walkers start 13.1 s later
        # waited 28.2 s, 21.2 s less its intergreen, once the turn went on after the stage a tram cut, #1160; the calls'
        # times are fixed, so which fall into a change moves with the program)
        BOUND = 8 + 10 + 2
        worst, over = (0.0, ""), (0.0, "")
        for rec in recs:
            trams = [g["id"] for g in rec["groups"] if g["kind"] == "tram"]
            asks = [{"t": t + 13 * k, "id": tid} for k, tid in enumerate(trams) for t in range(30, 560, 90)]
            r = self.run_plan(rec, t=600, asks=asks)
            with self.subTest(ctl=rec["ctl"]):
                self.safe(r)
            worst = max([worst] + [(x["go"] - x["asked"], rec["ctl"]) for x in r["served"]])
            over = max([over] + [(x["go"] - x["asked"] - x["change"] - r["igIn"][x["id"]], rec["ctl"])
                                 for x in r["served"]])
        print(f"\n  every controller: the longest wait {worst[0]:.1f} s ({worst[1]}), "
              f"less its longest intergreen {over[0]:.1f} s ({over[1]})", file=sys.stderr)
        self.assertLess(over[0], BOUND, over)


if __name__ == "__main__":
    unittest.main()
