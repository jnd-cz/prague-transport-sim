# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/headless.py on the city's page (#1308): python -P -E tools/test_headless.py

Without a browser: the city's routes as jobs (`--lines city`, `city17`) and runs by their trip (`city@TRIP[@DAY]`),
the checks its page has and the ones it refuses, its judge, counts, places and tables beside the line game's, and the
line game's counts set beside the city's of the same line (beside_rows). With one (Playwright; skipped without it or
without the built data): line 17's route opened as a run on the city's page as tools/headless.py opens it, two
minutes of it driven by tools/bench/city_run.js with the u3, redruns and stops watchers, the same seed giving the same
counts in a page loaded again, and `&seed=&at=` replaying the run to a place along it, paused in inspect mode; and the
line game's own trip of line 17 (its trip 40) opened by its trip, 90 s of it twice with one seed, the same counts.
"""
import faulthandler
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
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
        # (#735: a run that ended in an error is neither stored nor published; what was stored for it stays)
        before = json.loads((folder / "base.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(before), ["linecity17-u3-seed1", "linecity17-u3-seed2"])
        with patch.object(headless.baseline_store, "publish") as publish:
            _, text, code = self.main("--lines", "city17", "--checks", "u3", "--seeds", "2,3", "--baseline", "--publish")
        self.assertEqual(code, 1)
        self.assertIn("linecity17-u3-seed2, linecity17-u3-seed3 ended in an error: not stored", text)
        self.assertEqual(json.loads((folder / "base.json").read_text(encoding="utf-8")), before)
        self.assertEqual(sorted(publish.call_args.args[1]), sorted(before))

    def test_a_comparison_with_nothing_of_mains_is_no_pass(self):
        """#735's second review: every run of main's ended in an error; the rows said 'no baseline' and the exit was 0."""
        good = dict(U3, hits=0, overlaps=0, collisionPenalty=0)
        self.enterContext(patch.object(headless, "data_matches", return_value=[]))
        self.enterContext(patch.object(headless, "trees", return_value={"src": "123"}))
        one = {"linecity17-u3-seed1": {"counts": {"hits": 0}, "measured_on": {"src": "123"}}}
        for base, code, said in (({}, 1, "NOTHING WAS COMPARED: no usable run of main's for linecity17-u3-seed1, linecity17-u3-seed2 (exit 1)"),
                                 (one, 0, "WARNING: not compared: no usable run of main's for linecity17-u3-seed2"),
                                 ({**one, "linecity17-u3-seed2": one["linecity17-u3-seed1"]}, 0, None)):
            with patch.object(headless, "choose_baseline", return_value=(base, {}, [])):
                _, text, got = self.main("--lines", "city17", "--checks", "u3", "--seeds", "1,2", "--compare", result=good)
            self.assertEqual(got, code)
            self.assertIn(said, text) if said else self.assertNotIn("not compared", text)

    def test_city_is_all_its_routes(self):
        ran, _, _ = self.main("--lines", "city", "--checks", "u3,stops", "--seeds", "1")
        self.assertEqual(sorted({j[0] for j in ran}, key=headless.line_order), sorted((f"city{r}" for r in headless.CITY_ROUTES), key=headless.line_order))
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
        self.assertIn("not a route or a run on the city's page", str(code))

    def test_a_run_by_its_trip(self):
        ran, _, code = self.main("--lines", "17,city@17_39061_261007,city@17_39061_261007@2026-10-22", "--checks", "u3,stops",
                                 "--seeds", "1,2")
        self.assertEqual(sorted(ran), sorted([(ln, "drive", s) for ln in ("17", "city@17_39061_261007", "city@17_39061_261007@2026-10-22")
                                              for s in (1, 2)]))
        self.assertEqual(headless.key_of("city@17_39061_261007", "u3", 1), "linecity@17_39061_261007-u3-seed1")
        for bad in ("city@", "city@17/39061", "city@17_39061@26-10-22", "city@17'x"):
            _, _, code = self.main("--lines", bad, "--checks", "u3")
            self.assertIn("not a route or a run on the city's page", str(code), bad)
        _, _, code = self.main("--lines", "city@17_39061_261007", "--checks", "u3,canted")
        self.assertIn("they read the line game's own build", str(code))

    def test_the_beside_table_written(self):
        drive = {"u3": {**U3, "route": {"trip": "17_39061_261007", "line": "17", "dep": 46140, "date": "2026-10-21"}},
                 "stops": {"stops": 37, "late": 0, "route": {"trip": "17_39061_261007", "line": "17", "dep": 46140, "date": "2026-10-21"}}}
        _, out, _ = self.main("--lines", "17,city@17_39061_261007", "--checks", "u3,stops", "--seeds", "1", result=drive)
        self.assertIn("Line 17 in the line game beside city@17_39061_261007 on the city's page "
                      "(trip 17_39061_261007 of 2026-10-21, 12:49)", out)
        self.assertIn("| stops | late | 1 | 0 | 0 |", out)
        _, out, _ = self.main("--lines", "23,city@17_39061_261007", "--checks", "u3", "--seeds", "1", result=drive)
        self.assertNotIn("in the line game beside", out)  # (no pair: another line)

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

    def test_a_run_by_its_trip(self):
        js = headless.city_call("drive", "city@17_39061_261007")
        self.assertIn("B.openTrip(\"17_39061_261007\", SEED, { day: null, weather: 'dry' })", js)
        self.assertNotIn("B.open(", js)
        self.assertIn("for (const v of Object.values(x)) v.route = o;", js)
        js = headless.city_call("rain", "city@17_39061_261007@2026-10-22")
        self.assertIn("B.openTrip(\"17_39061_261007\", SEED, { day: \"2026-10-22\", weather: 'rain' })", js)
        self.assertIn("B.openTrip(\"17_39061_261007\", 1, { day: null, weather: 'dry' });const x = await B.giveway();",
                      headless.city_call("giveway", "city@17_39061_261007"))
        self.assertEqual(headless.city_trip("city@17_39061_261007@2026-10-22"), ("17_39061_261007", "2026-10-22"))
        self.assertIsNone(headless.city_trip("city17"))
        self.assertEqual([headless.city_line(x) for x in ("city17", "city@17_39061_261007", "city@x", "17")], ["17", "17", None, None])
        order = sorted(["city22", "city@17_39061_261007", "17", "city17", "city@x"], key=headless.line_order)
        self.assertEqual(order, ["17", "city@x", "city17", "city@17_39061_261007", "city22"])

    def test_a_line_games_drive_takes_its_trips(self):
        # (open() names how many of the run's trips are the line game's drive: two on line 9)
        self.assertIn("B.run({ seed: SEED, trips: o.trips ?? 1, checks: ['stops'] })", headless.city_call("stops", "city9"))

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

    # (a drive's car counts as tools/bench/u3.js carsWatch gives them, on either page)
    CARS = {"carsIntoJunctions": {"green": 250, "amber": 8, "red": 0}, "yielded": 50, "closeCuts": 2, "bodyHits": 1,
            "inPath": 0, "inPathBack": None, "cuts": [{"s": 900, "d": 12, "v": 30, "bold": False}],
            "waits": {"chainHeads": {"car": 3, "light": 1}, "circlesLetGo": {"rules": 1}, "cyclesBroken": 0, "givenUp": 2}}

    def test_the_line_games_u3_counts_unchanged(self):
        line = {"stuck": None, "hits": 0, "signalPenalty": 0, **self.CARS, "switches": {"ours": {"passed": 18, "wrong": 0},
                "theirs": {"passed": 23, "wrong": 0, "waits": 1}}}
        self.assertEqual(headless.counts("u3", line), {
            "stuck": None, "hits": 0, "red": 0, "signalPenalty": 0, "yielded": 50, "closeCuts": 2, "green": 250, "amber": 8,
            "heads car": 3, "heads light": 1, "heads tram": 0, "heads our tram": 0, "heads walker": 0,
            "let go rules": 1, "let go followers": 0, "let go tangled": 0, "cyclesBroken": 0, "givenUp": 2,
            "switches": 41, "switchesWrong": 0, "aiSwitchesWrong": 0, "aiSwitchWaits": 1})

    def test_the_citys_u3_counts_its_cars_as_the_line_game(self):
        city = headless.counts("u3", {**U3, **self.CARS})
        line = headless.counts("u3", {"stuck": None, "hits": 0, "signalPenalty": 0, **self.CARS})
        self.assertEqual(set(line) - set(city), set())  # (every count of the line game's u3 but its AI trams' switches)
        self.assertEqual({k: city[k] for k in line if k != "hits"}, {k: line[k] for k in line if k != "hits"})
        self.assertEqual(set(city) - set(line), {"overlaps", "conflictsOpen", "done", "switches", "switchesWrong"})
        self.assertNotIn("yielded", headless.counts("u3", U3))  # (a ride without cars: none)
        self.assertEqual(headless.places("u3", {**U3, **self.CARS})["closeCuts"], [[None, None, 900]])
        ok, text = headless.judge("u3", {**U3, **self.CARS, "hits": 0, "collisions": [], "overlaps": 0, "overlapAt": [],
                                         "carsIntoJunctions": {"green": 1, "amber": 0, "red": 2}})
        self.assertFalse(ok)
        self.assertIn("2 red entries", text)
        self.assertIn("yielded 50, cut-ins 2", text)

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


