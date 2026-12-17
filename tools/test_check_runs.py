# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exact-input recovery cases for test_all.py (#1385)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_runs as runs  # noqa: E402


class Recovery(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cases = {f"test_{i}.py": ["-I"] for i in range(20)}
        self.scope = ["python", [], None]

    def record(self, partial=False):
        return runs.Journal(self.scope, self.cases, "same", {}, partial, self.root)

    def test_interruption_after_fifteen_resumes_five(self):
        run = self.record()
        for name in list(self.cases)[:15]:
            run.update(name, "passed", exit=0, skips=False)
        run.update("test_15.py", "running")
        saved = json.loads(run.path.read_bytes())
        self.assertFalse(saved["complete"])
        self.assertEqual(list(runs.failures(self.scope, self.root)), ["test_15.py"])
        kept = runs.reusable("same", self.cases, self.root)
        self.assertEqual(set(self.cases) - kept.keys(), set(list(self.cases)[15:]))
        self.assertEqual(runs.reusable("other", self.cases, self.root), {})
        self.assertEqual(runs.reusable(None, self.cases, self.root), {})
        self.assertEqual(runs.reusable("same", {"test_0.py": ["-I", "test_one"]}, self.root), {})

    def test_newer_failures_skips_and_timeouts_supersede_passes(self):
        run = self.record()
        for name in self.cases:
            run.update(name, "passed", exit=0, skips=False)
        run.finish()
        run = self.record()
        for name, status in zip(self.cases, ("failed", "timeout", "interrupted", "skipped", "infrastructure")):
            run.update(name, status, seconds=1)
        run.update("test_5.py", "passed", exit=0, skips=True)
        self.assertEqual(runs.reusable("same", self.cases, self.root), {})
        run.finish()
        self.assertFalse(run.data["complete"])
        self.record(partial=True)
        self.assertEqual(runs.failures(self.scope, self.root), {"test_0.py", "test_1.py", "test_2.py", "test_4.py"})
        with self.assertRaises(ValueError):
            runs.failures(["quick", [], "origin/main"], self.root)
        self.assertEqual(runs.durations(self.root)[("test_1.py", ("-I",))], 1)

    def test_browser_and_renderer_must_match(self):
        same = ["120", "GPU"]
        page = "test_1.py"
        self.record().update(page, "passed", exit=0, skips=False, browser=same)
        for browser in (None, same, ["120", "software"], ["121", "GPU"]):
            keep = runs.reusable("same", self.cases, self.root, pages=[page], browser=browser)
            self.assertEqual(page in keep, browser == same)

    def test_checkout_change_while_waiting_invalidates_saved_passes(self):
        run = self.record()
        run.data["inputs"]["stamp"] = "a"
        run.update("test_1.py", "passed", exit=0, skips=False)
        with mock.patch.object(runs, "inventory", return_value=([], "b")), self.assertRaisesRegex(SystemExit, "INCOMPLETE"):
            run.check_checkout()
        self.assertEqual(runs.reusable("same", self.cases, self.root), {})

    def test_corrupt_record_disables_reuse(self):
        self.record().update("test_0.py", "passed", exit=0, skips=False)
        latest = self.record()
        for content in ("{", "null", '{"schema":1,"tests":{"test_0.py":42}}'):
            latest.path.write_text(content, encoding="utf-8")
            self.assertEqual(runs.reusable("same", self.cases, self.root), {})

    def test_actual_bytes_dirty_untracked_and_new_raw_data_invalidate(self):
        root = self.root
        def git(*args):
            subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
        git("init", "-q")
        (root / ".gitignore").write_text("data/\nraw/\n")
        tool = root / "tool.py"
        tool.write_bytes(b"one")
        git("add", ".")
        git("-c", "user.name=Check", "-c", "user.email=check@example.com", "commit", "-qm", "base")
        # Keep the real Git reads. The Python package inventory is identical on each call.
        original = subprocess.check_output
        def invoke(cmd, **kwargs):
            return "[]" if cmd[0] == sys.executable else original(cmd, **kwargs)
        with mock.patch.object(subprocess, "check_output", side_effect=invoke):
            def key():
                value, _ = runs.inputs(root)
                self.assertIsNotNone(value)
                return value
            keys = [key()]
            self.assertEqual(key(), keys[0])
            for name in ("tool.py", "untracked.py", "data/MANIFEST.json", "raw/source"):
                f = root / name
                f.parent.mkdir(exist_ok=True)
                f.write_bytes(b"two")
                keys.append(key())
            self.assertEqual(len(set(keys)), len(keys))


if __name__ == "__main__":
    unittest.main()
