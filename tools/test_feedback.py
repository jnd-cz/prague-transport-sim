# SPDX-License-Identifier: AGPL-3.0-or-later
"""Player feedback (#350): python -I tools/test_feedback.py

tools/feedback.py (the note's checks, saving with its screenshot, the listing), tools/serve.py's POST
/feedback.php, and the host's PHP scripts run under `php -S` on a free port: tools/feedback.php (it only takes
notes in, within its caps) and tools/review.php (read and merge). Without PHP on PATH the PHP part skips and
says so; CI's Ubuntu runners have it.
"""
import base64
import contextlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback  # noqa: E402
import serve  # noqa: E402

TOOLS = os.path.dirname(os.path.abspath(__file__))
JPEG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0 a jpeg").decode()


def post(url, body, headers=None):
    """(status, parsed answer or None)"""
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except ValueError:
            return e.code, None


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


FB = {"X-Feedback": "1"}


class NoteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_invalid(self):
        self.assertIsNone(feedback.invalid({"note": "ok"}))
        self.assertIsNone(feedback.invalid({"note": "ok", "shot": None}))
        self.assertIsNone(feedback.invalid({"note": "ok", "shot": JPEG}))
        self.assertEqual(feedback.invalid([1]), "json")
        self.assertEqual(feedback.invalid({}), "note")
        self.assertEqual(feedback.invalid({"note": "x" * (feedback.MAX_NOTE + 1)}), "note")
        self.assertEqual(feedback.invalid({"note": "ok", "shot": "data:text/html,<b>"}), "shot")

    def test_save_splits_the_screenshot_and_lists(self):
        d = os.path.join(self.tmp, "alpha")
        a = {"id": "fb-20261111-100000-0000000a", "kind": "driving", "note": "brzdí  pozdě", "line": "17", "shot": JPEG,
             "tram": {"s": 120.5}, "machine": {"gpu": "Intel Arc A770"}}
        b = {"id": "fb-20261111-110000-0000000b", "kind": "driving", "note": "later", "line": "9", "errors": [{"msg": "x"}]}
        self.assertTrue(feedback.save(d, a) and feedback.save(d, b))
        self.assertIsNone(feedback.save(d, {"id": "../evil", "note": ""}))
        with open(os.path.join(d, a["id"] + ".jpg"), "rb") as fh:
            self.assertEqual(fh.read()[:2], b"\xff\xd8")
        with open(os.path.join(d, a["id"] + ".json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["shot"], a["id"] + ".jpg")
        self.assertEqual([n["id"] for _, n in feedback.notes(self.tmp)], [b["id"], a["id"]])
        # (#911: a .done of before is a seen note, still listed; a dismissed one only with --all)
        open(os.path.join(d, b["id"] + ".done"), "w").close()
        self.assertEqual(len(feedback.notes(self.tmp)), 2)
        feedback.mark(a["id"], "dismissed", why="not ours", dest=self.tmp, by="t")
        self.assertEqual([n["id"] for _, n in feedback.notes(self.tmp)], [b["id"]])
        self.assertEqual(len(feedback.notes(self.tmp, everything=True)), 2)
        out = io.StringIO()
        with mock.patch.object(feedback, "DEST", self.tmp), contextlib.redirect_stdout(out):
            feedback.main(["--all"])
        self.assertIn("driving (2)", out.getvalue())
        self.assertIn("Intel Arc A770", out.getvalue())
        self.assertIn("brzdí pozdě", out.getvalue())
        self.assertIn("dismissed (not ours)", out.getvalue())
        self.assertIn(f"{b['id']} [alpha] ? line 9, ?, 1 errors seen", out.getvalue())
        self.assertRegex(feedback.new_id(), feedback.ID)

    def test_webgpu_lines(self):
        ff, cr = "Mozilla/5.0 (X11; Linux) Gecko/20100101 Firefox/159.0", "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/156.0.0.0 Safari/537.36"
        yes = {"state": "yes", "level": "core", "vendor": "intel", "architecture": "xe-hpg", "software": False, "features": ["timestamp-query"]}
        note = lambda gpu, ua, w: ("alpha", {"kind": "perf", "ua": ua, "machine": {"gpu": gpu, **({"webgpu": w} if w else {})}})  # noqa: E731
        # (newest first: a machine's latest answer counts, one still asked for only where no older note has it)
        got = [note("Arc", cr, {"state": "asked"}), note("Arc", cr, yes), note("Arc", cr, {"state": "failed", "why": "lost"}),
               note("Arc", ff, {"state": "none", "secure": True}), note("UHD", ff, {"state": "none", "secure": False}),
               note("Mali", cr, {**yes, "level": "compatibility", "vendor": "arm", "architecture": "", "features": []}),
               note("Old", cr, {"state": "no adapter", "ms": 12}), note("Box", cr, {**yes, "vendor": "google", "architecture": "swiftshader", "software": True}),
               note("New", cr, {"state": "later"}), note("Before", cr, None), ("alpha", {"kind": "driving"})]
        rows = feedback.webgpu_lines(got)
        self.assertEqual(rows[0], "WebGPU, by machine and browser (7): yes 2, software 1, no adapter 1, none 1, not on this address 1, asked 1")
        self.assertEqual([re.sub(r" +", " ", r).strip() for r in rows[1:]], [
            "Arc Chrome yes: intel xe-hpg, timestamp-query", "Mali Chrome yes: arm, the level for older chips",
            "Box Chrome software: google swiftshader, timestamp-query", "Old Chrome no adapter", "Arc Firefox none",
            "UHD Firefox not on this address", "New Chrome asked"])
        self.assertEqual(feedback.webgpu_lines([note("Before", cr, None)]), [])

    def test_perf_table(self):
        run = lambda fps, o20, o33, g=None: {"frames": 100, "fps": fps, "over": {"20": o20, "33": o33}, "gpuMs": g}  # noqa: E731
        arc, ff, cr = {"gpu": "Intel Arc A770"}, "Mozilla/5.0 (Windows NT 10.0) Gecko/20100101 Firefox/159.0", \
            "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/156.0.0.0 Safari/537.36"
        ref = lambda *a: {**run(*a), "reference": True, "line": "17"}  # noqa: E731
        v = lambda tag: {"tag": tag, "commit": "0" * 40}  # noqa: E731
        # (newest first, as notes() gives them)
        got = [("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-2"), "perftest": ref(32, 84.4, 2.8, 26)}),
               ("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-2"), "perftest": ref(36, 66, 0.4)}),
               ("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-1"), "perftest": ref(34.4, 73.8, 0.6)}),
               ("alpha", {"kind": "perftest", "machine": arc, "ua": cr, "version": v("alpha-2"), "perftest": ref(58, 1, 0)}),
               # (the same machine and version with a drawing switch is another measurement: its own row, #705)
               ("alpha", {"kind": "perftest", "machine": arc, "ua": cr, "version": v("alpha-2"),
                          "perftest": {**ref(60, 0.5, 0), "gfx": "nolog"}}),
               ("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-2"), "perftest": {**run(50, 9, 3), "line": "9", "cpuMs": 7.4,
                                       "drawWaitMs": 10.5, "half": {"fps": 39.9, "full": {"fps": 39.8}}}}),
               ("alpha", {"kind": "perf", "ua": "Mozilla/5.0 (Android 17; Mobile) Firefox/159.0", "line": "22", "perf": run(31, 40, 12)}),
               ("alpha", {"kind": "driving", "machine": arc, "perf": run(60, 0, 0)}),  # (a note's log is not a run)
               # (Firefox names a class of GPUs: two machines of one class are two rows, by their cores and screen;
               # a phone turned is one, #705)
               *[("alpha", {"kind": "perftest", "machine": {"gpu": "Intel(R) HD Graphics, or similar", "cores": c, "screen": s}, "ua": ff,
                            "version": v("alpha-6"), "perftest": ref(f, 1, 0)}) for c, s, f in ((4, "1920x1200", 17), (20, "2027x1267", 43))],
               *[("alpha", {"kind": "perftest", "machine": {"gpu": "Adreno (TM) 650, or similar", "cores": 8, "screen": s}, "ua": ff,
                            "version": v("alpha-6"), "perftest": ref(40, 1, 0)}) for s in ("384x832", "832x384")]]
        rows = feedback.perf_table(got)
        self.assertEqual(len(rows), 10, "\n".join(rows))
        def row(pattern):
            hits = [r for r in rows[1:] if re.search(pattern, r)]
            self.assertEqual(len(hits), 1, pattern + "\n" + "\n".join(rows))
        # one row per browser and version; the latest run's figures, all from that one run
        row(r"^Intel Arc A770\s+Firefox\s+reference\s+alpha-2\s+2\s+32\s+84.4%\s+2.8%\s+-\s+-\s+-\s+26\s+-$")
        row(r"^Intel Arc A770\s+Firefox\s+reference\s+alpha-1\s+1\s+34.4\s+73.8%\s+0.6%\s+-\s+-\s+-\s+-\s+-$")
        row(r"^Intel Arc A770\s+Chrome\s+reference\s+alpha-2\s+1\s+58\s+1%\s+0%\s+-\s+-\s+-\s+-\s+-$")
        row(r"^Intel Arc A770\s+Chrome\s+reference\s+alpha-2\s+1\s+60\s+0.5%\s+0%\s+-\s+-\s+-\s+-\s+-\s+nolog$")
        row(r"^Intel Arc A770\s+Firefox\s+perftest 9\s+alpha-2\s+1\s+50\s+9%\s+3%\s+7.4\s+10.5\s+39.9 / 39.8\s+-\s+-$")  # (the timer-free measures, where the run has them)
        row(r"^Intel\(R\) HD Graphics ~ 4 cores 1920x1200\s+Firefox\s+reference\s+alpha-6\s+1\s+17\s")
        row(r"^Intel\(R\) HD Graphics ~ 20 cores 2027x1267\s+Firefox\s+reference\s+alpha-6\s+1\s+43\s")
        row(r"^Adreno \(TM\) 650 ~ 8 cores 832x384\s+Firefox\s+reference\s+alpha-6\s+2\s+40\s")
        row(r"^Android\s+Firefox\s+perf 22\s+\?\s+1\s+31\s+40%\s+12%\s+-\s+-\s+-\s+-\s+-$")
        # (the processor score, #1225 step 5: a test's at its departure and after its minute; a shift's as it was sent)
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"),
                                               "perftest": {**ref(40, 2, 0), "cpuScoreBefore": 1250, "cpuScore": 1210}}),
                                    ("alpha", {"kind": "perf", "machine": arc, "ua": ff, "version": v("alpha-7"), "line": "9", "perf": {**run(50, 9, 3), "cpuScore": 980}})])
        self.assertRegex(rows[1], r"^Intel Arc A770\s+Firefox\s+perf 9\s.*\s980$", "\n".join(rows))
        self.assertRegex(rows[2], r"\s1250 / 1210$", "\n".join(rows))
        # (one set of drawing switches is one row, whatever order the menu or an address named them in, #1583)
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": {**ref(f, 2, 0), "gfx": g}})
                                    for f, g in ((41, "stops,signs"), (40, "signs,stops"), (39, "signs"))])
        self.assertEqual(sorted((r.split("alpha-7")[1].split()[0], r.split()[-1]) for r in rows[1:]), [("1", "signs"), ("2", "signs,stops")], "\n".join(rows))
        # (a run that names its frame's parts gets them on a line under its row, the costliest first, #1225)
        named = {**ref(20, 9, 3), "parts": {"game": {"ms": 9.1, "p90": 12.4, "max": 40}, "draw": {"ms": 6.2, "p90": 8, "max": 30},
                                           "other": {"ms": 0.4}}}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": named})])
        self.assertEqual(rows[2], "    parts ms (p90): game 9.1 (12.4) · draw 6.2 (8) · other 0.4", "\n".join(rows))
        # (the city's page's reference run is a row of its own beside the line game's)
        city = {**ref(30, 20, 4), "line": "city", "city": True}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": city}),
                                    ("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": ref(40, 2, 0)})])
        self.assertRegex(rows[1], r"^Intel Arc A770\s+Firefox\s+city ref\s+alpha-7\s+1\s+30\s", "\n".join(rows))
        self.assertRegex(rows[2], r"^Intel Arc A770\s+Firefox\s+reference\s+alpha-7\s+1\s+40\s", "\n".join(rows))
        measured = {**city, "pacing": {"frames": 500, "over33": 4, "gaps250": 1, "maxMs": 300, "fps": 29.5, "gameRate": 0.98},
                    "renderPeak": {"geometries": 804, "textures": 187},
                    "mirror": {"fresh": 250, "freshMs": 4, "cached": 250, "cachedMs": 0.2}}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"),
                                               "perftest": {**measured, "traffic": level}}) for level in ("low", "high")])
        self.assertIn("    traffic high", rows)
        self.assertIn("    traffic low", rows)
        self.assertIn("    peaks in latest run  804 geometries, 187 textures", rows)
        peaks = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"),
                                               "perftest": {**measured, "heapPeakMB": 975}})])
        self.assertIn("    peaks in latest run  804 geometries, 187 textures, sampled JS heap 975 MB", peaks)
        clocks = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"),
                                                   "perftest": {**measured, "traffic": "medium", **extra}})
                                      for extra in ({}, {"carHz": 30, "walkHz": 15})])
        sample = {"level": "medium", "fps": 16, "cars": 100, "walkers": 500, "gameRate": 1}
        pair = {"baseline": sample, "low": {**sample, "level": "low", "fps": 28, "cars": 30, "walkers": 90}}
        report = feedback.perf_table([("alpha", {"kind": "perftest", "perftest": {**measured, "trafficComparison": pair}})])
        self.assertIn("departure medium: 16 fps, pace 1, 100 cars, 500 walkers", "\n".join(report))
        self.assertIn("departure low: 28 fps, pace 1, 30 cars, 90 walkers", "\n".join(report))
        # (the automatic traffic level's record: a ride lowered as it drove, a test's sample kept)
        lowered = {"from": "medium", "at": 21, "level": "low", "fps": 9.4, "share": 0.46}
        report = feedback.perf_table([("alpha", {"kind": "perf", "perf": {**measured, "traffic": "low", "trafficAuto": lowered}})])
        self.assertIn("    automatic traffic: low, 9.4 fps with the steps 46 % of the time, 21 s into the ride", report)
        kept = {"epoch": 1, "level": "low", "fps": 14.5, "share": 0.45, "at": "2026-12-20", "by": "test"}
        report = feedback.perf_table([("alpha", {"kind": "perftest", "perftest": {**measured, "trafficAuto": kept}})])
        self.assertIn("    automatic traffic: low, 14.5 fps with the steps 45 % of the time, by the test's sample at Medium", report)
        self.assertIn("    traffic medium", clocks)
        self.assertIn("    traffic medium (cars 30 Hz, walkers 15 Hz)", clocks)
        self.assertIn("    driving with stalls: 29.5 fps, pace 0.98, over 33.4 ms 4/500, at least 250 ms 1, max 300 ms", rows)
        self.assertIn("    mirror ms: fresh 4 (250), cached 0.2 (250)", rows)
        clock = {"navigation": "back_forward", "discarded": False, "hiddenMs": 4000, "count": 1,
                 "events": [{"event": "pageshow-cached", "at": 5000}],
                 "gaps": [{"phase": "warm", "at": 5200, "wallMs": 3400, "ms": 3399}]}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": {**arc, "pageTiming": clock},
                                               "perftest": {**measured, "frames": 0, "timing": {"wallMs": 60001, "elapsedMs": 60000}}})])
        self.assertIn("    test minute: wall 60001 ms, animation 60000 ms", rows)
        self.assertIn("      warm at 5200 ms: wall 3400 ms, elapsed 3399 ms", rows)
        self.assertIn("      pageshow-cached 5000 ms", rows)
        # (a run's hitches under its row: the count and the longest records with where and what, #1225 step 2)
        rec = {"t": 41312, "ms": 182.4, "med": 17, "own": 160.2, "s": 1212, "at": [-700, -1100], "tile": "1446,1077",
               "parts": {"draw": 120.1, "trams": 30.2}, "made": {"programs": 2}, "events": [{"kind": "tile", "id": "1446,1078", "ms": 12.1, "at": 3}]}
        hit = {**ref(30, 20, 4), "hitches": {"n": 7, "longest": 182.4, "over": 640, "last": [rec], "worst": [rec, {"t": 900, "ms": 60, "own": None, "parts": {}}]}}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": hit})])
        self.assertEqual(rows[2:], ["    hitches: 7, the longest 182.4 ms, 640 ms over the median in all",
                                    "      hitch 182.4 ms at 41.3 s, 1212 m, tile 1446,1077: own 160.2 ms (draw 120.1 · trams 30.2); made 2 programs; tile 1446,1078 12.1 ms",
                                    "      hitch 60 ms at 0.9 s: own ?"], "\n".join(rows))
        # (step 3: what the frames spent outside the page's scripts, on a line before the hitches; a hitch's own share)
        out = {**hit, "outsideMs": 3.1, "outsideP90": 9, "gc": None, "longTasks": {"n": 3, "ms": 310, "max": 120},
               "longFrames": {"n": 12, "ms": 1840, "blocking": 900, "render": 400, "max": 200, "scripts": {"FrameRequestCallback (main.js)": {"ms": 1200, "n": 12}}},
               "tileFetch": {"n": 24, "ground": 12, "objects": 12, "cached": 3, "mb": 12.1, "ms": 85, "p90": 140, "max": 300},
               "hitches": {"n": 1, "longest": 182.4, "over": 165, "worst": [{**rec, "outside": 22.2, "gc": 31.5,
                                                                            "longFrame": {"ms": 181, "blocking": 130, "render": 20, "scripts": {"FrameRequestCallback (main.js)": 160.1}}}]}}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": out})])
        self.assertEqual(rows[2], "    outside 3.1 ms a frame (p90 9) · long frames 12, 1840 ms (render 400; FrameRequestCallback (main.js) 1200) · long tasks 3, 310 ms"
                                  " · tile files 24 (3 cached), 12.1 MB, 85 ms (p90 140) · gc ?", "\n".join(rows))
        self.assertTrue(rows[4].endswith("; outside 22.2 ms; gc 31.5 MB; long frame 181 ms (render 20: FrameRequestCallback (main.js) 160.1)"), "\n".join(rows))
        # (step 4: the tiles' ways by phase and the queue's depth, on a line of their own)
        d = lambda ms, p90: {"ms": ms, "p90": p90, "max": p90}  # noqa: E731
        way = {**ref(30, 20, 4), "tiles": {"ground": {"n": 24, "fetch": d(85, 140), "worker": d(40, 60), "queue": d(10, 30), "wait": d(16, 33),
                                                     "make": d(3.1, 5), "total": d(170, 260)},
                                          "objects": {"n": 20, "fetch": d(60, 90), "models": d(0, 0), "make": d(12, 20), "total": d(75, 110)},
                                          "start": 9, "depth": {"jobs": {"mean": 1.2, "max": 4}, "ready": {"mean": 0.3, "max": 2}, "objects": {"mean": 0.5, "max": 3}},
                                          "slowest": []}}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": way})])
        self.assertEqual(rows[2], "    tiles: ground 24 (fetch 85 (140) · worker 40 (60) · queue 10 (30) · wait 16 (33) · make 3.1 (5) · total 170 (260)), "
                                  "objects 20 (fetch 60 (90) · models 0 (0) · make 12 (20) · total 75 (110)), 9 at the start; "
                                  "queue: jobs 1.2 (most 4) · ready 0.3 (2) · objects 0.5 (3)", "\n".join(rows))
        # (step 6: the GPU per pass and the programs compiled on a line of their own; without a timer the draws waited
        # for; a hitch's compiling)
        e = lambda ms, p90: {"n": 100, "ms": ms, "p50": ms, "p90": p90, "max": p90}  # noqa: E731
        gp = {**ref(30, 20, 4), "gpu": {"timer": True, "main": e(2.1, 2.8), "landmarks": e(0.3, 0.4), "mirror": e(0.9, 1.2), "draw": e(2.4, 3.1)},
              "compiles": {"n": 3, "ms": 120, "page": {"n": 130, "ms": 2100}},
              "hitches": {"n": 1, "longest": 90, "over": 73, "worst": [{"t": 900, "ms": 90, "own": 80, "parts": {}, "compile": 61.5}]}}
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"), "perftest": gp})])
        self.assertEqual(rows[2], "    gpu ms a frame, mean (p90): main 2.1 (2.8) · landmarks 0.3 (0.4) · mirror 0.9 (1.2) · draw 2.4 (3.1); "
                                  "compiled 3 programs, 120 ms (the page 130, 2100 ms)", "\n".join(rows))
        self.assertTrue(rows[4].endswith("own 80 ms; compiling 61.5 ms"), "\n".join(rows))
        rows = feedback.perf_table([("alpha", {"kind": "perftest", "machine": arc, "ua": ff, "version": v("alpha-7"),
                                               "perftest": {**ref(30, 20, 4), "gpu": {"timer": False, "wait": e(9.1, 14)}}})])
        self.assertEqual(rows[2], "    gpu: no timer, a draw waited for 9.1 ms (p90 14) in 100 samples", "\n".join(rows))


