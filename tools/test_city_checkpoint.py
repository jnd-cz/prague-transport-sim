# SPDX-License-Identifier: AGPL-3.0-or-later
"""Readback rejects mismatched city checkpoint evidence without rerunning the drive (#1385)."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_checkpoint as audit  # noqa: E402


class Checkpoint(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.key = "linecity17-redruns-seed1"
        self.path = self.folder / (self.key + ".json")
        self.r = {"route": {"line": "17"}, "seed": 1, "done": True, "redRuns": 0, "aheadRedRuns": 0, "ourSignalPenalty": 0}
        self.row = dict(line="city17", check="redruns", seed=1, result=self.r, ok=True)
        self.trees = {"src": "123"}
        self.record = dict(commit="1234567", key=audit.store.key(self.trees))
        self.base = {self.key: dict(commit="1234567", measured_on=self.trees, counts=audit.h.counts("redruns", self.r))}
        self.places = {self.key: audit.h.places("redruns", self.r)}
        self.enterContext(patch.object(audit, "expected", return_value={self.key: ("city17", "redruns", 1)}))
        self.enterContext(patch.object(audit.store, "trees", return_value=self.trees))
        self.enterContext(patch.object(audit.store, "checkpoints", return_value={"alpha": self.record}))
        self.fetch = self.enterContext(patch.object(audit.store, "fetch_checkpoint", return_value=(self.base, self.places)))

    def check(self, *args, status=0):
        self.path.write_text(json.dumps(self.row))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            self.assertEqual(audit.main([str(self.folder), *args]), status, out.getvalue())
        return out.getvalue()

    def test_local_checks_keep_real_failures_separate_from_missing_evidence(self):
        self.check()
        self.r["redRuns"] = 1
        self.assertIn("verdict", self.check(status=2))
        self.row["ok"] = False
        self.assertIn("FAIL " + self.key, self.check(status=1))
        self.r["pageErrors"] = ["no tile"]
        self.assertIn("page errors", self.check(status=2))
        self.fetch.assert_not_called()

    def test_file_identity_and_membership(self):
        with patch.dict(self.r, seed=2):
            self.assertIn("drive seed", self.check(status=2))
        with patch.dict(self.r["route"], line="22"):
            self.assertIn("different route", self.check(status=2))
        self.row["seed"] = 3
        self.assertIn("wrong route", self.check(status=2))
        (self.folder / "extra.json").write_text("{}")
        self.assertIn("unexpected", self.check(status=2))
        self.path.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            audit.audit(self.folder)

    def test_store_checks_counts_places_and_provenance(self):
        args = ("--checkpoint", "alpha")
        self.check(*args)
        with patch.dict(self.base[self.key], counts={}):
            self.assertIn("counts differ", self.check(*args, status=2))
        with patch.dict(self.places, {self.key: {"extra": []}}):
            self.assertIn("places differ", self.check(*args, status=2))
        with patch.dict(self.base[self.key], commit="abcdef0"):
            self.assertIn("revision", self.check(*args, status=2))
        with patch.dict(self.record, key="other"):
            self.assertIn("trees", self.check(*args, status=2))
        self.places.clear()
        self.assertIn("stored places missing", self.check(*args, status=2))

    def test_candidate_checks_actual_trees_and_never_uses_an_unknown_checkpoint(self):
        self.assertIn("not found", self.check("--checkpoint", "other", status=2))
        self.assertIn("invalid", self.check("--checkpoint", "../alpha", status=2))
        with patch.object(audit.store, "git", return_value="candidate"), \
                patch.object(audit.store, "trees", side_effect=[self.trees, {"src": "other"}]):
            self.assertIn("different", self.check("--checkpoint", "alpha", "--candidate", "HEAD", status=2))
        self.fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
