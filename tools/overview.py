# SPDX-License-Identifier: AGPL-3.0-or-later
"""The project's overview for the test site (#826): what waits for the maintainer, the heavy queue with its expected times,
the agents' sessions and the board, as overview.json, which overview.html shows at phone width.

    python -I tools/overview.py --print          # the snapshot to stdout, nothing written or uploaded
    python -P -E tools/overview.py               # writes overview.json in the checkout, uploads it when it changed
    python -I tools/overview.py --install [MIN]  # a scheduled task: every MIN minutes (default 2), with pythonw
    python -I tools/overview.py --uninstall

The snapshot:
- the board: tools/board.py's rows, clashes, lanes, the `rebuild` label and the issues ready to start;
- sessions: every agent's session log changed in the last 48 h (LOGS), with its last activity and the folder it works
  in, mapped to its worktree, issue and PR. Only the `cwd` field is read from a log, from its end (the logs reach
  hundreds of MB); no message text, title or prompt;
- waiting for the maintainer: the open PRs (drafts and ready), their questions, the issues labelled `needs-user`
  (the review sets with their unanswered counts the page reads live, as reviews.html does); a question marked
  answered in its PR is left out, and each PR's questions name the chat that holds it (#1473);
- chats (#1473): the sessions that signed their issue (tools/session.py claim, every machine's in the sessions
  folder), each with its title, machine, the link or command that opens it, its issue and PR, and its stage: waits
  for the maintainer (open questions), for the merge word (a ready PR), for a heavy job in its worktree, working,
  idle, lapsed (nothing for 48 h), parked, done (its PR merged or closed);
- the heavy queue: each job with its expected time and estimated start and finish (baseline_store.schedule), the
  machine's free memory and cores, and the jobs a watch ended in the last day; a running rebuild's steps from its
  checkout's reports/rebuild (rebuild_progress, #1142): those ended, those running with their last line of output;
- the sites and the data (#1142): each deploy target's last deploy (sites: its record, tools/deploy.py's), the built
  data's and the sources' current snapshots with their sizes (stores).

The upload goes to the test target of deploy.local.json only (never a public one), over tools/deploy.py's FTPS
connection, when the snapshot changed or HEARTBEAT s after the last one (the page turns red after 15 min without
one). tools/deploy.py never deletes overview.json (KEPT). A failed login is not tried again for RETRY s: the host bans
repeated failed logins; nor is a server whose certificate deploy.py refuses, or a missing password. Its own task, every 2 min (maintainer, #1142; 5 min before), not a step
of tools/autodeploy.py's: that one runs every 10 min and waits for a deploy or a data fetch. It never waits for the heavy queue (it is no heavy job). Log and state:
reports/overview.log, reports/overview-state.json, reports/overview-cache.json (git-ignored).
"""
import argparse
import datetime
import ftplib
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import baseline_store  # noqa: E402
import board  # noqa: E402
import session  # noqa: E402  (the sessions' claims, #1473)
import sysinfo  # noqa: E402

OUT = os.path.join(ROOT, "overview.json")  # (git-ignored; tools/serve.py serves it for the page)
NAME = "overview.json"  # (on the host, beside overview.html)
LOG = os.path.join(ROOT, "reports", "overview.log")
STATE = os.path.join(ROOT, "reports", "overview-state.json")
CACHE = os.path.join(ROOT, "reports", "overview-cache.json")  # (board.rows' git answers by commit)
TASK = "tram-overview"
REPO = "jnd-cz/prague-transport-sim"
RECENT = 48 * 3600  # (sessions whose log changed within this)
ACTIVE = 300  # (s: a chat whose branch or log changed within this works now; src/overview.js's)
# a chat's stage, in the order the page lists them: what waits for the maintainer first
STAGES = ("you", "merge", "job", "working", "idle", "lapsed", "parked", "done")
ENDS = 24 * 3600  # (jobs a watch ended within this)
# (s: an unchanged snapshot goes up again after this, so the page's age says the PC is on: while nothing changes;
# the page stays under ~11 min old, red past 15. A running rebuild's steps change it at every run, every 2 min)
HEARTBEAT = 540
RETRY = 3600  # (s after a failed login)
FETCH = 600  # (s between git fetches: the remote branches' diffs)
READY = 10  # (ready issues listed per lane)
TAIL = 160  # (characters of a running step's last line of output)
LAST = 6  # (a running rebuild's last steps ended, listed)
VERSION_EVERY = 3600  # (s between asking a public site for its version.json, while its deploy left no record)
# where each agent keeps its session logs, under the home folder; one JSON object a line, the folder it works in as
# "cwd" (Claude Code: on most entries; Codex: in the first line's and each turn's "payload")
LOGS = [("claude", (".claude", "projects", "*", "*.jsonl")),
        ("codex", (".codex", "sessions", "*", "*", "*", "*.jsonl"))]