class TraceTest(unittest.TestCase):
    def test_trace_lines(self):
        # (#1225 step 7: a recording's lines: its intervals, parts, and the longest interval with the frame before it
        # and the events between)
        rows = [[16.7, 16.7, 5, 100, 16.67, 2], [33.4, 16.7, 6, 101, 16.67, 2, 3], [113.4, 80, 4, 102, 16.67, 1, 0.4], [130.1, 16.7, 5, 103, 16.67, 2, 3]]
        n = {"id": "fb-20261213-200000-0000abcd", "line": "city", "note": "jerky\nhere", "machine": {"gpu": "Intel Arc A770"},
             "trace": {"v": 1, "seconds": 0.1, "frames": 4, "cut": False, "cols": ["t", "dt", "own", "s", "sim", "game", "draw"], "rows": rows,
                       "events": [[50, "tile", "1,2", 12.3, None], [10, "objects", "3,4", 2, 9]], "hitches": []}}
        lines = feedback.trace_lines(n, most=2)
        self.assertEqual(lines[0], "fb-20261213-200000-0000abcd: Intel Arc A770, ?, ?, line city: 4 frames over 0.1 s", "\n".join(lines))
        self.assertEqual(lines[1], "  the player: jerky here")
        self.assertEqual(lines[3], "  parts ms a frame, mean (longest): game 1.75 (2) · draw 1.6 (3)", "\n".join(lines))
        self.assertEqual(lines[5], "    80 ms at 0.1 s, 102 m: the frame before 6 ms own (draw 3 · game 2); tile 1,2 12.3 ms", "\n".join(lines))
        self.assertTrue(lines[6].startswith("    16.7 ms at 0.0 s, 100 m: the first frame"), "\n".join(lines))


