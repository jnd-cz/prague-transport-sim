# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/atomic.py: text is written the same on every system (#1618): python -I tools/test_atomic.py."""
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402

TOOLS = os.path.dirname(os.path.abspath(__file__))


class LineEnds(unittest.TestCase):
    def test_text_ends_its_lines_alike_on_every_system(self):
        """data/lines.json was 607 bytes built on Windows and 569 built on Linux."""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.json")
            for kw in ({}, {"encoding": "utf-8"}, {"mode": "w", "encoding": "utf-8"}):
                with replacing(p, **kw) as f:
                    f.write("one\ntwo\n")
                with open(p, "rb") as f:
                    self.assertEqual(f.read(), b"one\ntwo\n")
            with replacing(p, newline="\r\n") as f:    # (who names a line end gets it)
                f.write("one\n")
            with open(p, "rb") as f:
                self.assertEqual(f.read(), b"one\r\n")

    def test_bytes_stay_as_they_are(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.bin")
            with replacing(p, "wb") as f:
                f.write(b"\r\n\n\x00")
            with open(p, "rb") as f:
                self.assertEqual(f.read(), b"\r\n\n\x00")

    def test_no_build_step_writes_text_past_it(self):
        """A step of tools/rebuild.py that opens a file in data/ for text by itself has to name the line end."""
        with open(os.path.join(TOOLS, "rebuild.py"), encoding="utf-8") as f:
            steps = sorted(set(re.findall(r"\b(\w+\.py)\b", f.read())))
        self.assertGreater(len(steps), 40)
        bad = []
        for s in steps:
            p = os.path.join(TOOLS, s)
            if s.startswith("test_") or not os.path.isfile(p):
                continue
            with open(p, encoding="utf-8") as f:
                for i, line in enumerate(f, 1):
                    text = re.search(r"\bopen\([^#]*[\"']w[\"']|\.write_text\(", line)
                    if text and "newline" not in line and "replacing(" not in line and re.search(r"[\"']data[\"'/]", line):
                        bad.append(f"{s}:{i}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
