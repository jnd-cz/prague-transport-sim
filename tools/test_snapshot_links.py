# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cache's links: a file out of links is copied alone, another volume copies from there on, relink swaps a
checkout's copies for links (#1101): python -I tools/test_snapshot_links.py"""
import contextlib
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import snapshot  # noqa: E402

SID = "2026-01-01a"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Links(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.cache = snapshot.Cache(str(self.tmp / "cache"))
        p = patch.object(snapshot, "ROOT", str(self.tmp))
        p.start()
        self.addCleanup(p.stop)

    def cached(self, data, kind="sources"):
        h = sha(data)
        p = Path(self.cache.path(kind, h))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return h

    def quiet(self, f, *a, **k):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            r = f(*a, **k)
        return r, out.getvalue()

    def refusing(self, full, code):
        """os.link refusing to link the cached file `full` with errno code."""
        real = os.link

        def link(src, dst):
            if os.path.samefile(src, full):
                raise OSError(code, os.strerror(code))
            return real(src, dst)
        return patch.object(snapshot.os, "link", side_effect=link)

    def test_a_file_out_of_links_is_copied_alone(self):
        a, b = self.cached(b"cell"), self.cached(b"terrain")
        pa, pb = self.tmp / "co" / "raw" / "a.json", self.tmp / "co" / "raw" / "b.tif"
        with self.refusing(self.cache.path("sources", a), errno.EMLINK):
            _, out = self.quiet(self.cache.place, "sources", a, str(pa))
            self.quiet(self.cache.place, "sources", b, str(pb))
        self.assertEqual(pa.read_bytes(), b"cell")
        self.assertFalse(os.path.samefile(pa, self.cache.path("sources", a)))
        self.assertTrue(os.path.samefile(pb, self.cache.path("sources", b)))  # (the next file links again)
        self.assertFalse(self.cache.copies)
        self.assertEqual(self.cache.full, 1)
        self.assertIn("all the links the disk allows", out)
        self.assertEqual(list(pa.parent.glob("*.part")), [])

    def test_another_volume_copies_from_there_on(self):
        a, b = self.cached(b"cell"), self.cached(b"terrain")
        pa, pb = self.tmp / "co" / "a", self.tmp / "co" / "b"
        with self.refusing(self.cache.path("sources", a), errno.EXDEV):
            self.quiet(self.cache.place, "sources", a, str(pa))
            self.quiet(self.cache.place, "sources", b, str(pb))
        self.assertTrue(self.cache.copies)
        self.assertFalse(os.path.samefile(pb, self.cache.path("sources", b)))
        self.assertEqual(pb.read_bytes(), b"terrain")

    def test_the_windows_codes(self):
        self.assertTrue(snapshot.link_limit(OSError(errno.EMLINK, "Too many links")))
        self.assertFalse(snapshot.link_limit(OSError(errno.EXDEV, "Cross-device link")))
        if os.name == "nt":
            self.assertTrue(snapshot.link_limit(OSError(None, "too many links", None, 1142)))
            self.assertFalse(snapshot.link_limit(OSError(None, "not the same device", None, 17)))

    def test_a_copy_of_a_file_out_of_links_is_held(self):
        h = self.cached(b"cell")
        c = self.cache.path("sources", h)
        os.link(c, self.tmp / "other-checkout-link")  # (two links)
        p = self.tmp / "co" / "a.json"
        p.parent.mkdir()
        p.write_bytes(b"cell")
        self.assertFalse(self.cache.holds("sources", h, str(p)))  # (links left: fetch links it)
        with patch.object(snapshot, "NTFS_LINKS", 2):
            self.assertTrue(self.cache.holds("sources", h, str(p)))
            p.write_bytes(b"cel!")
            self.assertFalse(self.cache.holds("sources", h, str(p)))

    def checkout(self, name, files, unzip=None):
        """A checkout with snapshot SID listing files {path: bytes} (written as copies)."""
        root = self.tmp / name
        (root / "snapshots").mkdir(parents=True)
        (root / "snapshots" / "CURRENT").write_text(SID + "\n", encoding="utf-8")
        groups = [{"name": "any", "files": []}]
        for path, data in files.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(data)
            groups[0]["files"].append({"path": path, "size": len(data), "sha256": sha(data)})
        if unzip:  # (zip path, {member: bytes}): the members unzipped in the cache and copied beside the zip
            z, members = unzip
            zh = sha(b"zip")
            d = Path(self.cache.path("unzipped", zh))
            d.mkdir(parents=True)
            (root / z).parent.mkdir(parents=True, exist_ok=True)
            (root / z[:-4]).mkdir()
            for n, data in members.items():
                (d / n).write_bytes(data)
                (root / z[:-4] / n).write_bytes(data)
            groups.append({"name": "dtm", "unzip": True, "files": [{"path": z, "size": 3, "sha256": zh}]})
        (root / "snapshots" / f"{SID}.json").write_text(json.dumps({"id": SID, "groups": groups}), encoding="utf-8")
        return root

    def test_relink_swaps_copies_for_links(self):
        cell, terrain = self.cached(b"cell"), self.cached(b"terrain")
        root = self.checkout("wt", {"raw/a.json": b"cell", "raw/b.tif": b"terrain", "raw/new.json": b"not cached"},
                             ("raw/dtm/DTM.zip", {"dtm.tif": b"raster"}))
        (root / "raw" / "b.tif").write_bytes(b"terrail")  # (changed in the checkout: stays)
        freed, out = self.quiet(snapshot.relink, self.cache, [str(root)])
        self.assertTrue(os.path.samefile(root / "raw" / "a.json", self.cache.path("sources", cell)))
        self.assertFalse(os.path.samefile(root / "raw" / "b.tif", self.cache.path("sources", terrain)))
        self.assertEqual((root / "raw" / "b.tif").read_bytes(), b"terrail")
        self.assertEqual((root / "raw" / "new.json").read_bytes(), b"not cached")
        self.assertTrue(os.path.samefile(root / "raw" / "dtm" / "DTM" / "dtm.tif",
                                         Path(self.cache.path("unzipped", sha(b"zip"))) / "dtm.tif"))
        self.assertEqual(freed, len(b"cell") + len(b"raster"))
        self.assertIn("wt: 2 copies linked", out)
        self.assertEqual(list(root.rglob("*.part")), [])
        again, _ = self.quiet(snapshot.relink, self.cache, [str(root)])
        self.assertEqual(again, 0)

    def test_relink_leaves_a_busy_checkout_and_a_dry_run_alone(self):
        h = self.cached(b"cell")
        busy = self.checkout("busy", {"raw/a.json": b"cell"})
        dry = self.checkout("dry", {"raw/a.json": b"cell"})
        _, out = self.quiet(snapshot.relink, self.cache, [str(busy)], busy=[str(busy)])
        self.assertIn("a heavy job runs there", out)
        freed, out = self.quiet(snapshot.relink, self.cache, [str(dry)], dry=True)
        self.assertEqual(freed, 4)
        self.assertIn("would be linked", out)
        for root in (busy, dry):
            self.assertFalse(os.path.samefile(root / "raw" / "a.json", self.cache.path("sources", h)))

    def test_relink_leaves_a_copy_of_a_file_out_of_links(self):
        self.cached(b"cell")
        root = self.checkout("wt", {"raw/a.json": b"cell"})
        with patch.object(snapshot, "NTFS_LINKS", 1):
            freed, out = self.quiet(snapshot.relink, self.cache, [str(root)], dry=True)
        self.assertEqual(freed, 0)
        self.assertIn("wt: 0 copies would be linked", out)

    def test_relink_leaves_a_file_in_use(self):
        h = self.cached(b"cell")
        root = self.checkout("wt", {"raw/a.json": b"cell"})
        with patch.object(snapshot.os, "replace", side_effect=PermissionError(errno.EACCES, "in use")):
            freed, out = self.quiet(snapshot.relink, self.cache, [str(root)])
        self.assertEqual(freed, 0)
        self.assertIn("1 left as they are", out)
        self.assertFalse(os.path.samefile(root / "raw" / "a.json", self.cache.path("sources", h)))
        self.assertEqual(list(root.rglob("*.part")), [])


if __name__ == "__main__":
    unittest.main()
