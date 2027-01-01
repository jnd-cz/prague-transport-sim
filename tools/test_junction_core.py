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
import math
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
from bench import junction_core as bench  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FILES = ("city.junctions.json", "city.graph.json", "city.roads.json", "city.heads.json", "city.routes.json", "city.lanes.json", "city.limits.json")
CITY = all((ROOT / "data" / f).exists() for f in FILES)
SECS = 900          # s each plan runs
CAPS = {"tram": 115, "walk": 111, "car": 125}    # s nobody waits longer than (walk: j290928176's own limit), but in an area of more than FEW stages:
FEW, MORE = 5, 10    # s each stage more may add there, its least green and the seconds between
MOST, LARGE = 7, 5   # the stages of the largest area, and the areas of more than FEW: with the lanes of nearly every car head lit
#                      (#1160) and a tram head at the track its trams use (#1607), 2026-12-30. A build that needs more says why
LIDICKA = (-1138.0, -1508.0)    # Lidická and Zborovská in the city's frame

# (TP 81, 12/2015, table J4, p. 163-164: m cleared and entered, m/s, the seconds worked out)
TP81 = [(28.3, 46.8, 7.0, 9.7, 1.93), (32.8, 14.1, 9.7, 7.0, 3.88), (20.4, 42.3, 7.0, 7.0, -0.41), (42.3, 20.4, 7.0, 7.0, 5.84),
        (32.8, 14.6, 9.7, 9.7, 4.39), (22.3, 24.8, 9.7, 7.0, 1.27), (28.9, 24.8, 9.7, 7.0, 1.95), (37.2, 18.9, 7.0, 9.7, 6.08)]

# The 50 pairs of tram signals onto routes that cross or join with no conflict written (#33, 2026-12-20). The one at Jana
# Masaryka is one signal recorded on two tracks that join: held apart all the same. (Malostranská's 382300100 is 5654374418 now; two heads moved before their fork are @759- and @1844-, #1487.)
MISSING = """
1825290979@499+/8480993913@512- 1825970637@1984+/5265912611@2050- 2133569214@363+/6324749485@475-
2133569214@363+/6324749485@461- 8549671618@2150+/8549671618@2197- 8549671617@2192-/8549671618@2197-
14059276972@692-/9563326174@679+ 4415534262@1552+/1826281373@1067+ 12200022792@1386+/1826281373@1067+
12200022794@1590-/1826281373@1067+ 4415534262@1552+/12200022792@1386+ 1642069480@677+/5654378322@712-
5654378322@712-/2110440367@705- 8227580865@1350+/8227580865@1378+ 7804333303@905+/1272589345@926-
1272589345@926-/9724856155@943- 4701335516@914-/1272589345@921- 5380246830@223+/5380246827@280-
5380246832@283-/5380246827@280- 13156958022@601+/10020262699@622- 13156958022@601+/8062959382@608-
10020262699@622-/8062959382@608- 382300103@810-/5654374420@738+ 5654374418@645+/5654374420@738+
8398007326@985+/12287495439@1004- 12287495439@1004-/246516030@996- 9891913689@833-/9891950235@657+
12151905637@1298-/3655243260@1318- 12151905635@936+/3655243260@1318- 12151905635@936+/1304975701@1070+
6657441838@789+/6657441838@720+ 6657441838@720+/12877844146@818- 12877844146@818-/12877844146@791-
5577007947@788+/12877844146@818- 5577007947@788+/6657441838@720+ 382426677@1844-/8699401593@1444+
8699401595@1716+/8699401593@1444+ 4744925985@477+/963780613@549- 8535984306@2000-/1825222358@1993-
1826281332@2108-/1826281331@1752+ 371093072@1786-/305861752@1807- 371093072@1786-/1826208735@1720+
9595872926@816-/1825431314@754- 1825431314@754-/9595872922@759- 5395804516@595+/5395804514@639-
5395804516@595+/5395804511@656- 5395804511@656-/5395804514@639- 12312636298@809+/12312667912@984-
8699433960@1738+/1826281405@1695+ 4142243917@1753-/1826281405@1695+
""".split()
KUBANSKE = {"j25972472", "j25972473"}     # one controller (the maintainer, 2026-12-23); today's file has these two
OTAKAROVA = {"r10204964367", "r8610878147"}    # one crossing on two of OSM's nodes: two phases on its heads (the maintainer, the same day)

# SSZ 5.068 Lidická - Zborovská as documented on 11 December 2015 (ELTODO; the PDF's address is in the decision, its
# section 4): the table of intergreens (p. 4), from the row's group to the column's, s. V cars, T trams, P walkers; and
# our groups that are each of its.
SSZ = {"VA": "VB4 VC4 VD5 TB4 TD4 PA4 PC6", "VB": "VA6 VD5 TB4 TD4 PB4 PC7 PD8", "VC": "VA4 VD4 TD3 PB6 PC4", "VD": "VA4 VB4 VC4 PB6 PD4",
       "TB": "VA7 VB6 PB7 PD9", "TD": "VA7 VB6 VC3 PB9 PD7", "PA": "VA9", "PB": "VB9 VC7 VD7 TB9 TD6", "PC": "VA7 VB7 VC9", "PD": "VB4 VD9 TB6 TD8"}
OURS = {"VA": "car@345621908+>25532540", "VB": "car@4053743+>25532540 car@476017591+>4696829359", "VC": "car@476017588->4696829354",
        "VD": "car@1198928573+>4696829354 car@464921454+>4696829360", "TB": "1863236937@605-", "TD": "1863236936@606+", "PA": "walk@r1550989798",
        "PB": "walk@r1550989794+r4696829353", "PC": "walk@r1550989789", "PD": "walk@r1550989793+r4696829358"}
STAGES = [["PA", "PC", "TB", "TD", "VD"], ["PA", "VB", "VC"], ["PB", "PD", "VA", "VC"]]    # ours, each with all of its groups

