# SPDX-License-Identifier: AGPL-3.0-or-later
"""Verify the stop announcement authoring workflow without requiring FFmpeg or cloud credentials."""
import contextlib
import csv
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import announcement_pack as pack  # noqa: E402


class Authoring(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.project = self.root / "project"
        self.catalogue = self.root / "manifest.json"
        pack.write_json(self.catalogue, {
            "source": {}, "lines": {}, "names": {"Anděl": "stop-a"}, "platformNames": {},
            "platformClips": {"platform-a": "stop-a"}, "notices": {"platform-a": {"metro": [17520, 86520]}},
            "voices": ["Aoede"], "packs": {"Aoede": {
                codec: {"path": f"base.{codec}.pack", "size": 6} for codec in pack.CODECS}},
            "segments": {
                "next": {"text": "Příští zastávka...", "clips": {"Aoede": {c: [0, 3] for c in pack.CODECS}}},
                "stop-a": {"text": "Anděl.", "clips": {"Aoede": {c: [3, 3] for c in pack.CODECS}}},
            },
        })
        for codec in pack.CODECS:
            (self.root / f"base.{codec}.pack").write_bytes(b"111222")
        self.run_tool("template", str(self.project), "--catalogue", str(self.catalogue))
        with (self.project / "recordings.csv").open(encoding="utf-8-sig", newline="") as stream:
            self.rows = list(csv.DictReader(stream))

    def run_tool(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return pack.main(args)

    def build(self, *args):
        with patch.object(pack, "encode", side_effect=lambda ff, src, codec: codec.encode() + src.read_bytes()):
            return self.run_tool("build", str(self.project), "--voice", "Jana", "--credit", "Jana",
                                 "--license", "CC BY 4.0", "--catalogue", str(self.catalogue), *args)

    def test_complete_template_builds_a_drop_in_catalogue(self):
        self.assertEqual(self.rows[1]["spoken"], "Anděl.")
        self.assertEqual(self.run_tool("check", str(self.project)), 1)
        for row in self.rows:
            (self.project / row["file"]).write_bytes(row["key"].encode())
        self.assertEqual(self.run_tool("check", str(self.project)), 0)
        self.assertEqual(self.build(), 0)
        output = self.project / "pack"
        result = pack.load_json(output / "manifest.json")
        self.assertEqual(result["voices"], ["Jana"])
        self.assertEqual(result["names"], {"Anděl": "stop-a"})
        self.assertEqual(result["platformClips"], {"platform-a": "stop-a"})
        self.assertEqual(result["notices"], {"platform-a": {"metro": [17520, 86520]}})
        self.assertEqual({p.name for p in output.iterdir()}, {"manifest.json", "voice.opus.pack", "voice.mp3.pack"})
        for codec in pack.CODECS:
            file = result["packs"]["Jana"][codec]
            audio = (output / file["path"]).read_bytes()
            self.assertEqual(file["size"], len(audio))
            for key, segment in result["segments"].items():
                start, size = segment["clips"]["Jana"][codec]
                self.assertEqual(audio[start:start + size], codec.encode() + key.encode())

    def test_preview_fills_missing_slots_and_credits_the_source_voice(self):
        (self.project / self.rows[0]["file"]).write_bytes(b"own")
        self.assertEqual(self.build(), 1)
        self.assertFalse((self.project / "pack").exists())
        self.assertEqual(self.build("--fill-from", "Aoede"), 0)
        output = self.project / "pack"
        result = pack.load_json(output / "manifest.json")
        self.assertEqual(result["voices"], ["Jana (preview)"])
        self.assertEqual(result["previewVoice"], "Aoede")
        self.assertEqual((output / "voice.opus.pack").read_bytes(), b"opusown222")

    def test_file_paths_must_stay_inside_authoring_directory(self):
        self.rows[0]["file"] = "../outside.wav"
        with (self.project / "recordings.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, pack.FIELDS)
            writer.writeheader()
            writer.writerows(self.rows)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.run_tool("check", str(self.project))
        self.assertEqual(error.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