def read_log(path, chunk=1 << 16, most=1 << 23):
    """(the last "cwd" a log names, top level or in "payload"; the number of the last PR of this repository its harness
    linked, a "pr-link" entry's prNumber), read from its end in growing chunks up to `most` bytes, the cwd else from
    its first line; None for what it does not name. Only those two fields are read: no text of a message, a title or
    a prompt. (A Claude Code session started in the main checkout logs that folder as its cwd while it works in an
    issue's worktree: its PR says which. The PR number read too on the maintainer's word, PR #827.)"""
    cwd = pr = None

    def look(line):
        nonlocal cwd, pr
        if not (cwd is None and b'"cwd"' in line or pr is None and b'"pr-link"' in line):
            return
        try:
            d = json.loads(line)
        except ValueError:
            return
        if not isinstance(d, dict):
            return
        if cwd is None:
            c = d.get("cwd") if "cwd" in d else (d.get("payload") or {}).get("cwd") if isinstance(d.get("payload"), dict) else None
            cwd = c if isinstance(c, str) and c else None
        if pr is None and d.get("type") == "pr-link" and d.get("prRepository") == REPO and isinstance(d.get("prNumber"), int):
            pr = d["prNumber"]
    try:
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            n = chunk
            while cwd is None or pr is None:
                f.seek(max(0, size - n))
                lines = f.read(min(n, size)).split(b"\n")
                if n < size:
                    lines = lines[1:]  # (cut at the chunk's start)
                for line in reversed(lines):
                    look(line)
                if n >= size or n >= most:
                    break
                n *= 4
            if cwd is None:
                f.seek(0)
                look(f.readline(most))
    except OSError:
        pass
    return cwd, pr


def logs(home=None, now=None, places=None):
    """[(agent, log path, its last change)] of the logs changed within RECENT."""
    home = home or os.path.expanduser("~")
    now = time.time() if now is None else now
    out = []
    for agent, parts in places or LOGS:
        for p in glob.glob(os.path.join(home, *parts)):
            try:
                t = os.path.getmtime(p)
            except OSError:
                continue
            if now - t <= RECENT:
                out.append((agent, p, t))
    return out


def norm(p):
    return os.path.normcase(os.path.normpath(p))


def place(cwd, rows, home, cache):
    """(the folder shown, the board row it works in or None) for a session's cwd; None when the folder is no checkout of
    this repository (another project's session stays out). A worktree of this repository maps to its row; another
    clone (Codex's own) to the row of the branch it has checked out."""
    if cwd in cache:
        return cache[cwd]
    c = norm(cwd)
    best = None
    for r in rows:
        w = r.get("worktree")
        if w and (c == norm(w) or c.startswith(norm(w) + os.sep)) and (not best or len(w) > len(best["worktree"])):
            best = r
    res = None
    if best:
        res = best
    elif os.path.isdir(cwd) and REPO in (board.git("remote", "get-url", "origin", cwd=cwd) or ""):
        b = board.git("branch", "--show-current", cwd=cwd)
        res = next((r for r in rows if b and r.get("branch") == b), None) or {"branch": b, "issue": board.branch_issue(b)}
    if res is None:
        cache[cwd] = None
        return None
    base = os.path.dirname(os.path.dirname(board.ROOT))  # (Claude/transport-game-826: no user name on the page)
    shown = os.path.relpath(cwd, base) if norm(cwd).startswith(norm(base) + os.sep) else os.path.basename(cwd)
    cache[cwd] = (shown.replace(os.sep, "/"), res)
    return cache[cwd]


