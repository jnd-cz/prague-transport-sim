# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/rebuild.py with tools/stepcache.py: a step runs again only when what it read changed (#511).

    python -I tools/test_rebuild.py

Two made-up steps in a temporary checkout: a.py reads raw/in.txt, a module of its own, a file it may find and the
names in a folder, and writes data/x.json; b.py reads data/x.json and rewrites it (the steps after build_line do so).
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import build_id  # noqa: E402
import rebuild  # noqa: E402
import stepcache  # noqa: E402

A = '''import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import helper
from atomic import replacing
import importlib.metadata
try:  # (as numpy.testing does on import: a distribution looked up lists every folder of sys.path, tools/ too, #947)
    importlib.metadata.distribution("no-such-distribution-947")
except importlib.metadata.PackageNotFoundError:
    pass
src = open(os.path.join(ROOT, "raw", "in.txt"), encoding="utf-8").read()
extra = os.path.exists(os.path.join(ROOT, "raw", "extra.txt"))
cells = sorted(os.listdir(os.path.join(ROOT, "raw", "cells")))
with replacing(os.path.join(ROOT, "data", "x.json"), "w", encoding="utf-8") as f:
    json.dump({"src": src, "k": helper.K, "extra": extra, "cells": cells, "args": sys.argv[1:]}, f)
'''
B = '''import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from atomic import replacing
p = os.path.join(ROOT, "data", "x.json")
d = json.load(open(p, encoding="utf-8"))
d["b"] = d.get("b", 0) + B_ADD
with replacing(p, "w", encoding="utf-8") as f:
    json.dump(d, f)
'''
# (a reader beside the writers: c.py copies what it reads of data/x.json, as dtm.py reads build_line's output)
C = '''import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, "data", "x.json"), encoding="utf-8"))
open(os.path.join(ROOT, "data", "c.json"), "w", encoding="utf-8").write(json.dumps(d["src"]))
'''

# (a step that hands its work to multiprocessing children: each reads raw/pN.txt and writes data/pN.out)
P = '''import os, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def work(n):
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import helper  # noqa: F401
    p = os.path.join(ROOT, "raw", f"p{n}.txt")
    text = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    open(os.path.join(ROOT, "data", f"p{n}.out"), "w", encoding="utf-8").write(text + "!")
    return n


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        print(list(ex.map(work, [1, 2])))
'''


class InitialBuild(unittest.TestCase):
    """Run each fixture's identical cold build once. Give each edit its own files and step records (#1385)."""

    @classmethod
    def setUpClass(cls):
        cls.initial = None

    def first_build(self, run):
        # Only for a pristine checkout. Tests that change the inputs or cache before building still run cold.
        folders = ("data", "reports/rebuild/cache")
        if self.initial is None:
            result = run()
            seed = tempfile.mkdtemp(prefix="test_rebuild_seed_")
            self.addClassCleanup(shutil.rmtree, seed, True)
            for d in folders:
                shutil.copytree(os.path.join(self.root, d), os.path.join(seed, d))
            type(self).initial = seed, result
            return result
        seed, result = self.initial
        for d in folders:
            shutil.copytree(os.path.join(seed, d), os.path.join(self.root, d), dirs_exist_ok=True)
        rebuild.CACHE = stepcache.Cache(self.root)
        return result


