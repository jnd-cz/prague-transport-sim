# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exact-input recovery cases for test_all.py (#1385)."""
import hashlib
import json
import os
from pathlib import Path
import shutil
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

    def test_two_journals_of_one_clock_tick_keep_their_own_files_in_order(self):
        with mock.patch.object(runs.time, "time_ns", return_value=1):
            ids = [self.record().data["id"] for _ in range(3)]
        self.assertEqual([run["id"] for run in runs.history(self.root)], ids[::-1])

    def test_uncached_results_block_older_passes_even_on_failure(self):
        names = list(self.cases)[:3]
        first = self.record()
        for name in names:
            first.update(name, "passed", exit=0, skips=False)
        second = runs.Journal(self.scope, {n: self.cases[n] for n in names[:2]}, None,
                              {"stamp": "before", "uncached": True}, folder=self.root)
        second.update(names[0], "passed", exit=0, skips=False)
        second.update(names[1], "failed", exit=1)
        self.assertEqual(runs.reusable("same", self.cases, self.root), {names[2]: first.data["id"]})
        with mock.patch.object(runs, "inventory", return_value=([], "after")), self.assertRaisesRegex(SystemExit, "INCOMPLETE"):
            second.check_checkout()

    def test_uncached_scan_never_hashes_or_issues_a_key(self):
        with mock.patch.object(runs, "inventory", return_value=(["file"], "stamp")), \
                mock.patch.object(runs.subprocess, "check_output", side_effect=[b"commit", "[]"]), \
                mock.patch.object(runs.hashlib, "file_digest", side_effect=AssertionError):
            key, info = runs.inputs(self.root, uncached=True)
        self.assertIsNone(key)
        self.assertEqual(info["stamp"], "stamp")
        self.assertTrue(info["uncached"])
        self.assertNotIn("path", info)

    def test_php_probe_errors_disable_reuse_without_exposing_output(self):
        for result in (subprocess.CompletedProcess([], 1, b"", b"private"),
                       subprocess.CompletedProcess([], 0, b"x" * 64, b""),
                       subprocess.CompletedProcess([], 0, b"a" * 64, b"warning"),
                       subprocess.TimeoutExpired("php", 10)):
            with self.subTest(result=result), mock.patch.object(runs, "inventory", return_value=([], "stamp")), \
                    mock.patch.object(runs.subprocess, "check_output", side_effect=[b"commit", "[]"]), \
                    mock.patch.object(runs.shutil, "which", return_value=sys.executable), \
                    mock.patch.object(runs.subprocess, "run", side_effect=[result]), mock.patch("builtins.print") as log:
                key, info = runs.inputs(self.root)
                self.assertIsNone(key)
                self.assertNotIn("private", str(info) + str(log.call_args))

    def test_php_runtime_changes_while_waiting_invalidate_the_run(self):
        run = self.record()
        run.data["inputs"].update(stamp="same", php_runtime="old")
        with mock.patch.object(runs, "php_identity", return_value="new"), \
                mock.patch.object(runs, "inventory", return_value=([], "same")), self.assertRaisesRegex(SystemExit, "INCOMPLETE"):
            run.check_checkout()
        self.assertIsNone(json.loads(run.path.read_bytes())["key"])

    @unittest.skipUnless(shutil.which("php"), "PHP required to verify loaded and scanned INI files")
    def test_php_ini_bytes_and_effective_settings_change_the_key(self):
        main = self.root / "php.ini"
        extra = self.root / "extra"
        extra.mkdir()
        scanned = extra / "10-test.ini"
        main.write_text("; main A\n")
        scanned.write_text('default_charset = "${TRAMTEST_CHARSET}"\n')
        with mock.patch.dict(os.environ, PHPRC=str(main), PHP_INI_SCAN_DIR=str(extra), TRAMTEST_CHARSET="UTF-8"), \
                mock.patch.object(runs, "inventory", return_value=([], "same")), \
                mock.patch.object(runs.subprocess, "check_output", side_effect=lambda *a, **kw: b"head" if not kw.get("text") else "[]"):
            def key():
                value, info = runs.inputs(self.root)
                self.assertIsNotNone(value)
                self.assertNotIn("UTF-8", info["php_runtime"])
                return value
            original = key()
            self.assertEqual(original, key())
            main.write_text("; main B\n")
            changed = key()
            scanned.write_text(scanned.read_text() + "; comment\n")
            other = key()
            os.environ["TRAMTEST_CHARSET"] = "ISO-8859-1"
            self.assertEqual(len({original, changed, other, key()}), 4)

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
            with mock.patch.object(runs.os, "environ", dict(runs.os.environ, TEST_LINES="37")):
                single = key()
            with mock.patch.object(runs.os, "environ", dict(runs.os.environ, TEST_LINES="37,17")):
                self.assertNotEqual(single, key())
            for name in ("tool.py", "untracked.py", "data/MANIFEST.json", "raw/source"):
                f = root / name
                f.parent.mkdir(exist_ok=True)
                f.write_bytes(b"two")
                keys.append(key())
            self.assertEqual(len(set(keys)), len(keys))

            # First read of a freshly fetched extract creates the memo inside the run.
            extract = root / runs.OSM
            extract.parent.mkdir()
            extract.write_bytes(b"map")
            first, inputs = runs.inputs(root)
            self.assertIsNotNone(first)
            st = extract.stat()
            memo = extract.with_suffix(".pbf.sha256")
            prefix = f"{st.st_size}:{int(st.st_mtime)} "
            memo.write_text(prefix + hashlib.sha256(b"map").hexdigest()[:16] + "\n")
            self.assertEqual(key(), first)
            with tempfile.TemporaryDirectory() as folder, mock.patch.object(runs, "ROOT", root):
                run = runs.Journal(self.scope, self.cases, first, inputs, folder=Path(folder))
                run.check_checkout()
                memo.write_text(prefix + "0000000000000000")
                self.assertIsNone(runs.inputs(root)[0])
                with self.assertRaisesRegex(SystemExit, "INCOMPLETE"):
                    run.check_checkout()
            memo.unlink()
            extract.write_bytes(b"new")
            os.utime(extract, ns=(st.st_atime_ns, st.st_mtime_ns))
            self.assertNotEqual(first, key())


if __name__ == "__main__":
    unittest.main()
