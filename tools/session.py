# SPDX-License-Identifier: AGPL-3.0-or-later
"""An issue's session, started and finished the same way every time (#727; AGENTS.md, Start):

    python -I tools/session.py start N [--name short-name] [--agent claude|codex] [--fetch-raw]
    python -I tools/session.py merge N [--discard] [--branch N-...]   # on the maintainer's word only (AGENTS.md)
    python -I tools/session.py finish N [--discard] [--branch N-...]
    python -I tools/session.py claim N [--branch N-...] [--agent A] [--title T] [--link L | --resume CMD] [--id ID] [--waits TEXT]
    python -I tools/session.py claims          # every machine's, as JSON
    python -I tools/session.py tell N "text" [--kind answer|handoff|question|review|job|fyi] [--from WHO]
    python -I tools/session.py wait N [--branch N-...] [--every 120] [--most 12]   # in the background, when stopping

start: the issue's worktree beside the main checkout (../<repo>-N) on a new branch N-<short-name> from origin/main
(the name from the issue's title unless given), the repository's author email in it, the built data from the machine
cache (and raw/ with --fetch-raw, for a build), the issue labelled agent:<agent>. It refuses where the branch or the
folder exists. Then it says what to read next.

merge: the issue's open PR marked ready and squash-merged as `<PR title> (#PR)`, then the session finished and the
remote branch deleted. It refuses, with nothing changed, while another PR stands on the branch, the PR is not
mergeable, a check of its has not passed, or the worktree holds changed or untracked files (listed; --discard after
you have looked).

finish (for a PR merged another way): once the branch's PR is merged, the worktree, the local branch and the agent's label go. It refuses while
the PR is not merged (a closed one counts as merged where main holds all the branch changed: a batch's PR took it), and while the worktree holds changed or untracked files: it lists them, and --discard removes
the worktree with them after you have looked. Files git ignores (reports/) it names as it removes them; with a closed PR
they stop it as well, until --discard.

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

tell and wait (#1473): what one session, or the maintainer in another chat, has to say to the session of issue N
reaches it without the maintainer carrying it. tell posts a note on N's open PR (else on the issue): a comment with
a marker naming whom it is for, from whom and of what kind. wait is started in the background by a session that
stops: it asks GitHub every --every s for what was said to N since the session last read (notes addressed to it
since then; any other comment on the issue or its PR since the wait began: the maintainer's own, typed on GitHub),
prints it and ends, and the harness that started it gives the session its next turn. It costs no model's turn while
nothing was said. A session is woken at most once in WAKE_EVERY s and WAKES_A_DAY times a day: what comes sooner is
kept for the next wake; past the day's count the notes stay on GitHub for the session's next start. After --most
hours with nothing it ends saying so. A note is read as a PR comment is: a merge word counts only as the maintainer
types it in the session's own chat (AGENTS.md).
"""
import argparse
import calendar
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


def not_inside(wt, cmd, n):
    """Stop before anything changes where this process stands in the worktree it is about to remove, or runs its copy of
    this file: the commands after the removal have no folder to run in (#735)."""
    if not wt or not os.path.isdir(wt):
        return
    real = lambda p: os.path.normcase(os.path.realpath(p))  # noqa: E731
    for at in (os.getcwd(), ROOT):
        if (real(at) + os.sep).startswith(real(wt) + os.sep):
            raise SystemExit(f"session: {cmd} removes {wt}, and this runs inside it: nothing is changed. "
                             f"From the main checkout: python -I tools/session.py {cmd} {n}")


def all_on_main(branch, run=run):
    """Whether main holds everything the branch changed: merging it into origin/main as it is now changes no file."""
    run("git", "fetch", "-q", "origin", "main")
    tree, bad = run("git", "merge-tree", "--write-tree", "origin/main", branch, check=False)
    return not bad and tree.splitlines()[:1] == [run("git", "rev-parse", "origin/main^{tree}")[0]]


# (what git ignores and a worktree gets back by itself: data and sources from the store or a build, the tools' caches)
AGAIN = re.compile(r"(data|raw|dist|\.ruff_cache|reports/(check-runs|headless))(/|$)|(.*/)?__pycache__/$|\.snap-")


def scratch(wt, run=run):
    """What git ignores in the worktree and nothing brings back: a session's scripts, notes and pictures in reports/."""
    said, _ = run("git", "status", "--short", "--ignored", cwd=wt)
    return [p for p in (x[3:].strip('"') for x in said.splitlines() if x.startswith("!! ")) if not AGAIN.match(p)]


