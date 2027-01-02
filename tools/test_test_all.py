# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/test_all.py: how it runs a test. python -I tools/test_all.py -k test_test_all"""
import ast
import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_all  # noqa: E402


class Flags(unittest.TestCase):
    def test_a_test_writes_utf8_to_the_pipe_with_either_kind(self):
        # (#891: a commit title with "ř" on a cp1252 pipe stopped test_overview_page.py; PYTHONIOENCODING is ignored
        # under -I and -E)
        for kind in ("-I", "-P -E"):
            r = subprocess.run([sys.executable, *test_all.flags(kind), "-c", "print('Rašínovo nábřeží → Výtoň')"],
                               capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
            self.assertEqual(r.returncode, 0, (kind, r.stderr))
            self.assertEqual(r.stdout.decode("utf-8").strip(), "Rašínovo nábřeží → Výtoň", kind)

    def test_the_kinds_keep_their_isolation(self):
        self.assertEqual(test_all.flags("-I")[0], "-I")
        self.assertEqual(test_all.flags("-P -E")[:2], ["-P", "-E"])
        self.assertEqual(test_all.flags("browser")[:2], ["-P", "-E"])


class Plan(unittest.TestCase):
    def test_import_scans_are_shared_by_the_tests_in_each_plan(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("test_a.py", "test_b.py"):
                Path(d, name).write_text("import shared\n", encoding="utf-8")
            shared = Path(d, "shared.py")
            shared.write_text("import numpy\n", encoding="utf-8")
            with mock.patch.object(test_all, "TOOLS", d), mock.patch.object(test_all, "imports", wraps=test_all.imports) as read:
                self.assertEqual(test_all.plan(None), [("test_a.py", "-P -E", ["numpy"]), ("test_b.py", "-P -E", ["numpy"])])
                self.assertEqual(read.call_count, 3)
                shared.write_text("import os\n", encoding="utf-8")
                self.assertEqual(test_all.plan(None), [("test_a.py", "-I", []), ("test_b.py", "-I", [])])
                self.assertEqual(read.call_count, 6)

    def test_script_and_unittest_skip_notices(self):
        for text in ("OK (skipped=1)", "(skipped: no data)", "tile (skipped)", "(part 2 skipped: no data)"):
            self.assertEqual(test_all.skip_notice(text), text)
        self.assertFalse(test_all.skip_notice("OK\n0 skipped in 4 s"))

    def test_patterns_take_the_union_once_and_pages_exclude_timings(self):
        rows = test_all.plan(["test_people.py", "people.py", "test_heavy.py", "test_perf.py"])
        names = [name for name, *_ in rows]
        self.assertEqual(names.count("test_people.py"), 1)
        self.assertIn("test_heavy.py", names)
        self.assertIn("test_perf.py", names)
        pages = dict(test_all.groups(rows, "pages"))["functional"]
        self.assertIn("test_people.py", [r[0] for r in pages])
        self.assertTrue(all(kind == "browser" and t not in test_all.TIMINGS for t, kind, _ in pages))
        for name, group in (("test_people.py", "functional"), ("test_ground_mesh.py", "python")):
            self.assertEqual(test_all.test_args(name, group, True), ["--synthetic"])
            self.assertEqual(test_all.test_args(name, group, False), [])

    def test_ground_comparison_opts_in_to_the_page_in_functional_turns(self):
        name = "test_ground_at.py"
        self.assertEqual(test_all.kind_of(name), "browser")
        for quick in (False, True):
            self.assertEqual(test_all.test_args(name, "functional", quick), ["--browser"])
            self.assertEqual(test_all.test_args(name, "python", quick), [])

    def test_each_short_page_check_has_distinct_full_coverage(self):
        for name in ("test_run_passengers.py", "test_touch.py", "test_city_signals.py"):
            focused = test_all.test_args(name, "functional", True)
            self.assertTrue(focused)
            self.assertEqual(test_all.test_args(name, "functional", False), [])
            self.assertEqual(test_all.kind_of(name), "browser")

    def test_full_keeps_each_file_and_timings_are_exclusive(self):
        rows = [("test_one.py", "-I", [])] + [(t, "browser", []) for t in sorted(test_all.TIMINGS | test_all.SMOKE.keys())]
        batches = dict(test_all.groups(rows, "browser"))
        self.assertCountEqual(batches["functional"] + batches["timings"], rows)
        self.assertEqual({r[0] for r in batches["timings"]}, test_all.TIMINGS)
        with mock.patch.dict(os.environ, {"TRAM_HEAVY_HELD": ""}):
            self.assertIsNone(test_all.turn("timings", whole=False, batch=batches["timings"], pattern="perf").share)
            self.assertIsNone(test_all.turn("functional", whole=True).share)
        self.assertEqual({r[0] for _, b in test_all.groups(rows, "smoke") for r in b}, set(test_all.SMOKE))

    def test_smoke_drives_the_city_among_cars_and_without_any_line_file(self):
        # (#1512: the city's page among cars and walkers; a checkout without data/lineN.json drives the city all the same)
        self.assertIn("test_city_ride_traffic.py", test_all.SMOKE)
        self.assertEqual([f for f in test_all.SMOKE_NEEDS if re.search(r"line\d", f)], [])
        rows = [(t, "browser", []) for t in sorted(test_all.SMOKE)]
        with tempfile.TemporaryDirectory() as root, mock.patch.object(test_all, "ROOT", root):
            (_, smoke), (_, whole) = test_all.without_lines([("smoke", rows), ("functional", rows)])[0]
            self.assertEqual([r[0] for r in smoke], ["test_city_ride_traffic.py", "test_free_ride.py"])
            self.assertEqual(whole, rows, "only the smoke run leaves it out")
            self.assertEqual(test_all.without_lines([("smoke", rows)])[1], [("test_frame_rate.py", "needs data/line37.json")])
            os.makedirs(os.path.join(root, "data"))
            Path(root, "data", "line37.json").touch()
            self.assertEqual(test_all.without_lines([("smoke", rows)]), ([("smoke", rows)], []))


class Turns(unittest.TestCase):
    """#1336: a run with a page test in it takes an exclusive turn, whole or `-k`; refused inside a shared job."""
    PAGE, PLAIN = ("test_panel.py", "browser", []), ("test_geo.py", "-I", [])

    def setUp(self):
        p = mock.patch.dict(os.environ, {"TRAM_HEAVY_HELD": ""})
        p.start()
        self.addCleanup(p.stop)

    def test_every_page_test_runs_alone(self):
        for group in ("functional", "smoke", "timings"):
            for whole in (True, False):
                job = test_all.turn(group, whole, [self.PAGE, self.PLAIN], "panel")
                self.assertNotIsInstance(job, contextlib.nullcontext, (group, whole))
                self.assertIsNone(job.share, (group, whole))
        # (a `-k` run's: its tests' time, within the group's, and named by its pattern)
        job = test_all.turn("functional", False, [self.PAGE, self.PAGE], "panel")
        self.assertEqual(job.expect_s, 2 * test_all.PAGE_TEST)
        self.assertEqual(job.what, "test_all -k panel (2 page tests)")
        ground = ("test_ground_at.py", "browser", [])
        self.assertEqual(test_all.turn("functional", False, [ground, self.PAGE], "ground").expect_s,
                         300 + test_all.PAGE_TEST)
        maximum = test_all.EXPECT["functional"]
        self.assertEqual(test_all.turn("functional", False, [self.PAGE] * 50, "t").expect_s,
                         min(50 * test_all.PAGE_TEST, maximum))
        beyond = maximum // test_all.PAGE_TEST + 1
        self.assertEqual(test_all.turn("functional", False, [self.PAGE] * beyond, "t").expect_s, maximum)

    def test_the_tests_without_a_browser_keep_their_turn(self):
        self.assertEqual(test_all.turn("python", True, [self.PLAIN]).share, test_all.SHARED["python"])
        for group in ("python", "functional"):
            self.assertIsInstance(test_all.turn(group, False, [self.PLAIN], "geo"), contextlib.nullcontext, group)

    def test_a_file_that_measures_data_built_here_takes_its_memory(self):
        rows = [self.PLAIN, ("test_junction_paths.py", "-P -E", [])]
        least, more = test_all.SHARED["python"]["gb"], test_all.MEASURES["test_junction_paths.py"][1]
        for built, gb in ((True, more), (False, least), (None, least)):
            with mock.patch("data_reference.unpublished", return_value=built):
                self.assertEqual(test_all.turn("python", True, rows).share, {"gb": gb, "cores": 2}, built)
                self.assertEqual(test_all.turn("python", True, [self.PLAIN]).share, test_all.SHARED["python"])
                self.assertIsNone(test_all.turn("functional", True, [self.PAGE, *rows]).share)
                job = mock.Mock()
                job.room.return_value = {"gb": 20, "cores": 4}
                pair = [(name, "-P -E", []) for name in test_all.INDEPENDENT]
                with mock.patch("sysinfo.available_gb", return_value=20), contextlib.redirect_stdout(io.StringIO()):
                    test_all.worker_count(job, [*pair, *rows], "python", 2)
                job.claim.assert_called_once_with(gb=max(6, gb), cores=2)

    def test_the_full_run_keeps_its_day_kind(self):
        # (#1019: the full functional run runs by day whatever its time; a `-k NAME --browser` run is of that kind too)
        import baseline_store
        self.assertTrue(baseline_store.day_kind(test_all.turn("functional", True).kind))
        self.assertTrue(baseline_store.day_kind(baseline_store.kind_of(["test_all.py", "--browser", "-k", "panel"])))

    def test_inside_a_shared_job_page_tests_are_refused(self):
        sys.path.insert(0, test_all.TOOLS)
        import heavy
        for share, refused in (({"gb": 4, "cores": 2}, True), (None, False)):
            with mock.patch.object(heavy, "held", return_value=True), mock.patch.dict(os.environ, {heavy.HELD: "4242"}), \
                    mock.patch("baseline_store.queued_turns", return_value=[{"pid": 4242, "share": share}]):
                if refused:
                    with self.assertRaises(SystemExit) as e:
                        test_all.turn("functional", False, [self.PAGE], "panel")
                    self.assertIn("page tests need an exclusive turn (#1336): run test_all.py --browser -k panel by itself", str(e.exception))
                    with self.assertRaises(SystemExit) as e:
                        test_all.turn("timings", True, [self.PAGE])
                    self.assertIn("timings need an exclusive turn", str(e.exception))
                else:
                    self.assertIsInstance(test_all.turn("functional", True, [self.PAGE]), contextlib.nullcontext)
                # (the tests without a browser run in the parent's turn, shared or not)
                self.assertIsInstance(test_all.turn("python", True, [self.PLAIN]), contextlib.nullcontext)

    def test_killed_functional_phase_cannot_leave_a_passing_total(self):
        for rc in (0, 86):
            stopped = SimpleNamespace(stdout=["partial output\n"], wait=lambda rc=rc: rc)
            timing = SimpleNamespace(stdout=["2 passed, 0 failed, 0 skipped in 3 s\n"], wait=lambda: 0)
            phases = [contextlib.nullcontext(stopped), contextlib.nullcontext(timing)]
            with mock.patch.object(test_all.subprocess, "Popen", side_effect=phases), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertNotEqual(test_all.full_browser(25), 0)
            self.assertTrue(out.getvalue().splitlines()[-1].startswith("INCOMPLETE: missing functional"))

    def test_the_full_matrix_runs_both_processes_and_combines_their_results(self):
        functional = SimpleNamespace(stdout=["6 passed, 1 failed, 2 skipped in 9 s\n"], wait=lambda: 1)
        timing = SimpleNamespace(stdout=["2 passed, 0 failed, 0 skipped in 3 s\n"], wait=lambda: 0)
        phases = [contextlib.nullcontext(functional), contextlib.nullcontext(timing)]
        with mock.patch.object(test_all.subprocess, "Popen", side_effect=phases) as launch, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(test_all.full_browser(25), 1)
        self.assertIn("8 passed, 1 failed, 2 skipped in 12 s", out.getvalue())
        self.assertEqual([call.args[0][-3:] for call in launch.call_args_list],
                         [["--functional", "--timeout", "25"], ["--timings", "--timeout", "25"]])


def left_to_the_system(source):
    """The lines that launch a browser whose pages would speak the system's language: neither gpu.launch nor in_english."""
    def name(n):
        return n.attr if isinstance(n, ast.Attribute) else n.id if isinstance(n, ast.Name) else None
    calls = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)]
    english = {id(a) for c in calls if name(c.func) == "in_english" for a in c.args}
    return [c.lineno for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr in ("launch", "launch_persistent_context")
            and name(c.func.value) != "gpu" and id(c) not in english]