DRIVE = """async ([plans, opts, broken]) => {
  const { drive } = await import('/tools/bench/junction_core.js');
  const { JunctionCore } = await import('/src/junctionCore.js');
  const P = JunctionCore.prototype, was = {};
  const cars = (o) => function (g) { if (g.kind !== 'car') o.call(this, g); };
  const cut = { early: { eta: (o) => function (b) { return o.call(this, b) - 1; } }, greedy: { _fits: () => () => true }, short: { _ripe: () => () => true },
    // (cars whose go no change of stage ends, and nobody looks whether they still go; turning cars left running for walkers)
    blind: { _end: cars, eta: () => function (b) { return Math.max(b.from, this.now); } },
    rude: { _breaks: () => () => false, eta: (o) => function (b) { return o.call(this, { ...b, under: [] }); } },
    // (as if a tram stood in the junction all the time: 8 s past every limit with nobody held)
    // (the seconds between two that conflict left out: one starts as the other ends; the cars' second after the walkers left out)
    handoff: { eta: () => function (b) { return b.foes.some((f) => f.g.on) ? Infinity : Math.max(b.from, this.now); } },
    together: { eta: (o) => function (b) { return o.call(this, { ...b, over: [] }); } },
    late: { _fits: (o) => function (first, leave, turn = this.turn, past = 0) { return o.call(this, first, leave, turn, past + 8); } },
    dark: { aspect: (o) => function (id) { const a = o.call(this, id); return a === 'redamber' ? 'red' : a; } },
    patient: { _step: (o) => function () { const h = this.trams.map((g) => (g.on || this.now > g.held + 1e-6 || this.now - g.at > 3 || g.stretched >= 10 ? 0 : 0.5)), n = this.trams.map((g) => g.stretched);
      o.call(this); this.trams.forEach((g, i) => { if (h[i] && !g.on && g.stretched === n[i]) { g.at += 0.5; g.stretched += 0.5; } }); } } }[broken] ?? {};
  for (const k in cut) { was[k] = P[k]; P[k] = cut[k](was[k]); }
  const out = { bad: [], n: 0, over: 0, held: 0, puts: 0, waits: { car: 0, walk: 0, tram: 0 }, worst: {} };
  try {
    for (const p of plans) {
      const none = opts.flood ? [] : p.groups.filter((g) => g.kind === 'tram' && !(p.trips?.[g.id] >= 0));
      if (none.length) throw new Error(`no count of trips for ${none.map((g) => g.id)} of ${p.ctl}`);
      const trams = Object.fromEntries(p.groups.filter((g) => g.kind === 'tram').map((g) => [g.id, (p.trips?.[g.id] ?? 0) * PEAK]));
      const r = drive(p, { ...opts, trams });
      out.n++;
      out.bad.push(...r.bad.filter((b, i, all) => all.findIndex((c) => c[3] === b[3]) === i));   // (the first of each kind)
      out.over = Math.max(out.over, r.over);
      out.held = Math.max(out.held, r.held);
      out.puts += r.puts;
      for (const k in r.waits) out.waits[k] += r.waits[k].length;
      // (the longest wait by what its junction's stages leave of it: [s, group, junction, s its stages may add])
      const more = (opts.more ?? 0) * Math.max(0, p.stages.length - FEW);
      for (const k in r.worst) if (r.worst[k][0] - more > (out.worst[k] ? out.worst[k][0] - out.worst[k][3] : -Infinity)) out.worst[k] = [...r.worst[k], p.ctl, more];
    }
  } finally { Object.assign(P, was); }
  return out;
}""".replace("PEAK", str(jp.PEAK)).replace("FEW", str(FEW))

