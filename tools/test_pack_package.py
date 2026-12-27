# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pack tool without a browser (#726; tools/pack_package.py, tools/package_templates.py): python -I tools/test_pack_package.py

What goes into an archive: every file of a folder, or those its package.json lists, each with its size and hash and what its
entry says besides; a bundle's packages apart; what a system leaves and links left out; the caps before anything is read;
the same bytes for the same folder, the folder untouched. The published templates (assets/templates/) are what their tool
makes, small, and name no size or hash an author would have to write; docs/vehicles.md's example is the sound template's
package.json. What the game says of them is tools/test_pack_package_game.py's.
"""
import hashlib
import io
import json
import os
import re
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_package as P  # noqa: E402
import package_templates as T  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FLEET = {"schema": 1, "kind": "fleet", "id": "sample.fleet", "version": "1.2.3"}


def write(folder, files):
    for path, data in files.items():
        p = Path(folder, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return Path(folder)


def unzip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {n: z.read(n) for n in z.namelist()}


class Packing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def pack(self, files):
        packed, left = P.packages(write(self.tmp / "mine", files))
        return unzip(P.archive(packed)), left

    def test_every_file_with_its_size_and_hash(self):
        got, left = self.pack({"package.json": FLEET, "a.txt": b"one", "deep/b.txt": b"", "Thumbs.db": b"x", ".DS_Store": b"x", ".git/config": b"x"})
        m = json.loads(got["package.json"])
        self.assertEqual(m["files"], [{"path": p, "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest()} for p, d in (("a.txt", b"one"), ("deep/b.txt", b""))])
        self.assertEqual({k: v for k, v in m.items() if k != "files"}, FLEET)
        self.assertEqual(sorted(got), ["a.txt", "deep/b.txt", "package.json"])
        self.assertEqual(sorted(left), [".DS_Store", ".git/", "Thumbs.db"])

    def test_those_listed_keep_what_their_entry_says(self):
        listed = [{"path": "b.ogg", "bytes": 1, "sha256": "old", "fallback": "b.mp3", "master": "b.wav"}, {"path": "b.mp3"}]
        got, left = self.pack({"package.json": {**FLEET, "files": listed}, "b.ogg": b"ogg", "b.mp3": b"mp3", "b.wav": b"wav"})
        files = json.loads(got["package.json"])["files"]
        self.assertEqual(files[0], {"path": "b.ogg", "bytes": 3, "sha256": hashlib.sha256(b"ogg").hexdigest(), "fallback": "b.mp3", "master": "b.wav"})
        self.assertEqual([f["path"] for f in files], ["b.ogg", "b.mp3"])
        self.assertNotIn("b.wav", got)
        self.assertEqual(left, ["b.wav"])

    def test_a_bundle(self):
        got, left = self.pack({"one/package.json": FLEET, "one/a.txt": b"1", "two/package.json": FLEET, "two/in/b.txt": b"2", "read.txt": b"by the way"})
        self.assertEqual([[f["path"] for f in json.loads(got[f"{k}/package.json"])["files"]] for k in ("one", "two")], [["a.txt"], ["in/b.txt"]])
        self.assertEqual(left, ["read.txt"])
        inner, _ = self.pack({"package.json": FLEET, "c.txt": b"3"})  # (now a package round the two: each keeps its own)
        self.assertEqual([f["path"] for f in json.loads(inner["package.json"])["files"]], ["c.txt", "read.txt"])
        self.assertEqual(inner["one/a.txt"], b"1")

    def test_the_same_bytes_and_the_folder_as_it_was(self):
        files = {"package.json": FLEET, "a.txt": b"one" * 100}
        folder = write(self.tmp / "mine", files)
        first = P.archive(P.packages(folder)[0])
        os.utime(folder / "a.txt", (1, 1))
        self.assertEqual(P.archive(P.packages(folder)[0]), first)
        self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, {k: v if isinstance(v, bytes) else json.dumps(v).encode() for k, v in files.items()})

    def test_nothing_to_pack(self):
        for name, files, why in (("empty", {"a.txt": b"1"}, "no package.json"), ("text", {"package.json": b"{"}, "not JSON"), ("list", {"package.json": []}, "not an object"),
                                 ("gone", {"package.json": {**FLEET, "files": [{"path": "a.txt"}]}}, "a.txt, which the folder does not have"),
                                 ("names", {"package.json": {**FLEET, "files": ["a.txt"]}, "a.txt": b"1"}, "`files` is no list"),
                                 ("out", {"package.json": {**FLEET, "files": [{"path": "../empty/a.txt"}]}}, "../empty/a.txt, which the folder does not have")):
            with self.assertRaisesRegex(P.NoPackage, re.escape(why), msg=name):
                P.packages(write(self.tmp / name, files))

    def test_a_link_is_not_followed(self):
        write(self.tmp, {"secret.txt": b"secret", "far/b.txt": b"far"})
        folder = write(self.tmp / "mine", {"package.json": FLEET, "a.txt": b"1"})
        try:
            (folder / "link.txt").symlink_to(self.tmp / "secret.txt")
            (folder / "dir").symlink_to(self.tmp / "far", target_is_directory=True)
        except OSError as e:
            self.skipTest(f"no links here: {e}")
        packed, left = P.packages(folder)
        self.assertEqual((sorted(packed[0][2]), sorted(left)), (["a.txt"], ["dir/", "link.txt"]))

    def test_the_caps_before_anything_is_read(self):
        folder = write(self.tmp / "mine", {"package.json": FLEET, "a.txt": b"1" * 50, "b.txt": b""})
        for caps in ({"entries": 2, "archive": 10**6}, {"entries": 9, "archive": 60}):
            with self.assertRaises(P.NoPackage):
                P.tree(folder, {"caps": caps})

    def test_beside_another_package_for_the_check_alone(self):
        other = self.tmp / "other.zip"
        other.write_bytes(P.archive([("", FLEET, {"o.txt": b"o"})]))
        mine = P.archive([("", FLEET, {"a.txt": b"1"})])
        self.assertEqual(sorted(unzip(P.with_others(mine, [other]))), ["a.txt", "package.json", "with-0/o.txt", "with-0/package.json"])
        self.assertIs(P.with_others(mine, []), mine)
        with self.assertRaises(P.NoPackage):
            P.with_others(mine, [self.tmp / "none.zip"])
        bomb = bytearray(other.read_bytes())
        at = bomb.rindex(b"PK\x01\x02")
        struct.pack_into("<I", bomb, at + 24, 2**30)  # (its directory: that much, unpacked)
        other.write_bytes(bomb)
        with self.assertRaisesRegex(P.NoPackage, "more than an archive may"):
            P.with_others(mine, [other])


class Templates(unittest.TestCase):
    def test_the_published_ones_are_what_the_tool_makes(self):
        made = T.archives()
        self.assertEqual(sorted(made), sorted(P.RULES["kinds"]))
        self.assertEqual(sorted(p.name for p in T.OUT.iterdir()), sorted(f"{k}.zip" for k in made))
        for kind, data in made.items():
            self.assertTrue((T.OUT / f"{kind}.zip").read_bytes() == data, f"{kind}.zip is old: python -I tools/package_templates.py")
            self.assertLess(len(data), 150_000, kind)

    def test_the_trams_faces_look_out(self):
        glb = T.tram()
        n = struct.unpack_from("<I", glb, 12)[0]
        doc, data = json.loads(glb[20:20 + n]), glb[28 + n:]

        def read(k):
            a = doc["accessors"][k]
            fmt = {"VEC3": "<3f", "SCALAR": "<H"}[a["type"]]
            return [struct.unpack_from(fmt, data, doc["bufferViews"][a["bufferView"]]["byteOffset"] + i * struct.calcsize(fmt)) for i in range(a["count"])]
        for mesh in doc["meshes"]:
            q = mesh["primitives"][0]
            at, normals, corners = read(q["attributes"]["POSITION"]), read(q["attributes"]["NORMAL"]), [i for (i,) in read(q["indices"])]
            for a, b, c in zip(*[iter(corners)] * 3):
                u, v = [[at[k][m] - at[a][m] for m in range(3)] for k in (b, c)]
                cross = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
                self.assertGreater(sum(x * y for x, y in zip(cross, normals[a])), 0, mesh["name"])  # (three.js draws the front alone)
            for p, m in zip(at, normals):  # (each normal away from its box)
                box = next(b for b in T.TRAM[mesh["name"]][1] if all(b[0][k] - 1e-5 <= p[k] <= b[1][k] + 1e-5 for k in range(3)))
                self.assertGreater(sum((p[k] - (box[0][k] + box[1][k]) / 2) * m[k] for k in range(3)), 0, mesh["name"])

    def test_an_author_writes_no_size_and_no_hash(self):
        for kind in T.KINDS:
            source, packed = json.loads((T.TEXTS / kind / "package.json").read_text(encoding="utf-8")), unzip((T.OUT / f"{kind}.zip").read_bytes())
            self.assertEqual((source["kind"], {k for f in source.get("files", []) for k in f}), (kind, {"path"} if kind == "sounds" else set()))
            m = json.loads(packed.pop("package.json"))
            self.assertEqual({f["path"]: (f["bytes"], f["sha256"]) for f in m["files"]}, {p: (len(d), hashlib.sha256(d).hexdigest()) for p, d in packed.items()})
            self.assertEqual(source["licence"]["spdx"], "CC0-1.0")
            read = packed["README.txt"].decode("utf-8")
            self.assertLess(read.index("ČESKY"), read.index("ENGLISH"))

    def test_the_docs_example_is_the_template(self):
        for doc in ("vehicles.md", "vehicles.cs.md"):
            text = (ROOT / "docs" / doc).read_text(encoding="utf-8")
            blocks = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", text, re.S)]
            for b in blocks:
                self.assertEqual(b, json.loads((T.TEXTS / b["kind"] / "package.json").read_text(encoding="utf-8")), f"{doc}: the example of a {b['kind']} package")
            self.assertTrue(blocks or doc != "vehicles.md")
            for kind in T.KINDS:
                self.assertIn(f"assets/templates/{kind}.zip", text, doc)


if __name__ == "__main__":
    unittest.main()
