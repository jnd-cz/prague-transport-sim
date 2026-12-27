# SPDX-License-Identifier: AGPL-3.0-or-later
"""The line game's signals on their junctions' controllers (#33, src/lineJunctions.js): line 17 loaded with
data/city.junctions.json (skipped without it: python -P -E tools/junctions.py), its signals bound to their junctions'
tram groups and the oncoming trams' to theirs, then 600 s of the autopilot's run on seed 1 checked every step: no two
conflicting groups of a controller open at once, each bound signal showing its group, no car light across the tram
street green while the tram's signal is open, and the tram on its way with no signal run.
    python -P -E tools/test_line_junctions.py (own free-port server)."""
import faulthandler
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless import serve, stop_server, load_page  # noqa: E402
import gpu  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LINE = "17"

RUN = """async (secs) => {
  const run = await window.startRun({ seed: 1, startStop: 0, autopilot: true });
  const g = run.game, J = g.junctions;
  // (a line signal the city has none of keeps its own cycle: src/cityLists.js `lineOnly`)
  const only = new Set((g.data.cityLists?.signals.lineOnly || []).map((x) => x.i));
  const out = { bound: J.bound.length, signals: g.signals.filter((s) => !s.gauntlet).length, ctl: J.ctl.size,
    lineOnly: g.signals.filter((s) => !s.gauntlet && only.has(s.i)).map((s) => Math.round(s.s)),
    backs: J.bound.filter((s) => s.jn.back).length, contacts: J.points.fwd.filter((x) => x.cid).length,
    overlap: [], wrong: [], crossGreen: [], aspects: {}, called: 0 };
  // (the line network's lanes across the tram street; on the city's lanes, #1190, each lit lane whose group meets a bound
  // signal's tram group at its controller)
  const lanes = (run.traffic.lightLanes || []).filter((l) => l.light.sig?.jn && l.light.kind === 'cross').map((l) => [l, l.light.sig]);
  for (const l of run.traffic.lightLanes || []) {
    if (l.light.J) for (const sig of J.bound) if (sig.jn.J === l.light.J && sig.jn.J.conf.get(sig.jn.g)?.has(l.light.group)) lanes.push([l, sig]);
  }
  const h = 1 / 30;
  for (let k = 0; k * h < secs; k++) {
    run.step(h, null, null, false);
    if (k % 3) continue;
    for (const [ctl, X] of J.ctl) for (const [a, m] of X.conf) for (const b of m.keys()) {
      if (a < b && X.open(a) && X.open(b) && out.overlap.length < 5) out.overlap.push([+g.clock.toFixed(1), ctl, a, b]);
    }
    for (const sig of J.bound) {
      const want = sig.jn.J.aspect(sig.jn.g);
      if (sig.state !== want && out.wrong.length < 5) out.wrong.push([+g.clock.toFixed(1), sig.key, sig.state, want]);
      out.aspects[sig.state] = (out.aspects[sig.state] || 0) + 1;
      if (sig.state === 'stop' && sig.preferred) out.called++;
    }
    for (const [l, sig] of lanes) {
      if (sig.state !== 'stop' && run.traffic.lightAspect(l.light) === 'green' && out.crossGreen.length < 5)
        out.crossGreen.push([+g.clock.toFixed(1), sig.key]);
    }
  }
  out.s = g.tram.s;
  out.penalties = g.penalties.signal ?? 0;   // (points for a signal run, src/game.js penalty)
  out.lanes = lanes.length;
  return out;
}"""


@unittest.skipUnless((ROOT / "data" / "city.junctions.json").exists(),
                     "no data/city.junctions.json (python -P -E tools/junctions.py)")
class LineJunctions(unittest.TestCase):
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

    def test_line_17_on_its_junctions(self):
        page, errors, load = load_page(self.browser, self.url, LINE, 300, {"draw": False})
        try:
            self.assertNotIsInstance(load, dict, load)
            r = page.evaluate(RUN, 600)
        finally:
            page.close()
        print(f"\n  line {LINE}: {r['bound']} of {r['signals']} signals on {r['ctl']} controllers ({len(r['lineOnly'])} the "
              f"line's alone, at s {r['lineOnly']}), {r['backs']} with the "
              f"oncoming trams' group, {r['contacts']} check-ins on contacts, {r['lanes']} car lanes across; "
              f"aspects {r['aspects']}; s {r['s']:.0f} m in 600 s", file=sys.stderr)
        self.assertEqual(errors, [])
        # (every signal the city has is on its junction's controller; those the line has alone keep their own cycle:
        # s 11216 and 18068, and since #1234 s 5612, Nádraží Braník's corridor on its bridge, which the maintainer
        # took from the city: "the dedicated corridor gets no signal")
        self.assertGreaterEqual(r["bound"], r["signals"] - len(r["lineOnly"]))
        self.assertLessEqual(len(r["lineOnly"]), 3)
        self.assertGreaterEqual(r["backs"], r["bound"] * 3 // 4)
        self.assertEqual(r["overlap"], [], "two conflicting groups of a controller open at once")
        self.assertEqual(r["wrong"], [], "a signal not showing its group")
        self.assertEqual(r["crossGreen"], [], "a car light across the tram street green while the tram's signal is open")
        self.assertEqual(r["penalties"], 0, "a signal run")
        self.assertGreater(r["s"], 2000)
        self.assertGreater(r["aspects"].get("go", 0), 0)
        self.assertGreater(r["aspects"].get("stop", 0), 0)


if __name__ == "__main__":
    unittest.main()
