# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/stepcache.py's files written from several threads at once (#521): tools/rebuild.py --parallel keeps each
line's steps from its own thread, each keep saving hashes.json, while the steps' tracers read it.

    python -I tools/test_stepcache.py

(The steps' keys and records: tools/test_rebuild.py.)
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import stepcache  # noqa: E402

THREADS, SAVES = 8, 40


class Reads(unittest.TestCase):
    def test_kept_squares_retain_worker_dependencies_in_the_step(self):
        with tempfile.TemporaryDirectory() as root:
            t = stepcache._Tracer(root, "unused")
            with mock.patch.object(stepcache, "_TRACERS", [t]):
                stepcache.reused_reads({"inputs": {"new.raw": None}, "modules": {"worker.py": "x"},
                                        "packages": {"numpy": "1"}, "listings": {"layers": None}}, root)
            self.assertEqual(t.inputs, {"new.raw": None, "worker.py": None})
            self.assertEqual(t.reused_packages, {"numpy"})
            self.assertEqual(t.lists, {"layers": None})


def run(fns):
    """fns in threads started together; the errors they raised."""
    errors, go = [], threading.Barrier(len(fns))

    def body(f):
        go.wait()
        try:
            f()
        except Exception as e:
            errors.append(e)
    ts = [threading.Thread(target=body, args=(f,)) for f in fns]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return errors


class Threads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.dir = os.path.join(self.root, "reports", "rebuild", "cache")

    def tearDown(self):
        self.tmp.cleanup()

    def parts(self):
        return [os.path.join(d, n) for d, _, ns in os.walk(self.root) for n in ns if n.endswith(".part")]

    def test_hashes_saved_from_threads_at_once(self):
        """Threads saving while others read the file: none fails, the file ends with every hash noted."""
        path = os.path.join(self.dir, "hashes.json")
        h, stop = stepcache.Hashes(self.root, path), threading.Event()

        def saver(i):
            def f():
                for k in range(SAVES):
                    h.merge({f"t{i}/{k}": [k, k, i, f"{i}.{k}"]})
                    h.save()
            return f

        def reader():  # (the steps' tracers, each loading the file at its start; held open a little longer here)
            while not stop.is_set():
                if os.path.exists(path):
                    stepcache.Hashes(self.root, path)
                    with open(path, encoding="utf-8"):
                        time.sleep(0.001)
                time.sleep(0.005)

        rs = [threading.Thread(target=reader) for _ in range(2)]
        for t in rs:
            t.start()
        try:
            errors = run([saver(i) for i in range(THREADS)])
        finally:
            stop.set()
            for t in rs:
                t.join()
        self.assertEqual(errors, [])
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
        self.assertEqual(len(got), THREADS * SAVES)
        self.assertEqual(got, h.known)
        self.assertEqual(self.parts(), [])

    def test_replace_waits_for_a_reader(self):
        """A file held open while it is replaced: the rename waits for it on Windows, and passes on POSIX."""
        path = os.path.join(self.root, "x.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write("old")
        with open(path + ".part", "w", encoding="utf-8") as f:
            f.write("new")
        held, done = threading.Event(), threading.Event()

        def hold():
            with open(path, encoding="utf-8"):
                held.set()
                done.wait(0.3)
        t = threading.Thread(target=hold)
        t.start()
        held.wait()
        try:
            stepcache.replace(path + ".part", path)
        finally:
            done.set()
            t.join()
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "new")
        self.assertFalse(os.path.exists(path + ".part"))

    def test_replace_gives_up(self):
        """A file that stays refused: the error after WAIT, and no temporary file left."""
        path = os.path.join(self.root, "x.json")
        with open(path + ".part", "w", encoding="utf-8") as f:
            f.write("new")
        with mock.patch.object(stepcache, "WAIT", 0.05), \
                mock.patch.object(stepcache, "_replace", side_effect=PermissionError(13, "held")) as r:
            with self.assertRaises(PermissionError):
                stepcache.replace(path + ".part", path)
        self.assertGreater(r.call_count, 1)
        self.assertEqual(self.parts(), [])

    def test_steps_kept_from_threads_at_once(self):
        """Cache.keep and Cache.put as rebuild.py's line threads call them: each line's records kept, one blob for
        content the lines share, hashes.json holding every line's files."""
        cache = stepcache.Cache(self.root)
        os.makedirs(os.path.join(self.root, "data"))
        os.makedirs(os.path.join(self.dir, "steps"))  # (as rebuild.py's first step leaves it: Cache.tmp_record)
        for i in range(THREADS):
            for n in (f"line{i}.json", f"same{i}.json"):
                with open(os.path.join(self.root, "data", n), "w", encoding="utf-8") as f:
                    f.write(f"line {i}" if n.startswith("line") else "the same in every line")

        def line(i):
            def f():
                for k in range(SAVES // 4):
                    outs = {r: cache.hashes.state(r) for r in (f"data/line{i}.json", f"data/same{i}.json")}
                    for r, s in outs.items():
                        cache.put(r, s)
                    cache.keep(f"line{i}.step{k}", {"when": str(k), "outputs": outs, "modules": {}, "inputs": {},
                                                    "listings": {}, "packages": {}, "env": {}})
            return f
        self.assertEqual(run([line(i) for i in range(THREADS)]), [])
        for i in range(THREADS):
            self.assertEqual(len(cache.records(f"line{i}.step0")), 1)
        same = cache.hashes.state("data/same0.json")
        self.assertTrue(os.path.exists(cache.blob(same)))
        with open(os.path.join(self.dir, "hashes.json"), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)), 2 * THREADS)
        self.assertEqual(self.parts(), [])

    def test_a_package_only_a_child_imported_is_recorded_with_its_version(self):
        """A package this process has not imported (a step's child did) whose distribution has another name, as PIL's
        is Pillow: the record's version is the one Cache.versions reads when it asks whether the record holds (#797:
        the record held "", the check read the version, and street_profile ran at every rebuild)."""
        pkg = os.path.join(self.root, "site", "madepkg797")
        os.makedirs(pkg)
        with open(os.path.join(pkg, "__init__.py"), "w", encoding="utf-8") as f:
            f.write('__version__ = "1.2"\n')
        sys.path.insert(0, os.path.dirname(pkg))
        try:
            self.assertNotIn("madepkg797", sys.modules)
            rec = stepcache.versions(["madepkg797", "no_such_package_797"])
            self.assertEqual(rec, {"madepkg797": "1.2", "no_such_package_797": ""})
            sys.modules.pop("madepkg797", None)
            self.assertEqual(stepcache.Cache(self.root).versions(["madepkg797"]), {"madepkg797": "1.2"})
        finally:
            sys.path.remove(os.path.dirname(pkg))
            sys.modules.pop("madepkg797", None)


