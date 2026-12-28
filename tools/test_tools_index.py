# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tools' index (#913): python -I tools/test_tools_index.py

The index and guide contents must match the output of tools/tools_index.py (regenerate with
`python -I tools/tools_index.py`), and a fake checkout shows how a tool is read: how it runs, its line, its section.
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tools_index as ti  # noqa: E402


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:  # (as tools_index.py writes: CRLF on Windows is stale)
        fh.write(text)
    return p


DEV = """# Developing

Intro.

## Contents

(old)

## Set up

Run `fetch.py`.

### Heavy jobs

`queue.py` waits; tools/queue.py again; `queue.py` once more.

```bash
## not a heading inside a fence
```

## Dev

A long section that names tools/queue.py once in passing.
""" + "filler " * 400 + "\n"


class IndexTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        write(self.root, "DEVELOPING.md", DEV)
        write(self.root, "DATA.md", "# Data\n\n## Store\n\n`fetch.py` gets the files.\n")
        write(self.root, "tools/helper.py", '"""A helper with numpy."""\nimport numpy\n')
        write(self.root, "tools/queue.py", '# SPDX-License-Identifier: AGPL-3.0-or-later\n"""Jobs take turns (#1).\n\nMore."""\nimport json\n')
        write(self.root, "tools/fetch.py", '"""Fetch the files: ' + "very long words " * 20 + '"""\nimport helper\n')
        # (the name in two halves: test_all.py takes a test whose text has it for a browser test, and skips it on CI)
        write(self.root, "tools/shots.py", '"""Pictures."""\nfrom playwright.sync_api import sync_' + 'playwright\n')
        write(self.root, "tools/autopilot.js", "// SPDX-License-Identifier: AGPL-3.0-or-later\n// Dev tool: drives a game.\n")
        write(self.root, "tools/submit.php", "<?php\n// SPDX-License-Identifier: AGPL-3.0-or-later\n// Takes packages in.\n")
        write(self.root, "tools/test_queue.py", '"""a test: not listed"""\n')
        write(self.root, "tools/bench/u3.js", "// SPDX-License-Identifier: AGPL-3.0-or-later\n// Dev check: cars turning.\n")
        write(self.root, "tools/bench/batch.html", "<!doctype html><title>Many lines at once</title>\n")

    def tearDown(self):
        shutil.rmtree(self.root)

    def line(self, name):
        hits = [ln for ln in ti.index(self.root).splitlines() if ln.startswith(f"- `{name}`")]
        self.assertEqual(len(hits), 1, name)
        return hits[0]

    def test_how_each_tool_runs(self):
        t = os.path.join(self.root, "tools")
        self.assertEqual(ti.runs(os.path.join(t, "queue.py"), t), "-I")
        self.assertEqual(ti.runs(os.path.join(t, "fetch.py"), t), "-P -E")  # (through helper.py's numpy)
        self.assertEqual(ti.runs(os.path.join(t, "shots.py"), t), "-P -E, browser")
        self.assertEqual(ti.runs(os.path.join(t, "autopilot.js"), t), "page")
        self.assertEqual(ti.runs(os.path.join(t, "submit.php"), t), "host")

    def test_lines(self):
        self.assertEqual(self.line("queue.py"), "- `queue.py` (-I): Jobs take turns (#1). · DEVELOPING.md › Heavy jobs")
        self.assertEqual(self.line("autopilot.js"), "- `autopilot.js` (page): Dev tool: drives a game.")
        self.assertEqual(self.line("submit.php"), "- `submit.php` (host): Takes packages in.")
        self.assertEqual(self.line("batch.html"), "- `batch.html` (page): Many lines at once")
        fetch = self.line("fetch.py")
        self.assertLessEqual(len(fetch), ti.WIDTH)
        self.assertTrue(fetch.endswith("… · DEVELOPING.md › Set up"), fetch)  # (cut to fit; a tie: the earlier section)
        text = ti.index(self.root)
        self.assertNotIn("test_queue.py", text)
        self.assertLess(text.index("## tools/\n"), text.index("## tools/bench/\n"))

    def test_contents_and_stale(self):
        self.assertEqual(sorted(ti.stale(self.root)), ["DEVELOPING.md", "tools/INDEX.md"])
        for path, text in ti.wanted(self.root).items():
            write(self.root, os.path.relpath(path, self.root), text)
        self.assertEqual(ti.stale(self.root), [])
        dev = open(os.path.join(self.root, "DEVELOPING.md"), encoding="utf-8").read()
        self.assertIn("- [Set up](#set-up): [Heavy jobs](#heavy-jobs)\n- [Dev](#dev)\n\n## Set up", dev)
        self.assertNotIn("(old)", dev)
        self.assertNotIn("not-a-heading", dev)
        self.assertEqual(ti.contents(dev), dev)  # (made again, the same)
        # a new tool, or a new heading, makes them stale again
        write(self.root, "tools/new_tool.py", '"""New."""\n')
        self.assertEqual(ti.stale(self.root), ["tools/INDEX.md"])
        write(self.root, "DEVELOPING.md", dev + "\n### Later\n\nText.\n")
        self.assertIn("DEVELOPING.md", ti.stale(self.root))

    def test_reference_sections_and_contents(self):
        guide = "docs/testing.md"
        write(self.root, guide, "# Testing\n\n## Contents\n\n## PHP fixtures\n\n`tools/submit.php`\n")
        self.assertIn("docs/testing.md › PHP fixtures", self.line("submit.php"))
        generated = ti.wanted(self.root)[os.path.join(self.root, guide)]
        self.assertIn("[PHP fixtures](#php-fixtures)", generated)
        self.assertEqual(ti.contents(generated), generated)

    def test_this_checkout_is_up_to_date(self):
        self.assertEqual(ti.stale(), [], "python -I tools/tools_index.py writes them")
        lines = open(ti.INDEX, encoding="utf-8").read().splitlines()
        self.assertEqual([ln for ln in lines if ln.startswith("- ") and len(ln) > ti.WIDTH], [])


if __name__ == "__main__":
    unittest.main()
