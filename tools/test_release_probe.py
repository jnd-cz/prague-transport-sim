# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only public release checks (#1385) against the tagged HTTP fixture of test_data_release."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_probe as probe  # noqa: E402
import test_data_release as fixture  # noqa: E402


class Probe(unittest.TestCase):
    def setUp(self):
        release = fixture.Release()
        self.addCleanup(release.doCleanups)
        release.setUp()
        self.enterContext(patch.object(probe, "ROOT", release.src))
        self.index = release.build(part=100)
        self.base = release.serve()
        self.out = release.out
        self.args = [fixture.TAG, "--from", self.base]

    def test_empty_restore_and_damaged_zip(self):
        probe.main(self.args + ["--restore"])
        self.assertEqual(list((probe.ROOT / "reports").iterdir()), [])
        (self.out / self.index["archives"][0]["name"]).write_bytes(b"damaged")
        with self.assertRaisesRegex(SystemExit, "did not arrive intact"):
            probe.main(self.args + ["--restore"])

    def test_public_metadata_must_match_the_tag(self):
        release = probe.snapshot.Release(self.base, fixture.TAG)
        data = release.index()
        commit = data["commit"]
        manifest = (self.out / "MANIFEST.json").read_bytes()
        for change, message in ((dict(commit="bad"), "commit"), (dict(manifest="bad"), "manifest"),
                                (dict(archives=[]), "file list"), (dict(archives=data["archives"] * 2), "duplicate")):
            with patch.dict(data, change), self.assertRaisesRegex(ValueError, message):
                probe.verify(release, fixture.TAG, commit, manifest)
        (self.out / "LICENCES.md").write_text("missing")
        with self.assertRaisesRegex(ValueError, "ODbL"):
            probe.verify(release, fixture.TAG, commit, manifest)

    def test_windows_transport_is_explicit_and_https_only(self):
        with patch.object(probe.sys, "platform", "win32"), patch.object(probe.os, "environ", {"SystemRoot": "Windows"}), \
                patch.object(probe.subprocess, "check_output", return_value=b"metadata") as get:
            with self.assertRaises(ValueError):
                probe.WindowsRelease(self.base, fixture.TAG).get("release.json")
            get.assert_not_called()
            self.assertEqual(probe.WindowsRelease("https://example.invalid/", fixture.TAG).get("release.json"), b"metadata")
            command = get.call_args.args[0]
            self.assertEqual(command[1], "--disable")
            for flag in ("--proto", "--proto-redir"):
                self.assertEqual(command[command.index(flag) + 1], "=https")
            self.assertNotIn("--insecure", command)

    def test_site_is_opt_in_and_checked_before_opening_a_browser(self):
        with patch.object(probe, "live") as live:
            probe.main(self.args)
            live.assert_not_called()
            probe.main(self.args + ["--site", self.base])
            live.assert_called_once_with(self.base, fixture.TAG, self.index["commit"], probe.snapshot.Release)
        (self.out / "version.json").write_text('{"tag": "other", "commit": "wrong"}')
        with self.assertRaisesRegex(ValueError, "live version"):
            probe.main(self.args + ["--site", self.base])


if __name__ == "__main__":
    unittest.main()
