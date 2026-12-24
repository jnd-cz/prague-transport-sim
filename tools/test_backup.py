# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/backup.py: the nightly backup (#1504), on temporary folders with real hard links; no share, no network.
python -I tools/test_backup.py"""
import builtins
import contextlib
import hashlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import backup  # noqa: E402

GIT = shutil.which("git")
DAY = "2026-01-02"
LONG = "\\\\?\\" if os.name == "nt" else ""  # (before a path, Windows takes it at any length)


def tree(root):
    """{path from root: bytes} of every file under root."""
    out, root = {}, LONG + root  # (os.walk passes a folder it cannot list in silence)
    for d, _, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root).replace("\\", "/")] = fh.read()
    return out


def state_of(root):
    """Every folder and file under root with its size and time: what a plan must leave as it is."""
    out = {}
    for d, dirs, files in os.walk(root):
        for n in dirs:
            out[os.path.join(d, n)] = None
        for n in files:
            st = os.stat(os.path.join(d, n))
            out[os.path.join(d, n)] = (st.st_size, st.st_mtime_ns)
    return out


def remove_tree(path):
    """The test's folder away, a git repository's read-only objects too (on Windows rmtree alone left those: five
    folders in the temp folder at every run of the tests; the second review of #1506)."""
    def again(fn, p, _):
        with contextlib.suppress(OSError):
            os.chmod(p, 0o700)
            fn(p)
    shutil.rmtree(path, onexc=again)


class Case(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="tram-backup-"))
        # (a long path's folders are removed in the form Windows takes at any length)
        self.addCleanup(remove_tree, LONG + self.root)
        self.src, self.dst, self.state = (os.path.join(self.root, n) for n in ("src", "nas", "state"))
        os.makedirs(self.src)
        os.makedirs(self.dst)
        os.makedirs(os.path.join(self.root, "conf"))
        self.cfg = os.path.join(self.root, "conf", "backup.json")
        self.enterContext(mock.patch.object(backup, "polite"))  # (the test's own process keeps its priority)
        self.now = time.time() + 100  # (the runs' clock: after every file's time, and stepped by the tests)

    def clock(self):
        self.now += 0.01
        return self.now

    def write(self, *path, data=b"x", age=None):
        p = os.path.join(self.src, *path)
        os.makedirs(backup.lp(os.path.dirname(p)), exist_ok=True)
        with open(backup.lp(p), "wb") as f:
            f.write(data)
        if age is not None:
            os.utime(backup.lp(p), (time.time() - age,) * 2)
        return p

    def config(self, sets, **more):
        # (a cache of the test's own, or none: never the machine's, which TRAMDATA_CACHE names)
        o = {"destination": self.dst, "state": self.state, "settle_seconds": 0, "scrub_gb": 0, "sets": sets,
             "cache": os.path.join(self.root, "no-cache"), **more}
        for s in o["sets"]:
            s.setdefault("mode", "tree")
            s["root"] = os.path.join(self.src, s.get("root", s["name"]))
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump(o, f)

    def run_tool(self, *args, **kw):
        out = io.StringIO()
        kw = {"clock": self.clock, "today": DAY, **kw} if "--status" not in args else {}
        code = backup.main(["--config", self.cfg, *args], out=out, **kw)
        return code, out.getvalue()

    def ok(self, *args, **kw):
        code, out = self.run_tool(*args, **kw)
        self.assertEqual(code, 0, out)
        return out

    def table(self, out):
        """{set: its numbers} of a run's or a plan's table."""
        got = {}
        for ln in out.splitlines():
            w = ln.split()
            if len(w) >= 14 and w[1].isdigit() and w[4].isdigit():
                got[w[0]] = dict(files=int(w[1]), copy=int(w[4]), link=int(w[7]), hist=int(w[10]), same=int(w[11]),
                                 skip=int(w[12]), fail=int(w[13]))
        return got

    def index(self, sql, *args):
        with contextlib.closing(sqlite3.connect(os.path.join(self.state, "index.sqlite"))) as db:
            return db.execute(sql, args).fetchall()

    def current(self, *path):
        return os.path.join(self.dst, "current", *path)

    def history(self, *path):
        return os.path.join(self.dst, "history", DAY, *path)

    @contextlib.contextmanager
    def watched(self):
        """What is opened and listed meanwhile: [(what, mode, path)] with plain paths."""
        seen = []
        plain = lambda p: os.fspath(p).replace("\\\\?\\", "") if isinstance(p, (str, os.PathLike)) else ""  # noqa: E731
        real = builtins.open, os.scandir, os.listdir, backup.reading

        def opened(file, mode="r", *a, **k):
            seen.append(("open", mode, plain(file)))
            return real[0](file, mode, *a, **k)

        def read(path):  # (how the tool opens what it reads: not through open() on Windows)
            seen.append(("open", "rb", plain(path)))
            return real[3](path)

        def scanned(path="."):
            seen.append(("list", "", plain(path)))
            return real[1](path)

        def listed(path="."):
            seen.append(("list", "", plain(path)))
            return real[2](path)

        with mock.patch("builtins.open", opened), mock.patch.object(os, "scandir", scanned), \
                mock.patch.object(os, "listdir", listed), mock.patch.object(backup, "reading", read):
            yield seen


class Plan(Case):
    def test_a_plan_prints_each_set_and_writes_nothing(self):
        """Criterion 1: files and bytes to copy, to history, already there and duplicates by content per set; nothing
        is created anywhere, not even the state folder."""
        self.write("a", "x.txt", data=b"one")
        self.write("a", "sub", "y.bin", data=b"three")
        self.write("b", "x-again.txt", data=b"one")  # (a's content under another path)
        self.write("b", "z.txt", data=b"two")       # (the same size, other content)
        self.config([{"name": "a"}, {"name": "b"}])
        before = state_of(self.root)
        out = self.ok("--plan")
        self.assertEqual(state_of(self.root), before)
        self.assertFalse(os.path.exists(self.state))
        t = self.table(out)
        self.assertEqual((t["a"]["files"], t["a"]["copy"], t["a"]["link"]), (2, 2, 0), out)
        self.assertEqual((t["b"]["files"], t["b"]["copy"], t["b"]["link"]), (2, 1, 1), out)
        self.assertIn("to copy 3 files (11 B), duplicates by content 1 (3 B", out)
        self.assertIn("nothing is written", out)

        self.ok()
        self.write("a", "x.txt", data=b"changed")
        os.remove(os.path.join(self.src, "b", "z.txt"))
        before = state_of(self.root)
        t = self.table(self.ok("--plan"))
        self.assertEqual(state_of(self.root), before)
        self.assertEqual(t["a"], dict(files=2, copy=1, link=0, hist=0, same=1, skip=0, fail=0))
        self.assertEqual(t["b"], dict(files=1, copy=0, link=0, hist=1, same=1, skip=0, fail=0))

    def test_a_fast_plan_reads_no_file_and_goes_by_name_and_size(self):
        self.write("a", "x.txt", data=b"one")
        self.write("b", "x.txt", data=b"one")
        self.write("b", "other.txt", data=b"two")
        self.config([{"name": "a"}, {"name": "b"}])
        with self.watched() as seen:
            out = self.ok("--plan", "--fast")
        self.assertEqual([s for s in seen if s[0] == "open" and s[2].startswith(self.src)], [])
        self.assertEqual(self.table(out)["b"]["link"], 1, out)
        self.assertIn("duplicates by name and size 1", out)

    def test_a_plan_says_when_the_destination_is_not_there(self):
        self.write("a", "x.txt")
        self.config([{"name": "a"}])
        os.rmdir(self.dst)
        self.assertIn("not there now", self.ok("--plan"))
        self.assertFalse(os.path.exists(self.dst))