class StepCacheTest(InitialBuild):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="test_rebuild_")
        self.addCleanup(shutil.rmtree, self.root, True)
        for d in ("tools", "data", "raw/cells", "reports/rebuild"):
            os.makedirs(os.path.join(self.root, d))
        for f in ("atomic.py", "stepcache.py", "step_inputs.py"):
            shutil.copy(os.path.join(TOOLS, f), os.path.join(self.root, "tools", f))
        self.write("tools/helper.py", "K = 1\n")
        self.write("tools/a.py", A)
        self.write("tools/b.py", B.replace("B_ADD", "1"))
        self.write("tools/c.py", C)
        self.write("raw/in.txt", "one")
        self.write("raw/cells/1.bin", "1")
        self.saved = rebuild.ROOT, rebuild.CACHE, set(rebuild.FORCE)
        self.addCleanup(self.restore)
        rebuild.ROOT, rebuild.CACHE = self.root, stepcache.Cache(self.root)
        rebuild.FORCE.clear()

    def restore(self):
        rebuild.ROOT, rebuild.CACHE = self.saved[:2]
        rebuild.FORCE.clear()
        rebuild.FORCE.update(self.saved[2])

    def write(self, rel, text):
        p = os.path.join(self.root, rel)
        with open(p + ".part", "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(p + ".part", p)  # (a new file id, as the tools write: the hashes are keyed by it)

    def data(self):
        with open(os.path.join(self.root, "data", "x.json"), encoding="utf-8") as f:
            return json.load(f)

    def build(self):
        """a then b, as rebuild runs a line's chain; each step's exit code or "skip"."""
        fail, times = rebuild.run_steps("9", [["a.py", "--line", "9"], ["b.py", "--line", "9"]])
        self.assertIsNone(fail, open(os.path.join(self.root, "reports", "rebuild", f"line9.{fail[:-3]}.log")).read() if fail else "")
        return [t[2] for t in times]

    def recovery_store(self):
        cache = rebuild.CACHE
        for r in rebuild.RECOVERY:
            self.write(r, r)
            cache.put(r, cache.hashes.state(r))
        rebuild.remember_outputs(cache)
        return cache

    def test_missing_outputs_return_before_listing_data(self):
        cache = self.recovery_store()
        before = stepcache.listing(self.root, "data")
        for r in rebuild.RECOVERY:
            os.remove(os.path.join(self.root, r))
        self.assertEqual(rebuild.recover_outputs(cache), list(rebuild.RECOVERY))
        self.assertEqual(stepcache.listing(self.root, "data"), before)
        self.assertEqual(rebuild.recover_outputs(cache), [])

    def test_recovery_keeps_newer_files_and_never_mixes_street_pairs(self):
        cache = self.recovery_store()
        self.write("data/city.streets.json", "other build")
        os.remove(os.path.join(self.root, "data/city.streets.bin"))
        os.remove(os.path.join(self.root, "data/tiles.json"))
        self.assertEqual(rebuild.recover_outputs(cache), ["data/tiles.json"])
        self.assertFalse(os.path.exists(os.path.join(self.root, "data/city.streets.bin")))
        with open(os.path.join(self.root, "data/city.streets.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "other build")

    def test_bad_store_missing_blob_or_bad_record_is_a_miss(self):
        cache = self.recovery_store()
        with open(cache.blob(cache.hashes.state(rebuild.STREETS[1])), "wb") as f:
            f.write(b"broken")
        os.remove(cache.blob(cache.hashes.state("data/tiles.json")))
        for r in rebuild.RECOVERY:
            os.remove(os.path.join(self.root, r))
        self.assertEqual(rebuild.recover_outputs(cache), [])
        for record in ("bad", "[]", '{"data/tiles.json":"../bad"}'):
            self.write("reports/rebuild/outputs.json", record)
            self.assertEqual(rebuild.recover_outputs(cache), [])

    def test_unchanged_skips(self):
        self.assertEqual(self.build(), [0, 0])
        first = self.data()
        self.assertEqual(first["b"], 1)
        self.assertEqual(self.build(), ["skip", "skip"])
        self.assertEqual(self.data(), first)  # (b's output put back as it was, not b run twice)

    def test_a_shared_cache_holds_in_another_checkout(self):
        # (#797: the cache beside the machine's data cache. A second checkout of the same files, with no data yet,
        # skips every step and gets the outputs; a change there runs there and leaves the first checkout's records)
        shared = tempfile.mkdtemp(prefix="test_rebuild_cache_")
        self.addCleanup(shutil.rmtree, shared, True)
        self.addCleanup(os.environ.pop, stepcache.DIR_ENV, None)
        one = self.root
        rebuild.CACHE = stepcache.Cache(one, shared)
        self.assertEqual(self.build(), [0, 0])
        first = self.data()
        self.assertFalse(os.path.exists(os.path.join(one, "reports", "rebuild", "cache")))
        two = tempfile.mkdtemp(prefix="test_rebuild_two_")
        self.addCleanup(shutil.rmtree, two, True)
        for d in ("tools", "raw"):
            shutil.copytree(os.path.join(one, d), os.path.join(two, d), ignore=shutil.ignore_patterns("__pycache__"))
        for d in ("data", "reports/rebuild"):
            os.makedirs(os.path.join(two, d))
        self.root = rebuild.ROOT = two
        rebuild.CACHE = stepcache.Cache(two, shared)
        self.assertEqual(self.build(), ["skip", "skip"])
        self.assertEqual(self.data(), first)
        self.write("raw/in.txt", "two")
        self.assertEqual(self.build(), [0, 0])
        self.assertEqual(self.data()["src"], "two")
        self.root = rebuild.ROOT = one
        rebuild.CACHE = stepcache.Cache(one, shared)
        self.assertEqual(self.build(), ["skip", "skip"])
        self.assertEqual(self.data(), first)
        # (without a folder given the cache is the checkout's own again, and knows nothing of these runs)
        rebuild.CACHE = stepcache.Cache(one)
        self.assertNotIn(stepcache.DIR_ENV, os.environ)
        self.assertEqual(self.build(), [0, 0])

    def test_changed_import_reruns(self):
        self.first_build(self.build)
        self.write("tools/helper.py", "K = 22\n")  # (another size: Python's bytecode cache goes by size and second)
        self.assertEqual(self.build(), [0, 0])
        self.assertEqual(self.data()["k"], 22)
        self.assertEqual(self.build(), ["skip", "skip"])

    def test_the_queues_modules_are_no_input_of_a_step(self):
        # (#1208: a step imports the heavy jobs' queue to take its turn; a change there leaves the step skipped, by a
        # record that names the module too, and a change in what the step computes with still runs it)
        self.write("tools/heavy.py", "Q = 1\n")
        self.write("tools/helper.py", "import heavy  # noqa: F401\nK = 1\n")
        self.assertEqual(self.build(), [0, 0])
        rec, why = rebuild.CACHE.match(rebuild.CACHE.name("line9", "a.py", ["--line", "9"]), env=rebuild.step_env("line"))
        self.assertIsNone(why)
        self.assertIn("tools/heavy.py", rec["modules"])
        self.write("tools/heavy.py", "Q = 22  # (the queue changed)\n")
        self.assertEqual(self.build(), ["skip", "skip"])
        self.write("tools/helper.py", "import heavy  # noqa: F401\nK = 22\n")
        self.assertEqual(self.build(), [0, 0])
        self.assertEqual(self.data()["k"], 22)

    def test_the_list_of_what_is_published_is_no_input_of_a_step(self):
        # (#1208: a step that reads data/MANIFEST.json to label what it read is not run again by a publish)
        self.write("data/MANIFEST.json", "{\n}")
        self.write("tools/helper.py", "import os\nK = len(open(os.path.join(os.path.dirname(__file__), '..', 'data', "
                                      "'MANIFEST.json')).read()) * 0 + 1\n")
        self.assertEqual(self.build(), [0, 0])
        rec, why = rebuild.CACHE.match(rebuild.CACHE.name("line9", "a.py", ["--line", "9"]), env=rebuild.step_env("line"))
        self.assertIsNone(why)
        self.assertIn("data/MANIFEST.json", rec["inputs"])
        self.write("data/MANIFEST.json", "{\n }")
        self.assertEqual(self.build(), ["skip", "skip"])
        self.write("raw/in.txt", "two")
        self.assertEqual(self.build(), [0, 0])

    def test_the_extracts_hash_sidecar_is_no_input_of_a_step(self):
        # (#1208: osm_local.base_id's sidecar holds the extract's date: another in each checkout that fetched it anew)
        r = stepcache.DERIVED[0]
        os.makedirs(os.path.join(self.root, os.path.dirname(r)), exist_ok=True)
        self.write(r, "1:1 abc\n")
        self.write("tools/helper.py", "import os\nK = len(open(os.path.join(os.path.dirname(__file__), '..', "
                                      f"{r!r})).read()) * 0 + 1\n")
        self.assertEqual(self.build(), [0, 0])
        self.write(r, "1:2 abc\n")
        self.assertEqual(self.build(), ["skip", "skip"])

    def test_same_output_stops_there(self):
        self.first_build(self.build)
        self.write("tools/helper.py", "K = 1  # (a comment)\n")
        self.assertEqual(self.build(), [0, "skip"])  # (a's output is the same: b reads what it read)

    def test_changed_step_reads_what_it_read(self):
        self.first_build(self.build)
        self.write("tools/b.py", B.replace("B_ADD", "10"))
        self.assertEqual(self.build(), ["skip", 0])
        self.assertEqual(self.data()["b"], 10)  # (b read a's output, put back, not its own of the last run)

    def test_changed_input_reruns(self):
        self.first_build(self.build)
        self.write("raw/in.txt", "two")
        self.assertEqual(self.build(), [0, 0])
        self.assertEqual(self.data()["src"], "two")

    def test_new_probed_file_reruns(self):
        self.first_build(self.build)
        self.write("raw/extra.txt", "")
        self.assertEqual(self.build(), [0, 0])
        self.assertTrue(self.data()["extra"])

    def test_new_file_in_listed_folder_reruns(self):
        self.first_build(self.build)
        self.write("raw/cells/2.bin", "2")
        self.assertEqual(self.build(), [0, 0])
        self.assertEqual(self.data()["cells"], ["1.bin", "2.bin"])
        # (a new tool beside the steps: the import system's listing is no input, nor a distribution's lookup, #947)
        self.write("tools/other.py", "")
        self.write("raw/cells/3.bin.4711.part", "")  # (another step's write in flight)
        self.assertEqual(self.build(), ["skip", "skip"])

    def test_a_record_from_before_947_holds_beside_a_new_tool(self):
        """A record made before #947 holds a listing of its tool's folder (a distribution's lookup): a new file there
        is no reason to run it again; a record made since, listing tools/ itself, is held to it."""
        self.first_build(self.build)
        name = rebuild.CACHE.name("line9", "a.py", ["--line", "9"])
        rec = rebuild.CACHE.records(name)[0]
        self.assertEqual(rec["listed"], stepcache.LISTED)
        env = rebuild.step_env("line")
        old = {**rec, "listings": {**rec["listings"], "tools": "another listing"}}
        del old["listed"]
        self.assertIsNone(rebuild.CACHE.why(old, env=env))
        self.assertEqual(rebuild.CACHE.why({**old, "listed": stepcache.LISTED}, env=env), "the files in tools/")
        self.assertEqual(rebuild.CACHE.why({**old, "listings": {"raw/cells": "another"}}, env=env), "the files in raw/cells/")

    def test_lost_output_put_back(self):
        self.first_build(self.build)
        first = self.data()
        os.remove(os.path.join(self.root, "data", "x.json"))
        self.assertEqual(self.build(), ["skip", "skip"])
        self.assertEqual(self.data(), first)

    def test_from_and_force(self):
        self.first_build(self.build)
        rebuild.FORCE.add("b")
        self.assertEqual(self.build(), ["skip", 0])
        self.assertEqual(self.data()["b"], 1)
        rebuild.FORCE.clear()
        rebuild.FORCE.add("*")
        self.assertEqual(self.build(), [0, 0])

    def test_record_names_what_was_read(self):
        self.first_build(self.build)
        name = rebuild.CACHE.name("line9", "a.py", ["--line", "9"])
        rec = rebuild.CACHE.records(name)[0]
        self.assertEqual(set(rec["modules"]), {"tools/a.py", "tools/helper.py", "tools/atomic.py"})
        # (not the folders probed: tools/, by the distribution's lookup)
        self.assertEqual({r for r, s in rec["inputs"].items() if s != "dir"}, {"raw/in.txt", "raw/extra.txt"})
        self.assertIsNone(rec["inputs"]["raw/extra.txt"])  # (probed, not there)
        self.assertEqual(set(rec["listings"]), {"raw/cells"})
        self.assertEqual(set(rec["outputs"]), {"data/x.json"})  # (not atomic's temporary file)
        self.assertEqual(rec["env"]["OPENBLAS_NUM_THREADS"], rebuild.BLAS["line"])
        self.write("raw/in.txt", "two")
        self.assertEqual(rebuild.CACHE.match(name, env=rebuild.step_env("line")), (None, "raw/in.txt changed"))

    def test_a_declared_input_in_the_key(self):
        """A file outside the checkout (the city mesh the ground reads, #702) is not traced: the step declares it by a
        value that changes with it, and another value runs it again."""
        log = os.path.join(self.root, "reports", "rebuild", "line9.a.log")
        run = lambda k: rebuild.run_step("line9", ["a.py", "--line", "9"], log, declared={"city mesh": k})[2]  # noqa: E731
        self.assertEqual(run("k1"), 0)
        self.assertEqual(run("k1"), "skip")
        name = rebuild.CACHE.name("line9", "a.py", ["--line", "9"])
        self.assertEqual(rebuild.CACHE.records(name)[0]["declared"], {"city mesh": "k1"})
        self.assertEqual(rebuild.CACHE.match(name, env=rebuild.step_env("line"), declared={"city mesh": "k2"}),
                         (None, "city mesh k1 → k2"))
        self.assertEqual(run("k2"), 0)
        self.assertEqual(run("k1"), "skip")  # (the earlier record is kept beside it)
        self.assertEqual(rebuild.run_step("line9", ["a.py", "--line", "9"], log)[2], 0)  # (none declared: another key)

    def test_blas_threads_in_the_key(self):
        """numpy's BLAS threads change results in their last bits: another number runs the step again."""
        self.first_build(self.build)
        with mock.patch.dict(rebuild.BLAS, {"line": "3"}):
            self.assertEqual(self.build(), [0, 0])
        self.assertEqual(self.build(), ["skip", "skip"])  # (the record of each number kept)

    def test_reader_beside_writers_keyed_as_before_them(self):
        """c beside b (b rewrites data/x.json while c reads it): c's key holds x.json as a left it."""
        def phase():
            fail, times = rebuild.run_steps("9", [["a.py", "--line", "9"]])
            res = rebuild.side_by_side("9", [[["b.py", "--line", "9"]], [["c.py", "--line", "9"]]], times)
            return [t[2] for _, ts in res for t in ts]
        self.assertEqual(phase(), [0, 0])
        name = rebuild.CACHE.name("line9", "c.py", ["--line", "9"])
        self.assertEqual(rebuild.CACHE.records(name)[0]["phase"], ["data/x.json"])
        self.assertEqual(phase(), ["skip", "skip"])
        self.write("tools/b.py", B.replace("B_ADD", "10"))
        self.assertEqual(phase(), [0, "skip"])  # (b's new output is not what c read)

    def test_reader_after_the_steps_before_reads_and_keys_their_output(self):
        """d after a and b, beside nothing that writes x.json (as dtm after build_line and platforms, #617): it reads
        b's output every time, and a change to b runs d again."""
        self.write("tools/d.py", C.replace('d["src"]', 'd["b"]').replace("c.json", "d.json"))

        def phase():
            fail, times = rebuild.run_steps("9", [["a.py", "--line", "9"], ["b.py", "--line", "9"]])
            res = rebuild.side_by_side("9", [[["d.py", "--line", "9"]]], times)
            with open(os.path.join(self.root, "data", "d.json"), encoding="utf-8") as f:
                return [t[2] for t in times] + [t[2] for _, ts in res for t in ts], json.load(f)
        self.assertEqual(phase(), ([0, 0, 0], 1))
        self.assertEqual(phase(), (["skip", "skip", "skip"], 1))
        self.write("tools/b.py", B.replace("B_ADD", "10"))
        self.assertEqual(phase(), (["skip", 0, 0], 10))

    def test_child_processes_traced(self):
        """A step whose work runs in multiprocessing children: what they read and write is in its record."""
        self.write("tools/p.py", P)
        self.write("raw/p1.txt", "1")
        fail, times = rebuild.run_steps("9", [["p.py", "--line", "9"]])
        self.assertIsNone(fail, open(os.path.join(self.root, "reports", "rebuild", "line9.p.log")).read() if fail else "")
        rec = times[0][5]
        self.assertEqual(set(rec["outputs"]), {"data/p1.out", "data/p2.out"})
        self.assertEqual(set(rec["inputs"]), {"raw/p1.txt", "raw/p2.txt"})
        self.assertIn("tools/helper.py", rec["modules"])  # (imported by the children only)
        self.assertNotIn("untraced", rec)
        self.assertEqual(rebuild.run_steps("9", [["p.py", "--line", "9"]])[1][0][2], "skip")
        self.write("raw/p1.txt", "one")  # (read by a child only)
        self.assertEqual(rebuild.run_steps("9", [["p.py", "--line", "9"]])[1][0][2], 0)
        self.assertEqual(open(os.path.join(self.root, "data", "p1.out"), encoding="utf-8").read(), "one!")

    def test_failed_step_keeps_no_record(self):
        self.write("tools/b.py", "raise SystemExit('no')\n")
        fail, times = rebuild.run_steps("9", [["a.py", "--line", "9"], ["b.py", "--line", "9"]])
        self.assertEqual(fail, "b.py")
        self.assertEqual(rebuild.CACHE.records(rebuild.CACHE.name("line9", "b.py", ["--line", "9"])), [])

    def test_a_needed_input_missing_stops_the_build(self):
        """#701: placement read the survey only where it was there, and beside dtm.py it was not yet (or half): under
        rebuild a step that needs a missing input stops and names it; run without needing it, it goes on."""
        self.write("tools/n.py", "import os, sys\nROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n"
                                 "sys.path.insert(0, os.path.join(ROOT, 'tools'))\nimport step_inputs\n"
                                 "print('survey', step_inputs.there(os.path.join(ROOT, 'data', 's.json'), ROOT))\n")
        log = os.path.join(self.root, "reports", "rebuild", "line9.n.log")
        fail, _ = rebuild.run_steps("9", [["n.py"]], needs=("data/s.json",))
        self.assertEqual(fail, "n.py")
        self.assertIn("data/s.json: missing", open(log, encoding="utf-8").read())
        fail, times = rebuild.run_steps("9", [["n.py"]])
        self.assertIsNone(fail)
        self.assertIn("survey False", open(log, encoding="utf-8").read())
        self.write("data/s.json", "{}")
        fail, _ = rebuild.run_steps("9", [["n.py"]], needs=("data/s.json",))
        self.assertIsNone(fail)
        self.assertIn("survey True", open(log, encoding="utf-8").read())

    def test_prune(self):
        with mock.patch.object(stepcache, "KEEP", 2):
            self.build()
            self.write("raw/in.txt", "two")
            self.build()
            self.write("raw/in.txt", "three")
            self.build()  # (KEEP records per step: the first run's outputs are named by none)
        n, _ = rebuild.CACHE.prune()
        self.assertGreater(n, 0)
        self.assertEqual(self.build(), ["skip", "skip"])


# (steps that read data/truth.json as the build steps do, each writing what it read to data/<name>.out, #816)
READER = '''import json, os, sys
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRUTH = os.path.join(ROOT, "data", "truth.json")
{body}
open(os.path.join(ROOT, "data", os.path.basename(__file__)[:-3] + ".out"), "w", encoding="utf-8").write(json.dumps(out))
'''
READERS = {
    # (build_line: one section through json.load and .get)
    "signs": 'out = json.load(open(TRUTH, encoding="utf-8")).get("stopSigns", {}).get("signs", [])',
    # (track_styles, line_heights: Path.read_text, json.loads and [])
    "kerbs": 'out = json.loads(Path(TRUTH).read_text(encoding="utf-8"))["kerbFacts"]',
    # (a section the file does not hold: its absence is the key)
    "none": 'out = json.load(open(TRUTH, encoding="utf-8")).get("noSuchSection")',
    # (the whole file read: its items)
    "every": 'out = sorted(k for k, v in json.load(open(TRUTH, encoding="utf-8")).items())',
    # (the text read without a parse)
    "raw": 'out = len(open(TRUTH, encoding="utf-8").read())',
    # (parsed, no section read)
    "nothing": 'out = bool(json.load(open(TRUTH, encoding="utf-8")))',
    # (copied whole, then one section read from the copy)
    "copied": 'out = dict(json.load(open(TRUTH, encoding="utf-8")))["stopSigns"]',
}
# (a step whose multiprocessing children read the file when they import it, as street_profile's workers do)
POOL = '''import json, os
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as fh:
    GEOMETRY = json.load(fh)["streetGeometry"]


def work(n):
    return GEOMETRY["radius"] * n


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        out = list(ex.map(work, [1, 2]))
    open(os.path.join(ROOT, "data", "pool.out"), "w", encoding="utf-8").write(json.dumps(out))
'''
TRUTH = {"readers": {"stopSigns": "signs"}, "stopSigns": {"signs": [1]}, "kerbFacts": {"places": [2]},
         "streetGeometry": {"radius": 3}, "groundPlaces": {"places": [{"name": "a"}]}}


class TruthSectionsTest(unittest.TestCase):
    """#816: a step is keyed by the sections of data/truth.json it read, not by the whole file."""
    write, restore = StepCacheTest.write, StepCacheTest.restore

    def setUp(self):
        StepCacheTest.setUp(self)
        for n, body in READERS.items():
            self.write(f"tools/{n}.py", READER.format(body=body))
        self.write("tools/pool.py", POOL)
        self.truth(TRUTH)

    def truth(self, t):
        self.write("data/truth.json", json.dumps(t, indent=2))

    def run_all(self, names=(*READERS, "pool")):
        fail, times = rebuild.run_steps("9", [[f"{n}.py"] for n in names])
        self.assertIsNone(fail, open(os.path.join(self.root, "reports", "rebuild", f"line9.{fail[:-3]}.log")).read() if fail else "")
        return {t[0][:-3]: t[2] for t in times}, {t[0][:-3]: t[3] for t in times}

    def changed(self, section, value):
        t = json.loads(open(os.path.join(self.root, "data", "truth.json"), encoding="utf-8").read())
        t[section] = value
        self.truth(t)

    def test_a_section_the_step_did_not_read_leaves_it_skipped(self):
        self.assertEqual(set(self.run_all()[0].values()), {0})
        self.assertEqual(set(self.run_all()[0].values()), {"skip"})
        self.changed("groundPlaces", {"places": [{"name": "a"}, {"name": "b"}]})  # (a ground PR's new place)
        codes, why = self.run_all()
        self.assertEqual(codes, {"signs": "skip", "kerbs": "skip", "none": "skip", "pool": "skip",
                                 "every": 0, "raw": 0, "nothing": 0, "copied": 0})
        self.assertEqual(why["every"], "data/truth.json changed")
        self.changed("stopSigns", {"signs": [1, 5]})
        codes, why = self.run_all()
        self.assertEqual((codes["signs"], codes["kerbs"], codes["copied"]), (0, "skip", 0))
        self.assertEqual(why["signs"], "data/truth.json: stopSigns changed")
        self.assertEqual(json.load(open(os.path.join(self.root, "data", "signs.out"), encoding="utf-8")), [1, 5])
        self.changed("noSuchSection", {"now": "there"})
        codes, why = self.run_all(["none", "signs"])
        self.assertEqual((codes, why["none"]), ({"none": 0, "signs": "skip"}, "data/truth.json: noSuchSection there"))

    def test_the_record_holds_the_sections_read(self):
        _, times = rebuild.run_steps("9", [["kerbs.py"], ["every.py"], ["pool.py"]])
        kerbs, every, pool = (t[5] for t in times)
        self.assertTrue(kerbs["inputs"]["data/truth.json"].startswith(stepcache.SECTIONS))
        self.assertEqual(kerbs["sections"], {"data/truth.json": {"kerbFacts": stepcache.section_hash(TRUTH["kerbFacts"])}})
        self.assertEqual(every["inputs"]["data/truth.json"], rebuild.CACHE.hashes.state("data/truth.json"))
        self.assertNotIn("sections", every)
        self.assertEqual(set(pool["sections"]["data/truth.json"]), {"streetGeometry"})  # (read by the step and its children)
        self.changed("streetGeometry", {"radius": 4})
        self.assertEqual(self.run_all(["pool"])[0], {"pool": 0})
        self.assertEqual(json.load(open(os.path.join(self.root, "data", "pool.out"), encoding="utf-8")), [4, 8])

    def test_a_truth_gone_runs_the_step_and_an_old_checkout_does_not_take_the_record(self):
        self.run_all(["signs"])
        os.remove(os.path.join(self.root, "data", "truth.json"))
        name = rebuild.CACHE.name("line9", "signs.py", [])
        self.assertEqual(rebuild.CACHE.match(name, env=rebuild.step_env("line"))[1], "data/truth.json not there")
        self.truth(TRUTH)
        rec = rebuild.CACHE.records(rebuild.CACHE.name("line9", "signs.py", []))[0]
        # (a checkout from before #816 compares the value with the file's hash: never equal, so it runs the step)
        self.assertNotEqual(rec["inputs"]["data/truth.json"], rebuild.CACHE.hashes.state("data/truth.json"))

    def test_the_noting_dict_reads_as_the_dict(self):
        seen = []
        s = stepcache.Sections({"a": 1, "b": {"c": 2}}, seen.append)
        self.assertEqual((s["a"], s.get("b"), "x" in s, s.get("x", 9)), (1, {"c": 2}, False, 9))
        self.assertTrue(s)
        self.assertEqual(seen, ["a", "b", "x", "x"])
        for whole in (lambda: list(s), lambda: dict(s), lambda: {**s}, lambda: json.dumps(s), len, lambda: s == {},
                      lambda: s.items(), lambda: __import__("copy").deepcopy(s), lambda: __import__("pickle").dumps(s)):
            seen.clear()
            whole() if whole is not len else len(s)
            self.assertIn(None, seen, whole)
        self.assertEqual(type(__import__("pickle").loads(__import__("pickle").dumps(s))), dict)


# (a made-up step of a line's chain by the real step's name: it reads its files (a CRC of each, so it sees a stamped file
# as another) and writes its own, or adds to the line file as the writers after build_line do)
FAKE = '''import json, os, sys, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from atomic import replacing
NAME, READS, WRITES, FRESH = {name!r}, {reads!r}, {writes!r}, {fresh!r}
if "--graph" in sys.argv or "--city" in sys.argv:  # (a tool's graph or city mode writes the city's file, before any line's: tools/rebuild.py city)
    WRITES, FRESH = "data/city." + NAME + ".json", True
    READS = [r for r in READS if "line9" not in r]  # (a city step reads no line's file)
seen = {{}}
for r in READS:
    p = os.path.join(ROOT, r)
    seen[r] = zlib.crc32(open(p, "rb").read()) if os.path.exists(p) else None
out = os.path.join(ROOT, WRITES)
d = {{"provenance": {{"lists": {{}}}}}} if FRESH else json.load(open(out, encoding="utf-8"))
d[NAME] = seen
with replacing(out, "w", encoding="utf-8") as f:
    json.dump(d, f)
'''
L = "data/line9.json"
CHAIN = {  # name: (what it reads, what it writes, a file of its own)
    "build_line": (["raw/in.txt"], L, True), "platforms": ([], L, False), "osm_speeds": ([], L, False),
    "cant": ([], L, False), "clearances": ([], L, False),
    "osm_validate": ([L], "data/line9.validate.json", True), "geoportal": (["raw/in.txt"], "data/city.geo.json", True),
    "features": (["raw/in.txt"], "data/city.features.json", True),   # (the city's: a line has no feature layer of its own, #1145)
    "dtm": (["raw/in.txt"], "data/line9.dtm.json", True), "zps_source": (["data/line9.dtm.json"], "data/line9.zps.json", True),
    "placement": (["data/line9.dtm.json"], L, False), "track_styles": (["data/line9.dtm.json"], L, False),
    "track_graph": (["raw/in.txt"], "data/city.graph.json", True),
    "graph_structures": (["raw/in.txt"], "data/city.structures.json", True),
    "graph_routes": (["raw/in.txt"], "data/city.routes.json", True),
    "city_platforms": (["data/city.graph.json"], "data/city.platforms.json", True),
    "city_landmarks": (["data/city.graph.json", "raw/in.txt"], "data/city.landmarks.json", True),  # (data/tiles/landmarks.bin)
    "tram_feed": (["raw/in.txt"], "data/tram.gtfs.zip", True),
    "stop_depots": (["data/city.graph.json", "raw/in.txt"], "data/city.depots.json", True),
    "city_placement": (["data/city.routes.json", "data/city.platforms.json", "data/city.dtm.json", "data/city.features.json"], "data/city.placement.json", True),
    "track_plates": (["data/city.graph.json", "data/city.features.json", "data/city.placement.json"], "data/city.plates.json", True),
    "edge_limits": (["data/city.curvature.json", "data/city.cant.json", "data/city.speeds.json", "data/city.placement.json", "data/city.heights.json"], "data/city.limits.json", True),
    "street_graph": (["data/city.graph.json", "data/city.structures.json", "data/city.dtm.json", "raw/in.txt"], "data/city.roads.json", True),
    "loop_rests": (["data/city.routes.json", "data/city.depots.json", "data/city.placement.json", "data/city.roads.json",
                    "raw/in.txt"], "data/city.rests.json", True),
    "city_names": (["data/city.graph.json", "raw/in.txt"], "data/city.names.json", True),
    "edge_drive": (["data/city.graph.json", "data/city.routes.json"], "data/city.drive.json", True),
    "city_heads": (["data/city.placement.json", "data/city.roads.json", "data/city.footways.json", "data/city.features.json", "data/city.dtm.json"], "data/city.heads.json", True),
    "junctions": (["data/city.heads.json", "data/city.roads.json", "data/city.routes.json"], "data/city.junctions.json", True),
    "junction_plan": (["data/city.junctions.json", "data/city.placement.json", "data/city.heads.json", "data/city.routes.json", "data/city.graph.json"], "data/city.plans.json", True),
    "ipr_track_scheme": (["data/city.graph.json", "data/city.platforms.json", "raw/in.txt"], "data/city.scheme.json", True),
    "edge_styles": (["data/city.dtm.json", "data/city.platforms.json", "data/city.scheme.json"], "data/city.styles.json", True),
    "edge_beds": (["data/city.styles.json", "data/city.dtm.json"], "data/city.beds.json", True),
    "track_frame": (["data/city.styles.json", "data/city.beds.json", "data/city.dtm.json"], "data/city.trackframe.json", True),
    "edge_cant": (["data/city.platforms.json", "data/city.routes.json"], "data/city.cant.json", True),
    "edge_structures": (["data/city.structures.json"], "data/city.decks.json", True),
    "edge_cross_level": (["data/city.styles.json", "data/city.decks.json", "data/city.dtm.json"], "data/city.crosslevel.json", True),
    "edge_wire": (["data/city.heights.json", "data/city.structures.json", "data/city.geo.json", "data/city.dtm.json"],
                  "data/city.wire.json", True),
    "ipr_pits": (["data/line9.dtm.json"], "data/ipr.fills.json", True),
    "line_heights": (["data/line9.dtm.json", "data/ipr.fills.json"], L, False), "line_structures": ([], L, False), "cross_level": ([], L, False),
    "deck_fit": ([L], "data/line9.dtm.json", False),  # (the survey's file again, in place, after the heights: #1018)
    "street_profile": ([L, "data/line9.dtm.json"], "data/line9.streets.json", True),
    # (on the city's street surface, which street_profile --city writes as data/city.street_profile.json here)
    "carriageway": (["data/city.roads.json", "data/city.street_profile.json", "data/city.dtm.json"], "data/city.carriageway.json", True),
    "city_lanes": (["data/city.carriageway.json", "data/city.roads.json", "data/city.heads.json", "data/city.junctions.json",
                    "data/city.graph.json", "data/city.routes.json", "data/city.structures.json"], "data/city.lanes.json", True),
    "ground_mesh": ([L, "data/line9.dtm.json", "data/line9.streets.json"], "data/line9.ground.json", True),
    "network": ([L, "data/line9.ground.json", "data/line9.dtm.json"], "data/line9.network.json", True)}


class ChainTest(InitialBuild):
    """A line's whole chain (rebuild, heights, ground) with made-up steps and the real build_id.py: a second rebuild with
    nothing changed runs no step, though build_id rewrote the files the steps before it wrote (#702)."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="test_rebuild_chain_")
        self.addCleanup(shutil.rmtree, self.root, True)
        for d in ("tools", "data", "raw", "reports/rebuild"):
            os.makedirs(os.path.join(self.root, d))
        for f in ("atomic.py", "stepcache.py", "step_inputs.py", "build_id.py"):
            shutil.copy(os.path.join(TOOLS, f), os.path.join(self.root, "tools", f))
        for name, (reads, writes, fresh) in CHAIN.items():
            self.write(f"tools/{name}.py", FAKE.format(name=name, reads=reads, writes=writes, fresh=fresh))
        self.write("raw/in.txt", "one")
        self.saved = rebuild.ROOT, rebuild.CACHE, set(rebuild.FORCE)
        self.addCleanup(self.restore)
        rebuild.ROOT, rebuild.CACHE = self.root, stepcache.Cache(self.root)
        rebuild.FORCE.clear()
        self.mesh = "k1"
        for p in (mock.patch.dict(rebuild.DTM, {"9": ["x"]}), mock.patch.dict(rebuild.HOLD, {}, clear=True),
                  mock.patch.object(rebuild, "select_packages", lambda *a, **k: []),
                  mock.patch.object(rebuild, "city_mesh", lambda: self.mesh)):
            p.start()
            self.addCleanup(p.stop)

    restore = StepCacheTest.restore
    write = StepCacheTest.write

    def chain(self):
        """The city's steps and the line's three phases as rebuild.main runs them: their summaries."""
        with contextlib.redirect_stdout(io.StringIO()):
            return [rebuild.city(), rebuild.rebuild("9"), *rebuild.after_lines(["9"])]

    def files(self):
        d = os.path.join(self.root, "data")
        return {f: open(os.path.join(d, f), "rb").read() for f in sorted(os.listdir(d))}

    def test_a_second_rebuild_runs_no_step(self):
        first = self.first_build(self.chain)
        self.assertTrue(all("FAILED" not in r and "skipped" not in r for r in first), first)
        want, off = build_id.check("9", self.root)
        self.assertEqual(off, {})
        self.assertEqual(set(build_id.ids("9", self.root)), {"line9.dtm.json", "line9.network.json", "line9.ground.json"})
        built = self.files()
        again = self.chain()
        self.assertEqual([r.rsplit(", ", 1)[1] for r in again],
                         [f"all {len(rebuild.CITY)} steps skipped", "all 10 steps skipped", "all 6 steps skipped",
                          f"all {len(rebuild.CITY_AFTER) - len(rebuild.ALONE)} steps skipped",
                          f"all {len(rebuild.ALONE)} steps skipped", "all 3 steps skipped"])
        self.assertEqual(self.files(), built)  # (each step's output put back, build_id's stamped files last)
        self.assertEqual(build_id.check("9", self.root), (want, {}))

    def test_the_ground_runs_on_another_city_mesh_and_the_network_after_it_only_if_it_changed(self):
        self.first_build(self.chain)
        self.mesh = "k2"
        r = self.chain()
        self.assertTrue(r[-1].endswith("ran ground_mesh; 2 skipped"), r)  # (the same ground: the network and the ID stand)
        self.assertIn("city mesh k1 → k2", open(os.path.join(self.root, "reports", "rebuild", "ground.summary.log"), encoding="utf-8").read())
        self.write("tools/street_profile.py", FAKE.format(name="street_profile", reads=[L], writes="data/line9.streets.json", fresh=True))
        r = self.chain()
        self.assertTrue(r[2].endswith("ran street_profile; 5 skipped"), r)  # (its tool changed: the line's step and the city's)
        # (the city's street surface, after the ground; the same file again, so the division and the lanes stand)
        self.assertTrue(r[4].endswith("ran street_profile; 2 skipped"), r)
        self.assertTrue(r[3].endswith(f"all {len(rebuild.CITY_AFTER) - len(rebuild.ALONE)} steps skipped"), r)
        self.assertTrue(r[-1].endswith("ran ground_mesh, network, build_id"), r)  # (a new ground, a new network on it)
        self.assertEqual(build_id.check("9", self.root)[1], {})

    def test_a_line_file_changed_stamps_every_file_again(self):
        self.first_build(self.chain)
        old = build_id.line_id("9", self.root)
        self.write("raw/in.txt", "two")
        self.assertTrue(all("FAILED" not in r for r in self.chain()))
        want, off = build_id.check("9", self.root)
        self.assertNotEqual(want, old)
        self.assertEqual(off, {})


GROUND_STUB = """import json, os
p = os.path.join("data", "tiles.json")
idx = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"graph": "g1", "tiles": []}
with open(os.path.join("raw", "ground.txt"), encoding="utf-8") as f:
    g = f.read()
ents = {t["name"]: t for t in idx["tiles"]}
for n in ("a", "b"):   # (the other layers' entries kept as they were, as city_ground.py publish keeps them)
    ents[n] = ents.get(n, {"name": n}) | {"ground": {"bytes": 1, "digest": g + n}}
idx["tiles"] = list(ents.values())
idx.setdefault("layers", {})["ground"] = {}
idx.setdefault("provenance", {}).setdefault("lists", {})["ground"] = {"tool": "city_ground.py", "levels": [], "count": []}
with open(p + ".part", "w", encoding="utf-8") as f:
    json.dump(idx, f)
os.replace(p + ".part", p)
"""
PACKER_STUB = """import hashlib, json, os
p = os.path.join("data", "tiles.json")
with open(p, encoding="utf-8") as f:
    idx = json.load(f)
with open(os.path.join("raw", "LAYER.txt"), encoding="utf-8") as f:
    src = f.read()
for t in idx["tiles"]:   # (a layer of what the tile's entry holds so far: the ground and the layers before it)
    t["LAYER"] = {"bytes": 1, "digest": hashlib.sha256((src + json.dumps(t, sort_keys=True)).encode()).hexdigest()[:16]}
idx.setdefault("layers", {})["LAYER"] = {}
idx.setdefault("provenance", {}).setdefault("lists", {})["LAYER"] = {"tool": "LAYER.py", "levels": [], "count": []}
with open(p + ".part", "w", encoding="utf-8") as f:
    json.dump(idx, f)
os.replace(p + ".part", p)
"""


class TilesTest(InitialBuild):
    """The city's tiles (city_tiles): the ground, not a cached step, publishes data/tiles.json with the layers' entries
    of the last run kept; the layers' steps after it are cached steps (#1243). Made-up steps: each layer's reads the
    index and adds its entry from its raw file and what the entry holds so far."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="test_rebuild_tiles_")
        self.addCleanup(shutil.rmtree, self.root, True)
        for d in ("tools", "data", "raw", "reports/rebuild"):
            os.makedirs(os.path.join(self.root, d))
        for f in ("atomic.py", "stepcache.py", "step_inputs.py"):
            shutil.copy(os.path.join(TOOLS, f), os.path.join(self.root, "tools", f))
        self.layers = [st[0][:-3] for st in rebuild.PACKERS]
        self.write("tools/city_ground.py", GROUND_STUB)
        self.write("raw/ground.txt", "g")
        for n in self.layers:
            self.write(f"tools/{n}.py", PACKER_STUB.replace("LAYER", n))
            self.write(f"raw/{n}.txt", n)
        self.saved = rebuild.ROOT, rebuild.CACHE, set(rebuild.FORCE)
        self.addCleanup(self.restore)
        rebuild.ROOT, rebuild.CACHE = self.root, stepcache.Cache(self.root)
        rebuild.FORCE.clear()

    def restore(self):
        rebuild.ROOT, rebuild.CACHE = self.saved[:2]
        rebuild.FORCE.clear()
        rebuild.FORCE.update(self.saved[2])

    def write(self, rel, text):
        p = os.path.join(self.root, rel)
        with open(p + ".part", "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(p + ".part", p)

    def test_city_path_memory_budget_includes_the_parent(self):
        with mock.patch.dict(os.environ, TRAM_CITY_JOBS="2"), mock.patch.object(os, "cpu_count", return_value=8):
            estimate = rebuild.last_gb("city")
            self.assertEqual(estimate(["edge_styles.py"]), 10.5)
            self.assertEqual(estimate(["graph_routes.py"]), 3.0)

    def test_ground_and_lanes_share_only_the_time_after_the_street_surface(self):
        ready, started = threading.Event(), threading.Barrier(2, timeout=5)
        done, releases = [], []

        def finish(name):
            done.append(name)
            code = lane_exit if name == "city_lanes.py" else 0
            return name, 1, code, "", None, None, code != "skip"

        def step(label, st, *args, **kwargs):
            if st[0] == "street_profile.py":
                ready.set()
            elif st[0] == "carriageway.py":
                started.wait()
            else:
                self.assertIn("carriageway.py", done)
            return finish(st[0])

        def ground(reserve, release):
            releases.append(release)
            self.assertTrue(ready.is_set())
            self.assertGreaterEqual(reserve, 7.0)
            self.assertFalse(os.path.exists(release))
            started.wait()
            deadline = time.monotonic() + 5
            while not os.path.exists(release) and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(os.path.exists(release))
            self.assertIn("city_lanes.py", done)
            return finish("city_ground.py")

        def pack(ground_ready):
            self.assertTrue(ground_ready)
            self.assertIn("city_lanes.py", done)
            self.assertIn("city_ground.py", done)
            return "packed"

        with mock.patch.dict(os.environ, TRAM_CITY_OVERLAP="1"), mock.patch.object(os, "cpu_count", return_value=8), \
                mock.patch.object(rebuild, "room_gb", return_value=26), mock.patch.object(rebuild, "run_step", step), \
                mock.patch.object(rebuild, "heights", return_value="ready"), mock.patch.object(rebuild, "ground", return_value="ready"), \
                mock.patch.object(rebuild, "city_ground", ground), mock.patch.object(rebuild, "city_tiles", pack), \
                mock.patch.object(rebuild, "CITY_AFTER", [x for x in rebuild.CITY_AFTER if x[0][0][:-3] in rebuild.ALONE]), \
                mock.patch.object(rebuild, "WAITS_AFTER", {**rebuild.WAITS_AFTER, "street_profile": (), "carriageway": ("street_profile",)}):
            for lane_exit in (0, "skip"):
                done.clear()
                ready.clear()
                self.assertEqual(rebuild.after_lines(rebuild.ALL_LINES)[-1], "packed")
                self.assertFalse(os.path.exists(releases[-1]))
            self.assertNotEqual(*releases)

    def run_tiles(self):
        """(what city_tiles said, the index it left)."""
        said = rebuild.city_tiles()
        with open(os.path.join(self.root, "data", "tiles.json"), encoding="utf-8") as f:
            index = json.load(f)
        self.assertNotIn("FAILED", said)
        return said, index

    def test_nothing_changed_skips_every_layer_and_a_change_runs_from_its_layer_on_once(self):
        said, first = self.first_build(self.run_tiles)
        self.assertIn("ran " + ", ".join(self.layers), said)
        self.assertEqual(sorted(k for k in first["tiles"][0] if k not in ("name", "ground")), sorted(self.layers))
        said, again = self.run_tiles()
        self.assertIn(f"all {len(self.layers)} steps skipped", said)
        self.assertEqual(again, first)                     # (put back as the steps left it)
        # (a change to one layer's source: the steps before it skip, it and those after it run, as each reads its index)
        k = self.layers.index("tile_zebras")
        self.write("raw/tile_zebras.txt", "other")
        said, changed = self.run_tiles()
        self.assertIn("ran " + ", ".join(self.layers[k:]) + f"; {k} skipped", said)
        self.assertNotEqual(changed["tiles"][0]["tile_zebras"], first["tiles"][0]["tile_zebras"])
        self.assertEqual([changed["tiles"][0][n] for n in self.layers[:k]], [first["tiles"][0][n] for n in self.layers[:k]])
        # (and the run after it skips every one: the first step's index holds no layer of the last run, #1243)
        said, after = self.run_tiles()
        self.assertIn(f"all {len(self.layers)} steps skipped", said)
        self.assertEqual(after, changed)

    def test_first_objects_added_by_a_later_layer_do_not_repeat_the_first_packer(self):
        os.makedirs(os.path.join(self.root, "data", "tiles"))
        path = "data/tiles/new.objects.bin"
        self.write("tools/tile_objects.py", PACKER_STUB.replace("LAYER", "tile_objects") +
                   "for name in os.listdir('data/tiles'):\n"
                   "    if name.endswith('.objects.bin'):\n"
                   "        os.remove(os.path.join('data/tiles', name))\n")
        self.write("tools/tile_decks.py", PACKER_STUB.replace("LAYER", "tile_decks") +
                   f"with open('{path}', 'wb') as f:\n"
                   "    f.write(b'new')\n")
        self.run_tiles()
        said, _ = self.run_tiles()
        self.assertIn(f"all {len(self.layers)} steps skipped", said)
        with open(os.path.join(self.root, path), "rb") as f:
            self.assertEqual(f.read(), b"new")
        self.write("data/tiles/unrelated.bin", "new input")
        said, _ = self.run_tiles()
        self.assertIn("ran tile_objects", said)

    def test_the_ground_changed_runs_every_layer(self):
        self.first_build(self.run_tiles)
        self.write("raw/ground.txt", "h")
        said, _ = self.run_tiles()
        self.assertIn("ran " + ", ".join(self.layers), said)


class StepsTest(unittest.TestCase):
    def test_ground_network_and_build_id_after_the_street_surfaces(self):
        """#702: the ground reads the street surfaces, the network the ground file, the build ID every file: each a step
        of the cache, --from names them."""
        self.assertEqual([st[0] for st in rebuild.ground_steps("17")], ["ground_mesh.py", "network.py", "build_id.py"])
        self.assertIn("--no-network", rebuild.ground_steps("17")[0])  # (the network a step of its own)
        self.assertTrue({"ground_mesh", "network", "build_id"} <= rebuild.names())
        self.assertEqual(rebuild.args(["9", "--from", "ground"])[2], {"ground_mesh"})

    def test_platforms_before_the_survey(self):
        """dtm reads the platforms platforms.py writes (the shelters' stops, #617): it runs before the groups, and no
        group beside dtm's writes them."""
        with mock.patch.dict(rebuild.DTM, {"17": ["x"]}), mock.patch.object(rebuild, "select_packages", lambda *a, **k: []):
            first, groups, then = rebuild.steps("17")
        self.assertEqual([st[0] for st in first], ["build_line.py", "platforms.py"])
        flat = [st[0] for g in groups for st in g]
        self.assertNotIn("platforms.py", flat)
        self.assertIn("dtm.py", flat)
        self.assertEqual({st[0] for st in first} | set(flat),
                         {"build_line.py", "dtm.py", "zps_source.py"}
                         | {w[0] for w in rebuild.writers("17")})

    def test_placement_after_the_survey(self):
        """placement reads the survey for the stop types (#701): it runs after the groups, dtm's among them, and before
        the track styles; the steps after dtm need the survey file of a line that has one, not of one that has none."""
        with mock.patch.dict(rebuild.DTM, {"17": ["x"]}), mock.patch.object(rebuild, "select_packages", lambda *a, **k: []), \
                mock.patch.dict(rebuild.HOLD, {}, clear=True):
            _, groups, then = rebuild.steps("17")
            self.assertEqual(rebuild.needs("17"), ("data/line17.dtm.json",))
        self.assertNotIn("placement.py", [st[0] for g in groups for st in g])
        self.assertEqual([st[0] for st in then], ["placement.py", "track_styles.py"])
        with mock.patch.dict(rebuild.DTM, {}, clear=True):
            self.assertEqual(rebuild.needs("17"), ())
        self.assertIn("placement", rebuild.names())
        self.assertIn("track_styles", rebuild.names())


    def test_the_citys_world_before_the_lines_and_what_reads_the_heights_after_them(self):
        """#715 step 4: the platforms before the city's survey (it names the shelters' stops from them), the survey before
        the styles; the structures and the cross level of the edges read the top of rail the lines' heights write, the
        limits' gradient boards the heights (#1056)."""
        first = [" ".join(st) for st, _, _ in rebuild.CITY]
        # (the routes after the platforms: their stops stand at the platforms' stop points, #1241)
        self.assertLess(first.index("city_platforms.py"), first.index("graph_routes.py"))
        self.assertIn("city_platforms", rebuild.WAITS["graph_routes"])
        self.assertLess(first.index("city_platforms.py"), first.index("dtm.py --city"))
        self.assertLess(first.index("dtm.py --city"), first.index("edge_styles.py"))
        # (the scheme's reading takes its termini from the stops and is the styles' baseline, #1112)
        self.assertLess(first.index("city_platforms.py"), first.index("ipr_track_scheme.py"))
        self.assertLess(first.index("ipr_track_scheme.py"), first.index("edge_styles.py"))
        self.assertLess(first.index("dtm.py --city"), first.index("features.py --city"))   # (the survey's shelters, #973)
        self.assertLess(first.index("city_heads.py"), first.index("junctions.py"))   # (the heads' groups, #33)
        self.assertLess(first.index("junctions.py"), first.index("junction_plan.py --records"))   # (a plan of each record, #33)
        self.assertEqual([st[0] for st, _, _ in rebuild.CITY_AFTER],
                         ["deck_fit.py", "edge_structures.py", "edge_limits.py", "edge_cross_level.py", "street_profile.py", "edge_wire.py",
                          "carriageway.py", "city_lanes.py"])   # (the division and the lanes on the street surface: #556, #1188)
        self.assertTrue({"city_platforms", "edge_styles", "edge_structures", "edge_cross_level", "track_graph"} <= rebuild.names())
        self.assertEqual(len({log for _, log, _ in rebuild.CITY + rebuild.CITY_AFTER}), len(rebuild.CITY + rebuild.CITY_AFTER))


class ByNeedTest(unittest.TestCase):
    """#1157: the city's steps start when what they read stands, side by side where they read nothing of each other."""
    STEPS = [([f"{n}.py"], f"{n}.log", n) for n in "abcd"]
    WAITS = {"a": (), "b": ("a",), "c": ("a",), "d": ("b", "c")}

    def run_all(self, fail=(), **kw):
        log, lock, now, most = [], threading.Lock(), [0], [0]

        def run(st, _):
            with lock:
                log.append(("start", st[0][:-3]))
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.05)
            with lock:
                log.append(("end", st[0][:-3]))
                now[0] -= 1
            return (st[0], 0, 1 if st[0][:-3] in fail else 0, "", None, None, True)
        res, failed = rebuild.by_need(self.STEPS, self.WAITS, run, **kw)
        return log, most[0], res, failed

    def test_a_step_starts_after_what_it_waits_for_and_beside_the_rest(self):
        log, most, res, failed = self.run_all(most=4)
        self.assertIsNone(failed)
        self.assertEqual([r[0] for r in res], ["a.py", "b.py", "c.py", "d.py"])   # (the list's order, whatever ended first)
        at = {e: k for k, e in enumerate(log)}
        for n, ws in self.WAITS.items():
            for w in ws:
                self.assertLess(at[("end", w)], at[("start", n)])
        self.assertEqual(most, 2)   # (b and c side by side)
        self.assertLess(at[("start", "c")], at[("end", "b")])

    def test_as_many_as_the_cores_and_the_memory_hold(self):
        self.assertEqual(self.run_all(most=1)[1], 1)
        self.assertEqual(self.run_all(most=4, gb=lambda st: 3.0, room=5.0)[1], 1)   # (two would take 6 of 5 GB)
        self.assertEqual(self.run_all(most=4, gb=lambda st: 9.0, room=5.0)[1], 1)   # (larger than the room: alone, not never)
        self.assertEqual(self.run_all(most=4, gb=lambda st: 2.0, room=5.0)[1], 2)

    def test_after_a_failure_no_other_starts(self):
        log, _, res, failed = self.run_all(fail={"b"}, most=4)
        self.assertEqual(failed[2], "b")
        self.assertNotIn(("start", "d"), log)
        self.assertIn(("end", "c"), log)   # (what ran beside it ends)

    def test_a_step_that_waits_for_one_the_list_does_not_hold_is_refused(self):
        with self.assertRaises(AssertionError):
            rebuild.by_need(self.STEPS[1:], self.WAITS, lambda st, log: None)
        res, failed = rebuild.by_need(self.STEPS[1:], self.WAITS, lambda st, log: (st[0], 0, 0, "", None, None, True), ended=["a"])
        self.assertEqual((len(res), failed), (3, None))   # (an earlier call's step: the street surface after the rest)

    def test_every_step_names_what_it_waits_for_and_stands_after_it(self):
        for sts, waits in ((rebuild.CITY, rebuild.WAITS), (rebuild.CITY_AFTER, rebuild.WAITS_AFTER)):
            names = [st[0][:-3] for st, _, _ in sts]
            self.assertEqual(sorted(names), sorted(waits))
            for k, n in enumerate(names):
                self.assertLessEqual(set(waits[n]), set(names[:k]), n)   # (full_time's chain reads the list in order)
        self.assertLessEqual(set(rebuild.ALONE), set(rebuild.WAITS_AFTER))

    def test_no_step_read_a_file_of_a_step_it_does_not_wait_for(self):
        """Against the machine's step cache: what each city step read in its last recorded run. A file two steps of a
        list write is its last writer's before the reader. Skipped where the machine holds no records."""
        try:
            cache = stepcache.Cache(rebuild.ROOT, stepcache.machine_dir())
        except Exception as e:
            self.skipTest(f"no step cache: {e}")
        seen = 0
        for sts, waits in ((rebuild.CITY, rebuild.WAITS), (rebuild.CITY_AFTER, rebuild.WAITS_AFTER)):
            recs = {}
            for st, _, _ in sts:
                r = cache.records(cache.name("city", st[0], st[1:]))
                if r:
                    recs[st[0][:-3]] = r[0]
            order = [st[0][:-3] for st, _, _ in sts]

            def all_waits(n, waits=waits):
                out, todo = set(), list(waits[n])
                while todo:
                    w = todo.pop()
                    if w not in out:
                        out.add(w)
                        todo += waits[w]
                return out
            for n, rec in recs.items():
                for f in rec["inputs"]:
                    if f in stepcache.DERIVED:  # (the extract's hash beside it, written by whichever step asks first)
                        continue
                    writers = [w for w in order[:order.index(n)] if w in recs and f in recs[w]["outputs"]]
                    later = [w for w in order[order.index(n) + 1:] if w in recs and f in recs[w]["outputs"]]
                    self.assertFalse(later and not writers, f"{n} read {f}, which {later} writes after it in the list")
                    if writers:
                        seen += 1
                        self.assertIn(writers[-1], all_waits(n), f"{n} read {f} of {writers[-1]} and does not wait for it")
        if not seen:
            self.skipTest("the step cache holds no record of the city's steps")


class ArgsTest(unittest.TestCase):
    def test_args(self):
        self.assertEqual(rebuild.args(["9", "17"]), (["9", "17"], False, set()))
        self.assertEqual(rebuild.args(["--parallel"])[1:], (True, set()))
        self.assertEqual(rebuild.args(["9", "--from", "track"]), (["9"], False, {"build_line"}))
        self.assertEqual(rebuild.args(["--force"])[2], {"*"})
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertIsNone(rebuild.args(["--from", "nothing"]))
        self.assertIn("the steps: bridge_ways, build_id, build_line", out.getvalue())
        self.assertIsNone(rebuild.args(["--help"]))


class Records:
    """A step cache's records stand-in: every step ran 60 s, but for `secs`; the steps in `none` have no record."""
    def __init__(self, secs=None, none=()):
        self.secs, self.none = secs or {}, set(none)

    def name(self, label, tool, args):
        return (label, tool)

    def records(self, name):
        return [] if name in self.none else [{"secs": self.secs.get(name, 60.0), "when": "2026-12-02 18:00"}]


class ExpectTest(unittest.TestCase):
    """A rebuild's expected time is a full run of its lines by the step cache's last runs (#815)."""
    def setUp(self):
        line = ([["build_line.py"], ["platforms.py"]], [[["osm_speeds.py"], ["cant.py"]], [["geoportal.py"]]], [["placement.py"]])
        for p in (mock.patch.object(rebuild, "steps", lambda n, say=True: line),
                  mock.patch.object(rebuild, "CITY", [(["track_graph.py"], "", ""), (["dtm.py", "--city"], "", "")]),
                  mock.patch.object(rebuild, "CITY_AFTER", [(["edge_structures.py"], "", "")]),
                  mock.patch.object(rebuild, "DTM", {"9": ()}), mock.patch.object(rebuild, "HOLD", {}),
                  mock.patch.object(rebuild, "ground_steps", lambda n: [["ground_mesh.py"]]),
                  mock.patch("sysinfo.workers", lambda gb, most=4: 1),   # (expect() counts the lines side by side by free memory)
                  mock.patch.object(rebuild, "CACHE", Records({("line17", "build_line.py"): 600.0}))):
            p.start()
            self.addCleanup(p.stop)

    def test_the_phases_in_the_order_they_run(self):
        # (city 120: the survey waits for the graph; a line 120 before, the longer group 120, 60 after: 300, line 17 840
        # with its 600 s build_line; heights: ipr_pits, line_heights 120, each line's structures and cross level 120,
        # line 9's street surfaces 60: 420; then the longer of edge_structures 60 and the ground, 60 a line, #1157)
        self.assertEqual(rebuild.full_time(["9", "17"], False), (120 + 300 + 840 + 420 + 120, []))
        self.assertEqual(rebuild.full_time(["9", "17"], False, gside=2), (120 + 300 + 840 + 420 + 60, []))  # (both grounds at once)
        self.assertEqual(rebuild.full_time(["9", "17"], True, 2), (120 + 840 + 420 + 120, []))  # (the longest line)
        self.assertEqual(rebuild.full_time(["9", "17"], True, 1), (120 + 1140 + 420 + 120, []))  # (one at a time)
        with mock.patch.object(rebuild, "CITY", [(["track_graph.py"], "", ""), (["tram_feed.py"], "", ""), (["dtm.py", "--city"], "", "")]):
            self.assertEqual(rebuild.full_time(["9"], False)[0], 120 + 300 + 300 + 60)   # (the feed beside the chain)
        with mock.patch.object(rebuild, "CITY_AFTER", [(["edge_structures.py"], "", ""), (["street_profile.py", "--city"], "", "")]):
            self.assertEqual(rebuild.full_time(["9"], False)[0], 120 + 300 + 300 + 60 + 60)   # (the street surface after both)

    def test_a_rebuild_of_every_line_builds_the_citys_tiles_too(self):
        # (#715 stage D: a batch's rebuild publishes the city's tiles last, the ground and then the layers' steps by
        # their records, 60 s each, #1243; one line's run builds none)
        with mock.patch.object(rebuild, "ALL_LINES", ("9", "17")):
            self.assertEqual(rebuild.full_time(["17", "9"], False)[0],
                             120 + 300 + 840 + 420 + 120 + rebuild.CITY_TILES_S + 60 * len(rebuild.PACKERS))
            self.assertEqual(rebuild.full_time(["17"], False)[0], 120 + 840 + 240 + 60)   # (no street surfaces: not in DTM)

    def test_steps_without_a_record_take_at_least_the_historys_time(self):
        rebuild.CACHE.none = {("line17", "geoportal.py"), ("heights", "line_heights.py")}
        self.assertEqual(rebuild.full_time(["9", "17"], False), (1740, ["line17 geoportal", "heights line_heights"]))
        out = io.StringIO()
        self.assertEqual(rebuild.expect(["9", "17"], False, 3600.0, out=out), 3600.0)
        self.assertIn("rebuild: expected 60 min, a full run of 9 17 by the step cache's last runs; 2 steps without a "
                      "record (line17 geoportal, heights line_heights), so at least the history's 60 min", out.getvalue())
        self.assertEqual(rebuild.expect(["9", "17"], False, 600.0, out=out), 1740.0)  # (more than the history's)
        rebuild.CACHE.none = {("line9", "build_line.py")}
        self.assertEqual(rebuild.expect(["9"], False, None, out=out), 120 + 240 + 300 + 60)  # (no history: what is known)

    def test_without_raw_the_historys_time(self):
        out = io.StringIO()
        with mock.patch.object(rebuild, "steps", mock.Mock(side_effect=FileNotFoundError("raw/dtm"))):
            self.assertEqual(rebuild.expect(["9"], False, 3000.0, out=out), 3000.0)
        self.assertIn("no expected time from the step cache (raw/dtm); the history's: 50 min", out.getvalue())



class ClaimTest(unittest.TestCase):
    """The memory a rebuild declares to the heavy queue is what its stages held (#735)."""
    LINES = ["9", "17", "22", "23", "37"]
    KIND = "rebuild.py --parallel"
    # (GB, the step cache's peaks of the run of 2026-12-23: 26 declared, 34.23 held)
    PEAKS = {("line9", "ground_mesh.py"): 6.6, ("line17", "ground_mesh.py"): 12.3, ("line22", "ground_mesh.py"): 11.9,
             ("line23", "ground_mesh.py"): 12.5, ("line37", "ground_mesh.py"): 5.4, ("city", "edge_structures.py"): 3.0,
             ("line17", "street_profile.py"): 23.0, ("city", "street_profile.py"): 28.8}

    def setUp(self):
        peaks = self.peaks = dict(self.PEAKS)

        class Peaks(Records):
            def records(self, name):  # (newest first: the last run's step was the smaller one)
                return [{"peak_gb": peaks[name] / 2}, {"peak_gb": peaks[name]}] if name in peaks else []
        for p in (mock.patch.object(rebuild, "CACHE", Peaks()),
                  mock.patch.object(rebuild, "ground_steps", lambda n: [["ground_mesh.py"], ["build_id.py"]]),
                  mock.patch.object(rebuild, "CITY_AFTER", [(["edge_structures.py"], "", ""), (["street_profile.py", "--city"], "", "")])):
            p.start()
            self.addCleanup(p.stop)

    def run(self, *a, **kw):  # (ground_mesh's constant without its imports: numpy and shapely)
        with mock.patch.dict(sys.modules, {"ground_mesh": mock.Mock(PEAK_GB=21)}):
            return super().run(*a, **kw)

    def rec(self, gb, wall=7200, **kw):
        return {"kind": self.KIND, "gb": gb, "wall": wall, "rc": 0, **kw}

    def claim(self, lines, records, secs=8580, wide=2):
        return rebuild.claim_gb(lines, True, rebuild.stages_gb(lines), rebuild.held_gb(secs, records), wide)

    def test_a_full_run_claims_what_full_runs_held_not_the_grounds_that_fit_now(self):
        records = [self.rec(29.6), self.rec(34.2), self.rec(3.7, wall=660), self.rec(40.0, rc=1), self.rec(50.0, kind="ground_place.py --all")]
        self.assertAlmostEqual(rebuild.stages_gb(self.LINES), 6.6 + 12.3 + 11.9 + 12.5 + 5.4 + 3.0)
        self.assertEqual(self.claim(self.LINES, records), 34.2)  # (26 before: 13 GB for each of the 2 that fit beside a job)
        self.assertEqual(self.claim(self.LINES, records, wide=5), 34.2)  # (whatever is free as it is queued)

    def test_the_queue_gets_the_claim_whatever_the_options(self):
        """#735's review: the history had whole runs of `--parallel` alone, so `--from X` or a plain run claimed the
        steps' peaks added up, 51.7 GB. Here from the command line to what HeavyJob is given."""
        records = [self.rec(34.2), self.rec(1.0, kind=None), self.rec(27.1, kind="rebuild.py --from")]
        with mock.patch.object(rebuild, "ALL_LINES", tuple(self.LINES)), \
                mock.patch.object(rebuild, "expect", lambda lines, par, median: 8580), \
                mock.patch.object(rebuild, "names", lambda: {"ground_mesh"}):
            for argv in (["--parallel"], [], ["--from", "ground_mesh"], ["--force", "--parallel"], self.LINES):
                got = rebuild.turn(argv, records)
                self.assertEqual((got["share"]["gb"], got["expect"]), (34.2, 8580), argv)
                self.assertGreaterEqual(got["share"]["cores"], 1)
            self.assertEqual(rebuild.turn(["9"], records)["share"]["gb"], 28.8)

    def test_without_a_whole_run_it_claims_its_steps_peaks_and_without_those_the_old_reckoning(self):
        self.assertEqual(self.claim(self.LINES, [self.rec(3.7, wall=660)]), 51.7)
        self.assertEqual(self.claim(["9"], [self.rec(34.2)]), 28.8)  # (line 9 alone: the city's street surface is the largest)
        self.assertEqual(self.claim(["17"], [self.rec(34.2)]), 34.2)  # (its street surface beside the city mesh: 40.3 added up)
        self.peaks.clear()
        self.assertIsNone(rebuild.stages_gb(self.LINES))
        self.assertEqual(self.claim(self.LINES, []), 26.0)


class Timeline(unittest.TestCase):
    def test_each_step_goes_into_the_timeline_with_its_seconds_cpu_and_peak(self):
        """#1041: a step run and a step skipped, a line each in reports/rebuild/timeline.jsonl."""
        buf = io.StringIO()
        with mock.patch.object(rebuild, "TIMELINE", buf):
            rebuild.timeline("line17", ["ground_mesh.py", "--line", "17"], 100.0, {"cpu": 812.5, "peak_gb": 7.31}, 0)
            rebuild.timeline("city", ["track_graph.py"], 50.0, None, "skip")
        rows = [json.loads(x) for x in buf.getvalue().splitlines()]
        self.assertEqual([(r["where"], r["step"], r["args"], r["cpu"], r["peak_gb"], r["exit"]) for r in rows],
                         [("line17", "ground_mesh", ["--line", "17"], 812.5, 7.31, 0), ("city", "track_graph", [], None, None, "skip")])
        self.assertEqual(rows[0]["start"], 100.0)
        buf = io.StringIO()
        with mock.patch.object(rebuild, "TIMELINE", buf):   # (#1157: a line as a step starts, for what runs now)
            rebuild.timeline("city", ["dtm.py", "--city"], 70.0, None, "start")
        self.assertEqual(json.loads(buf.getvalue()), {"where": "city", "step": "dtm", "args": ["--city"], "start": 70.0, "exit": "start"})
        with mock.patch.object(rebuild, "TIMELINE", None):   # (no file: nothing written, nothing raised)
            rebuild.timeline("city", ["track_graph.py"], 50.0, None, "skip")

    def test_a_steps_summary_line_shows_its_peak(self):
        line = rebuild.summary([("ground_mesh.py", 300, 0, "inputs changed", "k", {"cpu": 900, "peak_gb": 7.3}, True)])
        self.assertIn("7.3 GB", line)
        self.assertIn("cpu   900 s", line)


if __name__ == "__main__":
    unittest.main()