def note(n, kind="driving", text="a bump", **more):
    return {"id": f"fb-20261120-1500{n:02d}-{n:08x}", "kind": kind, "note": text, "line": "17", **more}


class StateTest(unittest.TestCase):
    """#911: a note's state from its events and from the issues that cite it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = os.path.join(self.tmp, "test")
        self.n = [note(i) for i in range(6)]
        for n in self.n:
            feedback.save(self.d, n)
        feedback.save(self.d, note(9, kind="perftest", text=""))  # (a run's numbers: no report)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def ids(self):
        return [n["id"] for n in self.n]

    def cite(self, items):
        feedback.write_whole(os.path.join(self.tmp, feedback.CITATIONS), {"since": "", "items": items})

    def test_marks_and_the_latest_counts(self):
        a, b, c, d, *_ = self.ids()
        feedback.mark(a, "seen", dest=self.tmp, by="vps", now=1000)
        feedback.mark(b, "dismissed", why="a wish, not a fault", dest=self.tmp, by="vps", now=1000)
        feedback.mark(c, "resolved", version="alpha-5", dest=self.tmp, by="pc", now=1000)
        feedback.mark(d, "dup", of=a, dest=self.tmp, by="pc", now=1000)
        # (a seen after a dismissal opens the note again; on another machine, a second later)
        feedback.mark(b, "seen", dest=self.tmp, by="pc", now=1001)
        st = feedback.states(feedback.notes(self.tmp, everything=True), self.tmp)
        self.assertEqual({k: v[0] for k, v in st.items()},
                         {a: "seen", b: "seen", c: "resolved", d: "duplicate", self.n[4]["id"]: "new", self.n[5]["id"]: "new"})
        self.assertEqual(st[c][1], "alpha-5")
        self.assertEqual(st[d][1], a)
        self.assertNotIn(note(9)["id"], st)
        self.assertEqual(feedback.counts(self.tmp), {"seen": 2, "resolved": 1, "duplicate": 1, "new": 2})
        self.assertEqual(len(feedback.notes(self.tmp)), 5)  # (the resolved and the duplicate left out; the run kept)

    def test_bad_marks(self):
        a = self.ids()[0]
        for kw in ({"state": "done"}, {"state": "dismissed"}, {"state": "duplicate"}, {"state": "duplicate", "of": a}):
            with self.subTest(**kw), self.assertRaises(ValueError):
                feedback.mark(a, dest=self.tmp, **kw)
        with self.assertRaises(ValueError):
            feedback.mark("fb-20261120-150000-ffffffff", "seen", dest=self.tmp)
        feedback.mark(a, "seen", dest=self.tmp, by="t", now=5)
        with self.assertRaises(ValueError):  # (twice in a second on one machine)
            feedback.mark(a, "seen", dest=self.tmp, by="t", now=5)

    def test_github_gives_filed_and_fixed(self):
        a, b, c, d, e, _ = self.ids()
        self.cite({"13": {"number": 13, "pr": False, "state": "OPEN", "reason": None, "ids": [a, b]},
                   "20": {"number": 20, "pr": False, "state": "CLOSED", "reason": "COMPLETED", "ids": [b, c]},
                   "21": {"number": 21, "pr": False, "state": "CLOSED", "reason": "NOT_PLANNED", "ids": [d]},
                   "30": {"number": 30, "pr": True, "state": "MERGED", "reason": None, "ids": [c, e]}})
        feedback.mark(e, "dismissed", why="moved", dest=self.tmp, by="t")  # (a decision stands above GitHub)
        st = feedback.states(feedback.notes(self.tmp, everything=True), self.tmp)
        self.assertEqual(st[a], ("filed", "#13 open"))
        self.assertEqual(st[b], ("filed", "#13 open, #20 closed"))  # (fixed only when every issue is)
        self.assertEqual(st[c], ("fixed", "#20 closed, #30 merged"))  # (an issue closed as completed; the PR only says so)
        self.assertEqual(st[d], ("filed", "#21 closed (not planned)"))  # (someone decides: dismissed or not)
        self.assertEqual(st[e][0], "dismissed")
        out = io.StringIO()
        with mock.patch.object(feedback, "DEST", self.tmp), contextlib.redirect_stdout(out):
            feedback.main(["--open"])
        lines = out.getvalue().splitlines()
        self.assertEqual([ln.split()[0] for ln in lines if ln.startswith("fb-")], [a, b, c, d, self.n[5]["id"]])
        self.assertIn("5 open of", lines[-1])

    def test_refresh_reads_only_what_changed(self):
        a, b, *_ = self.ids()
        def node(n, t, body, state="OPEN", reason=None, comments=(), more=False):
            return {"number": n, "state": state, "stateReason": reason, "updatedAt": t, "body": body,
                    "comments": {"pageInfo": {"hasNextPage": more}, "nodes": [{"body": c} for c in comments]}}
        def page(kind, nodes, more=False):
            return {"data": {"repository": {kind: {"pageInfo": {"hasNextPage": more, "endCursor": "c1"}, "nodes": nodes}}}}
        calls = []
        def gh(*a_):  # (GitHub as gh api answers: two pages of issues, no PRs; a long thread's comments by REST)
            calls.append(a_)
            if "--paginate" in a_:
                return [[{"body": f"late comment {b}"}]]
            if "pullRequests(" in next(x for x in a_ if x.startswith("query=")):
                return page("pullRequests", [])
            if not any(x.startswith("cursor=") for x in a_):
                return page("issues", [node(13, "2026-11-28T10:00:00Z", f"see {a}", comments=["x"], more=True),
                                       node(12, "2026-11-27T10:00:00Z", "nothing")], more=True)
            return page("issues", [node(11, "2026-11-26T10:00:00Z", f"{b}", state="CLOSED", reason="COMPLETED")])
        items = feedback.refresh_citations(self.tmp, gh=gh, out=io.StringIO())
        self.assertEqual(items["13"]["ids"], sorted([a, b]))  # (a comment past the first 100 counted)
        self.assertEqual(items["11"]["state"], "CLOSED")
        self.assertNotIn("12", items)
        with open(os.path.join(self.tmp, feedback.CITATIONS), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["since"], "2026-11-28T10:00:00Z")
        # (the next refresh stops at the last one's time: nothing newer, one page read of each kind)
        calls.clear()
        feedback.refresh_citations(self.tmp, gh=gh, out=io.StringIO())
        self.assertEqual(len(calls), 2)
        self.assertEqual(feedback.citations(self.tmp)[b][0]["number"], 11)


class FilesTest(unittest.TestCase):
    """How the page's files came (src/perf.js Outside.filesNow, #339): a note's line and the line over the notes."""

    def test_a_notes_line_and_the_summary(self):
        p = {"files": {"code": {"cache": 0, "same": 163, "new": 2, "mb": 0.1, "sameMs": 3200, "newMs": 400},
                       "tiles": {"cache": 5, "same": 33, "new": 2, "mb": 0.4, "sameMs": 0, "newMs": 700}, "partial": True}}
        self.assertEqual(feedback.files(p), "files (partial): code 165 (0 cache, 163 unchanged, 2 new, 0.1 MB) · tiles 40 (5, 33, 2, 0.4 MB); "
                                            "unchanged 3.2 s, new 1.1 s")
        self.assertIn(feedback.files(p), feedback.outside(p))
        fresh = {"files": {"code": {"cache": 0, "same": 0, "new": 165, "mb": 2.0}, "tiles": {"cache": 0, "same": 0, "new": 40, "mb": 9.0}}}
        got = [("alpha", {"perf": p}), ("alpha", {"perftest": fresh}), ("alpha", {"perf": {}}), ("alpha", {})]
        self.assertEqual(feedback.files_summary(got), "files in the browser (#339): 1 of 2 loads had nine in ten of the site's files already; "
                                                      "in all 5 from the cache, 196 answered unchanged, 209 downloaded, 11.5 MB over the wire")
        self.assertEqual(feedback.files_summary([("alpha", {})]), "")


class SyncTest(unittest.TestCase):
    """#911: the data store's feedback/ both ways, with a folder as the store."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.pc, self.vps, self.store = (os.path.join(self.tmp, n) for n in ("pc", "vps", "store"))
        self.r = feedback.FolderRemote(self.store)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def sync(self, dest):
        return feedback.sync(dest, self.r, out=io.StringIO())

    def files(self, d):
        return {s: sorted(os.listdir(p)) for s, p in feedback.sites(d).items()}

    def test_both_ways_and_a_second_run_moves_nothing(self):
        a, b, c = note(1, shot=JPEG), note(2), note(3)
        feedback.save(os.path.join(self.pc, "alpha"), a)
        feedback.save(os.path.join(self.pc, "test"), b)
        open(os.path.join(self.pc, "test", b["id"] + ".done"), "w").close()
        self.assertEqual(self.sync(self.pc), (4, 0))  # (the note, its picture, the other note, its .done as an event)
        self.assertFalse(os.path.exists(os.path.join(self.pc, "test", b["id"] + ".done")))
        self.assertEqual(self.sync(self.vps), (0, 4))
        self.assertEqual(self.files(self.vps), self.files(self.pc))
        # (the VPS marks a note and gets a local one; the PC marks the same note: neither overwrites the other)
        feedback.mark(a["id"], "seen", dest=self.vps, by="vps", now=2000)
        feedback.save(os.path.join(self.vps, "local"), c)
        feedback.mark(a["id"], "resolved", version="alpha-5", dest=self.pc, by="pc", now=2001)
        self.assertEqual(self.sync(self.vps), (2, 0))
        self.assertEqual(self.sync(self.pc), (1, 2))
        self.assertEqual(self.sync(self.vps), (0, 1))
        self.assertEqual(self.files(self.vps), self.files(self.pc))
        self.assertEqual(self.files(self.store), self.files(self.pc))
        for d in (self.pc, self.vps):
            self.assertEqual(feedback.states(feedback.notes(d, everything=True), d)[a["id"]][0], "resolved")
        self.assertEqual((self.sync(self.pc), self.sync(self.vps)), ((0, 0), (0, 0)))

    def test_a_broken_file_in_the_store_stays_there(self):
        os.makedirs(os.path.join(self.store, "alpha"))
        good, cut = note(1), note(2)
        for name, text in ((good["id"] + ".json", json.dumps(good)), (cut["id"] + ".json", '{"id": "fb-'),
                           (cut["id"] + ".jpg", "<html>"), ("notes.txt", "not synced")):
            with open(os.path.join(self.store, "alpha", name), "w", encoding="utf-8") as fh:
                fh.write(text)
        out = io.StringIO()
        self.assertEqual(feedback.sync(self.vps, self.r, out=out), (0, 1))
        self.assertEqual(self.files(self.vps), {"alpha": [good["id"] + ".json"]})
        self.assertIn("2 not whole", out.getvalue())
        self.assertEqual(os.listdir(feedback.ROOT), [f for f in os.listdir(feedback.ROOT) if not f.startswith(".feedback-")])


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