class Run(Case):
    def test_a_run_reproduces_the_trees_and_history_keeps_what_changed_or_went(self):
        """Criterion 2."""
        self.write("a", "x.txt", data=b"one")
        self.write("a", "sub", "y.bin", data=b"three")
        self.write("a", "empty", data=b"")
        self.write("b", "z.txt", data=b"two")
        self.config([{"name": "a"}, {"name": "b"}])
        out = self.ok()
        self.assertEqual(tree(self.current("a")), tree(os.path.join(self.src, "a")))
        self.assertEqual(tree(self.current("b")), tree(os.path.join(self.src, "b")))
        self.assertIn("backup: copied 4 files (11 B), linked 0 (0 B), 0 to history, 0 skipped", out)
        # (the copy has the source's time: a restored tree looks like the lost one)
        self.assertEqual(int(os.path.getmtime(self.current("a", "x.txt"))), int(os.path.getmtime(os.path.join(self.src, "a", "x.txt"))))
        self.write("a", "x.txt", data=b"one more")
        os.remove(os.path.join(self.src, "a", "sub", "y.bin"))
        t = self.table(self.ok())
        self.assertEqual((t["a"]["copy"], t["a"]["hist"], t["a"]["same"]), (1, 2, 1))
        self.assertEqual(tree(self.current("a")), {"x.txt": b"one more", "empty": b""})
        self.assertEqual(tree(os.path.join(self.dst, "history")), {f"{DAY}/a/x.txt": b"one", f"{DAY}/a/sub/y.bin": b"three"})
        # (the run's log locally and beside the backup, the index and the config too)
        for p in (os.path.join(self.state, "logs", f"{DAY}.log"), os.path.join(self.dst, "logs", f"{DAY}.log"),
                  os.path.join(self.dst, "index.sqlite"), os.path.join(self.dst, "config.json")):
            self.assertTrue(os.path.getsize(p), p)
        with open(os.path.join(self.dst, "logs", f"{DAY}.log"), encoding="utf-8") as f:
            self.assertIn("history a/sub/y.bin -> ", f.read())

    def test_an_unchanged_second_run_copies_nothing_and_reads_only_the_scrubs_slice(self):
        """Criterion 2: no listing of the destination, no file of it read but the one the scrub's budget takes."""
        for n in ("1.txt", "2.txt", "3.txt"):
            self.write("a", n, data=n.encode() * 10)
        self.config([{"name": "a"}], scrub_gb=1e-9)  # (one byte: the scrub still takes one file, the oldest check)
        self.ok()
        with self.watched() as seen:
            out = self.ok()
        there = [s for s in seen if s[2].startswith(self.dst)]
        self.assertEqual([s for s in there if s[0] == "list"], [])
        self.assertEqual(sorted({s[2] for s in there if s[0] == "open" and "r" in s[1]}), [self.current("a", "1.txt")])
        self.assertEqual(self.table(out)["a"], dict(files=3, copy=0, link=0, hist=0, same=3, skip=0, fail=0))
        self.assertIn("copied 0 files (0 B), linked 0 (0 B), 0 to history, 0 skipped, verified 1 (50 B), 0 failed", out)
        # (the next night takes the next: the whole backup is read again over time)
        with self.watched() as seen:
            self.ok()
        self.assertEqual(sorted({s[2] for s in seen if s[0] == "open" and "r" in s[1] and s[2].startswith(self.current())}),
                         [self.current("a", "2.txt")])

    def test_a_second_change_the_same_day_keeps_the_earlier_one_under_its_name(self):
        self.write("a", "x.txt", data=b"first")
        self.config([{"name": "a"}])
        self.ok()
        self.write("a", "x.txt", data=b"second!")
        self.ok()
        self.write("a", "x.txt", data=b"the third")
        self.ok()
        self.assertEqual(tree(os.path.join(self.dst, "history", DAY, "a")), {"x.txt": b"first", "x.txt.2": b"second!"})

    def test_a_touched_file_is_read_and_not_copied_again(self):
        p = self.write("a", "x.txt", data=b"same")
        self.config([{"name": "a"}])
        self.ok()
        os.utime(p, (time.time() - 50,) * 2)
        with mock.patch.object(backup.Backup, "store", side_effect=AssertionError("copied")):
            out = self.ok()
        self.assertEqual(self.table(out)["a"]["same"], 1)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))
        with self.watched() as seen:  # (and its new time is the index's: not read again)
            self.assertEqual(self.table(self.ok())["a"]["same"], 1)
        self.assertNotIn(p, [s[2] for s in seen])

    def test_a_set_without_history_replaces_a_changed_file_and_keeps_a_deleted_one(self):
        """The maintainer, 2026-12-23: transcripts grow every day; only a deletion keeps the last copy."""
        self.write("log", "session.jsonl", data=b"line 1\n")
        self.write("log", "old.jsonl", data=b"old\n")
        self.config([{"name": "log", "history": False}])
        self.ok()
        self.write("log", "session.jsonl", data=b"line 1\nline 2\n")
        os.remove(os.path.join(self.src, "log", "old.jsonl"))
        self.ok()
        self.assertEqual(tree(self.current("log")), {"session.jsonl": b"line 1\nline 2\n"})
        self.assertEqual(tree(os.path.join(self.dst, "history")), {f"{DAY}/log/old.jsonl": b"old\n"})

    def test_recent_files_wait_for_the_next_run(self):
        self.write("a", "old.txt", age=7200)
        self.write("a", "new.txt")
        self.config([{"name": "a"}], settle_seconds=3600)
        self.now = time.time()
        t = self.table(self.ok())
        self.assertEqual((t["a"]["copy"], t["a"]["skip"]), (1, 1))
        self.assertEqual(sorted(tree(self.current("a"))), ["old.txt"])

    def test_globs_take_names_at_any_depth_and_paths_from_the_sets_folder(self):
        for p in (("keep", "a.txt"), ("keep", "deep", "b.txt"), ("other", "c.txt"), ("keep", "__pycache__", "d.pyc"),
                  ("keep", "auth.json"), ("keep", "deep", "skip", "e.txt"), ("top.txt",)):
            self.write("a", *p)
        self.config([{"name": "a", "include": ["keep/"], "exclude": ["keep/deep/skip/"]}], exclude=["__pycache__", "auth*"])
        with self.watched() as seen:
            self.ok()
        self.assertEqual(sorted(tree(self.current("a"))), ["keep/a.txt", "keep/deep/b.txt"])
        # (a path's folder is found from the top: the set's other folders are not listed at all)
        self.assertNotIn(os.path.join(self.src, "a", "other"), [s[2] for s in seen if s[0] == "list"])
        g = backup.Globs(["*.wav", "kept/", "rebuild/cache/*.bin"])
        self.assertTrue(g.hit("x/y/ride.wav", "ride.wav") and g.hit("kept", "kept") and g.hit("rebuild/cache/a.bin", "a.bin"))
        self.assertFalse(g.hit("x/kept", "kept") or g.hit("rebuild/a.bin", "a.bin"))
        self.assertTrue(g.takes("kept/deep/file") and not g.takes("deep/kept.txt"))
        self.assertFalse(backup.Globs(["kept/", "a/b/"]).below("other"))
        self.assertTrue(backup.Globs(["kept/", "a/b/"]).below("a") and backup.Globs(["k*/x/"]).below("other"))

    def test_a_long_path_is_copied_and_kept_in_history(self):
        long = ("d" * 100, "e" * 100, "f" * 100, "file.txt")
        p = self.write("a", *long, data=b"deep")
        self.assertGreater(len(p), 300)
        if os.name == "nt":
            self.assertTrue(backup.lp(p).startswith("\\\\?\\" + self.root[:2]))
            self.assertEqual(backup.lp("\\\\nas\\share\\" + "x" * 300), "\\\\?\\UNC\\nas\\share\\" + "x" * 300)
            # (always the long form: the plain one opens ...\\nul as the device and strips a trailing dot)
            self.assertEqual(backup.lp("C:\\short\\nul"), "\\\\?\\C:\\short\\nul")
            self.assertEqual(backup.lp("C:/a/b. "), "\\\\?\\C:\\a\\b. ")
        self.config([{"name": "a"}])
        self.ok()
        self.assertEqual(tree(self.current("a")), {"/".join(long): b"deep"})
        self.write("a", *long, data=b"deeper")
        self.ok()
        self.assertEqual(tree(self.current("a")), {"/".join(long): b"deeper"})
        self.assertEqual(tree(self.history("a")), {"/".join(long): b"deep"})

    @unittest.skipUnless(os.name == "nt", "a file system that tells File from file keeps both")
    def test_a_rename_in_case_only_keeps_the_file(self):
        p = self.write("a", "Name.txt", data=b"same")
        self.config([{"name": "a"}])
        self.ok()
        os.rename(p, os.path.join(self.src, "a", "name.txt"))
        out = self.ok()
        self.assertEqual({k.lower(): v for k, v in tree(self.current("a")).items()}, {"name.txt": b"same"})
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")), out)
        self.assertEqual(self.index("SELECT path FROM files"), [("a/name.txt",)])

    def test_restore_md_says_how_each_set_goes_back(self):
        """Criterion 6."""
        self.write("raw", "osm", "x.pbf")
        os.makedirs(os.path.join(self.src, "work"))
        self.config([{"name": "raw"}, {"name": "reports", "mode": "reports", "root": "work"},
                     {"name": "repo", "mode": "git", "root": "work"}, {"name": "rel", "mode": "release", "root": "work"},
                     {"name": "wip", "mode": "work", "root": "work"}, {"name": "talk", "history": False}])
        self.run_tool(fetch=Releases(None))
        with open(os.path.join(self.dst, "RESTORE.md"), encoding="utf-8") as f:
            text = f.read()
        for want in ("`current/raw/`", os.path.join(self.src, "raw"), "current/reports/<checkout>/", "git clone git/repo.git",
                     "python -I tools/snapshot.py status", "`raw/ matches` and `data: 0 differences`",
                     "python -I tools/snapshot.py relink", "history/<day>/<set>/", "git apply uncommitted.patch",
                     "current/rel/<tag>/", "no history", "--reindex"):
            self.assertIn(want, text)


class Sources(Case):
    def test_a_source_that_is_not_there_is_not_read_as_deleted(self):
        self.write("a", "x.txt")
        self.write("b", "y.txt")
        self.config([{"name": "a"}, {"name": "b"}])
        self.ok()
        os.rename(os.path.join(self.src, "a"), os.path.join(self.src, "unplugged"))
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertRegex(out, r"FAILED a: .*src.a is not there: nothing of it is changed")
        self.assertEqual(sorted(tree(self.current())), ["a/x.txt", "b/y.txt"])
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))
        os.makedirs(os.path.join(self.src, "a"))  # (an empty folder where a disk is not mounted)
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("is empty while the backup holds 1 files of it", out)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))
        os.rmdir(os.path.join(self.src, "a"))
        os.rename(os.path.join(self.src, "unplugged"), os.path.join(self.src, "a"))
        self.assertEqual(self.table(self.ok())["a"], dict(files=1, copy=0, link=0, hist=0, same=1, skip=0, fail=0))

    def test_a_folder_that_cannot_be_listed_keeps_what_the_backup_holds_of_it(self):
        self.write("a", "open", "x.txt")
        self.write("a", "shut", "y.txt")
        self.write("a", "shut", "deep", "z.txt")
        self.config([{"name": "a"}])
        self.ok()
        os.remove(os.path.join(self.src, "a", "open", "x.txt"))
        real = os.scandir
        shut = os.path.join(self.src, "a", "shut")

        def scandir(path="."):
            if path == backup.lp(shut):
                raise PermissionError(13, "Access is denied", path)
            return real(path)

        with mock.patch.object(os, "scandir", scandir):
            code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("FAILED a/shut cannot be read (Access is denied): what the backup holds of it is left as it is", out)
        self.assertEqual(sorted(tree(self.current("a"))), ["shut/deep/z.txt", "shut/y.txt"])
        self.assertEqual(sorted(tree(self.history("a"))), ["open/x.txt"])
        # (another user's folder, which the config names: said as expected, in the plan too, and no failure)
        self.config([{"name": "a", "unreadable": ["sh*"]}])
        with mock.patch.object(os, "scandir", scandir):
            out = self.ok("--plan")
            self.assertIn("a/shut cannot be read (Access is denied), as the config expects: left out", out)
            self.assertIn("(1 folders cannot be read, as the config expects)", out)
            out = self.ok()
        self.assertIn("(1 folders cannot be read, as the config expects)", out)
        self.assertEqual(sorted(tree(self.current("a"))), ["shut/deep/z.txt", "shut/y.txt"])
        self.assertEqual(sorted(tree(self.history("a"))), ["open/x.txt"])
        self.assertEqual(self.table(self.ok())["a"]["same"], 2)  # (readable again: read like any folder)

    def test_a_file_that_cannot_be_read_is_reported_and_the_rest_is_copied(self):
        locked = self.write("a", "locked.db", data=b"in use")
        self.write("a", "free.txt")
        self.config([{"name": "a"}])
        real = backup.reading

        def reading(path):
            if path == locked:
                raise PermissionError(13, "The process cannot access the file", path)
            return real(path)

        with mock.patch.object(backup, "reading", reading):
            code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("FAILED a/locked.db: cannot be read (The process cannot access the file)", out)
        self.assertIn("1 failed", out)
        self.assertEqual(sorted(tree(self.current("a"))), ["free.txt"])
        self.assertEqual(self.run_tool("--status")[0], 1)
        self.assertEqual(self.table(self.ok())["a"]["copy"], 1)  # (free the next night: copied then)

    def test_a_file_that_changes_while_copied_is_tried_once_more_then_left(self):
        p = self.write("a", "busy.log", data=b"1")
        self.config([{"name": "a"}])
        real, calls = backup.Backup.copy, []

        def copy(job, src, part, *a):
            got = real(job, src, part, *a)
            if src == p and (not calls or calls[0] == "always"):
                with open(p, "ab") as f:  # (written while it was read)
                    f.write(b"+")
            calls.append("once") if not calls else None
            return got

        with mock.patch.object(backup.Backup, "copy", copy):
            out = self.ok()
        self.assertEqual(tree(self.current("a")), {"busy.log": b"1+"})
        self.assertEqual(self.table(out)["a"]["copy"], 1)
        self.write("a", "busy.log", data=b"again")
        calls[:] = ["always"]
        with mock.patch.object(backup.Backup, "copy", copy):
            out = self.ok()  # (not a failure: the next run has it)
        self.assertEqual(self.table(out)["a"]["skip"], 1)
        self.assertEqual(tree(self.current("a")), {"busy.log": b"1+"})
        self.assertEqual([n for n in os.listdir(self.current("a")) if ".part-" in n], [])

    def test_a_file_that_goes_while_copied_is_left_for_the_next_run(self):
        p = self.write("a", "temp.txt")
        self.config([{"name": "a"}])
        real = backup.Backup.copy

        def copy(job, src, part, *a):
            got = real(job, src, part, *a)
            if src == p:
                os.remove(p)
            return got

        with mock.patch.object(backup.Backup, "copy", copy):
            out = self.ok()
        self.assertEqual(self.table(out)["a"]["skip"], 1)
        self.assertEqual(tree(self.current()), {})


