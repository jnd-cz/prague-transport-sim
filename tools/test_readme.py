# SPDX-License-Identifier: AGPL-3.0-or-later
"""The player's guide in two languages stays in step (#330): python -I tools/test_readme.py
Check heading, help marker and key table parity. Verify local links, anchors and developer guide examples.
Reviewers still need to compare translated text."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools_index import REFERENCES  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUIDES = ("AGENTS.md", "DEVELOPING.md", *REFERENCES)
DOCS = ("README.md", "README.en.md", *GUIDES)


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def without_code(text):
    return re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)


def headings(text):
    return re.findall(r"^(#+) (.+)$", without_code(text), flags=re.M)


def anchor(title):
    """GitHub's id of a heading."""
    title = re.sub(r"[`*]", "", title.strip().lower())
    return re.sub(r"[^\w\- ]", "", title).replace(" ", "-")


def source_paths(text):
    """Literal repository paths, including examples in code. Ignore generated output and templates."""
    pattern = (r"(?<![\w./-])((?:tools|src)/(?:[\w.-]+/)*[\w.-]+\.(?:py|js|php|json|html|md))\b"
               r"|[?&]review=(reports/review/[\w-]+\.json)\b")
    return {source or card for source, card in re.findall(pattern, text)}


class Guide(unittest.TestCase):
    def setUp(self):
        self.cs, self.en = read("README.md"), read("README.en.md")

    def test_same_headings_in_the_same_order(self):
        self.assertEqual([h[0] for h in headings(self.cs)], [h[0] for h in headings(self.en)])

    def test_each_has_one_help_part_holding_the_same_headings(self):
        for text in (self.cs, self.en):
            self.assertEqual((text.count("<!-- help -->"), text.count("<!-- /help -->")), (1, 1))
        part = lambda t: t[t.index("<!-- help -->"):t.index("<!-- /help -->")]  # noqa: E731
        self.assertEqual(len(headings(part(self.cs))), len(headings(part(self.en))))
        self.assertGreater(len(headings(part(self.en))), 3)

    def test_the_same_keys_in_the_same_order(self):
        keys = lambda t: re.findall(r"^\| `([^`]+)`", t, flags=re.M)  # noqa: E731
        en, cs = keys(self.en), keys(self.cs)
        self.assertEqual(len(en), len(cs))
        self.assertEqual([k for k in en if k != "Space"], [k for k in cs if k != "Mezerník"])

    def test_links_lead_somewhere(self):
        for name in DOCS:
            for target in re.findall(r"\]\(([^)\s]+)\)", without_code(read(name))):
                if target.startswith("http"):
                    continue
                path, _, frag = target.partition("#")
                full = os.path.join(ROOT, os.path.dirname(name), path) if path else os.path.join(ROOT, name)
                self.assertTrue(os.path.exists(full), f"{name}: {target}")
                if frag:
                    self.assertIn(frag, [anchor(h[1]) for h in headings(read(full))], f"{name}: {target}")

    def test_guide_sources_and_review_examples(self):
        for name in GUIDES:
            for path in sorted(source_paths(read(name))):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, path)), f"{name}: {path}")

    def test_generated_paths_are_not_required_in_a_clone(self):
        text = ("python -I tools/helper.py src/ui/page.js reports/tmp.json data/line17.json "
                "?review=reports/review/one-17.json tools/<step>.py tools/test_*.py "
                "reports/review/generated.json raw/private.json")
        self.assertEqual(source_paths(text), {"tools/helper.py", "src/ui/page.js", "reports/review/one-17.json"})


class Knowledge(unittest.TestCase):
    def test_the_index_lists_every_section_in_order(self):
        """docs/knowledge.md's index at its top: every ## and ### heading, in order, by its anchor (#727)."""
        text = read(os.path.join("docs", "knowledge.md"))
        top, _, body = text.partition("\n## ")
        want = [anchor(h) for lvl, h in headings("## " + body) if lvl in ("##", "###")]
        got = re.findall(r"\]\(#([^)]+)\)", top.split("Sections", 1)[1])
        self.assertEqual(got, want, "docs/knowledge.md: the index at its top lists every ## and ### heading")
        self.assertLess(len(top.splitlines()), 40, "the index and what to read first fit on one screen")


if __name__ == "__main__":
    unittest.main()