class Language(unittest.TestCase):
    """A page's texts are the same on a system in any language (tools/gpu.py)."""

    def test_the_check_finds_a_bare_launch(self):
        # (Firefox in the examples: Chromium's launch in this file's text would make it a page test, test_all.kind_of)
        self.assertEqual(left_to_the_system("b = pw.firefox.launch()\nc = getattr(p, engine).launch(headless=True)"), [1, 2])
        self.assertEqual(left_to_the_system("b = gpu.in_english(pw.firefox.launch())\nc = gpu.launch(p)[0]\nd = shot.gpu.launch(p)"), [])
        self.assertNotEqual(test_all.kind_of("test_test_all.py"), "browser")

    def test_every_browser_is_launched_in_english(self):
        bare = {p.name: at for p in sorted(Path(test_all.TOOLS).glob("*.py")) if (at := left_to_the_system(p.read_text(encoding="utf-8")))}
        self.assertEqual(bare, {}, "launch it with gpu.launch(pw), or as gpu.in_english(pw.firefox.launch(...))")


class BrowserFeedback(unittest.TestCase):
    pair = [(name, "browser", []) for name in test_all.PAGE_PAIRS[:2]]

    def test_edit_only_needs_a_filter_or_quick_selection(self):
        for options in ([], ["--browser"], ["-k", "people", "--resume"], ["-k", "people", "--failed"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                test_all.main(["--no-cache", *options])
            self.assertEqual(exc.exception.code, 2)
        with mock.patch.object(test_all.check_runs, "inputs", side_effect=InterruptedError) as inputs, \
                mock.patch.object(test_all.sys, "stdout"), self.assertRaises(InterruptedError):
            test_all.main(["--no-cache", "-k", "test_test_all.py"])
        self.assertTrue(inputs.call_args.kwargs["uncached"])

    def test_only_selected_functional_files_together(self):
        serial = [("test_other.py", "browser", []), ("test_perf.py", "browser", []), ("test_heavy.py", "-I", [])]
        rows = [*serial, *reversed(self.pair)]
        self.assertEqual(list(test_all.lanes(rows, "functional", 2)), [(self.pair, 2), (serial, 1)])
        self.assertEqual(list(test_all.lanes(rows, "functional", 1)), [(rows, 1)])
        for group in ("smoke", "timings", "python"):
            self.assertEqual(list(test_all.lanes(rows, group, 2)), [(rows, 1)])
        self.assertFalse(test_all.TIMINGS.intersection(test_all.PAGE_PAIRS))
        self.assertEqual(len(set(test_all.PAGE_PAIRS)), len(test_all.PAGE_PAIRS))
        self.assertTrue(test_all.TIMINGS.isdisjoint(test_all.PAGE_PAIRS))
        self.assertTrue({"test_skip_wait.py", "test_city_watch.py", "test_city_signals.py"}.isdisjoint(test_all.PAGE_PAIRS))
        for name in test_all.PAGE_PAIRS:
            self.assertTrue((Path(test_all.TOOLS) / name).exists(), name)

    def test_parallel_pages_keep_the_exclusive_turn_and_reserve(self):
        job = mock.Mock(share=None)
        self.assertEqual(test_all.worker_count(None, self.pair, "functional", 2), 1)
        for free, room, cores, share, expected in [(20, 16, 4, None, 2), (19, 16, 4, None, 1),
                                                    (24, 15, 4, None, 1), (32, 24, 3, None, 1),
                                                    (32, 24, 4, {"gb": 16}, 1)]:
            job.room.return_value = {"gb": room, "cores": cores}
            job.share = share
            with mock.patch("sysinfo.available_gb", return_value=free), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(test_all.worker_count(job, self.pair, "functional", 2), expected)
        job.claim.assert_not_called()

    def test_over_budget_is_a_report_not_a_timeout(self):
        tests = {"slow.py": {"seconds": 121.5, "page_budget": 120},
                 "fast.py": {"seconds": 120, "page_budget": 120},
                 "python.py": {"seconds": 200}, "skipped.py": {}}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            test_all.report_slow_pages(tests)
        self.assertEqual(out.getvalue().splitlines()[-1].split(), ["121.5", "s", "slow.py"])
        self.assertEqual(len(out.getvalue().splitlines()), 2)

    def test_profile_stays_out_of_timing_checks(self):
        for group, measured in (("functional", True), ("timings", False)):
            child, journal = mock.Mock(returncode=0), mock.Mock()
            child.communicate.return_value = ('OK\nPAGE_PROFILE {"launch": 0.4}\n' if measured else 'OK\n', None)
            with mock.patch.object(test_all.subprocess, "Popen", return_value=child) as launch, \
                    contextlib.redirect_stdout(io.StringIO()):
                test_all.run([("test_fake.py", "browser", [])], group, 15, journal, profile=True)
            command = launch.call_args.args[0]
            self.assertEqual(any(arg.endswith("page_profile.py") for arg in command), measured)
            self.assertTrue(command[-1].endswith("test_fake.py"))
            self.assertEqual(journal.update.call_args.kwargs.get("page_profile"), {"launch": 0.4} if measured else None)
        self.assertIsNone(test_all.page_profile("PAGE_PROFILE {"))


class Independent(unittest.TestCase):
    def setUp(self):
        self.rows = [(name, "-P -E", []) for name in test_all.INDEPENDENT]

    def test_only_known_python_suites_can_overlap(self):
        rows = [("test_heavy.py", "-I", []), *self.rows, Turns.PAGE, ("test_baseline_store.py", "-I", [])]
        for group in ("python", "functional"):
            self.assertEqual(list(test_all.lanes(rows, group, 1)), [(rows, 1)])
            pair, serial = test_all.lanes(rows, group, 2)
            self.assertEqual(pair, (self.rows, 2))
            self.assertEqual(serial, ([rows[0], *rows[-2:]], 1))
        for group in ("smoke", "timings"):
            self.assertEqual(list(test_all.lanes(rows, group, 2)), [(rows, 1)])

    def test_memory_cores_and_reservation_bound_the_pair(self):
        job = mock.Mock()
        self.assertEqual(test_all.worker_count(None, self.rows, "python", 2), 1)
        for free, room, cores in ((None, 8, 2), (7, 8, 2), (8, 5, 2), (8, 6, 1), (8, 6, 2)):
            job.room.return_value = {"gb": room, "cores": cores}
            with mock.patch("sysinfo.available_gb", return_value=free), contextlib.redirect_stdout(io.StringIO()):
                count = test_all.worker_count(job, self.rows, "python", 2)
            self.assertEqual(count, 2 if (free, room, cores) == (8, 6, 2) else 1)
        job.claim.assert_called_once_with(gb=6, cores=2)

    def test_pair_keeps_both_results_and_the_journal_on_one_thread(self):
        import threading
        rendezvous = threading.Barrier(2, timeout=5)
        first, second = mock.Mock(returncode=1), mock.Mock(returncode=0)

        def collect(timeout):
            rendezvous.wait()
            return "Ran 1 test\nOK\n", None

        first.communicate.side_effect = second.communicate.side_effect = collect
        main = threading.get_ident()
        journal = mock.Mock()
        journal.update.side_effect = lambda *a, **k: self.assertEqual(threading.get_ident(), main)
        with mock.patch.object(test_all.subprocess, "Popen", side_effect=[first, second]), \
                contextlib.redirect_stdout(io.StringIO()):
            failed, skipped, _ = test_all.run(self.rows[:2], "python", 10, journal, jobs=2)
        self.assertEqual((failed, skipped), ([self.rows[0][0]], []))
        self.assertCountEqual([c.args[1] for c in journal.update.call_args_list], ["running", "running", "failed", "passed"])

    def test_timeout_keeps_the_other_file_and_original_output(self):
        slow, fast = mock.Mock(), mock.Mock(returncode=0)
        slow.communicate.side_effect = [subprocess.TimeoutExpired("test", 1), ("at step 3", None)]
        fast.communicate.return_value = ("OK", None)
        journal = mock.Mock()
        with mock.patch.object(test_all.subprocess, "Popen", side_effect=[slow, fast]), \
                mock.patch.object(test_all, "kill_tree") as stop, contextlib.redirect_stdout(io.StringIO()):
            failed, _, _ = test_all.run(self.rows[:2], "python", 1, journal, jobs=2)
        stop.assert_called_once_with(slow)
        self.assertEqual(failed, [self.rows[0][0]])
        result = next(c.kwargs for c in journal.update.call_args_list if c.args[1] == "timeout")
        self.assertIn("at step 3", result["output"])


    def test_interruption_stops_both_children(self):
        children = [mock.Mock(), mock.Mock()]
        for child in children:
            child.poll.return_value = None
            child.communicate.return_value = ("", None)
        journal = mock.Mock()
        with mock.patch.object(test_all.subprocess, "Popen", side_effect=children), \
                mock.patch.object(test_all, "wait", side_effect=KeyboardInterrupt), \
                mock.patch.object(test_all, "kill_tree") as stop:
            with self.assertRaises(KeyboardInterrupt):
                test_all.run(self.rows[:2], "python", 10, journal, jobs=2)
        self.assertEqual(stop.call_args_list, [mock.call(child) for child in children])
        self.assertEqual([c.args[1] for c in journal.update.call_args_list].count("interrupted"), 2)


if __name__ == "__main__":
    unittest.main()
