# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where two drives part (#1442, tools/first_difference.py, tools/bench/driveSteps.js).

    python -P -E tools/test_first_difference.py            # all: the page part a few minutes
    python -P -E tools/test_first_difference.py Records    # the comparison on made-up records, no browser
Line 22's page to 400 m: this version against itself has no difference, and the watched drive ends in the state the drive
without the watcher ends in (tools/test_repeat.py's digest); with one random number more drawn on B at a step, the tool
names that step and that draw. (The pages are opened by first_difference.drive and test_repeat.drive, with sync_playwright.)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import first_difference as fd  # noqa: E402
from test_repeat import DIGEST  # noqa: E402

LINE, SEED, TO, POKE = "22", 1, 400, 600
KINDS = ["draws", "walkers", "cars", "trams", "signals", "passengers", "pilot", "tram"]


def rows(**more):
    """One step's rows, with `more` in the place of a kind's."""
    return {"draws": [["draws", 10, 3]], "walkers": [[0, 1.0, 2.0, 5.0, 1.2, 1, "7@0/a", None, None, False], [4, 9.0, 9.0, 1.0, 1.1, -1, "8@0/a", None, None, False]],
            "cars": [[31, 50.0, 60.0, 12.0, 8.0, 5, None, None, False]], "trams": [], "signals": [], "passengers": [["passengers", 1, 4, 0, 20, "closed"]],
            "pilot": [["pilot", "stop", 900.0, 8.0, 0.4, False]], "tram": [["our tram", 700.0, 9.0, 0]], "drawn": [], **more}


def side(steps, windows=None, **more):
    """A drive's record: {kind: its numbers}, every other kind the same all along."""
    n = len(next(iter(steps.values())))
    return {"kinds": KINDS, "clock0": 8 * 3600, "steps": [steps.get(k, [0] * n) for k in KINDS], "trace": [[0, 700.0, 9.0, 0, "stop", 900.0, 8.0, 0.4]],
            "stops": [], "windows": windows or {}, "samples": [], **more}


ENDS = """async ([seed, metres]) => {
  const { run } = await import('/tools/bench/u3.js'), { driveSteps } = await import('/tools/bench/driveSteps.js');
  await run(seed, { also: [ALSO], stopAt: metres });
  return (""" + DIGEST + """)(window.game, window.traffic, window.game.clock - window._u3.t0);
}"""
OPTS = {"line": "9", "check": "drive", "seed": 3, "params": "", "names": ["main", "branch"]}


class Records(unittest.TestCase):
    def test_the_first_step_of_each_kind(self):
        a, b = side({"walkers": [1, 2, 3, 4], "cars": [5, 5, 5, 5]}), side({"walkers": [1, 2, 9, 9], "cars": [5, 5, 5, 6]})
        self.assertEqual(fd.first_steps(a, b), {"walkers": 2, "cars": 3})
        self.assertEqual(fd.first_steps(a, a), {})

    def test_a_drive_that_ends_before_the_other(self):
        self.assertEqual(fd.first_steps(side({"tram": [1, 2, 3]}), side({"tram": [1, 2]}))["tram"], 2)

    def test_the_chain_goes_by_step_then_as_a_step_goes(self):
        self.assertEqual([k for k, _ in fd.chain({"trams": 4, "cars": 4, "tram": 9, "walkers": 2, "pilot": 9})], ["walkers", "cars", "trams", "pilot", "tram"])

    def test_what_differs(self):
        a = rows()["walkers"]
        b = [[0, 1.0, 2.0, 5.0, 1.2, 1, "7@3/b", None, None, False], [5, 0.0, 0.0, 0.0, 1.0, 1, "9@0/a", None, None, False]]
        got = fd.unlike("walkers", a, b)
        self.assertEqual(got[0], (0, "way", "7@0/a", "7@3/b"))
        self.assertEqual([(q[0], q[1], q[2] is None, q[3] is None) for q in got[1:]], [(4, None, False, True), (5, None, True, False)])
        self.assertEqual(fd.unlike("walkers", a, a), [])
        said = fd.say("walkers", got)
        self.assertIn("walker 0: way 7@0/a → 7@3/b", said)
        self.assertIn("walker 4 only in A", said)
        self.assertIn("walker 5 only in B", said)

    def test_a_tolerance_holds_for_places_and_leaves_the_words_out(self):
        a = [[31, 50.0, 60.0, 12.0, 8.0, 5, None, None, False]]
        near = [[31, 50.004, 60.0, 12.0, 8.0, 6, "light", None, False]]
        far = [[31, 50.2, 60.0, 12.0, 8.0, 5, None, None, False]]
        self.assertEqual(fd.unlike("cars", a, near, 0.05), [])
        self.assertEqual(fd.unlike("cars", a, far, 0.05), [(31, "x", 50.0, 50.2)])
        sa = {"samples": [[0, rows()], [30, rows()]]}
        sb = {"samples": [[0, rows(cars=near)], [30, rows(cars=far)]]}
        self.assertEqual(fd.first_samples(sa, sb, 0.05), {"cars": 30})

    def test_the_first_draw_that_differs(self):
        a = [["traffic", 0.5, "walkers"], ["traffic", 0.25, "cars"]]
        self.assertIsNone(fd.first_draw(a, a))
        self.assertEqual(fd.first_draw(a, [a[0], ["traffic", 0.25, "spawn"]]), (1, a[1], ["traffic", 0.25, "spawn"]))
        self.assertEqual(fd.first_draw(a, a[:1]), (1, a[1], None))

    def test_the_windows_are_kept_once(self):
        self.assertEqual(fd.windows_for({"cars": 5, "trams": 5, "tram": 100}), [[4, 6], [99, 101], [305, 305], [1805, 1805]])
        self.assertEqual(fd.windows_for({}), [])

    def test_stops_short_on_one_side_only(self):
        a = [{"stop": "X", "s": 100, "err": 0.8, "behind": None}, {"stop": "Y", "s": 200, "err": 4.0, "behind": None}, {"stop": "Z", "s": 300, "err": 0.7, "behind": None}]
        b = [{"stop": "X", "s": 100, "err": 5.2, "behind": None}, {"stop": "Y", "s": 200, "err": 4.1, "behind": None}, {"stop": "Z", "s": 300, "err": 9.0, "behind": "tram"}]
        self.assertEqual(fd.stop_errors(a, b), [("X", 100, 0.8, 5.2)])

    def test_the_way_into_a_stop(self):
        trace = [[k, 800 + k, max(0.1, (100 - k) / 10), -2, "signal", 895.6, 5.0, 0.5] for k in range(0, 96, 3)] + [[96, 895.0, 0.0, -5, "signal", 895.6, 0.0, 0.0]]
        got = fd.approach(trace, 900, 5.0)
        self.assertEqual({m: r[1] for m, r in got.items()}, {150: 800, 100: 800, 60: 842, 40: 860, 20: 881, 10: 890, None: 895.0})
        self.assertEqual(fd.aims(got[None], 900), "0.0 km/h, pedal -5, for signal, 4.4 m before the stop point")
        self.assertEqual(fd.aims([0, 800.0, 10.0, 0, "stop", 900.0, 8.0, 0.4], 900), "36.0 km/h, pedal 0, for stop")

    def test_the_report(self):
        wa = {"2": rows(drawn=[["traffic", 0.5, "_updateWalkers < update"]]), "302": rows(), "3": rows()}
        wb = {"2": rows(walkers=[[0, 1.0, 2.0, 5.0, 1.2, 1, "7@3/b", None, None, False], rows()["walkers"][1]], drawn=[["traffic", 0.5, "_updateWalkers < update"]]),
              "302": rows(cars=[[31, 55.0, 60.0, 12.0, 8.0, 5, None, None, False]]), "3": rows(cars=[[31, 50.0, 60.0, 12.0, 7.0, 5, "walker", "walker 0", False]])}
        a, b = side({"walkers": [1, 2, 3, 4], "cars": [5, 5, 5, 5]}, wa), side({"walkers": [1, 2, 9, 9], "cars": [5, 5, 5, 6]}, wb)
        text = fd.report(OPTS, a, b, fd.first_steps(a, b), {"stops": ((True, "clean · 20 stops"), (False, "1 stops more than 3 m short · 20 stops"), {"short": 0, "late": 4}, {"short": 1, "late": 4})})
        self.assertIn("(step 2), our tram at s 700", text)
        self.assertIn("the walkers: walker 0: way 7@0/a → 7@3/b", text)
        self.assertIn("the random draws of the step are the same on both sides (1)", text)
        self.assertIn("car 31: speed 8 → 7, why – → walker, waits for – → walker 0", text)
        self.assertIn("1 of 3 after 10 s", text)
        self.assertIn("| stops | pass | FAIL: 1 stops more than 3 m short | short 0 → 1 |", text)
        self.assertIn("The same to the end: the autopilot, our tram", text)
        self.assertIn("replay=drive&seed=3", text)
        self.assertIn("No difference", fd.report(OPTS, a, a, {}, {}))

    def test_a_tolerance_does_not_call_the_same_what_it_leaves_out(self):
        """On different data only places and speeds are compared: the report may not say that the autopilot stayed the same."""
        def drive(x, why):
            now = rows(cars=[[31, x, 60.0, 12.0, 8.0, 5, None, None, False]], pilot=[["pilot", why, 900.0, 8.0, 0.4, False]])
            return side({"cars": [0]}, {"0": now, "300": now}, samples=[[0, now]])
        a, b = drive(50.0, "stop"), drive(50.2, "signal")
        text = fd.report(OPTS, a, b, fd.first_samples(a, b, 0.05), {}, 0.05)
        self.assertIn("The same to the end: our tram, the walkers, the other trams.", text)
        self.assertIn("Not compared where the data differ: the autopilot, the passengers, the signals' states, the random draws.", text)

    def test_fields_as_the_watcher_writes_them(self):
        for kind in KINDS:
            for r in rows()[kind]:
                self.assertEqual(len(r) - 1, len(fd.FIELDS[kind]), kind)
        self.assertEqual(sorted(fd.ORDER), sorted(KINDS))


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        roots, o = [fd.ROOT, fd.ROOT], {**OPTS, "line": LINE, "seed": SEED, "names": ["this", "this"]}
        cls.same, cls.rec = fd.compare(roots, o, to=TO, timeout=900)
        cls.poked, cls.prec = fd.compare(roots, o, to=TO, poke=POKE, timeout=900)

    def test_one_version_has_no_difference(self):
        self.assertEqual(self.rec["firsts"], {})
        self.assertIn("No difference", self.same)
        self.assertGreater(self.rec["sides"][0]["steps"], POKE)

    def test_one_draw_more_is_found(self):
        self.assertEqual(self.prec["firsts"]["draws"], POKE)
        self.assertEqual(min(self.prec["firsts"].values()), POKE)
        self.assertIn(f"(step {POKE})", self.poked)
        self.assertIn("the random draws: draw 1 of the step is", self.poked)

    def test_the_rows_are_as_the_tool_names_them(self):
        w = self.prec["sides"][0]["windows"][str(POKE)]
        for kind in KINDS:
            for r in w[kind]:
                self.assertEqual(len(r) - 1, len(fd.FIELDS[kind]), kind)
        self.assertTrue(w["cars"] and w["walkers"])

    def test_it_only_reads(self):
        """The drive with the watcher ends in the state the drive without it ends in."""
        from test_repeat import drive
        ends = [drive(LINE, SEED, TO, ENDS.replace("ALSO", also))[0] for also in ("driveSteps({ windows: [[0, 900]], every: 30 })", "")]
        self.assertEqual(*ends)
        self.assertGreater(ends[0]["s"], TO - 5)


if __name__ == "__main__":
    unittest.main()
