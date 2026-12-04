# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every page wait in the tools is a function's source, not a bare expression (#1014):

    python -I tools/test_page_waits.py

The game's and the review pages' Content-Security-Policy (#713) runs no eval. Playwright's `page.wait_for_function`
with a bare expression ("window.x > 0") evaluates it as a string in the page while it polls, which the policy blocks
("EvalError: Evaluating a string as JavaScript violates ... 'unsafe-eval'"); a function's source ("() => window.x > 0")
is called as a function and passes. A bare expression true at its first check passes too, so a slow load turns it into
a failure (test_run_picker and test_review failed so on main, 2026-12-03). The policy keeps out 'unsafe-eval': the
waits are functions.

Read from each tool's syntax tree: a literal string, a name bound to one in the module, or an f-string's first text
must start like a function ("() =>", "(x) =>", "x =>", "async", "function").
"""
import ast
import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FN = re.compile(r"^\s*(async\b|\([^()]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>|function\b)")


def head(node, consts):
    """The start of a wait's first argument as written: a literal, a module name bound to one, or an f-string's first
    text; None where it is built otherwise (a call, a parameter)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return consts.get(node.id)
    if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
        return node.values[0].value
    return None


def bare_waits(root=ROOT):
    """[(file, line, text)] of the waits in tools/ whose expression is not a function's source."""
    out = []
    for path in sorted(glob.glob(os.path.join(root, "tools", "**", "*.py"), recursive=True)):
        with open(path, encoding="utf-8") as f:
            src = f.read()
        if "wait_for_function" not in src:
            continue
        tree = ast.parse(src)
        consts = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name) and head(n.value, {}) is not None:
                        consts[t.id] = head(n.value, {})
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "wait_for_function" \
                    and n.args:
                s = head(n.args[0], consts)
                if s is not None and not FN.match(s):
                    out.append((os.path.relpath(path, root), n.lineno, s[:80]))
    return out


class PageWaits(unittest.TestCase):
    def test_every_wait_is_a_function(self):
        bad = bare_waits()
        self.assertEqual(bad, [], "a bare expression is evaluated as a string under the pages' policy: write it as "
                         "\"() => ...\" (#1014)\n" + "\n".join(f"{f}:{n}: {s}" for f, n, s in bad))

    def test_the_rule_reads_the_forms(self):
        for s in ("() => x", "(n) => x", "x => x", "async () => x", "function () { return x; }", "  () => x"):
            self.assertTrue(FN.match(s), s)
        for s in ("window.x > 0", "document.getElementById('a')", "!!x", "x === 1", "(a || b)", "(a) && b"):
            self.assertFalse(FN.match(s), s)


if __name__ == "__main__":
    unittest.main()
