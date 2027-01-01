# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/three_files.py (#1682): python -I tools/test_three_files.py

lib/ is as its record says and every page's importmap with it; each file changed, missing, left over or of another version
is named, and so is a page with another map; two builds that differ in an export, a parameter or a text are not the same.
Without a browser: `--fetch` asks jsDelivr and is run by hand."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_dist  # noqa: E402
import three_files as tf  # noqa: E402


class ThreeFiles(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.where = tf.folder()
        shutil.copytree(os.path.join(tf.ROOT, "lib"), os.path.join(self.root, "lib"))
        for page in tf.PAGES:
            os.makedirs(os.path.dirname(os.path.join(self.root, page)), exist_ok=True)
            shutil.copy(os.path.join(tf.ROOT, page), os.path.join(self.root, page))

    def change(self, path, how):
        path = os.path.join(self.root, path)
        with open(path, "rb") as fh:
            data = fh.read()
        with open(path, "wb") as fh:
            fh.write(how(data))

    def test_as_it_is(self):
        self.assertEqual(tf.problems(), [])
        self.assertEqual(tf.problems(self.root), [])

    def test_a_changed_file_is_named(self):
        self.change(f"{self.where}/{tf.FILES[1]}", lambda b: b + b"\n")
        bad = tf.problems(self.root)
        self.assertIn(f"{self.where}/{tf.FILES[1]} is not the file its record names", bad)
        self.assertEqual([b.split(":")[0] for b in bad[1:]], list(tf.HASHED))  # (and its hash in the maps)

    def test_a_file_left_over_and_another_map(self):
        open(os.path.join(self.root, self.where, "old.js"), "w").close()
        self.change("tools/rtr/index.html", lambda b: b.replace(b"../../lib/", b"../lib/"))
        bad = tf.problems(self.root)
        self.assertEqual(len(bad), 2, bad)
        self.assertIn("old.js", bad[0])
        self.assertTrue(bad[1].startswith("tools/rtr/index.html:"))

    def test_one_version(self):
        shutil.copytree(os.path.join(self.root, self.where), os.path.join(self.root, "lib", "three-0.1.0"))
        with self.assertRaises(SystemExit):
            tf.problems(self.root)
        shutil.rmtree(os.path.join(self.root, self.where))
        self.assertIn("lib/three-0.1.0/files.json is of version " + self.where.rsplit("-", 1)[-1], tf.problems(self.root))

    def test_two_builds(self):
        a = {"Vector3": ["Vector3", 3, [], ["add", "clone"]], "ShaderChunk": json.dumps({"fog": "x"})}
        self.assertEqual(tf.same(a, json.loads(json.dumps(a))), [])
        self.assertEqual(tf.same(a, {**a, "ShaderChunk": json.dumps({"fog": "y"})}), ["ShaderChunk"])
        self.assertEqual(tf.same(a, {"Vector3": ["t", 3, [], ["add", "clone"]]}), ["ShaderChunk", "Vector3"])

    def test_the_site_has_them(self):
        want = {f"{self.where}/{f}" for f in (*tf.FILES, "LICENSE")}
        self.assertLessEqual(want, set(make_dist.files()))
        self.assertLessEqual(want, set(make_dist.viewer_files()))


if __name__ == "__main__":
    unittest.main()