# One plan stepped by hand: `asks` [[t, id, ready, who]], `leaves` [[t, id, who]], `blocks` [[t, id, on]], `holds`
# [[from, to, id]]; `putsOff` [id, t]: from t on, a tram says before every update that it is ready in a second; every change of a group's aspect, the log, the aspects at `probes`.
STEPS = """async ([plan, { t, dt = 0.1, asks = [], leaves = [], blocks = [], holds = [], probes = [], distant = null, putsOff = null, ...opts }]) => {
  const { JunctionCore } = await import('/src/junctionCore.js');
  const J = new JunctionCore(plan, opts), out = { goes: {}, ends: {}, log: [], probes: [], distant: [] };
  const was = new Map(J.groups.map((g) => [g.id, g.on]));
  let now = 0, dist = null;
  const due = (xs) => { const r = []; while (xs.length && xs[0][0] <= now + 1e-9) r.push(xs.shift()); return r; };
  while (now < t - 1e-9) {
    if (putsOff && now >= putsOff[1]) J.request(putsOff[0], J.now + J.rest + 1, 'late');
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
            # (two streets of our own that meet where the example has it, by the code that plans the city: `times`)
            def way(m, v):
                pts = [(0, 0), (60, 0)] if v == jp.CAR[0] else [(0, 0), (m, 0), (m, 20)]
                q = jp.sampled(pts)
                G = {"kind": "car", "paths": [q]}
                return G, int(np.argmin(np.abs(q[:, 2] - m)))
            (A, i), (B, j) = way(clear, vc), way(enter, ve)
            v = jp.times(A, 0)[1][i] - jp.times(B, 0)[0][j]
            self.assertAlmostEqual(v, want, delta=0.02 + jp.STEP / 2 / vc + jp.STEP / 2 / ve)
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

    def test_a_pair_that_conflicts_on_one_way_clears_for_all(self):
        # (#1492's third independent review: a street with a way straight over the crossing, a conflict, and a turn over its far
        # end, permitted alone and longer to clear: the turn's seconds count too)
        ahead, turn = jp.sampled([(0, 0), (0, 60)]), jp.sampled([(0, 0), (0, 22), (-3, 25), (-30, 25)])
        walk = {"id": "w", "kind": "walk", "ctl": "x", "paths": [jp.sampled([(4, 12), (-4, 12), (-14, 21), (-14, 29)])]}
        def ig(*ways):
            c = {"id": "c", "kind": "car", "ctl": "x", "lanes": 1, "lane": [0] * len(ways), "paths": list(ways)}
            return jp.pairs({"c": c, "w": walk}, log=lambda *a: None)[("c", "w")]
        one, both = ig(ahead)["ig"], ig(ahead, turn)
        far = jp.sampled([(-14, 21), (-14, 29)])
        alone = jp.pairs({"c": {"id": "c", "kind": "car", "ctl": "x", "lanes": 1, "lane": [0], "paths": [turn]}, "w": {**walk, "paths": [far]}}, log=lambda *a: None)[("c", "w")]
        self.assertIsNone(alone["ig"])    # (the turn over the far end: permitted)
        self.assertIsNotNone(both["ig"])
        self.assertTrue(all(b >= a for a, b in zip(one, both["ig"])) and both["ig"] != one, (one, both["ig"]))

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

    def test_a_bend_is_no_turn_and_ways_that_cross(self):
        def way(kind, *pts):
            return {"id": kind + str(pts[0]), "kind": "walk" if kind == "w" else "car", "ctl": "x", "paths": [jp.sampled(pts)]}

        def pair(a, b):
            return next(iter(jp.pairs({a["id"]: a, b["id"]: b}, log=lambda *a: None).values()))
        # (a street that bends by 57 degrees in 60 m, radius 60, and the walkers over its end: driven straight on)
        arc = [(60 - 60 * np.cos(u), 60 * np.sin(u)) for u in np.linspace(0, 1, 40)]
        x, y = arc[-1]
        over = way("w", (x - 4, y + 6), (x + 4, y - 6))
        self.assertIsNotNone(pair(way("c", *arc), over)["ig"])
        self.assertGreater(abs(jp.bend(jp.sampled(arc))), jp.TURN)
        # (the inner lane turns right over the lane beside it, the outer: one signal, the turn gives way. Two lanes on: apart)
        right = way("c", (0, -20), (0, -10), (8, 0), (30, 2))
        beside, off = pair(right, way("c", (3, -20), (3, 40))), pair(right, way("c", (6.5, -20), (6.5, 40)))
        self.assertIsNone(beside["ig"])
        self.assertEqual(beside["left"], {0: []})
        self.assertIsNotNone(off["ig"])
        # (two left turns opposite: they pass clear, or cross with nobody to give way)
        a = way("c", (1, -20), (1, -4), (-4, 1), (-30, 1))
        self.assertIsNone(jp.pairs({"a": a, "b": way("c", (-1, 20), (-1, 4), (4, -1), (30, -1))}, log=lambda *a: None).get(("a", "b"), {"ig": None})["ig"])
        self.assertIsNotNone(pair(way("c", (1, -20), (1, 5), (-30, 5)), way("c", (-1, 20), (-1, -5), (30, -5)))["ig"])

    def test_the_two_kinds_of_left_turn(self):
        def way(*pts):
            return jp.sampled(pts)
        # (a street from the south, its tracks to the left of its cars; trams both ways and the cars opposite)
        left, ahead = way((4, -20), (4, -4), (1, 1), (-4, 2), (-30, 2)), way((4, -20), (4, 40))

        def street(lanes, **facts):
            G = {"c": {"id": "c", "kind": "car", "ctl": "x", "lanes": len(lanes), "lane": [k for k, ps in enumerate(lanes) for _ in ps], "paths": [p for ps in lanes for p in ps]},
                 "o": {"id": "o", "kind": "car", "ctl": "x", "lanes": 1, "lane": [0], "paths": [way((-5, 20), (-5, -40))]}}
            for i, pts in (("t", ((0, -20), (0, 40))), ("u", ((-3, 20), (-3, -40)))):
                q = way(*pts)
                G[i] = {"id": i, "kind": "tram", "ctl": "x", "paths": [q], "limits": [np.full(len(q), 99.0)], "ways": [((i, 1),)]}
            G = jp.left_turns(G, **facts)
            return G, jp.pairs(G, log=lambda *a: None)
        # (one lane for both ways: the full green, assumed. Beside the trams and the street opposite, giving way to each)
        G, prs = street([[left, ahead]])
        self.assertEqual((G["c"]["left"], G["c"]["why"]), ("full", "assumed"))
        for o, who in (("t", {0: None}), ("u", {0: None}), ("o", {0: None})):
            self.assertEqual((prs[("c", o)]["ig"], prs[("c", o)]["left"]), (None, who), o)
            self.assertLess(prs[("c", o)]["m"][0], 40)
        self.assertNotIn("left", G["o"])    # (no left turn, no kind)
        # (a fact: the same street on a green of its own meets nobody. Its one lane keeps the whole street with it)
        G, prs = street([[left, ahead]], facts=[{"group": "c", "left": "own"}])
        self.assertEqual((G["c"]["left"], G["c"]["why"], "c:left" in G), ("own", "fact", False))
        self.assertTrue(all(prs[("c", o)]["ig"] for o in "tuo"))
        # (a lane of its own: the turn alone waits)
        G, prs = street([[left], [ahead]], facts=[{"group": "c", "left": "own"}])
        self.assertTrue(all(prs[("c:left", o)]["ig"] for o in "tuo"))
        self.assertNotIn(("c", "t"), prs)
        self.assertNotIn("left", G["c"])
        # (held, SSZ 7.163's: apart from the tram beside it that goes the same way, not from the one opposite nor from the cars)
        G, prs = street([[left, ahead]], facts=[{"group": "c", "left": "held"}])
        self.assertEqual([bool(prs[("c", o)]["ig"]) for o in "tuo"], [True, False, False])
        # (two lanes for it: a green of its own is needed, TP 81 3.3.1.2, unless a fact says otherwise)
        self.assertEqual(street([[left], [left], [ahead]])[0]["c:left"]["why"], "two lanes")
        self.assertEqual(street([[left], [left], [ahead]], facts=[{"group": "c", "left": "full"}])[0]["c"]["left"], "full")
        self.assertEqual(street([[left], [ahead]], lefts="own")[0]["c:left"]["why"], "all")
        self.assertRaises(ValueError, street, [[left]], facts=[{"group": "gone", "left": "own"}])

    def test_what_is_one_junction(self):
        G = {i: {"kind": "car", "ctl": c} for i, c in (("a", "j1"), ("b", "j2"), ("c", "j3"), ("d", "j4"))}
        prs = {("a", "b"): {}, ("b", "c"): {}}
        of = lambda **k: sorted(v["of"] for v in jp.areas(G, prs, **k).values())  # noqa: E731
        self.assertEqual(of(), [["j1", "j2", "j3"], ["j4"]])
        self.assertEqual(of(apart=[[["j1"], ["j2", "j3"]]]), [["j1"], ["j2", "j3"], ["j4"]])
        self.assertEqual(of(together=[["j3", "j4"]]), [["j1", "j2", "j3", "j4"]])
        with self.assertRaises(ValueError):    # (j2, not named, joins them all the same)
            of(apart=[[["j1"], ["j3"]]])

    def test_what_facts_say_of_whole_junctions(self):
        q = jp.sampled([(0, 0), (40, 0)])
        G = {"a": {"kind": "tram", "ctl": "j1", "paths": [q]}, "b": {"kind": "tram", "ctl": "j2", "paths": [q + [90, 0, 0, 0, 0]]}, "c": {"kind": "tram", "ctl": "j1", "paths": [q]}}
        ars = jp.areas(G, {})
        prefer, leads = jp.told([{"id": "p", "prefer": 0, "controllers": ["j2"]}, {"id": "l", "lead": [["a", "b"]]}], ars, G)
        self.assertEqual((prefer, dict(leads)), ({"j2": 0}, {"j1": [["a", "j2", "b", 18]]}))    # (2 s, 7 s up to 7 m/s over 24.5 m, 65.5 m at it)
        for bad in ({"prefer": 0, "controllers": ["gone"]}, {"lead": [["a", "gone"]]}, {"lead": [["a", "c"]]}):
            self.assertRaises(ValueError, jp.told, [{"id": "x", **bad}], ars, G)
        # (no preference: a go long enough for the trams of the busiest hour)
        gs, prs = [{"id": "t", "kind": "tram"}, {"id": "c", "kind": "car", "lanes": 3}], {("c", "t"): {"ig": (5, 5)}}
        go = lambda **k: next(s["green"] for s in jp.plan("j", gs, prs, **k)["stages"] if "t" in s["groups"])  # noqa: E731
        self.assertEqual(go(), go(busy={"t": 5}))
        p = jp.plan("j", gs, prs, busy={"t": 90})
        self.assertGreaterEqual(go(busy={"t": 90}) * jp.USED, 90 * p["cycle"] / 3600 * jp.HEADWAY - 1)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_the_places_the_maintainer_settled(self):
        plans = jp.city(log=lambda *a: None)[0]
        at = {c: p for p in plans for c in p["of"]}
        # (Výtoň two, the square and the embankment stop's crossing two, Resslova and Ječná two, Otakarova's in one test above)
        for a, b in (("j1818205207", "j8778889313"), ("j2101678550", "j2101678545"), ("j2742509030", "j1272593674")):
            self.assertIsNot(at[a], at[b], (a, b))
        self.assertIs(at["j1818205207"], at["ct4973696758"])
        self.assertIs(at["ct5158803084"], at["j2101678545"])
        # (what still meets over a line drawn by a fact is far past a stop line)
        self.assertGreater(min(max(r[2:4]) for p in plans for r in p.get("across", ())), 45)
        self.assertEqual({p["ctl"] for p in plans if "leads" in p}, {"j10703830", "j300712775"})
        self.assertEqual(sum(p.get("prefer") == 0 for p in plans), 13)

    def test_one_crossing_has_one_group(self):
        def walk(i, ctl, a, b, **k):
            return {"id": i, "kind": "walk", "ctl": ctl, "paths": [jp.sampled([a, b])], **k}
        G = jp.one_place({g["id"]: g for g in (walk("p", "j1", (0, 0), (0, 14), button=True), walk("q", "j2", (0.5, 14), (0, 0.5)), walk("r", "j3", (0, 0), (14, 0)))})
        self.assertEqual(sorted(G), ["p", "r"])
        self.assertEqual((G["p"]["also"], G["p"]["with"], "button" in G["p"]), (["q"], ["j2"], False))
        self.assertEqual(sorted(v["of"] for v in jp.areas(G, {}).values()), [["j1", "j2"], ["j3"]])
        # (one stop line of two tracks that part; the next stop line on the same track is another place)
        G = jp.one_place({i: {"id": i, "kind": "tram", "ctl": c, "paths": [jp.sampled(p)]} for i, c, p in
                          (("a", "j1", [(0, 0), (40, 0)]), ("b", "j2", [(1, 0), (20, 0), (40, 9)]), ("n", "j3", [(40, 0), (80, 0)]))})
        self.assertEqual({i: g.get("with") for i, g in G.items()}, {"a": ["j2"], "b": None, "n": None})

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_a_junction_in_pieces_is_one(self):
        # (found by the rule, with no fact that says so)
        G = jp.movements(log=lambda *a: None, facts=())
        ars = jp.areas(G, jp.pairs(G, log=lambda *a: None)).values()
        self.assertEqual([set(v["of"]) for v in ars if KUBANSKE & set(v["of"])], [KUBANSKE])
        # (the build joins the two nodes since #1569, one_place where it does not: one group either way)
        of = [{n for i in (g["id"], *g.get("also", ())) for n in i.removeprefix("walk@").split("+")} for g in G.values() if g["kind"] == "walk"]
        self.assertEqual([OTAKAROVA & s for s in of if OTAKAROVA & s], [OTAKAROVA])

    def test_a_least_green_of_none_is_refused(self):
        was, jp.MIN_GREEN = jp.MIN_GREEN, 0
        try:
            self.assertRaises(ValueError, crossing)
        finally:
            jp.MIN_GREEN = was

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_who_gives_way_is_named(self):
        # (every two car movements of the city that go together and cross: one of them gives way)
        G = jp.movements(log=lambda *a: None)
        for (a, b), v in jp.pairs(G, log=lambda *a: None).items():
            if v["ig"] is None and not v["left"] and G[a]["kind"] == G[b]["kind"] == "car":
                self.assertFalse(any(jp.crosses(A, B) for A in G[a]["paths"] for B in G[b]["paths"]), (a, b))

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_one_car_of_every_two_that_cross_gives_way(self):
        # (every two ways of the city's cars that go together and cross, by the connectors the traffic knows: never neither. With
        # both on their turns src/junctionCore.js `givesWay` takes one)
        G, n = jp.movements(log=lambda *a: None), 0
        for (a, b), v in jp.pairs(G, log=lambda *a: None).items():
            A, B = G[a], G[b]
            if v["ig"] is not None or not v["left"] or not (A["kind"] == B["kind"] == "car") or not (any(A["over"]) and any(B["over"])):
                continue
            on = [{tuple(c) for c in (v["left"][k] if v["left"][k] is not None else jp.turns(X))} if k in v["left"] else set() for k, X in ((0, A), (1, B))]
            for p, over in zip(A["paths"], A["over"]):
                for q, past in zip(B["paths"], B["over"]):
                    if jp.crosses(p, q):
                        n += 1
                        self.assertTrue(on[0] & {c[1:] for c in over} or on[1] & {c[1:] for c in past}, (a, b))
        self.assertGreater(n, 500)

    def test_a_turn_round_in_front_of_the_tram(self):
        # (#1492's third review, j4073149377: the lane lies on the rails, the tram turns left and the car right round over its way
        # 20 m on. The car gives way there; one that turns right beside a tram that does stays its queue)
        arc = lambda r, a: [(-r + r * math.cos(t), 4 + r * math.sin(t)) for t in np.linspace(0, math.radians(a), 24)]  # noqa: E731
        base = {"ctl": "j", "limits": [], "ways": [((0, 1),)], "lane": [7], "over": [((2.0, 7, 9),)], "lanes": 1}
        t = {**base, "id": "t", "kind": "tram", "paths": [jp.sampled([(0, 0), (0, 14), (-4, 21), (-12, 24), (-40, 24)])], "over": []}
        t["limits"] = [np.full(len(t["paths"][0]), 99.0)]
        round_ = jp.sampled([(0.5, 0), (0.5, 4), (3.5, 9), *((x + 3.5, y + 12) for x, y in arc(6, 180)), (-8.5, 0)])
        c = {**base, "id": "c", "kind": "car", "paths": [round_], "left": "full"}
        v = jp.pairs({"c": c, "t": t}, log=lambda *a: None).get(("c", "t"))
        self.assertEqual((v["ig"], v["left"]), (None, {0: None}))
        self.assertEqual(jp.turns(c), [[7, 9]])
        self.assertIsNotNone(jp.pairs({"c": {**c, "left": "own"}, "t": t}, log=lambda *a: None)[("c", "t")]["ig"])
        mirror = lambda q: jp.sampled(q[:, :2] * [-1, 1])  # noqa: E731
        self.assertEqual(jp.pairs({"c": {**c, "paths": [mirror(round_[:36])]}, "t": {**t, "paths": [mirror(t["paths"][0])]}}, log=lambda *a: None), {})

    def test_a_sharp_right_turn_is_no_turn_round(self):
        # (#1492's fourth review: both end near enough the other way, by the left or by the right)
        def ends(a):
            t = np.linspace(0, math.radians(a), 40)
            return math.degrees(jp.bend(jp.sampled([(0, -9), (0, 0), *zip(6 * np.cos(t) - 6, 6 * np.sin(t))] if a > 0 else [(0, -9), (0, 0), *zip(6 - 6 * np.cos(t), -6 * np.sin(t))])))
        for a in (90, 160, 178, 190, -90, -160, -178, -190):
            self.assertAlmostEqual(ends(a), a, delta=8)

    def test_a_tram_gives_way_to_nobody(self):
        with self.assertRaises(ValueError):
            jp.plan("jtest", [{"id": "c", "kind": "car"}, {"id": "t", "kind": "tram"}], {("c", "t"): {"ig": None, "give": (4, 4), "left": {1: None}, "m": (1.0, 1.0)}})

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

    def test_a_tram_that_puts_its_start_off_for_ever(self):
        # (its wait counts from 20 s after the first time it named, whatever the preference; without, it had no go in 800 s
        # at preference 1 and 0)
        for prefer in (2, 1, 0):
            r = self.steps(crossing(), t=800, prefer=prefer, putsOff=["t", 60])
            goes, limit = r["goes"]["t"], r["bounds"]["t"]
            self.assertLessEqual(goes[0], 61 + 20 + limit + 0.5, prefer)
            for end, go in zip(r["ends"]["t"], goes[1:]):
                self.assertLessEqual(go - end, 1 + 20 + limit + 0.5, prefer)

    def test_a_tram_s_doors_close(self):
        # (called for 150 s, its doors closed at 110: move() brings its go forward)
        p = crossing()
        a = self.steps(p, t=200, asks=[[100, "t", 150, "a"]])
        b = self.page.evaluate("""async (p) => { const { JunctionCore } = await import('/src/junctionCore.js'); const J = new JunctionCore(p);
          while (J.now < 200) { if (J.now === 100) J.request('t', 150, 'a'); if (J.now === 110) { J.move('a'); J.move('b'); }
            J.update(0.5); if (J.byId.get('t').on) return J.now; } }""", p)
        self.assertGreaterEqual(a["goes"]["t"][0], 148)
        self.assertLessEqual(b, 125)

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

    def test_asked_the_same_between_two_decisions_it_does_the_same(self):
        # (every call here is on a decision's time. One that comes earlier or later than a decision is heard at another)
        runs = [self.steps(crossing(), t=300, dt=dt, asks=[[60, "t", 60, "a"], [150, "t", 170, "b"]], leaves=[[90, "t", "a"], [185, "t", "b"]])
                for dt in (1 / 60, 0.1, 0.25, 0.5)]
        for r in runs[1:]:
            self.assertEqual(r["goes"], runs[0]["goes"])
            self.assertEqual(r["ends"], runs[0]["ends"])

    def test_a_hold_is_the_same_at_any_step(self):
        # (however long the updates, #1492's review: everything asked at even seconds, a tram committed for 16 s from the end of its go)
        ask, out = [[60, "t", 60, "a"]], [[72, "t", "a"]]
        end = self.steps(crossing(), t=200, dt=0.5, asks=list(ask), leaves=list(out))["ends"]["t"][0]
        a, b = 2 * (end // 2), 2 * (end // 2) + 16
        runs = [self.steps(crossing(), t=200, dt=dt, asks=list(ask), leaves=list(out), holds=[[a, b, "t"]]) for dt in (0.125, 0.5, 1, 2)]
        plain = self.steps(crossing(), t=200, dt=2, asks=list(ask), leaves=list(out))
        for r in runs:
            self.assertEqual(r["goes"], runs[0]["goes"])
        self.assertNotEqual(runs[0]["goes"], plain["goes"])

    def test_a_committed_tram_keeps_its_go(self):
        # (its go runs on past its stage's green while it is said to be committed, HOLD s, also with no preference)
        ask = [[60, "t", 60, "a"]]
        for prefer in (1, 0):
            go = self.steps(crossing(), t=300, prefer=prefer, asks=list(ask))["goes"]["t"][0]
            out = [[go + 1, "t", "a"]]
            end = self.steps(crossing(), t=300, prefer=prefer, asks=list(ask), leaves=list(out))["ends"]["t"][0]
            b = self.steps(crossing(), t=300, prefer=prefer, asks=list(ask), leaves=list(out), holds=[[go, go + 60, "t"]])
            self.assertAlmostEqual(b["ends"]["t"][0] - end, 10, delta=0.5)

    def test_a_stage_left_out_keeps_the_limit(self):
        # (#1492's second review. b's stage has nobody waiting, but its change is what ends g, 15 s before x may go. Left out,
        # g would go on till h had its least green, and x waited 4 s past its limit. b's button at any moment changes nothing)
        g = lambda i, m=5, **k: {"id": i, "kind": "walk", "min": m, **k}  # noqa: E731
        p = {"ctl": "jtest", "groups": [g("x"), g("g"), g("h", 9), g("b", button=True), g("c")], "soft": [],
             "ig": [["x", "g", 3, 15], ["x", "h", 12, 3], ["x", "b", 3, 3], ["x", "c", 3, 3], ["g", "b", 3, 3], ["g", "c", 3, 3], ["h", "c", 3, 3], ["b", "c", 3, 3]],
             "stages": [{"groups": s, "min": 5, "green": 5} for s in (["x"], ["g", "h"], ["h", "b"], ["c"])]}
        for press in (None, *range(100, 140)):
            r = self.steps(p, t=300, dt=0.5, target={"car": 0, "walk": 0, "tram": 0}, asks=[[press, "b"]] if press else [])
            for i in ("x", "g", "h", "c"):
                goes, ends = r["goes"][i], r["ends"][i]
                for end in ends:
                    after = [t for t in goes if t > end]
                    if after:
                        self.assertLessEqual(after[0] - end, r["bounds"][i], (press, i, end))

    def test_stages_that_are_left_at_once(self):
        # (#1492's third review. Each stage is the one before and one crossing more, so nobody ends and each could be left as it
        # starts: the forecast counted no time for them, the program changes once in half a second. x waited 20.5 s of 16)
        for k in (3, 11, 14):
            a = [f"a{i}" for i in range(k)]
            p = {"ctl": "jtest", "groups": [{"id": i, "kind": "walk", "min": 5} for i in ("x", *a)], "soft": [], "ig": [["x", i, 3, 3] for i in a],
                 "stages": [{"groups": ["x"], "min": 5, "green": 5}] + [{"groups": a[:j + 1], "min": 5, "green": 5} for j in range(k)]}
            r = self.steps(p, t=300, dt=0.5, target={"car": 0, "walk": 0, "tram": 0})
            for i in ("x", *a):
                self.assertGreater(len(r["goes"][i]), 5)
                for end in r["ends"][i]:
                    after = [t for t in r["goes"][i] if t > end]
                    self.assertLessEqual((after or [end])[0] - end, r["bounds"][i], (k, i, end))

    def test_two_who_just_missed_their_stage(self):
        # (#1492's third review, cut down from j21673271. u's walkers wait till the cars that turn over them have cleared, 7 s, and
        # the cars start after them. v and w ask as that stage begins, too late to join it together: w waited 13 s of 12)
        g = lambda i, k="walk", **o: {"id": i, "kind": k, "min": 5, **o}  # noqa: E731
        p = {"ctl": "jtest", "groups": [g("c", "car"), g("d", "car"), *(g(i, button=True) for i in "uvw")], "soft": [["c", "u", 7]],
             "ig": [["c", "d", 5, 5], ["d", "u", 7, 2], ["d", "v", 4, 5]],
             "stages": [{"groups": ["c", "u", "v", "w"], "min": 5, "green": 28}, {"groups": ["d", "w"], "min": 5, "green": 20}]}
        r = self.steps(p, t=100, dt=0.5, target={"car": 0, "walk": 0, "tram": 0}, asks=[[20, "u"], [41, "v"], [41, "w"]])
        for i in "vw":
            self.assertLessEqual(next(t for t in r["goes"][i] if t >= 41) - 41, r["bounds"][i], i)

    def test_asked_about_a_group_it_has_not(self):
        r = self.page.evaluate("""async (plan) => {
          const { JunctionCore } = await import('/src/junctionCore.js');
          const J = new JunctionCore(plan);
          return [J.aspect('no'), J.open('no'), J.toGo('no'), J.called('no'), J.distant('no'), J.watch('no'), J.givesWay('no', 1, 2)];
        }""", crossing())
        self.assertEqual(r, [None, False, None, False, "stop", [], []])

    def test_one_of_two_cars_gives_way(self):
        # (two streets opposite and a tram beside a: each may turn left before the other, on its own connector. The one that turns
        # gives way; where both do, a. b's lanes are not known in the second plan: whoever asks says that it turns left)
        def ask(a=((1, 2),), **b):
            p = jp.plan("jtest", [{"id": "a", "kind": "car", "left": "full", "why": "assumed", "turns": [list(x) for x in a]}, {"id": "b", "kind": "car", "left": "full", "why": "assumed", **b},
                                  {"id": "t", "kind": "tram"}, {"id": "x", "kind": "car"}],
                        {("a", "b"): {"ig": None, "give": (4, 4), "left": {0: None, 1: None}, "m": (12.0, 14.0)}, ("a", "t"): {"ig": None, "give": (4, 4), "left": {0: None}, "m": (9.0, 20.0)},
                         **{(i, "x"): {"ig": (5, 5)} for i in "abt"}})
            return self.page.evaluate("""async (plan) => {
              const { JunctionCore } = await import('/src/junctionCore.js');
              const J = new JunctionCore(plan), all = () => ({ aTurns: J.givesWay('a', 1, 2, true), aOn: J.givesWay('a', 1, 3, false), bTurns: J.givesWay('b', 5, 6, true), bOn: J.givesWay('b', 5, 7, false) });
              J.request('t', 0, 'one');
              const out = {};
              for (let k = 0; k < 400; k++) { J.update(0.5); if (J.aspect('a') === 'green' && J.aspect('b') === 'green' && J.aspect('t') === 'go') out.go = all(); if (J.aspect('x') === 'green') out.no = all(); }
              out.strange = J.strange;
              return out;
            }""", p)
        r = ask(turns=[[5, 6]])
        self.assertEqual(r["go"], {"aTurns": [{"id": "b", "at": 12.0, "but": []}, {"id": "t", "at": 9.0, "but": []}], "aOn": [], "bTurns": [{"id": "a", "at": 14.0, "but": [[1, 2]]}], "bOn": []})
        self.assertEqual(r["no"], {k: [] for k in r["go"]})      # (they are at red)
        self.assertEqual((ask(turns=[])["go"], r["strange"]), (r["go"], 0))
        # (#1492's fourth review: a's lanes are not known, so b, second by name, is told which of a's cars go first in words)
        for turns in ([[5, 6]], []):
            r = ask(a=(), turns=turns)
            self.assertEqual([x["but"] for x in r["go"]["aTurns"]], [[], []])
            self.assertEqual((r["go"]["bTurns"], r["go"]["aOn"], r["strange"]), ([{"id": "a", "at": 14.0, "but": True}], [], 0))

    def test_a_car_on_lanes_the_plan_has_not_gives_way(self):
        # (#1492's fourth review: the lanes of another build. One that says it turns left, or says nothing, waits and is counted)
        p = jp.plan("jtest", [{"id": "a", "kind": "car", "left": "full", "why": "assumed", "turns": [[1, 2]]}, {"id": "b", "kind": "car"}],
                    {("a", "b"): {"ig": None, "give": (4, 4), "left": {0: None}, "m": (12.0, 14.0)}})
        r = self.page.evaluate("""async (plan) => {
          const { JunctionCore } = await import('/src/junctionCore.js');
          const J = new JunctionCore(plan);
          for (let k = 0; k < 60; k++) J.update(0.5);
          return [[1, 2, true], [1, 2], [8, 9, false], [8, 9, true], [8, 9]].map((x) => [J.givesWay('a', ...x).length, J.strange]);
        }""", p)
        self.assertEqual(r, [[1, 0], [1, 0], [0, 0], [1, 1], [1, 2]])

    def test_a_time_that_is_none(self):
        # (NaN reached the program and hung it at preference 1 and 2, or stopped its clock for good)
        got = self.page.evaluate("""async (p) => { const { JunctionCore } = await import('/src/junctionCore.js'); const out = [];
          for (const prefer of [2, 1, 0]) { const J = new JunctionCore(p, { prefer });
            for (const x of [NaN, undefined, -3, Infinity, 'x']) J.update(x);
            for (const x of [NaN, Infinity, -Infinity, null]) J.request('t', x, 'a');
            J.move('a', NaN);
            for (let i = 0; i < 100; i++) J.update(0.5);
            const none = J.called('t'); J.request('t', J.now, 'a'); J.move('a', NaN);
            let at = null; for (let i = 0; i < 200 && at === null; i++) { J.update(0.5); if (J.byId.get('t').on) at = J.now; }
            out.push([none, at, J.now, J.refused, J.byId.get('t').bound]); }
          return out; }""", crossing())
        for none, at, _now, refused, limit in got:
            self.assertFalse(none)
            self.assertLessEqual(at - 50, limit)
            self.assertEqual(refused, 5 + 4 + 1)

    def test_calls_that_are_no_tram_s(self):
        # (leave() took the wait from cars, which then never went; a call with no name each step was a new tram each time)
        got = self.page.evaluate("""async (p) => { const { JunctionCore } = await import('/src/junctionCore.js'); const J = new JunctionCore(p);
          J.update(2); const red = J.groups.filter((g) => g.kind !== 'tram' && !g.on).map((g) => g.id), went = new Set();
          let most = 0;
          for (let i = 0; i < 9000; i++) {
            for (const id of [...red, 'nobody']) { J.leave(id); J.hold(id); J.block(id, true); J.request(id, J.now); }
            if (i < 6000) J.request('t', J.now + J.rest + 1);
            J.update(1 / 60); most = Math.max(most, J.byId.get('t').calls.length); for (const id of red) if (J.byId.get(id).on) went.add(id);
          }
          return [red.length, went.size, most]; }""", crossing())
        self.assertGreater(got[0], 0)
        self.assertEqual(got[1], got[0])
        self.assertEqual(got[2], 1)

    def test_red_and_amber_is_not_taken_back(self):
        # (walkers at any moment ask to go under turning cars about to start: those that show red and amber go first)
        p = made({"c": "car", "x": "car", "w": "walk!"}, {("c", "x"): (5, 5), ("w", "x"): (4, 4)}, [(("c", "w"), (6, 3))])
        for press in range(100, 180):
            seen = self.page.evaluate("""async ([p, press]) => { const { JunctionCore } = await import('/src/junctionCore.js'); const J = new JunctionCore(p), out = [];
              for (let a = null; J.now < 300;) { if (J.now === press) J.request('w'); J.update(0.5); const b = J.aspect('c'); if (b !== a) out.push([J.now, a = b]); }
              return out; }""", [p, press])
            for (_, a), (_, b) in zip(seen, seen[1:]):
                self.assertEqual(b, {"green": "amber", "amber": "red", "red": "redamber", "redamber": "green"}[a], (press, seen))
            for (s, a), (t, _b) in zip(seen, seen[1:]):
                if a == "redamber":
                    self.assertEqual(t - s, 2)

    def test_red_and_amber_is_not_taken_back_for_a_tram_in_the_junction(self):
        # (#1492's fourth review: the tram's hold keeps the cars' start 2 s off, step after step, their red and amber lit. A
        # button pressed then took it back to red for 10 s)
        p = made({"t": "tram", "c": "car", "w": "walk!"}, {("t", "c"): (3, 4), ("t", "w"): (6, 5)}, [(("c", "w"), (7, 3))])
        kept = 0
        for hold in (29.5, 30, 30.5, 31, 32):
            for press in np.arange(28, 42, 0.5):
                seen = self.page.evaluate("""async ([p, from, press]) => { const { JunctionCore } = await import('/src/junctionCore.js'); const J = new JunctionCore(p), out = [];
                  const at = (t, f) => { if (J.now === t) f(); };
                  for (let a = null; J.now < 80;) {
                    at(20, () => J.request('t', 20, 'a')); at(27, () => J.leave('t', 'a')); at(press, () => J.request('w'));
                    if (J.now >= from && J.now < from + 8) J.hold('t');
                    J.update(0.5); const b = J.aspect('c'); if (b !== a) out.push([J.now, a = b]);
                  }
                  return out; }""", [p, hold, float(press)])
                for (s, a), (t, b) in zip(seen, seen[1:]):
                    self.assertEqual(b, {"green": "amber", "amber": "red", "red": "redamber", "redamber": "green"}[a], (hold, press, seen))
                    kept += a == "redamber" and t - s > 2
        self.assertGreater(kept, 10)     # (the hold does reach it)

    def test_a_large_junction_made_after_a_small_one(self):
        # (the forecast's scratch is one set for every core: it grows. A module of its own, so no other test grew it)
        small = made({"a": "tram", "c": "car"}, {("a", "c"): (5, 4)})
        limits = self.page.evaluate("""async ([small, large]) => { const { JunctionCore } = await import('/src/junctionCore.js?small first');
          const a = new JunctionCore(small), b = new JunctionCore(large); for (let i = 0; i < 400; i++) { a.update(0.5); b.update(0.5); }
          return b.groups.map((g) => [g.id, g.bound, g.at]); }""", [small, crossing()])
        alone = self.steps(crossing(), t=200, dt=0.5)["bounds"]
        self.assertEqual({i: b for i, b, _at in limits}, alone)
        self.assertTrue(all(at > 0 for i, _b, at in limits if i != "t"), limits)

    def test_what_it_says_of_itself(self):
        r = self.steps(crossing(), t=100, asks=[[90, "t", 90, "a"]])["report"]
        self.assertEqual({g["id"] for g in r["groups"]}, {"t", "c1", "c2", "w"})
        t = next(g for g in r["groups"] if g["id"] == "t")
        self.assertEqual(t["calls"], 1)
        self.assertTrue(r["log"] and {"t", "why", "stage", "for"} == set(r["log"][-1]))

    def test_which_cars_may_turn_over_a_tram_s_way(self):
        # (c turns left before the tram, on one green with it; the crossing's other street does not)
        p = jp.plan("jtest", [{"id": i, "kind": k, "walk": 7.0, **m} for i, k, m in (("t", "tram", {}), ("c", "car", {"left": "full", "why": "assumed"}), ("x", "car", {}))],
                    {("c", "t"): {"ig": None, "give": (4, 5), "left": {0: None}, "m": (12.0, 21.5)}, ("t", "x"): {"ig": (4, 5)}, ("c", "x"): {"ig": (5, 5)}})
        self.assertEqual(p["left"], [["c", "t", 12.0, 21.5]])
        r = self.page.evaluate("""async (plan) => {
          const { JunctionCore } = await import('/src/junctionCore.js');
          const J = new JunctionCore(plan), seen = {};
          for (let k = 0; k < 400; k++) { J.update(0.5); seen[J.aspect('c')] = J.watch('t'); }
          const t = J.report().groups;
          return { seen, t: t.find((g) => g.id === 't'), c: t.find((g) => g.id === 'c'), x: J.watch('x') };
        }""", p)
        self.assertEqual(r["seen"]["green"], [{"id": "c", "at": 21.5}])
        self.assertEqual(r["seen"]["amber"], [{"id": "c", "at": 21.5}])
        self.assertEqual(r["seen"]["red"], [])
        self.assertEqual((r["c"]["lefts"], r["c"]["why"], r["x"]), ("full", "assumed", []))
        self.assertIsNotNone(r["t"]["watch"])

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_no_turn_over_the_tracks_is_left_out(self):
        # (every pair of a car and a tram that may go together is named, by a street whose left turn is on the full green)
        n = 0
        for p in self.plans:
            kind = {g["id"]: g for g in p["groups"]}
            for c, o, _m, at, *_on in p["left"]:
                if kind[o]["kind"] == "tram":
                    n += 1
                    self.assertIn(kind[c]["left"], ("full", "held"), (p["ctl"], c, o))
                    self.assertGreaterEqual(at, 0)
        self.assertGreater(n, 200)

    def clean(self, r, what, n, flood):
        print(f"\n  {what}: {r['n']} plans, waits {r['waits']}, the longest {r['worst']}, {max(0, r['held']):.1f} s past it for trams in the junction, "
              f"{r['puts']} stages put in", file=sys.stderr)
        self.assertEqual(r["bad"][:3], [])
        self.assertEqual(r["n"], n)
        self.assertTrue(all(r["waits"].values()))
        # (the limits themselves, not by the core's word: s nobody waits longer than, but for trams that stand in the junction)
        for k, (s, _id, _ctl, more) in r["worst"].items():
            self.assertLessEqual(s, CAPS[k] + more + ((30 if k == "tram" else 10) if flood else 0), r["worst"])   # (flooded: HOLD; a tram behind cars LATE too)
        self.assertLessEqual(r["held"], 10 if flood else 0)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_every_junction_of_the_file(self):
        with open(ROOT / "data" / "city.junctions.json", encoding="utf-8") as f:
            recs = json.load(f)["junctions"]
        trips = {i: n for p in self.plans for i, n in p["trips"].items()}    # (the same trams as on the areas)
        plans = [{**p, "trips": {g["id"]: trips[g["id"]] for g in p["groups"] if g["kind"] == "tram"}} for p in map(jp.from_record, recs)]
        self.assertGreater(len(plans), 1000)
        for flood in (False, True):
            self.clean(self.drive(plans, flood=flood), f"today's records{', flooded' if flood else ''}", len(plans), flood)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_every_area(self):
        self.assertEqual(sum(len(p["groups"]) - sum(1 for g in p["groups"] if g.get("assumed")) for p in self.plans),
                         len({g["id"] for p in self.plans for g in p["groups"] if not g.get("assumed")}), "a group in two areas")
        # (the room for more stages is no way out for a plan that falls apart: s MORE for each, so their number is held too)
        large = {p["ctl"]: len(p["stages"]) for p in self.plans if len(p["stages"]) > FEW}
        self.assertLessEqual(max(large.values(), default=0), MOST, large)
        self.assertLessEqual(len(large), LARGE, large)
        for prefer, flood in ((2, False), (2, True), (1, True), (0, True)):
            self.clean(self.drive(self.plans, flood=flood, prefer=prefer, more=MORE), f"areas, preference {prefer}{', flooded' if flood else ''}", len(self.plans), flood)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_trams_that_always_stand_in_the_junction(self):
        # (every tram group held all the time, #1492's second review: somebody waited 44 s past their limit. Now HOLD s at most,
        # and the hold is really given: some do)
        r = self.drive([p for p in self.plans if p["trips"]], flood=True, holdAll=True, more=MORE)
        self.clean(r, "areas, every tram held", r["n"], True)
        self.assertGreater(r["held"], 5)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_two_crossings_in_one_go(self):
        # (I. P. Pavlova: the magistrála's two streets, no preference at either, the busiest hour's trams both ways)
        two = [p for p in self.plans if p.get("leads")]
        self.assertEqual([p["prefer"] for p in two], [0, 0])
        with_, without = ([self.page.evaluate(bench.PAIR, [two, {"n": 53, "seed": s, "linked": k}]) for s in range(1, 6)] for k in (True, False))
        early = lambda rs: sum(r["early"][0] for r in rs) / sum(r["early"][1] for r in rs)  # noqa: E731
        self.assertEqual(with_[0]["legs"], 2)
        self.assertGreater(early(with_), 0.75)
        self.assertLess(early(without), 0.4)
        self.assertLess(abs(sum(r["cars"] for r in with_) - sum(r["cars"] for r in without)) / 5, 0.03)    # (no street pays for it)

    def test_a_neighbour_s_word(self):
        # (it opens the group though the place has no preference, holds EARLY s past its time, and is no tram's own call)
        r = self.page.evaluate("""async (plan) => {
          const { JunctionCore } = await import('/src/junctionCore.js');
          const J = new JunctionCore({ ...plan, prefer: 0 }), out = { on: [], called: false };
          for (let t = 0; t < 200; t += 0.5) {
            if (t === 60) J.lead('t', 15, 'x');
            J.update(0.5);
            if (J.byId.get('t').on) out.on.push(J.now);
            out.called ||= J.called('t');
          }
          return { ...out, left: J.byId.get('t').calls.length };
        }""", crossing())
        self.assertFalse(r["called"])
        self.assertEqual(r["left"], 0)
        self.assertTrue(70 <= r["on"][0] <= 90, r["on"][0])    # (named for 75 s)
        self.assertTrue(4 <= r["on"][-1] - max(75, r["on"][0]) <= 15, (r["on"][0], r["on"][-1]))

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_a_broken_core_is_caught(self):
        some = [p for p in self.plans if len(p["stages"]) > 2 and p["trips"]][:40]
        # (cars and the walkers they turn over cleared at one moment, the walkers looked at first: in the city's plans that fell to chance, once in 369 areas)
        at_once = {"ctl": "jtest", "groups": [{"id": "u", "kind": "walk", "min": 5}, {"id": "c", "kind": "car", "min": 5}, {"id": "d", "kind": "car", "min": 5}],
                   "soft": [["c", "u", 7]], "ig": [["c", "d", 5, 5], ["d", "u", 5, 5]], "stages": [{"groups": ["c", "u"], "min": 5, "green": 20}, {"groups": ["d"], "min": 5, "green": 20}]}
        self.assertEqual(self.drive([at_once], flood=True, t=1800)["bad"], [])
        for broken, said in (("early", "started too soon"), ("greedy", "waited past its limit"), ("short", "green too short"),
                             ("blind", "conflicting groups open together"), ("rude", "walkers start under turning cars"), ("dark", "green without its red and amber"),
                             ("handoff", "started as the other ended"), ("together", "cars start with the walkers they turn over"),
                             ("patient", "waited past its limit"), ("late", "waited past its limit")):
            r = self.drive([at_once] if broken == "together" else some, broken, flood=True, t=1800, holdAll=broken == "patient")
            self.assertIn(said, {b[3] for b in r["bad"]}, broken)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_the_garbage_of_the_whole_city(self):
        # (#1481's standard: the whole road traffic makes 12 MB a second. The core made 6 MB before it was written in place)
        kb, ms = bench.garbage(self.page, self.plans, 60)
        print(f"\n  every core for a second of the game: {kb:.0f} kB, {ms:.1f} ms", file=sys.stderr)
        self.assertLess(kb, 1000)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_the_missing_pairs_are_held_apart(self):
        ig = {frozenset(x[:2]) for p in self.plans for x in p["ig"]}
        there = {g["id"] for p in self.plans for g in p["groups"]}
        self.assertEqual(len(set(MISSING)), 50)
        self.assertEqual({i for m in MISSING for i in m.split("/")} - there, set(), "these heads have other ids now: name them again (MISSING)")
        self.assertEqual([m for m in MISSING if frozenset(m.split("/")) not in ig], [])

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_lidicka_zborovska_s_intergreens(self):
        p = next((p for p in self.plans if any(g["id"] == OURS["TB"] for g in p["groups"])), None)
        there = {i for g in p["groups"] for i in (g["id"], *g.get("also", ()))} if p else set()
        self.assertEqual({i for v in OURS.values() for i in v.split()} - there, set(), "SSZ 5.068's groups have other ids now: name them again (OURS)")
        ig = {k: s for a, b, ab, ba in p["ig"] for k, s in (((a, b), ab), ((b, a), ba))}
        got, none, more = [], [], []
        for a in SSZ:
            real = {x[:2]: int(x[2:]) for x in SSZ[a].split()}
            for b in SSZ:
                s = [ig[(i, j)] for i in OURS[a].split() for j in OURS[b].split() if (i, j) in ig]
                if b in real:
                    got.append(max(s) - real[b]) if s else none.append(a + b)
                elif s:
                    more.append(a + b)
        off, apart = np.mean(got), np.mean(np.abs(got))
        print(f"\n  SSZ 5.068: {len(got)} of its {len(got) + len(none)} intergreens are in ours, {apart:.1f} s apart, ours {off:+.1f} s; "
              f"{min(got):+d} to {max(got):+d}; not in ours {' '.join(none)}", file=sys.stderr)
        self.assertEqual(more, [])
        self.assertGreaterEqual(len(got), 38)
        self.assertLess(apart, 1.5)

    @unittest.skipUnless(CITY, "no city files in data/ (python -I tools/fetch_data.py)")
    def test_lidicka_zborovska_as_it_runs(self):
        # (SSZ 5.068's documentation, ELTODO 11 December 2015, stages F1, F3 and F5: Zborovská's cars with the crossings
        # over Lidická; both trams with Lidická's cars beside them and the crossings over Zborovská; Lidická's turns)
        G = jp.movements(log=lambda *a: None)
        near = {i for i, g in G.items() if g["paths"] and np.hypot(*(g["paths"][0][0, :2] - LIDICKA)) < 45}
        p = max(self.plans, key=lambda p: len(near & {g["id"] for g in p["groups"]}))
        self.assertEqual(len(p["stages"]), 3, p["stages"])
        both = [s for s in p["stages"] if sum(G[i]["kind"] == "tram" for i in s["groups"]) == 2]
        self.assertEqual(len(both), 1)
        kinds = {G[i]["kind"] for i in both[0]["groups"]}
        self.assertEqual(kinds, {"tram", "car", "walk"})
        # (who goes with whom, p. 5 and 9: Zborovská F1, the trams with VD F3, VB, Lidická from the east with its left turn, F5,
        # alone of the two streets: a fact holds it from the trams. Ours are these three, the last two the other way round)
        of = {n: {i for i in v.split()} for n, v in OURS.items()}
        whole = [{i for g in p["groups"] if g["id"] in s["groups"] for i in (g["id"], *g.get("also", ()))} for s in p["stages"]]
        for ids in whole:    # (all of a group of theirs or none of it, and nobody else)
            self.assertEqual([n for n in of if of[n] & ids and not of[n] <= ids], [])
            self.assertEqual(ids - set().union(*of.values()), set())
        self.assertEqual(sorted(sorted(n for n in of if of[n] <= ids) for ids in whole), STAGES)
        # (the table of intergreens, p. 4: from tram to car 3-7, car to tram 3-4, each here within 2 s of that range)
        kind = {g["id"]: g["kind"] for g in p["groups"]}
        for a, b, ab, ba in p["ig"]:
            for x, y, s in ((a, b, ab), (b, a, ba)):
                lo, hi = {("tram", "car"): (3, 7), ("car", "tram"): (3, 4), ("walk", "car"): (4, 9), ("car", "walk"): (4, 8),
                          ("car", "car"): (4, 6), ("tram", "walk"): (7, 9), ("walk", "tram"): (6, 9)}[(kind[x], kind[y])]
                self.assertTrue(lo - 3 <= s <= hi + 2, (x, y, s))


if __name__ == "__main__":
    unittest.main()