class Checkouts(Case):
    def checkout(self, name, **files):
        os.makedirs(os.path.join(self.src, "work", name, "tools"), exist_ok=True)
        for rel, data in files.items():
            self.write("work", name, *rel.split("/"), data=data)

    def test_every_checkouts_reports_are_found_and_a_folder_that_is_none_is_left_out(self):
        self.checkout("tram", **{"reports/a.txt": b"a", "src/main.js": b"code"})
        self.checkout("tram-7", **{"reports/shots/b.png": b"b"})
        self.checkout("tram-8")  # (no reports/)
        self.write("work", "notes", "reports", "c.txt")  # (no tools/: not a checkout)
        self.config([{"name": "reports", "mode": "reports", "root": "work"}])
        self.ok()
        self.assertEqual(tree(self.current("reports")), {"tram/a.txt": b"a", "tram-7/shots/b.png": b"b"})

    def test_a_checkout_that_went_moves_to_history_at_the_second_run_without_it_a_day_on(self):
        self.checkout("tram", **{"reports/a.txt": b"a"})
        self.checkout("tram-7", **{"reports/b.txt": b"b"})
        self.config([{"name": "reports", "mode": "reports", "root": "work"}])
        self.ok()
        away = os.path.join(self.root, "away")
        os.rename(os.path.join(self.src, "work", "tram-7"), away)
        out = self.ok()
        self.assertIn("1 of checkouts that went: to history at a later run", out)
        self.assertEqual(self.table(self.ok())["reports"]["hist"], 0)  # (a second run the same hour: not yet)
        os.rename(away, os.path.join(self.src, "work", "tram-7"))  # (it was only moved: back, and counted anew)
        self.ok()
        shutil.rmtree(os.path.join(self.src, "work", "tram-7"))
        self.now += 86400
        self.assertEqual(self.table(self.ok())["reports"]["hist"], 0)
        self.assertEqual(sorted(tree(self.current("reports"))), ["tram-7/b.txt", "tram/a.txt"])
        self.now += 86400
        self.assertEqual(self.table(self.ok("--plan"))["reports"]["hist"], 1)
        self.assertEqual(self.table(self.ok())["reports"]["hist"], 1)
        self.assertEqual(sorted(tree(self.current("reports"))), ["tram/a.txt"])
        self.assertEqual(tree(self.history("reports")), {"tram-7/b.txt": b"b"})

    def test_a_parent_that_is_not_there_moves_no_checkout_to_history(self):
        self.checkout("tram", **{"reports/a.txt": b"a"})
        self.config([{"name": "reports", "mode": "reports", "root": "work"}])
        self.ok()
        os.rename(os.path.join(self.src, "work"), os.path.join(self.src, "unplugged"))
        for _ in range(3):
            self.now += 86400
            self.assertEqual(self.run_tool()[0], 1)
        self.assertEqual(sorted(tree(self.current("reports"))), ["tram/a.txt"])
        self.assertEqual(self.index("SELECT * FROM gone"), [])

    def links(self):
        """A machine cache, a main checkout and a worktree whose raw/ and data/ are links into it."""
        cache = os.path.join(self.src, "cache")
        self.write("cache", "builds", "h1", data=b"built line")
        self.write("cache", "sources", "s1", data=b"a cell's answer")
        self.write("cache", "unzipped", "z9", "tile.tif", data=b"terrain")
        for name in ("tram", "tram-7"):
            self.checkout(name)
            for at, to in (("builds/h1", "data/line9.json"), ("sources/s1", "raw/cells/a.json"),
                           ("sources/s1", "raw/cells/b.json"), ("unzipped/z9/tile.tif", "raw/dem/tile.tif")):
                dst = os.path.join(self.src, "work", name, *to.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                os.link(os.path.join(cache, *at.split("/")), dst)
        self.write("work", "tram-7", "data", "line17.json", data=b"rebuilt here")
        # (a file with a link that is not the cache's: a local file all the same)
        os.link(os.path.join(self.src, "work", "tram-7", "data", "line17.json"), os.path.join(self.src, "work", "tram-7", "data", "copy.json"))
        self.write("work", "tram-7", "data", "truth.json", data=b"{}")
        return cache

    def test_a_worktrees_data_gives_only_the_files_that_are_not_links_into_the_cache(self):
        """Criterion 3: by the file's identity, with real hard links."""
        cache = self.links()
        self.config([{"name": "data", "root": os.path.join("work", "tram", "data")},
                     {"name": "data-local", "mode": "local", "root": "work", "skip": ["tram"], "exclude": ["truth.json"]}],
                    cache=cache)
        with self.watched() as seen:
            out = self.ok(links=True)
        self.assertEqual(tree(self.current("data")), {"line9.json": b"built line"})
        self.assertEqual(tree(self.current("data-local")), {"tram-7/line17.json": b"rebuilt here", "tram-7/copy.json": b"rebuilt here"})
        self.assertEqual(self.table(out)["data-local"], dict(files=2, copy=1, link=1, hist=0, same=0, skip=0, fail=0))
        # (told apart without reading: the worktree's link to the cache is never opened)
        self.assertNotIn(os.path.join(self.src, "work", "tram-7", "data", "line9.json"), [s[2] for s in seen if s[0] == "open"])
        # (published since: the file is a link now, and the backup's copy goes to history)
        os.remove(os.path.join(self.src, "work", "tram-7", "data", "copy.json"))
        self.write("cache", "builds", "h2", data=b"rebuilt here")
        os.remove(os.path.join(self.src, "work", "tram-7", "data", "line17.json"))
        os.link(os.path.join(cache, "builds", "h2"), os.path.join(self.src, "work", "tram-7", "data", "line17.json"))
        self.ok(links=True)
        self.assertEqual(tree(self.current("data-local")), {})

    def test_a_tree_counts_its_files_that_are_not_links_into_the_cache(self):
        """The main checkout's raw/ holds files of no snapshot beside the linked ones (manuals, photos): copied like
        any file, and counted apart, since they exist nowhere else."""
        cache = self.links()
        self.write("work", "tram", "raw", "reference", "manual.pdf", data=b"a scanned manual")
        self.write("work", "tram", "raw", "photos", "tram.jpg", data=b"a photo")
        self.config([{"name": "raw", "root": os.path.join("work", "tram", "raw")}, {"name": "other", "root": "cache"}], cache=cache)
        note = "(2 files, 23 B, are not links into the machine cache: they exist nowhere else)"
        out = self.ok("--plan")
        self.assertEqual([ln.split()[0] for ln in out.splitlines() if note in ln], ["raw"], out)
        out = self.ok(links=True)
        self.assertEqual([ln.split()[0] for ln in out.splitlines() if note in ln], ["raw"], out)
        self.assertEqual(tree(self.current("raw")), tree(os.path.join(self.src, "work", "tram", "raw")))

    def test_a_worktrees_raw_gives_its_own_files_too(self):
        """Readings not yet in a snapshot lie in a worktree's raw/ beside its links: the rule of data/, by `folder`."""
        cache = self.links()
        self.write("work", "tram-7", "raw", "street-reading", "junction-12.json", data=b"read from the photo")
        self.config([{"name": "raw-local", "mode": "local", "folder": "raw", "root": "work"}], cache=cache)
        self.ok()
        self.assertEqual(tree(self.current("raw-local")), {"tram-7/street-reading/junction-12.json": b"read from the photo"})
        with mock.patch("sys.stderr", io.StringIO()):
            self.config([{"name": "a", "folder": "raw"}])  # (a tree has no checkouts' folder to name)
            self.assertEqual(self.run_tool()[0], 2)

    def junction(self, link, target):
        """A real junction (Windows) or a folder's symbolic link (elsewhere); the test is skipped where none can be made."""
        os.makedirs(os.path.dirname(link), exist_ok=True)
        try:
            if os.name == "nt":
                r = subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, text=True)
                if r.returncode:
                    raise OSError(r.stderr.strip() or r.stdout.strip())
                self.addCleanup(lambda: os.path.lexists(link) and os.rmdir(link))  # (the link, not what it points at)
            else:
                os.symlink(target, link, target_is_directory=True)
        except OSError as e:
            self.skipTest(f"no junction or symbolic link can be made here: {e}")

    def test_a_junction_is_never_followed_and_is_written_down(self):
        """The maintainer's machine, 2026-12-24: worktrees whose raw/ or data/ is a junction to another checkout's.
        Followed, the same tree would be copied once per worktree."""
        cache = self.links()
        main = os.path.join(self.src, "work", "tram")
        self.write("work", "tram", "data", "own.bin", data=b"built in the main checkout")
        self.write("work", "tram", "reports", "a.txt", data=b"a")
        self.checkout("tram-9", **{"reports/b.txt": b"b"})
        nine = os.path.join(self.src, "work", "tram-9")
        self.junction(os.path.join(nine, "data"), os.path.join(main, "data"))        # (a checkout's folder itself)
        self.junction(os.path.join(nine, "reports", "raw"), os.path.join(main, "raw"))  # (a folder inside one)
        self.junction(os.path.join(self.src, "work", "tram-link"), main)             # (a whole checkout)
        self.write("plain", "x.txt")
        self.junction(os.path.join(self.src, "plain", "sub", "elsewhere"), os.path.join(main, "raw"))
        self.config([{"name": "reports", "mode": "reports", "root": "work"},
                     {"name": "data-local", "mode": "local", "root": "work"}, {"name": "plain"}], cache=cache)
        out = self.ok()
        got = tree(self.current())
        lines = lambda key: [ln.split("\t") for ln in got[key].decode().splitlines() if not ln.startswith("#")]  # noqa: E731
        self.assertEqual(sorted(got), ["data-local/tram-7/copy.json", "data-local/tram-7/line17.json", "data-local/tram-7/truth.json",
                                       "data-local/tram-9/LINKS.txt", "data-local/tram/own.bin", "plain/LINKS.txt", "plain/x.txt",
                                       "reports/tram-9/LINKS.txt", "reports/tram-9/b.txt", "reports/tram/a.txt"], out)
        self.assertEqual(lines("data-local/tram-9/LINKS.txt"), [[".", os.path.join(main, "data")]])
        self.assertEqual(lines("reports/tram-9/LINKS.txt"), [["raw", os.path.join(main, "raw")]])
        self.assertEqual(lines("plain/LINKS.txt"), [["sub/elsewhere", os.path.join(main, "raw")]])
        self.assertIn(b"mklink /J", got["plain/LINKS.txt"])
        t = self.table(self.ok())  # (the listing is the same: not copied again)
        self.assertEqual((t["reports"]["copy"], t["data-local"]["copy"], t["plain"]["copy"], t["plain"]["same"]), (0, 0, 0, 2))
        self.assertTrue(os.path.exists(os.path.join(main, "raw", "cells", "a.json")))  # (nothing was done to the target)

    @unittest.skipUnless(GIT, "git is not on PATH")
    def test_uncommitted_work_does_not_go_through_a_junction(self):
        self.write("big", "one.bin", data=b"another checkout's file")
        repo = os.path.join(self.src, "work", "tram")
        os.makedirs(repo)
        subprocess.run([GIT, "init", "--quiet", "-b", "main", repo], check=True, capture_output=True)
        self.write("work", "tram", "a.txt")
        subprocess.run([GIT, "-C", repo, "add", "."], check=True, capture_output=True)
        subprocess.run([GIT, "-C", repo, "-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
                        "commit", "--quiet", "-m", "first"], check=True, capture_output=True)
        self.write("work", "tram", "new.txt", data=b"untracked")
        self.junction(os.path.join(repo, "scratch", "linked"), os.path.join(self.src, "big"))
        self.config([{"name": "wip", "mode": "work", "root": "work"}])
        self.ok()
        got = tree(self.current("wip"))
        self.assertEqual(sorted(got), ["tram/LINKS.txt", "tram/untracked/new.txt"])
        self.assertIn(("scratch/linked\t" + os.path.join(self.src, "big")).encode(), got["tram/LINKS.txt"])

    def test_reports_leave_out_links_into_the_cache(self):
        """Point 6 of the review of #1506: clones kept under reports/ link their raw/ and data/ into the cache, 30.6 GB
        of the first plan's duplicates. They are the store's, and a destination's links are not to be relied on."""
        cache = self.links()
        clone = os.path.join(self.src, "work", "tram-7", "reports", "rebuild", "issue-1")
        os.makedirs(os.path.join(clone, "raw"))
        os.link(os.path.join(cache, "sources", "s1"), os.path.join(clone, "raw", "a.json"))
        self.write("work", "tram-7", "reports", "rebuild", "issue-1", "raw", "plain-copy.json", data=b"a cell's answer")
        self.write("work", "tram-7", "reports", "rebuild", "issue-1", "result.txt", data=b"measured")
        self.config([{"name": "reports", "mode": "reports", "root": "work"}], cache=cache)
        out = self.ok(links=False)
        self.assertEqual(tree(self.current("reports")), {"tram-7/rebuild/issue-1/raw/plain-copy.json": b"a cell's answer",
                                                         "tram-7/rebuild/issue-1/result.txt": b"measured"})
        self.assertIn("(1 links into the machine cache left out)", out)
        self.assertIn("(1 links into the machine cache left out)", self.ok("--plan"))
        self.config([{"name": "reports", "mode": "reports", "root": "work"}])  # (no cache to tell by: all of it)
        self.ok(links=False)
        self.assertEqual(len(tree(self.current("reports"))), 3)

    def test_checkouts_one_folder_deeper_are_found_with_depth(self):
        """An assistant's own worktrees lie one folder down, each in a folder of its own, all under the same name."""
        for n in ("a1b2", "c3d4"):
            os.makedirs(os.path.join(self.src, "wts", n, "tram", "tools"))
            self.write("wts", n, "tram", "reports", "r.txt", data=n.encode())
        self.write("wts", "notes", "x.txt")
        self.config([{"name": "reports", "mode": "reports", "root": "wts", "depth": 2}], scrub_gb=1)
        self.ok()
        self.assertEqual(tree(self.current("reports")), {"a1b2+tram/r.txt": b"a1b2", "c3d4+tram/r.txt": b"c3d4"})
        os.remove(self.current("reports", "c3d4+tram", "r.txt"))  # (and the scrub finds such a checkout's source)
        self.assertIn("reports/c3d4+tram/r.txt is missing in the destination: copied again", self.ok())

    def test_without_the_cache_a_data_set_is_left_as_it_is(self):
        self.links()
        self.config([{"name": "data-local", "mode": "local", "root": "work"}], cache=os.path.join(self.src, "no-cache"))
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("a link into it cannot be told from a local file: nothing of it is changed", out)
        self.assertEqual(tree(self.current()), {})

    def test_raw_linked_in_several_checkouts_is_stored_once(self):
        """Criterion 3: one copy in the destination, the other paths links to it; each file read once."""
        self.links()
        self.config([{"name": "raw", "root": os.path.join("work", "tram", "raw")},
                     {"name": "raw-7", "root": os.path.join("work", "tram-7", "raw")}])
        with self.watched() as seen:
            out = self.ok(links=True)
        t = self.table(out)
        self.assertEqual((t["raw"]["copy"], t["raw"]["link"], t["raw-7"]["copy"], t["raw-7"]["link"]), (2, 1, 0, 3), out)
        self.assertIn("copied 2 files (22 B), linked 4 (52 B)", out)
        same = [self.current("raw", "cells", "a.json"), self.current("raw", "cells", "b.json"),
                self.current("raw-7", "cells", "a.json"), self.current("raw-7", "cells", "b.json")]
        self.assertTrue(all(os.path.samefile(same[0], p) for p in same))
        self.assertEqual(os.stat(same[0]).st_nlink, 4)
        self.assertEqual(tree(self.current("raw-7")), tree(os.path.join(self.src, "work", "tram-7", "raw")))
        read = {s[2] for s in seen if s[0] == "open" and "cells" in s[2] and s[2].startswith(self.src)}  # (once, however opened)
        self.assertEqual(len(read), 1, read)
        # (linked paths are one file to the scrub: read once, all of them verified)
        self.config([{"name": "raw", "root": os.path.join("work", "tram", "raw")},
                     {"name": "raw-7", "root": os.path.join("work", "tram-7", "raw")}], scrub_gb=1)
        self.assertIn("scrub: 2 files (22 B) read again", self.ok(links=True))
        self.assertEqual(self.index("SELECT COUNT(*) FROM files WHERE verified > ?", self.now - 5), [(6,)])

    def test_a_destination_without_links_gets_copies_and_they_are_counted(self):
        self.links()
        self.config([{"name": "raw", "root": os.path.join("work", "tram", "raw")},
                     {"name": "raw-7", "root": os.path.join("work", "tram-7", "raw")}])
        out = self.ok(links=False)
        self.assertIn("copied 6 files (74 B), linked 0 (0 B)", out)
        self.assertIn("52 B held twice (no links there)", out)
        self.assertEqual(os.stat(self.current("raw", "cells", "a.json")).st_nlink, 1)
        self.assertEqual(tree(self.current("raw-7")), tree(os.path.join(self.src, "work", "tram-7", "raw")))

    def test_the_destination_is_tried_for_links_and_the_try_removed(self):
        self.links()
        self.config([{"name": "raw", "root": os.path.join("work", "tram", "raw")}])
        out = self.ok()
        self.assertIn("content the backup holds already is linked", out)
        self.assertEqual([n for n in os.listdir(self.dst) if n.startswith(".probe")], [])
        self.assertEqual(os.stat(self.current("raw", "cells", "a.json")).st_nlink, 2)


