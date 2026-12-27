# SPDX-License-Identifier: AGPL-3.0-or-later
"""The automatic traffic level (#705, src/trafficAuto.js): python -P -E tools/test_traffic_auto.py

The judge's windows, the device's verdict and the test's sample on a bare page of a free-port server; then the city's
page itself (needs data/ with the city's tiles, lanes and the day's timetable; skipped without): a free ride at
"automatic" starts at Medium, with the processor slowed eight times it goes on at Low and the device keeps the
verdict, the next ride starts at Low, and a seeded ride or a chosen level is left alone.
"""
import os
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import site  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

ROOT = Path(__file__).resolve().parent.parent
AT = (-861, -558)  # (a busy street of the city's page, as tools/test_city_ride_traffic.py's)
NEEDS = ("tiles.json", "tram.gtfs.zip", "city.lanes.json", "city.roads.json", "city.heads.json", "city.junctions.json")

# frames of `ms` each with `sim` ms of steps, from t0 for `seconds`: the verdicts returned and the time of the first
DRIVE = '''async ([rows]) => {
  const { TrafficAuto } = await import('/src/trafficAuto.js');
  const a = new TrafficAuto(), out = [];
  let t = 1000;
  for (const [seconds, ms, sim, gap] of rows) {
    if (gap) t += gap;
    for (const end = t + seconds * 1000; t < end; t += ms) { const v = a.frame(t, sim); if (v) out.push({ ...v, at: Math.round(t - 1000) }); }
  }
  return { out, seen: a.seen, runs: a.runs };
}'''


class Judge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = site(ROOT)
        url = cls.host.__enter__()
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.route('**/bare', lambda route: route.fulfill(body='<!doctype html><title>bare</title>', content_type='text/html'))
        cls.page.goto(url + '/bare')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.host.__exit__(None, None, None)

    def drive(self, *rows):
        return self.page.evaluate(DRIVE, [[list(r) + [0] * (4 - len(r)) for r in rows]])

    def test_slow_frames_with_a_dear_simulation_are_the_verdict_once(self):
        r = self.drive((60, 50, 20))  # (20 frames a second, 40 % of the time in the steps)
        self.assertEqual(len(r["out"]), 1, r)
        v = r["out"][0]
        self.assertEqual((v["level"], v["fps"], v["share"]), ("low", 20, 0.4))
        # (10 s left out, then two windows of 5 s)
        self.assertTrue(19900 <= v["at"] <= 20200, v)

    def test_a_slow_gpu_or_a_machine_that_keeps_up_is_none(self):
        self.assertEqual(self.drive((60, 50, 5))["out"], [], "20 fps, 10 % in the steps: the GPU's")
        self.assertEqual(self.drive((60, 20, 9))["out"], [], "50 fps, 45 % in the steps: it keeps up")
        r = self.drive((60, 50, 5))
        self.assertEqual((r["seen"]["fps"], r["seen"]["share"], r["seen"]["overloaded"]), (20, 0.1, False))

    def test_two_windows_in_a_row(self):
        # (overloaded, fine, overloaded: none; one more overloaded window is the second in a row)
        r = self.drive((15, 50, 20), (5, 50, 5), (5.1, 50, 20))
        self.assertEqual(r["out"], [], r)
        self.assertEqual(r["runs"], 1)
        self.assertEqual(len(self.drive((15, 50, 20), (5, 50, 5), (10.2, 50, 20))["out"]), 1)

    def test_a_stall_or_a_pause_starts_anew(self):
        # (14 s, a frame 3 s late, 14 s: no window of either stretch is whole twice)
        self.assertEqual(self.drive((14, 50, 20), (14, 50, 20, 3000))["out"], [])
        r = self.drive((14, 50, 20), (21, 50, 20, 3000))
        self.assertEqual(len(r["out"]), 1)
        self.assertTrue(r["out"][0]["at"] > 14000 + 3000 + 19900, r)

    def test_the_devices_verdict_and_what_automatic_means(self):
        r = self.page.evaluate('''async () => {
          const A = await import('/src/trafficAuto.js');
          localStorage.clear();
          const out = { none: [A.verdict(), A.autoLevel().level, A.autoLevel().why] };
          const kept = A.keepVerdict({ fps: 14.5, share: 0.45 });
          out.kept = [kept.level, kept.by, kept.epoch === A.EPOCH, /^\\d{4}-\\d\\d-\\d\\d$/.test(kept.at)];
          out.low = [A.autoLevel().level, A.autoLevel().why, A.levelFor('auto'), A.levelFor('high')];
          out.left = [A.autoLevel({ bench: true }), A.autoLevel({ city: false }), A.levelFor('auto', { city: false })];
          localStorage.setItem(A.STORE, JSON.stringify({ ...kept, epoch: A.EPOCH - 1 }));
          out.old = [A.verdict(), A.autoLevel().level];
          localStorage.setItem(A.STORE, '{not json');
          out.broken = A.verdict();
          // the reference test's sample at Medium: 14.5 fps with 31 ms of steps a frame keeps, 45 fps takes it back
          localStorage.clear();
          const dear = A.judgeSample({ level: 'medium', fps: 14.5, simMs: 31 });
          out.sample = [dear?.by, dear?.share, A.autoLevel().level];
          out.other = [A.judgeSample({ level: 'low', fps: 60, simMs: 1 }), A.autoLevel().level];
          out.back = [A.judgeSample({ level: 'medium', fps: 45, simMs: 8 }), A.autoLevel().level];
          out.gpu = [A.judgeSample({ level: 'medium', fps: 20, simMs: 5 }), A.judgeSample(undefined)];
          localStorage.clear();
          return out;
        }''')
        self.assertEqual(r["none"], [None, "medium", "no verdict"])
        self.assertEqual(r["kept"], ["low", "ride", True, True])
        self.assertEqual(r["low"], ["low", "verdict", "low", "high"])
        self.assertEqual(r["left"], [{"level": "medium", "why": "seeded"}, {"level": "medium", "why": "line game"}, "medium"])
        self.assertEqual(r["old"], [None, "medium"], "a verdict of another epoch")
        self.assertIsNone(r["broken"])
        self.assertEqual(r["sample"], ["test", 0.45, "low"])
        self.assertEqual(r["other"], [None, "low"], "a sample at another level says nothing")
        self.assertEqual(r["back"], [None, "medium"])
        self.assertEqual(r["gpu"], [None, None])

    def test_the_traffics_level_goes_down_only(self):
        r = self.page.evaluate('''async () => {
          const { Traffic, TRAFFIC_LEVELS: L } = await import('/src/traffic.js');
          const lower = (from, to) => {
            const t = { level: L[from], counted: { cars: 1 } };
            return [Traffic.prototype.lowerLevel.call(t, to), Object.keys(L).find((k) => L[k] === t.level), t.counted === null];
          };
          return [lower('medium', 'low'), lower('high', 'medium'), lower('low', 'medium'), lower('medium', 'medium'), lower('medium', 'none')];
        }''')
        self.assertEqual(r, [[True, "low", True], [True, "medium", True], [False, "low", False], [False, "medium", False], [False, "medium", False]])


