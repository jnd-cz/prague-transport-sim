#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pull request names its issue (AGENTS.md, Branches and review; #727): its title ends with `(#N)` and its text says
`Closes #N` or `Part of #N`, so the squash's title links the issue and a reader sees whether the issue is done. No
other closing word stands before the number of an issue the text does not say `Closes #N` of (#1027): GitHub would
close that issue on the merge.

    python -I tools/pr_text.py                      # in CI: the pull request of the event (GITHUB_EVENT_PATH)
    python -I tools/pr_text.py "title" body.md      # by hand: a title and a file with the text

The last 60 pull requests before this check all passed it (2026-11-19). Exit code 1 with what is missing. Stdlib only;
the title and the text are read from the event's file, never from a command line a workflow builds.
"""
import json
import os
import re
import sys

TITLE = re.compile(r"\(#(\d+)\)$")
KEYWORD = re.compile(r"\b(Closes|Part of) #(\d+)")
# (#1027: GitHub closes an issue on any of these words before its number, in any case, outside code. On 2026-12-03,
# over the last 150 pull requests, this found the same issues as GitHub's own closingIssuesReferences in all 150; three
# of them closed an issue by a sentence without a `Closes #N` for it: PR #1004 "…and close #713 once …", PR #994 "then
# close #723 if …", PR #1011 "this PR closes #996 once …"; a fourth, PR #929 "…which closes #714", meant it)
CLOSING = re.compile(r"\b(close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b:?\s+(?:[\w.-]+/[\w.-]+)?#(\d+)", re.I)
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def problems(title, body):
    """What a pull request's title and text lack, as sentences; [] when it names its issue both ways and closes only
    issues it says `Closes #N` of (another issue it finishes too may be closed so: PR #923 'Part of #602. Closes #884.')."""
    out, title, body = [], (title or "").strip(), body or ""
    t, k = TITLE.search(title), KEYWORD.findall(body)
    if not t:
        out.append("the title does not end with its issue, `(#N)`")
    if not k:
        out.append("the text says neither `Closes #N` nor `Part of #N`")
    if t and k and t.group(1) not in {n for _, n in k}:
        out.append(f"the title names #{t.group(1)}, the text {', '.join(f'{w} #{n}' for w, n in k)}")
    shut = {n for w, n in k if w == "Closes"}  # (closed as meant: another closing word for it says it twice, PR #834)
    for m in CLOSING.finditer(CODE.sub("", body)):
        if m.group(2) not in shut:
            out.append(f"\"{m.group(0)}\" closes #{m.group(2)} on the merge (GitHub reads closing words anywhere in the "
                       f"text): write `Closes #{m.group(2)}` if this pull request finishes it, else reword, e.g. "
                       f"\"#{m.group(2)} can be closed once …\"")
    return out


def main(argv):
    if len(argv) == 2:
        with open(argv[1], encoding="utf-8") as f:
            title, body = argv[0], f.read()
    elif not argv and os.environ.get("GITHUB_EVENT_PATH"):
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
            pr = json.load(f).get("pull_request") or {}
        title, body = pr.get("title"), pr.get("body")
    else:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    bad = problems(title, body)
    for b in bad:
        print(f"pull request: {b} (AGENTS.md, Branches and review)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