class ServeTest(unittest.TestCase):
    """tools/serve.py takes notes as the host's feedback.php does, into <feedback>/local/."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.p = mock.patch.object(feedback, "DEST", self.tmp)
        self.p.start()
        self.server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
        self.server.identity, self.server.rate, self.server.lan = None, 0, True  # (also from the home network)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/feedback.php"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.p.stop()
        shutil.rmtree(self.tmp)

    def test_takes_a_note(self):
        code, ans = post(self.url, {"note": "the kerb floats", "kind": "city", "shot": JPEG}, FB)
        self.assertEqual(code, 200)
        self.assertRegex(ans["id"], feedback.ID)
        d = os.path.join(self.tmp, "local")
        self.assertEqual(sorted(os.listdir(d)), [ans["id"] + ".jpg", ans["id"] + ".json"])
        with open(os.path.join(d, ans["id"] + ".json"), encoding="utf-8") as fh:
            rec = json.load(fh)
        self.assertEqual((rec["note"], rec["kind"]), ("the kerb floats", "city"))
        self.assertTrue(rec["received"])

    def test_refuses(self):
        self.assertEqual(post(self.url, {"note": "x"}, {})[0], 405)
        self.assertEqual(post(self.url, b"not json", FB)[0], 400)
        self.assertEqual(post(self.url, {"note": "x", "shot": "data:text/html,x"}, FB)[0], 400)
        self.assertEqual(post(self.url, b"x" * (feedback.MAX_BODY + 1), FB)[0], 413)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "local")))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(shutil.which("php"), "no php on PATH: the host's PHP scripts are not run (CI runs them)")
class PhpTest(unittest.TestCase):
    """The host's scripts under PHP's own server, in a temp folder as the site's root."""

    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        for f in ("feedback.php", "review.php"):
            shutil.copy(os.path.join(TOOLS, f), cls.root)
        cls.port = free_port()
        cls.php = subprocess.Popen(["php", "-S", f"127.0.0.1:{cls.port}", "-t", cls.root],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", cls.port), timeout=0.2):
                break
            time.sleep(0.1)
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.php.terminate()
        cls.php.wait(10)
        shutil.rmtree(cls.root)

    def setUp(self):
        shutil.rmtree(os.path.join(self.root, "feedback"), ignore_errors=True)

    def stored(self):
        d = os.path.join(self.root, "feedback")
        return sorted(f for f in os.listdir(d) if f.endswith(".json")) if os.path.isdir(d) else []

    def test_feedback_takes_a_note_under_its_own_id(self):
        code, ans = post(f"{self.base}/feedback.php", {"note": "příliš rychle", "kind": "driving", "shot": JPEG, "id": "mine"}, FB)
        self.assertEqual(code, 200, ans)
        self.assertRegex(ans["id"], feedback.ID)
        self.assertEqual(self.stored(), [ans["id"] + ".json"])
        with open(os.path.join(self.root, "feedback", ans["id"] + ".json"), encoding="utf-8") as fh:
            rec = json.load(fh)
        self.assertEqual((rec["id"], rec["note"], rec["shot"]), (ans["id"], "příliš rychle", JPEG))
        # (the pull's own check of what it fetches)
        self.assertIsNone(feedback.invalid(rec))

    def test_feedback_refuses_and_reads_nothing_back(self):
        url = f"{self.base}/feedback.php"
        self.assertEqual(get(url)[0], 405)
        self.assertEqual(post(url, {"note": "x"})[0], 405)  # (no X-Feedback: a form from another site)
        self.assertEqual(post(url, b"{nope", FB)[0], 400)
        self.assertEqual(post(url, [1, 2], FB)[0], 400)
        self.assertEqual(post(url, {"kind": "x"}, FB)[0], 400)
        self.assertEqual(post(url, {"note": "č" * (feedback.MAX_NOTE + 1)}, FB)[0], 400)
        self.assertEqual(post(url, {"note": "x", "shot": "data:text/html,<script>"}, FB)[0], 400)
        self.assertEqual(post(url, b'{"note": "' + b"x" * feedback.MAX_BODY + b'"}', FB)[0], 413)
        self.assertEqual(self.stored(), [])

    def test_feedback_caps(self):
        url = f"{self.base}/feedback.php"
        d = os.path.join(self.root, "feedback")
        os.makedirs(d)
        # 20 notes within a minute from everyone: the next waits
        for i in range(20):
            with open(os.path.join(d, f"fb-20261111-000000-{i:08x}.json"), "w") as fh:
                fh.write("{}")
        self.assertEqual(post(url, {"note": "x"}, FB)[0], 429)
        # 3000 kept (older than a minute): full until a pull moves them off
        old = time.time() - 3600
        for i in range(3000):
            p = os.path.join(d, f"fb-20261111-000000-{i:08x}.json")
            with open(p, "w") as fh:
                fh.write("{}")
            os.utime(p, (old, old))
        self.assertEqual(post(url, {"note": "x"}, FB)[0], 507)
        for f in os.listdir(d)[:5]:
            os.remove(os.path.join(d, f))
        self.assertEqual(post(url, {"note": "x"}, FB)[0], 200)

    def test_review_reads_and_merges(self):
        url = f"{self.base}/review.php?f=line17"
        self.assertEqual(get(url), (200, b"{}"))
        rh = {"X-Review": "1"}
        self.assertEqual(post(url, {"items": {"a": {"v": 1, "t": 2}, "b": {"v": 1, "t": 1}}}, rh)[0], 200)
        self.assertEqual(post(url, {"items": {"a": {"v": 2, "t": 1}, "b": {"v": 3, "t": 5}}}, rh)[0], 200)
        items = json.loads(get(url)[1])["items"]
        self.assertEqual((items["a"]["v"], items["b"]["v"]), (1, 3))  # (the newer t wins)
        self.assertEqual(post(url, {"items": {}}, {})[0], 405)
        self.assertEqual(get(f"{self.base}/review.php?f=../x")[0], 400)


if __name__ == "__main__":
    unittest.main()