class Scrub(Case):
    def spoil(self, *path):
        p = self.current(*path)
        st = os.stat(p)
        with open(p, "r+b") as f:
            f.write(b"X")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))  # (silent damage: no size or time says so)

    def test_a_damaged_file_is_found_reported_and_copied_again_from_an_unchanged_source(self):
        """Criterion 4."""
        self.write("a", "x.txt", data=b"good content")
        self.write("a", "y.txt", data=b"other")
        self.config([{"name": "a"}], scrub_gb=1)
        self.ok()
        self.spoil("a", "x.txt")
        out = self.ok()  # (repaired in the run that found it)
        self.assertIn("a/x.txt does not hold what was copied: copied again from its unchanged source", out)
        self.assertIn("scrub: 2 files (17 B) read again in the destination, 1 damaged or missing, 1 copied again", out)
        self.assertEqual(tree(self.current("a"))["x.txt"], b"good content")
        self.assertEqual(tree(self.history("a")), {"x.txt.corrupt": b"Xood content"})
        self.assertEqual(self.index("SELECT COUNT(*) FROM files WHERE bad IS NOT NULL"), [(0,)])
        os.remove(self.current("a", "y.txt"))
        self.assertIn("a/y.txt is missing in the destination: copied again", self.ok())
        self.assertEqual(tree(self.current("a")), tree(os.path.join(self.src, "a")))

    def test_with_a_changed_source_the_damage_is_only_reported_until_the_new_version_is_copied(self):
        """Criterion 4."""
        p = self.write("a", "x.txt", data=b"good content", age=500)
        self.config([{"name": "a"}], scrub_gb=1)
        self.ok()
        self.spoil("a", "x.txt")
        real = backup.Backup.scrub

        def scrub(job):  # (the source changes after the run looked at it and before the scrub reads the destination)
            with open(p, "wb") as f:
                f.write(b"a newer version")
            return real(job)

        with mock.patch.object(backup.Backup, "scrub", scrub):
            code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("FAILED a/x.txt does not hold what was copied: its source has changed or gone since, so it is only reported", out)
        self.assertIn("1 damaged in the destination", out)
        self.assertEqual(tree(self.current("a")), {"x.txt": b"Xood content"})
        self.assertEqual(self.run_tool("--status")[0], 1)
        out = self.ok()  # (the next run copies the new version; what was damaged stays as evidence)
        self.assertEqual(tree(self.current("a")), {"x.txt": b"a newer version"})
        self.assertEqual(tree(self.history("a")), {"x.txt.corrupt": b"Xood content"})

    def test_a_source_that_lost_the_content_too_repairs_nothing(self):
        p = self.write("a", "x.txt", data=b"good content")
        self.config([{"name": "a"}], scrub_gb=1)
        self.ok()
        self.spoil("a", "x.txt")
        st = os.stat(p)
        with open(p, "wb") as f:
            f.write(b"bad  content")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("its source does not hold the recorded content either", out)
        self.assertEqual(tree(self.current("a")), {"x.txt": b"Xood content"})


class Control(Case):
    def child(self, code, *args):
        return subprocess.Popen([sys.executable, "-I", "-c", code, TOOLS, self.cfg, *args], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def test_a_run_killed_mid_copy_leaves_no_half_file_and_the_next_run_completes(self):
        """Criterion 5: the process ends, with no cleanup, when the first copy is written and not yet renamed."""
        self.write("a", "big.bin", data=b"0123456789" * 1000)
        self.write("a", "z.txt", data=b"z")
        self.config([{"name": "a"}])
        p = self.child("import os, sys; sys.path.insert(0, sys.argv[1]); import backup\n"
                       "backup.os.fsync = lambda fd: os._exit(9)\n"
                       "sys.exit(backup.main(['--config', sys.argv[2]]))")
        out, err = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 9, err)
        left = sorted(tree(self.current("a")))
        self.assertEqual(len(left), 1, left)
        self.assertRegex(left[0], r"^big\.bin\.part-\d+$")
        self.assertTrue(os.path.exists(os.path.join(self.state, "backup.lock")))  # (a dead run's lock: taken again)
        out = self.ok()
        self.assertIn("removed the part an earlier run left", out)
        self.assertEqual(tree(self.current("a")), tree(os.path.join(self.src, "a")))

    def test_files_a_killed_run_copied_and_did_not_index_are_found_and_not_copied_again(self):
        self.write("a", "x.txt", data=b"copied already")
        self.config([{"name": "a"}])
        self.ok()
        os.remove(os.path.join(self.state, "index.sqlite"))
        with mock.patch.object(backup.Backup, "store", side_effect=AssertionError("copied")):
            out = self.ok()
        self.assertEqual(self.table(out)["a"]["same"], 1)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))

    def test_two_runs_never_overlap_and_a_dead_runs_lock_is_taken(self):
        self.write("a", "x.txt")
        self.config([{"name": "a"}])
        os.makedirs(self.state)
        with open(os.path.join(self.state, "backup.lock"), "w") as f:
            f.write("pid 4 since 2026-01-01 07:15\n")  # (left by a run that died: nothing holds it)
        self.ok()
        p = self.child("import os, sys; sys.path.insert(0, sys.argv[1]); import backup\n"
                       "fd, who = backup.lock(sys.argv[3]); print('held' if fd is not None else who, flush=True)\n"
                       "sys.stdin.read()", os.path.join(self.state, "backup.lock"))
        try:
            self.assertEqual(p.stdout.readline().strip(), "held")
            self.write("a", "y.txt", data=b"later")
            code, out = self.run_tool()
            self.assertEqual(code, 1)
            self.assertRegex(out, rf"another run holds the lock \(pid {p.pid} since .*\): nothing done")
            self.assertEqual(sorted(tree(self.current("a"))), ["x.txt"])
            self.assertEqual(self.run_tool("--reindex")[0], 1)
        finally:
            p.communicate("", timeout=30)
        self.assertEqual(self.table(self.ok())["a"]["copy"], 1)

    def test_a_run_lowers_its_own_priority(self):
        """In a process of its own: the test's keeps its priority (setUp)."""
        code = ("import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); import backup; backup.polite()\n"
                "k = ctypes.WinDLL('kernel32') if os.name == 'nt' else None\n"
                "if k: k.GetCurrentProcess.restype = ctypes.c_void_p; k.GetPriorityClass.argtypes = [ctypes.c_void_p]\n"
                "print(k.GetPriorityClass(k.GetCurrentProcess()) == 0x4000 if k else os.nice(0) >= 10)")
        p = self.child(code)
        out, err = p.communicate(timeout=60)
        self.assertEqual((p.returncode, out.strip()), (0, "True"), err)

    def test_a_missing_destination_ends_the_run_with_one_line_and_is_not_created(self):
        self.write("a", "x.txt")
        self.config([{"name": "a"}])
        os.rmdir(self.dst)
        code, out = self.run_tool()
        self.assertEqual(code, 3)
        self.assertEqual(out.strip(), f"backup: the destination {self.dst} is not there: nothing done")
        self.assertFalse(os.path.exists(self.dst))
        code, out = self.run_tool("--status")
        self.assertEqual(code, 1)
        self.assertIn("exit 3: backup: the destination", out)

    def test_a_destination_that_goes_mid_run_ends_the_run(self):
        for i in range(5):
            self.write("a", f"{i}.txt")
        self.config([{"name": "a"}])
        real = backup.Backup.put_once

        def put_once(job, key, *a):
            if key == "a/2.txt":
                os.rename(self.dst, self.dst + ".away")
            return real(job, key, *a)

        with mock.patch.object(backup.Backup, "put_once", put_once):
            code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("stopped: the destination does not answer any more", out)
        self.assertFalse(os.path.exists(self.dst))

    def test_status_says_the_last_runs_time_age_and_line(self):
        self.write("a", "x.txt")
        self.config([{"name": "a"}])
        code, out = self.run_tool("--status")
        self.assertEqual((code, out.strip()), (1, f"backup: no run is recorded in {self.state}"))
        self.now = time.time() - 3600
        self.ok()
        code, out = self.run_tool("--status")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"^backup: last run \d{4}-\d\d-\d\d \d\d:\d\d, 60 min ago, exit 0: backup: copied 1 files \(1 B\)")
        out = io.StringIO()
        self.assertEqual(backup.status(backup.Config(self.cfg), out, now=time.time() + 37 * 3600), 1)
        self.assertIn("over 36 h: a night was missed", out.getvalue())

    def test_reindex_takes_the_destinations_index_or_reads_the_files(self):
        self.write("a", "x.txt", data=b"one")
        self.write("a", "sub", "y.txt", data=b"two!")
        self.config([{"name": "a"}])
        self.ok()
        before = self.index("SELECT path, size, mtime, sha256 FROM files ORDER BY path")
        shutil.rmtree(self.state)  # (the local disk is lost: the destination has the index of the last run)
        self.assertIn("index taken from the destination and checked against current/: 2 files as indexed (unverified: the "
                      "scrub reads them first), 0 read", self.ok("--reindex"))
        self.assertEqual(self.index("SELECT path, size, mtime, sha256 FROM files ORDER BY path"), before)
        self.assertEqual(self.table(self.ok())["a"], dict(files=2, copy=0, link=0, hist=0, same=2, skip=0, fail=0))
        # (no index anywhere: every file is read; one that is gone from the destination is dropped, a part removed)
        shutil.rmtree(self.state)
        os.remove(os.path.join(self.dst, "index.sqlite"))
        with open(self.current("a", "left.bin.part-123"), "wb") as f:
            f.write(b"half")
        out = self.ok("--reindex")
        self.assertIn("0 files as indexed (unverified: the scrub reads them first), 2 read and hashed, 0 paths dropped "
                      "(not there), 1 parts removed", out)
        self.assertEqual(self.index("SELECT path, size, sha256 FROM files ORDER BY path"), [r[:2] + r[3:] for r in before])
        self.assertEqual(sorted(tree(self.current("a"))), ["sub/y.txt", "x.txt"])
        with mock.patch.object(backup.Backup, "store", side_effect=AssertionError("copied")):
            self.assertEqual(self.table(self.ok())["a"]["same"], 2)
        os.remove(self.current("a", "x.txt"))
        self.assertIn("1 paths dropped (not there)", self.ok("--reindex"))
        self.assertEqual(self.table(self.ok())["a"]["copy"], 1)

    def test_a_config_that_is_wrong_is_said_with_exit_2(self):
        for text in ("{", '{"sets": []}', json.dumps({"destination": self.dst, "sets": [{"name": "a", "mode": "zip", "root": "x"}]}),
                     json.dumps({"destination": self.dst, "sets": [{"name": "a b", "mode": "tree", "root": "x"}]}),
                     json.dumps({"destination": self.dst, "sets": [{"name": n, "mode": "tree", "root": "x"} for n in "aa"]}),
                     json.dumps({"destination": "%NO_SUCH_VARIABLE_HERE%", "sets": []})):
            with open(self.cfg, "w", encoding="utf-8") as f:
                f.write(text)
            with mock.patch("sys.stderr", io.StringIO()) as err:
                self.assertEqual(self.run_tool()[0], 2, text)
            self.assertIn("backup: ", err.getvalue())
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(backup.main(["--config", os.path.join(self.root, "none.json"), "--plan"]), 2)
            self.assertEqual(self.run_tool("--plan", "--status")[0], 2)
        with mock.patch.dict(os.environ, {"TRAMDATA_CACHE": os.path.join(self.root, "tramdata", "cache")}):
            os.environ.pop("TRAM_BACKUP", None)
            self.assertEqual(backup.default_config(), os.path.join(self.root, "tramdata", "backup", "backup.json"))


