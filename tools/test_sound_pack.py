# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/sound_pack.py (#1682): python -I tools/test_sound_pack.py

A folder's clips go into one file a format and come out the same; the packs are the same bytes again the second time; a
master, a text and an MP3 that is its own master stay files. A changed, cut or missing pack, a clip moved, changed or left
out, bytes after the last clip and a place without a pack are each named. The shipped packs are as their manifests say, and
none has a clip beside its pack."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sound_pack as sp  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
FILES = {"a.wav": b"RIFF-a", "a.ogg": b"OggS-first", "a.mp3": b"\xff\xfb-first", "b.wav": b"RIFF-b", "b.ogg": b"OggS-2", "b.mp3": b"\xff\xfb-2", "own.mp3": b"ID3-own", "README.txt": b"text"}


def manifest():
    of = {"a.ogg": {"fallback": "a.mp3", "master": "a.wav"}, "a.mp3": {"master": "a.wav"}, "b.ogg": {"fallback": "b.mp3", "master": "b.wav"}, "b.mp3": {"master": "b.wav"}}
    return {"kind": "sounds", "id": "x", "events": {"bell": ["a.ogg", "b.ogg"]},
            "files": [{"path": p, "bytes": len(d), "sha256": sp.sha(d), **of.get(p, {})} for p, d in FILES.items()]}


class Pack(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        for p, d in FILES.items():
            self.put(p, d)
        m = manifest()
        self.m = sp.write(self.dir, m, {e["path"]: FILES[e["path"]] for e in m["files"] if sp.format_of(e)})

    def put(self, name, data):
        with open(os.path.join(self.dir, name), "wb") as fh:
            fh.write(data)

    def bad(self, m=None):
        return sp.problems(m or self.m, self.dir)

    def test_in_and_out_again(self):
        self.assertEqual(sorted(os.listdir(self.dir)), sorted(["README.txt", "a.wav", "b.wav", "own.mp3", "sounds.json", "sounds.mp3.pack", "sounds.ogg.pack"]))
        self.assertEqual(sp.read(os.path.join(self.dir, "sounds.ogg.pack")), FILES["a.ogg"] + FILES["b.ogg"])
        self.assertEqual(json.loads(sp.read(os.path.join(self.dir, "sounds.json"))), self.m)
        self.assertEqual(self.bad(), [])
        there = sp.Folder(self.dir, self.m)
        self.assertEqual({p: there.read(p) for p in FILES}, FILES)
        self.assertIsNone(there.read("none.ogg"))
        self.assertEqual({f["path"]: f.get("at") for f in self.m["files"]}, {"a.wav": None, "a.ogg": 0, "a.mp3": 0, "b.wav": None, "b.ogg": 10, "b.mp3": 8, "own.mp3": None, "README.txt": None})
        # (the events, the fallbacks and the masters are named as before)
        plain = [{k: v for k, v in f.items() if k != "at"} for f in self.m["files"]]
        self.assertEqual({**self.m, "packs": None, "files": plain}, {**manifest(), "packs": None})
        before = {p: sp.read(os.path.join(self.dir, p)) for p in os.listdir(self.dir)}
        sp.write(self.dir, self.m, {p: there.read(p) for p in ("a.ogg", "a.mp3", "b.ogg", "b.mp3")})
        self.assertEqual({p: sp.read(os.path.join(self.dir, p)) for p in os.listdir(self.dir)}, before)

    def test_a_pack_that_is_another(self):
        for data in (b"", FILES["a.ogg"], FILES["a.ogg"] + b"OggS-3"):
            self.put("sounds.ogg.pack", data)
            self.assertEqual(self.bad(), ["pack sounds.ogg.pack: missing, or its size or hash is not the manifest's"])
        self.assertIsNone(sp.Folder(self.dir, {**self.m, "packs": {}}).read("a.ogg"))
        os.remove(os.path.join(self.dir, "sounds.mp3.pack"))
        self.assertEqual(len(self.bad()), 2)
        self.assertIsNone(sp.Folder(self.dir, self.m).read("a.mp3"))

    def test_a_clip_that_is_elsewhere(self):
        def changed(**k):
            return {**self.m, "files": [{**f, **(k if f["path"] == "b.ogg" else {})} for f in self.m["files"]]}
        for m in (changed(at=9), changed(at=None), changed(sha256="0" * 64)):
            self.assertTrue(any(b.startswith("b.ogg: not at byte") for b in self.bad(m)), self.bad(m))
        gone = {**self.m, "files": [f for f in self.m["files"] if f["path"] != "b.ogg"]}
        self.assertEqual(self.bad(gone), ["pack sounds.ogg.pack: 16 bytes, its clips end at 10"])

    def test_a_place_without_a_pack(self):
        m = {k: v for k, v in self.m.items() if k != "packs"}
        self.assertEqual(len(self.bad(m)), 4)
        self.assertEqual(self.bad({**self.m, "packs": {"ogg": self.m["packs"]["ogg"]}}), ["packs: none of the 2 .mp3 clips"])
        self.assertEqual(self.bad(manifest()), [])  # (a folder not packed)

    def test_the_shipped_packs(self):
        index = json.loads(sp.read(os.path.join(ASSETS, "vehicles.json")))
        for sid in index["sounds"]:
            folder = os.path.join(ASSETS, sid)
            m = json.loads(sp.read(os.path.join(folder, sp.MANIFEST)))
            self.assertEqual(sorted(m["packs"]), ["mp3", "ogg"], sid)
            self.assertEqual(sp.problems(m, folder), [], sid)
            there = sp.Folder(folder, m)
            self.assertEqual([f["path"] for f in m["files"] if sp.sha(there.read(f["path"]) or b"") != f["sha256"]], [], sid)
            self.assertEqual([f for f in os.listdir(folder) if f.endswith((".ogg", ".mp3"))], [], f"{sid}: a clip beside its pack")


if __name__ == "__main__":
    unittest.main()