STATE = '''() => {
  const a = window.ride.trafficAuto, t = window.ride.traffic.traffic;
  return { ...a, carCap: t.level.carCap, option: document.querySelector('#optTraffic option[value=auto]').textContent,
    menu: document.getElementById('optTraffic').value, kept: JSON.parse(localStorage.getItem('tram.trafficAuto') || 'null'),
    meta: window.perfLog.meta.trafficAuto ?? null,
    said: window.ride.game.messages.map((m) => m.text).join('|') };
}'''


@unittest.skipUnless(all((ROOT / "data" / f).exists() for f in NEEDS), "no city data: python -I tools/snapshot.py data-fetch")
class CityPage(unittest.TestCase):
    def test_a_slowed_machine_goes_on_at_low_and_starts_there_next_time(self):
        with site(ROOT) as url, sync_playwright() as p:
            browser = gpu.launch(p)[0]
            context = browser.new_context(viewport={"width": 1100, "height": 800}, locale="en-GB")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def ride(more=""):
                page.goto(f"{url}/?line=city&radio=0&at={AT[0]},{AT[1]}&time=08:00{more}", timeout=120000)
                page.wait_for_function("() => window.ride?.traffic", timeout=180000)
                return page.evaluate(STATE)

            try:
                first = ride()
                self.assertEqual((first["asked"], first["level"], first["why"], first["carCap"], first["menu"]),
                                 ("auto", "medium", "no verdict", 100, "auto"), first)
                self.assertEqual(first["option"], "automatic: medium")
                self.assertIsNone(first["kept"])
                # the processor slowed eight times: under 30 frames a second with the steps far over a quarter of the time
                cdp = context.new_cdp_session(page)
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": 8})
                low = page.wait_for_function(f"() => window.ride.trafficAuto.level === 'low' && ({STATE})()", timeout=240000).json_value()
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
                self.assertEqual((low["carCap"], low["kept"]["level"], low["kept"]["by"]), (30, "low", "ride"), low)
                self.assertTrue(low["verdict"]["fps"] < 30 and low["verdict"]["share"] > 0.25, low)
                self.assertEqual((low["meta"]["from"], low["meta"]["level"]), ("medium", "low"), low)
                self.assertEqual(page.evaluate("() => window.perfLog.meta.traffic"), "low")
                self.assertIn("Traffic lowered", low["said"])

                again = ride()
                self.assertEqual((again["level"], again["why"], again["carCap"], again["option"]), ("low", "verdict", 30, "automatic: low"), again)
                self.assertIsNone(again["seen"])
                seeded = ride("&seed=1")
                self.assertEqual((seeded["level"], seeded["why"], seeded["carCap"]), ("medium", "seeded", 100), seeded)
                chosen = ride("&traffic=medium")
                self.assertEqual((chosen["asked"], chosen["level"], chosen["why"], chosen["carCap"]), ("medium", "medium", "chosen", 100), chosen)
                self.assertEqual(errors, [])
            finally:
                browser.close()


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    unittest.main(verbosity=2)
