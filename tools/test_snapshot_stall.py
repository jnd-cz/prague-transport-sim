# SPDX-License-Identifier: AGPL-3.0-or-later
"""A store session that stalls is ended and the transfer goes on (#1212), with a stand-in for sftp:

    python -I tools/test_snapshot_stall.py

On 2026-12-10 `snapshot.py verify` fetched 14 of 589 files in 4 s, then its session sent nothing for 51 min.
"""
import contextlib
import hashlib
import io
import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import snapshot  # noqa: E402

# The stand-in: run as `fake.py -b BATCH HOST` in the checkout, it does each `get "SRC" "DST"` of the batch by copying
# SRC (a path under the checkout: the store's folder stands there). FAKE_MODE: "hang N" copies N files in the first
# session and then sends nothing more (later sessions copy all); "slow" writes each file in pieces with pauses;
# "never" does nothing and stays. Each session adds a line to sessions.txt.
FAKE = r'''import os, shlex, sys, time
batch = sys.argv[sys.argv.index("-b") + 1]
mode = os.environ.get("FAKE_MODE", "").split()
with open("sessions.txt", "a") as f:
    f.write("session\n")
first = sum(1 for _ in open("sessions.txt")) == 1
done = 0
if mode[:1] == ["never"]:
    time.sleep(3600)
for line in open(batch, encoding="utf-8"):
    c = shlex.split(line)
    if c[:1] != ["get"]:
        continue
    if mode[:1] == ["hang"] and first and done == int(mode[1]):
        open(c[2], "wb").close()   # (the file it was at: begun, empty)
        time.sleep(3600)
    data = open(c[1], "rb").read()
    with open(c[2], "wb") as f:
        if mode[:1] == ["slow"]:
            for k in range(0, len(data), max(1, len(data) // 4)):
                f.write(data[k:k + max(1, len(data) // 4)])
                f.flush()
                time.sleep(float(mode[1]))
        else:
            f.write(data)
    done += 1
'''


class Stall(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, "store", "builds"))
        self.files = {}
        for k in range(6):
            data = (f"file {k} " * 200).encode()
            h = hashlib.sha256(data).hexdigest()
            self.files[h] = data
            with open(os.path.join(self.root, "store", "builds", h), "wb") as f:
                f.write(data)
        fake = os.path.join(self.root, "fake.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(FAKE)
        self.patches = [patch.object(snapshot, "ROOT", self.root), patch.object(snapshot, "SFTP", [sys.executable, "-I", fake]),
                        patch.object(snapshot, "QUIET", 1.5), patch.object(snapshot, "POLL", 0.2),
                        patch.object(snapshot.time, "sleep", lambda s: None)]   # (the wait before a retry)
        for p in self.patches:
            p.start()
        self.addCleanup(self.tmp.cleanup)
        for p in self.patches:
            self.addCleanup(p.stop)

    def fetch(self, mode):
        out = io.StringIO()
        items = [(h, os.path.join(self.root, "got", h)) for h in self.files]
        os.makedirs(os.path.join(self.root, "got"), exist_ok=True)
        t0 = time.monotonic()
        with patch.dict(os.environ, {"FAKE_MODE": mode}), contextlib.redirect_stdout(out):
            snapshot.Store("host:store").download("builds", items)
        with open(os.path.join(self.root, "sessions.txt")) as f:
            sessions = sum(1 for _ in f)
        for h, p in items:
            with open(p, "rb") as f:
                self.assertEqual(f.read(), self.files[h])
        return out.getvalue(), sessions, time.monotonic() - t0

    def test_a_session_that_stops_sending_is_ended_and_the_rest_fetched_again(self):
        said, sessions, took = self.fetch("hang 2")
        self.assertIn("the session stalled (nothing arrived for 2 s): ended", said)
        self.assertIn("retrying 4 files", said)
        self.assertEqual(sessions, 2)
        self.assertLess(took, 30)

    def test_a_slow_session_that_goes_on_sending_is_left_alone(self):
        # (6 files of 4 pieces 0.5 s apart: 12 s in all, eight times QUIET, and never QUIET without a byte)
        said, sessions, took = self.fetch("slow 0.5")
        self.assertNotIn("stalled", said)
        self.assertEqual(sessions, 1)
        self.assertGreater(took, 4 * snapshot.QUIET)

    def test_a_session_over_its_limit_fails_and_says_so(self):
        with patch.dict(os.environ, {"FAKE_MODE": "never"}), self.assertRaises(SystemExit) as e:
            snapshot.Store("host:store").run(['ls -1 "store/builds"'], limit=1.0)
        self.assertIn("sftp stalled (not done in 1 s)", str(e.exception))


if __name__ == "__main__":
    unittest.main()