def sessions(rows, home=None, now=None, places=None, prs=None):
    """The sessions of the last RECENT s, newest first. prs: every PR ({number, headRefName, state}), for a session
    whose PR has no row of its own (merged, its worktree gone)."""
    out, cache = [], {}
    by_pr = {r["pr"]["number"]: r for r in rows if r.get("pr")}
    heads = {p["number"]: p for p in prs or []}
    for agent, p, t in logs(home, now, places):
        cwd, n = read_log(p)
        hit = place(cwd, rows, home, cache) if cwd else None
        if not hit:
            continue
        shown, r = hit
        if n and n in by_pr:
            r = by_pr[n]
        elif n:
            h = heads.get(n) or {}
            r = {"branch": h.get("headRefName"), "issue": board.branch_issue(h.get("headRefName")),
                 "pr": {"number": n, "state": h.get("state"), "draft": None}}
        pr = r.get("pr")
        out.append({"agent": agent, "last": t, "folder": shown, "branch": r.get("branch"), "issue": r.get("issue"),
                    "issueTitle": r.get("issueTitle"), "main": bool(r.get("main")),
                    "pr": pr and {"number": pr["number"], "state": pr["state"], "draft": pr.get("draft")}})
    return sorted(out, key=lambda s: -s["last"])


def answered(item):
    """Whether a question's line says it is answered: it begins "Answered", bold or not, or is struck through."""
    return bool(re.match(r"\s*(~~|\**answered\b)", item, re.I))


def open_asks(r):
    """A row's question sections without the answered items: [(heading, [item])], the empty sections gone."""
    out = [(t, [i for i in items if not answered(i)]) for t, items in r.get("asks") or []]
    return [(t, items) for t, items in out if items]


def stage(r, jobs, last, now):
    """(a chat's stage, a few words on it, its open questions) from its board row, the heavy queue and its last
    activity. One stage, by what the maintainer or the session must do next; the questions are counted whatever it is."""
    flags, pr = r.get("flags") or [], r.get("pr")
    asks = sum(len(items) for _, items in open_asks(r))
    wt = os.path.basename(os.path.normpath(r["worktree"])) if r.get("worktree") else None
    job = next((j for j in jobs or [] if wt and j.get("root") == wt), None)
    if "gone" in flags or (pr and pr.get("state") in ("MERGED", "CLOSED")):
        return "done", f"PR #{pr['number']} {pr['state'].lower()}" if pr else "", asks
    if "parked" in flags:
        return "parked", "", asks
    if asks:
        return "you", f"{asks} question{'' if asks == 1 else 's'} in PR #{pr['number']}" if pr else f"{asks} questions", asks
    if "ready" in flags:
        return "merge", f"PR #{pr['number']} is ready" if pr else "", asks
    if job:
        return "job", f"{job.get('what')} ({job.get('state')})"[:TAIL], asks
    if now - last < ACTIVE:
        return "working", "", asks
    return ("lapsed" if now - last > RECENT else "idle"), "", asks


def chats(rows, signed, sess, jobs, now, me=None):
    """The signed sessions (tools/session.py claims), each joined to its branch's board row: who, where, how to open
    it, its issue and PR, its stage. `sess`: this machine's sessions by their logs, for a branch's last activity here.
    Those the maintainer must act on first, then the newest."""
    me = me or session.machine_name()
    by = {r["branch"]: r for r in rows if r.get("branch")}
    out = []
    for c in signed:
        r = by.get(c["branch"]) or {"branch": c["branch"], "issue": c.get("issue")}
        seen = [s["last"] for s in sess if c.get("machine") == me and s.get("branch") == c["branch"]]
        last = max([c.get("time") or 0, r.get("touched") or 0, *seen])
        st, detail, asks = stage(r, jobs if c.get("machine") == me else [], last, now)
        pr = r.get("pr")
        out.append({**{k: c[k] for k in ("agent", "machine", "title", "link", "resume", "waits") if c.get(k)},
                    "branch": c["branch"], "issue": r.get("issue") or c.get("issue"), "issueTitle": r.get("issueTitle"),
                    "pr": pr and {"number": pr["number"], "state": pr["state"], "draft": pr.get("draft")},
                    "last": last, "stage": st, "detail": detail, "questions": asks})
    return sorted(out, key=lambda x: (STAGES.index(x["stage"]), -x["last"]))