class QueueTest(unittest.TestCase):
    """What leaving the heavy jobs' queue out of the steps' keys rests on (stepcache.QUEUE, #1208)."""
    # (what a tool may take from the queue: its turn, and the processes' accounting beside it)
    TURN = {"HeavyJob", "turn", "processes", "usage"}
    # (no build steps: the queue's own commands, the board, the measurements and the store, which read more of it)
    NOT_STEPS = {"heavy.py", "baseline_store.py", "rebuild.py", "board.py", "headless.py", "autodeploy.py", "overview.py",
                 "snapshot.py", "frametime.py", "city_checkpoint.py", "other_machine.py"}

    def tree(self, name):
        import ast
        with open(os.path.join(TOOLS, name), encoding="utf-8") as f:
            return ast.parse(f.read(), name)

    def test_the_queues_modules_import_only_the_standard_library_at_their_top(self):
        """A module of the queue that imported a build's module would bring it into the step unkeyed by its user."""
        import ast
        for r in stepcache.QUEUE:
            for node in self.tree(os.path.basename(r)).body:
                names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                         else [node.module] if isinstance(node, ast.ImportFrom) else [])
                for n in names:
                    self.assertIn(n.split(".")[0], sys.stdlib_module_names, f"{r} imports {n} at its top")

    def test_a_build_tool_takes_only_its_turn_from_the_queue(self):
        """A tool that computed with something of the queue's would have an input no key holds."""
        import ast
        queue = {os.path.basename(r)[:-3] for r in stepcache.QUEUE}
        seen = 0
        for name in sorted(os.listdir(TOOLS)):
            if not name.endswith(".py") or name.startswith("test_") or name in self.NOT_STEPS:
                continue
            tree, alias, took = self.tree(name), set(), set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module in queue:
                    took.update(a.name for a in node.names)
                elif isinstance(node, ast.Import):
                    alias.update(a.asname or a.name for a in node.names if a.name in queue)
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in alias:
                    took.add(node.attr)
            seen += bool(took or alias)
            self.assertLessEqual(took, self.TURN, f"{name} takes {sorted(took - self.TURN)} from the heavy jobs' queue")
        self.assertGreater(seen, 5)   # (the heavy steps were found)


