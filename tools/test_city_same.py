# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_same.py (#1495): its comparison on made-up results, and this checkout's page against itself, once as it is
and once with our tram a billionth of a m/s faster from one step on, which it has to name.

    python -P -E tools/test_city_same.py            # all, with a browser
    python -I tools/test_city_same.py Results       # without"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_same as S  # noqa: E402


def drive(*steps, cars=(5, 6)):
    return {"step": list(steps), "drawn": [{"trams": 1, "cars": c} for c in cars], "riders": 0}


class Results(unittest.TestCase):
    def test_first(self):
        self.assertIsNone(S.first([1, 2], [1, 2]))
        self.assertEqual(S.first([1, 2, 3], [1, 4, 3]), 1)
        self.assertEqual(S.first([1, 2], [1, 2, 3]), 2)  # (one stopped early)

    def test_same_and_not(self):
        lines, same = S.compare({"line 1 seed 1": drive(1, 2, 3)}, {"line 1 seed 1": drive(1, 2, 3)})
        self.assertTrue(same, lines)
        lines, same = S.compare({"line 1 seed 1": drive(1, 2, 3)}, {"line 1 seed 1": drive(1, 2, 4)})
        self.assertFalse(same)
        self.assertIn("DIFFERS  line 1 seed 1 state: from step 2 on, of 3 and 3", lines)
        lines, same = S.compare({"line 1 seed 1": drive(1)}, {"line 1 seed 1": drive(1, cars=(5, 7))})
        self.assertFalse(same)
        self.assertIn("DIFFERS  line 1 seed 1 drawn, cars: from picture 1 on, of 2 and 2", lines)

    def test_nothing_is_not_the_same(self):
        self.assertFalse(S.compare({"cab": []}, {"cab": []})[1])
        self.assertFalse(S.compare({"cab": [1]}, {})[1])

    def test_tiles(self):
        t = {"tiles": [["1_1", 5]], "corners": 3, "bytes": 9, "kept": None}
        lines, same = S.compare({"tiles": t}, {"tiles": {**t, "kept": 100}})
        self.assertTrue(same)
        self.assertIn("none told → 100", lines[1])

    def test_random_as_served(self):
        with open(os.path.join(S.ROOT, "src", "random.js"), encoding="utf-8") as f:
            self.assertIn("cityDraws", S.counted(f.read()))


class Page(unittest.TestCase):  # (a browser, city_same.measure's sync_playwright: tools/test_all.py goes by the name)
    def test_against_itself(self):
        a, b, c = (S.measure(S.ROOT, seeds=(1,), steps=240, tiles=6, nudge=n, parts=p) for n, p in ((None, S.PARTS), (None, S.PARTS), (90, ("drive",))))
        lines, same = S.compare(a, b)
        self.assertTrue(same, "\n".join(lines))
        k = "line 17 seed 1"
        self.assertEqual(S.first(a[k]["step"], c[k]["step"]), 90)


if __name__ == "__main__":
    unittest.main()