class Review(Case):
    """What the independent review of PR #1506 found (2026-12-24), each as it was reproduced."""

    def rows(self):
        """Every row of the index against the destination's file: what disagrees."""
        cur = tree(self.current()) if os.path.isdir(self.current()) else {}
        rows = dict(self.index("SELECT path, sha256 FROM files"))
        return ([(p, "a row without a file") for p in rows if p not in cur]
                + [(p, "a file without a row") for p in cur if p not in rows]
                + [(p, "the row's hash is not the file's") for p in rows if p in cur and hashlib.sha256(cur[p]).hexdigest() != rows[p]])

    def test_a_file_being_read_can_be_removed_and_renamed(self):
        """Point 4: a job's os.remove or rename of a file the backup read got PermissionError on Windows."""
        q, r = (self.write("a", n, data=b"old" * 100) for n in ("scratch.bin", "log.txt"))
        with backup.reading(q) as f, backup.reading(r):
            first = f.read(3)
            os.remove(q)
            os.rename(r, r + ".moved")
            self.assertEqual(first + f.read(), b"old" * 100)  # (the reader has the file it opened, to its end)
        self.assertFalse(os.path.exists(q))
        with self.assertRaises(FileNotFoundError):
            backup.reading(q)
        with self.assertRaises((IsADirectoryError, PermissionError)):
            backup.reading(self.src)

    def test_no_source_is_open_while_the_destination_is_written(self):
        """Point 4: a rename over an open file Windows refuses whatever the sharing, and tools/atomic.py's write is
        one. So a job's write over a source succeeds while the file's copy goes to the destination, however slow."""
        p = self.write("a", "out.json", data=b"old" * 100)
        self.config([{"name": "a"}])
        real, job = builtins.open, []

        def opened(file, mode="r", *a, **k):
            if ".part-" in str(file) and "out.json" in str(file) and not job:  # (the destination's part is being made)
                with real(p + ".tmp", "wb") as tmp:
                    tmp.write(b"written by a job meanwhile")
                os.replace(p + ".tmp", p)
                job.append("wrote")
            return real(file, mode, *a, **k)

        with mock.patch("builtins.open", opened):
            out = self.ok()
        self.assertEqual(job, ["wrote"], out)
        self.assertEqual(tree(self.current("a")), {"out.json": b"written by a job meanwhile"})  # (seen, and copied again)

    def test_a_set_without_history_keeps_what_a_file_held_unless_it_only_grew(self):
        """Point 2: a transcript truncated to nothing replaced the backup's only copy, with exit 0."""
        good = b"good transcript line\n" * 1000
        for n in ("cut.jsonl", "short.jsonl", "rewritten.jsonl", "longer.jsonl", "grown.jsonl", "grown-by-none.jsonl"):
            self.write("tr", n, data=good, age=4000)
        self.config([{"name": "tr", "history": False}])
        self.ok()
        self.write("tr", "cut.jsonl", data=b"", age=2000)                        # (truncated by a crash)
        self.write("tr", "short.jsonl", data=good[:500], age=2000)
        self.write("tr", "rewritten.jsonl", data=b"G" + good[1:], age=2000)       # (the same length, another start)
        self.write("tr", "longer.jsonl", data=b"another file\n" + good, age=2000)
        self.write("tr", "grown.jsonl", data=good + b"one more line\n", age=2000)
        self.write("tr", "grown-by-none.jsonl", data=good, age=2000)               # (touched)
        self.ok()
        self.assertEqual(tree(self.current("tr")), tree(os.path.join(self.src, "tr")))
        self.assertEqual(tree(self.history("tr")), dict.fromkeys(("cut.jsonl", "short.jsonl", "rewritten.jsonl", "longer.jsonl"), good))
        self.assertEqual(self.rows(), [])

    def kill(self, key, when="record"):
        """A run whose process ends, with no cleanup, as it reaches the index's row of `key` (the file is under its
        name by then) or its rename."""
        p = subprocess.run([sys.executable, "-I", "-c", (
            "import os, sys; sys.path.insert(0, sys.argv[1]); import backup\n"
            "real = backup.Backup.record\n"
            "backup.Backup.record = lambda job, key, *a, **k: os._exit(9) if key == sys.argv[3] else real(job, key, *a, **k)\n"
            "sys.exit(backup.main(['--config', sys.argv[2]]))"), TOOLS, self.cfg, key], capture_output=True, text=True)
        self.assertEqual(p.returncode, 9, p.stderr)

    def test_a_run_killed_after_a_rename_leaves_no_row_of_the_earlier_content(self):
        """Point 3: the row still named the old content at a path that held the new, and a later file with the old
        content was linked to it: a backup of the wrong bytes, with exit 0."""
        old, new = b"OLD-" * 2000, b"NEW-content-of-another-length" * 500
        self.write("s", "z", "p.bin", data=old, age=9000)
        self.config([{"name": "s"}])
        self.ok(links=True)
        self.write("s", "z", "p.bin", data=new, age=8000)
        self.kill("s/z/p.bin")
        self.assertEqual(tree(self.current("s")), {"z/p.bin": new})
        self.assertEqual(self.index("SELECT path FROM files WHERE sha256=?", hashlib.sha256(old).hexdigest()), [])
        self.write("s", "a", "copy-of-old.bin", data=old, age=7000)  # (the old state, kept under another name)
        self.ok(links=True)
        self.assertEqual(tree(self.current("s")), {"z/p.bin": new, "a/copy-of-old.bin": old})
        self.assertEqual(self.rows(), [])
        # (and history has the old version once, not the new as well; under the day of the killed run)
        self.assertEqual(list(tree(os.path.join(self.dst, "history")).values()), [old])

    def test_a_path_is_looked_at_before_another_is_linked_to_it(self):
        """Point 3: whatever made a row stale, a link goes only to a file that is what its row says."""
        old = b"OLD-" * 2000
        self.write("s", "z", "p.bin", data=old, age=9000)
        self.write("s", "z", "q.bin", data=b"QQQQ" * 2000, age=9000)
        self.config([{"name": "s"}])
        self.ok(links=True)
        for name, data in (("p.bin", b"other bytes of another length"), ("q.bin", b"qqqq" * 2000)):
            with open(self.current("s", "z", name), "wb") as f:  # (the path holds something else now; q at the same size)
                f.write(data)
        self.write("s", "a", "p-again.bin", data=old, age=7000)
        self.write("s", "a", "q-again.bin", data=b"QQQQ" * 2000, age=7000)
        out = self.ok(links=True)
        got = tree(self.current("s"))
        self.assertEqual((got["a/p-again.bin"], got["a/q-again.bin"]), (old, b"QQQQ" * 2000), out)
        self.assertEqual(self.table(out)["s"]["link"], 0)

    def test_reindex_does_not_take_an_older_index_on_its_word(self):
        """Point 3: the destination's copy of the index was older than current/ (the run after it was killed before
        its end); --reindex kept its rows by size, and the next run linked to one."""
        old, new = b"OLD-" * 2000, b"NEW-" * 2000  # (the same size)
        self.write("s", "z", "p.bin", data=old, age=9000)
        self.write("s", "z", "kept.bin", data=b"kept", age=9000)
        self.config([{"name": "s"}], scrub_gb=1)
        self.ok(links=True)
        with open(os.path.join(self.dst, "index.sqlite"), "rb") as f:
            earlier = f.read()
        self.write("s", "z", "p.bin", data=new, age=8000)
        self.ok(links=True)
        with open(os.path.join(self.dst, "index.sqlite"), "wb") as f:
            f.write(earlier)
        shutil.rmtree(self.state)  # (the disk was lost)
        self.ok("--reindex")
        self.assertEqual(self.index("SELECT COUNT(*) FROM files WHERE verified > 0"), [(0,)])
        self.write("s", "a", "copy-of-old.bin", data=old, age=7000)
        out = self.ok(links=True)
        self.assertEqual(tree(self.current("s"))["a/copy-of-old.bin"], old, out)
        self.assertEqual(self.rows(), [])
        self.assertIn("scrub: 1 files (4 B) read again", out)  # (what was taken unread is read first: kept.bin)
        self.assertEqual(self.index("SELECT COUNT(*) FROM files WHERE verified = 0"), [(0,)])
        # (a row taken unread whose file is damaged: a touched source does not make it "the same")
        shutil.rmtree(self.state)
        self.ok("--reindex")
        with open(self.current("s", "z", "kept.bin"), "wb") as f:
            f.write(b"kepT")
        os.utime(os.path.join(self.src, "s", "z", "kept.bin"), (time.time() - 50,) * 2)
        self.ok(links=True)
        self.assertEqual(tree(self.current("s"))["z/kept.bin"], b"kept")
        self.assertEqual(self.rows(), [])

    def test_status_after_a_killed_run_says_so(self):
        """Point 7: it showed the run before, with exit 0."""
        self.write("a", "x.txt")
        self.config([{"name": "a"}])
        self.ok()
        self.assertEqual(self.run_tool("--status")[0], 0)
        self.write("a", "y.txt", data=b"later")
        self.kill("a/y.txt")
        code, out = self.run_tool("--status")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"^backup: the run started \d{4}-\d\d-\d\d \d\d:\d\d did not end .*: a failed run; the last that ended, .*: exit 0")
        self.ok()
        self.assertEqual(self.run_tool("--status")[0], 0)
        # (a run that is going holds the lock: said, with the last that ended)
        p = subprocess.Popen([sys.executable, "-I", "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import backup\n"
                              "fd, who = backup.lock(sys.argv[2]); print('held', flush=True); sys.stdin.read()", TOOLS,
                              os.path.join(self.state, "backup.lock")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(p.stdout.readline().strip(), "held")
            with open(os.path.join(self.state, "last-run.json"), encoding="utf-8") as f:
                last = json.load(f)
            with open(os.path.join(self.state, "last-run.json"), "w", encoding="utf-8") as f:
                json.dump({**last, "running": {"started": time.time(), "pid": p.pid}}, f)
            code, out = self.run_tool("--status")
            self.assertEqual(code, 0, out)
            self.assertRegex(out, rf"backup: a run started .* is going \(pid {p.pid} since")
        finally:
            p.communicate("", timeout=30)

    def test_a_file_written_at_every_run_is_copied_at_the_third(self):
        """Point 7: a live transcript was skipped at every run and never copied, with exit 0."""
        p = self.write("tr", "live.jsonl", data=b"line\n" * 10)
        self.write("tr", "quiet.jsonl", data=b"quiet\n", age=7200)
        self.config([{"name": "tr", "history": False}], settle_seconds=3600)
        self.now = time.time() + 600  # (ahead of what the test appends meanwhile, however slow the machine is)
        for run in (1, 2):
            t = self.table(self.ok())
            self.assertEqual((run, t["tr"]["skip"], sorted(tree(self.current("tr")))), (run, 1, ["quiet.jsonl"]))
            with open(p, "ab") as f:
                f.write(b"line\n")
        out = self.ok()
        self.assertEqual(self.table(out)["tr"]["copy"], 1, out)
        self.assertEqual(tree(self.current("tr"))["live.jsonl"], b"line\n" * 12)
        with open(p, "ab") as f:  # (and at every run after, while it goes on)
            f.write(b"line\n")
        self.ok()
        self.assertEqual(tree(self.current("tr"))["live.jsonl"], b"line\n" * 13)
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))

    def test_a_file_that_changes_in_every_copy_is_taken_as_it_was_read(self):
        """Point 7: the read-back is on the length copied; the next run copies what came after."""
        p = self.write("a", "busy.log", data=b"1")
        self.config([{"name": "a"}])
        real = backup.Backup.copy

        def copy(job, src, part, *a):
            got = real(job, src, part, *a)
            if src == p:
                with open(p, "ab") as f:
                    f.write(b"+")
            return got

        with mock.patch.object(backup.Backup, "copy", copy):
            for run in (1, 2):
                self.assertEqual((run, self.table(self.ok())["a"]["skip"]), (run, 1))
            out = self.ok()
        self.assertEqual(self.table(out)["a"]["copy"], 1, out)
        self.assertEqual(tree(self.current("a")), {"busy.log": b"1++++"})  # (as the third run read it)
        self.assertEqual(self.index("SELECT size FROM files"), [(5,)])
        self.assertEqual(self.rows(), [])
        self.ok()
        self.assertEqual(tree(self.current("a")), {"busy.log": b"1+++++"})

    def test_names_windows_cannot_show_are_stored_escaped_and_counted(self):
        """Point 7: `nul` was recorded as the same with nothing stored; COM1, aux.txt and a trailing space were dropped."""
        odd = {"nul": "%nul", "aux.txt": "%aux.txt", "COM1": "%COM1", "trailing-dot.": "trailing-dot%2E",
               "trailing-space ": "trailing-space%20", "trailing-dot": "trailing-dot", "folder./in.txt": "folder%2E/in.txt"}
        try:
            for name in odd:
                self.write("s", "odd", *name.split("/"), data=f"content of {name!r}".encode(), age=5000)
        except OSError as e:
            self.skipTest(f"no such names can be made here: {e}")
        self.config([{"name": "s"}], scrub_gb=1)
        out = self.ok()
        want = {f"odd/{to}": f"content of {name!r}".encode() for name, to in odd.items()}
        self.assertEqual(tree(self.current("s")), want)
        self.assertIn("(6 names Windows cannot show are stored escaped)", out)
        self.assertEqual(self.table(self.ok())["s"], dict(files=7, copy=0, link=0, hist=0, same=7, skip=0, fail=0))
        self.assertEqual([backup.unstored(backup.stored(n)) for n in odd], list(odd))
        os.remove(self.current("s", "odd", "%nul"))  # (and the scrub finds such a file's source again)
        self.assertIn("s/odd/%nul is missing in the destination: copied again", self.ok())
        self.assertEqual(tree(self.current("s")), want)
        with mock.patch("sys.stderr", io.StringIO()):  # (a set is a folder of the destination)
            for name in ("nul", "x.", "com1.old"):
                self.config([{"name": name, "root": "s"}])
                self.assertEqual(self.run_tool()[0], 2, name)

    def test_a_name_that_is_not_unicode_fails_its_file_and_the_run_goes_on(self):
        """Point 7: the run stopped at it, and the sets after it were never reached."""
        self.write("one", "ok.txt", data=b"1", age=5000)
        try:
            self.write("one", "bad-\udcff-name.txt", data=b"2", age=5000)
        except OSError as e:
            self.skipTest(f"no such name can be made here: {e}")
        self.write("two", "later.txt", data=b"3", age=5000)
        self.config([{"name": "one"}, {"name": "two"}])
        code, out = self.run_tool()
        self.assertEqual(code, 1, out)
        self.assertIn("FAILED one/bad-\\udcff-name.txt: its name is not valid Unicode: not copied", out)
        self.assertEqual(tree(self.current()), {"one/ok.txt": b"1", "two/later.txt": b"3"})

    def test_a_destination_that_goes_while_files_move_to_history_loses_none_of_them(self):
        """Point 7: with the share gone, "not there" read as missing: the rows went, and the files stayed in current/
        for good."""
        for i in range(12):
            self.write("s", f"f{i:02}.txt", data=f"file {i}".encode(), age=5000)
        self.config([{"name": "s"}])
        self.ok()
        for i in range(10):
            os.remove(os.path.join(self.src, "s", f"f{i:02}.txt"))
        away, real, n = self.dst + "-unplugged", backup.Backup.tick, [0]

        def tick(job):
            n[0] += 1
            if n[0] == 2:
                os.rename(self.dst, away)  # (the share drops after the second file went to history)
            return real(job)

        with mock.patch.object(backup.Backup, "tick", tick):
            code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("stopped: the destination does not answer any more", out)
        self.assertFalse(os.path.exists(self.dst))
        os.rename(away, self.dst)
        self.assertEqual(len(self.index("SELECT path FROM files")), 10)  # (the eight not moved are still known)
        self.ok()
        self.assertEqual(sorted(tree(self.current("s"))), ["f10.txt", "f11.txt"])
        self.assertEqual(sorted(tree(self.history("s"))), [f"f{i:02}.txt" for i in range(10)])
        self.assertEqual(self.rows(), [])

    def test_a_destination_that_goes_before_the_scrub_marks_no_file_missing(self):
        """Point 7: every file of the slice was marked missing, and the next run sent the good files to history."""
        for i in range(6):
            self.write("s", f"f{i}.txt", data=f"file {i}".encode() * 10, age=5000)
        self.config([{"name": "s"}], scrub_gb=1)
        self.ok()
        away, real = self.dst + "-unplugged", backup.Backup.scrub

        def scrub(job):
            os.rename(self.dst, away)
            return real(job)

        with mock.patch.object(backup.Backup, "scrub", scrub):
            code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("stopped: the destination does not answer any more", out)
        os.rename(away, self.dst)
        self.assertEqual(self.index("SELECT COUNT(*) FROM files WHERE bad IS NOT NULL"), [(0,)])
        self.ok()
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))
        # (a file an earlier version did call missing, and which is there: read, and nothing copied or moved)
        with contextlib.closing(sqlite3.connect(os.path.join(self.state, "index.sqlite"))) as db:
            db.execute("UPDATE files SET bad='missing' WHERE path='s/f0.txt'")
            db.commit()
        with mock.patch.object(backup.Backup, "store", side_effect=AssertionError("copied")):
            self.assertIn("s/f0.txt is missing in the destination: it is there after all, and holds what was copied", self.ok())
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))

    def test_logins_are_kept_out_by_name_and_counted(self):
        """Point 6: an untracked .env and a key went into the backup; `auth*` dropped authority-37.png."""
        keep = ("authority-37.png", "notes.txt", "author.md", "identity.json", "env.txt")
        out_ = ("auth", "auth.json", "auth.json.lock", "my.key", "api-token.txt", ".credentials.json", ".env", ".env.local",
                "server.pem", "id_rsa", "id_ed25519.pub", ".netrc", "cert.pfx")
        for n in keep + out_:
            self.write("a", "sub", n, data=n.encode())
        self.write("a", "auth", "inner.txt")  # (a folder of that name, with all in it)
        self.config([{"name": "a"}])
        out = self.ok()
        self.assertEqual(sorted(tree(self.current("a"))), sorted(f"sub/{n}" for n in keep))
        self.assertIn(f"({len(out_) + 1} kept out as logins, by name)", out)
        self.config([{"name": "a"}], keep_out=["*.pem"])  # (the config's list instead)
        self.ok()
        self.assertEqual(len(tree(self.current("a"))), len(keep) + len(out_))

    def test_the_board_says_one_line_only_when_the_backup_failed_or_is_old(self):
        """Point 8."""
        import board
        self.write("a", "x.txt")
        with mock.patch.dict(os.environ, {"TRAM_BACKUP": os.path.join(self.root, "none", "backup.json")}):
            self.assertEqual(board.backup_line(), "")  # (no config on this machine: nothing to say)
        with mock.patch.dict(os.environ, {"TRAM_BACKUP": self.cfg}):
            self.config([{"name": "a"}])
            self.assertEqual(board.backup_line(), f"Backup: no run is recorded in {self.state} (python -I tools/backup.py --status)")
            self.now = time.time()
            self.ok()
            self.assertEqual(board.backup_line(), "")
            self.assertRegex(board.backup_line(now=time.time() + 40 * 3600), r"^Backup: last run .* \(over 36 h: a night was missed\), exit 0: ")
            os.rename(self.dst, self.dst + ".away")
            self.run_tool()
            self.assertRegex(board.backup_line(), r"^Backup: last run .*, exit 3: backup: the destination .* is not there")
            with open(self.cfg, "w", encoding="utf-8") as f:
                f.write("{")
            self.assertRegex(board.backup_line(), r"^Backup: .* is not JSON")


    # ---- the second review (2026-12-24)
    @unittest.skipUnless(os.name == "nt", "the refusal, and the oplock that ends it, are Windows'")
    def test_a_jobs_write_over_a_file_being_read_waits_and_is_not_refused(self):
        """A job's os.replace over a file the backup read was refused for the whole read (130 to 263 times in the
        review's measurement). Under the oplock it waits for the backup, which lets go at once and stores nothing."""
        p = self.write("a", "big.bin", data=b"old!" * (1 << 20), age=5000)
        self.write("a", "small.txt", data=b"s", age=5000)
        self.config([{"name": "a"}])
        real, job = backup.Guarded.read, {}

        def replace():  # (tools/atomic.py's write: no second try)
            try:
                with open(p + ".tmp", "wb") as f:
                    f.write(b"the job's new version")
                os.replace(p + ".tmp", p)
                job["met"] = "ok"
            except OSError as e:
                job["met"] = repr(e)

        def read(g, n=-1):
            b = real(g, n)
            if g.path == p and "thread" not in job:  # (the first megabyte is read: now the job writes)
                job["thread"] = threading.Thread(target=replace)
                job["thread"].start()
                time.sleep(0.5)
            return b

        with mock.patch.object(backup.Guarded, "read", read):
            out = self.ok()
        job["thread"].join(20)
        self.assertEqual(job.get("met"), "ok", out)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"the job's new version")
        self.assertEqual((self.table(out)["a"]["copy"], self.table(out)["a"]["skip"]), (1, 1), out)
        self.assertEqual(tree(self.dst + os.sep + "current"), {"a/small.txt": b"s"})  # (no half of it, no part)
        self.ok()
        self.assertEqual(tree(self.current("a"))["big.bin"], b"the job's new version")

    def test_one_files_unexpected_error_fails_that_file_and_the_run_goes_on(self):
        """A file dated before 1677 raised OverflowError where its time goes into the index, and the run ended there,
        every night: no later file, no later set, no scrub, no mirror, no index beside the backup."""
        for name, data in (("one/a.txt", b"a"), ("one/b.txt", b"bb"), ("one/c.txt", b"ccc"), ("two/x.txt", b"dddd")):
            self.write(*name.split("/"), data=data, age=5000)
        self.config([{"name": "one"}, {"name": "two"}], scrub_gb=1)
        real, real_set = backup.Backup.record, backup.Backup.do_set

        def record(job, key, *a, **k):
            if key == "one/b.txt":
                raise OverflowError("Python int too large to convert to SQLite INTEGER")
            return real(job, key, *a, **k)

        with mock.patch.object(backup.Backup, "record", record):
            code, out = self.run_tool()
        self.assertEqual(code, 1, out)
        self.assertIn("FAILED one/b.txt: OverflowError: Python int too large to convert to SQLite INTEGER", out)
        self.assertNotIn("stopped", out)
        self.assertIn("1 failed", out)
        got = tree(self.current())
        self.assertEqual({k: got.get(k) for k in ("one/a.txt", "one/c.txt", "two/x.txt")}, {"one/a.txt": b"a", "one/c.txt": b"ccc", "two/x.txt": b"dddd"})
        self.assertTrue(os.path.isfile(os.path.join(self.dst, "RESTORE.md")))  # (the run reached its end)
        self.assertEqual(self.run_tool("--status")[0], 1)

        def do_set(job, s):  # (and what is no file's: its set fails, the next is done)
            if s.name == "one":
                raise RuntimeError("nobody expected this")
            return real_set(job, s)

        self.write("two", "y.txt", data=b"later", age=4000)
        with mock.patch.object(backup.Backup, "do_set", do_set):
            code, out = self.run_tool()
        self.assertEqual(code, 1, out)
        self.assertIn("FAILED one: stopped by RuntimeError: nobody expected this; the run goes on", out)
        self.assertEqual(tree(self.current("two")), {"x.txt": b"dddd", "y.txt": b"later"})
        self.ok()

    def test_the_scrub_looks_at_every_name_of_a_link(self):
        """Five paths of one content, three of the names deleted in the destination: two whole scrubs said nothing was
        missing, and the three rows were called verified."""
        data = b"one content under five names\n" * 50
        for i in range(5):
            self.write("s", f"f{i}.bin", data=data, age=5000)
        self.config([{"name": "s"}], scrub_gb=1)
        self.ok(links=True)
        self.assertEqual(os.stat(self.current("s", "f0.bin")).st_nlink, 5)
        for i in (1, 2, 3):
            os.remove(self.current("s", f"f{i}.bin"))
        os.remove(self.current("s", "f4.bin"))  # (and a name that is a file of its own by now, with other bytes)
        with open(self.current("s", "f4.bin"), "wb") as f:
            f.write(data.upper())
        out = self.ok(links=True)
        self.assertIn("4 damaged or missing, 4 copied again", out)
        self.assertEqual(tree(self.current("s")), {f"f{i}.bin": data for i in range(5)})
        self.assertEqual(self.rows(), [])
        self.assertIn("0 damaged or missing", self.ok(links=True))

    def test_a_path_whose_bytes_changed_is_read_before_another_is_linked_to_it(self):
        """A holder damaged under the same size and time: the next duplicate was linked to it, and both rows named the
        good hash."""
        old = b"A" * 5000
        self.write("s", "z", "p.bin", data=old, age=9000)
        self.config([{"name": "s"}])
        self.ok(links=True)
        p = self.current("s", "z", "p.bin")
        st = os.stat(p)
        with open(p, "r+b") as f:
            f.write(b"X")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.write("s", "a", "twin.bin", data=old, age=7000)
        out = self.ok(links=True)
        self.assertEqual(tree(self.current("s")), {"z/p.bin": old, "a/twin.bin": old}, out)  # (and the holder is mended)
        self.assertEqual(self.rows(), [])
        self.assertEqual(list(tree(os.path.join(self.dst, "history"))), [f"{DAY}/s/z/p.bin.corrupt"])

    def test_history_is_in_the_index_read_again_and_its_size_said(self):
        """Nothing read history/ again, and nothing said how much it holds: after a cleanup it has the only copy."""
        self.write("s", "a.txt", data=b"first version", age=5000)
        self.write("s", "b.txt", data=b"stays", age=5000)
        self.config([{"name": "s"}], scrub_gb=1)
        self.ok()
        self.write("s", "a.txt", data=b"second version!", age=4000)
        out = self.ok()
        self.assertIn("history holds 1 files (13 B)", out)
        self.assertIn("history holds 1 files (13 B)", self.run_tool("--status")[1])
        first = hashlib.sha256(b"first version").hexdigest()
        self.assertEqual(self.index("SELECT path, size, sha256, bad FROM hist"), [(f"{DAY}/s/a.txt", 13, first, None)])
        # (a destination written before the index knew history: listed once, nothing copied, read at the scrub's turn)
        with contextlib.closing(sqlite3.connect(os.path.join(self.state, "index.sqlite"))) as db:
            db.executescript("DROP TABLE hist; DROP TABLE meta;")
        self.assertEqual(self.table(self.ok("--plan"))["s"], dict(files=2, copy=0, link=0, hist=0, same=2, skip=0, fail=0))
        with mock.patch.object(backup.Backup, "store", side_effect=AssertionError("copied")):
            out = self.ok()
        self.assertIn("history/: 1 files of earlier runs taken into the index unread", out)
        self.assertIn("; of history 1 files (13 B), 0 damaged or missing", out)
        self.assertEqual(self.index("SELECT path, size, sha256, bad FROM hist"), [(f"{DAY}/s/a.txt", 13, first, None)])
        self.assertNotIn("taken into the index", self.ok())  # (once)
        # (damage there: said the night it is found, with exit 1; counted after, since nothing can mend it)
        with open(self.history("s", "a.txt"), "r+b") as f:
            f.write(b"F")
        code, out = self.run_tool()
        self.assertEqual(code, 1, out)
        self.assertIn(f"FAILED history/{DAY}/s/a.txt does not hold what was moved there", out)
        self.assertIn("history holds 1 files (13 B), 1 of them damaged", self.ok())
        # (a file that went from history)
        self.write("s", "b.txt", data=b"changed too", age=3000)
        self.ok()
        os.remove(self.history("s", "b.txt"))
        code, out = self.run_tool()
        self.assertEqual(code, 1, out)
        self.assertIn(f"FAILED history/{DAY}/s/b.txt is missing in the destination", out)
        # (--reindex on a lost disk finds history again from the destination)
        shutil.rmtree(self.state)
        self.ok("--reindex")
        self.assertEqual([r[0] for r in self.index("SELECT path FROM hist")], [f"{DAY}/s/a.txt"])

    def test_a_name_too_long_for_the_parts_suffix_is_copied(self):
        """A name over about 244 characters failed at every run: name.part-<pid> passed 255."""
        name = "n" * 250 + ".txt"
        try:
            self.write("a", name, data=b"long")
        except OSError as e:
            self.skipTest(f"no such name can be made here: {e}")
        self.config([{"name": "a"}])
        self.ok()
        self.assertEqual(tree(self.current("a")), {name: b"long"})
        self.write("a", name, data=b"longer", age=50)
        self.ok()
        self.assertEqual((tree(self.current("a")), tree(self.history("a"))), ({name: b"longer"}, {name: b"long"}))
        self.assertEqual(os.path.basename(backup.part_of(os.path.join("d", "short.txt"))), f"short.txt.part-{os.getpid()}")

    def test_a_damaged_index_is_said_and_reindex_sets_it_aside(self):
        """The run ended `stopped by DatabaseError` every night, and --reindex died of the same file."""
        self.write("a", "x.txt", age=5000)
        self.config([{"name": "a"}])
        self.ok()
        with open(os.path.join(self.state, "index.sqlite"), "wb") as f:
            f.write(b"no database any more " * 400)
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("stopped: the local index cannot be used (file is not a database): where it is damaged, --reindex", out)
        out = self.ok("--reindex")
        self.assertIn(f"the local index is damaged: set aside as index.sqlite.damaged-{DAY}", out)
        self.assertIn(f"index.sqlite.damaged-{DAY}", os.listdir(self.state))
        with mock.patch.object(backup.Backup, "store", side_effect=AssertionError("copied")):
            self.assertEqual(self.table(self.ok())["a"]["same"], 1)