def built(wt):
    """The folders of a worktree that come back by themselves, each with its files and size, and which built files are
    not the manifest's: a build of the branch's own, published nowhere (#735). A folder that is a link is not counted."""
    out = []
    for sub in ("data", "raw", "dist", "reports/check-runs", "reports/headless"):
        n = size = 0
        for d, _, files in os.walk(os.path.join(wt, sub)) if not os.path.islink(os.path.join(wt, sub)) else ():
            for f in files:
                try:
                    size += os.path.getsize(os.path.join(d, f))
                    n += 1
                except OSError:
                    pass
        if n:
            out.append(f"{sub}/ {n} files, {size / 1e9:.1f} GB" if size >= 1e8 else f"{sub}/ {n} files, {size / 1e6:.1f} MB")
        if n and sub == "data":
            sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -I leaves it out)
            import snapshot
            try:
                own = [f for k, f in snapshot.data_diff(wt) if k in ("new", "changed")]
            except (OSError, ValueError, KeyError):
                own = []  # (no manifest there)
            if own:
                out[-1] += f" ({len(own)} not the manifest's: {', '.join(own[:4])}{' …' if len(own) > 4 else ''})"
    return out


def finish(n, discard=False, run=run, out=print, named=None):
    """named: the branch, where the issue has two (--branch)."""
    branch = branch_of(n, run, named)
    wt = worktree_of(n, branch, named, run)
    not_inside(wt, "finish", n)
    rest = [b for b in branches_of(n, run) if b != branch]  # (another branch of the issue: its session keeps the label)
    prs = prs_of(n, branch, run)
    # (a PR closed because a batch's PR took it, #1231 through #1248: its work is on main all the same, #735)
    through = bool(branch) and bool(prs) and all(p["state"] == "CLOSED" for p in prs) and all_on_main(branch, run)
    if not (through or any(p["state"] == "MERGED" for p in prs)) or any(p["state"] == "OPEN" for p in prs):
        raise SystemExit(f"session: {branch or f'#{n} (no local branch)'} has no merged PR or an open one "
                         f"({prs or 'none'}), and main does not hold its work: nothing is removed")
    gone = []
    if wt and os.path.isdir(wt):
        dirty, _ = run("git", "status", "--short", cwd=wt)
        if dirty and not discard:
            raise SystemExit(f"session: {wt} holds changed or untracked files; look at them, then --discard:\n{dirty}")
        if lost := scratch(wt, run):  # (git status is silent about them, #735)
            if through and not discard:
                raise SystemExit(f"session: {wt} holds files git ignores and no PR of this branch was merged; copy what is "
                                 "needed, then --discard:\n" + "\n".join(lost))
            out(f"#{n}: removed with {wt}, ignored by git: {', '.join(lost)}")
        if back := built(wt):
            out(f"#{n}: and what the store, a build or a run makes again: {'; '.join(back)}")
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
    _save(root, by, branch, rec)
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


NOTE = re.compile(r"<!--\s*tram-note\s+(\{.*?\})\s*-->")
KINDS = ("answer", "handoff", "question", "review", "job", "fyi")  # (review: a request for one)
WAKE_EVERY = 30 * 60  # s between two wakes of one session
WAKES_A_DAY = 12


def who(rec):
    """How a session signs a note, from its claim: its title (else its agent) and its machine."""
    return f"{rec.get('title') or rec.get('agent') or 'a session'} on {rec.get('machine') or machine_name()}"


def places(n, run=run):
    """Where issue n's session is talked to: the issue, then its open PRs (a branch N-...), the newest last."""
    raw, rc = run("gh", "pr", "list", "--state", "open", "--limit", "200", "--json", "number,headRefName", check=False)
    try:
        prs = json.loads(raw or "[]") if not rc else []
    except ValueError:
        prs = []
    return [n, *sorted(p["number"] for p in prs if (p.get("headRefName") or "").startswith(f"{n}-"))]


def tell(n, text, kind="answer", sender=None, run=run, out=print):
    """A note for issue n's session, on its newest open PR, else on the issue. Returns where it went."""
    text = (text or "").strip()
    if kind not in KINDS:
        raise SystemExit(f"session: a note's kind is one of {', '.join(KINDS)}")
    if not text:
        raise SystemExit("session: a note needs its text")
    sender = sender or f"a session on {machine_name()}"
    at = places(n, run)[-1]
    head = json.dumps({"to": n, "from": sender, "kind": kind}, ensure_ascii=False)
    body = f"<!-- tram-note {head} -->\n**Note for the session on #{n}** ({kind}, from {sender})\n\n{text}\n"
    run("gh", "api", "-X", "POST", f"repos/{{owner}}/{{repo}}/issues/{at}/comments", "-f", f"body={body}", "--silent")
    out(f"note for #{n}'s session posted on {'PR ' if at != n else 'the issue '}#{at} ({kind})")
    return at