class Beside(unittest.TestCase):
    TRIP = "city@17_39061_261007"

    def test_the_counts_both_keep(self):
        line_u3 = {"stuck": None, "hits": 0, "red": 0, "signalPenalty": 0, "yielded": 40, "switches": 31, "switchesWrong": 0}
        city_u3 = headless.counts("u3", {**U3, "hits": 0, "collisions": []})
        results = {("17", "u3", s): line_u3 for s in (1, 2)} | {(self.TRIP, "u3", s): city_u3 for s in (1, 2)}
        results[(self.TRIP, "stops", 1)] = {"late": 2, "errP90": 1.25}
        results[("17", "stops", 1)] = {"late": 1, "errP90": 1.5}
        runs = {(self.TRIP, "u3", 1): {"trip": "17_39061_261007", "line": "17", "dep": 46140, "date": "2026-10-21"}}
        rows = headless.beside_rows(results, runs)
        self.assertEqual(rows[0], "Line 17 in the line game beside city@17_39061_261007 on the city's page "
                                  "(trip 17_39061_261007 of 2026-10-21, 12:49):")
        self.assertIn("| u3 | hits | 1/2 | 0 / 0 | 0 / 0 |", rows)
        self.assertIn("| u3 | stuck | 1/2 | – / – | – / – |", rows)
        self.assertIn("| stops | errP90 | 1 | 1.5 | 1.25 |", rows)
        self.assertFalse([r for r in rows if r.startswith("| u3 | switches |")])  # (another meaning on each page)
        self.assertIn("| u3 | switchesWrong | 1/2 | 0 / 0 | 0 / 0 |", rows)
        self.assertIn("| u3 | only the line game's: red, yielded | | | |", rows)
        self.assertIn("| u3 | only the city's page's: conflictsOpen, done, overlaps | | | |", rows)

    def test_pairs(self):
        r = {"hits": 0}
        # (the route form pairs by its number, a trip by the page's word, else its id's)
        self.assertTrue(headless.beside_rows({("17", "u3", 1): r, ("city17", "u3", 1): r}))
        self.assertTrue(headless.beside_rows({("17", "u3", 1): r, ("city@x", "u3", 1): r}, {("city@x", "u3", 1): {"line": "17"}}))
        self.assertEqual(headless.beside_rows({("17", "u3", 1): r, ("city@x", "u3", 1): r}), [])
        nine = headless.beside_rows({("9", "u3", 1): r, ("city9", "u3", 1): r},
                                    {("city9", "u3", 1): {"trip": "9_30679_261012", "line": "9", "dep": 32040, "date": "2026-10-21", "trips": 2}})
        self.assertIn("(trip 9_30679_261012 of 2026-10-21, 08:54, and the run's next trip):", nine[0])
        self.assertEqual(headless.beside_rows({("17", "u3", 1): r, ("city22", "u3", 1): r}), [])
        self.assertEqual(headless.beside_rows({("17", "u3", 1): r, ("city17", "stops", 1): r}), [])  # (no check in common)
        two = headless.beside_rows({("17", "u3", 1): r, ("city17", "u3", 1): r, (self.TRIP, "u3", 1): r})
        self.assertEqual([x for x in two if x.startswith("Line")],
                         ["Line 17 in the line game beside city17 on the city's page (its trip not reported):",
                          "Line 17 in the line game beside city@17_39061_261007 on the city's page (its trip not reported):"])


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
                browser = gpu.in_english(pw.chromium.launch(headless=True, args=headless.ARGS))
                try:
                    runs = []
                    for _ in range(2):  # (the same seed in a page loaded again: the same counts)
                        page, errors, load = headless.load_page(browser, url, "city17", 600)
                        self.assertIsInstance(load, int, load)
                        r = page.evaluate("""async () => {
                          const B = await import('/tools/bench/city_run.js'), o = await B.open('17', 3), trip40 = await B.lineGameTrip('17', 40);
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
                          return { o, r, missed, rel: A.ride.s - L.s0, paused: A.paused, terminal, crash, trip40 };
                        }""")
                        self.assertEqual(errors, [])
                        runs.append(r)
                        page.close()
                    a, b = runs
                    self.assertEqual(a["o"]["line"], "17")
                    self.assertEqual((a["o"]["trip"], a["o"]["trips"], a["o"]["whole"]), (a["trip40"], 1, True))
                    self.assertTrue(a["r"]["u3"]["cars"] and "yielded" in a["r"]["u3"] and a["r"]["u3"]["inPathBack"] is None, a["r"]["u3"])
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

    def test_a_run_by_its_trip(self):
        """The line game's own trip of line 17 (its trip 40) as tools/headless.py opens `city@TRIP`: that trip begun, its
        departure the line file's; 90 s of it twice with one seed in pages loaded again, the same counts; a trip or a
        day the pinned feed has not, refused."""
        from playwright.sync_api import sync_playwright
        faulthandler.dump_traceback_later(900, exit=True)
        server, url = headless.serve(0)
        try:
            with sync_playwright() as pw:
                browser = gpu.in_english(pw.chromium.launch(headless=True, args=headless.ARGS))
                try:
                    runs = []
                    for k in range(2):
                        page, errors, load = headless.load_page(browser, url, "city@x", 600)
                        self.assertIsInstance(load, int, load)
                        r = page.evaluate("""async (again) => {
                          const B = await import('/tools/bench/city_run.js'), trip = await B.lineGameTrip('17', 40);
                          const L = await (await fetch('/data/line17.json')).json();
                          const o = await B.openTrip(trip, 3);
                          const on = window.ride.ride.line.rec.trips[0].id;
                          const r = await B.run({ seed: 3, checks: ['u3', 'stops'], secs: 90 });
                          const rel = window.ride.ride.s - window.ride.ride.line.s0;
                          const refused = [];
                          if (again) {
                            for (const [t, day] of [['no_such_trip', null], [trip, '2031-01-01']]) {
                              try { await B.openTrip(t, 1, { day }); refused.push(null); } catch (e) { refused.push(String(e)); }
                            }
                          }
                          // (until the timetable of 4 January 2027 line 9's file is a round trip, `then`: its trip is the way
                          // out, to another last stop; its drive the run's first two trips, back as line 10)
                          const nine = again ? await B.lineGameTrip('9', 40) : null;
                          const city9 = again ? await B.open('9', 1) : null;
                          const round = (await (await fetch('/data/lines.json')).json()).some((l) => l.line === '9' && l.then);
                          return { trip, o, on, r, rel, dep: L.timetable[40][0], refused, nine, city9, round };
                        }""", k == 1)
                        self.assertEqual(errors, [])
                        runs.append(r)
                        page.close()
                    a, b = runs
                    self.assertTrue(a["trip"], a)
                    self.assertEqual((a["o"]["trip"], a["on"], a["o"]["line"], a["o"]["dep"], a["o"]["whole"]),
                                     (a["trip"], a["trip"], "17", a["dep"], None))
                    self.assertRegex(a["o"]["date"], r"^\d{4}-\d{2}-\d{2}$")
                    self.assertGreater(a["rel"], 50, a)
                    for k in ("u3", "stops"):
                        self.assertEqual(a["r"][k]["trip"], a["trip"])
                        self.assertEqual(headless.counts(k, a["r"][k]), headless.counts(k, b["r"][k]), k)
                    self.assertEqual(a["rel"], b["rel"])
                    self.assertIn("no trip no_such_trip on", b["refused"][0])
                    self.assertIn("the pinned feed has no day 2031-01-01", b["refused"][1])
                    self.assertRegex(b["nine"] or "", r"^9_")
                    self.assertEqual((b["city9"]["trip"], b["city9"]["trips"], b["city9"]["whole"]), (b["nine"], 2 if b["round"] else 1, True))
                finally:
                    browser.close()
        finally:
            headless.stop_server(server)
            faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    unittest.main()