class Releases:
    """A fetcher of releases for the tests: no gh, no network."""

    def __init__(self, tag, files=None, error=None):
        self.tag, self.files, self.error, self.downloads = tag, files or {}, error, 0

    def latest(self, root):
        if self.error:
            raise backup.Unavailable(self.error)
        return self.tag, [(n, len(d)) for n, d in self.files.items()]

    def download(self, root, tag, folder):
        self.downloads += 1
        os.makedirs(folder)
        for n, d in self.files.items():
            with open(os.path.join(folder, n), "wb") as f:
                f.write(d)


class Release(Case):
    def test_the_newest_releases_files_are_taken_once_per_tag(self):
        """The maintainer, 2026-12-23: release packages too; a complete tag is never downloaded again."""
        os.makedirs(os.path.join(self.src, "tram"))
        self.config([{"name": "releases", "mode": "release", "root": "tram"}])
        gh = Releases("alpha-8", {"game.zip": b"the game", "LICENCES.md": b"credits"})
        out = self.ok(fetch=gh)
        self.assertEqual(tree(self.current("releases")), {"alpha-8/game.zip": b"the game", "alpha-8/LICENCES.md": b"credits"})
        self.assertEqual(self.table(out)["releases"]["copy"], 2)
        self.assertEqual(len(self.index("SELECT sha256 FROM files WHERE path LIKE 'releases/alpha-8/%'")), 2)
        out = self.ok(fetch=gh)
        self.assertEqual((gh.downloads, self.table(out)["releases"]["same"]), (1, 2))
        self.assertEqual(os.listdir(self.state).count("release-%d" % os.getpid()), 0)
        new = Releases("alpha/9", {"game.zip": b"the next game"})
        self.ok(fetch=new)
        self.assertEqual(sorted(tree(self.current("releases"))), ["alpha-8/LICENCES.md", "alpha-8/game.zip", "alpha_9/game.zip"])
        self.assertFalse(os.path.exists(os.path.join(self.dst, "history")))
        self.assertIn("asked by a run (held: alpha-8, alpha_9)", self.ok("--plan", fetch=Releases(None, error="never asked")))

    def test_without_gh_or_the_network_the_set_is_skipped_and_the_run_does_not_fail(self):
        os.makedirs(os.path.join(self.src, "tram"))
        self.write("a", "x.txt")
        self.config([{"name": "releases", "mode": "release", "root": "tram"}, {"name": "a"}])
        out = self.ok(fetch=Releases(None, error="gh is not on PATH"))
        self.assertIn("skipped: gh is not on PATH", out)
        self.assertIn("1 skipped", out)
        self.assertEqual(sorted(tree(self.current())), ["a/x.txt"])
        self.assertIn("the repository has no release", self.ok(fetch=Releases(None)))

    def test_gh_is_asked_for_the_newest_release_a_pre_release_too(self):
        asked = []

        def run(cmd, **kw):
            asked.append(cmd[1:])
            out = ('[{"tagName": "alpha-8"}]' if cmd[2] == "list" else
                   '{"tagName": "alpha-8", "assets": [{"name": "game.zip", "size": 8}]}')
            return subprocess.CompletedProcess(cmd, 0, out, "")

        with mock.patch.object(backup.shutil, "which", return_value="gh"), mock.patch.object(backup.subprocess, "run", run):
            self.assertEqual(backup.Gh().latest(self.src), ("alpha-8", [("game.zip", 8)]))
        self.assertEqual(asked, [["release", "list", "--limit", "1", "--exclude-drafts", "--json", "tagName"],
                                 ["release", "view", "alpha-8", "--json", "tagName,assets"]])
        refuse = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "error connecting to api.github.com\n")  # noqa: E731
        with mock.patch.object(backup.shutil, "which", return_value="gh"), mock.patch.object(backup.subprocess, "run", refuse):
            with self.assertRaisesRegex(backup.Unavailable, "gh refused .error connecting"):
                backup.Gh().latest(self.src)
        with mock.patch.object(backup.shutil, "which", return_value=None):
            with self.assertRaisesRegex(backup.Unavailable, "gh is not on PATH"):
                backup.Gh().latest(self.src)