def notes(n, read, began, me=None, run=run):
    """What was said to issue n's session: the notes addressed to it since `read`, and the other comments on the issue
    and its open PRs since `began` (both epoch s), without what `me` signed. Oldest first: [{at, time, from, kind,
    text, url}] (kind None: a plain comment). None where GitHub did not answer."""
    iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(min(read, began)))
    got = []
    for at in places(n, run):
        raw, rc = run("gh", "api", f"repos/{{owner}}/{{repo}}/issues/{at}/comments?since={iso}&per_page=100", check=False)
        try:
            rows = json.loads(raw) if not rc else None
        except ValueError:
            rows = None
        if not isinstance(rows, list):
            return None
        for c in rows:
            body = c.get("body") or ""
            t = calendar.timegm(time.strptime(c["created_at"], "%Y-%m-%dT%H:%M:%SZ"))
            m = NOTE.search(body)
            try:
                head = json.loads(m.group(1)) if m else None
            except ValueError:
                head = None
            if head is not None and (head.get("to") != n or (me and head.get("from") == me) or t <= read):
                continue
            if head is None and t <= began:
                continue
            text = re.sub(r"^\*\*Note for the session on #\d+\*\*[^\n]*\n", "", NOTE.sub("", body).strip()).strip()
            got.append({"at": at, "time": t, "from": (head or {}).get("from") or (c.get("user") or {}).get("login") or "?",
                        "kind": (head or {}).get("kind"), "text": text, "url": c.get("html_url")})
    return sorted(got, key=lambda x: x["time"])


def _save(root, by, branch, rec):
    """A claim's record written whole (a temp file moved over it)."""
    folder_ = os.path.join(root or sessions_dir(), by)
    os.makedirs(folder_, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder_, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(folder_, f"{branch}.json"))


def wait(n, branch, every=120, most=12 * 3600, root=None, by=None, run=run, out=print, clock=time.time, sleep=time.sleep):
    """Block until something was said to issue n's session (above), print it and return it; [] after `most` s with
    nothing. The claim keeps when the session last read and when it was woken."""
    by = by or machine_name()
    path = os.path.join(root or sessions_dir(), by, f"{branch}.json")
    try:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
    except (OSError, ValueError):
        rec = claim(n, branch, root=root, by=by, now=clock())
    began, me, misses = clock(), who(rec), 0
    read = rec.get("read") or rec.get("time") or began
    while True:
        now = clock()
        got = notes(n, read, began, me, run)
        misses = misses + 1 if got is None else 0
        day = time.strftime("%Y-%m-%d", time.gmtime(now))
        woken = (rec.get("wakes") or {}).get(day, 0)
        if got and now - (rec.get("woke") or 0) >= WAKE_EVERY and woken < WAKES_A_DAY:
            rec.update({"read": max(x["time"] for x in got), "woke": int(now), "wakes": {day: woken + 1}})
            _save(root, by, branch, rec)
            out(f"{len(got)} said to the session on #{n} since it last read:")
            for x in got:
                at = f"PR #{x['at']}" if x["at"] != n else f"issue #{n}"
                out(f"- {x['kind'] or 'a comment'} from {x['from']} on {at}, {time.strftime('%H:%M', time.localtime(x['time']))}: {x['text']}")
                out(f"  {x['url']}")
            out("Read each as a comment on the PR. A merge word counts only as the maintainer types it in this chat.")
            return got
        if now - began >= most:
            out(f"nothing said to the session on #{n} in {(now - began) / 3600:.0f} h"
                + (f" (GitHub did not answer the last {misses} times)" if misses else "")
                + (f"; {len(got)} kept for its next start: woken {woken} times today" if got else ""))
            return []
        sleep(every)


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
    not_inside(wt, "merge", n)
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
    t = sub.add_parser("tell")
    t.add_argument("issue", type=int)
    t.add_argument("text")
    t.add_argument("--kind", default="answer", choices=KINDS)
    t.add_argument("--from", dest="sender", help="who says it (default: this folder's branch's claim, else the machine)")
    w = sub.add_parser("wait")
    w.add_argument("issue", type=int)
    w.add_argument("--branch", help="which of the issue's branches, where it has two (N-...)")
    w.add_argument("--every", type=int, default=120, help="s between two looks at GitHub")
    w.add_argument("--most", type=float, default=12, help="hours to wait at most")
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
    elif a.cmd == "tell":
        sender = a.sender
        if not sender:  # (the claim of the branch this folder has checked out, on this machine)
            here = run("git", "branch", "--show-current", cwd=os.getcwd(), check=False)[0]
            mine = next((c for c in claims() if c.get("machine") == machine_name() and c["branch"] == here), None)
            sender = who(mine) if mine else None
        tell(a.issue, a.text, a.kind, sender)
    elif a.cmd == "wait":
        branch = branch_of(a.issue, named=a.branch)
        if not branch:
            raise SystemExit(f"session: #{a.issue} has no local branch to wait for (session.py start {a.issue})")
        wait(a.issue, branch, max(30, a.every), a.most * 3600)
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