def chat_of(branch, cs):
    """The chat to answer in for a branch's PR: its newest signed session that is not done, as the page needs it."""
    c = next((c for c in sorted(cs, key=lambda c: -c["last"]) if c["branch"] == branch and c["stage"] != "done"), None)
    return c and {k: c[k] for k in ("agent", "machine", "title", "link", "resume") if c.get(k)}


def row_out(r):
    pr = r.get("pr")
    return {"name": board.name(r), "branch": r["branch"], "issue": r["issue"], "issueTitle": r.get("issueTitle"),
            "pr": pr and {k: pr.get(k) for k in ("number", "state", "draft", "title")}, "lane": r["lane"],
            "agents": r["agents"], "worktree": os.path.basename(r["worktree"]) if r["worktree"] else None,
            "main": r["main"], "touched": r["touched"], "ahead": r["ahead"], "behind": r["behind"],
            "files": board.summary(r["files"]), "flags": r["flags"], "dirty": len(r["dirty"]), "label": r["label"]}


def tail_line(path, home=None, most=4096):
    """A build log's last line with text, at most TAIL characters, the home folder in it as "~" (no user name on the
    page); "" for an empty log. A line a tool rewrites in place (its "\\r") counts as its last state."""
    try:
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - most))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return ""
    line = next((s.strip() for s in reversed(text.replace("\r", "\n").split("\n")) if s.strip()), "")
    home = home or os.path.expanduser("~")
    for h in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        i = line.lower().find(h.lower())
        while h and i >= 0:
            line = line[:i] + "~" + line[i + len(h):]
            i = line.lower().find(h.lower())
    return line[:TAIL]


def log_names(row, table=None):
    """The log names in reports/rebuild a timeline row's step may have written: a line's step line9.STEP.log, the
    heights heights.log, a city step by tools/rebuild.py's tables (this checkout's; `table`: {step: log}), and for a
    step they do not know (a branch's new one) the names its step gives: STEP.log, city_STEP.log."""
    w, s = row.get("where") or "", row.get("step") or ""
    if w.startswith("line"):
        return {f"{w}.{s}.log"}
    if w == "heights":
        return {"heights.log"}
    if table is None:
        import rebuild  # (stdlib and the step cache; inside: the snapshot of an idle machine does without)
        table = {st[0][:-3]: log for st, log, _ in rebuild.CITY + rebuild.CITY_AFTER}
        table.update(ipr_pits="ipr_pits.log", city_terrain="city_terrain.log", city_ground="city_tiles.log")
    return {table[s]} if s in table else {f"{s}.log", f"city_{s}.log"}


def step_secs(log, cache):
    """The seconds of the last recorded run of the step that writes this log (the step cache's records, `cache` its
    folder: steps/LABEL.TOOL.HASH.json, the newest first), None where none is found: a line's step by its log's name,
    a city step by the names its log may stand for (city_zps.log: zps_source)."""
    if not cache:
        return None
    stem = log[:-4]
    if stem.startswith("line"):
        pats = [f"{stem}.*.json"]
    elif stem == "heights":
        pats = ["heights.line_heights.*.json"]
    else:
        s = stem[5:] if stem.startswith("city_") else stem
        pats = [f"city.{stem}.*.json", f"city.{s}.*.json", f"city.{s}_*.json"]
    for pat in pats:
        found = glob.glob(os.path.join(cache, "steps", pat))
        if found:
            try:
                with open(max(found, key=os.path.getmtime), encoding="utf-8") as f:
                    return float(json.load(f)[0]["secs"])
            except (OSError, ValueError, LookupError, TypeError):
                return None
    return None


