# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/test_all.py: how it runs a test. python -I tools/test_all.py -k test_test_all"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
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

    def test_full_keeps_each_file_and_timings_are_exclusive(self):
        rows = [("test_one.py", "-I", [])] + [(t, "browser", []) for t in sorted(test_all.TIMINGS | test_all.SMOKE.keys())]
        batches = dict(test_all.groups(rows, "browser"))
        self.assertCountEqual(batches["functional"] + batches["timings"], rows)
        self.assertEqual({r[0] for r in batches["timings"]}, test_all.TIMINGS)
        with mock.patch.dict(os.environ, {"TRAM_HEAVY_HELD": ""}):
            self.assertIsNone(test_all.turn("timings", whole=False).share)
            self.assertEqual(test_all.turn("functional", whole=True).share, test_all.SHARED["functional"])
        self.assertEqual({r[0] for _, b in test_all.groups(rows, "smoke") for r in b}, set(test_all.SMOKE))


if __name__ == "__main__":
    unittest.main()