TWO = '''import json, os, sys
sys.path.insert(0, sys.argv[1])
import stepcache
root = sys.argv[2]
ts = [stepcache._Tracer(root, os.path.join(root, f"{k}.trace")) for k in range(2)]
for t in ts:
    t.install()
with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
    d = json.load(f)
d["one"]
out = [t.sections()["data/truth.json"] for t in ts]
with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
    len(json.load(f))
print(json.dumps([out, [t.sections()["data/truth.json"] for t in ts], sorted(ts[0].inputs) == sorted(ts[1].inputs)]))
'''


class TwoTracers(unittest.TestCase):
    def test_each_of_two_tracers_in_a_process_keys_the_facts_by_the_sections_read(self):
        """#1208: a traced step's worker that traces what its squares read has two tracers. Each counted the other's
        own read of data/truth.json as an open with no parse, and the one installed first lost its parses to the
        second's: the city's street step and each of its squares were keyed by the whole file."""
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump({"one": {"a": 1}, "two": {"b": 2}}, f)
            tool = os.path.join(root, "two.py")
            with open(tool, "w", encoding="utf-8") as f:
                f.write(TWO)
            env = dict(os.environ, **{stepcache.DIR_ENV: os.path.join(root, "cache")})
            r = subprocess.run([sys.executable, "-I", tool, TOOLS, root], env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            first, then, same = json.loads(r.stdout.strip().splitlines()[-1])
        for s in first:   # (one open, one parse, the section read)
            self.assertEqual((s["opens"], s["parses"], s["all"], sorted(s["keys"])), (1, 1, False, ["one"]))
        for s in then:    # (read whole once: both know)
            self.assertEqual((s["opens"], s["parses"], s["all"]), (2, 2, True))
        self.assertTrue(same)


# (a traced step's tool that traces its own reads too, as a worker of the city's street step does: it imports
# stepcache, which the traced process already runs as its script)
TRACED = '''import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import stepcache
with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
    json.load(f)["two"]   # (as a module reads its facts when it is imported: before the tool's own tracer)
t = stepcache._Tracer(ROOT, os.path.join(ROOT, "second.trace"))
t.install()
with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
    d = json.load(f)
d["one"]
s = t.sections()["data/truth.json"]
with open(os.path.join(ROOT, "data", "second.json"), "w", encoding="utf-8") as f:
    f.write(repr([s["opens"], s["parses"], s["all"], sorted(s["keys"])]))
'''


class TracedTwice(unittest.TestCase):
    def test_a_traced_tool_that_traces_too_has_the_facts_by_section_in_both(self):
        """#1208: the traced process runs stepcache.py as its script, and the tool's `import stepcache` made a second
        copy of the module with a busy flag and a Sections class of its own. The two tracers then saw each other's
        reads, and the city's street step and its squares stayed keyed by the whole of data/truth.json in the
        rebuild of 2026-12-11, after the fix that a test of two tracers from one copy had passed."""
        import shutil
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            for d in ("tools", "data"):
                os.makedirs(os.path.join(root, d))
            shutil.copy(os.path.join(TOOLS, "stepcache.py"), os.path.join(root, "tools", "stepcache.py"))
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump({"one": {"a": 1}, "two": {"b": 2}}, f)
            tool = os.path.join(root, "tools", "twice.py")
            with open(tool, "w", encoding="utf-8") as f:
                f.write(TRACED)
            record = os.path.join(root, "twice.run")
            env = dict(os.environ, TRAMDATA_CACHE=os.path.join(root, "cache"))
            r = subprocess.run([sys.executable, "-P", "-E", os.path.join(root, "tools", "stepcache.py"), "trace", root, record, tool],
                               env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            with open(record, encoding="utf-8") as f:
                rec = json.load(f)
            with open(os.path.join(root, "data", "second.json"), encoding="utf-8") as f:
                second = f.read()
        # (the tool's own tracer: the section read before it was there too, which the step's tracer saw)
        self.assertEqual(second, "[2, 2, False, ['one', 'two']]")
        self.assertEqual(list(rec.get("sections", {}).get("data/truth.json", {})), ["one", "two"])   # (the step's record)
        self.assertTrue(rec["inputs"]["data/truth.json"].startswith(stepcache.SECTIONS))


class SnapshotGroups(unittest.TestCase):
    """Run the actual source readers under the step tracer, including a spawned worker (#1462)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in ("tools", "snapshots", "raw"):
            (self.root / folder).mkdir()
        for module in ("stepcache", "sources", "dtm_packages"):
            shutil.copy(Path(TOOLS) / f"{module}.py", self.root / "tools")
        self.raw = self.root / "raw/map"
        self.raw.write_bytes(b"map")
        self.pin("first")
        self.enterContext(mock.patch.dict(os.environ))
        self.cache = stepcache.Cache(self.root)

    def pin(self, sid, date="261104", extra=(), month="20261031"):
        osm = [f"raw/map-{date}.osm.pbf", *extra]
        dtm = [f"raw/dtm/VS_CZ010_MOMC_500054_{month}_ZPS_OPL.gpkg.zip"]
        groups = [{"name": name, "files": [{"path": p} for p in paths]}
                  for name, paths in (("osm", osm), ("dtm", dtm), ("reference", [f"{sid}.pdf"]))]
        folder = self.root / "snapshots"
        (folder / "CURRENT").write_text(sid, encoding="utf-8")
        (folder / f"{sid}.json").write_text(json.dumps({"id": sid, "groups": groups}), encoding="utf-8")

    def trace(self, body):
        tool = self.root / "tools/read.py"
        tool.write_text("""import sys, multiprocessing
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
import sources, dtm_packages
if __name__ == '__main__':
""" + "".join(f"    {line}\n" for line in body.splitlines()), encoding="utf-8")
        record = self.cache.tmp_record("read")
        cmd = self.cache.command([sys.executable, "-I"], tool.name, [], record)
        run = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        rec = self.cache.save("read", record)
        self.assertIsNone(self.cache.why(rec))
        return rec

    def test_reference_only_hit_and_raw_miss(self):
        rec = self.trace("""assert sources.dated('osm', root) == 'state 2026-11-04'
assert dtm_packages.snapshot_months(root) == {'500054': '20261031'}
(root / 'result').write_bytes((root / 'raw/map').read_bytes())""")
        self.assertEqual(set(rec["source_groups"]), {"osm", "dtm"})
        self.pin("book")
        (self.root / "result").unlink()
        hit, why = self.cache.match("read")
        self.assertIsNone(why)
        self.cache.restore(hit)
        self.assertEqual((self.root / "result").read_bytes(), b"map")
        self.raw.write_bytes(b"different map")
        self.assertIn("raw/map", self.cache.why(rec))

    def test_date_file_list_and_missing_manifest(self):
        rec = self.trace("sources.dated('osm', root)")
        self.pin("other", month="20261130")
        self.assertIsNone(self.cache.why(rec))
        self.pin("new", date="261105")
        self.assertIn("group osm", self.cache.why(rec))
        self.pin("new", extra=["raw/map-notes.txt"])
        self.assertIn("group osm", self.cache.why(rec))
        (self.root / "snapshots/new.json").unlink()
        self.assertIsNotNone(self.cache.why(rec))

    def test_whole_and_mixed_reads_keep_both_inputs(self):
        for body in ("sources._snapshot(root)", "sources.dated('osm', root)\nsources._snapshot(root)",
                     "(root / 'snapshots/CURRENT').stat()\nsources.dated('osm', root)"):
            with self.subTest(body=body):
                self.pin("first")
                rec = self.trace(body)
                self.assertNotIn("source_groups", rec)
                self.assertIn("snapshots/first.json", rec["inputs"])
                self.pin("book")
                self.assertIsNotNone(self.cache.why(rec))

    def test_worker_group_and_whole_reader(self):
        for reader in ("sources.dated, args=('zps', root)", "sources._snapshot, args=(root,)"):
            self.pin("first")
            rec = self.trace(f"""sources.dated('osm', root)
p = multiprocessing.Process(target={reader})
p.start()
p.join()
assert p.exitcode == 0""")
            self.pin("book")
            if "dated" in reader:
                self.assertIsNone(self.cache.why(rec))
                self.pin("new", month="20261130")
                self.assertIn("group dtm", self.cache.why(rec))
            else:
                self.assertIsNotNone(self.cache.why(rec))


class MachineDir(unittest.TestCase):
    def test_a_cache_named_before_the_rebuild_stands_in_for_the_machines(self):
        """#1208: TRAMSTEP_CACHE set before a rebuild is its cache (a proof's own, the machine's records left alone);
        without it the machine's beside TRAMDATA_CACHE, without that none."""
        from unittest import mock
        with mock.patch.dict(os.environ, {"TRAMDATA_CACHE": os.path.join("m", "cache")}, clear=False):
            os.environ.pop(stepcache.DIR_ENV, None)
            self.assertEqual(stepcache.machine_dir(), os.path.join("m", "cache", "stepcache"))
            os.environ[stepcache.DIR_ENV] = os.path.join("proof", "steps")
            self.assertEqual(stepcache.machine_dir(), os.path.join("proof", "steps"))
            with tempfile.TemporaryDirectory() as root:
                self.assertEqual(stepcache.Cache(root, stepcache.machine_dir()).dir, os.path.abspath(os.path.join("proof", "steps")))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(stepcache.DIR_ENV, None)
            os.environ.pop("TRAMDATA_CACHE", None)
            self.assertIsNone(stepcache.machine_dir())


class Peak(unittest.TestCase):
    def test_a_traced_step_records_the_most_memory_it_and_its_children_held(self):
        """#1041: a step whose child holds 200 MB records a peak over 0.15 GB beside its seconds and CPU."""
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "tools"))
            tool = os.path.join(root, "tools", "alloc.py")
            with open(tool, "w", encoding="utf-8") as f:
                f.write("import subprocess, sys\n"
                        "subprocess.run([sys.executable, '-c', 'b = bytearray(200_000_000); b[::4096] = bytes(len(b[::4096]))'],"
                        " check=True)\n")
            record = os.path.join(root, "alloc.run")
            env = dict(os.environ, TRAMDATA_CACHE=os.path.join(root, "cache"))
            r = subprocess.run([sys.executable, "-P", "-E", os.path.join(TOOLS, "stepcache.py"), "trace", root, record, tool],
                               env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            with open(record, encoding="utf-8") as f:
                rec = json.load(f)
        self.assertIn("peak_gb", rec)
        self.assertGreater(rec["peak_gb"], 0.15)
        self.assertLess(rec["peak_gb"], 4.0)


if __name__ == "__main__":
    unittest.main()
