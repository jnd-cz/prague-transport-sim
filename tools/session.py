# SPDX-License-Identifier: AGPL-3.0-or-later
"""An issue's session, started and finished the same way every time (#727; AGENTS.md, Start):

    python -I tools/session.py start N [--name short-name] [--agent claude|codex] [--fetch-raw]
    python -I tools/session.py merge N [--discard] [--branch N-...]   # on the maintainer's word only (AGENTS.md)
    python -I tools/session.py finish N [--discard] [--branch N-...]
    python -I tools/session.py claim N [--branch N-...] [--agent A] [--title T] [--link L | --resume CMD] [--id ID] [--waits TEXT]
    python -I tools/session.py claims          # every machine's, as JSON

start: the issue's worktree beside the main checkout (../<repo>-N) on a new branch N-<short-name> from origin/main
(the name from the issue's title unless given), the repository's author email in it, the built data from the machine
cache (and raw/ with --fetch-raw, for a build), the issue labelled agent:<agent>. It refuses where the branch or the
folder exists. Then it says what to read next.

merge: the issue's open PR marked ready and squash-merged as `<PR title> (#PR)`, then the session finished and the
remote branch deleted. It refuses, with nothing changed, while another PR stands on the branch, the PR is not
mergeable, a check of its has not passed, or the worktree holds changed or untracked files (listed; --discard after
you have looked).

finish (for a PR merged another way): once the branch's PR is merged, the worktree, the local branch and the agent's label go. It refuses while
the PR is not merged, and while the worktree holds changed or untracked files: it lists them, and --discard removes
the worktree with them after you have looked.

An issue with two branches (two PRs) refuses both until --branch names one; the agent's label then stays until the
last of them goes.

claim (#1473): the session signs its issue, so the overview can say which chat holds which issue and PR and open it.
One small file a branch and machine in the machine's sessions folder ($TRAM_SESSIONS, else beside the data cache as the
feedback lies: $TRAMDATA_CACHE/../sessions; never in git): the issue, the branch, the agent, the machine, and what the
session says of itself: its title as its app shows it, the link that opens it (the desktop app's, which the session
reads of itself: get_session "self") or the command that resumes it on its host, its id, and what it waits for. Given
again, it changes what is named and keeps the rest ("" takes a field off). start signs with the agent alone; finish
and merge take the claim away. Not on GitHub: the overview reads every claim every two minutes, and an issue's
comments run to hundreds.
"""
import argparse
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMAIL = "2506000+jnd-cz@users.noreply.github.com"
SMALL = {"a", "an", "the", "of", "to", "in", "on", "at", "by", "for", "from", "with", "and", "or", "its", "is", "as", "not", "no"}