@unittest.skipUnless(GIT, "git is not on PATH")
class Git(Case):
    def git(self, repo, *args):
        r = subprocess.run([GIT, "-C", repo, "-c", "user.name=Test", "-c", "user.email=test@example.com",
                            "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def repo(self, name="tram"):
        repo = os.path.join(self.src, "work", name)
        os.makedirs(repo)
        self.git(repo, "init", "--quiet", "-b", "main")
        self.write("work", name, "a.txt", data=b"first\n")
        self.write("work", name, "same.txt", data=b"never changed\n")
        self.write("work", name, "pic.bin", data=bytes(range(256)))
        self.write("work", name, ".gitignore", data=b"ignored/\n")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "--quiet", "-m", "first")
        return repo

    def test_the_mirror_keeps_a_branch_that_was_never_pushed_and_then_deleted(self):
        repo = self.repo()
        self.git(repo, "branch", "never-pushed")
        self.config([{"name": "repo", "mode": "git", "root": os.path.join("work", "tram")}])
        self.assertIn("git mirror fetched", self.ok())
        mirror = os.path.join(self.dst, "git", "repo.git")
        first = self.git(repo, "rev-parse", "main")
        self.assertEqual(self.git(mirror, "rev-parse", "refs/heads/never-pushed"), first)
        self.assertEqual(self.git(mirror, "symbolic-ref", "HEAD"), "refs/heads/main")
        self.git(repo, "branch", "-D", "never-pushed")
        self.write("work", "tram", "a.txt", data=b"second\n")
        self.git(repo, "commit", "--quiet", "-am", "second")
        self.ok()
        self.assertEqual(self.git(mirror, "rev-parse", "refs/heads/never-pushed"), first)
        self.assertEqual(self.git(mirror, "rev-parse", "refs/heads/main"), self.git(repo, "rev-parse", "main"))
        # (a rewritten branch: what it held stays in the mirror's reflog)
        self.git(repo, "reset", "--quiet", "--hard", first)
        self.ok()
        self.assertEqual(self.git(mirror, "rev-parse", "refs/heads/main"), first)
        self.assertEqual(len(self.git(mirror, "reflog", "show", "refs/heads/main").splitlines()), 3)
        self.assertIn("fetched by a run", self.ok("--plan"))

    def test_a_folder_that_is_no_repository_fails_the_set_only(self):
        self.write("work", "plain", "x.txt")
        self.config([{"name": "repo", "mode": "git", "root": os.path.join("work", "plain")}, {"name": "work"}])
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("is no checkout: no mirror fetched", out)
        self.assertEqual(sorted(tree(self.current())), ["work/plain/x.txt"])

    def test_uncommitted_work_is_a_patch_and_the_untracked_files_git_does_not_ignore(self):
        """The maintainer, 2026-12-23: what a lost disk would cost between pushes; a clean checkout has none."""
        repo = self.repo()
        self.repo("clean")
        self.write("work", "not-a-repo", "x.txt")
        self.config([{"name": "wip", "mode": "work", "root": "work"}])
        self.assertEqual(tree(self.current()), {})  # (nothing yet)
        self.ok()
        self.assertEqual(tree(self.current()), {})
        self.write("work", "tram", "a.txt", data=b"first\nand a second line\n")
        self.write("work", "tram", "pic.bin", data=bytes(range(255, -1, -1)))
        self.write("work", "tram", "new", "note.txt", data=b"untracked")
        self.write("work", "tram", "ignored", "big.bin", data=b"scratch")
        self.write("work", "tram", "api-token.txt", data=b"secret")  # (logins by name: kept out without a word in the config)
        self.write("work", "tram", ".env", data=b"API_KEY=not-a-real-one")
        self.write("work", "tram", "notes", "id_rsa", data=b"a key")
        # (a file touched and not changed, as a rebuilt one is: `git diff` writes the checkout's index for it, and did so
        # for a plan too; the review of #1506. The index's bytes and time say whether anything wrote it)
        later = time.time() + 30
        os.utime(os.path.join(repo, "same.txt"), (later, later))
        index = os.path.join(repo, ".git", "index")
        before, was = state_of(repo), (tree(os.path.join(repo, ".git"))["index"], os.stat(index).st_mtime_ns)
        self.assertEqual(self.table(self.ok("--plan"))["wip"]["copy"], 2)
        self.assertEqual((tree(os.path.join(repo, ".git"))["index"], os.stat(index).st_mtime_ns), was)
        out = self.ok()
        self.assertEqual((tree(os.path.join(repo, ".git"))["index"], os.stat(index).st_mtime_ns), was)
        self.assertEqual(state_of(repo), before)  # (nothing was written anywhere in the checkout)
        got = tree(self.current("wip"))
        self.assertEqual(sorted(got), ["tram/uncommitted.patch", "tram/untracked/new/note.txt"])
        self.assertEqual(self.table(out)["wip"]["copy"], 2)
        self.assertIn("(3 kept out as logins, by name)", out)
        self.assertNotIn(b"same.txt", got["tram/uncommitted.patch"])
        head = self.git(repo, "rev-parse", "HEAD")
        self.assertTrue(got["tram/uncommitted.patch"].startswith(f"# git diff-index -p --binary HEAD at {head} main\n".encode()))
        with mock.patch.object(backup.Backup, "store", side_effect=AssertionError("copied")):
            self.assertEqual(self.table(self.ok())["wip"]["same"], 2)  # (unchanged: not copied again)
        self.assertEqual(self.table(self.ok("--plan"))["wip"], dict(files=2, copy=0, link=0, hist=0, same=2, skip=0, fail=0))
        # (the patch brings the changes back, the binary one too)
        self.git(repo, "checkout", "--", "a.txt", "pic.bin")
        self.git(repo, "apply", self.current("wip", "tram", "uncommitted.patch"))
        self.assertEqual(tree(repo)["pic.bin"], bytes(range(255, -1, -1)))
        self.assertEqual(tree(repo)["a.txt"], b"first\nand a second line\n")
        # (changed again: the patch is replaced and the earlier one kept; committed: all of it goes to history)
        self.write("work", "tram", "a.txt", data=b"first\nanother second line\n")
        self.assertEqual(self.table(self.ok("--plan"))["wip"]["copy"], 1)
        t = self.table(self.ok())
        self.assertEqual((t["wip"]["copy"], t["wip"]["hist"]), (1, 1))
        self.assertEqual(tree(self.history("wip", "tram", "uncommitted.patch")[:-len("uncommitted.patch")])["uncommitted.patch"],
                         got["tram/uncommitted.patch"])
        self.git(repo, "add", "a.txt", "pic.bin", "new")
        self.git(repo, "commit", "--quiet", "-m", "second")
        for n in ("api-token.txt", ".env", os.path.join("notes", "id_rsa")):
            os.remove(os.path.join(repo, n))
        self.ok()
        self.assertEqual(tree(self.current()), {})
        self.assertEqual(sorted(tree(self.history("wip", "tram"))), ["uncommitted.patch", "uncommitted.patch.2", "untracked/new/note.txt"])

    def test_a_detached_worktrees_commit_and_the_stashes_are_in_the_mirror(self):
        """Point 1 of the review of #1506: a detached worktree's commits are on no ref, so `+refs/*:refs/*` left them
        out and its uncommitted patch named a commit the backup did not have."""
        repo = self.repo()
        wt = os.path.join(self.src, "work", "wt")
        self.git(repo, "worktree", "add", "--quiet", "--detach", wt, "main")
        self.write("work", "wt", "only-here.txt", data=b"committed on a detached HEAD\n")
        self.git(wt, "add", ".")
        self.git(wt, "commit", "--quiet", "-m", "a commit no branch holds")
        self.write("work", "wt", "a.txt", data=b"first\nchanged in the worktree, not committed\n")
        stashes = []
        for text in (b"first\nstashed once\n", b"first\nstashed twice\n"):
            self.write("work", "tram", "a.txt", data=text)
            self.git(repo, "stash", "--quiet")
            stashes.append(self.git(repo, "rev-parse", "refs/stash"))
        self.config([{"name": "wip", "mode": "work", "root": "work"}, {"name": "repo", "mode": "git", "root": os.path.join("work", "tram")}])
        out = self.ok()
        self.assertIn("2 worktrees' HEADs, 2 stashes beside the refs", out)
        mirror, head = os.path.join(self.dst, "git", "repo.git"), self.git(wt, "rev-parse", "HEAD")
        self.assertNotEqual(head, self.git(repo, "rev-parse", "main"))
        self.assertEqual(self.git(mirror, "rev-parse", "refs/worktree-heads/wt"), head)
        self.assertEqual(self.git(mirror, "rev-parse", "refs/worktree-heads/tram"), self.git(repo, "rev-parse", "main"))
        for h in stashes:  # (refs/stash is only the newest: each by its own commit)
            self.assertEqual(self.git(mirror, "rev-parse", f"refs/stashes/{h}"), h)
        # (the restore RESTORE.md describes: a clone of the mirror, the worktree's commit, its patch)
        patch = self.current("wip", "wt", "uncommitted.patch")
        with open(patch, "rb") as f:
            self.assertTrue(f.readline().decode().strip().endswith(f"at {head} HEAD"))
        clone = os.path.join(self.root, "restored")
        subprocess.run([GIT, "clone", "--quiet", "-c", "core.autocrlf=false", mirror, clone], check=True, capture_output=True)
        self.git(clone, "fetch", "--quiet", "origin", "+refs/worktree-heads/*:refs/worktree-heads/*", "+refs/stashes/*:refs/stashes/*")
        self.git(clone, "checkout", "--quiet", head)
        self.git(clone, "apply", patch)
        got = tree(clone)
        self.assertEqual((got["a.txt"], got["only-here.txt"]), (b"first\nchanged in the worktree, not committed\n", b"committed on a detached HEAD\n"))
        self.assertEqual(self.git(clone, "show", f"{stashes[0]}:a.txt"), "first\nstashed once")
        self.git(repo, "stash", "drop", "--quiet")  # (a stash dropped since stays in the mirror)
        self.ok()
        self.assertEqual(self.git(mirror, "rev-parse", f"refs/stashes/{stashes[1]}"), stashes[1])

    def test_a_mirrors_objects_are_checked_once_in_a_while(self):
        """Nothing read a mirror again (the second review of #1506): `git fsck --connectivity-only` every "fsck_days"."""
        self.repo()
        self.config([{"name": "repo", "mode": "git", "root": os.path.join("work", "tram")}])
        self.assertIn("its objects are all there (git fsck)", self.ok())
        self.assertNotIn("git fsck", self.ok())  # (not at every run)
        self.now += 8 * 86400
        self.assertIn("its objects are all there (git fsck)", self.ok())
        self.assertNotIn("git fsck", self.ok())
        self.now += 8 * 86400
        real = backup.Backup.fsck

        def fsck(job, s, there, run):  # (its objects go after the fetch, which would only fetch them again)
            objects = os.path.join(self.dst, "git", "repo.git", "objects")
            for folder, _, names in os.walk(objects):
                for n in names:
                    os.chmod(os.path.join(folder, n), 0o700)
                    os.remove(os.path.join(folder, n))
            return real(job, s, there, run)

        with mock.patch.object(backup.Backup, "fsck", fsck):
            code, out = self.run_tool()
        self.assertEqual(code, 1, out)
        self.assertIn("FAILED repo: git fsck finds the mirror damaged", out)
        self.config([{"name": "repo", "mode": "git", "root": os.path.join("work", "tram")}], fsck_days=0)
        self.assertNotIn("git fsck", self.ok())

    def test_a_checkout_git_refuses_keeps_what_the_backup_holds_of_it(self):
        repo = self.repo()
        self.write("work", "tram", "new.txt", data=b"untracked")
        self.config([{"name": "wip", "mode": "work", "root": "work"}])
        self.ok()
        os.rename(os.path.join(repo, ".git", "HEAD"), os.path.join(repo, ".git", "HEAD.away"))
        code, out = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("FAILED wip/tram cannot be read (git refused", out)
        self.assertEqual(sorted(tree(self.current("wip"))), ["tram/untracked/new.txt"])


class Words(unittest.TestCase):
    def test_sizes_and_times_read_as_a_person_says_them(self):
        self.assertEqual([backup.size(n) for n in (0, 999, 1500, 12_300_000, 18_600_000_000)],
                         ["0 B", "999 B", "1.5 kB", "12.3 MB", "18.60 GB"])
        self.assertEqual([backup.lasted(s) for s in (5, 119, 600, 7200, 200000)], ["5 s", "119 s", "10 min", "2.0 h", "2 d"])


if __name__ == "__main__":
    unittest.main()
