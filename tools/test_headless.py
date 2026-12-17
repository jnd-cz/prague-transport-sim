# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/headless.py on the city's page (#1308): python -P -E tools/test_headless.py

Without a browser: the city's routes as jobs (`--lines city`, `city17`), the checks its page has and the ones it
refuses, its judge, counts, places and tables beside the line game's. With one (Playwright; skipped without it or
without the built data): line 17's route opened as a run on the city's page as tools/headless.py opens it, two
minutes of it driven by tools/bench/city_run.js with the u3, redruns and stops watchers, the same seed giving the same
counts in a page loaded again, and `&seed=&at=` replaying the run to a place along it, paused in inspect mode.
"""
import faulthandler
import io
import os
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import headless  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
os.environ["TRAM_HEAVY_NOWAIT"] = "1"  # (main() here runs a mocked worker: no turn among the real heavy jobs)
headless.TIMINGS = None  # (nor do their made-up times join this machine's run times)

# (a city u3 result as tools/bench/city_run.js gives it)
U3 = {"trip": "t1", "s": 5200, "km": 5.2, "minutes": 14.0, "done": True, "stuck": None, "hits": 1,
      "collisions": [{"s": 812, "kmh": 9, "with": "17/3"}], "signalPenalty": 0, "collisionPenalty": 50, "signalEvents": [],
      "overlaps": 2, "overlapAt": [{"s": 1500}, {"s": 1501}], "conflictsOpen": 0,
      "switches": {"ours": {"passed": 12, "onRoute": 12, "wrong": 0}, "theirs": {"passed": 0, "onRoute": 0, "wrong": 0, "waits": 0}},
      "cars": None}


def setUpModule():
    p = patch.object(headless.snapshot, "require_current_data")
    p.start()
    unittest.addModuleCleanup(p.stop)


class Jobs(unittest.TestCase):
    def main(self, *argv, result=None):
        """headless.main() with these arguments, the worker mocked: (the jobs it planned, what it printed, its exit)."""
        ran = []

        def worker(jobs, *a, **k):
            ran.extend(jobs)
            return [(j, result or {"error": "mocked"}, 1, 0) for j in jobs]
        out, tmp = io.StringIO(), tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.object(headless, "worker", worker), patch.object(headless, "serve", lambda port: (None, "http://x")), \
                patch.object(sys, "argv", ["headless.py", "--jobs", "1", "--out", tmp.name, *argv]), \
                redirect_stdout(out):
            try:
                headless.main()
                code = 0
            except SystemExit as e:
                code = e.code
        return ran, out.getvalue(), code

    def test_resume_reuses_only_verified_units(self):
        import check_runs
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        good = dict(U3, hits=0, overlaps=0, collisionPenalty=0)
        self.enterContext(patch.object(headless, "resume_identity", return_value=(["key"], "same")))
        self.enterContext(patch.object(check_runs, "inventory", return_value=([], "same")))
        args = ("--lines", "city17", "--checks", "u3", "--seeds", "1,2", "--resume", "--out", str(directory))
        ran, _, code = self.main(*args, result=good)
        self.assertEqual((len(ran), code), (2, 0))
        one, two = [directory / f"linecity17-u3-seed{s}.json" for s in (1, 2)]
        before = one.read_bytes()
        ran, text, code = self.main(*args, result=good)
        self.assertEqual((ran, code), ([], 0))
        self.assertIn("2/2 verified results reused", text)
        self.assertEqual(one.read_bytes(), before)
        with patch.object(headless, "data_matches", return_value=[]), \
                patch.object(headless, "trees", return_value={}), \
                patch.object(headless, "choose_baseline", return_value=({}, {}, [])):
            self.assertEqual(self.main(*args, "--compare", result=good)[0], [])
            self.assertIn("2/2 verified results reused", (directory / "compare.md").read_text(encoding="utf-8"))
        two.write_text("{", encoding="utf-8")
        ran, _, code = self.main(*args, result=U3)
        self.assertEqual((ran, code), ([("city17", "u3", 2)], 1))
        failure = two.read_bytes()
        ran, _, code = self.main(*args, result=good)
        self.assertIn(failure, [p.read_bytes() for p in directory.glob(f"previous/*/{two.name}")])
        self.assertEqual((ran, code), ([("city17", "u3", 2)], 0))
        one.write_bytes(before.replace(b'"hits": 0', b'"hits": 9'))
        self.assertEqual(self.main(*args, result=good)[0], [("city17", "u3", 1)])
        with patch.object(headless, "resume_identity", return_value=(["other"], "same")):
            self.assertEqual(len(self.main(*args, result=good)[0]), 2)

    def test_a_partial_drive_and_a_missing_player_page_rerun_together(self):
        jobs = [("city17", "u3", 1), ("city17", "redruns", 1), ("city17", "rain", 1)]

        def read(folder, job, tag, identity):
            return None if job == jobs[1] and tag == "-player" else (1, {"done": True})
        with patch.object(headless, "read_pass", read):
            left, saved = headless.recover(jobs, ".", "key", True, False)
            self.assertEqual(left, jobs[:2])
            self.assertEqual(set(saved), {(jobs[2], ""), (jobs[2], "-player")})
            self.assertEqual(headless.recover(jobs, ".", "key", True, True)[0], [jobs[1]])
            self.assertEqual(headless.recover(jobs, ".", "key", False, False)[0], [])

        with patch.object(headless, "read_pass", side_effect=[(1, {}), (2, {})]):
            self.assertEqual(headless.recover(jobs[:2], ".", "key", False, False), (jobs[:2], {}))

    def test_changed_inputs_block_comparison(self):
        import check_runs
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.object(headless, "resume_identity", return_value=(["key"], "before")), \
                patch.object(check_runs, "inventory", return_value=([], "after")), \
                patch.object(headless, "data_matches", return_value=[]):
            _, _, code = self.main("--lines", "city17", "--checks", "u3", "--seeds", "1",
                                   "--out", str(directory), "--resume", "--compare")
        self.assertIn("INCOMPLETE", code)
        self.assertFalse((directory / "compare.md").exists())

    def test_baseline_reads_one_tree_for_all_seeds(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(headless, "BASELINE", str(folder / "base.json")))
        self.enterContext(patch.object(headless, "PLACES", str(folder / "places.json")))
        self.enterContext(patch.object(headless.baseline_store, "dirty", return_value=[]))
        self.enterContext(patch.object(headless, "data_matches", return_value=[]))
        trees = self.enterContext(patch.object(headless, "trees", return_value={"src": "123"}))
        good = dict(U3, hits=0, overlaps=0, collisionPenalty=0)
        ran, _, code = self.main("--lines", "city17", "--checks", "u3", "--seeds", "1,2", "--baseline", result=good)
        self.assertEqual((len(ran), code), (2, 0))
        trees.assert_called_once()

    def test_city_is_the_five_routes(self):
        ran, _, _ = self.main("--lines", "city", "--checks", "u3,stops", "--seeds", "1")
        self.assertEqual(sorted({j[0] for j in ran}, key=headless.line_order), [f"city{r}" for r in headless.CITY_ROUTES])
        self.assertEqual({j[1] for j in ran}, {"drive"})  # (one drive per route and seed, as the line game's)

    def test_the_line_games_jobs_unchanged(self):
        ran, _, _ = self.main("--lines", "17,city17", "--checks", "u3,redruns", "--seeds", "1,2")
        self.assertEqual(sorted(ran), sorted([("17", "drive", 1), ("17", "drive", 2), ("city17", "drive", 1), ("city17", "drive", 2)]))

    def test_what_the_city_has_not(self):
        for check in ("canted", "crossing", "lanes", "surfaces"):
            _, _, code = self.main("--lines", "city17", "--checks", f"u3,{check}")
            self.assertIn(check, str(code))
            self.assertIn("they read the line game's own build", str(code))
        _, _, code = self.main("--lines", "cityx", "--checks", "u3")
        self.assertIn("not a route on the city's page", str(code))

    def test_the_cars_and_walkers_checks(self):
        ran, _, _ = self.main("--lines", "city17", "--checks", "u3,traffic,giveway,rain,lint", "--seeds", "1,2")
        self.assertEqual(sorted(ran), sorted([("city17", "drive", 1), ("city17", "drive", 2), ("city17", "giveway", 0),
                                              ("city17", "rain", 1), ("city17", "rain", 2), ("city17", "lint", 0)]))


class Calls(unittest.TestCase):
    def test_the_bench_and_the_route(self):
        js = headless.city_call("drive", "city22")
        self.assertIn("B.open('22', SEED, { weather: 'dry' })", js)
        self.assertIn("checks: ['u3', 'redruns', 'stops', ...(window.ride.traffic ? ['traffic'] : [])]", js)
        self.assertIn("checks: ['stops'], load: 0.9", headless.city_call("load90", "city9"))
        self.assertIn("checks: ['redruns']", headless.city_call("redruns", "city9"))
        self.assertIn("checks: ['traffic'] }); const x = r.traffic;", headless.city_call("traffic", "city9"))

    def test_the_weathers_and_the_seedless(self):
        js = headless.city_call("winter", "city37")
        self.assertIn("B.open('37', SEED, { weather: 'snow' })", js)
        self.assertIn("checks: ['winter'] }); const x = r.winter;", js)
        self.assertIn("weather: 'leaves'", headless.city_call("autumn", "city9"))
        # (seedless: the run begun with seed 1, as the line game's giveway starts its run)
        self.assertIn("B.open('17', 1, { weather: 'dry' });const x = await B.giveway();", headless.city_call("giveway", "city17"))
        self.assertIn("/tools/bench/city_lint.js", headless.city_call("lint", "city17"))
        self.assertNotIn("SEED", headless.city_call("lint", "city17"))

    def test_a_drive_splits_as_the_line_games(self):
        # (split() in main takes r[check] of a drive: the bench returns { u3, redruns, stops })
        self.assertEqual(headless.merge_drives([("city17", c, 1) for c in ("u3", "redruns", "stops")]), [("city17", "drive", 1)])


class Judge(unittest.TestCase):
    def test_u3(self):
        ok, text = headless.judge("u3", U3)
        self.assertFalse(ok)
        self.assertIn("1 collisions at 812", text)
        self.assertIn("2 s of two trams one inside another at 1500, 1501", text)
        self.assertIn("switches 12, wrong 0", text)
        self.assertTrue(headless.judge("u3", {**U3, "hits": 0, "collisions": [], "overlaps": 0, "overlapAt": []})[0])
        self.assertIn("not done at 5200 m", headless.judge("u3", {**U3, "done": False})[1])

    def test_a_missed_call_fails_even_without_a_braking_sample(self):
        for check in headless.STOPS_LIKE:
            missed = {"missedStops": ["Krymská"]}
            ok, msg = headless.judge(check, missed)
            self.assertFalse(ok)
            self.assertIn("Krymská", msg)
            self.assertEqual(headless.counts(check, missed)["missedStops"], 1)
            self.assertIn("missedStops", headless.HARD[check])
            self.assertTrue(headless.judge(check, {"missedStops": []})[0])

    def test_short_city_drives_are_excluded_from_the_spread(self):
        for check in ("redruns", *headless.STOPS_LIKE):
            partial = {"done": False, "s": 1234}
            ok, msg = headless.judge(check, partial)
            self.assertFalse(ok)
            self.assertIn("not done at 1234 m", msg)
            self.assertTrue(headless.jammed(headless.counts(check, partial)))
            self.assertFalse(headless.jammed(headless.counts(check, {"done": True})))
            self.assertNotIn("done", headless.counts(check, {}))
            self.assertIn("done", headless.HARD[check])
        self.assertTrue(headless.jammed(headless.counts("u3", {**U3, "done": False})))
        self.assertFalse(headless.judge("rain", {"requestedWeather": "rain", "weather": "dry"})[0])

    def test_counts_and_places(self):
        c = headless.counts("u3", U3)
        self.assertEqual(c, {"stuck": None, "hits": 1, "signalPenalty": 0, "overlaps": 2, "conflictsOpen": 0, "done": 1,
                             "switches": 12, "switchesWrong": 0})
        self.assertEqual(headless.places("u3", U3)["overlaps"], [[None, None, 1500], [None, None, 1501]])
        self.assertIn("overlaps", headless.HARD["u3"])
        r = {"redRuns": 2, "aheadRedRuns": 0, "ourSignalPenalty": 0, "stuck": None, "km": 5.2, "minutes": 14, "warnPasses": None}
        self.assertEqual(headless.counts("redruns", r)["redRuns"], 2)
        self.assertIn("2 oncoming red runs", headless.judge("redruns", r)[1])

    def test_tables_take_the_city_beside_the_lines(self):
        base = {headless.key_of("17", "u3", 1): {"counts": {"hits": 0}}, headless.key_of("city17", "u3", 1): {"counts": {"hits": 0}}}
        self.assertEqual(headless.key_of("city17", "u3", 1), "linecity17-u3-seed1")
        rows = headless.compare_rows(base, {("city17", "u3", 1): {"hits": 1}, ("17", "u3", 1): {"hits": 0}})
        self.assertTrue(rows[0].startswith("| 17 |") and rows[1].startswith("| city17 |"), rows)
        self.assertIn("**worse**", rows[1])
        rows = headless.place_rows({"linecity17-u3-seed1": {"hits": [[None, None, 100]]}},
                                   {("city17", "u3", 1): {"hits": [[None, None, 900]]}, ("city17", "u3", 2): {"hits": [[None, None, 905]]}})
        self.assertEqual(len(rows), 1)
        self.assertIn("(s 900) ×2", rows[0])


def page_case():
    """Why the page case cannot run here, or None."""
    try:
        import playwright  # noqa: F401
    except ImportError:
        return "Playwright not installed"
    if not (ROOT / "data" / "city.graph.json").exists() or not (ROOT / "data" / "line17.json").exists():
        return "no built data in this checkout"
    return None


@unittest.skipIf(page_case(), page_case())
class OnThePage(unittest.TestCase):
    def test_a_run_counted_and_replayed(self):
        from playwright.sync_api import sync_playwright
        faulthandler.dump_traceback_later(900, exit=True)  # (~3x the case's ~4 min on the dev PC)
        server, url = headless.serve(0)
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True, args=headless.ARGS)
                try:
                    runs = []
                    for _ in range(2):  # (the same seed in a page loaded again: the same counts)
                        page, errors, load = headless.load_page(browser, url, "city17", 600)
                        self.assertIsInstance(load, int, load)
                        r = page.evaluate("""async () => {
                          const B = await import('/tools/bench/city_run.js'), o = await B.open('17', 3);
                          const traffic = window.ride.traffic.traffic;
                          traffic.game.trafficCycles = [{ car: 42, cycle: 'test recovery' }];
                          const r = await B.run({ seed: 3, checks: ['u3', 'redruns', 'stops', 'traffic'], secs: 120 });
                          // City17 could reach the track cutoff with 50 people still aboard. Move the marker here
                          // without taking another step. Completion follows the stop, even if the page took tripEnd.
                          const A = window.ride, L = A.ride.line, last = A.game.stops.find((s) => s.last);
                          const done = async () => (await B.run({ checks: ['u3'], limit: 0 })).u3.done;
                          L.rec.trips[0].s1 = A.ride.s - L.s0;
                          const rolling = await done();
                          last.served = true;
                          const unloading = await done();
                          last.done = true;
                          const terminal = [rolling, unloading, await done()];
                          // A crossing car on city23 showed 0 km/h because the ride had already stopped us.
                          last.done = false;
                          A.game.collision = () => { A.game.collisions = 1; A.tram.v = 0; };
                          A.step = () => { A.tram.v = 5; A.game.collision('crossing car'); };
                          const crash = (await B.run({ checks: ['u3'], limit: 1 })).u3.collisions[0];
                          const { stopsWatch } = await import('/tools/bench/stops.js');
                          A.game.log = [{ name: 'Request', skipped: true }, { name: 'Krymská', missed: true }];
                          const missed = stopsWatch(A.game).result(3, null).missedStops;
                          return { o, r, missed, rel: A.ride.s - L.s0, paused: A.paused, terminal, crash };
                        }""")
                        self.assertEqual(errors, [])
                        runs.append(r)
                        page.close()
                    a, b = runs
                    self.assertEqual(a["o"]["line"], "17")
                    self.assertTrue(a["paused"])
                    self.assertEqual(a["terminal"], [False, False, True])
                    self.assertEqual(a["missed"], ["Krymská"])
                    self.assertEqual(a["r"]["stops"]["missedStops"], [])
                    self.assertEqual(a["crash"]["kmh"], 18)
                    self.assertEqual(a["crash"]["what"], "crossing car")
                    self.assertIn({"car": 42, "cycle": "test recovery"}, a["r"]["traffic"]["stats"]["recoveredCycles"])
                    u3 = a["r"]["u3"]
                    self.assertGreater(u3["s"], 50, u3)  # (two minutes from the first stop: it left it)
                    self.assertIn("overlaps", u3)
                    self.assertGreaterEqual(a["r"]["stops"]["stops"], 1, a["r"]["stops"])
                    for k in ("u3", "redruns", "stops"):
                        self.assertFalse(headless.judge(k, a["r"][k])[0])  # (stopped after 120 s)
                        self.assertTrue(headless.jammed(headless.counts(k, a["r"][k])))
                        x, y = headless.counts(k, a["r"][k]), headless.counts(k, b["r"][k])
                        self.assertEqual(x, y, k)
                    self.assertEqual(a["rel"], b["rel"])
                    # the run replayed by its address to a place along it: paused there, in inspect mode
                    at = round(a["rel"] / 2)
                    page = browser.new_page(viewport={"width": 960, "height": 540})
                    page.goto(f"{url}/index.html?line=city&trip={a['o']['trip']}&day={a['o']['date']}&seed=3&temp=autumn&at={at}", timeout=120_000)
                    page.wait_for_function("() => document.title.startsWith('Replay: s') && !document.title.includes('(to')", timeout=600_000, polling=500)
                    st = page.evaluate("() => ({ rel: window.ride.ride.s - window.ride.ride.line.s0, paused: window.ride.game.paused, "
                                       "inspect: window.inspect.active, url: location.search })")
                    self.assertTrue(at <= st["rel"] < at + 5, st)
                    self.assertTrue(st["paused"] and st["inspect"], st)
                    self.assertNotIn("trip=", st["url"])  # (a reload opens the menu, #1261)
                    page.close()
                finally:
                    browser.close()
        finally:
            headless.stop_server(server)
            faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    unittest.main()