def rebuild_progress(root, since, cache=None, home=None, table=None):
    """How far a running rebuild is, from its checkout's reports/rebuild (None without a timeline of this run): the
    steps ended by reports/rebuild/timeline.jsonl (ran, skipped, the failed ones' names, the last LAST that ran with
    their seconds) and the steps running now: the starts the timeline holds that no end answers, each with its real
    start (tools/rebuild.py writes a line as a step starts since #1157, where the city's steps run side by side);
    for a timeline without starts (an older checkout's), the step logs written since the run began that no ended step names. The
    lines' steps run side by side, so each such log is one; the city's and the heights' run one after another, so only
    the newest log written after the last of them ended is. Each with the time of its last output, that output's last
    line (tail_line), its start (the end of the step before it; for a line's step beside other lines' the latest end of
    its line's steps, which may be later than its start, `least`; after the heights' solve every step runs alone) and its last recorded seconds (step_secs)."""
    d = os.path.join(root, "reports", "rebuild")
    rows = []
    try:
        if os.path.getmtime(os.path.join(d, "timeline.jsonl")) < since - 5:
            return None  # (an earlier run's: this one has not opened its own yet)
        with open(os.path.join(d, "timeline.jsonl"), encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue  # (a line being written)
                if isinstance(r, dict) and isinstance(r.get("start"), (int, float)):
                    rows.append(r)
        logs = [n for n in os.listdir(d) if n.endswith(".log") and not n.endswith(".summary.log")]
    except OSError:
        return None
    end = lambda r: r["start"] + (r.get("secs") or 0)  # noqa: E731
    starts, rows = [r for r in rows if r.get("exit") == "start"], [r for r in rows if r.get("exit") != "start"]
    if starts:
        ended = {(r.get("where"), r.get("step"), r["start"]) for r in rows}
        running = []
        for r in starts:
            if (r.get("where"), r.get("step"), r["start"]) in ended:
                continue
            names = sorted(log_names(r, table))
            n = next((x for x in names if x in logs), names[0])
            try:
                m = os.path.getmtime(os.path.join(d, n))
            except OSError:
                m = r["start"]
            running.append({"step": n[:-4], "out": max(m, r["start"]), "tail": tail_line(os.path.join(d, n), home),
                            "expect": step_secs(n, cache), "since": r["start"], "least": False})
        ran = [r for r in rows if r.get("exit") == 0]
        return {"ran": len(ran), "skipped": sum(r.get("exit") == "skip" for r in rows),
                "failed": [f"{r.get('where')} {r.get('step')}" for r in rows if r.get("exit") not in (0, "skip")],
                "last": [{"where": r.get("where"), "step": r.get("step"), "secs": r.get("secs"), "end": end(r)} for r in ran[-LAST:]],
                "running": sorted(running, key=lambda e: e["since"])}
    named = set().union(*(log_names(r, table) for r in rows)) if rows else set()
    ran = [r for r in rows if r.get("exit") == 0]
    # (a city or heights step runs alone, after every step before it, a line's too: the heights phase runs the lines'
    # steps between the city's. Once the heights are solved every step runs alone, the lines' too: its start is known)
    one = max([end(r) for r in rows] or [since])
    alone = any(r.get("where") == "heights" for r in rows)
    running, single = [], None
    for n in logs:
        try:
            m = os.path.getmtime(os.path.join(d, n))
        except OSError:
            continue
        lined = n.startswith("line")
        if m < since - 5 or n in named or lined and n.count(".") < 2 or not lined and m <= one - 0.2:
            continue  # (line9.log: a line's summary)
        e = {"step": n[:-4], "out": m, "tail": tail_line(os.path.join(d, n), home), "expect": step_secs(n, cache)}
        if lined:
            w = n.split(".")[0]
            running.append(dict(e, since=one, least=False) if alone else
                           dict(e, since=max([end(r) for r in rows if r.get("where") == w] or [since]), least=True))
        elif single is None or m > single["out"]:
            single = dict(e, since=max(one, since), least=False)
    return {"ran": len(ran), "skipped": sum(r.get("exit") == "skip" for r in rows),
            "failed": [f"{r.get('where')} {r.get('step')}" for r in rows if r.get("exit") not in (0, "skip")],
            "last": [{"where": r.get("where"), "step": r.get("step"), "secs": r.get("secs"), "end": end(r)} for r in ran[-LAST:]],
            "running": sorted(running, key=lambda e: e["step"]) + ([single] if single else [])}


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def site_version(url, timeout=10):
    """A public site's version.json (tools/deploy.py writes it: commit, tag, data, deployed), None when it does not
    answer."""
    import urllib.request
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/version.json", timeout=timeout) as r:
            v = json.loads(r.read(1 << 16))
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def sites(now, config=None, records=None, auto=None, state=None, get=site_version):
    """Each deploy target's last deploy (#1142): the test site and every named target of deploy.local.json (this
    checkout's, else the deploy checkout's; [] without one), from the record its last deploy left
    (deploy.record_deploy: commit, tag, data snapshot, when, the site's files and bytes, what went up). Where a target
    has no record yet: the test site's commit and time from tools/autodeploy.py's state, a public site's from its own
    version.json (asked once in VERSION_EVERY s, kept in `state`), its size then not known. The test site also says a
    deploy that failed since (autodeploy's state). No host or user name."""
    deploy_root = os.path.join(os.path.dirname(ROOT), "tg-deploy")
    conf = None
    for p in [config] if config else [os.path.join(ROOT, "deploy.local.json"), os.path.join(deploy_root, "deploy.local.json")]:
        conf = conf or load_json(p)
    if not isinstance(conf, dict):
        return []
    records = records or sysinfo.deploys_dir(ROOT)
    if auto is None:
        auto = load_json(os.path.join(ROOT, "reports", "autodeploy.json")) or load_json(os.path.join(deploy_root, "reports", "autodeploy.json"))
    keys = ("commit", "tag", "subject", "data", "at", "files", "bytes", "uploaded", "uploadedBytes", "deleted", "check")
    out = []
    for name in ["test", *(conf.get("targets") or {})]:
        cfg = {**{k: v for k, v in conf.items() if k != "targets"}, **(conf["targets"][name] if name != "test" else {})}
        rec = load_json(os.path.join(records, f"{name}.json")) or {}
        e = {"name": name, "public": bool(cfg.get("public")) and name != "test", "url": cfg.get("url"),
             **{k: rec.get(k) for k in keys}, "from": "record" if rec else None}
        if name == "test" and auto:
            if not rec and auto.get("deployed"):
                e.update(commit=auto["deployed"], at=auto.get("at"), **{"from": "autodeploy"})
            if auto.get("failed"):
                e["failed"] = {"commit": auto["failed"], "at": auto.get("failed_at")}
        elif not rec and e["public"] and e["url"]:
            kept = ((state or {}).get("versions") or {}).get(name) or {}
            if now - kept.get("asked", 0) >= VERSION_EVERY:
                kept = {"asked": now, "v": get(e["url"]) or kept.get("v")}
                if state is not None:
                    state.setdefault("versions", {})[name] = kept
            v = kept.get("v")
            if v:
                try:
                    at = datetime.datetime.fromisoformat(v.get("deployed")).timestamp()
                except (TypeError, ValueError):
                    at = None
                e.update(commit=v.get("commit"), tag=v.get("tag"), subject=v.get("subject"),
                         data=(v.get("data") or {}).get("snapshot"), at=at, **{"from": "version.json"})
        out.append(e)
    return out


def stores(root=ROOT):
    """The built data main names (data/MANIFEST.json: its snapshot, when it was published, files and bytes) and the
    sources' current snapshot (snapshots/CURRENT and its record), of this checkout; None for one it does not have."""
    man = load_json(os.path.join(root, "data", "MANIFEST.json"))
    data = man and {"id": man.get("snapshot"), "when": man.get("published"), "note": man.get("note"),
                    "builtAt": man.get("built_at_commit"), "files": len(man.get("files") or {}),
                    "bytes": sum(f.get("size") or 0 for f in (man.get("files") or {}).values() if isinstance(f, dict))}
    try:
        with open(os.path.join(root, "snapshots", "CURRENT"), encoding="utf-8") as f:
            cur = f.read().strip()
    except OSError:
        cur = None
    rec = cur and load_json(os.path.join(root, "snapshots", f"{cur}.json"))
    raw = rec and {"id": cur, "when": rec.get("created"), "note": rec.get("note"), "files": rec.get("files"), "bytes": rec.get("bytes")}
    return {"data": data or None, "sources": raw or None}


def heavy(now, records=None, jobs=None, free=None):
    # (the machine's queue: an older checkout's steps are found in its process table, #844)
    parents = baseline_store.ticket_parents(jobs := baseline_store.queue()) if jobs is None else None
    free = sysinfo.available_gb() if free is None else free
    keep = ("what", "root", "pid", "state", "since", "t", "share", "gb", "warn", "kind", "expect", "expectFrom",
            "start", "finish", "late", "steps")
    out = []
    for j in baseline_store.schedule(jobs, now, records, free=free, parents=parents):
        root = j.get("root")
        j = {k: j.get(k) for k in keep}
        if root and j["state"] == "running" and str(j.get("kind") or j.get("what")).startswith("rebuild"):
            import stepcache
            j["progress"] = rebuild_progress(root, j.get("since") or j.get("t") or now, stepcache.machine_dir())
        j["root"] = os.path.basename(os.path.normpath(j["root"] or ""))
        out.append(j)
    ends = [{"what": r.get("what"), "root": os.path.basename(os.path.normpath(r.get("root") or "")),
             "end": r.get("t", 0) + r.get("wall", 0), "wall": r.get("wall"), "ended": r.get("ended")}
            for r in baseline_store.recent_ends(now, ENDS, records)]
    return {"jobs": out, "freeGb": free, "cores": baseline_store.HeavyJob.CORES, "keepGb": baseline_store.HeavyJob.KEEP,
            "ended": ends}


def snapshot(now=None, github=None, home=None, places=None, records=None, jobs=None, free=None, cache=None, state=None,
             sites_of=sites, claims=None):
    """The overview as a dict. github: (open PRs, all PRs, open issues) as board.fetch_github() gives them; cache:
    board.rows'; claims: the signed sessions (session.claims())."""
    now = time.time() if now is None else now
    prs_open, prs_all, issues = github if github is not None else board.fetch_github()
    rs = board.rows(prs_open, prs_all, issues, now, cache=cache)
    by, over = board.lanes(rs, now)
    rd = board.ready(issues, rs)
    head = (board.git("log", "-1", "--format=%H%x00%s%x00%ct", "origin/main") or "\0\0").split("\0")
    lab = board.labels
    hv = heavy(now, records, jobs, free)
    ss = sessions(rs, home, now, places, prs_all)
    cs = chats(rs, session.claims() if claims is None else claims, ss, hv["jobs"], now)
    return {
        "time": now, "repo": REPO, "github": issues is not None,
        "main": {"commit": head[0], "subject": head[1], "time": int(head[2] or 0)},
        "waiting": {
            "questions": [{"pr": r["pr"]["number"], "title": r["pr"]["title"], "issue": r["issue"],
                           "sections": [{"title": t, "items": items} for t, items in open_asks(r)],
                           **({"chat": c} if (c := chat_of(r["branch"], cs)) else {})} for r in rs if open_asks(r)],
            "needsUser": [{"number": i["number"], "title": i["title"]} for i in issues or [] if "needs-user" in lab(i)],
            # (every open PR, drafts too: most wait for their merge as drafts; maintainer, #1142)
            "openPrs": [{"pr": r["pr"]["number"], "title": r["pr"]["title"], "issue": r["issue"], "draft": bool(r["pr"].get("draft"))}
                        for r in sorted(rs, key=lambda r: -(r["pr"] or {}).get("number", 0)) if r["pr"] and r["pr"].get("state") == "OPEN"],
        },
        "heavy": hv,
        "sites": sites_of(now, state=state),
        "store": stores(),
        "sessions": ss,
        "chats": cs,
        "board": {
            "rows": [row_out(r) for r in sorted(rs, key=lambda r: ("gone" in r["flags"] or "missing" in r["flags"], -r["touched"]))],
            "clashes": [{"kind": c["kind"], "a": board.name(c["a"]), "aBranch": c["a"]["branch"], "b": board.name(c["b"]),
                         "bBranch": c["b"]["branch"], "files": c["files"][:5], "more": max(0, len(c["files"]) - 5),
                         "why": c["why"]} for c in board.clashes(rs)],
            "lanes": [{"lane": k, "limit": n, "live": [board.name(r) for r in by.get(k, [])], "over": k in over,
                       "paused": board.PAUSED.get(k)} for k, n in board.LIMITS.items()],
            "rebuildLabel": [i["number"] for i in issues or [] if board.REBUILD in lab(i)],
            "ready": {k: {"count": len(v), "issues": [{"number": i["number"], "title": i["title"],
                                                        "milestone": (board.milestone(i).split() or ["-"])[0]}
                                                       for i in v[:READY]]} for k, v in rd.items()},
            "claimed": [i["number"] for i in board.claimed(issues, rs)],
        },
    }


def digest(snap):
    """The snapshot's hash without its time: an upload only when something else changed."""
    return hashlib.sha256(json.dumps({k: v for k, v in snap.items() if k != "time"}, sort_keys=True).encode()).hexdigest()


def load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(st, f, indent=1)
    os.replace(STATE + ".tmp", STATE)


def say(log, text):
    print(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {text}", file=log, flush=True)


def upload(data, key, st, now, log, connect=None, config=None):
    """data (bytes) up to the test target when its key (digest()) changed or HEARTBEAT s went by since the last upload;
    st updated. True when it went up."""
    if st.get("sent") == key and now - st.get("at", 0) < HEARTBEAT:
        return False
    if now - st.get("login_failed_at", 0) < RETRY:
        return False
    import deploy  # (brotli, from the user site packages: python -P -E; --print and the snapshot do without)
    with open(config or deploy.CONFIG, encoding="utf-8") as f:
        cfg = deploy.target(json.load(f), "test")
    if cfg.get("public"):
        raise SystemExit("the overview goes to the test site only: deploy.local.json's top level is a public target")
    try:
        ftp = (connect or deploy.connect)(cfg, deploy.password(cfg))
    except ftplib.error_perm as e:  # (530: the login refused)
        st["login_failed_at"] = now
        say(log, f"login refused ({e}); next try in {RETRY // 60} min")
        return False
    except SystemExit as e:  # (deploy.py stopped before the login: main() logs only an Exception, and pythonw shows nothing)
        st["login_failed_at"] = now
        say(log, f"not logged in: {e}; next try in {RETRY // 60} min")
        return False
    try:
        deploy.upload(ftp, NAME, data, set())
    finally:
        try:
            ftp.quit()
        except (ftplib.Error, OSError):
            pass
    st.pop("login_failed_at", None)
    st.update(sent=key, at=now)
    return True


def once(log, now=None, connect=None, config=None, **snap_args):
    """One run: the snapshot written to OUT and uploaded when it changed; the exit code."""
    now = time.time() if now is None else now
    st = load_state()
    if "github" not in snap_args and now - st.get("fetched", 0) >= FETCH:
        board.git("fetch", "--quiet", "origin")
        st["fetched"] = now
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    snap = snapshot(now, cache=cache, state=st, **snap_args)
    with open(CACHE + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(cache, f)
    os.replace(CACHE + ".tmp", CACHE)
    data = json.dumps(snap, ensure_ascii=False, indent=0).encode()
    with open(OUT + ".tmp", "wb") as f:
        f.write(data)
    os.replace(OUT + ".tmp", OUT)
    code = 0
    try:
        upload(data, digest(snap), st, now, log, connect, config)
    except (ftplib.Error, OSError) as e:
        say(log, f"upload failed: {type(e).__name__}: {e}")
        code = 1
    save_state(st)
    return code


def install(minutes):
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    cmd = f'"{exe}" -P -E "{os.path.abspath(__file__)}"'
    subprocess.run(["schtasks", "/Create", "/F", "/TN", TASK, "/SC", "MINUTE", "/MO", str(minutes), "/TR", cmd],
                   check=True)
    print(f"{TASK}: every {minutes} min, log {LOG}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--print", action="store_true", help="the snapshot to stdout; nothing written or uploaded")
    ap.add_argument("--install", nargs="?", type=int, const=2, metavar="MIN",
                    help="register the scheduled task (every MIN minutes, default 2)")
    ap.add_argument("--uninstall", action="store_true", help="remove the scheduled task")
    a = ap.parse_args(argv)
    if a.install:
        return install(a.install)
    if a.uninstall:
        return subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK]).returncode
    if a.print:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(json.dumps(snapshot(), ensure_ascii=False, indent=1))
        return 0
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as log:
        try:
            return once(log)
        except Exception as e:  # (a scheduled run has nobody watching: the reason goes to the log)
            say(log, f"{type(e).__name__}: {e}")
            return 1


if __name__ == "__main__":
    sys.exit(main())
