# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/tiers.py: the checks a change needs, picked from its files (#727). python -I tools/test_tiers.py"""
import glob
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import tiers  # noqa: E402

BUILD = {"tools/rebuild.py", "tools/build_line.py", "tools/track_styles.py", "tools/ground_mesh.py"}


class QuickPlan(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(tiers, "world_tools", return_value=BUILD | {"tools/street_graph.py"}))

    def test_docs_and_tools_are_exact_and_do_not_launch_a_game(self):
        self.assertEqual(tiers.quick_plan(["README.en.md"])["tests"], ["test_readme.py"])
        docs = tiers.quick_plan(["docs/heavy-jobs.md"])
        self.assertEqual(docs["tests"], ["test_heavy.py", "test_readme.py", "test_tools_index.py"])
        self.assertFalse(docs["smoke"] or docs["full"] or docs["remaining"])
        q = tiers.quick_plan(["tools/deploy.py", "tools/test_deploy.py", "tools/snapshot.py", "tools/sources.py"])
        self.assertFalse(q["smoke"] or q["full"])
        self.assertEqual(q["tests"], sorted(set(q["tests"])))
        self.assertTrue({"test_sources.py", "test_deploy.py", "test_data_release.py", "test_snapshot_fetch.py"}
                        <= set(q["tests"]))
        self.assertEqual(q["remaining"], ["python -I tools/test_all.py"])
        self.assertIn("test_test_all.py", tiers.quick_plan(["tools/test_all.py"])["tests"])

    def test_shared_changes_add_a_full_run_without_replacing_focused_checks(self):
        for p in ["src/boot.js", "src/groundWorker.js", "src/timetablePack.js", "tools/tile_file.py",
                  "src/unclassified.js", "tools/unclassified.py", "unclassified.txt"]:
            q = tiers.quick_plan([p, r"src\mirror.js"])
            self.assertTrue(q["full"] and q["smoke"], p)
            self.assertIn("test_mirror.py", q["tests"])
            self.assertIn("python -I tools/test_all.py --browser", q["remaining"])
            self.assertIn(p, " ".join(q["reasons"]))
        q = tiers.quick_plan(["src/cityLandmarks.js", "src/mirror.js", "src/tileObjects.js"])
        self.assertTrue({"test_landmarks.py", "test_mirror.py", "test_tile_objects.py"} <= set(q["tests"]))
        self.assertIn("--player", " ".join(q["remaining"]))

    def test_the_asset_viewer_is_a_page_of_its_own(self):
        own = ["asset-viewer.html", "src/assetFile.js", "src/assetOurs.js", "src/assetReport.js", "src/assetText.js", "src/assetViewer.js", "src/packageCheck.js", "src/packageText.js"]
        q = tiers.quick_plan(own)
        self.assertEqual((q["tests"], q["full"], q["remaining"]), (["test_asset_viewer.py", "test_check_package.py", "test_pack_code.py"], False, ["python -I tools/test_all.py"]))
        self.assertEqual(tiers.quick_plan(["tools/check_package.py"])["tests"], ["test_check_package.py"])
        # (the game's pages load none of it, so its row leaves their runs out; what it borrows from the game asks for its test)
        self.assertFalse(set(own) & set().union(*tiers.page_modules()))
        borrowed = tiers.modules(["src/assetViewer.js"], under=("src/",))
        for p in ("src/lampModels.js", "src/signalModels.js", "src/supportModels.js", "src/sun.js", "src/daylight.js", "src/nightLight.js", "src/weather.js"):
            self.assertIn(p, borrowed)
            self.assertIn("test_asset_viewer.py", tiers.quick_plan([p])["tests"], p)

    def test_ride_and_signal_changes_keep_each_tier_and_seed(self):
        q = tiers.quick_plan(["src/cityJunctions.js", "src/people.js", "src/cityRun.js", "src/mintPeople.js",
                              "src/passengers/boarding-state.js", "src/input.js", "src/tr37.js"])
        self.assertTrue(q["smoke"])
        self.assertFalse(q["full"])
        for name in ("city_signals", "people", "consist", "run_walkers", "run_passengers", "run_ride", "run_picker",
                     "touch", "gamepad", "traction", "electric", "drives"):
            self.assertIn("test_" + name + ".py", q["tests"])
        self.assertIn("--seeds 1-5 --compare", " ".join(q["remaining"]))
        self.assertIn("tools/frametime.py", " ".join(q["remaining"]))
        self.assertNotIn("-k test_traction", " ".join(q["remaining"]))

    def test_ground_and_world_proof_survives_selection(self):
        # nothing rebuilt yet: the plan must not depend on what the checkout's own manifest moved (#1673: a branch that
        # adds one city file made the lines' static checks leave this plan)
        with mock.patch.object(tiers.ground_rules, "diff", return_value=["ground_mesh.wall_face"]), \
                mock.patch.object(tiers, "rebuilt_files", return_value=set()):
            q = tiers.quick_plan(["tools/ground_mesh.py", "tools/tile_tunnels.py", "tools/street_graph.py",
                                  "tools/switch_numbers_review.py", "src/cityLamps.js"])
        for name in ("ground_mesh", "tile_tunnels", "street_graph", "switch_numbers_review", "city_lamps"):
            self.assertIn("test_" + name + ".py", q["tests"])
        for proof in ("--locality", "--rule walls", "--checks " + tiers.STATIC):
            self.assertIn(proof, " ".join(q["remaining"]))

    def test_strict_diff_never_reports_a_missing_base_as_an_empty_plan(self):
        with mock.patch.object(tiers.subprocess, "run", return_value=mock.Mock(returncode=1, stderr="no base")):
            with self.assertRaisesRegex(ValueError, "no base"):
                tiers.changed("missing", strict=True)
        with mock.patch.object(tiers, "git", side_effect=["old.json\0new file.json\0", "", "nový.txt\0"]):
            self.assertEqual(tiers.changed("base", strict=True), ["new file.json", "nový.txt", "old.json"])


