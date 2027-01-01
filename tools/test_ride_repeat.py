# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ride_repeat.py (#1676): its comparison on made-up plays, and in Chromium a short ride recorded and played again:
equal as it is, and with one command left out of its tape parted, with the step, the second and what differs there.

    python -P -E tools/test_ride_repeat.py                  # all, with a browser
    python -I tools/test_ride_repeat.py Comparison          # without"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ride_repeat as R  # noqa: E402

NEEDS = ["tiles.json", "city.routes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip"]  # (test_run_end's)
SAME = [[1] * 8, [2] * 8, [3] * 8, [4] * 8]


def play(steps, seconds=(0, 2, 3)):
    return {"steps": steps, "seconds": list(seconds)}


class Comparison(unittest.TestCase):
    def test_parting(self):
        self.assertIsNone(R.parting(play(SAME), play([list(s) for s in SAME])))
        other = [list(s) for s in SAME]
        other[3][6] = 9
        self.assertEqual(R.parting(play(SAME), play(other)), {"step": 3, "second": 2, "parts": ["cars"]})
        other[2][1] = other[2][7] = 9
        self.assertEqual(R.parting(play(SAME), play(other)), {"step": 2, "second": 1, "parts": ["tram", "walkers"]})
        self.assertEqual(R.parting(play(SAME), play(SAME[:2]))["parts"], ["length"])

    def test_differences(self):
        a = {"cars": [["car 1", {"s": 1.0, "v": 2}], ["car 2", {"s": 5, "why": "red"}]], "walkers": [["walker 0", {"x": 1}]]}
        b = {"cars": [["car 1", {"s": 1.0000000000000002, "v": 2}], ["car 2", {"s": 5, "why": None}]], "walkers": []}
        d = R.differences(a, b)
        self.assertEqual(d, [("cars", "car 1", "s", 1.0, 1.0000000000000002), ("cars", "car 2", "why", "red", None), ("walkers", "the list", "", 1, 0)])
        lines = R.told("firefox", {"step": 3, "second": 2, "parts": ["cars"]}, d, most=1)
        self.assertIn("car 1 s: 1.0 -> 1.0000000000000002 (1 last digits)", lines[1])
        self.assertIn("and 2 more", lines[2])
        self.assertEqual(R.told("webkit", None, []), ["webkit: equal"])

    def test_drift(self):
        def state(s=10.0, points=5, car=3.0, walker=None):
            return {"tram": [["our tram", {"s": s}]], "game": [["the game", {"score": points}]], "cars": [["car 1", {"s": car, "d": 0}]],
                    "walkers": [["walker 0", walker or {"none": True}]]}
        a = {"300": state(), "600": state()}
        self.assertEqual(R.drift(a, {"300": state(car=3.0000001), "600": state(s=10.001)}, [0, 60, 300, 600])[0], None)
        seen, end = R.drift(a, {"300": state(), "600": state(car=4.5, walker={"x": 1, "y": 2})}, [0, 60, 300, 600])
        self.assertEqual((seen, end["cars"], end["walkers"], end["of"]), (3, 1, 1, {"cars": 1, "walkers": 1}))
        self.assertEqual(R.drift(a, {"300": state(s=10.5), "600": state()}, [0, 60, 300, 600])[0], 2)

    def test_firsts(self):
        other = [list(s) for s in SAME]
        other[2][7] = other[3][7] = other[3][1] = 9
        f = R.firsts(play(SAME), play(other))
        self.assertEqual((f["walkers"], f["tram"], f["cars"]), (1, 2, None))

    def test_ulps(self):
        self.assertEqual(R.ulps(1.0, 1.0), 0)
        self.assertIsNone(R.ulps(1.0, None))
        self.assertIsNone(R.ulps(-1.0, 1.0))

    def test_maths(self):
        a = [[5, 1, 1], [6, 2, 2], [7, 3, 3]]
        self.assertIsNone(R.maths_parting(a, a))
        self.assertEqual(R.maths_parting(a, [a[0], [6, 2, 9], a[2]]), (1, "result"))
        self.assertEqual(R.maths_parting(a, [a[0], [6, 9, 9], a[2]]), (1, "inputs"))
        u, v = [["sin", [1.5], 0.1, "src/a.js:1:2"], ["cos", [1], 0.5, "src/a.js:3:4"]], [["cos", [1], 0.5, "x"], ["sin", [1.5], 0.2, "x"]]
        self.assertEqual(R.other_results(u, v), [("sin", "src/a.js:1:2", [1.5], 0.1, 0.2)])
        self.assertEqual(R.places({"hypot src/a.js:1:2": 9, "sin src/a.js:1:9": 1, "hypot src/b.js:1:2": 1}), {"hypot": 2, "sin": 1})


@unittest.skipUnless(all(os.path.exists(os.path.join(R.ROOT, "data", f)) for f in NEEDS), "needs the city's built data")
class Page(unittest.TestCase):  # (a browser, R.Pages' sync_playwright: tools/test_all.py goes by the name)
    def test_recorded_and_played(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            P = R.Pages(pw)
            try:
                # (the city_replay test's ride to its first seconds of driving: the wait skipped, the bell, the doors, the lever)
                ride = R.record(P, end=4300)
                self.assertGreater(len(ride["steps"]), 4300)
                self.assertEqual(ride["at"][-1], len(ride["steps"]) - 1)
                again = P.call("chromium", "play", ride)
                self.assertIsNone(R.parting(ride, again))
                self.assertEqual((again["final"], again["sum"], again["parted"]), (ride["final"], ride["sum"], None))
                # the lever's press left out: our tram parts at the step after it, by name
                i = next(k for k, e in enumerate(ride["tape"]) if e.get("c") == "press" and e["a"][0].get("act") == "drive")
                less = P.call("chromium", "play", ride, {"without": i})
                p = R.parting(ride, less)
                self.assertEqual(p["step"], less["parted"]["step"])
                self.assertEqual(p["parts"], less["parted"]["parts"])
                self.assertGreater(p["step"], ride["tape"][i]["k"])
                self.assertIn("tram", p["parts"])
                # the page a person opens plays it by itself and ends with the same answer as text
                page = P.browser("chromium").new_page()
                page.route(lambda url: "?" not in url and url.endswith("/test.json"), lambda r: r.fulfill(json=ride))
                page.goto(f"{P.base}/tools/bench/ride_repeat.html?ride=/reports/ride_repeat/test.json")
                page.wait_for_function("() => document.querySelector('#rideRepeat textarea')?.value", timeout=120000)
                said = page.evaluate("() => document.querySelector('#rideRepeat textarea').value")
                page.close()
                self.assertIn(f"answer: equal, {len(ride['steps']) - 1} steps", said)
                self.assertIn("maths: as the recording's browser", said)
            finally:
                P.close()
            self.assertEqual(P.errors, [])


if __name__ == "__main__":
    unittest.main()