def run(*cmd, cwd=ROOT, check=True):
    """(stdout, return code) of a command; a failure of a checked one ends the tool with its message."""
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode:
        raise SystemExit(f"session: {' '.join(cmd[:4])} failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip(), r.returncode


def slug(title, words=3):
    """A branch's short name from an issue's title: its first few words that say something, in kebab-case."""
    said = lambda text: [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in SMALL]  # noqa: E731
    ws = said(re.split(r"[:(]", title, maxsplit=1)[0])
    if len(ws) < 2:  # (a one-word area before the colon, "Checks: ...": the words after it too)
        ws = said(title)
    return "-".join(ws[:words]) or "work"


def folder(n, root=ROOT):
    return os.path.join(os.path.dirname(root), f"{os.path.basename(root)}-{n}")


def branches_of(n, run=run):
    """The local branches of issue n (N-...)."""
    out, _ = run("git", "branch", "--list", f"{n}-*", "--format=%(refname:short)")
    return [b.strip() for b in out.splitlines() if b.strip()]


def branch_of(n, run=run, named=None):
    """The local branch of issue n that a merge or finish takes, or None: the named one, else the only one. An issue
    split over two branches needs the name (#228's two PRs: merge took the first branch and stopped, #891)."""
    names = branches_of(n, run)
    if named:
        if named not in names:
            raise SystemExit(f"session: {named} is no local branch of #{n} ({', '.join(names) or 'it has none'})")
        return named
    if len(names) > 1:
        raise SystemExit(f"session: #{n} has {len(names)} branches, {', '.join(names)}: name one with --branch")
    return names[0] if names else None


def worktree_of(n, branch, named=None, run=run):
    """The folder of the branch's worktree: where git has it checked out; else the issue's folder (../<repo>-N), but
    not for a named branch, whose issue's folder may hold the other one. None: no folder of it."""
    out, _ = run("git", "worktree", "list", "--porcelain")
    path = None
    for ln in out.splitlines():
        if ln.startswith("worktree "):
            path = ln[len("worktree "):]
        elif branch and path and ln == f"branch refs/heads/{branch}":
            return os.path.normpath(path)
    return None if named else folder(n)


def start(n, name=None, agent="claude", raw=False, run=run, out=print):
    issue = json.loads(run("gh", "issue", "view", str(n), "--json", "title,state,labels")[0])
    if issue["state"] != "OPEN":
        raise SystemExit(f"session: issue #{n} is {issue['state'].lower()}")
    branch, wt = f"{n}-{name or slug(issue['title'])}", folder(n)
    if os.path.exists(wt):
        raise SystemExit(f"session: {wt} exists (a session of #{n} may be at work: python -I tools/board.py)")
    if have := branches_of(n, run):
        raise SystemExit(f"session: the branch {', '.join(have)} exists: finish it, or work in a worktree of it")
    run("git", "fetch", "-q", "origin", "main")
    run("git", "worktree", "add", "-q", wt, "-b", branch, "origin/main")
    run("git", "config", "user.email", EMAIL, cwd=wt)
    run(sys.executable, "-I", "tools/snapshot.py", "data-fetch", cwd=wt)
    if raw:
        run(sys.executable, "-I", "tools/snapshot.py", "fetch", cwd=wt)
    run("gh", "issue", "edit", str(n), "--add-label", f"agent:{agent}")
    lanes = [x["name"] for x in issue["labels"] if x["name"].startswith("lane:")]
    out(f"#{n} {issue['title']}\n  worktree {wt}\n  branch   {branch} ({', '.join(lanes) or 'no lane label'})\n"
        f"  next: python -I tools/board.py (clashes, the queue, the lane's room), gh issue view {n} --comments")
    return wt, branch


def prs_of(n, branch, run=run):
    """The pull requests of issue n's branch: by its name, or, with the local branch gone (the merge deleted it: #748
    and #749 left their sessions so), those whose branch is N-..."""
    if branch:
        return json.loads(run("gh", "pr", "list", "--head", branch, "--state", "all", "--json", "number,state")[0] or "[]")
    every = json.loads(run("gh", "pr", "list", "--state", "all", "--limit", "200", "--json", "number,state,headRefName")[0] or "[]")
    return [p for p in every if (p.get("headRefName") or "").startswith(f"{n}-")]


def finish(n, discard=False, run=run, out=print, named=None):
    """named: the branch, where the issue has two (--branch)."""
    branch = branch_of(n, run, named)
    wt = worktree_of(n, branch, named, run)
    rest = [b for b in branches_of(n, run) if b != branch]  # (another branch of the issue: its session keeps the label)
    prs = prs_of(n, branch, run)
    if not any(p["state"] == "MERGED" for p in prs) or any(p["state"] == "OPEN" for p in prs):
        raise SystemExit(f"session: {branch or f'#{n} (no local branch)'} has no merged PR or an open one "
                         f"({prs or 'none'}): nothing is removed")
    gone = []
    if wt and os.path.isdir(wt):
        dirty, _ = run("git", "status", "--short", cwd=wt)
        if dirty and not discard:
            raise SystemExit(f"session: {wt} holds changed or untracked files; look at them, then --discard:\n{dirty}")
        run("git", "worktree", "remove", "--force", wt)
        gone.append(wt)
    if branch:
        run("git", "branch", "-D", branch)
        gone.append(branch)
    if rest:
        label = f"the agent's label stays for {', '.join(rest)}"
    else:
        issue = json.loads(run("gh", "issue", "view", str(n), "--json", "labels")[0])
        for lab in [x["name"] for x in issue["labels"] if x["name"].startswith("agent:")]:
            run("gh", "issue", "edit", str(n), "--remove-label", lab)
        label = "the agent's label taken off"
    out(f"#{n}: {' and '.join(gone) + ' removed' if gone else 'its worktree and branch were gone already'}, {label}")


SAID = ("title", "link", "resume", "id", "waits")  # what a session says of itself in its claim


def sessions_dir():
    """The machine's folder of claims: $TRAM_SESSIONS, else beside the data cache, else reports/sessions/ here."""
    if os.environ.get("TRAM_SESSIONS"):
        return os.environ["TRAM_SESSIONS"]
    if os.environ.get("TRAMDATA_CACHE"):
        return os.path.join(os.path.dirname(os.path.abspath(os.environ["TRAMDATA_CACHE"])), "sessions")
    return os.path.join(ROOT, "reports", "sessions")


def machine_name():
    """This machine's name: $TRAM_MACHINE, else the host name, lower case (tools/feedback.py's)."""
    n = os.environ.get("TRAM_MACHINE") or socket.gethostname()
    return re.sub(r"[^a-z0-9-]+", "-", n.lower()).strip("-")[:40] or "machine"


def claim(n, branch, agent=None, root=None, by=None, now=None, **said):
    """Sign issue n's branch for a session: its record written whole beside the others (above), returned. What is
    not named stays as it was; "" takes a field off."""
    by = by or machine_name()
    folder_ = os.path.join(root or sessions_dir(), by)
    path = os.path.join(folder_, f"{branch}.json")
    try:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
    except (OSError, ValueError):
        rec = {}
    rec.update({"issue": n, "branch": branch, "machine": by, "time": int(time.time() if now is None else now)})
    if agent:
        rec["agent"] = agent
    for k in SAID:
        if said.get(k) is not None:
            if said[k] == "":
                rec.pop(k, None)
            else:
                rec[k] = " ".join(str(said[k]).split())[:300]
    os.makedirs(folder_, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder_, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return rec


def claims(root=None):
    """Every machine's claims in the folder, newest first; a file that does not read is left out."""
    root, out = root or sessions_dir(), []
    for by in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        d = os.path.join(root, by)
        for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(d, name), encoding="utf-8") as f:
                    rec = json.load(f)
            except (OSError, ValueError):
                continue
            if isinstance(rec, dict) and rec.get("branch"):
                out.append(rec)
    return sorted(out, key=lambda r: -(r.get("time") or 0))


def unclaim(branch, root=None, by=None):
    """This machine's claim of the branch taken away; whether there was one."""
    try:
        os.remove(os.path.join(root or sessions_dir(), by or machine_name(), f"{branch}.json"))
        return True
    except OSError:
        return False


PASSED = {"SUCCESS", "SKIPPED", "NEUTRAL"}


def newest_checks(rollup):
    """Each check's newest run, by its workflow and name (#976). GitHub keeps one entry per run, and the PR text's
    check runs again on every title or body edit: #923's rollup held three failed runs of names-its-issue before the
    passing one. Runs are ordered by their start; at the same start, the later entry."""
    newest = {}
    for c in rollup or []:
        key = (c.get("workflowName") or "", c.get("name") or c.get("context") or "?")
        if key not in newest or (c.get("startedAt") or "") >= (newest[key].get("startedAt") or ""):
            newest[key] = c
    return list(newest.values())


def merge(n, discard=False, run=run, out=print, named=None):
    """The issue's open PR squash-merged as `<PR title> (#PR)` and the session finished. Everything is checked before
    anything changes: one open PR of the branch, none standing on it, mergeable, its checks passed, the worktree's
    changed and untracked files looked at. gh's own --delete-branch is not used: it removes the worktree with its
    untracked files at once (#751 and #752, gh 2.103.3). named: the branch, where the issue has two (--branch)."""
    branch = branch_of(n, run, named)
    wt = worktree_of(n, branch, named, run)
    if not branch:
        raise SystemExit(f"session: no local branch of #{n}")
    prs = json.loads(run("gh", "pr", "list", "--head", branch, "--state", "open", "--json",
                         "number,title,isDraft,mergeable,statusCheckRollup")[0] or "[]")
    if len(prs) != 1:
        raise SystemExit(f"session: {branch} has {len(prs)} open PRs, not one: nothing is merged")
    pr = prs[0]
    stacked = json.loads(run("gh", "pr", "list", "--base", branch, "--state", "open", "--json", "number")[0] or "[]")
    if stacked:
        raise SystemExit(f"session: {', '.join('#' + str(p['number']) for p in stacked)} stand on {branch}: move them to main "
                         f"first (gh pr edit N --base main); a PR whose base branch is deleted is closed for good (#745)")
    if pr.get("mergeable") != "MERGEABLE":
        raise SystemExit(f"session: PR #{pr['number']} is {str(pr.get('mergeable')).lower()}: merge main into {branch} first")
    waiting = [c.get("name") or c.get("context") or "?" for c in newest_checks(pr.get("statusCheckRollup"))
               if (c.get("conclusion") or c.get("state")) not in PASSED]
    if waiting:
        raise SystemExit(f"session: PR #{pr['number']}'s checks have not passed: {', '.join(waiting)}")
    if wt and os.path.isdir(wt):
        dirty, _ = run("git", "status", "--short", cwd=wt)
        if dirty and not discard:
            raise SystemExit(f"session: {wt} holds changed or untracked files; look at them, then --discard:\n{dirty}")
    if pr.get("isDraft"):
        run("gh", "pr", "ready", str(pr["number"]))
    run("gh", "pr", "merge", str(pr["number"]), "--squash", "--subject", f"{pr['title']} (#{pr['number']})")
    out(f"PR #{pr['number']} merged as \"{pr['title']} (#{pr['number']})\"")
    finish(n, discard=True, run=run, out=out, named=named)  # (its files were looked at above)
    run("git", "push", "-q", "origin", "--delete", branch, check=False)  # (gone already where GitHub deletes merged branches)
    run("git", "pull", "-q", "--ff-only", check=False)  # (the main checkout, where it is on main and clean)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("issue", type=int)
    s.add_argument("--name", help="the branch's short name (default: from the issue's title)")
    s.add_argument("--agent", default="claude", choices=("claude", "codex"))
    s.add_argument("--fetch-raw", action="store_true", help="also raw/ (snapshot.py fetch), for a build")
    f = sub.add_parser("finish")
    f.add_argument("issue", type=int)
    f.add_argument("--discard", action="store_true", help="remove the worktree with its changed and untracked files")
    m = sub.add_parser("merge")
    m.add_argument("issue", type=int)
    m.add_argument("--discard", action="store_true", help="merge and remove the worktree with its changed and untracked files")
    c = sub.add_parser("claim")
    c.add_argument("issue", type=int)
    c.add_argument("--agent", choices=("claude", "codex"))
    for k, what in (("title", "the session's title as its app shows it"), ("link", "the link that opens it (the desktop app's)"),
                    ("resume", "the command that resumes it on its host"), ("id", "its id"), ("waits", "what it waits for, in a few words")):
        c.add_argument(f"--{k}", help=what)
    for p in (f, m, c):
        p.add_argument("--branch", help="which of the issue's branches, where it has two (N-...)")
    sub.add_parser("claims")
    a = ap.parse_args(argv)
    if a.cmd == "start":
        _, branch = start(a.issue, a.name, a.agent, a.fetch_raw)
        claim(a.issue, branch, a.agent)
    elif a.cmd == "claim":
        branch = branch_of(a.issue, named=a.branch)
        if not branch:
            raise SystemExit(f"session: #{a.issue} has no local branch to sign (session.py start {a.issue})")
        rec = claim(a.issue, branch, a.agent, **{k: getattr(a, k) for k in SAID})
        print(f"#{a.issue} {branch} signed on {rec['machine']}: " + ", ".join(f"{k} {rec[k]}" for k in ("agent", *SAID) if rec.get(k)))
    elif a.cmd == "claims":
        print(json.dumps(claims(), ensure_ascii=False, indent=1))
    else:
        # (the branch before it goes, for its claim)
        branch = branch_of(a.issue, named=a.branch)
        if a.cmd == "merge":
            merge(a.issue, a.discard, named=a.branch)
        else:
            finish(a.issue, a.discard, named=a.branch)
        if branch:
            unclaim(branch)
    return 0


if __name__ == "__main__":
    # (an issue's title in Czech: a cp1252 console stopped start 697 at its last line, "Rašínovo", the work done)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