class Rows(unittest.TestCase):
    def test_every_game_file_is_in_a_row(self):
        files = [os.path.relpath(p, ROOT).replace(os.sep, "/") for p in glob.glob(os.path.join(ROOT, "src", "*"))]
        files += ["index.html", "reviews.html", "app.webmanifest"]
        unplaced = tiers.kinds(files, BUILD).get("unplaced", [])
        self.assertEqual(unplaced, [], "a game file in no row of tools/tiers.py KINDS: add it to the row its change needs")

    def test_every_file_a_row_names_is_there(self):
        for k, pats, *_ in tiers.KINDS:
            for p in pats:
                if not any(c in p for c in "*?["):
                    self.assertTrue(os.path.exists(os.path.join(ROOT, p)), f"{k}: {p} is gone (renamed?)")

    def test_the_kinds_of_a_change(self):
        k = lambda *ps: list(tiers.kinds(ps, BUILD))  # noqa: E731
        self.assertEqual(k("AGENTS.md", "docs/knowledge.md"), ["docs"])
        self.assertEqual(k("AGENTS.md", "src/traffic.js"), ["simulation", "city drive"])  # (docs beside code: the code's checks)
        self.assertEqual(k("tools/build_line.py"), ["world"])
        self.assertEqual(k("tools/ground_mesh.py"), ["ground rule"])  # (a ground rule: no line rebuilt, #757)
        for t in ("tools/covers.py", "tools/wall_lines.py", "tools/ties.py", "tools/bed_surface.py"):
            self.assertEqual(k(t), ["ground rule"], t)  # (what a place's build runs, though a rebuild runs it too, #865)
        queue = ("tools/heavy.py", "tools/stepcache.py", "tools/board.py")  # (the queue, the cache, the label: no output)
        self.assertEqual(list(tiers.kinds(queue)), ["tool"])
        self.assertEqual(k("tools/line_heights.py"), ["track heights"])
        self.assertEqual(k("src/main.js"), ["drawing", "simulation"])  # (the loop: both)
        self.assertEqual(k("src/review.js"), ["review"])
        self.assertEqual(k("src/groundFile.js"), ["drawing", "loading"])  # (as a player loads it, #710)
        self.assertEqual(k("src/world.js"), ["drawn geometry", "loading"])
        self.assertEqual(k("tools/bench/redruns.js"), ["simulation"])
        self.assertEqual(k("src/new.js"), ["unplaced"])

    def test_a_bench_goes_by_the_checks_that_load_it(self):
        # (#891: tools/bench/* was simulation, so a static ground check's change asked for seeds 1-5 on every line)
        k = lambda *ps: list(tiers.kinds(ps, BUILD))  # noqa: E731
        self.assertEqual(k("tools/bench/surfaces.js"), ["static check"])
        self.assertEqual(k("tools/bench/street_pits.py"), ["tool"])  # (run by hand, loaded by no check)
        self.assertEqual(k("tools/bench/stuck.js"), ["simulation", "city drive"])  # (through u3.js, redruns.js and city_run.js)
        self.assertEqual(sorted(k("tools/bench/shift.js")), ["simulation", "static check"])
        # (the static checks start their shift with it, and so does tools/autopilot.js, #735)
        c = "\n".join(tiers.commands(tiers.kinds(["tools/bench/surfaces.js", "tools/bench/spacing.js"], BUILD)))
        self.assertIn("--checks spacing,surfaces --compare", c)
        self.assertNotIn("--seeds", c)
        c = "\n".join(tiers.commands(tiers.kinds(["tools/bench/giveway.js"], BUILD)))
        self.assertIn("-k test_giveway", c)  # (a bench's own test)
        self.assertIn("--checks giveway --compare", c)

    def test_bench_checks_follow_the_imports_not_the_comments(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "tools", "bench"))
            files = {
                "tools/headless.py": 'CALLS = {"a": "const { run } = await import(\'/tools/bench/a.js\'); return run();",\n'
                                     '         "b": "const { run } = await import(\'/tools/bench/b.js\'); return run(SEED);"}\n'
                                     'SEEDLESS = {"a"}\n',
                "tools/bench/a.js": "import { x } from './c.js';\n// const { y } = await import('/tools/bench/d.js');\n",
                "tools/bench/b.js": "", "tools/bench/c.js": "", "tools/bench/d.js": "", "tools/bench/e.js": "",
                "tools/run.js": "import { e } from './bench/e.js';\n",
            }
            for p, text in files.items():
                with open(os.path.join(root, p), "w", encoding="utf-8") as f:
                    f.write(text)
            loads, seedless, used = tiers.bench_checks(root)
            self.assertEqual(loads, {"tools/bench/a.js": {"a"}, "tools/bench/c.js": {"a"}, "tools/bench/b.js": {"b"}})
            self.assertEqual(seedless, {"a"})
            self.assertEqual(used, {"tools/bench/e.js": {"tools/run.js"}})

    # The city's routes beside the lines (#1512, gap T1 of docs/one-game.md): each page's matrix by what the page loads
    LINES, CITY = "--lines 9,17,22,23,37 ", "--lines city "

    def asked(self, *paths):
        return [c for c in tiers.commands(tiers.kinds(paths, BUILD)) if "headless.py" in c]

    def test_what_the_citys_page_alone_steps_asks_for_the_citys_compare(self):
        for p in ("src/rideGame.js", "src/cityJunctions.js", "src/tileObjects.js", "src/cityDrive.js", "src/cityTrams.js",
                  "src/cityTraffic.js", "src/cityRuns.js", "src/freeRide.js", "src/rideLists.js", "tools/bench/city_run.js"):
            c, = self.asked(p)
            self.assertIn(self.CITY + "--checks u3,redruns,stops,traffic,lint,giveway --seeds 1-5 --compare", c, p)

    def test_what_both_pages_step_asks_for_both_and_the_line_games_own_for_the_lines(self):
        for p in ("src/traffic.js", "src/tram.js", "src/autopilot.js", "src/game.js", "tools/bench/stops.js", "tools/edge_limits.py"):
            c = [x for x in self.asked(p) if "--seeds 1-5" in x]
            self.assertEqual([self.LINES in x for x in c], [True, False], p)
            self.assertIn(self.CITY, c[1], p)
        for p in ("src/run.js", "src/main.js", "src/streetbot.js", "tools/bench/redruns.js"):
            c, = self.asked(p)
            self.assertIn(self.LINES, c, p)
        for p in ("src/hud.js", "src/cityMenu.js", "src/runEnd.js", "src/cityLamps.js"):  # (shown, not stepped)
            self.assertEqual(self.asked(p), [], p)

    def test_a_check_the_citys_page_lacks_is_not_asked_of_it(self):
        has = tiers.city_checks()[0]
        self.assertIn("lint", has)
        self.assertNotIn("surfaces", has)
        self.assertEqual(self.asked("tools/bench/city_lint.js"), ["python -P -E tools/headless.py --lines city --checks lint --compare"])
        for p, line, city in (("tools/lint.js", tiers.DRAWN, "lint"), ("tools/bench/giveway.js", "giveway", "giveway")):
            self.assertEqual(self.asked(p), [f"python -P -E tools/headless.py {self.LINES}--checks {line} --compare",
                                             f"python -P -E tools/headless.py {self.CITY}--checks {city} --compare"], p)
        c, = self.asked("tools/bench/surfaces.js")
        self.assertIn(self.LINES, c)
        pages = [p for _, pats, *_ in tiers.KINDS for p in pats if re.fullmatch(r"(src|tools)/[\w/]+\.js", p)]
        every = [c for c in self.asked(*pages, "data/truth.json", "tools/bench/spacing.js") if self.CITY in c]
        self.assertGreater(len(every), 3)
        for c in every:
            self.assertLessEqual(set(c.split("--checks ")[1].split()[0].split(",")), set(has), c)

    def test_the_ground_a_page_loads_is_driven_on_each_page(self):
        c = self.asked("src/groundWorker.js")
        self.assertEqual([self.LINES in x for x in c], [True, False])
        self.assertIn("--player", c[0])
        self.assertIn(self.CITY + "--checks u3 --seeds 1", c[1])

    def test_a_rebuild_asks_for_the_pages_whose_files_it_changed(self):
        for moved, lines, city in (({"line17.json"}, True, False), ({"city.lanes.json", "tiles.json"}, False, True),
                                   ({"line17.json", "city.graph.json"}, True, True), (set(), True, True)):
            with mock.patch.object(tiers, "rebuilt_files", return_value=moved):
                every = tiers.commands(tiers.kinds(["data/MANIFEST.json"], BUILD))
            c = [x for x in every if "headless.py" in x]
            self.assertEqual((any("--lines city" not in x for x in c), any(self.CITY in x for x in c)), (lines, city), moved)
            self.assertEqual(any("rebuild.py" in x for x in every), not moved)

    def test_the_pages_are_read_from_their_imports(self):
        line, city = tiers.page_modules()
        self.assertTrue({"src/world.js", "src/run.js"} <= line - city)
        self.assertTrue({"src/rideGame.js", "src/cityDrive.js"} <= city - line)
        self.assertTrue({"src/traffic.js", "src/groundWorker.js"} <= line & city)  # (a worker too)
        self.assertEqual([p for p in line | city if not os.path.exists(os.path.join(ROOT, p))], [])
        for p in (*tiers.CITY_SHOWN, *tiers.CITY_RIDE):
            self.assertTrue(os.path.exists(os.path.join(ROOT, p)), f"{p} is gone (renamed?)")
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "src"))
            for p, text in (("cityDrive.js", "import { a } from './newStep.js';\nimport './hud.js';\n// import './old.js';\n"),
                            ("newStep.js", "new Worker(new URL('./aWorker.js', import.meta.url));\n"), ("hud.js", "import './shownOnly.js';\n"),
                            ("aWorker.js", ""), ("shownOnly.js", ""), ("old.js", "")):
                with open(os.path.join(root, "src", p), "w", encoding="utf-8") as f:
                    f.write(text)
            # (a new import of the ride is a step's until a row says it is only drawn)
            self.assertEqual(tiers.city_steps(root), {"src/cityDrive.js", "src/newStep.js", "src/aWorker.js"})

    def test_the_commands(self):
        c = "\n".join(tiers.commands(tiers.kinds(["src/tram.js"], BUILD)))
        self.assertIn("--checks u3,redruns,stops,traffic,lint,giveway --seeds 1-5 --compare", c)
        self.assertIn("--checks u3 --seeds 1 --player", "\n".join(tiers.commands(tiers.kinds(["src/groundWorker.js"], BUILD))))
        self.assertIn("-k test_traction --browser", c)
        c = "\n".join(tiers.commands(tiers.kinds(["tools/tiers.py", "tools/test_tiers.py"], BUILD)))
        self.assertIn("python -I tools/test_all.py -k test_tiers", c)
        self.assertEqual(c.count("-k test_tiers"), 1)
        # (a page test runs only with --browser; the runner's own test is test_test_all, #891)
        c = tiers.commands(tiers.kinds(["tools/test_overview_page.py", "tools/test_all.py"], BUILD))
        self.assertIn("python -I tools/test_all.py -k test_overview_page --browser", c)
        self.assertIn("python -I tools/test_all.py -k test_test_all", c)
        self.assertNotIn("python -I tools/test_all.py -k test_all", c)
        self.assertEqual(tiers.commands(tiers.kinds(["AGENTS.md"], BUILD)), [])

    def test_a_ground_change_runs_the_locality_set_and_its_rules_places_not_all(self):
        found = tiers.kinds(["tools/ground_mesh.py"], BUILD)
        c = "\n".join(tiers.commands(found, ground=["ground_mesh.wall_face", "ground_mesh.lowered_kerbs"]))
        self.assertIn("ground_place.py --locality", c)
        self.assertIn("ground_place.py --rule walls,kerbs", c)
        self.assertNotIn("--all", c.replace("test_all", ""))
        self.assertNotIn("in no rule", c)
        c = "\n".join(tiers.commands(found, ground=["ground_mesh.build"]))
        self.assertIn("--locality", c)
        self.assertNotIn("--rule", c)
        self.assertIn("# in no rule (ground_mesh.build)", c)

    def test_the_lines_come_from_the_manifest(self):
        self.assertEqual(tiers.lines(os.path.join(ROOT, "no such checkout")), ["9", "17", "22", "23", "37"])
        self.assertTrue(set(tiers.lines()) >= {"9"})

    def test_agents_md_points_to_the_table(self):
        with open(os.path.join(ROOT, "AGENTS.md"), encoding="utf-8") as f:
            self.assertTrue("tools/tiers.py" in f.read(), "AGENTS.md's checks rule points to tools/tiers.py")


if __name__ == "__main__":
    unittest.main()
