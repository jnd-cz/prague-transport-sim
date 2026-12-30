# SPDX-License-Identifier: AGPL-3.0-or-later
"""A data release built from a tagged checkout and fetched without a login (#721): python -I tools/test_data_release.py

tools/data_release.py builds the release of a fake checkout's data (a git repository with its manifest at a tag), a
local HTTP server serves the folder as GitHub would serve the release's files, and `snapshot.py data-fetch --release`
(snapshot.Release) takes a fresh checkout's data/ from it: no store, no ssh, no login."""
import contextlib
import dataclasses
import functools
import hashlib
import http.server
import io
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_release  # noqa: E402
import serve  # noqa: E402
import snapshot  # noqa: E402
import sources  # noqa: E402

TAG = "alpha-99"


def prov(*sids):
    """A built file's provenance block naming these sources (as sources.stamp writes it, dated without raw/)."""
    return {"lists": {}, "sources": {s: {"title": sources.SOURCES[s].title, "date": "state 2026-11-30",
                                         "attribution": sources.SOURCES[s].attribution} for s in sids}}


def git(root, *a):
    subprocess.run(["git", *a], cwd=root, check=True, capture_output=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Download(unittest.TestCase):
    def test_certificate_failure_stops_immediately(self):
        release = snapshot.Release("https://example.invalid/", TAG)
        cert = ssl.SSLCertVerificationError(1, "unable to get issuer certificate")
        for error in (cert, urllib.error.URLError(cert)):
            with self.subTest(error=error), mock.patch("urllib.request.urlopen", side_effect=error) as get, \
                    mock.patch("time.sleep") as wait, self.assertRaises(SystemExit) as exc:
                release.get("release.json")
            get.assert_called_once()
            wait.assert_not_called()
            self.assertIn("unable to get issuer certificate", str(exc.exception))
            self.assertIn("trusted CA certificates", str(exc.exception))

    def test_a_dropped_connection_is_still_retried(self):
        release = snapshot.Release("https://example.invalid/", TAG)
        replies = [urllib.error.URLError(ConnectionResetError()), io.BytesIO(b"ok")]
        with mock.patch("urllib.request.urlopen", side_effect=replies) as get, mock.patch("time.sleep") as wait, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(release.get("release.json"), b"ok")
        self.assertEqual(get.call_count, 2)
        wait.assert_called_once_with(snapshot.PAUSE)


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.src = self.checkout("src", {
            "city.graph.json": json.dumps({"edges": [1, 2], "provenance": prov("dtm-di")}),
            "city.roads.json": json.dumps({"roads": [], "provenance": prov("osm", "zps")}),
            "tiles/0_0.ground.bin": b"\x00\x01" * 3000,
            "tram.gtfs.zip": b"PK zip",
        })
        self.out = self.tmp / "release"
        self.quiet = contextlib.redirect_stdout(io.StringIO())

    def checkout(self, name, files):
        """A git repository with data/ and its manifest committed and tagged TAG."""
        root = self.tmp / name
        (root / "data").mkdir(parents=True)
        man = {"snapshot": "2026-12-14a", "built_at_commit": "d22ab5b6", "published": "2026-12-14 07:25", "note": "a test",
               "files": {}}
        for n, body in files.items():
            p = root / "data" / n
            p.parent.mkdir(parents=True, exist_ok=True)
            b = body.encode("utf-8") if isinstance(body, str) else body
            p.write_bytes(b)
            man["files"][n] = {"size": len(b), "sha256": hashlib.sha256(b).hexdigest()}
        (root / "data" / "MANIFEST.json").write_text(json.dumps(man, indent=1), encoding="utf-8", newline="\n")
        (root / "CHANGELOG.en.md").write_text(f"# What's new\n\n<!-- help -->\n## {TAG} (2026-12-15)\n\n- the whole network\n",
                                             encoding="utf-8")
        git(root, "init", "-q")
        git(root, "add", "-f", "data/MANIFEST.json", "CHANGELOG.en.md")
        git(root, "-c", "user.email=t@example", "-c", "user.name=t", "commit", "-q", "-m", "data")
        git(root, "tag", TAG)
        return root

    def build(self, part=data_release.PART):
        with self.quiet:
            return data_release.build(str(self.src), TAG, str(self.out), part)

    def serve(self):
        """The release's folder over HTTP on a free port: its base URL."""
        srv = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.out)))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/"

    def fetch_into(self, root, base, cache=None):
        """data-fetch --release in checkout `root`, from base."""
        out = io.StringIO()
        with mock.patch.object(snapshot, "ROOT", str(root)), \
                mock.patch.object(snapshot, "DATA_MANIFEST", str(root / "data" / "MANIFEST.json")), \
                contextlib.redirect_stdout(out):
            rel = snapshot.Release(base, TAG)
            snapshot.data_fetch(rel, cache)
            rel.notice(str(root / "data"))
        return out.getvalue()

    def test_built_fetched_without_a_login(self):
        index = self.build()
        names = sorted(os.listdir(self.out))
        self.assertEqual(names, ["LICENCES.md", "MANIFEST.json", f"data-{TAG}.zip", "release.json"])
        self.assertEqual((self.out / "MANIFEST.json").read_bytes(), (self.src / "data" / "MANIFEST.json").read_bytes())
        self.assertEqual(index["manifest"], hashlib.sha256((self.out / "MANIFEST.json").read_bytes()).hexdigest())
        self.assertEqual(set(index["archives"][0]["files"]), {"city.graph.json", "city.roads.json", "tiles/0_0.ground.bin",
                                                               "tram.gtfs.zip"})
        with zipfile.ZipFile(self.out / f"data-{TAG}.zip") as z:   # (unpacked into a clone, it is its data/)
            self.assertEqual(sorted(z.namelist()), ["data/LICENCES.md", "data/city.graph.json", "data/city.roads.json",
                                                    "data/tiles/0_0.ground.bin", "data/tram.gtfs.zip"])
        text = (self.out / "LICENCES.md").read_text(encoding="utf-8")
        self.assertIn("Open Database License (ODbL) 1.0", text)
        self.assertIn("| Prague DTM, DI set 7 tram track axes | Tracks (DTM Praha): datový podklad © IPR Praha (CC BY 4.0)", text)

        # a clone at the tag: its manifest, no data, no store
        clone = self.checkout("clone", {})
        (clone / "data" / "MANIFEST.json").write_bytes((self.src / "data" / "MANIFEST.json").read_bytes())
        base = self.serve()
        out = self.fetch_into(clone, base)
        self.assertIn("4 files, 4 to fetch", out)
        for n in index["archives"][0]["files"]:
            self.assertEqual((clone / "data" / n).read_bytes(), (self.src / "data" / n).read_bytes(), n)
        self.assertEqual((clone / "data" / "LICENCES.md").read_text(encoding="utf-8"), text)
        with mock.patch.object(snapshot, "ROOT", str(clone)):
            self.assertEqual(snapshot.data_diff(str(clone)), [])   # (LICENCES.md is no built file: status is clean)
        self.assertIn("4 files, 0 to fetch", self.fetch_into(clone, base))

    def test_through_the_cache_and_in_parts(self):
        index = self.build(part=6500)   # (the two small files, then the tile's 6000 bytes and the timetable)
        self.assertEqual([a["name"] for a in index["archives"]], [f"data-{TAG}-1.zip", f"data-{TAG}-2.zip"])
        base = self.serve()
        cache = snapshot.Cache(str(self.tmp / "cache"))
        for name in ("one", "two"):
            clone = self.checkout(name, {})
            (clone / "data" / "MANIFEST.json").write_bytes((self.src / "data" / "MANIFEST.json").read_bytes())
            out = self.fetch_into(clone, base, cache)
            self.assertEqual((clone / "data" / "tiles" / "0_0.ground.bin").read_bytes(), b"\x00\x01" * 3000)
        self.assertNotIn("downloading", out)   # (the second checkout takes every file from the machine's cache)
        self.assertIn("4 files from the cache", out)

    def test_another_build_is_not_taken(self):
        self.build()
        clone = self.checkout("clone", {"city.graph.json": "{}"})   # (another manifest: main's, not the tag's)
        (clone / "data" / "city.graph.json").unlink()
        with self.assertRaises(SystemExit) as e:
            self.fetch_into(clone, self.serve())
        self.assertIn("lacks 1 of the files data/MANIFEST.json names", str(e.exception))
        self.assertIn(f"git checkout {TAG}", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            self.fetch_into(clone, self.serve() + "nothing/")
        self.assertIn("not there (404)", str(e.exception))

    def test_a_damaged_archive_is_not_taken(self):
        self.build()
        z = self.out / f"data-{TAG}.zip"
        b = bytearray(z.read_bytes())
        b[len(b) // 2] ^= 0xFF   # (a byte inside a file's data)
        z.write_bytes(bytes(b))
        clone = self.checkout("clone", {})
        (clone / "data" / "MANIFEST.json").write_bytes((self.src / "data" / "MANIFEST.json").read_bytes())
        with self.assertRaises(SystemExit) as e:
            self.fetch_into(clone, self.serve())
        self.assertIn("did not arrive intact", str(e.exception))
        self.assertFalse((clone / "data" / "city.graph.json").exists())

    def test_the_same_data_the_same_zip(self):
        self.build()
        first = (self.out / f"data-{TAG}.zip").read_bytes()
        os.utime(self.src / "data" / "city.roads.json", (1e9, 1e9))
        self.build()
        self.assertEqual((self.out / f"data-{TAG}.zip").read_bytes(), first)

    def test_refusals(self):
        # data that differs from its manifest
        (self.src / "data" / "tram.gtfs.zip").write_bytes(b"other")
        with self.assertRaises(SystemExit) as e:
            self.build()
        self.assertIn("data/ differs from its manifest", str(e.exception))
        (self.src / "data" / "tram.gtfs.zip").write_bytes(b"PK zip")
        # a manifest that is not the tag's
        man = json.loads((self.src / "data" / "MANIFEST.json").read_text(encoding="utf-8"))
        (self.src / "data" / "MANIFEST.json").write_text(json.dumps({**man, "note": "rebuilt"}), encoding="utf-8")
        with self.assertRaises(SystemExit) as e:
            self.build()
        self.assertIn(f"is not {TAG}'s", str(e.exception))

    def test_a_source_that_waits_for_its_answer_holds_the_release(self):
        self.src = self.checkout("scheme", {"city.scheme.json": json.dumps({"edges": {}, "provenance": prov("ipr-scheme")})})
        waiting = dataclasses.replace(sources.LICENCES["unstated"], built=None)   # (as it was before the answer, #721)
        with mock.patch.dict(sources.LICENCES, {"unstated": waiting}), self.assertRaises(SystemExit) as e:
            self.build()
        self.assertIn("ipr-scheme (no licence stated: waits for the maintainer's answer (#721); named by 1 files)",
                      str(e.exception))
        self.assertFalse(self.out.exists())
        self.assertEqual(len(self.build()["archives"]), 1)   # (answered: it goes out)

    def test_changelog_section_in_the_notes(self):
        index = self.build()
        notes = data_release.notes(str(self.src), TAG, index)
        self.assertIn(f"data-fetch --release {TAG}", notes)
        self.assertIn(f"## {TAG} (2026-12-15)\n\n- the whole network", notes)
        self.assertEqual(data_release.section("## a (1)\nx\n## b (2)\ny\n<!-- /help -->\n", "b"), "## b (2)\ny")

    def test_upload_creates_the_release_once_and_checks_it_back(self):
        self.build()
        calls, have = [], {}

        def gh(cmd, **kw):
            calls.append(cmd[1:3])
            r = mock.Mock(returncode=0, stdout="", stderr="")
            if cmd[1:3] == ["release", "view"] and "assets" not in cmd:
                r.returncode = 0 if have else 1
            elif cmd[1:3] == ["release", "create"]:
                have["made"] = True
            elif cmd[1:3] == ["release", "upload"]:
                have.update({os.path.basename(p): os.path.getsize(p) for p in cmd[4:] if os.path.isfile(p)})
            elif cmd[1:3] == ["release", "view"]:
                r.stdout = json.dumps({"assets": [{"name": n, "size": s} for n, s in have.items() if n != "made"]})
            return r
        with self.quiet:
            data_release.upload(str(self.src), TAG, str(self.out), run=gh)
        self.assertEqual(calls, [["release", "view"], ["release", "create"], ["release", "upload"], ["release", "view"]])
        calls.clear()
        with self.quiet:
            data_release.upload(str(self.src), TAG, str(self.out), run=gh)   # (again: the release is there, files replaced)
        self.assertEqual(calls, [["release", "view"], ["release", "upload"], ["release", "view"]])
        have.pop("LICENCES.md")
        with mock.patch.dict(have, {}), self.quiet, self.assertRaises(SystemExit):
            def lose(cmd, **kw):   # (an upload that lost a file: said, not passed)
                r = gh(cmd, **kw)
                have.pop("LICENCES.md", None)
                return r
            data_release.upload(str(self.src), TAG, str(self.out), run=lose)


if __name__ == "__main__":
    unittest.main()
