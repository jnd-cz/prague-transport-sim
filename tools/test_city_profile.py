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
STEP, FOULED = frame("tick", "http://x/src/cityStep.js", 765), frame("_fouled", "http://x/src/cityTrams.js?v=1", 312)
HYPOT = frame("hypot", "", -1)  # (a builtin: no script, line -1)


class Reading(unittest.TestCase):
    def test_cpu(self):
        # root -> frame -> tick -> _fouled; root -> (garbage collector)
        prof = {"nodes": [{"id": 1, "callFrame": ROOT_F, "children": [2, 5]}, {"id": 2, "callFrame": FRAME, "children": [3]},
                          {"id": 3, "callFrame": STEP, "children": [4]}, {"id": 4, "callFrame": FOULED},
                          {"id": 5, "callFrame": frame("(garbage collector)")}],
                "samples": [4, 4, 3, 5], "timeDeltas": [1000, 1000, 500, 250]}
        f = C.fold(C.cpu_items(prof), 0.5)
        self.assertAlmostEqual(f["total"], 5.5)  # (2.75 ms in 0.5 s)
        self.assertAlmostEqual(f["sites"]["_fouled (cityTrams.js:313)"], 4)
        self.assertAlmostEqual(f["sites"]["tick (cityStep.js:766)"], 1)
        self.assertAlmostEqual(f["modules"]["cityTrams.js"], 4)
        self.assertAlmostEqual(f["modules"]["(native)"], 0.5)
        self.assertAlmostEqual(f["entries"]["tick (cityStep.js:766)"], 5)
        self.assertAlmostEqual(f["entries"]["(outside a frame)"], 0.5)
        self.assertEqual(list(f["chains"]["_fouled (cityTrams.js:313)"]), ["tick (cityStep.js:766) < frame (cityDrive.js:907)"])

    def test_heap(self):
        prof = {"head": {"callFrame": ROOT_F, "selfSize": 0, "children": [
            {"callFrame": FRAME, "selfSize": 0, "children": [
                {"callFrame": STEP, "selfSize": 1e6, "children": [{"callFrame": HYPOT, "selfSize": 3e6, "children": []}]}]}]}}
        f = C.fold(C.heap_items(prof), 2)
        self.assertAlmostEqual(f["total"], 2)
        self.assertAlmostEqual(f["sites"]["hypot ((native):0)"], 1.5)
        self.assertAlmostEqual(f["entries"]["tick (cityStep.js:766)"], 2)
        self.assertEqual(C.entry_of([ROOT_F, STEP]), "(outside a frame)")

    def test_layers(self):
        def at(*calls):
            return [ROOT_F, FRAME, *(frame(fn, f"http://x/src/{f}" if f else "") for fn, f in calls)]
        for want, stack in {
            "timetable's trams: step": at(("tick", "cityStep.js"), ("step", "cityTrams.js"), ("inWay", "traffic.js")),
            "walkers: step": at(("tick", "cityStep.js"), ("step", "cityTraffic.js"), ("_updateWalkers", "traffic.js")),
            "cars: step": at(("tick", "cityStep.js"), ("step", "cityTraffic.js"), ("update", "traffic.js")),
            "our tram: step": at(("tick", "cityStep.js"), ("update", "rideGame.js")),
            "junctions: step": at(("tick", "cityStep.js"), ("_junctions", "cityStep.js"), ("step", "cityJunctions.js")),
            "walkers, passengers: drawn": at(("sync", "people.js"), ("Matrix4", "three.module.js")),
            "three.js: the draws": at(("underSky", "cityDrive.js"), ("WebGLRenderer.render", "three.module.js"), ("sort", "")),
            "desk, chips, minimap": at(("update", "hud.js"), ("section", "hud.js"), ("at", "freeRide.js")),
            "the frame's rest": at(("poseDriver", "cityDrive.js")),
        }.items():
            self.assertEqual(C.layer_of(stack), want)
        # (what the step said, done by the page; a root before the step had a file of its own)
        self.assertEqual(C.layer_of(at(("hear", "cityDrive.js"), ("emit", "audio.js"))), "our tram: step")
        self.assertEqual(C.layer_of(at(("hear", "cityDrive.js"), ("look", "cityDrive.js"), ("lookHeads", "cityDrive.js"))), "junctions: step")
        self.assertEqual(C.layer_of(at(("stepOnce", "cityDrive.js"), ("update", "rideGame.js"))), "our tram: step")
        # (a tile's load goes on in a promise, outside the frame's callback)
        self.assertEqual(C.layer_of([ROOT_F, frame("_load", "http://x/src/tileObjects.js")]), "tiles")
        self.assertEqual(C.layer_of([ROOT_F, frame("json", "")]), "outside a frame")
        # 6 MB of the trams' step in 2 s at 30 frames a second, the clock at its pace: 120 steps
        t = C.by_layer([(at(("tick", "cityStep.js"), ("step", "cityTrams.js")), 6), (at(("sync", "people.js")), 3)],
                       {"secs": 2, "frames": 60, "pace": 1})
        self.assertEqual(t["timetable's trams: step"], {"mb_s": 3, "kb_frame": 100, "kb_step": 50})
        self.assertEqual(t["walkers, passengers: drawn"], {"mb_s": 1.5, "kb_frame": 50})
        native = frame("push", "")
        s = C.layer_sites([(at(("sync", "people.js")), 3), ([*at(("sync", "people.js")), native], 1)], {"secs": 2})
        self.assertEqual(list(s["walkers, passengers: drawn"].values()), [1.5, 0.5])
        self.assertIn("push", list(s["walkers, passengers: drawn"])[1])
        self.assertIn("sync", list(s["walkers, passengers: drawn"])[1])

    def test_pauses(self):
        def gc(kind, ms, tid=1, ph="X"):
            return {"name": kind, "ph": ph, "pid": 7, "tid": tid, "dur": ms * 1000}
        p = C.pauses([gc("MinorGC", 1), gc("MinorGC", 3), gc("MinorGC", 2), gc("MajorGC", 8), gc("MinorGC", 4, tid=2), gc("MajorGC", 9, ph="I"),
                      {"name": "FunctionCall", "ph": "X", "dur": 5000}], 10)
        self.assertEqual(p["young"], {"n": 3, "ms": 6, "ms_s": 0.6, "p50": 2, "max": 3, "over5": 0})  # (another thread's left out)
        self.assertEqual(p["full"], {"n": 1, "ms": 8, "ms_s": 0.8, "p50": 8, "max": 8, "over5": 1})
        self.assertEqual(C.pauses([], 10)["full"]["n"], 0)

    def test_compare(self):
        def one(mb, fps):
            w = {"secs": 1, "frames": fps, "fps": fps, "p50": 16.7, "p90": 16.7, "p99": 33.3, "max": 50, "pace": 1, "drove": 0, "parts": {"trams": 3.4},
                 "trams": 30}
            t = {"total": mb, "modules": {"cityTrams.js": mb}, "entries": {"tick": mb}, "sites": {"_fouled": mb}, "chains": {}}
            layers = {"cars: step": {"mb_s": mb, "kb_frame": 10 * mb, "kb_step": mb / 6}, "tiles": {"mb_s": 1, "kb_frame": 2}}
            stops = {"n": fps, "ms_s": 1.5, "max": 3, "p50": 1, "ms": 9, "over5": 0}
            return {"label": "drive", "windows": [w, w], "cpu": t, "heap": t, "layers": layers, "pauses": {"young": stops, "full": stops, "window": w}}
        text = C.compare(one(300, 50), one(40, 60))
        self.assertIn("fps 50 → 60", text)
        self.assertIn("MB a second: in all 300.0 → 40.0", text)
        self.assertIn("  300.00 →    40.00  _fouled", text)
        self.assertIn("parts ms a frame: trams 3.4 → 3.4", text)
        self.assertIn(" 300.00 →   40.00   3000.0 →   400.0     50.0 →     6.7  cars: step", text)
        self.assertIn("young: 50 → 60, 1.5 → 1.5", text)
        # (the text the tool prints for one)
        self.assertIn("trams near 30", C.show(one(300, 50), 5))


if __name__ == "__main__":
    unittest.main()
