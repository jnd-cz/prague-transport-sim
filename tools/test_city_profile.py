# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_profile.py's reading of Chromium's profiles (#1284), on small made-up ones; no browser:

    python -I tools/test_city_profile.py

A CPU profile's samples become each node's self time with its stack, a heap profile's nodes their sizes; both are
summed per second by function, by module and by the call under the page's frame callback; --compare sets two side
by side."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_profile as C  # noqa: E402


def frame(fn, url="", line=0):
    return {"functionName": fn, "url": url, "lineNumber": line}


ROOT_F, FRAME = frame("(root)"), frame("frame", "http://x/src/cityDrive.js", 906)
STEP, FOULED = frame("stepOnce", "http://x/src/cityDrive.js", 765), frame("_fouled", "http://x/src/cityTrams.js?v=1", 312)
HYPOT = frame("hypot", "", -1)  # (a builtin: no script, line -1)


class Reading(unittest.TestCase):
    def test_cpu(self):
        # root -> frame -> stepOnce -> _fouled; root -> (garbage collector)
        prof = {"nodes": [{"id": 1, "callFrame": ROOT_F, "children": [2, 5]}, {"id": 2, "callFrame": FRAME, "children": [3]},
                          {"id": 3, "callFrame": STEP, "children": [4]}, {"id": 4, "callFrame": FOULED},
                          {"id": 5, "callFrame": frame("(garbage collector)")}],
                "samples": [4, 4, 3, 5], "timeDeltas": [1000, 1000, 500, 250]}
        f = C.fold(C.cpu_items(prof), 0.5)
        self.assertAlmostEqual(f["total"], 5.5)  # (2.75 ms in 0.5 s)
        self.assertAlmostEqual(f["sites"]["_fouled (cityTrams.js:313)"], 4)
        self.assertAlmostEqual(f["sites"]["stepOnce (cityDrive.js:766)"], 1)
        self.assertAlmostEqual(f["modules"]["cityTrams.js"], 4)
        self.assertAlmostEqual(f["modules"]["(native)"], 0.5)
        self.assertAlmostEqual(f["entries"]["stepOnce (cityDrive.js:766)"], 5)
        self.assertAlmostEqual(f["entries"]["(outside a frame)"], 0.5)
        self.assertEqual(list(f["chains"]["_fouled (cityTrams.js:313)"]), ["stepOnce (cityDrive.js:766) < frame (cityDrive.js:907)"])

    def test_heap(self):
        prof = {"head": {"callFrame": ROOT_F, "selfSize": 0, "children": [
            {"callFrame": FRAME, "selfSize": 0, "children": [
                {"callFrame": STEP, "selfSize": 1e6, "children": [{"callFrame": HYPOT, "selfSize": 3e6, "children": []}]}]}]}}
        f = C.fold(C.heap_items(prof), 2)
        self.assertAlmostEqual(f["total"], 2)
        self.assertAlmostEqual(f["sites"]["hypot ((native):0)"], 1.5)
        self.assertAlmostEqual(f["entries"]["stepOnce (cityDrive.js:766)"], 2)
        self.assertEqual(C.entry_of([ROOT_F, STEP]), "(outside a frame)")

    def test_compare(self):
        def one(mb, fps):
            w = {"secs": 1, "frames": fps, "fps": fps, "p50": 16.7, "p90": 16.7, "p99": 33.3, "max": 50, "pace": 1, "drove": 0, "parts": {"trams": 3.4},
                 "trams": 30}
            t = {"total": mb, "modules": {"cityTrams.js": mb}, "entries": {"stepOnce": mb}, "sites": {"_fouled": mb}, "chains": {}}
            return {"label": "drive", "windows": [w, w], "cpu": t, "heap": t}
        text = C.compare(one(300, 50), one(40, 60))
        self.assertIn("fps 50 → 60", text)
        self.assertIn("MB a second: in all 300.0 → 40.0", text)
        self.assertIn("  300.00 →    40.00  _fouled", text)
        self.assertIn("parts ms a frame: trams 3.4 → 3.4", text)
        # (the text the tool prints for one)
        self.assertIn("trams near 30", C.show(one(300, 50), 5))


if __name__ == "__main__":
    unittest.main()
